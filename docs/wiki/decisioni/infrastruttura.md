# Infrastruttura e scalabilità

**Topologia Docker Compose approvata il 28 novembre 2026**

**Vincolo del PDF:** l'applicazione a microservizi deve essere containerizzata con Docker e fornire un file Docker Compose; usare immagini, volumi e, dove previsti, reti. Deployment, scalabilità e igiene dei microservizi sono aspetti da discutere nella relazione.

**Spunti dalle spiegazioni orali:** è stato mostrato un container per servizio; una sola istanza in esecuzione per servizio basta per la consegna. Il codice dovrebbe comunque poter essere replicato senza conflitti o dati divergenti. Un servizio con stato richiede una spiegazione di come scala. Sono elementi per il confronto, non un'approvazione della topologia del gruppo.

**Materiale per il confronto:** l'[esempio Compose del corso](../riferimenti/esempi-docenti.md) illustra immagini, reti, volumi, health check e database distinti. Il gruppo decide quali elementi adottare e perché.

## Alternative discusse

| Alternativa | Vantaggio | Costo |
| --- | --- | --- |
| Una sola istanza PostgreSQL con quattro database | Meno container e configurazione. | Un guasto dell'istanza coinvolge i database di tutti i servizi. |
| Quattro istanze PostgreSQL, una per servizio | Il database di ogni servizio si può riavviare o manutenere separatamente. | Quattro container database con configurazione, volumi e health check propri. |

## Scelta del gruppo

Un membro del gruppo ha confermato in conversazione il 28 novembre 2026 **quattro istanze PostgreSQL separate**. Compose avvia un container per microservizio e un container PostgreSQL dedicato a ciascuno, per un totale di otto. Ogni database usa un volume persistente, credenziali proprie e un health check.

Il gruppo ha scelto di isolare i guasti dei database a fronte della configurazione aggiuntiva. Un servizio può continuare a dipendere da un altro tramite le chiamate applicative anche con database isolati.

## Conseguenze e verifica

Avviare lo stack con Compose, verificare che ogni servizio attenda il proprio database e provare il riavvio di un database con verifica dei dati nel volume. Documentare quali chiamate applicative risentono del guasto di quel database. [Ordine di avvio in Docker Compose](https://docs.docker.com/compose/how-tos/startup-order/)
