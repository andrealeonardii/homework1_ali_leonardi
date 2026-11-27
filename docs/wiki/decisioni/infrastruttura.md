# Infrastruttura e scalabilità

**Stato:** Da discutere. Nessuna topologia di container, rete o volume è approvata.

**Vincolo del PDF:** l'applicazione a microservizi deve essere containerizzata con Docker e fornire un file Docker Compose; usare immagini, volumi e, dove previsti, reti. Deployment, scalabilità e igiene dei microservizi sono aspetti da discutere nella relazione.

**Indicazione orale da valutare:** nella [presentazione trascritta](../riferimenti/trascrizione-presentazione.md) il docente mostra un container per servizio e dice che basta una istanza per servizio in esecuzione, pur chiedendo codice capace di essere replicato senza conflitti. Sono elementi per il confronto, non un'approvazione della topologia del gruppo.

**Questioni del gruppo:** confine tra immagini e container; numero di istanze iniziali; volumi e dati persistenti; reti e porte esposte; configurazione tramite variabili d'ambiente; log e identificativi di richiesta; dove risiede lo stato se un servizio viene replicato; come verificare che due istanze non divergano.

**Prossimo passo:** presentare alternative con pro e contro, decidere esplicitamente la topologia e registrarla con il [modello](modello.md) prima di creare il Compose.
