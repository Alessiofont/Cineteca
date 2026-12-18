"""Musica: album (uno per album anche con più copie su più dischi), artisti, generi e brani.

Raggruppamento: i brani di una stessa cartella con lo stesso album formano un album.
- Se hanno un «artista dell'album» nei tag, l'album è suo (o «Artisti vari» se è una raccolta).
- Altrimenti, se tutti i brani hanno lo stesso artista, l'album è suo; se gli artisti sono diversi è una raccolta («Artisti vari»).
La chiave dell'album è artista + titolo normalizzati: lo stesso album su due dischi diventa una sola scheda.
"""

from __future__ import annotations

import logging
from collections import Counter

from .audiotags import VARIOUS, is_various
from .catalog import DISK_NAME_SQL, file_path
from .db import Database
from .wikidata import normalize

log = logging.getLogger(__name__)

# Formati che la finestra di Cineteca (WebView2) riproduce da sola; gli altri si aprono con Windows
PLAYABLE = {".mp3", ".m4a", ".aac", ".flac", ".ogg", ".oga", ".opus", ".wav"}
NO_ALBUM = "Senza album"


def album_key(artist: str, title: str) -> str:
    return f"{normalize(artist) or '?'}|{normalize(title) or '?'}"


def artist_key(name: str | None) -> str:
    return normalize(name) or "?"


def _folder(path: str) -> str:
    return path.rsplit("/", 1)[0] if "/" in path else ""


def link_audio(db: Database) -> int:
    """Collega agli album i brani con i tag letti; toglie gli album vuoti."""
    pending = db.query(
        "SELECT id, disco_id, percorso, album FROM file WHERE tipo = 'audio' AND categoria = 'brano'"
        " AND album_id IS NULL AND dettagli_letti > 0"
    )
    if not pending:
        with db.write() as conn:
            conn.execute("DELETE FROM album WHERE NOT EXISTS (SELECT 1 FROM file WHERE file.album_id = album.id)")
        return 0
    groups: dict[tuple, list[int]] = {}
    for r in pending:
        groups.setdefault((r["disco_id"], _folder(r["percorso"]), normalize(r["album"])), []).append(r["id"])

    linked = 0
    touched: set[int] = set()
    with db.write() as conn:
        # tutti i brani dei dischi coinvolti, letti una volta sola e divisi per cartella + album
        by_group: dict[tuple, list] = {}
        for disco_id in {k[0] for k in groups}:
            for r in conn.execute(
                "SELECT id, percorso, titolo, artista, album, artista_album, anno, genere, raccolta FROM file"
                " WHERE disco_id = ? AND tipo = 'audio' AND categoria = 'brano'",
                (disco_id,),
            ):
                by_group.setdefault((disco_id, _folder(r["percorso"]), normalize(r["album"])), []).append(r)
        for (disco_id, folder, album_norm), ids in groups.items():
            # tutti i brani di quella cartella con quell'album (anche già collegati) decidono l'artista
            rows = by_group.get((disco_id, folder, album_norm), [])
            title = next((r["album"] for r in rows if r["album"]), None) or NO_ALBUM
            album_artists = {r["artista_album"] for r in rows if r["artista_album"]}
            artists = {normalize(r["artista"]) for r in rows if r["artista"]}
            compilation = any(r["raccolta"] for r in rows) or any(is_various(a) for a in album_artists)
            if compilation:
                artist = VARIOUS
            elif len(album_artists) == 1:
                artist = next(iter(album_artists))
            elif len(artists) <= 1:
                artist = next((r["artista"] for r in rows if r["artista"]), None) or "Artista sconosciuto"
            else:
                artist, compilation = VARIOUS, True
            if title == NO_ALBUM and artist == VARIOUS:
                # brani sciolti di artisti diversi nella stessa cartella: un «album» per artista
                for r in rows:
                    if r["id"] in ids:
                        touched.add(_attach(conn, [r["id"]], r["artista"] or "Artista sconosciuto", NO_ALBUM, False, [r]))
                        linked += 1
                continue
            touched.add(_attach(conn, ids, artist, title, compilation, rows))
            linked += len(ids)
        # anno e genere da tutti i brani dell'album (le copie possono avere tag diversi)
        for album_id in touched:
            tracks = conn.execute("SELECT anno, genere FROM file WHERE album_id = ?", (album_id,)).fetchall()
            years = [t["anno"] for t in tracks if t["anno"]]
            genres = Counter(t["genere"] for t in tracks if t["genere"])
            conn.execute(
                "UPDATE album SET anno = ?, genere = ? WHERE id = ?",
                (min(years) if years else None, genres.most_common(1)[0][0] if genres else None, album_id),
            )
        conn.execute("DELETE FROM album WHERE NOT EXISTS (SELECT 1 FROM file WHERE file.album_id = album.id)")
    return linked


