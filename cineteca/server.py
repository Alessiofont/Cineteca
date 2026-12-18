"""Server locale FastAPI: API per l'interfaccia e file statici dell'interfaccia.

Ascolta solo su 127.0.0.1 con porta casuale. Ogni chiamata /api deve portare
l'header `X-Cineteca` con il gettone generato all'avvio (lo riceve solo la
finestra dell'app), e l'header Host deve essere quello locale: così una pagina
web aperta nel browser non può comandare l'app.
"""

from __future__ import annotations

import hmac
import logging
import os
import re
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any, Callable

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import BUILD, FULL_VERSION, VERSION, autostart, catalog, music, paths, secret
from .db import Database
from .library import FolderError, Library
from .net import NetError
from .tmdb import TmdbClient
from .updater import Updater
from .videoplayer import Item as VideoItem

log = logging.getLogger(__name__)

TEXT_SIZES = (18, 20, 22, 24, 28)


class DiskUpdate(BaseModel):
    nome: str | None = Field(default=None, max_length=60)


class FolderAdd(BaseModel):
    percorso: str = Field(min_length=1, max_length=1000)


CATEGORIES = {"film", "episodio", "brano", "ignorato"}


class ChooseTitle(BaseModel):
    wikidata_id: str = Field(pattern=r"^Q\d+$")


class OpenFile(BaseModel):
    riprendi: bool = True


class ManualTitle(BaseModel):
    titolo: str = Field(min_length=1, max_length=200)
    anno: int | None = Field(default=None, ge=1880, le=2100)


def default_opener(path: str) -> None:
    if sys.platform == "win32":
        os.startfile(path)  # type: ignore[attr-defined]  # programma predefinito di Windows
    else:
        subprocess.Popen(["xdg-open", path])


def default_reveal(path: str) -> None:
    if sys.platform == "win32":
        subprocess.Popen(["explorer", "/select,", path])
    else:
        subprocess.Popen(["xdg-open", os.path.dirname(path)])


POSTER_NAME = re.compile(r"^[A-Za-z0-9_-]{1,80}\.jpg$")


class SettingsUpdate(BaseModel):
    benvenuto_visto: bool | None = None
    chiave_tmdb: str | None = Field(default=None, max_length=400)
    avvio_con_windows: bool | None = None
    apri_finestra_all_avvio: bool | None = None
    dimensione_testo: int | None = Field(default=None)
    aggiornamenti_automatici: bool | None = None


def _last_backup() -> str | None:
    from .backup import BackupWorker

    return BackupWorker.last()


def _bool(value: str | None) -> bool:
    return value == "1"


