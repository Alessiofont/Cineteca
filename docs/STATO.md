# Cineteca — Stato

Aggiornato al 18/12/2026 (0.2.1).

| Milestone | Versione | Stato |
|---|---|---|
| **M0 Fondamenta** | 0.1.0 | ✅ build `0.1.0+2` verde e pubblicata nella release `latest` (18/12/2026) |
| **M1 Dischi e scansione** | 0.2.0 | ✅ build `0.2.0+4` verde e pubblicata nella release `latest` (18/12/2026) |
| M2 Film e serie | 0.3.0 | da fare |
| M3 Musica | 0.4.0 | da fare |
| M4 Lettore | 0.5.0 | da fare |
| M5 Preferiti e filtri | 0.6.0 | da fare |
| M6 Rifinitura | 1.0.0 | da fare |

## M1 — cosa c'è

- **Dischi:** `cineteca/drives.py` elenca le unità (psutil + `GetVolumeInformationW` per seriale, etichetta e file system);
  esclusi disco di sistema, rete, CD/DVD e volumi sotto 64 MB. Chiave del disco `VOL:<seriale>`.
  Per sviluppo e prove: `CINETECA_DISCHI_FINTI=<cartella>` (ogni sottocartella è un disco).
- **Lettura:** `cineteca/library.py` — monitor ogni 3 s, coda con un disco alla volta, ripasso ogni 60 minuti, thread a priorità
  `BELOW_NORMAL` con pause brevi; fase elenco (gruppi da 300) e fase dettagli (MediaInfo); rimozione dei file spariti solo dopo un elenco completo.
- **Classificazione:** `cineteca/classify.py` (guessit per tipo/stagione/episodio/parti, titolo pulito con regola propria, DVD, video personali, 40 minuti).
- **Database:** migrazione `002_dischi.sql` (`dischi`, `file`, `scansioni`).
- **API:** `GET /api/dischi`, `PATCH /api/dischi/{id}`, `GET /api/dischi/{id}/file`, `GET /api/riepilogo`,
  `POST /api/cartelle`, `POST /api/cartelle/scegli` (finestra di scelta di pywebview), `DELETE /api/cartelle/{id}`.
- **Interfaccia:** scheda Dischi (avanzamento, rinomina, cartelle), pagina «Vedi i file», conteggi nelle schermate vuote.
- **Build:** `--verifica` controlla anche guessit e la presenza di MediaInfo.dll.

### Prove M1
- pytest: 54 prove, fra cui dischi finti con file sparsi (lettura completa, incrementale, disco staccato e ricollegato,
  lettura interrotta che riprende, ripasso orario, nessuna doppia lettura, cartelle valide e rifiutate, API).
- Interfaccia provata con Playwright su dischi finti (Dischi, rinomina, Vedi i file, cartella rifiutata); a 1000 px nessuno scorrimento orizzontale.
- Build PyInstaller provata su Linux con guessit incluso; su windows-latest `--verifica` passa con guessit e MediaInfo.dll.
- **0.2.1:** il controllo aggiornamenti falliva su un PC vero («Non riesco a controllare gli aggiornamenti»). Ora TLS con `truststore`
  (verifica di Windows, che scarica i certificati principali mancanti) e `certifi` di riserva; la CI esegue `--verifica-aggiornamenti`
  con il programma compilato. Chi ha 0.1.0/0.2.0 bloccata installa una volta a mano la 0.2.1.
- Lezione CI: su NTFS i file creati con `truncate` non sono sparsi; le prove usano file da pochi KB con soglie abbassate.
- **Da provare sul PC vero:** dischi USB e chiavette reali, cambio di lettera, notifiche di Windows, finestra di scelta della cartella, durata dei video con MediaInfo.dll.

## M0 — cosa c'è

- **Programma:** `cineteca/app.py` avvia istanza unica (porta `48517`), database, server locale FastAPI su porta casuale,
  finestra pywebview (WebView2), icona nell'area di notifica (Apri / Controlla aggiornamenti / Esci) e controllo periodico degli aggiornamenti.
  La X della finestra la nasconde: si chiude davvero solo da «Esci».
- **Sicurezza del server locale:** solo `127.0.0.1`, header `X-Cineteca` con gettone casuale generato a ogni avvio
  (passato alla finestra nell'indirizzo e tolto subito dalla barra), controllo dell'header Host.
- **Database:** `%LOCALAPPDATA%\Cineteca\cineteca.db`, WAL, migrazioni numerate (`001_base.sql`: impostazioni, registro aggiornamenti).
- **Impostazioni:** avvio con Windows (voce `Run` di HKCU), apertura della finestra all'accensione, dimensione del testo (5 misure),
  aggiornamenti automatici, versione in uso, «Controlla aggiornamenti» / «Installa ora».
- **Aggiornamento automatico:** `latest.json` dalla release `latest`; si controlla 1 minuto dopo l'avvio e poi ogni 6 ore;
  l'installer arriva solo dal repo (indirizzo controllato), con SHA-256 verificato; installazione silenziosa e riapertura automatica.
  Le build locali (`+0`) non si aggiornano.
- **Installer:** Inno Setup per l'utente corrente in `%LOCALAPPDATA%\Programs\Cineteca`, icona sul desktop e nel menu Start;
  la voce di avvio con Windows si scrive solo alla prima installazione (gli aggiornamenti non riaccendono un'opzione spenta).
- **CI (`.github/workflows/build.yml`):** windows-latest → pytest → build Vue → PyInstaller → verifica dell'eseguibile
  (`--verifica` carica pythonnet/WebView2 e pystray; `--solo-server` risponde con la versione giusta) → Inno Setup →
  installazione silenziosa di prova → `latest.json` → release `latest` (solo push su `main`).

## Prove fatte

- pytest: 22 prove (database e migrazioni, server con gettone e Host, impostazioni, aggiornamenti con impronta sbagliata,
  rete assente, app occupata, istanza unica).
- Interfaccia provata con Playwright a 1440 e 1000 px: nessun errore in console, nessuno scorrimento orizzontale.
- Build PyInstaller provata su Linux in modalità `--solo-server` (API e interfaccia servite dal pacchetto).
- **CI su windows-latest (build 2):** prove, verifica dell'eseguibile (pythonnet/WebView2 e pystray caricati),
  `--solo-server` con la versione giusta, installazione silenziosa con voce di avvio in `Run` e riapertura automatica di Cineteca.
- **Aggiornamento dal vero:** da sandbox, `latest.json` letto dalla release e installer da 17 MB scaricato con SHA-256 verificato.
- **Non ancora provato a mano:** finestra e area di notifica su un PC vero, aggiornamento completo da una build alla successiva.
- Lezione CI: in PowerShell `Start-Process -Wait` aspetta anche i processi figli; l'installer avvia Cineteca, quindi si usa `WaitForExit()`.

## Da fare dopo l'aggiornamento (M0)

1. ~~Creare il repo pubblico e fare il primo push~~ fatto.
2. ~~Build verde e release `latest` con `Cineteca-Setup.exe` e `latest.json`~~ fatto.
3. Scaricare e installare `Cineteca-Setup.exe` su un PC di prova; verificare avvio, area di notifica e Impostazioni.
4. Fare un secondo push qualsiasi e verificare che l'app installata si aggiorni da sola (entro 1 minuto dal riavvio, oppure con «Controlla aggiornamenti»).