def _attach(conn, ids: list[int], artist: str, title: str, compilation: bool, rows) -> int:
    """Collega i brani all'album (creandolo se serve) e restituisce l'id dell'album."""
    key = album_key(artist, title)
    found = conn.execute("SELECT id FROM album WHERE chiave = ?", (key,)).fetchone()
    years = [r["anno"] for r in rows if r["anno"]]
    genres = Counter(r["genere"] for r in rows if r["genere"])
    if found:
        album_id = found[0]
    else:
        album_id = conn.execute(
            "INSERT INTO album (chiave, titolo, artista, raccolta, anno, genere) VALUES (?, ?, ?, ?, ?, ?)",
            (key, title, artist, int(compilation), min(years) if years else None,
             genres.most_common(1)[0][0] if genres else None),
        ).lastrowid
    conn.executemany("UPDATE file SET album_id = ? WHERE id = ?", [(album_id, i) for i in ids])
    return album_id


# --- consultazione --------------------------------------------------------------------------

def cover_url(row) -> str | None:
    return f"/img/copertine/{row['copertina']}" if row["copertina"] else None


def albums(db: Database, q: str | None = None, genere: str | None = None, artista: str | None = None) -> list[dict]:
    where = ["1 = 1"]
    params: list = []
    if q:
        where.append("(a.titolo LIKE ? OR a.artista LIKE ? OR EXISTS (SELECT 1 FROM file x WHERE x.album_id = a.id"
                     " AND (x.titolo LIKE ? OR x.artista LIKE ?)))")
        params += [f"%{q}%"] * 4
    if genere:
        where.append("a.genere = ?")
        params.append(genere)
    rows = db.query(
        f"SELECT a.*, MAX(d.collegato) AS collegato, COUNT(DISTINCT COALESCE(f.disco_num, 1) || ':' ||"
        f" COALESCE(f.traccia, f.id)) AS n_brani FROM album a JOIN file f ON f.album_id = a.id"
        f" JOIN dischi d ON d.id = f.disco_id WHERE {' AND '.join(where)}"
        f" GROUP BY a.id ORDER BY a.titolo COLLATE NOCASE, a.artista COLLATE NOCASE",
        tuple(params),
    )
    out = []
    for r in rows:
        if artista and artist_key(r["artista"]) != artista:
            continue
        out.append({
            "id": r["id"], "titolo": r["titolo"], "artista": r["artista"], "artista_chiave": artist_key(r["artista"]),
            "anno": r["anno"], "genere": r["genere"], "copertina": cover_url(r), "raccolta": bool(r["raccolta"]),
            "collegato": bool(r["collegato"]), "n_brani": r["n_brani"],
        })
    return out


def _tracks(db: Database, where: str, params: tuple) -> list[dict]:
    rows = db.query(
        f"SELECT f.id, f.percorso, f.nome, f.estensione, f.titolo, f.artista, f.traccia, f.disco_num, f.durata,"
        f" f.dimensione, f.album_id, a.titolo AS album_titolo, a.artista AS album_artista, a.copertina,"
        f" d.id AS disco_id, d.collegato, {DISK_NAME_SQL} AS disco"
        f" FROM file f JOIN album a ON a.id = f.album_id JOIN dischi d ON d.id = f.disco_id WHERE {where}",
        params,
    )
    best: dict[tuple, dict] = {}
    for r in rows:
        t = {
            "file_id": r["id"], "titolo": r["titolo"] or r["nome"], "artista": r["artista"] or r["album_artista"],
            "traccia": r["traccia"], "disco_num": r["disco_num"] or 1, "durata": r["durata"],
            "album_id": r["album_id"], "album": r["album_titolo"], "copertina": f"/img/copertine/{r['copertina']}" if r["copertina"] else None,
            "collegato": bool(r["collegato"]), "disco": r["disco"], "disco_id": r["disco_id"],
            "riproducibile": r["estensione"] in PLAYABLE, "_dim": r["dimensione"] or 0,
        }
        # più copie dello stesso brano: si tiene quella collegata e più grande
        key = (r["album_id"], t["disco_num"], t["traccia"] if t["traccia"] is not None else f"x{r['id']}", normalize(t["titolo"]))
        old = best.get(key)
        if old is None or (t["collegato"], t["_dim"]) > (old["collegato"], old["_dim"]):
            best[key] = t
    tracks = sorted(best.values(), key=lambda t: (t["album"] or "", t["disco_num"], t["traccia"] or 999, t["titolo"] or ""))
    for t in tracks:
        t.pop("_dim", None)
    return tracks


