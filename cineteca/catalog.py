"""Catalogo delle schede (titoli): collega i file ai film e alle serie e prepara i dati per l'interfaccia.

- Ogni film o serie ha una sola scheda, anche se i file sono più copie su più dischi.
- Prima della ricerca online la scheda ha una chiave provvisoria dal nome del file
  (`nome:<titolo>|<anno>` o `serie:<nome>`); quando Wikidata la riconosce diventa `wd:Q…`
  e le schede con lo stesso identificativo si uniscono. Le chiavi provvisorie restano come alias.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any

from .db import Database
from .wikidata import normalize

log = logging.getLogger(__name__)

DISK_NAME_SQL = "COALESCE(d.nome, d.etichetta, d.percorso, d.radice, 'Disco')"


def provisional_key(kind: str, title: str | None, year: int | None) -> str:
    if kind == "serie":
        return f"serie:{normalize(title) or '?'}"
    return f"nome:{normalize(title) or '?'}|{year or ''}"


def link_files(db: Database) -> int:
    """Collega a una scheda i film e gli episodi nuovi; scollega gli ignorati; toglie le schede vuote."""
    rows = db.query(
        "SELECT id, categoria, titolo, anno, serie FROM file"
        " WHERE titolo_id IS NULL AND categoria IN ('film', 'episodio')"
    )
    linked = 0
    with db.write() as conn:
        conn.execute(
            "UPDATE file SET titolo_id = NULL WHERE titolo_id IS NOT NULL AND categoria NOT IN ('film', 'episodio')"
        )
        cache: dict[str, int] = {}
        for r in rows:
            kind = "serie" if r["categoria"] == "episodio" else "film"
            title = (r["serie"] if kind == "serie" else r["titolo"]) or "Senza titolo"
            year = None if kind == "serie" else r["anno"]
            key = provisional_key(kind, title, year)
            titolo_id = cache.get(key)
            if titolo_id is None:
                alias = conn.execute("SELECT titolo_id FROM titoli_alias WHERE chiave = ?", (key,)).fetchone()
                if alias:
                    titolo_id = alias[0]
                else:
                    found = conn.execute("SELECT id FROM titoli WHERE chiave = ?", (key,)).fetchone()
                    if found:
                        titolo_id = found[0]
                    else:
                        titolo_id = conn.execute(
                            "INSERT INTO titoli (tipo, chiave, titolo, anno) VALUES (?, ?, ?, ?)",
                            (kind, key, title, year),
                        ).lastrowid
                cache[key] = titolo_id
            conn.execute("UPDATE file SET titolo_id = ? WHERE id = ?", (titolo_id, r["id"]))
            linked += 1
        conn.execute("DELETE FROM titoli WHERE NOT EXISTS (SELECT 1 FROM file WHERE file.titolo_id = titoli.id)")
    return linked


def apply_match(db: Database, titolo_id: int, data: dict[str, Any], manual: bool = False) -> int:
    """Applica i dati trovati online a una scheda. Se un'altra scheda ha lo stesso identificativo
    Wikidata le due si uniscono. Restituisce l'id della scheda che resta."""
    qid = data.get("wikidata_id")
    with db.write() as conn:
        row = conn.execute("SELECT * FROM titoli WHERE id = ?", (titolo_id,)).fetchone()
        if row is None:
            return titolo_id
        target_id = titolo_id
        if qid:
            other = conn.execute(
                "SELECT id FROM titoli WHERE wikidata_id = ? AND tipo = ? AND id != ?", (qid, row["tipo"], titolo_id)
            ).fetchone()
            if other:
                target_id = other[0]
                conn.execute("UPDATE file SET titolo_id = ? WHERE titolo_id = ?", (target_id, titolo_id))
                conn.execute("UPDATE titoli_alias SET titolo_id = ? WHERE titolo_id = ?", (target_id, titolo_id))
                if not row["chiave"].startswith("wd:"):
                    conn.execute("INSERT OR REPLACE INTO titoli_alias (chiave, titolo_id) VALUES (?, ?)", (row["chiave"], target_id))
                conn.execute("DELETE FROM titoli WHERE id = ?", (titolo_id,))
                log.info("Scheda %s unita a %s (%s)", titolo_id, target_id, qid)
            else:
                if not row["chiave"].startswith("wd:"):
                    conn.execute("INSERT OR REPLACE INTO titoli_alias (chiave, titolo_id) VALUES (?, ?)", (row["chiave"], titolo_id))
        fields = {
            "wikidata_id": qid,
            "tmdb_id": data.get("tmdb_id"),
            "imdb_id": data.get("imdb_id"),
            "titolo": data.get("titolo"),
            "titolo_originale": data.get("titolo_originale"),
            "anno": data.get("anno"),
            "trama": data.get("trama"),
            "trama_fonte": data.get("trama_fonte"),
            "generi": json.dumps(data["generi"], ensure_ascii=False) if data.get("generi") is not None else None,
            "regia": json.dumps(data["regia"], ensure_ascii=False) if data.get("regia") is not None else None,
            "attori": json.dumps(data["attori"], ensure_ascii=False) if data.get("attori") is not None else None,
            "durata_min": data.get("durata_min"),
            "locandina": data.get("locandina"),
            "locandina_fonte": data.get("locandina_fonte"),
        }
        sets = []
        params: list = []
        for col, value in fields.items():
            if value is None:
                continue
            # un'unione non cancella quello che la scheda di destinazione ha già, se corretta a mano
            sets.append(f"{col} = ?")
            params.append(value)
        if qid:
            sets.append("chiave = ?")
            params.append(f"wd:{qid}")
        sets += ["stato = 'trovato'", "aggiornato_il = datetime('now')", "ultimo_tentativo = datetime('now')"]
        if manual:
            sets.append("corretto_a_mano = 1")
        params.append(target_id)
        target_row = conn.execute("SELECT corretto_a_mano FROM titoli WHERE id = ?", (target_id,)).fetchone()
        if target_id != titolo_id and target_row and target_row[0] and not manual:
            pass  # la scheda di destinazione è stata corretta a mano: non si tocca
        else:
            conn.execute(f"UPDATE titoli SET {', '.join(sets)} WHERE id = ?", params)
    return target_id


