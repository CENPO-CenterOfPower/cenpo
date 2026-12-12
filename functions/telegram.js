// CenPo Telegram bot webhook: POST https://cenpo.com/telegram (Cloudflare Pages Function). No AI, no database, no logging:
// every answer is a lookup in the same DSK data the map and the MCP server use, with source and date. It replies in the
// webhook response itself, so the code never needs the bot token. Only the webhook secret is configured:
//   TELEGRAM_WEBHOOK_SECRET  (Pages secret) = the secret_token given to Telegram's setWebhook.
// Without it the endpoint answers 503 and does nothing.

import { load, find, IND, enFull, unitPage, regionPage, fold } from "./mcp.js";
import { checkClaim } from "./factcheck.js";

const SITE = "https://cenpo.com";

// Azerbaijani words people type for each indicator (folded: no diacritics), mapped to IND keys.
const WORDS = {
  population: ["ehali", "ehalinin sayi", "nefer"], area_km2: ["sahe", "erazi"], density: ["sixliq", "ehali sixligi"],
  change: ["deyisim", "ehali deyisimi", "artim"], wage: ["emek haqqi", "emekhaqqi", "maas", "emek haqi"],
  unemployment: ["issizlik", "issizlik seviyyesi"], income_total: ["gelir", "gelirler"], income_per_person: ["adambasina gelir", "gelir adambasina"],
  retail_trade_total: ["ticaret", "perakende ticaret"], retail_trade_per_person: ["adambasina ticaret"],
  investment_total: ["investisiya"], investment_per_person: ["adambasina investisiya"], elevation_mean: ["hundurluk", "relyef"],
};
const LABEL = {
  population: ["Əhali (01.01.2026)", "nəfər"], population_2019: ["Əhali (2019 siyahıyaalması)", "nəfər"], area_km2: ["Sahə", "km²"],
  density: ["Əhali sıxlığı", "nəfər/km²"], change: ["Əhali dəyişikliyi 2019→2026", "%"], wage: ["Orta aylıq əmək haqqı (2025)", "AZN"],
  unemployment: ["İşsizlik səviyyəsi (2025)", "%"], income_total: ["Əhalinin gəlirləri (2025, cəmi)", "min AZN"],
  income_per_person: ["Adambaşına aylıq gəlir (2025)", "AZN"], retail_trade_total: ["Pərakəndə ticarət (2025, cəmi)", "min AZN"],
  retail_trade_per_person: ["Adambaşına pərakəndə ticarət (2025)", "AZN/il"], investment_total: ["Əsas kapitala investisiya (2025, cəmi)", "min AZN"],
  investment_per_person: ["Adambaşına investisiya (2025)", "AZN/il"], elevation_mean: ["Orta hündürlük", "m"],
};
const SHOW = ["population", "area_km2", "density", "change", "wage", "unemployment", "income_per_person", "retail_trade_per_person", "investment_per_person"];

const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const group = (s) => s.replace(/\B(?=(\d{3})+(?!\d))/g, " ");
function num(key, v) {
  if (key === "change") return `${v >= 0 ? "+" : ""}${(v * 100).toFixed(1).replace(".", ",")}`;
  const dec = key === "unemployment" || key === "density" || key === "wage" ? 1 : 0;
  const [i, f] = Math.abs(v).toFixed(dec).split(".");
  return `${v < 0 ? "-" : ""}${group(i)}${f && Number(f) ? "," + f : ""}`;
}
const line = (key, v) => `${LABEL[key][0]}: <b>${num(key, v)}</b> ${LABEL[key][1]}${IND[key].tag === "estimate" ? " (təxmini, CenPo hesablaması)" : ""}`;
const FOOT = "Mənbə: DSK (Dövlət Statistika Komitəsi); “təxmini” CenPo-nun rəsmi rəqəmlərdən hesabıdır.";

const HELP = [
  "<b>CenPo</b>: Azərbaycan üzrə rəsmi rəqəmlər, mənbəsi ilə: 75 şəhər və rayon, ölkə iqtisadiyyatı, sənaye, investisiya, süni intellekt siyasəti. Botda süni intellekt yoxdur: cavab birbaşa rəsmi mənbədən gəlir.",
  "",
  "/rayon Şəki: bir yerin göstəriciləri (və ya sadəcə adı yazın)",
  "/reytinq əmək haqqı: ən yüksək 10 (əlavə: <code>10</code>, <code>aşağı</code>)",
  "/gostericiler: reytinq üçün göstəricilər",
  "/investisiya: ölkə üzrə əsas kapitala investisiya (daxili, xarici, neft-qaz)",
  "/senaye: sənaye buraxılışı və fəaliyyət göstərən müəssisələr",
  "/iqtisadiyyat: ÜDM və onun istifadəsi",
  "/ticaret: xarici ticarət (ixrac, idxal, ixracın strukturu)",
  "/bank: Mərkəzi Bankın kredit və əmanət portfeli, ehtiyatlar, məzənnə; rayon üzrə: <code>/bank Şəki</code>",
  "/muessise: mikro, kiçik və orta müəssisələr (say, mülkiyyət, iqtisadiyyatda payı); rayon üzrə: <code>/reytinq müəssisə</code>",
  "/qiymet: istehlak qiymətləri (inflyasiya), ölkə üzrə; şəhər və rayon üzrə: <code>/reytinq inflyasiya</code>",
  "/ai: süni intellekt üzrə rəsmi çərçivə və beynəlxalq indeks",
  "/yoxla: bir rəqəmli iddianı rəsmi rəqəmlə müqayisə edir, məsələn: <code>/yoxla Şəkidə orta aylıq əmək haqqı 900 manatdır</code> (hökm vermir, yalnız rəqəmləri və fərqi göstərir)",
  "",
  "Məsələn: <code>/reytinq işsizlik 5 aşağı</code>",
  "Sayt və xəritə: " + SITE,
].join("\n");

