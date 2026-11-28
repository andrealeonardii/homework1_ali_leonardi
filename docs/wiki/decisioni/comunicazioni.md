# Comunicazioni e fallimenti

**Stato:** Da discutere. Il solo protocollo già fissato è gRPC da `orders` a `portfolio` per applicare l'ordine.

**Vincolo:** il PDF lascia a scelta del gruppo le altre chiamate. La comunicazione diretta e sincrona è ammessa, non prescritta. La relazione deve discutere chiamate remote, idempotenza e, se applicabili, timeout, retry e semantica dei fallimenti.

**Spunto dalle spiegazioni orali:** il flusso sincrono dell'ordine è un esempio semplice per questa fase; Kafka e code non sono necessari per mostrarne i principi. Il PDF lascia comunque al gruppo la scelta delle altre chiamate. Spiegare cosa accade quando una chiamata a cascata fallisce o lascia l'esito incerto.

**Materiale per il confronto:** gli [esempi didattici](../riferimenti/esempi-docenti.md) mostrano timeout, retry, risposta persa e gRPC; il client Echo con `asyncio` non equivale a una comunicazione tramite broker.

**Metodo prima del codice:** compilare con il gruppo la [scheda sulle comunicazioni e sull'idempotenza](../progettazione/comunicazioni-idempotenza.md) per ciascuna interazione, poi registrare qui le scelte approvate e le loro motivazioni.

**Questioni del gruppo:** protocolli e direzione di ogni chiamata; come distinguere esito certo, rifiuto e esito incerto; quando ritentare; identificativi di richiesta, log e osservabilità; come informare il client di un prezzo non aggiornato.

**Prossimo passo:** confrontare opzioni e pro/contro con il gruppo e registrare la motivazione tramite il [modello](modello.md) prima di stabilire contratti e chiamate.
