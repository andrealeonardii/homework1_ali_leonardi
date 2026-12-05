# Homework 1 — Paper Trading

## Architettura e deployment

Il sistema simula compravendite in USD con prezzi giornalieri reali. `users` possiede l'anagrafica e coordina apertura e cancellazione. `portfolio` possiede saldo, posizioni ed esiti locali di applicazione. `orders` possiede il registro consultabile degli ordini. `market-data` possiede watchlist e sedute OHLCV condivise per simbolo. Separare `users` e `portfolio`, anziché unirli, rende esplicito quale servizio tutela gli invarianti e permette di osservare i guasti tra registrazione e apertura.

Ogni servizio Python usa FastAPI, SQLAlchemy e un PostgreSQL dedicato. Compose avvia quattro servizi e quattro database con volumi persistenti, health check e reti dedicate. Un solo server PostgreSQL con quattro database avrebbe consumato meno risorse, ma un guasto dell'istanza avrebbe colpito tutti i servizi. Eventuali repliche di `orders` possono condividere il database. Le decisioni sulla stessa riga sono serializzate e `portfolio` deduplica eventuali conferme ripetute. Nei log si può seguire un ordine tramite il suo UUID.

## Chiamate remote e fallimenti

Il client registra nome, cognome, email e password con `POST /users`. `users` salva il profilo e l'hash della password prima del `PUT` idempotente verso `portfolio`, che apre il portafoglio da 10.000 USD una sola volta. Dopo un `503` il reinvio degli stessi dati riprende una registrazione incompleta con lo stesso UUID. Le email già registrate sono rifiutate. `users` gestisce le sessioni per l'accesso e il logout dalla demo.

Per inserire un ordine il client genera un UUID. `orders` verifica l'utente e fissa prezzo e data. Il flusso diretto usa HTTP/JSON e due chiamate gRPC verso `portfolio`. `PrepareOrder` memorizza l'ordine senza movimentare il conto. Dopo un tentativo senza risposta, `orders` riprova una volta entro il budget residuo. Il limite è 1 s per chiamata e 5 s condivisi con le istruzioni PostgreSQL locali, comprese le attese di lock. Il timeout del database annulla la transazione locale e restituisce `503`. Se anche il retry della preparazione è senza risposta, registra `FAILED`. Ricevuta la preparazione, salva la decisione `COMMITTING` prima di inviare `ApplyOrder`. La conferma usa gli stessi UUID, prezzo e data. Se si perde la risposta, `orders` ripete la conferma automaticamente, anche dopo il riavvio. Il client segue lo stato con un `GET` di sola lettura.

Una chiamata unica con verifica successiva avrebbe evitato la preparazione, ma avrebbe potuto risultare eseguita anche dopo due timeout. La preparazione aggiunge una chiamata e consente un fallimento definitivo senza addebito. La transazione di applicazione è in PostgreSQL su `portfolio`. La decisione persistita in `orders` consente di completare la stessa operazione logica fra i servizi.

La cancellazione verifica la sessione del titolare, salva `DELETING` e procede su portafoglio, ordini e watchlist. Un passo interrotto lascia `202`. Il reinvio autenticato riparte dal primo passo da confermare. I marcatori locali bloccano le scritture tardive anche dopo la pulizia. Al completamento `users` revoca le sessioni e conserva lo stato tecnico `DELETED` con l'UUID. Le sedute di mercato restano condivise.

## Concorrenza e invarianti

`portfolio` blocca la riga del portafoglio in PostgreSQL. Nella stessa transazione verifica saldo e quantità, applica l'eventuale modifica e salva l'esito sotto chiave UUID. Un duplicato restituisce l'esito salvato e un UUID con dati diversi viene rifiutato. La serializzazione semplifica il ragionamento rispetto al controllo di versione e limita solo le operazioni che contendono lo stesso portafoglio.

Un acquisto è applicato solo se cash ≥ quantità × prezzo. Per una vendita la posizione deve contenere almeno la quantità richiesta. `orders` legge le posizioni via HTTP prima di cercare il prezzo di vendita, così le azioni ancora in acquisto non entrano nella disponibilità. Il saldo cambia una volta sola per ordine applicato e corrisponde a 10.000 USD meno gli acquisti più le vendite, calcolati al prezzo persistito. Le prove concorrenti includono due acquisti da 6.000 USD sullo stesso portafoglio, vendite concorrenti sulla stessa posizione e reinvii dello stesso UUID.

## Twelve Data e disponibilità dei prezzi

Il ciclo parte alle 00:15 di New York nei giorni di borsa, dopo la pubblicazione delle chiusure a mezzanotte. La prima watchlist di un simbolo pianifica gli ultimi 30 giorni di calendario per il ciclo seguente. Un'unica richiesta `/time_series` per simbolo può includere più sedute e costa un credito. Con 8 crediti al minuto e 800 al giorno, 10 titoli richiedono 10 crediti distribuiti su almeno due minuti della finestra 00:15–02:15. Dopo un errore temporaneo o un ciclo saltato, le sedute mancanti sono recuperate nel ciclo successivo. Se il primo recupero accerta che il simbolo è privo di quotazioni, il collettore lo esclude dai cicli successivi e risparmia il relativo credito.

Un titolo senza quotazioni può entrare in watchlist. Un ordine su quel titolo riceve `NO_PRICE`. Per un simbolo già quotato, l'ordine resta `PENDING` finché manca una chiusura utilizzabile. Alla ripresa usa la chiusura attesa nel ciclo corrente, purché successiva alla registrazione, e registra la data effettiva. Il client può consultare la chiusura precedente con data e stato della raccolta. Le prove coprono l'attesa della prima quotazione, il recupero dopo più cicli saltati e la regola della chiusura successiva all'ordine.

[Consegna ufficiale](docs/hw-01-dsbd2026.pdf) · [Decisioni del gruppo](docs/decisioni.md) · [Disponibilità dei dati USA](https://support.twelvedata.com/en/articles/9935903-us-equities-market-data) · [Crediti](https://support.twelvedata.com/en/articles/5615854-credits)
