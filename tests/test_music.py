import io
import shutil
from pathlib import Path

import pytest

from cineteca import audiotags, music
from cineteca.covers import CoverWorker
from cineteca.db import Database
from cineteca.drives import FakeDrives
from cineteca.library import Library

DATA = Path(__file__).parent / "data"


def jpeg(color=(200, 30, 30), size=(300, 300)):
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, "JPEG")
    return buf.getvalue()


def put(dest: Path, src: str, **tags):
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(DATA / src, dest)
    if tags:
        import mutagen

        f = mutagen.File(dest, easy=True)
        if f.tags is None:
            f.add_tags()
        for k, v in tags.items():
            f[k] = str(v)
        f.save()
    return dest


def embed_picture(path: Path):
    from mutagen.flac import FLAC, Picture

    f = FLAC(path)
    pic = Picture()
    pic.type = 3
    pic.mime = "image/jpeg"
    pic.data = jpeg((30, 30, 200))
    f.add_picture(pic)
    f.save()


@pytest.fixture(autouse=True)
def small_audio(monkeypatch):
    import cineteca.classify as cls

    monkeypatch.setattr(cls, "MIN_AUDIO_BYTES", 100)


class FakeMB:
    def __init__(self):
        self.calls = []

    def find_release_group(self, title, artist):
        self.calls.append((title, artist))
        return "rg-1" if title == "Emozioni" else None

    def cover(self, mbid):
        return jpeg((10, 200, 10))


@pytest.fixture
def env(tmp_path):
    drives = tmp_path / "dischi"
    d1 = drives / "Disco musica"
    alb = d1 / "Musica" / "Lucio Battisti" / "1972 - Il mio canto libero"
    put(alb / "01 - Il mio canto libero.mp3", "silenzio.mp3", artist="Lucio Battisti", album="Il mio canto libero",
        title="Il mio canto libero", tracknumber="1/8", date="1972", genre="Pop")
    put(alb / "02 - Vento nel vento.mp3", "silenzio.mp3", artist="Lucio Battisti", album="Il mio canto libero",
        title="Vento nel vento", tracknumber="2/8", date="1972", genre="Pop")
    (alb / "folder.jpg").write_bytes(jpeg())
    # raccolta senza «artista dell'album»
    put(d1 / "Raccolte" / "Sanremo 1965" / "01.mp3", "silenzio.mp3", artist="Bobby Solo", album="Sanremo 1965", title="Se piangi, se ridi", tracknumber="1")
    put(d1 / "Raccolte" / "Sanremo 1965" / "02.mp3", "silenzio.mp3", artist="Gigliola Cinquetti", album="Sanremo 1965", title="Ho bisogno di vederti", tracknumber="2")
    # senza tag: tutto dalle cartelle
    put(d1 / "Musica" / "Mina" / "Studio Uno" / "03 - Se telefonando.mp3", "silenzio.mp3")
    # FLAC con la copertina dentro
    flac = put(d1 / "Musica" / "Fabrizio De André" / "Creuza de mä" / "01 Creuza de mä.flac", "silenzio.flac",
               artist="Fabrizio De André", album="Crêuza de mä", title="Crêuza de mä", tracknumber="1", genre="Folk")
    embed_picture(flac)
    # senza copertina sul disco: cercata online
    put(d1 / "Musica" / "Lucio Battisti" / "Emozioni" / "01 Emozioni.m4a", "silenzio.m4a",
        artist="Lucio Battisti", album="Emozioni", title="Emozioni", tracknumber="1")
    # copia dello stesso album su una chiavetta
    d2 = drives / "chiavetta"
    put(d2 / "Battisti" / "01 - Il mio canto libero.m4a", "silenzio.m4a", artist="Lucio Battisti",
        album="Il mio canto libero", title="Il mio canto libero", tracknumber="1")

    db = Database(tmp_path / "c.db")
    lib = Library(db, provider=FakeDrives(drives), reader=lambda p: None, pace_sleep=0)
    lib.detect()
    while lib._queue:
        i = lib._queue.pop(0)
        lib.scan(i, lib._connected[i])
    mb = FakeMB()
    worker = CoverWorker(db, mb=mb, images_dir=tmp_path / "cop")
    music.link_audio(db)
    yield db, worker, mb, tmp_path
    db.close()


