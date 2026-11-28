# Utenti e cancellazione

**Cancellazione a cascata approvata il 28 novembre 2026**

**Vincolo:** la piattaforma permette registrazione e cancellazione dell'utente. Il PDF chiede esplicitamente al gruppo di decidere e spiegare che cosa accade al portafoglio quando l'utente viene cancellato.

## Apertura del portafoglio alla registrazione

Il 28 novembre 2026 un membro del gruppo ha confermato in conversazione che `users` avvia automaticamente l'apertura del portafoglio durante la registrazione. `portfolio` mantiene la proprietà del saldo e apre un solo portafoglio per UUID con 10.000 USD, attraverso il `PUT` idempotente già approvato.

Nel flusso riuscito, `users` salva l'utente e poi chiede a `portfolio` di aprire il portafoglio con quell'UUID. La transazione di registrazione deve terminare prima della chiamata HTTP, così la verifica dell'utente fatta da `portfolio` può leggere il record. La prova del flusso invia un solo `POST /users`, poi controlla con `GET /portfolios/{user_id}` che il portafoglio sia già disponibile con saldo di 10.000 USD e nessuna posizione.

L'alternativa era chiedere al client di inviare prima `POST /users` e poi `PUT /portfolios/{user_id}`. L'apertura automatica riduce a una le operazioni richieste al client.

| Alternative di recupero | Vantaggio | Costo |
| --- | --- | --- |
| Ripresa al reinvio del `POST` | `users` restituisce `503` e riusa lo stesso UUID quando il client ripete la registrazione con la stessa email. Il `PUT` gestisce anche una risposta persa. | L'email deve essere univoca e il client deve reinviare la richiesta. |
| Ripresa in background | `users` restituisce `202` con l'UUID e prosegue anche se il client si disconnette. | Occorrono un processo di recupero, uno stato persistente e un modo per consultarlo. |

Il 28 novembre 2026 un membro del gruppo ha approvato in conversazione la **ripresa al reinvio del `POST`**. Il vincolo di unicità sull'email validata permette a `users` di recuperare lo stesso UUID anche dopo un riavvio o con richieste concorrenti. La conferma del `PUT` viene salvata in `users`. Il primo `POST` che registra quella conferma restituisce `201` con l'utente, mentre i successivi restituiscono `200` con lo stesso utente. Se l'apertura rimane da confermare, `users` risponde `503 DEPENDENCY_UNAVAILABLE` e il client può reinviare la stessa email. Il `PUT` può recuperare anche quando il portafoglio era stato aperto e si è persa solo la risposta. La ripresa al reinvio evita un processo in background e lascia al client l'iniziativa di riprovare.

Le prove coprono l'apertura con una sola chiamata, i reinvii concorrenti, l'indisponibilità di `portfolio` e la risposta persa dopo la creazione del portafoglio.

## Alternative discusse

| Alternativa | Vantaggio | Costo |
| --- | --- | --- |
| Disattivare l'utente e conservare portafoglio ed esiti | Gli ordini già registrati restano verificabili. | I servizi conservano lo stato di un utente disattivato e devono tenerne conto nelle operazioni successive. |
| Cancellazione a cascata | La cancellazione rimuove anche i dati associati all'utente. | Serve coordinare più servizi. Diventa più difficile ricostruire la storia degli ordini. |

## Scelta del gruppo

Un membro del gruppo ha confermato in conversazione il 28 novembre 2026 la **cancellazione a cascata**. L'operazione rimuove l'utente e i dati associati nei servizi che possiedono portafoglio, ordini e watchlist. I dati di mercato sono condivisi per simbolo e data. [Responsabilità dei servizi](servizi.md)

## Contratto di cancellazione

Un membro del gruppo ha approvato in conversazione il 28 novembre 2026 il coordinamento da parte di `users` e la ripresa al reinvio di `DELETE`. Lo stato persistente e i passi idempotenti permettono di ripartire dopo una risposta persa. Un processo di ripresa automatica era l'alternativa discussa. Il reinvio del client evita la gestione di un processo separato. I servizi usano marcatori locali associati all'UUID per bloccare le scritture tardive. [Contratto approvato](../progettazione/contratti-cancellazione.md)

## Conseguenze e verifica

La verifica deve includere una cancellazione completata, il guasto di un servizio durante la cancellazione, la ripetizione della richiesta e un retry di ordine arrivato dopo la pulizia del portafoglio.
