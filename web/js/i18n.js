// CenPo in five languages: Azerbaijani (the source text), English, Turkish, Chinese and Russian.
//
// The language: ?lang=az|en|tr|zh|ru wins and is remembered; then the remembered choice; then the visitor's country
// (/api/geo, see COUNTRY_LANG): Azerbaijan az, Russia and the CIS ru, China zh, Türkiye tr, every other country en. If the
// country is unknown (offline, slow, blocked) the old fallback applies: Baku's time zone (az), then the browser's languages,
// else English. The automatic pick is cached under its own key and never overrides a choice made in the language menu.
// Changing the language reloads the page with ?lang=.
//
// UI text: t("Əhali") looks the Azerbaijani string up in js/i18n/<lang>.js and falls back to it; "{name}" placeholders
// are filled from the second argument. Data text (place names, lens and source descriptions, notes) comes translated
// from data/i18n/<lang>.json (pipeline/build_i18n.py) and is swapped into the loaded data once (localizeData).
//
// Place names follow the static pages: the official Azerbaijani name in AZ and TR, the official English romanisation
// in EN and ZH (巴库 for Bakı in ZH), the official Azerbaijani-Russian usage in RU (Шекинский район, Ханкенди); natural
// features with an established name in the language (Caspian Sea, Каспийское море) use it.

export const LANGS = ["az", "en", "tr", "zh", "ru"];
export const LANG_LABEL = { az: "AZ", en: "EN", tr: "TR", zh: "中文", ru: "RU" };
export const LANG_NAME = { az: "Azərbaycanca", en: "English", tr: "Türkçe", zh: "简体中文", ru: "Русский" };
export const HTML_LANG = { az: "az", en: "en", tr: "tr", zh: "zh-Hans", ru: "ru" };
/** Index of the static pages (cities and districts) in each language. */
export const PAGES_INDEX = { az: "/az/", en: "/en/", tr: "/tr/", zh: "/zh/", ru: "/ru/" };
export const PAGES_LAYERS = { az: "/az/senaye-ve-tehsil/", en: "/en/industry-and-education/", tr: "/tr/sanayi-ve-egitim/", zh: "/zh/industry-and-education/", ru: "/ru/industry-and-education/" };
/** The membership page the map's "join" board links to. */
export const PAGES_JOIN = { az: "/az/qosul/", en: "/en/join/", tr: "/tr/katil/", zh: "/zh/join/", ru: "/ru/join/" };
export const PAGES_COMPANIES = { az: "/az/sirketler/", en: "/en/companies/", tr: "/tr/sirketler/", zh: "/zh/companies/", ru: "/ru/companies/" };
export const PAGES_STATS = { az: "/az/gostericiler/", en: "/en/indicators/", tr: "/tr/gostergeler/", zh: "/zh/indicators/", ru: "/ru/indicators/" };
export const PAGES_HOUSEHOLD = { az: "/az/aile-budcesi/", en: "/en/household-budget/", tr: "/tr/hane-butcesi/", zh: "/zh/household-budget/", ru: "/ru/household-budget/" };
const KEY = "cenpo.lang";
const AUTO = "cenpo.lang.auto";
/** First-visit language by country (ISO 3166-1). Ukraine, Georgia, Moldova and the Baltics left the CIS or do not want Russian by default: English. */
const COUNTRY_LANG = {
  AZ: "az", TR: "tr", CN: "zh",
  RU: "ru", BY: "ru", KZ: "ru", KG: "ru", TJ: "ru", UZ: "ru", TM: "ru", AM: "ru",
};

/** The visitor's country from /api/geo, or "" when it cannot be had within a second. */
async function country() {
  try {
    const ctl = new AbortController();
    const timer = setTimeout(() => ctl.abort(), 1000);
    const r = await fetch("/api/geo", { signal: ctl.signal, cache: "no-store" });
    clearTimeout(timer);
    if (!r.ok) return "";
    const c = (await r.json()).country;
    return /^[A-Z]{2}$/.test(c) ? c : "";
  } catch { return ""; }
}

async function detect() {
  let q = null;
  try { q = new URLSearchParams(location.search).get("lang"); } catch { /* no URL */ }
  if (LANGS.includes(q)) {
    try { localStorage.setItem(KEY, q); } catch { /* private mode */ }
    return q;
  }
  try {
    const s = localStorage.getItem(KEY);
    if (LANGS.includes(s)) return s;
  } catch { /* storage blocked */ }
  try {
    const a = localStorage.getItem(AUTO);
    if (LANGS.includes(a)) return a;
  } catch { /* storage blocked */ }
  const c = await country();
  if (c) {
    const l = COUNTRY_LANG[c] || "en";
    try { localStorage.setItem(AUTO, l); } catch { /* private mode */ }
    return l;
  }
  let tz = "";
  try { tz = Intl.DateTimeFormat().resolvedOptions().timeZone || ""; } catch { /* old browser */ }
  if (tz === "Asia/Baku") return "az";
  for (const l of navigator.languages || [navigator.language || ""]) {
    const p = String(l || "").toLowerCase().slice(0, 2);
    if (LANGS.includes(p)) return p;
  }
  return "en";
}

