// Number formatting in the map's language (CenPo design system): Azerbaijani "17 248", "94,5", "2,36 mln", "4,5%";
// English "17,248", "94.5", "2.36M"; Turkish "17.248", "94,5", "2,36 mn", "%4,5"; Chinese "17,248", "236万", "8.8亿";
// Russian "17 248", "94,5", "2,36 млн", "4,5%".
// The API matches usaciv's format.js so the engine's modules keep working.
import { LANG, UPPER } from "./i18n.js";

const NBSP = " ";
export const [GROUP, DECIMAL] = { az: [NBSP, ","], en: [",", "."], tr: [".", ","], zh: [",", "."], ru: [NBSP, ","] }[LANG] || [NBSP, ","];
// thousand, million, billion; Chinese counts in 万 and 亿 instead (zhCompact)
const BIG = LANG === "zh" ? null
  : { az: ["min", "mln", "mlrd"], en: ["K", "M", "B"], tr: ["bin", "mn", "mlr"], ru: ["тыс.", "млн", "млрд"] }[LANG] || ["min", "mln", "mlrd"];
/** Unit symbols: Russian writes км² and м. */
export const KM2 = LANG === "ru" ? "км²" : "km²";
export const METRE = LANG === "ru" ? "м" : "m";
const glue = LANG === "en" ? "" : NBSP; // 2.4M; 2,4 mln
const trimZero = new RegExp(`\\${DECIMAL}0$`);

/** Digits grouped by threes; decimals with the language's mark. */
export function dec(n, d = 1) {
  if (n == null || Number.isNaN(n)) return "–";
  const neg = n < 0;
  const [i, f] = Math.abs(n).toFixed(d).split(".");
  const g = i.replace(/\B(?=(\d{3})+(?!\d))/g, GROUP);
  return (neg ? "−" : "") + g + (f ? DECIMAL + f : "");
}

/** Chinese counts in 万 (10⁴) and 亿 (10⁸). */
function zhCompact(n, short) {
  const a = Math.abs(n);
  if (a >= 1e8) return dec(n / 1e8, a >= 1e10 ? 0 : 1).replace(trimZero, "") + "亿";
  if (a >= 1e4) return dec(n / 1e4, a >= 1e6 || short ? 0 : 1).replace(trimZero, "") + "万";
  return String(Math.round(n));
}

export function compact(n) {
  if (n == null || Number.isNaN(n)) return "–";
  if (!BIG) return zhCompact(n);
  const a = Math.abs(n);
  if (a >= 1e9) return dec(n / 1e9, a >= 1e11 ? 0 : 1) + glue + BIG[2];
  if (a >= 1e6) return dec(n / 1e6, a >= 1e8 ? 0 : a >= 1e7 ? 1 : 2) + glue + BIG[1];
  if (a >= 1e3) return dec(n / 1e3, a >= 1e5 ? 0 : 1).replace(trimZero, "") + glue + BIG[0];
  return String(Math.round(n));
}

const pctWrap = LANG === "tr" ? (s) => "%" + s : (s) => s + "%";
/** A formatted number as a percent in the map's language (Turkish puts the sign first). */
export const pctStr = pctWrap;
export const money = (n) => (n == null ? "–" : compact(n) + NBSP + "₼");
export const dollars = money;
export const int = (n) => (n == null ? "–" : dec(Math.round(n), 0));
export const pct = (x, d = 1) => (x == null ? "–" : pctWrap(dec(x * 100, d)));
/** A number that is already a percent: 5.2 → 5,2% / 5.2% / %5,2. */
export const rate = (v, d = 1) => (v == null ? "–" : pctWrap(dec(v, d)));
export const signedPct = (x, d = 1) => (x == null ? "–" : (x > 0 ? "+" : "") + pct(x, d));

export function yieldValue(y, v) {
  return y.unit === "usd" ? money(v) : compact(v);
}

/** Short population for banners: "2,4 mln", "428 min", "8,6 min" (Chinese: "236万"). */
export function popShort(n) {
  if (n == null || Number.isNaN(n)) return "–";
  if (!BIG) return zhCompact(n, true);
  if (n >= 1e7) return Math.round(n / 1e6) + glue + BIG[1];
  if (n >= 1e6) return dec(n / 1e6, 1) + glue + BIG[1];
  if (n >= 1e4) return Math.round(n / 1e3) + glue + BIG[0];
  return dec(n / 1e3, 1).replace(trimZero, "") + glue + BIG[0];
}

/** Upper case in the map's language (Azerbaijani and Turkish: i → İ, ı → I). */
export const upperAz = (s) => String(s).toLocaleUpperCase(UPPER);

export const esc = (s) =>
  String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
