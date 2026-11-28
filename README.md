# Homework 1 — Paper Trading (DSBD 2026/27)

Repository del gruppo per l'Homework 1 di Distributed Systems and Big Data. La [consegna ufficiale](docs/hw-01-dsbd2026.pdf) è la fonte dei requisiti.

Il progetto è nella fase di progettazione. Il gruppo ha scelto quattro microservizi con Python, FastAPI, SQLAlchemy e un'istanza PostgreSQL dedicata per servizio. La fonte dei prezzi è Twelve Data.

## Architettura

![Schema a blocchi dei quattro microservizi, dei database dedicati e delle comunicazioni](docs/diagrammi/architettura.png)

[Schema modificabile in draw.io](docs/diagrammi/architettura.drawio)

## Documentazione di progetto

- [Wiki del progetto](docs/wiki/README.md): pagine brevi per requisiti, metodo di lavoro e decisioni.
- [Registro delle decisioni](docs/decisioni.md): stato e collegamenti alle scelte architetturali.
- [Regole per agenti AI](AGENTS.md): istruzioni nel repository per gli agenti che lavorano al progetto.

Le istruzioni di avvio, configurazione, API e prove con `curl` o script saranno aggiunte qui con il primo incremento eseguibile. La GUI non è richiesta dalla consegna; un eventuale frontend servirà solo alla consultazione e alle prove.
