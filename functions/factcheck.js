// Claim checker: one claim with one number about one place ("Şəkidə orta aylıq əmək haqqı 900 manatdır") is matched to
// the official figure. No AI and no verdict words: the module finds the place, the indicator, the year and the number, and
// returns the official value, its source and the difference. When any part cannot be matched, it says what is missing.
// Shared by functions/telegram.js (/yoxla) and functions/mcp.js (check_claim). Named exports are not routed by Pages.

// Azerbaijani words people type for each indicator (folded: no diacritics), mapped to IND keys.
export const WORDS = {
  population: ["ehali", "ehalinin sayi", "nefer"], area_km2: ["sahe", "erazi"], density: ["sixliq", "ehali sixligi"],
  change: ["deyisim", "ehali deyisimi", "artim"], wage: ["emek haqqi", "emekhaqqi", "maas", "emek haqi"],
  unemployment: ["issizlik", "issizlik seviyyesi"], income_total: ["gelir", "gelirler"], income_per_person: ["adambasina gelir", "gelir adambasina"],
  retail_trade_total: ["ticaret", "perakende ticaret"], retail_trade_per_person: ["adambasina ticaret"],
  investment_total: ["investisiya"], investment_per_person: ["adambasina investisiya"], elevation_mean: ["hundurluk", "relyef"],
};
const EN_WORDS = {
  population: ["population", "inhabitants", "residents"], area_km2: ["area", "square kilometres", "square kilometers"],
  density: ["population density", "density"], change: ["population change", "population growth"],
  wage: ["average wage", "average salary", "monthly wage", "monthly salary", "wage", "salary", "wages"],
  unemployment: ["unemployment rate", "unemployment"], income_total: ["population income", "total income"],
  income_per_person: ["income per person", "income per capita"], retail_trade_total: ["retail trade"],
  retail_trade_per_person: ["retail trade per person", "retail trade per capita"], investment_total: ["investment"],
  investment_per_person: ["investment per person", "investment per capita"],
};
// What the claim's unit word says, and what each indicator measures.
const CLASS = {
  population: "people", population_2019: "people", area_km2: "area", density: "density", change: "percent", wage: "money",
  unemployment: "percent", income_total: "money", income_per_person: "money", retail_trade_total: "money",
  retail_trade_per_person: "money", investment_total: "money", investment_per_person: "money", elevation_mean: "length",
};
const TOTAL_IN_THOUSANDS = new Set(["income_total", "retail_trade_total", "investment_total"]);
const SCALE = { milyard: 1e9, billion: 1e9, milyon: 1e6, million: 1e6, min: 1e3, thousand: 1e3 };

const YEAR = /^(19[89]\d|20[0-3]\d)$/;
const NUMBER = /\d{1,3}(?:[  ]\d{3})+(?:,\d+)?|\d{1,3}(?:\.\d{3})+(?!\d)|\d+(?:[.,]\d+)?/g;

function parseNumber(raw) {
  let s = raw.replace(/[  ]/g, "");
  if (/^\d{1,3}(\.\d{3})+$/.test(s)) s = s.replace(/\./g, "");
  else s = s.replace(",", ".");
  return Number(s);
}

function numbersIn(text, fold) {
  const out = [];
  for (const m of text.matchAll(NUMBER)) {
    const after = fold(text.slice(m.index + m[0].length, m.index + m[0].length + 14)).split(" ")[0] || "";
    const unitNext = /^(km|kvadrat|manat|azn|nefer|faiz|foiz|percent|people|dollar|usd|euro|avro|adam|sakin)/.test(after) || /^\s*(%|₼)/.test(text.slice(m.index + m[0].length, m.index + m[0].length + 3));
    out.push({ raw: m[0], value: parseNumber(m[0]), index: m.index, scale: SCALE[after] || 1, year: YEAR.test(m[0]) && !unitNext });
  }
  return out;
}

function unitClass(f, claimText) {
  if (/%|\bfaiz\b|\bfoiz\b|\bpercent\b/.test(claimText.toLowerCase()) || /\b(faiz|foiz|percent|faizdir|foizdir)\b/.test(f)) return "percent";
  if (/\b(manat|azn|azn|dollar|usd|euro|avro|manatdir)\b/.test(f) || /₼/.test(claimText)) return "money";
  if (/\bkm\b/.test(f) && /\b(nefer|nəfər|people|adam|sakin)\b/.test(f)) return "density";
  if (/\b(km|kvadrat|square)\b/.test(f)) return "area";
  if (/\b(nefer|people|adam|sakin|inhabitants|residents)\b/.test(f)) return "people";
  return null;
}

function pickIndicator(f, WORDS) {
  const hits = [];
  const add = (k, w) => { if (f === w || (" " + f + " ").includes(" " + w) || f.includes(w)) hits.push([k, w.length]); };
  for (const k of Object.keys(WORDS)) for (const w of WORDS[k]) add(k, w);
  for (const k of Object.keys(EN_WORDS)) for (const w of EN_WORDS[k]) add(k, w);
  if (!hits.length) return null;
  hits.sort((a, b) => b[1] - a[1]);
  const top = hits.filter((h) => h[1] === hits[0][1]).map((h) => h[0]);
  return top.find((k) => k !== "population") || top[0];
}

