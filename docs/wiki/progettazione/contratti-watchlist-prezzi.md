# Contratti di watchlist e dati di mercato

**Contratti approvati il 28 novembre 2026 e aggiornati il 30 novembre.** [Decisione sui dati di mercato](../decisioni/dati-mercato.md)

## Watchlist

| Chiamata su market-data | Risposta |
| --- | --- |
| `GET /users/{user_id}/watchlist` | `200` con `user_id` e `items`, anche se la lista è vuota. Ogni voce contiene `symbol`, `has_history` e `collection_status`. |
| `PUT /users/{user_id}/watchlist/{symbol}` | `201` con la voce creata oppure `200` con quella già presente. Se occorre recuperare lo storico, l'associazione è disponibile subito, con lo stato della raccolta. |
| `DELETE /users/{user_id}/watchlist/{symbol}` | `204` dopo la rimozione o se l'associazione è già assente. |

`market-data` normalizza il simbolo in maiuscolo. Prima di leggere o aggiungere voci verifica l'utente tramite `users`. Restituisce `404 USER_NOT_FOUND` per un utente assente, `409 USER_DELETION_IN_PROGRESS` se sta per essere cancellato e `503 DEPENDENCY_UNAVAILABLE` se il controllo è irraggiungibile. La rimozione della singola voce agisce sull'associazione locale. [Contratto di cancellazione](contratti-cancellazione.md)

La coppia `(user_id, symbol)` identifica una sola voce. Se serve lo storico, salvare associazione e lavoro da eseguire nella stessa transazione locale. Più utenti con lo stesso simbolo condividono i dati e lo stesso lavoro pendente. Il gruppo ha scelto di registrare subito la voce e recuperare lo storico in seguito. Attendere Twelve Data durante il `PUT` darebbe un esito immediato sullo storico, al costo di legare la watchlist alle attese e alla quota del provider.

## Consultazione dei prezzi

| Chiamata su market-data | Risposta |
| --- | --- |
| `GET /quotes/{symbol}/latest` | Restituisce `200` con `symbol`, `close`, `price_date`, `collection_status` e `stale`. `404 NO_PRICE` se manca una chiusura salvata. |
| `GET /quotes/{symbol}/latest?refresh=true` | Chiamata di `orders`. Restituisce `200` solo per la chiusura della seduta attesa. Se manca restituisce `202 PRICE_PENDING` con `price_date`. Per riprendere un ordine pendente usare `&price_date=YYYY-MM-DD` con la data già registrata, al massimo la seduta attesa odierna. |
| `GET /quotes/{symbol}/history?start_date=2026-11-02&end_date=2026-11-27` | `200` con `symbol`, `collection_status` e `items`. L'intervallo include entrambe le date. Ogni voce contiene `price_date`, `open`, `high`, `low`, `close` e `volume`. Una finestra senza sedute salvate restituisce una lista vuota. |
| `GET /quotes/{symbol}/average?sessions=5` | `200` con `symbol`, `average_close`, `sessions_requested`, `sessions_used`, `start_date`, `end_date` e `collection_status`. Calcola la media sulle ultime sedute disponibili fino al numero richiesto. `404 NO_PRICE` quando mancano sedute. |

Le risposte usano date di seduta `YYYY-MM-DD`, prezzi come stringhe decimali in USD e volume intero. Intervalli invertiti, date non valide e `sessions` minore di uno restituiscono `422`. Il numero di sedute usate permette di riconoscere una media fatta su uno storico parziale.

`collection_status` vale `NOT_COLLECTED` per simboli mai richiesti, `PENDING` se la raccolta è in attesa o in corso, `OK` dopo il completamento, `DEFERRED` se la quota ne impone il rinvio e `FAILED` dopo un errore di raccolta. `has_history` indica la presenza di dati già salvati. Se esiste una chiusura precedente, `latest` la restituisce con la sua data anche dopo un errore di raccolta.

`stale` vale `true` quando l'ultima chiusura salvata precede l'ultima seduta attesa. La seduta attesa segue il calendario di borsa e l'orario di disponibilità di Twelve Data nel fuso `America/New_York`. Il confronto si fa alla lettura. Se una raccolta è saltata, si può quindi avere `collection_status=OK` dall'ultima raccolta riuscita e `stale=true` per il prezzo datato.

## Raccolta e recupero

