"use strict";

const $ = (id) => document.getElementById(id);
const retiredAccountKey = "paper-trading.account";
const ordersKey = "paper-trading.pending";
const finalStatus = new Set(["EXECUTED", "REJECTED", "FAILED"]);
const automaticStatus = new Set(["IN_PROGRESS", "PENDING", "COMMITTING", "RECOVERING"]);
const orderLabels = {
  EXECUTED: ["Eseguito", "good"], REJECTED: ["Rifiutato", "bad"],
  IN_PROGRESS: ["In corso", "wait"], PENDING: ["In attesa della quotazione", "wait"],
  COMMITTING: ["In conferma", "wait"], RECOVERING: ["In recupero", "wait"],
  FAILED: ["Fallito", "bad"],
  NOT_CONFIRMED: ["Invio da confermare", "wait"],
};
const collectionLabels = {
  OK: ["Disponibile", "good"], PENDING: ["In raccolta", "wait"],
  DEFERRED: ["Rinviata", "wait"], FAILED: ["Raccolta fallita", "bad"],
  NOT_COLLECTED: ["In attesa", "wait"], UNKNOWN: ["Prezzo non leggibile", "bad"],
};
const reasons = {
  NO_PRICE: "Il titolo non ha ancora una quotazione. Aggiungilo alla watchlist e attendi la raccolta programmata.",
  PRICE_PENDING: "Ordine in attesa della chiusura della seduta.",
  PORTFOLIO_NO_RESPONSE: "Portafoglio irraggiungibile durante la preparazione. L’ordine non è stato applicato.",
  INSUFFICIENT_CASH: "Saldo insufficiente.",
  INSUFFICIENT_QUANTITY: "Quantità posseduta insufficiente.",
  PORTFOLIO_NOT_FOUND: "Portafoglio non trovato.",
  USER_NOT_FOUND: "Utente non trovato. Registrati di nuovo.",
  USER_DELETION_IN_PROGRESS: "La cancellazione di questo utente è in corso.",
  USER_WRITE_BLOCKED: "Operazione bloccata durante la cancellazione.",
  EMAIL_ALREADY_REGISTERED: "Questa email è già registrata. Accedi con il tuo account.",
  INVALID_CREDENTIALS: "Email o password non valide.",
  LOGIN_REQUIRED: "La sessione è scaduta. Accedi di nuovo.",
  REGISTRATION_INCOMPLETE: "Registrazione in sospeso. Reinvia il modulo con gli stessi dati.",
  PROFILE_FORBIDDEN: "Non puoi eseguire operazioni sul profilo di un altro utente.",
  ORDER_ID_CONFLICT: "Questo identificativo è già associato a un altro ordine.",
  DEPENDENCY_UNAVAILABLE: "Un servizio è temporaneamente irraggiungibile.",
  NETWORK_ERROR: "Connessione alla piattaforma interrotta.",
  PORTFOLIO_CONTRACT_ERROR: "Non è stato possibile confermare l’esito con il portafoglio.",
};
const integer = new Intl.NumberFormat("it-IT");
const decimal = new Intl.NumberFormat("it-IT", { useGrouping: "always", minimumFractionDigits: 2, maximumFractionDigits: 6 });
const sessionDate = new Intl.DateTimeFormat("it-IT", { dateStyle: "medium", timeZone: "UTC" });
let account = null;
let pending = read(ordersKey, {});
let portfolio = null;
let watchlist = null;
let orders = [];
let refreshSequence = 0;
let sendingOrder = false;
let view = 0;

function read(key, fallback) {
  try {
    return JSON.parse(localStorage.getItem(key)) ?? fallback;
  } catch {
    return fallback;
  }
}

function save(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // The current session still works if browser storage is unavailable.
  }
}

function make(tag, content = "", className = "") {
  const node = document.createElement(tag);
  node.textContent = content;
  if (className) node.className = className;
  return node;
}

function message(id, text, isError = false) {
  const el = $(id);
  el.textContent = text;
  el.classList.toggle("error", isError);
}

function errorText(error) {
  if (error.status === 422) return "Controlla i dati inseriti.";
  return reasons[error.message] ?? "L’operazione non è riuscita. Riprova.";
}

