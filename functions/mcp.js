// CenPo MCP server: https://cenpo.com/mcp (Cloudflare Pages Function, Streamable HTTP, stateless, read-only, no key).
// AI agents can look up Azerbaijan's official statistics (State Statistical Committee, DSK) for its 75 cities and
// districts and 14 economic regions: the same JSON the map uses (/data/*.json), with sources and the official/estimate
// distinction kept.
//
//   claude mcp add --transport http cenpo https://cenpo.com/mcp
//
// Protocol: JSON-RPC 2.0 over HTTP POST; initialize, ping, tools/list, tools/call. GET returns 405 (no SSE stream).

import { checkClaim, WORDS } from "./factcheck.js";

const SITE = "https://cenpo.com";
const PROTOCOLS = ["2025-06-18", "2025-03-26", "2024-11-05"];
const SERVER = { name: "cenpo", title: "CenPo: open data atlas of Azerbaijan", version: "1.3.0" };
const INSTRUCTIONS =
  "Official statistics of Azerbaijan's 75 cities and districts (rayonlar) and 14 economic regions from the State Statistical " +
  "Committee (DSK): population (1 Jan 2026, 2019 census), area, density, average monthly nominal wage and unemployment (2025), " +
  "population income, retail trade and fixed-capital investment totals (2025). Values tagged 'estimate' are CenPo calculations " +
  "(per-person figures, relief); everything else is DSK's official figure. Cite the source and CenPo page given in each result. " +
  "Start with search_places or get_place; use rank for top/bottom lists and list_indicators for definitions. " +
  "Public procurement (etender.gov.az, contracts 2020 onward): find_buyer gives a state buyer's contracts, procurement-method split and largest legal suppliers; find_company gives a profile of one of ~130 large companies (largest tender winners and taxpayers). " +
  "Their amounts are CenPo calculations from the portal's public contract list (tagged estimate): probable scale errors are corrected, single contracts of 1 bn AZN or more are left out of totals, natural persons are never named.";

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "POST, GET, OPTIONS",
  "Access-Control-Allow-Headers": "content-type, accept, mcp-session-id, mcp-protocol-version, authorization",
  "Access-Control-Expose-Headers": "mcp-session-id",
};

// ---------------------------------------------------------------------------------------------------------------
// data

let DATA = null;

async function load(ctx) {
  if (DATA) return DATA;
  const get = async (p) => {
    const r = await ctx.env.ASSETS.fetch(new Request(new URL(p, ctx.request.url)));
    if (!r.ok) throw new Error(`${p}: HTTP ${r.status}`);
    return r.json();
  };
  const [units, states, nation, sources] = await Promise.all([
    get("/data/units.json"), get("/data/states.json"), get("/data/nation.json"), get("/data/sources.json"),
  ]);
  DATA = { units: units.units, date: units.date, states, nation: nation.nation, sources: Array.isArray(sources) ? sources : sources.sources };
  DATA.byCode = new Map(DATA.units.map((u) => [u.code, u]));
  DATA.byFips = new Map(DATA.states.map((s) => [s.fips, s]));
  return DATA;
}

const FOLD = { ə: "e", ı: "i", ş: "s", ç: "c", ğ: "g", ö: "o", ü: "u" };
const fold = (s) => String(s || "").toLocaleLowerCase("az").replace(/[əışçğöü]/g, (c) => FOLD[c]).normalize("NFD")
  .replace(/[̀-ͯ]/g, "").replace(/[^a-z0-9]+/g, " ").trim();
const slug = (s) => fold(s).replace(/ /g, "-");
const enName = (u) => String(u.name_en || "").replace(/\s*-\s*total$/i, "").replace(/\s+(city|district|region)$/i, "").trim();
const enFull = (u) => (u.kind === "şəhər" ? enName(u) : `${enName(u)} District`);
// Pages in five languages (pipeline/build_pages.py): AZ and TR slugs come from the official name, EN, ZH and RU from
// the English one; Bakı's economic region is Bakı's city page.
const AZ_SLUG = { az: true, tr: true, en: false, zh: false, ru: false };
const REGION_DIR = { az: "iqtisadi-rayon", en: "region", tr: "ekonomik-bolge", zh: "region", ru: "region" };
const unitPage = (u, lang) => `${SITE}/${lang}/${AZ_SLUG[lang] ? slug(u.name) : slug(enName(u))}/`;
const regionPage = (s, lang) => (s.fips === "01" ? `${SITE}/${lang}/${AZ_SLUG[lang] ? "baki" : "baku"}/`
  : `${SITE}/${lang}/${REGION_DIR[lang]}/${slug(AZ_SLUG[lang] ? s.name : s.name_en)}/`);
