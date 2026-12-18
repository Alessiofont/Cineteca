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
