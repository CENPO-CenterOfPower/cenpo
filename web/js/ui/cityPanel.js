// CenPo: the panel of a city DSK reports as its own unit (Bakı, Sumqayıt, Gəncə, …).
import { esc, int, dec, KM2 } from "../format.js";
import { isCapital } from "../world.js";
import { showPanel, hidePanel } from "./infoPanel.js";
import { figs, econ, relief, notes, dskSource, bordersFoot, pageLink } from "./cpPanel.js";
import { t } from "../i18n.js";

/**
 * ctx: {w, nation, states, onClose, onPedia, onState(stateIndex), onUnit(code)}
 */
export function openCityPanel(city, ctx) {
  const { w } = ctx;
  const u = w.cp.byCode.get(city.id) || city;
  const ri = w.raw.states.findIndex((s) => s.fips === city.region);
  const st = ri >= 0 ? ctx.states?.find((s) => s.fips === w.raw.states[ri].fips) : null;
  const regionFull = st?.full || "";
  const capital = isCapital(city);
  const date = w.cp.date;

  let districts = "";
  if (city.id === "AZ-BA" && w.cp.baku?.length) {
    const rows = [...w.cp.baku].sort((a, b) => b.population - a.population);
    districts = `<table class="cp-table"><thead><tr><th>${t("Rayon")}</th><th class="n">${t("Əhali")}</th><th class="n">${KM2}</th><th class="n">${t("nəfər/km²")}</th></tr></thead><tbody>
      ${rows.map((d) => `<tr><td>${esc(d.name)}</td><td class="n">${int(d.population)}</td><td class="n">${int(d.area_km2)}</td><td class="n">${dec(d.density, 0)}</td></tr>`).join("")}
      </tbody></table>${dskSource(date)}`;
  }

  showPanel({
    kind: "city",
    kindLabel: `${capital ? t("Paytaxt") : t("Şəhər")}${regionFull ? " · " + regionFull : ""}`,
    stripe: "#f55d1a",
    title: city.full || city.name,
    titleHtml: `${capital ? `<span class="cap" title="${esc(t("Paytaxt"))}">★</span> ` : ""}${esc(city.full || city.name)}`,
    sub: ri >= 0 ? `<div class="chips"><button class="chip" data-state="${ri}" title="${esc(regionFull)}">${esc(regionFull)} ›</button></div>` : "",
    sections: [
      { title: t("Əhali və ərazi"), html: `${figs(u)}${notes(u.notes)}${dskSource(date)}${pageLink("unit", u)}` },
      { title: t("İqtisadiyyat"), html: econ(u) },
      districts && { title: t("Bakının şəhər rayonları"), html: districts },
      { title: t("Relyef"), html: relief(u.relief) },
    ],
    foot: bordersFoot(ctx.nation),
    onClose: ctx.onClose,
    onPedia: ctx.onPedia,
    wire(panel) {
      panel.querySelectorAll("[data-state]").forEach((b) => (b.onclick = () => ctx.onState(+b.dataset.state)));
    },
  });
}

export const closeCityPanel = hidePanel;
