"""Rete finta che risponde come Wikidata, Wikipedia, Commons e TMDB (per le prove)."""

from __future__ import annotations

import io
import json
import urllib.parse

from cineteca.net import NetError, NotFound

FILMS = {
    # qid: (label_it, label_en, anno, durata_min, generi, regia, attori, poster, itwiki, tipo)
    "Q18407": ("La dolce vita", "La Dolce Vita", 1960, 174, ["Q130232"], ["Q7371"], ["Q104049", "Q230604"], "La dolce vita poster.jpg", "La dolce vita", "Q11424"),
    "Q900001": ("La dolce vita", "La dolce vita (remake)", 2025, 100, ["Q130232"], [], [], None, None, "Q11424"),
    "Q215523": ("Il sorpasso", "Il Sorpasso", 1962, 105, ["Q157443"], ["Q53004"], ["Q104049"], None, "Il sorpasso", "Q11424"),
    "Q15400": ("Don Matteo", "Don Matteo", 2000, None, [], [], [], None, "Don Matteo", "Q5398426"),
}
NAMES = {
    "Q130232": "film drammatico", "Q157443": "commedia", "Q7371": "Federico Fellini",
    "Q53004": "Dino Risi", "Q104049": "Marcello Mastroianni", "Q230604": "Anita Ekberg",
}
SEARCH = {
    "la dolce vita": ["Q900001", "Q18407"],
    "il sorpasso": ["Q215523"],
    "don matteo": ["Q15400"],
    "dolce vita": ["Q18407", "Q900001"],
}


def png_bytes(w=600, h=900):
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (w, h), (120, 40, 30)).save(buf, "PNG")
    return buf.getvalue()


def entity(qid):
    lit, len_, year, dur, genres, directors, cast, poster, itwiki, kind = FILMS[qid]

    def item_claims(ids):
        return [{"mainsnak": {"snaktype": "value", "datavalue": {"value": {"id": i}}}, "rank": "normal"} for i in ids]

    claims = {
        "P31": item_claims([kind]),
        "P577": [{"mainsnak": {"snaktype": "value", "datavalue": {"value": {"time": f"+{year}-02-05T00:00:00Z"}}}, "rank": "normal"}],
        "P136": item_claims(genres),
        "P57": item_claims(directors),
        "P161": item_claims(cast),
    }
    if dur:
        claims["P2047"] = [{"mainsnak": {"snaktype": "value", "datavalue": {"value": {"amount": f"+{dur}", "unit": "http://www.wikidata.org/entity/Q7727"}}}, "rank": "normal"}]
    if poster:
        claims["P3383"] = [{"mainsnak": {"snaktype": "value", "datavalue": {"value": poster}}, "rank": "normal"}]
    if qid == "Q18407":
        claims["P4947"] = [{"mainsnak": {"snaktype": "value", "datavalue": {"value": "439"}}, "rank": "normal"}]
    return {
        "id": qid,
        "labels": {"it": {"value": lit}, "en": {"value": len_}},
        "descriptions": {"it": {"value": f"film del {year}"}},
        "aliases": {},
        "claims": claims,
        "sitelinks": {"itwiki": {"title": itwiki}} if itwiki else {},
    }


class FakeHttp:
    def __init__(self):
        self.calls = []
        self.offline = False

    def _check(self, url):
        self.calls.append(url)
        if self.offline:
            raise NetError("rete assente")

    def get_json(self, url, params=None, headers=None):
        self._check(url)
        params = params or {}
        if "wikidata.org" in url:
            if params.get("list") == "search":
                text = params["srsearch"].split(" haswbstatement")[0].lower()
                return {"query": {"search": [{"title": q} for q in SEARCH.get(text, [])]}}
            if params.get("action") == "wbsearchentities":
                return {"search": []}
            if params.get("action") == "wbgetentities":
                ids = params["ids"].split("|")
                if params.get("props") == "labels":
                    return {"entities": {i: {"labels": {"it": {"value": NAMES[i]}}} for i in ids if i in NAMES}}
                return {"entities": {i: entity(i) if i in FILMS else {"missing": ""} for i in ids}}
        if "wikipedia.org/api/rest_v1/page/summary/" in url:
            title = urllib.parse.unquote(url.rsplit("/", 1)[1]).replace("_", " ")
            if title in ("La dolce vita", "Il sorpasso"):
                return {"extract": f"{title} è un film italiano."}
            raise NotFound(url)
        if "themoviedb.org" in url:
            if "/movie/439" in url:
                return {"id": 439, "title": "La dolce vita", "overview": "Marcello, giornalista a Roma…",
                        "poster_path": "/abc.jpg", "genres": [{"name": "Dramma"}], "runtime": 174}
            if "/search/movie" in url:
                return {"results": [{"id": 439}]} if "dolce" in params.get("query", "").lower() else {"results": []}
            raise NotFound(url)
        raise NotFound(url)

    def get(self, url, params=None, headers=None):
        self._check(url)
        if "commons.wikimedia.org" in url or "image.tmdb.org" in url:
            return png_bytes()
        raise NotFound(url)


def json_dumps(x):
    return json.dumps(x)