const reply = (chat_id, text) => ({ method: "sendMessage", chat_id, text, parse_mode: "HTML", disable_web_page_preview: true });
const clean = (t) => t.replace(/^\/(\w+)(@\w+)?/, "/$1").trim();

function indicatorKey(q) {
  const f = fold(q);
  if (IND[f]) return f;
  const keys = Object.keys(WORDS).sort((a, b) => Math.max(...WORDS[b].map((w) => w.length)) - Math.max(...WORDS[a].map((w) => w.length)));
  // longest phrase wins ("adambaşına gəlir" before "gəlir")
  let best = null, bl = 0;
  for (const k of keys) for (const w of WORDS[k]) if ((f === w || f.includes(w)) && w.length > bl) { best = k; bl = w.length; }
  return best;
}

async function place(ctx, d, q) {
  const hit = find(d, q, 3);
  if (!hit.length) return `“${esc(q)}” üzrə şəhər, rayon və ya iqtisadi rayon tapılmadı. Rayonun adını yazın, məsələn: <code>/rayon Şəki</code>`;
  const c = hit[0];
  const o = c.obj;
  const out = [];
  if (c.kind === "unit") {
    const s = d.byFips.get(o.region);
    out.push(`<b>${esc(o.full)}</b>${s ? `, ${esc(s.full)}` : ""}`);
  } else out.push(`<b>${esc(o.full)}</b>`);
  for (const k of SHOW) {
    const v = IND[k].get(o);
    if (v != null) out.push(line(k, v));
    if (k === "investment_per_person" && c.kind === "unit") {
      try { const m = await msmeData(ctx); const i = m.units[o.code]; if (i) out.push(`Mikro, kiçik və orta müəssisələr (${m.years[0]}): <b>${ent(i[0])}</b>, 1000 nəfərə <b>${num("density", m.per_1000[o.code])}</b> (təxmini, CenPo hesablaması)`); } catch { /* optional */ }
    }
    if (k === "retail_trade_per_person" && c.kind === "unit") {
      try { const b = await bankData(ctx); const i = b.units[o.code]; if (i) out.push(`Kredit portfeli (${b.period.replace("-", "/")}): <b>${mlnAzn(i[0])} ₼</b>, əmanət portfeli <b>${mlnAzn(i[3])} ₼</b>; POS-terminal ${sp(i[5])}, bankomat ${sp(i[6])} (Mərkəzi Bank)`); } catch { /* optional */ }
    }
    if (k === "unemployment" && c.kind === "unit") {
      try { const p = await prices(ctx); const i = p.units[o.code]; if (i) out.push(`Qiymət artımı (${p.years[0]}): <b>${inf(i[0])}</b> (ölkə üzrə ${inf(p.national.total[0])})`); } catch { /* the line is optional */ }
    }
  }
  const e = o.econ || {};
  if (e.scope === "nmr") out.push("Qeyd: iqtisadi rəqəmlər Naxçıvan MR üzrə cəmidir, DSK onları rayonlara bölmür.");
  for (const n of o.notes || []) out.push(`Qeyd: ${esc(n)}`);
  out.push("", `${c.kind === "unit" ? unitPage(o, "az") : regionPage(o, "az")}`, FOOT);
  const more = hit.slice(1).map((h) => h.obj.full).join(", ");
  if (more) out.push(`Bənzər: ${esc(more)}`);
  return out.join("\n");
}

function rank(d, args) {
  const asc = args.some((a) => ["asagi", "az", "asc", "en az"].includes(fold(a)));
  const nArg = args.find((a) => /^\d{1,2}$/.test(a));
  const limit = Math.max(1, Math.min(25, nArg ? parseInt(nArg, 10) : 10));
  const words = args.filter((a) => a !== nArg && !["asagi", "az", "asc", "desc", "yuxari"].includes(fold(a)));
  const key = indicatorKey(words.join(" "));
  if (!key) return "Göstərici tapılmadı. /gostericiler yazın. Məsələn: <code>/reytinq əmək haqqı</code>";
  const rows = d.units.map((u) => [IND[key].get(u), u]).filter(([v]) => v != null).sort((a, b) => (asc ? a[0] - b[0] : b[0] - a[0])).slice(0, limit);
  const out = [`<b>${LABEL[key][0]}</b>, ${asc ? "ən aşağı" : "ən yüksək"} ${rows.length}:`];
  const SMALL = 20000;
  const isSmall = (u) => key !== "population" && u.population != null && u.population < SMALL;
  rows.forEach(([v, u], i) => out.push(`${i + 1}. ${esc(u.full)}: <b>${num(key, v)}</b> ${LABEL[key][1]}${isSmall(u) ? " *" : ""}`));
  if (rows.some(([, u]) => isSmall(u))) out.push("", "* Əhalisi 20 min nəfərdən azdır: kiçik əhaliyə görə rəqəm yanıltıcı ola bilər.");
  if (IND[key].tag === "estimate") out.push("", "Qeyd: bu göstərici təxminidir (CenPo hesablaması); Qarabağ və Şərqi Zəngəzur üçün hesablanmır.");
  out.push("", FOOT, `${SITE}/az/`);
  return out.join("\n");
}

async function prices(ctx) {
  const r = await ctx.env.ASSETS.fetch(new Request(new URL("/data/prices.json", ctx.request.url)));
  if (!r.ok) throw new Error("prices data");
  return r.json();
}
const inf = (idx) => `${idx >= 100 ? "+" : "−"}${(Math.abs(idx - 100)).toFixed(1).replace(".", ",")} %`;
const CPI_FOOT = (p) => `Mənbə: DSK, qiymət indeksləri, cədvəl ${Object.keys(p.tables).map((k) => k.replace("PR_", "").replace("_", ".")).join(" və ")} (yenilənib ${p.tables.PR_1_7.updated}). İndeks əvvəlki ilə görədir: +5,6 % qiymətlərin 5,6 % artması deməkdir.`;