async function api(path, method = "GET", data) {
  const current = view;
  let reply;
  try {
    reply = await fetch(`/api/${path}`, {
      method,
      headers: data === undefined ? {} : { "Content-Type": "application/json" },
      body: data === undefined ? undefined : JSON.stringify(data),
      signal: AbortSignal.timeout(10000),
    });
  } catch {
    throw new Error("NETWORK_ERROR");
  }
  if (reply.status === 204) return null;
  const payload = await reply.json().catch(() => null);
  if (!reply.ok || payload === null) {
    const error = new Error(payload?.reason ?? "API_ERROR");
    error.status = reply.status;
    const deletingProfile = method === "DELETE" && path.startsWith("users/users/");
    if (reply.status === 401 && payload?.reason === "LOGIN_REQUIRED" && account && current === view && !deletingProfile) {
      switchView(null);
      message("login-message", errorText(error), true);
    }
    throw error;
  }
  return payload;
}

function cash(value) {
  return `${decimal.format(Number(value))} USD`;
}

function date(value) {
  return value ? sessionDate.format(new Date(`${value}T00:00:00Z`)) : "—";
}

function badge(entry) {
  const [label, style] = entry;
  return make("span", label, `status ${style}`);
}

function button(text, className, onClick) {
  const result = make("button", text, `button small ${className}`);
  result.type = "button";
  result.addEventListener("click", onClick);
  return result;
}

function table(target, headers, rows, emptyText) {
  if (!rows.length) {
    target.replaceChildren(make("p", emptyText, "empty"));
    return;
  }
  const wrapper = make("div", "", "table-scroll");
  const result = make("table");
  result.setAttribute("role", "table");
  const heading = result.createTHead().insertRow();
  heading.setAttribute("role", "row");
  for (const header of headers) {
    const cell = make("th", header);
    cell.scope = "col";
    heading.append(cell);
  }
  const body = result.createTBody();
  body.setAttribute("role", "rowgroup");
  for (const row of rows) {
    const entry = body.insertRow();
    entry.setAttribute("role", "row");
    for (const [index, value] of row.entries()) {
      const cell = entry.insertCell();
      cell.setAttribute("role", "cell");
      cell.dataset.label = headers[index];
      if (Array.isArray(value)) cell.append(...value);
      else cell.append(value);
    }
  }
  wrapper.append(result);
  target.replaceChildren(wrapper);
}

function renderPortfolio() {
  $("cash").textContent = portfolio ? cash(portfolio.cash) : "—";
  if (!portfolio) {
    $("positions").replaceChildren(make("p", "Posizioni non disponibili.", "empty"));
    return;
  }
  const rows = Object.entries(portfolio.positions).sort(([a], [b]) => a.localeCompare(b)).map(
    ([symbol, quantity]) => [make("span", symbol, "symbol"), make("span", integer.format(quantity), "numeric")],
  );
  table($("positions"), ["Titolo", "Azioni"], rows, "Non hai ancora posizioni.");
}

function selectSymbol(symbol) {
  $("order-symbol").value = symbol;
  $("order-symbol").focus();
}

function renderWatchlist() {
  if (!watchlist) {
    $("watchlist").replaceChildren(make("p", "Watchlist non disponibile.", "empty"));
    return;
  }
  const rows = watchlist.map((item) => {
    const symbol = make("button", item.symbol, "click-symbol");
    symbol.type = "button";
    symbol.disabled = !item.quote;
    symbol.setAttribute("aria-label", `Usa ${item.symbol} in un ordine`);
    symbol.addEventListener("click", () => selectSymbol(item.symbol));
    const price = item.quote ? [
      make("span", cash(item.quote.close), "numeric"),
      make("small", date(item.quote.price_date), "note numeric"),
    ] : "—";
    const status = item.quoteError ? "UNKNOWN" : item.quote?.collection_status ?? item.collection_status;
    const collection = status === "PENDING" && !item.has_history
      ? ["Prima raccolta in attesa", "wait"]
      : (collectionLabels[status] ?? collectionLabels.UNKNOWN);
    const states = [badge(collection)];
    if (item.quote?.stale) states.push(make("small", "Chiusura precedente", "note warning"));
    const remove = button("Rimuovi", "quiet", () => removeSymbol(item.symbol, remove));
    remove.setAttribute("aria-label", `Rimuovi ${item.symbol} dalla watchlist`);
    return [symbol, price, states, remove];
  });
  table($("watchlist"), ["Titolo", "Chiusura", "Raccolta", "Azioni"], rows, "Non segui ancora titoli. Aggiungine uno per iniziare.");
}

