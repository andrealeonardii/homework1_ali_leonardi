# Presentazione orale dell'homework: appunti utili

**Fonte:** `gollo2.txt`, trascrizione fornita dal gruppo il 27 novembre 2026; data della lezione non indicata. Il testo integrale non è pubblicato nel repository. Sembra una trascrizione automatica e contiene parole e numeri imprecisi. Questi appunti non sostituiscono il [PDF ufficiale](../../hw-01-dsbd2026.pdf). Le indicazioni orali sono distinte sotto dalle nostre deduzioni progettuali; nessuna alternativa è qui approvata dal gruppo.

## Indicazioni orali utili all'infrastruttura

- **Container e scalabilità:** nell'esempio discusso, ogni servizio ha un proprio container. Per la consegna basta un'istanza in esecuzione per servizio; il codice dovrebbe però poter essere replicato senza creare conflitti o dati divergenti. Tenere tutti i componenti in un container impedirebbe di scalarli indipendentemente. Registrare la scelta concreta di deployment nella [pagina infrastruttura](../decisioni/infrastruttura.md).
- **Stato condiviso:** il docente chiede di ragionare se un servizio è stateless o stateful e, nel secondo caso, di spiegare come scala. L'esempio di `orders` con SQLite locale o database in memoria mostra il rischio di dati disallineati quando si avviano due repliche. È un esempio di rischio, non un divieto generale di SQLite.
- **Igiene dei microservizi:** identificativo della richiesta, log dove servono, separazione dei database dove serve, segreti fuori dal repository e configurazione tramite variabili d'ambiente sono aspetti citati come importanti. Questi riguardano osservabilità e deployment; non implicano aggiungere un sistema di login o altre funzioni non richieste.
- **Fonte esterna:** i provider hanno limiti di chiamata; la trascrizione cita il possibile errore HTTP 429. Calcolare le richieste rispetto al piano scelto e definire cosa accade quando la raccolta fallisce. Il client deve poter capire a quale data risale il prezzo disponibile.
- **Relazione:** spiegare scelte architetturali, alternative, chiamate remote, idempotenza, concorrenza e fonte dei prezzi. Un diagramma dei componenti e delle interazioni può aiutare; non serve riportare ogni campo delle API quando il codice è chiaro. Il docente invita a implementare soluzioni che tutti i componenti sappiano motivare all'esame.

## Esempi descritti, non decisioni del gruppo

La trascrizione usa l'esercitazione `catalogue`/`booking` come analogia per `market-data`/`orders`, mostra un possibile flusso sincrono per l'ordine, cita HTTP e gRPC, Postgres o MySQL, Twelve Data o `yfinance`, una tabella prezzi e l'uso di `curl`/Postman. Questi esempi aiutano a formulare alternative, ma non approvano servizi, protocolli, database o provider. Il frontend resta facoltativo e non è oggetto della valutazione indicata.

## Differenze e possibili errori da non propagare

| Nella trascrizione | Nel PDF ufficiale | Trattamento nel progetto |
| --- | --- | --- |
| Sembra dire che non occorra raccogliere tutti i campi OHLCV. | Richiede la raccolta giornaliera dei dati OHLCV. | Seguire il PDF; non ridurre i campi sulla sola base della trascrizione. |
| A un punto parla genericamente di almeno una chiamata gRPC. | Specifica la chiamata `orders` → `portfolio` per applicare l'ordine. | Seguire il percorso preciso del PDF. |
| Dice che in questa fase non si prevedono Kafka o meccanismi asincroni. | Permette di assumere comunicazione diretta e sincrona; lascia le altre chiamate alla scelta del gruppo. | Trattare il sincrono come opzione didatticamente semplice, non come divieto aggiuntivo. |
| Riporta un orario NYSE diverso e alcuni nomi/simboli trascritti in modo incerto. | Indica la sessione NYSE 9:30–16:00 a New York. | Usare il PDF e verificare i dati operativi della fonte scelta. |
| Menziona credenziali e autenticazione nel possibile servizio utenti. | Richiede registrazione e cancellazione, senza imporre un sistema di autenticazione. | Non aggiungere autenticazione come vincolo implicito. |

## Deduzioni da discutere, non scelte

Per rendere replicabile un servizio che conserva ordini o portafogli, occorre decidere dove sia lo stato condiviso e chi risolva gli aggiornamenti concorrenti. Per l'infrastruttura occorre spiegare perché i container hanno i confini scelti, come sono configurati e quali dati sopravvivono al loro riavvio. Per la raccolta prezzi occorre un piano per rate limit e giorni saltati. Le alternative e i loro pro/contro vanno presentati al gruppo nelle [pagine di decisione](../decisioni/README.md) prima di implementarle.
