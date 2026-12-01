# Contratto di cancellazione a cascata

**Contratto approvato il 28 novembre 2026.** Traduce la [cancellazione a cascata](../decisioni/utenti.md) in chiamate HTTP/JSON. `users` coordina l'operazione. `portfolio`, `orders` e `market-data` cancellano i dati di cui sono proprietari.

## Chiamate del client

| Chiamata su users | Risposta |
| --- | --- |
| `DELETE /users/{user_id}` | Richiede la sessione del titolare. `204` a cancellazione completata. `202` con `state: DELETING` e `Location: /users/{user_id}/deletion` se ci sono passi da completare. Un nuovo `DELETE` autenticato riprende l'operazione. |
| `GET /users/{user_id}/deletion` | `200` con `user_id` e `state`, che vale `DELETING` o `DELETED`. La consultazione è di sola lettura. `404` se manca un'operazione registrata. |
| `GET /users/{user_id}` | Durante la cancellazione risponde `409 USER_DELETION_IN_PROGRESS`. Dopo il completamento risponde `404 USER_NOT_FOUND`. |

Una sessione mancante, scaduta o revocata riceve `401 LOGIN_REQUIRED`. Una sessione di un altro utente riceve `403 PROFILE_FORBIDDEN`. Se `users` non riesce a registrare l'avvio per un guasto temporaneo, restituisce `503`. Dopo un `202` la demo consente di riprendere con il pulsante dedicato. Dopo il completamento, lo stato `DELETED` resta consultabile anche se la risposta finale è andata persa. [Account e profilo](../decisioni/utenti.md#account-e-profilo)

## Coordinamento tra servizi

1. `users` salva lo stato `DELETING` prima delle chiamate remote. Le nuove richieste che verificano l'utente ricevono il conflitto `USER_DELETION_IN_PROGRESS`.
2. `users` invia i tre `DELETE` interni nell'ordine sotto e registra ogni passo concluso. Le chiamate hanno un timeout configurabile. Se una chiamata fallisce o perde la risposta, `users` risponde `202` e il successivo `DELETE` riprende dal primo passo privo di conferma. Ogni servizio ritorna `204` anche in caso di ripetizione del passo.
3. Dopo i tre esiti positivi, `users` rimuove l'anagrafica, le credenziali e tutte le sessioni e salva lo stato tecnico `DELETED` con il solo UUID. I passaggi di stato e le conferme dei passi sono persistenti e possono solo avanzare, anche se arrivano più `DELETE` concorrenti.

| Destinazione | Chiamata da users | Dati rimossi dal servizio |
| --- | --- | --- |
| `portfolio` | `DELETE /internal/users/{user_id}/portfolio` | Portafoglio, posizioni ed esiti locali usati per riconoscere le ripetizioni di un ordine. |
| `orders` | `DELETE /internal/users/{user_id}/orders` | Ordini ed esiti consultabili dell'utente. |
| `market-data` | `DELETE /internal/users/{user_id}/watchlist` | Associazioni della watchlist dell'utente. Le sedute OHLCV sono dati condivisi per simbolo e data. |

### Ordini in corso e richieste tardive

Ogni partecipante serializza la pulizia e le proprie scritture sullo stesso UUID utente tramite una riga di controllo nel proprio database. Nella transazione locale di cancellazione, il servizio imposta il marcatore di cancellazione su quella riga e rimuove i dati elencati nella tabella. Le scritture successive verificano il marcatore nella stessa transazione, anche se i dati da modificare sono già stati rimossi.

Un'operazione già in corso può completarsi se la sua transazione precede la pulizia locale. La pulizia rimuove anche i dati prodotti da quell'operazione, comprese le preparazioni persistite. Una scrittura HTTP già avviata che trova il marcatore riceve `409 USER_WRITE_BLOCKED`. Il client può consultare lo stato della cancellazione su `users`. Se una chiamata gRPC tardiva di [preparazione o conferma](contratti-ordini.md#chiamate-grpc-da-orders-a-portfolio) trova il marcatore in `portfolio`, riceve `FAILED_PRECONDITION` e `orders` restituisce lo stesso HTTP `409`.

## Alternative considerate

| Opzione | Vantaggio | Costo |
| --- | --- | --- |
| **Ripresa al reinvio di DELETE** | Opzione scelta. Stato persistente, passi ripetibili e avvio esplicito da parte del client. | In caso di guasto la cancellazione resta in attesa finché il client la riprende. |
| **Ripresa automatica** | La cancellazione può proseguire anche se il client si disconnette. | Serve un processo che riprenda i lavori pendenti e gestisca la distanza tra i tentativi. |

I marcatori locali rendono possibile respingere richieste tardive anche dopo aver rimosso il portafoglio o la watchlist. Ciascun marcatore conserva solo l'UUID tecnico a questo scopo. Un'alternativa è verificare lo stato in `users` dentro una sezione critica locale condivisa con la cancellazione. Richiede una chiamata remota su ogni scrittura protetta e lega quelle scritture alla disponibilità di `users`.

## Scenari da verificare

- Una cancellazione completa restituisce `204`. La vecchia sessione è revocata e la consultazione dell'operazione mostra `DELETED`. Le successive letture dei dati rimossi mostrano che sono assenti.
- Un servizio si interrompe a metà. `GET /users/{user_id}/deletion` mostra `DELETING`. Il reinvio riprende dopo l'ultimo passo confermato.
- Un partecipante completa la pulizia e la risposta si perde. Ripetere il suo `DELETE` restituisce `204`. Lo stato di cancellazione prosegue fino a `DELETED`.
- Un retry gRPC arriva dopo la pulizia del portafoglio. Verificare che nessun dato del portafoglio venga ricreato e che le sedute di mercato restino consultabili dagli altri utenti.
