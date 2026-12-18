import os
import shutil
import time

import pytest

from cineteca.db import Database
from cineteca.drives import FakeDrives
from cineteca.library import FolderError, Library, summary_text
from cineteca.mediainfo import MediaDetails

MB = 1024  # nelle prove i «MB» sono KB: su Windows (NTFS) i file non sono sparsi e riempirebbero il disco


@pytest.fixture(autouse=True)
def small_thresholds(monkeypatch):
    import cineteca.classify as cls

    monkeypatch.setattr(cls, "MIN_VIDEO_BYTES", 5 * MB)
    monkeypatch.setattr(cls, "MIN_AUDIO_BYTES", 50)
    monkeypatch.setattr(cls, "SAMPLE_MAX_BYTES", 300 * MB)


def make_file(path, size):
    """File sparso: grande per la scansione, senza occupare spazio."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        f.truncate(size)


@pytest.fixture
def env(tmp_path):
    drives = tmp_path / "dischi"
    disk = drives / "WD Rosso"
    make_file(disk / "Film" / "La dolce vita (1960).mkv", 900 * MB)
    make_file(disk / "Film" / "Il sorpasso 1962 ITA.avi", 700 * MB)
    make_file(disk / "Film" / "Amici miei CD1.avi", 700 * MB)
    make_file(disk / "Film" / "Amici miei CD2.avi", 700 * MB)
    make_file(disk / "Film" / "Corto.avi", 200 * MB)              # durata finta: 10 minuti
    make_file(disk / "Serie" / "Don Matteo" / "Don Matteo 1x01.avi", 350 * MB)
    make_file(disk / "Serie" / "Don Matteo" / "Don Matteo 1x02.avi", 350 * MB)
    make_file(disk / "Musica" / "Battisti" / "01 - Emozioni.mp3", 8 * MB)
    make_file(disk / "Telefono" / "VID_20190512_101010.mp4", 90 * MB)
    make_file(disk / "Il Padrino" / "VIDEO_TS" / "VTS_01_1.VOB", 50 * MB)   # extra
    make_file(disk / "Il Padrino" / "VIDEO_TS" / "VTS_02_1.VOB", 1000 * MB)  # film
    make_file(disk / "Il Padrino" / "VIDEO_TS" / "VTS_02_2.VOB", 1000 * MB)
    make_file(disk / "$RECYCLE.BIN" / "cancellato.avi", 700 * MB)
    make_file(disk / "documento.txt", 10)
    (disk / ".etichetta").write_text("WD Rosso 2TB", encoding="utf-8")

    db = Database(tmp_path / "c.db")
    notes = []

    def reader(path):
        if os.path.basename(path) == "Corto.avi":
            return MediaDetails(durata=600, larghezza=640, altezza=480, lingue_audio="it")
        return MediaDetails(durata=6000, larghezza=720, altezza=576, lingue_audio="it,en")

    lib = Library(db, provider=FakeDrives(drives), reader=reader, notify=notes.append, pace_sleep=0)
    yield lib, db, drives, disk, notes
    lib.stop()
    db.close()


def run_queue(lib):
    """Esegue a mano le letture in coda (senza thread)."""
    while lib._queue:
        disco_id = lib._queue.pop(0)
        lib.scan(disco_id, lib._connected[disco_id])


def cats(db):
    return {r["nome"]: (r["categoria"], r["motivo"]) for r in db.query("SELECT nome, categoria, motivo FROM file")}


def test_prima_lettura(env):
    lib, db, drives, disk, notes = env
    lib.detect()
    assert len(lib._queue) == 1
    run_queue(lib)

    c = cats(db)
    assert c["La dolce vita (1960).mkv"][0] == "film"
    assert c["Corto.avi"] == ("ignorato", "video breve (meno di 40 minuti)")
    assert c["Don Matteo 1x01.avi"][0] == "episodio"
    assert c["01 - Emozioni.mp3"][0] == "brano"
    assert c["VID_20190512_101010.mp4"][0] == "ignorato"
    assert c["VTS_01_1.VOB"] == ("ignorato", "contenuto extra del DVD")
    assert c["VTS_02_1.VOB"][0] == "film"
    assert "cancellato.avi" not in c and "documento.txt" not in c

    d = lib.disks()[0]
    assert d["nome_visibile"] == "WD Rosso 2TB"
    assert d["collegato"] == 1 and d["esito_scansione"] == "completa"
    # 5 film (dolce vita, sorpasso, amici miei contato una volta, padrino) ...
    assert (d["n_film"], d["n_episodi"], d["n_serie"], d["n_brani"]) == (4, 2, 1, 1)
    assert notes == ["WD Rosso 2TB: 4 film, 2 episodi e 1 brano nuovi"]

    durata = db.query("SELECT durata, larghezza FROM file WHERE nome = 'La dolce vita (1960).mkv'")[0]
    assert durata["durata"] == 6000 and durata["larghezza"] == 720


def test_lettura_incrementale(env):
    lib, db, drives, disk, notes = env
    lib.detect()
    run_queue(lib)
    first_ids = {r["nome"]: r["id"] for r in db.query("SELECT id, nome FROM file")}

    make_file(disk / "Film" / "Nuovo film 1970.mkv", 800 * MB)
    (disk / "Film" / "Il sorpasso 1962 ITA.avi").unlink()
    notes.clear()
    progress_esito = lib.scan(lib.disks()[0]["id"], lib._connected[lib.disks()[0]["id"]])
    assert progress_esito == "completa"

    after = {r["nome"]: r["id"] for r in db.query("SELECT id, nome FROM file")}
    assert "Nuovo film 1970.mkv" in after
    assert "Il sorpasso 1962 ITA.avi" not in after
    assert after["La dolce vita (1960).mkv"] == first_ids["La dolce vita (1960).mkv"]  # non riletto
    assert notes == ["WD Rosso 2TB: 1 film nuovo"]
    last = db.query("SELECT nuovi, rimossi FROM scansioni ORDER BY id DESC LIMIT 1")[0]
    assert (last["nuovi"], last["rimossi"]) == (1, 1)


def test_disco_staccato_tiene_il_catalogo(env):
    lib, db, drives, disk, notes = env
    lib.detect()
    run_queue(lib)
    n = db.query("SELECT COUNT(*) FROM file")[0][0]

    shutil.move(str(disk), str(drives.parent / "staccato"))
    lib.detect()
    d = lib.disks()[0]
    assert d["collegato"] == 0
    assert db.query("SELECT COUNT(*) FROM file")[0][0] == n

    # ricollegato (anche con un'altra «lettera»): stesso disco, nessun doppione
    shutil.move(str(drives.parent / "staccato"), str(disk))
    lib.detect()
    assert lib.disks()[0]["collegato"] == 1
    assert len(lib.disks()) == 1
    assert lib._queue == [d["id"]]


def test_lettura_interrotta_riprende(env):
    lib, db, drives, disk, notes = env
    lib.detect()
    disco_id = lib._queue.pop(0)
    lib._cancel.set()
    # la lettura parte con _cancel azzerato: simulo il distacco a metà con un lettore che stacca il disco
    calls = {"n": 0}

    def unplug_reader(path):
        calls["n"] += 1
        if calls["n"] == 2:
            lib._cancel.set()
        return MediaDetails(durata=6000)

    lib.reader = unplug_reader
    assert lib.scan(disco_id, lib._connected[disco_id]) == "interrotta"
    assert lib.disks()[0]["esito_scansione"] == "interrotta"
    da_leggere = db.query("SELECT COUNT(*) FROM file WHERE dettagli_letti = 0 AND tipo = 'video'")[0][0]
    assert da_leggere > 0

    assert lib.scan(disco_id, lib._connected[disco_id]) == "completa"
    assert db.query("SELECT COUNT(*) FROM file WHERE dettagli_letti = 0 AND tipo = 'video'")[0][0] == 0


def test_ripasso_orario(env):
    lib, db, drives, disk, notes = env
    lib.detect()
    run_queue(lib)
    lib.detect()
    assert lib._queue == []  # letto da poco
    with db.write() as conn:
        conn.execute("UPDATE dischi SET ultima_scansione = datetime('now', '-61 minutes')")
    lib.detect()
    assert len(lib._queue) == 1


def test_cartelle_a_mano(env, tmp_path):
    lib, db, drives, disk, notes = env
    lib.detect()
    run_queue(lib)
    video = tmp_path / "Utente" / "Video"
    make_file(video / "Il Gattopardo 1963.avi", 1400 * MB)

    disco_id = lib.add_folder(str(video))
    run_queue(lib)
    d = [x for x in lib.disks() if x["id"] == disco_id][0]
    assert d["tipo"] == "cartella" and d["nome_visibile"] == "Video" and d["n_film"] == 1

    with pytest.raises(FolderError):
        lib.add_folder(str(video))                       # doppione
    with pytest.raises(FolderError):
        lib.add_folder(str(video / "inesistente"))
    with pytest.raises(FolderError):
        lib.add_folder(str(disk / "Film"))               # già dentro un disco letto da solo
    with pytest.raises(FolderError):
        lib.add_folder(str(tmp_path / "Utente"))         # contiene una cartella già aggiunta

    lib.remove_folder(disco_id)
    assert all(x["id"] != disco_id for x in lib.disks())
    with pytest.raises(FolderError):
        lib.remove_folder(lib.disks()[0]["id"])          # i dischi non si tolgono


def test_rinomina_e_file(env):
    lib, db, drives, disk, notes = env
    lib.detect()
    run_queue(lib)
    disco_id = lib.disks()[0]["id"]
    lib.rename(disco_id, "  Disco western  ")
    assert lib.disks()[0]["nome_visibile"] == "Disco western"
    lib.rename(disco_id, "")
    assert lib.disks()[0]["nome_visibile"] == "WD Rosso 2TB"

    res = lib.files(disco_id, categoria="episodio")
    assert res["totale"] == 2 and res["file"][0]["serie"] == "Don Matteo"
    assert lib.files(disco_id, q="dolce")["totale"] == 1
    assert lib.summary()["film"] == 4


def test_thread_veri(env):
    lib, db, drives, disk, notes = env
    lib.poll_interval = 0.1
    lib.start()
    deadline = time.time() + 10
    while time.time() < deadline and not notes:
        time.sleep(0.05)
    assert notes, "la lettura automatica non è partita"
    assert lib.status()["in_corso"] is None


def test_testo_notifica():
    assert summary_text(1, 0, 0) == "1 film nuovo"
    assert summary_text(0, 1, 0) == "1 episodio nuovo"
    assert summary_text(23, 0, 4) == "23 film e 4 brani nuovi"
    assert summary_text(0, 0, 0) == ""


def test_nessuna_doppia_lettura(env):
    lib, db, drives, disk, notes = env
    lib.poll_interval = 0.05
    lib.start()
    deadline = time.time() + 10
    while time.time() < deadline and not notes:
        time.sleep(0.05)
    time.sleep(0.5)  # altri giri del monitor dopo la lettura
    lib.stop()
    letture = db.query("SELECT COUNT(*) FROM scansioni")[0][0]
    assert letture == 1
