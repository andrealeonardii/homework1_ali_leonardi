# Ordini, concorrenza e idempotenza

**Identità dell'ordine e gestione della concorrenza approvate il 28 novembre 2026**

**Vincolo:** rifiutare ordini senza cash, quantità o prezzo; conservare esito, prezzo e data; applicare ogni ordine al massimo una volta; mantenere cash e quantità non negativi; conservare il cash come capitale iniziale meno acquisti eseguiti più vendite eseguite. Gli invarianti devono valere in assenza di guasti anche con richieste concorrenti e ripetute.

**Spunto dalle spiegazioni orali:** se due istanze di `orders` usano ciascuna uno stato locale, per esempio un database SQLite distinto o la memoria del processo, i dati possono divergere. Il gruppo deve motivare dove risiedono stato e coordinamento; l'esempio non vieta SQLite in generale.

**Materiale per il confronto:** [`ticket-office-extended`](../riferimenti/esempi-docenti.md) mostra una chiave di idempotenza salvata con una prenotazione e un client che ritenta dopo una risposta persa. L'ordine richiede anche la chiamata gRPC e la protezione degli invarianti del portafoglio.

**Metodo prima del codice:** applicare la [scheda sulle comunicazioni e sull'idempotenza](../progettazione/comunicazioni-idempotenza.md) sia alla richiesta del client sia alla chiamata gRPC verso `portfolio`. Registrare qui l'identità dell'ordine, la risposta ai duplicati e la gestione della concorrenza solo dopo la scelta del gruppo.

## Identità dell'ordine

L'identità dell'ordine deve permettere di riconoscere la stessa operazione tra i tentativi del client e lungo la chiamata che applica l'ordine. Il PDF richiede l'applicazione al massimo una volta. [PDF ufficiale](../../hw-01-dsbd2026.pdf)

| Alternativa | Vantaggio | Costo |
| --- | --- | --- |
| **A. Un solo ID generato dal client** | Il client conosce l'ID prima di ricevere una risposta e può usarlo per consultare l'esito. Lo stesso ID arriva a `portfolio`. | Il client deve generarlo e conservarlo prima dell'invio. I servizi devono definire come validarlo e gestirne il riuso. |
| **B. Chiave di idempotenza del client e ID assegnato da `orders`** | `orders` controlla l'assegnazione degli ID usati per identificare gli ordini. | `orders` deve conservare l'associazione tra i due valori e permettere al client di recuperare l'ID se la prima risposta si perde. |

### Scelta del gruppo

Un membro del gruppo ha confermato in conversazione l'**opzione A** il 28 novembre 2026. Il client genera l'ID prima di inviare l'ordine e lo usa per eventuali tentativi e per consultare l'esito. `orders` usa lo stesso ID nella chiamata gRPC a `portfolio`.

La scelta permette di cercare l'ordine con un ID già noto al client in caso di risposta persa. L'opzione B avrebbe richiesto un'associazione persistente tra due identificativi.

### Conseguenze e verifica

Simulare la perdita della prima risposta al client e verificare che lo stesso ID permetta di ritrovare l'ordine. Verificare che `portfolio` riceva lo stesso ID quando viene ritentata l'applicazione dello stesso ordine.

Il 28 novembre 2026 il gruppo ha completato la decisione approvando un **UUID generato dal client** che identifica un ordine nel sistema. `orders` restituisce un conflitto quando lo stesso UUID viene riusato per un ordine con dati diversi.

## Ordini concorrenti sullo stesso portafoglio

Due ordini distinti possono contendersi lo stesso saldo o le stesse azioni. In entrambe le alternative, `portfolio` registra l'esito associato all'ID dell'ordine nella stessa transazione dell'eventuale aggiornamento di saldo e posizioni.

| Alternativa | Vantaggio | Costo |
| --- | --- | --- |
| **1. Un ordine alla volta per portafoglio** | Ogni ordine verifica lo stato risultante dal precedente. Il controllo degli invarianti è semplice da spiegare e verificare. | Ordini sullo stesso portafoglio attendono il proprio turno. |
| **2. Controllo di versione** | Più richieste possono iniziare in parallelo. | Dopo un conflitto, il servizio deve rileggere lo stato e rivalutare l'ordine prima di riprovare. |

### Scelta del gruppo

Un membro del gruppo ha confermato in conversazione l'**opzione 1** il 28 novembre 2026. `portfolio` elabora in sequenza le richieste sullo stesso portafoglio. Il controllo del saldo o della quantità disponibile, l'eventuale aggiornamento e la registrazione dell'esito associato all'ID fanno parte della stessa transazione.

Questa scelta rende esplicito quale stato usa ogni ordine per decidere. Il controllo di versione avrebbe richiesto anche una politica di riesecuzione in caso di conflitto.

### Conseguenze e verifica

- Usare i casi di acquisto e vendita concorrenti descritti nelle [verifiche degli invarianti](#invarianti-e-verifiche).
- Simulare un'interruzione prima del completamento della transazione e verificare che saldo, posizioni ed esito conservino uno stato coerente.

## Duplicati nella chiamata a portfolio

Quando riceve lo stesso ID con gli stessi dati della chiamata di applicazione, `portfolio` verifica nella transazione se esiste già un esito per quell'ordine. Se l'esito è presente, lo restituisce. Se l'esito è assente, elabora l'ordine e lo registra con l'eventuale aggiornamento del portafoglio. Così una risposta persa può essere recuperata ripetendo la chiamata. [Decisione sul retry gRPC](comunicazioni.md)

Il meccanismo di serializzazione approvato è un blocco sulla riga del portafoglio in PostgreSQL. [Scelta di persistenza](tecnologie-dati.md)

## Duplicati inviati dal client

Se lo stesso UUID arriva con gli stessi dati, `orders` restituisce l'esito definitivo quando disponibile. In caso di esito incerto, il reinvio può chiedere un nuovo tentativo di applicazione con lo stesso ID, prezzo e data già registrati. La consultazione per ID è di sola lettura. [Decisione sulla quotazione nei retry](comunicazioni.md#contratto-grpc-confermato)

Provare un reinvio con gli stessi dati e un riuso dell'ID con dati diversi. Verificare il conflitto nel secondo caso e un solo effetto sul portafoglio nel primo.

## Invarianti e verifiche

Gli invarianti si verificano sullo stato confermato in `portfolio`. Il [PDF ufficiale](../../hw-01-dsbd2026.pdf) li richiede in assenza di guasti anche con richieste concorrenti e ripetute.

| Invariante | Regola progettuale | Prova prevista |
| --- | --- | --- |
| **Saldo e quantità non negativi** | Sotto il blocco sulla riga del portafoglio, un acquisto richiede un saldo almeno pari a `quantità × prezzo`. Una vendita richiede almeno la quantità richiesta di quel simbolo. | Due acquisti concorrenti da 6.000 USD su 10.000 USD producono un'esecuzione, un rifiuto e un saldo di 4.000 USD. Due vendite concorrenti da un'azione su una posizione di un'azione producono un'esecuzione, un rifiuto e una posizione finale pari a zero. |
| **Una sola applicazione per ordine** | `portfolio` conserva un esito per UUID. Registra l'esito e l'eventuale aggiornamento di saldo e posizioni nella stessa transazione. Un duplicato con gli stessi dati riceve l'esito registrato. | Inviare lo stesso ordine più volte, anche in parallelo. Simulare anche una risposta gRPC persa dopo il salvataggio. Verificare un solo aggiornamento e lo stesso esito. |
| **Conservazione del cash** | Il saldo iniziale di 10.000 USD viene assegnato una sola volta all'apertura. Un acquisto eseguito sottrae `quantità × prezzo`, una vendita eseguita lo aggiunge. I rifiuti e i reinvii di ordini già eseguiti hanno effetto monetario zero. | Comprare 2 azioni a 100 USD, venderne 1 a 120 USD e reinviare l'acquisto. Verificare `10.000 − 200 + 120 = 9.920 USD`, un'azione residua e lo stesso saldo se si ripete l'apertura del portafoglio. |

`orders` registra `NO_PRICE` prima di inviare l'ordine a `portfolio` quando manca una quotazione salvata. `portfolio` usa `INSUFFICIENT_CASH` o `INSUFFICIENT_QUANTITY` quando il controllo sotto blocco fallisce. Per ciascuno di questi rifiuti, verificare saldo e posizioni prima e dopo la richiesta.
