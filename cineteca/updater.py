"""Aggiornamento automatico dalla release `latest` di GitHub.

La CI pubblica a ogni push su main due file con indirizzo fisso:
  .../releases/download/latest/latest.json
  .../releases/download/latest/Cineteca-Setup.exe

`latest.json` contiene versione, numero di build, indirizzo e SHA-256 dell'installer.
Se il numero di build è più alto di quello in uso, l'app scarica l'installer,
controlla l'impronta, lo avvia in silenzio e si chiude; l'installer la riapre.
"""

from __future__ import annotations

import hashlib
import json
import logging
import ssl
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Callable

from . import BUILD, FULL_VERSION, REPO, USER_AGENT, paths

log = logging.getLogger(__name__)

RELEASE_BASE = f"https://github.com/{REPO}/releases/download/latest/"
MANIFEST_URL = RELEASE_BASE + "latest.json"
ALLOWED_PREFIX = f"https://github.com/{REPO}/releases/download/"
FIRST_CHECK_DELAY = 60  # secondi dopo l'avvio
CHECK_INTERVAL = 6 * 3600  # ogni 6 ore
INSTALLER_ARGS = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS"]


class UpdateError(Exception):
    pass


@dataclass
class Manifest:
    version: str
    build: int
    url: str
    sha256: str
    size: int = 0
    notes: str = ""
    published: str = ""

    @property
    def full_version(self) -> str:
        return f"{self.version}+{self.build}"

    @classmethod
    def parse(cls, data: dict) -> "Manifest":
        try:
            manifest = cls(
                version=str(data["version"]),
                build=int(data["build"]),
                url=str(data["url"]),
                sha256=str(data["sha256"]).lower(),
                size=int(data.get("size", 0)),
                notes=str(data.get("notes", "")),
                published=str(data.get("published", "")),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise UpdateError(f"latest.json non valido: {exc}") from exc
        if not manifest.url.startswith(ALLOWED_PREFIX):
            raise UpdateError("L'installer non arriva dal repository di Cineteca")
        if len(manifest.sha256) != 64 or any(c not in "0123456789abcdef" for c in manifest.sha256):
            raise UpdateError("Impronta SHA-256 non valida")
        return manifest


@dataclass
class UpdateStatus:
    stato: str = "inattivo"  # inattivo, controllo, aggiornato, disponibile, scaricamento, installazione, sviluppo, errore
    messaggio: str = ""
    versione_in_uso: str = FULL_VERSION
    versione_disponibile: str | None = None
    note: str = ""
    avanzamento: int = 0  # 0-100 durante lo scaricamento
    ultimo_controllo: str | None = None
    extra: dict = field(default_factory=dict)


def ssl_context() -> ssl.SSLContext:
    """Contesto TLS per GitHub.

    1. truststore: la verifica la fa Windows, che scarica da solo i certificati principali mancanti
       (Python da solo vede solo quelli già presenti nel PC e può rifiutare GitHub).
    2. certifi: elenco di certificati incluso nell'app.
    3. il contesto normale di Python.
    """
    try:
        import truststore

        return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except Exception:
        log.debug("truststore non disponibile", exc_info=True)
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        log.debug("certifi non disponibile", exc_info=True)
    return ssl.create_default_context()


def _certifi_context() -> ssl.SSLContext | None:
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return None


def _http_get(url: str, timeout: int = 30):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Cache-Control": "no-cache"})
    try:
        return urllib.request.urlopen(request, timeout=timeout, context=ssl_context())
    except urllib.error.URLError as exc:
        # Certificato rifiutato: riprovo con l'elenco incluso nell'app
        if isinstance(getattr(exc, "reason", None), ssl.SSLError):
            fallback = _certifi_context()
            if fallback is not None:
                log.warning("Verifica TLS di Windows non riuscita (%s): riprovo con certifi", exc.reason)
                return urllib.request.urlopen(request, timeout=timeout, context=fallback)
        raise


def describe_error(exc: BaseException) -> str:
    """Motivo breve e comprensibile di un errore di rete."""
    reason = getattr(exc, "reason", exc)
    if isinstance(reason, ssl.SSLCertVerificationError) or "CERTIFICATE_VERIFY_FAILED" in str(reason):
        return "certificato di sicurezza non verificato"
    if isinstance(reason, ssl.SSLError):
        return f"errore di connessione protetta ({reason.__class__.__name__})"
    if isinstance(exc, urllib.error.HTTPError):
        return f"GitHub ha risposto {exc.code}"
    if isinstance(reason, TimeoutError) or "timed out" in str(reason):
        return "GitHub non risponde (tempo scaduto)"
    if isinstance(reason, OSError) and getattr(reason, "errno", None) in (11001, 11002, -2, -3):
        return "nome di GitHub non trovato (manca internet?)"
    text = str(reason) or reason.__class__.__name__
    return text[:120]


class Updater:
    def __init__(
        self,
        current_build: int = BUILD,
        fetch: Callable[[str], bytes] | None = None,
        download_dir: Path | None = None,
        launcher: Callable[[Path], None] | None = None,
        on_quit: Callable[[], None] | None = None,
        is_busy: Callable[[], bool] | None = None,
        auto_enabled: Callable[[], bool] | None = None,
        record: Callable[[str, str | None, str, str], None] | None = None,
        opener: Callable[..., object] | None = None,
    ):
        self.current_build = current_build
        self._fetch = fetch or self._default_fetch
        self._download_dir = download_dir
        self._launcher = launcher or self._default_launcher
        self._on_quit = on_quit or (lambda: None)
        self._is_busy = is_busy or (lambda: False)
        self._auto_enabled = auto_enabled or (lambda: True)
        self._record = record or (lambda *a: None)
        self._open = opener or _http_get
        self.status = UpdateStatus()
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # --- rete ---------------------------------------------------------------

    @staticmethod
    def _default_fetch(url: str) -> bytes:
        with _http_get(url) as response:
            return response.read()

    def _download(self, manifest: Manifest) -> Path:
        folder = self._download_dir or paths.updates_dir()
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f"Cineteca-Setup-{manifest.build}.exe"
        partial = target.with_suffix(".part")
        digest = hashlib.sha256()
        with self._open(manifest.url, timeout=60) as response, partial.open("wb") as out:
            total = int(response.headers.get("Content-Length") or manifest.size or 0)
            done = 0
            while True:
                chunk = response.read(256 * 1024)
                if not chunk:
                    break
                out.write(chunk)
                digest.update(chunk)
                done += len(chunk)
                if total:
                    self.status.avanzamento = min(99, done * 100 // total)
        self._verify(digest.hexdigest(), manifest, partial)
        partial.replace(target)
        self.status.avanzamento = 100
        return target

    @staticmethod
    def _verify(actual: str, manifest: Manifest, file: Path) -> None:
        if actual != manifest.sha256:
            file.unlink(missing_ok=True)
            raise UpdateError("L'installer scaricato è rovinato (impronta diversa): riprovo più tardi")

    @staticmethod
    def _default_launcher(installer: Path) -> None:
        flags = 0
        if sys.platform == "win32":
            flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP  # type: ignore[attr-defined]
        subprocess.Popen([str(installer), *INSTALLER_ARGS], close_fds=True, creationflags=flags)

    # --- operazioni -----------------------------------------------------------

    def check(self) -> Manifest | None:
        """Legge latest.json. Restituisce il manifest se c'è una build più nuova."""
        with self._lock:
            self.status.stato = "controllo"
            self.status.messaggio = "Controllo degli aggiornamenti…"
            try:
                raw = self._fetch(MANIFEST_URL)
                manifest = Manifest.parse(json.loads(raw.decode("utf-8")))
            except UpdateError as exc:
                self._error(str(exc))
                return None
            except Exception as exc:  # rete assente, GitHub irraggiungibile, certificati…
                log.warning("Controllo aggiornamenti non riuscito", exc_info=True)
                self._error(f"Non riesco a controllare gli aggiornamenti: {describe_error(exc)}")
                self.status.extra = {"errore": repr(exc)[:500]}
                return None
            finally:
                self.status.ultimo_controllo = datetime.now().isoformat(timespec="seconds")

            self.status.versione_disponibile = manifest.full_version
            self.status.note = manifest.notes
            if self.current_build == 0:
                self.status.stato = "sviluppo"
                self.status.messaggio = (
                    f"Versione di sviluppo: non si aggiorna da sola (ultima pubblicata {manifest.full_version})"
                )
                return None
            if manifest.build > self.current_build:
                self.status.stato = "disponibile"
                self.status.messaggio = f"È disponibile la versione {manifest.full_version}"
                return manifest
            self.status.stato = "aggiornato"
            self.status.messaggio = "Cineteca è aggiornata"
            return None

    def install(self, manifest: Manifest) -> bool:
        """Scarica, verifica e avvia l'installer, poi chiude l'app."""
        with self._lock:
            self.status.stato = "scaricamento"
            self.status.messaggio = f"Scarico la versione {manifest.full_version}…"
            self.status.avanzamento = 0
            try:
                installer = self._download(manifest)
            except UpdateError as exc:
                self._error(str(exc))
                self._record(FULL_VERSION, manifest.full_version, "errore", str(exc))
                return False
            except Exception as exc:
                log.exception("Scaricamento dell'aggiornamento non riuscito")
                self._error(f"Scaricamento non riuscito ({describe_error(exc)}): riprovo più tardi")
                self._record(FULL_VERSION, manifest.full_version, "errore", repr(exc))
                return False
            self.status.stato = "installazione"
            self.status.messaggio = "Installo l'aggiornamento: Cineteca si riapre da sola tra poco"
            self._record(FULL_VERSION, manifest.full_version, "avviato", str(installer))
            try:
                self._launcher(installer)
            except Exception as exc:
                log.exception("Avvio dell'installer non riuscito")
                self._error("Non riesco ad avviare l'installer")
                self._record(FULL_VERSION, manifest.full_version, "errore", repr(exc))
                return False
        self._on_quit()
        return True

    def check_and_install(self, manual: bool = False) -> None:
        manifest = self.check()
        if manifest is None:
            return
        if not manual and not self._auto_enabled():
            return
        if not manual and self._is_busy():
            log.info("Aggiornamento rimandato: l'app è occupata")
            self.status.messaggio += " (lo installo appena finisci)"
            return
        self.install(manifest)

    def _error(self, message: str) -> None:
        self.status.stato = "errore"
        self.status.messaggio = message
        self.status.avanzamento = 0

    def snapshot(self) -> dict:
        return asdict(self.status)

    # --- controllo periodico ---------------------------------------------------

    def start(self) -> None:
        def loop() -> None:
            if self._stop.wait(FIRST_CHECK_DELAY):
                return
            while not self._stop.is_set():
                try:
                    self.check_and_install()
                except Exception:  # pragma: no cover - solo log
                    log.exception("Errore nel controllo periodico degli aggiornamenti")
                if self._stop.wait(CHECK_INTERVAL):
                    return

        self._thread = threading.Thread(target=loop, name="aggiornamenti", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def cleanup_old(self, keep: int = 1) -> None:
        """Toglie gli installer vecchi dalla cartella degli aggiornamenti."""
        folder = self._download_dir or paths.updates_dir()
        installers = sorted(folder.glob("Cineteca-Setup-*.exe"), key=lambda p: p.stat().st_mtime, reverse=True)
        for old in installers[keep:]:
            try:
                old.unlink()
            except OSError:
                pass
        for part in folder.glob("*.part"):
            if time.time() - part.stat().st_mtime > 3600:
                part.unlink(missing_ok=True)
