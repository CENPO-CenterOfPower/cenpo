// Share images (1200×630 JPEG) for the static pages: one per city/rayon, economic region and fact, in AZ, EN, TR, ZH and RU.
// Reads build/og-cards.json written by pipeline/build_pages.py and renders each card with Playwright.
// Chinese text uses Noto Sans CJK SC from the system (fonts-noto-cjk); the Latin brand faces come first.
//
//   npm i --prefix build @fontsource/montserrat@5.1.0 @fontsource/ibm-plex-sans@5.1.0   (brand fonts, once)
//   node pipeline/og_cards.mjs web            # all cards
//   node pipeline/og_cards.mjs web tr,zh      # only these languages
import { createRequire } from "node:module";
import { readFileSync, writeFileSync, mkdirSync, existsSync } from "node:fs";
import { dirname, resolve, join } from "node:path";

// CommonJS resolution finds a global or local Playwright install alike
const { chromium } = createRequire(import.meta.url)("playwright");

const web = resolve(process.argv[2] || "web");
const root = dirname(web);
const only = process.argv[3] ? new Set(process.argv[3].split(",")) : null;
const cards = JSON.parse(readFileSync(join(root, "build", "og-cards.json"), "utf8")).filter((c) => !only || only.has(c.lang));
const HTML_LANG = { az: "az", en: "en", tr: "tr", zh: "zh-Hans", ru: "ru" };
const TAGS = { az: { official: "Rəsmi", estimate: "Təxmin" }, en: { official: "Official", estimate: "Estimate" },
  tr: { official: "Resmî", estimate: "Tahmin" }, zh: { official: "官方", estimate: "估算" }, ru: { official: "Официально", estimate: "Оценка" } };
const fontDirs = [join(root, "build", "node_modules", "@fontsource"), process.env.FONTSOURCE_DIR].filter(Boolean);
const fontDir = fontDirs.find((d) => existsSync(join(d, "montserrat")));
if (!fontDir) throw new Error("brand fonts missing: npm i --prefix build @fontsource/montserrat @fontsource/ibm-plex-sans");
const face = (family, pkg, w) => ["latin", "latin-ext", "cyrillic", "cyrillic-ext"].map((s) =>
  `@font-face{font-family:"${family}";font-weight:${w};src:url("file://${fontDir}/${pkg}/files/${pkg}-${s}-${w}-normal.woff2") format("woff2");}`).join("");
const fonts = [face("Montserrat", "montserrat", 600), face("Montserrat", "montserrat", 700),
  face("IBM Plex Sans", "ibm-plex-sans", 400), face("IBM Plex Sans", "ibm-plex-sans", 500), face("IBM Plex Sans", "ibm-plex-sans", 600)].join("");

