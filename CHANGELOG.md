# Changelog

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
