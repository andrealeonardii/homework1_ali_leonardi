# Homework 1 DSBD 2026/27 — regole del progetto

## Fonte e ambito

- La consegna ufficiale è `docs/hw-01-dsbd2026.pdf`. Prima di cambiare requisiti o scadenze, rileggere il PDF: questo file è solo una guida operativa.
- Il progetto simula il trading di titoli con capitale virtuale. Non collegare broker né denaro reale.
- Realizzare un'applicazione a microservizi avviabile con Docker Compose. Il linguaggio, i framework, i database e la fonte esterna dei prezzi sono decisioni del gruppo: documentarle prima di vincolare il codice a una scelta.

## Requisiti da preservare

- Registrazione e cancellazione degli utenti; watchlist; raccolta giornaliera dei dati OHLCV; recupero di uno storico recente quando un titolo viene seguito; portafoglio con capitale iniziale simulato di 10.000 USD; ordini di acquisto e vendita con esito consultabile.
- La chiamata con cui `orders` chiede a `portfolio` di applicare un ordine usa gRPC. Le altre comunicazioni possono essere scelte e motivate dal gruppo.
- In assenza di guasti, anche con richieste concorrenti e ripetute: saldo e quantità non diventano negativi; ogni ordine modifica il portafoglio al massimo una volta; il cash corrisponde al capitale iniziale meno gli acquisti eseguiti più le vendite eseguite.
- Rifiutare un ordine se mancano cash, quantità posseduta o un prezzo disponibile. Conservare l'esito, il prezzo e la data usati per l'esecuzione.
- Prevedere timeout, retry e fallimenti nelle chiamate remote e nella raccolta dei prezzi. Rendere visibile al client la data del prezzo, anche quando l'aggiornamento giornaliero non riesce.

## Metodo di lavoro

- Concordare le scelte ancora aperte in `docs/decisioni.md` prima di implementarle: suddivisione dei servizi, tecnologie, database, fonte dei prezzi, gestione della cancellazione dell'utente e semantica degli errori.
- Preferire incrementi piccoli, avviabili e verificabili. Aggiungere test utili per concorrenza, idempotenza e invarianti del portafoglio quando si implementano quelle parti.
- Tenere `README.md` sufficiente per avvio, configurazione, API e prove con curl o script. La GUI non è richiesta dalla consegna.
- Preparare una relazione di massimo 3 pagine in PDF o `REPORT.md`, con architettura, chiamate remote e idempotenza, concorrenza, fonte dei prezzi e motivazioni delle scelte. Le figure di supporto non contano nelle 3 pagine.
- La consegna finale richiede codice e Compose in un repository GitHub, relazione e README nello stesso repository al tag `hw1`. Non creare il tag o inviare la consegna finché il gruppo non ha verificato il progetto.
