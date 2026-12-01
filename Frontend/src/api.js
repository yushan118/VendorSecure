// Access token lives in memory only (not localStorage), so it disappears on refresh. Tokens last 15 minutes.
let accessToken = null;
let onUnauthorized = () => {};

export const setToken = (token) => { accessToken = token; };
export const setUnauthorizedHandler = (fn) => { onUnauthorized = fn; };

export class ApiError extends Error {
  constructor(message, status, data) { super(message); this.status = status; this.data = data; }
}

function messageFrom(data) {
  if (!data) return "Something went wrong. Please try again.";
  if (typeof data.detail === "string") return data.detail;
  const first = Object.values(data).flat()[0];
  return typeof first === "string" ? first : "Something went wrong. Please try again.";
}

async function request(path, { method = "GET", body, form } = {}) {
  const headers = {};
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
  let payload;
  if (form) payload = form;
  else if (body !== undefined) { headers["Content-Type"] = "application/json"; payload = JSON.stringify(body); }
  const res = await fetch(`/api${path}`, { method, headers, body: payload });
  let data = null;
  try { data = await res.json(); } catch { /* empty body */ }
  if (res.status === 401 && accessToken) onUnauthorized();
  if (!res.ok) throw new ApiError(messageFrom(data), res.status, data);
  return data;
}

export const api = {
  get: (path) => request(path),
  post: (path, body) => request(path, { method: "POST", body }),
  patch: (path, body) => request(path, { method: "PATCH", body }),
  upload: (path, form) => request(path, { method: "POST", form }),
};
