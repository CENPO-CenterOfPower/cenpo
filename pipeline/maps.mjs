// Downloadable maps of Azerbaijan from build/maps/geo.json (pipeline/maps_prep.py): administrative, economic regions,
// Karabakh and East Zangezur, Nakhchivan, Bakı. Each map in each language as PNG (2400 px), PDF (A4 landscape, vector)
// and SVG, written to web/maps/<lang>/<file>.* (names from pipeline/maps_spec.json).
//
// The map is drawn in Chromium with the brand fonts, so labels are measured exactly: each name goes inside its unit
// when it fits, else next to a dot, else on a short leader line, never over another label.
//
//   python3 -m http.server 8765 --bind 127.0.0.1 -d web &      # fonts for the renderer
//   node pipeline/maps.mjs web [langs] [map ids]                # e.g. node pipeline/maps.mjs web ru admin,baku
import { createRequire } from "node:module";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "..");
const WEB = path.resolve(process.argv[2] || path.join(ROOT, "web"));
const ONLY_LANGS = (process.argv[3] || "").split(",").filter(Boolean);
const ONLY_MAPS = (process.argv[4] || "").split(",").filter(Boolean);
const GEO = JSON.parse(fs.readFileSync(path.join(ROOT, "build", "maps", "geo.json"), "utf8"));
const SPEC = JSON.parse(fs.readFileSync(path.join(HERE, "maps_spec.json"), "utf8"));
const LOCKUP = fs.readFileSync(path.join(WEB, "img", "cenpo-lockup-dark.svg"), "utf8").replaceAll("#FFFFFF", "#010928");
const ORIGIN = "http://127.0.0.1:8765/";
const LANGS = ["az", "en", "tr", "zh", "ru"];
const W = 1600, H = 1131; // A4 landscape proportions

