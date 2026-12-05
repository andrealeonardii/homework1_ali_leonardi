# Contratti del flusso ordini

**Contratti HTTP e gRPC aggiornati il 30 novembre 2026.** [Decisioni su comunicazioni e timeout](../decisioni/comunicazioni.md) · [Idempotenza e concorrenza](../decisioni/ordini.md)

## Chiamate HTTP/JSON

| Servizio | Chiamata | Comportamento |
| --- | --- | --- |
| `users` | `POST /users` | Registra nome, cognome, email e password e apre automaticamente il portafoglio. Restituisce `201` con `user_id` alla prima conferma e `409` per un'email già registrata. Con `503`, reinviare gli stessi dati per riprendere una registrazione incompleta. [Contratto di registrazione](../decisioni/utenti.md#account-e-profilo) |
| `users` | `GET /users/{user_id}` | Restituisce l'utente se esiste. `orders` e `portfolio` lo usano per verificare chi invia un nuovo ordine o apre un portafoglio. |
| `portfolio` | `PUT /portfolios/{user_id}` | Apre il portafoglio con 10.000 USD, oppure restituisce quello esistente in caso di richiesta ripetuta. |
| `portfolio` | `GET /portfolios/{user_id}` | Restituisce saldo in USD e quantità possedute per simbolo. `orders` legge le quantità prima della ricerca della quotazione di una vendita. |
| `market-data` | `GET /quotes/{symbol}/latest` | Restituisce `symbol`, `close`, `price_date`, `collection_status` e `stale`. `404` indica che manca una chiusura salvata. |
| `market-data` | `GET /quotes/{symbol}/latest?for_order=true` | Legge la chiusura attesa per l'ordine. `orders` passa `received_at` con l'istante della registrazione e, nelle riprese, `price_date` con l'ultima seduta attesa. Restituisce `404 NO_PRICE` per un nuovo ordine senza quotazioni salvate o `202 PRICE_PENDING` con la data attesa. |
| `orders` | `POST /orders` | Inserisce o ritenta un ordine con l'UUID generato dal client. |
| `orders` | `GET /orders/{order_id}` | Restituisce lo stato registrato per l'UUID. `404` se l'ordine è assente. |
| `orders` | `GET /users/{user_id}/orders` | Elenca gli ordini registrati per l'utente. |

L'UUID identifica l'utente in tutti i servizi. L'email serve alla registrazione. L'alternativa è usare l'email direttamente come chiave, risparmiando un campo ma propagando l'indirizzo nei servizi che possiedono ordini e portafogli.

### Inserimento e consultazione dell'ordine

Esempio di richiesta a `POST /orders`. Il simbolo è normalizzato in maiuscolo, il lato è `BUY` o `SELL` e la quantità è un intero positivo.

```json
{
  "order_id": "0855fcfc-1d0c-41b9-9b71-73945d484c51",
  "user_id": "b3cf3c2c-3d07-4bb2-a507-286bb940b3c6",
  "symbol": "AAPL",
  "side": "BUY",
  "quantity": 2
}
```

La risposta include i campi della richiesta, `status` e, quando disponibili, `price` e la data effettiva `price_date`. L'attesa della quotazione espone l'ultima seduta attesa comunicata in `pending_price_date` e `reason=PRICE_PENDING`. Rifiuti e fallimenti includono `reason`. Prezzi e saldi sono stringhe decimali in USD, per esempio `"100.00"`. Le date di seduta sono nel formato `YYYY-MM-DD`.

