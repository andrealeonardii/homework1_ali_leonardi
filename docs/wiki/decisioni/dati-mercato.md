# Dati di mercato e fonte esterna

**Stato:** Da discutere. Nessuna fonte esterna o strategia di raccolta è approvata.

**Vincolo:** raccogliere e memorizzare OHLCV giornaliero dei simboli seguiti, recuperare uno storico recente quando un titolo viene seguito e rendere riconoscibile al client la data del prezzo. La relazione deve motivare frequenza, numero di chiamate rispetto ai limiti della fonte e comportamento dopo una raccolta fallita o saltata. Twelve Data, `yfinance` e 30 giorni sono suggerimenti/esempi del PDF.

**Spunto dalle spiegazioni orali:** i provider possono imporre limiti di chiamata e rispondere, per esempio, con HTTP 429. Stimare il numero di richieste per raccolta e recupero dello storico, e decidere come gestire una raccolta fallita senza nascondere al client la data dell'ultimo prezzo. Per i campi OHLCV resta vincolante il PDF.

**Questioni del gruppo:** fonte e limiti; frequenza e ora della raccolta; cache e deduplicazione; recupero dello storico; prezzo utilizzabile se manca l'aggiornamento; stato mostrato al client.

**Prossimo passo:** confronto di alternative con pro e contro, approvazione esplicita e registrazione con il [modello](modello.md) prima di integrare una fonte.
