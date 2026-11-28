# Homework 1 DSBD 2026/27 — regole del progetto

## Fonte e ambito

- La consegna ufficiale è `docs/hw-01-dsbd2026.pdf`. Prima di cambiare requisiti o scadenze, rileggere il PDF: questo file è solo una guida operativa.
- Distingui sempre i vincoli scritti nella consegna, i suggerimenti dei docenti e le preferenze del gruppo. Se c'è una divergenza, prevale il PDF ufficiale; segnala il conflitto al gruppo prima di procedere.
- Il progetto simula il trading di titoli con capitale virtuale. Non collegare broker né denaro reale.
- Realizzare un'applicazione a microservizi avviabile con Docker Compose. Linguaggio, framework, database e fonte esterna dei prezzi sono decisioni del gruppo: documentarle prima di vincolare il codice a una scelta.

## Requisiti da preservare

- Registrazione e cancellazione degli utenti; watchlist; raccolta giornaliera dei dati OHLCV; recupero di uno storico recente quando un titolo viene seguito; portafoglio con capitale iniziale simulato di 10.000 USD; ordini di acquisto e vendita con esito consultabile.
- La chiamata con cui `orders` chiede a `portfolio` di applicare un ordine usa gRPC. Le altre comunicazioni possono essere scelte e motivate dal gruppo.
- In assenza di guasti, anche con richieste concorrenti e ripetute: saldo e quantità non diventano negativi; ogni ordine modifica il portafoglio al massimo una volta; il cash corrisponde al capitale iniziale meno gli acquisti eseguiti più le vendite eseguite.
- Rifiutare un ordine se mancano cash, quantità posseduta o un prezzo disponibile. Conservare l'esito, il prezzo e la data usati per l'esecuzione.
- Gestire e discutere i fallimenti nelle chiamate remote e nella raccolta dei prezzi. Timeout, retry e semantica dei fallimenti sono scelte da motivare, non meccanismi da aggiungere automaticamente. Rendere visibile al client la data del prezzo, anche quando l'aggiornamento giornaliero non riesce.

## Controllo delle decisioni architetturali

- **Il gruppo decide.** Non scegliere autonomamente confini e responsabilità dei microservizi, protocolli e modalità di comunicazione (oltre al gRPC obbligatorio), chiamate sincrone o asincrone, database e proprietà dei dati, infrastruttura/Compose, tecnologie, fonte dei prezzi, politiche di concorrenza e idempotenza, cancellazione utente o semantica dei fallimenti.
- Prima di una scelta aperta, presentare al gruppo le alternative realistiche con pro, contro e conseguenze per la consegna e la relazione. Attendere una decisione esplicita. Non interpretare il silenzio, il suggerimento nel PDF o una proposta dell'AI come approvazione.
- Registrare la decisione, le alternative scartate, la motivazione e chi/quando l'ha approvata nella pagina pertinente di `docs/wiki/decisioni/`; aggiornare l'indice `docs/decisioni.md`. Se la decisione cambia, preservare la storia nella stessa pagina.
- Un agente può leggere, verificare vincoli, preparare proposte e implementare dettagli locali semplici che non impegnano una scelta strutturale già aperta. Se un dettaglio altera contratti, deployment o responsabilità tra servizi, tornare al gruppo.
- Un eventuale frontend è facoltativo: l'AI può progettarne l'interfaccia in autonomia, purché non introduca decisioni architetturali implicite e non distolga dai requisiti valutati.

## Semplicità del codice

- Il focus della materia è l'architettura dei sistemi distribuiti. Preferire il modello di dominio e il backend più semplici che soddisfino la consegna, leggibili da tutti i membri del gruppo.
- Framework, librerie e pattern sono ammessi e possono dare valore all'architettura. Non esiste un elenco di tecnologie vietate o approvate in anticipo: quando una scelta incide sull'architettura, proporla al gruppo con pro e contro e registrare la decisione. Mantenere il codice comprensibile. Non aggiungere funzionalità di sicurezza non richieste (per esempio login, autorizzazioni o ruoli) come obiettivo autonomo; non compromettere però correttezza degli invarianti o gestione delle credenziali della fonte esterna.
- Il codice deve rendere riconoscibili chiamate remote, gestione dei fallimenti, idempotenza, concorrenza e motivazioni delle scelte. Una semplificazione non può violare i vincoli del PDF.

## Metodo di lavoro

- Partire dall'indice `docs/wiki/README.md` e leggere solo le pagine pertinenti. Il registro `docs/decisioni.md` indica le scelte ancora aperte. Le regole per gli agenti sono spiegate anche in `docs/wiki/lavoro-agenti.md` per gli strumenti che non leggono automaticamente `AGENTS.md`.
- Concordare e registrare le scelte aperte prima di implementarle.
- In fase di progettazione dare priorità a comunicazioni, semantica delle chiamate e idempotenza: usare `docs/wiki/progettazione/comunicazioni-idempotenza.md` per esaminare ogni interazione e i casi di risposta persa, retry, duplicato e concorrenza. Il gruppo approva i meccanismi prima del codice; non dedurli dagli esempi dei docenti.
- Preferire incrementi piccoli, avviabili e verificabili. Aggiungere test utili per concorrenza, idempotenza e invarianti del portafoglio quando si implementano quelle parti.
- Tenere `README.md` sufficiente per avvio, configurazione, API e prove con curl o script. La GUI non è richiesta dalla consegna.
- Preparare una relazione di massimo 3 pagine in PDF o `REPORT.md`, con architettura, chiamate remote e idempotenza, concorrenza, fonte dei prezzi e motivazioni delle scelte. Le figure di supporto non contano nelle 3 pagine.
- La consegna finale richiede codice e Compose in un repository GitHub, relazione e README nello stesso repository al tag `hw1`. Non creare il tag o inviare la consegna finché il gruppo non ha verificato il progetto.
