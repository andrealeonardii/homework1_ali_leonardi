# Correzioni e verifiche prima della consegna

Il 28 novembre 2026 sono stati provati con Docker Compose i quattro servizi e i quattro PostgreSQL del commit `34a1131`. Sono passati i 10 test del repository e sei scenari aggiuntivi, tra cui la risposta gRPC persa dopo l'addebito, il riavvio di `orders`, la ripresa della cancellazione e il ripiego sul prezzo salvato. Le prove con Twelve Data reale hanno individuato due problemi di raccolta da risolvere prima della consegna. [Prove di integrazione](../../README.md#prove-di-integrazione)

## Correzioni completate il 30 novembre 2026

Dopo i chiarimenti riportati dal gruppo, sono passati 14 test con Compose. La prova sul recupero simula la successiva giornata di pubblicazione e verifica che l'ordine resti fermo anche se esiste una chiusura precedente. Le prove gRPC perdono le risposte dopo che `portfolio` ha elaborato le richieste. Due risposte di preparazione perse producono `FAILED` senza addebito. Una conferma persa viene recuperata con un solo addebito. Una prova aggiuntiva sul riavvio ha recuperato un ordine in `COMMITTING` e un vecchio ordine in `UNCERTAIN` senza ripetere gli addebiti. [Test di integrazione](../../tests/test_trading.py)

### Intervallo inviato a Twelve Data

Nelle richieste giornaliere provate, Twelve Data tratta `end_date` come limite esclusivo. La richiesta di AAPL dal 20 al 25 novembre 2026 ha restituito le sedute fino al 24. Con il 26 come data finale ha incluso la chiusura del 25. Una richiesta con inizio e fine entrambi al 27 novembre ha restituito `400`. Il problema interessa sia la raccolta giornaliera, che può salvare un intervallo incompleto e marcarlo `FAILED`, sia il recupero di una singola seduta durante un ordine. [Adattatore Twelve Data](../../services/market-data/app/collection.py#L79) · [Documentazione sulle date](https://support.twelvedata.com/en/articles/5214728-getting-historical-data)

- [x] Inviare il giorno successivo come limite esclusivo. Usando l'adattatore con la chiave demo di Twelve Data, AAPL ha restituito la singola seduta del 13 ottobre 2025 e tutte le sedute dal 13 al 15 ottobre 2025.
- [x] Applicare lo stesso limite nel provider simulato e verificare il recupero della singola chiusura. [Provider simulato](../../tests/fake_provider.py)

## Correzioni da fare

### Copertura di uno storico parziale

Una risposta simulata conteneva le sedute del 23 e del 25 novembre 2026. Il servizio ha segnato come `OK` l'intero intervallo fino al 25, con la seduta del 24 ancora assente. Il ciclo successivo ha saltato l'intervallo. [Verifica della risposta](../../services/market-data/app/collection.py#L108) · [Avanzamento della copertura](../../services/market-data/app/collection.py#L163)

- [ ] Permettere alla raccolta successiva di riprendere le sedute mancanti quando l'ultima seduta richiesta è già disponibile. Verificare il caso di una lacuna in mezzo all'intervallo e l'unicità delle righe per simbolo e data dopo il recupero.

### Timeout degli ordini con un lock locale

Un blocco PostgreSQL sulla riga di controllo dell'utente in `orders` ha fatto rispondere `POST /orders` con `503 DEPENDENCY_UNAVAILABLE` dopo 7,95 secondi. Il budget configurato per la richiesta è di 5 secondi. Il codice controlla il tempo residuo per le chiamate remote dopo l'attesa del lock. [Gestione della richiesta](../../services/orders/app/main.py#L228) · [Lock sulla riga di controllo](../../common/local.py#L26)

- [ ] Allineare il comportamento al limite dichiarato e ripetere la prova con il lock. Se il gruppo sceglie di applicare il budget alle sole chiamate remote, chiarirne l'ambito nel contratto e nella relazione.

### Registrazione e gestione del profilo

- [ ] Aggiornare la registrazione nella grafica e nelle API per raccogliere nome, cognome, email e password.
- [ ] Aggiungere il login e verificare che un utente registrato possa accedere al proprio profilo e portafoglio.
- [ ] Sistemare il logout e verificare la chiusura della sessione e il ritorno alla schermata di accesso.
- [ ] Collegare la cancellazione del profilo nella grafica alla cancellazione a cascata. Provare sia il completamento sia la ripresa dopo una risposta `202`. [Contratto di cancellazione](progettazione/contratti-cancellazione.md)

### Integrazione e frequenza di raccolta con Twelve Data

- [ ] Provare lo stack con la chiave Twelve Data del gruppo. Controllare il salvataggio dello storico, l'attesa durante un fallimento di raccolta e il recupero della seduta alla pubblicazione successiva, nel rispetto della quota condivisa. [Decisione sui dati di mercato](decisioni/dati-mercato.md)
- [ ] Verificare che il piano Twelve Data utilizzato copra la visualizzazione prevista nella demo. [Piani Twelve Data](https://twelvedata.com/pricing)

## Verifiche per la consegna

- [x] Registrare i due chiarimenti riferiti dal gruppo e inserire nella relazione i risultati delle prove sui guasti. La stampa A4 a 11 pt occupa due pagine. [Quotazione](decisioni/dati-mercato.md#quotazione-per-un-nuovo-ordine) · [Preparazione e conferma](decisioni/comunicazioni.md#preparazione-e-conferma-grpc) · [Relazione](../../REPORT.md)
- [ ] Aggiornare il diagramma di architettura, che indica ancora l'apertura del portafoglio e la cancellazione a cascata come flussi da dettagliare. Aggiornare anche l'anteprima collegata al README. [Schema modificabile](../diagrammi/architettura.drawio) · [Anteprima](../diagrammi/architettura.png)
- [ ] Creare e pubblicare il tag `hw1` sul commit verificato dal gruppo. Il tag risulta assente su GitHub al momento della verifica. [Requisiti di consegna](consegna.md)
