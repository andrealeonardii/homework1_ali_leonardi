# Esempi di codice e lezioni utili

Questi materiali aiutano a progettare e provare l'homework. Sono **esempi didattici**, non requisiti né scelte approvate dal gruppo. Il [PDF della consegna](../../hw-01-dsbd2026.pdf) resta la fonte dei vincoli. Il repository esterno è collegato al commit `1778926`, esaminato il 28 novembre 2026, così i riferimenti rimangono stabili.

## Repository di esempi segnalato dal gruppo

| Esempio | Cosa osservare | Limite per l'homework |
| --- | --- | --- |
| [`ticket-office`](https://github.com/maczg/dsdb-examples-unict/tree/1778926405ff5b2303ed8cb25afe424a550e2f63/examples/ticket-office) | Due servizi FastAPI, SQLAlchemy e chiamata tra servizi: base semplice per capire i confini. | I servizi e il database SQLite dell'esempio non sono una scelta già approvata per il nostro progetto. |
| [`ticket-office-extended`](https://github.com/maczg/dsdb-examples-unict/tree/1778926405ff5b2303ed8cb25afe424a550e2f63/examples/ticket-office-extended) | [Timeout e retry](https://github.com/maczg/dsdb-examples-unict/blob/1778926405ff5b2303ed8cb25afe424a550e2f63/examples/ticket-office-extended/booking/app/catalogue.py), [chiave di idempotenza e vincolo univoco](https://github.com/maczg/dsdb-examples-unict/blob/1778926405ff5b2303ed8cb25afe424a550e2f63/examples/ticket-office-extended/booking/app/main.py), [client che ritenta dopo una risposta persa](https://github.com/maczg/dsdb-examples-unict/blob/1778926405ff5b2303ed8cb25afe424a550e2f63/examples/ticket-office-extended/clients/retry_post.py). | Una prenotazione in un solo database non risolve da sola l'applicazione distribuita di un ordine al portafoglio via gRPC, né prova tutti gli invarianti sotto concorrenza. Valutare e motivare timeout, retry e transazioni propri. |
| [`ticket-office-docker`](https://github.com/maczg/dsdb-examples-unict/tree/1778926405ff5b2303ed8cb25afe424a550e2f63/examples/ticket-office-docker) | [Compose](https://github.com/maczg/dsdb-examples-unict/blob/1778926405ff5b2303ed8cb25afe424a550e2f63/examples/ticket-office-docker/compose.yaml) con Dockerfile per servizio, PostgreSQL separati, reti, volumi, health check e configurazione d'ambiente. | È una topologia da confrontare, non da copiare automaticamente. Non contiene la chiamata gRPC richiesta dall'homework. |

Il [README del repository](https://github.com/maczg/dsdb-examples-unict/blob/1778926405ff5b2303ed8cb25afe424a550e2f63/README.md) definisce il codice dimostrativo e non pronto per la produzione. È pubblicato con licenza MIT; qui si collegano gli esempi senza copiarli nel progetto.

## Materiale locale del corso sul server

I percorsi seguenti sono relativi alla cartella della materia `DISTRIBUTED SYSTEMS AND BIG DATA/`, **fuori** da questo repository. Sono riferimenti per chi ha accesso alla wiki e ai documenti del corso sul server.

| Percorso | Utilità e cautela |
| --- | --- |
| `wiki/capitoli/18-comunicazione-diretta-rpc.md` | Lezione Morana 2026/27: richiesta/risposta, timeout, retry, risposta persa, duplicati, semantiche *at-most-once* e *at-least-once*, IDL e gRPC. Un timeout non prova che l'operazione non sia stata eseguita. |
| `documents/gRPC_PythonExamples/gRPC-Synch-Login-2526/` | Esempio precedente di `.proto`, stub, client e server gRPC. La logica di login e lo stato in memoria non sono requisiti dell'homework. |
| `documents/gRPC_PythonExamples/gRPC-AsyncEcho-2526/` | Esempio di client `grpc.aio`; un client Python `async` può comunque effettuare una RPC richiesta/risposta. Non implica l'uso di code o Kafka. |
| `wiki/lezioni/22-20261111-103138-dsbd-kafka-aa202627-e7034b.md` e `documents/Kafka_examples2025/examples2025/` | Lezioni ed esempi su topic, producer, consumer, gruppi e offset. Materiale per valutare una eventuale comunicazione a messaggi; Kafka non è imposto e non sostituisce la chiamata gRPC `orders` → `portfolio`. |

## Uso nel progetto

Prima di riutilizzare un'idea, indicare **quale problema del nostro homework risolve**, quali garanzie offre davvero e cosa rimane scoperto. Registrare pro, contro e approvazione nelle [pagine di decisione](../decisioni/README.md). Non assumere che le librerie, i protocolli, i numeri di retry o i confini dei servizi degli esempi siano già scelti dal gruppo.
