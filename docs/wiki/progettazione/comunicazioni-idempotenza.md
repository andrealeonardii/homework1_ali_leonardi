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
| Client → gestione ordini | Creazione e consultazione dell'esito | Da discutere |
| Gestione ordini → dati di mercato | Lettura del prezzo e della sua data | Da discutere |
| `orders` → `portfolio` | Applicazione dell'ordine via gRPC, vincolo del PDF | Da discutere la semantica, non il protocollo |
| Raccolta prezzi → fonte esterna | Lettura e memorizzazione OHLCV | Da discutere |

## Dove serve ragionare sull'idempotenza

Una lettura senza effetti è normalmente ripetibile; una scrittura può non esserlo. **Ripetere la stessa richiesta di acquisto non deve acquistare due volte.** Distinguere:

- **Identificativo della richiesta remota:** aiuta a correlare messaggi, log e risposte di una chiamata; da solo non definisce necessariamente l'identità dell'ordine lungo tutto il percorso.
- **Identità dell'operazione/ordine:** deve restare riconoscibile attraverso tentativi ripetuti della stessa operazione. Il gruppo decide chi la assegna, il suo ambito e quanto a lungo conservarla.
- **Esito conservato:** definire se una richiesta duplicata restituisce l'esito già deciso, segnala che è ancora in corso o viene rifiutata; chiarire anche il caso della stessa identità con contenuto diverso.
- **Effetto e registrazione:** discutere come evitare che il controllo dei duplicati e la modifica del portafoglio si separino in presenza di concorrenza o crash.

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
4. Il servizio si riavvia tra effetto e risposta; quale stato persiste e quale esito può comunicare?
5. La lettura del prezzo o la fonte esterna fallisce; nessun prezzo disponibile oppure ultimo prezzo datato.

Per ogni scenario annotare **esito certo, rifiuto o esito incerto**, impatto sugli invarianti, risposta del client e prova prevista. Usare il risultato per motivare il diagramma delle interazioni e la sezione su chiamate remote, idempotenza e concorrenza nella relazione.
