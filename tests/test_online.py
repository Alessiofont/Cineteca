import json

import pytest

from cineteca import catalog, secret
from cineteca.db import Database
from cineteca.enricher import Enricher
from cineteca.tmdb import TmdbClient
from cineteca.wikidata import WikidataClient, normalize, similarity

from .fake_online import FakeHttp


@pytest.fixture
def env(tmp_path):
    db = Database(tmp_path / "c.db")
    http = FakeHttp()
    enr = Enricher(db, wikidata=WikidataClient(http), tmdb_factory=lambda key: TmdbClient(key, http), http=http,
                   images_dir=tmp_path / "loc")
    with db.write() as conn:
        conn.execute("INSERT INTO dischi (id, chiave, tipo, etichetta, radice, collegato) VALUES (1, 'VOL:1', 'disco', 'WD Rosso', 'E:\\', 1)")
        conn.execute("INSERT INTO dischi (id, chiave, tipo, etichetta, radice, collegato) VALUES (2, 'VOL:2', 'disco', 'Seagate', 'F:\\', 0)")
    yield db, http, enr, tmp_path
    db.close()


def add_file(db, disco, path, cat="film", titolo=None, anno=None, serie=None, stagione=None, episodio=None,
             durata=None, altezza=None, dimensione=1000, parte=None):
    with db.write() as conn:
        return conn.execute(
            "INSERT INTO file (disco_id, percorso, nome, estensione, tipo, dimensione, modificato, categoria, titolo, anno,"
            " serie, stagione, episodio, durata, altezza, parte) VALUES (?, ?, ?, '.avi', 'video', ?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (disco, path, path.rsplit("/", 1)[-1], dimensione, cat, titolo, anno, serie, stagione, episodio, durata, altezza, parte),
        ).lastrowid


def test_normalizzazione():
    assert normalize("Il Buono, il brutto, il cattivo") == "buono il brutto il cattivo"
    assert similarity("La dolce vita", "La Dolce Vita") == 1.0
    assert similarity("Amici miei", "Amici miei - Atto II") > 0.5


def test_copie_unite_e_anno_decisivo(env):
    db, http, enr, tmp = env
    add_file(db, 1, "Film/La dolce vita 1960.avi", titolo="La dolce vita", anno=1960, durata=174 * 60, altezza=576)
    add_file(db, 2, "La.Dolce.Vita.mkv", titolo="La Dolce Vita", anno=None, altezza=1080, dimensione=5000)
    catalog.link_files(db)
    assert db.query("SELECT COUNT(*) FROM titoli")[0][0] == 2     # nomi provvisori diversi

    while enr.run_batch():
        pass
    titles = db.query("SELECT * FROM titoli")
    assert len(titles) == 1                                         # una sola scheda per le due copie
    t = titles[0]
    assert t["wikidata_id"] == "Q18407" and t["anno"] == 1960      # non il remake del 2025
    assert json.loads(t["regia"]) == ["Federico Fellini"]
    assert json.loads(t["attori"]) == ["Marcello Mastroianni", "Anita Ekberg"]
    assert json.loads(t["generi"]) == ["Drammatico"]
    assert t["trama"] == "La dolce vita è un film italiano." and t["trama_fonte"] == "wikipedia"
    assert t["locandina_fonte"] == "commons" and (tmp / "loc" / t["locandina"]).exists()

    films = catalog.films(db)
    assert len(films) == 1 and films[0]["n_dischi"] == 2 and films[0]["collegato"] is True
    detail = catalog.title_detail(db, t["id"])
    assert detail["copie"][0]["disco"] == "WD Rosso"               # la copia collegata viene prima
    assert detail["copie"][0]["collegato"] and not detail["copie"][1]["collegato"]

    # una terza copia con un nome già risolto va subito sulla scheda giusta, senza cercare
    calls = len(http.calls)
    add_file(db, 1, "Altro/La dolce vita (1960).mkv", titolo="La dolce vita", anno=1960)
    catalog.link_files(db)
    assert db.query("SELECT COUNT(*) FROM titoli")[0][0] == 1
    assert enr.run_batch() == 0 and len(http.calls) == calls