async function bankData(ctx) {
  const r = await ctx.env.ASSETS.fetch(new Request(new URL("/data/banking.json", ctx.request.url)));
  if (!r.ok) throw new Error("banking data");
  return r.json();
}
// portfolios are in thousand manat; show million (or billion) manat
const mlnAzn = (k) => (k == null ? "–" : k >= 1e6 ? `${(k / 1e6).toFixed(1).replace(".", ",")} mlrd` : `${(k / 1e3).toFixed(1).replace(".", ",")} mln`);
const BANK_FOOT = (b) => `Mənbə: Azərbaycan Mərkəzi Bankı, makroiqtisadi naviqasiya paneli, ${b.period.replace("-", "/")} (oxundu ${b.tables.CB_REG.read}).`;

async function bankAnswer(ctx, d, args) {
  const b = await bankData(ctx);
  const q = args.join(" ").trim();
  if (q) {
    const hit = find(d, q, 1).filter((h) => h.kind === "unit")[0];
    const i = hit && b.units[hit.obj.code];
    if (!hit || !i) return `“${esc(q)}” üçün bank göstəriciləri tapılmadı. Şəhər və ya rayonun adını yazın, məsələn: <code>/bank Şəki</code>`;
    return [
      `<b>${esc(hit.obj.full)}: bank göstəriciləri</b> (${b.period.replace("-", "/")})`,
      `Kredit portfeli: <b>${mlnAzn(i[0])} ₼</b>; kreditlər üzrə orta faiz <b>${i[1].toFixed(1).replace(".", ",")} %</b>; vaxtı keçmiş kreditlər ${i[2].toFixed(1).replace(".", ",")} %`,
      `Əmanət portfeli: <b>${mlnAzn(i[3])} ₼</b>${i[4] == null ? "" : `; müddətli əmanətlər üzrə orta faiz ${i[4].toFixed(1).replace(".", ",")} %`}`,
      `POS-terminal: <b>${sp(i[5])}</b>; bankomat: <b>${sp(i[6])}</b>`,
      "", "Qeyd: panel portfelin borcalanın yaşayış yerinə, yoxsa bank filialının yerləşdiyi yerə görə sayıldığını bildirmir, ona görə adambaşına rəqəm hesablanmır; böyük şəhərlərin rəqəmini kiçik rayonlarla birbaşa müqayisə etməyin.",
      "", BANK_FOOT(b), `${unitPage(hit.obj, "az")}`,
    ].join("\n");
  }
  const n = b.national;
  return [
    `<b>Mərkəzi Bank: bank sektoru və ehtiyatlar</b> (${b.period.replace("-", "/")}, ölkə üzrə)`,
    `Kredit portfeli: <b>${(n.credit_portfolio / 1000).toFixed(1).replace(".", ",")} mlrd ₼</b>; kreditlər üzrə orta faiz ${n.avg_credit_rate_pct} %; vaxtı keçmiş ${String(n.overdue_credit_pct).replace(".", ",")} %`,
    `Əmanət portfeli: <b>${(n.deposit_portfolio / 1000).toFixed(1).replace(".", ",")} mlrd ₼</b>; müddətli əmanətlər üzrə orta faiz ${n.avg_term_deposit_rate_pct} %`,
    `Valyuta ehtiyatları: <b>${String(n.reserves_bn_usd).replace(".", ",")} mlrd $</b>`,
    `Rəsmi məzənnə: 1 ABŞ dolları = <b>${n.usd_azn.toFixed(4).replace(".", ",")} ₼</b>, 1 avro = ${n.eur_azn.toFixed(4).replace(".", ",")} ₼`,
    `POS-terminal: ${sp(n.pos_terminals)}; bankomat: ${sp(n.atms)}`,
    "", "Rayon və şəhər üzrə: <code>/bank Şəki</code> yazın.",
    "", BANK_FOOT(b), `${SITE}/az/investisiya/`,
  ].join("\n");
}

async function msmeData(ctx) {
  const r = await ctx.env.ASSETS.fetch(new Request(new URL("/data/msme.json", ctx.request.url)));
  if (!r.ok) throw new Error("msme data");
  return r.json();
}
const ent = (n) => sp(Math.round(n));
const ppct = (v) => `${v.toFixed(1).replace(".", ",")} %`;

