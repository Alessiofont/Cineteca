# Cineteca — Specifiche

Approvate il 18/12/2026 insieme al mockup (https://claude.ai/artifact/QtyFhwMLBm3YcD5h7iUkkw).
Da qui in poi questo file è la fonte di verità; il documento di avvio nel progetto AleServer resta come storia delle decisioni.

---

## 1. Cos'è

Programma per Windows che cataloga in automatico **film, serie TV e musica** sparsi su tanti hard disk esterni.
È pensato per il nonno di un amico: lui deve solo collegare un disco, al resto pensa l'app.

**Principi**
- **Zero configurazione:** si installa, parte con Windows e lavora da sola.
- **Sola lettura:** l'app non rinomina, non sposta e non cancella mai nulla sui dischi.
- **Semplice da guardare:** locandine grandi, testo grande, poche schede, ogni tasto ha la sua scritta (niente tasti con la sola icona).
- **Tutto visibile:** niente PIN e niente area nascosta; anche le correzioni sono a portata di mano.

## 2. Decisioni prese

| Tema | Scelta |
|---|---|
| Nome | **Cineteca** |
| Piattaforma | PC **Windows 11**, programma installabile, **parte all'avvio di Windows** |
| Serie TV | **Scaffale a parte** |
| Video personali/brevi | **Ignorati** (non entrano in catalogo) |
| Quantità di dati | circa **5 TB** in tutto |
| Riproduzione | **Sul PC stesso**, con un lettore integrato |
| Riconoscimento | **Online, ibrido e senza segreti pubblici:** film e serie da **Wikidata/Wikipedia** (libere, senza chiave) e, se in Impostazioni c'è una chiave **TMDB**, anche da lì per locandine e trame migliori. Musica dai tag + MusicBrainz/Cover Art Archive (senza chiave) |
| Dischi | **Sola lettura** |
| Schermata principale | **Griglia di locandine grandi** |
| Disco non collegato | **I titoli restano in catalogo.** Al clic compare «Collega il disco "WD Rosso 2TB"» e il film parte da solo appena il disco viene collegato |
| Aggiornamenti | **Automatici:** ogni push su `main` produce una build e l'app si aggiorna da sola |
| Repo | **Pubblico** su GitHub (`Alessiofont/Cineteca`) |
| Casi dubbi | **Miglior ipotesi:** si prende il risultato migliore e lo si può correggere dopo |
| Gestione | **Tutto visibile,** nessun PIN |
| Extra in v1 | **Continua a guardare**. Preferiti, «già visto» a mano e filtri (M5) **non previsti** (decisione del 18/12/2026) |
| Rifinitura 1.0 | prova con catalogo enorme, copia di sicurezza giornaliera, benvenuto alla prima apertura, pagina Aiuto (decisione del 18/12/2026) |
| Aspetto | tema scuro «sala cinema» con accento ambra, font **Atkinson Hyperlegible**, testo base 20 px, tasti alti almeno 48 px (dal mockup approvato) |

## 3. Funzioni

### 3.1 Avvio e presenza
- Parte con Windows e si mette nell'area di notifica (icona vicino all'orologio, con il menu «Apri Cineteca» / «Controlla aggiornamenti» / «Esci»).
- Chiudendo la finestra l'app resta attiva nell'area di notifica.
- Facoltativo: la finestra si apre già all'avvio di Windows (da Impostazioni, attivo di default).
- Una sola istanza: se la si riapre, torna in primo piano quella già aperta.

### 3.2 Rilevamento dei dischi
- **Unità lette da sole:** dischi esterni, dischi interni secondari (D:, E:…) e chiavette (decisione del 18/12/2026).
  Esclusi il disco di sistema (C:), le unità di rete e i lettori CD/DVD.
