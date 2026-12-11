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

## Correzioni completate il 5 dicembre 2026

### Timeout degli ordini con un lock locale

La prova iniziale sulla riga di controllo dell'utente in `orders` aveva fatto rispondere `POST /orders` con `503 DEPENDENCY_UNAVAILABLE` dopo 7,95 secondi. Ora ogni istruzione SQL in `orders` usa il tempo residuo del budget predefinito di 5 secondi, comprese le attese dei lock. [Budget approvato](decisioni/comunicazioni.md#budget-della-richiesta-e-attese-postgresql)

- [x] Ripetere la prova con la riga bloccata. Con il lock mantenuto per 8 secondi, `POST /orders` ha risposto `503 DEPENDENCY_UNAVAILABLE` dopo 5,014–5,036 secondi nelle due esecuzioni. L'ordine non è stato registrato e il saldo è rimasto a 10.000 USD. Dopo il rilascio, il reinvio con lo stesso UUID ha eseguito l'ordine una sola volta. Una prova separata con due lock consecutivi ha raggiunto il timeout in 5,003 secondi complessivi. [Test di integrazione](../../tests/test_trading.py)

### Integrazione e frequenza di raccolta con Twelve Data

- [x] Attivare lo stack con la chiave Twelve Data del gruppo. La prima raccolta reale ha salvato 20 sedute OHLCV di AAPL, inclusa la chiusura del 1° dicembre 2026. La prova finale ha verificato acquisto e vendita simulati con la chiusura salvata. [Configurazione Twelve Data](../../README.md#collegare-twelve-data)
- [x] Provare la raccolta delle 00:15 di New York con Twelve Data reale e orario simulato. Il 5 dicembre 2026 alle 10:10 italiane, il collettore ha eseguito il ciclo del 4 dicembre alle 00:15 di New York. Ha usato 3 crediti e salvato le chiusure SGLD del 2 e del 3 dicembre. La chiusura del 3 dicembre è risultata disponibile nell'API. Per NICK è rimasta la chiusura del 1° dicembre e l'ordine è rimasto `PENDING`. Per `IE00B579F325` la raccolta è fallita e non è stata salvata alcuna quotazione. AAPL e BTC erano stati aggiunti dopo l'orario simulato del ciclo.
- [x] Chiudere la verifica del ciclo delle 00:15 di New York. Il 5 dicembre il gruppo ha dato per concluso il punto. Le prove registrate coprono il ciclo con dati reali e orario simulato, oltre a pianificazione, attesa dopo un guasto e recupero nei test simulati.
- [x] Confermare il piano Twelve Data per la demo. Il gruppo ha dato per conclusa la verifica dell'adeguatezza del piano in uso il 5 dicembre. [Piani Twelve Data](https://twelvedata.com/pricing)

### Politica dello storico confermata

Il 5 dicembre il gruppo ha confermato la politica in uso.

- **Prima raccolta.** Chiediamo le sedute disponibili negli ultimi **30 giorni di calendario**.
- **Raccolte successive.** Se lo storico è completo, di solito chiediamo **una sola nuova seduta**. Se una raccolta è saltata o c'è una lacuna, ripartiamo dalla prima seduta mancante e possiamo recuperarne più di una nella stessa chiamata.
- **Conservazione.** Manteniamo le sedute già scaricate e aggiungiamo quelle nuove. Lo storico cresce nel tempo ed è condiviso fra chi segue lo stesso titolo. I 30 giorni sono la finestra iniziale.

- [x] Confermare finestra iniziale, recupero delle lacune e conservazione dei dati. [Contratto approvato](progettazione/contratti-watchlist-prezzi.md#raccolta-e-recupero)

## Verifiche per la consegna

L'11 dicembre 2026, su uno stack Compose di test isolato con il provider simulato, sono passati **23 test su 23**. L'avvio ha richiesto l'override `compose.networks.example.yaml` perché sul server erano esaurite le sottoreti Docker automatiche, e porte alternative perché la 8003 era occupata. Un'asserzione del test sulle quotazioni verificava la permanenza di una riga temporanea `RequiredPrice` che il collettore può eliminare correttamente dopo il recupero del prezzo: è stata rimossa senza cambiare il codice dei servizi o le verifiche di prezzo, data e attesa. Il PDF finale contiene tre pagine di relazione e una quarta pagina di soli schemi di supporto.

Nicola Alì ha confermato anche il funzionamento con Twelve Data reale su un secondo server e ha verificato i dati degli autori nel PDF finale.

- [x] Verificare la ripresa degli ordini `PENDING` con la chiusura attesa nel ciclo corrente. Il test recupera prima una seduta più vecchia e controlla che l'ordine resti in attesa. Quando arriva la chiusura attesa, verifica prezzo, data e un solo addebito. Sono passati 19 test con Compose. [Chiarimento del 5 dicembre](decisioni/dati-mercato.md#quotazione-per-un-nuovo-ordine)
- [x] Verificare l'esclusione dei simboli senza quotazioni al primo recupero. Il test controlla la risposta vuota, il simbolo sconosciuto, il nuovo tentativo dopo un guasto temporaneo e la condivisione dell'esito fra watchlist. Sono passati 20 test con Compose. [Regole di raccolta](progettazione/contratti-watchlist-prezzi.md#raccolta-e-recupero)
- [x] Verificare che tutti gli ordini attendano una chiusura successiva alla registrazione. La prova copre sabato, domenica, le richieste prima e dopo l'orario di chiusura, una chiusura anticipata e la ripresa al giorno 10 di un ordine del giorno 1. L'ordine resta in attesa con le chiusure precedenti e usa quella del 9 quando è disponibile. Sono passati 21 test con Compose. [Prezzo per un ordine](progettazione/contratti-watchlist-prezzi.md#prezzo-per-un-ordine)
- [x] Verificare il controllo delle quantità prima dell'attesa di una vendita. Con un'azione posseduta e dieci in acquisto, la vendita da dieci è rifiutata. Quella da un'azione resta in attesa e riprende automaticamente quando è disponibile la chiusura. Sono passati 22 test con Compose. [Regole per i tentativi](progettazione/contratti-ordini.md#regole-per-i-tentativi)
- [x] Verificare ciclo programmato alle 00:15 di New York. Sono passati 18 test con Compose. La prova simula un titolo aggiunto prima del ciclo, uno aggiunto dopo e il loro recupero nei cicli corretti. Un ordine su un titolo senza quotazioni non consuma crediti. [Decisione e scenari](decisioni/dati-mercato.md#raccolta-e-prezzi-consultabili)
- [x] Verificare nel browser la conferma di cancellazione. Annulla, Esc ed Esci conservano il profilo. La conferma avvia la cancellazione a cascata. [Contratto di cancellazione](progettazione/contratti-cancellazione.md)
- [x] Registrare i due chiarimenti riferiti dal gruppo e inserire nella relazione i risultati delle prove sui guasti. La stampa A4 a 11 pt occupa due pagine. [Quotazione](decisioni/dati-mercato.md#quotazione-per-un-nuovo-ordine) · [Preparazione e conferma](decisioni/comunicazioni.md#preparazione-e-conferma-grpc) · [Relazione](../../REPORT.md)
- [x] Aggiornare il diagramma di architettura e rigenerare l'anteprima del README. Lo schema mostra l'apertura automatica del portafoglio da 10.000 USD, i tre passi della cancellazione a cascata e la ripresa dopo un errore temporaneo. [Schema modificabile](../diagrammi/architettura.drawio) · [Anteprima PNG](../diagrammi/architettura.png)
- [ ] Creare e pubblicare il tag `hw1` sul commit verificato dal gruppo. Il tag risulta assente su GitHub al momento della verifica. [Requisiti di consegna](consegna.md)
