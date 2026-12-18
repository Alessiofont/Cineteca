-- M3: tag dei brani, album (una scheda per album anche con più copie) e copertine.

CREATE TABLE album (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chiave TEXT NOT NULL UNIQUE,              -- '<artista>|<album>' normalizzati
    titolo TEXT NOT NULL,
    artista TEXT NOT NULL,                    -- artista dell'album oppure «Artisti vari»
    raccolta INTEGER NOT NULL DEFAULT 0,
    anno INTEGER,
    genere TEXT,
    copertina TEXT,                           -- nome del file nella cache
    copertina_fonte TEXT,                     -- cartella, file, online
    mbid TEXT,                                -- release group di MusicBrainz
    stato_copertina TEXT NOT NULL DEFAULT 'da_cercare',  -- da_cercare, trovata, non_trovata, errore
    tentativi INTEGER NOT NULL DEFAULT 0,
    ultimo_tentativo TEXT,
    aggiunto_il TEXT NOT NULL DEFAULT (datetime('now'))
);

ALTER TABLE file ADD COLUMN artista TEXT;
ALTER TABLE file ADD COLUMN album TEXT;
ALTER TABLE file ADD COLUMN artista_album TEXT;
ALTER TABLE file ADD COLUMN traccia INTEGER;
ALTER TABLE file ADD COLUMN disco_num INTEGER;
ALTER TABLE file ADD COLUMN genere TEXT;
ALTER TABLE file ADD COLUMN raccolta INTEGER NOT NULL DEFAULT 0;
ALTER TABLE file ADD COLUMN album_id INTEGER REFERENCES album(id) ON DELETE SET NULL;



CREATE INDEX idx_album_artista ON album (artista);
CREATE INDEX idx_album_copertina ON album (stato_copertina);
CREATE INDEX idx_file_album ON file (album_id);
CREATE INDEX idx_file_artista ON file (artista);

-- i brani già trovati in M1 vanno riletti per i tag
UPDATE file SET dettagli_letti = 0 WHERE tipo = 'audio';
