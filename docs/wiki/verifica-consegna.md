# Correzioni e verifiche prima della consegna

Il 28 novembre 2026 sono stati provati con Docker Compose i quattro servizi e i quattro PostgreSQL del commit `34a1131`. Sono passati i 10 test del repository e sei scenari aggiuntivi, tra cui la risposta gRPC persa dopo l'addebito, il riavvio di `orders`, la ripresa della cancellazione e il ripiego sul prezzo salvato. Le prove con Twelve Data reale hanno individuato due problemi di raccolta da risolvere prima della consegna. [Prove di integrazione](../../README.md#prove-di-integrazione)

## Correzioni completate il 30 novembre 2026

Dopo i chiarimenti riportati dal gruppo, sono passati 14 test con Compose. La prova sul recupero simula la successiva giornata di pubblicazione e verifica che l'ordine resti fermo anche se esiste una chiusura precedente. Le prove gRPC perdono le risposte dopo che `portfolio` ha elaborato le richieste. Due risposte di preparazione perse producono `FAILED` senza addebito. Una conferma persa viene recuperata con un solo addebito. Una prova aggiuntiva sul riavvio ha recuperato un ordine in `COMMITTING` e un vecchio ordine in `UNCERTAIN` senza ripetere gli addebiti. [Test di integrazione](../../tests/test_trading.py)

### Intervallo inviato a Twelve Data

Nelle richieste giornaliere provate, Twelve Data tratta `end_date` come limite esclusivo. La richiesta di AAPL dal 20 al 25 novembre 2026 ha restituito le sedute fino al 24. Con il 26 come data finale ha incluso la chiusura del 25. Una richiesta con inizio e fine entrambi al 27 novembre ha restituito `400`. Il problema interessa sia la raccolta giornaliera, che può salvare un intervallo incompleto e marcarlo `FAILED`, sia il recupero di una singola seduta durante un ordine. [Adattatore Twelve Data](../../services/market-data/app/collection.py#L79) · [Documentazione sulle date](https://support.twelvedata.com/en/articles/5214728-getting-historical-data)

- [x] Inviare il giorno successivo come limite esclusivo. Usando l'adattatore con la chiave demo di Twelve Data, AAPL ha restituito la singola seduta del 13 ottobre 2025 e tutte le sedute dal 13 al 15 ottobre 2025.
- [x] Applicare lo stesso limite nel provider simulato e verificare il recupero della singola chiusura. [Provider simulato](../../tests/fake_provider.py)

## Correzioni completate il 1 dicembre 2026

- [x] Completare registrazione a quattro campi, login e logout. Le prove con Compose e browser coprono email duplicate, credenziali errate, sessione dopo il ricaricamento e revoca al logout. [Account e profilo](decisioni/utenti.md#account-e-profilo)
- [x] Collegare la cancellazione dalla grafica alla cascata. La prova in browser ha interrotto `orders`, verificato `202` e ripreso dall'interfaccia fino a `DELETED`. [Contratto di cancellazione](progettazione/contratti-cancellazione.md)
- [x] Recuperare le lacune nello storico anche se il provider ha già restituito l'ultima seduta. La prova lascia fuori una seduta intermedia, verifica il recupero alla pubblicazione successiva e controlla che non vi siano doppioni. Sono passati 17 test con Compose. [Prova di regressione](../../tests/test_trading.py)

Una prova separata con Twelve Data e la chiave demo ha salvato le tre sedute AAPL dal 13 al 15 ottobre 2025, con una richiesta al provider per ciascuna delle due giornate di raccolta simulate. Il controllo ripetuto nella stessa giornata ha riusato i dati salvati.

## Correzioni da fare

### Timeout degli ordini con un lock locale

Un blocco PostgreSQL sulla riga di controllo dell'utente in `orders` ha fatto rispondere `POST /orders` con `503 DEPENDENCY_UNAVAILABLE` dopo 7,95 secondi. Il budget configurato per la richiesta è di 5 secondi. Il codice controlla il tempo residuo per le chiamate remote dopo l'attesa del lock. [Gestione della richiesta](../../services/orders/app/main.py#L228) · [Lock sulla riga di controllo](../../common/local.py#L26)

- [ ] Allineare il comportamento al limite dichiarato e ripetere la prova con il lock. Se il gruppo sceglie di applicare il budget alle sole chiamate remote, chiarirne l'ambito nel contratto e nella relazione.

### Integrazione e frequenza di raccolta con Twelve Data

- [x] Attivare lo stack con la chiave Twelve Data del gruppo. La prima raccolta reale ha salvato 20 sedute OHLCV di AAPL, inclusa la chiusura del 1° dicembre 2026. La prova finale ha verificato acquisto e vendita simulati con la chiusura salvata. [Configurazione Twelve Data](../../README.md#collegare-twelve-data)
- [ ] Verificare il prossimo ciclo reale delle 00:15 di New York. La pianificazione, l'attesa dopo un guasto e il recupero sono già coperti dai test simulati.
- [ ] Verificare che il piano Twelve Data utilizzato copra la visualizzazione prevista nella demo. [Piani Twelve Data](https://twelvedata.com/pricing)

### Politica dello storico da rivedere

Il gruppo vuole rivedere la seguente politica, attualmente in uso.

- **Prima raccolta.** Chiediamo le sedute disponibili negli ultimi **30 giorni di calendario**.
- **Raccolte successive.** Se lo storico è completo, di solito chiediamo **una sola nuova seduta**. Se una raccolta è saltata o c'è una lacuna, ripartiamo dalla prima seduta mancante e possiamo recuperarne più di una nella stessa chiamata.
- **Conservazione.** Manteniamo le sedute già scaricate e aggiungiamo quelle nuove. Lo storico cresce nel tempo ed è condiviso fra chi segue lo stesso titolo. I 30 giorni sono la finestra iniziale.

- [ ] Decidere la nuova politica per la finestra iniziale, il recupero delle lacune e la conservazione dei dati. [Contratto attuale](progettazione/contratti-watchlist-prezzi.md#raccolta-e-recupero)

## Verifiche per la consegna

- [x] Verificare ciclo programmato alle 00:15 di New York. Sono passati 18 test con Compose. La prova simula un titolo aggiunto prima del ciclo, uno aggiunto dopo e il loro recupero nei cicli corretti. Un ordine su un titolo senza quotazioni non consuma crediti. [Decisione e scenari](decisioni/dati-mercato.md#raccolta-e-prezzi-consultabili)
- [x] Verificare nel browser la conferma di cancellazione. Annulla, Esc ed Esci conservano il profilo. La conferma avvia la cancellazione a cascata. [Contratto di cancellazione](progettazione/contratti-cancellazione.md)
- [x] Registrare i due chiarimenti riferiti dal gruppo e inserire nella relazione i risultati delle prove sui guasti. La stampa A4 a 11 pt occupa due pagine. [Quotazione](decisioni/dati-mercato.md#quotazione-per-un-nuovo-ordine) · [Preparazione e conferma](decisioni/comunicazioni.md#preparazione-e-conferma-grpc) · [Relazione](../../REPORT.md)
- [ ] Aggiornare il diagramma di architettura, che indica ancora l'apertura del portafoglio e la cancellazione a cascata come flussi da dettagliare. Aggiornare anche l'anteprima collegata al README. [Schema modificabile](../diagrammi/architettura.drawio) · [Anteprima](../diagrammi/architettura.png)
- [ ] Creare e pubblicare il tag `hw1` sul commit verificato dal gruppo. Il tag risulta assente su GitHub al momento della verifica. [Requisiti di consegna](consegna.md)
