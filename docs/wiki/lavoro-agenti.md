# Lavoro del gruppo e agenti AI

Queste sono **preferenze del gruppo**, non requisiti aggiuntivi dei docenti. Il [PDF ufficiale](../hw-01-dsbd2026.pdf) resta la fonte dei vincoli; la [sintesi](consegna.md) distingue vincoli, suggerimenti ed esempi. Le istruzioni operative per Codex e gli agenti che leggono `AGENTS.md` sono nel [file alla radice](../../AGENTS.md).

## Il gruppo controlla l'architettura

L'AI non decide da sola suddivisione dei microservizi, responsabilità, contratti e comunicazioni tra servizi, scelta dei database e proprietà dei dati, infrastruttura e Compose, tecnologie, fonte esterna, gestione dei fallimenti, concorrenza, idempotenza o cancellazione utenti. Il gRPC `orders` → `portfolio` è già imposto dalla consegna.

Quando una scelta è necessaria, l'AI presenta opzioni realistiche con **pro, contro, impatto sulla consegna e sul lavoro**. Il gruppo sceglie esplicitamente. Solo allora l'AI registra decisione, motivazione e alternative scartate nella [pagina tematica](decisioni/README.md), aggiorna il [registro](../decisioni.md) e implementa la parte approvata. Le proposte del PDF e dell'AI non equivalgono ad approvazione.

## Codice e ambito

Il backend deve restare leggibile e comprensibile, compatibilmente con i vincoli della consegna e con la dimostrazione dei concetti di sistemi distribuiti. Framework, librerie e pattern sono ammessi e possono migliorare l'architettura; quando ne condizionano la struttura, il gruppo li valuta e approva dopo un confronto di pro e contro. Nessuna tecnologia specifica è già approvata. Non introdurre autenticazione, ruoli, autorizzazioni, cifratura o altre funzionalità di sicurezza non richieste solo per completezza. Gestire comunque con cura credenziali della fonte esterna e integrità dei dati necessari agli invarianti.

La GUI è facoltativa. L'AI può scegliere dettagli di interfaccia per rendere il progetto più facile da provare, ma non può usare il frontend per fissare implicitamente contratti o topologia dei servizi. L'AI può svolgere autonomamente letture, verifiche, documentazione, proposte e dettagli locali già coperti dalle decisioni approvate.

## Materiale successivo dei docenti

Per nuove indicazioni orali o altri materiali didattici, annotare **fonte e data disponibili** e distinguere una precisazione del docente da un'interpretazione o da una scelta del gruppo. Se sembrano cambiare il PDF, segnalare la divergenza prima di alterare requisiti o codice.
