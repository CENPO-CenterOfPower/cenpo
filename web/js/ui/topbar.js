import { esc, compact, int } from "../format.js";

// CenPo top bar: the country's headline figures (DSK, official) and the build stamp. usaciv's yield buttons and
// their reports are not used.
export function renderTopbar(nation) {
  const n = nation.nation || {};
  const c = nation.cenpo || {};
  const dsk = c.dsk_date ? `DSK, ${c.dsk_date}` : "";
  const items = [
    n.population != null && { k: "Əhali", v: compact(n.population), u: "", tip: `Əhali: ${int(n.population)} nəfər (${dsk}). Rəsmi.` },
    n.area_km2 != null && { k: "Ərazi", v: int(n.area_km2), u: "km²", tip: `Ərazi: ${int(n.area_km2)} km², Xəzərdəki adalar daxil (${dsk}). Rəsmi.` },
    c.regions && { k: "İqtisadi rayon", v: String(c.regions), u: "", tip: "07.07.2021 tarixli Fərmana görə 14 iqtisadi rayon." },
    c.units && { k: "Şəhər və rayon", v: String(c.units), u: "", tip: `${c.cities} şəhər və ${c.rayons} rayon (DSK cədvəlinə görə).` },
  ].filter(Boolean);
  const el = document.getElementById("yields");
  el.innerHTML = items.map((d) => `<span class="cp-stat-pill" title="${esc(d.tip)}"><span class="k">${esc(d.k)}</span>`
    + `<span class="v">${esc(d.v)}</span>${d.u ? `<span class="u">${esc(d.u)}</span>` : ""}</span>`).join("");
  const check = () => el.classList.toggle("clipped", el.scrollWidth > el.clientWidth + 1);
  if (typeof ResizeObserver === "function") new ResizeObserver(check).observe(el);
  check();
  watchBarOverflow(document.getElementById("topbar"));
  document.getElementById("turn").innerHTML =
    `<span class="proto" title="${c.boundaries?.official ? "Prototip: data yoxlanılır" : "Prototip: sərhədlər rəsmi deyil, data yoxlanılır"}">Prototip</span>${esc(dsk ? `Əhali: ${dsk}` : "")}`;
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
