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

- Quando si inizia a seguire un titolo, recuperare lo storico degli ultimi **30 giorni di calendario** e riusare le sedute già salvate. Una chiamata può ottenere tutte le sedute richieste per il simbolo.
- Aggiornare i simboli seguiti una volta al giorno dopo che Twelve Data rende disponibili i dati di fine giornata. Usare il fuso `America/New_York` e recuperare eventuali sedute mancanti alla raccolta successiva. Salvare un solo record per simbolo e data di seduta e condividere i prezzi tra le watchlist.
- Limitare la raccolta e il recupero dello storico ai crediti disponibili. `/time_series` costa un credito per simbolo anche se si chiedono più sedute. Un aggiornamento di dieci simboli distinti costa dieci crediti e va distribuito su almeno due finestre di un minuto nel piano Basic. Quando la quota è esaurita, rimandare i simboli rimanenti. [Crediti Twelve Data](https://support.twelvedata.com/en/articles/5615854-credits)
- Rendere consultabili l'ultima chiusura con la sua data e la media delle chiusure delle ultime N sedute disponibili. Se la raccolta fallisce, mostrare la data dell'ultimo prezzo salvato e lo stato della raccolta.

## Contratti di watchlist e consultazione

Un membro del gruppo ha approvato in conversazione il 28 novembre 2026 le API della watchlist, la consultazione dello storico e della media, e il recupero dello storico dopo l'aggiunta di un titolo. Il `PUT` registra il titolo e restituisce lo stato della raccolta. Attendere la risposta di Twelve Data durante la richiesta era l'alternativa discussa. Il recupero differito consente di aggiungere il titolo anche quando la quota richiede di rimandare il download. La media riporta quante sedute sono state effettivamente usate. [Contratti approvati](../progettazione/contratti-watchlist-prezzi.md)

## Quotazione per un nuovo ordine

Il 28 novembre 2026 un membro del gruppo ha chiesto di tentare il recupero da Twelve Data al momento di un nuovo ordine quando manca l'ultima seduta attesa. `market-data` usa il nuovo dato se riesce a salvarlo e, in caso di errore, usa l'ultima chiusura disponibile con la sua data e un'indicazione che il prezzo è datato. Se manca qualsiasi quotazione, `orders` rifiuta l'ordine con `NO_PRICE`.

La scelta offre la possibilità di recuperare un aggiornamento saltato prima di eseguire l'ordine. Usare subito la chiusura salvata era l'alternativa discussa, con il vantaggio di una risposta più rapida e senza consumo di crediti durante l'ordine. Il tentativo su richiesta rispetta la quota comune e il tempo della lettura del prezzo. Il gruppo sottoporrà al docente la regola di esecuzione con l'ultima chiusura disponibile dopo un recupero fallito. [Recupero all'inserimento dell'ordine](../progettazione/contratti-watchlist-prezzi.md#recupero-allinserimento-dellordine)

Il 28 novembre 2026 un membro del gruppo ha confermato in conversazione che `orders` chiede il recupero aggiungendo `?refresh=true` a `GET /quotes/{symbol}/latest`. La consultazione ordinaria legge il dato salvato. L'alternativa era una rotta interna separata, che avrebbe distinto le due intenzioni nel percorso HTTP e richiesto un secondo contratto per la stessa quotazione. L'opzione approvata mantiene lo stesso formato di risposta per entrambe le chiamate.

## Conseguenze e verifica

Provare due utenti che seguono lo stesso simbolo, una raccolta fallita o saltata e la ripresa con recupero delle sedute mancanti. Verificare il recupero all'inserimento dell'ordine e l'uso dell'ultima chiusura salvata se il tentativo fallisce. Verificare che la data della chiusura resti visibile, che le sedute risultino uniche per simbolo e data e che i tentativi rispettino le quote della chiave usata.
