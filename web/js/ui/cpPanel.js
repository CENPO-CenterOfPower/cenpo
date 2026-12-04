// CenPo panel building blocks: official figures (DSK), relief summary (estimate), notes and source lines.
import { esc, int, dec, signedPct, compact } from "../format.js";

export const TAG = {
  official: `<span class="cp-tag cp-tag-official" title="Dövlət Statistika Komitəsinin rəsmi rəqəmi">Rəsmi</span>`,
  estimate: `<span class="cp-tag cp-tag-estimate" title="CenPo hesablaması, metodologiyası Mənbələr bölməsindədir">Təxmin</span>`,
  open: `<span class="cp-tag cp-tag-open" title="Açıq beynəlxalq data">Açıq data</span>`,
};

/** Population, territory, density and change for a unit, city, region or the nation (DSK). */
export function figs(o, { accent = true } = {}) {
  if (!o || o.population == null) return `<p class="muted">Bu vahid üçün DSK rəqəmi yoxdur.</p>`;
  const ch = o.change;
  const chCls = ch == null ? "" : ch > 0.0005 ? "up" : ch < -0.0005 ? "down" : "";
  const p19 = o.population_2019 != null ? `2019: ${int(o.population_2019)}` : "2019: rəqəm yoxdur";
  return `<div class="cp-figs">
    <div class="cp-fig ${accent ? "accent" : ""}"><div class="l">Əhali</div><div class="v">${esc(compact(o.population))}</div><div class="d">${int(o.population)} nəfər</div></div>
    <div class="cp-fig"><div class="l">Ərazi</div><div class="v">${int(o.area_km2)}<small>km²</small></div><div class="d">DSK</div></div>
    <div class="cp-fig"><div class="l">Sıxlıq</div><div class="v">${dec(o.density, o.density >= 100 ? 0 : 1)}<small>/km²</small></div><div class="d">nəfər</div></div>
  </div>
  <div class="cp-figs" style="margin-top:6px;grid-template-columns:1fr">
    <div class="cp-fig"><div class="l">Dəyişiklik, 2019 → 2026</div><div class="v">${ch == null ? "–" : signedPct(ch)}</div><div class="d ${chCls}">${esc(p19)}</div></div>
  </div>`;
}

/** Wage and unemployment from DSK's open data (o.econ, written by build_rest.py from data_raw/dsk/api). */
export function econ(o) {
  const e = o?.econ;
  if (!e || (e.wage == null && e.unemployment == null)) return `<p class="muted">Bu vahid üçün DSK-nın əmək haqqı və işsizlik rəqəmi yoxdur.</p>`;
  const since = e.wage_first != null && e.wage_first_year < e.year ? `aylıq · ${e.wage_first_year}-də ${int(e.wage_first)} ₼` : "aylıq";
  return `<div class="cp-figs" style="grid-template-columns:1fr 1fr">
    <div class="cp-fig"><div class="l" title="Orta aylıq nominal əmək haqqı, ${e.year}">Orta əmək haqqı, ${e.year}</div><div class="v">${e.wage == null ? "–" : int(e.wage)}<small>₼</small></div><div class="d">${esc(since)}</div></div>
    <div class="cp-fig"><div class="l">İşsizlik səviyyəsi, ${e.year}</div><div class="v">${e.unemployment == null ? "–" : dec(e.unemployment, 1)}<small>%</small></div><div class="d">${e.unemployment == null ? "DSK rəqəm vermir" : "işçi qüvvəsində"}</div></div>
  </div>${e.scope === "nmr" ? notes(["Naxçıvan Muxtar Respublikası üzrə ümumi rəqəm: DSK bu göstəriciləri onun şəhər və rayonları üzrə ayrıca vermir."]) : ""}
  <div class="cp-src">${TAG.official} Mənbə: <a href="https://opendata.az/" target="_blank" rel="noopener">DSK açıq data</a> · cədvəllər DT_AB_080, DT_AB_076 · nominal əmək haqqı, manatla.</div>`;
}

/** Relief summary from the hexes (estimate: 1′ DEM). */
export function relief(r) {
  if (!r) return `<p class="muted">Bu vahid xəritədə çəkilməyib.</p>`;
  const m = Math.round(r.mountain_share * 100);
  return `<div class="cp-figs">
    <div class="cp-fig"><div class="l">Orta hündürlük</div><div class="v">${int(r.elev_mean)}<small>m</small></div></div>
    <div class="cp-fig"><div class="l">Ən hündür nöqtə</div><div class="v">${int(r.elev_max)}<small>m</small></div></div>
    <div class="cp-fig"><div class="l">Dağlıq hissə</div><div class="v">${m}<small>%</small></div></div>
  </div>
  <div class="cp-src">${TAG.estimate} Altıbucaqlılar üzrə: NASA/GEBCO (1′), ETOPO1. Ən hündür nöqtə 1′ şəbəkədə ölçülür, ona görə zirvələrdən aşağıdır.</div>`;
}

/** Are the outlines official? (nation.json cenpo.boundaries, written by build_rest.py) */
export const bordersOfficial = (nation) => !!nation?.cenpo?.boundaries?.official;

/** Panel foot naming where the outlines come from. */
export function bordersFoot(nation) {
  const b = nation?.cenpo?.boundaries;
  if (b?.official) return `${TAG.official} Sərhədlər: ${esc(b.short || b.publisher || "rəsmi mənbə")}${b.date ? `, ${esc(b.date)}` : ""}.`;
  return `${TAG.open} Sərhədlər prototip üçündür (Natural Earth), rəsmi deyil.`;
}

export const notes = (list) => (list && list.length ? list.map((t) => `<div class="cp-note">${esc(t)}</div>`).join("") : "");

export function dskSource(date) {
  return `<div class="cp-src">${TAG.official} Mənbə: <a href="https://www.stat.gov.az/source/demoqraphy/ap/" target="_blank" rel="noopener">DSK</a> · ${esc(date || "")} · cədvəl 2.4. Ərazi Xəzərdəki adalarla birlikdədir.</div>`;
}

/** Units of a region as a table; rows are buttons that select the unit. */
export function unitsTable(units, { selected = null, extraSelected = null } = {}) {
  const rows = [...units].sort((a, b) => (b.population || 0) - (a.population || 0));
  return `<table class="cp-table"><thead><tr><th>Şəhər, rayon</th><th class="n">Əhali</th><th class="n">nəfər/km²</th></tr></thead><tbody>
    ${rows.map((u) => `<tr class="${u.code === selected || u.code === extraSelected ? "sel" : ""}">
      <td><button data-unit="${esc(u.code)}" title="${esc(u.full)}">${esc(u.name)}${u.kind === "şəhər" ? ` <span class="muted">şəhəri</span>` : ""}</button>${u.drawn ? "" : ` <span class="muted" title="Sərhədi xəritədə hələ yoxdur">· xəritədə yoxdur</span>`}</td>
      <td class="n">${int(u.population)}</td><td class="n">${u.density == null ? "–" : dec(u.density, u.density >= 100 ? 0 : 1)}</td></tr>`).join("")}
  </tbody></table>`;
}

export function wireUnits(panel, onUnit) {
  panel.querySelectorAll("[data-unit]").forEach((b) => (b.onclick = () => onUnit?.(b.dataset.unit)));
}