def test_tag_e_album(env):
    db, worker, mb, tmp = env
    albums = {(a["titolo"], a["artista"]): a for a in music.albums(db)}
    assert set(albums) == {
        ("Il mio canto libero", "Lucio Battisti"), ("Emozioni", "Lucio Battisti"), ("Sanremo 1965", "Artisti vari"),
        ("Studio Uno", "Mina"), ("Crêuza de mä", "Fabrizio De André"),
    }
    canto = albums[("Il mio canto libero", "Lucio Battisti")]
    assert canto["anno"] == 1972 and canto["genere"] == "Pop" and canto["n_brani"] == 2   # la copia non raddoppia
    assert albums[("Sanremo 1965", "Artisti vari")]["raccolta"] is True

    detail = music.album_detail(db, canto["id"])
    assert [t["titolo"] for t in detail["brani"]] == ["Il mio canto libero", "Vento nel vento"]
    assert detail["brani"][0]["durata"] > 1 and detail["brani"][0]["riproducibile"]
    assert set(detail["dischi"]) <= {"Disco musica", "chiavetta"}

    mina = music.album_detail(db, albums[("Studio Uno", "Mina")]["id"])
    assert mina["brani"][0]["titolo"] == "Se telefonando" and mina["brani"][0]["traccia"] == 3


def test_artisti_e_generi(env):
    db, worker, mb, tmp = env
    names = {a["nome"]: a for a in music.artists(db)}
    assert names["Lucio Battisti"]["n_album"] == 2
    assert "Bobby Solo" in names and "Artisti vari" not in names
    bobby = music.artist_detail(db, names["Bobby Solo"]["chiave"])
    assert bobby["album"] == [] and bobby["altri_brani"][0]["album"] == "Sanremo 1965"
    assert len(music.artist_tracks(db, names["Lucio Battisti"]["chiave"])) == 3
    assert {g["genere"] for g in music.genres(db)} == {"Pop", "Folk"}
    assert [a["titolo"] for a in music.albums(db, genere="Folk")] == ["Crêuza de mä"]
    assert {a["titolo"] for a in music.albums(db, q="telefonando")} == {"Studio Uno"}


def test_copertine(env):
    db, worker, mb, tmp = env
    while worker.run_batch():
        pass
    stato = {r["titolo"]: (r["stato_copertina"], r["copertina_fonte"]) for r in db.query("SELECT * FROM album")}
    assert stato["Il mio canto libero"] == ("trovata", "cartella")
    assert stato["Crêuza de mä"] == ("trovata", "file")
    assert stato["Emozioni"] == ("trovata", "online")
    assert stato["Studio Uno"] == ("non_trovata", None)
    assert ("Sanremo 1965", "Artisti vari") in mb.calls
    for r in db.query("SELECT copertina FROM album WHERE copertina IS NOT NULL"):
        assert (tmp / "cop" / r["copertina"]).stat().st_size > 0


def test_tag_dal_percorso():
    t = audiotags.from_path("Musica/Lucio Battisti/(1972) Il mio canto libero/CD2/03 - Vento nel vento.mp3")
    assert (t.artista_album, t.album, t.anno, t.disco_num, t.traccia, t.titolo) == (
        "Lucio Battisti", "Il mio canto libero", 1972, 2, 3, "Vento nel vento")
    t = audiotags.from_path("Mina - Studio Uno/05 Se telefonando.mp3")
    assert (t.artista_album, t.album, t.traccia, t.titolo) == ("Mina", "Studio Uno", 5, "Se telefonando")
    t = audiotags.from_path("Domenico Modugno - Volare.mp3")
    assert (t.artista, t.titolo) == ("Domenico Modugno", "Volare")


def test_generi_puliti():
    assert audiotags.clean_genre("Soundtrack") == "Colonna sonora"
    assert audiotags.clean_genre("pop; rock") == "Pop"
    assert audiotags.clean_genre("(13)") is None
    assert audiotags.clean_genre("canzone napoletana") == "Canzone napoletana"


def test_una_sola_cartella_e_l_artista():
    t = audiotags.from_path("Musica/Lucio Battisti/01 - Emozioni.mp3")
    assert (t.artista_album, t.album, t.titolo) == ("Lucio Battisti", None, "Emozioni")


def test_anno_e_genere_anche_se_la_copia_povera_arriva_prima(env):
    db, worker, mb, tmp = env
    with db.write() as conn:
        conn.execute("UPDATE file SET album_id = NULL")
        conn.execute("DELETE FROM album")
    # collego prima solo la copia della chiavetta (senza anno né genere), poi il resto
    chiavetta = db.query("SELECT id FROM dischi WHERE etichetta = 'chiavetta'")[0][0]
    with db.write() as conn:
        conn.execute("UPDATE file SET dettagli_letti = -1 WHERE disco_id != ?", (chiavetta,))
    music.link_audio(db)
    with db.write() as conn:
        conn.execute("UPDATE file SET dettagli_letti = 1 WHERE dettagli_letti = -1")
    music.link_audio(db)
    canto = [a for a in music.albums(db) if a["titolo"] == "Il mio canto libero"][0]
    assert (canto["anno"], canto["genere"]) == (1972, "Pop")
