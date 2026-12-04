// Number formatting, Azerbaijani style (CenPo design system): "17 248", "94,5", "2,36 mln", "4,5%".
// The API matches usaciv's format.js so the engine's modules keep working.
const NBSP = " ";

/** Digits grouped by threes with a non-breaking space; decimals with a comma. */
export function dec(n, d = 1) {
  if (n == null || Number.isNaN(n)) return "–";
  const neg = n < 0;
  const [i, f] = Math.abs(n).toFixed(d).split(".");
  const g = i.replace(/\B(?=(\d{3})+(?!\d))/g, NBSP);
  return (neg ? "−" : "") + g + (f ? "," + f : "");
}

export function compact(n) {
  if (n == null || Number.isNaN(n)) return "–";
  const a = Math.abs(n);
  if (a >= 1e9) return dec(n / 1e9, a >= 1e11 ? 0 : 1) + NBSP + "mlrd";
  if (a >= 1e6) return dec(n / 1e6, a >= 1e8 ? 0 : a >= 1e7 ? 1 : 2) + NBSP + "mln";
  if (a >= 1e3) return dec(n / 1e3, a >= 1e5 ? 0 : 1).replace(/,0$/, "") + NBSP + "min";
  return String(Math.round(n));
}

export const money = (n) => (n == null ? "–" : compact(n) + NBSP + "₼");
export const dollars = money;
export const int = (n) => (n == null ? "–" : dec(Math.round(n), 0));
export const pct = (x, d = 1) => (x == null ? "–" : dec(x * 100, d) + "%");
export const signedPct = (x, d = 1) => (x == null ? "–" : (x > 0 ? "+" : "") + pct(x, d));

export function yieldValue(y, v) {
  return y.unit === "usd" ? money(v) : compact(v);
}

/** Short population for banners: "2,4 mln", "428 min", "8,6 min". */
export function popShort(n) {
  if (n == null || Number.isNaN(n)) return "–";
  if (n >= 1e7) return Math.round(n / 1e6) + NBSP + "mln";
  if (n >= 1e6) return dec(n / 1e6, 1) + NBSP + "mln";
  if (n >= 1e4) return Math.round(n / 1e3) + NBSP + "min";
  return dec(n / 1e3, 1).replace(/,0$/, "") + NBSP + "min";
}

/** Azerbaijani upper case (i → İ, ı → I). */
export const upperAz = (s) => String(s).toLocaleUpperCase("az");

export const esc = (s) =>
  String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
