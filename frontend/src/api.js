const API_BASE = import.meta.env.VITE_API_BASE || "";
const TOKEN_KEY = "ordex_token";

export const authStore = {
  get: () => localStorage.getItem(TOKEN_KEY) || "",
  set: (token) => localStorage.setItem(TOKEN_KEY, token),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

async function request(path, options = {}) {
  const token = authStore.get();
  const headers = { ...(options.headers || {}) };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    if (res.status === 401) {
      authStore.clear();
    }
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
  signup: (payload) =>
    request("/api/auth/signup", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  signin: (payload) =>
    request("/api/auth/signin", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  signout: () => request("/api/auth/signout", { method: "POST" }),
  me: () => request("/api/auth/me"),
  getActivity: (search = "") =>
    request(`/api/activity${search ? `?search=${encodeURIComponent(search)}` : ""}`),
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
  exportCsvUrl: (orderId) =>
    `${API_BASE}/api/orders/${orderId}/export?token=${encodeURIComponent(authStore.get())}`,
};
