# Regole di questo fork

Scopo: aggiornare Mealie facilmente, senza conflitti di merge o di logica, e poter proporre le funzioni al progetto originale. Valgono anche le regole di AGENTS.md e CONTRIBUTING.md originali.

## Dove mettere una modifica, in ordine di preferenza
1. Una funzione o impostazione che Mealie ha già.
2. Il servizio separato, tramite API.
3. File nuovi nel fork.
4. Un file originale, solo come punto di aggancio.

## File originali
- Aggiungi il minimo, per esempio la registrazione di una rotta o una voce di menu.
- Vietato riformattare, rinominare, spostare, riordinare o aggiornare dipendenze.
- Registra ogni file toccato in fork/FILES.md, con motivo e righe.
- Uno script confronta il fork con la versione originale e fallisce se trova file toccati e non registrati.

## Backend
- Codice nuovo in moduli propri. Usa i servizi esistenti senza modificarli.
- Aggiungi endpoint nuovi. Non cambiare percorsi, risposte o permessi di quelli esistenti.
- Ogni funzione si attiva da un'impostazione. Se è spenta, Mealie si comporta come l'originale.

## Database
- Mai modificare tabelle, colonne o migrazioni originali.
- Solo tabelle nuove, con un prefisso dedicato.
- Tieni le migrazioni del fork in una catena separata, con una propria tabella di versione. Se non è fattibile, fermati e spiega.
- Tutto deve funzionare con SQLite e PostgreSQL. Verifica che backup e ripristino includano i nuovi dati.

## Frontend
- Pagine, componenti e testi in file nuovi, dove possibile. Riusa i componenti di Mealie.

## Rami
- mealie-next: copia dell'originale, senza modifiche nostre.
- ricettario: ultima versione stabile più le nostre funzioni. È quella installata.
- feat/nome: una sola funzione, creato da mealie-next, solo per le PR.

## Commit
- Piccoli, su un solo argomento. Codice e commenti in inglese.
- Separa le modifiche proponibili da quelle solo nostre, con prefisso "fork:". Queste non entrano mai in una PR.

## Aggiornare Mealie
1. Leggi le note di versione e fai un backup.
2. Unisci la nuova versione stabile in un ramo di prova.
3. Cerca anche i conflitti di logica: funzioni, permessi o tabelle originali cambiati, da cui dipende il nostro codice.
4. Esegui i test originali e i nostri, con le funzioni accese e spente.
5. Prova su una copia del database, poi porta tutto in ricettario.
Se Mealie introduce una funzione equivalente, proponi di passare a quella e di spostare i dati.

## Proporre una PR
1. Prima se ne parla con i responsabili.
2. Crea feat/nome da mealie-next e porta solo i commit della funzione.
3. Usa la migrazione standard di Mealie al posto della nostra catena separata.
4. Togli ogni riferimento al fork, aggiungi test e documentazione, compila la sezione sull'uso dell'AI.
5. Mostra tutto e aspetta l'ok prima di pubblicare.

## Fermati e chiedi se
- serve cambiare la logica o i permessi esistenti
- tocchi più file originali del previsto
- un aggiornamento modifica qualcosa da cui dipendiamo
