# Contratti del flusso ordini

**Contratti HTTP e gRPC approvati il 28 novembre 2026.** I contratti seguono il [flusso sincrono e i timeout approvati](../decisioni/comunicazioni.md) e le [regole di idempotenza e concorrenza](../decisioni/ordini.md).

## Chiamate HTTP/JSON

| Servizio | Chiamata | Comportamento |
| --- | --- | --- |
| `users` | `POST /users` | Registra l'email e apre automaticamente il portafoglio. Restituisce `201` con `user_id` alla prima conferma e `200` ai reinvii già confermati. Con `503`, reinviare la stessa email per riprendere con lo stesso UUID. [Contratto di registrazione](../decisioni/utenti.md#apertura-del-portafoglio-alla-registrazione) |
| `users` | `GET /users/{user_id}` | Restituisce l'utente se esiste. `orders` e `portfolio` lo usano per verificare chi invia un nuovo ordine o apre un portafoglio. |
| `portfolio` | `PUT /portfolios/{user_id}` | Apre il portafoglio con 10.000 USD, oppure restituisce quello esistente in caso di richiesta ripetuta. |
| `portfolio` | `GET /portfolios/{user_id}` | Restituisce saldo in USD e quantità possedute per simbolo. |
| `market-data` | `GET /quotes/{symbol}/latest` | Restituisce `symbol`, `close`, `price_date`, `collection_status` e `stale`. `404` indica che manca una chiusura salvata. |
| `market-data` | `GET /quotes/{symbol}/latest?refresh=true` | `orders` usa questa variante per tentare il recupero della seduta attesa quando manca dal database. |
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

La risposta dell'ordine include i campi della richiesta, `status` e, quando disponibili, `price` e `price_date`. Un rifiuto include il campo `reason`. Prezzi e saldi sono stringhe decimali in USD, per esempio `"100.00"`. La data della chiusura è una data di seduta nel formato `YYYY-MM-DD`.

| Esito di `POST /orders` | Risposta |
| --- | --- |
| La richiesta crea l'ordine e ottiene un esito definitivo | `201 Created` con `EXECUTED` o `REJECTED` e `Location: /orders/{order_id}`. |
| La richiesta riguarda un ordine già registrato e ottiene un esito definitivo | `200 OK` con `EXECUTED` o `REJECTED`, sia se il reinvio completa l'ordine sia se recupera un esito già salvato. |
| Ordine registrato ancora in corso o con esito incerto | `202` con `IN_PROGRESS` o `UNCERTAIN` e `Location: /orders/{order_id}`. |
| Stesso UUID con utente, simbolo, lato o quantità diversi | `409` con motivo `ORDER_ID_CONFLICT`. |
| Richiesta malformata o campi non validi | `400` per JSON malformato, `422` per campi fuori contratto. |
| Utente assente per un nuovo ordine | `404` con motivo `USER_NOT_FOUND`. |
| `users` o `market-data` irraggiungibile prima dell'invio a `portfolio` | `503` con motivo `DEPENDENCY_UNAVAILABLE`. Il client può ripetere la richiesta con lo stesso UUID. |
| Risposta gRPC che segnala un errore nei dati già preparati da `orders` | `502` con motivo `PORTFOLIO_CONTRACT_ERROR`. Il servizio conserva lo stato registrato per l'ordine. |
| `portfolio` blocca `ApplyOrder` dopo la pulizia dell'utente | `409` con motivo `USER_WRITE_BLOCKED`. L'ordine non modifica il portafoglio. |

I motivi di rifiuto previsti sono `NO_PRICE`, `INSUFFICIENT_CASH`, `INSUFFICIENT_QUANTITY` e `PORTFOLIO_NOT_FOUND`. Il codice `201` indica che quel `POST` ha creato l'ordine, anche se per ottenere l'esito è servito il retry gRPC automatico. Se il primo invio HTTP si perde prima della registrazione, il reinvio che crea l'ordine può ricevere `201`. Il gruppo ha scelto di rendere visibile la creazione dopo aver valutato un `200` per tutti gli esiti definitivi. [Semantica HTTP](https://www.rfc-editor.org/rfc/rfc9110.html#section-15)

`GET /orders/{order_id}` restituisce `200` con lo stato corrente anche per un esito incerto. Il client può chiedere un nuovo tentativo con un `POST` identico.

## Chiamata gRPC da orders a portfolio

Il metodo `PortfolioService.ApplyOrder` riceve l'ID, i dati dell'ordine, il prezzo e la data della seduta. `orders` salva prezzo e data prima della prima chiamata gRPC. I tentativi successivi riusano la quotazione registrata anche quando `market-data` riceve una nuova chiusura.

| Messaggio | Campi |
| --- | --- |
| `ApplyOrderRequest` | `order_id` e `user_id` (UUID come `string`), `symbol` (`string`), `side` (enum con `BUY` e `SELL`), `quantity` (`int64` positivo), `price` (`string` decimale in USD), `price_date` (`string` con data di seduta). |
| `ApplyOrderResponse` | `order_id`, `status` (enum con `EXECUTED` e `REJECTED`) e `reason` (enum con `INSUFFICIENT_CASH`, `INSUFFICIENT_QUANTITY` e `PORTFOLIO_NOT_FOUND` per i rifiuti). |

