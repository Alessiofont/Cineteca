import json
import os
import shutil
import subprocess
import time

import pytest
from fastapi.testclient import TestClient

from cineteca import catalog
from cineteca.db import Database
from cineteca.server import create_app
from cineteca.updater import Updater
from cineteca.videoplayer import Item, VideoPlayer, finished

TOKEN = "t"


@pytest.fixture
def env(tmp_path):
    disk = tmp_path / "E"
    disk.mkdir()
    db = Database(tmp_path / "c.db")
    with db.write() as conn:
        conn.execute("INSERT INTO dischi (id, chiave, tipo, etichetta, radice, collegato) VALUES (1, 'VOL:1', 'disco', 'WD', ?, 1)", (str(disk),))
        conn.execute("INSERT INTO dischi (id, chiave, tipo, etichetta, radice, collegato) VALUES (2, 'VOL:2', 'disco', 'Seagate', 'Z:\\\\', 0)")
    fid = 0

    def add(disco, name, cat="film", **kw):
        nonlocal fid
        fid += 1
        if disco == 1:
            (disk / name).write_bytes(b"x")
        cols = {"titolo": None, "anno": None, "serie": None, "stagione": None, "episodio": None, "parte": None, **kw}
        with db.write() as conn:
            conn.execute(
                "INSERT INTO file (id, disco_id, percorso, nome, estensione, tipo, dimensione, modificato, categoria,"
                " titolo, anno, serie, stagione, episodio, parte) VALUES (?, ?, ?, ?, '.mkv', 'video', 1, 0, ?, ?, ?, ?, ?, ?, ?)",
                (fid, disco, name, name, cat, cols["titolo"], cols["anno"], cols["serie"], cols["stagione"], cols["episodio"], cols["parte"]),
            )
        return fid

    ids = {
        "dolce": add(1, "dolce.mkv", titolo="La dolce vita", anno=1960),
        "amici1": add(1, "amici1.mkv", titolo="Amici miei", parte=1),
        "amici2": add(1, "amici2.mkv", titolo="Amici miei", parte=2),
        "ep1": add(1, "dm1.mkv", "episodio", serie="Don Matteo", stagione=1, episodio=1),
        "ep2": add(1, "dm2.mkv", "episodio", serie="Don Matteo", stagione=1, episodio=2),
        "ep3": add(2, "dm3.mkv", "episodio", serie="Don Matteo", stagione=1, episodio=3),  # disco scollegato
        "ep4": add(1, "dm4.mkv", "episodio", serie="Don Matteo", stagione=2, episodio=1),
    }
    catalog.link_files(db)
    yield db, ids, tmp_path
    db.close()


class FakePlayer:
    def __init__(self):
        self.calls = []

    def available(self):
        return True

    def play(self, items, start=0, countdown=False, title=""):
        self.calls.append((items, start, countdown, title))


def test_regola_finito():
    assert finished(5400, 5800)          # oltre il 92%
    assert finished(5600, 5800)
    assert not finished(3000, 5800)
    assert not finished(10, 0)
    assert finished(1500, 1700)          # a meno di 4 minuti dalla fine, oltre metà


def test_liste_episodi_e_parti(env):
    db, ids, tmp = env
    items, countdown, title = catalog.play_items(db, ids["ep1"])
    assert countdown and title == "Don Matteo · Stagione 1, episodio 1"
    assert [i["file_id"] for i in items] == [ids["ep1"], ids["ep2"], ids["ep4"]]   # il 3 è su un disco scollegato
    items, countdown, _ = catalog.play_items(db, ids["amici1"])
    assert not countdown and [i["file_id"] for i in items] == [ids["amici1"], ids["amici2"]]
    items, _, _ = catalog.play_items(db, ids["amici2"])
    assert [i["file_id"] for i in items] == [ids["amici2"]]
    items, countdown, _ = catalog.play_items(db, ids["dolce"])
    assert len(items) == 1 and not countdown


