# Contratti di watchlist e dati di mercato

**Contratti aggiornati il 2 dicembre 2026.** [Decisione sui dati di mercato](../decisioni/dati-mercato.md)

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
| `GET /quotes/{symbol}/latest?for_order=true` | Restituisce `200` per la seduta attesa applicabile all'ordine, `404 NO_PRICE` per un nuovo ordine su un titolo senza quotazioni salvate o `202 PRICE_PENDING` con la data attesa. `received_at` indica l'istante di registrazione con fuso orario e determina la prima chiusura utilizzabile. Nelle riprese `price_date` indica l'ultima seduta attesa comunicata. `refresh=true` è un alias deprecato. |
| `GET /quotes/{symbol}/history?start_date=2026-11-02&end_date=2026-11-27` | `200` con `symbol`, `collection_status` e `items`. L'intervallo include entrambe le date. Ogni voce contiene `price_date`, `open`, `high`, `low`, `close` e `volume`. Una finestra senza sedute salvate restituisce una lista vuota. |
| `GET /quotes/{symbol}/average?sessions=5` | `200` con `symbol`, `average_close`, `sessions_requested`, `sessions_used`, `start_date`, `end_date` e `collection_status`. Calcola la media sulle ultime sedute disponibili fino al numero richiesto. `404 NO_PRICE` quando mancano sedute. |

Le risposte usano date di seduta `YYYY-MM-DD`, prezzi come stringhe decimali in USD e volume intero. Intervalli invertiti, date non valide e `sessions` minore di uno restituiscono `422`. Il numero di sedute usate permette di riconoscere una media fatta su uno storico parziale.

`collection_status` vale `NOT_COLLECTED` per simboli mai richiesti, `PENDING` se la raccolta è in attesa o in corso, `OK` dopo il completamento e `DEFERRED` se la quota ne impone il rinvio. Con una raccolta incompleta, `PARTIAL` indica che la chiusura attesa nel ciclo è stata salvata e restano sedute storiche da recuperare. `FAILED` indica che è mancata anche la chiusura attesa. `NO_HISTORY` indica che il primo recupero ha accertato l'assenza di sedute e il simbolo è escluso dai cicli successivi. `has_history` segnala la presenza di dati salvati. La lettura ordinaria restituisce l'ultima chiusura con la sua data.

`stale` vale `true` quando l'ultima chiusura salvata precede la seduta attesa dal ciclo già scattato. Alle 00:15 di New York di ogni giorno di borsa la seduta attesa diventa quella precedente. Se una raccolta è saltata, si può avere `collection_status=OK` dall'ultima raccolta riuscita e `stale=true`.

La demo mostra **Disponibile** quando la chiusura attesa è presente, anche con lacune nello storico. Mostra **Richiesta fallita** quando manca la chiusura attesa o la lettura del prezzo fallisce. Un titolo ancora in attesa del primo tentativo mostra lo stato della raccolta programmata. Un simbolo `NO_HISTORY` resta visibile come **Simbolo non riconosciuto** e gli ordini su quel simbolo ricevono `NO_PRICE`.

## Raccolta e recupero