1. Al primo seguito di un simbolo, recuperare le sedute degli ultimi 30 giorni di calendario a New York. Una raccolta già completata per lo stesso intervallo serve anche gli utenti successivi.
2. Una volta al giorno, dopo la disponibilità dei dati di fine giornata del provider, raccogliere i simboli distinti presenti nelle watchlist. Calcolare le finestre di raccolta nel fuso `America/New_York`. Usare `GET /time_series` di Twelve Data con `symbol`, `interval=1day` e i parametri di data per recuperare le sedute mancanti. La chiave API proviene dalla configurazione d'ambiente. [Parametri dello storico](https://support.twelvedata.com/en/articles/5214728-getting-historical-data)
3. Inserire o aggiornare le sedute per `(symbol, price_date)`. Confrontare le sedute salvate con il calendario di borsa e avanzare la copertura fino alla prima lacuna. Una risposta parziale conserva le barre ricevute e lascia la prima seduta mancante da recuperare. Al riavvio il servizio verifica anche la copertura registrata dai volumi precedenti. Il salvataggio produce una sola riga per seduta e simbolo.
4. Condividere la quota tra import iniziali, raccolta giornaliera e recuperi per gli ordini. Con `/time_series` si spende un credito per simbolo anche in una richiesta con più titoli. Sul piano Basic, se il contatore locale raggiunge 8 crediti al minuto o 800 al giorno, rinviare le chiamate ancora da inviare con `DEFERRED` fino al rinnovo. Se una richiesta già inviata riceve `429`, registrare il fallimento per il simbolo e bloccare nuove chiamate fino al rinnovo. [Crediti Twelve Data](https://support.twelvedata.com/en/articles/5615854-credits) · [Piano Basic](https://twelvedata.com/pricing)

### Recupero all'inserimento dell'ordine

1. Quando deve associare il prezzo a un nuovo ordine, `orders` invia `GET /quotes/{symbol}/latest?refresh=true` a `market-data`. Se l'ultima seduta attesa è già presente, viene restituita senza richiedere dati al provider.
2. Se manca la seduta attesa e la raccolta del simbolo non è già fallita nello stesso giorno di pubblicazione, `market-data` può richiederla a Twelve Data entro i limiti di quota e timeout. I tentativi concorrenti per lo stesso simbolo condividono il recupero.
3. Un errore di raccolta lascia `202 PRICE_PENDING` con la data della seduta attesa. `orders` conserva quella data in `pending_price_date` e riprova automaticamente. Dopo un errore il provider viene contattato di nuovo dalla successiva giornata di pubblicazione. La lettura ordinaria può continuare a mostrare la chiusura precedente con `stale=true`.
4. Quando è disponibile la chiusura di quella seduta, `orders` la fissa per preparazione e conferma. Vale anche se nel frattempo è arrivata una seduta più recente o il titolo è uscito dalla watchlist. [Contratto degli ordini](contratti-ordini.md#regole-per-i-tentativi)

Nel computo della quota includere raccolta giornaliera, import iniziali e tentativi su richiesta effettivamente inviati. Per esempio, dieci simboli raccolti e due recuperi su richiesta aggiuntivi consumano dodici crediti.

## Scenari da verificare

- Due utenti aggiungono contemporaneamente lo stesso titolo. Entrambe le associazioni sono presenti con un solo recupero dello storico.
- La prima raccolta fallisce. La watchlist mostra `FAILED` e `has_history=false`. Dopo il recupero, le API restituiscono le sedute senza doppioni.
- Un aggiornamento salta dopo che il titolo ha già uno storico. `latest` restituisce il vecchio prezzo con la data corretta. La raccolta successiva recupera le sedute perse.
- La risposta contiene la prima e l'ultima seduta attese e lascia una lacuna in mezzo. La raccolta successiva riparte dalla lacuna e conserva una sola riga per seduta.
- Manca la chiusura attesa quando arriva un nuovo ordine. Dopo il fallimento della raccolta l'ordine resta `PENDING`, anche se esiste una chiusura precedente. Al recupero della seduta attesa l'ordine riprende senza intervento del client.
- Durante una chiusura di borsa o prima dell'orario di disponibilità atteso, l'ultima seduta pubblicabile è già salvata. Verificare `stale=false` e zero richieste aggiuntive al provider.
- La media richiesta su cinque sedute con tre salvate riporta `sessions_used=3`. Una finestra storica senza sedute restituisce una lista vuota.
- La quota si esaurisce a metà raccolta. I simboli in attesa vengono ripresi dopo il rinnovo della quota.