def test_posizione_salvata_e_riprendi(env):
    db, ids, tmp = env
    player = VideoPlayer(db, mpv_path="mpv")
    items = [Item(ids["ep1"], "a", "ep1"), Item(ids["ep2"], "b", "ep2")]
    state = tmp / "stato.json"

    state.write_text(json.dumps({"index": 0, "pos": 600, "duration": 3000}))
    assert player._record(items, state, 0) == 0
    v = db.query("SELECT * FROM visioni WHERE file_id = ?", (ids["ep1"],))[0]
    assert (v["posizione"], v["finito"]) == (600, 0)

    # si passa all'episodio dopo: il primo è finito
    state.write_text(json.dumps({"index": 1, "pos": 100, "duration": 3000}))
    assert player._record(items, state, 0) == 1
    v1 = db.query("SELECT * FROM visioni WHERE file_id = ?", (ids["ep1"],))[0]
    v2 = db.query("SELECT * FROM visioni WHERE file_id = ?", (ids["ep2"],))[0]
    assert (v1["posizione"], v1["finito"]) == (0, 1)
    assert v2["posizione"] == 100

    # riaperto pochi secondi: resta «finito»
    player.save(ids["ep1"], 10, 3000, False)
    assert db.query("SELECT finito FROM visioni WHERE file_id = ?", (ids["ep1"],))[0][0] == 1
    # rivisto fino a metà: torna «a metà»
    player.save(ids["ep1"], 1200, 3000, False)
    assert db.query("SELECT finito, posizione FROM visioni WHERE file_id = ?", (ids["ep1"],))[0][:] == (0, 1200)

    cont = catalog.continue_watching(db)
    assert [c["file_id"] for c in cont] == [ids["ep1"]]    # una voce per serie: la più recente

    # stato rovinato: si ignora
    state.write_text("{rotto")
    assert player._record(items, state, 1) == 1


def test_api_guarda_con_il_lettore(env):
    db, ids, tmp = env
    fake = FakePlayer()
    app = create_app(db, Updater(current_build=0), TOKEN, web_dir=tmp, video_player=fake, opener=lambda p: None)
    with TestClient(app) as c:
        c.headers["X-Cineteca"] = TOKEN
        with db.write() as conn:
            conn.execute("INSERT INTO visioni (file_id, posizione, durata, ordine) VALUES (?, 4352, 10400, 1)", (ids["dolce"],))
        with db.write() as conn:
            conn.execute("UPDATE visioni SET ordine = 1")
        r = c.post(f"/api/file/{ids['dolce']}/apri").json()
        assert r == {"ok": True, "lettore": "cineteca", "da": 4352}
        assert c.post(f"/api/file/{ids['dolce']}/apri", json={"riprendi": False}).json()["da"] == 0
        r = c.post(f"/api/file/{ids['ep1']}/apri").json()
        items, start, countdown, title = fake.calls[-1]
        assert countdown and [i.file_id for i in items] == [ids["ep1"], ids["ep2"], ids["ep4"]]
        assert c.post(f"/api/file/{ids['ep3']}/apri").status_code == 409

        cont = c.get("/api/continua").json()["continua"]
        assert cont[0]["titolo"] == "La dolce vita" and cont[0]["posizione"] == 4352
        dolce = [f for f in c.get("/api/film").json()["film"] if f["titolo"] == "La dolce vita"][0]
        assert c.get(f"/api/titoli/{dolce['id']}").json()["riprendi"]["posizione"] == 4352


@pytest.mark.skipif(not shutil.which("mpv") or not os.environ.get("DISPLAY"), reason="serve mpv con uno schermo")
def test_mpv_vero(env):
    """Prova con mpv vero: apre un video, la barra salva la posizione, Esc chiude."""
    db, ids, tmp = env
    video = tmp / "prova.mkv"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=160x120:rate=5:duration=900",
                    "-c:v", "libx264", "-preset", "ultrafast", str(video)], check=True)
    player = VideoPlayer(db, poll_interval=0.5, extra_args=["--ao=null"])
    player.play([Item(ids["dolce"], str(video), "La dolce vita")], start=60, title="La dolce vita")
    deadline = time.time() + 15
    while time.time() < deadline:
        v = db.query("SELECT posizione FROM visioni WHERE file_id = ?", (ids["dolce"],))
        if v and v[0][0] >= 60:
            break
        time.sleep(0.3)
    assert player.busy()
    player.stop()
    time.sleep(1.5)
    v = db.query("SELECT posizione FROM visioni WHERE file_id = ?", (ids["dolce"],))[0][0]
    assert v >= 60, v


def test_dvd_in_pezzi(env):
    db, ids, tmp = env
    with db.write() as conn:
        for i, (name, cat) in enumerate([("VTS_02_1.VOB", "film"), ("VTS_02_2.VOB", "ignorato"), ("VTS_02_3.VOB", "ignorato"),
                                         ("VTS_01_1.VOB", "ignorato"), ("VTS_02_0.VOB", "ignorato")], start=100):
            conn.execute(
                "INSERT INTO file (id, disco_id, percorso, nome, estensione, tipo, dimensione, modificato, categoria, titolo, dvd)"
                " VALUES (?, 1, ?, ?, '.vob', 'video', 1, 0, ?, 'Il Padrino', 1)",
                (i, f"Il Padrino/VIDEO_TS/{name}", name, cat),
            )
    items, countdown, _ = catalog.play_items(db, 100)
    assert [i["file_id"] for i in items] == [100, 101, 102] and not countdown
