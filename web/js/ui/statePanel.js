// CenPo: the economic region panel. When the user clicked a rayon, that rayon leads the panel and its region follows.
import { css } from "../color.js";
import { esc } from "../format.js";
import { showPanel } from "./infoPanel.js";
import { figs, econ, relief, notes, dskSource, unitsTable, wireUnits, bordersFoot, pageLink } from "./cpPanel.js";
import { t } from "../i18n.js";

/**
 * Opens the panel for economic region `idx` (index into world.json states / states.json).
 * ctx: {w, nation, states, cities, unit (county index or null), extra (code of an undrawn unit), onClose, onPedia, onUnit}
 */
export function openStatePanel(idx, ctx) {
  const { w } = ctx;
  const geo = w.raw.states[idx] || {};
  const st = ctx.states?.find((s) => s.fips === geo.fips) || { ...geo };
  const regionFull = st.full || t("{name} iqtisadi rayonu", { name: st.name });
  const members = (st.units || []).map((c) => w.cp.byCode.get(c)).filter(Boolean);
  const unit = ctx.unit != null ? w.cp.byCounty[ctx.unit] : ctx.extra ? w.cp.byCode.get(ctx.extra) : null;
  const date = w.cp.date;
  const rank = st.ranks?.population ? " · " + t("əhalisinə görə {n}-ci/cı", { n: st.ranks.population }) : "";

  const regionSection = {
    title: unit ? esc(regionFull) : t("Əhali və ərazi"),
    html: `${figs(st, { accent: !unit })}${notes(unit ? [] : st.notes)}
      <div style="margin-top:10px">${unitsTable(members, { selected: unit?.code })}</div>${dskSource(date)}${pageLink("region", st)}`,
  };
  const sections = unit
    ? [
        { title: t("Əhali və ərazi"), html: `${figs(unit)}${notes(unit.notes)}${unit.drawn ? "" : notes([t("Bu rayonun sərhədi prototipin konturlarında hələ yoxdur; ərazisi Ağdam, Kəlbəcər və Tərtər konturlarının içindədir.")])}${dskSource(date)}${pageLink("unit", unit)}` },
        { title: t("İqtisadiyyat"), html: econ(unit) },
        unit.drawn && { title: t("Relyef"), html: relief(unit.relief) },
        regionSection,
      ]
    : [regionSection, { title: t("İqtisadiyyat"), html: econ(st) }, { title: t("Relyef"), html: relief(st.relief) }];

  showPanel({
    kind: "state",
    kindLabel: unit ? `${unit.kind === "şəhər" ? t("Şəhər") : t("Rayon")} · ${regionFull}` : `${t("İqtisadi rayon")}${rank}`,
    stripe: unit ? "#f55d1a" : css(w.stateColor[idx] || [58, 131, 240]),
    title: unit ? unit.full : regionFull,
    sub: unit ? "" : t("{n} şəhər və rayon · 07.07.2021 tarixli Fərmana görə", { n: members.length }),
    sections,
    foot: bordersFoot(ctx.nation),
    onClose: ctx.onClose,
    onPedia: ctx.onPedia,
    wire(panel) {
      wireUnits(panel, ctx.onUnit);
    },
  });
}