// Runs in the page: builds the SVG, places the labels, returns stats.
function draw({ geo, spec, map, lang, W, H, lockup }) {
  const NS = "http://www.w3.org/2000/svg";
  const N = geo.names[lang];
  const zh = lang === "zh";
  const loc = lang === "az" || lang === "tr" || lang === "ru" ? lang : "en";
  const up = (s) => (zh ? s : s.toLocaleUpperCase(loc));
  const SANS = zh ? "'IBM Plex Sans', 'Noto Sans CJK SC', sans-serif" : "'IBM Plex Sans', Arial, sans-serif";
  const HEAD_F = zh ? "Montserrat, 'Noto Sans CJK SC', sans-serif" : "Montserrat, 'IBM Plex Sans', Arial, sans-serif";
  const C = { sea: "#D6E6F5", seaText: "#3F6FA6", foreign: "#F1F1EE", foreignLine: "#C3C8CF", foreignText: "#8B929B",
    grey: "#E4E8ED", greyText: "#7A8491", ink: "#1B2230", region: "#5C6673", nation: "#010928", river: "#78A7D8", dot: "#010928" };
  const HEAD = 104, FOOT = 44;
  const frame = { x0: 0, y0: HEAD, x1: W, y1: H - FOOT };
  const el = (name, attrs = {}, parent) => {
    const e = document.createElementNS(NS, name);
    for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, String(v));
    if (parent) parent.appendChild(e);
    return e;
  };
  const svg = el("svg", { xmlns: NS, viewBox: `0 0 ${W} ${H}`, width: W, height: H, "font-family": SANS });
  document.body.appendChild(svg);
  const defs = el("defs", {}, svg);
  const clip = el("clipPath", { id: "frame" }, defs);
  el("rect", { x: frame.x0, y: frame.y0, width: frame.x1 - frame.x0, height: frame.y1 - frame.y0 }, clip);

  // which units are in focus and how each is filled
  const regionColour = Object.fromEntries(geo.regions.map((r) => [r.fips, r.colour]));
  const focus = map.focus || null;
  const isBaku = map.id === "baku";
  const inFocus = (u) => !isBaku && (!focus || focus.includes(u.region));
  const fine = !!focus || isBaku;
  const fillOf = (u) => {
    if (isBaku) return C.grey;
    if (!inFocus(u)) return C.grey;
    if (map.id === "nakhchivan") return u.colour || regionColour[u.region];
    return regionColour[u.region];
  };

  // view (km) → px
  const union = (boxes) => boxes.reduce((a, b) => [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[2], b[2]), Math.max(a[3], b[3])]);
  let view, reserveRight = 0;
  if (isBaku) view = union(geo.baku.map((b) => b.bbox));
  else if (focus) view = union(geo.units.filter(inFocus).map((u) => u.bbox));
  else { view = geo.outline.bbox; reserveRight = 300; }
  const padFrac = focus || isBaku ? 0.07 : 0.025;
  const vw = view[2] - view[0], vh = view[3] - view[1];
  view = [view[0] - vw * padFrac, view[1] - vh * padFrac * 1.3, view[2] + vw * padFrac, view[3] + vh * padFrac * 1.3];
  const availW = W - reserveRight - 40, availH = frame.y1 - frame.y0 - 24;
  const s = Math.min(availW / (view[2] - view[0]), availH / (view[3] - view[1]));
  const ox = 20 + (availW - (view[2] - view[0]) * s) / 2, oy = frame.y0 + 12 + (availH - (view[3] - view[1]) * s) / 2;
  const px = (p) => [ox + (p[0] - view[0]) * s, oy + (p[1] - view[1]) * s];
  // what lies in the frame at all (zoomed maps skip the rest: smaller SVG and PDF)
  const fx0 = view[0] - (ox - frame.x0) / s, fx1 = view[0] + (frame.x1 - ox) / s;
  const fy0 = view[1] - (oy - frame.y0) / s, fy1 = view[1] + (frame.y1 - oy) / s;
  const inView = (b) => !b || (b[2] >= fx0 && b[0] <= fx1 && b[3] >= fy0 && b[1] <= fy1);

  // geometry layers, drawn in km under one transform; strokes keep their pixel width
  const mapG = el("g", { "clip-path": "url(#frame)" }, svg);
  el("rect", { x: frame.x0, y: frame.y0, width: frame.x1 - frame.x0, height: frame.y1 - frame.y0, fill: C.sea }, mapG);
  const geoG = el("g", { transform: `translate(${ox} ${oy}) scale(${s}) translate(${-view[0]} ${-view[1]})` }, mapG);
  const stroke = (w, colour) => ({ stroke: colour, "stroke-width": w, "vector-effect": "non-scaling-stroke", "stroke-linejoin": "round" });
  for (const c of geo.countries) if (inView(c.bbox)) el("path", { d: c.d, fill: C.foreign, ...stroke(0.8, C.foreignLine) }, geoG);
  for (const l of geo.lakes) el("path", { d: l.d, fill: C.sea, ...stroke(0.6, "#B7CFE6") }, geoG);
  const unitPath = {};
  for (const u of geo.units) {
    if ((isBaku && u.code === "AZ-BA") || !inView(u.bbox)) continue;
    unitPath[u.code] = el("path", { d: fine ? u.df : u.d, fill: fillOf(u), ...stroke(0.9, "#FFFFFF") }, geoG);
  }
  const bakuPath = {};
  if (isBaku) for (const b of geo.baku) bakuPath[b.name] = el("path", { d: b.d, fill: b.colour, ...stroke(1.2, "#FFFFFF") }, geoG);
  if (map.id !== "nakhchivan" && !isBaku) {
    for (const r of geo.regions) if (!focus || focus.includes(r.fips)) el("path", { d: r.d, fill: "none", ...stroke(map.id === "regions" ? 1.6 : 1.3, C.region) }, geoG);
  }
  const riverEls = [];
  for (const r of geo.rivers) riverEls.push([r, el("path", { d: r.d, fill: "none", ...stroke(1.15, C.river), "stroke-linecap": "round" }, geoG)]);
  el("path", { d: fine ? geo.outline.df : geo.outline.d, fill: "none", ...stroke(1.7, C.nation) }, geoG);
  if (isBaku) {
    const ba = geo.units.find((u) => u.code === "AZ-BA");
    el("path", { d: ba.df, fill: "none", ...stroke(1.6, C.nation) }, geoG);
  }

  // label machinery
  const labelsG = el("g", {}, svg);
  const placed = [];
  const reserved = [];
  const inner = { x0: frame.x0 + 6, y0: frame.y0 + 6, x1: frame.x1 - 6, y1: frame.y1 - 6 };
  const overlaps = (a, b, pad = 1.5) => a.x0 < b.x1 + pad && a.x1 + pad > b.x0 && a.y0 < b.y1 + pad && a.y1 + pad > b.y0;
  const free = (b) => b.x0 >= inner.x0 && b.y0 >= inner.y0 && b.x1 <= inner.x1 && b.y1 <= inner.y1 &&
    !placed.some((p) => overlaps(b, p)) && !reserved.some((p) => overlaps(b, p, 4));
  const text = (str, attrs, lines) => {
    const t = el("text", { ...attrs }, labelsG);
    const ls = lines || [str];
    if (ls.length === 1) t.textContent = ls[0];
    else ls.forEach((l, i) => { const sp = el("tspan", { x: attrs.x ?? 0, dy: i === 0 ? 0 : "1.05em" }, t); sp.textContent = l; });
    return t;
  };
  const measure = (t) => { const b = t.getBBox(); return { w: b.width, h: b.height, dy: b.y }; };
  const halo = { stroke: "#FFFFFF", "stroke-width": 3, "stroke-linejoin": "round", "paint-order": "stroke" };
  const pointIn = (pathEl, x, y) => { // px → km, then the SVG geometry test
    const p = svg.createSVGPoint(); p.x = view[0] + (x - ox) / s; p.y = view[1] + (y - oy) / s;
    return pathEl.isPointInFill(p);
  };
  let skipped = 0;

  // Place one label: inside its area when it fits, else next to a dot, else on a leader line.
  function place(item) {
    const [cx, cy] = px(item.at);
    const rpx = item.r * s;
    for (let size = item.size; size >= item.min - 1e-6; size -= 0.5) {
      const t = text(item.text, { "font-size": size, "font-weight": item.weight || 500, fill: item.fill || C.ink,
        "font-family": item.family || SANS, "letter-spacing": item.spacing || 0, ...(item.halo === false ? {} : halo) }, item.lines);
      const m = measure(t);
      const tryAt = (x0, y0, leader) => {
        const b = { x0, y0, x1: x0 + m.w, y1: y0 + m.h };
        if (!free(b)) return false;
        if (item.lines && item.lines.length > 1) t.querySelectorAll("tspan").forEach((sp) => sp.setAttribute("x", x0 + m.w / 2));
        t.setAttribute("x", x0 + m.w / 2); t.setAttribute("y", y0 - m.dy); t.setAttribute("text-anchor", "middle");
        placed.push(b);
        if (leader) {
          const ex = Math.max(b.x0, Math.min(cx, b.x1)), ey = Math.max(b.y0, Math.min(cy, b.y1));
          labelsG.insertBefore(el("line", { x1: cx, y1: cy, x2: ex, y2: ey, stroke: "#5B6472", "stroke-width": 0.8 }), labelsG.firstChild);
        }
        if (leader !== undefined) {
          const d = el("circle", { cx, cy, r: 2.3, fill: C.dot, stroke: "#FFFFFF", "stroke-width": 0.8 }, labelsG);
          placed.push({ x0: cx - 3, y0: cy - 3, x1: cx + 3, y1: cy + 3 });
          labelsG.insertBefore(d, t);
        }
        return true;
      };
      const inside = item.dot !== true && m.w <= Math.max(rpx * 2.1, 18) && m.h <= rpx * 1.9 + 6;
      if (inside) {
        const shifts = [[0, 0], [0, -m.h * 0.6], [0, m.h * 0.6], [-m.w * 0.2, 0], [m.w * 0.2, 0], [0, -m.h * 1.1], [0, m.h * 1.1]];
        for (const [dx, dy] of shifts) {
          const x0 = cx - m.w / 2 + dx, y0 = cy - m.h / 2 + dy;
          if (item.area && !pointIn(item.area, x0 + m.w / 2, y0 + m.h / 2)) continue;
          if (tryAt(x0, y0)) return true;
        }
      }
      if (item.allowDot !== false) {
        const g = 5;
        const near = [[cx + g, cy - m.h / 2], [cx - g - m.w, cy - m.h / 2], [cx - m.w / 2, cy - g - m.h], [cx - m.w / 2, cy + g]];
        for (const [x0, y0] of near) if (tryAt(x0, y0, false)) return true;
        for (const dist of [16, 24, 34, 46, 60, 78]) {
          for (let k = 0; k < 16; k++) {
            const a = (k / 16) * Math.PI * 2;
            const bx = cx + Math.cos(a) * (dist + m.w / 2), by = cy + Math.sin(a) * (dist + m.h / 2);
            if (tryAt(bx - m.w / 2, by - m.h / 2, true)) return true;
          }
        }
      }
      t.remove();
    }
    skipped += 1;
    return false;
  }

  // title band, footer, lockup
  el("rect", { x: 0, y: 0, width: W, height: HEAD, fill: "#FFFFFF" }, svg);
  el("rect", { x: 0, y: H - FOOT, width: W, height: FOOT, fill: "#FFFFFF" }, svg);
  el("line", { x1: 0, y1: HEAD, x2: W, y2: HEAD, stroke: "#D9DEE5", "stroke-width": 1 }, svg);
  el("line", { x1: 0, y1: H - FOOT, x2: W, y2: H - FOOT, stroke: "#D9DEE5", "stroke-width": 1 }, svg);
  const nIn = geo.units.filter(inFocus).length;
  const title = el("text", { x: 36, y: 54, "font-family": HEAD_F, "font-size": 31, "font-weight": 700, fill: C.nation }, svg);
  title.textContent = map.title[lang];
  const sub = el("text", { x: 36, y: 84, "font-size": 15.5, fill: "#4A5565" }, svg);
  sub.textContent = map.subtitle[lang].replace("{n}", nIn) + (zh ? "，" : ", ") + spec.year;
  const foot = el("text", { x: 36, y: H - 17, "font-size": 11.5, fill: "#5F6B7A" }, svg);
  foot.textContent = spec.text.footer[lang].replace("{date}", N.bound_date).replace(/(\sг)\.\./g, "$1."); // 22 июля 2025 г.
  const lk = new DOMParser().parseFromString(lockup, "image/svg+xml").documentElement;
  const lkH = 34, lkW = lkH * (797.63 / 224.64);
  lk.setAttribute("x", W - 36 - lkW); lk.setAttribute("y", (HEAD - lkH) / 2); lk.setAttribute("width", lkW); lk.setAttribute("height", lkH);
  lk.removeAttribute("role");
  svg.appendChild(document.importNode(lk, true));

  // legend: economic regions (national maps) or the regions in focus
  const legendRegions = map.id === "admin" || map.id === "regions" ? geo.regions : map.id === "karabakh" ? geo.regions.filter((r) => focus.includes(r.fips)) : [];
  if (legendRegions.length) {
    const rowH = 22, lw = 268, lh = 46 + legendRegions.length * rowH;
    const lx = W - lw - 28, ly = frame.y0 + 22;
    el("rect", { x: lx, y: ly, width: lw, height: lh, rx: 8, fill: "#FFFFFF", "fill-opacity": 0.94, stroke: "#D5DBE3" }, svg);
    const lt = el("text", { x: lx + 16, y: ly + 28, "font-family": HEAD_F, "font-size": 14, "font-weight": 700, fill: C.nation }, svg);
    lt.textContent = spec.text.legend[lang];
    legendRegions.forEach((r, i) => {
      const y = ly + 44 + i * rowH;
      el("rect", { x: lx + 16, y: y, width: 18, height: 13, rx: 2.5, fill: r.colour, stroke: "#8E98A5", "stroke-width": 0.6 }, svg);
      const t = el("text", { x: lx + 44, y: y + 11, "font-size": 13, fill: C.ink }, svg);
      t.textContent = N.regions[r.fips];
    });
    reserved.push({ x0: lx, y0: ly, x1: lx + lw, y1: ly + lh });
  }

  // locator (zoomed maps): Azerbaijan with the area of this map
  if (focus || isBaku) {
    const ob = geo.outline.bbox, iw = 220, ih = 165;
    const ix = W - iw - 28, iy = frame.y1 - ih - 22;
    const is = Math.min((iw - 20) / (ob[2] - ob[0]), (ih - 20) / (ob[3] - ob[1]));
    const iox = ix + (iw - (ob[2] - ob[0]) * is) / 2, ioy = iy + (ih - (ob[3] - ob[1]) * is) / 2;
    el("rect", { x: ix, y: iy, width: iw, height: ih, rx: 8, fill: "#FFFFFF", "fill-opacity": 0.95, stroke: "#D5DBE3" }, svg);
    const g = el("g", { transform: `translate(${iox} ${ioy}) scale(${is}) translate(${-ob[0]} ${-ob[1]})` }, svg);
    el("path", { d: geo.outline.d, fill: "#DDE3EA", stroke: C.nation, "stroke-width": 0.8, "vector-effect": "non-scaling-stroke" }, g);
    const v0 = [Math.max(view[0], ob[0]), Math.max(view[1], ob[1])], v1 = [Math.min(view[2], ob[2]), Math.min(view[3], ob[3])];
    el("rect", { x: v0[0], y: v0[1], width: v1[0] - v0[0], height: v1[1] - v0[1], fill: "#F55D1A", "fill-opacity": 0.18,
      stroke: "#F55D1A", "stroke-width": 1.6, "vector-effect": "non-scaling-stroke" }, g);
    reserved.push({ x0: ix, y0: iy, x1: ix + iw, y1: iy + ih });
  }

  // scale bar
  {
    const target = 150 / s;
    const L = [2, 4, 10, 20, 40, 50, 100, 200].reduce((a, b) => (Math.abs(b - target) < Math.abs(a - target) ? b : a)); // halves stay whole
    const len = L * s, x = 36, y = frame.y1 - 30;
    el("rect", { x: x - 10, y: y - 26, width: len + 70, height: 44, rx: 6, fill: "#FFFFFF", "fill-opacity": 0.9 }, svg);
    el("rect", { x, y, width: len / 2, height: 6, fill: C.nation }, svg);
    el("rect", { x: x + len / 2, y, width: len / 2, height: 6, fill: "#FFFFFF", stroke: C.nation, "stroke-width": 1 }, svg);
    for (const [v, xx] of [["0", x], [String(L / 2), x + len / 2], [L + " " + spec.text.km[lang], x + len]]) {
      const t = el("text", { x: xx, y: y - 6, "font-size": 11.5, fill: C.ink, "text-anchor": v === "0" ? "start" : "middle" }, svg);
      t.textContent = v;
    }
    reserved.push({ x0: x - 10, y0: y - 26, x1: x + len + 60, y1: y + 18 });
  }

  // Bakı: the six small central districts get an enlarged panel of their own, marked on the main map
  const core = isBaku ? geo.baku.filter((b) => b.area < 50) : [];
  if (core.length) {
    let iv = union(core.map((b) => b.bbox));
    const iw0 = iv[2] - iv[0], ih0 = iv[3] - iv[1];
    iv = [iv[0] - iw0 * 0.12, iv[1] - ih0 * 0.14, iv[2] + iw0 * 0.12, iv[3] + ih0 * 0.14];
    const IW = 540, IH = 420, IX = W - IW - 28, IY = frame.y0 + 330;
    const is2 = Math.min((IW - 16) / (iv[2] - iv[0]), (IH - 16) / (iv[3] - iv[1]));
    const iox = IX + (IW - (iv[2] - iv[0]) * is2) / 2, ioy = IY + (IH - (iv[3] - iv[1]) * is2) / 2;
    const ic = el("clipPath", { id: "inset" }, defs);
    el("rect", { x: IX, y: IY, width: IW, height: IH, rx: 8 }, ic);
    const ig = el("g", { "clip-path": "url(#inset)" }, svg);
    el("rect", { x: IX, y: IY, width: IW, height: IH, fill: C.sea }, ig);
    const g2 = el("g", { transform: `translate(${iox} ${ioy}) scale(${is2}) translate(${-iv[0]} ${-iv[1]})` }, ig);
    const iIn = (b) => b[2] >= iv[0] && b[0] <= iv[2] && b[3] >= iv[1] && b[1] <= iv[3];
    for (const u of geo.units) if (u.code !== "AZ-BA" && iIn(u.bbox)) el("path", { d: u.df, fill: C.grey, ...stroke(0.9, "#FFFFFF") }, g2);
    for (const b of geo.baku) el("path", { d: b.d, fill: b.colour, ...stroke(1.5, "#FFFFFF") }, g2);
    el("path", { d: geo.units.find((u) => u.code === "AZ-BA").df, fill: "none", ...stroke(1.7, C.nation) }, g2);
    el("rect", { x: IX, y: IY, width: IW, height: IH, rx: 8, fill: "none", stroke: "#7D8794", "stroke-width": 1.2 }, svg);
    const [ax, ay] = px([iv[0], iv[1]]), [bx, by] = px([iv[2], iv[3]]);
    el("rect", { x: ax, y: ay, width: bx - ax, height: by - ay, fill: "none", stroke: "#F55D1A", "stroke-width": 1.6, "stroke-dasharray": "6 3" }, svg);
    el("line", { x1: bx, y1: (ay + by) / 2, x2: IX, y2: IY + IH / 2, stroke: "#F55D1A", "stroke-width": 1.2, "stroke-dasharray": "6 3" }, svg);
    reserved.push({ x0: IX, y0: IY, x1: IX + IW, y1: IY + IH }, { x0: ax, y0: ay, x1: bx, y1: by });
    const ipx = (p) => [iox + (p[0] - iv[0]) * is2, ioy + (p[1] - iv[1]) * is2];
    const iplaced = [];
    for (const b of [...geo.baku].sort((a, c) => c.area - a.area)) {
      const [x, y] = ipx(b.label);
      if (x < IX + 20 || x > IX + IW - 20 || y < IY + 14 || y > IY + IH - 14) continue;
      const t = el("text", { x, y, "font-size": core.includes(b) ? 15 : 13, "font-weight": 600, fill: core.includes(b) ? C.ink : "#4A5565",
        "text-anchor": "middle", "dominant-baseline": "central", ...halo }, svg);
      t.textContent = N.baku[b.name];
      const m = t.getBBox();
      let ok = false;
      for (const [dx, dy] of [[0, 0], [0, -m.height], [0, m.height], [-m.width / 3, 0], [m.width / 3, 0]]) {
        const bb = { x0: m.x + dx, y0: m.y + dy, x1: m.x + m.width + dx, y1: m.y + m.height + dy };
        if (bb.x0 < IX + 4 || bb.x1 > IX + IW - 4 || bb.y0 < IY + 4 || bb.y1 > IY + IH - 4 || iplaced.some((p) => overlaps(bb, p))) continue;
        t.setAttribute("x", x + dx); t.setAttribute("y", y + dy); iplaced.push(bb); ok = true; break;
      }
      if (!ok) t.remove();
    }
  }

  // names: countries and sea first (fixed), then the river names, then the units
  const placeAt = (key, cls) => {
    for (const p of geo.places[key] || []) { // the first listed position that is in view and free
      const [x, y] = px(p);
      if (x < inner.x0 + 30 || x > inner.x1 - 30 || y < inner.y0 + 12 || y > inner.y1 - 12) continue;
      const sea = cls === "sea", res = cls === "res";
      const t = text(N.places[key], { "font-size": sea ? 16 : res ? 10.5 : 13, "font-weight": 500, "font-style": sea || res ? "italic" : "normal",
        fill: sea || res ? C.seaText : C.foreignText, "letter-spacing": sea || res || zh ? 0.5 : 2.2, "text-anchor": "middle", x, y });
      if (!sea && !res && !zh) t.textContent = up(N.places[key]);
      const m = t.getBBox();
      const b = { x0: m.x, y0: m.y, x1: m.x + m.width, y1: m.y + m.height };
      if (!free(b)) { t.remove(); continue; }
      placed.push(b);
      return;
    }
  };
  placeAt("sea", "sea");
  for (const k of ["ru", "ge", "am", "ir", "tr"]) placeAt(k, "country");
  if (!isBaku && map.id !== "nakhchivan") placeAt("res", "res");

  // rivers: name at the middle of the longest stretch in view, along its direction
  for (const [r, p] of riverEls) {
    if (!r.name || isBaku) continue;
    const L = p.getTotalLength();
    let best = null;
    for (let f = 0.3; f <= 0.7; f += 0.05) {
      const a = p.getPointAtLength(L * f), b = p.getPointAtLength(Math.min(L, L * f + 2));
      const [x, y] = px([a.x, a.y]);
      if (x < inner.x0 + 40 || x > inner.x1 - 40 || y < inner.y0 + 20 || y > inner.y1 - 20) continue;
      best = { x, y, ang: (Math.atan2(b.y - a.y, b.x - a.x) * 180) / Math.PI };
      if (Math.abs(f - 0.5) < 0.06) break;
    }
    if (!best) continue;
    let ang = best.ang; if (ang > 90) ang -= 180; if (ang < -90) ang += 180;
    const t = text(N.rivers[r.name], { "font-size": 11, "font-style": "italic", fill: C.seaText, x: best.x, y: best.y - 3,
      "text-anchor": "middle", transform: `rotate(${ang.toFixed(1)} ${best.x} ${best.y})`, ...halo });
    const m = t.getBoundingClientRect(), sb = svg.getBoundingClientRect();
    const b = { x0: m.left - sb.left, y0: m.top - sb.top, x1: m.right - sb.left, y1: m.bottom - sb.top };
    if (!free(b)) { t.remove(); continue; }
    placed.push(b);
  }

  // economic region names (regions map), large
  if (map.id === "regions") {
    for (const r of [...geo.regions].sort((a, b) => b.r - a.r)) {
      const name = up(N.regions[r.fips]);
      const parts = name.split(/(?<=[–-])|\s+/).filter(Boolean);
      const lines = parts.length > 1 && name.length > 11 ? [parts.slice(0, Math.ceil(parts.length / 2)).join(" ").replace(/ ([–-])/, "$1"), parts.slice(Math.ceil(parts.length / 2)).join(" ")] : [name];
      place({ text: name, lines, at: r.label, r: r.r * 1.6, size: 15, min: 11, weight: 700, family: HEAD_F, spacing: zh ? 0 : 0.6, fill: "#26303D" });
    }
  }

  // unit names
  const small = map.id === "regions";
  const order = geo.units
    .filter((u) => !(isBaku && u.code === "AZ-BA"))
    .sort((a, b) => (inFocus(b) - inFocus(a)) || ((b.kind === "şəhər") - (a.kind === "şəhər")) || (b.area - a.area));
  for (const u of order) {
    const focused = inFocus(u);
    if (isBaku && !["AZ-ABS", "AZ-SM", "AZ-XIZ", "AZ-QOB"].includes(u.code)) continue;
    if (!focused && !isBaku) {
      // context names around a zoomed map: only if the unit shows enough of itself in the view
      const [x, y] = px(u.label);
      if (x < inner.x0 || x > inner.x1 || y < inner.y0 || y > inner.y1) continue;
    }
    const city = u.kind === "şəhər";
    const base = small ? 9.5 : fine ? 14 : 12.5;
    const size = Math.max(small ? 8.5 : 9.5, Math.min(base + (city ? 0.5 : 0), u.r * s * 0.42));
    place({ text: N.units[u.code], at: u.label, r: u.r, size, min: small ? 8 : 9, weight: city ? 650 : 500,
      fill: focused ? (small ? "#3B4452" : C.ink) : C.greyText, area: unitPath[u.code],
      allowDot: focused && (!small || city), halo: true });
  }
  if (isBaku) {
    for (const b of [...geo.baku].filter((b) => !core.includes(b)).sort((a, b2) => b2.area - a.area)) {
      place({ text: N.baku[b.name], at: b.label, r: b.r, size: Math.max(11, Math.min(15, b.r * s * 0.4)), min: 10, weight: 600,
        area: bakuPath[b.name] });
    }
  }
  return { skipped, scale: s, labels: placed.length };
}

