# Cineteca — Stato

Aggiornato al 18/12/2026 (1.0.0).

| Milestone | Versione | Stato |
|---|---|---|
| **M0 Fondamenta** | 0.1.0 | ✅ build `0.1.0+2` verde e pubblicata nella release `latest` (18/12/2026) |
| **M1 Dischi e scansione** | 0.2.0 | ✅ build `0.2.0+4` verde e pubblicata nella release `latest` (18/12/2026) |
| **M2 Film e serie** | 0.3.0 | ✅ build `0.3.0+8` verde e pubblicata nella release `latest` (18/12/2026) |
| **M3 Musica** | 0.4.0 | ✅ build `0.4.0+12` verde e pubblicata nella release `latest` (18/12/2026) |
| **M4 Lettore** | 0.5.0 | ✅ build `0.5.0+14` verde e pubblicata nella release `latest` (18/12/2026); mpv v0.42 |
| ~~M5 Preferiti e filtri~~ | — | non prevista (decisione del 18/12/2026) |
| **1.0 Rifinitura** | 1.0.0 | ✅ pubblicata (`1.0.0+17`) |

## 1.0 — cosa c'è

- **Prova di carico:** `tests/carico.py` (da lanciare a mano): 8 dischi finti, 4.000 film, 250 serie × 30 episodi, 3.000 album × 13 brani.
  Risultati dopo le ottimizzazioni (sandbox Linux, file sparsi, senza MediaInfo): prima lettura 5,8 s, lettura incrementale 0,7 s,
  collegamento schede 0,2 s, collegamento album 1,3 s; API: film 50 ms, album 80 ms, artista 270 ms, tutte le altre < 50 ms.
- **Ottimizzazioni:** guessit chiamato solo se il nome ha indizi di episodio non già risolti (da 8 ms a 0,03 ms a file);
  `link_audio` legge i brani di un disco una volta sola; elenco artisti a blocchi di 60.
- **Copie di sicurezza:** `cineteca/backup.py` (API di backup di SQLite, una al giorno, ultime 7); data dell'ultima copia in `/api/info`.
- **Benvenuto e Aiuto:** `WelcomeScreen.vue` (impostazione `benvenuto_visto`), `AiutoView.vue` (scheda «Aiuto»).
- Sviluppo: porta fissa riusabile subito dopo un riavvio (`SO_REUSEADDR`, solo fuori da Windows).

## M4 — cosa c'è

