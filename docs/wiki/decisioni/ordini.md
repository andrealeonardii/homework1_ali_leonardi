# Ordini, concorrenza e idempotenza

**Stato:** Da discutere. Gli invarianti sono fissati dalla consegna; il meccanismo per garantirli è una scelta del gruppo.

**Vincolo:** rifiutare ordini senza cash, quantità o prezzo; conservare esito, prezzo e data; applicare ogni ordine al massimo una volta; mantenere cash e quantità non negativi; conservare il cash come capitale iniziale meno acquisti eseguiti più vendite eseguite. Gli invarianti devono valere in assenza di guasti anche con richieste concorrenti e ripetute.

**Questioni del gruppo:** identità dell'ordine e richieste duplicate; dove avviene il controllo e l'aggiornamento atomico; conflitti tra richieste concorrenti; stato dell'ordine durante un fallimento remoto; prove da includere nella relazione.

**Prossimo passo:** l'AI esponga alternative e pro/contro; il gruppo approvi la semantica prima di implementarla. Registrare con il [modello](modello.md).