def create_app(
    db: Database,
    updater: Updater,
    token: str,
    web_dir: Path | None = None,
    library: Library | None = None,
    pick_folder: Callable[[], str | None] | None = None,
    enricher=None,
    opener: Callable[[str], None] | None = None,
    reveal: Callable[[str], None] | None = None,
    tmdb_check: Callable[[str], bool] | None = None,
    cover_worker=None,
    video_player=None,
) -> FastAPI:
    opener = opener or default_opener
    reveal = reveal or default_reveal
    tmdb_check = tmdb_check or (lambda key: TmdbClient(key).check())
    app = FastAPI(title="Cineteca", version=FULL_VERSION, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.allowed_hosts = {"127.0.0.1", "localhost", "testserver"}

    @app.middleware("http")
    async def guard(request: Request, call_next):
        host = (request.headers.get("host") or "").split(":")[0]
        if host not in app.state.allowed_hosts:
            return PlainTextResponse("Host non consentito", status_code=403)
        if request.url.path.startswith("/media/"):
            # <audio src> non può mandare header: il gettone arriva nell'indirizzo
            if not hmac.compare_digest(request.query_params.get("t", ""), token):
                return PlainTextResponse("Gettone mancante o errato", status_code=403)
        if request.url.path.startswith("/api/"):
            sent = request.headers.get("x-cineteca", "")
            if not hmac.compare_digest(sent, token):
                return JSONResponse({"detail": "Gettone mancante o errato"}, status_code=403)
        response = await call_next(request)
        if "Cache-Control" not in response.headers:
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
            "ultima_copia": _last_backup(),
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
            "tmdb_configurata": bool(db.get_setting("chiave_tmdb")),
            "benvenuto_visto": _bool(db.get_setting("benvenuto_visto", "0")),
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
        if update.benvenuto_visto is not None:
            db.set_setting("benvenuto_visto", "1" if update.benvenuto_visto else "0")
        if update.chiave_tmdb is not None:
            key = update.chiave_tmdb.strip()
            if not key:
                with db.write() as conn:
                    conn.execute("DELETE FROM impostazioni WHERE chiave = 'chiave_tmdb'")
            else:
                try:
                    ok = tmdb_check(key)
                except NetError as exc:
                    raise HTTPException(503, "Non riesco a verificare la chiave: serve internet") from exc
                if not ok:
                    raise HTTPException(422, "Chiave TMDB non valida")
                db.set_setting("chiave_tmdb", secret.protect(key))
                with db.write() as conn:
                    conn.execute("UPDATE titoli SET tmdb_da_fare = 1 WHERE locandina_fonte IS NOT 'tmdb'")
                if enricher is not None:
                    enricher.wake()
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

    # --- dischi e cartelle --------------------------------------------------------------

    def lib() -> Library:
        if library is None:
            raise HTTPException(503, "La lettura dei dischi non è attiva")
        return library

    def disk_or_404(disco_id: int) -> None:
        if not db.query("SELECT 1 FROM dischi WHERE id = ?", (disco_id,)):
            raise HTTPException(404, "Disco non trovato")

    @app.get("/api/dischi")
    def disks() -> dict[str, Any]:
        l = lib()
        return {"dischi": l.disks(), "lettura": l.status()}

    @app.patch("/api/dischi/{disco_id}")
    def rename_disk(disco_id: int, update: DiskUpdate) -> dict[str, Any]:
        disk_or_404(disco_id)
        lib().rename(disco_id, update.nome)
        return {"ok": True}

    @app.get("/api/dischi/{disco_id}/file")
    def disk_files(disco_id: int, categoria: str | None = None, q: str | None = None,
                   offset: int = 0, limit: int = 100) -> dict[str, Any]:
        disk_or_404(disco_id)
        if categoria and categoria not in CATEGORIES:
            raise HTTPException(422, "Categoria non prevista")
        return lib().files(disco_id, categoria, (q or "").strip() or None, offset, limit)

    @app.get("/api/riepilogo")
    def summary() -> dict[str, Any]:
        return lib().summary()

    @app.post("/api/cartelle", status_code=201)
    def add_folder(body: FolderAdd) -> dict[str, Any]:
        try:
            disco_id = lib().add_folder(body.percorso)
        except FolderError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"id": disco_id}

    @app.post("/api/cartelle/scegli")
    def choose_folder() -> dict[str, Any]:
        if pick_folder is None:
            raise HTTPException(409, "Qui non si può aprire la finestra di scelta: scrivi il percorso")
        path = pick_folder()
        if not path:
            return {"annullato": True}
        try:
            disco_id = lib().add_folder(path)
        except FolderError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"id": disco_id, "percorso": path}

    @app.delete("/api/cartelle/{disco_id}")
    def remove_folder(disco_id: int) -> dict[str, Any]:
        disk_or_404(disco_id)
        try:
            lib().remove_folder(disco_id)
        except FolderError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"ok": True}

    # --- film e serie ---------------------------------------------------------------------

    def title_or_404(titolo_id: int) -> dict:
        detail = catalog.title_detail(db, titolo_id)
        if detail is None:
            raise HTTPException(404, "Scheda non trovata")
        return detail

    def search_status() -> dict:
        return enricher.status() if enricher is not None else {}

    @app.get("/api/film")
    def films(ordine: str = "titolo", q: str | None = None) -> dict[str, Any]:
        return {"film": catalog.films(db, ordine, (q or "").strip() or None), "ricerca": search_status()}

    @app.get("/api/serie")
    def series(q: str | None = None) -> dict[str, Any]:
        return {"serie": catalog.series(db, (q or "").strip() or None), "ricerca": search_status()}

    @app.get("/api/titoli/{titolo_id}")
    def title(titolo_id: int) -> dict[str, Any]:
        return title_or_404(titolo_id)

    @app.get("/api/titoli/{titolo_id}/alternative")
    def alternatives(titolo_id: int, q: str | None = None) -> dict[str, Any]:
        title_or_404(titolo_id)
        if enricher is None:
            raise HTTPException(503, "La ricerca online non è attiva")
        try:
            return {"alternative": enricher.alternatives(titolo_id, q)}
        except NetError as exc:
            raise HTTPException(503, "Per cercare serve internet") from exc

    @app.post("/api/titoli/{titolo_id}/scegli")
    def choose(titolo_id: int, body: ChooseTitle) -> dict[str, Any]:
        title_or_404(titolo_id)
        if enricher is None:
            raise HTTPException(503, "La ricerca online non è attiva")
        try:
            new_id = enricher.choose(titolo_id, body.wikidata_id)
        except NetError as exc:
            raise HTTPException(503, "Per cercare serve internet") from exc
        except LookupError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"id": new_id}

    @app.post("/api/titoli/{titolo_id}/nome")
    def manual_name(titolo_id: int, body: ManualTitle) -> dict[str, Any]:
        title_or_404(titolo_id)
        catalog.set_manual_title(db, titolo_id, body.titolo, body.anno)
        return {"id": titolo_id}

    def file_or_error(file_id: int) -> str:
        rows = db.query(
            "SELECT f.percorso, d.radice, d.percorso AS disco_percorso, d.tipo AS disco_tipo, d.collegato, d.id AS disco_id,"
            f" {catalog.DISK_NAME_SQL} AS disco FROM file f JOIN dischi d ON d.id = f.disco_id WHERE f.id = ?",
            (file_id,),
        )
        if not rows:
            raise HTTPException(404, "File non trovato")
        r = rows[0]
        path = catalog.file_path(r)
        if not r["collegato"] or not path or not os.path.exists(path):
            raise HTTPException(409, detail={"messaggio": f"Collega il disco «{r['disco']}»",
                                             "disco": r["disco"], "disco_id": r["disco_id"]})
        return path

    @app.post("/api/file/{file_id}/apri")
    def open_file(file_id: int, body: OpenFile | None = None) -> dict[str, Any]:
        path = file_or_error(file_id)
        riprendi = body.riprendi if body is not None else True
        kind = db.query("SELECT tipo FROM file WHERE id = ?", (file_id,))[0]["tipo"]
        if kind == "video" and video_player is not None and video_player.available():
            plan = catalog.play_items(db, file_id)
            items = []
            for it in plan[0]:
                try:
                    items.append(VideoItem(it["file_id"], file_or_error(it["file_id"]), it["titolo"]))
                except HTTPException:
                    if not items:
                        raise
                    break   # un episodio successivo non raggiungibile: la lista si ferma lì
            start = 0.0
            if riprendi:
                v = db.query("SELECT posizione, finito FROM visioni WHERE file_id = ?", (file_id,))
                if v and not v[0]["finito"]:
                    start = v[0]["posizione"] or 0.0
            video_player.play(items, start=start, countdown=plan[1], title=items[0].titolo)
            return {"ok": True, "lettore": "cineteca", "da": start}
        try:
            opener(path)
        except OSError as exc:
            raise HTTPException(500, "Windows non ha un programma per aprire questo file") from exc
        return {"ok": True, "lettore": "windows"}

    @app.get("/api/continua")
    def continue_watching() -> dict[str, Any]:
        return {"continua": catalog.continue_watching(db)}

    @app.post("/api/file/{file_id}/cartella")
    def open_folder(file_id: int) -> dict[str, Any]:
        reveal(file_or_error(file_id))
        return {"ok": True}

    # --- musica ---------------------------------------------------------------------------

    def cover_status() -> dict:
        return cover_worker.status() if cover_worker is not None else {}

    @app.get("/api/musica/album")
    def music_albums(q: str | None = None, genere: str | None = None, artista: str | None = None) -> dict[str, Any]:
        return {"album": music.albums(db, (q or "").strip() or None, genere, artista), "copertine": cover_status()}

    @app.get("/api/musica/album/{album_id}")
    def music_album(album_id: int) -> dict[str, Any]:
        detail = music.album_detail(db, album_id)
        if detail is None:
            raise HTTPException(404, "Album non trovato")
        return detail

    @app.get("/api/musica/artisti")
    def music_artists(q: str | None = None) -> dict[str, Any]:
        return {"artisti": music.artists(db, (q or "").strip() or None)}

    @app.get("/api/musica/artisti/{chiave}")
    def music_artist(chiave: str) -> dict[str, Any]:
        detail = music.artist_detail(db, chiave)
        if detail is None:
            raise HTTPException(404, "Artista non trovato")
        return detail

    @app.get("/api/musica/artisti/{chiave}/brani")
    def music_artist_tracks(chiave: str) -> dict[str, Any]:
        return {"brani": music.artist_tracks(db, chiave)}

    @app.get("/api/musica/generi")
    def music_genres() -> dict[str, Any]:
        return {"generi": music.genres(db)}

    @app.get("/media/brani/{file_id}", include_in_schema=False)
    def stream(file_id: int):
        path, row = music.audio_path(db, file_id)
        if row is None:
            raise HTTPException(404)
        if not path or not os.path.exists(path):
            raise HTTPException(409, detail={"messaggio": f"Collega il disco «{row['disco']}»", "disco": row["disco"],
                                             "disco_id": row["disco_id"]})
        types = {".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".aac": "audio/aac", ".flac": "audio/flac",
                 ".ogg": "audio/ogg", ".oga": "audio/ogg", ".opus": "audio/ogg", ".wav": "audio/wav"}
        return FileResponse(path, media_type=types.get(row["estensione"], "application/octet-stream"),
                            headers={"Cache-Control": "no-store"})

    @app.get("/img/copertine/{name}", include_in_schema=False)
    def album_cover(name: str):
        if not POSTER_NAME.match(name):
            raise HTTPException(404)
        folder = getattr(cover_worker, "images_dir", None) or (paths.cache_dir() / "copertine")
        path = folder / name
        if not path.is_file():
            raise HTTPException(404)
        return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "max-age=3600"})

    @app.get("/img/locandine/{name}", include_in_schema=False)
    def poster(name: str):
        if not POSTER_NAME.match(name):
            raise HTTPException(404)
        folder = getattr(enricher, "images_dir", None) or (paths.cache_dir() / "locandine")
        path = folder / name
        if not path.is_file():
            raise HTTPException(404)
        return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "max-age=86400"})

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
