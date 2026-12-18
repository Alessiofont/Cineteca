-- M0: impostazioni e registro degli aggiornamenti.

CREATE TABLE impostazioni (
    chiave TEXT PRIMARY KEY,
    valore TEXT NOT NULL,
    aggiornata_il TEXT NOT NULL DEFAULT (datetime('now'))
);

INSERT INTO impostazioni (chiave, valore) VALUES
    ('apri_finestra_all_avvio', '1'),
    ('dimensione_testo', '20'),
    ('aggiornamenti_automatici', '1');

CREATE TABLE aggiornamenti (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quando TEXT NOT NULL DEFAULT (datetime('now')),
    da_versione TEXT NOT NULL,
    a_versione TEXT,
    esito TEXT NOT NULL,
    dettaglio TEXT
);
