# Cineteca — Installazione e sviluppo

## Sul PC del nonno

1. Scaricare **Cineteca-Setup.exe** da
   <https://github.com/Alessiofont/Cineteca/releases/download/latest/Cineteca-Setup.exe>.
2. Avviarlo. Windows SmartScreen può mostrare «Windows ha protetto il PC» perché l'installer non è firmato:
   premere **Ulteriori informazioni** → **Esegui comunque**. Non servono permessi di amministratore.
3. Alla fine premere **Fine** con «Avvia Cineteca» spuntato.

Cosa fa l'installer:
- installa in `%LOCALAPPDATA%\Programs\Cineteca`;
- crea l'icona sul desktop e nel menu Start;
- alla prima installazione attiva l'avvio con Windows (si spegne da Impostazioni).

Gli aggiornamenti successivi arrivano da soli: niente da fare.

**Copie di sicurezza:** ogni giorno Cineteca copia il suo database in `%LOCALAPPDATA%\Cineteca\copie` (ultime 7).
Per tornare a una copia: chiudere Cineteca (clic destro sull'icona vicino all'orologio → «Esci»), rinominare
`%LOCALAPPDATA%\Cineteca\cineteca.db` (e cancellare `cineteca.db-wal` e `cineteca.db-shm` se ci sono),
copiare al suo posto `copie\cineteca-AAAA-MM-GG.db` con il nome `cineteca.db` e riaprire Cineteca.

**Dati dell'app:** `%LOCALAPPDATA%\Cineteca` (database, log in `logs\cineteca.log`, cache, installer scaricati).
**Disinstallare:** Impostazioni di Windows → App → Cineteca → Disinstalla. I dati restano: per toglierli, cancellare `%LOCALAPPDATA%\Cineteca`.

## Sviluppo

Requisiti: Python 3.12, Node 22.

```bash
pip install -r requirements-dev.txt
cd frontend && npm install && npm run build && cd ..
python -m pytest -q
```

Avvio completo (finestra, solo su Windows):

```bash
python -m cineteca
```

Solo server, per lavorare all'interfaccia nel browser con il ricaricamento automatico:

```bash
CINETECA_TOKEN=dev python -m cineteca --solo-server      # porta 8600
cd frontend && npm run dev                               # http://localhost:5173/?t=dev
```

Variabili utili:
- `CINETECA_DATA` — cartella dati diversa (prove).
- `CINETECA_TOKEN` — gettone fisso in `--solo-server`.
- `CINETECA_DEBUG=1` — strumenti per sviluppatori nella finestra (tasto destro → Ispeziona).

## Rilasci

- Il numero di versione sta in `VERSION`; il numero di build è il `run_number` di GitHub Actions (es. `0.1.0+57`).
- Ogni push su `main` ricostruisce tutto e aggiorna la release **`latest`** (tag mobile, riscritto ogni volta). Non si creano altri tag.
- Ogni milestone aggiorna `VERSION`, `CHANGELOG.md` (con la sezione «Da fare dopo l'aggiornamento») e `docs/STATO.md`.
- Le build delle pull request e quelle lanciate a mano restano fra gli Artifacts del workflow (14 giorni) e non toccano la release.
