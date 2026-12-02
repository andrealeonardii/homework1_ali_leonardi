# Registro delle decisioni del gruppo

Questa pagina è l'indice delle scelte progettuali. Ogni tema ha una pagina breve nella [wiki](wiki/README.md); la motivazione completa resta accanto alla decisione, così si può consultare un solo argomento per volta e riutilizzare il materiale nella relazione.

Il gruppo ha approvato la **suddivisione in quattro servizi** il 28 novembre 2026.

**Priorità di progettazione indicata dal gruppo:** discutere in dettaglio [comunicazioni e idempotenza](wiki/progettazione/comunicazioni-idempotenza.md) prima di fissare contratti e implementare gli ordini. Il confronto non approva automaticamente alcun protocollo o meccanismo.

| Tema | Pagina | Stato |
| --- | --- | --- |
| Confini e responsabilità dei servizi | [Servizi](wiki/decisioni/servizi.md) | Approvata il 28 novembre 2026 (`users`, `market-data`, `orders` e `portfolio`). |
| Comunicazioni tra servizi e gestione dei fallimenti | [Comunicazioni](wiki/decisioni/comunicazioni.md) | Il 30 novembre 2026 il gruppo ha approvato preparazione e conferma gRPC. Due tentativi di preparazione senza risposta producono `FAILED`. La conferma già decisa viene recuperata automaticamente. |
| Linguaggio, framework, database e dati | [Tecnologie e dati](wiki/decisioni/tecnologie-dati.md) | Approvati Python, FastAPI, SQLAlchemy e PostgreSQL il 28 novembre 2026. |
| Container, volumi, reti e scalabilità | [Infrastruttura](wiki/decisioni/infrastruttura.md) | Approvata un'istanza PostgreSQL dedicata per ciascuno dei quattro servizi il 28 novembre 2026. |
| Fonte dei prezzi, raccolta e recupero | [Dati di mercato](wiki/decisioni/dati-mercato.md) | Il 2 dicembre 2026 il gruppo ha approvato il ciclo unico alle 00:15 di New York nei giorni di borsa. Per un titolo senza quotazioni l'ordine è rifiutato. Se il titolo è già quotato e manca la nuova seduta attesa, l'ordine resta `PENDING` fino alla raccolta. |
| Ordini, concorrenza e idempotenza | [Ordini](wiki/decisioni/ordini.md) | Approvati UUID del client, elaborazione di un ordine alla volta per portafoglio e regole per duplicati e riuso dell'ID. Documentate le verifiche dei tre invarianti. |
| Registrazione, cancellazione e ciclo di vita degli utenti | [Utenti](wiki/decisioni/utenti.md) | Il 1 dicembre 2026 il gruppo ha richiesto il profilo completo, login, logout e cancellazione del proprio profilo. L'apertura automatica e la cancellazione a cascata conservano i passi idempotenti già approvati. |

Per ogni scelta usare il [modello di decisione](wiki/decisioni/modello.md). Un agente AI presenta alternative con pro e contro e attende la scelta esplicita del gruppo prima di modificare architettura, infrastruttura o codice che dipende da quella scelta. Le [regole di collaborazione](wiki/lavoro-agenti.md) distinguono ciò che può fare autonomamente.
