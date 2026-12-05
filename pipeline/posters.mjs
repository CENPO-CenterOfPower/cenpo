// Map posters for link previews and social posts: Azerbaijan's hexagons coloured by a lens (the map's own colours and
// domain), with title, legend and source. Writes web/og/<lang>/landing.jpg (1200×630, the /az/, /en/, /tr/, /zh/ and
// /ru/ previews) and web/og/posters/<lens>-<lang>.png (1600×1200). Chinese uses the system's Noto Sans CJK SC.
//
//   node pipeline/posters.mjs web          (fonts as for og_cards.mjs)
import { createRequire } from "node:module";
import { readFileSync, writeFileSync, mkdirSync, existsSync } from "node:fs";
import { dirname, resolve, join } from "node:path";

const { chromium } = createRequire(import.meta.url)("playwright");
const web = resolve(process.argv[2] || "web");
const root = dirname(web);
const J = (p) => JSON.parse(readFileSync(join(web, "data", p), "utf8"));
const world = J("world.json"), units = J("units.json").units, lenses = J("lenses.json").lenses, nation = J("nation.json").nation;
const fontDir = [join(root, "build", "node_modules", "@fontsource"), process.env.FONTSOURCE_DIR].find((d) => d && existsSync(join(d, "montserrat")));
if (!fontDir) throw new Error("brand fonts missing (see og_cards.mjs)");
const face = (f, pkg, w) => ["latin", "latin-ext", "cyrillic", "cyrillic-ext"].map((s) =>
  `@font-face{font-family:"${f}";font-weight:${w};src:url("file://${fontDir}/${pkg}/files/${pkg}-${s}-${w}-normal.woff2") format("woff2");}`).join("");
const fonts = face("Montserrat", "montserrat", 700) + face("Montserrat", "montserrat", 600) + face("IBM Plex Sans", "ibm-plex-sans", 400) + face("IBM Plex Sans", "ibm-plex-sans", 500);

// hex grid (web/js/hex.js): pointy-top, odd-r
const { radius: R, cols } = world.grid;
const W = Math.sqrt(3) * R, H = 1.5 * R;
const cx = (i) => W * ((i % cols) + 0.5 * (Math.floor(i / cols) & 1));
const cy = (i) => H * Math.floor(i / cols);
const land = [];
for (let i = 0; i < world.owner.length; i++) if (world.owner[i] >= 0 && world.water[i] === 0) land.push(i);
const x0 = Math.min(...land.map(cx)) - W, x1 = Math.max(...land.map(cx)) + W;
const y0 = Math.min(...land.map(cy)) - R * 1.5, y1 = Math.max(...land.map(cy)) + R * 1.5;
const hex = (i, k = 0.92) => {
  const a = 0.8660254 * R * k, b = 0.5 * R * k;
  return `M${(cx(i) + a).toFixed(1)},${(cy(i) - b).toFixed(1)}l0,${(2 * b).toFixed(2)}l${(-a).toFixed(2)},${b.toFixed(2)}l${(-a).toFixed(2)},${(-b).toFixed(2)}l0,${(-2 * b).toFixed(2)}l${a.toFixed(2)},${(-b).toFixed(2)}z`;
};
const codeOf = world.counties.map((c) => c.geoid);
const byCode = new Map(units.map((u) => [u.code, u]));

function lerp(c1, c2, t) {
  const p = (c) => [1, 3, 5].map((k) => parseInt(c.slice(k, k + 2), 16));
  const a = p(c1), b = p(c2);
  return "#" + a.map((v, i) => Math.round(v + (b[i] - v) * t).toString(16).padStart(2, "0")).join("");
}
function colour(ramp, t) {
  t = Math.max(0, Math.min(1, t));
  const f = t * (ramp.length - 1), i = Math.min(ramp.length - 2, Math.floor(f));
  return lerp(ramp[i], ramp[i + 1], f - i);
}

