# Utenti e cancellazione

**Cancellazione a cascata approvata il 28 novembre 2026**

**Vincolo:** la piattaforma permette registrazione e cancellazione dell'utente. Il PDF chiede esplicitamente al gruppo di decidere e spiegare che cosa accade al portafoglio quando l'utente viene cancellato.

## Alternative discusse

| Alternativa | Vantaggio | Costo |
| --- | --- | --- |
| Disattivare l'utente e conservare portafoglio ed esiti | Gli ordini già registrati restano verificabili. | I servizi conservano lo stato di un utente disattivato e devono tenerne conto nelle operazioni successive. |
| Cancellazione a cascata | La cancellazione rimuove anche i dati associati all'utente. | Serve coordinare più servizi. Diventa più difficile ricostruire la storia degli ordini. |

## Scelta del gruppo

Un membro del gruppo ha confermato in conversazione il 28 novembre 2026 la **cancellazione a cascata**. L'operazione rimuove l'utente e i dati associati nei servizi che possiedono portafoglio, ordini e watchlist. I dati di mercato sono condivisi per simbolo e data. [Responsabilità dei servizi](servizi.md)

## Conseguenze e verifica

La verifica deve includere una cancellazione completata, il guasto di un servizio durante la cancellazione e la ripetizione della richiesta. Gli ordini in corso e i retry vanno coordinati con la cancellazione per evitare che ricreino dati già rimossi. Il dettaglio del coordinamento e della ripresa dopo un guasto va definito nel disegno delle chiamate di cancellazione.
