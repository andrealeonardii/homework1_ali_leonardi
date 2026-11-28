# Registro delle decisioni del gruppo

Questa pagina è l'indice delle scelte progettuali. Ogni tema ha una pagina breve nella [wiki](wiki/README.md); la motivazione completa resta accanto alla decisione, così si può consultare un solo argomento per volta e riutilizzare il materiale nella relazione.

**Stato attuale:** nessuna scelta architetturale è stata approvata dal gruppo. Le proposte contenute nella consegna non sono decisioni già prese.

**Priorità di progettazione indicata dal gruppo:** discutere in dettaglio [comunicazioni e idempotenza](wiki/progettazione/comunicazioni-idempotenza.md) prima di fissare contratti e implementare gli ordini. Il confronto non approva automaticamente alcun protocollo o meccanismo.

| Tema | Pagina | Stato |
| --- | --- | --- |
| Confini e responsabilità dei servizi | [Servizi](wiki/decisioni/servizi.md) | Da discutere |
| Comunicazioni tra servizi e gestione dei fallimenti | [Comunicazioni](wiki/decisioni/comunicazioni.md) | Da discutere; gRPC `orders` → `portfolio` è un vincolo |
| Linguaggio, framework, database e dati | [Tecnologie e dati](wiki/decisioni/tecnologie-dati.md) | Da discutere |
| Container, volumi, reti e scalabilità | [Infrastruttura](wiki/decisioni/infrastruttura.md) | Da discutere |
| Fonte dei prezzi, raccolta e recupero | [Dati di mercato](wiki/decisioni/dati-mercato.md) | Da discutere |
| Ordini, concorrenza e idempotenza | [Ordini](wiki/decisioni/ordini.md) | Da discutere; gli invarianti sono vincoli |
| Cancellazione utenti e ciclo di vita dei dati | [Utenti](wiki/decisioni/utenti.md) | Da discutere |

Per ogni scelta usare il [modello di decisione](wiki/decisioni/modello.md). Un agente AI presenta alternative con pro e contro e attende la scelta esplicita del gruppo prima di modificare architettura, infrastruttura o codice che dipende da quella scelta. Le [regole di collaborazione](wiki/lavoro-agenti.md) distinguono ciò che può fare autonomamente.
