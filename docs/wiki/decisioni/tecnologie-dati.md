# Tecnologie, persistenza e dati

**Stack e persistenza approvati il 28 novembre 2026**

**Vincolo:** linguaggio, framework e database sono a scelta del gruppo. La consegna cita l'igiene dei microservizi, inclusi log, identificativi di richiesta e database separati, come tema del lavoro. Il deployment è trattato nella [pagina infrastruttura](infrastruttura.md).

**Materiale disponibile:** il gruppo ha indicato gli [strumenti visti a lezione](../riferimenti/strumenti-lezione.md). Sono riferimenti per il confronto, non una lista obbligatoria né una decisione. Si possono proporre anche strumenti diversi.

**Spunto dalle spiegazioni orali:** log utili, identificativi di richiesta, separazione dei dati dove serve e segreti fuori dal repository tramite configurazione d'ambiente aiutano a spiegare l'igiene dei microservizi. Non implicano un sistema di autenticazione non richiesto.

## Scelta del gruppo

Un membro del gruppo ha confermato in conversazione il 28 novembre 2026 **Python, FastAPI, SQLAlchemy e PostgreSQL**. FastAPI espone le API HTTP e la documentazione interattiva. SQLAlchemy gestisce l'accesso a PostgreSQL e le transazioni.

L'alternativa discussa era Spring Boot, adatta a un gruppo più familiare con Java. La scelta riprende lo stack Python visto a lezione e consente di provare le API dalla documentazione interattiva. [Strumenti visti a lezione](../riferimenti/strumenti-lezione.md) · [FastAPI](https://fastapi.tiangolo.com/tutorial/first-steps/)

## Conseguenze e verifica

`portfolio` usa un blocco sulla riga del portafoglio in PostgreSQL per applicare la [decisione sulla concorrenza](ordini.md). Il servizio acquisisce il blocco nella stessa transazione che controlla il saldo e le posizioni, applica l'eventuale modifica e registra l'esito. Le prove concorrenti devono usare PostgreSQL così da verificare il comportamento del blocco scelto. [Blocchi a livello di riga](https://www.postgresql.org/docs/current/explicit-locking.html#LOCKING-ROWS)
