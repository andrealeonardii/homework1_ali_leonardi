# Servizi e responsabilità

**Stato:** Da discutere. Nessuna scomposizione è approvata.

**Vincolo:** il progetto è a microservizi. Il PDF propone `users`, `market-data`, `portfolio` e `orders`, ma consente di unire o aggiungere servizi motivando la scelta nella relazione. La chiamata che applica l'ordine deve usare gRPC.

**Questioni del gruppo:** quanti servizi realizzare; quali responsabilità e dati appartengono a ciascuno; quali dipendenze sono ammesse tra servizi; quali confini rendono chiari failure e concorrenza senza complicare inutilmente il backend.

**Prossimo passo:** l'AI presenti alternative con pro e contro. Registrare qui la scelta con il [modello](modello.md) prima di creare i servizi.
