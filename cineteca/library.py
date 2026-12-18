"""Dischi e scansione.

- Il monitor controlla ogni 3 secondi le unità collegate e le cartelle aggiunte a mano.
- Un disco appena collegato (o trovato all'avvio dell'app) entra subito in coda; mentre resta
  collegato viene ripassato ogni ora. Le letture successive alla prima elaborano solo le novità
  (percorso + dimensione + data di modifica).
- Si legge un disco alla volta, con priorità intermedia: il thread di lettura gira sotto la
  priorità normale e fa brevi pause, così il PC resta usabile.
- Fase 1 «elenco»: trova i file audio e video, li classifica dal nome e li salva a gruppi
  (se il disco viene staccato, quello già salvato resta e la lettura riprende al ricollegamento).
- Fase 2 «dettagli»: legge durata e risoluzione dei video nuovi e applica la regola dei 40 minuti.
- I file spariti da un disco collegato si tolgono solo dopo un elenco completo.
- Sola lettura: sui dischi non si scrive mai niente.
"""

from __future__ import annotations

import logging
import os
import sys
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable

from . import audiotags
from . import classify as cls
from . import mediainfo
from .db import Database
from .drives import Volume, default_provider

log = logging.getLogger(__name__)

SKIP_DIRS = {
    "$recycle.bin", "recycler", "system volume information", "windows", "program files",
    "program files (x86)", "programdata", "$windows.~bt", "$windows.~ws", "$sysreset", "recovery",
    "appdata", "msocache", "config.msi", "perflogs", "node_modules", ".git", ".trashes",
    ".spotlight-v100", ".fseventsd", ".temporaryitems",
}
BATCH = 300
_FILE_ATTRIBUTE_HIDDEN = 0x2
_FILE_ATTRIBUTE_SYSTEM = 0x4


class DiskGone(Exception):
    pass


class Cancelled(Exception):
    pass


class FolderError(ValueError):
    pass


@dataclass
class Progress:
    disco_id: int
    nome: str
    fase: str = "elenco"          # elenco, dettagli
    visti: int = 0                # file audio/video incontrati
    nuovi: int = 0
    modificati: int = 0
    rimossi: int = 0
    dettagli_fatti: int = 0
    dettagli_totali: int = 0
    cartella: str = ""


def display_name(row) -> str:
    if row["nome"]:
        return row["nome"]
    if row["tipo"] == "cartella" and row["percorso"]:
        return Path(row["percorso"]).name or row["percorso"]
    if row["etichetta"]:
        return row["etichetta"]
    if row["radice"]:
        return f"Disco {row['radice'].rstrip(os.sep)}"
    return "Disco senza nome"


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def summary_text(film: int, episodi: int, brani: int) -> str:
    parts = []
    if film:
        parts.append(f"{film} film")
    if episodi:
        parts.append(_plural(episodi, "episodio", "episodi"))
    if brani:
        parts.append(_plural(brani, "brano", "brani"))
    if not parts:
        return ""
    text = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " e " + parts[-1]
    total = film + episodi + brani
    return text + (" nuovo" if total == 1 else " nuovi")


def _lower_priority() -> None:
    """Priorità intermedia: sotto la normale per la CPU, senza la modalità «in background» per i dischi."""
    if sys.platform == "win32":
        try:
            import ctypes

            THREAD_PRIORITY_BELOW_NORMAL = -1
            kernel32 = ctypes.windll.kernel32
            kernel32.SetThreadPriority(kernel32.GetCurrentThread(), THREAD_PRIORITY_BELOW_NORMAL)
        except Exception:  # pragma: no cover
            log.debug("Priorità del thread non cambiata", exc_info=True)


