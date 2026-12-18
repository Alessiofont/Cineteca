"""Ricerca delle schede online, in sottofondo.

Ogni 10 secondi (o subito quando arrivano titoli nuovi) collega i file alle schede e cerca online
quelle ancora da cercare, una alla volta:
  1. Wikidata: candidati filtrati per tipo, punteggio su titolo, anno e durata → miglior ipotesi.
  2. Trama dal riassunto di Wikipedia e locandina da Commons, se c'è.
  3. TMDB, se in Impostazioni c'è una chiave: locandina e trama in italiano (hanno la precedenza).
Senza internet le schede restano col nome del file e si riprova più tardi (dopo 3 errori di rete
di fila si aspettano 5 minuti). Le schede corrette a mano non vengono più toccate.
"""

from __future__ import annotations

import io
import logging
import threading
import time
from pathlib import Path
from typing import Callable

from . import catalog, paths, secret
from .db import Database
from .net import HttpClient, NetError, NotFound
from .tmdb import TmdbClient
from .wikidata import Candidate, WikidataClient

log = logging.getLogger(__name__)

MIN_SCORE = 0.45
RETRY_ERRORS_MINUTES = 20
OFFLINE_PAUSE = 300
BATCH = 20


def posters_dir() -> Path:
    path = paths.cache_dir() / "locandine"
    path.mkdir(parents=True, exist_ok=True)
    return path


