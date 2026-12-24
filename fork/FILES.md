# File originali toccati

Ogni riga è un file di Mealie modificato da questo fork. I file nuovi non vanno elencati.

`python fork/check_files.py` confronta il fork con la versione stabile di Mealie su cui si basa. Fallisce se un file toccato manca qui, se i numeri di righe non tornano o se una voce non serve più.

| File | Aggiunte | Tolte | Motivo |
|---|---|---|---|
| `AGENTS.md` | 1 | 0 | Rimanda alle regole in `fork/AGENTS.md` |
| `mealie/db/init_db.py` | 2 | 0 | Avvia le migrazioni delle cerchie, dopo quelle di Mealie |
| `mealie/routes/__init__.py` | 2 | 0 | Registra le rotte `/api/circles` |
| `mealie/services/backups_v2/alchemy_exporter.py` | 2 | 0 | Crea le tabelle delle cerchie prima di ripristinare un backup che le contiene |
