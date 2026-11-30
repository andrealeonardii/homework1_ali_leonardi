# Wiki del progetto

Questa wiki è distribuita in pagine Markdown piccole e versionate insieme al codice. Aprire solo la pagina utile al lavoro in corso; l'indice consente agli agenti AI e ai membri del gruppo di evitare di caricare tutta la documentazione ogni volta.

## Fonti e regole

- [Consegna: vincoli e suggerimenti](consegna.md) — sintesi verificata sul [PDF ufficiale](../hw-01-dsbd2026.pdf). In caso di dubbio prevale il PDF.
- [Lavoro del gruppo e agenti AI](lavoro-agenti.md) — confine tra decisioni del gruppo e lavoro autonomo dell'AI. Le istruzioni operative per gli agenti che leggono il repository sono anche in [AGENTS.md](../../AGENTS.md).
- [Strumenti visti a lezione](riferimenti/strumenti-lezione.md) — elenco fornito dal gruppo come riferimento, non come scelta tecnologica approvata.
- [Esempi di codice e lezioni](riferimenti/esempi-docenti.md) — punti utili nei materiali locali e nel repository del docente, con i limiti rispetto all'homework.

## Progettazione

- [Schema a blocchi modificabile (draw.io)](../diagrammi/architettura.drawio) · [anteprima PNG](../diagrammi/architettura.png) — quattro servizi, database dedicati e comunicazioni approvate; i flussi ancora da definire sono evidenziati.
- [Comunicazioni e idempotenza](progettazione/comunicazioni-idempotenza.md) — scheda per esaminare chiamate, duplicati, fallimenti e concorrenza prima di implementare i servizi.
- [Contratti del flusso ordini](progettazione/contratti-ordini.md) — API HTTP e gRPC approvate, compreso il riuso della quotazione nei retry.
- [Contratti di watchlist e dati di mercato](progettazione/contratti-watchlist-prezzi.md) — API approvate per titoli seguiti, consultazione e raccolta OHLCV.
- [Contratto di cancellazione a cascata](progettazione/contratti-cancellazione.md) — API approvate per coordinare i servizi e riprendere l'operazione dopo un guasto.

## Decisioni

I chiarimenti del docente riportati il 30 novembre 2026 sono registrati in [quotazione e ordini in attesa](decisioni/dati-mercato.md#quotazione-per-un-nuovo-ordine) e [preparazione e conferma gRPC](decisioni/comunicazioni.md#preparazione-e-conferma-grpc).

Il [registro](../decisioni.md) indica lo stato di ogni tema. Le pagine tematiche sono in [`decisioni/`](decisioni/README.md) e seguono un [modello comune](decisioni/modello.md). **Una pagina “Da discutere” non autorizza l'implementazione di quella scelta.**

## Verifica e consegna

- [Correzioni e verifiche prima della consegna](verifica-consegna.md) — risultati delle prove, correzioni aperte e verifiche sul commit finale.

## Aggiornamento

Quando il gruppo approva una scelta, aggiornare la sua pagina e il registro nello stesso cambiamento. Collegare poi la parte pertinente della relazione alla pagina di decisione. Aggiungere eventuali indicazioni future dei docenti solo con la fonte e la data, distinguendole dai requisiti del PDF e dalle preferenze del gruppo.

Le pagine tematiche includono anche spunti ricavati dagli appunti delle spiegazioni orali forniti dal gruppo il 27 novembre 2026; la data della lezione non è indicata. Sono materiale per discutere le alternative, non nuove decisioni o sostituzioni del PDF.