async function msmeAnswer(ctx) {
  const m = await msmeData(ctx);
  const n = m.national, a = (k) => n[k]["2024"], b = (k) => n[k]["2023"];
  return [
    `<b>Mikro, kiçik və orta müəssisələr</b> (DSK, ${m.years[0]}):`,
    `Aktiv müəssisələr: <b>${ent(a("all_msme")[0])}</b> (2023: ${ent(b("all_msme")[0])}); bütün aktiv müəssisələrin ${ppct(a("share_active_enterprises")[0])}`,
    `Hüquqi şəxslər ${ent(a("legal_persons")[0])}, fərdi sahibkarlar ${ent(a("individual_entrepreneurs")[0])}`,
    `Mikro ${ent(a("all_msme")[1])}, kiçik ${ent(a("all_msme")[2])}, orta ${ent(a("all_msme")[3])}`,
    "",
    "<b>Mülkiyyət növü üzrə:</b>",
    `Dövlət: <b>${ent(a("state_owned")[0])}</b> (2023: ${ent(b("state_owned")[0])})`,
    `Özəl: <b>${ent(a("privately_owned")[0])}</b>; xarici: ${ent(a("foreign_owned")[0])}; birgə: ${ent(a("jointly_owned")[0])}`,
    "",
    "<b>İqtisadiyyatda payı:</b>",
    `Əlavə dəyər: ${ppct(a("share_value_added")[0])} (qeyri neft-qaz: ${ppct(a("share_value_added_non_oil_gas")[0])})`,
    `İşçilərin sayı: ${ppct(a("share_employees")[0])} (qeyri neft-qaz: ${ppct(a("share_employees_non_oil_gas")[0])})`,
    `Əsas kapitala investisiya: ${ppct(a("share_fixed_capital_investment")[0])} (qeyri neft-qaz: ${ppct(a("share_fixed_capital_investment_non_oil_gas")[0])})`,
    "",
    "Qeyd: bu, yalnız mikro, kiçik və orta müəssisələrdir; iri müəssisələr (o cümlədən böyük dövlət şirkətləri) bu cədvəllərə daxil deyil. CenPo konkret şirkətlərin siyahısını vermir.",
    "Dövlət müəssisələri üçün rəsmi DSK cədvəli tapılmayıb. Üçüncü tərəf mənbə: OECD hesabatı (2022-ci ilin sonu: dövlət payı 10 % və çox olan 2 165 kommersiya subyekti və 454 publik hüquqi şəxs; tərif və sayma qaydaları fərqlidir): oecd.org",
    "Rayon üzrə say: <code>/reytinq müəssisə</code> və ya rayonun adı.",
    "", `Mənbə: DSK, sahibkarlıq cədvəlləri 001_1, 002, 005 (yenilənib ${m.tables.MS_002.updated}). Payların bir hissəsi ilkin rəqəmdir (2023).`, `${SITE}/az/investisiya/`,
  ].join("\n");
}

async function msmeRank(ctx, d, args) {
  const m = await msmeData(ctx);
  const asc = args.some((x) => ["asagi", "az", "asc"].includes(fold(x)));
  const nArg = args.find((x) => /^\d{1,2}$/.test(x));
  const limit = Math.max(1, Math.min(25, nArg ? parseInt(nArg, 10) : 10));
  const per = args.some((x) => /^(1000|nefere|adambasina)$/.test(fold(x)));
  const rows = d.units.map((u) => [per ? m.per_1000[u.code] : (m.units[u.code] || [])[0], u]).filter(([v]) => v != null)
    .sort((x, y) => (asc ? x[0] - y[0] : y[0] - x[0])).slice(0, limit);
  const fmt = (v) => (per ? v.toFixed(1).replace(".", ",") : ent(v));
  const out = [`<b>${per ? "1000 nəfərə düşən mikro, kiçik və orta müəssisə" : "Aktiv mikro, kiçik və orta müəssisələr"}, ${m.years[0]}</b>, ${asc ? "ən az" : "ən çox"} ${rows.length}:`];
  rows.forEach(([v, u], i) => out.push(`${i + 1}. ${esc(u.full)}: <b>${fmt(v)}</b>`));
  out.push("", per ? "1000 nəfərə düşən say CenPo hesablamasıdır (2024 müəssisələri / 01.01.2026 əhalisi); təxminidir." : "Rəqəm DSK-nındır. Ümumi say əhalidən asılıdır: müqayisə üçün <code>/reytinq müəssisə 1000</code>.");
  out.push(`DSK ${Object.keys(m.units).length} şəhər və rayon üçün say verir; Naxçıvan üzrə yalnız MR cəmi var, rayonlar üzrə bölgü yoxdur.`, "", `Mənbə: DSK, sahibkarlıq cədvəli 3 (yenilənib ${m.tables.MS_003.updated}).`, `${SITE}/az/`);
  return out.join("\n");
}

async function priceAnswer(ctx) {
  const p = await prices(ctx);
  const n = p.national, y = n.years;
  const row = (name, a) => `${name}: <b>${inf(a[0])}</b> (2024: ${inf(a[1])}; 2023: ${inf(a[2])})`;
  return [
    `<b>İstehlak qiymətləri, ölkə üzrə</b> (əvvəlki ilə görə, ${y[0]}):`,
    row("Cəmi (mal və xidmətlər)", n.total), row("Ərzaq, içki, tütün", n.food), row("Qeyri-ərzaq malları", n.non_food), row("Ödənişli xidmətlər", n.services),
    "", "Şəhər və rayon üzrə: <code>/reytinq inflyasiya</code> yazın və ya rayonun adını göndərin.",
    "", CPI_FOOT(p), `${SITE}/az/investisiya/`,
  ].join("\n");
}

async function priceRank(ctx, d, args) {
  const p = await prices(ctx);
  const asc = args.some((a) => ["asagi", "az", "asc"].includes(fold(a)));
  const nArg = args.find((a) => /^\d{1,2}$/.test(a));
  const limit = Math.max(1, Math.min(25, nArg ? parseInt(nArg, 10) : 10));
  const rows = d.units.map((u) => [(p.units[u.code] || [])[0], u]).filter(([v]) => v != null).sort((a, b) => (asc ? a[0] - b[0] : b[0] - a[0])).slice(0, limit);
  const out = [`<b>Qiymət artımı, ${p.years[0]}</b> (əvvəlki ilə görə), ${asc ? "ən aşağı" : "ən yüksək"} ${rows.length}:`];
  rows.forEach(([v, u], i) => out.push(`${i + 1}. ${esc(u.full)}: <b>${inf(v)}</b>`));
  out.push("", `Ölkə üzrə: <b>${inf(p.national.total[0])}</b>. DSK ${Object.keys(p.units).length} şəhər və rayon üçün indeks verir; Naxçıvan rayonları, azad olunmuş ərazilər və Xankəndi üçün rəqəm yoxdur.`, "", CPI_FOOT(p), `${SITE}/az/`);
  return out.join("\n");
}

