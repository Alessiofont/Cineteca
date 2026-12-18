"""Dettagli dei video (durata, risoluzione, lingue dell'audio) con MediaInfo.

Su Windows la libreria MediaInfo.dll arriva con il pacchetto pymediainfo.
Se non è disponibile i dettagli restano vuoti e il file si tiene comunque.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

log = logging.getLogger(__name__)

_available: bool | None = None


@dataclass
class MediaDetails:
    durata: float | None = None
    larghezza: int | None = None
    altezza: int | None = None
    lingue_audio: str | None = None


def available() -> bool:
    global _available
    if _available is None:
        try:
            from pymediainfo import MediaInfo

            _available = bool(MediaInfo.can_parse())
        except Exception:
            _available = False
        if not _available:
            log.warning("MediaInfo non disponibile: niente durata e risoluzione dei video")
    return _available


def read(path: str) -> MediaDetails | None:
    """None se il file non si può leggere."""
    if not available():
        return None
    from pymediainfo import MediaInfo

    try:
        info = MediaInfo.parse(path, parse_speed=0.3)
    except Exception as exc:
        log.info("Dettagli non leggibili per %s: %s", path, exc)
        return None
    details = MediaDetails()
    languages: list[str] = []
    for track in info.tracks:
        kind = track.track_type
        if kind == "General" and track.duration:
            details.durata = float(track.duration) / 1000.0
        elif kind == "Video" and details.larghezza is None:
            details.larghezza = _int(track.width)
            details.altezza = _int(track.height)
            if details.durata is None and track.duration:
                details.durata = float(track.duration) / 1000.0
        elif kind == "Audio":
            lang = (track.language or "").strip()
            if lang and lang not in languages:
                languages.append(lang)
    details.lingue_audio = ",".join(languages) or None
    return details


def _int(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
