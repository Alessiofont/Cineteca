import pytest

from cineteca.classify import apply_duration, classify, clean_title, pick_dvd_main

MB = 1024 * 1024


@pytest.mark.parametrize(
    "stem, title, year, part",
    [
        ("Il.Buono.Il.Brutto.Il.Cattivo.1966.ITA.DVDRip", "Il Buono Il Brutto Il Cattivo", 1966, None),
        ("La dolce vita (1960)", "La dolce vita", 1960, None),
        ("Amici miei - Atto II CD2", "Amici miei - Atto II", None, 2),
        ("1917 (2019) 1080p", "1917", 2019, None),
        ("C era una volta il west [ITA] DivX", "C era una volta il west", None, None),
        ("01 - Il Gattopardo 1963", "Il Gattopardo", 1963, None),
        ("Don_Camillo_1952_ITA", "Don Camillo", 1952, None),
    ],
)
def test_titolo_pulito(stem, title, year, part):
    assert clean_title(stem) == (title, year, part)


@pytest.mark.parametrize(
    "path, size, cat",
    [
        ("Film/La dolce vita (1960).mkv", 2000 * MB, "film"),
        ("Telefono/VID_20190512_101010.mp4", 90 * MB, "ignorato"),
        ("20190512_101010.mp4", 90 * MB, "ignorato"),
        ("DSC_0012.MOV", 50 * MB, "ignorato"),
        ("Il.sorpasso.sample.mkv", 20 * MB, "ignorato"),
        ("piccolo.avi", 1 * MB, "ignorato"),
        ("Musica/Battisti/01 - Il mio canto libero.mp3", 8 * MB, "brano"),
        ("Ben Hur.iso", 7000 * MB, "film"),
    ],
)
def test_categorie(path, size, cat):
    assert classify(path, size).categoria == cat


def test_episodi():
    g = classify("Serie/Montalbano/Montalbano.S02E01.La.forma.dell.acqua.mkv", 1200 * MB)
    assert (g.categoria, g.serie, g.stagione, g.episodio, g.titolo) == ("episodio", "Montalbano", 2, 1, "La forma dell acqua")

    g = classify("Don Matteo/Don Matteo 3x05.avi", 350 * MB)
    assert (g.categoria, g.serie, g.stagione, g.episodio) == ("episodio", "Don Matteo", 3, 5)

    g = classify("Il commissario Montalbano/Stagione 1/Episodio 03.avi", 800 * MB)
    assert (g.categoria, g.serie, g.stagione, g.episodio) == ("episodio", "Il commissario Montalbano", 1, 3)


def test_film_numerati_non_sono_episodi():
    g = classify("Collezione/01 - Il Gattopardo 1963.avi", 1400 * MB)
    assert (g.categoria, g.titolo, g.anno) == ("film", "Il Gattopardo", 1963)


def test_nome_generico_usa_la_cartella():
    g = classify("Il Sorpasso (1962)/film.avi", 700 * MB)
    assert (g.titolo, g.anno) == ("Il Sorpasso", 1962)


def test_dvd():
    main = classify("Il Padrino/VIDEO_TS/VTS_01_1.VOB", 1000 * MB)
    assert (main.categoria, main.titolo, main.dvd) == ("film", "Il Padrino", True)
    assert classify("Il Padrino/VIDEO_TS/VTS_01_2.VOB", 1000 * MB).categoria == "ignorato"
    entries = [("VTS_01_1.VOB", 100), ("VTS_02_1.VOB", 1000), ("VTS_02_2.VOB", 1000), ("VTS_02_0.VOB", 1)]
    assert pick_dvd_main(entries) == 2


def test_regola_dei_40_minuti():
    assert apply_duration("film", 30 * 60, False)[0] == "ignorato"
    assert apply_duration("film", 95 * 60, False)[0] == "film"
    assert apply_duration("film", 20 * 60, True)[0] == "film"       # parte di DVD
    assert apply_duration("episodio", 25 * 60, False)[0] == "episodio"
    assert apply_duration("film", None, False)[0] == "film"        # durata sconosciuta: si tiene