const allPages = (fn, o) => Object.fromEntries(["en", "az", "tr", "zh", "ru"].map((l) => [l, fn(o, l)]));
const mapLink = (u) => `${SITE}/#${u.kind === "şəhər" ? "city" : "unit"}=${u.code}`;

const IND = {
  population: { get: (o) => o.population, label: "Population (1 Jan 2026)", unit: "people", tag: "official", source: "DSK table 2.4" },
  population_2019: { get: (o) => o.population_2019, label: "Population, 2019 census", unit: "people", tag: "official", source: "DSK, 2019 census" },
  area_km2: { get: (o) => o.area_km2, label: "Area", unit: "km²", tag: "official", source: "DSK table 2.4" },
  density: { get: (o) => o.density, label: "Population density", unit: "people per km²", tag: "official", source: "DSK table 2.4" },
  change: { get: (o) => o.change, label: "Population change 2019→2026", unit: "fraction (0.026 = +2.6%)", tag: "official", source: "DSK" },
  wage: { get: (o) => o.econ?.wage, label: "Average monthly nominal wage, 2025", unit: "AZN", tag: "official", source: "DSK open data DT_AB_080" },
  unemployment: { get: (o) => o.econ?.unemployment, label: "Unemployment rate, 2025", unit: "%", tag: "official", source: "DSK open data DT_AB_076" },
  income_total: { get: (o) => o.econ?.income, label: "Population income, 2025 total", unit: "thousand AZN", tag: "official", source: "DSK open data DT_BA_362" },
  income_per_person: { get: (o) => o.econ?.income_pc, label: "Income per person per month, 2025", unit: "AZN", tag: "estimate",
    source: "CenPo: DT_BA_362 ÷ population (1 Jan 2026) ÷ 12" },
  retail_trade_total: { get: (o) => o.econ?.trade, label: "Retail trade turnover, 2025 total", unit: "thousand AZN", tag: "official", source: "DSK open data DT_BG_025" },
  retail_trade_per_person: { get: (o) => o.econ?.trade_pc, label: "Retail trade per person, 2025", unit: "AZN per year", tag: "estimate",
    source: "CenPo: DT_BG_025 ÷ population (1 Jan 2026)" },
  investment_total: { get: (o) => o.econ?.investment, label: "Fixed-capital investment, 2025 total", unit: "thousand AZN", tag: "official", source: "DSK open data DT_BE_039–118" },
  investment_per_person: { get: (o) => o.econ?.investment_pc, label: "Fixed-capital investment per person, 2025", unit: "AZN per year", tag: "estimate",
    source: "CenPo: DT_BE_039–118 ÷ population (1 Jan 2026)" },
  elevation_mean: { get: (o) => o.relief?.elev_mean, label: "Mean elevation", unit: "m", tag: "estimate", source: "NASA/GEBCO 1′, ETOPO1 (hexagon mean)" },
};

const NOTES_EN = {
  "Əhali rəqəmi DSK-nın bu rayona aid etdiyi əhalidir; burada faktiki yaşayanların sayı fərqli ola bilər.":
    "The population figure is the population DSK attributes to this district; the number of residents may differ.",
};

function unitRecord(d, u) {
  const s = d.byFips.get(u.region);
  const e = u.econ || {};
  const fig = {};
  for (const [k, def] of Object.entries(IND)) {
    const v = def.get(u);
    if (v != null) fig[k] = { value: v, unit: def.unit, tag: def.tag, source: def.source };
  }
  return {
    code: u.code, kind: u.kind === "şəhər" ? "city" : "district", name_az: u.full, name_en: enFull(u),
    economic_region: { code: u.region, name_az: s?.full, name_en: s ? `${s.name_en} economic region` : null },
    figures: fig,
    notes: [
      ...(u.notes || []).map((n) => NOTES_EN[n] || n),
      ...(e.scope === "nmr" ? ["Economic figures are totals for the Nakhchivan Autonomous Republic: DSK does not publish them by city or district."] : []),
      ...(e.income != null && e.pc === false ? ["No per-person figures: DSK's population here is the one it attributes to the district."] : []),
    ],
    coordinates: u.center_ll ? { lat: u.center_ll[1], lon: u.center_ll[0] } : null,
    pages: { ...allPages(unitPage, u), map: mapLink(u) },
    dates: { population: d.date, economy: e.year || null },
  };
}

