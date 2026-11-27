# Comunicazioni e fallimenti

**Stato:** Da discutere. Il solo protocollo già fissato è gRPC da `orders` a `portfolio` per applicare l'ordine.

**Vincolo:** il PDF lascia a scelta del gruppo le altre chiamate. La comunicazione diretta e sincrona è ammessa, non prescritta. La relazione deve discutere chiamate remote, idempotenza e, se applicabili, timeout, retry e semantica dei fallimenti.

**Indicazione orale da valutare:** la [trascrizione](../riferimenti/trascrizione-presentazione.md) usa chiamate sincrone come esempio per questa fase e non prevede Kafka nell'esempio. Non sostituisce la libertà di scelta prevista dal PDF per le altre chiamate.

**Questioni del gruppo:** protocolli e direzione di ogni chiamata; come distinguere esito certo, rifiuto e esito incerto; quando ritentare; identificativi di richiesta, log e osservabilità; come informare il client di un prezzo non aggiornato.

**Prossimo passo:** confrontare opzioni e pro/contro con il gruppo e registrare la motivazione tramite il [modello](modello.md) prima di stabilire contratti e chiamate.
