"""Database SQLite con migrazioni numerate.

Ogni file `migrations/NNN_nome.sql` viene applicato una volta sola, in ordine,
e registrato nella tabella `schema_migrazioni`.
"""

from __future__ import annotations

import logging
import re
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from . import paths

log = logging.getLogger(__name__)

_MIGRATION_RE = re.compile(r"^(\d{3})_[\w-]+\.sql$")
_lock = threading.Lock()


def connect(path: Path | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(path or paths.db_path(), timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA synchronous=NORMAL")
    return conn


def list_migrations(folder: Path | None = None) -> list[tuple[int, Path]]:
    folder = folder or paths.migrations_dir()
    found = []
    for item in sorted(folder.iterdir()):
        match = _MIGRATION_RE.match(item.name)
        if match:
            found.append((int(match.group(1)), item))
    numbers = [n for n, _ in found]
    if len(numbers) != len(set(numbers)):
        raise RuntimeError("Due migrazioni con lo stesso numero")
    return found


def migrate(conn: sqlite3.Connection, folder: Path | None = None) -> list[int]:
    """Applica le migrazioni mancanti e restituisce i numeri applicati."""
    with _lock:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrazioni ("
            " numero INTEGER PRIMARY KEY,"
            " nome TEXT NOT NULL,"
            " applicata_il TEXT NOT NULL DEFAULT (datetime('now'))"
            ")"
        )
        done = {row[0] for row in conn.execute("SELECT numero FROM schema_migrazioni")}
        applied = []
        for number, path in list_migrations(folder):
            if number in done:
                continue
            log.info("Applico la migrazione %s", path.name)
            sql = path.read_text(encoding="utf-8")
            try:
                conn.execute("BEGIN")
                for statement in _split_sql(sql):
                    conn.execute(statement)
                conn.execute(
                    "INSERT INTO schema_migrazioni (numero, nome) VALUES (?, ?)",
                    (number, path.name),
                )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
            applied.append(number)
        return applied


def _strip_comment(line: str) -> str:
    """Toglie un commento «-- …» a fine riga, ma non dentro le stringhe tra apici."""
    in_quote = False
    for i, ch in enumerate(line):
        if ch == "'":
            in_quote = not in_quote
        elif ch == "-" and not in_quote and line[i:i + 2] == "--":
            return line[:i]
    return line


def _split_sql(sql: str) -> list[str]:
    """Divide uno script in istruzioni (le migrazioni non usano trigger con ';' interni)."""
    lines = [_strip_comment(line) for line in sql.splitlines()]
    return [part.strip() for part in "\n".join(lines).split(";") if part.strip()]


class Database:
    """Accesso condiviso al database, sicuro fra thread."""

    def __init__(self, path: Path | None = None, migrations: Path | None = None):
        self.path = path or paths.db_path()
        self._conn = connect(self.path)
        self._write_lock = threading.Lock()
        migrate(self._conn, migrations)

    @contextmanager
    def write(self) -> Iterator[sqlite3.Connection]:
        with self._write_lock:
            try:
                yield self._conn
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise

    def query(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        with self._write_lock:
            return list(self._conn.execute(sql, params))

    def close(self) -> None:
        self._conn.close()

    # --- Impostazioni -------------------------------------------------------

    def get_setting(self, key: str, default: str | None = None) -> str | None:
        rows = self.query("SELECT valore FROM impostazioni WHERE chiave = ?", (key,))
        return rows[0]["valore"] if rows else default

    def set_setting(self, key: str, value: str) -> None:
        with self.write() as conn:
            conn.execute(
                "INSERT INTO impostazioni (chiave, valore) VALUES (?, ?)"
                " ON CONFLICT(chiave) DO UPDATE SET valore = excluded.valore,"
                " aggiornata_il = datetime('now')",
                (key, value),
            )
