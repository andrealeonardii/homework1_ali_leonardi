# Homework 1 — Paper Trading (DSBD 2026/27)

Applicazione a microservizi per provare acquisti e vendite con capitale virtuale e chiusure giornaliere di mercato. [Consegna ufficiale](docs/hw-01-dsbd2026.pdf) · [Relazione finale (PDF)](REPORT.pdf) · [Sorgente della relazione](REPORT.md) · [Wiki del progetto](docs/wiki/README.md) · [Decisioni](docs/decisioni.md)

[Diagramma di architettura (PNG)](docs/diagrammi/architettura.png) · [Schema modificabile in draw.io](docs/diagrammi/architettura.drawio)

## Avvio

```sh
cp .env.example .env
# Impostare TWELVE_DATA_API_KEY in .env per raccogliere prezzi reali.
docker compose up -d --build
```

Compose avvia quattro API e quattro database PostgreSQL con volumi separati. In locale i servizi rispondono su `localhost` alle porte sotto. Ogni servizio espone la documentazione interattiva su `/docs`.

| Servizio | Porta | Configurazione della porta |
| --- | --- | --- |
| `users` | 8001 | `USERS_PORT` |
| `portfolio` | 8002 | `PORTFOLIO_PORT` |
| `orders` | 8003 | `ORDERS_PORT` |
| `market-data` | 8004 | `MARKET_DATA_PORT` |

La porta gRPC `50051` è raggiungibile dagli altri servizi sulla rete Compose. Le quattro password in `.env.example` sono per lo sviluppo locale. La chiave Twelve Data va in `.env`. `docker compose down` ferma i servizi conservando i dati. I profili creati con la versione che richiedeva la sola email conservano UUID e dati, ma non hanno una password utilizzabile per il login. Per provare l'accesso, registrare un nuovo profilo con un'altra email.

Su un host Docker con le reti automatiche esaurite, verificare che le sottoreti nell'esempio siano libere e avviare con `docker compose -f compose.yaml -f compose.networks.example.yaml up -d --build`. [Esempio di override](compose.networks.example.yaml)

### Collegare Twelve Data

Creare e verificare un account Twelve Data, poi copiare la chiave API dal dashboard in `TWELVE_DATA_API_KEY` nel file locale `.env`. Il file è escluso da Git. Avviare lo stack con `compose.yaml`. L'override `tests/compose.yaml` configura il provider simulato. Usare progetti Compose distinti per la demo simulata e lo stack con prezzi reali, così ogni fonte usa i propri volumi. [Guida ufficiale alla chiave API](https://twelvedata.com/docs/introduction/libraries)