function regionRecord(d, s) {
  const fig = {};
  for (const [k, def] of Object.entries(IND)) {
    const v = def.get(s);
    if (v != null) fig[k] = { value: v, unit: def.unit, tag: def.tag, source: def.source };
  }
  return {
    code: s.fips, kind: "economic_region", name_az: s.full, name_en: `${s.name_en} economic region`,
    units: (s.units || []).map((c) => d.byCode.get(c)).filter(Boolean).map((u) => ({ code: u.code, name_en: enFull(u), name_az: u.full })),
    figures: fig, pages: { ...allPages(regionPage, s), map: `${SITE}/#state=${s.fips}` },
  };
}

// Other common English spellings (DSK's own English names are matched anyway)
const ALIASES = { "AZ-SAK": ["Sheki"], "AZ-SM": ["Sumgait", "Sumqait"], "AZ-LAN": ["Lenkoran", "Lenkeran"], "AZ-NV": ["Nakhichevan", "Naxcivan"],
  "AZ-MI": ["Mingechevir", "Mingachevir"], "AZ-XA": ["Khankendi"], "AZ-QAB": ["Qabala"], "AZ-QBA": ["Kuba"],
  "AZ-GA": ["Gandja", "Gyandzha"], "AZ-QAZ": ["Qazakh", "Kazakh"], "AZ-ZAQ": ["Zakatala"], "AZ-SR": ["Shirvan"] };

function candidates(d) {
  const out = [];
  for (const u of d.units) out.push({ kind: "unit", obj: u, keys: [u.code, u.name, u.full, enName(u), enFull(u), u.name_en, ...(ALIASES[u.code] || [])].map(fold) });
  for (const s of d.states) out.push({ kind: "region", obj: s, keys: [s.fips, s.name, s.full, s.name_en, `${s.name_en} economic region`].map(fold) });
  return out;
}

function find(d, q, limit = 10) {
  const f = fold(q).replace(/\b(rayonu|seheri|iqtisadi rayonu|district|city|economic region|region|azerbaijan)\b/g, "").trim() || fold(q);
  if (!f) return [];
  const scored = [];
  for (const c of candidates(d)) {
    let best = 99;
    for (const k of c.keys) {
      if (!k) continue;
      if (k === f) best = Math.min(best, 0);
      else if (k.startsWith(f)) best = Math.min(best, 1);
      else if ((" " + k).includes(" " + f)) best = Math.min(best, 2);
      else if (k.includes(f)) best = Math.min(best, 3);
    }
    if (best < 99) scored.push([best, c]);
  }
  scored.sort((a, b) => a[0] - b[0] || (b[1].obj.population || 0) - (a[1].obj.population || 0));
  return scored.slice(0, limit).map(([, c]) => c);
}

// ---------------------------------------------------------------------------------------------------------------
// tools

