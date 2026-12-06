// CenPo extension: Azerbaijani map labels and the prototype notice.
//  * rayon names (each unit at the hex deepest inside it), shown once the economic-region names fade out
//  * physical names: Xəzər dənizi, mountain ranges, the lowland, the big reservoir and the two main rivers
//  * a dismissible "Prototip" notice naming the boundary source (official or not, from nation.json cenpo.boundaries)
// Label positions are cartographic placement only; they carry no data.
import { esc } from "../../format.js";
import { t, UPPER } from "../../i18n.js";

const SANS = '"IBM Plex Sans", system-ui, sans-serif';
const DISPLAY = '"Montserrat", "IBM Plex Sans", system-ui, sans-serif';
const RAD = Math.PI / 180;

// lon, lat, text, kind (water | land), size (css px at mid zoom), angle (deg)
const PHYSICAL = [
  [50.75, 39.35, t("Xəzər dənizi"), "sea", 17, 0],
  [50.55, 41.55, t("Xəzər dənizi"), "sea", 13, 0],
  [47.55, 41.33, t("Böyük Qafqaz"), "land", 14, -24],
  [46.05, 40.38, t("Kiçik Qafqaz"), "land", 13, -12],
  [48.36, 38.72, t("Talış dağları"), "land", 12, -62],
  [48.05, 39.78, t("Kür-Araz ovalığı"), "land", 13, 0],
  [46.8, 40.99, t("Mingəçevir su anbarı"), "water", 11, -14],
  [47.63, 40.27, t("Kür"), "water", 12, 32],
  [47.42, 39.37, t("Araz"), "water", 12, -8],
];

function albers(pp) {
  const RE = 6371.0088, p1 = pp.lat1 * RAD, p2 = pp.lat2 * RAD, p0 = pp.lat0 * RAD;
  const n = (Math.sin(p1) + Math.sin(p2)) / 2;
  const c = Math.cos(p1) ** 2 + 2 * n * Math.sin(p1);
  const rho0 = (RE * Math.sqrt(c - 2 * n * Math.sin(p0))) / n;
  return (lon, lat) => {
    const rho = (RE * Math.sqrt(c - 2 * n * Math.sin(lat * RAD))) / n;
    const th = n * (lon - pp.lon0) * RAD;
    return [rho * Math.sin(th) - pp.min_x + pp.margin, pp.max_y - (rho0 - rho * Math.cos(th)) + pp.margin];
  };
}

/** Each drawn unit's label anchor: the hex farthest from the unit's edge, ties to the one nearest its centroid. */
function unitAnchors(w) {
  const g = w.grid, county = w.raw.county;
  const out = [];
  for (const [code, cells] of w.cp.cellsOf) {
    const u = w.cp.byCode.get(code);
    if (!u || u.kind === "şəhər" || !cells.length) continue;
    const set = new Set(cells);
    const dist = new Map();
    let q = [];
    for (const i of cells) {
      let edge = false;
      for (let d = 0; d < 6; d++) {
        const j = g.neighbour(i, d);
        if (j < 0 || !set.has(j)) { edge = true; break; }
      }
      if (edge) { dist.set(i, 0); q.push(i); }
    }
    for (let k = 0; k < q.length; k++) {
      const i = q[k];
      for (let d = 0; d < 6; d++) {
        const j = g.neighbour(i, d);
        if (j >= 0 && set.has(j) && !dist.has(j)) { dist.set(j, dist.get(i) + 1); q.push(j); }
      }
    }
    let mx = 0, my = 0;
    for (const i of cells) { mx += g.cx(i); my += g.cy(i); }
    mx /= cells.length; my /= cells.length;
    let best = cells[0], bs = -Infinity;
    for (const i of cells) {
      const sc = (dist.get(i) || 0) * 1e6 - Math.hypot(g.cx(i) - mx, g.cy(i) - my);
      if (sc > bs) { bs = sc; best = i; }
    }
    out.push({ code, name: u.name, x: g.cx(best), y: g.cy(best), cells: cells.length, depth: dist.get(best) || 0, pop: u.population || 0, county: county[best] });
  }
  // Big units first, so when labels collide the larger rayon keeps its name.
  out.sort((a, b) => b.cells - a.cells);
  return out;
}

