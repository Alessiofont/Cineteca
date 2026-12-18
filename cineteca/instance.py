"""Istanza unica.

La prima istanza ascolta su una porta locale fissa. Una seconda istanza trova la
porta occupata, chiede alla prima di mostrare la finestra ed esce.
"""

from __future__ import annotations

import logging
import socket
import threading
from typing import Callable

log = logging.getLogger(__name__)

PORT = 48517
_MESSAGE = b"CINETECA-MOSTRA\n"


class SingleInstance:
    def __init__(self, port: int = PORT):
        self.port = port
        self._sock: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._stopped = threading.Event()

    def acquire(self) -> bool:
        """True se questa è la prima istanza."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):  # Windows: niente furti di porta
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            sock.bind(("127.0.0.1", self.port))
        except OSError:
            sock.close()
            return False
        sock.listen(4)
        sock.settimeout(0.5)
        self._sock = sock
        return True

    def listen(self, on_show: Callable[[], None]) -> None:
        def loop() -> None:
            assert self._sock is not None
            while not self._stopped.is_set():
                try:
                    conn, _ = self._sock.accept()
                except socket.timeout:
                    continue
                except OSError:
                    break
                with conn:
                    conn.settimeout(1)
                    try:
                        data = conn.recv(64)
                    except OSError:
                        continue
                    if data == _MESSAGE:
                        log.info("Un'altra istanza ha chiesto di mostrare la finestra")
                        try:
                            on_show()
                        except Exception:  # pragma: no cover - solo log
                            log.exception("Errore nel mostrare la finestra")

        self._thread = threading.Thread(target=loop, name="istanza-unica", daemon=True)
        self._thread.start()

    def release(self) -> None:
        self._stopped.set()
        if self._sock is not None:
            self._sock.close()
            self._sock = None


def notify_running(port: int = PORT) -> bool:
    """Chiede all'istanza già aperta di mostrarsi. True se ha risposto."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=2) as conn:
            conn.sendall(_MESSAGE)
        return True
    except OSError:
        return False