async function main() {
  fs.mkdirSync(path.join(WEB, "maps"), { recursive: true });
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: 1.5 });
  const page = await ctx.newPage();
  const report = [];
  for (const lang of LANGS.filter((l) => !ONLY_LANGS.length || ONLY_LANGS.includes(l))) {
    fs.mkdirSync(path.join(WEB, "maps", lang), { recursive: true });
    for (const map of SPEC.maps.filter((m) => !ONLY_MAPS.length || ONLY_MAPS.includes(m.id))) {
      await page.goto(ORIGIN + "maps-render-blank"); // any HTML page on the origin: the fonts load from /fonts/
      await page.setContent(`<!doctype html><html lang="${lang === "zh" ? "zh-Hans" : lang}"><head><meta charset="utf-8">
        <link rel="stylesheet" href="/fonts/fonts.css"><style>html,body{margin:0;background:#fff}svg{display:block}</style></head><body></body></html>`);
      await page.evaluate(async () => {
        const sample = "AaƏəİıŞşĞğÇçÖöÜü ДдЖжЩщ 0123456789";
        await Promise.all(['500 12px "IBM Plex Sans"', '600 12px "IBM Plex Sans"', '700 12px "IBM Plex Sans"', '500 italic 12px "IBM Plex Sans"',
          '700 12px "Montserrat"'].map((f) => document.fonts.load(f, sample)));
      });
      const stats = await page.evaluate(draw, { geo: GEO, spec: SPEC, map, lang, W, H, lockup: LOCKUP });
      const base = path.join(WEB, "maps", lang, map.file[lang]);
      const svgEl = await page.$("svg");
      await svgEl.screenshot({ path: base + ".png" });
      const svgText = await page.evaluate(() => {
        const s = document.querySelector("svg").cloneNode(true);
        s.setAttribute("xmlns:xlink", "http://www.w3.org/1999/xlink");
        return '<?xml version="1.0" encoding="UTF-8"?>\n' + s.outerHTML;
      });
      fs.writeFileSync(base + ".svg", svgText);
      await page.evaluate(() => { const s = document.querySelector("svg"); s.setAttribute("width", "297mm"); s.setAttribute("height", "210mm"); });
      await page.pdf({ path: base + ".pdf", width: "297mm", height: "210mm", printBackground: true, margin: { top: 0, right: 0, bottom: 0, left: 0 } });
      report.push(`${lang}/${map.file[lang]}: ${stats.labels} labels, ${stats.skipped} skipped, ${stats.scale.toFixed(2)} px/km`);
    }
  }
  await browser.close();
  console.log(report.join("\n"));
}

main().catch((e) => { console.error(e); process.exit(1); });
