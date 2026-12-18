"""Ricerca di film e serie su Wikidata, trama da Wikipedia, locandina da Wikimedia Commons.

Nessuna chiave necessaria. Le richieste sono una alla volta, con uno User-Agent che identifica l'app.

- Ricerca: API di ricerca di Wikidata filtrata per tipo (`haswbstatement:P31=...`).
- Dettagli: `wbgetentities` dei candidati (etichette, alias, dichiarazioni, collegamenti a Wikipedia),
  poi un secondo `wbgetentities` per i nomi di generi, registi e attori.
- Trama: riassunto della voce di Wikipedia in italiano (in inglese se manca).
- Locandina: proprietà P3383 («locandina») o P18 («immagine») su Commons.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from .net import HttpClient, NotFound

log = logging.getLogger(__name__)

API = "https://www.wikidata.org/w/api.php"
WIKI_SUMMARY = "https://{lang}.wikipedia.org/api/rest_v1/page/summary/{title}"
COMMONS_FILE = "https://commons.wikimedia.org/wiki/Special:FilePath/{name}"

FILM_TYPES = ["Q11424", "Q24869", "Q506240", "Q202866", "Q93204", "Q130232", "Q1054574"]
SERIES_TYPES = ["Q5398426", "Q1259759", "Q526877", "Q581714", "Q15416"]

P_INSTANCE = "P31"
P_TITLE = "P1476"
P_DATE = "P577"
P_DURATION = "P2047"
P_GENRE = "P136"
P_DIRECTOR = "P57"
P_CAST = "P161"
P_POSTER = "P3383"
P_IMAGE = "P18"
P_TMDB_MOVIE = "P4947"
P_TMDB_TV = "P4983"
P_IMDB = "P345"
P_START = "P580"
MAX_CAST = 10


@dataclass
class Candidate:
    wikidata_id: str
    titolo: str
    titolo_originale: str | None = None
    anno: int | None = None
    descrizione: str | None = None
    alias: list[str] = field(default_factory=list)
    durata_min: int | None = None
    generi: list[str] = field(default_factory=list)
    regia: list[str] = field(default_factory=list)
    attori: list[str] = field(default_factory=list)
    tmdb_id: int | None = None
    imdb_id: str | None = None
    immagine: str | None = None          # nome del file su Commons
    wiki_it: str | None = None
    wiki_en: str | None = None
    punteggio: float = 0.0

    def to_public(self) -> dict:
        return {
            "wikidata_id": self.wikidata_id,
            "titolo": self.titolo,
            "titolo_originale": self.titolo_originale,
            "anno": self.anno,
            "descrizione": self.descrizione,
            "regia": self.regia[:2],
            "punteggio": round(self.punteggio, 3),
        }


def normalize(text: str | None) -> str:
    if not text:
        return ""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.lower().replace("&", " e ")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    text = re.sub(r"^(il|lo|la|i|gli|le|l|the|a|an|un|uno|una) ", "", text.strip())
    return re.sub(r"\s+", " ", text).strip()


def similarity(a: str | None, b: str | None) -> float:
    na, nb = normalize(a), normalize(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    ratio = SequenceMatcher(None, na, nb).ratio()
    # «Amici miei» contro «Amici miei - Atto II»: buono ma non perfetto
    if na in nb or nb in na:
        ratio = max(ratio, 0.75 * min(len(na), len(nb)) / max(len(na), len(nb)) + 0.2)
    return ratio


def score(candidate: Candidate, title: str, year: int | None, duration_min: float | None) -> float:
    names = [candidate.titolo, candidate.titolo_originale, *candidate.alias]
    sim = max((similarity(title, n) for n in names if n), default=0.0)
    s = sim
    if year and candidate.anno:
        diff = abs(year - candidate.anno)
        s += 0.3 if diff == 0 else 0.15 if diff == 1 else -0.25
    elif year and not candidate.anno:
        s -= 0.05
    # spareggio: a parità di titolo vince l'opera più nota (con una voce su Wikipedia)
    s += (0.06 if candidate.wiki_it else 0.0) + (0.03 if candidate.wiki_en else 0.0)
    if duration_min and candidate.durata_min:
        delta = abs(duration_min - candidate.durata_min)
        s += 0.1 if delta <= 12 else -0.1 if delta > 40 else 0.0
    return s


class WikidataClient:
    def __init__(self, http: HttpClient | None = None):
        self.http = http or HttpClient(pause=0.2)

    # --- ricerca ---------------------------------------------------------------

    def search_ids(self, title: str, kind: str, limit: int = 7) -> list[str]:
        types = FILM_TYPES if kind == "film" else SERIES_TYPES
        filt = "|".join(f"{P_INSTANCE}={q}" for q in types)
        data = self.http.get_json(API, {
            "action": "query", "list": "search", "format": "json", "formatversion": "2",
            "srsearch": f"{title} haswbstatement:{filt}", "srlimit": str(limit), "srnamespace": "0",
        })
        ids = [hit["title"] for hit in data.get("query", {}).get("search", []) if re.fullmatch(r"Q\d+", hit.get("title", ""))]
        if not ids:
            # ripiego: ricerca per etichetta, filtrata dopo sul tipo
            data = self.http.get_json(API, {
                "action": "wbsearchentities", "format": "json", "language": "it", "uselang": "it",
                "type": "item", "limit": str(limit), "search": title,
            })
            ids = [hit["id"] for hit in data.get("search", [])]
        return ids[:limit]

    def search(self, title: str, kind: str, year: int | None = None, duration_min: float | None = None,
               limit: int = 7) -> list[Candidate]:
        ids = self.search_ids(title, kind, limit)
        if not ids:
            return []
        candidates = self.entities(ids, kind)
        for c in candidates:
            c.punteggio = score(c, title, year, duration_min)
        candidates.sort(key=lambda c: c.punteggio, reverse=True)
        return candidates

    # --- dettagli -----------------------------------------------------------------

    def entities(self, ids: list[str], kind: str | None = None) -> list[Candidate]:
        data = self.http.get_json(API, {
            "action": "wbgetentities", "format": "json", "ids": "|".join(ids),
            "props": "labels|aliases|descriptions|claims|sitelinks", "languages": "it|en",
            "sitefilter": "itwiki|enwiki",
        })
        entities = data.get("entities", {})
        out: list[Candidate] = []
        refs: set[str] = set()
        raw: list[tuple[Candidate, dict]] = []
        for qid in ids:
            ent = entities.get(qid)
            if not ent or "missing" in ent:
                continue
            claims = ent.get("claims", {})
            if kind:
                wanted = FILM_TYPES if kind == "film" else SERIES_TYPES
                types = {_item(c) for c in claims.get(P_INSTANCE, [])}
                if not types & set(wanted):
                    continue
            labels = ent.get("labels", {})
            label = (labels.get("it") or labels.get("en") or {}).get("value") or qid
            descr = ent.get("descriptions", {})
            aliases = [a["value"] for lang in ("it", "en") for a in ent.get("aliases", {}).get(lang, [])]
            if labels.get("en") and labels.get("it"):
                aliases.append(labels["en"]["value"])
            c = Candidate(
                wikidata_id=qid,
                titolo=label,
                titolo_originale=_monolingual(claims.get(P_TITLE)),
                anno=_year(claims.get(P_DATE)) or _year(claims.get(P_START)),
                descrizione=(descr.get("it") or descr.get("en") or {}).get("value"),
                alias=aliases[:12],
                durata_min=_duration_min(claims.get(P_DURATION)),
                tmdb_id=_int(_string(claims.get(P_TMDB_TV if kind == "serie" else P_TMDB_MOVIE))),
                imdb_id=_string(claims.get(P_IMDB)),
                immagine=_string(claims.get(P_POSTER)) or _string(claims.get(P_IMAGE)),
                wiki_it=ent.get("sitelinks", {}).get("itwiki", {}).get("title"),
                wiki_en=ent.get("sitelinks", {}).get("enwiki", {}).get("title"),
            )
            genres = [_item(x) for x in claims.get(P_GENRE, [])][:6]
            directors = [_item(x) for x in claims.get(P_DIRECTOR, [])][:3]
            cast = [_item(x) for x in claims.get(P_CAST, [])][:MAX_CAST]
            refs.update(x for x in genres + directors + cast if x)
            raw.append((c, {"generi": genres, "regia": directors, "attori": cast}))
        names = self.labels(sorted(refs)) if refs else {}
        for c, groups in raw:
            c.generi = _dedupe(_cap(names.get(q)) for q in groups["generi"] if names.get(q))
            c.regia = [names[q] for q in groups["regia"] if names.get(q)]
            c.attori = [names[q] for q in groups["attori"] if names.get(q)]
            out.append(c)
        return out

    def labels(self, ids: list[str]) -> dict[str, str]:
        result: dict[str, str] = {}
        for i in range(0, len(ids), 50):
            chunk = ids[i:i + 50]
            data = self.http.get_json(API, {
                "action": "wbgetentities", "format": "json", "ids": "|".join(chunk),
                "props": "labels", "languages": "it|en",
            })
            for qid, ent in data.get("entities", {}).items():
                labels = ent.get("labels", {})
                value = (labels.get("it") or labels.get("en") or {}).get("value")
                if value:
                    result[qid] = value
        return result

    def details(self, qid: str, kind: str | None = None) -> Candidate | None:
        found = self.entities([qid], kind)
        return found[0] if found else None

    # --- trama e locandina ---------------------------------------------------------

    def summary(self, candidate: Candidate) -> str | None:
        for lang, title in (("it", candidate.wiki_it), ("en", candidate.wiki_en)):
            if not title:
                continue
            try:
                data = self.http.get_json(WIKI_SUMMARY.format(lang=lang, title=_wiki_path(title)))
            except NotFound:
                continue
            text = (data.get("extract") or "").strip()
            if text:
                return text
        return None

    def poster_url(self, candidate: Candidate, width: int = 500) -> str | None:
        if not candidate.immagine:
            return None
        name = candidate.immagine.replace(" ", "_")
        return COMMONS_FILE.format(name=_quote(name)) + f"?width={width}"


# --- lettura delle dichiarazioni di Wikidata -------------------------------------------

def _value(claims: list | None):
    if not claims:
        return None
    best = sorted(claims, key=lambda c: c.get("rank") != "preferred")
    for c in best:
        snak = c.get("mainsnak", {})
        if snak.get("snaktype") == "value":
            return snak.get("datavalue", {}).get("value")
    return None


def _item(claim: dict) -> str | None:
    snak = claim.get("mainsnak", {})
    value = snak.get("datavalue", {}).get("value")
    if isinstance(value, dict):
        return value.get("id")
    return None


def _string(claims: list | None) -> str | None:
    v = _value(claims)
    return v if isinstance(v, str) else None


def _monolingual(claims: list | None) -> str | None:
    v = _value(claims)
    return v.get("text") if isinstance(v, dict) else None


def _year(claims: list | None) -> int | None:
    years = []
    for c in claims or []:
        v = c.get("mainsnak", {}).get("datavalue", {}).get("value")
        if isinstance(v, dict) and isinstance(v.get("time"), str):
            m = re.match(r"[+-](\d{4})", v["time"])
            if m:
                years.append(int(m.group(1)))
    return min(years) if years else None   # la prima uscita


def _duration_min(claims: list | None) -> int | None:
    v = _value(claims)
    if not isinstance(v, dict):
        return None
    try:
        amount = float(v.get("amount", "0"))
    except ValueError:
        return None
    unit = v.get("unit", "")
    if unit.endswith("Q11574"):       # secondi
        amount /= 60
    elif unit.endswith("Q25235"):     # ore
        amount *= 60
    return int(round(amount)) if amount > 0 else None


def _int(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _cap(text: str | None) -> str | None:
    if not text:
        return text
    text = re.sub(r"^(film|cinema) ", "", text)
    return text[:1].upper() + text[1:]


def _dedupe(items) -> list[str]:
    seen, out = set(), []
    for x in items:
        if x and x.lower() not in seen:
            seen.add(x.lower())
            out.append(x)
    return out


def _wiki_path(title: str) -> str:
    return _quote(title.replace(" ", "_"))


def _quote(text: str) -> str:
    import urllib.parse

    return urllib.parse.quote(text, safe="_()',!-.")