1. Al primo seguito di un simbolo, pianificare il recupero degli ultimi 30 giorni di calendario a New York fino all'ultima seduta attesa. I titoli aggiunti dopo l'inizio del ciclo aspettano il ciclo successivo. Lo storico già presente si può consultare subito. Se Twelve Data conferma l'assenza di quotazioni nella prima finestra, l'esclusione vale per tutte le watchlist, anche dopo aver rimosso e aggiunto di nuovo il simbolo. Gli errori di rete, le risposte temporanee e i limiti di quota mantengono il simbolo in raccolta.
2. Alle 00:15 nei giorni di borsa iniziare un solo ciclo, condiviso tra watchlist e sedute richieste dagli ordini pendenti. Le chiamate a Twelve Data si svolgono nella finestra 00:15–02:15 `America/New_York`. Usare `GET /time_series` con `interval=1day` e l'intervallo delle sedute necessarie per simbolo. [Parametri dello storico](https://support.twelvedata.com/en/articles/5214728-getting-historical-data)
3. Inserire o aggiornare le sedute per `(symbol, price_date)`. Confrontare le sedute salvate con il calendario di borsa e avanzare la copertura fino alla prima lacuna. Una risposta parziale conserva le barre ricevute e lascia la prima seduta mancante da recuperare. Al riavvio il servizio verifica anche la copertura registrata dai volumi precedenti. Il salvataggio produce una sola riga per seduta e simbolo.
4. Con `/time_series` si spende un credito per simbolo anche per un intervallo con più sedute. Il contatore condiviso rinvia con `DEFERRED` le chiamate ancora da inviare quando si raggiungono 8 crediti al minuto o 800 al giorno. Riprende al rinnovo durante la finestra o nel ciclo seguente. Un `429` da Twelve Data segna il fallimento del simbolo e sospende le chiamate fino al rinnovo. [Crediti Twelve Data](https://support.twelvedata.com/en/articles/5615854-credits)

### Prezzo per un ordine

1. `orders` legge il prezzo con `for_order=true`. La consultazione per un nuovo ordine privo di qualunque prezzo restituisce `404 NO_PRICE`.
2. Quando è presente uno storico ma manca la seduta attesa, `market-data` registra la necessità di una quotazione e restituisce `202 PRICE_PENDING`. Il ciclo continua a cercare la chiusura attesa anche se il simbolo esce dalla watchlist.
3. La prima chiusura utilizzabile deve essere successiva alla registrazione dell'ordine secondo il calendario di New York. Prima della chiusura si può usare la seduta del giorno una volta raccolta. Dall'istante della chiusura in poi, nei fine settimana e nei festivi si attende almeno la seduta successiva. Le chiusure precedenti restano consultabili.
4. A ogni ripresa `orders` aggiorna `pending_price_date` alla seduta attesa nel ciclo corrente, rispettando la data minima e la data precedentemente comunicata. Quando la chiusura applicabile è disponibile la salva insieme alla sua data per preparazione e conferma. Le sedute più vecchie recuperate servono allo storico. [Contratto degli ordini](contratti-ordini.md#regole-per-i-tentativi)

## Scenari da verificare

- Due utenti aggiungono contemporaneamente lo stesso titolo. Entrambe le associazioni sono presenti con un solo recupero dello storico.
- Prima della raccolta, un titolo nuovo è visibile e l'ordine riceve `NO_PRICE`. Se il primo ciclo fallisce, la watchlist mostra `FAILED` e `has_history=false`. Dopo il recupero, le API restituiscono le sedute senza doppioni.
- Un aggiornamento salta dopo che il titolo ha già uno storico. `latest` restituisce il vecchio prezzo con la data corretta. La raccolta successiva recupera le sedute perse.
- La risposta contiene la prima e l'ultima seduta attese e lascia una lacuna in mezzo. L'API restituisce `PARTIAL`, la demo mostra **Disponibile** e l'ordine può usare la chiusura attesa. La raccolta successiva riparte dalla lacuna e conserva una sola riga per seduta.
- Il servizio resta spento dal giorno 2 al giorno 9 con un ordine del giorno 1 in `PENDING`. Nel ciclo del giorno 10, se la seduta attesa è quella del 9, la chiusura del 9 permette l'esecuzione. Se la risposta contiene soltanto chiusure precedenti, l'ordine resta in attesa.
- Durante una chiusura di borsa o prima dell'orario di disponibilità atteso, l'ultima seduta pubblicabile è già salvata. La consultazione ordinaria restituisce `stale=false` e non chiama il provider.
- La media richiesta su cinque sedute con tre salvate riporta `sessions_used=3`. Una finestra storica senza sedute restituisce una lista vuota.
- La quota si esaurisce a metà raccolta. I simboli in attesa vengono ripresi dopo il rinnovo della quota.