`market-data` raccoglie le chiusure dei titoli seguiti alle **00:15 di New York nei giorni di borsa**. La finestra arriva fino alle 02:15 per distribuire le chiamate secondo la quota. Un simbolo nuovo compare subito in watchlist e il ciclo successivo ne cerca lo storico recente. Se la prima ricerca accerta che mancano tutte le quotazioni, la watchlist mostra **Simbolo non riconosciuto** e il collettore lo esclude dai cicli successivi. Consultazioni e ordini usano i dati di `market-data` senza consumare crediti Twelve Data. [Disponibilità delle chiusure USA](https://support.twelvedata.com/en/articles/9935903-us-equities-market-data)

## Interfaccia web facoltativa

Dopo aver avviato i servizi con Compose, eseguire `python3 ui/serve.py` sullo stesso host e aprire `http://127.0.0.1:8080`. In **Crea un account** inserire nome, cognome, email e password di almeno otto caratteri. Dopo l'accesso, la demo mostra il portafoglio, la watchlist e gli ordini. **Esci** revoca la sessione. **Elimina profilo** apre la schermata di conferma. **Preleva tutto ed elimina** avvia la cancellazione a cascata, con un pulsante per riprenderla se un servizio è temporaneamente indisponibile. La demo controlla la sessione per le richieste legate all'utente.

Il server della UI ascolta solo sulla macchina locale. Se i servizi sono su un host remoto, aprire la pagina da una porta `8080` inoltrata verso quell'host. Usare `--port` per cambiare la porta della UI. Se le porte delle API differiscono da quelle predefinite, passare al comando gli stessi valori di `USERS_PORT`, `PORTFOLIO_PORT`, `ORDERS_PORT` e `MARKET_DATA_PORT` usati da Compose.

## Prova delle API

Registrare l'utente. La risposta contiene `user_id`, da copiare nei comandi successivi. Al ritorno di `201` il portafoglio da 10.000 USD è già aperto. Con `503`, reinviare gli stessi dati per riprendere una registrazione incompleta con lo stesso UUID. Un'email già registrata restituisce `409`. Questi comandi usano le API tecniche esposte su localhost.

```sh
curl -fsS http://localhost:8001/users -H 'Content-Type: application/json' \
  -d '{"first_name":"Ada","last_name":"Rossi","email":"demo@example.org","password":"Demo-test-42"}'
curl -fsS -c cookies.txt http://localhost:8001/session -H 'Content-Type: application/json' \
  -d '{"email":"demo@example.org","password":"Demo-test-42"}'
curl -fsS -b cookies.txt http://localhost:8001/session
user_id='<user_id ricevuto>'
curl -fsS "http://localhost:8002/portfolios/$user_id"
curl -fsS -X PUT "http://localhost:8004/users/$user_id/watchlist/AAPL"
curl -fsS "http://localhost:8004/users/$user_id/watchlist"
curl -fsS http://localhost:8004/quotes/AAPL/latest
curl -fsS 'http://localhost:8004/quotes/AAPL/average?sessions=5'
```

Al `PUT` il titolo appare subito nella watchlist. Prima di cercare il prezzo di una vendita, `orders` controlla la quantità già posseduta. Una vendita per una quantità superiore riceve `REJECTED` con `INSUFFICIENT_QUANTITY`. Gli acquisti pendenti contano dal momento in cui sono eseguiti. Se un titolo non ha ancora quotazioni, l'ordine riceve `REJECTED` con `NO_PRICE`. Se manca la chiusura applicabile a un titolo già quotato, l'ordine resta `PENDING` e `orders` lo riprova automaticamente. La chiusura deve essere successiva all'ordine. Prima della chiusura si può usare la seduta del giorno quando viene raccolta. Dopo la chiusura o nei giorni senza seduta si attende almeno quella successiva. Al recupero si usa la chiusura attesa nel ciclo corrente. `pending_price_date` mostra la seduta attesa e `price_date` indica quella effettivamente usata. Generare un UUID e conservarlo per eventuali reinvii.

```sh
order_id=$(python3 -c 'import uuid; print(uuid.uuid4())')
curl -fsS http://localhost:8003/orders -H 'Content-Type: application/json' \
  -d "{\"order_id\":\"$order_id\",\"user_id\":\"$user_id\",\"symbol\":\"AAPL\",\"side\":\"BUY\",\"quantity\":2}"
curl -fsS "http://localhost:8003/orders/$order_id"
curl -fsS "http://localhost:8003/users/$user_id/orders"
curl -fsS "http://localhost:8002/portfolios/$user_id"
curl -i -b cookies.txt -c cookies.txt -X DELETE "http://localhost:8001/users/$user_id"
curl -fsS "http://localhost:8001/users/$user_id/deletion"
```

Se entrambi i tentativi di preparazione gRPC terminano senza risposta, l'ordine diventa definitivamente `FAILED` con `PORTFOLIO_NO_RESPONSE` e il portafoglio resta invariato. Se si perde la risposta dopo la decisione di confermare, `orders` recupera automaticamente da `COMMITTING`. Usare `GET /orders/{order_id}` per seguire entrambi i flussi. Un nuovo ordine dopo `FAILED` richiede un nuovo UUID.

La cancellazione richiede la sessione del titolare e risponde `204` al completamento. Se risponde `202`, un nuovo `DELETE` con la sessione riprende l'operazione. Il logout usa `DELETE /session`, con lo stesso cookie. [Contratti HTTP e gRPC](docs/wiki/README.md#progettazione)

I timeout iniziali sono configurabili con `ORDER_CALL_TIMEOUT_SECONDS` (1 s), `ORDER_TIMEOUT_SECONDS` (5 s condivisi dalle chiamate remote e dalle istruzioni PostgreSQL in `orders`, comprese le attese sui lock), `PORTFOLIO_TIMEOUT_SECONDS` (3 s), `USERS_TIMEOUT_SECONDS` (1 s) e `DELETION_TIMEOUT_SECONDS` (1 s per passo). L'intervallo tra le scansioni degli ordini si configura con `PENDING_ORDER_POLL_SECONDS` (5 s). I limiti di raccolta sono `TWELVE_DATA_MINUTE_LIMIT` e `TWELVE_DATA_DAY_LIMIT`.

## Prove di integrazione

Usare un progetto Compose separato per le prove. Il provider nella configurazione di test restituisce prezzi deterministici e permette di eseguire i test senza una chiave Twelve Data. Fermare prima eventuali servizi sulle stesse porte o configurare porte alternative.

```sh
MARKET_TEST_OPEN_WINDOW=1 docker compose -p dsbd-test --env-file .env.example -f compose.yaml -f tests/compose.yaml up -d --build --wait
TEST_COMPOSE_PROJECT=dsbd-test python3 -m unittest discover -s tests -v
docker compose -p dsbd-test --env-file .env.example -f compose.yaml -f tests/compose.yaml down -v
```

I test usano `USERS_TEST_URL`, `PORTFOLIO_TEST_URL`, `ORDERS_TEST_URL`, `MARKET_TEST_URL` e `PROVIDER_TEST_URL` per porte alternative. `TEST_COMPOSE_PROJECT` indica il progetto isolato in cui i test simulano gli orari della raccolta. `MARKET_TEST_OPEN_WINDOW=1` tiene aperta la finestra simulata e rende disponibile l'ultima chiusura per le prove ordinarie. Le prove sulla seduta utilizzabile impostano orari specifici per controllare la regola di produzione. Le prove coprono anche ordini concorrenti, deduplicazione e cancellazione a cascata.
