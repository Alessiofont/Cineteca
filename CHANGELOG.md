# Changelog

## 1.0.0 — Prima versione completa (18/12/2026)

Cineteca è pronta: dischi letti da soli, schede di film e serie, musica con le copertine, lettore dei film con «Continua a guardare».
M5 (preferiti, «già visto» a mano, filtri) non è prevista.

### Novità
- **Benvenuto alla prima apertura:** tre passi in parole semplici (collega un disco, premi Guarda, ascolta la musica).
- **Pagina Aiuto** (nuova scheda in alto): come funziona, i tasti del lettore, le serie, la musica, come correggere un titolo,
  cosa fare se qualcosa non va; tasto «Rivedi il benvenuto».
- **Copia di sicurezza del database** ogni giorno in `%LOCALAPPDATA%\Cineteca\copie`, tenute le ultime 7
  (correzioni, posizioni dei film, nomi dei dischi non si perdono).

### Più veloce con collezioni grandi
- Provata con un catalogo simulato da circa 5 TB (4.000 film, 7.500 episodi, 39.000 brani su 8 dischi):
  tutte le schermate rispondono in meno di mezzo secondo.
- Prima lettura dei nomi dei file circa 25 volte più veloce (guessit si usa solo quando serve davvero):
  da 146 a 6 secondi per 50.000 file (senza contare il tempo del disco USB).
- Collegamento dei brani agli album da 6 a 1,3 secondi; elenco degli artisti caricato a blocchi.
- Riconosciuto anche «parte 2» / «CD 2» scritto in due parole.

### Da fare dopo l'aggiornamento
- Niente. Alla prima apertura dopo l'aggiornamento compare il benvenuto: «Ho capito, cominciamo».

## 0.5.0 — M4 Lettore dei film (18/12/2026)

### Novità
- **Lettore dei film dentro Cineteca** (mpv incluso nell'installer): legge praticamente tutti i formati (avi, mkv, mp4, DivX, mpg, vob, wmv…)
  senza installare niente. «Guarda» apre il film in una **finestra grande**.
- **Tasti grandi con la scritta** in basso: Pausa / Riprendi, − 10 s, + 10 s, Volume −, Volume +, **Schermo intero** / Finestra, **Esci**.
  Sopra, la barra di avanzamento con i tempi: un clic salta a quel punto. La barra compare muovendo il mouse e resta in pausa.
- Tastiera: Spazio pausa, frecce avanti/indietro di 10 secondi e volume, Invio o doppio clic schermo intero,
  Esc esce dallo schermo intero (e, in finestra, chiude il film).
- **Lingue:** audio italiano se il file ne ha più d'uno; sottotitoli spenti, accesi solo se l'audio non è italiano e c'è un sottotitolo italiano.
- **Continua a guardare** in cima alla scheda Film: film ed episodi lasciati a metà, con «Riprendi da 1:12:30».
- **Nella scheda del film:** «Riprendi da …» e «Ricomincia dall'inizio» con la barra di quanto si è visto.
- **Serie TV:** finito un episodio, «Prossimo episodio fra 10 secondi» con «Guarda subito» e «Fermati»; negli episodi lasciati a metà
  il tasto diventa «Riprendi da …», quelli visti fino in fondo hanno il segno «Visto».
- **Film in più parti** (CD1, CD2): le parti si susseguono da sole.
- La posizione si salva ogni 2 secondi e alla chiusura; un film è «visto» oltre il 92% o a meno di 4 minuti dalla fine.
- Mentre si guarda un film l'aggiornamento automatico aspetta la fine.

### Da fare dopo l'aggiornamento
- Niente: l'installer porta anche il lettore. La prima volta Windows potrebbe chiedere il permesso per la scheda video: va bene «Consenti».

## 0.4.0 — M3 Musica (18/12/2026)

### Novità
- **Tag dei brani** letti da soli (titolo, artista, album, traccia, disco, anno, genere, durata) per mp3, flac, m4a, ogg, wma, ape…
  Senza tag si ricavano dalle cartelle: «Artista\\Album\\01 - Titolo.mp3», «Artista - Album\\…», «Artista - Titolo.mp3».
- **Album**: una scheda per album anche se è su più dischi. Le raccolte (più artisti, «Sanremo 1965») stanno sotto
  **«Artisti vari»**; i loro brani si trovano anche dalla pagina di ogni artista («Brani in altre raccolte»).
- **Copertine**: prima l'immagine nella cartella (folder.jpg, cover.jpg…), poi quella dentro il brano, poi online
  da MusicBrainz e Cover Art Archive, in sottofondo (1 richiesta al secondo, senza chiave). Senza copertina: copertina generata.
- **Scheda Musica**: Album (prima vista, griglia di copertine), Artisti, Generi (con i generi dei tag tradotti in italiano:
  Soundtrack → Colonna sonora, Classical → Classica…), ricerca per album, artista o brano.
- **Pagina album**: «Ascolta l'album», «In ordine casuale», elenco dei brani con «Ascolta» (divisi per disco se l'album ne ha più di uno).
- **Pagina artista**: album dell'artista e «Ascolta tutto in ordine casuale».
- **Barra del lettore** in fondo alla finestra, sempre visibile mentre si cambia scheda: Precedente, Riproduci/Pausa, Successivo,
  posizione nel brano, Volume (ricordato), Chiudi. Funzionano anche i tasti multimediali della tastiera.
