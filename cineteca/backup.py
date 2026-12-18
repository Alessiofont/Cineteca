"""Copia di sicurezza del database, una al giorno, tenute le ultime 7.

Le copie stanno in %LOCALAPPDATA%\\Cineteca\\copie\\cineteca-AAAA-MM-GG.db e si fanno con l'API di backup
di SQLite (copia coerente anche mentre l'app lavora). Per ripristinare: chiudere Cineteca («Esci»),
sostituire cineteca.db con una copia e riaprire.
"""

from __future__ import annotations

import logging
import sqlite3
import threading
from datetime import date
from pathlib import Path

from . import paths
from .db import Database

log = logging.getLogger(__name__)

KEEP = 7
FIRST_DELAY = 120      # secondi dopo l'avvio
CHECK_EVERY = 3600     # ogni ora si controlla se serve la copia del giorno


def backups_dir() -> Path:
    path = paths.data_dir() / "copie"
    path.mkdir(parents=True, exist_ok=True)
    return path


def list_backups(folder: Path | None = None) -> list[Path]:
    folder = folder or backups_dir()
    return sorted(folder.glob("cineteca-????-??-??.db"))


def make_backup(db: Database, folder: Path | None = None, today: date | None = None, keep: int = KEEP) -> Path | None:
    """Fa la copia del giorno se manca. Restituisce il file creato (None se c'era già)."""
    folder = folder or backups_dir()
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"cineteca-{(today or date.today()).isoformat()}.db"
    if target.exists():
        return None
    tmp = target.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    dst = sqlite3.connect(tmp)
    try:
        with db._write_lock:  # nessuna scrittura a metà durante la copia
            db._conn.backup(dst)
    finally:
        dst.close()
    tmp.replace(target)
    for old in list_backups(folder)[:-keep]:
        old.unlink(missing_ok=True)
    log.info("Copia di sicurezza del database: %s", target.name)
    return target


class BackupWorker:
    def __init__(self, db: Database):
        self.db = db
        self._stop = threading.Event()

    def start(self) -> None:
        threading.Thread(target=self._loop, name="copie", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        if self._stop.wait(FIRST_DELAY):
            return
        while not self._stop.is_set():
            try:
                make_backup(self.db)
            except Exception:
                log.exception("Copia di sicurezza non riuscita")
            if self._stop.wait(CHECK_EVERY):
                return

    @staticmethod
    def last() -> str | None:
        found = list_backups()
        return found[-1].stem.replace("cineteca-", "") if found else None
