const BASE = "/api";

function getToken() {
  return localStorage.getItem("helpdesk_token");
}

async function request(path, { method = "GET", body, formEncoded = false } = {}) {
  const headers = {};
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;

  let payload = body;
  if (body && !formEncoded) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }

  const res = await fetch(`${BASE}${path}`, { method, headers, body: payload });

  if (!res.ok) {
    let detail = "Request failed";
    try {
      const errData = await res.json();
      detail = errData.detail || JSON.stringify(errData);
    } catch (_) {}
    throw new Error(detail);
  }
  if (res.status === 204) return null;
  return res.json();
}

export const api = {
  // auth
  signup: (data) => request("/auth/signup", { method: "POST", body: data }),
  login: (email, password) => {
    const form = new URLSearchParams();
    form.append("username", email);
    form.append("password", password);
    return request("/auth/login", { method: "POST", body: form, formEncoded: true });
  },
  me: () => request("/auth/me"),
  listAgents: () => request("/agents"),

  // tickets
  createTicket: (data) => request("/tickets", { method: "POST", body: data }),
  listTickets: (params = {}) => {
    const q = new URLSearchParams(params).toString();
    return request(`/tickets${q ? `?${q}` : ""}`);
  },
  getTicket: (id) => request(`/tickets/${id}`),
  updateTicket: (id, data) => request(`/tickets/${id}`, { method: "PATCH", body: data }),
  addMessage: (id, message) =>
    request(`/tickets/${id}/messages`, { method: "POST", body: { message } }),
  escalateTicket: (id) => request(`/tickets/${id}/escalate`, { method: "POST" }),
  escalateTicket: (id) => request(`/tickets/${id}/escalate`, { method: "POST" }),

  // ai
  aiCategorize: (id) => request(`/tickets/${id}/ai/categorize`, { method: "POST" }),
  aiSummarize: (id) => request(`/tickets/${id}/ai/summarize`, { method: "POST" }),
  aiDraftReply: (id) => request(`/tickets/${id}/ai/draft-reply`, { method: "POST" }),
  aiSendDraft: (id, message) =>
    request(`/tickets/${id}/ai/send-draft`, { method: "POST", body: { message } }),
};

export { getToken };
