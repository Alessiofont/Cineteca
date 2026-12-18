-- M2: schede dei film e delle serie (una per opera, anche se i file sono più copie su più dischi).

CREATE TABLE titoli (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo TEXT NOT NULL,                       -- film, serie
    chiave TEXT NOT NULL UNIQUE,              -- 'wd:Q18402' quando trovato online, altrimenti 'nome:<titolo>|<anno>'
    wikidata_id TEXT,
    tmdb_id INTEGER,
    imdb_id TEXT,
    titolo TEXT NOT NULL,
    titolo_originale TEXT,
    anno INTEGER,
    trama TEXT,
    trama_fonte TEXT,                         -- wikipedia, tmdb
    generi TEXT,                              -- JSON: ["Commedia", ...]
    regia TEXT,                               -- JSON: ["Federico Fellini"]
    attori TEXT,                              -- JSON: ["Marcello Mastroianni", ...]
    durata_min INTEGER,
    locandina TEXT,                           -- nome del file nella cache
    locandina_fonte TEXT,                     -- commons, tmdb
    stato TEXT NOT NULL DEFAULT 'da_cercare', -- da_cercare, trovato, non_trovato, errore
    tentativi INTEGER NOT NULL DEFAULT 0,
    ultimo_tentativo TEXT,
    tmdb_da_fare INTEGER NOT NULL DEFAULT 0,  -- 1: ripassare con TMDB (chiave appena inserita)
    corretto_a_mano INTEGER NOT NULL DEFAULT 0,
    aggiunto_il TEXT NOT NULL DEFAULT (datetime('now')),
    aggiornato_il TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX idx_titoli_stato ON titoli (stato);
CREATE INDEX idx_titoli_wikidata ON titoli (wikidata_id);
CREATE INDEX idx_titoli_tipo ON titoli (tipo, titolo);

ALTER TABLE file ADD COLUMN titolo_id INTEGER REFERENCES titoli(id) ON DELETE SET NULL;

CREATE INDEX idx_file_titolo ON file (titolo_id);

-- Nomi provvisori già risolti: una nuova copia con lo stesso nome finisce subito sulla scheda giusta
CREATE TABLE titoli_alias (
    chiave TEXT PRIMARY KEY,
    titolo_id INTEGER NOT NULL REFERENCES titoli(id) ON DELETE CASCADE
);
