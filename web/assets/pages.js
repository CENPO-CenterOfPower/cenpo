// CenPo static pages: click a column head of a .sortable table to sort it (numbers by data-v, text by locale).
(function () {
  document.querySelectorAll("table.sortable").forEach(function (table) {
    var heads = table.querySelectorAll("thead th");
    heads.forEach(function (th, col) {
      th.tabIndex = 0;
      function sort() {
        var asc = th.getAttribute("aria-sort") === "descending";
        heads.forEach(function (h) { h.removeAttribute("aria-sort"); });
        th.setAttribute("aria-sort", asc ? "ascending" : "descending");
        var body = table.tBodies[0];
        var rows = Array.prototype.slice.call(body.rows);
        rows.sort(function (a, b) {
          var x = a.cells[col], y = b.cells[col];
          var vx = x.getAttribute("data-v"), vy = y.getAttribute("data-v");
          var r = vx !== null && vy !== null ? parseFloat(vx) - parseFloat(vy)
            : x.textContent.trim().localeCompare(y.textContent.trim(), document.documentElement.lang || "az");
          return asc ? r : -r;
        });
        rows.forEach(function (r) { body.appendChild(r); });
      }
      th.addEventListener("click", sort);
      th.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); sort(); } });
    });
  });
})();

// Language menu (<details class="langmenu">): close it on a click elsewhere or on Escape; when the header wraps and the
// menu sits near the left edge (phones), the list opens to the right instead of off the screen.
(function () {
  document.querySelectorAll("details.langmenu").forEach(function (d) {
    d.addEventListener("toggle", function () {
      if (!d.open) return;
      var ul = d.querySelector("ul");
      var r = d.getBoundingClientRect();
      var w = ul.offsetWidth || 190;
      var left = r.right - w < 8;
      ul.style.left = left ? "0" : "";
      ul.style.right = left ? "auto" : "";
    });
  });
  function closeAll(except) {
    document.querySelectorAll("details.langmenu[open]").forEach(function (d) { if (d !== except) d.removeAttribute("open"); });
  }
  document.addEventListener("click", function (e) {
    var d = e.target.closest ? e.target.closest("details.langmenu") : null;
    closeAll(d);
  });
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    var open = document.querySelector("details.langmenu[open]");
    if (!open) return;
    open.removeAttribute("open");
    open.querySelector("summary").focus();
  });
})();

// A link such as /sirketler/#c-simplex points at a collapsed <details> card: open it and scroll to it, on arrival and on a later hash change.
(function () {
  function openTarget() {
    var id = decodeURIComponent((location.hash || "").slice(1));
    if (!id) return;
    var el = document.getElementById(id);
    if (!el || el.tagName !== "DETAILS") return;
    el.open = true;
    el.scrollIntoView({ block: "start" });
  }
  openTarget();
  window.addEventListener("hashchange", openTarget);
})();
