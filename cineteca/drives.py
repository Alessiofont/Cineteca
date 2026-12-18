"""Elenco delle unità collegate.

Su Windows: dischi fissi (esterni USB e interni secondari) e rimovibili (chiavette),
escluso il disco di sistema, le unità di rete e i lettori CD/DVD.
Ogni volume si riconosce dal numero di serie, non dalla lettera.

Per sviluppo e prove su altri sistemi: con CINETECA_DISCHI_FINTI=<cartella>
ogni sottocartella è un «disco» finto.
"""

from __future__ import annotations

import logging
import os
import sys
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)

MIN_VOLUME_BYTES = 64 * 1024 * 1024


@dataclass(frozen=True)
class Volume:
    chiave: str
    radice: str
    etichetta: str
    file_system: str
    tipo: str  # disco, chiavetta
    totale: int
    usato: int


class WindowsDrives:
    def __init__(self):
        self.system_drive = (os.environ.get("SystemDrive") or "C:").upper().rstrip("\\") + "\\"

    @staticmethod
    def volume_info(root: str) -> tuple[int, str, str] | None:
        import ctypes
        from ctypes import wintypes

        label = ctypes.create_unicode_buffer(261)
        fs = ctypes.create_unicode_buffer(261)
        serial = wintypes.DWORD()
        max_len = wintypes.DWORD()
        flags = wintypes.DWORD()
        # Niente finestre di errore di Windows per unità vuote (lettori di schede)
        old_mode = ctypes.windll.kernel32.SetErrorMode(0x0001)
        try:
            ok = ctypes.windll.kernel32.GetVolumeInformationW(
                ctypes.c_wchar_p(root), label, 261, ctypes.byref(serial), ctypes.byref(max_len), ctypes.byref(flags), fs, 261
            )
        finally:
            ctypes.windll.kernel32.SetErrorMode(old_mode)
        if not ok:
            return None
        return serial.value, label.value, fs.value

    def list(self) -> list[Volume]:
        import psutil

        found: list[Volume] = []
        for part in psutil.disk_partitions(all=False):
            opts = set(part.opts.lower().split(","))
            root = part.mountpoint
            if "cdrom" in opts or "remote" in opts or not root:
                continue
            if root.upper() == self.system_drive:
                continue
            info = self.volume_info(root)
            if info is None:
                continue
            serial, label, fs = info
            try:
                usage = psutil.disk_usage(root)
            except OSError:
                continue
            if usage.total < MIN_VOLUME_BYTES:
                continue
            found.append(
                Volume(
                    chiave=f"VOL:{serial:08X}",
                    radice=root,
                    etichetta=label,
                    file_system=fs,
                    tipo="chiavetta" if "removable" in opts else "disco",
                    totale=usage.total,
                    usato=usage.used,
                )
            )
        return found


class FakeDrives:
    """Ogni sottocartella di `base` è un disco collegato (sviluppo e prove)."""

    def __init__(self, base: str | Path):
        self.base = Path(base)

    def list(self) -> list[Volume]:
        if not self.base.is_dir():
            return []
        found = []
        for child in sorted(self.base.iterdir()):
            if child.is_dir() and not child.name.startswith("."):
                marker = child / ".etichetta"
                label = marker.read_text(encoding="utf-8").strip() if marker.exists() else child.name
                found.append(
                    Volume(
                        chiave=f"FINTO:{child.name}",
                        radice=str(child) + os.sep,
                        etichetta=label,
                        file_system="finto",
                        tipo="chiavetta" if child.name.lower().startswith("chiavetta") else "disco",
                        totale=500 * 1024**3,
                        usato=sum(f.stat().st_size for f in child.rglob("*") if f.is_file()),
                    )
                )
        return found


class NoDrives:
    def list(self) -> list[Volume]:
        return []


def default_provider():
    fake = os.environ.get("CINETECA_DISCHI_FINTI")
    if fake:
        return FakeDrives(fake)
    if sys.platform == "win32":
        return WindowsDrives()
    return NoDrives()
