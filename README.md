# Homework 1 — Paper Trading (DSBD 2026/27)

Applicazione a microservizi per provare acquisti e vendite con capitale virtuale e chiusure giornaliere di mercato. [Consegna ufficiale](docs/hw-01-dsbd2026.pdf) · [Relazione](REPORT.md) · [Wiki del progetto](docs/wiki/README.md) · [Decisioni](docs/decisioni.md)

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

La porta gRPC `50051` è raggiungibile dagli altri servizi sulla rete Compose. Le quattro password in `.env.example` sono per lo sviluppo locale. La chiave Twelve Data va in `.env`. `docker compose down` ferma i servizi conservando i dati. Su un volume precedente, `users` preserva gli UUID quando aggiunge l'unicità dell'email. Se erano state salvate email duplicate, risolverle prima di aggiornare.

Su un host Docker con le reti automatiche esaurite, verificare che le sottoreti nell'esempio siano libere e avviare con `docker compose -f compose.yaml -f compose.networks.example.yaml up -d --build`. [Esempio di override](compose.networks.example.yaml)

## Interfaccia web facoltativa

Dopo aver avviato i servizi con Compose, eseguire `python3 ui/serve.py` sullo stesso host e aprire `http://127.0.0.1:8080`. L'interfaccia permette di registrarsi con un'email, vedere saldo e posizioni, gestire la watchlist e inviare ordini di acquisto e vendita. Nella lista degli ordini sono visibili esito, prezzo e data della chiusura. Il pulsante **Riprova** reinvia lo stesso UUID se l'esito resta incerto.

Il server della UI ascolta solo sulla macchina locale. Se i servizi sono su un host remoto, aprire la pagina da una porta `8080` inoltrata verso quell'host. Usare `--port` per cambiare la porta della UI. Se le porte delle API differiscono da quelle predefinite, passare al comando gli stessi valori di `USERS_PORT`, `PORTFOLIO_PORT`, `ORDERS_PORT` e `MARKET_DATA_PORT` usati da Compose.

## Prova delle API

Registrare l'utente. La risposta contiene `user_id`, da copiare nei comandi successivi. Il portafoglio da 10.000 USD è già aperto al ritorno di `201`. Se la chiamata risponde `503`, reinviare la stessa email per riprendere con lo stesso UUID.

```sh
curl -fsS http://localhost:8001/users -H 'Content-Type: application/json' \
  -d '{"email":"demo@example.org"}'
user_id='<user_id ricevuto>'
curl -fsS "http://localhost:8002/portfolios/$user_id"
curl -fsS -X PUT "http://localhost:8004/users/$user_id/watchlist/AAPL"
curl -fsS "http://localhost:8004/users/$user_id/watchlist"
curl -fsS http://localhost:8004/quotes/AAPL/latest
curl -fsS 'http://localhost:8004/quotes/AAPL/average?sessions=5'
```

Il recupero dello storico avviene dopo il `PUT` e il suo stato è consultabile nella watchlist. Un nuovo ordine chiede a `market-data` di recuperare la seduta attesa, se manca. Se il recupero fallisce, usa l'ultima chiusura salvata con la sua data. Se il database non contiene alcuna chiusura, l'ordine viene rifiutato con `NO_PRICE`. Generare un UUID e conservarlo per eventuali reinvii.

```sh
order_id=$(python3 -c 'import uuid; print(uuid.uuid4())')
curl -fsS http://localhost:8003/orders -H 'Content-Type: application/json' \
  -d "{\"order_id\":\"$order_id\",\"user_id\":\"$user_id\",\"symbol\":\"AAPL\",\"side\":\"BUY\",\"quantity\":2}"
curl -fsS "http://localhost:8003/orders/$order_id"
curl -fsS "http://localhost:8003/users/$user_id/orders"
curl -fsS "http://localhost:8002/portfolios/$user_id"
curl -i -X DELETE "http://localhost:8001/users/$user_id"
curl -fsS "http://localhost:8001/users/$user_id/deletion"
```

Un ordine `UNCERTAIN` si può riprovare con lo stesso UUID e gli stessi dati. Se un ordine in corso raggiunge `portfolio` dopo la pulizia, il client riceve `409 USER_WRITE_BLOCKED`. La cancellazione risponde `204` al completamento. Se risponde `202`, un nuovo `DELETE` riprende l'operazione. Per dettagli su storico, rimozione dalla watchlist e codici di errore, consultare i [contratti](docs/wiki/README.md#progettazione).

I timeout iniziali sono configurabili con `ORDER_CALL_TIMEOUT_SECONDS` (1 s), `ORDER_TIMEOUT_SECONDS` (5 s), `MARKET_REFRESH_TIMEOUT_SECONDS` (0,55 s per il recupero su richiesta), `PORTFOLIO_TIMEOUT_SECONDS` (3 s), `USERS_TIMEOUT_SECONDS` (1 s) e `DELETION_TIMEOUT_SECONDS` (1 s per passo). I limiti di raccolta configurabili sono `TWELVE_DATA_MINUTE_LIMIT` e `TWELVE_DATA_DAY_LIMIT`.

## Prove di integrazione

Usare un progetto Compose separato per le prove. Il provider nella configurazione di test restituisce prezzi deterministici e permette di eseguire i test senza una chiave Twelve Data. Fermare prima eventuali servizi sulle stesse porte o configurare porte alternative.

```sh
docker compose -p dsbd-test --env-file .env.example -f compose.yaml -f tests/compose.yaml up -d --build --wait
python3 -m unittest discover -s tests -v
docker compose -p dsbd-test --env-file .env.example -f compose.yaml -f tests/compose.yaml down -v
```

I test usano `USERS_TEST_URL`, `PORTFOLIO_TEST_URL`, `ORDERS_TEST_URL`, `MARKET_TEST_URL` e `PROVIDER_TEST_URL` per porte alternative. Verificano registrazione, raccolta dei prezzi, ordini concorrenti, deduplicazione e cancellazione a cascata.
