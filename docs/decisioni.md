# Registro delle decisioni del gruppo

Questa pagina è l'indice delle scelte progettuali. Ogni tema ha una pagina breve nella [wiki](wiki/README.md); la motivazione completa resta accanto alla decisione, così si può consultare un solo argomento per volta e riutilizzare il materiale nella relazione.

Il gruppo ha approvato la **suddivisione in quattro servizi** il 28 novembre 2026.

**Priorità di progettazione indicata dal gruppo:** discutere in dettaglio [comunicazioni e idempotenza](wiki/progettazione/comunicazioni-idempotenza.md) prima di fissare contratti e implementare gli ordini. Il confronto non approva automaticamente alcun protocollo o meccanismo.

| Tema | Pagina | Stato |
| --- | --- | --- |
| Confini e responsabilità dei servizi | [Servizi](wiki/decisioni/servizi.md) | Approvata il 28 novembre 2026 (`users`, `market-data`, `orders` e `portfolio`). |
| Comunicazioni tra servizi e gestione dei fallimenti | [Comunicazioni](wiki/decisioni/comunicazioni.md) | Approvati flusso sincrono, contratti HTTP, limite del retry gRPC e timeout iniziali. Firma di `ApplyOrder` e prezzo nei retry in sospeso in attesa del docente. |
| Linguaggio, framework, database e dati | [Tecnologie e dati](wiki/decisioni/tecnologie-dati.md) | Approvati Python, FastAPI, SQLAlchemy e PostgreSQL il 28 novembre 2026. |
| Container, volumi, reti e scalabilità | [Infrastruttura](wiki/decisioni/infrastruttura.md) | Approvata un'istanza PostgreSQL dedicata per ciascuno dei quattro servizi il 28 novembre 2026. |
| Fonte dei prezzi, raccolta e recupero | [Dati di mercato](wiki/decisioni/dati-mercato.md) | Approvati Twelve Data, raccolta OHLCV, recupero dello storico e contratti della watchlist e della consultazione il 28 novembre 2026. |
| Ordini, concorrenza e idempotenza | [Ordini](wiki/decisioni/ordini.md) | Approvati UUID del client, elaborazione di un ordine alla volta per portafoglio e regole per duplicati e riuso dell'ID. |
| Cancellazione utenti e ciclo di vita dei dati | [Utenti](wiki/decisioni/utenti.md) | Approvati la cancellazione a cascata, il coordinamento di `users` e la ripresa al reinvio di `DELETE` il 28 novembre 2026. |

Per ogni scelta usare il [modello di decisione](wiki/decisioni/modello.md). Un agente AI presenta alternative con pro e contro e attende la scelta esplicita del gruppo prima di modificare architettura, infrastruttura o codice che dipende da quella scelta. Le [regole di collaborazione](wiki/lavoro-agenti.md) distinguono ciò che può fare autonomamente.