function mapSvg(lens, get) {
  const [lo, hi] = lens.domain;
  const groups = new Map();
  for (const i of land) {
    const c = world.county[i];
    const u = c >= 0 ? byCode.get(codeOf[c]) : null;
    const v = u ? get(u) : null;
    const col = v == null ? "#2a3558" : colour(lens.ramp, (v - lo) / (hi - lo));
    if (!groups.has(col)) groups.set(col, []);
    groups.get(col).push(hex(i));
  }
  return `<svg viewBox="${x0.toFixed(1)} ${y0.toFixed(1)} ${(x1 - x0).toFixed(1)} ${(y1 - y0).toFixed(1)}" preserveAspectRatio="xMidYMid meet">` +
    [...groups].map(([c, d]) => `<path fill="${c}" d="${d.join("")}"/>`).join("") + "</svg>";
}

const legend = (lens, fmt) => {
  const stops = lens.ramp.map((c, i) => `${c} ${(100 * i / (lens.ramp.length - 1)).toFixed(0)}%`).join(",");
  return `<div class="leg"><div class="bar" style="background:linear-gradient(90deg,${stops})"></div>
    <div class="ticks"><span>≤ ${fmt(lens.domain[0])}</span><span>≥ ${fmt(lens.domain[1])}</span></div></div>`;
};

// thousands as on the pages: 1 103 (AZ, RU, no-break space), 1,103 (EN, ZH), 1.103 (TR)
const SEP = { az: "\u00a0", en: ",", tr: ".", zh: ",", ru: "\u00a0" };
const num = (v, lang) => String(Math.round(v)).replace(/\B(?=(\d{3})+(?!\d))/g, SEP[lang]);
// Russian noun after a number: 1 манат, 2–4 маната, 5+ манатов (11–14 манатов)
const ruPlural = (n, f) => { n = Math.abs(Math.round(n)); const a = n % 10, b = n % 100; return f[a === 1 && b !== 11 ? 0 : a >= 2 && a <= 4 && (b < 12 || b > 14) ? 1 : 2]; };
const MANAT = ["манат", "маната", "манатов"];
const T = {
  wage: {
    lens: "wage", get: (u) => u.econ?.wage,
    en: { k: "Azerbaijan in hexagons · 2025", t: "Average monthly wage by city and district", s: `National average ${num(nation.econ.wage, "en")} AZN. Official figures: State Statistical Committee (DSK), open data table DT_AB_080.`, u: "AZN" },
    az: { k: "Azərbaycan altıbucaqlılarda · 2025", t: "Şəhər və rayonlar üzrə orta aylıq əmək haqqı", s: `Ölkə üzrə ${num(nation.econ.wage, "az")} ₼. Rəsmi rəqəmlər: Dövlət Statistika Komitəsi, açıq data, cədvəl DT_AB_080.`, u: "₼" },
    tr: { k: "Altıgenlerle Azerbaycan · 2025", t: "Şehir ve rayonlara göre ortalama aylık ücret", s: `Ülke ortalaması ${num(nation.econ.wage, "tr")} manat. Resmî rakamlar: Devlet İstatistik Komitesi (DSK), açık veri, tablo DT_AB_080.`, u: "manat" },
    zh: { k: "六边形里的阿塞拜疆 · 2025", t: "各城市和区的月均工资", s: `全国平均 ${num(nation.econ.wage, "zh")} 马纳特。官方数据：阿塞拜疆国家统计委员会（DSK）开放数据，表 DT_AB_080。`, u: "马纳特" },
    ru: { k: "Азербайджан в шестиугольниках · 2025", t: "Средняя месячная зарплата по городам и районам", s: `В среднем по стране — ${num(nation.econ.wage, "ru")} ${ruPlural(nation.econ.wage, MANAT)}. Официальные данные: Государственный статистический комитет (DSK), открытые данные, таблица DT_AB_080.`, u: (v) => ruPlural(v, MANAT) },
  },
};

