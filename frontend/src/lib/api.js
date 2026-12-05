/**
 * Fetch wrapper for the FastAPI backend.
 *
 * The session lives in an httpOnly cookie the browser sends automatically, so this
 * file never sees or stores it. State-changing requests echo the CSRF token
 * (X-CSRF-Token) that the server issued alongside the session.
 *
 * In development Vite proxies /api and /uploads to http://127.0.0.1:8000.
 * For a separate API host, build with VITE_API_URL=https://api.example.com
 */
export const API_BASE = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");
const CSRF_COOKIE = "homelynk_csrf";
const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);

let csrfToken = null;
let csrfRequest = null;

// The first release kept a bearer token in localStorage; clear any leftover copy.
try {
  localStorage.removeItem("homelynk_token");
} catch {
  /* storage unavailable */
}

function readCookie(name) {
  try {
    const entry = document.cookie.split("; ").find((c) => c.startsWith(`${name}=`));
    return entry ? decodeURIComponent(entry.slice(name.length + 1)) : null;
  } catch {
    return null;
  }
}

export function setCsrfToken(token) {
  csrfToken = token || null;
}

async function currentCsrf() {
  // Same-origin deployments can read the cookie; cross-origin ones rely on the copy in memory.
  const fromCookie = readCookie(CSRF_COOKIE);
  if (fromCookie) return fromCookie;
  if (csrfToken) return csrfToken;
  if (!csrfRequest) {
    csrfRequest = fetch(`${API_BASE}/api/auth/csrf`, { credentials: "include", headers: { Accept: "application/json" } })
      .then((r) => r.json())
      .then((d) => {
        csrfToken = d.csrf_token;
        return csrfToken;
      })
      .finally(() => {
        csrfRequest = null;
      });
  }
  return csrfRequest;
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
  note: "Note",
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
  // Visitor-facing wording (Aric's spec): never tell people about servers or backends.
  if (status === 0) return "We couldn't connect. Check your internet connection, then try again.";
  if (status >= 500) return "Something went wrong on our side. Please try again in a minute.";
  return "That didn't work. Please check the details and try again.";
}

const QUIET_401 = new Set(["/api/auth/me", "/api/auth/login", "/api/auth/token"]);

export async function api(path, { method = "GET", body, form, signal, headers = {}, retry = true } = {}) {
  const init = { method, signal, credentials: "include", headers: { Accept: "application/json", ...headers } };
  const unsafe = !SAFE_METHODS.has(method);
  if (unsafe) {
    try {
      init.headers["X-CSRF-Token"] = await currentCsrf();
    } catch {
      /* the server will answer 403 and we retry once below */
    }
  }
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
    if (response.status === 403 && unsafe && retry && /session needs a refresh/i.test(data?.detail || "")) {
      csrfToken = null; // fetch a fresh token and try once more
      return api(path, { method, body, form, signal, headers, retry: false });
    }
    if (response.status === 401 && !QUIET_401.has(path)) {
      window.dispatchEvent(new Event("homelynk:unauthorized"));
    }
    // A non-JSON error (for example the dev proxy failing) means the API is unreachable.
    const status = data ? response.status : Math.max(response.status, 500);
    throw new ApiError(messageFrom(data, status), response.status, data);
  }
  return data;
}

/** Uploaded files come back as /uploads/<name> (local storage) or a full URL (S3/CDN). */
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
