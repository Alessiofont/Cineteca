"""Server locale FastAPI: API per l'interfaccia e file statici dell'interfaccia.

Ascolta solo su 127.0.0.1 con porta casuale. Ogni chiamata /api deve portare
l'header `X-Cineteca` con il gettone generato all'avvio (lo riceve solo la
finestra dell'app), e l'header Host deve essere quello locale: così una pagina
web aperta nel browser non può comandare l'app.
"""

from __future__ import annotations

import hmac
import logging
import sys
import threading
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import BUILD, FULL_VERSION, VERSION, autostart, paths
from .db import Database
from .updater import Updater

log = logging.getLogger(__name__)

TEXT_SIZES = (18, 20, 22, 24, 28)


class SettingsUpdate(BaseModel):
    avvio_con_windows: bool | None = None
    apri_finestra_all_avvio: bool | None = None
    dimensione_testo: int | None = Field(default=None)
    aggiornamenti_automatici: bool | None = None


def _bool(value: str | None) -> bool:
    return value == "1"


def create_app(db: Database, updater: Updater, token: str, web_dir: Path | None = None) -> FastAPI:
    app = FastAPI(title="Cineteca", version=FULL_VERSION, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.allowed_hosts = {"127.0.0.1", "localhost", "testserver"}

    @app.middleware("http")
    async def guard(request: Request, call_next):
        host = (request.headers.get("host") or "").split(":")[0]
        if host not in app.state.allowed_hosts:
            return PlainTextResponse("Host non consentito", status_code=403)
        if request.url.path.startswith("/api/"):
            sent = request.headers.get("x-cineteca", "")
            if not hmac.compare_digest(sent, token):
                return JSONResponse({"detail": "Gettone mancante o errato"}, status_code=403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api/") else "no-cache"
        return response

    # --- info -----------------------------------------------------------------

    @app.get("/api/info")
    def info() -> dict[str, Any]:
        return {
            "nome": "Cineteca",
            "versione": VERSION,
            "build": BUILD,
            "versione_completa": FULL_VERSION,
            "cartella_dati": str(paths.data_dir()),
            "piattaforma": sys.platform,
        }

    # --- impostazioni -----------------------------------------------------------

    def read_settings() -> dict[str, Any]:
        return {
            "avvio_con_windows": autostart.is_enabled(),
            "avvio_disponibile": autostart.supported(),
            "apri_finestra_all_avvio": _bool(db.get_setting("apri_finestra_all_avvio", "1")),
            "dimensione_testo": int(db.get_setting("dimensione_testo", "20") or 20),
            "dimensioni_testo": list(TEXT_SIZES),
            "aggiornamenti_automatici": _bool(db.get_setting("aggiornamenti_automatici", "1")),
        }

    @app.get("/api/impostazioni")
    def get_settings() -> dict[str, Any]:
        return read_settings()

    @app.put("/api/impostazioni")
    def put_settings(update: SettingsUpdate) -> dict[str, Any]:
        if update.dimensione_testo is not None:
            if update.dimensione_testo not in TEXT_SIZES:
                raise HTTPException(422, "Dimensione del testo non prevista")
            db.set_setting("dimensione_testo", str(update.dimensione_testo))
        if update.apri_finestra_all_avvio is not None:
            db.set_setting("apri_finestra_all_avvio", "1" if update.apri_finestra_all_avvio else "0")
        if update.aggiornamenti_automatici is not None:
            db.set_setting("aggiornamenti_automatici", "1" if update.aggiornamenti_automatici else "0")
        if update.avvio_con_windows is not None:
            if not autostart.supported():
                raise HTTPException(409, "L'avvio con Windows si imposta solo dalla versione installata")
            autostart.set_enabled(update.avvio_con_windows)
        return read_settings()

    # --- aggiornamenti ------------------------------------------------------------

    def run_bg(target, *args) -> None:
        threading.Thread(target=target, args=args, name="aggiornamento-manuale", daemon=True).start()

    @app.get("/api/aggiornamenti")
    def update_status() -> dict[str, Any]:
        return updater.snapshot()

    @app.post("/api/aggiornamenti/controlla")
    def update_check() -> dict[str, Any]:
        if updater.status.stato in ("controllo", "scaricamento", "installazione"):
            return updater.snapshot()
        updater.status.stato = "controllo"
        updater.status.messaggio = "Controllo degli aggiornamenti…"
        run_bg(updater.check)
        return updater.snapshot()

    @app.post("/api/aggiornamenti/installa")
    def update_install() -> dict[str, Any]:
        if updater.status.stato in ("scaricamento", "installazione"):
            return updater.snapshot()

        def job() -> None:
            manifest = updater.check()
            if manifest is not None:
                updater.install(manifest)

        updater.status.stato = "controllo"
        updater.status.messaggio = "Preparo l'aggiornamento…"
        run_bg(job)
        return updater.snapshot()

    @app.get("/api/aggiornamenti/storico")
    def update_history() -> list[dict[str, Any]]:
        rows = db.query("SELECT quando, da_versione, a_versione, esito, dettaglio FROM aggiornamenti ORDER BY id DESC LIMIT 20")
        return [dict(row) for row in rows]

    # --- interfaccia ----------------------------------------------------------------

    web = web_dir or paths.web_dir()
    if (web / "index.html").exists():
        if (web / "assets").is_dir():
            app.mount("/assets", StaticFiles(directory=web / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str):
            candidate = (web / path).resolve()
            if path and candidate.is_file() and web.resolve() in candidate.parents:
                return FileResponse(candidate)
            return FileResponse(web / "index.html")
    else:
        log.warning("Interfaccia non trovata in %s (manca la build del frontend?)", web)

        @app.get("/", include_in_schema=False)
        def missing():
            return PlainTextResponse("Interfaccia non compilata: eseguire `npm run build` in frontend/", status_code=503)

    return app
