"""Avvio con Windows tramite la voce HKCU\\...\\Run (nessun permesso di amministratore)."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

log = logging.getLogger(__name__)

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "Cineteca"


def supported() -> bool:
    return sys.platform == "win32" and getattr(sys, "frozen", False)


def command() -> str:
    exe = Path(sys.executable)
    return f'"{exe}" --avvio'


def is_enabled() -> bool:
    if sys.platform != "win32":
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            value, _ = winreg.QueryValueEx(key, VALUE_NAME)
            return bool(value)
    except OSError:
        return False


def set_enabled(enabled: bool) -> bool:
    """Attiva o disattiva l'avvio con Windows. Restituisce lo stato finale."""
    if not supported():
        log.info("Avvio con Windows non disponibile (non è la versione installata)")
        return False
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, command())
        else:
            try:
                winreg.DeleteValue(key, VALUE_NAME)
            except FileNotFoundError:
                pass
    return is_enabled()