function renderOrders() {
  const displayed = new Map(orders.map((order) => [order.order_id, order]));
  for (const order of Object.values(pending)) {
    if (order.user_id === account?.user_id && !displayed.has(order.order_id)) {
      displayed.set(order.order_id, { ...order, status: "NOT_CONFIRMED" });
    }
  }
  const rows = Array.from(displayed.values(), (order) => {
    const status = [badge(orderLabels[order.status] ?? orderLabels.NOT_CONFIRMED)];
    if (order.reason) status.push(make("small", reasons[order.reason] ?? order.reason, "note"));
    const price = order.price == null ? "—" : [
      make("span", cash(order.price), "numeric"), make("small", date(order.price_date), "note numeric"),
    ];
    if (order.pending_price_date) {
      status.push(make("small", `Seduta attesa · ${date(order.pending_price_date)}`, "note numeric"));
    }
    const retry = finalStatus.has(order.status) || automaticStatus.has(order.status) ? "" : button("Riprova", "secondary", (event) => {
      const trigger = event.currentTarget;
      trigger.disabled = true;
      sendOrder(order).finally(() => { trigger.disabled = false; });
    });
    if (retry) retry.setAttribute("aria-label", `Riprova ordine ${order.symbol}`);
    return [
      make("span", order.symbol, "symbol"), order.side === "BUY" ? "Acquisto" : "Vendita",
      integer.format(order.quantity), price, status, retry,
    ];
  });
  table($("orders"), ["Titolo", "Lato", "Azioni", "Prezzo e data", "Esito", ""], rows, "Non hai ancora inviato ordini.");
}

async function readWatchlist(user) {
  const { items } = await api(`market/users/${user}/watchlist`);
  return Promise.all(items.map(async (item) => {
    try {
      const quote = await api(`market/quotes/${encodeURIComponent(item.symbol)}/latest`);
      return { ...item, quote };
    } catch (error) {
      return { ...item, quoteError: error.message !== "NO_PRICE" };
    }
  }));
}

async function refresh() {
  if (!account || account.deleting) return;
  const user = account.user_id;
  const current = view;
  const sequence = ++refreshSequence;
  $("refresh").disabled = true;
  const result = await Promise.allSettled([
    api(`portfolio/portfolios/${user}`), readWatchlist(user), api(`orders/users/${user}/orders`),
  ]);
  if (current !== view || sequence !== refreshSequence) return;
  $("refresh").disabled = false;
  const [wallet, watch, history] = result;
  if (wallet.status === "fulfilled") portfolio = wallet.value;
  if (watch.status === "fulfilled") watchlist = watch.value;
  if (history.status === "fulfilled") {
    orders = history.value;
    for (const order of orders) {
      if (finalStatus.has(order.status)) delete pending[order.order_id];
    }
    save(ordersKey, pending);
  }
  renderPortfolio();
  renderWatchlist();
  renderOrders();
  const names = ["portafoglio", "watchlist", "ordini"];
  const failed = names.filter((_, index) => result[index].status === "rejected");
  message("dashboard-message", failed.length ? `Aggiornamento non riuscito per: ${failed.join(", ")}.` : "", true);
}

function switchView(newAccount, focus = true) {
  if ($("delete-dialog").open) $("delete-dialog").close();
  account = newAccount;
  view += 1;
  sendingOrder = false;
  portfolio = null;
  watchlist = null;
  orders = [];
  $("registration").hidden = Boolean(account);
  $("dashboard").hidden = !account;
  $("trading-content").hidden = Boolean(account?.deleting);
  $("refresh").hidden = Boolean(account?.deleting);
  $("order-submit").disabled = false;
  $("watch-submit").disabled = false;
  $("watch-form").reset();
  $("order-form").reset();
  $("order-submit").textContent = "Invia acquisto";
  if (account) {
    $("account-email").textContent = `${account.first_name} ${account.last_name} · ${account.email}`;
    $("delete-account").textContent = account.deleting ? "Riprendi cancellazione" : "Elimina profilo";
    for (const id of ["dashboard-message", "watch-message", "order-message"]) message(id, "");
    $("cash").textContent = "—";
    for (const id of ["positions", "watchlist", "orders"]) {
      $(id).replaceChildren(make("p", "Caricamento…", "empty"));
    }
    if (focus) $("board-title").focus();
    if (account.deleting) message("dashboard-message", "Cancellazione in corso. Riprendila per completarla.");
    else refresh();
  } else {
    showAccess(false, focus);
  }
}