const mlrd = (v) => (v / 1e6).toFixed(2).replace(".", ",");
const pct1 = (v) => v.toFixed(1).replace(".", ",");
const chg = (p) => `${p >= 100 ? "+" : "−"}${pct1(Math.abs(p - 100))} %`;

async function investment(ctx) {
  const r = await ctx.env.ASSETS.fetch(new Request(new URL("/data/national-investment.json", ctx.request.url)));
  if (!r.ok) throw new Error("investment data");
  const d = await r.json();
  const y = Object.keys(d.years).sort().pop();
  const v = d.years[y];
  const share = (a) => pct1((a / v.total) * 100);
  const out = [
    `<b>Əsas kapitala investisiya, ${y}</b> (ölkə üzrə)`,
    `Cəmi: <b>${mlrd(v.total)} mlrd manat</b> (əvvəlki ilə görə müqayisəli qiymətlərlə ${chg(v.total_pct)})`,
    `Daxili mənbələr: ${mlrd(v.domestic)} mlrd manat (${chg(v.domestic_pct)})`,
    `Xarici mənbələr: ${mlrd(v.foreign)} mlrd manat (${chg(v.foreign_pct)}); cəmin ${share(v.foreign)} %-i (təxmini, CenPo hesablaması)`,
  ];
  if (v.oil_gas != null) {
    out.push(`Neft-qaz sektoru: ${mlrd(v.oil_gas)} mlrd manat (${chg(v.oil_gas_pct)})`);
    out.push(`Qeyri-neft-qaz sektoru: ${mlrd(v.non_oil_gas)} mlrd manat (${chg(v.non_oil_gas_pct)}); cəmin ${share(v.non_oil_gas)} %-i (təxmini, CenPo hesablaması)`);
  }
  try {
    const e = await economy(ctx), b = e.cbar_bop;
    const t = (v) => sp(Math.round(v)) ;
    out.push("", `<b>Birbaşa xarici investisiya, ${b.year}</b> (Mərkəzi Bank, ödəniş balansı)`,
      `Cəlb olunmuş: <b>${(b.fdi_attracted / 1000).toFixed(1).replace(".", ",")} mlrd $</b>; repatriasiya: ${(Math.abs(b.fdi_repatriation) / 1000).toFixed(1).replace(".", ",")} mlrd $; xalis öhdəliklər ${t(Math.abs(b.fdi_net_liabilities))} mln $ azalıb`,
      `Xaricə yönəldilmiş: ${t(b.fdi_outward)} mln $. Neft-qaz sektorunun payı: ${pct1(b.oil_gas_share_of_fdi_pct)} %`,
      `Cari əməliyyatlar balansı: <b>+${(b.current_account / 1000).toFixed(1).replace(".", ",")} mlrd $</b> (xarici ticarət balansı ${(b.goods_trade_balance / 1000).toFixed(1).replace(".", ",")}, xidmətlər ${(b.services_balance / 1000).toFixed(1).replace(".", ",")} mlrd $)`,
      "Axın (dollar) ilə əsas kapitala investisiya (manat) fərqli göstəricilərdir, bir-biri ilə toplanmır.");
  } catch { /* optional block */ }
  out.push("", "Qeyd: bu, il üzrə rəsmi rəqəmdir; il ərzindəki cari rəqəmlər (yanvar–oktyabr və s.) fərqli ola bilər.");
  out.push(`Mənbə: DSK, cədvəllər DT_BE_029 (yenilənib ${d.tables.DT_BE_029.updated}) və DT_BE_028 (${d.tables.DT_BE_028.updated}); Mərkəzi Bank, ödəniş balansı 2025. “Təxmini” CenPo-nun rəsmi rəqəmlərdən hesabıdır.`, d.tables.DT_BE_029.url);
  return out.join("\n");
}

async function economy(ctx) {
  const r = await ctx.env.ASSETS.fetch(new Request(new URL("/data/national-economy.json", ctx.request.url)));
  if (!r.ok) throw new Error("economy data");
  return r.json();
}
const bn = (v) => (v / 1000).toFixed(1).replace(".", ",");
const sp = (n) => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, " ");
const trio = (a, f) => `${f(a[0])} (2024: ${f(a[1])}; 2023: ${f(a[2])})`;
const FOOT2 = (d, ids) => `Mənbə: DSK, cədvəllər ${ids.map((i) => `${i} (yenilənib ${d.tables[i].updated})`).join(", ")}. “Təxmini” CenPo-nun rəsmi rəqəmlərdən hesabıdır.`;

async function industry(ctx) {
  const d = await economy(ctx);
  const o = d.industry_output, e = d.industry_enterprises;
  const share = ((o.manufacturing[0] / o.all[0]) * 100).toFixed(1).replace(".", ",");
  return [
    "<b>Sənaye, 2025</b> (ölkə üzrə, cari qiymətlərlə; rəqəmlər mlrd manatla)",
    `Sənaye buraxılışı: <b>${bn(o.all[0])} mlrd manat</b> (2024: ${bn(o.all[1])}; 2023: ${bn(o.all[2])})`,
    `Mədən sənayesi: ${trio(o.mining, bn)}; bunun neft və təbii qaz hasilatı: ${trio(o.oil_gas, bn)}`,
    `Emal sənayesi: ${trio(o.manufacturing, bn)}; sənaye buraxılışında payı ${share} % (təxmini, CenPo hesablaması)`,
    `Elektrik, qaz və buxar: ${trio(o.energy, bn)}`,
    `Su təchizatı və tullantılar: ${trio(o.water, bn)}`,
    `Fəaliyyət göstərən sənaye müəssisələri: <b>${sp(e.all[0])}</b> (2024: ${sp(e.all[1])}; 2023: ${sp(e.all[2])}); bunun ${sp(e.manufacturing[0])} emal sənayesindədir`,
    "",
    "Qeyd: rəqəmlər cari qiymətlərlədir, qiymət dəyişikliyi nəzərə alınmayıb, ona görə illərin müqayisəsi real artımı göstərmir.",
    FOOT2(d, ["DT_BC_003", "DT_BC_002"]),
    d.tables.DT_BC_003.url,
  ].join("\n");
}