| Esito di `POST /orders` | Risposta |
| --- | --- |
| La richiesta crea l'ordine e ottiene un esito definitivo | `201 Created` con `EXECUTED`, `REJECTED` o `FAILED` e `Location: /orders/{order_id}`. |
| La richiesta riguarda un ordine già registrato e ottiene un esito definitivo | `200 OK` con `EXECUTED`, `REJECTED` o `FAILED`. |
| Ordine registrato ancora in corso | `202` con `PENDING` per la quotazione, `IN_PROGRESS` per un ordine in preparazione, `COMMITTING` per una conferma già decisa o `RECOVERING` per il recupero di un ordine della versione precedente. Include `Location: /orders/{order_id}`. |
| Stesso UUID con utente, simbolo, lato o quantità diversi | `409` con motivo `ORDER_ID_CONFLICT`. |
| Richiesta malformata o campi non validi | `400` per JSON malformato, `422` per campi fuori contratto. |
| Utente assente per un nuovo ordine | `404` con motivo `USER_NOT_FOUND`. |
| `users` o `market-data` irraggiungibile prima dell'invio a `portfolio` | `503` con motivo `DEPENDENCY_UNAVAILABLE`. Il client può ripetere la richiesta con lo stesso UUID. |
| Esaurimento del budget durante un'attesa PostgreSQL in `orders` | `503` con motivo `DEPENDENCY_UNAVAILABLE`. La transazione locale in corso viene annullata. Un ordine già registrato può essere recuperato con lo stesso UUID. |
| Risposta gRPC che segnala un errore nei dati già preparati da `orders` | `502` con motivo `PORTFOLIO_CONTRACT_ERROR`. Il servizio conserva lo stato registrato per l'ordine. |
| `portfolio` blocca la scrittura dopo la pulizia dell'utente | `409` con motivo `USER_WRITE_BLOCKED`. |

I motivi di rifiuto applicativo da `portfolio` sono `INSUFFICIENT_CASH`, `INSUFFICIENT_QUANTITY` e `PORTFOLIO_NOT_FOUND`. Aggiungere un nuovo titolo alla watchlist prenota lo storico. Il primo ordine prima di qualunque quotazione riceve il rifiuto `NO_PRICE`. Per un titolo già quotato, la chiusura mancante al ciclo atteso produce `202 PRICE_PENDING`. `FAILED` con `PORTFOLIO_NO_RESPONSE` è un esito definitivo senza movimenti. Un nuovo ordine dopo un esito definitivo richiede un nuovo UUID.

`GET /orders/{order_id}` restituisce `200` con lo stato corrente ed è di sola lettura. Un reinvio identico recupera lo stesso ordine.

## Chiamate gRPC da orders a portfolio

`PortfolioService.PrepareOrder` registra la richiesta e restituisce `PREPARED`. `PortfolioService.ApplyOrder` conferma una preparazione e restituisce `EXECUTED` o `REJECTED`. Le due chiamate usano gli stessi messaggi. `orders` salva prezzo e data prima della preparazione e li riusa per ogni tentativo.

| Messaggio | Campi |
| --- | --- |
| `ApplyOrderRequest` | `order_id` e `user_id` (UUID come `string`), `symbol` (`string`), `side` (enum con `BUY` e `SELL`), `quantity` (`int64` positivo), `price` (`string` decimale in USD), `price_date` (`string` con data di seduta). |
| `ApplyOrderResponse` | `order_id`, `status` (enum con `PREPARED`, `EXECUTED` e `REJECTED`) e `reason` (enum con `INSUFFICIENT_CASH`, `INSUFFICIENT_QUANTITY` e `PORTFOLIO_NOT_FOUND` per i rifiuti). |

