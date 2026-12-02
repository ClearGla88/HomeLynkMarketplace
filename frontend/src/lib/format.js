const cad = new Intl.NumberFormat("en-CA", { style: "currency", currency: "CAD", maximumFractionDigits: 0 });
const plain = new Intl.NumberFormat("en-CA", { maximumFractionDigits: 0 });

export function money(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return cad.format(Math.round(Number(value)));
}

export function moneyRange(low, high) {
  if (low == null && high == null) return "—";
  if (low == null) return `Up to ${money(high)}`;
  if (high == null) return `${money(low)}+`;
  return `${money(low)}–${money(high)}`;
}

/** $46k, $4.6k, $850 */
export function compactMoney(value) {
  const n = Math.round(Number(value) || 0);
  if (Math.abs(n) >= 10_000) return `$${Math.round(n / 1000)}k`;
  if (Math.abs(n) >= 1_000) return `$${(n / 1000).toFixed(1).replace(/\.0$/, "")}k`;
  return `$${n}`;
}

export function number(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return plain.format(Number(value));
}

export function percent(fraction, digits = 1) {
  return `${(Number(fraction) * 100).toFixed(digits).replace(/\.0$/, "")}%`;
}

export function timeAgo(iso) {
  const then = new Date(iso).getTime();
  if (Number.isNaN(then)) return "";
  const minutes = Math.round((Date.now() - then) / 60000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} hr${hours === 1 ? "" : "s"} ago`;
  const days = Math.round(hours / 24);
  if (days < 30) return `${days} day${days === 1 ? "" : "s"} ago`;
  return new Date(iso).toLocaleDateString("en-CA", { month: "short", day: "numeric" });
}

/** Parse "$40,000" or "40000" into a number, or null when empty. */
export function parseAmount(text) {
  if (text === null || text === undefined) return null;
  const cleaned = String(text).replace(/[^0-9.]/g, "");
  if (!cleaned) return null;
  const n = Number(cleaned);
  return Number.isFinite(n) ? n : null;
}

export function plural(count, one, many = `${one}s`) {
  return `${count} ${count === 1 ? one : many}`;
}

/** Stripe-style integer cents to "$12.34". */
export function cents(value, currency = "cad") {
  return new Intl.NumberFormat("en-CA", { style: "currency", currency: currency.toUpperCase() }).format((value || 0) / 100);
}

/** "Dec 2, 2026" */
export function shortDate(iso) {
  if (!iso) return "—";
  return new Date(iso).toLocaleDateString("en-CA", { year: "numeric", month: "short", day: "numeric" });
}
