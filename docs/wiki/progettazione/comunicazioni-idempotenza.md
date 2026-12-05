# Progettare comunicazioni e idempotenza

Questa è una **traccia di discussione**, non un'architettura approvata. Il [PDF ufficiale](../../hw-01-dsbd2026.pdf) richiede gRPC per la chiamata che applica un ordine da `orders` a `portfolio`, impone l'applicazione al massimo una volta per ordine in assenza di guasti e chiede di motivare chiamate remote, idempotenza, concorrenza e fallimenti nella relazione. La lezione su RPC nel percorso locale del corso `wiki/capitoli/18-comunicazione-diretta-rpc.md` aiuta a distinguere timeout, risposta persa, retry e duplicati; i [riferimenti agli esempi](../riferimenti/esempi-docenti.md) indicano dove trovarla. Ogni scelta concreta appartiene al gruppo e va registrata in [comunicazioni](../decisioni/comunicazioni.md) e [ordini](../decisioni/ordini.md).

## Prima disegnare le interazioni

Partire dalle capacità richieste, senza assumere che la scomposizione suggerita nel PDF sia già approvata. Per ogni interazione candidata annotare:

| Da chiarire | Domanda |
| --- | --- |
| Scopo ed effetto | La chiamata legge dati o modifica uno stato? Qual è l'operazione logica vista dal client? |
| Confine | Chi chiama chi, e chi possiede il dato modificato? |
| Contratto | Quali input, risposta, prezzo/data e stati di errore servono? |
| Attesa | La risposta finale è immediata o differita? Quanto può aspettare il chiamante? |
| Guasto | Che cosa accade se richiesta, processo o risposta si perdono? L'esito può essere incerto? |
| Ripetizione | Chi può ritentare e con quale identità riconosce la **stessa operazione**? |
| Concorrenza | Quali due richieste possono contendere lo stesso cash, posizione o record? |
| Traccia | Quali identificativi e log permettono di ricostruire il percorso? |

Nel flusso di esempio del PDF vanno esaminate almeno la richiesta del client, la lettura del prezzo con data, la chiamata gRPC di applicazione dell'ordine e la registrazione dell'esito. Analizzare anche recupero dei prezzi e cancellazione utente secondo i confini che il gruppo sceglierà.

