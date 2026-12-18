# Cineteca

Programma per Windows che cataloga da solo film, serie TV e musica sparsi su tanti hard disk esterni.
Si collega un disco e l'app lo legge, riconosce i titoli e li mette in ordine. I file sui dischi non vengono mai toccati.

- **Scaricare:** [Cineteca-Setup.exe](https://github.com/Alessiofont/Cineteca/releases/download/latest/Cineteca-Setup.exe) (release `latest`, sempre aggiornata)
- **Specifica:** [docs/SPECIFICHE.md](docs/SPECIFICHE.md)
- **Stato:** [docs/STATO.md](docs/STATO.md)
- **Installazione e sviluppo:** [docs/installazione.md](docs/installazione.md)

## Struttura

| Cartella | Cosa contiene |
|---|---|
| `cineteca/` | programma Python: server locale FastAPI, database, finestra, area di notifica, aggiornamenti |
| `cineteca/migrations/` | migrazioni SQL numerate (`001_…`, `002_…`) |
| `frontend/` | interfaccia Vue 3 + Vite (la build finisce in `cineteca/web/`) |
| `packaging/` | spec PyInstaller, script Inno Setup, icona, scrittura dei dati di build |
| `tests/` | prove pytest |
| `.github/workflows/` | build e release automatica |