Un esito applicativo, incluso un rifiuto per saldo insufficiente, arriva con stato gRPC `OK`. Una richiesta fuori contratto usa `INVALID_ARGUMENT`. Un UUID già associato a dati di applicazione diversi usa `ALREADY_EXISTS`. Il marcatore di cancellazione blocca le scritture con gRPC `FAILED_PRECONDITION`. [Codici gRPC](https://grpc.io/docs/guides/status-codes/) · [Deadline gRPC](https://grpc.io/docs/guides/deadlines/)

## Regole per i tentativi

Per un nuovo ordine, `orders` chiede a `market-data` la chiusura con il [tentativo di recupero della seduta attesa](contratti-watchlist-prezzi.md#recupero-allinserimento-dellordine). Se il provider è irraggiungibile e `market-data` trova un prezzo precedente, l'ordine usa quel prezzo con la sua data. Se invece `orders` non riesce a raggiungere `market-data`, risponde `503` come per le altre dipendenze irraggiungibili prima di `ApplyOrder`.

1. `orders` registra una sola richiesta per UUID e associa prezzo e data con un aggiornamento atomico prima dell'invio a `portfolio`. Due tentativi concorrenti usano la stessa quotazione già registrata. Il rifiuto `NO_PRICE` si può registrare solo su un ordine aperto e privo di una quotazione già associata, prima dell'invio a `portfolio`.
2. Dopo il primo `DEADLINE_EXCEEDED`, `orders` effettua al massimo un retry automatico entro il budget residuo della richiesta. I valori iniziali approvati sono un secondo per chiamata e cinque secondi complessivi. In caso di esito ancora incerto, lo stato è consultabile tramite la rotta `GET`.
3. `portfolio` registra un solo esito per UUID e restituisce l'esito già registrato quando i dati coincidono. Per una nuova applicazione, il blocco sulla riga del portafoglio comprende i controlli di saldo e posizioni, l'eventuale aggiornamento e la registrazione dell'esito nella stessa transazione.
4. `orders` conserva l'esito definitivo anche se arriva un timeout da un altro tentativo dello stesso ordine.

### Recupero al riavvio

All'avvio `orders` riprende automaticamente gli ordini già persistiti in stato `IN_PROGRESS`. Con una quotazione registrata, usa lo stesso UUID, gli stessi dati e lo stesso prezzo con la relativa data per inviare di nuovo `ApplyOrder`. Se il processo si era interrotto prima di associare un prezzo, riprende il flusso dalla lettura della quotazione e la salva prima dell'invio.

Il recupero registra l'esito se riceve una risposta definitiva. Se la chiamata scade e l'esito rimane sconosciuto, registra `UNCERTAIN`. La consultazione mostra lo stato persistito. [Decisione sul recupero](../decisioni/comunicazioni.md#recupero-al-riavvio-di-orders)

## Scenari verificabili

| Caso | Risultato atteso |
| --- | --- |
| Primo `POST` per acquistare 2 azioni a 100 USD con un saldo iniziale di 10.000 USD | `201 EXECUTED`, saldo di 9.800 USD e 2 azioni in portafoglio. |
| Stesso ordine inviato due volte, anche contemporaneamente | Un solo addebito. Se un tentativo riceve `202`, la consultazione successiva mostra l'esito definitivo una volta registrato. |
| Stesso UUID con quantità diversa | `409 ORDER_ID_CONFLICT` e un solo ordine registrato. |
| Risposta gRPC persa dopo l'aggiornamento del portafoglio | Il retry recupera l'esito registrato con un solo addebito. Se il `POST` che ha creato l'ordine ottiene l'esito, risponde `201`. Un successivo `POST` che ottiene l'esito risponde `200`. |
| Prima richiesta gRPC persa dopo aver registrato il prezzo di 100 USD. Prima del retry arriva una chiusura di 110 USD. | Il retry usa i 100 USD e la data associati all'ordine. Un acquisto di 2 azioni parte da 10.000 USD e lascia 9.800 USD. |
| Riavvio di `orders` con ordine `IN_PROGRESS` dopo che `portfolio` ha applicato l'ordine | Il recupero all'avvio usa l'UUID e la quotazione registrati. `portfolio` restituisce l'esito salvato e il saldo mostra un solo addebito. |
| Riavvio di `orders` con ordine `IN_PROGRESS` prima di aver salvato la quotazione | Il recupero riparte dalla lettura del prezzo. La chiamata gRPC parte dopo il salvataggio di prezzo e data. |
| Entrambi i tentativi scadono | `202 UNCERTAIN`. Il `GET` legge lo stato e il reinvio dello stesso `POST` può recuperare l'esito. |
| Due ordini distinti da 6.000 USD su un saldo di 10.000 USD | Un ordine eseguito, uno rifiutato e saldo finale di 4.000 USD. |
| Manca l'ultima chiusura attesa e fallisce il recupero al momento dell'ordine | L'ordine usa il prezzo precedente con la data effettiva della seduta. Un eventuale retry conserva la stessa quotazione. |
| Nessun prezzo salvato per un nuovo ordine o `market-data` irraggiungibile | Il prezzo assente produce `201 REJECTED` con `NO_PRICE` alla creazione dell'ordine. Il guasto prima della chiamata a `portfolio` produce `503`. |

Gli [invarianti del portafoglio e le relative verifiche](../decisioni/ordini.md#invarianti-e-verifiche) completano gli scenari. I contratti collegati riguardano [watchlist e dati di mercato](contratti-watchlist-prezzi.md) e [cancellazione a cascata](contratti-cancellazione.md).