Un esito applicativo, incluso un rifiuto per saldo insufficiente, arriva con stato gRPC `OK`. Una richiesta fuori contratto usa `INVALID_ARGUMENT`. Un UUID già associato a dati diversi usa `ALREADY_EXISTS`. `ApplyOrder` per un UUID privo di preparazione restituisce `NOT_FOUND`. Il marcatore di cancellazione blocca le scritture con `FAILED_PRECONDITION`. [Codici gRPC](https://grpc.io/docs/guides/status-codes/) · [Deadline gRPC](https://grpc.io/docs/guides/deadlines/)

## Regole per i tentativi

1. `orders` registra una sola richiesta per UUID con l'istante di ricezione. Per una vendita ancora senza prezzo legge prima le azioni effettivamente possedute. Se sono insufficienti registra `REJECTED INSUFFICIENT_QUANTITY`, contando soltanto le posizioni già applicate. Una lettura indisponibile restituisce `503 DEPENDENCY_UNAVAILABLE` senza concludere l'ordine. Poi legge il [prezzo per un ordine](contratti-watchlist-prezzi.md#prezzo-per-un-ordine). Se il titolo ha uno storico e manca la seduta attesa, registra `PENDING`. La chiusura utilizzabile deve essere successiva alla registrazione anche nelle riprese. Quando la chiusura attesa nel ciclo applicabile è disponibile, salva il prezzo e la sua data effettiva per tutte le chiamate gRPC di quell'ordine.
2. `orders` blocca la riga dell'ordine durante la preparazione e fa al massimo un retry se non ottiene risposta. Il timeout remoto predefinito è di un secondo per chiamata entro un budget complessivo di cinque secondi. Il tempo residuo del budget limita anche ogni istruzione SQL locale e la relativa attesa dei lock. Se la preparazione non riceve risposta, registra `FAILED`.
3. Dopo `PREPARED`, `orders` registra durevolmente `COMMITTING` e invia `ApplyOrder`. In `portfolio` il blocco sulla riga del portafoglio comprende i controlli di saldo e posizioni, l'eventuale aggiornamento e la registrazione dell'esito nella stessa transazione.
4. Una conferma senza risposta resta `COMMITTING`. Il recupero ripete `ApplyOrder` e riceve l'esito già salvato se la prima conferma era andata a buon fine. Gli esiti definitivi persistiti sono immutabili.

### Recupero al riavvio

`orders` scandisce gli ordini non terminali all'avvio e durante il funzionamento. `PENDING` riparte dalla data di seduta registrata, `IN_PROGRESS` riprende dalla quotazione o dalla preparazione, `COMMITTING` ripete la sola conferma. Gli ordini della versione precedente che potrebbero aver già movimentato il portafoglio passano a `RECOVERING` all'aggiornamento. Alla prima preparazione riuscita, `portfolio` restituisce il vecchio esito se già presente. [Decisione sul recupero](../decisioni/comunicazioni.md#preparazione-e-conferma-grpc)

## Scenari verificabili

| Caso | Risultato atteso |
| --- | --- |
| Primo `POST` per acquistare 2 azioni a 100 USD con un saldo iniziale di 10.000 USD | `201 EXECUTED`, saldo di 9.800 USD e 2 azioni in portafoglio. |
| Stesso ordine inviato due volte, anche contemporaneamente | Un solo addebito. Se un tentativo riceve `202`, la consultazione successiva mostra l'esito definitivo una volta registrato. |
| Stesso UUID con quantità diversa | `409 ORDER_ID_CONFLICT` e un solo ordine registrato. |
| Risposta gRPC persa dopo l'aggiornamento del portafoglio | Il recupero automatico della conferma raggiunge `EXECUTED` con un solo addebito. |
| Prima richiesta gRPC persa dopo aver registrato il prezzo di 100 USD. Prima del retry arriva una chiusura di 110 USD. | Il retry usa i 100 USD e la data associati all'ordine. Un acquisto di 2 azioni parte da 10.000 USD e lascia 9.800 USD. |
| Riavvio di `orders` con ordine `COMMITTING` dopo che `portfolio` ha applicato l'ordine | Il recupero all'avvio usa l'UUID e la quotazione registrati. `portfolio` restituisce l'esito salvato e il saldo mostra un solo addebito. |
| Riavvio di `orders` con ordine `IN_PROGRESS` prima di aver salvato la quotazione | Il recupero riparte dalla lettura del prezzo. La chiamata gRPC parte dopo il salvataggio di prezzo e data. |
| Entrambe le risposte di preparazione si perdono | `201 FAILED` alla creazione con `PORTFOLIO_NO_RESPONSE`. Saldo e posizioni invariati anche se `portfolio` ha salvato la preparazione. |
| Due ordini distinti da 6.000 USD su un saldo di 10.000 USD | Un ordine eseguito, uno rifiutato e saldo finale di 4.000 USD. |
| L'utente ordina un titolo aggiunto in watchlist, ancora privo di qualunque quotazione | `REJECTED NO_PRICE`. L'ordine non consuma crediti e il ciclo programmato recupera lo storico. |
| Un ordine è pendente il giorno 1 e il servizio torna disponibile nel ciclo del giorno 3 | L'ordine attende la chiusura del giorno 2, anche se il ciclo recupera anche prezzi precedenti. Con la chiusura del 2 e disponibilità sufficienti, passa a `EXECUTED` con `price_date` del 2. |
| `orders` non riesce a raggiungere `market-data` | `503 DEPENDENCY_UNAVAILABLE`. Se l'ordine è già registrato può essere ripreso automaticamente. |

Gli [invarianti del portafoglio e le relative verifiche](../decisioni/ordini.md#invarianti-e-verifiche) completano gli scenari. I contratti collegati riguardano [watchlist e dati di mercato](contratti-watchlist-prezzi.md) e [cancellazione a cascata](contratti-cancellazione.md).
