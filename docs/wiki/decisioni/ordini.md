# Ordini, concorrenza e idempotenza

**Stato:** Da discutere. Gli invarianti sono fissati dalla consegna; il meccanismo per garantirli è una scelta del gruppo.

**Vincolo:** rifiutare ordini senza cash, quantità o prezzo; conservare esito, prezzo e data; applicare ogni ordine al massimo una volta; mantenere cash e quantità non negativi; conservare il cash come capitale iniziale meno acquisti eseguiti più vendite eseguite. Gli invarianti devono valere in assenza di guasti anche con richieste concorrenti e ripetute.

**Spunto dalle spiegazioni orali:** se due istanze di `orders` usano ciascuna uno stato locale, per esempio un database SQLite distinto o la memoria del processo, i dati possono divergere. Il gruppo deve motivare dove risiedono stato e coordinamento; l'esempio non vieta SQLite in generale.

**Materiale per il confronto:** [`ticket-office-extended`](../riferimenti/esempi-docenti.md) mostra una chiave di idempotenza salvata con una prenotazione e un client che ritenta dopo una risposta persa. L'ordine richiede anche la chiamata gRPC e la protezione degli invarianti del portafoglio.

**Metodo prima del codice:** applicare la [scheda sulle comunicazioni e sull'idempotenza](../progettazione/comunicazioni-idempotenza.md) sia alla richiesta del client sia alla chiamata gRPC verso `portfolio`. Registrare qui l'identità dell'ordine, la risposta ai duplicati e la gestione della concorrenza solo dopo la scelta del gruppo.

**Questioni del gruppo:** identità dell'ordine e richieste duplicate; dove avviene il controllo e l'aggiornamento atomico; conflitti tra richieste concorrenti; stato dell'ordine durante un fallimento remoto; prove da includere nella relazione.

**Prossimo passo:** l'AI esponga alternative e pro/contro; il gruppo approvi la semantica prima di implementarla. Registrare con il [modello](modello.md).