| Interazione nel flusso **di esempio** | Effetto da verificare | Decisione del gruppo |
| --- | --- | --- |
| `users` → `portfolio` | Apertura automatica alla registrazione | `users` salva l'UUID e usa il `PUT` idempotente. Dopo un `503` il client reinvia gli stessi dati e `users` riprende una registrazione incompleta con lo stesso UUID. `portfolio` verifica che l'utente esista e assegna i 10.000 USD una volta sola. [Decisione e recupero](../decisioni/utenti.md#account-e-profilo) |
| Client → gestione ordini | Creazione e consultazione dell'esito | HTTP/JSON, elaborazione sincrona e UUID generato dal client. Il riuso dell'ID con dati diversi produce un conflitto. La consultazione è di sola lettura. |
| Gestione ordini → dati di mercato | Lettura del prezzo, con l'istante di registrazione e l'eventuale seduta già attesa | Se manca la seduta applicabile di un titolo già quotato, l'ordine resta in `PENDING`. Alla ripresa la seduta attesa nel ciclo rispetta la prima seduta utile per l'ordine. [Prezzo per un ordine](contratti-watchlist-prezzi.md#prezzo-per-un-ordine) |
| Gestione ordini → portafoglio | Lettura HTTP delle posizioni prima della quotazione di una vendita | Una quantità insufficiente produce `REJECTED`. L'eventuale esecuzione resta soggetta alla verifica in conferma gRPC. [Contratto degli ordini](contratti-ordini.md#regole-per-i-tentativi) |
| `orders` → `portfolio` | Preparazione e applicazione dell'ordine via gRPC | Al massimo un retry di preparazione. Due tentativi senza risposta chiudono l'ordine in `FAILED`. `orders` recupera automaticamente una conferma già decisa con lo stesso UUID, prezzo e data. [Contratto gRPC](contratti-ordini.md#chiamate-grpc-da-orders-a-portfolio) |
| Client → `market-data` | Gestione watchlist e consultazione dei prezzi | Il `PUT` per un simbolo è ripetibile. L'associazione è disponibile subito e lo stato della raccolta è consultabile. [Contratti di watchlist e dati di mercato](contratti-watchlist-prezzi.md) |
| `market-data` → Twelve Data | Lettura e memorizzazione OHLCV | Intervallo giornaliero e nuova raccolta da pianificare in base alla quota e alle sedute mancanti. [Raccolta e recupero](contratti-watchlist-prezzi.md#raccolta-e-recupero) |
| `users` → `portfolio`, `orders`, `market-data` | Cancellazione a cascata | `DELETE` interni ripetibili e conferme salvate. Il client può riprendere la cancellazione con un nuovo `DELETE`. [Contratto di cancellazione](contratti-cancellazione.md) |

## Dove serve ragionare sull'idempotenza

Una lettura senza effetti è normalmente ripetibile; una scrittura può non esserlo. **Ripetere la stessa richiesta di acquisto non deve acquistare due volte.** Distinguere:

- **Identificativo della richiesta remota:** aiuta a correlare messaggi, log e risposte di una chiamata; da solo non definisce necessariamente l'identità dell'ordine lungo tutto il percorso.
- L'**identità dell'ordine** è un UUID generato dal client e riutilizzato fino a `portfolio`. Il riuso per un ordine con dati diversi produce un conflitto. [Decisione sull'identità](../decisioni/ordini.md)
- **Esito conservato:** definire se una richiesta duplicata restituisce l'esito già deciso, segnala che è ancora in corso o viene rifiutata; chiarire anche il caso della stessa identità con contenuto diverso.
- `portfolio` salva **esito e aggiornamento del portafoglio nella stessa transazione** e restituisce l'esito registrato se la stessa chiamata viene ripetuta. [Decisioni sugli ordini](../decisioni/ordini.md)

Un **timeout non dimostra che l'operazione non sia stata eseguita**: può essersi persa soltanto la risposta. Un retry senza riconoscimento dei duplicati può ripetere l'effetto. La semantica in caso di guasto va descritta con onestà; il PDF garantisce esplicitamente gli invarianti in assenza di guasti, anche con richieste concorrenti e ripetute.

Le semantiche *at-least-once* e *at-most-once* studiate a lezione descrivono come retry e filtro dei duplicati cambiano le esecuzioni possibili. Se non arriva una risposta, **nessuna delle due prova automaticamente l'assenza di effetti**. Il gruppo deve indicare quale semantica intende offrire per ciascuna operazione e come la verifica; non promettere un “exactly once” globale solo perché una chiamata è gRPC o usa una chiave.

## Alternative da presentare al gruppo

Queste sono famiglie di soluzioni da confrontare caso per caso, non decisioni prese:

| Possibilità | Vantaggio | Costo o limite da valutare |
| --- | --- | --- |
| Nessun retry automatico dopo esito incerto | Flusso semplice e nessuna ripetizione automatica dell'effetto. | Il client deve poter consultare lo stato e gestire l'incertezza. |
| Retry con identità stabile e riconoscimento dei duplicati | Può recuperare da risposta persa senza applicare due volte la stessa operazione. | Occorre definire persistenza, concorrenza, durata e risposta ai duplicati. |
| Operazione costruita per essere ripetibile | Può semplificare i retry di quella specifica chiamata. | Non tutte le modifiche al portafoglio sono naturalmente ripetibili; serve dimostrarlo. |

Valutare separatamente la richiesta **client → servizio ordini** e la chiamata **servizio ordini → servizio portafoglio**: proteggere solo una delle due non dimostra l'applicazione al massimo una volta per ordine lungo tutto il percorso.

## Scenari da spiegare e poi provare

1. Il client invia due volte lo stesso ordine; confrontare le risposte e lo stato finale.
2. Il portafoglio applica l'ordine, ma la risposta gRPC non arriva: che cosa osserva `orders` e quale azione è ammessa?
3. Due acquisti concorrenti contendono lo stesso cash; due vendite la stessa quantità.
4. `orders` si riavvia dopo l'effetto in `portfolio` e prima di registrare l'esito. Verificare il [recupero automatico](contratti-ordini.md#recupero-al-riavvio) e un solo aggiornamento del portafoglio.
5. La fonte esterna fallisce. Verificare che l'ordine attenda la seduta attesa, anche con una chiusura precedente in archivio.
6. Si perdono entrambe le risposte della preparazione. Verificare `FAILED` e saldo invariato.

Per ogni scenario annotare lo stato esposto al client, l'impatto sugli invarianti e il risultato della prova.