async function trade(ctx) {
  const d = await economy(ctx);
  const t = d.trade, sec = t.exports_by_section;
  const mn = bn;  // values are in million USD; bn() divides by 1000
  const q = (a) => `${mn(a[0])} (2024: ${mn(a[1])}; 2023: ${mn(a[2])})`;
  const fuels = sec.mineral_fuels_lubricants[0];
  const nonFuel = t.exports[0] - fuels;
  const lines = [
    "<b>Xarici ticarət, 2025</b> (ölkə üzrə, milyard ABŞ dolları)",
    `Dövriyyə: <b>${mn(t.turnover[0])} mlrd $</b> (2024: ${mn(t.turnover[1])}; 2023: ${mn(t.turnover[2])})`,
    `İxrac: <b>${mn(t.exports[0])}</b> (2024: ${mn(t.exports[1])}; 2023: ${mn(t.exports[2])})`,
    `İdxal: <b>${mn(t.imports[0])}</b> (2024: ${mn(t.imports[1])}; 2023: ${mn(t.imports[2])})`,
    `Saldo: ${mn(t.balance[0])} (2024: ${mn(t.balance[1])}; 2023: ${mn(t.balance[2])})`,
    "",
    "<b>İxracın strukturu (SITC bölmələri, 2025, mlrd $)</b>",
    `Mineral yanacaq və sürtkü yağları: ${mn(fuels)}; ixracın ${pct1((fuels / t.exports[0]) * 100)} %-i (təxmini, CenPo hesablaması)`,
    `Ərzaq və canlı heyvanlar: ${mn(sec.food_and_live_animals[0])}`,
    `Material üzrə təsnif edilən məmulatlar: ${mn(sec.manufactured_goods_by_material[0])}`,
    `Kimya məhsulları: ${mn(sec.chemicals[0])}`,
    `Maşın və nəqliyyat avadanlığı: ${mn(sec.machinery_transport_equipment[0])}`,
    `Mineral yanacaqdan başqa digər bölmələr cəmi: ${mn(nonFuel)} (təxmini, CenPo hesablaması)`,
    "",
    `Qeyd: rəqəmlər Dövlət Gömrük Komitəsinin məlumatlarına əsaslanır. Gömrük rəsmiləşdirilməsi başa çatmamış xam neft və təbii qazın statistik qiymətləndirmə dəyəri də nəzərə alınanda 2025 ixracı ${mn(t.exports_incl_estimated_crude_gas[0])} mlrd $ olur. “Mineral yanacaq” bölməsi neft məhsullarını da əhatə edir, ona görə o, “qeyri-neft ixracı” deyil.`,
    `Mənbə: DSK, xarici ticarət cədvəlləri XT001 və XT006 (yenilənib ${d.tables.XT001.updated}). “Təxmini” CenPo-nun rəsmi rəqəmlərdən hesabıdır.`,
    d.tables.XT001.url,
    "",
    ...(d.customs ? [
      "Cari il (Dövlət Gömrük Komitəsi, 01.01–31.10.2026, kumulyativ):",
      `• İxrac ${mn(d.customs.exports)} mlrd $, idxal ${mn(d.customs.imports)} mlrd $, dövriyyə ${mn(d.customs.turnover)} mlrd $`,
      `• Neft-qaz (HS 2709–2715): ${mn(d.customs.oil_gas_exports_hs2709_2715)} mlrd $`,
      `• Qeyri-neft ixracı (2709–2715 istisna, yenidən ixrac daxil): ${mn(d.customs.nonoil_exports_excl_hs2709_2715)} mlrd $`,
      `• Azərbaycan mənşəli qeyri-neft ixracı: ${mn(d.customs.nonoil_exports_azerbaijani_origin)} mlrd $ (ən böyük pay: tərəvəz və meyvə ${d.customs.top_azerbaijani_origin_nonoil[0].share_pct.toFixed(1).replace(".", ",")} %, mis filizləri ${d.customs.top_azerbaijani_origin_nonoil[1].share_pct.toFixed(1).replace(".", ",")} %, alüminium ${d.customs.top_azerbaijani_origin_nonoil[2].share_pct.toFixed(1).replace(".", ",")} %)`,
      "Qeyd: bu, ilin on ayı üzrə gömrük rəqəmidir, yuxarıdakı DSK-nın 2025 il cədvəli ilə müqayisə olunmur. “Qeyri-neft” iki tərifdə fərqlənir, ona görə ikisi də göstərilir.",
      d.tables.CU_2026_10.url,
    ] : []),
  ];
  return lines.join("\n");
}

async function gdpAnswer(ctx) {
  const d = await economy(ctx);
  const g = d.gdp;
  return [
    "<b>Ümumi daxili məhsul, 2025</b> (ölkə üzrə, cari qiymətlərlə; rəqəmlər mlrd manatla)",
    `ÜDM: <b>${bn(g.gdp[0])} mlrd manat</b> (2024: ${bn(g.gdp[1])}; 2023: ${bn(g.gdp[2])})`,
    `Son istehlak: ${trio(g.consumption, bn)}`,
    `Ümumi əsas kapital yığımı: ${trio(g.gfcf, bn)}`,
    `İxrac: ${trio(g.exports, bn)}`,
    `İdxal: ${trio(g.imports, bn)}`,
    "",
    "Qeyd: rəqəmlər cari qiymətlərlədir, real artım tempi bu cavabda yoxdur. Ölkə üzrə investisiya üçün /investisiya, sənaye üçün /senaye.",
    FOOT2(d, ["DT_BA_001"]),
    d.tables.DT_BA_001.url,
  ].join("\n");
}