def set_manual_title(db: Database, titolo_id: int, titolo: str, anno: int | None) -> None:
    """«Nessuno di questi»: la scheda tiene il titolo scritto a mano, senza dati online."""
    with db.write() as conn:
        conn.execute(
            "UPDATE titoli SET titolo = ?, anno = ?, wikidata_id = NULL, tmdb_id = NULL, imdb_id = NULL,"
            " titolo_originale = NULL, trama = NULL, trama_fonte = NULL, generi = NULL, regia = NULL, attori = NULL,"
            " durata_min = NULL, locandina = NULL, locandina_fonte = NULL, stato = 'non_trovato', corretto_a_mano = 1,"
            " chiave = 'mano:' || id, aggiornato_il = datetime('now') WHERE id = ?",
            (titolo.strip()[:200], anno, titolo_id),
        )


# --- consultazione ------------------------------------------------------------------------

def _json_list(value: str | None) -> list:
    if not value:
        return []
    try:
        data = json.loads(value)
        return data if isinstance(data, list) else []
    except ValueError:
        return []


def poster_url(row) -> str | None:
    if row["locandina"]:
        return f"/img/locandine/{row['locandina']}"
    return None


def films(db: Database, ordine: str = "titolo", q: str | None = None) -> list[dict]:
    where = "t.tipo = 'film'"
    params: list = []
    if q:
        where += " AND (t.titolo LIKE ? OR t.titolo_originale LIKE ? OR t.attori LIKE ? OR t.regia LIKE ?)"
        like = f"%{q}%"
        params += [like] * 4
    order = {
        "recenti": "MAX(f.aggiunto_il) DESC, t.titolo COLLATE NOCASE",
        "anno": "t.anno IS NULL, t.anno, t.titolo COLLATE NOCASE",
    }.get(ordine, "t.titolo COLLATE NOCASE, t.anno")
    rows = db.query(
        f"SELECT t.id, t.titolo, t.anno, t.locandina, t.stato, t.generi,"
        f" MAX(d.collegato) AS collegato, COUNT(DISTINCT f.disco_id) AS n_dischi,"
        f" GROUP_CONCAT(DISTINCT {DISK_NAME_SQL}) AS dischi"
        f" FROM titoli t JOIN file f ON f.titolo_id = t.id AND f.categoria = 'film'"
        f" JOIN dischi d ON d.id = f.disco_id WHERE {where} GROUP BY t.id ORDER BY {order}",
        tuple(params),
    )
    return [
        {
            "id": r["id"], "titolo": r["titolo"], "anno": r["anno"], "locandina": poster_url(r),
            "stato": r["stato"], "generi": _json_list(r["generi"])[:2], "collegato": bool(r["collegato"]),
            "dischi": (r["dischi"] or "").split(","), "n_dischi": r["n_dischi"],
        }
        for r in rows
    ]


def file_path(row) -> str | None:
    """Percorso completo di un file (riga con radice/percorso del disco)."""
    base = row["disco_percorso"] if row["disco_tipo"] == "cartella" else row["radice"]
    if not base:
        return None
    return os.path.join(base, *row["percorso"].split("/"))


