import pytest

from cineteca import db as dbmod
from cineteca.db import Database


def test_migrazioni_applicate_una_volta(tmp_path):
    database = Database(tmp_path / "c.db")
    rows = database.query("SELECT numero FROM schema_migrazioni")
    numbers = [r["numero"] for r in rows]
    assert numbers == list(range(1, len(numbers) + 1)) and len(numbers) >= 3
    database.close()

    again = Database(tmp_path / "c.db")
    assert len(again.query("SELECT numero FROM schema_migrazioni")) == len(numbers)
    again.close()


def test_impostazioni_predefinite_e_modifica(tmp_path):
    database = Database(tmp_path / "c.db")
    assert database.get_setting("apri_finestra_all_avvio") == "1"
    assert database.get_setting("dimensione_testo") == "20"
    database.set_setting("dimensione_testo", "24")
    assert database.get_setting("dimensione_testo") == "24"
    assert database.get_setting("inesistente", "x") == "x"


def test_wal_attivo(tmp_path):
    database = Database(tmp_path / "c.db")
    assert database.query("PRAGMA journal_mode")[0][0] == "wal"


def test_migrazione_nuova_e_errore_annullato(tmp_path):
    folder = tmp_path / "mig"
    folder.mkdir()
    (folder / "001_a.sql").write_text("CREATE TABLE a (x INTEGER);", encoding="utf-8")
    conn = dbmod.connect(tmp_path / "m.db")
    assert dbmod.migrate(conn, folder) == [1]

    (folder / "002_b.sql").write_text("CREATE TABLE b (x INTEGER);\nINSERT INTO nessuna VALUES (1);", encoding="utf-8")
    with pytest.raises(Exception):
        dbmod.migrate(conn, folder)
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "b" not in tables  # la migrazione fallita non lascia tracce

    (folder / "002_b.sql").write_text("CREATE TABLE b (x INTEGER);", encoding="utf-8")
    assert dbmod.migrate(conn, folder) == [2]


def test_numeri_doppi_rifiutati(tmp_path):
    folder = tmp_path / "mig"
    folder.mkdir()
    (folder / "001_a.sql").write_text("SELECT 1;", encoding="utf-8")
    (folder / "001_b.sql").write_text("SELECT 1;", encoding="utf-8")
    with pytest.raises(RuntimeError):
        dbmod.list_migrations(folder)