def test_non_trovato_e_serie(env):
    db, http, enr, tmp = env
    add_file(db, 1, "Filmino di casa.avi", titolo="Filmino di casa")
    add_file(db, 1, "Don Matteo/1x01.avi", cat="episodio", serie="Don Matteo", stagione=1, episodio=1)
    add_file(db, 1, "Don Matteo/1x02.avi", cat="episodio", serie="Don Matteo", stagione=1, episodio=2)
    add_file(db, 2, "Don Matteo/1x02 copia.avi", cat="episodio", serie="Don Matteo", stagione=1, episodio=2)
    catalog.link_files(db)
    while enr.run_batch():
        pass
    stati = {r["titolo"]: r["stato"] for r in db.query("SELECT titolo, stato FROM titoli")}
    assert stati == {"Filmino di casa": "non_trovato", "Don Matteo": "trovato"}

    serie = catalog.series(db)
    assert serie[0]["n_episodi"] == 2 and serie[0]["n_stagioni"] == 1
    stagioni = catalog.title_detail(db, serie[0]["id"])["stagioni"]
    assert [e["episodio"] for e in stagioni[0]["episodi"]] == [1, 2]
    assert stagioni[0]["episodi"][1]["copie"] == 2 and stagioni[0]["episodi"][1]["disco"] == "WD Rosso"


def test_senza_rete_riprova(env):
    db, http, enr, tmp = env
    for i, name in enumerate(["Il sorpasso", "La dolce vita", "Don Camillo"]):
        add_file(db, 1, f"f{i}.avi", titolo=name)
    catalog.link_files(db)
    http.offline = True
    enr.run_batch()
    assert {r["stato"] for r in db.query("SELECT stato FROM titoli")} == {"errore"}
    assert enr.status()["senza_rete"] is True
    # torna la rete: dopo la pausa si riprova
    http.offline = False
    enr.offline_until = 0
    with db.write() as conn:
        conn.execute("UPDATE titoli SET ultimo_tentativo = datetime('now', '-30 minutes')")
    while enr.run_batch():
        pass
    assert db.query("SELECT COUNT(*) FROM titoli WHERE stato = 'trovato'")[0][0] == 2


def test_correzione_a_mano(env):
    db, http, enr, tmp = env
    add_file(db, 1, "dolce vita.avi", titolo="dolce vita", anno=2025)
    catalog.link_files(db)
    while enr.run_batch():
        pass
    t = db.query("SELECT id, wikidata_id FROM titoli")[0]
    assert t["wikidata_id"] == "Q900001"                            # miglior ipotesi sbagliata

    alts = enr.alternatives(t["id"], "La dolce vita")
    assert {a["wikidata_id"] for a in alts} == {"Q18407", "Q900001"}
    new_id = enr.choose(t["id"], "Q18407")
    r = db.query("SELECT * FROM titoli WHERE id = ?", (new_id,))[0]
    assert r["wikidata_id"] == "Q18407" and r["corretto_a_mano"] == 1 and r["anno"] == 1960
    assert enr.run_batch() == 0                                       # corretta a mano: non si tocca più

    catalog.set_manual_title(db, new_id, "Le vacanze del nonno", 1975)
    r = db.query("SELECT * FROM titoli WHERE id = ?", (new_id,))[0]
    assert (r["titolo"], r["anno"], r["wikidata_id"], r["locandina"]) == ("Le vacanze del nonno", 1975, None, None)


def test_tmdb_facoltativo(env):
    db, http, enr, tmp = env
    add_file(db, 1, "La dolce vita 1960.avi", titolo="La dolce vita", anno=1960)
    catalog.link_files(db)
    while enr.run_batch():
        pass
    assert db.query("SELECT trama_fonte FROM titoli")[0][0] == "wikipedia"
    assert not any("themoviedb" in c for c in http.calls)              # senza chiave TMDB non si usa

    db.set_setting("chiave_tmdb", secret.protect("chiave-di-prova"))
    with db.write() as conn:
        conn.execute("UPDATE titoli SET tmdb_da_fare = 1")
    while enr.run_batch():
        pass
    t = db.query("SELECT * FROM titoli")[0]
    assert t["trama_fonte"] == "tmdb" and t["trama"].startswith("Marcello") and t["locandina_fonte"] == "tmdb"
    assert t["tmdb_id"] == 439


def test_segreto():
    stored = secret.protect("abc123")
    assert "abc123" not in stored
    assert secret.unprotect(stored) == "abc123"
    assert secret.unprotect("spazzatura") is None