- **Barra di comandi:** `cineteca/mpv/cineteca.lua` (disegno ASS: tasti con la scritta, avanzamento, titolo, suggerimento dei tasti,
  conto alla rovescia del prossimo episodio, scelta dei sottotitoli, stato JSON ogni 2 s con l'ultima posizione buona) e `cineteca/mpv/input.conf`.
- **Lettore:** `cineteca/videoplayer.py` (trova `mpv.exe`, lista `.m3u8`, argomenti, thread che legge lo stato e salva in `visioni`,
  percorso dello stato senza accenti tramite nome breve 8.3). Migrazione `005_visioni.sql`.
- **Liste:** `catalog.play_items` (episodio + successivi collegati, parti del film sullo stesso disco), `catalog.continue_watching`,
  `riprendi` nella scheda film, posizione e «visto» negli episodi.
- **API:** `POST /api/file/{id}/apri` con `{"riprendi": true|false}` → `{"lettore": "cineteca"|"windows", "da": secondi}`; `GET /api/continua`.
- **Interfaccia:** riga «Continua a guardare» in Film, «Riprendi da» / «Ricomincia dall'inizio» nella scheda, episodi con «Riprendi da» e «Visto».
- **Pacchetto:** la CI scarica l'ultima build di mpv per Windows (shinchiro, `mpv-x86_64-AAAAMMGG-git-*.7z`), prova lo script con `mpv.com`,
  la mette in `vendor/mpv` → `mpv\` nell'installazione con `VERSIONE-MPV.txt` e `LICENZE.md` (`docs/licenze.md`).
  `--verifica` controlla che `mpv.exe` e lo script ci siano.

### Prove M4
- pytest: 79 prove, fra cui liste di episodi e parti, regola del «visto», salvataggio della posizione e passaggio al file dopo,
  API Guarda/Riprendi/Continua e **una prova con mpv vero** (si apre, parte dal minuto 1, si chiude e la posizione resta).
- Prova a mano con mpv vero su schermo virtuale: barra con i tasti, clic su Pausa, partenza dal punto salvato,
  «Prossimo episodio fra 10 secondi» → «Guarda subito», Esc ed Esci; dall'interfaccia: Guarda → salto col clic → Esci →
  «Continua a guardare: Il sorpasso, Riprendi da 10:53».
- **Da provare sul PC vero:** finestra e scheda video su Windows (accelerazione), barra leggibile a schermo intero, file DivX/AVI vecchi,
  DVD in cartelle VIDEO_TS (si apre il primo file del titolo principale), audio e sottotitoli multipli.

## M3 — cosa c'è

- **Tag:** `cineteca/audiotags.py` (mutagen; chiavi easy, WMA/ASF e APE; ripiego dalle cartelle; generi in italiano; copertina nel file).
  La fase «dettagli» della lettura legge anche i brani; la migrazione `004_musica.sql` rimette da leggere i brani già trovati.
- **Album:** `cineteca/music.py` (raggruppamento per cartella + album, «Artisti vari», chiave artista|album, copie unite,
  artisti, generi, brani di un artista anche dentro le raccolte).
- **Copertine:** `cineteca/covers.py`, thread «musica»: cartella → file → MusicBrainz/Cover Art Archive (pausa 1,1 s);
  cache in `%LOCALAPPDATA%\Cineteca\cache\copertine`; stato `senza_disco` ripreso dopo ogni lettura di disco.
- **API:** `GET /api/musica/album`, `/album/{id}`, `/artisti`, `/artisti/{chiave}`, `/artisti/{chiave}/brani`, `/generi`;
  `GET /media/brani/{id}?t=<gettone>` (risposte parziali 206 per il salto, 409 se il disco manca); `GET /img/copertine/{nome}`.
- **Interfaccia:** scheda Musica (Album / Artisti / Generi), pagine album e artista, `player.js` (coda, casuale, tasti multimediali,
  volume ricordato), `PlayerBar` sempre in fondo, avviso «Collega il disco» comune a film e musica.

### Prove M3
- pytest: 73 prove, fra cui file audio veri (mp3, flac, m4a) con tag scritti da mutagen e una copertina dentro un FLAC:
  album, raccolta, brani senza tag, copia su un secondo disco, artisti, generi, copertine da cartella/file/online, streaming con Range.
- Prova online su GitHub contro MusicBrainz e Cover Art Archive veri (Battisti, «Il mio canto libero»): passata;
  una volta MusicBrainz ha risposto 503 (limite di richieste: gli indirizzi di GitHub sono condivisi).
- Da GitHub anche Wikidata a volte rallenta (una scheda in 56 s invece di 2, per le attese dopo i 429): l'app aspetta e riprova.
  A casa, con un indirizzo non condiviso, ci si aspetta circa 2 s per scheda: da verificare sul PC del nonno.
- Interfaccia provata con Playwright: album, ascolto con avanzamento, Successivo, artisti, generi, barra visibile cambiando scheda;
  a 1000 px nessuno scorrimento orizzontale, nessun errore in console.
- **Da provare sul PC vero:** una collezione vera (album divisi male o raccolte non riconosciute → segnalarmeli), ascolto in WebView2,
  tasti multimediali, brani wma aperti con Windows.

## M2 — cosa c'è

- **Database:** migrazione `003_titoli.sql` (`titoli`, `titoli_alias`, colonna `file.titolo_id`).
- **Catalogo** (`cineteca/catalog.py`): collega film ed episodi alle schede con chiavi provvisorie (`nome:<titolo>|<anno>`,
  `serie:<nome>`), unisce le schede con lo stesso identificativo Wikidata, toglie le schede vuote, prepara griglia, scheda e stagioni.
- **Ricerca online** (`cineteca/enricher.py`, thread «schede-online»): Wikidata (`list=search` con `haswbstatement:P31=…`,
  ripiego `wbsearchentities`), `wbgetentities` per dettagli e nomi, riassunto di Wikipedia, locandina da Commons (P3383/P18),
  TMDB facoltativo (`cineteca/tmdb.py`, chiave v3 o token v4). Locandine in `%LOCALAPPDATA%\Cineteca\cache\locandine`, 500 px JPEG.
- **Rete** (`cineteca/net.py`): stesso TLS degli aggiornamenti (truststore), User-Agent dell'app, nuovi tentativi su 429/5xx.
- **Chiave TMDB** (`cineteca/secret.py`): DPAPI di Windows per l'utente; mai restituita dall'API.
- **API:** `GET /api/film`, `GET /api/serie`, `GET /api/titoli/{id}`, `GET /api/titoli/{id}/alternative`,
  `POST /api/titoli/{id}/scegli`, `POST /api/titoli/{id}/nome`, `POST /api/file/{id}/apri`, `POST /api/file/{id}/cartella`,
  `GET /img/locandine/{nome}.jpg` (senza gettone, solo nomi validi), `chiave_tmdb` in `PUT /api/impostazioni`.
- **Interfaccia:** griglia Film (caricamento a blocchi di 60), scheda film, griglia e scheda Serie TV, «Non è questo film»,
  avviso «Collega il disco» che apre il file appena il disco arriva, sezione TMDB in Impostazioni.

### Prove M2
- pytest: 66 prove con rete finta (copie unite, anno decisivo fra omonimi, nome già risolto senza nuove ricerche, serie con copie,
  rete assente e ripresa, correzione a mano, TMDB, segreto, API).
- **Prove contro i servizi veri** su GitHub (`tests/test_rete.py`, `CINETECA_PROVE_RETE=1`, passo non bloccante): La dolce vita,
  Il buono il brutto il cattivo, Il sorpasso, Ladri di biciclette con anno e regista giusti, trama da Wikipedia, Don Matteo,
  locandina di Metropolis da Commons. Tempo per scheda completa ≈ 2 s.
- Interfaccia provata con Playwright su dischi e rete finti (griglia, ordine per anno, ricerca per attore, scheda, Guarda,
  Non è questo film, serie); a 1000 px nessuno scorrimento orizzontale, nessun errore in console.
- **Da provare sul PC vero:** schede su una collezione vera (titoli riconosciuti male → «Non è questo film» e segnalarmeli),
  Guarda con il lettore di Windows, avviso «Collega il disco» con un disco vero, chiave TMDB.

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
  **Confermato sul PC vero il 18/12/2026:** l'aggiornamento dall'app funziona.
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
