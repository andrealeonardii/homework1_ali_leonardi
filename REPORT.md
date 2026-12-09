# Homework 1 · Paper Trading

**Sistemi Distribuiti e Big Data · a.a. 2026/27**\
Andrea Leonardi · Nicola Alì · 9 dicembre 2026

## 1. Architettura e scelte progettuali

La piattaforma simula acquisti e vendite di titoli USA con **10.000 USD virtuali** e prezzi di chiusura giornalieri. Per i titoli seguiti, l’utente può consultare apertura, massimo, minimo, chiusura e volume di ogni giornata di borsa (dati OHLCV), oltre alla media delle chiusure. Ogni ordine ha un esito consultabile.

![Quattro servizi, quattro database dedicati, client e fonte esterna](docs/diagrammi/relazione/architettura.svg)

*Figura 1. Chiamate principali e proprietà dei dati. Le frecce indicano chi avvia la richiesta. I flussi del ciclo di vita dell’utente sono nella figura 3 e nella figura 4.*

| Scelta | Motivazione |
| --- | --- |
| **Quattro servizi, responsabilità distinte** | `users` gestisce gli utenti, `orders` registra le richieste e gli esiti, `market-data` gestisce i titoli seguiti e i prezzi. Solo `portfolio` modifica saldo e azioni possedute. Ogni modifica ha così un responsabile preciso. |
| **Un PostgreSQL per servizio** | Ogni servizio accede al proprio database su una rete dedicata. I volumi conservano i dati ai riavvii e un guasto a un’istanza lascia gli altri database disponibili. |
| **Chiamate dirette** | I servizi scambiano dati con HTTP/JSON e usano gRPC per invocare le operazioni di preparazione e applicazione sul portafoglio. Le operazioni sospese ripartono dallo stato registrato nel database. |