class Library:
    def __init__(
        self,
        db: Database,
        provider=None,
        reader: Callable[[str], mediainfo.MediaDetails | None] | None = None,
        tag_reader: Callable[[str], audiotags.AudioTags | None] | None = None,
        notify: Callable[[str], None] | None = None,
        poll_interval: float = 3.0,
        rescan_minutes: int = 60,
        pace_every: int = 400,
        pace_sleep: float = 0.02,
    ):
        self.db = db
        self.provider = provider or default_provider()
        self.reader = reader or mediainfo.read
        self.tag_reader = tag_reader or audiotags.read
        self.notify = notify or (lambda text: None)
        self.poll_interval = poll_interval
        self.rescan_minutes = rescan_minutes
        self.pace_every = pace_every
        self.pace_sleep = pace_sleep

        self._cond = threading.Condition()
        self._queue: list[int] = []
        self._current: Progress | None = None
        self._active: int | None = None   # disco tolto dalla coda e in lettura
        self._cancel = threading.Event()
        self._stop = threading.Event()
        self._connected: dict[int, str] = {}   # disco_id -> radice o percorso
        self._volumes: dict[int, Volume] = {}
        self._threads: list[threading.Thread] = []
        self._detect_lock = threading.RLock()  # rilevamento e cartelle non si accavallano
        self.after_scan: Callable[[], None] | None = None  # es. sveglia la ricerca delle schede

    # --- avvio e arresto ---------------------------------------------------------

    def start(self) -> None:
        with self.db.write() as conn:
            conn.execute("UPDATE dischi SET collegato = 0")
        for target, name in ((self._monitor_loop, "monitor-dischi"), (self._worker_loop, "lettura-dischi")):
            t = threading.Thread(target=target, name=name, daemon=True)
            t.start()
            self._threads.append(t)

    def stop(self, wait: float = 5.0) -> None:
        self._stop.set()
        self._cancel.set()
        with self._cond:
            self._cond.notify_all()
        # si aspetta che i thread finiscano, così nessuno usa il database dopo la chiusura
        for t in self._threads:
            if t is not threading.current_thread():
                t.join(wait)

    def _monitor_loop(self) -> None:
        while not self._stop.is_set():
            try:
                self.detect()
            except Exception:
                log.exception("Errore nel controllo dei dischi")
            self._stop.wait(self.poll_interval)

    def _worker_loop(self) -> None:
        _lower_priority()
        while not self._stop.is_set():
            with self._cond:
                while not self._queue and not self._stop.is_set():
                    self._cond.wait(1.0)
                if self._stop.is_set():
                    return
                disco_id = self._queue.pop(0)
                self._active = disco_id
            try:
                root = self._connected.get(disco_id)
                if root:
                    self.scan(disco_id, root)
            finally:
                with self._cond:
                    self._active = None

    # --- rilevamento ----------------------------------------------------------------

    def detect(self) -> None:
        """Un giro di controllo: aggiorna dischi collegati, scollegati e cartelle; mette in coda le letture."""
        with self._detect_lock:
            self._detect()

    def _detect(self) -> None:
        try:
            volumes = self.provider.list()
        except Exception:
            log.exception("Elenco delle unità non riuscito")
            volumes = []

        new_connected: dict[int, str] = {}
        new_volumes: dict[int, Volume] = {}
        rows = {r["chiave"]: r for r in self.db.query("SELECT * FROM dischi")}

        with self.db.write() as conn:
            for v in volumes:
                row = rows.get(v.chiave)
                if row is None:
                    cur = conn.execute(
                        "INSERT INTO dischi (chiave, tipo, etichetta, radice, file_system, collegato,"
                        " spazio_totale, spazio_usato, ultimo_collegamento)"
                        " VALUES (?, ?, ?, ?, ?, 1, ?, ?, datetime('now'))",
                        (v.chiave, v.tipo, v.etichetta, v.radice, v.file_system, v.totale, v.usato),
                    )
                    disco_id = cur.lastrowid
                    log.info("Nuovo disco: %s (%s) in %s", v.etichetta or v.chiave, v.chiave, v.radice)
                else:
                    disco_id = row["id"]
                    if not row["collegato"] or row["radice"] != v.radice or row["etichetta"] != v.etichetta:
                        conn.execute(
                            "UPDATE dischi SET collegato = 1, radice = ?, etichetta = ?, file_system = ?,"
                            " spazio_totale = ?, spazio_usato = ?, ultimo_collegamento = datetime('now') WHERE id = ?",
                            (v.radice, v.etichetta, v.file_system, v.totale, v.usato, disco_id),
                        )
                new_connected[disco_id] = v.radice
                new_volumes[disco_id] = v

            for row in rows.values():
                if row["tipo"] != "cartella":
                    continue
                present = bool(row["percorso"]) and os.path.isdir(row["percorso"])
                if present:
                    new_connected[row["id"]] = row["percorso"]
                if bool(row["collegato"]) != present:
                    conn.execute(
                        "UPDATE dischi SET collegato = ?, ultimo_collegamento = CASE WHEN ? THEN datetime('now')"
                        " ELSE ultimo_collegamento END WHERE id = ?",
                        (int(present), int(present), row["id"]),
                    )

            gone = set(self._connected) - set(new_connected)
            for disco_id in gone:
                conn.execute("UPDATE dischi SET collegato = 0 WHERE id = ?", (disco_id,))

        for disco_id in gone:
            log.info("Disco scollegato: %s", disco_id)
            if self._current and self._current.disco_id == disco_id:
                self._cancel.set()
            with self._cond:
                if disco_id in self._queue:
                    self._queue.remove(disco_id)

        newly = set(new_connected) - set(self._connected)
        self._connected = new_connected
        self._volumes = new_volumes
        for disco_id in sorted(newly):
            self.enqueue(disco_id)

        # Ripasso orario dei dischi rimasti collegati
        stale = self.db.query(
            "SELECT id FROM dischi WHERE collegato = 1 AND (ultima_scansione IS NULL"
            " OR ultima_scansione < datetime('now', ?))",
            (f"-{int(self.rescan_minutes)} minutes",),
        )
        for row in stale:
            self.enqueue(row["id"])

    def enqueue(self, disco_id: int) -> None:
        with self._cond:
            busy = self._active == disco_id or (self._current is not None and self._current.disco_id == disco_id)
            if disco_id not in self._queue and not busy:
                self._queue.append(disco_id)
                self._cond.notify_all()

    # --- lettura di un disco ------------------------------------------------------------

    def scan(self, disco_id: int, root: str) -> str:
        rows = self.db.query("SELECT * FROM dischi WHERE id = ?", (disco_id,))
        if not rows:
            return "errore"
        progress = Progress(disco_id=disco_id, nome=display_name(rows[0]))
        self._cancel.clear()
        self._current = progress
        last_id = self.db.query("SELECT COALESCE(MAX(id), 0) FROM file")[0][0]
        with self.db.write() as conn:
            scan_id = conn.execute("INSERT INTO scansioni (disco_id) VALUES (?)", (disco_id,)).lastrowid
        log.info("Lettura di %s (%s)", progress.nome, root)
        esito, messaggio = "completa", None
        try:
            self._walk(disco_id, root, progress)
            self._details(disco_id, root, progress)
        except (Cancelled, DiskGone):
            esito, messaggio = "interrotta", "disco scollegato o lettura fermata"
        except Exception as exc:
            log.exception("Lettura di %s non riuscita", progress.nome)
            esito, messaggio = "errore", repr(exc)
        finally:
            self._finish(disco_id, scan_id, progress, esito, messaggio)

        if esito == "completa":
            counts = self.db.query(
                "SELECT SUM(categoria = 'film' AND COALESCE(parte, 1) = 1) AS film,"
                " SUM(categoria = 'episodio') AS episodi, SUM(categoria = 'brano') AS brani"
                " FROM file WHERE disco_id = ? AND id > ?",
                (disco_id, last_id),
            )[0]
            text = summary_text(counts["film"] or 0, counts["episodi"] or 0, counts["brani"] or 0)
            if text:
                try:
                    self.notify(f"{progress.nome}: {text}")
                except Exception:  # pragma: no cover
                    log.debug("Notifica non mostrata", exc_info=True)
        log.info("Lettura di %s: %s (%s nuovi, %s modificati, %s tolti)", progress.nome, esito,
                 progress.nuovi, progress.modificati, progress.rimossi)
        if self.after_scan is not None:
            try:
                self.after_scan()
            except Exception:  # pragma: no cover
                log.debug("after_scan non riuscito", exc_info=True)
        return esito

    def _finish(self, disco_id: int, scan_id: int, progress: Progress, esito: str, messaggio: str | None) -> None:
        vol = self._volumes.get(disco_id)
        with self.db.write() as conn:
            conn.execute(
                "UPDATE scansioni SET fine = datetime('now'), esito = ?, nuovi = ?, modificati = ?, rimossi = ?,"
                " totale = ?, messaggio = ? WHERE id = ?",
                (esito, progress.nuovi, progress.modificati, progress.rimossi, progress.visti, messaggio, scan_id),
            )
            conn.execute(
                "UPDATE dischi SET ultima_scansione = datetime('now'), esito_scansione = ? WHERE id = ?",
                (esito, disco_id),
            )
            if vol is not None and esito == "completa":
                usage = _disk_usage(vol.radice)
                if usage:
                    conn.execute("UPDATE dischi SET spazio_totale = ?, spazio_usato = ? WHERE id = ?", (*usage, disco_id))
            # tieni solo le ultime 50 letture per disco
            conn.execute(
                "DELETE FROM scansioni WHERE disco_id = ? AND id NOT IN"
                " (SELECT id FROM scansioni WHERE disco_id = ? ORDER BY id DESC LIMIT 50)",
                (disco_id, disco_id),
            )
        self._current = None

    def _check(self, root: str) -> None:
        if self._cancel.is_set() or self._stop.is_set():
            raise Cancelled()

    def _walk(self, disco_id: int, root: str, progress: Progress) -> None:
        existing = {
            r["percorso"]: (r["id"], r["dimensione"], r["modificato"])
            for r in self.db.query("SELECT id, percorso, dimensione, modificato FROM file WHERE disco_id = ?", (disco_id,))
        }
        seen: set[str] = set()
        inserts: list[tuple] = []
        updates: list[tuple] = []
        root_path = os.path.abspath(root)
        stack = [root_path]
        since_pause = 0

        def flush() -> None:
            if not inserts and not updates:
                return
            with self.db.write() as conn:
                conn.executemany(
                    "INSERT INTO file (disco_id, percorso, nome, estensione, tipo, dimensione, modificato, categoria,"
                    " motivo, titolo, anno, serie, stagione, episodio, parte, dvd)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
                    " ON CONFLICT (disco_id, percorso) DO NOTHING",
                    inserts,
                )
                conn.executemany(
                    "UPDATE file SET nome = ?, estensione = ?, tipo = ?, dimensione = ?, modificato = ?, categoria = ?,"
                    " motivo = ?, titolo = ?, anno = ?, serie = ?, stagione = ?, episodio = ?, parte = ?, dvd = ?,"
                    " durata = NULL, larghezza = NULL, altezza = NULL, lingue_audio = NULL, dettagli_letti = 0,"
                    " aggiornato_il = datetime('now') WHERE id = ?",
                    updates,
                )
            inserts.clear()
            updates.clear()

        while stack:
            self._check(root)
            folder = stack.pop()
            progress.cartella = os.path.relpath(folder, root_path).replace(os.sep, "/") if folder != root_path else ""
            try:
                with os.scandir(folder) as it:
                    entries = list(it)
            except OSError:
                if not os.path.isdir(root_path):
                    raise DiskGone()
                continue  # cartella protetta o rovinata: si salta

            media = []
            subdirs = []
            for entry in entries:
                try:
                    if entry.is_dir(follow_symlinks=False):
                        if not self._skip_dir(entry):
                            subdirs.append(entry.path)
                    elif entry.is_file(follow_symlinks=False):
                        kind = cls.kind_of(entry.name)
                        if kind:
                            st = entry.stat(follow_symlinks=False)
                            media.append((entry, kind, st.st_size, st.st_mtime))
                except OSError:
                    continue
            stack.extend(sorted(subdirs, reverse=True))

            dvd_main = None
            if os.path.basename(folder).upper() == "VIDEO_TS":
                dvd_main = cls.pick_dvd_main([(e.name, size) for e, _, size, _ in media])

            for entry, kind, size, mtime in media:
                rel = os.path.relpath(entry.path, root_path).replace(os.sep, "/")
                seen.add(rel)
                progress.visti += 1
                old = existing.get(rel)
                if old and old[1] == size and abs(old[2] - mtime) < 2:
                    continue
                g = cls.classify(rel, size)
                if dvd_main is not None and g.dvd and g.extra.get("vts") not in (None, dvd_main):
                    g = cls.Guess("ignorato", "contenuto extra del DVD")
                values = (
                    entry.name, os.path.splitext(entry.name)[1].lower(), kind, size, mtime, g.categoria, g.motivo,
                    g.titolo, g.anno, g.serie, g.stagione, g.episodio, g.parte, int(g.dvd),
                )
                if old:
                    updates.append((*values, old[0]))
                    progress.modificati += 1
                else:
                    inserts.append((disco_id, rel, *values))
                    progress.nuovi += 1
            if len(inserts) + len(updates) >= BATCH:
                flush()

            since_pause += len(entries)
            if since_pause >= self.pace_every:
                since_pause = 0
                time.sleep(self.pace_sleep)
        flush()

        removed = [info[0] for path, info in existing.items() if path not in seen]
        if removed:
            with self.db.write() as conn:
                for i in range(0, len(removed), 500):
                    chunk = removed[i:i + 500]
                    conn.execute(f"DELETE FROM file WHERE id IN ({','.join('?' * len(chunk))})", chunk)
            progress.rimossi = len(removed)

    @staticmethod
    def _skip_dir(entry: os.DirEntry) -> bool:
        name = entry.name.lower()
        if name in SKIP_DIRS or name.startswith("$"):
            return True
        if sys.platform == "win32":
            try:
                attrs = entry.stat(follow_symlinks=False).st_file_attributes
            except OSError:
                return True
            hidden_system = _FILE_ATTRIBUTE_HIDDEN | _FILE_ATTRIBUTE_SYSTEM
            if attrs & hidden_system == hidden_system:
                return True
        return False

    def _details(self, disco_id: int, root: str, progress: Progress) -> None:
        rows = self.db.query(
            "SELECT id, percorso, categoria, dvd, estensione, tipo FROM file"
            " WHERE disco_id = ? AND dettagli_letti = 0 ORDER BY tipo DESC, id",
            (disco_id,),
        )
        progress.fase = "dettagli"
        progress.dettagli_totali = len(rows)
        progress.dettagli_fatti = 0
        video: list[tuple] = []
        audio: list[tuple] = []

        def flush() -> None:
            if not video and not audio:
                return
            with self.db.write() as conn:
                conn.executemany(
                    "UPDATE file SET durata = ?, larghezza = ?, altezza = ?, lingue_audio = ?, categoria = ?,"
                    " motivo = COALESCE(?, motivo), dettagli_letti = ?, aggiornato_il = datetime('now') WHERE id = ?",
                    video,
                )
                conn.executemany(
                    "UPDATE file SET titolo = ?, artista = ?, album = ?, artista_album = ?, traccia = ?, disco_num = ?,"
                    " anno = ?, genere = ?, durata = ?, raccolta = ?, dettagli_letti = ?, album_id = NULL,"
                    " aggiornato_il = datetime('now') WHERE id = ?",
                    audio,
                )
            video.clear()
            audio.clear()

        for row in rows:
            self._check(root)
            progress.cartella = os.path.dirname(row["percorso"])
            full = os.path.join(root, *row["percorso"].split("/"))
            if row["tipo"] == "audio":
                if row["categoria"] == "ignorato":
                    audio.append((None, None, None, None, None, None, None, None, None, 0, 1, row["id"]))
                else:
                    read_tags = self.tag_reader(full)
                    if read_tags is None and not os.path.isdir(root):
                        raise DiskGone()
                    t = audiotags.merge(read_tags, audiotags.from_path(row["percorso"]))
                    audio.append((t.titolo, t.artista, t.album, t.artista_album, t.traccia, t.disco_num, t.anno,
                                  t.genere, t.durata, int(t.raccolta), 1 if read_tags is not None else 2, row["id"]))
            elif row["categoria"] == "ignorato":
                video.append((None, None, None, None, row["categoria"], None, 1, row["id"]))
            elif row["estensione"] == ".iso":
                video.append((None, None, None, None, row["categoria"], None, 2, row["id"]))
            else:
                details = self.reader(full)
                if details is None:
                    if not os.path.isdir(root):
                        raise DiskGone()
                    video.append((None, None, None, None, row["categoria"], None, 2, row["id"]))
                else:
                    categoria, motivo = cls.apply_duration(row["categoria"], details.durata, bool(row["dvd"]))
                    video.append((details.durata, details.larghezza, details.altezza, details.lingue_audio,
                                  categoria, motivo, 1, row["id"]))
                time.sleep(self.pace_sleep / 4)
            progress.dettagli_fatti += 1
            if len(video) + len(audio) >= 50:
                flush()
        flush()

    # --- stato e consultazione per l'interfaccia ---------------------------------------------

    def status(self) -> dict:
        current = asdict(self._current) if self._current else None
        with self._cond:
            queue = list(self._queue)
        names = {}
        if queue:
            rows = self.db.query(
                f"SELECT * FROM dischi WHERE id IN ({','.join('?' * len(queue))})", tuple(queue)
            )
            names = {r["id"]: display_name(r) for r in rows}
        return {
            "in_corso": current,
            "in_coda": [{"id": q, "nome": names.get(q, "")} for q in queue],
        }

    def disks(self) -> list[dict]:
        rows = self.db.query(
            "SELECT d.*,"
            " COALESCE(SUM(f.categoria = 'film' AND COALESCE(f.parte, 1) = 1), 0) AS n_film,"
            " COALESCE(SUM(f.categoria = 'episodio'), 0) AS n_episodi,"
            " COUNT(DISTINCT CASE WHEN f.categoria = 'episodio' THEN f.serie END) AS n_serie,"
            " COALESCE(SUM(f.categoria = 'brano'), 0) AS n_brani,"
            " COALESCE(SUM(f.categoria = 'ignorato'), 0) AS n_ignorati"
            " FROM dischi d LEFT JOIN file f ON f.disco_id = d.id"
            " GROUP BY d.id ORDER BY d.tipo = 'cartella', d.collegato DESC, d.id"
        )
        current_id = self._current.disco_id if self._current else None
        with self._cond:
            queue = list(self._queue)
        result = []
        for r in rows:
            item = {k: r[k] for k in r.keys() if k != "chiave"}
            item["nome_visibile"] = display_name(r)
            item["in_lettura"] = r["id"] == current_id
            item["in_coda"] = r["id"] in queue
            result.append(item)
        return result

    def files(self, disco_id: int, categoria: str | None = None, q: str | None = None,
              offset: int = 0, limit: int = 100) -> dict:
        where = ["disco_id = ?"]
        params: list = [disco_id]
        if categoria:
            where.append("categoria = ?")
            params.append(categoria)
        if q:
            where.append("(percorso LIKE ? OR titolo LIKE ? OR serie LIKE ?)")
            like = f"%{q}%"
            params += [like, like, like]
        clause = " AND ".join(where)
        total = self.db.query(f"SELECT COUNT(*) FROM file WHERE {clause}", tuple(params))[0][0]
        rows = self.db.query(
            f"SELECT id, percorso, nome, tipo, dimensione, categoria, motivo, titolo, anno, serie, stagione,"
            f" episodio, parte, durata, larghezza, altezza, lingue_audio, dettagli_letti"
            f" FROM file WHERE {clause} ORDER BY percorso COLLATE NOCASE LIMIT ? OFFSET ?",
            (*params, max(1, min(limit, 500)), max(0, offset)),
        )
        return {"totale": total, "file": [dict(r) for r in rows]}

    def summary(self) -> dict:
        r = self.db.query(
            "SELECT COALESCE(SUM(categoria = 'film' AND COALESCE(parte, 1) = 1), 0) AS film,"
            " COALESCE(SUM(categoria = 'episodio'), 0) AS episodi,"
            " COUNT(DISTINCT CASE WHEN categoria = 'episodio' THEN serie END) AS serie,"
            " COALESCE(SUM(categoria = 'brano'), 0) AS brani FROM file"
        )[0]
        d = self.db.query("SELECT COUNT(*) AS dischi, COALESCE(SUM(collegato), 0) AS collegati FROM dischi")[0]
        return {**dict(r), **dict(d)}

    def rename(self, disco_id: int, nome: str | None) -> None:
        clean = (nome or "").strip()[:60] or None
        with self.db.write() as conn:
            conn.execute("UPDATE dischi SET nome = ? WHERE id = ?", (clean, disco_id))

    # --- cartelle aggiunte a mano ------------------------------------------------------------

    def add_folder(self, path: str) -> int:
        with self._detect_lock:
            return self._add_folder(path)

    def _add_folder(self, path: str) -> int:
        if not path or not path.strip():
            raise FolderError("Scegli una cartella")
        full = os.path.abspath(os.path.expanduser(path.strip().strip('"')))
        if not os.path.isdir(full):
            raise FolderError("Questa cartella non esiste")
        norm = os.path.normcase(full.rstrip("\\/")) or os.path.normcase(full)
        if Path(full).anchor and os.path.normcase(Path(full).anchor.rstrip("\\/")) == norm:
            raise FolderError("Scegli una cartella, non un disco intero")
        for vol in self.provider.list():
            root = os.path.normcase(os.path.abspath(vol.radice).rstrip("\\/"))
            if norm == root or norm.startswith(root + os.sep.lower()) or norm.startswith(root + os.sep):
                raise FolderError(f"Questa cartella è sul disco «{vol.etichetta or vol.radice}», che Cineteca legge già da sola")
        for row in self.db.query("SELECT id, percorso FROM dischi WHERE tipo = 'cartella'"):
            other = os.path.normcase(row["percorso"].rstrip("\\/"))
            if norm == other:
                raise FolderError("Questa cartella c'è già")
            if norm.startswith(other + os.sep) or other.startswith(norm + os.sep):
                raise FolderError("Questa cartella è dentro un'altra cartella già aggiunta (o la contiene)")
        with self.db.write() as conn:
            disco_id = conn.execute(
                "INSERT INTO dischi (chiave, tipo, percorso, collegato, ultimo_collegamento)"
                " VALUES (?, 'cartella', ?, 1, datetime('now'))",
                (f"DIR:{norm}", full),
            ).lastrowid
        self._connected[disco_id] = full
        self.enqueue(disco_id)
        log.info("Cartella aggiunta: %s", full)
        return disco_id

    def remove_folder(self, disco_id: int) -> None:
        rows = self.db.query("SELECT tipo FROM dischi WHERE id = ?", (disco_id,))
        if not rows or rows[0]["tipo"] != "cartella":
            raise FolderError("Si possono togliere solo le cartelle aggiunte a mano")
        if self._current and self._current.disco_id == disco_id:
            self._cancel.set()
            for _ in range(50):
                if self._current is None:
                    break
                time.sleep(0.1)
        with self._detect_lock:
            with self._cond:
                if disco_id in self._queue:
                    self._queue.remove(disco_id)
            self._connected.pop(disco_id, None)
            with self.db.write() as conn:
                conn.execute("DELETE FROM dischi WHERE id = ?", (disco_id,))


def _disk_usage(root: str) -> tuple[int, int] | None:
    try:
        import psutil

        u = psutil.disk_usage(root)
        return u.total, u.used
    except Exception:
        return None