const AI_TEXT = [
  "<b>Süni intellekt: rəsmi çərçivə və indeks</b>",
  "Strategiya: “Azərbaycan Respublikasının 2025–2028-ci illər üçün süni intellekt Strategiyası” (Prezident Sərəncamı, 19.03.2025). Məqsədlər: süni intellektin inkişafını sürətləndirmək, tədqiqatları təşviq etmək, texnologiya və idarəetmə mexanizmlərini təkmilləşdirmək, infrastrukturun əlçatanlığını və kadr potensialını gücləndirmək.",
  "https://president.az/az/articles/view/68364",
  "",
  "Rəqəmsal inkişafın sürətləndirilməsi üzrə Fəaliyyət Planı 2026–2028 (Sərəncam, 27.02.2026): planda, məsələn, milli GPU superkompüter mərkəzi, Azərbaycan dilində böyük dil modelləri və Hökumət buludu var. Bunlar plan bəndləridir, icra vəziyyəti bu cavabda yoxdur.",
  "https://mincom.gov.az/storage/pages/3994/azerbaycan-respublikasinda-reqemsal-inkisafin-suretlendirilmesine-dair-20262028-ci-iller-ucun-fealiyyet-planinin-tesdiq-edilmesi-haqqinda.pdf",
  "",
  "Beynəlxalq indeks (rəsmi statistika deyil): Oxford Insights, Hökumətin Süni İntellekt Hazırlığı İndeksi 2025 (195 ölkə). Azərbaycanın yeri mənbələrdə fərqli yazılır: Report.az və InfoCity 70-ci yer (bal 48,96–49,0; 2024-də 111-ci yer), ereforms.gov.az isə 69-cu yer bildirir. Oxford Insights-in öz səhifəsini aça bilmədiyim üçün dəqiq yer təsdiqlənməyib.",
  "https://ereforms.gov.az/en/media/xeberler/azerbaycan-suni-intellekt-uzre-qlobal-reytinqde-41-pille-irelileyib-2139",
  "https://report.az/en/ict/azerbaijan-climbs-41-positions-in-government-ai-readiness-index",
  "https://infocity.tech/2025/12/azerbajdzhan-voshel-v-tor-5-stran-yuzhnoj-i-centralnoj-azii-v-indekse-gotovnosti-pravitelstv-k-vnedreniyu-ii/",
  "",
  "CenPo burada rəsmi sənədləri və indeksi mənbəsi ilə göstərir; qiymətləndirmə vermir.",
].join("\n");

// /yoxla: one claim with one number. Shows the official figure and the difference; never says true or false.
const pctText = (x) => `${x >= 0 ? "+" : "−"}${Math.abs(x * 100).toFixed(1).replace(".", ",")} %`;
function claimValue(key, v) {
  if (key === "unemployment" || key === "change") return `${v.toFixed(1).replace(".", ",")} %`;
  if (key === "income_total" || key === "retail_trade_total" || key === "investment_total") return `${group(String(Math.round(v)))} AZN`;
  return `${num(key, v)} ${LABEL[key][1]}`;
}
function factAnswer(d, text) {
  if (!text) return "Bir rəqəmli iddia yazın, məsələn: <code>/yoxla Şəkidə orta aylıq əmək haqqı 900 manatdır</code>";
  const r = checkClaim(d, text, { find, fold, IND, WORDS });
  const q = `“${esc(r.claim || text)}”`;
  const ONE = "Yalnız <b>bir yer, bir göstərici və bir rəqəm</b> olan iddianı yoxlaya bilirəm. Məsələn: <code>/yoxla Gəncənin əhalisi 335 min nəfərdir</code>";
  if (r.status === "no_number") return `${q}: iddiada rəqəm tapılmadı. ${ONE}`;
  if (r.status === "many_numbers") return `${q}: iddiada bir neçə rəqəm var. ${ONE}`;
  if (r.status === "comparison") return `${q}: iki yerin müqayisəsini yoxlamıram. Hər yer üçün ayrıca iddia yazın və ya <code>/reytinq</code> işlədin.`;
  if (r.status === "no_place") return `${q}: şəhər və ya rayon tapılmadı. ${ONE}`;
  if (r.status === "no_indicator") return `${q}: ${esc(r.place)} üçün göstərici tanınmadı (əhali, sahə, sıxlıq, əmək haqqı, işsizlik, gəlir, ticarət, investisiya). /gostericiler yazın.`;
  const UNIT_AZ = { people: "nəfər", money: "manat", percent: "faiz", area: "km²", density: "nəfər/km²", length: "metr" };
  if (r.status === "unit_mismatch") return `${q}: iddiadakı vahid (${UNIT_AZ[r.claim_unit] || r.claim_unit}) bu göstəricinin vahidinə (${UNIT_AZ[r.indicator_unit] || r.indicator_unit}) uyğun gəlmir, müqayisə etmirəm.`;
  if (r.status === "year_unavailable") {
    const a = r.available;
    const have = a.length > 2 && a.every((y, i) => i === 0 || y === a[i - 1] + 1) ? `${a[0]}–${a[a.length - 1]}` : a.join(", ");
    return `${q}: ${esc(r.place)} üçün ${r.year} ilinin rəqəmi CenPo-da yoxdur. Olan illər: ${have}.`;
  }
  if (r.status === "no_value") return `${q}: ${esc(r.place)} üçün bu göstəricinin rəsmi rəqəmi yoxdur (CenPo-da bu rəqəm hesablanmır və ya DSK vermir).`;
  if (r.status !== "ok") return ONE;
  const base = LABEL[r.indicator][0].replace(/\s*\([^)]*\)/, "");
  const yr = r.year ? `, ${r.year}` : "";
  const out = [`<b>İddia:</b> ${esc(r.place)}, ${base}: <b>${claimValue(r.indicator, r.claimed)}</b>`,
    `<b>Rəsmi rəqəm:</b> <b>${claimValue(r.indicator, r.official)}</b> (${r.tag === "estimate" ? "təxmini, CenPo hesablaması" : "DSK"}${yr})`];
  if (r.in_percentage_points) {
    const pp = Math.round(r.difference * 10) / 10;
    out.push(pp === 0 ? "Fərq yoxdur." : `Fərq: iddia rəsmi rəqəmdən <b>${pp > 0 ? "+" : "−"}${Math.abs(pp).toFixed(1).replace(".", ",")} faiz bəndi</b> ${pp > 0 ? "yüksəkdir" : "aşağıdır"}.`);
  } else if (Math.abs(r.difference_pct) < 0.0005) out.push("Fərq yoxdur.");
  else out.push(`Fərq: iddia rəsmi rəqəmdən <b>${pctText(r.difference_pct)}</b> ${r.difference_pct > 0 ? "yüksəkdir" : "aşağıdır"}.`);
  if (r.close) out.push("İddia “təxminən” deyir və fərq 5 %-dən azdır: rəqəm rəsmi rəqəmə yaxındır.");
  for (const n of r.obj.notes || []) out.push(`Qeyd: ${esc(n)}`);
  if ((r.obj.econ || {}).scope === "nmr") out.push("Qeyd: iqtisadi rəqəmlər Naxçıvan MR üzrə cəmidir, DSK onları rayonlara bölmür.");
  out.push("", "Bu, hökm deyil: yalnız iki rəqəmin müqayisəsidir.", r.kind === "unit" ? unitPage(r.obj, "az") : regionPage(r.obj, "az"), FOOT);
  return out.join("\n");
}

