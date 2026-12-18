"""Prepara la build: numero di build della CI, icona e note di rilascio.

Uso: python packaging/prepare_build.py
Legge GITHUB_RUN_NUMBER (0 se manca) e scrive:
  cineteca/_build_info.py   BUILD = <numero>
  packaging/icon.ico        icona dell'app
  packaging/notes.md        sezione più recente del CHANGELOG
e stampa la versione completa (es. 0.1.0+57).
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def latest_changelog_section() -> str:
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    parts = re.split(r"(?m)^## ", text)
    return ("## " + parts[1]).strip() if len(parts) > 1 else ""


def main() -> None:
    build = int(os.environ.get("GITHUB_RUN_NUMBER", "0") or 0)
    (ROOT / "cineteca" / "_build_info.py").write_text(f"BUILD = {build}\n", encoding="utf-8")

    from cineteca.icon import save_ico

    save_ico(str(ROOT / "packaging" / "icon.ico"))
    (ROOT / "packaging" / "notes.md").write_text(latest_changelog_section() + "\n", encoding="utf-8")

    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    print(f"{version}+{build}")


if __name__ == "__main__":
    main()
