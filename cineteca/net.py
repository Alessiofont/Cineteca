"""Richieste HTTP verso i servizi online (Wikidata, Wikipedia, Commons, TMDB).

Usa lo stesso contesto TLS degli aggiornamenti (verifica di Windows con truststore),
uno User-Agent identificativo e un nuovo tentativo sugli errori temporanei.
"""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.parse
import urllib.request

from . import USER_AGENT
from .updater import ssl_context

log = logging.getLogger(__name__)


class NetError(Exception):
    """Rete assente o servizio non raggiungibile: si riprova più tardi."""


class NotFound(Exception):
    pass


class HttpClient:
    def __init__(self, timeout: float = 20, retries: int = 2, pause: float = 0.0):
        self.timeout = timeout
        self.retries = retries
        self.pause = pause  # pausa fra una richiesta e l'altra (cortesia verso i servizi)
        self._ctx = None
        self._last = 0.0

    def _context(self):
        if self._ctx is None:
            self._ctx = ssl_context()
        return self._ctx

    def get(self, url: str, params: dict | None = None, headers: dict | None = None) -> bytes:
        if params:
            url = f"{url}{'&' if '?' in url else '?'}{urllib.parse.urlencode(params)}"
        wait = self.pause - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        last_exc: Exception | None = None
        for attempt in range(self.retries + 1):
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
            try:
                with urllib.request.urlopen(request, timeout=self.timeout, context=self._context()) as resp:
                    self._last = time.monotonic()
                    return resp.read()
            except urllib.error.HTTPError as exc:
                self._last = time.monotonic()
                if exc.code == 404:
                    raise NotFound(url) from exc
                if exc.code in (401, 403):
                    raise NetError(f"accesso negato ({exc.code})") from exc
                if exc.code in (429, 500, 502, 503, 504):
                    last_exc = exc
                    retry_after = exc.headers.get("Retry-After") if exc.headers else None
                    delay = float(retry_after) if retry_after and retry_after.isdigit() else 2 * (attempt + 1)
                    time.sleep(min(delay, 30))
                    continue
                raise NetError(f"risposta {exc.code}") from exc
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as exc:
                last_exc = exc
                time.sleep(1 + attempt)
        raise NetError(str(getattr(last_exc, "reason", last_exc)))

    def get_json(self, url: str, params: dict | None = None, headers: dict | None = None):
        raw = self.get(url, params, {"Accept": "application/json", **(headers or {})})
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise NetError("risposta non valida") from exc
