"""Icona nell'area di notifica (vicino all'orologio)."""

from __future__ import annotations

import logging
import threading
from typing import Callable

log = logging.getLogger(__name__)


class Tray:
    def __init__(self, on_open: Callable[[], None], on_updates: Callable[[], None], on_quit: Callable[[], None]):
        self._on_open = on_open
        self._on_updates = on_updates
        self._on_quit = on_quit
        self._icon = None

    def start(self) -> None:
        try:
            import pystray

            from .icon import draw
        except Exception:  # pragma: no cover - ambiente senza interfaccia grafica
            log.exception("Area di notifica non disponibile")
            return

        menu = pystray.Menu(
            pystray.MenuItem("Apri Cineteca", lambda *_: self._on_open(), default=True),
            pystray.MenuItem("Controlla aggiornamenti", lambda *_: self._on_updates()),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Esci", lambda *_: self._on_quit()),
        )
        self._icon = pystray.Icon("Cineteca", draw(64), "Cineteca", menu)
        threading.Thread(target=self._icon.run, name="area-notifica", daemon=True).start()

    def notify(self, message: str, title: str = "Cineteca") -> None:
        if self._icon is not None:
            try:
                self._icon.notify(message, title)
            except Exception:  # pragma: no cover
                log.debug("Notifica non mostrata", exc_info=True)

    def stop(self) -> None:
        if self._icon is not None:
            try:
                self._icon.stop()
            except Exception:  # pragma: no cover
                pass
            self._icon = None
