# Infrastruttura e scalabilità

**Stato:** Da discutere. Nessuna topologia di container, rete o volume è approvata.

**Vincolo del PDF:** l'applicazione a microservizi deve essere containerizzata con Docker e fornire un file Docker Compose; usare immagini, volumi e, dove previsti, reti. Deployment, scalabilità e igiene dei microservizi sono aspetti da discutere nella relazione.

**Spunti dalle spiegazioni orali:** è stato mostrato un container per servizio; una sola istanza in esecuzione per servizio basta per la consegna. Il codice dovrebbe comunque poter essere replicato senza conflitti o dati divergenti. Un servizio con stato richiede una spiegazione di come scala. Sono elementi per il confronto, non un'approvazione della topologia del gruppo.

**Materiale per il confronto:** l'[esempio Compose del corso](../riferimenti/esempi-docenti.md) illustra immagini, reti, volumi, health check e database distinti. Il gruppo decide quali elementi adottare e perché.

**Questioni del gruppo:** confine tra immagini e container; numero di istanze iniziali; volumi e dati persistenti dopo riavvio; reti e porte esposte; configurazione tramite variabili d'ambiente; log e identificativi di richiesta; dove risiede lo stato se un servizio viene replicato; come verificare che due istanze non divergano. Motivare anche perché i servizi possono o non possono essere scalati indipendentemente.

**Prossimo passo:** presentare alternative con pro e contro, decidere esplicitamente la topologia e registrarla con il [modello](modello.md) prima di creare il Compose.
