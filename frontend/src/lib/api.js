/**
 * Tiny fetch wrapper for the FastAPI backend.
 * In development Vite proxies /api and /uploads to http://127.0.0.1:8000.
 * For a separate API host, build with VITE_API_URL=https://api.example.com
 */
export const API_BASE = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");
const TOKEN_KEY = "homelynk_token";

export function getToken() {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token) {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    /* storage unavailable (private mode): the session lasts until reload */
  }
}

export class ApiError extends Error {
  constructor(message, status, data) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.data = data;
  }
}

const FIELD_LABELS = {
  email: "Email",
  password: "Password",
  name: "Name",
  town: "Town",
  phone: "Phone",
  amount: "Amount",
  rate: "Interest rate",
  years: "Term",
  sqft: "Size",
  size_sqft: "Size",
  price_low: "Low end of the range",
  price_high: "High end of the range",
  budget: "Budget",
  link_url: "Link",
  title: "Title",
};

function readableValidation(item) {
  const raw = String(item?.msg || "").replace(/^Value error, /, "");
  const loc = Array.isArray(item?.loc) ? item.loc : [];
  const field = loc[loc.length - 1];
  const label = typeof field === "string" ? FIELD_LABELS[field] || field.replace(/_/g, " ") : null;
  if (/valid email address/i.test(raw)) return "Enter a valid email address.";
  if (label && /^(String|Input|Value|Field|ensure|should|List)/i.test(raw)) {
    const sentence = `${label}: ${raw.charAt(0).toLowerCase()}${raw.slice(1)}`;
    return sentence.endsWith(".") ? sentence : `${sentence}.`;
  }
  return raw;
}

function messageFrom(data, status) {
  const detail = data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length) {
    return [...new Set(detail.map(readableValidation))].join(" ");
  }
  if (status >= 500 || status === 0) {
    return "Can't reach the HomeLink server. Make sure the backend is running, then try again.";
  }
  return "That didn't work. Please check the details and try again.";
}

export async function api(path, { method = "GET", body, form, signal, headers = {} } = {}) {
  const init = { method, signal, headers: { Accept: "application/json", ...headers } };
  const token = getToken();
  if (token) init.headers.Authorization = `Bearer ${token}`;
  if (form) {
    init.body = form;
  } else if (body !== undefined) {
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(body);
  }

  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, init);
  } catch (error) {
    if (error?.name === "AbortError") throw error;
    throw new ApiError(messageFrom(null, 0), 0, null);
  }

  if (response.status === 204) return null;
  const text = await response.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = null;
  }

  if (!response.ok) {
    if (response.status === 401 && token) {
      window.dispatchEvent(new Event("homelynk:unauthorized"));
    }
    // A non-JSON error (for example the dev proxy failing) means the API is unreachable.
    const status = data ? response.status : Math.max(response.status, 500);
    throw new ApiError(messageFrom(data, status), response.status, data);
  }
  return data;
}

/** Uploaded files come back as /uploads/<name>; prefix them when the API lives elsewhere. */
export function assetUrl(url) {
  if (!url) return url;
  return url.startsWith("/uploads/") ? `${API_BASE}${url}` : url;
}

export async function uploadImage(file) {
  const form = new FormData();
  form.append("file", file);
  const result = await api("/api/uploads", { method: "POST", form });
  return result.url;
}