const TOOLS = [
  {
    name: "search_places",
    title: "Find a city, district or economic region",
    description: "Search Azerbaijan's 75 cities/districts and 14 economic regions by name in Azerbaijani or English (e.g. 'Şəki', 'Shaki', 'Ganja', 'Karabakh'). Returns codes, names, population and page URLs.",
    inputSchema: { type: "object", properties: { query: { type: "string", description: "Place name or code" } }, required: ["query"] },
    annotations: { readOnlyHint: true, openWorldHint: false },
  },
  {
    name: "get_place",
    title: "All figures for a place",
    description: "All official figures (and labelled CenPo estimates) for one city/district or economic region: population 2026 and 2019, area, density, change, 2025 wage, unemployment, income, retail trade and investment, relief, notes, sources and CenPo page URLs. Accepts a code (AZ-SAK, '12') or a name.",
    inputSchema: { type: "object", properties: { place: { type: "string", description: "Code or name, Azerbaijani or English" } }, required: ["place"] },
    annotations: { readOnlyHint: true, openWorldHint: false },
  },
  {
    name: "rank",
    title: "Rank cities and districts by an indicator",
    description: "Rank the 75 cities and districts (optionally within one economic region) by an indicator, highest first by default. Indicators: " + Object.keys(IND).join(", ") + ".",
    inputSchema: {
      type: "object",
      properties: {
        indicator: { type: "string", enum: Object.keys(IND) },
        order: { type: "string", enum: ["desc", "asc"], default: "desc" },
        limit: { type: "integer", minimum: 1, maximum: 75, default: 10 },
        region: { type: "string", description: "Optional economic region code or name" },
      },
      required: ["indicator"],
    },
    annotations: { readOnlyHint: true, openWorldHint: false },
  },
  {
    name: "get_investment_figures",
    title: "Infrastructure and investment figures",
    description: "Official figures with source and date: national GDP, industrial output and fixed-capital investment 2025 (DSK, current prices where stated), rail and Baku Metro annual totals (DSK), Karabakh and East Zangezur reconstruction funding, " +
      "foreign direct investment, ADB / World Bank / EBRD commitments. Items marked plan are draft budgets or plans, not executed figures. " +
      "Optional group filter: national, transport, karabakh, investment, ifi.",
    inputSchema: { type: "object", properties: { group: { type: "string", enum: ["national", "transport", "karabakh", "investment", "ifi"], description: "Only this group (default: all)." } } },
    annotations: { readOnlyHint: true, openWorldHint: false },
  },
  {
    name: "get_price_index",
    title: "Consumer price inflation by city and district",
    description: "Official DSK consumer price index, compared with the previous year (105.6 = prices 5.6% higher): national totals 2023-2025 (all goods and services, food, non-food, paid services) " +
      "and, for 58 of the 75 cities and districts, 2020-2025. With place: that city or district only. DSK publishes no index for the Nakhchivan districts, the liberated territories and Khankandi, so they have none.",
    inputSchema: { type: "object", properties: { place: { type: "string", description: "City or district name or code (default: national figures and every unit that has an index)." } } },
    annotations: { readOnlyHint: true, openWorldHint: false },
  },
  {
    name: "find_buyer",
    title: "State buyer in public procurement",
    description: "A state buyer from the 100 largest on etender.gov.az (public contracts, 2020 and later): total contracts and amount, share of all procurement, amount by year, split by procurement method " +
      "(open tender, direct, single source, quotation), the five largest legal suppliers and the place of the buyer's office. Search by name (Azerbaijani or English fragment, e.g. 'Təhsil Nazirliyi', 'Azərsu') or by id. " +
      "Without a query it lists the top buyers. Amounts are CenPo estimates from the portal's public contract list, not official totals. Natural-person suppliers are counted, never named.",
    inputSchema: { type: "object", properties: {
      query: { type: "string", description: "Buyer name fragment or page id (default: the largest buyers)" },
      place: { type: "string", description: "Optional: only buyers whose office is in this city/district (Azerbaijani name, e.g. Bakı, Ağdam)" },
      limit: { type: "integer", minimum: 1, maximum: 25, default: 5 } } },
    annotations: { readOnlyHint: true, openWorldHint: false },
  },
  {
    name: "find_company",
    title: "Company profile (large tender winners and taxpayers)",
    description: "Public profile of one of about 130 large Azerbaijani companies: the largest public-tender winners (etender.gov.az, 2020 and later) and the largest taxpayers in the official list. " +
      "Gives activity, website, phone and email as the company itself publishes them (not verified by CenPo), rank among tender winners and among taxpayers, and tender totals (CenPo estimate). " +
      "Search by name fragment. A confidence of 'probable' means the website matches the name only loosely. Never contains personal data or tax numbers.",
    inputSchema: { type: "object", properties: {
      query: { type: "string", description: "Company name fragment or id" },
      limit: { type: "integer", minimum: 1, maximum: 25, default: 5 } }, required: ["query"] },
    annotations: { readOnlyHint: true, openWorldHint: false },
  },
  {
    name: "check_claim",
    title: "Compare a claim with the official figure",
    description: "Checks one claim that has one place, one indicator and one number (for example \"Average monthly wage in Shaki is 900 manat\", Azerbaijani or English) against the official DSK figure. " +
      "Returns the matched place, indicator and year, the claimed and official values, the difference (percent, or percentage points for rates) and the source. It never says true or false: the difference is for the reader to judge. " +
      "Refuses (status other than ok) when the claim has no number, several numbers, two places, no known indicator or year, or a unit that does not fit, and says why. Indicators: population, area, density, population change, wage, unemployment, income, retail trade, investment.",
    inputSchema: { type: "object", properties: { claim: { type: "string", description: "One sentence with one place, one indicator and one number." } }, required: ["claim"] },
    annotations: { readOnlyHint: true, openWorldHint: false },
  },
  {
    name: "list_indicators",
    title: "Indicators, definitions and sources",
    description: "Definitions, units, official/estimate tags and source tables of every indicator, the national totals, and the data sources with licences.",
    inputSchema: { type: "object", properties: {} },
    annotations: { readOnlyHint: true, openWorldHint: false },
  },
];

