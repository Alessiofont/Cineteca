"""Versione dell'app.

`VERSION` arriva dal file VERSION alla radice del repo (o dal pacchetto).
`BUILD` è il numero di build della CI, scritto in `_build_info.py` durante la build.
Le build locali hanno BUILD = 0 e non si aggiornano da sole.
"""

from __future__ import annotations

import sys
from pathlib import Path


def _read_version() -> str:
    candidates = []
    if getattr(sys, "frozen", False):
        candidates.append(Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "VERSION")
    candidates.append(Path(__file__).resolve().parent.parent / "VERSION")
    for path in candidates:
        try:
            text = path.read_text(encoding="utf-8").strip()
        except OSError:
            continue
        if text:
            return text
    return "0.0.0"


try:  # scritto dalla CI
    from ._build_info import BUILD as _BUILD  # type: ignore
except ImportError:  # build locale
    _BUILD = 0

VERSION: str = _read_version()
BUILD: int = int(_BUILD)
FULL_VERSION: str = f"{VERSION}+{BUILD}"
