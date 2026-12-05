import { esc, compact, int, KM2 } from "../format.js";
import { t } from "../i18n.js";

// CenPo top bar: the country's headline figures (DSK, official) and the build stamp. usaciv's yield buttons and
// their reports are not used.
export function renderTopbar(nation) {
  const n = nation.nation || {};
  const c = nation.cenpo || {};
  const dsk = c.dsk_date ? `DSK, ${c.dsk_date}` : "";
  const items = [
    n.population != null && { k: t("Əhali"), v: compact(n.population), u: "", tip: t("Əhali: {n} nəfər ({src}). Rəsmi.", { n: int(n.population), src: dsk }) },
    n.area_km2 != null && { k: t("Ərazi"), v: int(n.area_km2), u: KM2, tip: t("Ərazi: {n} km², Xəzərdəki adalar daxil ({src}). Rəsmi.", { n: int(n.area_km2), src: dsk }) },
    c.regions && { k: t("İqtisadi rayon"), v: String(c.regions), u: "", tip: t("07.07.2021 tarixli Fərmana görə 14 iqtisadi rayon.") },
    c.units && { k: t("Şəhər və rayon"), v: String(c.units), u: "", tip: t("{c} şəhər və {r} rayon (DSK cədvəlinə görə).", { c: c.cities, r: c.rayons }) },
  ].filter(Boolean);
  const el = document.getElementById("yields");
  el.innerHTML = items.map((d) => `<span class="cp-stat-pill" title="${esc(d.tip)}"><span class="k">${esc(d.k)}</span>`
    + `<span class="v">${esc(d.v)}</span>${d.u ? `<span class="u">${esc(d.u)}</span>` : ""}</span>`).join("");
  const check = () => el.classList.toggle("clipped", el.scrollWidth > el.clientWidth + 1);
  if (typeof ResizeObserver === "function") new ResizeObserver(check).observe(el);
  check();
  watchBarOverflow(document.getElementById("topbar"));
  document.getElementById("turn").innerHTML =
    `<span class="proto" title="${esc(c.boundaries?.official ? t("Prototip: data yoxlanılır") : t("Prototip: sərhədlər rəsmi deyil, data yoxlanılır"))}">${esc(t("Prototip"))}</span>${esc(dsk ? t("Əhali: {src}", { src: dsk }) : "")}`;
}

// Phones scroll the whole bar sideways. Mark which ends have more to show (.more-l / .more-r) so CSS can fade
// them.
function watchBarOverflow(bar) {
  if (!bar || bar.dataset.overflowWatch) return;
  bar.dataset.overflowWatch = "1";
  let raf = 0;
  const update = () => {
    raf = 0;
    const max = bar.scrollWidth - bar.clientWidth;
    bar.classList.toggle("more-l", max > 1 && bar.scrollLeft > 1);
    bar.classList.toggle("more-r", max > 1 && bar.scrollLeft < max - 1);
  };
  const queue = () => { if (!raf) raf = requestAnimationFrame(update); };
  bar.addEventListener("scroll", queue, { passive: true });
  addEventListener("resize", queue);
  if (typeof ResizeObserver === "function") {
    const ro = new ResizeObserver(queue);
    ro.observe(bar);
    for (const child of bar.children) ro.observe(child);
  }
  if (typeof MutationObserver === "function") new MutationObserver(queue).observe(bar, { childList: true, subtree: true });
  queue();
}
