"""Avvio di Cineteca: istanza unica, database, server locale, finestra, area di notifica, aggiornamenti.

Opzioni:
  --avvio         avviata da Windows all'accensione (la finestra si apre solo se l'impostazione lo prevede)
  --solo-server   sviluppo: avvia solo il server e stampa l'indirizzo da aprire nel browser
  --porta N       porta del server (default: casuale; con --solo-server default 8600)
  --verifica      prova della build: carica finestra e area di notifica senza aprirle (codice 0 = ok)
  --verifica-aggiornamenti  legge latest.json da GitHub come fa l'app (codice 0 = raggiunto)
"""

from __future__ import annotations

import argparse
import logging
import logging.handlers
import os
import secrets
import socket
import sys
import threading
import time

from . import FULL_VERSION, paths
from .db import Database
from .instance import SingleInstance, notify_running
from .backup import BackupWorker
from .covers import CoverWorker
from .enricher import Enricher
from .library import Library
from .server import create_app
from .tray import Tray
from .updater import Updater
from .videoplayer import VideoPlayer

log = logging.getLogger("cineteca")


def _fix_streams() -> None:
    """Nella versione installata (senza console) stdout e stderr sono None."""
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")


def setup_logging() -> None:
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    handler = logging.handlers.RotatingFileHandler(
        paths.logs_dir() / "cineteca.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    handler.setFormatter(fmt)
    root.addHandler(handler)
    if not getattr(sys, "frozen", False):
        stream = logging.StreamHandler()
        stream.setFormatter(fmt)
        root.addHandler(stream)


def _bind(port: int) -> socket.socket:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if sys.platform != "win32":
        # sviluppo: si riusa subito la porta fissa dopo un riavvio (su Windows la porta è casuale)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", port))
    sock.listen(64)
    return sock


class ServerThread:
    def __init__(self, app, port: int = 0):
        import uvicorn

        self.sock = _bind(port)
        self.port = self.sock.getsockname()[1]
        # log_config=None: uvicorn usa i log di Cineteca (nella versione installata non c'è console)
        config = uvicorn.Config(app, log_level="warning", access_log=False, lifespan="off", log_config=None)
        self.server = uvicorn.Server(config)
        self.thread = threading.Thread(target=self.server.run, kwargs={"sockets": [self.sock]}, name="server", daemon=True)

    def start(self, timeout: float = 15) -> None:
        self.thread.start()
        deadline = time.monotonic() + timeout
        while not self.server.started:
            if time.monotonic() > deadline or not self.thread.is_alive():
                raise RuntimeError("Il server locale non è partito")
            time.sleep(0.05)

    def stop(self) -> None:
        self.server.should_exit = True


class Shell:
    """Tiene insieme finestra, area di notifica e chiusura ordinata."""

    def __init__(self):
        self.window = None
        self.quitting = False
        self.tray: Tray | None = None
        self.on_quit_extra: list = []

    def show(self, route: str | None = None) -> None:
        if self.window is None:
            return
        self.window.show()
        self.window.restore()
        self.window.on_top = True
        self.window.on_top = False
        if route:
            self.window.evaluate_js(f"window.location.hash = {route!r}")

    def hide(self) -> None:
        if self.window is not None:
            self.window.hide()

    def on_closing(self) -> bool:
        """La X della finestra nasconde e basta: l'app resta nell'area di notifica."""
        if self.quitting:
            return True
        self.hide()
        return False

    def quit(self) -> None:
        if self.quitting:
            return
        self.quitting = True
        log.info("Chiusura di Cineteca")
        for fn in self.on_quit_extra:
            try:
                fn()
            except Exception:
                log.exception("Errore in chiusura")
        if self.tray is not None:
            self.tray.stop()
        if self.window is not None:
            self.window.destroy()


def run_server_only(port: int) -> int:
    db = Database()
    updater = Updater()
    library = Library(db, notify=lambda text: log.info("Notifica: %s", text))
    enricher = Enricher(db)
    covers = CoverWorker(db)
    player = VideoPlayer(db)
    library.after_scan = lambda: (enricher.wake(), covers.on_disk_connected())
    library.start()
    enricher.start()
    covers.start()
    token = os.environ.get("CINETECA_TOKEN") or secrets.token_urlsafe(24)
    app = create_app(db, updater, token, library=library, enricher=enricher, cover_worker=covers,
                     video_player=player)
    server = ServerThread(app, port)
    server.start()
    print(f"Cineteca {FULL_VERSION} (solo server)")
    print(f"Apri: http://127.0.0.1:{server.port}/?t={token}")
    try:
        while server.thread.is_alive():
            time.sleep(0.5)
    except KeyboardInterrupt:
        server.stop()
    return 0


def verify_build() -> int:
    """Controlla che la build contenga tutto: interfaccia, migrazioni, pywebview con WebView2, pystray."""
    try:
        if not (paths.web_dir() / "index.html").exists():
            raise RuntimeError(f"Interfaccia mancante in {paths.web_dir()}")
        if not any(paths.migrations_dir().glob("001_*.sql")):
            raise RuntimeError("Migrazioni mancanti")
        import pystray  # noqa: F401
        import webview  # noqa: F401

        if sys.platform == "win32":
            from webview.platforms import winforms  # noqa: F401  (carica pythonnet e WebView2)
            import pystray._win32  # noqa: F401
        from .icon import draw

        draw(64)
        from .classify import classify

        if classify("Film/La dolce vita (1960).mkv", 10**9).titolo != "La dolce vita":
            raise RuntimeError("Classificazione dei file non funzionante")
        if classify("Don Matteo 1x02.avi", 10**9).categoria != "episodio":
            raise RuntimeError("guessit non funzionante")
        from . import audiotags, mediainfo

        if audiotags.clean_genre("Soundtrack") != "Colonna sonora":
            raise RuntimeError("Lettura dei tag audio non funzionante")
        import mutagen.mp3  # noqa: F401

        if sys.platform == "win32" and not mediainfo.available():
            raise RuntimeError("MediaInfo.dll mancante")
        from .videoplayer import find_mpv, mpv_assets

        if not (mpv_assets() / "cineteca.lua").exists():
            raise RuntimeError("Script del lettore mancante")
        if getattr(sys, "frozen", False) and not find_mpv():
            raise RuntimeError("mpv.exe mancante")
    except Exception:
        log.exception("Verifica della build non riuscita")
        return 3
    log.info("Verifica della build: OK")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="Cineteca")
    parser.add_argument("--avvio", action="store_true")
    parser.add_argument("--solo-server", action="store_true")
    parser.add_argument("--porta", type=int, default=None)
    parser.add_argument("--verifica", action="store_true")
    parser.add_argument("--verifica-aggiornamenti", action="store_true")
    args = parser.parse_args(argv)

    _fix_streams()
    setup_logging()
    log.info("Avvio di Cineteca %s (avvio con Windows: %s)", FULL_VERSION, args.avvio)

    if args.solo_server:
        return run_server_only(args.porta or 8600)
    if args.verifica:
        return verify_build()
    if args.verifica_aggiornamenti:
        updater = Updater(current_build=max(1, Updater().current_build))
        updater.check()
        log.info("Verifica aggiornamenti: %s — %s", updater.status.stato, updater.status.messaggio)
        return 0 if updater.status.stato in ("aggiornato", "disponibile") else 4

    instance = SingleInstance()
    if not instance.acquire():
        log.info("Cineteca è già aperta: la porto in primo piano")
        notify_running()
        return 0

    import webview

    db = Database()
    shell = Shell()

    def record(da: str, a: str | None, esito: str, dettaglio: str) -> None:
        with db.write() as conn:
            conn.execute(
                "INSERT INTO aggiornamenti (da_versione, a_versione, esito, dettaglio) VALUES (?, ?, ?, ?)",
                (da, a, esito, dettaglio),
            )

    player = VideoPlayer(db)
    updater = Updater(
        on_quit=shell.quit,
        is_busy=player.busy,
        auto_enabled=lambda: db.get_setting("aggiornamenti_automatici", "1") == "1",
        record=record,
    )
    updater.cleanup_old()

    library = Library(db, notify=lambda text: shell.tray.notify(text) if shell.tray else None)
    enricher = Enricher(db)
    covers = CoverWorker(db)
    library.after_scan = lambda: (enricher.wake(), covers.on_disk_connected())

    def pick_folder() -> str | None:
        if shell.window is None:
            return None
        dialog = getattr(getattr(webview, "FileDialog", None), "FOLDER", None) or webview.FOLDER_DIALOG
        result = shell.window.create_file_dialog(dialog)
        if not result:
            return None
        return result[0] if isinstance(result, (list, tuple)) else str(result)

    token = secrets.token_urlsafe(32)
    server = ServerThread(create_app(db, updater, token, library=library, pick_folder=pick_folder, enricher=enricher,
                                     cover_worker=covers, video_player=player), args.porta or 0)
    server.start()
    url = f"http://127.0.0.1:{server.port}/?t={token}"
    log.info("Server locale sulla porta %s", server.port)

    start_hidden = args.avvio and db.get_setting("apri_finestra_all_avvio", "1") != "1"
    window = webview.create_window(
        "Cineteca",
        url,
        width=1440,
        height=900,
        min_size=(1000, 680),
        hidden=start_hidden,
        background_color="#14110F",
        text_select=False,
    )
    shell.window = window
    window.events.closing += shell.on_closing

    def check_now() -> None:
        shell.show("#/impostazioni")
        threading.Thread(target=updater.check_and_install, kwargs={"manual": True}, daemon=True).start()

    shell.tray = Tray(on_open=shell.show, on_updates=check_now, on_quit=shell.quit)
    backups = BackupWorker(db)
    shell.on_quit_extra += [updater.stop, library.stop, enricher.stop, covers.stop, player.stop, backups.stop, server.stop]

    instance.listen(lambda: shell.show())

    def started() -> None:
        shell.tray.start()
        updater.start()
        library.start()
        enricher.start()
        covers.start()
        backups.start()

    webview.start(
        started,
        gui="edgechromium" if sys.platform == "win32" else None,
        private_mode=False,
        storage_path=str(paths.data_dir() / "webview"),
        debug=os.environ.get("CINETECA_DEBUG") == "1",
    )

    # La finestra è stata distrutta: chiusura ordinata
    shell.quit()
    server.stop()
    instance.release()
    db.close()
    log.info("Cineteca chiusa")
    return 0
