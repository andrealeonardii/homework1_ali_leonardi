# Servizi e responsabilità

**Decisione approvata il 28 novembre 2026**

## Questione

Definire quanti servizi realizzare e assegnare a ciascuno responsabilità e dati.

## Vincoli della consegna

L'applicazione deve essere a microservizi. La chiamata da `orders` a `portfolio` per applicare un ordine deve usare gRPC. La scomposizione va motivata nella relazione. [PDF ufficiale](../../hw-01-dsbd2026.pdf)

## Alternative discusse

| Alternativa | Pro | Contro e impatto |
| --- | --- | --- |
| **A. Quattro servizi** con utenti e portafoglio separati | Responsabilità e proprietà dei dati facilmente riconoscibili nel codice e nella relazione. | L'apertura del portafoglio e la cancellazione dell'utente possono richiedere coordinamento tra servizi. |
| **B. Tre servizi** con utenti e portafoglio accorpati | Verifica dell'utente e apertura del portafoglio avvengono nello stesso servizio. | Il servizio accorpato gestisce sia l'anagrafica sia lo stato del portafoglio. La cancellazione può comunque coinvolgere ordini e watchlist. |

## Scelta del gruppo

Il gruppo ha scelto **l'opzione A**. Un membro del gruppo ha confermato la scelta in conversazione il 28 novembre 2026.

| Servizio | Responsabilità e dati |
| --- | --- |
| `users` | Gestisce registrazione, verifica dell'esistenza e cancellazione degli utenti. Possiede i dati degli utenti. |
| `market-data` | Gestisce watchlist, recupero dello storico, raccolta giornaliera e consultazione dei prezzi. Possiede watchlist e dati OHLCV. |
| `orders` | Riceve gli ordini di acquisto e vendita e ne rende consultabili gli esiti. Possiede gli ordini, con esito, prezzo e data usati quando disponibili. |
| `portfolio` | Apre il portafoglio e applica gli ordini tramite gRPC. Possiede saldo e posizioni. |

La scelta mantiene distinti il ciclo di vita dell'utente e la gestione di saldo e posizioni, che nell'opzione B ricadrebbero nello stesso servizio. La separazione rende esplicito chi può modificare i dati utente, chi registra gli esiti degli ordini e chi tutela gli invarianti del portafoglio. I flussi che coinvolgono utenti e portafogli possono richiedere coordinamento tra servizi.

## Conseguenze e verifica

Usare questi confini per tracciare le chiamate principali e verificare nel disegno delle interazioni che gli aggiornamenti di saldo e posizioni passino da `portfolio`. Le decisioni collegate riguardano [comunicazioni e fallimenti](comunicazioni.md), [concorrenza e idempotenza](ordini.md) e [cancellazione dell'utente](utenti.md).

Lo schema a blocchi rappresenta le responsabilità dei servizi, l'apertura automatica del portafoglio e i passi della cancellazione a cascata. [Schema modificabile](../../diagrammi/architettura.drawio) · [Anteprima PNG](../../diagrammi/architettura.png)