function pickPlace(d, text, { find, fold }) {
  const tokens = fold(text).split(" ").filter(Boolean);
  const names = (o) => [fold(o.name), fold(o.full), fold(String(o.name_en || "").replace(/\s*-\s*total$/i, "").replace(/\s+(city|district|region)$/i, ""))].filter(Boolean);
  const seen = new Map();
  for (let n = 3; n >= 1; n--) {
    for (let i = 0; i + n <= tokens.length; i++) {
      const gram = tokens.slice(i, i + n).join(" ");
      // Azerbaijani case endings stick to the name ("Şəkidə", "Gəncənin"): also try the gram without up to 4 trailing letters.
      for (let cut = 0; cut <= 4; cut++) {
        const cand = gram.slice(0, gram.length - cut);
        if (cand.length < 3) break;
        const hits = find(d, cand, 6).filter((h) => names(h.obj).includes(cand));
        if (hits.length) { for (const hit of hits) seen.set(hit.obj.code || hit.obj.fips || hit.obj.full, { hit, len: cand.length, at: i }); break; }
      }
    }
  }
  return [...seen.values()];
}

export function checkClaim(d, text, deps) {
  const { find, fold, IND, WORDS } = deps;
  const t = String(text || "").slice(0, 240).trim();
  if (!t) return { status: "empty" };
  const f = fold(t);
  const nums = numbersIn(t, fold);
  const years = nums.filter((n) => n.year);
  const figs = nums.filter((n) => !n.year);
  if (!figs.length) return { status: "no_number", claim: t };
  if (figs.length > 1) return { status: "many_numbers", claim: t };
  const places = pickPlace(d, t, deps);
  const distinct = [...new Map(places.map((p) => [p.hit.obj.full, p])).values()];
  // Several matches for one name ("Yevlax" city and district) are fine when they overlap in text position; two places at
  // different positions is a comparison.
  const spread = distinct.filter((p, i) => distinct.findIndex((q) => Math.abs(q.at - p.at) <= 1 && q.len >= p.len) === i);
  if (spread.length > 1) return { status: "comparison", claim: t };
  if (!spread.length) return { status: "no_place", claim: t };
  const key = pickIndicator(f, WORDS);
  if (!key) return { status: "no_indicator", claim: t, place: spread[0].hit.obj.full };
  const wantsRegion = /\b(iqtisadi rayon|iqtisadi rayonu|economic region)\b/.test(f);
  const rank = (p) => ((p.hit.kind === "unit") !== wantsRegion ? 0 : 1);
  const hit = [...places].sort((a, b) => b.len - a.len || rank(a) - rank(b))[0].hit;
  const o = hit.obj;
  const year = years.length ? Number(years[0].raw) : null;
  const fig = figs[0];
  const claimed = fig.value * fig.scale;
  const cls = unitClass(f, t);
  const want = CLASS[key];
  if (cls && want && cls !== want && !(cls === "money" && want === "money")) return { status: "unit_mismatch", claim: t, place: o.full, indicator: key, claim_unit: cls, indicator_unit: want };
  // Official value for the asked year (or the latest when no year is given).
  let official = null, asYear = null, indKey = key;
  if (key === "population") {
    if (year === 2019) { indKey = "population_2019"; official = IND.population_2019.get(o); asYear = 2019; }
    else if (!year || year === 2026) { official = IND.population.get(o); asYear = 2026; }
    else return { status: "year_unavailable", claim: t, place: o.full, indicator: key, year, available: [2019, 2026] };
  } else if ((key === "wage" || key === "unemployment") && o.econ && o.econ[key + "_series"]) {
    const series = o.econ[key + "_series"];
    const y = year || o.econ.year;
    if (series[String(y)] == null) return { status: "year_unavailable", claim: t, place: o.full, indicator: key, year: y, available: Object.keys(series).map(Number) };
    official = series[String(y)]; asYear = y;
  } else {
    official = IND[key].get(o);
    asYear = key === "change" || key === "area_km2" || key === "elevation_mean" ? null : key === "density" ? 2026 : (o.econ && o.econ.year) || null;
    if (year && asYear && year !== asYear && key !== "density") return { status: "year_unavailable", claim: t, place: o.full, indicator: key, year, available: [asYear] };
  }
  if (official == null) return { status: "no_value", claim: t, place: o.full, indicator: key };
  if (key === "change") official *= 100; // the data holds a fraction; the claim says percent
  let officialCmp = official;
  if (TOTAL_IN_THOUSANDS.has(key)) officialCmp = official * 1000; // thousand AZN in the data
  const pct = key === "unemployment" || key === "change" ? null : (claimed - officialCmp) / officialCmp;
  const diff = claimed - officialCmp;
  const approx = /\b(texminen|teqriben|texmini|yaxin|about|around|approximately|roughly|nearly)\b/.test(f) || /~|≈/.test(t);
  return {
    status: "ok", claim: t, place: o.full, kind: hit.kind, obj: o, indicator: indKey, claimed, official: officialCmp, official_raw: official,
    year: asYear, tag: IND[indKey].tag, difference: diff, difference_pct: pct, in_percentage_points: pct === null, approximate: approx,
    close: pct != null ? approx && Math.abs(pct) <= 0.05 : approx && Math.abs(diff) <= 0.5,
  };
}
