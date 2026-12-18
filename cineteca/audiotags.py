"""Tag dei brani audio con mutagen (titolo, artista, album, traccia, anno, genere, durata, copertina).

Se i tag mancano si ricavano dalle cartelle: «Artista\\Album\\01 - Titolo.mp3» oppure «Artista - Titolo.mp3».
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import PurePath

log = logging.getLogger(__name__)

VARIOUS = "Artisti vari"
_VARIOUS_NAMES = {"various artists", "various", "artisti vari", "aa.vv.", "aa vv", "aavv", "va", "v.a.", "compilation", "vari"}

# Generi dei tag in inglese → italiano (gli altri restano come sono, con l'iniziale maiuscola)
GENRES = {
    "classical": "Classica", "soundtrack": "Colonna sonora", "score": "Colonna sonora", "folk": "Folk",
    "pop": "Pop", "rock": "Rock", "jazz": "Jazz", "blues": "Blues", "country": "Country", "dance": "Dance",
    "disco": "Disco", "opera": "Lirica", "lirica": "Lirica", "italian": "Musica italiana", "musica italiana": "Musica italiana",
    "cantautori": "Cantautori", "singer-songwriter": "Cantautori", "easy listening": "Easy listening",
    "children's": "Bambini", "christmas": "Natale", "holiday": "Natale", "world": "World", "latin": "Latina",
    "electronic": "Elettronica", "religious": "Religiosa", "gospel": "Gospel", "instrumental": "Strumentale",
    "oldies": "Successi del passato", "other": None, "unknown": None, "genre": None,
}


@dataclass
class AudioTags:
    titolo: str | None = None
    artista: str | None = None
    album: str | None = None
    artista_album: str | None = None
    traccia: int | None = None
    disco_num: int | None = None
    anno: int | None = None
    genere: str | None = None
    durata: float | None = None
    raccolta: bool = False


def is_various(name: str | None) -> bool:
    return bool(name) and name.strip().lower() in _VARIOUS_NAMES


def clean_genre(raw: str | None) -> str | None:
    if not raw:
        return None
    text = re.split(r"[;/,]", str(raw))[0].strip()
    m = re.fullmatch(r"\((\d+)\)", text)  # vecchi generi ID3 numerici: si ignorano
    if m or not text:
        return None
    key = text.lower()
    if key in GENRES:
        return GENRES[key]
    return text[:1].upper() + text[1:40]


def _first(tags, *keys) -> str | None:
    if tags is None:
        return None
    for key in keys:
        for k in (key, key.lower(), key.upper()):
            try:
                value = tags.get(k)
            except Exception:
                value = None
            if value is None:
                continue
            if isinstance(value, (list, tuple)):
                value = value[0] if value else None
            if value is None:
                continue
            text = str(getattr(value, "value", value)).strip().strip("\x00")
            if text:
                return text
    return None


def _number(text: str | None) -> int | None:
    if not text:
        return None
    m = re.match(r"\s*(\d+)", str(text))
    return int(m.group(1)) if m else None


def _year(text: str | None) -> int | None:
    if not text:
        return None
    m = re.search(r"(1[89]\d{2}|20\d{2})", str(text))
    return int(m.group(1)) if m else None


def read(path: str) -> AudioTags | None:
    """None se il file non si può leggere."""
    try:
        import mutagen
    except ImportError:  # pragma: no cover
        return None
    try:
        f = mutagen.File(path, easy=True)
    except Exception as exc:
        log.info("Tag non leggibili per %s: %s", path, exc)
        return None
    if f is None:
        return None
    tags = f.tags
    result = AudioTags(durata=getattr(getattr(f, "info", None), "length", None) or None)
    # chiavi «facili» (MP3, MP4, FLAC, OGG) e quelle di WMA (ASF) e APE
    result.titolo = _first(tags, "title", "Title")
    result.artista = _first(tags, "artist", "Author", "Artist")
    result.album = _first(tags, "album", "WM/AlbumTitle", "Album")
    result.artista_album = _first(tags, "albumartist", "WM/AlbumArtist", "Album Artist", "ALBUMARTIST")
    result.traccia = _number(_first(tags, "tracknumber", "WM/TrackNumber", "Track"))
    result.disco_num = _number(_first(tags, "discnumber", "WM/PartOfSet", "Disc"))
    result.anno = _year(_first(tags, "date", "originaldate", "WM/Year", "Year"))
    result.genere = clean_genre(_first(tags, "genre", "WM/Genre", "Genre"))
    comp = _first(tags, "compilation", "TCMP", "cpil")
    result.raccolta = comp in ("1", "True", "true") or is_various(result.artista_album)
    return result


def from_path(rel_path: str) -> AudioTags:
    """Tag ricavati dal percorso, per i brani senza tag."""
    path = PurePath(rel_path)
    stem = path.stem
    parents = [p for p in path.parts[:-1]]
    tags = AudioTags()
    m = re.match(r"^\s*(?:(\d{1,2})[-.](\d{1,3})|(\d{1,3}))[\s._-]+(.*)$", stem)
    rest = stem
    if m:
        if m.group(1):
            tags.disco_num, tags.traccia = int(m.group(1)), int(m.group(2))
        else:
            tags.traccia = int(m.group(3))
        rest = m.group(4)
    if " - " in rest:
        artist, title = rest.split(" - ", 1)
        if not m:  # «Artista - Titolo»
            tags.artista, tags.titolo = artist.strip(), title.strip()
        else:      # «01 - Artista - Titolo» oppure «01 - Titolo - qualcosa»
            tags.artista, tags.titolo = artist.strip(), title.strip()
    else:
        tags.titolo = rest.replace("_", " ").strip() or stem
    generic = {"musica", "music", "mp3", "audio", "brani", "canzoni", "flac"}
    folders = [p for p in parents if p.lower() not in generic]
    if folders:
        album = folders[-1]
        cd = re.fullmatch(r"(cd|disc|disco)\s*(\d+)", album.strip(), re.IGNORECASE)
        if cd and len(folders) >= 2:
            tags.disco_num = tags.disco_num or int(cd.group(2))
            folders = folders[:-1]
            album = folders[-1]
        ym = re.match(r"^\(?(1[89]\d{2}|20\d{2})\)?\s*[-.]?\s*(.+)$", album)
        if ym:
            tags.anno, album = int(ym.group(1)), ym.group(2)
        ym = re.match(r"^(.+?)\s*[\(\[](1[89]\d{2}|20\d{2})[\)\]]$", album)
        if ym:
            album, tags.anno = ym.group(1), int(ym.group(2))
        if " - " in album and len(folders) == 1:  # «Artista - Album»
            a, b = album.split(" - ", 1)
            tags.artista_album = a.strip()
            tags.album = b.strip()
        elif len(folders) == 1 and not tags.anno:
            # una sola cartella («Musica\\Lucio Battisti\\01 - Emozioni.mp3»): di solito è l'artista
            tags.artista_album = album.strip()
        else:
            tags.album = album.strip()
            if len(folders) >= 2:
                tags.artista_album = folders[-2]
    if not tags.artista:
        tags.artista = tags.artista_album
    return tags


def merge(read_tags: AudioTags | None, path_tags: AudioTags) -> AudioTags:
    """Tag del file, completati con quelli ricavati dal percorso."""
    if read_tags is None:
        return path_tags
    fields = ["titolo", "album", "traccia", "disco_num", "anno"]
    if not read_tags.artista:
        # le cartelle dicono l'artista solo se i tag non ne hanno nessuno
        fields += ["artista", "artista_album"]
    for field in fields:
        if getattr(read_tags, field) in (None, ""):
            setattr(read_tags, field, getattr(path_tags, field))
    return read_tags


def picture(path: str) -> bytes | None:
    """Copertina dentro il file (ID3 APIC, FLAC, MP4), se c'è."""
    try:
        import mutagen
        from mutagen.flac import FLAC
        from mutagen.mp4 import MP4

        f = mutagen.File(path)
    except Exception:
        return None
    if f is None:
        return None
    try:
        if isinstance(f, FLAC) and f.pictures:
            front = [p for p in f.pictures if p.type == 3] or f.pictures
            return front[0].data
        if isinstance(f, MP4):
            covr = (f.tags or {}).get("covr")
            return bytes(covr[0]) if covr else None
        tags = getattr(f, "tags", None)
        if tags is not None and hasattr(tags, "getall"):
            apic = tags.getall("APIC")
            if apic:
                front = [p for p in apic if getattr(p, "type", None) == 3] or apic
                return front[0].data
    except Exception:
        return None
    return None
