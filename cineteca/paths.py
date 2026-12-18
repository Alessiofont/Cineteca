"""Cartelle dell'app.

Su Windows i dati stanno in %LOCALAPPDATA%\\Cineteca; altrove (sviluppo, prove)
in ~/.local/share/Cineteca. La variabile CINETECA_DATA forza un'altra cartella.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def data_dir() -> Path:
    override = os.environ.get("CINETECA_DATA")
    if override:
        base = Path(override)
    elif sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "Cineteca"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "Cineteca"
    base.mkdir(parents=True, exist_ok=True)
    return base


def db_path() -> Path:
    return data_dir() / "cineteca.db"


def logs_dir() -> Path:
    path = data_dir() / "logs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def cache_dir() -> Path:
    path = data_dir() / "cache"
    path.mkdir(parents=True, exist_ok=True)
    return path


def updates_dir() -> Path:
    path = data_dir() / "aggiornamenti"
    path.mkdir(parents=True, exist_ok=True)
    return path


def resource_dir() -> Path:
    """Cartella con i file inclusi nel pacchetto (interfaccia, migrazioni)."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "cineteca"
    return Path(__file__).resolve().parent


def web_dir() -> Path:
    return resource_dir() / "web"


def migrations_dir() -> Path:
    return resource_dir() / "migrations"
