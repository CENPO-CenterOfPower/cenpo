// The Almanac: what every number means and exactly where it comes from.
import { resolveTables } from "../terrain.js";
import { esc, dec, DECIMAL } from "../format.js";
import { t, COMMA } from "../i18n.js";
import { parseHex, luminance } from "../color.js";
import { icon, glyph } from "./icon.js";

const COVER_ICON = { forest_deciduous: "l-forest", forest_evergreen: "l-forest", forest_mixed: "l-forest", cropland: "l-farmland", pasture: "l-farmland", urban: "l-developed" };
// Glyph colour that reads on a resource medallion (dark on light faces such as nuclear yellow or silver).
const inkOn = (hex) => {
  try { return /^#[0-9a-f]{6}$/i.test(hex || "") && luminance(parseHex(hex)) > 0.4 ? "#1c1710" : "#f8f0d8"; } catch { return "#f8f0d8"; }
};
const CATEGORY = { energy: "Energy", mineral: "Minerals", agri: "Agriculture" };

export function initPedia(data) {
  const modal = document.getElementById("pedia");
  const card = modal.querySelector(".modal-card");
  const nav = document.getElementById("pedia-nav");
  const body = document.getElementById("pedia-body");
  const srcName = (id) => data.sources?.find((s) => s.id === id)?.title || id || "";
  let restoreFocus = null;

  const h2 = (ic, fb, text) => `<h2>${icon(ic, fb, { size: 24 })}<span>${esc(text)}</span></h2>`;

  const tagOf = (k) => (k === "official" ? `<span class="cp-tag cp-tag-official">${esc(t("Rəsmi"))}</span>` : k === "estimate" ? `<span class="cp-tag cp-tag-estimate">${esc(t("Təxmin"))}</span>`
    : k === "open" ? `<span class="cp-tag cp-tag-open">${esc(t("Açıq data"))}</span>` : "");
  const tags = { official: tagOf("official"), open: tagOf("open"), estimate: tagOf("estimate") };
  // 1 800, 3 000 (digits grouped like everywhere else); fractions and strings as they are, with the language's decimal mark
  const num = (v) => (v == null ? "–" : Number.isInteger(v) && Math.abs(v) >= 1000 ? dec(v, 0) : String(v).replace(".", DECIMAL));
  const bnd = data.nation?.cenpo?.boundaries || {}; // which outlines the map is drawn from (build_rest.py)
  const official = !!bnd.official;
  const pages = {
    "Haqqında": () => `
      ${h2("pedia", "📖", t("Bu xəritə haqqında"))}
      <p>${t("CenPo Azərbaycanın açıq data xəritəsidir. Hər altıbucaqlı, sərhəd və rəqəm mənbəyi göstərilən datadan gəlir; mənbələr <i>Mənbələr</i> səhifəsində sadalanır. Hər rəqəmin yanında onun növü yazılır: {official} dövlət statistikası, {open} açıq beynəlxalq data, {estimate} CenPo hesablaması.", tags)}</p>
      <p class="cp-note">${t("<b>Prototip.</b> Bu versiya ilk nümunədir.")} ${official
        ? t("Sərhədlər rəsmi mənbədəndir: {pub}.", { pub: esc(bnd.publisher || "") + (bnd.date ? COMMA + esc(bnd.date) : "") })
        : t("Sərhədlər rəsmi deyil (Natural Earth), 2023-cü ildə bərpa olunmuş Ağdərə rayonu konturlarda hələ yoxdur.")}
      ${t("Torpaq örtüyü (meşə, əkin) daxil edilməyib: ərazi hündürlüyə görə rənglənir.")}${official ? "" : " " + t("Rəsmi sərhəd və toponim datası ilə əvəz olunmalıdır.")}</p>
      <h4>${t("Necə qurulub")}</h4>
      <p>${t("Azərbaycan bərabər sahəli Albers proyeksiyasında {cols}×{rows} altıbucaqlıya bölünüb; hər altıbucaqlının küncdən küncə eni {w} km, sahəsi təxminən {a} km²-dir. Hər altıbucaqlı mərkəzindəki rayona və iqtisadi rayona aiddir; çox kiçik şəhərlər (Naftalan, Xankəndi) mərkəzlərinin altındakı altıbucaqlını alır. Relyef hər altıbucaqlının içindəki 81 hündürlük nöqtəsindən hesablanır.",
        { cols: data.world.grid.cols, rows: data.world.grid.rows, w: num(data.world.grid.radius * 2), a: num((2.598 * data.world.grid.radius ** 2).toFixed(1)) })}</p>
      <p>${t("<b>Şəhərlər</b> DSK-nın ayrıca inzibati vahid kimi göstərdiyi şəhərlərdir: Bakı, Sumqayıt, Gəncə, Mingəçevir, Naxçıvan, Şirvan, Naftalan və Xankəndi. Onların rəqəmləri şəhərin tabeliyindəki qəsəbələrlə birlikdədir.")}</p>
      <h4>${t("İdarəetmə")}</h4>
      <p>${t("Sürüşdürün və ya ox düymələri / WASD · təkər, +/– və ya iki dəfə klik ilə yaxınlaşdırın · rayona, şəhərə klikləyin · / və ya Ctrl K ilə axtarın · L ilə qatları dəyişin · ? bütün düymələr · Esc bağlayır.")}</p>
      <p class="cp-contact"><a href="mailto:info@cenpo.com">info@cenpo.com</a> · <a href="tel:+994502426462">+994 50 242 64 62</a></p>
`,
    "Əhali": () => {
      const n = data.nation.nation || {};
      return `
      ${h2("pop", "👥", t("Əhali"))}
      <p>${tagOf("official")} ${t("Bütün əhali rəqəmləri Dövlət Statistika Komitəsinin 2.4 cədvəlindəndir: hər iqtisadi rayon, şəhər və rayon üzrə ərazi, 2019-cu il siyahıyaalmasına və {date} vəziyyətinə əhali, əhali sıxlığı. Ölkə üzrə: {pop} nəfər, {area} km² (Xəzərdəki adalar daxil).",
        { date: esc(data.nation.cenpo?.dsk_date || ""), pop: dec(n.population || 0, 0), area: dec(n.area_km2 || 0, 0) })}</p>
      <p>${t("<b>Sıxlıq</b> DSK-nın öz rəqəmidir (əhali ÷ ərazi). <b>Dəyişiklik</b> 2019-cu il siyahıyaalması ilə 2026-cı ilin əvvəli arasındakı fərqdir; hər ikisi DSK-nındır.")}</p>
      <p class="cp-note">${t("Qarabağ və Şərqi Zəngəzur iqtisadi rayonlarında rəqəm DSK-nın həmin rayona aid etdiyi əhalidir; orada faktiki yaşayanların sayı fərqli ola bilər. Ağdərə rayonu 2023-cü ildə Ağdam, Kəlbəcər və Tərtər rayonlarının bir hissəsindən bərpa olunub;")} ${official
        ? t("2019-cu il rəqəmləri köhnə sərhədlərlə olduğu üçün dəyişiklik qatı bu dörd rayonu birlikdə göstərir.")
        : t("xəritənin konturları köhnə olduğu üçün sıxlıq və dəyişiklik qatları bu dörd rayonu birlikdə göstərir.")}</p>
      <h4>${t("İqtisadi rayonlar")}</h4>
      <p>${tagOf("official")} ${t("14 iqtisadi rayon və tərkibi 07.07.2021 tarixli Prezident Fərmanına uyğundur.")}</p>`;
    },
    "Relyef və su": () => {
      const tb = data.w?.tables || resolveTables(data.world.tables);
      const notes = data.world.tables?.notes || {};
      const row = (x) => `<tr><td class="nm">${x.color ? `<span class="swatch" style="background:${esc(x.color)}"></span>` : ""}<b>${esc(x.name)}</b></td><td>${esc(x.rule || "")}</td></tr>`;
      return `
      ${h2("terrain", "🗺️", t("Relyef və su"))}
      <p>${tagOf("open")} ${tagOf("estimate")} ${esc(notes.relief || "")}</p>
      <p>${t("Ərazinin rəngi hündürlüyü göstərir (hipsometrik şkala: aşağı düzənliklər yaşıl, dağlar qəhvəyi, zirvələr ağ); bitki örtüyünü göstərmir. Kölgə qonşu altıbucaqlılarla hündürlük fərqindən, işıq şimal-qərbdən düşür. Dağ və zirvə işarələri relyef sinfindən, qar isə altıbucaqlının ən hündür nöqtəsindən çəkilir.")}</p>
      <h4>${t("Relyef sinifləri")}</h4>
      <table>${tb.relief.map(row).join("")}</table>
      <h4>${t("Su")}</h4>
      <p>${esc(notes.water || "")}</p>
      <table>${tb.water.filter((x) => x.id > 0).map(row).join("")}</table>
      <h4>${t("Şəhər əraziləri")}</h4>
      <p>${esc((tb.cover.find((x) => x.id === 9) || {}).rule || "")}</p>
      <h4>${t("Qonşu ərazilər")}</h4>
      <p class="muted">${t("Azərbaycandan kənar torpaqlar yalnız kontekst üçün, açıq dumanla göstərilir.")}</p>`;
    },
    "Qatlar": () => `
      ${h2("layers", "▤", t("Qatlar"))}
      <p>${t("Qat xəritəni bir göstəriciyə görə yenidən rəngləyir. Legend hər qiymətdə neçə altıbucaqlı olduğunu göstərir; onun üzərinə gətirsəniz və ya sürüşdürsəniz, xəritədə yalnız o aralıq qalır. Miqdar Od rəngi ilə, artım və azalma Xəzər–boz–Od şkalası ilə göstərilir; göy rəng xəritədə suya aiddir.")}</p>
      ${(data.lenses.groups || [{ id: null, name: "" }]).map((g) => {
        const ls = data.lenses.lenses.filter((l) => !g.id || l.group === g.id);
        if (!ls.length) return "";
        return `${g.name ? `<h3 class="grp">${esc(g.name)}</h3>` : ""}${ls.map((l) => `
          <div class="lens-entry"><div class="le-ic">${glyph(l, 26)}</div><div>
          <h4>${esc(l.name)} ${tagOf(l.tag)}</h4><p>${esc(l.description)}${l.note ? `<br><span class="muted">${esc(l.note)}</span>` : ""}<br>
          <i class="le-ramp" style="background:linear-gradient(90deg, ${(l.ramp || []).map(esc).join(",")})"></i>
          <span class="muted">${t("Şkala")}: ${l.scale === "log" ? t("loqarifmik") : t("xətti")}, ${num(l.format === "pct" ? Math.round(l.domain[0] * 100) + "%" : l.domain[0])} – ${num(l.format === "pct" ? "+" + Math.round(l.domain[1] * 100) + "%" : l.domain[1])}${l.format === "rate" ? "%" : ""}${l.unit ? " · " + esc(l.unit) : ""}${l.source ? " · " + esc(srcName(l.source)) : ""}</span></p></div></div>`).join("")}`;
      }).join("")}`,
    "Mənbələr": () => `
      ${h2("pedia", "📖", t("Mənbələr"))}
      ${data.sources.map((s) => `
        <h4>${esc(s.title)} ${tagOf(s.tag)}</h4>
        <p>${esc(s.description)}<br>
        <span class="muted">${esc(s.publisher)} · ${esc(s.license)}${s.vintage ? " · " + esc(s.vintage) : ""}${s.homepage ? ` ·
        <a href="${esc(s.homepage)}" target="_blank" rel="noopener">${t("sayt")}</a>` : ""}</span></p>
        ${(s.files || []).length ? `<table>${s.files.map((f) => `<tr><td><code>${esc(f.url || f.file || "")}</code>${f.sha256 ? ` <span class="muted">sha256 ${esc(f.sha256.slice(0, 12))}…</span>` : ""}</td><td class="muted" style="white-space:nowrap">${esc((f.retrieved || "").slice(0, 10))}</td></tr>`).join("")}</table>` : ""}`).join("")}
      <p class="muted">${t("Xəritə mühərriki: usaciv (© 2026 Andrej Karpathy, MIT lisenziyası, <a href=\"LICENSE-usaciv.txt\" target=\"_blank\" rel=\"noopener\">lisenziya mətni</a>), CenPo üçün uyğunlaşdırılıb.")}</p>`,
  };

  const show = (name) => {
    if (!pages[name]) name = "Haqqında";
    body.innerHTML = pages[name]();
    body.scrollTop = 0;
    nav.querySelectorAll("button").forEach((b) => {
      const on = b.dataset.page === name;
      b.classList.toggle("active", on);
      b.setAttribute("aria-current", on ? "page" : "false");
    });
  };
  nav.innerHTML = `<div class="hd">CenPo</div>` + Object.keys(pages).map((p) => `<button data-page="${esc(p)}">${esc(t(p))}</button>`).join("");
  nav.onclick = (e) => {
    const b = e.target.closest("button[data-page]");
    if (b) show(b.dataset.page);
  };
  const close = () => {
    if (modal.hidden) return;
    modal.hidden = true;
    if (restoreFocus && document.contains(restoreFocus)) restoreFocus.focus();
    restoreFocus = null;
  };
  modal.onclick = (e) => {
    if (e.target === modal || e.target.closest("[data-close]")) close();
  };
  // Keep Tab inside the dialog.
  modal.addEventListener("keydown", (e) => {
    if (e.key !== "Tab") return;
    const f = [...card.querySelectorAll("button, a[href], [tabindex]:not([tabindex='-1'])")].filter((x) => x.offsetParent);
    if (!f.length) return;
    const first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  });

  return {
    open(page = "Haqqında") {
      if (modal.hidden) restoreFocus = document.activeElement;
      show(page);
      modal.hidden = false;
      (nav.querySelector("button.active") || card.querySelector("[data-close]"))?.focus();
    },
    close,
    get isOpen() {
      return !modal.hidden;
    },
  };
}
