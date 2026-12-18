"""Classificazione dei file trovati sui dischi, solo dal nome (nessuna rete).

Categorie:
  film       video che sembra un film
  episodio   video di una serie (stagione + episodio)
  brano      file audio
  ignorato   video personale, breve, anteprima, parte o extra di un DVD, file troppo piccolo

La durata (regola dei 40 minuti) si applica dopo, quando la scansione ha letto i dettagli del file.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import PurePath

VIDEO_EXT = {
    ".mkv", ".mp4", ".avi", ".mov", ".wmv", ".mpg", ".mpeg", ".m4v", ".ts", ".m2ts",
    ".vob", ".iso", ".flv", ".webm", ".divx", ".3gp", ".ogv", ".rm", ".rmvb", ".asf",
}
AUDIO_EXT = {
    ".mp3", ".flac", ".m4a", ".aac", ".wav", ".ogg", ".oga", ".opus", ".wma", ".ape",
    ".aiff", ".aif", ".alac", ".mka", ".wv", ".mpc",
}

SHORT_FILM_SECONDS = 40 * 60
MIN_VIDEO_BYTES = 5 * 1024 * 1024
MIN_AUDIO_BYTES = 50 * 1024
SAMPLE_MAX_BYTES = 300 * 1024 * 1024

# Nomi tipici di fotocamere e telefoni
_PERSONAL_RE = re.compile(
    r"^(vid|mov|dsc|dscn|dscf|img|pxl|dji|gopr|gp\d{2}|gh\d{2}|mvi|mah|wp|pict|cimg|p\d{7}|"
    r"screen[ _-]?recording|registrazione|whatsapp video|video-\d{4})[_ -]?\d",
    re.IGNORECASE,
)
_DATE_NAME_RE = re.compile(r"^\d{8}[_ -]\d{6}")  # 20190512_101010.mp4
_SAMPLE_RE = re.compile(r"(^|[\W_])(sample|anteprima|trailer)([\W_]|$)", re.IGNORECASE)
_YEAR_RE = re.compile(r"^\(?((?:19[0-9]{2})|(?:20[0-4][0-9]))\)?$")
_PART_RE = re.compile(r"^(cd|disc|disco|parte|part|pt)[ ._-]?(\d{1,2})$", re.IGNORECASE)
_SEASON_DIR_RE = re.compile(r"^(stagione|season|serie|s)[ ._-]?(\d{1,2})$", re.IGNORECASE)
_EPISODE_RE = re.compile(r"(?:^|[\W_])s(\d{1,2})[ ._-]?e(\d{1,3})(?:[\W_]|$)|(?:^|[\W_])(\d{1,2})x(\d{1,3})(?:[\W_]|$)", re.IGNORECASE)
# Indizi di episodio che solo guessit sa interpretare (le forme comuni le riconoscono le regole qui sopra)
_EPISODE_HINT_RE = re.compile(
    r"(?:^|[\W_])(?:ep|ep\.|episodio|episode|puntata|parte\s+\d+\s+di|stagione|season|serie|s\d{1,2}|e\d{1,3}|\d{3})(?:[\W_]|$)",
    re.IGNORECASE,
)
_VTS_RE = re.compile(r"^VTS_(\d{2})_(\d)\.VOB$", re.IGNORECASE)

# Parole che chiudono il titolo nei nomi dei file
_TAGS = {
    "ita", "eng", "sub", "subs", "subita", "sub-ita", "italian", "english", "multi", "dual", "audio",
    "dvdrip", "dvd", "dvd5", "dvd9", "dvdscr", "brrip", "bdrip", "bluray", "blu-ray", "bd", "webrip", "web",
    "webdl", "web-dl", "hdtv", "hdrip", "tvrip", "satrip", "dtt", "vhsrip", "vhs", "rip",
    "xvid", "divx", "x264", "x265", "h264", "h265", "hevc", "avc", "mpeg2",
    "480p", "576p", "720p", "1080p", "1080i", "2160p", "4k", "uhd", "hd", "sd", "hdr", "10bit",
    "ac3", "dts", "aac", "mp3", "dd5", "5.1", "2.0", "ld", "md",
    "remastered", "restaurato", "extended", "uncut", "proper", "repack", "limited", "internal",
    "tntvillage", "icv", "crew", "by",
}


@dataclass
class Guess:
    categoria: str
    motivo: str | None = None
    titolo: str | None = None
    anno: int | None = None
    serie: str | None = None
    stagione: int | None = None
    episodio: int | None = None
    parte: int | None = None
    dvd: bool = False
    extra: dict = field(default_factory=dict)


def kind_of(name: str) -> str | None:
    ext = PurePath(name).suffix.lower()
    if ext in VIDEO_EXT:
        return "video"
    if ext in AUDIO_EXT:
        return "audio"
    return None


def clean_title(stem: str) -> tuple[str, int | None, int | None]:
    """Titolo, anno e parte dal nome del file, conservando le parole italiane."""
    text = re.sub(r"\[[^\]]*\]|\{[^}]*\}", " ", stem)
    text = re.sub(r"(?<=[^\s])[._](?=[^\s])", " ", text)
    text = text.replace("_", " ")
    tokens = [t for t in re.split(r"\s+", text) if t]
    title: list[str] = []
    year = None
    part = None
    for i, tok in enumerate(tokens):
        bare = tok.strip("()-,").lower()
        # «parte 2», «CD 2», «disco 1» scritti in due parole
        if i > 0 and bare in {"parte", "part", "cd", "disc", "disco", "pt"} and i + 1 < len(tokens) and tokens[i + 1].strip("()-,").isdigit() and len(tokens[i + 1].strip("()-,")) <= 2:
            part = int(tokens[i + 1].strip("()-,"))
            break
        if i > 0 and _YEAR_RE.match(tok.strip("-,")):
            year = int(_YEAR_RE.match(tok.strip("-,")).group(1))
            break
        pm = _PART_RE.match(bare)
        if pm:
            part = int(pm.group(2))
            break
        if i > 0 and bare in _TAGS:
            break
        title.append(tok)
    # anno anche dopo i tag (es. "Titolo ITA 1966")
    if year is None:
        for tok in tokens[len(title) + 1:]:
            m = _YEAR_RE.match(tok.strip("-,"))
            if m:
                year = int(m.group(1))
                break
    if part is None:
        for tok in tokens:
            pm = _PART_RE.match(tok.strip("()-,").lower())
            if pm:
                part = int(pm.group(2))
                break
    result = " ".join(title).strip(" -–(,")
    # numero di traccia davanti («01 - Il Gattopardo»), ma non un titolo fatto di numeri («1917»)
    stripped = re.sub(r"^\d{1,3}\s*[-.)]\s+", "", result)
    if stripped and not stripped.isdigit():
        result = stripped
    result = re.sub(r"\s+-\s*$", "", result)
    result = re.sub(r"\s{2,}", " ", result)
    return result, year, part


def _season_from_dirs(parents: list[str]) -> tuple[int | None, str | None]:
    """Stagione dalla cartella («Stagione 2») e nome della serie dalla cartella sopra."""
    for i, name in enumerate(reversed(parents)):
        m = _SEASON_DIR_RE.match(name.strip())
        if m:
            idx = len(parents) - 1 - i
            show = parents[idx - 1] if idx > 0 else None
            return int(m.group(2)), show
    return None, None


def _guessit(text: str) -> dict:
    try:
        from guessit import guessit

        return dict(guessit(text))
    except Exception:  # guessit non deve mai fermare la scansione
        return {}


def classify(rel_path: str, size: int) -> Guess:
    """Classifica un file dal suo percorso relativo alla radice del disco (con /)."""
    path = PurePath(rel_path)
    name = path.name
    stem = path.stem
    kind = kind_of(name)
    parents = list(path.parts[:-1])

    if kind == "audio":
        if size < MIN_AUDIO_BYTES:
            return Guess("ignorato", "file audio troppo piccolo")
        return Guess("brano", titolo=stem)

    if kind != "video":
        return Guess("ignorato", "formato non previsto")

    ext = path.suffix.lower()
    if _PERSONAL_RE.match(stem) or _DATE_NAME_RE.match(stem):
        return Guess("ignorato", "video personale (nome da fotocamera o telefono)")
    if _SAMPLE_RE.search(stem) and size < SAMPLE_MAX_BYTES:
        return Guess("ignorato", "anteprima o trailer")
    if ext != ".iso" and size < MIN_VIDEO_BYTES:
        return Guess("ignorato", "video troppo piccolo")

    if ext == ".vob":
        return _classify_vob(path, parents, size)

    if ext == ".iso":
        title, year, part = clean_title(stem)
        return Guess("film", titolo=title or stem, anno=year, parte=part, dvd=True)

    # Episodio? Stagione dal nome o dalla cartella
    folder_season, folder_show = _season_from_dirs(parents)
    m = _EPISODE_RE.search(stem)
    # guessit è lento (circa 8 ms a file): lo si usa solo se serve davvero
    needs_guessit = not m and folder_season is None and bool(_EPISODE_HINT_RE.search(stem))
    g = _guessit("/".join(path.parts[-3:])) if needs_guessit else {}
    season = episode = None
    if m:
        season = int(m.group(1) or m.group(3))
        episode = int(m.group(2) or m.group(4))
    elif g.get("type") == "episode" and isinstance(g.get("episode"), int):
        episode = g["episode"]
        season = g.get("season") if isinstance(g.get("season"), int) else folder_season
    elif folder_season is not None:
        em = re.search(r"(?:episodio|episode|ep|puntata)[ ._-]?(\d{1,3})|^(\d{1,3})(?:\D|$)", stem, re.IGNORECASE)
        if em:
            episode = int(em.group(1) or em.group(2))
            season = folder_season
    if season is not None and episode is not None:
        show = None
        if m:
            show = clean_title(stem[: m.start()])[0] or None
        if not show and isinstance(g.get("title"), str) and g.get("type") == "episode":
            show = g["title"]
        if not show:
            show = folder_show or (parents[-1] if parents else None)
        if show:
            show = clean_title(show)[0] or show
        ep_title = None
        if m:
            ep_title = clean_title(stem[m.end():])[0] or None
        elif g.get("episode_title") and isinstance(g.get("episode_title"), str):
            ep_title = g["episode_title"]
        return Guess("episodio", titolo=ep_title, serie=show, stagione=season, episodio=episode)

    title, year, part = clean_title(stem)
    if not title and isinstance(g.get("title"), str):
        title = g["title"]
    if year is None and isinstance(g.get("year"), int):
        year = g["year"]
    if part is None:
        for key in ("cd", "part"):
            if isinstance(g.get(key), int):
                part = g[key]
                break
    # Nomi senza informazioni (es. "film.avi", "01.avi"): meglio il nome della cartella
    if (not title or title.isdigit() or title.lower() in {"film", "movie", "video"}) and parents:
        title, year2, _ = clean_title(parents[-1])
        year = year or year2
    return Guess("film", titolo=title or stem, anno=year, parte=part)


def _classify_vob(path: PurePath, parents: list[str], size: int) -> Guess:
    m = _VTS_RE.match(path.name)
    if not m or int(m.group(2)) != 1:
        return Guess("ignorato", "parte di un DVD")
    # Titolo dalla cartella che contiene VIDEO_TS (o dalla cartella stessa)
    folder = parents[-2] if len(parents) >= 2 and parents[-1].upper() == "VIDEO_TS" else (parents[-1] if parents else path.stem)
    title, year, _ = clean_title(folder)
    return Guess("film", titolo=title or folder, anno=year, dvd=True, extra={"vts": int(m.group(1))})


def pick_dvd_main(entries: list[tuple[str, int]]) -> int | None:
    """In una cartella VIDEO_TS sceglie il titolo principale: il gruppo VTS con più dati."""
    totals: dict[int, int] = {}
    for name, size in entries:
        m = _VTS_RE.match(name)
        if m and int(m.group(2)) >= 1:
            totals[int(m.group(1))] = totals.get(int(m.group(1)), 0) + size
    if not totals:
        return None
    return max(totals, key=lambda k: totals[k])


def apply_duration(guess_cat: str, duration: float | None, dvd: bool) -> tuple[str, str | None]:
    """Regola dei 40 minuti: un «film» corto è un video personale o un frammento."""
    if guess_cat == "film" and not dvd and duration is not None and 0 < duration < SHORT_FILM_SECONDS:
        return "ignorato", "video breve (meno di 40 minuti)"
    return guess_cat, None
