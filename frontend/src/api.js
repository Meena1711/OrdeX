const API_BASE = import.meta.env.VITE_API_BASE || "";

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options);
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      msg = data.detail || msg;
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  return res.json();
}

export const api = {
  health: () => request("/api/health"),
  getCatalog: (search = "") =>
    request(`/api/catalog${search ? `?search=${encodeURIComponent(search)}` : ""}`),
  addCatalogProduct: (payload) =>
    request("/api/catalog", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  getCustomers: () => request("/api/customers"),
  addCustomer: (payload) =>
    request("/api/customers", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  updateCustomer: (customerId, payload) =>
    request(`/api/customers/${customerId}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  listOrders: () => request("/api/orders"),
  getOrder: (orderId) => request(`/api/orders/${orderId}`),
  intakeOrder: ({ text, languageHint, file }) => {
    const form = new FormData();
    form.append("text", text || "");
    form.append("language_hint", languageHint || "Auto");
    if (file) {
      form.append("file", file);
    }
    return request("/api/orders/intake", { method: "POST", body: form });
  },
  followupOrder: (orderId, text) =>
    request(`/api/orders/${orderId}/followup`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    }),
  updateOrder: (orderId, payload) =>
    request(`/api/orders/${orderId}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  confirmOrder: (orderId) =>
    request(`/api/orders/${orderId}/confirm`, { method: "POST" }),
  deleteOrder: (orderId) =>
    request(`/api/orders/${orderId}`, { method: "DELETE" }),
  exportCsvUrl: (orderId) => `${API_BASE}/api/orders/${orderId}/export`,
};

