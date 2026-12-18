"""Copertine degli album, in sottofondo.

Ordine di ricerca per ogni album:
  1. un'immagine nella cartella del brano (folder.jpg, cover.jpg, front.jpg, AlbumArt…), se il disco è collegato;
  2. l'immagine dentro un brano (ID3, FLAC, MP4), se il disco è collegato;
  3. online: MusicBrainz (release group, punteggio ≥ 90 e titolo simile) + Cover Art Archive.
MusicBrainz chiede al massimo 1 richiesta al secondo e uno User-Agent con un contatto: si rispettano.
Se il disco non è collegato e online non si trova, l'album resta da cercare finché non si collega il disco.
"""

from __future__ import annotations

import io
import logging
import os
import re
import threading
import time
from pathlib import Path

from . import audiotags, music, paths
from .catalog import file_path
from .db import Database
from .net import HttpClient, NetError, NotFound
from .wikidata import similarity

log = logging.getLogger(__name__)

MB_API = "https://musicbrainz.org/ws/2/release-group/"
CAA = "https://coverartarchive.org/release-group/{mbid}/front-500"
FOLDER_NAMES = re.compile(r"^(folder|cover|front|copertina|albumart.*|album|frontcover)\.(jpe?g|png|webp|bmp)$", re.IGNORECASE)
RETRY_MINUTES = 30
OFFLINE_PAUSE = 300


def covers_dir() -> Path:
    path = paths.cache_dir() / "copertine"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _lucene(text: str) -> str:
    return re.sub(r'([+\-&|!(){}\[\]^"~*?:\\/])', r"\\\1", text)


class MusicBrainz:
    def __init__(self, http: HttpClient | None = None):
        self.http = http or HttpClient(pause=1.1)

    def find_release_group(self, title: str, artist: str | None) -> str | None:
        query = f'releasegroup:"{_lucene(title)}"'
        if artist and artist != audiotags.VARIOUS:
            query += f' AND artist:"{_lucene(artist)}"'
        data = self.http.get_json(MB_API, {"query": query, "fmt": "json", "limit": "5"})
        for rg in data.get("release-groups", []):
            if int(rg.get("score", 0)) < 90:
                continue
            if similarity(rg.get("title"), title) < 0.8:
                continue
            if artist and artist != audiotags.VARIOUS:
                credit = " ".join(c.get("name", "") + c.get("joinphrase", "") for c in rg.get("artist-credit", []))
                if similarity(credit, artist) < 0.6:
                    continue
            return rg.get("id")
        return None

    def cover(self, mbid: str) -> bytes | None:
        try:
            return self.http.get(CAA.format(mbid=mbid))
        except NotFound:
            return None


def save_image(raw: bytes, target: Path, size: int = 500) -> bool:
    try:
        from PIL import Image

        img = Image.open(io.BytesIO(raw)).convert("RGB")
        if max(img.size) > size:
            img.thumbnail((size, size), Image.LANCZOS)
        tmp = target.with_suffix(".tmp")
        img.save(tmp, "JPEG", quality=85)
        tmp.replace(target)
        return True
    except Exception:
        return False


