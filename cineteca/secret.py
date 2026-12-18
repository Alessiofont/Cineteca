"""Cifratura della chiave TMDB per l'utente di Windows (DPAPI).

La chiave resta solo sul PC, nel database, cifrata: un altro utente o un altro PC non la legge.
Fuori da Windows (sviluppo e prove) si usa una semplice codifica base64.
"""

from __future__ import annotations

import base64
import sys

_PREFIX_DPAPI = "dpapi:"
_PREFIX_PLAIN = "b64:"


def protect(text: str) -> str:
    data = text.encode("utf-8")
    if sys.platform == "win32":
        return _PREFIX_DPAPI + base64.b64encode(_dpapi(data, encrypt=True)).decode("ascii")
    return _PREFIX_PLAIN + base64.b64encode(data).decode("ascii")


def unprotect(stored: str | None) -> str | None:
    if not stored:
        return None
    try:
        if stored.startswith(_PREFIX_DPAPI):
            return _dpapi(base64.b64decode(stored[len(_PREFIX_DPAPI):]), encrypt=False).decode("utf-8")
        if stored.startswith(_PREFIX_PLAIN):
            return base64.b64decode(stored[len(_PREFIX_PLAIN):]).decode("utf-8")
    except Exception:
        return None
    return None


def _dpapi(data: bytes, encrypt: bool) -> bytes:  # pragma: no cover - solo Windows
    import ctypes
    from ctypes import wintypes

    class DATA_BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    buf = ctypes.create_string_buffer(data, len(data))
    blob_in = DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    blob_out = DATA_BLOB()
    crypt32 = ctypes.windll.crypt32
    fn = crypt32.CryptProtectData if encrypt else crypt32.CryptUnprotectData
    ok = fn(ctypes.byref(blob_in), None, None, None, None, 0x1, ctypes.byref(blob_out))  # 0x1: senza finestre
    if not ok:
        raise OSError("DPAPI non riuscita")
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(blob_out.pbData)
