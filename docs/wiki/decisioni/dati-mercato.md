# Dati di mercato e fonte esterna

**Twelve Data approvata il 28 novembre 2026**

**Vincolo:** raccogliere e memorizzare OHLCV giornaliero dei simboli seguiti, recuperare uno storico recente quando un titolo viene seguito e rendere riconoscibile al client la data del prezzo. La relazione deve motivare frequenza, numero di chiamate rispetto ai limiti della fonte e comportamento dopo una raccolta fallita o saltata. Twelve Data, `yfinance` e 30 giorni sono suggerimenti/esempi del PDF.

**Spunto dalle spiegazioni orali:** i provider possono imporre limiti di chiamata e rispondere, per esempio, con HTTP 429. Stimare il numero di richieste per raccolta e recupero dello storico, e decidere come gestire una raccolta fallita senza nascondere al client la data dell'ultimo prezzo. Per i campi OHLCV resta vincolante il PDF.

## Confronto tra le fonti

| Fonte | Vantaggio | Costo o vincolo |
| --- | --- | --- |
| **Twelve Data** | Suggerita dal PDF. Il piano Basic offre OHLCV giornalieri USA con 8 crediti al minuto e 800 al giorno. La demo AAPL ha restituito due sedute complete. | La disponibilità dei dati USA di fine giornata parte dalla mezzanotte di New York della seduta successiva. Il listino Basic indica uso interno senza visualizzazione. La copertura della consultazione dei prezzi nella demo didattica va chiarita. [Piano Basic](https://twelvedata.com/pricing) · [Dati USA di fine giornata](https://support.twelvedata.com/en/articles/9935903-us-equities-market-data) |
| **Alpha Vantage** | API HTTP documentata. Il formato gratuito compatto offre fino a 100 sedute OHLCV per simbolo. La demo IBM ha restituito 100 sedute complete. | La quota standard è di 25 chiamate gratuite al giorno. La raccolta e il recupero dello storico condividono la quota. [API giornaliera](https://www.alphavantage.co/documentation/#daily) · [Limiti](https://www.alphavantage.co/support/) |
| **yfinance** | Suggerita dal PDF. La libreria è orientata alla ricerca e alla didattica. | La libreria accede alle API di Yahoo Finance e invita a verificare le condizioni d'uso dei dati. [Documentazione](https://ranaroussi.github.io/yfinance/) |

## Scelta del gruppo

Un membro del gruppo ha confermato in conversazione il 28 novembre 2026 di seguire il suggerimento dei docenti e usare **Twelve Data**. `market-data` usa l'API HTTP `/time_series` con intervallo `1day` per ottenere i dati OHLCV giornalieri dei titoli USA seguiti. La chiave API viene fornita tramite configurazione d'ambiente.

La scelta segue il PDF e offre una quota giornaliera più ampia di Alpha Vantage. La demo pubblica ha restituito tutti i campi richiesti. Tenere conto delle condizioni del piano della chiave utilizzata quando si mostrano prezzi nella demo. [PDF ufficiale](../../hw-01-dsbd2026.pdf) · [Documentazione sullo storico](https://support.twelvedata.com/en/articles/5656039-how-to-get-historical-prices)

## Raccolta e prezzi consultabili

Il 2 dicembre 2026 il gruppo ha approvato **un ciclo alle 00:15 di New York nei giorni di borsa**, successivo alla pubblicazione Twelve Data da mezzanotte. È stata valutata anche una raccolta alle 23:00 italiane, che avrebbe usato l'ultima chiusura già disponibile con ulteriore attesa nella stessa giornata di pubblicazione. Il ciclo delle 00:15 riduce l'attesa e segue calendario e fuso della borsa. Le chiamate di uno stesso ciclo possono essere scaglionate fino alle 02:15 per rispettare la quota. [Pubblicazione delle chiusure USA](https://support.twelvedata.com/en/articles/9935903-us-equities-market-data)

- Un titolo aggiunto entra subito in watchlist. Il recupero dei primi **30 giorni di calendario** avviene nel ciclo successivo all'aggiunta. Le sedute già salvate sono condivise tra utenti.
- Il ciclo aggiorna i simboli distinti seguiti all'inizio della finestra e recupera le date necessarie agli ordini pendenti. Se lo stack è spento per tutta la finestra, il ciclo successivo recupera le sedute mancanti. Le righe OHLCV sono uniche per simbolo e data.
- Limitare la raccolta e il recupero dello storico ai crediti disponibili. `/time_series` costa un credito per simbolo anche se si chiedono più sedute. Un aggiornamento di dieci simboli distinti costa dieci crediti e va distribuito su almeno due finestre di un minuto nel piano Basic. Quando la quota è esaurita, rimandare i simboli rimanenti. [Crediti Twelve Data](https://support.twelvedata.com/en/articles/5615854-credits)
- Rendere consultabili l'ultima chiusura con la sua data e la media delle chiusure delle ultime N sedute disponibili. Se la raccolta fallisce, mostrare la data dell'ultimo prezzo salvato e lo stato della raccolta.

Il 5 dicembre 2026 Andrea Leonardi ha chiesto di escludere dalle raccolte successive i simboli per i quali il primo recupero dello storico non trova alcuna seduta nella finestra di 30 giorni. L'esito è condiviso fra le watchlist. L'alternativa precedente riprovava ogni giorno anche sui simboli senza dati, consumando crediti. Gli errori temporanei del provider e le sedute mancanti di un titolo con storico continuano a essere recuperati nei cicli successivi.

Il 5 dicembre 2026 Andrea Leonardi ha confermato la chiusura delle verifiche sulla raccolta programmata e sul piano Twelve Data usato nella demo. Il gruppo ha mantenuto la politica dello storico in uso. Dopo la finestra iniziale di 30 giorni di calendario, il collettore aggiunge le nuove sedute, recupera le lacune dalla prima seduta mancante e conserva le righe già scaricate condividendole tra gli utenti. [Verifiche per la consegna](../verifica-consegna.md#integrazione-e-frequenza-di-raccolta-con-twelve-data)

## Contratti di watchlist e consultazione

Un membro del gruppo ha approvato in conversazione il 28 novembre 2026 le API della watchlist, la consultazione dello storico e della media, e il recupero dello storico dopo l'aggiunta di un titolo. Il `PUT` registra il titolo e restituisce lo stato della raccolta. Attendere la risposta di Twelve Data durante la richiesta era l'alternativa discussa. Il recupero differito consente di aggiungere il titolo anche quando la quota richiede di rimandare il download. La media riporta quante sedute sono state effettivamente usate. [Contratti approvati](../progettazione/contratti-watchlist-prezzi.md)

## Quotazione per un nuovo ordine

**Chiarimento del docente riportato e precisato dal gruppo il 5 dicembre 2026.** Un ordine `PENDING` riprende con la chiusura attesa nel ciclo in cui viene elaborato, con la sua data effettiva. Se un ordine resta in attesa il giorno 1, il servizio è indisponibile il giorno 2 e la raccolta riparte il giorno 3, l'ordine usa la chiusura del giorno 2. Se il giorno 3 arriva soltanto una chiusura più vecchia, l'ordine resta `PENDING`. Questa scelta supera sia l'attesa della seduta originaria sia l'uso della chiusura più recente tra quelle comunque disponibili. Evita che il recupero dello storico determini il prezzo di un ordine nel ciclo corrente. I retry gRPC successivi riusano prezzo e data già fissati. [Contratto del prezzo per un ordine](../progettazione/contratti-watchlist-prezzi.md#prezzo-per-un-ordine)

**Ordini inseriti in giorni senza seduta, 5 dicembre 2026.** Andrea Leonardi ha richiesto che un acquisto inserito nel fine settimana attenda una seduta futura. La regola vale per acquisti e vendite nei giorni senza seduta secondo il calendario di New York. Su un titolo con storico, l'ordine resta `PENDING` e può usare al più presto la chiusura della prossima seduta di borsa, quando è pubblicata e raccolta. Usare l'ultima chiusura già salvata darebbe un esito immediato con un prezzo precedente all'ordine. La data di ricezione è conservata anche se il primo tentativo di lettura non riesce. [Contratto del prezzo per un ordine](../progettazione/contratti-watchlist-prezzi.md#prezzo-per-un-ordine)

**Regola generale precisata da Andrea Leonardi il 5 dicembre 2026.** Per tutti gli acquisti e le vendite, la prima chiusura utilizzabile deve avvenire dopo la registrazione. Prima della chiusura di una giornata di borsa, la seduta minima è quella del giorno. Dall'istante di chiusura in poi e nei giorni senza seduta si attende almeno la seduta seguente. Il calendario di New York include le chiusure anticipate. Alla ripresa, l'ordine aspetta la seduta attesa dal ciclo corrente purché rispetti questo limite. Se un ordine resta in attesa dal giorno 1 e il servizio torna disponibile nel ciclo del giorno 10, usa la chiusura del giorno 9 quando è quella attesa e viene salvata. Lo storico recuperato può contenere sedute precedenti. Resta valida la scelta di fissare prezzo e data prima dei retry gRPC. [Contratto del prezzo per un ordine](../progettazione/contratti-watchlist-prezzi.md#prezzo-per-un-ordine)

### Regole approvate in precedenza

**Decisione del 2 dicembre 2026.** La watchlist e gli ordini non avviano chiamate a Twelve Data. Se manca qualunque quotazione, `orders` rifiuta l'ordine con `NO_PRICE`, come previsto dalla consegna. Per un titolo già quotato, se dopo l'orario programmato manca la nuova chiusura attesa, l'ordine resta `PENDING` con quella data. La raccolta programmata recupera il prezzo anche se il titolo esce dall'ultima watchlist. Il gruppo ha sostituito il recupero su richiesta con il ciclo condiviso per rendere prevedibili frequenza e crediti.

**Chiarimento del docente riportato dal gruppo il 30 novembre 2026.** Se fallisce la raccolta della chiusura attesa, gli ordini che dipendono da quella quotazione restano `PENDING`. Alla successiva giornata di pubblicazione la raccolta riprova a ottenere la seduta mancante. Quando la chiusura è disponibile, `orders` applica automaticamente l'ordine a quel prezzo, con i normali controlli di saldo e quantità. Conserva la data attesa fin da quando l'ordine entra in attesa. Il client può vedere la chiusura precedente nella watchlist, con data e indicazione di prezzo datato.

L'attesa consente di usare la quotazione effettiva della seduta prevista. [Contratto del prezzo per un ordine](../progettazione/contratti-watchlist-prezzi.md#prezzo-per-un-ordine)

### Storico della decisione del 28 novembre

Il 28 novembre 2026 un membro del gruppo ha chiesto di tentare il recupero da Twelve Data al momento di un nuovo ordine quando manca l'ultima seduta attesa. `market-data` usa il nuovo dato se riesce a salvarlo e, in caso di errore, usa l'ultima chiusura disponibile con la sua data e un'indicazione che il prezzo è datato. Se manca qualsiasi quotazione, `orders` rifiuta l'ordine con `NO_PRICE`.

La scelta offriva la possibilità di recuperare un aggiornamento saltato prima di eseguire l'ordine. Usare subito la chiusura salvata era l'alternativa discussa, con il vantaggio di una risposta più rapida e senza consumo di crediti durante l'ordine. Il tentativo su richiesta rispettava la quota comune e il tempo della lettura del prezzo. Il gruppo aveva lasciato il ripiego sul prezzo precedente in attesa del chiarimento del docente.

Il 28 novembre 2026 un membro del gruppo ha confermato in conversazione che `orders` chiede il recupero aggiungendo `?refresh=true` a `GET /quotes/{symbol}/latest`. La consultazione ordinaria legge il dato salvato. L'alternativa era una rotta interna separata, che avrebbe distinto le due intenzioni nel percorso HTTP. Dal 30 novembre la modalità di recupero può restituire anche `202 PRICE_PENDING`.

## Conseguenze e verifica

Verificare il rifiuto senza alcuna chiusura e l'attesa con chiusura precedente dopo un guasto. Provare che gli ordini consumino zero crediti e che chiusure e storico siano raccolti solo nella finestra programmata. Provare due utenti sullo stesso simbolo e il recupero di un ordine pendente dopo la rimozione dalla watchlist.