function result(obj) {
  return { content: [{ type: "text", text: JSON.stringify(obj, null, 1) }], structuredContent: obj };
}
const toolError = (msg) => ({ content: [{ type: "text", text: msg }], isError: true });

async function callTool(ctx, name, args = {}) {
  const d = await load(ctx);
  if (name === "search_places") {
    const q = String(args.query || "").slice(0, 100);
    const hits = find(d, q, 10).map((c) => c.kind === "unit"
      ? { code: c.obj.code, kind: c.obj.kind === "şəhər" ? "city" : "district", name_en: enFull(c.obj), name_az: c.obj.full,
          economic_region: d.byFips.get(c.obj.region)?.name_en, population: c.obj.population, page: unitPage(c.obj, "en") }
      : { code: c.obj.fips, kind: "economic_region", name_en: `${c.obj.name_en} economic region`, name_az: c.obj.full,
          population: c.obj.population, page: regionPage(c.obj, "en") });
    return result({ query: q, results: hits });
  }
  if (name === "get_place") {
    const q = String(args.place || "").trim().slice(0, 100);
    const byCode = d.byCode.get(q.toUpperCase()) || null;
    const byFips = /^\d{1,2}$/.test(q) ? d.byFips.get(q.padStart(2, "0")) : null;
    const hit = byCode ? { kind: "unit", obj: byCode } : byFips ? { kind: "region", obj: byFips } : find(d, q, 1)[0];
    if (!hit) return toolError(`No city, district or economic region matches "${q}". Try search_places.`);
    return result({ ...(hit.kind === "unit" ? unitRecord(d, hit.obj) : regionRecord(d, hit.obj)),
      source: "State Statistical Committee of the Republic of Azerbaijan (DSK) via CenPo, https://cenpo.com", license: "CC BY 4.0 (CenPo); DSK data CC0" });
  }
  if (name === "rank") {
    const def = IND[args.indicator];
    if (!def) return toolError(`Unknown indicator. Use one of: ${Object.keys(IND).join(", ")}.`);
    let pool = d.units;
    let regionName = null;
    if (args.region) {
      const r = /^\d{1,2}$/.test(String(args.region)) ? d.byFips.get(String(args.region).padStart(2, "0"))
        : find(d, String(args.region), 20).find((c) => c.kind === "region")?.obj;
      if (!r) return toolError(`No economic region matches "${args.region}".`);
      pool = pool.filter((u) => u.region === r.fips);
      regionName = `${r.name_en} economic region`;
    }
    const asc = args.order === "asc";
    const limit = Math.max(1, Math.min(75, parseInt(args.limit ?? 10, 10) || 10));
    const rows = pool.map((u) => [def.get(u), u]).filter(([v]) => v != null).sort((a, b) => (asc ? a[0] - b[0] : b[0] - a[0]));
    return result({
      indicator: args.indicator, label: def.label, unit: def.unit, tag: def.tag, source: def.source, order: asc ? "asc" : "desc",
      region: regionName, count_with_data: rows.length,
      results: rows.slice(0, limit).map(([v, u], i) => ({ rank: i + 1, code: u.code, name_en: enFull(u), name_az: u.full, value: v, page: unitPage(u, "en") })),
    });
  }
  if (name === "get_investment_figures") {
    const r = await ctx.env.ASSETS.fetch(new Request(new URL("/data/invest.json", ctx.request.url)));
    if (!r.ok) return toolError("The investment figures are not available right now.");
    const inv = await r.json();
    const g = args.group ? String(args.group) : null;
    if (g && !inv.groups.includes(g)) return toolError(`Unknown group. Use one of: ${inv.groups.join(", ")}.`);
    return result({ ...inv, items: g ? inv.items.filter((i) => i.group === g) : inv.items, page: `${SITE}/en/investment/` });
  }
  if (name === "find_buyer") {
    const r = await ctx.env.ASSETS.fetch(new Request(new URL("/data/buyers.json", ctx.request.url)));
    if (!r.ok) return toolError("The procurement figures are not available right now.");
    const b = await r.json();
    const q = fold(String(args.query || "").slice(0, 100));
    const pl = fold(String(args.place || "").slice(0, 60));
    const limit = Math.max(1, Math.min(25, parseInt(args.limit ?? 5, 10) || 5));
    const office = (x) => (x.office && x.office.place) || null;
    let rows = b.buyers.filter((x) => (!q || x.id === q || fold(x.name).includes(q) || fold(x.id).includes(q)) && (!pl || fold(office(x) || "") === pl));
    if (!rows.length) return toolError(`No buyer among the 100 largest matches "${args.query || ""}". Try a shorter name fragment.`);
    const share = (t) => (t ? { contracts: t.contracts, million_azn: t.million_azn, share_pct: t.share_pct } : null);
    const out = rows.slice(0, limit).map((x) => ({
      rank: x.rank, id: x.id, name: x.name, contracts: x.contracts, million_azn: x.million_azn, share_of_all_procurement_pct: x.share_of_all_pct,
      years_million_azn: x.years, first_year: x.first_year, last_year: x.last_year,
      procurement_methods: { open_tender: share(x.types.open), direct: share(x.types.direct), single_source: share(x.types.single), quotation: share(x.types.quote) },
      distinct_legal_suppliers: x.distinct_legal_suppliers, top5_suppliers_share_pct: x.top5_share_pct,
      top_suppliers: (x.top_suppliers || []).map((s) => ({ name: s.name, contracts: s.contracts, million_azn: s.million_azn, share_pct: s.share_pct,
        ...(s.company_id ? { company_profile: `${SITE}/en/companies/#c-${s.company_id}` } : {}) })),
      office_place: office(x), office_basis: x.office?.basis || null,
      page: `${SITE}/en/buyers/${x.id}/`,
    }));
    return result({
      count_matched: rows.length, results: out, tag: "estimate",
      source: "etender.gov.az public contract list (Azerbaijan e-procurement portal), collected through " + b.meta.collected_through + "; calculations by CenPo",
      method: "AZN contracts only; probable scale errors counted at 1/100; single contracts of 1 bn AZN or more left out of totals; suppliers grouped by tax number; natural persons counted, never named. Single source = a legal procurement method, not an irregularity.",
      all_buyers_page: `${SITE}/en/buyers/`, license: "CC BY 4.0 (CenPo); portal data is public",
    });
  }
  if (name === "find_company") {
    const r = await ctx.env.ASSETS.fetch(new Request(new URL("/data/companies.json", ctx.request.url)));
    if (!r.ok) return toolError("The company profiles are not available right now.");
    const c = await r.json();
    const q = fold(String(args.query || "").slice(0, 100));
    if (!q) return toolError("Give a company name fragment, e.g. 'Azersun' or 'Euroline'.");
    const limit = Math.max(1, Math.min(25, parseInt(args.limit ?? 5, 10) || 5));
    const rows = c.companies.filter((x) => x.id === q || fold(x.name).includes(q) || fold(x.id).includes(q));
    if (!rows.length) return toolError(`No profile among the ${c.companies.length} large companies matches "${args.query}". Only large tender winners and taxpayers are listed.`);
    return result({
      count_matched: rows.length, collected_on: c.collected_on,
      results: rows.slice(0, limit).map((x) => ({
        id: x.id, name: x.name, confidence: x.confidence, activity: x.activity, website: x.site, phone: x.phone, email: x.email, address: x.address, note: x.note,
        tender_winner: x.tender ? { rank: x.tender.rank, million_azn: x.tender.million_azn, contracts: x.tender.contracts, first_year: x.tender.first_year, last_year: x.tender.last_year,
          single_source_share_pct: x.tender.single_source_share_pct, open_tender_share_pct: x.tender.open_tender_share_pct, tag: "estimate" } : null,
        taxpayer: x.tax ? { rank: x.tax.rank, million_azn: x.tax.million_azn, tag: "official" } : null,
        page: `${SITE}/en/companies/#c-${x.id}`,
      })),
      source: "Company's own website (activity and contacts, not verified by CenPo); etender.gov.az public contract list; official list of largest taxpayers",
      license: "CC BY 4.0 (CenPo)",
    });
  }
  if (name === "check_claim") {
    const text = String(args.claim || "").slice(0, 240).trim();
    if (!text) return toolError("Give one sentence with one place, one indicator and one number, e.g. \"Average monthly wage in Shaki is 900 manat\".");
    const r = checkClaim(d, text, { find, fold, IND, WORDS });
    const WHY = {
      no_number: "The claim has no number.", many_numbers: "The claim has several numbers; check one number at a time.", comparison: "The claim compares two places; check one place at a time (or use rank).",
      no_place: "No city, district or economic region was found in the claim.", no_indicator: "The indicator was not recognised (population, area, density, population change, wage, unemployment, income, retail trade, investment).",
      unit_mismatch: "The unit in the claim does not fit the indicator.", year_unavailable: "CenPo has no figure for that year.", no_value: "There is no official figure for this place and indicator.", empty: "The claim is empty.",
    };
    if (r.status !== "ok") return result({ status: r.status, claim: text, reason: WHY[r.status] || "Not checked.", ...(r.place ? { place: r.place } : {}), ...(r.available ? { years_available: r.available } : {}) });
    const total = ["income_total", "retail_trade_total", "investment_total"].includes(r.indicator);
    const unit = r.indicator === "unemployment" || r.indicator === "change" ? "%" : total ? "AZN" : IND[r.indicator].unit;
    const round = (x) => Math.round(x * 1000) / 1000;
    return result({
      status: "ok", claim: text, verdict: "none: only the two numbers and their difference are given",
      place: { code: r.obj.code || r.obj.fips, kind: r.kind === "unit" ? (r.obj.kind === "şəhər" ? "city" : "district") : "economic_region", name_en: r.kind === "unit" ? enFull(r.obj) : `${r.obj.name_en} economic region`, name_az: r.obj.full,
        page: r.kind === "unit" ? unitPage(r.obj, "en") : regionPage(r.obj, "en") },
      indicator: { key: r.indicator, label: IND[r.indicator].label, unit, tag: IND[r.indicator].tag, source: IND[r.indicator].source }, year: r.year,
      claimed: round(r.claimed), official: round(r.official),
      difference: round(r.difference), ...(r.in_percentage_points ? { difference_unit: "percentage points" } : { difference_pct: round(r.difference_pct * 100) }),
      claim_says_approximately: r.approximate, close_within_5_percent: r.close,
      notes: [...(r.obj.notes || []), ...((r.obj.econ || {}).scope === "nmr" ? ["Economic figures are for the Nakhchivan Autonomous Republic as a whole; DSK does not split them by district."] : [])],
    });
  }
  if (name === "get_price_index") {
    const r = await ctx.env.ASSETS.fetch(new Request(new URL("/data/prices.json", ctx.request.url)));
    if (!r.ok) return toolError("The price figures are not available right now.");
    const p = await r.json();
    const row = (u) => ({ code: u.code, name_en: enFull(u), name_az: u.full, index_by_year: Object.fromEntries(p.years.map((y, i) => [y, p.units[u.code][i]])),
      change_2025_pct: Math.round((p.units[u.code][0] - 100) * 10) / 10, page: unitPage(u, "en") });
    const meta = { unit: "index, previous year = 100 (105.6 = prices 5.6% higher)", tag: "official", source: p.tables.PR_1_7.url, tables: p.tables, note: p.note, license: p.license };
    const q = String(args.place || "").trim().slice(0, 100);
    if (q) {
      const hit = d.byCode.get(q.toUpperCase()) ? { kind: "unit", obj: d.byCode.get(q.toUpperCase()) } : find(d, q, 1)[0];
      if (!hit || hit.kind !== "unit") return toolError(`No city or district matches "${q}". Try search_places.`);
      if (!p.units[hit.obj.code]) return toolError(`DSK publishes no consumer price index for ${enFull(hit.obj)}.`);
      return result({ ...row(hit.obj), national: p.national, ...meta });
    }
    return result({ national: p.national, units: d.units.filter((u) => p.units[u.code]).map(row), without_index: p.missing, ...meta });
  }
  if (name === "list_indicators") {
    const n = d.nation;
    return result({
      indicators: Object.entries(IND).map(([k, def]) => ({ id: k, label: def.label, unit: def.unit, tag: def.tag, source: def.source })),
      tags: { official: "DSK's official figure, unchanged", estimate: "CenPo calculation from official figures (method: https://cenpo.com/en/data/)" },
      national: { population: n.population, area_km2: n.area_km2, date: d.date, wage_2025_azn: n.econ?.wage, unemployment_2025_pct: n.econ?.unemployment,
        income_per_person_month_2025_azn_estimate: n.econ?.income_pc },
      sources: d.sources.map((s) => ({ id: s.id, title: s.title, publisher: s.publisher, license: s.license, vintage: s.vintage, tag: s.tag })),
      downloads: [`${SITE}/data/cenpo-units.csv`, `${SITE}/data/cenpo-regions.csv`, `${SITE}/data/units.json`],
    });
  }
  return null;
}

