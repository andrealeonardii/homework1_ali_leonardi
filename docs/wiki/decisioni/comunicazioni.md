# Comunicazioni e fallimenti

**Elaborazione sincrona, contratti HTTP e gRPC e limite del retry approvati il 28 novembre 2026**

**Aggiornamento del 30 novembre 2026.** Il gruppo ha riportato il chiarimento del docente secondo cui l'ordine deve risultare fallito se la chiamata gRPC e il suo retry terminano senza risposta. Il gruppo ha approvato in conversazione **preparazione e conferma**. La scelta sostituisce il protocollo a una sola chiamata descritto nello storico di questa pagina.

## Preparazione e conferma gRPC

1. `orders` salva prezzo e data, poi chiama `PrepareOrder`. `portfolio` registra i dati per UUID senza modificare saldo o posizioni. `orders` fa al massimo un retry della preparazione entro il budget. Se non riceve risposta da entrambi i tentativi, salva `FAILED` con `PORTFOLIO_NO_RESPONSE`. Una preparazione tardiva o già persistita rimane inerte.
2. Dopo `PREPARED`, `orders` registra `COMMITTING` nel proprio database prima di chiamare `ApplyOrder`. `portfolio` esegue i controlli e registra l'esito insieme all'eventuale modifica del portafoglio nella stessa transazione PostgreSQL. Conferme ripetute usano lo stesso UUID, prezzo e data e restituiscono l'esito registrato.
3. Se si perde la risposta della conferma, la decisione durevole è già presa. L'ordine resta `COMMITTING` mentre `orders` recupera automaticamente l'esito, anche dopo un riavvio. I database dei due servizi restano separati. [Contratto gRPC](../progettazione/contratti-ordini.md#chiamate-grpc-da-orders-a-portfolio) · [Codici gRPC](https://grpc.io/docs/guides/status-codes/)

Il gruppo ha valutato anche di mantenere una sola chiamata di applicazione e verificare dopo due timeout se avesse già aggiornato il saldo. Questa alternativa recupererebbe un'esecuzione già avvenuta, con il costo di poter rispondere `EXECUTED` anche dopo due timeout. Preparare e confermare aggiunge un round trip al percorso normale e un recupero dopo la decisione. Consente di concludere `FAILED` prima di qualunque movimento anche se la risposta della preparazione è stata persa. La preparazione salva i dati immutabili, senza riservare disponibilità. I controlli su cash e quantità avvengono alla conferma.

### Budget della richiesta e attese PostgreSQL

Il 5 dicembre 2026 Andrea Leonardi ha approvato l'estensione del budget di `POST /orders` alle attese di lock in `orders`. Il limite predefinito è 5 secondi, condiviso con le chiamate remote. Prima di ogni istruzione SQL, `orders` imposta un `statement_timeout` locale alla transazione pari al tempo residuo. Un timeout del database annulla la transazione locale e restituisce `503 DEPENDENCY_UNAVAILABLE`. Il client può reinviare lo stesso UUID. La sola verifica del tempo residuo dopo il lock poteva far rispondere il servizio oltre il limite. [Contratto degli ordini](../progettazione/contratti-ordini.md#regole-per-i-tentativi) · [Attese e timeout PostgreSQL](https://www.postgresql.org/docs/17/runtime-config-client.html)

I paragrafi seguenti conservano le scelte iniziali del 28 novembre, compresa la precedente gestione dell'esito incerto.

## Decisioni iniziali del 28 novembre

**Vincolo:** il PDF lascia a scelta del gruppo le altre chiamate. La comunicazione diretta e sincrona è ammessa, non prescritta. La relazione deve discutere chiamate remote, idempotenza e, se applicabili, timeout, retry e semantica dei fallimenti.

**Spunto dalle spiegazioni orali:** il flusso sincrono dell'ordine è un esempio semplice per questa fase; Kafka e code non sono necessari per mostrarne i principi. Il PDF lascia comunque al gruppo la scelta delle altre chiamate. Spiegare cosa accade quando una chiamata a cascata fallisce o lascia l'esito incerto.

**Materiale per il confronto:** gli [esempi didattici](../riferimenti/esempi-docenti.md) mostrano timeout, retry, risposta persa e gRPC; il client Echo con `asyncio` non equivale a una comunicazione tramite broker.

**Metodo prima del codice:** compilare con il gruppo la [scheda sulle comunicazioni e sull'idempotenza](../progettazione/comunicazioni-idempotenza.md) per ciascuna interazione, poi registrare qui le scelte approvate e le loro motivazioni.

## Inserimento di un ordine

La decisione riguarda quando `orders` elabora l'ordine e quando il client può ricevere l'esito. L'uso di gRPC per applicare l'ordine a `portfolio` è un vincolo del PDF in entrambe le alternative. [PDF ufficiale](../../hw-01-dsbd2026.pdf)

| Alternativa | Vantaggio | Costo |
| --- | --- | --- |
| **1. Elaborazione sincrona** | Il client può ricevere l'esito nella stessa richiesta. Il percorso dal prezzo all'esecuzione è diretto. | L'attesa del client dipende dalle chiamate remote. Se la risposta di `portfolio` si perde, `orders` deve gestire un esito incerto. |
| **2. Elaborazione asincrona** | Il client riceve presto l'identificativo e consulta l'esito in seguito. | Occorre gestire gli ordini in attesa, il processo che li elabora e la ripresa dopo un riavvio. |

### Scelta del gruppo

Un membro del gruppo ha confermato in conversazione l'**opzione 1** il 28 novembre 2026. Durante la richiesta del client, `orders` attende la risposta di `market-data` con il prezzo e la data, poi attende l'esito della chiamata gRPC a `portfolio`. Quando dispone di un esito certo, lo registra e lo restituisce nella stessa richiesta.

La scelta mantiene il flusso diretto e permette di discutere gli effetti di timeout e risposte perse lungo la sequenza di chiamate. L'alternativa asincrona avrebbe richiesto di gestire l'elaborazione differita degli ordini.

### Conseguenze e verifica

Verificare che, quando `portfolio` risponde con un esito certo, `orders` lo registri e lo restituisca al client nella stessa richiesta. La segnalazione di un prezzo datato segue la decisione sulla [raccolta dati di mercato](dati-mercato.md). [Scheda di progettazione](../progettazione/comunicazioni-idempotenza.md)

## Recupero dopo un timeout gRPC

Un timeout può verificarsi sia quando si perde la richiesta sia quando `portfolio` l'ha già elaborata e si perde la risposta. `orders` deve poter recuperare l'esito usando lo stesso ID dell'ordine.

| Alternativa | Vantaggio | Costo |
| --- | --- | --- |
| **A. Ripetere la chiamata di applicazione** | La stessa chiamata recupera un esito già registrato oppure porta avanti un ordine che `portfolio` non ha ancora elaborato. | `portfolio` deve riconoscere il duplicato prima di aggiornare il saldo o le posizioni. |
| **B. Consultare l'esito con una chiamata di sola lettura** | `orders` può controllare lo stato con il solo ID e decidere in seguito se tentare l'esecuzione. | Se l'esito è assente, serve una regola separata per stabilire se e quando ripetere l'applicazione. |

### Scelta del gruppo

Un membro del gruppo ha confermato in conversazione l'**opzione A** il 28 novembre 2026. Dopo un timeout, `orders` può ripetere la chiamata gRPC di applicazione con lo stesso ID. `portfolio` restituisce l'esito già registrato per lo stesso ordine oppure, se lo sta elaborando per la prima volta, verifica le disponibilità e applica l'ordine quando è eseguibile. La scelta iniziale prevedeva di riusare anche prezzo e data del primo tentativo. Il gruppo ha rimesso questo punto in sospeso durante la revisione del contratto. [Decisioni sugli ordini](ordini.md)

La ripetizione della stessa chiamata recupera sia dalla perdita della richiesta sia dalla perdita della risposta. Una consultazione di sola lettura avrebbe richiesto una procedura distinta per gestire una richiesta persa.

### Limite dei tentativi

Un membro del gruppo ha confermato in conversazione il 28 novembre 2026 **al massimo un retry automatico** dopo il timeout della prima chiamata gRPC, se rimane tempo nella richiesta del client. Entrambi i tentativi usano lo stesso ID. Se l'esito resta incerto, il client può consultarlo con l'ID dell'ordine.

Più retry nella stessa richiesta potrebbero assorbire più guasti transitori, ma aumenterebbero l'attesa del client e il carico su `portfolio`. Il limite approvato rende prevedibile il numero di tentativi.

### Conseguenze e verifica

- Simulare una richiesta gRPC persa e verificare che il retry possa completare lo stesso ordine.
- Simulare una risposta gRPC persa dopo che `portfolio` ha registrato l'esito e verificare che il retry restituisca quell'esito con un solo aggiornamento del portafoglio.
- Simulare il timeout di entrambi i tentativi e verificare che la richiesta produca al massimo due chiamate gRPC e che la consultazione mostri un **esito incerto** fino al recupero dell'esito effettivo.
- Consumare il tempo disponibile nella prima chiamata e verificare che `orders` termini la richiesta con esito incerto.

## Contratti degli ordini

Un membro del gruppo ha confermato in conversazione il 28 novembre 2026 **HTTP/JSON per le API e per le altre chiamate tra servizi**. La chiamata che applica l'ordine da `orders` a `portfolio` usa gRPC, come richiesto dalla consegna. Usare gRPC anche per le letture interne avrebbe dato contratti tipizzati anche a quelle chiamate, con più definizioni Protobuf e stub da gestire. HTTP/JSON rende semplice provare le API con `curl` o dalla documentazione interattiva.

La consultazione dell'ordine è di sola lettura. Se l'esito resta incerto, il client può chiedere un nuovo tentativo reinviando l'ordine con lo stesso ID e gli stessi dati. Il servizio usa **valori iniziali configurabili** di un secondo per ciascuna chiamata interna del flusso ordini e cinque secondi complessivi per la richiesta. Il retry automatico usa il tempo rimanente.

Il gruppo ha approvato i contratti HTTP del primo incremento in conversazione il 28 novembre 2026. Per gli esiti definitivi ha scelto `201` se il `POST` crea l'ordine e `200` se restituisce un ordine esistente. Era stato valutato un `200` unico. La scelta approvata rende visibile la creazione della risorsa. Un ordine in corso o dall'esito incerto riceve `202`. [Contratti del flusso ordini](../progettazione/contratti-ordini.md)

Provare la consultazione di un ordine incerto e poi il reinvio. La consultazione deve restituire lo stato corrente. Il reinvio deve usare lo stesso ID e rispettare il budget della richiesta. [Identità e duplicati](ordini.md)

### Quotazione fissata per i retry

Il gruppo aveva sospeso la scelta della firma e della quotazione nei retry. Il 28 novembre 2026 un membro del gruppo ha confermato in conversazione che `PortfolioService.ApplyOrder` riceve l'ID, i dati dell'ordine, il prezzo e la data della seduta. `orders` salva la quotazione prima della prima chiamata e la riusa nei tentativi successivi. L'alternativa valutata era usare la nuova chiusura nel retry. La scelta mantiene identico il controvalore dello stesso ordine anche se il prezzo cambia durante il recupero. [Contratto gRPC](../progettazione/contratti-ordini.md#chiamate-grpc-da-orders-a-portfolio)

### Recupero al riavvio di orders

Il 28 novembre 2026 un membro del gruppo ha approvato in conversazione il recupero automatico degli ordini rimasti in stato `IN_PROGRESS` al riavvio di `orders`. Il servizio riprende l'ordine dallo stato persistito. Se prezzo e data sono già registrati, rinvia la richiesta a `portfolio` con lo stesso UUID e la stessa quotazione. Se serve ancora un prezzo, riprende dalla lettura della quotazione.

Era stata considerata la ripresa al reinvio del `POST` da parte del client. Il recupero all'avvio permette di far avanzare gli ordini interrotti anche se il client si è disconnesso. `portfolio` esegue al massimo una volta lo stesso ordine e restituisce l'esito già registrato quando disponibile. La verifica deve coprire un riavvio di `orders` dopo che `portfolio` ha applicato l'ordine e prima che `orders` abbia salvato l'esito. [Contratto di recupero](../progettazione/contratti-ordini.md#recupero-al-riavvio)

## Chiamata arrivata dopo la pulizia

Il 28 novembre 2026 un membro del gruppo ha confermato in conversazione che `orders` traduce gRPC `FAILED_PRECONDITION` in HTTP `409 USER_WRITE_BLOCKED` quando il marcatore in `portfolio` blocca una scrittura tardiva. Il motivo esplicito consente al client di riconoscere una cancellazione già avviata. L'alternativa era trattare il portafoglio come assente, con un solo caso per il client e senza distinguere lo stato della cancellazione. [Marcatori locali](../progettazione/contratti-cancellazione.md#ordini-in-corso-e-richieste-tardive)
