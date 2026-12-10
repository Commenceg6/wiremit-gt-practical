// Wiremit Transfers web page. Plain JavaScript, no framework.
// Text from the API is always set with textContent (never innerHTML),
// so a name containing HTML is shown as text instead of being run.

const customerSelect = document.getElementById("customer");
const recipientSelect = document.getElementById("recipient");
const amountInput = document.getElementById("amount");
const sendButton = document.getElementById("send-button");
const message = document.getElementById("message");
const statusFilter = document.getElementById("status-filter");
const tableBody = document.getElementById("transfers");
const emptyText = document.getElementById("empty");

let recipientNames = {}; // recipient id -> name, for the selected customer

// Calls the API and returns the JSON body. Throws an Error with the API's
// message if the response isn't 2xx.
async function api(path, options = {}) {
  const response = await fetch(path, options);
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || `Request failed (${response.status})`);
  return body;
}

function showMessage(text, kind) {
  message.textContent = text;
  message.className = kind;
}

function cell(text, className = "") {
  const td = document.createElement("td");
  td.textContent = text;
  td.className = className;
  return td;
}

async function loadCustomers() {
  const customers = await api("/customers");
  for (const c of customers) {
    customerSelect.add(new Option(c.fullName, c.id));
  }
  await loadCustomer();
}

// Runs when the page loads and whenever a different customer is picked.
async function loadCustomer() {
  const customerId = customerSelect.value;
  const name = customerSelect.selectedOptions[0].textContent;
  document.getElementById("history-title").textContent = `Transfers for ${name}`;
  showMessage("", "");

  const recipients = await api(`/customers/${customerId}/recipients`);
  recipientSelect.replaceChildren();
  recipientNames = {};
  for (const r of recipients) {
    recipientSelect.add(new Option(`${r.fullName} (${r.countryCode})`, r.id));
    recipientNames[r.id] = r.fullName;
  }
  if (recipients.length === 0) {
    recipientSelect.add(new Option("No saved recipients", ""));
  }
  sendButton.disabled = recipients.length === 0;

  await loadTransfers();
}

async function loadTransfers() {
  const status = statusFilter.value;
  const query = status ? `?status=${status}` : "";
  const transfers = await api(`/customers/${customerSelect.value}/transfers${query}`);

  tableBody.replaceChildren();
  for (const t of transfers) {
    const row = document.createElement("tr");
    row.append(
      cell(t.id),
      cell(new Date(t.createdAt).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" })),
      cell(recipientNames[t.recipientId] || `#${t.recipientId}`),
      cell(t.amount, "num"),
      cell(t.fee, "num"),
      cell(t.total, "num"),
    );

    const statusCell = document.createElement("td");
    const badge = document.createElement("span");
    badge.className = `status ${t.status}`;
    badge.textContent = t.status.toLowerCase();
    statusCell.append(badge);
    row.append(statusCell);

    const actionCell = document.createElement("td");
    if (t.status === "PENDING") {
      const button = document.createElement("button");
      button.className = "cancel";
      button.textContent = "Cancel";
      button.addEventListener("click", () => cancelTransfer(t.id));
      actionCell.append(button);
    }
    row.append(actionCell);
    tableBody.append(row);
  }
  emptyText.hidden = transfers.length > 0;
}

async function sendTransfer(event) {
  event.preventDefault();
  sendButton.disabled = true;
  try {
    const transfer = await api("/transfers", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        customerId: Number(customerSelect.value),
        recipientId: Number(recipientSelect.value),
        amount: amountInput.value.trim(), // sent as a string so the exact digits arrive
      }),
    });
    showMessage(`Transfer ${transfer.id} created: ${transfer.amount} + ${transfer.fee} fee = USD ${transfer.total}`, "ok");
    amountInput.value = "";
    await loadTransfers();
  } catch (error) {
    showMessage(error.message, "error");
  } finally {
    sendButton.disabled = false;
  }
}

async function cancelTransfer(id) {
  if (!confirm(`Cancel transfer ${id}? This can't be undone.`)) return;
  try {
    await api(`/transfers/${id}/cancel`, { method: "PATCH" });
    showMessage(`Transfer ${id} cancelled.`, "ok");
  } catch (error) {
    showMessage(error.message, "error"); // e.g. 409 if it was paid in the meantime
  }
  await loadTransfers();
}

customerSelect.addEventListener("change", loadCustomer);
statusFilter.addEventListener("change", loadTransfers);
document.getElementById("send-form").addEventListener("submit", sendTransfer);

loadCustomers().catch((error) => showMessage(`Could not load data: ${error.message}`, "error"));