- Formati ascoltati dentro Cineteca: mp3, m4a/aac, flac, ogg/opus, wav. Gli altri (wma, ape, aiff…) si aprono con il lettore di Windows.
- Brani su un disco non collegato: «Collega il disco "…"» e la musica parte appena il disco arriva.

### Da fare dopo l'aggiornamento
- Niente. Alla prossima lettura di ogni disco Cineteca legge i tag dei brani già trovati (per 10.000 brani da USB
  servono alcuni minuti) e poi cerca le copertine che mancano.

## 0.3.0 — M2 Film e serie (18/12/2026)

### Novità
- **Schede dei film e delle serie**, cercate da sole in sottofondo appena un titolo entra in catalogo:
  titolo italiano e originale, anno, durata, generi, regia, attori (da Wikidata), trama (dal riassunto di Wikipedia)
  e locandina quando è su Wikimedia Commons. Nessuna chiave necessaria.
- Senza internet le schede restano col nome del file e si completano da sole appena torna la connessione.
- **Una sola scheda per film** anche se ci sono più copie su più dischi: nella scheda «Si trova su» elenca tutte le copie,
  con disco, qualità e dimensione.
- **Griglia dei film** con locandine o copertine generate (titolo e anno su un colore), ordine alfabetico,
  «Aggiunti di recente» o «Per anno», ricerca per titolo, attore o regista. I film su dischi scollegati sono in grigio.
- **Scheda film**: tasto **Guarda** (apre la copia migliore con il lettore di Windows; in M4 arriva il lettore integrato),
  «Apri cartella», attori cliccabili, elenco delle copie con «Guarda questa copia».
- **Disco non collegato**: «Collega il disco "WD Rosso 2TB"»; appena il disco viene collegato il film parte da solo.
- **Non è questo film / Non è questa serie**: proposte da Wikidata, ricerca con un altro titolo oppure titolo scritto a mano.
  Le schede corrette a mano non vengono più cambiate.
- **Serie TV**: griglia delle serie, scheda con stagioni ed episodi e tasto Guarda per ogni episodio.
- **TMDB facoltativo**: in Impostazioni si può inserire una chiave gratuita di TMDB (salvata cifrata con DPAPI di Windows);
  aggiunge locandine e trame in italiano anche alle schede già trovate.
- Avviso in Film e Serie TV mentre le schede si stanno cercando, con quante ne mancano.