def copies(db: Database, titolo_id: int, categoria: str = "film") -> list[dict]:
    rows = db.query(
        f"SELECT f.id, f.percorso, f.nome, f.dimensione, f.durata, f.larghezza, f.altezza, f.lingue_audio, f.parte,"
        f" f.stagione, f.episodio, f.titolo AS titolo_file, d.id AS disco_id, d.collegato, d.radice,"
        f" d.percorso AS disco_percorso, d.tipo AS disco_tipo, {DISK_NAME_SQL} AS disco"
        f" FROM file f JOIN dischi d ON d.id = f.disco_id WHERE f.titolo_id = ? AND f.categoria = ?",
        (titolo_id, categoria),
    )
    out = []
    for r in rows:
        out.append({
            "file_id": r["id"], "nome": r["nome"], "percorso": r["percorso"], "dimensione": r["dimensione"],
            "durata": r["durata"], "larghezza": r["larghezza"], "altezza": r["altezza"],
            "lingue_audio": r["lingue_audio"], "parte": r["parte"], "stagione": r["stagione"],
            "episodio": r["episodio"], "titolo_file": r["titolo_file"],
            "disco_id": r["disco_id"], "disco": r["disco"], "collegato": bool(r["collegato"]),
            "lettera": (r["radice"] or "").rstrip("\\/") if r["disco_tipo"] != "cartella" else None,
        })
    # la copia consigliata per prima: collegata, prima parte, risoluzione più alta, file più grande
    out.sort(key=lambda c: (not c["collegato"], c["parte"] or 1, -(c["altezza"] or 0), -(c["dimensione"] or 0)))
    return out


def title_detail(db: Database, titolo_id: int) -> dict | None:
    rows = db.query("SELECT * FROM titoli WHERE id = ?", (titolo_id,))
    if not rows:
        return None
    r = rows[0]
    detail = {
        "id": r["id"], "tipo": r["tipo"], "titolo": r["titolo"], "titolo_originale": r["titolo_originale"],
        "anno": r["anno"], "trama": r["trama"], "trama_fonte": r["trama_fonte"], "generi": _json_list(r["generi"]),
        "regia": _json_list(r["regia"]), "attori": _json_list(r["attori"]), "durata_min": r["durata_min"],
        "locandina": poster_url(r), "stato": r["stato"], "wikidata_id": r["wikidata_id"],
        "corretto_a_mano": bool(r["corretto_a_mano"]),
    }
    if r["tipo"] == "film":
        detail["copie"] = copies(db, titolo_id, "film")
    else:
        detail["stagioni"] = seasons(db, titolo_id)
    return detail


def series(db: Database, q: str | None = None) -> list[dict]:
    where = "t.tipo = 'serie'"
    params: list = []
    if q:
        where += " AND (t.titolo LIKE ? OR t.attori LIKE ?)"
        params += [f"%{q}%"] * 2
    rows = db.query(
        f"SELECT t.id, t.titolo, t.anno, t.locandina, t.stato, MAX(d.collegato) AS collegato,"
        f" COUNT(DISTINCT f.stagione || ':' || f.episodio) AS n_episodi, COUNT(DISTINCT f.stagione) AS n_stagioni"
        f" FROM titoli t JOIN file f ON f.titolo_id = t.id AND f.categoria = 'episodio'"
        f" JOIN dischi d ON d.id = f.disco_id WHERE {where} GROUP BY t.id ORDER BY t.titolo COLLATE NOCASE",
        tuple(params),
    )
    return [
        {"id": r["id"], "titolo": r["titolo"], "anno": r["anno"], "locandina": poster_url(r), "stato": r["stato"],
         "collegato": bool(r["collegato"]), "n_episodi": r["n_episodi"], "n_stagioni": r["n_stagioni"]}
        for r in rows
    ]


def seasons(db: Database, titolo_id: int) -> list[dict]:
    """Stagioni ed episodi; per ogni episodio la copia migliore e le altre."""
    episodes: dict[tuple, list] = {}
    for c in copies(db, titolo_id, "episodio"):
        episodes.setdefault((c["stagione"] or 0, c["episodio"] or 0), []).append(c)
    result: dict[int, dict] = {}
    for (season, number), cps in sorted(episodes.items()):
        best = cps[0]
        result.setdefault(season, {"stagione": season, "episodi": []})["episodi"].append({
            "episodio": number, "titolo": best["titolo_file"], "file_id": best["file_id"], "collegato": best["collegato"],
            "disco": best["disco"], "durata": best["durata"], "copie": len(cps),
        })
    return list(result.values())


def summary(db: Database) -> dict:
    r = db.query(
        "SELECT"
        " (SELECT COUNT(DISTINCT titolo_id) FROM file WHERE categoria = 'film' AND titolo_id IS NOT NULL) AS film,"
        " (SELECT COUNT(*) FROM titoli WHERE tipo = 'serie') AS serie,"
        " (SELECT COUNT(*) FROM titoli WHERE stato IN ('da_cercare', 'errore')) AS da_cercare"
    )[0]
    return dict(r)
