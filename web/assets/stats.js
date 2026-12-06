// Visit statistics block of the data page: reads /api/stats (aggregated, cookie-free, bots excluded) and draws it.
(function () {
  var root = document.getElementById("stats");
  if (!root) return;
  var T = {};
  try { T = JSON.parse(document.getElementById("stext").textContent); } catch (e) {}
  var nf = new Intl.NumberFormat(document.documentElement.lang || "en");
  var el = function (tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };
  function list(title, rows) {
    if (!rows || !rows.length) return null;
    var box = el("div", "st-list"); box.appendChild(el("h3", null, title));
    var max = rows[0].views, ul = el("ul");
    rows.slice(0, 8).forEach(function (r) {
      var li = el("li"); li.appendChild(el("span", "st-n", r.name));
      var bar = el("span", "st-bar"); bar.style.setProperty("--w", Math.max(2, Math.round(100 * r.views / max)) + "%");
      li.appendChild(bar); li.appendChild(el("span", "st-v", nf.format(r.views))); ul.appendChild(li);
    });
    box.appendChild(ul); return box;
  }
  function chart(days) {
    var W = 640, H = 120, n = days.length, max = Math.max.apply(null, days.map(function (d) { return d.views; })) || 1;
    var bw = W / n, svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 " + W + " " + (H + 18)); svg.setAttribute("class", "st-chart"); svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", T.perday || "");
    days.forEach(function (d, i) {
      var h = Math.max(1, Math.round(H * d.views / max));
      var r = document.createElementNS(svg.namespaceURI, "rect");
      r.setAttribute("x", (i * bw + 1).toFixed(1)); r.setAttribute("y", H - h); r.setAttribute("width", Math.max(1, bw - 2).toFixed(1)); r.setAttribute("height", h);
      var t = document.createElementNS(svg.namespaceURI, "title"); t.textContent = d.date + ": " + nf.format(d.views); r.appendChild(t); svg.appendChild(r);
    });
    [[0, days[0].date], [n - 1, days[n - 1].date]].forEach(function (p, k) {
      var tx = document.createElementNS(svg.namespaceURI, "text");
      tx.setAttribute("x", k ? W : 0); tx.setAttribute("y", H + 14); tx.setAttribute("text-anchor", k ? "end" : "start"); tx.textContent = p[1]; svg.appendChild(tx);
    });
    return svg;
  }
  fetch("/api/stats").then(function (r) { return r.json(); }).then(function (s) {
    root.textContent = "";
    if (s.status !== "ok") { root.appendChild(el("p", "st-note", T.soon)); return; }
    var k = el("div", "st-kpi");
    [[s.totals.visits, T.visits], [s.totals.views, T.views]].forEach(function (p) {
      var b = el("div"); b.appendChild(el("strong", null, nf.format(p[0]))); b.appendChild(el("span", null, p[1].replace("{n}", s.days))); k.appendChild(b);
    });
    root.appendChild(k);
    if (s.perDay.length > 1) root.appendChild(chart(s.perDay));
    var lang = document.documentElement.lang || "en", rn = null;
    try { rn = new Intl.DisplayNames([lang], { type: "region" }); } catch (e) {}
    var countries = (s.countries || []).map(function (c) {
      var n = c.name; try { if (rn && /^[A-Za-z]{2}$/.test(n)) n = rn.of(n.toUpperCase()) || n; } catch (e) {}
      return { name: n, views: c.views };
    });
    // visits that come from the site itself (moving between its own pages) are not "where visitors came from"
    var refs = (s.referrers || []).filter(function (r) { return !/(^|\.)cenpo\.com$/i.test(r.name); });
    var g = el("div", "st-grid");
    [list(T.countries, countries), list(T.pages, s.pages), list(T.referrers, refs), list(T.devices, s.devices)].forEach(function (b) { if (b) g.appendChild(b); });
    root.appendChild(g);
    root.appendChild(el("p", "st-note", T.note.replace("{d}", s.updated.slice(0, 10))));
  }).catch(function () { root.textContent = ""; root.appendChild(el("p", "st-note", T.soon)); });
})();