### Da fare dopo l'aggiornamento
- Niente. Alla prima apertura Cineteca cerca le schede di tutti i titoli già trovati: circa 2 secondi a titolo,
  in sottofondo (per 3.000 film un paio d'ore), e intanto l'app si può usare.

## 0.2.1 — Correzione aggiornamenti (18/12/2026)

### Correzioni
- Su alcuni PC «Controlla aggiornamenti» diceva «Non riesco a controllare gli aggiornamenti» anche con internet funzionante.
  Causa probabile: Python vede solo i certificati già presenti in Windows e rifiutava la connessione a GitHub.
  Ora la verifica la fa Windows stesso (truststore), con un elenco di certificati incluso come riserva (certifi).
- Il messaggio di errore dice il motivo (certificato, tempo scaduto, risposta di GitHub…) e il log registra tutti i dettagli.
- La CI prova il controllo degli aggiornamenti con il programma compilato su Windows.

### Da fare dopo l'aggiornamento
- **Una volta sola, a mano:** chi ha la 0.1.0 o la 0.2.0 che non riesce ad aggiornarsi deve scaricare e installare
  `Cineteca-Setup.exe` dalla release `latest` (sopra la versione installata, i dati restano). Da qui in poi gli aggiornamenti tornano automatici.

## 0.2.0 — M1 Dischi e scansione (18/12/2026)

### Novità
- Cineteca riconosce da sola i dischi collegati: dischi esterni, dischi interni secondari (D:, E:…) e chiavette.
  Esclusi il disco di sistema, le unità di rete e i lettori CD/DVD.
- Ogni disco si riconosce dal numero di serie del volume: se cambia lettera resta lo stesso disco.
- **Quando legge:** appena il disco viene collegato (controllo ogni 3 secondi), a ogni avvio dell'app e ogni ora
  mentre resta collegato. Dalla seconda volta legge solo le novità: pochi secondi.
- Lettura a velocità intermedia: un disco alla volta, sotto la priorità normale e con brevi pause, così il PC resta usabile.
- Se il disco viene staccato a metà, quello già letto resta e la lettura riprende al ricollegamento.
- Classificazione dal nome del file: film, episodi (S01E02, 1x02, cartelle «Stagione 1»), brani; ignorati i video
  personali (nomi da fotocamera o telefono), le anteprime, i file troppo piccoli e le parti o gli extra dei DVD.
- Durata e risoluzione dei video lette con MediaInfo; i «film» sotto i 40 minuti vengono ignorati (gli episodi no).
- Titoli puliti all'italiana: «La.dolce.vita.1960.ITA.avi» → «La dolce vita» (1960).
- Scheda **Dischi**: stato (collegato / non collegato, con la lettera), quanti film, serie, episodi e brani, spazio usato,
  ultima lettura, avanzamento della lettura in corso, nome del disco modificabile.
- **Vedi i file**: elenco grezzo di quanto trovato su ogni disco, diviso in Film, Episodi, Brani e Ignorati (con il motivo), con ricerca.
- **Cartelle del computer**: si aggiungono con «Aggiungi una cartella» (finestra di scelta di Windows) e si tolgono con «Togli».
- Notifica di Windows a fine lettura: «WD Rosso 2TB: 23 film e 4 brani nuovi».
- Le schermate Film, Serie TV e Musica dicono quanti titoli sono già stati trovati.

### Da fare dopo l'aggiornamento
- Niente: l'aggiornamento arriva da solo. Alla prima apertura Cineteca legge tutti i dischi collegati;
  per 5 TB servono da 20 a 45 minuti, e intanto l'app si può usare.

## 0.1.0 — M0 Fondamenta (18/12/2026)

### Novità
- Programma per Windows 11 con finestra propria (WebView2) e interfaccia in italiano.
- Parte con Windows e resta nell'area di notifica, con il menu «Apri Cineteca» / «Controlla aggiornamenti» / «Esci».
- Chiudendo la finestra l'app non si ferma: resta vicino all'orologio.
- Una sola istanza: riaprendola torna in primo piano quella già aperta.
- Schede Film, Serie TV, Musica e Dischi (ancora vuote) e Impostazioni funzionanti:
  avvio con Windows, apertura della finestra all'avvio, dimensione del testo, versione e aggiornamenti.
- Aggiornamento automatico: all'avvio e ogni 6 ore l'app controlla la release `latest` su GitHub,
  scarica l'installer, ne verifica l'impronta SHA-256 e si aggiorna da sola.
- Database SQLite in `%LOCALAPPDATA%\Cineteca` con migrazioni numerate.
- Build automatica su GitHub Actions: test → interfaccia → PyInstaller → installer Inno Setup → release `latest`.

### Da fare dopo l'aggiornamento
- Prima installazione: scaricare `Cineteca-Setup.exe` dalla release `latest` e avviarlo (non servono permessi di amministratore).
  Dalla volta successiva gli aggiornamenti arrivano da soli.
