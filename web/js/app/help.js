// Keyboard & mouse cheat-sheet.
import { icon } from "../ui/icon.js";
import { t } from "../i18n.js";

const isMac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent || "");
const MOD = isMac ? "⌘" : "Ctrl";

const ROWS = [
  ["Hərəkət", [
    [["Sürüşdür", "←↑→↓", "WASD"], "Xəritəni sürüşdür"],
    [["Təkər", "+", "–"], "Yaxınlaşdır və uzaqlaşdır"],
    [["İki klik"], "Nöqtəyə yaxınlaşdır"],
    [["İki barmaq"], "Sıxaraq böyüt, sürüşdür (toxunma)"],
    [["Kiçik xəritə"], "Klikləyərək keç"],
  ]],
  ["Kəşf", [
    [["Şəhərə klik"], "Şəhərin panelini aç"],
    [["Əraziyə klik"], "Rayonu və iqtisadi rayonu aç"],
    [["/", `${MOD} K`], "Şəhər, rayon, iqtisadi rayon axtar"],
    [["L", "Shift L"], "Növbəti / əvvəlki qat"],
    [["Legend"], "Şkalanın üzərinə gətir: yalnız o aralıq qalır"],
  ]],
  ["Panellər", [
    [["?"], "Bu kömək"],
    [["Esc"], "Köməyi, axtarışı, Mənbələri, sonra paneli bağla"],
  ]],
];

export function initHelp() {
  const modal = document.getElementById("help");
  if (!modal) return { open() {}, close() {}, get isOpen() { return false; } };
  const card = modal.querySelector(".help-card");
  let restore = null;
  card.innerHTML = `
    <button class="icon-btn help-close" data-close aria-label="${t("Köməyi bağla")}">${icon("close", "✕", { size: 13 })}</button>
    <h2 id="help-title">${icon("help", "?", { size: 22 })}<span>${t("İdarəetmə")}</span></h2>
    <div class="help-cols">${ROWS.map(([title, rows]) => `
      <section><h3>${t(title)}</h3>${rows.map(([keys, what]) => `
        <div class="help-row"><span class="keys">${keys.map((k) => `<kbd>${t(k)}</kbd>`).join("")}</span><span>${t(what)}</span></div>`).join("")}
      </section>`).join("")}</div>
    <p class="help-foot">${t("Hər rəqəmin mənbəyi var: <b>Mənbələr</b> bölməsinə baxın. Xəritə mühərriki: usaciv (MIT).")}</p>`;

  const close = () => {
    if (modal.hidden) return;
    modal.hidden = true;
    if (restore && document.contains(restore)) restore.focus();
    restore = null;
  };
  modal.addEventListener("click", (e) => {
    if (e.target === modal || e.target.closest("[data-close]")) close();
  });
  modal.addEventListener("keydown", (e) => {
    if (e.key !== "Tab") return;
    e.preventDefault(); // the only focusable control is the close button
    card.querySelector("[data-close]").focus();
  });

  return {
    open() {
      if (!modal.hidden) return;
      restore = document.activeElement;
      modal.hidden = false;
      card.querySelector("[data-close]").focus();
    },
    close,
    toggle() { modal.hidden ? this.open() : close(); },
    get isOpen() { return !modal.hidden; },
  };
}
