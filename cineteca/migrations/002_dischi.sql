-- M1: dischi, cartelle aggiunte a mano, file trovati e storico delle letture.

CREATE TABLE dischi (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chiave TEXT NOT NULL UNIQUE,          -- 'VOL:1A2B3C4D' (seriale del volume) oppure 'DIR:<percorso>' per le cartelle
    tipo TEXT NOT NULL,                   -- disco, chiavetta, cartella
    etichetta TEXT,                       -- nome del volume in Windows
    nome TEXT,                            -- nome scelto dall'utente
    percorso TEXT,                        -- cartelle: percorso assoluto
    radice TEXT,                          -- dischi: ultima lettera vista (es. E:\)
    file_system TEXT,
    collegato INTEGER NOT NULL DEFAULT 0,
    spazio_totale INTEGER,
    spazio_usato INTEGER,
    primo_collegamento TEXT NOT NULL DEFAULT (datetime('now')),
    ultimo_collegamento TEXT,
    ultima_scansione TEXT,
    esito_scansione TEXT                  -- completa, interrotta, errore
);

CREATE TABLE file (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    disco_id INTEGER NOT NULL REFERENCES dischi(id) ON DELETE CASCADE,
    percorso TEXT NOT NULL,               -- relativo alla radice del disco, con /
    nome TEXT NOT NULL,
    estensione TEXT NOT NULL,
    tipo TEXT NOT NULL,                   -- video, audio
    dimensione INTEGER NOT NULL,
    modificato REAL NOT NULL,
    categoria TEXT NOT NULL,              -- film, episodio, brano, ignorato
    motivo TEXT,
    titolo TEXT,
    anno INTEGER,
    serie TEXT,
    stagione INTEGER,
    episodio INTEGER,
    parte INTEGER,
    dvd INTEGER NOT NULL DEFAULT 0,
    durata REAL,
    larghezza INTEGER,
    altezza INTEGER,
    lingue_audio TEXT,
    dettagli_letti INTEGER NOT NULL DEFAULT 0,   -- 0 da leggere, 1 letti, 2 non leggibili
    aggiunto_il TEXT NOT NULL DEFAULT (datetime('now')),
    aggiornato_il TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (disco_id, percorso)
);

CREATE INDEX idx_file_categoria ON file (categoria);
CREATE INDEX idx_file_disco_categoria ON file (disco_id, categoria);
CREATE INDEX idx_file_da_leggere ON file (disco_id) WHERE dettagli_letti = 0;

CREATE TABLE scansioni (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    disco_id INTEGER NOT NULL REFERENCES dischi(id) ON DELETE CASCADE,
    inizio TEXT NOT NULL DEFAULT (datetime('now')),
    fine TEXT,
    esito TEXT,
    nuovi INTEGER NOT NULL DEFAULT 0,
    modificati INTEGER NOT NULL DEFAULT 0,
    rimossi INTEGER NOT NULL DEFAULT 0,
    totale INTEGER NOT NULL DEFAULT 0,
    messaggio TEXT
);

CREATE INDEX idx_scansioni_disco ON scansioni (disco_id, id);
