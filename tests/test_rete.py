"""Prove contro i servizi veri (Wikidata, Wikipedia, Commons).

Girano solo con CINETECA_PROVE_RETE=1 (in CI su GitHub, dove internet c'è).
"""

import os

import pytest

from cineteca.wikidata import WikidataClient

pytestmark = pytest.mark.skipif(os.environ.get("CINETECA_PROVE_RETE") != "1", reason="prove di rete spente")


@pytest.fixture(scope="module")
def wd():
    return WikidataClient()


@pytest.mark.parametrize(
    "title, year, director",
    [
        ("La dolce vita", 1960, "Federico Fellini"),
        ("Il buono il brutto il cattivo", 1966, "Sergio Leone"),
        ("Il sorpasso", 1962, "Dino Risi"),
        ("Ladri di biciclette", 1948, "Vittorio De Sica"),
    ],
)
def test_film_veri(wd, title, year, director):
    found = wd.search(title, "film", year)
    assert found, f"nessun risultato per {title}"
    best = found[0]
    assert best.anno == year, (best.titolo, best.anno)
    assert director in best.regia, best.regia
    assert best.attori and best.generi
    assert wd.summary(best), "trama da Wikipedia mancante"


def test_serie_vera(wd):
    found = wd.search("Don Matteo", "serie")
    assert found and "Don Matteo" in found[0].titolo


def test_locandina_commons(wd):
    found = wd.search("Metropolis", "film", 1927)
    best = found[0]
    url = wd.poster_url(best)
    assert url, "Metropolis (1927) dovrebbe avere un'immagine su Commons"
    data = wd.http.get(url)
    assert len(data) > 5000
