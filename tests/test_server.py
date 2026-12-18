import pytest
from fastapi.testclient import TestClient

from cineteca.db import Database
from cineteca.server import create_app
from cineteca.updater import Updater

TOKEN = "gettone-di-prova"


@pytest.fixture
def client(tmp_path):
    web = tmp_path / "web"
    (web / "assets").mkdir(parents=True)
    (web / "index.html").write_text("<html>Cineteca</html>", encoding="utf-8")
    (web / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
    db = Database(tmp_path / "c.db")
    updater = Updater(current_build=0, fetch=lambda url: b"{}")
    app = create_app(db, updater, TOKEN, web_dir=web)
    with TestClient(app) as c:
        c.headers["X-Cineteca"] = TOKEN
        yield c
    db.close()


def test_senza_gettone_rifiutato(client):
    r = client.get("/api/info", headers={"X-Cineteca": "sbagliato"})
    assert r.status_code == 403


def test_host_estraneo_rifiutato(client):
    r = client.get("/api/info", headers={"Host": "evil.example:80"})
    assert r.status_code == 403


def test_info(client):
    data = client.get("/api/info").json()
    assert data["nome"] == "Cineteca"
    assert data["versione_completa"].endswith("+0")


def test_impostazioni(client):
    data = client.get("/api/impostazioni").json()
    assert data["dimensione_testo"] == 20
    assert data["apri_finestra_all_avvio"] is True
    assert data["avvio_disponibile"] is False

    data = client.put("/api/impostazioni", json={"dimensione_testo": 24, "apri_finestra_all_avvio": False}).json()
    assert data["dimensione_testo"] == 24
    assert data["apri_finestra_all_avvio"] is False

    assert client.put("/api/impostazioni", json={"dimensione_testo": 99}).status_code == 422
    # fuori da Windows installato l'avvio automatico non si può cambiare
    assert client.put("/api/impostazioni", json={"avvio_con_windows": True}).status_code == 409


def test_aggiornamenti_stato(client):
    data = client.get("/api/aggiornamenti").json()
    assert data["stato"] == "inattivo"
    assert data["versione_in_uso"].endswith("+0")


def test_interfaccia_servita(client):
    assert "Cineteca" in client.get("/").text
    assert "Cineteca" in client.get("/qualsiasi/percorso").text
    assert client.get("/assets/app.js").status_code == 200
    # niente uscita dalla cartella dell'interfaccia
    r = client.get("/..%2F..%2Fetc%2Fpasswd")
    assert "root:" not in r.text


@pytest.fixture
def lib_client(tmp_path, monkeypatch):
    import cineteca.classify as cls
    from cineteca.drives import FakeDrives

    monkeypatch.setattr(cls, "MIN_VIDEO_BYTES", 1024)
    from cineteca.library import Library
    from cineteca.mediainfo import MediaDetails

    disk = tmp_path / "dischi" / "Seagate"
    disk.mkdir(parents=True)
    for name in ("Il sorpasso 1962.avi", "La grande guerra 1959.mkv"):
        with open(disk / name, "wb") as f:
            f.truncate(700 * 1024)
    db = Database(tmp_path / "c.db")
    library = Library(db, provider=FakeDrives(tmp_path / "dischi"), reader=lambda p: MediaDetails(durata=6000), pace_sleep=0)
    library.detect()
    while library._queue:
        i = library._queue.pop(0)
        library.scan(i, library._connected[i])
    picked = {"path": str(tmp_path)}
    app = create_app(db, Updater(current_build=0), TOKEN, web_dir=tmp_path, library=library,
                     pick_folder=lambda: picked["path"])
    with TestClient(app) as c:
        c.headers["X-Cineteca"] = TOKEN
        c.picked = picked
        c.tmp = tmp_path
        yield c
    db.close()


def test_api_dischi_e_file(lib_client):
    data = lib_client.get("/api/dischi").json()
    disk = data["dischi"][0]
    assert disk["nome_visibile"] == "Seagate" and disk["n_film"] == 2
    assert "chiave" not in disk
    assert data["lettura"]["in_corso"] is None

    files = lib_client.get(f"/api/dischi/{disk['id']}/file", params={"categoria": "film"}).json()
    assert files["totale"] == 2
    assert lib_client.get(f"/api/dischi/{disk['id']}/file", params={"categoria": "x"}).status_code == 422
    assert lib_client.get("/api/dischi/999/file").status_code == 404

    assert lib_client.patch(f"/api/dischi/{disk['id']}", json={"nome": "Disco commedie"}).status_code == 200
    assert lib_client.get("/api/dischi").json()["dischi"][0]["nome_visibile"] == "Disco commedie"
    assert lib_client.get("/api/riepilogo").json()["film"] == 2


def test_api_cartelle(lib_client):
    folder = lib_client.tmp / "Video"
    folder.mkdir()
    r = lib_client.post("/api/cartelle", json={"percorso": str(folder)})
    assert r.status_code == 201
    assert lib_client.post("/api/cartelle", json={"percorso": str(folder)}).status_code == 422
    assert "non esiste" in lib_client.post("/api/cartelle", json={"percorso": "/non/esiste"}).json()["detail"]

    other = lib_client.tmp / "Altro"
    other.mkdir()
    lib_client.picked["path"] = str(other)
    assert "id" in lib_client.post("/api/cartelle/scegli").json()
    lib_client.picked["path"] = None
    assert lib_client.post("/api/cartelle/scegli").json() == {"annullato": True}

    assert lib_client.delete(f"/api/cartelle/{r.json()['id']}").status_code == 200
    seagate = [d for d in lib_client.get("/api/dischi").json()["dischi"] if d["tipo"] != "cartella"][0]
    assert lib_client.delete(f"/api/cartelle/{seagate['id']}").status_code == 422


@pytest.fixture
def m2_client(tmp_path):
    from cineteca import catalog
    from cineteca.enricher import Enricher
    from cineteca.tmdb import TmdbClient
    from cineteca.wikidata import WikidataClient

    from .fake_online import FakeHttp

    disk = tmp_path / "E"
    (disk / "Film").mkdir(parents=True)
    (disk / "Film" / "La dolce vita 1960.avi").write_bytes(b"x")
    db = Database(tmp_path / "c.db")
    with db.write() as conn:
        conn.execute("INSERT INTO dischi (id, chiave, tipo, etichetta, radice, collegato) VALUES (1, 'VOL:1', 'disco', 'WD', ?, 1)", (str(disk),))
        conn.execute("INSERT INTO dischi (id, chiave, tipo, etichetta, radice, collegato) VALUES (2, 'VOL:2', 'disco', 'Seagate', 'Z:\\\\', 0)")
        conn.execute("INSERT INTO file (id, disco_id, percorso, nome, estensione, tipo, dimensione, modificato, categoria, titolo, anno)"
                     " VALUES (1, 1, 'Film/La dolce vita 1960.avi', 'La dolce vita 1960.avi', '.avi', 'video', 1, 0, 'film', 'La dolce vita', 1960)")
        conn.execute("INSERT INTO file (id, disco_id, percorso, nome, estensione, tipo, dimensione, modificato, categoria, titolo, anno)"
                     " VALUES (2, 2, 'Il sorpasso.avi', 'Il sorpasso.avi', '.avi', 'video', 1, 0, 'film', 'Il sorpasso', 1962)")
    http = FakeHttp()
    enr = Enricher(db, wikidata=WikidataClient(http), tmdb_factory=lambda k: TmdbClient(k, http), http=http, images_dir=tmp_path / "loc")
    catalog.link_files(db)
    while enr.run_batch():
        pass
    opened = []
    app = create_app(db, Updater(current_build=0), TOKEN, web_dir=tmp_path, enricher=enr,
                     opener=opened.append, reveal=opened.append, tmdb_check=lambda k: k == "buona")
    with TestClient(app) as c:
        c.headers["X-Cineteca"] = TOKEN
        c.opened = opened
        c.db = db
        yield c
    db.close()


def test_api_film_e_scheda(m2_client):
    data = m2_client.get("/api/film").json()
    titles = [f["titolo"] for f in data["film"]]
    assert titles == ["Il sorpasso", "La dolce vita"]
    assert "da_cercare" in data["ricerca"]
    dolce = [f for f in data["film"] if f["titolo"] == "La dolce vita"][0]
    assert dolce["collegato"] is True and dolce["locandina"].startswith("/img/locandine/")
    assert m2_client.get("/api/film", params={"q": "Mastroianni"}).json()["film"][0]["titolo"] in titles
    assert [f["titolo"] for f in m2_client.get("/api/film", params={"ordine": "anno"}).json()["film"]] == ["La dolce vita", "Il sorpasso"]

    detail = m2_client.get(f"/api/titoli/{dolce['id']}").json()
    assert detail["regia"] == ["Federico Fellini"] and detail["copie"][0]["file_id"] == 1
    assert m2_client.get("/api/titoli/999").status_code == 404

    poster = m2_client.get(dolce["locandina"])
    assert poster.status_code == 200 and poster.headers["content-type"] == "image/jpeg"
    assert m2_client.get("/img/locandine/..%2Fc.db").status_code == 404


def test_api_guarda(m2_client):
    assert m2_client.post("/api/file/1/apri").json()["ok"] is True
    assert m2_client.opened and m2_client.opened[0].endswith("La dolce vita 1960.avi")
    r = m2_client.post("/api/file/2/apri")
    assert r.status_code == 409 and r.json()["detail"]["disco"] == "Seagate"
    assert m2_client.post("/api/file/99/apri").status_code == 404


def test_api_correzione(m2_client):
    dolce = [f for f in m2_client.get("/api/film").json()["film"] if f["titolo"] == "La dolce vita"][0]
    alts = m2_client.get(f"/api/titoli/{dolce['id']}/alternative", params={"q": "La dolce vita"}).json()["alternative"]
    assert {a["wikidata_id"] for a in alts} == {"Q18407", "Q900001"}
    new = m2_client.post(f"/api/titoli/{dolce['id']}/scegli", json={"wikidata_id": "Q900001"}).json()
    assert m2_client.get(f"/api/titoli/{new['id']}").json()["anno"] == 2025
    assert m2_client.post(f"/api/titoli/{new['id']}/scegli", json={"wikidata_id": "nonvalido"}).status_code == 422
    m2_client.post(f"/api/titoli/{new['id']}/nome", json={"titolo": "Vacanze", "anno": 1970})
    assert m2_client.get(f"/api/titoli/{new['id']}").json()["titolo"] == "Vacanze"


def test_api_chiave_tmdb(m2_client):
    assert m2_client.put("/api/impostazioni", json={"chiave_tmdb": "cattiva"}).status_code == 422
    data = m2_client.put("/api/impostazioni", json={"chiave_tmdb": "buona"}).json()
    assert data["tmdb_configurata"] is True and "chiave_tmdb" not in data
    stored = m2_client.db.get_setting("chiave_tmdb")
    assert "buona" not in stored
    assert m2_client.db.query("SELECT COUNT(*) FROM titoli WHERE tmdb_da_fare = 1")[0][0] == 2
    assert m2_client.put("/api/impostazioni", json={"chiave_tmdb": ""}).json()["tmdb_configurata"] is False


def test_api_musica_e_streaming(tmp_path, monkeypatch):
    import shutil
    from pathlib import Path

    import cineteca.classify as cls
    import mutagen
    from cineteca import music
    from cineteca.drives import FakeDrives
    from cineteca.library import Library

    monkeypatch.setattr(cls, "MIN_AUDIO_BYTES", 100)
    data = Path(__file__).parent / "data"
    album = tmp_path / "dischi" / "Musica" / "Mina" / "Studio Uno"
    album.mkdir(parents=True)
    shutil.copy(data / "silenzio.mp3", album / "01 - Se telefonando.mp3")
    shutil.copy(data / "silenzio.mp3", album / "02 - Brano.wma")  # formato che la finestra non riproduce
    f = mutagen.File(album / "01 - Se telefonando.mp3", easy=True)
    if f.tags is None:
        f.add_tags()
    f["artist"], f["album"], f["title"] = "Mina", "Studio Uno", "Se telefonando"
    f.save()
    db = Database(tmp_path / "c.db")
    lib = Library(db, provider=FakeDrives(tmp_path / "dischi"), reader=lambda p: None, pace_sleep=0)
    lib.detect()
    while lib._queue:
        i = lib._queue.pop(0)
        lib.scan(i, lib._connected[i])
    music.link_audio(db)
    app = create_app(db, Updater(current_build=0), TOKEN, web_dir=tmp_path)
    with TestClient(app) as c:
        c.headers["X-Cineteca"] = TOKEN
        albums = c.get("/api/musica/album").json()["album"]
        assert [a["titolo"] for a in albums] == ["Studio Uno"]
        detail = c.get(f"/api/musica/album/{albums[0]['id']}").json()
        tracks = {t["titolo"]: t for t in detail["brani"]}
        assert tracks["Se telefonando"]["riproducibile"] and not tracks["Brano"]["riproducibile"]
        fid = tracks["Se telefonando"]["file_id"]

        assert c.get(f"/media/brani/{fid}").status_code == 403                       # senza gettone
        r = c.get(f"/media/brani/{fid}", params={"t": TOKEN})
        assert r.status_code == 200 and r.headers["content-type"] == "audio/mpeg"
        part = c.get(f"/media/brani/{fid}", params={"t": TOKEN}, headers={"Range": "bytes=0-99"})
        assert part.status_code == 206 and len(part.content) == 100                 # salto nel brano

        artisti = c.get("/api/musica/artisti").json()["artisti"]
        assert artisti[0]["nome"] == "Mina"
        assert c.get(f"/api/musica/artisti/{artisti[0]['chiave']}").json()["album"][0]["titolo"] == "Studio Uno"
        assert len(c.get(f"/api/musica/artisti/{artisti[0]['chiave']}/brani").json()["brani"]) == 2
        assert c.get("/api/musica/artisti/nessuno").status_code == 404

        with db.write() as conn:
            conn.execute("UPDATE dischi SET collegato = 0")
        r = c.get(f"/media/brani/{fid}", params={"t": TOKEN})
        assert r.status_code == 409 and r.json()["detail"]["disco"] == "Musica"
    db.close()


def test_benvenuto(client):
    assert client.get("/api/impostazioni").json()["benvenuto_visto"] is False
    assert client.put("/api/impostazioni", json={"benvenuto_visto": True}).json()["benvenuto_visto"] is True
