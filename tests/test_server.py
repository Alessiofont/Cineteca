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