function showAccess(register, focus = true) {
  $("signup-panel").hidden = !register;
  $("login-panel").hidden = register;
  message("login-message", "");
  message("register-message", "");
  if (focus) $(register ? "first-name" : "login-email").focus();
}

function normalizedSymbol(input) {
  const value = input.value.trim().toUpperCase();
  if (!/^[A-Z0-9][A-Z0-9.\-]{0,19}$/.test(value)) throw new Error("INVALID_SYMBOL");
  return value;
}

$("register-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.currentTarget));
  $("register-submit").disabled = true;
  message("register-message", "Apertura del portafoglio…");
  try {
    await api("users/users", "POST", data);
    $("register-form").reset();
    showAccess(false, false);
    $("login-email").value = data.email.trim();
    $("login-password").focus();
    message("login-message", "Registrazione completata. Accedi al portafoglio.");
  } catch (error) {
    const recovery = error.status === 503 || error.message === "NETWORK_ERROR";
    message("register-message", `${errorText(error)}${recovery ? " Puoi riprovare con gli stessi dati." : ""}`, true);
  } finally {
    $("register-submit").disabled = false;
  }
});

$("show-registration").addEventListener("click", () => showAccess(true));
$("show-login").addEventListener("click", () => showAccess(false));

$("login-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  $("login-submit").disabled = true;
  message("login-message", "Accesso in corso…");
  try {
    const user = await api("users/session", "POST", Object.fromEntries(new FormData(form)));
    form.reset();
    switchView(user);
  } catch (error) {
    message("login-message", errorText(error), true);
  } finally {
    $("login-submit").disabled = false;
  }
});

$("logout").addEventListener("click", async () => {
  $("logout").disabled = true;
  try {
    await api("users/session", "DELETE");
    switchView(null);
    message("login-message", "Sei uscito dal tuo account.");
  } catch (error) {
    message("dashboard-message", errorText(error), true);
  } finally {
    $("logout").disabled = false;
  }
});

const deleteDialog = $("delete-dialog");
const confirmDelete = $("confirm-delete");
const cancelDelete = $("cancel-delete");

$("delete-account").addEventListener("click", () => {
  if (!account || deleteDialog.open) return;
  $("delete-title").textContent = account.deleting
    ? "Completare la cancellazione del profilo?"
    : "Sei sicuro di voler eliminare il profilo?";
  message("delete-message", "");
  deleteDialog.showModal();
});

cancelDelete.addEventListener("click", () => deleteDialog.close());
deleteDialog.addEventListener("cancel", (event) => {
  if (confirmDelete.disabled) event.preventDefault();
});

confirmDelete.addEventListener("click", async () => {
  if (!account || !deleteDialog.open || confirmDelete.disabled) return;
  const user = account.user_id;
  const current = view;
  confirmDelete.disabled = true;
  cancelDelete.disabled = true;
  message("delete-message", "Cancellazione in corso…");
  const deleted = () => {
    for (const [id, order] of Object.entries(pending)) {
      if (order.user_id === user) delete pending[id];
    }
    save(ordersKey, pending);
    switchView(null);
    message("login-message", "Profilo eliminato.");
  };
  try {
    const result = await api(`users/users/${user}`, "DELETE");
    if (current !== view) return;
    if (result === null) deleted();
    else switchView({ ...account, deleting: true }, false);
  } catch (error) {
    const operation = await api(`users/users/${user}/deletion`).catch(() => null);
    if (current !== view) return;
    if (operation?.state === "DELETED") deleted();
    else if (operation?.state === "DELETING" && error.status !== 401) switchView({ ...account, deleting: true }, false);
    else if (error.status === 401) {
      switchView(null);
      message("login-message", errorText(error), true);
    } else message("delete-message", errorText(error), true);
  } finally {
    confirmDelete.disabled = false;
    cancelDelete.disabled = false;
  }
});

$("refresh").addEventListener("click", refresh);

