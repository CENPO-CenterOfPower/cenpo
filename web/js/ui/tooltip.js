// Hover tooltips (CenPo): the place under the pointer, its economic region, terrain and the active layer's value.
import { esc, int, compact, METRE } from "../format.js";
import { formatLensValue } from "./lenses.js";
import { glyph } from "./icon.js";
import { FOREIGN } from "../world.js";
import { t } from "../i18n.js";

const el = () => document.getElementById("tooltip");
const nameOf = (table, id) => table.find((row) => row.id === id)?.name;
const CASPIAN_LEVEL = -28;
/** "Şəki–Zaqatala iqtisadi rayonu": the translated full name where the data has one, else built from the short name. */
const regionFull = (r) => r?.full || t("{name} iqtisadi rayonu", { name: r?.name || "" });

export function showCellTooltip(mx, my, w, i, lens, showResources = true) {
  const raw = w.raw;
  const lines = [];
  const o = raw.owner[i];
  const wt = w.water[i];
  const unit = raw.county[i] >= 0 ? w.cp?.byCounty?.[raw.county[i]] : null;
  const region = o >= 0 ? raw.states[o] : null;

  if (o >= 0 && unit) {
    lines.push(`<span class="tt-unit">${esc(unit.full)}</span>`);
    lines.push(`<span class="muted">${esc(regionFull(region))}</span>`);
  } else if (o >= 0 && region) {
    lines.push(`<span class="tt-unit">${esc(regionFull(region))}</span>`);
  }

  if (wt) {
    if (wt === 3) lines.push(`<b>${esc(nameOf(w.tables.water, wt) || t("Göl"))}</b>`);
    else {
      const depth = CASPIAN_LEVEL - raw.elev[i];
      lines.push(`<b>${esc(t("Xəzər dənizi"))}</b>${depth > 15 ? ` <span class="muted">· ${esc(t("dərinlik"))} ≈ ${int(Math.round(depth / 10) * 10)} ${METRE}</span>` : ""}`);
    }
  } else if (o === FOREIGN) {
    lines.push(`<span class="muted">${esc(t("Azərbaycandan kənar ərazi"))}</span>`);
  } else {
    const relief = nameOf(w.tables.relief, w.relief[i]) || t("Quru");
    const urban = w.cover[i] === 9 ? " · " + t("şəhər ərazisi") : "";
    lines.push(`<b>${esc(relief)}</b>${esc(urban)} <span class="muted">· ${int(raw.elev[i])} ${METRE}</span>`);
  }

  if (o >= 0) {
    if (lens) {
      const v = lens.values[i];
      lines.push(`${glyph(lens, 13)} ${esc(lens.name)}: <span class="tt-val">${formatLensValue(lens, v)}</span>`);
    } else if (unit && unit.population != null) {
      lines.push(`${esc(t("Əhali"))}: <b>${int(unit.population)}</b> <span class="muted">· DSK, ${esc(w.cp.date || "")}</span>`);
    }
    lines.push(`<span class="muted">${esc(t("Ətraflı üçün klikləyin"))}</span>`);
  }
  show(mx, my, lines.join("<br>"));
}

/**
 * A tooltip with ready-made content: a string is HTML (escape any data yourself with format.js esc), {text} is
 * plain text. Used for registered static layers' tooltip(item).
 */
export function showHtmlTooltip(mx, my, content) {
  if (content == null || content === "") return hideTooltip();
  const html = typeof content === "string" ? content : esc(content.text ?? "");
  show(mx, my, html);
}

export function showCityTooltip(mx, my, city) {
  const pop = city.population != null ? `<br>${esc(t("Əhali"))}: <b>${int(city.population)}</b> <span class="muted">· ${compact(city.population)}</span>` : "";
  show(mx, my, `<span class="tt-unit">${esc(city.full || city.name)}</span>${pop}<br><span class="muted">${esc(t("Ətraflı üçün klikləyin"))}</span>`);
}

function show(mx, my, html) {
  const tip = el();
  tip.innerHTML = html;
  tip.hidden = false;
  const r = tip.getBoundingClientRect();
  tip.style.left = Math.max(4, Math.min(window.innerWidth - r.width - 8, mx + 16)) + "px";
  tip.style.top = Math.max(4, Math.min(window.innerHeight - r.height - 8, my + 16)) + "px";
}

export function hideTooltip() {
  el().hidden = true;
}
