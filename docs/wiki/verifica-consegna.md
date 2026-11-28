# Correzioni e verifiche prima della consegna

Il 28 novembre 2026 sono stati provati con Docker Compose i quattro servizi e i quattro PostgreSQL del commit `34a1131`. Sono passati i 10 test del repository e sei scenari aggiuntivi, tra cui la risposta gRPC persa dopo l'addebito, il riavvio di `orders`, la ripresa della cancellazione e il ripiego sul prezzo salvato. Le prove con Twelve Data reale hanno individuato due problemi di raccolta da risolvere prima della consegna. [Prove di integrazione](../../README.md#prove-di-integrazione)

## Correzioni da fare

### Intervallo inviato a Twelve Data

Nelle richieste giornaliere provate, Twelve Data tratta `end_date` come limite esclusivo. La richiesta di AAPL dal 20 al 25 novembre 2026 ha restituito le sedute fino al 24. Con il 26 come data finale ha incluso la chiusura del 25. Una richiesta con inizio e fine entrambi al 27 novembre ha restituito `400`. Il problema interessa sia la raccolta giornaliera, che può salvare un intervallo incompleto e marcarlo `FAILED`, sia il recupero di una singola seduta durante un ordine. [Adattatore Twelve Data](../../services/market-data/app/collection.py#L79) · [Documentazione sulle date](https://support.twelvedata.com/en/articles/5214728-getting-historical-data)

- [ ] Adattare l'intervallo al limite esclusivo di Twelve Data, mantenendo l'ultimo giorno incluso nel filtro interno. Verificare l'intervallo di una sola seduta e quello di più sedute.
- [ ] Far rispettare lo stesso limite al provider simulato, che oggi include `end_date`, e aggiungere la prova di regressione per il recupero della chiusura attesa. [Provider simulato](../../tests/fake_provider.py#L41)

### Copertura di uno storico parziale

Una risposta simulata conteneva le sedute del 23 e del 25 novembre 2026. Il servizio ha segnato come `OK` l'intero intervallo fino al 25, con la seduta del 24 ancora assente. Il ciclo successivo ha saltato l'intervallo. [Verifica della risposta](../../services/market-data/app/collection.py#L108) · [Avanzamento della copertura](../../services/market-data/app/collection.py#L163)

- [ ] Permettere alla raccolta successiva di riprendere le sedute mancanti quando l'ultima seduta richiesta è già disponibile. Verificare il caso di una lacuna in mezzo all'intervallo e l'unicità delle righe per simbolo e data dopo il recupero.

### Timeout degli ordini con un lock locale

Un blocco PostgreSQL sulla riga di controllo dell'utente in `orders` ha fatto rispondere `POST /orders` con `503 DEPENDENCY_UNAVAILABLE` dopo 7,95 secondi. Il budget configurato per la richiesta è di 5 secondi. Il codice controlla il tempo residuo per le chiamate remote dopo l'attesa del lock. [Gestione della richiesta](../../services/orders/app/main.py#L228) · [Lock sulla riga di controllo](../../common/local.py#L26)

- [ ] Allineare il comportamento al limite dichiarato e ripetere la prova con il lock. Se il gruppo sceglie di applicare il budget alle sole chiamate remote, chiarirne l'ambito nel contratto e nella relazione.

## Verifiche per la consegna

- [ ] Ripetere la raccolta con una chiave Twelve Data del gruppo dopo la correzione. Provare lo storico, il recupero della singola seduta durante un ordine e il ripiego sul prezzo salvato. Verificare che il piano utilizzato copra la visualizzazione prevista nella demo. [Piani Twelve Data](https://twelvedata.com/pricing)
- [ ] Chiedere al docente se è ammesso eseguire un nuovo ordine con l'ultima chiusura salvata, esponendone la data, quando fallisce il recupero di quella più recente. [Decisione sulla quotazione](decisioni/dati-mercato.md#quotazione-per-un-nuovo-ordine)
- [ ] Inserire nella relazione i risultati delle prove sui guasti dopo le correzioni. La versione verificata copre i quattro punti richiesti e occupa due pagine nella stampa A4 a 11 pt. [Relazione](../../REPORT.md)
- [ ] Aggiornare il diagramma di architettura, che indica ancora l'apertura del portafoglio e la cancellazione a cascata come flussi da dettagliare. Aggiornare anche l'anteprima collegata al README. [Schema modificabile](../diagrammi/architettura.drawio) · [Anteprima](../diagrammi/architettura.png)
- [ ] Creare e pubblicare il tag `hw1` sul commit verificato dal gruppo. Il tag risulta assente su GitHub al momento della verifica. [Requisiti di consegna](consegna.md)
