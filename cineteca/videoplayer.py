"""Lettore dei film: mpv (incluso nel pacchetto) con la barra di comandi di Cineteca.

- Si apre in una finestra grande (massimizzata), con i tasti «Schermo intero» ed «Esci».
- Si passa una lista: per un film diviso in parti (CD1, CD2) le parti una dopo l'altra; per una serie
  l'episodio scelto e i successivi, con «Prossimo episodio fra 10 secondi».
- Lo script `mpv/cineteca.lua` scrive ogni 2 secondi lo stato in un file JSON; qui lo si legge e si salva
  la posizione nella tabella `visioni` («Continua a guardare», «Riprendi da»).
- Mentre si guarda un film l'aggiornamento automatico aspetta.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from . import paths
from .db import Database

log = logging.getLogger(__name__)

FINISH_RATIO = 0.92
FINISH_REMAINING = 240     # secondi dalla fine
MIN_RESUME = 30            # sotto i 30 secondi non vale la pena riprendere


@dataclass
class Item:
    file_id: int
    path: str
    titolo: str


def mpv_assets() -> Path:
    return paths.resource_dir() / "mpv"


def find_mpv() -> str | None:
    override = os.environ.get("CINETECA_MPV")
    if override:
        return override if os.path.exists(override) else None
    candidates = []
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
        candidates.append(base / "mpv" / "mpv.exe")
    candidates.append(Path(__file__).resolve().parent.parent / "vendor" / "mpv" / "mpv.exe")
    for c in candidates:
        if c.exists():
            return str(c)
    return shutil.which("mpv")


def ascii_path(path: Path) -> Path:
    """Percorso senza lettere accentate per lo script di mpv (Lua apre i file con la codifica di Windows).

    Su Windows si usa il nome breve 8.3 della cartella; i nomi dei file li scegliamo noi e sono già semplici.
    """
    text = str(path)
    if text.isascii() or sys.platform != "win32":
        return path
    try:
        import ctypes

        folder = str(path.parent)
        buf = ctypes.create_unicode_buffer(1024)
        if ctypes.windll.kernel32.GetShortPathNameW(folder, buf, 1024) and buf.value.isascii():
            return Path(buf.value) / path.name
    except Exception:
        pass
    import tempfile

    return Path(tempfile.gettempdir()) / path.name


def finished(pos: float, dur: float) -> bool:
    if not dur or dur <= 0:
        return False
    return pos >= dur * FINISH_RATIO or (dur - pos < FINISH_REMAINING and pos > dur * 0.5)


class VideoPlayer:
    def __init__(self, db: Database, mpv_path: str | None = None, popen=subprocess.Popen,
                 poll_interval: float = 2.0, extra_args: list[str] | None = None):
        self.db = db
        self.mpv_path = mpv_path if mpv_path is not None else find_mpv()
        self.popen = popen
        self.poll_interval = poll_interval
        self.extra_args = extra_args or []
        self._proc = None
        self._lock = threading.Lock()

    def available(self) -> bool:
        return bool(self.mpv_path)

    def busy(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def _work_dir(self) -> Path:
        path = paths.data_dir() / "lettore"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def args(self, items: list[Item], start: float, countdown: bool, title: str, state: Path, playlist: Path) -> list[str]:
        assets = mpv_assets()
        args = [
            self.mpv_path,
            "--no-config",
            "--osc=no",
            "--osd-on-seek=no",
            "--osd-bar=no",
            "--no-input-default-bindings",
            f"--input-conf={assets / 'input.conf'}",
            f"--script={assets / 'cineteca.lua'}",
            f"--script-opts-append=cineteca-state={state}",
            f"--script-opts-append=cineteca-title={title}",
            f"--script-opts-append=cineteca-start={int(start)}",
            f"--script-opts-append=cineteca-countdown={'yes' if countdown else 'no'}",
            "--keep-open=always",
            "--force-window=yes",
            "--window-maximized=yes",
            "--autofit=90%x90%",
            "--alang=it,ita,italian,ita-IT",
            "--slang=it,ita,italian",
            "--hwdec=auto-safe",
            "--ytdl=no",
            "--save-position-on-quit=no",
            "--title=Cineteca",
            "--volume=100",
            f"--playlist={playlist}",
        ]
        if sys.platform == "win32":
            args.insert(1, "--vo=gpu")
        return args + self.extra_args

    def play(self, items: list[Item], start: float = 0, countdown: bool = False, title: str = "") -> None:
        if not items:
            raise ValueError("Niente da guardare")
        if not self.available():
            raise RuntimeError("Lettore non disponibile")
        with self._lock:
            if self.busy():
                log.info("Un film è già aperto: lo chiudo")
                self._proc.terminate()
                try:
                    self._proc.wait(5)
                except Exception:
                    self._proc.kill()
            work = self._work_dir()
            state = ascii_path(work / f"stato-{int(time.time() * 1000)}.json")
            playlist = work / "lista.m3u8"
            playlist.write_text("#EXTM3U\n" + "".join(f"{it.path}\n" for it in items), encoding="utf-8")
            for old in work.glob("stato-*.json"):
                old.unlink(missing_ok=True)
            args = self.args(items, start, countdown, title or items[0].titolo, state, playlist)
            flags = 0
            if sys.platform == "win32":
                flags = subprocess.CREATE_NO_WINDOW  # type: ignore[attr-defined]
            log.info("Apro nel lettore: %s (%s file, da %ss)", title or items[0].titolo, len(items), int(start))
            proc = self.popen(args, creationflags=flags) if sys.platform == "win32" else self.popen(args)
            self._proc = proc
            self._mark_opened(items[0].file_id)
            threading.Thread(target=self._watch, args=(proc, items, state), name="lettore", daemon=True).start()

    def _mark_opened(self, file_id: int) -> None:
        with self.db.write() as conn:
            conn.execute(
                "INSERT INTO visioni (file_id, volte, ordine, aggiornato_il)"
                " VALUES (?, 1, (SELECT COALESCE(MAX(ordine), 0) + 1 FROM visioni), strftime('%Y-%m-%d %H:%M:%f', 'now'))"
                " ON CONFLICT(file_id) DO UPDATE SET volte = volte + 1, ordine = excluded.ordine,"
                " aggiornato_il = excluded.aggiornato_il",
                (file_id,),
            )

    def _watch(self, proc, items: list[Item], state: Path) -> None:
        last_index = 0
        while proc.poll() is None:
            time.sleep(self.poll_interval)
            last_index = self._record(items, state, last_index)
        last_index = self._record(items, state, last_index, final=True)
        try:
            state.unlink(missing_ok=True)
        except OSError:
            pass
        log.info("Lettore chiuso")

    def _record(self, items: list[Item], state: Path, last_index: int, final: bool = False) -> int:
        try:
            data = json.loads(state.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return last_index
        index = int(data.get("index") or 0)
        if not 0 <= index < len(items):
            return last_index
        if index != last_index:
            # si è passati al file dopo: quello di prima è finito
            self.save(items[last_index].file_id, 0, None, True)
            self._mark_opened(items[index].file_id)
        pos = float(data.get("pos") or 0)
        dur = float(data.get("duration") or 0)
        done = bool(data.get("ended")) or bool(data.get("eof")) or finished(pos, dur)
        self.save(items[index].file_id, pos, dur, done)
        return index

    def save(self, file_id: int, pos: float, dur: float | None, done: bool) -> None:
        position = 0 if done or pos < MIN_RESUME else pos
        with self.db.write() as conn:
            conn.execute(
                "INSERT INTO visioni (file_id, posizione, durata, finito, ordine, aggiornato_il)"
                " VALUES (?, ?, ?, ?, (SELECT COALESCE(MAX(ordine), 0) + 1 FROM visioni), strftime('%Y-%m-%d %H:%M:%f', 'now'))"
                " ON CONFLICT(file_id) DO UPDATE SET posizione = excluded.posizione,"
                " durata = COALESCE(excluded.durata, durata),"
                # finito: sì se visto in fondo; no se lasciato a metà; invariato se aperto solo per pochi secondi
                " finito = CASE WHEN excluded.finito = 1 THEN 1 WHEN excluded.posizione > 0 THEN 0 ELSE finito END,"
                " ordine = excluded.ordine, aggiornato_il = excluded.aggiornato_il",
                (file_id, position, dur or None, int(done)),
            )

    def stop(self) -> None:
        if self.busy():
            self._proc.terminate()