class CoverWorker:
    def __init__(self, db: Database, mb: MusicBrainz | None = None, images_dir: Path | None = None,
                 poll_interval: float = 10.0, online: bool = True):
        self.db = db
        self.mb = mb or MusicBrainz()
        self.images_dir = images_dir
        self.poll_interval = poll_interval
        self.online = online
        self._wake = threading.Event()
        self._stop = threading.Event()
        self.offline_until = 0.0
        self._net_errors = 0
        self.current: str | None = None

    def folder(self) -> Path:
        path = self.images_dir or covers_dir()
        path.mkdir(parents=True, exist_ok=True)
        return path

    def start(self) -> None:
        threading.Thread(target=self._loop, name="musica", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()

    def wake(self) -> None:
        self._wake.set()

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                music.link_audio(self.db)
                while not self._stop.is_set() and self.run_batch():
                    pass
            except Exception:
                log.exception("Errore nella ricerca delle copertine")
            self._wake.wait(self.poll_interval)
            self._wake.clear()

    def pending(self, limit: int = 20) -> list:
        return self.db.query(
            "SELECT * FROM album WHERE stato_copertina = 'da_cercare'"
            " OR (stato_copertina = 'errore' AND (ultimo_tentativo IS NULL OR ultimo_tentativo < datetime('now', ?)))"
            " ORDER BY id LIMIT ?",
            (f"-{RETRY_MINUTES} minutes", limit),
        )

    def run_batch(self) -> int:
        done = 0
        for row in self.pending():
            if self._stop.is_set():
                break
            self.current = row["titolo"]
            try:
                outcome = self.process(row)
            finally:
                self.current = None
            if outcome == "attesa":
                continue   # né disco né internet: si riprova più tardi, senza contarlo come fatto
            done += 1
        return done

    def _local_files(self, album_id: int) -> list[str]:
        rows = self.db.query(
            "SELECT f.percorso, d.radice, d.percorso AS disco_percorso, d.tipo AS disco_tipo FROM file f"
            " JOIN dischi d ON d.id = f.disco_id WHERE f.album_id = ? AND d.collegato = 1 ORDER BY f.traccia",
            (album_id,),
        )
        out = []
        for r in rows:
            p = file_path(r)
            if p and os.path.exists(p):
                out.append(p)
        return out

    def _set(self, album_id: int, stato: str, copertina: str | None = None, fonte: str | None = None, mbid: str | None = None):
        with self.db.write() as conn:
            conn.execute(
                "UPDATE album SET stato_copertina = ?, copertina = COALESCE(?, copertina), copertina_fonte = COALESCE(?, copertina_fonte),"
                " mbid = COALESCE(?, mbid), tentativi = tentativi + 1, ultimo_tentativo = datetime('now') WHERE id = ?",
                (stato, copertina, fonte, mbid, album_id),
            )

    def process(self, row) -> str:
        album_id = row["id"]
        name = f"album-{album_id}.jpg"
        target = self.folder() / name
        files = self._local_files(album_id)

        # 1. immagine nella cartella
        for folder in dict.fromkeys(os.path.dirname(p) for p in files):
            try:
                candidates = [e for e in os.scandir(folder) if e.is_file() and FOLDER_NAMES.match(e.name)]
            except OSError:
                continue
            candidates.sort(key=lambda e: (not e.name.lower().startswith(("folder", "cover", "front")), -e.stat().st_size))
            for entry in candidates:
                try:
                    with open(entry.path, "rb") as f:
                        raw = f.read(20 * 1024 * 1024)
                except OSError:
                    continue
                if save_image(raw, target):
                    self._set(album_id, "trovata", name, "cartella")
                    return "trovata"

        # 2. immagine dentro un brano
        for p in files[:5]:
            raw = audiotags.picture(p)
            if raw and save_image(raw, target):
                self._set(album_id, "trovata", name, "file")
                return "trovata"

        # 3. online
        if not self.online or row["titolo"] == music.NO_ALBUM:
            # senza ricerca online: si aspetta il disco (se manca) oppure resta la copertina generata
            self._set(album_id, "non_trovata" if files else "senza_disco")
            return "non_trovata"
        if time.monotonic() < self.offline_until:
            return "attesa"
        try:
            mbid = self.mb.find_release_group(row["titolo"], row["artista"])
            raw = self.mb.cover(mbid) if mbid else None
            self._net_errors = 0
        except NetError as exc:
            self._net_errors += 1
            log.info("Copertina online non riuscita per «%s»: %s", row["titolo"], exc)
            if self._net_errors >= 3:
                self.offline_until = time.monotonic() + OFFLINE_PAUSE
                self._net_errors = 0
            self._set(album_id, "errore")
            return "errore"
        if raw and save_image(raw, target):
            self._set(album_id, "trovata", name, "online", mbid)
            return "trovata"
        # non trovata online: se il disco non è collegato si riprova quando arriva
        self._set(album_id, "non_trovata" if files else "senza_disco", mbid=mbid)
        return "non_trovata"

    def on_disk_connected(self) -> None:
        """Un disco è stato letto: gli album rimasti senza copertina perché il disco mancava si riprovano."""
        with self.db.write() as conn:
            conn.execute("UPDATE album SET stato_copertina = 'da_cercare' WHERE stato_copertina = 'senza_disco'")
        self.wake()

    def status(self) -> dict:
        s = music.summary(self.db)
        return {"da_cercare": s["copertine_da_cercare"], "in_corso": self.current,
                "senza_rete": time.monotonic() < self.offline_until}