export const LANG = await detect();
/** List separator inside a sentence (Chinese uses the full-width comma). */
export const COMMA = LANG === "zh" ? "，" : ", ";
/** Locale for upper-casing names: Azerbaijani and Turkish turn i into İ, English and Chinese names must not. */
export const UPPER = LANG === "az" || LANG === "tr" || LANG === "ru" ? LANG : "en";

let DICT = {};
if (LANG !== "az") {
  try {
    DICT = (await import(`./i18n/${LANG}.js`)).default || {};
  } catch (err) {
    console.warn(`CenPo: ${LANG} texts did not load, showing Azerbaijani`, err);
  }
}

/** The UI string in the current language; `vars` fill {placeholders}. */
export function t(s, vars) {
  let out = DICT[s] ?? s;
  if (vars) {
    out = out.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? String(vars[k]) : m));
    // a Russian date ends in "г." (22 июля 2025 г.); at the end of a sentence it takes no second period
    if (LANG === "ru") out = out.replace(/(\sг)\.\./g, "$1.");
  }
  return out;
}

/**
 * Translate the page's own markup: [data-i18n] elements get their text translated, [data-i18n-attr="title,aria-label"]
 * the listed attributes. Also sets <html lang>, the title and, for Chinese, loads Noto Sans SC.
 */
export function localizeDocument(root = document) {
  document.documentElement.lang = HTML_LANG[LANG];
  if (LANG === "az") return;
  root.querySelectorAll("[data-i18n]").forEach((el) => {
    const src = el.dataset.i18nSrc ?? (el.dataset.i18nSrc = el.textContent.trim());
    el.textContent = t(src);
  });
  root.querySelectorAll("[data-i18n-attr]").forEach((el) => {
    for (const a of el.dataset.i18nAttr.split(",").map((s) => s.trim())) {
      const key = `i18n${a.replace(/(^|-)(\w)/g, (m, d, c) => c.toUpperCase())}`;
      const src = el.dataset[key] ?? (el.dataset[key] = el.getAttribute(a) || "");
      if (src) el.setAttribute(a, t(src));
    }
  });
  document.title = t("CenPo · Azərbaycan xəritəsi");
  if (LANG === "zh" && !document.getElementById("font-zh")) {
    const l = document.createElement("link");
    l.id = "font-zh";
    l.rel = "stylesheet";
    l.href = "https://fonts.googleapis.com/css2?family=Noto+Sans+SC:wght@400;500;700&display=swap";
    document.head.appendChild(l);
  }
}

/** Reload the map in another language, keeping the view (the hash). */
export function setLang(lang) {
  if (!LANGS.includes(lang) || lang === LANG) return;
  try { localStorage.setItem(KEY, lang); } catch { /* private mode */ }
  const u = new URL(location.href);
  u.searchParams.set("lang", lang);
  location.assign(u.toString());
}

/**
 * Swap the translated data texts (data/i18n/<lang>.json) into the loaded data, in place. The Azerbaijani names stay
 * available as name_az / full_az (search matches both).
 */
export function localizeData(d, L) {
  if (!L) return;
  const N = L.names || {};
  const note = (n) => (L.notes && L.notes[n]) || n;
  const swap = (o, x) => {
    if (!o || !x) return;
    if (o.name_az == null) o.name_az = o.name;
    if (o.full != null && o.full_az == null) o.full_az = o.full;
    if (x.name) o.name = x.name;
    if (x.full && o.full != null) o.full = x.full;
  };
  for (const u of d.units?.units || []) {
    swap(u, N.units?.[u.code]);
    if (u.notes) u.notes = u.notes.map(note);
    u.page = L.pages?.units?.[u.code];
  }
  for (const b of d.units?.baku_districts || []) {
    const x = N.baku?.[b.name];
    if (x) { b.name_az = b.name; b.name = x; }
  }
  for (const s of d.states || []) {
    swap(s, N.regions?.[s.fips]);
    if (s.notes) s.notes = s.notes.map(note);
    s.page = L.pages?.regions?.[s.fips];
  }
  for (const c of d.cities || []) swap(c, N.units?.[c.id]);
  for (const s of d.world?.states || []) {
    const x = N.regions?.[s.fips];
    if (x) { s.name = x.name; if (x.full) s.full = x.full; }
  }
  for (const c of d.world?.counties || []) {
    const x = N.units?.[c.geoid];
    if (x) c.name = x.full;
  }
  for (const r of d.world?.rivers || []) r.name = N.rivers?.[r.name] || r.name;
  const tables = d.world?.tables;
  if (tables && L.tables) {
    for (const kind of ["water", "relief", "cover"]) {
      for (const row of tables[kind] || []) Object.assign(row, L.tables[kind]?.[row.id] || {});
    }
    if (tables.notes) Object.assign(tables.notes, L.tables.notes || {});
  }
  if (d.lensFile) {
    for (const l of d.lensFile.lenses || []) Object.assign(l, L.lenses?.[l.id] || {});
    for (const g of d.lensFile.groups || []) g.name = L.groups?.[g.id] || g.name;
    if (L.vintage) d.lensFile.vintage = L.vintage;
  }
  for (const s of d.sources || []) Object.assign(s, L.sources?.[s.id] || {});
  const b = d.nation?.cenpo?.boundaries;
  if (b && L.boundaries) Object.assign(b, L.boundaries);
  if (d.units && L.date) d.units.date_text = L.date;
}
