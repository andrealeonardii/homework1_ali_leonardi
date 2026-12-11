# Homework 1 · Paper Trading

**Sistemi Distribuiti e Big Data · a.a. 2026/27**\
Nicola Alì · matricola 1000001754 · laincl00l12a028h@studium.unict.it\
Andrea Leonardi · matricola 1000034984 · lnrndr03p08c351y@studium.unict.it

## 1. Architettura e scelte progettuali

Il sistema simula acquisti e vendite di titoli USA con **10.000 USD virtuali**. Per i titoli seguiti espone apertura, massimo, minimo, chiusura e volume giornalieri (OHLCV), oltre alla media delle chiusure. Ogni ordine ha un esito consultabile.

![Quattro servizi, quattro database dedicati, client e fonte esterna](docs/diagrammi/relazione/architettura.svg)

*Figura 1. Le frecce indicano chi avvia la richiesta. Le figure 3 e 4 mostrano apertura e cancellazione.*

| Modulo e porta | Che cosa fa | Chiamate principali |
| --- | --- | --- |
| **`users`** · 8001 | Gestisce registrazione, sessioni e cancellazione. | Apre il conto con `PUT /portfolios/{user_id}`. Invia `DELETE` a `portfolio`, `orders` e `market-data`, in quest’ordine. |
| **`portfolio`** · 8002 | Tiene saldo e quantità. Applica gli ordini. | All’apertura chiama `GET /users/{user_id}`. Riceve `PrepareOrder` e `ApplyOrder` via gRPC. |
| **`orders`** · 8003 | Registra acquisti, vendite ed esiti con prezzo e data. | Verifica l’utente su `users`. Per vendere legge `GET /portfolios/{user_id}`. Su `market-data` usa `GET /quotes/{symbol}/latest?for_order=true`. Chiama `portfolio` via gRPC. |
| **`market-data`** · 8004 | Gestisce watchlist, quotazioni, storico e medie. | Verifica l’utente su `users` per leggere la watchlist o aggiungere un titolo. Chiama Twelve Data con `GET /time_series` via HTTPS. |
| **Demo web** · 8080 | Mostra portafoglio, titoli e ordini. Calcola carico fiscale, controvalore e P/L%. | Il server locale verifica la sessione e inoltra le richieste HTTP ai quattro servizi. |

| Scelta | Motivazione |
| --- | --- |
| **Quattro servizi, responsabilità distinte** | Ogni dato ha un responsabile preciso. La gestione del saldo e delle azioni è concentrata in `portfolio`. |
| **Un PostgreSQL per servizio** | Le reti isolano l’accesso e i volumi conservano i dati ai riavvii. Un guasto a un’istanza lascia gli altri database disponibili. |
| **Chiamate dirette** | Il flusso può concludersi nella stessa richiesta. Le operazioni sospese ripartono dallo stato salvato. |

**Tecnologia e avvio.** FastAPI espone le API HTTP in Python. SQLAlchemy accede a PostgreSQL per le transazioni. Docker Compose avvia servizi e database. Le API HTTP sono accessibili in locale e gRPC sulla rete interna. L’identificativo dell’ordine collega esiti e log. [Avvio e API](README.md#avvio)

**Alternative considerate.** Unire utenti e portafoglio ridurrebbe le chiamate durante la registrazione. Separarli assegna il saldo a un servizio dedicato. Un solo PostgreSQL richiederebbe meno container. Quattro istanze consentono riavvii separati. Una coda permetterebbe di accettare gli ordini per elaborarli in seguito. Le chiamate dirette possono restituire l’esito nella stessa richiesta quando prezzo e servizi sono disponibili.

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

**Raccolta giornaliera.** `market-data` avvia un ciclo alle **00:15 di New York nei giorni di borsa**, dopo la pubblicazione della chiusura precedente. Sabato, domenica e festivi si aspetta la riapertura. Il ciclo di lunedì, per esempio, recupera la chiusura del venerdì. La raccolta condivisa rende prevedibili i consumi perché watchlist e ordini usano le quotazioni salvate.

**Chiamate e crediti.** Il collettore effettua di norma **una richiesta a Twelve Data per titolo distinto da aggiornare**, pari a un credito anche se scarica più sedute. Con i limiti impostati per il piano Basic, **8 crediti al minuto e 800 al giorno**, 10 titoli richiedono 10 crediti distribuiti su almeno due minuti. Raggiunto un limite, le richieste rimanenti vengono rinviate.

**Storico e recupero.** Per un titolo nuovo si cercano le sedute degli **ultimi 30 giorni di calendario**. Il database conserva una riga per titolo e seduta, condivisa fra gli utenti. Di norma si aggiunge una sola chiusura. Se la raccolta fallisce o salta un giorno, al ciclo successivo si riparte dalla prima seduta mancante e si possono recuperare più chiusure nella stessa chiamata. Se la prima ricerca accerta che il titolo è privo di dati, il sistema lo esclude dalle raccolte successive.

**Cosa vede il client.** Quando manca la chiusura attesa per un titolo già quotato, la watchlist indica **Richiesta fallita** e mostra la **Chiusura precedente** con la sua data. L’ordine resta **In attesa della quotazione** (`PENDING`) e il client vede la seduta attesa. Alla ripresa il sistema elabora automaticamente l’ordine con la chiusura prevista per il ciclo di recupero, purché sia successiva all’invio. Un ordine su un titolo ancora senza prezzi viene rifiutato (`NO_PRICE`).

**Esempio di acquisto.** Un acquisto inserito mercoledì prima della chiusura attende quella di mercoledì, raccolta normalmente giovedì alle 00:15, anche se nel database c’è già quella di martedì. Quando arriva la chiusura utile, il sistema controlla i fondi prima di eseguire l’acquisto. Dopo la chiusura di mercoledì si aspetta almeno quella di giovedì. Sabato si aspetta almeno quella di lunedì, raccolta normalmente martedì.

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