function haloText(ctx, text, x, y, fill, halo, lw) {
  ctx.lineWidth = lw;
  ctx.strokeStyle = halo;
  ctx.strokeText(text, x, y);
  ctx.fillStyle = fill;
  ctx.fillText(text, x, y);
}

const smooth = (a, b, x) => { const t = Math.max(0, Math.min(1, (x - a) / (b - a))); return t * t * (3 - 2 * t); };

export function install(app) {
  const world = app.data?.world;
  if (!world?.projection?.lon0) return; // not an Azerbaijan build
  const wref = app.w;
  if (!wref?.grid || !wref.cp) {
    console.info("cenpo: prepared world not exposed; labels skipped");
    return;
  }
  const fwd = albers(world.projection);
  const physical = PHYSICAL.map(([lon, lat, text, kind, size, ang]) => {
    const [x, y] = fwd(lon, lat);
    return { x, y, text, kind, size, ang: ang * RAD };
  });
  const anchors = unitAnchors(wref);

  // Rayon borders inside an economic region (the engine draws only region and national borders).
  const rayonSegs = (() => {
    const g = wref.grid, owner = wref.raw.owner, county = wref.raw.county, segs = [];
    for (let i = 0; i < g.size; i++) {
      if (owner[i] < 0 || county[i] < 0 || wref.water[i]) continue;
      for (let d = 0; d < 3; d++) {
        const j = g.neighbour(i, d);
        if (j < 0 || owner[j] !== owner[i] || county[j] < 0 || county[j] === county[i] || wref.water[j]) continue;
        const [ax, ay] = g.corners[d], [bx, by] = g.corners[(d + 1) % 6];
        segs.push(g.cx(i) + ax, g.cy(i) + ay, g.cx(i) + bx, g.cy(i) + by);
      }
    }
    return segs;
  })();
  app.registerStaticLayer({
    id: "cp-rayon-borders",
    z: 52,
    minRpx: 7,
    sig: () => "1",
    draw(ctx, vp, _w, o) {
      const s = o.s;
      const path = new Path2D();
      for (let k = 0; k < rayonSegs.length; k += 4) {
        const x0 = rayonSegs[k], y0 = rayonSegs[k + 1];
        if (x0 < vp.x0 - 10 || x0 > vp.x1 + 10 || y0 < vp.y0 - 10 || y0 > vp.y1 + 10) continue;
        path.moveTo(x0, y0);
        path.lineTo(rayonSegs[k + 2], rayonSegs[k + 3]);
      }
      const a = Math.min(1, (o.Rpx - 7) / 6);
      ctx.lineCap = "round";
      ctx.strokeStyle = `rgba(1,9,40,${0.35 * a})`;
      ctx.lineWidth = 2.2 / s;
      ctx.stroke(path);
      ctx.strokeStyle = `rgba(238,242,250,${0.55 * a})`;
      ctx.lineWidth = 1 / s;
      ctx.setLineDash([4 / s, 3 / s]);
      ctx.stroke(path);
      ctx.setLineDash([]);
    },
  });

  // Physical names: from the home view until the map is close in; they sit under the rayon names.
  app.registerStaticLayer({
    id: "cp-physical",
    z: 88,
    minRpx: 2.5,
    maxRpx: 60,
    sig: () => "1",
    draw(ctx, vp, _w, o) {
      o.screen();
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      for (const p of physical) {
        const [sx, sy] = o.toScreen(p.x, p.y);
        if (sx < -300 || sy < -100 || sx > vp.cssW + 300 || sy > vp.cssH + 100) continue;
        const zoomK = Math.max(0.85, Math.min(1.5, Math.sqrt(o.Rpx / 6)));
        const px = p.size * zoomK;
        const a = p.kind === "land" ? 1 - smooth(14, 26, o.Rpx) : 1 - smooth(30, 55, o.Rpx);
        if (a < 0.03) continue;
        ctx.save();
        ctx.translate(sx, sy);
        ctx.rotate(p.ang);
        ctx.globalAlpha = a;
        if (p.kind === "land") {
          ctx.font = `600 ${px.toFixed(1)}px ${DISPLAY}`;
          if ("letterSpacing" in ctx) ctx.letterSpacing = `${(px * 0.18).toFixed(1)}px`;
          haloText(ctx, p.text.toLocaleUpperCase(UPPER), 0, 0, "rgba(255,240,226,.78)", "rgba(60,36,18,.5)", 2.4);
        } else {
          ctx.font = `italic 500 ${px.toFixed(1)}px ${SANS}`;
          if ("letterSpacing" in ctx) ctx.letterSpacing = p.kind === "sea" ? `${(px * 0.3).toFixed(1)}px` : "0.5px";
          haloText(ctx, p.text, 0, 0, "rgba(198,224,255,.92)", "rgba(4,30,80,.55)", 2.6);
        }
        if ("letterSpacing" in ctx) ctx.letterSpacing = "0px";
        ctx.restore();
      }
      o.world();
    },
  });

  // Rayon names: they appear as the economic-region names fade out (map.js stateLabelAlpha: Rpx 13 → 22).
  app.registerStaticLayer({
    id: "cp-rayons",
    z: 92,
    minRpx: 10,
    sig: () => "1",
    draw(ctx, vp, _w, o) {
      const a = smooth(11, 17, o.Rpx);
      if (a < 0.03) return;
      o.screen();
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      const px = Math.max(11, Math.min(15, 9 + o.Rpx * 0.12));
      ctx.font = `600 ${px.toFixed(1)}px ${SANS}`;
      const placed = [];
      ctx.globalAlpha = a;
      for (const u of anchors) {
        const [sx, sy] = o.toScreen(u.x, u.y);
        if (sx < -120 || sy < -40 || sx > vp.cssW + 120 || sy > vp.cssH + 40) continue;
        // a rayon too small for its name at this zoom waits for a closer view
        if (Math.sqrt(u.cells) * o.Rpx * 1.7 < px * 3.2) continue;
        const tw = ctx.measureText(u.name).width;
        const box = [sx - tw / 2 - 6, sy - px * 0.7 - 3, sx + tw / 2 + 6, sy + px * 0.7 + 3];
        if (placed.some((p) => box[0] < p[2] && p[0] < box[2] && box[1] < p[3] && p[1] < box[3])) continue;
        placed.push(box);
        haloText(ctx, u.name, sx, sy, "rgba(255,255,255,.95)", "rgba(1,9,40,.7)", 3);
      }
      ctx.globalAlpha = 1;
      o.world();
    },
  });

  // Prototype notice, dismissible for this browser.
  const bnd = app.data?.nation?.cenpo?.boundaries;
  const KEY = "cenpo.protoNoticeClosed.v1";
  let closed = false;
  try { closed = localStorage.getItem(KEY) === "1"; } catch { /* storage blocked: show it */ }
  if (!closed && !document.getElementById("cp-proto")) {
    const el = document.createElement("div");
    el.id = "cp-proto";
    el.className = "panel";
    el.setAttribute("role", "note");
    el.innerHTML = `<span class="cp-tag cp-tag-estimate">${esc(t("Prototip"))}</span>
      <span>${t("<b>CenPo-nun ilk nümunəsi.</b> Əhali rəqəmləri DSK-nındır (01.01.2026).")} ${bnd?.official
        ? esc(t("Sərhədlər: {src}.", { src: bnd.short || bnd.publisher || t("rəsmi mənbə") }))
        : esc(t("Sərhədlər rəsmi deyil; 2023-də bərpa olunan Ağdərə rayonu hələ çəkilməyib."))}</span>
      <button class="icon-btn" aria-label="${esc(t("Bildirişi bağla"))}" title="${esc(t("Bağla"))}">✕</button>`;
    const dismiss = () => {
      el.remove();
      try { localStorage.setItem(KEY, "1"); } catch { /* fine */ }
    };
    el.querySelector("button").onclick = dismiss;
    document.body.appendChild(el);
    setTimeout(() => { if (el.isConnected) dismiss(); }, 9000); // read once, then out of the way
  }
}