$("watch-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const current = view;
  const user = account.user_id;
  const submit = $("watch-submit");
  submit.disabled = true;
  try {
    const symbol = normalizedSymbol($("watch-symbol"));
    await api(`market/users/${user}/watchlist/${encodeURIComponent(symbol)}`, "PUT");
    if (current !== view) return;
    $("watch-symbol").value = "";
    message("watch-message", `${symbol} è nella watchlist.`);
    await refresh();
  } catch (error) {
    if (current === view) message("watch-message", error.message === "INVALID_SYMBOL"
      ? "Inserisci un simbolo valido, per esempio AAPL." : errorText(error), true);
  } finally {
    if (current === view) submit.disabled = false;
  }
});

async function removeSymbol(symbol, trigger) {
  const current = view;
  const user = account.user_id;
  trigger.disabled = true;
  try {
    await api(`market/users/${user}/watchlist/${encodeURIComponent(symbol)}`, "DELETE");
    if (current !== view) return;
    message("watch-message", `${symbol} rimosso.`);
    await refresh();
    $("watch-symbol").focus();
  } catch (error) {
    if (current === view) message("watch-message", errorText(error), true);
  } finally {
    trigger.disabled = false;
  }
}

$("order-form").addEventListener("change", () => {
  const buy = new FormData($("order-form")).get("side") === "BUY";
  $("order-submit").textContent = buy ? "Invia acquisto" : "Invia vendita";
});

$("order-form").addEventListener("submit", (event) => {
  event.preventDefault();
  let symbol;
  try {
    symbol = normalizedSymbol($("order-symbol"));
  } catch {
    message("order-message", "Inserisci un simbolo valido, per esempio AAPL.", true);
    return;
  }
  const quantity = $("quantity").valueAsNumber;
  if (!Number.isSafeInteger(quantity) || quantity < 1) {
    message("order-message", "Inserisci un numero intero positivo di azioni.", true);
    return;
  }
  const side = new FormData($("order-form")).get("side");
  sendOrder({ order_id: crypto.randomUUID(), user_id: account.user_id, symbol, side, quantity });
});

async function sendOrder(order) {
  if (!account || account.user_id !== order.user_id || sendingOrder) return;
  const current = view;
  const { order_id, user_id, symbol, side, quantity } = order;
  const data = { order_id, user_id, symbol, side, quantity };
  sendingOrder = true;
  $("order-submit").disabled = true;
  pending[order_id] = data;
  save(ordersKey, pending);
  message("order-message", "Invio dell’ordine…");
  try {
    const result = await api("orders/orders", "POST", data);
    if (finalStatus.has(result.status)) delete pending[order_id];
    save(ordersKey, pending);
    if (current !== view) return;
    orders = [result, ...orders.filter((item) => item.order_id !== order_id)];
    if (result.status === "EXECUTED") {
      message("order-message", `Ordine eseguito a ${cash(result.price)} · ${date(result.price_date)}.`);
    } else if (result.status === "REJECTED") {
      message("order-message", reasons[result.reason] ?? "Ordine rifiutato.", true);
    } else if (result.status === "FAILED") {
      message("order-message", reasons[result.reason] ?? "Ordine fallito.", true);
    } else if (result.status === "PENDING") {
      message("order-message", "Ordine in attesa. Riprenderà quando sarà disponibile la chiusura prevista.");
    } else if (automaticStatus.has(result.status)) {
      message("order-message", "Il sistema sta completando l’ordine automaticamente.");
    } else {
      message("order-message", "Esito in attesa. Usa Riprova nella lista per reinviare lo stesso ordine.");
    }
  } catch (error) {
    if (error.status >= 400 && error.status < 500) delete pending[order_id];
    save(ordersKey, pending);
    if (current !== view) return;
    const retry = pending[order_id] ? " Usa Riprova nella lista per reinviare lo stesso ordine." : "";
    message("order-message", `${errorText(error)}${retry}`, true);
  } finally {
    if (current === view) {
      sendingOrder = false;
      $("order-submit").disabled = false;
      renderOrders();
      await refresh();
    }
  }
}

try {
  localStorage.removeItem(retiredAccountKey);
} catch {
  // Storage may be disabled in the browser.
}
api("users/session").then((user) => switchView(user, false)).catch((error) => {
  if (error.status !== 401) message("login-message", errorText(error), true);
});

setInterval(() => {
  if (account && !document.hidden && (orders.some((order) => automaticStatus.has(order.status)) ||
      watchlist?.some((item) => ["PENDING", "DEFERRED", "FAILED"].includes(item.collection_status)))) {
    refresh();
  }
}, 8000);
