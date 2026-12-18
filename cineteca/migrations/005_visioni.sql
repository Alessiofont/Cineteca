-- M4: dove si è arrivati a guardare ogni file (per «Continua a guardare» e «Riprendi da»).

CREATE TABLE visioni (
    file_id INTEGER PRIMARY KEY REFERENCES file(id) ON DELETE CASCADE,
    posizione REAL NOT NULL DEFAULT 0,      -- secondi; 0 = dall'inizio
    durata REAL,
    finito INTEGER NOT NULL DEFAULT 0,      -- 1 = visto fino in fondo (oltre il 92% o a meno di 4 minuti dalla fine)
    volte INTEGER NOT NULL DEFAULT 0,       -- quante volte è stato aperto
    ordine INTEGER NOT NULL DEFAULT 0,      -- contatore crescente: l'ultimo guardato ha il numero più alto
    aggiornato_il TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX idx_visioni_recenti ON visioni (finito, ordine);