- Ogni disco è riconosciuto dal **numero di serie del volume** (più l'etichetta), non dalla lettera: E: oggi e F: domani restano lo stesso disco.
- **Quando si legge:** il controllo delle unità gira ogni 3 secondi; un disco si legge appena collegato, a ogni avvio dell'app
  e poi ogni ora finché resta collegato. Le letture dopo la prima sono incrementali e durano pochi secondi.
- **Cartelle del computer** aggiunte a mano (es. `C:\Users\Nonno\Video`): stessa lettura dei dischi; si aggiungono con la finestra
  di scelta di Windows e si tolgono con «Togli». Non si possono aggiungere cartelle che stanno già su un disco letto da solo,
  né cartelle dentro (o che contengono) un'altra cartella aggiunta, né un disco intero.
- Notifica di Windows a fine lettura: «Disco "WD Rosso 2TB": 23 film e 4 brani nuovi».
- Scheda **Dischi:** nome, collegato o no (con la lettera), spazio, numero di film, serie, episodi e brani, ultima lettura,
  avanzamento della lettura in corso. Si può dare un nome amichevole al disco (es. «Disco western»).
- **Vedi i file:** elenco di quanto trovato su un disco, diviso in Film, Episodi, Brani e Ignorati (con il motivo), con ricerca.
- Non previsti (decisione del 18/12/2026): tasti per rileggere a mano, fermare una lettura o dimenticare un disco.

### 3.3 Scansione
- Un disco alla volta, con **priorità intermedia**: il thread di lettura gira sotto la priorità normale (CPU) e fa brevi pause.
- Visita tutte le cartelle e salta quelle di sistema (`$RECYCLE.BIN`, `System Volume Information`, `Windows`, `Program Files`,
  `ProgramData`, `AppData`…) e quelle nascoste di sistema; non segue i collegamenti.
- **Video:** mkv, mp4, avi, mov, wmv, mpg/mpeg, m4v, ts/m2ts, vob, iso, flv, webm, divx, 3gp, ogv, rm/rmvb, asf.
- **Audio:** mp3, flac, m4a/aac, wav, ogg/oga, opus, wma, ape, aiff, alac, mka, wv, mpc.
- **Fase «elenco»:** trova i file, li classifica dal nome e li salva a gruppi di 300 (se il disco viene staccato, quanto già letto resta).
- **Fase «dettagli»:** legge durata, risoluzione e lingue dell'audio dei video nuovi con MediaInfo e applica la regola dei 40 minuti.
- **Incrementale:** ogni file si ricorda con percorso + dimensione + data di modifica; alle letture successive si elaborano solo le novità.
- I file che spariscono da un disco collegato vengono tolti dal catalogo solo dopo un elenco completo; quelli di un disco scollegato restano.
- **Sola lettura:** sui dischi non si scrive niente.
- Si tengono le ultime 50 letture per disco nella tabella `scansioni`.

### 3.4 Riconoscimento di film e serie
1. Dal nome del file e della cartella si ricavano titolo, anno e indizi (risoluzione, «ITA»…). Esempio: `Il.Buono.Il.Brutto.Il.Cattivo.1966.ITA.DVDRip.avi` → «Il buono, il brutto, il cattivo», 1966.
2. **Ricerca a due fonti:**
   - **Wikidata (sempre, senza chiave):** film (Q11424) o serie (Q5398426) per titolo italiano o originale. Fornisce titolo italiano, anno, generi, regista, attori, durata e l'identificativo TMDB/IMDb. La trama arriva dall'introduzione della voce di Wikipedia in italiano (in inglese se manca); la locandina solo quando è su Commons (succede soprattutto con i film vecchi).
   - **TMDB (solo se c'è una chiave in Impostazioni):** usa l'identificativo trovato su Wikidata, oppure fa una ricerca in italiano. Aggiunge locandina, sfondo e trama in italiano, e completa ciò che manca.
   - Il risultato migliore si sceglie in base a titolo simile, anno uguale o vicino e durata compatibile.
3. Si salvano titolo italiano e originale, anno, locandina (in cache sul PC), trama, generi, regista, primi attori e durata. **Senza locandina** si genera una copertina pulita con titolo e anno su fondo colorato, sempre leggibile.
4. **Miglior ipotesi:** si prende il risultato con il punteggio più alto (somiglianza del titolo con etichetta, titolo originale
   e alias; anno uguale +0,3, a un anno di distanza +0,15, diverso −0,25; durata compatibile ±0,1; piccolo vantaggio alle opere
   con una voce su Wikipedia, per gli omonimi senza anno). Sotto 0,45 la scheda resta «non trovata» col nome del file.
   Ogni scheda ha il tasto **«Non è questo film»**: 5 proposte, ricerca con un altro titolo, oppure titolo scritto a mano.
   Le schede corrette a mano non vengono più toccate dalla ricerca automatica.
5. Senza internet il film entra con il nome ripulito e viene arricchito appena torna la rete (dopo 3 errori di rete di fila
   si aspettano 5 minuti; le schede in errore si riprovano dopo 20 minuti).
6. **Una scheda per opera** (decisione del 18/12/2026): più copie dello stesso film, anche su dischi diversi, finiscono sulla stessa
   scheda (stesso identificativo Wikidata). Il nome provvisorio già risolto resta come alias, così le copie nuove non si ricercano.
7. **Tempi:** circa 2 secondi per scheda (ricerca, dettagli, nomi, trama), una richiesta alla volta; la ricerca parte da sola
   in sottofondo appena un titolo entra in catalogo (decisione del 18/12/2026).
- Video riconosciuti come episodi (`S01E02`, `1x02`, cartelle «Stagione 1») → scaffale **Serie TV**: serie → stagioni → episodi, con locandina e trama della serie dalle stesse fonti dei film. «Continua a guardare» propone l'episodio successivo.
- Video personali o brevi vengono **ignorati**: durata sotto i 40 minuti, oppure nomi da fotocamera o telefono (`VID_2019…`, `MOV_0012`, `DSC…`, `20190512_101010`). Gli episodi delle serie e i DVD non vengono scartati per la durata.
- Ignorati anche anteprime e trailer piccoli, video sotto i 5 MB, audio sotto i 50 KB.
- **DVD:** in una cartella `VIDEO_TS` il film è il gruppo `VTS_xx` più grande (primo file `VTS_xx_1.VOB`, titolo dalla cartella sopra); gli altri gruppi sono «contenuto extra del DVD». Le immagini `.iso` sono film.
- **Titoli:** guessit serve solo a capire tipo, stagione, episodio e parti (CD1/CD2); il titolo si pulisce con una regola propria che conserva le parole italiane («La dolce vita», non «La dolce»).

### 3.5 Riconoscimento musica
- Dati letti dai tag con mutagen nella fase «dettagli» della lettura (titolo, artista, album, artista dell'album, traccia,
  disco, anno, genere, durata, raccolta).
- Senza tag si ricava tutto dalle cartelle: `Artista\Album\01 - Titolo.mp3`, `Artista - Album\05 Titolo.mp3`,
  `Artista - Titolo.mp3`, `(1972) Album`, sottocartelle `CD2`; una sola cartella sopra il brano è l'artista.
  Le cartelle dicono l'artista solo se i tag non ne hanno nessuno.
- **Album:** i brani di una cartella con lo stesso album; chiave artista + titolo normalizzati, quindi lo stesso album su più dischi
  è una sola scheda (le copie dello stesso brano si mostrano una volta, preferendo quella collegata e più grande).
- **Raccolte** (decisione del 18/12/2026): con «artista dell'album» Various Artists / AA.VV., flag compilation, oppure artisti diversi
  senza artista dell'album → album sotto **«Artisti vari»**. I brani restano trovabili dalla pagina dell'artista.
- **Copertina** (ricerca online decisa il 18/12/2026): prima un'immagine nella cartella (`folder`, `cover`, `front`, `AlbumArt…`),
  poi quella dentro il file (ID3, FLAC, MP4), poi online (MusicBrainz release group con punteggio ≥ 90 e titolo simile,
  Cover Art Archive `front-500`), in sottofondo a 1 richiesta al secondo. Se il disco non è collegato e online non c'è,
  si riprova quando il disco viene letto.
- **Generi:** primo genere del tag, tradotto in italiano per i più comuni (Soundtrack → Colonna sonora, Classical → Classica, Opera → Lirica…).
- Si naviga per **Album** (prima vista, decisione del 18/12/2026) → brani, **Artisti** → album, **Generi** → album.

### 3.6 Riproduzione
- **Film (da M4):** mpv incluso nell'installer (`mpv\mpv.exe`, build di shinchiro), con la barra di comandi di Cineteca
  (`cineteca/mpv/cineteca.lua`) al posto di quella di mpv e i tasti di `cineteca/mpv/input.conf`.
  - **Finestra grande** (massimizzata) con i tasti **«Schermo intero» / «Finestra»** ed **«Esci»** ben scritti (decisione del 18/12/2026),
    più Pausa/Riprendi, − 10 s, + 10 s, Volume −, Volume +; barra di avanzamento con i tempi e salto col clic.
    La barra compare muovendo il mouse, sparisce dopo 3 s mentre il film va e resta visibile in pausa.
  - Tastiera: Spazio/clic destro pausa, frecce ±10 s e volume, Maiusc+frecce ±60 s, Invio/doppio clic/F schermo intero,
    Esc: da schermo intero torna alla finestra, in finestra chiude; Q e la X della finestra chiudono.
  - **Lingue** (decisione del 18/12/2026): audio italiano preferito; sottotitoli spenti, accesi solo se l'audio non è italiano e c'è un sottotitolo italiano.
  - **Episodi** (decisione del 18/12/2026): lista con l'episodio scelto e i successivi su dischi collegati; a fine episodio
    «Prossimo episodio fra 10 secondi» con «Guarda subito» e «Fermati». **Parti di un film:** si susseguono senza chiedere.
  - **Posizione:** lo script scrive lo stato ogni 2 s (e alla chiusura, con l'ultima posizione buona) in un file JSON; Cineteca la salva
    in `visioni`. Sotto i 30 s non si salva il punto; «visto» oltre il 92% o a meno di 4 minuti dalla fine (dopo metà film).
  - Mentre il lettore è aperto l'aggiornamento automatico aspetta.
  - Senza mpv (sviluppo) «Guarda» usa il programma predefinito di Windows.
- **Musica (da M3, decisione del 18/12/2026):** barra del lettore dentro Cineteca (elemento audio di WebView2, brani dal server locale
  con salto nel brano) con Precedente, Riproduci/Pausa, Successivo, posizione, Volume e Chiudi; resta visibile cambiando scheda;
  tasti multimediali della tastiera. Si ascolta un album intero, in ordine casuale, o tutto un artista in ordine casuale.
  Formati: mp3, m4a/aac, flac, ogg/opus, wav; gli altri si aprono con il lettore di Windows.
- **Continua a guardare** (decisione del 18/12/2026): in cima alla scheda Film (film ed episodi lasciati a metà, uno per scheda,
  il più recente per primo) e nella scheda del film («Riprendi da …» / «Ricomincia dall'inizio»).
- Su disco scollegato: «Collega il disco "…"»; quando il disco arriva, il film parte da solo.

### 3.7 Preferiti, già visto, filtri — non previsti
Decisione del 18/12/2026: M5 non si fa. Restano la ricerca per titolo/attore/regista nei Film, quella per album/artista/brano nella Musica,
l'ordine dei film (alfabetico, aggiunti di recente, per anno) e il segno «Visto» automatico sugli episodi visti fino in fondo.

### 3.7 bis Benvenuto, Aiuto, copie di sicurezza (1.0)
- **Benvenuto** alla prima apertura (impostazione `benvenuto_visto`): tre passi e «Ho capito, cominciamo» / «Leggi l'Aiuto»;
  si rivede dalla pagina Aiuto.
- **Aiuto**: scheda in alto con spiegazioni in parole semplici e la tabella dei tasti del lettore.
- **Copia di sicurezza**: una al giorno (2 minuti dopo l'avvio, poi controllo ogni ora), API di backup di SQLite,
  `%LOCALAPPDATA%\Cineteca\copie\cineteca-AAAA-MM-GG.db`, ultime 7. Data dell'ultima copia nella pagina Aiuto.

### 3.8 Schermate
- **Film:** riga «Continua a guardare» (M4), poi la griglia di locandine con ricerca e ordine in alto
  (**alfabetico** di default, «Aggiunti di recente», «Per anno»; decisione del 18/12/2026); i filtri arrivano in M5.
- **Serie TV:** griglia delle serie → stagioni → episodi, con il segno «già visto» per ogni episodio.
- **Scheda film:** locandina, titolo, anno, durata, trama, generi, regista, attori (cliccabili → filtro), disco in cui si trova, tasti «Guarda», «Preferito», «Già visto», «Non è questo film», «Apri cartella».
- **Musica:** griglia di copertine (Artisti / Album / Generi).
- **Dischi**, **Impostazioni** (avvio con Windows, apertura della finestra all'avvio, dimensione del testo, chiave TMDB, aggiornamenti), **Aiuto**.
- Testo grande (base 20 px, regolabile), contrasto alto. Si usa bene con il mouse.

## 4. Scelte tecniche

| Livello | Scelta |
|---|---|
| Linguaggio | **Python 3.12** |
| Interfaccia | **Vue 3 + Vite** dentro una finestra **pywebview** (WebView2 di Windows 11) |
| Backend locale | **FastAPI** + uvicorn su `127.0.0.1` con porta casuale, raggiungibile solo dal PC |
| Database | **SQLite** in WAL con migrazioni numerate (`cineteca/migrations/NNN_*.sql`), in `%LOCALAPPDATA%\Cineteca` insieme a log e cache |
| Dischi | `psutil` + API Windows (`GetVolumeInformation`) per il numero di serie |
| Nomi dei file | `guessit` |
| Metadati | Wikidata (SPARQL + `wbsearchentities`) e Wikipedia REST (riassunto); TMDB facoltativo; MusicBrainz + Cover Art Archive; `mutagen` per i tag audio; `pymediainfo` per durata e qualità |
| Lettore | **mpv** incluso (build Windows di shinchiro, scaricata dalla CI); barra di comandi in Lua; stato scambiato con un file JSON |
| Area di notifica | `pystray`; notifiche di Windows |
| Istanza unica | porta fissa locale `127.0.0.1:48517`: la seconda istanza chiede alla prima di mostrarsi ed esce |
| Pacchetto | **PyInstaller** (cartella) + installer **Inno Setup** per l'utente corrente (niente permessi di amministratore), in `%LOCALAPPDATA%\Programs\Cineteca` |
| Avvio con Windows | voce `Cineteca` in `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` con `--avvio`; la scrive l'installer e la gestisce l'interruttore in Impostazioni |
| CI | **GitHub Actions** `windows-latest`: test → build frontend → PyInstaller → Inno Setup → release `latest` |
| Aggiornamento | all'avvio (dopo 1 minuto) e ogni 6 ore l'app legge `latest.json` dalla release `latest`; se il numero di build è più alto scarica l'installer, controlla lo SHA-256, lo avvia in silenzio e si chiude; l'installer la riapre |
| Versioni | file `VERSION` + numero di build della CI: `0.1.0+57`. Le build locali sono `+0` e non si aggiornano da sole |

**Release:** un solo tag mobile `latest`, riscritto dalla CI a ogni push su `main`. Nessun tag di versione.
Indirizzi fissi: `https://github.com/Alessiofont/Cineteca/releases/download/latest/latest.json` e `.../Cineteca-Setup.exe`.

**Nessun segreto pubblico:** nessuna chiave né nel repo né nell'exe. La chiave TMDB è facoltativa e si inserisce in Impostazioni, salvata cifrata con DPAPI di Windows per l'utente. Wikidata, Wikipedia e MusicBrainz si interrogano con lo User-Agent `Cineteca/<versione> (github.com/Alessiofont/Cineteca)`, rispettando i loro limiti (MusicBrainz: 1 richiesta al secondo) e con una cache locale.

## 5. Fuori dalla v1
- Modifiche ai file sui dischi (rinomina, spostamento, eliminazione dei doppioni).
- Riproduzione su TV in rete (DLNA) e accesso a distanza.
- Segnalazione dei doppioni.
- Sottotitoli scaricati online (mpv usa quelli già presenti accanto al file).
- Connettore MCP: l'app gira su un PC che non è il server di casa.
- Tema chiaro.

## 6. Milestone

| | Contenuto | Versione |
|---|---|---|
| **M0 Fondamenta** | repo, CI con installer, release `latest`, avvio con Windows, area di notifica, aggiornamento automatico, finestra con le schede vuote e Impostazioni | 0.1.0 |
| **M1 Dischi e scansione** | rilevamento dei dischi, scansione incrementale, catalogo grezzo, scheda Dischi, cartelle del computer | 0.2.0 |
| **M2 Film e serie** | riconoscimento Wikidata + TMDB facoltativo, copertine generate, griglia, scheda film, scaffale Serie TV, «Non è questo film» | 0.3.0 |
| **M3 Musica** | tag, copertine, Artisti/Album/Generi, barra del lettore | 0.4.0 |
| **M4 Lettore** | mpv integrato, Continua a guardare, disco scollegato → «collega e parte» | 0.5.0 |
| ~~M5 Preferiti e filtri~~ | non prevista (decisione del 18/12/2026) | — |
| **1.0 Rifinitura** | prova con catalogo enorme e ottimizzazioni, copia di sicurezza, benvenuto, Aiuto | 1.0.0 |

**Prove:** pytest con Wikidata/TMDB finti e dischi finti (cartelle di prova con nomi di file reali e strani); e2e con Playwright sull'interfaccia; build, installazione silenziosa e avvio provati nella CI su `windows-latest`.

## 7. Stima della prima scansione (circa 5 TB)
- Elenco dei file: pochi minuti per disco.
- Lettura di durata e tag da USB: è la parte lenta, da circa 10 a 30 minuti in tutto a seconda di quanti brani ci sono.
- Schede e locandine online: qualche minuto per qualche migliaio di film.
- **In totale da 20 a 45 minuti**, una volta sola. I titoli compaiono man mano, quindi l'app si può usare subito. Le scansioni successive sono incrementali e durano pochi secondi.