**Tecnologia e avvio.** Python e FastAPI espongono le interfacce HTTP. SQLAlchemy collega i servizi a PostgreSQL, che permette di salvare più modifiche come un’unica operazione. Docker Compose avvia i quattro servizi e i quattro database. Le API HTTP sono raggiungibili dalla macchina locale e le chiamate gRPC viaggiano nella rete Compose. L’identificativo dell’ordine collega il registro degli esiti ai log. [Avvio e API](README.md#avvio)

<!-- pagebreak -->

## 2. Chiamate remote e idempotenza

Il client genera per ogni ordine un **identificativo univoco (UUID)**. Se deve reinviare la stessa richiesta, riusa l’identificativo affinché il sistema riconosca l’ordine. `orders` verifica l’utente e, per una vendita, controlla che possieda già le azioni. Poi chiede a `market-data` la chiusura utilizzabile. Quando la trova, salva **prezzo e data** e li riusa in tutti i tentativi verso `portfolio`.

![Sequenza di un ordine con preparazione gRPC e decisione persistente prima della conferma](docs/diagrammi/relazione/ordine.svg)

*Figura 2. Percorso con quotazione disponibile. Saldo, posizioni ed esito locale vengono aggiornati nella stessa transazione di `portfolio`.*

| Se si interrompe | Comportamento del sistema |
| --- | --- |
| **Preparazione gRPC** | `PrepareOrder` salva i dati senza spostare denaro o azioni. `orders` riprova al massimo una volta. Se entrambi i tentativi restano senza risposta, l’ordine è fallito (`FAILED`) e il portafoglio ha avuto zero movimenti. |
| **Conferma gRPC** | `orders` salva la decisione di applicare l’ordine (`COMMITTING`) prima di inviare `ApplyOrder`. Se si perde la risposta, ripete la conferma anche dopo un riavvio. `portfolio` riconosce l’identificativo e restituisce l’esito già registrato se aveva completato l’operazione. |
| **Servizio indisponibile o attesa del database** | `orders` usa un limite complessivo di **5 s** e un timeout remoto di **1 s** per chiamata. Anche una query bloccata usa il tempo residuo. Se scade, l’operazione SQL in corso viene annullata e il client riceve `503`, come quando un servizio HTTP è indisponibile. |

Il reinvio con lo stesso identificativo e gli stessi dati è **idempotente**. Il saldo e le azioni cambiano al massimo una volta. Dati diversi con lo stesso identificativo producono un conflitto (`409`). Il client può anche consultare lo stato con `GET /orders/{id}`. Una singola chiamata di applicazione avrebbe risparmiato un passaggio, ma con una risposta persa sarebbe rimasto il dubbio sull’addebito. I due passi distinguono il fallimento della preparazione dalla ripresa della conferma.

<!-- pagebreak -->

## 3. Concorrenza e invarianti

**Ordini concorrenti.** `orders` prepara una sola richiesta alla volta per lo stesso identificativo. Se due ordini competono per lo stesso saldo, `portfolio` blocca la riga del portafoglio mentre verifica le disponibilità, aggiorna saldo e azioni e salva l’esito. L’altro ordine aspetta e legge il saldo aggiornato. Con 10.000 USD e due acquisti da 6.000 USD, chi ottiene il blocco per primo lascia 4.000 USD e l’altro viene rifiutato. Lo stesso controllo vale per due vendite che si contendono un’unica azione.

**Invarianti.** Saldo e quantità restano non negativi. L’esito salvato per identificativo consente una sola applicazione per ordine. Il saldo è sempre pari a **10.000 USD meno il costo degli acquisti eseguiti più l’incasso delle vendite eseguite**.

**Raccolte concorrenti.** Prima di chiedere i dati di un titolo, il collettore prende nel database un blocco associato al simbolo. Se un altro processo sta già raccogliendo quel titolo, salta il tentativo.

**Cancellazione del profilo.** `users` segna il profilo in cancellazione (`DELETING`). Da quel momento, il controllo dell’utente rifiuta nuovi ordini e aggiunte alla lista dei titoli seguiti. Poi `users` fa eliminare portafoglio, ordini e lista dei titoli, in quest’ordine, e registra ogni conferma. Ogni servizio salva insieme alla rimozione un segnale che impedisce a una richiesta tardiva di ricreare i dati. Se una chiamata fallisce, le rimozioni già fatte restano valide e il client riceve `202` (cancellazione in corso). Con **Riprendi cancellazione** si riparte dal primo passo senza conferma. Dopo tutti e tre i passi vengono rimossi profilo e sessioni.

## 4. Fonte esterna e raccolta

**Raccolta giornaliera.** `market-data` avvia **un ciclo al giorno alle 00:15 di New York**, nei giorni di borsa, per scaricare da Twelve Data la chiusura della seduta precedente. Sabato, domenica e festivi si aspetta la riapertura. Per esempio, il ciclo di lunedì recupera la chiusura del venerdì. Gli ordini leggono i dati dal nostro database.

**Come cresce lo storico.** Per un titolo nuovo, il primo ciclo cerca le chiusure degli **ultimi 30 giorni di calendario**. Si ottiene una chiusura per giorno di borsa. Il database conserva una riga per titolo e data, condivisa fra gli utenti. Di norma si aggiunge una sola chiusura per titolo. Se manca una seduta, si riparte da quella data e si possono recuperare più chiusure insieme. Le righe esistenti vengono aggiornate senza duplicati. Se Twelve Data conferma che il titolo è privo di dati alla prima ricerca, il sistema smette di richiederlo. Dopo un guasto temporaneo riprova al ciclo successivo.

**Quale prezzo usa un ordine.** Un titolo ancora senza prezzi produce un rifiuto (`NO_PRICE`). Su un titolo già quotato, un nuovo ordine entra normalmente in attesa (`PENDING`), perché può usare solo una chiusura avvenuta dopo il suo invio. Il client può consultare l’ultimo prezzo salvato con la sua data. Alla ripresa l’ordine usa la chiusura attesa nel ciclo corrente, se idonea.

**Esempio di acquisto.** Mercoledì alle 00:15 la raccolta ha salvato la chiusura di martedì. Un acquisto inserito mercoledì prima della chiusura aspetta quella di mercoledì, che normalmente viene raccolta giovedì alle 00:15. Appena la quotazione è disponibile, il sistema controlla il saldo ed esegue l’acquisto se ci sono fondi sufficienti. Un acquisto inserito dopo la chiusura di mercoledì aspetta almeno la chiusura di giovedì. Uno inserito di sabato aspetta almeno quella di lunedì, raccolta normalmente martedì.

<!-- pagebreak -->

## Schemi delle interazioni

### Apertura del portafoglio

![Registrazione HTTP, verifica del profilo e apertura idempotente del portafoglio](docs/diagrammi/relazione/apertura.svg)

*Figura 3. `users` conferma la registrazione con `201` dopo l’apertura. Se il servizio risponde `503`, inviare gli stessi dati riprende la registrazione con lo stesso identificativo utente.*

### Cancellazione a cascata

![Cancellazione con sequenza portafoglio, ordini e watchlist e ripresa dopo un errore](docs/diagrammi/relazione/cancellazione.svg)

*Figura 4. Timeout di 1 s per chiamata HTTP interna. Un `DELETE` ripetuto recupera anche un passo già eseguito con risposta persa. Le sedute OHLCV condivise restano consultabili.*

### Recupero della quotazione dopo un’interruzione

![Recupero di un ordine del giorno 1 nel ciclo del giorno 10 con la chiusura del 9](docs/diagrammi/relazione/recupero-prezzi.svg)

*Figura 5. Se la seduta attesa nel ciclo del giorno 10 è quella del 9, le chiusure fino all’8 completano lo storico e l’ordine attende quella del 9.*