// ---------------------------------------------------------------------------------------------------------------
// JSON-RPC

async function handle(ctx, msg) {
  const isReq = msg && typeof msg === "object" && "id" in msg && msg.id !== null && typeof msg.method === "string";
  const ok = (r) => ({ jsonrpc: "2.0", id: msg.id, result: r });
  const err = (code, message) => ({ jsonrpc: "2.0", id: msg?.id ?? null, error: { code, message } });
  if (!msg || msg.jsonrpc !== "2.0" || typeof msg.method !== "string") return "id" in (msg || {}) ? err(-32600, "Invalid Request") : null;
  if (!isReq) return null; // notifications (notifications/initialized, cancelled, …): nothing to answer
  switch (msg.method) {
    case "initialize": {
      const asked = msg.params?.protocolVersion;
      return ok({ protocolVersion: PROTOCOLS.includes(asked) ? asked : PROTOCOLS[0], capabilities: { tools: { listChanged: false } },
        serverInfo: SERVER, instructions: INSTRUCTIONS });
    }
    case "ping":
      return ok({});
    case "tools/list":
      return ok({ tools: TOOLS.map((t) => ({ ...t, annotations: { title: t.title, ...t.annotations, destructiveHint: false, idempotentHint: true } })) });
    case "tools/call": {
      const name = msg.params?.name;
      if (!TOOLS.some((t) => t.name === name)) return err(-32602, `Unknown tool: ${name}`);
      try {
        return ok(await callTool(ctx, name, msg.params?.arguments || {}));
      } catch (e) {
        return ok(toolError(`CenPo data could not be read: ${e.message}`));
      }
    }
    case "resources/list":
      return ok({ resources: [] });
    case "prompts/list":
      return ok({ prompts: [] });
    default:
      return err(-32601, `Method not found: ${msg.method}`);
  }
}