function indicators() {
  return ["<b>Reytinq göstəriciləri</b> (<code>/reytinq əmək haqqı</code>):", ...Object.keys(WORDS).map((k) => `${LABEL[k][0]}: <code>${WORDS[k][0]}</code>`), "Qiymət artımı (2025): <code>inflyasiya</code>", "Mikro, kiçik və orta müəssisələr (2024): <code>müəssisə</code> (1000 nəfərə: <code>müəssisə 1000</code>)"].join("\n");
}

export async function answer(ctx, text) {
  const t = clean(String(text || "").slice(0, 200));
  if (!t) return HELP;
  const m = t.match(/^\/(\w+)\s*(.*)$/s);
  const cmd = m ? m[1].toLowerCase() : null;
  const rest = m ? m[2].trim() : t;
  if (cmd === "start" || cmd === "help" || cmd === "kömək" || cmd === "komek") return HELP;
  if (cmd === "gostericiler") return indicators();
  if (cmd === "investisiya") return investment(ctx);
  if (cmd === "senaye") return industry(ctx);
  if (cmd === "ticaret" || cmd === "ixrac") return trade(ctx);
  if (cmd === "iqtisadiyyat") return gdpAnswer(ctx);
  if (cmd === "qiymet" || cmd === "inflyasiya") return priceAnswer(ctx);
  if (cmd === "bank" || cmd === "kredit" || cmd === "emanet") return bankAnswer(ctx, rest ? await load(ctx) : null, rest.split(/\s+/).filter(Boolean));
  if (cmd === "muessise" || cmd === "sahibkarliq") return msmeAnswer(ctx);
  if (cmd === "ai" || cmd === "si") return AI_TEXT;
  const d = await load(ctx);
  if (cmd === "yoxla" || cmd === "check") return factAnswer(d, rest);
  if (cmd === "reytinq" || cmd === "rank") {
    const a = rest.split(/\s+/).filter(Boolean);
    if (/muessise|sahibkar|kos\b/.test(fold(a.filter((x) => !/^\d+$/.test(x)).join(" ")))) return msmeRank(ctx, d, a);
    return /inflyasiya|qiymet|qiymat/.test(fold(a.filter((x) => !/^\d+$/.test(x)).join(" "))) ? priceRank(ctx, d, a) : rank(d, a);
  }
  if (cmd && cmd !== "rayon" && cmd !== "place") return "Bu əmr tanınmır.\n\n" + HELP;
  return rest ? place(ctx, d, rest) : "Rayonun adını yazın, məsələn: <code>/rayon Şəki</code>";
}

export async function onRequest(ctx) {
  const { request, env } = ctx;
  if (request.method !== "POST") return new Response("CenPo Telegram bot webhook", { status: 405, headers: { Allow: "POST" } });
  if (!env.TELEGRAM_WEBHOOK_SECRET) return new Response("not configured", { status: 503 });
  if (request.headers.get("x-telegram-bot-api-secret-token") !== env.TELEGRAM_WEBHOOK_SECRET) return new Response("forbidden", { status: 403 });
  let u;
  try { u = await request.json(); } catch { return new Response("bad request", { status: 400 }); }
  const msg = u.message || u.edited_message;
  if (!msg || !msg.chat || typeof msg.text !== "string") return new Response(null, { status: 200 });
  let text;
  try { text = await answer(ctx, msg.text); } catch { text = "Data hazırda oxuna bilmir. Bir az sonra yenidən yoxlayın."; }
  return new Response(JSON.stringify(reply(msg.chat.id, text)), { status: 200, headers: { "Content-Type": "application/json" } });
}

// Shared with pipeline/tests/factcheck_eval.mjs (named exports other than onRequest* are not routed by Pages).
export { WORDS };
