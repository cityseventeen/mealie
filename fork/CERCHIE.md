# Cerchie

Persone di gruppi diversi si condividono le ricette che scelgono. Ogni persona resta nel proprio gruppo Mealie, che è il suo spazio privato.

## Accendere e spegnere

| Variabile | Predefinito | Effetto |
|---|---|---|
| `CIRCLES_ENABLED` | `false` | Accende le cerchie. Da spente non esistono né le rotte né la voce di menu. |
| `CIRCLES_INVITATION_DAYS` | `7` | Durata di un invito quando chi lo crea non la sceglie, da 1 a 30 giorni. |

Spegnerle non cancella i dati: riaccendendole tornano.

Per costruire l'immagine Docker del fork:

```
python fork/build_image.py
```

Se un antivirus come Avast controlla il traffico HTTPS, i download falliscono con "unknown issuer". In quel caso esporta il suo certificato e passalo con `--ca certificato.pem`.

## Come funzionano

- **Condividere** collega una ricetta a una cerchia. Non la copia. Può farlo solo il proprietario della ricetta.
- **Chi vede cosa** è deciso solo in `mealie/repos/circle_visibility.py`: servono la condivisione, chi guarda tra i membri e il proprietario attuale tra i membri. Elenchi, ricerca, ricetta, foto, allegati, PDF e copie passano tutti da lì. Ogni nuova funzione deve fare lo stesso.
- **Copie:** finiscono nel gruppo di chi le salva, con foto e allegati, e ricordano ricetta, persona e cerchia di origine. Restano anche se l'originale sparisce.
- **Uscita:** le condivisioni di chi esce vengono cancellate, quindi rientrando non tornano da sole.
- **Ruoli:** un solo proprietario, che può passare il ruolo. Se due richieste arrivano insieme, vale solo la prima. Gli amministratori invitano, tolgono i membri e tolgono ricette dalla cerchia. Se l'account del proprietario viene eliminato, la cerchia passa all'amministratore più anziano, o al membro più anziano.
- **Inviti:** link con scadenza e numero di persone. Nel database c'è solo l'impronta del codice. Chi non ha un account può crearlo dal link e riceve un gruppo privato tutto suo, ma solo se chi invita ha il permesso di Mealie "può invitare".

## Foto

Le rotte `/api/media/...` di Mealie non chiedono l'accesso a nessuno: basta conoscere l'identificativo della ricetta. Per questo le cerchie non lo mostrano mai. I membri vedono l'identificativo della condivisione e scaricano le foto da `/api/circles/shares/...`, che controlla ogni richiesta e chiede al browser di non conservarle. Nei testi della ricetta, sia in elenco sia aperta, i collegamenti ai suoi file vengono riscritti allo stesso modo.

Resta un limite: se il testo contiene un collegamento alla foto di un'altra ricetta, chi lo legge può aprire le foto di quell'altra ricetta, anche se non è condivisa.

## Database

Le tabelle hanno il prefisso `circles_` e una catena di migrazioni propria in `mealie/alembic_circles`, con la tabella di versione `circles_alembic_version`.

- Niente tipi enum e solo identificativi UUID: il ripristino di Mealie su PostgreSQL non gestisce altro.
- Le colonne con data usano nomi che Mealie sa già ripristinare, come `created_at` ed `expires_at`.
- SQLite non applica le chiavi esterne: una ricetta o un utente eliminato può lasciare righe orfane, che la regola di visibilità ignora.
- Un backup con cerchie non si ripristina su Mealie originale. Sullo stesso database, invece, Mealie originale funziona e ignora queste tabelle.

## Limiti

- Le ricette condivise non compaiono nella ricerca principale, nel piano pasti, nella spesa o nei ricettari. Per usarle lì si salva una copia.
- Di una ricetta collegata a un ingrediente si vede solo il nome.
- L'amministratore del server può vedere tutto.
- Nel proporle all'originale: migrazione standard, testi in `en-US.json` (l'italiano resta solo qui: là le traduzioni passano da Crowdin), impostazioni in `settings.py`, client in `client-user.ts`, e niente agganci in `init_db.py` e `alchemy_exporter.py`.

## Test

```
CIRCLES_ENABLED=true uv run pytest tests/integration_tests/circles_tests
uv run pytest tests/integration_tests/circles_tests/test_circles_disabled.py
```

Vanno eseguiti con SQLite e con PostgreSQL.