def album_detail(db: Database, album_id: int) -> dict | None:
    rows = db.query("SELECT * FROM album WHERE id = ?", (album_id,))
    if not rows:
        return None
    a = rows[0]
    tracks = _tracks(db, "f.album_id = ? AND f.categoria = 'brano'", (album_id,))
    return {
        "id": a["id"], "titolo": a["titolo"], "artista": a["artista"], "artista_chiave": artist_key(a["artista"]),
        "anno": a["anno"], "genere": a["genere"], "raccolta": bool(a["raccolta"]), "copertina": cover_url(a),
        "copertina_fonte": a["copertina_fonte"], "brani": tracks,
        "durata": sum(t["durata"] or 0 for t in tracks),
        "dischi": sorted({t["disco"] for t in tracks}),
        "collegato": any(t["collegato"] for t in tracks),
    }


def artists(db: Database, q: str | None = None) -> list[dict]:
    rows = db.query(
        "SELECT COALESCE(f.artista, a.artista) AS nome, COUNT(DISTINCT f.album_id) AS n_album, COUNT(*) AS n_brani,"
        " MAX(a.copertina) AS copertina FROM file f JOIN album a ON a.id = f.album_id"
        " WHERE f.categoria = 'brano' GROUP BY COALESCE(f.artista, a.artista)"
    )
    merged: dict[str, dict] = {}
    for r in rows:
        if not r["nome"]:
            continue
        key = artist_key(r["nome"])
        m = merged.setdefault(key, {"chiave": key, "nome": r["nome"], "n_album": 0, "n_brani": 0, "copertina": None})
        m["n_album"] += r["n_album"]
        m["n_brani"] += r["n_brani"]
        if r["copertina"] and not m["copertina"]:
            m["copertina"] = f"/img/copertine/{r['copertina']}"
    result = sorted(merged.values(), key=lambda m: m["nome"].lower())
    if q:
        nq = normalize(q)
        result = [m for m in result if nq in m["chiave"]]
    return result


def artist_detail(db: Database, key: str) -> dict | None:
    own = [a for a in albums(db) if a["artista_chiave"] == key]
    # brani di questo artista dentro raccolte o album di altri
    rows = db.query(
        "SELECT f.id, f.artista FROM file f JOIN album a ON a.id = f.album_id WHERE f.categoria = 'brano' AND f.artista IS NOT NULL"
    )
    ids = [r["id"] for r in rows if artist_key(r["artista"]) == key]
    own_ids = {a["id"] for a in own}
    others = []
    if ids:
        placeholders = ",".join("?" * len(ids))
        others = [t for t in _tracks(db, f"f.id IN ({placeholders})", tuple(ids)) if t["album_id"] not in own_ids]
    if not own and not others:
        return None
    name = own[0]["artista"] if own else (others[0]["artista"] if others else key)
    return {"chiave": key, "nome": name, "album": own, "altri_brani": others}


def artist_tracks(db: Database, key: str) -> list[dict]:
    rows = db.query("SELECT f.id, COALESCE(f.artista, a.artista) AS nome FROM file f JOIN album a ON a.id = f.album_id WHERE f.categoria = 'brano'")
    ids = [r["id"] for r in rows if artist_key(r["nome"]) == key]
    if not ids:
        return []
    return _tracks(db, f"f.id IN ({','.join('?' * len(ids))})", tuple(ids))


def genres(db: Database) -> list[dict]:
    rows = db.query(
        "SELECT a.genere AS genere, COUNT(DISTINCT a.id) AS n_album, COUNT(f.id) AS n_brani FROM album a"
        " JOIN file f ON f.album_id = a.id WHERE a.genere IS NOT NULL GROUP BY a.genere ORDER BY a.genere COLLATE NOCASE"
    )
    return [dict(r) for r in rows]


def audio_path(db: Database, file_id: int):
    """(percorso, riga) di un brano; percorso None se il disco non è collegato."""
    rows = db.query(
        "SELECT f.percorso, f.estensione, d.radice, d.percorso AS disco_percorso, d.tipo AS disco_tipo, d.collegato,"
        f" d.id AS disco_id, {DISK_NAME_SQL} AS disco FROM file f JOIN dischi d ON d.id = f.disco_id"
        " WHERE f.id = ? AND f.tipo = 'audio'",
        (file_id,),
    )
    if not rows:
        return None, None
    r = rows[0]
    return (file_path(r) if r["collegato"] else None), r


def summary(db: Database) -> dict:
    r = db.query(
        "SELECT (SELECT COUNT(*) FROM album) AS album,"
        " (SELECT COUNT(*) FROM file WHERE categoria = 'brano') AS brani,"
        " (SELECT COUNT(*) FROM album WHERE stato_copertina IN ('da_cercare', 'errore')) AS copertine_da_cercare"
    )[0]
    return dict(r)
