# Homework 1 — Paper Trading

## Architettura e deployment

Il sistema simula compravendite in USD con prezzi giornalieri reali. `users` possiede l'anagrafica e coordina apertura e cancellazione. `portfolio` possiede saldo, posizioni ed esiti locali di applicazione. `orders` possiede il registro consultabile degli ordini. `market-data` possiede watchlist e sedute OHLCV condivise per simbolo. Separare `users` e `portfolio`, anziché unirli, rende esplicito quale servizio tutela gli invarianti e permette di osservare i guasti tra registrazione e apertura.

Ogni servizio Python usa FastAPI, SQLAlchemy e un PostgreSQL dedicato. Compose avvia quattro servizi e quattro database con volumi persistenti, health check e reti dedicate. Un solo server PostgreSQL con quattro database avrebbe consumato meno risorse, ma un guasto dell'istanza avrebbe colpito tutti i servizi. Lo stack avvia un'istanza per servizio. Le repliche potrebbero condividere il rispettivo database senza duplicare gli effetti già protetti dalle transazioni. La scansione di avvio di `orders` potrebbe ripetere chiamate tra repliche, comunque deduplicate in `portfolio`. Nei log si può seguire un ordine tramite il suo UUID e le aperture e cancellazioni tramite l'UUID utente.

## Chiamate remote e fallimenti

Il client registra l'email con `POST /users`. L'utente viene salvato prima del `PUT` idempotente verso `portfolio`, che verifica l'UUID in `users` e crea un portafoglio con 10.000 USD una sola volta. Se il `PUT` non è confermato, il client riceve `503` e può reinviare la stessa email. L'unicità dell'email conserva lo stesso UUID. La conferma persistita consente di rispondere ai successivi reinvii con il risultato già acquisito. Una ripresa in background avrebbe richiesto un processo e uno stato da esporre al client.

Per inserire un ordine il client genera un UUID. `orders` verifica l'utente, ottiene una chiusura con data e la salva prima di inviare `ApplyOrder` via gRPC. Le altre API usano HTTP/JSON. L'elaborazione diretta permette di restituire un esito certo nella stessa richiesta quando le dipendenze rispondono, evitando broker e code. Per l'ordine i valori iniziali sono 1 s per chiamata e 5 s per la richiesta. Dopo un timeout gRPC è ammesso un solo retry automatico entro il budget residuo, con lo stesso UUID e la stessa quotazione. Un timeout può indicare che è andata persa la risposta mentre l'effetto è già stato registrato. In assenza di conferma l'esito resta `UNCERTAIN`, consultabile con un `GET` di sola lettura. Re-inviare lo stesso `POST` può recuperarlo. Al riavvio `orders` riprende gli ordini `IN_PROGRESS`. Prima dell'invio a `portfolio`, una dipendenza irraggiungibile produce `503` e l'assenza di un prezzo produce il rifiuto `NO_PRICE`.

La cancellazione salva `DELETING` e procede in ordine su portafoglio, ordini e watchlist. Ogni passo confermato viene salvato. Un passo interrotto lascia `202` e il reinvio di `DELETE` riparte dal primo passo da confermare. I partecipanti impostano un marcatore locale per UUID nella stessa transazione della pulizia. Il marcatore blocca le scritture tardive anche dopo la rimozione dei dati. `users` conserva lo stato tecnico `DELETED` con l'UUID, mentre le sedute di mercato restano condivise.

## Concorrenza e invarianti

`portfolio` blocca la riga del portafoglio in PostgreSQL. Nella stessa transazione verifica saldo e quantità, applica l'eventuale modifica e salva l'esito sotto chiave UUID. Un duplicato restituisce l'esito salvato e un UUID con dati diversi viene rifiutato. La serializzazione semplifica il ragionamento rispetto al controllo di versione e limita solo le operazioni che contendono lo stesso portafoglio.

Un acquisto è applicato solo se cash ≥ quantità × prezzo. Per una vendita la posizione deve contenere almeno la quantità richiesta. Il saldo cambia una volta sola per ordine applicato e corrisponde a 10.000 USD meno gli acquisti più le vendite, calcolati al prezzo persistito. Le prove concorrenti includono due acquisti da 6.000 USD sullo stesso portafoglio, vendite concorrenti sulla stessa posizione e reinvii dello stesso UUID.

## Twelve Data e disponibilità dei prezzi

La prima watchlist di un simbolo pianifica il recupero degli ultimi 30 giorni di calendario. La raccolta giornaliera usa il calendario statunitense e la disponibilità di Twelve Data da mezzanotte a New York nella seduta successiva. Un simbolo condiviso richiede una sola raccolta. Ogni richiesta `/time_series` costa un credito per simbolo, anche per più barre. Con 8 crediti al minuto e 800 al giorno, 10 raccolte e 2 recuperi su richiesta consumano 12 crediti e almeno due finestre al minuto. I crediti sono condivisi tra storico, raccolta e ordini. Dopo un limite di quota, la raccolta riprende al rinnovo. Dopo un guasto o una raccolta saltata, recupera le date mancanti dall'ultimo intervallo completato, con una sola riga per simbolo e seduta. Il client vede data e stato della raccolta. Se il recupero di una chiusura per un ordine fallisce, si usa l'ultimo prezzo disponibile con la sua data. Questa regola resta da discutere con il docente.

[Consegna ufficiale](docs/hw-01-dsbd2026.pdf) · [Decisioni del gruppo](docs/decisioni.md) · [Disponibilità dei dati USA](https://support.twelvedata.com/en/articles/9935903-us-equities-market-data) · [Crediti](https://support.twelvedata.com/en/articles/5615854-credits)
