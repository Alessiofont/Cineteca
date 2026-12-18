import sqlite3
from datetime import date, timedelta

from cineteca.backup import list_backups, make_backup
from cineteca.db import Database


def test_copie_giornaliere(tmp_path):
    db = Database(tmp_path / "c.db")
    db.set_setting("prova", "1")
    folder = tmp_path / "copie"
    first = make_backup(db, folder, date(2026, 12, 1))
    assert first and first.exists()
    assert make_backup(db, folder, date(2026, 12, 1)) is None        # una sola al giorno
    conn = sqlite3.connect(first)   # «with» non chiude il file, e su Windows resterebbe bloccato
    try:
        assert conn.execute("SELECT valore FROM impostazioni WHERE chiave = 'prova'").fetchone()[0] == "1"
    finally:
        conn.close()
    for i in range(1, 10):
        make_backup(db, folder, date(2026, 12, 1) + timedelta(days=i))
    names = [p.name for p in list_backups(folder)]
    assert len(names) == 7 and names[-1] == "cineteca-2026-12-10.db" and names[0] == "cineteca-2026-12-04.db"
    db.close()