const page = `<!doctype html><html><head><meta charset="utf-8"><style>${fonts}
*{box-sizing:border-box}html,body{margin:0;width:1200px;height:630px;overflow:hidden}
body{background:radial-gradient(ellipse at 30% 45%,#0c2257 0%,#010928 70%);color:#eef2fa;font-family:"IBM Plex Sans","Noto Sans CJK SC",sans-serif}
.map{position:absolute;left:28px;top:40px;width:610px;height:520px}
.map img,.map svg{position:absolute;inset:0;width:100%;height:100%}
.hl-reg{fill:rgba(58,131,240,.6)}.hl-own{fill:#f55d1a}
.side{position:absolute;left:668px;top:52px;width:494px;bottom:40px;display:flex;flex-direction:column}
.k{font-size:20px;letter-spacing:.06em;text-transform:uppercase;color:#79aefe;line-height:1.3}
h1{font-family:Montserrat,"Noto Sans CJK SC";font-weight:700;font-size:58px;line-height:1.04;letter-spacing:-.02em;margin:10px 0 22px}
.stats{display:grid;grid-template-columns:1fr 1fr;gap:16px 22px}
.s .l{font-size:19px;color:#a3acc0}.s .v{font-family:Montserrat,"Noto Sans CJK SC";font-weight:700;font-size:38px;line-height:1.15;white-space:nowrap}
.s .d{font-size:16px;color:#a3acc0}
.foot{margin-top:auto;display:flex;align-items:center;gap:14px;font-size:19px;color:#a3acc0}
.foot img{height:30px}
body.fact .map{left:40px;top:120px;width:420px;height:360px}
body.fact .side{left:500px;top:64px;width:660px}
.big{font-family:Montserrat,"Noto Sans CJK SC";font-weight:700;font-size:96px;line-height:1;color:#9cc3ff;margin:16px 0 18px;white-space:nowrap}
.txt{font-size:31px;line-height:1.3}
.src{font-size:18px;color:#a3acc0;margin-top:16px}
.tag{display:inline-block;font-size:16px;padding:3px 8px;border-radius:5px;margin-right:8px}
.tag-official{border:1.5px solid #3a83f0;color:#9cc3ff}.tag-estimate{border:1.5px dashed #fe8052;color:#fe8052}
body.nomap .side{left:80px;width:1040px}body.nomap .map{display:none}
html:lang(zh) h1,html:lang(zh) .big{letter-spacing:0}
</style></head><body>
<div class="map"><img src="file://${web}/assets/az-hex.svg"><div id="ov"></div></div>
<div class="side" id="side"></div></body></html>`;

const tmp = join(root, "build", "og-template.html");
writeFileSync(tmp, page);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const browser = await chromium.launch();
const p = await browser.newPage({ viewport: { width: 1200, height: 630 }, deviceScaleFactor: 1 });
await p.goto("file://" + tmp);
await p.evaluate(() => document.fonts.ready);
let n = 0;
for (const c of cards) {
  const tagTxt = TAGS[c.lang] || TAGS.en;
  const side = c.fact
    ? `<div class="k">${esc(c.kicker)}</div><div class="big">${esc(c.value)}</div><div class="txt">${esc(c.text)}</div>
       <div class="src"><span class="tag tag-${c.tagkind}">${esc(c.tagtxt || tagTxt[c.tagkind])}</span>${esc(c.src)}</div>`
    : `<div class="k">${esc(c.kicker)}</div><h1>${esc(c.title)}</h1>
       <div class="stats">${c.stats.map((s) => `<div class="s"><div class="l">${esc(s.l)}</div><div class="v">${esc(s.v)}</div><div class="d">${esc(s.d)}</div></div>`).join("")}</div>`;
  const foot = `<div class="foot"><img src="file://${web}/img/cenpo-lockup-dark.svg"><span>cenpo.com · ${esc(c.tag)}</span></div>`;
  await p.evaluate(({ side, ov, cls, lang }) => {
    document.documentElement.lang = lang;
    document.getElementById("side").innerHTML = side;
    document.getElementById("ov").innerHTML = ov;
    document.body.className = cls;
  }, { side: side + foot, ov: c.svg || "", cls: (c.fact ? "fact" : "") + (c.fact && !c.svg ? " nomap" : ""), lang: HTML_LANG[c.lang] || "en" });
  // long titles: shrink until the card fits
  await p.evaluate(() => {
    const h = document.querySelector("h1");
    for (let s = 58; h && s > 34 && h.scrollHeight > 2.2 * s; s -= 4) h.style.fontSize = s + "px";
    const t = document.querySelector(".txt");
    for (let s = 31; t && s > 20 && document.querySelector(".side").scrollHeight > 540; s -= 2) t.style.fontSize = s + "px";
  });
  await p.evaluate(() => Promise.all([...document.images].map((i) => (i.complete ? 0 : new Promise((r) => (i.onload = i.onerror = r))))));
  const out = join(web, c.out);
  mkdirSync(dirname(out), { recursive: true });
  await p.screenshot({ path: out, type: "jpeg", quality: 82 });
  n++;
}
await browser.close();
console.log(`${n} share images`);