const json = (body, status = 200) => new Response(body == null ? null : JSON.stringify(body), {
  status, headers: { ...CORS, ...(body == null ? {} : { "Content-Type": "application/json" }) },
});

export async function onRequest(ctx) {
  const { request } = ctx;
  if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: CORS });
  if (request.method !== "POST") {
    return new Response(JSON.stringify({
      name: SERVER.title, transport: "MCP Streamable HTTP: POST JSON-RPC to this URL",
      add: "claude mcp add --transport http cenpo https://cenpo.com/mcp", docs: `${SITE}/en/data/`,
    }, null, 1), { status: 405, headers: { ...CORS, Allow: "POST, OPTIONS", "Content-Type": "application/json" } });
  }
  let body;
  try {
    const text = await request.text();
    if (text.length > 100000) return json({ jsonrpc: "2.0", id: null, error: { code: -32600, message: "Request too large" } }, 413);
    body = JSON.parse(text);
  } catch {
    return json({ jsonrpc: "2.0", id: null, error: { code: -32700, message: "Parse error" } }, 400);
  }
  if (Array.isArray(body)) {
    const out = (await Promise.all(body.slice(0, 20).map((m) => handle(ctx, m)))).filter(Boolean);
    return out.length ? json(out) : json(null, 202);
  }
  const out = await handle(ctx, body);
  return out ? json(out) : json(null, 202);
}

// Shared with functions/telegram.js (named exports other than onRequest* are not routed by Pages).
export { load, find, IND, enFull, unitPage, regionPage, fold };