const css = `${fonts}*{box-sizing:border-box}html,body{margin:0;overflow:hidden}
body{background:radial-gradient(ellipse at 40% 50%,#0c2257 0%,#010928 72%);color:#eef2fa;font-family:"IBM Plex Sans","Noto Sans CJK SC",sans-serif;position:relative}
.k{color:#79aefe;text-transform:uppercase;letter-spacing:.06em}h1{font-family:Montserrat,"Noto Sans CJK SC";font-weight:700;letter-spacing:-.02em;line-height:1.05;margin:0}
html:lang(zh) h1{letter-spacing:0}
.s{color:#a3acc0}.map svg{width:100%;height:100%}
.leg .bar{height:14px;border-radius:7px}.leg .ticks{display:flex;justify-content:space-between;color:#a3acc0;margin-top:6px}
.foot{display:flex;align-items:center;gap:14px;color:#a3acc0}.foot img{height:30px}`;

const browser = await chromium.launch();
const HTML_LANG = { az: "az", en: "en", tr: "tr", zh: "zh-Hans", ru: "ru" };
const ABOUT = { az: "Azərbaycanın açıq data atlası", en: "open data atlas of Azerbaijan", tr: "Azerbaycan'ın açık veri atlası", zh: "阿塞拜疆开放数据地图集", ru: "атлас открытых данных Азербайджана" };
async function render(htmlBody, w, h, out, type, lang) {
  const file = join(root, "build", "poster.html");
  writeFileSync(file, `<!doctype html><html lang="${HTML_LANG[lang]}"><head><meta charset="utf-8"><style>${css}</style></head><body style="width:${w}px;height:${h}px">${htmlBody}</body></html>`);
  const p = await browser.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 1 });
  await p.goto("file://" + file);
  await p.evaluate(() => document.fonts.ready);
  mkdirSync(dirname(out), { recursive: true });
  await p.screenshot({ path: out, type, ...(type === "jpeg" ? { quality: 85 } : {}) });
  await p.close();
}

for (const key of Object.keys(T)) {
  const spec = T[key];
  const lens = lenses.find((l) => l.id === spec.lens);
  for (const lang of ["en", "az", "tr", "zh", "ru"]) {
    const t = spec[lang];
    const fmt = (v) => `${num(v, lang)} ${typeof t.u === "function" ? t.u(v) : t.u}`;
    const svg = mapSvg(lens, spec.get);
    const logo = `<img src="file://${web}/img/cenpo-lockup-dark.svg">`;
    // 1200×630 link preview for /en/, /az/, /tr/, /zh/ and /ru/
    await render(`<div class="map" style="position:absolute;left:24px;top:36px;width:640px;height:560px">${svg}</div>
      <div style="position:absolute;left:680px;top:58px;width:490px;bottom:42px;display:flex;flex-direction:column">
        <div class="k" style="font-size:19px">${t.k}</div><h1 style="font-size:46px;margin:12px 0 16px">${t.t}</h1>
        <div class="s" style="font-size:19px;line-height:1.4">${t.s}</div>
        <div style="margin-top:26px">${legend(lens, fmt).replace('class="leg"', 'class="leg" style="font-size:17px"')}</div>
        <div class="foot" style="margin-top:auto;font-size:19px">${logo}<span>cenpo.com · ${ABOUT[lang]}</span></div></div>`,
      1200, 630, join(web, "og", lang, "landing.jpg"), "jpeg", lang);
    // 1600×1200 poster
    await render(`<div style="position:absolute;left:70px;top:56px;right:70px">
        <div class="k" style="font-size:24px">${t.k}</div><h1 style="font-size:58px;margin:10px 0 12px">${t.t}</h1>
        <div class="s" style="font-size:22px;max-width:1300px">${t.s}</div></div>
      <div class="map" style="position:absolute;left:60px;top:250px;width:1480px;height:800px">${svg}</div>
      <div style="position:absolute;left:70px;bottom:52px;width:520px;font-size:20px">${legend(lens, fmt)}</div>
      <div class="foot" style="position:absolute;right:70px;bottom:52px;font-size:22px">${logo}<span>cenpo.com</span></div>`,
      1600, 1200, join(web, "og", "posters", `${key}-${lang}.png`), "png", lang);
  }
}
await browser.close();
console.log("posters done");
