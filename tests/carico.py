"""Prova di carico: catalogo simulato da circa 5 TB e tempi delle operazioni principali.

Uso:  python tests/carico.py [cartella_dati]
Crea 8 dischi finti (file sparsi), li legge, collega schede e album e misura le API.
Non è una prova automatica di pytest: si lancia a mano prima di un rilascio importante.
"""

from __future__ import annotations

import os
import random
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

N_FILM = 4000
N_SERIE = 250
EP_PER_SERIE = 30
N_ALBUM = 3000
TRACKS_PER_ALBUM = 13
N_DISCHI = 8

WORDS = ("amore vita notte sole mare guerra padre figlio città strada tempo cuore uomo donna storia paese "
         "ultimo grande piccolo bello nero rosso bianco treno viaggio estate inverno luna stelle ritorno segreto").split()


def title(rnd: random.Random) -> str:
    return " ".join(rnd.choice(WORDS) for _ in range(rnd.randint(1, 4))).capitalize()


def sparse(path: Path, size: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        f.truncate(size)


def build(base: Path) -> None:
    rnd = random.Random(42)
    disks = [base / f"Disco {i + 1}" for i in range(N_DISCHI)]
    for i in range(N_FILM):
        d = disks[i % N_DISCHI]
        sparse(d / "Film" / f"{title(rnd)} {rnd.randint(1940, 2020)} ITA DivX.avi", 700 * 1024 * 1024)
    for s in range(N_SERIE):
        name = title(rnd) + f" {s}"
        d = disks[s % N_DISCHI]
        for e in range(EP_PER_SERIE):
            sparse(d / "Serie" / name / f"Stagione {e // 10 + 1}" / f"{name} {e // 10 + 1}x{e % 10 + 1:02d}.avi", 350 * 1024 * 1024)
    for a in range(N_ALBUM):
        artist = f"Artista {a % 700}"
        album = title(rnd) + f" {a}"
        d = disks[a % N_DISCHI]
        for t in range(TRACKS_PER_ALBUM):
            sparse(d / "Musica" / artist / album / f"{t + 1:02d} - {title(rnd)}.mp3", 6 * 1024 * 1024)


def timed(label: str, fn, results: list):
    t = time.perf_counter()
    out = fn()
    dt = time.perf_counter() - t
    results.append((label, dt))
    print(f"{label:55} {dt * 1000:9.0f} ms", flush=True)
    return out


def main() -> None:
    data = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp(prefix="cineteca-carico-"))
    os.environ["CINETECA_DATA"] = str(data / "dati")
    base = data / "dischi"
    results: list = []
    if not base.exists():
        timed("creazione dei file finti", lambda: build(base), results)

    from fastapi.testclient import TestClient

    from cineteca import catalog, music
    from cineteca.db import Database
    from cineteca.drives import FakeDrives
    from cineteca.library import Library
    from cineteca.server import create_app
    from cineteca.updater import Updater

    db = Database()
    lib = Library(db, provider=FakeDrives(base), reader=lambda p: None, tag_reader=lambda p: None, pace_sleep=0)

    def scan_all():
        lib.detect()
        while lib._queue:
            i = lib._queue.pop(0)
            lib.scan(i, lib._connected[i])

    timed("prima lettura di tutti i dischi", scan_all, results)
    timed("seconda lettura (incrementale)", scan_all_again := (lambda: [lib.scan(i, r) for i, r in lib._connected.items()]), results)
    timed("collegamento film/serie alle schede", lambda: catalog.link_files(db), results)
    timed("collegamento brani agli album", lambda: music.link_audio(db), results)

    counts = db.query("SELECT categoria, COUNT(*) FROM file GROUP BY categoria")
    print("file:", {r[0]: r[1] for r in counts})
    print("schede:", db.query("SELECT COUNT(*) FROM titoli")[0][0], "album:", db.query("SELECT COUNT(*) FROM album")[0][0])

    app = create_app(db, Updater(current_build=0), "t", web_dir=data, library=lib)
    with TestClient(app) as c:
        c.headers["X-Cineteca"] = "t"
        film_id = c.get("/api/film").json()["film"][0]["id"]
        serie_id = c.get("/api/serie").json()["serie"][0]["id"]
        album_id = c.get("/api/musica/album").json()["album"][0]["id"]
        artista = c.get("/api/musica/artisti").json()["artisti"][0]["chiave"]
        disco = c.get("/api/dischi").json()["dischi"][0]["id"]
        for label, url in [
            ("GET /api/film", "/api/film"),
            ("GET /api/film?ordine=recenti", "/api/film?ordine=recenti"),
            ("GET /api/film?q=amore", "/api/film?q=amore"),
            ("GET /api/titoli/{film}", f"/api/titoli/{film_id}"),
            ("GET /api/serie", "/api/serie"),
            ("GET /api/titoli/{serie}", f"/api/titoli/{serie_id}"),
            ("GET /api/continua", "/api/continua"),
            ("GET /api/musica/album", "/api/musica/album"),
            ("GET /api/musica/album?q=amore", "/api/musica/album?q=amore"),
            ("GET /api/musica/album/{id}", f"/api/musica/album/{album_id}"),
            ("GET /api/musica/artisti", "/api/musica/artisti"),
            ("GET /api/musica/artisti/{chiave}", f"/api/musica/artisti/{artista}"),
            ("GET /api/musica/artisti/{chiave}/brani", f"/api/musica/artisti/{artista}/brani"),
            ("GET /api/musica/generi", "/api/musica/generi"),
            ("GET /api/dischi", "/api/dischi"),
            ("GET /api/dischi/{id}/file", f"/api/dischi/{disco}/file?categoria=film"),
            ("GET /api/riepilogo", "/api/riepilogo"),
        ]:
            timed(label, lambda u=url: c.get(u).raise_for_status(), results)
    slow = [(l, d) for l, d in results if d > 0.5 and not l.startswith(("creazione", "prima lettura"))]
    print("\nLENTI (> 500 ms):", slow or "nessuno")
    db.close()


if __name__ == "__main__":
    main()
