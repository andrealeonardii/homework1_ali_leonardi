# Consegna: vincoli e suggerimenti

Fonte: [Homework 1 — Paper Trading, DSBD 2026/27](../hw-01-dsbd2026.pdf), 3 pagine. Questa è una sintesi operativa: se una formulazione è dubbia, consultare il PDF. Non trasformare gli esempi dei docenti in vincoli senza verificarlo.

## Richiesto dalla consegna

- Applicazione a microservizi per paper trading con prezzi di mercato reali; nessun broker o denaro reale.
- Registrazione e cancellazione di utenti, titoli seguiti, apertura di un portafoglio con 10.000 USD simulati, ordini di acquisto e vendita, esito consultabile.
- Raccolta e memorizzazione dei dati giornalieri OHLCV dei titoli seguiti; una raccolta dopo la chiusura del mercato è sufficiente. All'inizio del seguito di un titolo, recupero anche dello storico recente.
- Ultima chiusura di un simbolo con la sua data e media delle chiusure degli ultimi N giorni, nella proposta di funzionalità del servizio dati di mercato. Se il gruppo modifica la scomposizione, preservare le capacità richieste dall'applicazione e motivare l'adattamento.
- Chiamata gRPC da `orders` a `portfolio` per applicare l'ordine. Il meccanismo delle altre chiamate è a scelta del gruppo.
- Rifiuto di un ordine quando mancano cash, quantità posseduta o un prezzo. Memorizzazione di esito, prezzo e data usati.
- Tre invarianti, in assenza di guasti anche con richieste concorrenti e ripetute: cash e quantità mai negativi; ogni ordine modifica il portafoglio al massimo una volta; cash = capitale iniziale − acquisti eseguiti + vendite eseguite.
- Container Docker con immagini, volumi e, dove previsti, reti; file Docker Compose.
- Relazione PDF o `REPORT.md` di massimo 3 pagine (figure di supporto escluse): architettura e alternative, chiamate remote/idempotenza/fallimenti, concorrenza, fonte esterna e gestione di raccolte fallite o saltate.
- Codice e Compose in un repository GitHub; relazione e README nello stesso repository al tag `hw1`.

## Scelte lasciate al gruppo

- Numero, confini e responsabilità dei servizi: i quattro servizi `users`, `market-data`, `portfolio`, `orders` sono una **proposta** dei docenti.
- Linguaggio, framework e database; fonte esterna dei prezzi; protocolli delle altre chiamate; conseguenze della cancellazione di un utente sul portafoglio.
- Dettagli di timeout, retry, semantica dei fallimenti, concorrenza, idempotenza, log, identificativi di richiesta e proprietà dei dati: da motivare nella progettazione e nella relazione. Il PDF pone il focus su questi aspetti, senza prescrivere un'implementazione specifica per ciascuno.

## Esempi e parti facoltative

- Ultimi 30 giorni di storico, Twelve Data e `yfinance` sono esempi/suggerimenti, non scelte già approvate.
- La comunicazione diretta e sincrona senza broker o code è un'ipotesi ammessa, non obbligatoria.
- Il flusso di inserimento ordine nel PDF è un esempio.
- GUI e logica di business complessa non sono richieste. Per il client bastano `curl`, Postman o script.

## Scadenza e responsabilità

Il PDF indica venerdì **11 dicembre 2026 alle 23:59**, gruppi di massimo 3 studenti e le modalità di comunicazione/consegna ai docenti. L'uso di strumenti AI è consentito, ma il gruppo risponde del materiale consegnato e ogni componente deve saper discutere scelte e progetto all'esame. Prima della consegna, ricontrollare sul PDF data, formato e indirizzi.
