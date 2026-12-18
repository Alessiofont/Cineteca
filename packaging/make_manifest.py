"""Scrive latest.json per l'aggiornamento automatico.

Uso: python packaging/make_manifest.py <installer.exe> <latest.json>
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = os.environ.get("GITHUB_REPOSITORY", "Alessiofont/Cineteca")


def short_notes() -> str:
    notes = (ROOT / "packaging" / "notes.md").read_text(encoding="utf-8")
    lines = [line[2:].strip() for line in notes.splitlines() if line.startswith("- ")]
    return "\n".join(lines[:6])


def main(installer: str, output: str) -> None:
    data = Path(installer).read_bytes()
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    build = int(os.environ.get("GITHUB_RUN_NUMBER", "0") or 0)
    manifest = {
        "version": version,
        "build": build,
        "url": f"https://github.com/{REPO}/releases/download/latest/{Path(installer).name}",
        "sha256": hashlib.sha256(data).hexdigest(),
        "size": len(data),
        "published": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "commit": os.environ.get("GITHUB_SHA", "")[:12],
        "notes": short_notes(),
    }
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise SystemExit(f"VERSION non valido: {version!r}")
    Path(output).write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