class Enricher:
    def __init__(
        self,
        db: Database,
        wikidata: WikidataClient | None = None,
        tmdb_factory: Callable[[str], TmdbClient] | None = None,
        http: HttpClient | None = None,
        poll_interval: float = 10.0,
        images_dir: Path | None = None,
    ):
        self.db = db
        self.http = http or HttpClient(pause=0.2)
        self.wikidata = wikidata or WikidataClient(self.http)
        self.tmdb_factory = tmdb_factory or (lambda key: TmdbClient(key, self.http))
        self.poll_interval = poll_interval
        self.images_dir = images_dir
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.current: str | None = None
        self.offline_until = 0.0
        self.last_error: str | None = None
        self._net_errors = 0

    # --- thread -----------------------------------------------------------------

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="schede-online", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()

    def wake(self) -> None:
        self._wake.set()

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                catalog.link_files(self.db)
                if time.monotonic() >= self.offline_until:
                    while not self._stop.is_set() and self.run_batch() and time.monotonic() >= self.offline_until:
                        pass
            except Exception:
                log.exception("Errore nella ricerca delle schede")
            self._wake.wait(self.poll_interval)
            self._wake.clear()

    # --- lavoro -------------------------------------------------------------------

    def tmdb(self) -> TmdbClient | None:
        key = secret.unprotect(self.db.get_setting("chiave_tmdb"))
        return self.tmdb_factory(key) if key else None

    def pending(self, limit: int = BATCH) -> list:
        return self.db.query(
            "SELECT * FROM titoli WHERE corretto_a_mano = 0 AND (stato = 'da_cercare'"
            " OR (stato = 'errore' AND (ultimo_tentativo IS NULL OR ultimo_tentativo < datetime('now', ?))))"
            " UNION SELECT * FROM titoli WHERE tmdb_da_fare = 1 ORDER BY id LIMIT ?",
            (f"-{RETRY_ERRORS_MINUTES} minutes", limit),
        )

    def run_batch(self) -> int:
        """Elabora un gruppo di schede. Restituisce quante ne ha elaborate."""
        rows = self.pending()
        done = 0
        for row in rows:
            if self._stop.is_set():
                break
            self.current = row["titolo"]
            try:
                if row["stato"] in ("da_cercare", "errore") and not row["corretto_a_mano"]:
                    self.resolve(row)
                else:
                    self.tmdb_pass(row)
                self._net_errors = 0
                self.last_error = None
            except NetError as exc:
                self._net_errors += 1
                self.last_error = str(exc)
                with self.db.write() as conn:
                    conn.execute(
                        "UPDATE titoli SET stato = CASE WHEN stato = 'da_cercare' THEN 'errore' ELSE stato END,"
                        " tentativi = tentativi + 1, ultimo_tentativo = datetime('now') WHERE id = ?",
                        (row["id"],),
                    )
                log.info("Ricerca online non riuscita per «%s»: %s", row["titolo"], exc)
                if self._net_errors >= 3:
                    log.warning("Internet sembra assente: riprovo fra %s minuti", OFFLINE_PAUSE // 60)
                    self.offline_until = time.monotonic() + OFFLINE_PAUSE
                    self._net_errors = 0
                    break
            finally:
                self.current = None
            done += 1
        return done

    def _duration_min(self, titolo_id: int) -> float | None:
        r = self.db.query("SELECT AVG(durata) FROM file WHERE titolo_id = ? AND durata > 0 AND COALESCE(parte, 1) = 1", (titolo_id,))
        value = r[0][0] if r else None
        return value / 60 if value else None

    def resolve(self, row) -> int:
        kind = row["tipo"]
        candidates = self.wikidata.search(row["titolo"], kind, row["anno"], self._duration_min(row["id"]))
        best = candidates[0] if candidates and candidates[0].punteggio >= MIN_SCORE else None
        if best is None:
            log.info("Nessuna scheda online per «%s» (%s)", row["titolo"], kind)
            data = self._tmdb_data(kind, row["titolo"], row["anno"], None)
            with self.db.write() as conn:
                conn.execute(
                    "UPDATE titoli SET stato = 'non_trovato', tentativi = tentativi + 1, ultimo_tentativo = datetime('now'),"
                    " tmdb_da_fare = 0 WHERE id = ?",
                    (row["id"],),
                )
            if data:
                catalog.apply_match(self.db, row["id"], {**data, "wikidata_id": None})
            return row["id"]
        return self.apply_candidate(row["id"], best, kind)

    def apply_candidate(self, titolo_id: int, c: Candidate, kind: str, manual: bool = False) -> int:
        data = {
            "wikidata_id": c.wikidata_id, "tmdb_id": c.tmdb_id, "imdb_id": c.imdb_id, "titolo": c.titolo,
            "titolo_originale": c.titolo_originale if c.titolo_originale and c.titolo_originale != c.titolo else None,
            "anno": c.anno, "generi": c.generi, "regia": c.regia, "attori": c.attori, "durata_min": c.durata_min,
        }
        trama = self.wikidata.summary(c)
        if trama:
            data["trama"], data["trama_fonte"] = trama, "wikipedia"
        poster = self.wikidata.poster_url(c)
        if poster:
            name = self._save_poster(poster, c.wikidata_id)
            if name:
                data["locandina"], data["locandina_fonte"] = name, "commons"
        extra = self._tmdb_data(kind, c.titolo, c.anno, c.tmdb_id, c.wikidata_id)
        if extra:
            data.update({k: v for k, v in extra.items() if v and k in ("trama", "trama_fonte", "locandina", "locandina_fonte", "tmdb_id")})
            if not data.get("generi") and extra.get("generi"):
                data["generi"] = extra["generi"]
        result = catalog.apply_match(self.db, titolo_id, data, manual=manual)
        with self.db.write() as conn:
            conn.execute("UPDATE titoli SET tmdb_da_fare = 0, tentativi = tentativi + 1 WHERE id = ?", (result,))
        log.info("Scheda «%s» → %s (%s)", c.titolo, c.wikidata_id, round(c.punteggio, 2))
        return result

    def tmdb_pass(self, row) -> None:
        data = self._tmdb_data(row["tipo"], row["titolo"], row["anno"], row["tmdb_id"], row["wikidata_id"])
        with self.db.write() as conn:
            conn.execute("UPDATE titoli SET tmdb_da_fare = 0 WHERE id = ?", (row["id"],))
        if data:
            keep = {k: v for k, v in data.items() if k in ("trama", "trama_fonte", "locandina", "locandina_fonte", "tmdb_id") and v}
            if row["generi"] is None and data.get("generi"):
                keep["generi"] = data["generi"]
            if keep:
                keep["wikidata_id"] = None
                catalog.apply_match(self.db, row["id"], keep, manual=bool(row["corretto_a_mano"]))

    def _tmdb_data(self, kind: str, title: str, year, tmdb_id, qid: str | None = None) -> dict | None:
        client = self.tmdb()
        if client is None:
            return None
        try:
            found = client.find(kind, title, year, tmdb_id)
        except NotFound:
            return None
        if not found:
            return None
        out = {"tmdb_id": found["tmdb_id"], "generi": found.get("generi") or None}
        if found.get("trama"):
            out["trama"], out["trama_fonte"] = found["trama"], "tmdb"
        if found.get("locandina_url"):
            name = self._save_poster(found["locandina_url"], f"tmdb-{kind}-{found['tmdb_id']}")
            if name:
                out["locandina"], out["locandina_fonte"] = name, "tmdb"
        return out

    def _save_poster(self, url: str, stem: str) -> str | None:
        folder = self.images_dir or posters_dir()
        folder.mkdir(parents=True, exist_ok=True)
        name = f"{stem}.jpg"
        target = folder / name
        if target.exists() and target.stat().st_size > 0:
            return name
        try:
            raw = self.http.get(url)
        except NotFound:
            return None
        try:
            from PIL import Image

            img = Image.open(io.BytesIO(raw))
            img = img.convert("RGB")
            if img.width > 500:
                img = img.resize((500, max(1, round(img.height * 500 / img.width))), Image.LANCZOS)
            tmp = target.with_suffix(".tmp")
            img.save(tmp, "JPEG", quality=85)
            tmp.replace(target)
        except Exception:
            log.info("Locandina non valida: %s", url)
            return None
        return name

    # --- correzioni a mano ---------------------------------------------------------

    def alternatives(self, titolo_id: int, query: str | None = None, limit: int = 5) -> list[dict]:
        row = self.db.query("SELECT * FROM titoli WHERE id = ?", (titolo_id,))
        if not row:
            return []
        r = row[0]
        text = (query or "").strip() or r["titolo"]
        year = None if query else r["anno"]
        found = self.wikidata.search(text, r["tipo"], year, self._duration_min(titolo_id), limit=limit + 2)
        return [c.to_public() for c in found[:limit]]

    def choose(self, titolo_id: int, wikidata_id: str) -> int:
        row = self.db.query("SELECT tipo FROM titoli WHERE id = ?", (titolo_id,))
        if not row:
            raise LookupError("Scheda non trovata")
        c = self.wikidata.details(wikidata_id, row[0]["tipo"])
        if c is None:
            raise LookupError("Questo titolo non è un film o una serie su Wikidata")
        c.punteggio = 1.0
        return self.apply_candidate(titolo_id, c, row[0]["tipo"], manual=True)

    def status(self) -> dict:
        s = catalog.summary(self.db)
        return {
            "da_cercare": s["da_cercare"],
            "in_corso": self.current,
            "senza_rete": time.monotonic() < self.offline_until,
            "ultimo_errore": self.last_error,
            "tmdb": bool(self.db.get_setting("chiave_tmdb")),
        }
