# Homework 1 — Paper Trading

## Architettura e deployment

Il sistema simula compravendite in USD con prezzi giornalieri reali. `users` possiede l'anagrafica e coordina apertura e cancellazione. `portfolio` possiede saldo, posizioni ed esiti locali di applicazione. `orders` possiede il registro consultabile degli ordini. `market-data` possiede watchlist e sedute OHLCV condivise per simbolo. Separare `users` e `portfolio`, anziché unirli, rende esplicito quale servizio tutela gli invarianti e permette di osservare i guasti tra registrazione e apertura.

Ogni servizio Python usa FastAPI, SQLAlchemy e un PostgreSQL dedicato. Compose avvia quattro servizi e quattro database con volumi persistenti, health check e reti dedicate. Un solo server PostgreSQL con quattro database avrebbe consumato meno risorse, ma un guasto dell'istanza avrebbe colpito tutti i servizi. Eventuali repliche di `orders` possono condividere il database. Le decisioni sulla stessa riga sono serializzate e `portfolio` deduplica eventuali conferme ripetute. Nei log si può seguire un ordine tramite il suo UUID.

## Chiamate remote e fallimenti

Il client registra l'email con `POST /users`. L'utente viene salvato prima del `PUT` idempotente verso `portfolio`, che verifica l'UUID in `users` e crea un portafoglio con 10.000 USD una sola volta. Se il `PUT` non è confermato, il client riceve `503` e può reinviare la stessa email. L'unicità dell'email conserva lo stesso UUID. La conferma persistita consente di rispondere ai successivi reinvii con il risultato già acquisito. Una ripresa in background avrebbe richiesto un processo e uno stato da esporre al client.

Per inserire un ordine il client genera un UUID. `orders` verifica l'utente e fissa prezzo e data. Il flusso diretto usa HTTP/JSON e due chiamate gRPC verso `portfolio`. `PrepareOrder` memorizza l'ordine senza movimentare il conto. Dopo un tentativo senza risposta, `orders` riprova una volta entro il budget residuo (1 s per chiamata e 5 s per il flusso remoto). Se anche il retry è senza risposta, registra `FAILED`. Ricevuta la preparazione, salva la decisione `COMMITTING` prima di inviare `ApplyOrder`. La conferma usa gli stessi UUID, prezzo e data. Se si perde la risposta, `orders` ripete la conferma automaticamente, anche dopo il riavvio. Il client segue lo stato con un `GET` di sola lettura.

Una chiamata unica con verifica successiva avrebbe evitato la preparazione, ma avrebbe potuto risultare eseguita anche dopo due timeout. La preparazione aggiunge una chiamata e consente un fallimento definitivo senza addebito. La transazione di applicazione è in PostgreSQL su `portfolio`. La decisione persistita in `orders` consente di completare la stessa operazione logica fra i servizi.

La cancellazione salva `DELETING` e procede in ordine su portafoglio, ordini e watchlist. Ogni passo confermato viene salvato. Un passo interrotto lascia `202` e il reinvio di `DELETE` riparte dal primo passo da confermare. I partecipanti impostano un marcatore locale per UUID nella stessa transazione della pulizia. Il marcatore blocca le scritture tardive anche dopo la rimozione dei dati. `users` conserva lo stato tecnico `DELETED` con l'UUID, mentre le sedute di mercato restano condivise.

## Concorrenza e invarianti

`portfolio` blocca la riga del portafoglio in PostgreSQL. Nella stessa transazione verifica saldo e quantità, applica l'eventuale modifica e salva l'esito sotto chiave UUID. Un duplicato restituisce l'esito salvato e un UUID con dati diversi viene rifiutato. La serializzazione semplifica il ragionamento rispetto al controllo di versione e limita solo le operazioni che contendono lo stesso portafoglio.

Un acquisto è applicato solo se cash ≥ quantità × prezzo. Per una vendita la posizione deve contenere almeno la quantità richiesta. Il saldo cambia una volta sola per ordine applicato e corrisponde a 10.000 USD meno gli acquisti più le vendite, calcolati al prezzo persistito. Le prove concorrenti includono due acquisti da 6.000 USD sullo stesso portafoglio, vendite concorrenti sulla stessa posizione e reinvii dello stesso UUID.

## Twelve Data e disponibilità dei prezzi

La prima watchlist di un simbolo pianifica il recupero degli ultimi 30 giorni di calendario. La raccolta giornaliera segue il calendario statunitense e la disponibilità di Twelve Data da mezzanotte a New York della seduta successiva. Ogni richiesta `/time_series` costa un credito per simbolo e può includere più sedute. Con 8 crediti al minuto e 800 al giorno, 10 raccolte e 2 recuperi su richiesta consumano 12 crediti in almeno due finestre al minuto. Il contatore condiviso rinvia le richieste ancora da inviare se la quota è esaurita. Dopo un errore del provider, il simbolo può essere ritentato dalla successiva giornata di pubblicazione.

Se manca la chiusura attesa, l'ordine resta `PENDING` con la data prevista. Quando la raccolta recupera quella seduta, l'ordine riprende automaticamente, con i normali controlli sul portafoglio. Il ripiego sul prezzo precedente avrebbe dato una risposta immediata usando una seduta diversa. Il client può consultare il prezzo precedente con data e stato della raccolta. Le prove con provider simulato verificano la ripresa sulla seduta corretta, il fallimento dopo due risposte di preparazione perse e la conferma recuperata con un solo addebito.

[Consegna ufficiale](docs/hw-01-dsbd2026.pdf) · [Decisioni del gruppo](docs/decisioni.md) · [Disponibilità dei dati USA](https://support.twelvedata.com/en/articles/9935903-us-equities-market-data) · [Crediti](https://support.twelvedata.com/en/articles/5615854-credits)
