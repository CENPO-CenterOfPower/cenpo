// CenPo earthquake page: draws /api/quakes (functions/api/quakes.js) on the page's map of official boundaries, fills the list
// and names the city or district an epicentre falls in (point-in-path on the map's own paths). Strings come from #qtext.
(function () {
  var T = JSON.parse(document.getElementById("qtext").textContent);
  var svg = document.getElementById("qmap");
  var dots = document.getElementById("qdots");
  var rows = document.getElementById("qrows");
  var tip = document.getElementById("qtip");
  var box = svg.parentNode;
  var paths = Array.prototype.slice.call(svg.querySelectorAll("path[data-c]"));
  var NS = "http://www.w3.org/2000/svg";
  var MAX_ROWS = 300;
  var cache = {};
  var current = "30d";

  // Albers equal-area, the map's projection (pipeline/maps_prep.py): parallels 39.0° and 41.3°, centre 40.15° N 47.7° E; km, y down
  var A = 6378137, E2 = 0.0066943799901413165, E = Math.sqrt(E2), R = Math.PI / 180;
  function q(p) { var s = Math.sin(p); return (1 - E2) * (s / (1 - E2 * s * s) - (1 / (2 * E)) * Math.log((1 - E * s) / (1 + E * s))); }
  function m(p) { var s = Math.sin(p); return Math.cos(p) / Math.sqrt(1 - E2 * s * s); }
  var m1 = m(39 * R), m2 = m(41.3 * R), q1 = q(39 * R), q2 = q(41.3 * R), q0 = q(40.15 * R);
  var N = (m1 * m1 - m2 * m2) / (q2 - q1), C = m1 * m1 + N * q1, RHO0 = A * Math.sqrt(C - N * q0) / N;
  function proj(lon, lat) {
    var rho = A * Math.sqrt(C - N * q(lat * R)) / N, th = N * (lon * R - 47.7 * R);
    return [rho * Math.sin(th) / 1000, -(RHO0 - rho * Math.cos(th)) / 1000];
  }

  function el(tag, attrs) {
    var e = document.createElementNS(NS, tag);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    return e;
  }
  function pick(v, n) { // plural forms: a string, [one, other] (en) or [one, few, many] (ru)
    if (typeof v === "string") return v;
    if (T.lang === "ru") {
      var a = n % 100, b = n % 10;
      return v[a > 10 && a < 20 ? 2 : b === 1 ? 0 : b >= 2 && b <= 4 ? 1 : 2];
    }
    return v[n === 1 ? 0 : 1];
  }
  var tf = new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Baku", year: "numeric", month: "numeric", day: "numeric",
    hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
  function parts(iso) {
    var o = {};
    tf.formatToParts(new Date(iso)).forEach(function (p) { o[p.type] = p.value; });
    return o;
  }
  function pad(n) { return String(n).length < 2 ? "0" + n : String(n); }
  function dateStr(iso, kind) {
    var p = parts(iso), f = T.fmt[kind];
    var mi = +p.month - 1;
    return f.replace("{dd}", pad(p.day)).replace("{mm}", pad(p.month)).replace("{d}", +p.day).replace("{m}", +p.month)
      .replace("{y}", p.year).replace("{M}", T.months[mi]).replace("{Mon}", (T.mon || T.months)[mi]);
  }
  function timeStr(iso) { var p = parts(iso); return p.hour + ":" + p.minute; }
  function dec(x, d) { return x.toFixed(d).replace(".", T.dec); }
  function ago(iso) {
    var s = Math.max(0, (Date.now() - Date.parse(iso)) / 1000);
    if (s < 90) return T.ago.now;
    if (s < 5400) { var n = Math.round(s / 60); return pick(T.ago.m, n).replace("{n}", n); }
    if (s < 129600) { var h = Math.round(s / 3600); return pick(T.ago.h, h).replace("{n}", h); }
    var d = Math.round(s / 86400);
    return pick(T.ago.d, d).replace("{n}", d);
  }

  // which unit or country covers a point (map coordinates, km); the sea when none does and it lies east of the coast
  function whereIs(lon, lat) {
    var xy = proj(lon, lat), pt = svg.createSVGPoint();
    pt.x = xy[0]; pt.y = xy[1];
    for (var i = 0; i < paths.length; i++) {
      if (paths[i].isPointInFill(pt)) {
        var c = paths[i].getAttribute("data-c");
        return T.units[c] || T.places[c] || "";
      }
    }
    return lon > 49.2 && lat > 38.3 ? T.places.sea : "";
  }
  function coords(e) { return dec(Math.abs(e.lat), 2) + "° " + (e.lat >= 0 ? "N" : "S") + ", " + dec(Math.abs(e.lon), 2) + "° " + (e.lon >= 0 ? "E" : "W"); }
  function placeOf(e) { return e.place || coords(e); }
  function ageClass(iso) {
    var h = (Date.now() - Date.parse(iso)) / 36e5;
    return h <= 24 ? 0 : h <= 168 ? 1 : 2;
  }
  function radius(mag) { return 1.5 + 0.55 * Math.pow(Math.max(mag, 1), 1.55); }

  function showTip(e, target) {
    tip.hidden = false;
    tip.textContent = "";
    var b = document.createElement("strong");
    b.textContent = "M" + dec(e.mag, 1) + " · " + placeOf(e);
    var s = document.createElement("span");
    s.textContent = dateStr(e.time, "long") + ", " + timeStr(e.time) + " (" + T.bakutime + ")";
    var d = document.createElement("span");
    d.textContent = e.depth === null ? "" : T.depth_v.replace("{d}", dec(e.depth, e.depth < 10 ? 1 : 0));
    tip.appendChild(b); tip.appendChild(s); tip.appendChild(d);
    var br = box.getBoundingClientRect(), r = target.getBoundingClientRect();
    var x = r.left + r.width / 2 - br.left, y = r.top - br.top;
    tip.style.left = Math.max(8, Math.min(x - tip.offsetWidth / 2, br.width - tip.offsetWidth - 8)) + "px";
    tip.style.top = (y - tip.offsetHeight - 8 < 0 ? y + r.height + 8 : y - tip.offsetHeight - 8) + "px";
  }
  function hideTip() { tip.hidden = true; }

  function render(data) {
    var ev = data.events.map(function (e) {
      return Object.assign({}, e, { place: whereIs(e.lon, e.lat) });
    });
    dots.textContent = "";
    // biggest first so small ones stay on top and can be hovered
    ev.slice().sort(function (a, b) { return b.mag - a.mag; }).forEach(function (e) {
      var xy = proj(e.lon, e.lat);
      var c = el("circle", { cx: xy[0].toFixed(1), cy: xy[1].toFixed(1), r: radius(e.mag).toFixed(1), "class": "dot a" + ageClass(e.time), tabindex: "0",
        "aria-label": "M" + dec(e.mag, 1) + ", " + placeOf(e) + ", " + dateStr(e.time, "long") });
      c.addEventListener("pointerenter", function () { showTip(e, c); });
      c.addEventListener("pointerleave", hideTip);
      c.addEventListener("focus", function () { showTip(e, c); });
      c.addEventListener("blur", hideTip);
      c.addEventListener("click", function (ev2) { ev2.stopPropagation(); showTip(e, c); });
      dots.appendChild(c);
    });
    // latest
    var last = ev[0];
    var lm = document.getElementById("qlm"), lp = document.getElementById("qlp"), ld = document.getElementById("qld");
    if (last) {
      lm.textContent = "M" + dec(last.mag, 1);
      lp.textContent = placeOf(last);
      ld.textContent = dateStr(last.time, "long") + ", " + timeStr(last.time) + " (" + T.bakutime + ") · " + ago(last.time) +
        (last.depth === null ? "" : " · " + T.depth_v.replace("{d}", dec(last.depth, last.depth < 10 ? 1 : 0)));
    } else {
      lm.textContent = "–"; lp.textContent = ""; ld.textContent = T.empty;
    }
    // summary
    var sum = document.getElementById("qsum");
    var s = pick(T.sum[data.range], ev.length).replace("{n}", ev.length);
    if (ev.length) {
      var top = ev.reduce(function (a, b) { return b.mag > a.mag ? b : a; });
      s += " " + T.strongest.replace("{m}", dec(top.mag, 1)).replace("{place}", placeOf(top)).replace("{date}", dateStr(top.time, "long"));
    }
    sum.textContent = s;
    var upd = document.getElementById("qupd");
    var f = data.fetched || new Date().toISOString();
    upd.textContent = T.updated.replace("{t}", dateStr(f, "long") + ", " + timeStr(f)).replace("{src}", data.source.name + " (" + data.source.license + ")");
    // table
    rows.textContent = "";
    if (!ev.length) {
      var tr0 = document.createElement("tr"), td0 = document.createElement("td");
      td0.colSpan = 5; td0.className = "dim"; td0.textContent = T.empty;
      tr0.appendChild(td0); rows.appendChild(tr0);
    }
    ev.slice(0, MAX_ROWS).forEach(function (e) {
      var tr = document.createElement("tr");
      function td(text, cls) { var c = document.createElement("td"); c.textContent = text; if (cls) c.className = cls; tr.appendChild(c); return c; }
      td(dateStr(e.time, "short") + " " + timeStr(e.time));
      td(dec(e.mag, 1) + (e.magtype ? " " + e.magtype : ""), "n");
      td(e.depth === null ? "–" : dec(e.depth, e.depth < 10 ? 1 : 0) + " " + T.km, "n");
      td(placeOf(e));
      var cs = document.createElement("td");
      if (e.url && /^https:\/\//.test(e.url)) {
        var a = document.createElement("a");
        a.href = e.url; a.rel = "noopener"; a.textContent = data.source.id === "emsc" ? "EMSC" : "USGS";
        cs.appendChild(a);
      } else cs.textContent = data.source.id === "emsc" ? "EMSC" : "USGS";
      tr.appendChild(cs);
      rows.appendChild(tr);
    });
  }

  function fail() {
    dots.textContent = "";
    document.getElementById("qlm").textContent = "–";
    document.getElementById("qlp").textContent = "";
    document.getElementById("qld").textContent = T.error;
    document.getElementById("qsum").textContent = "";
    rows.textContent = "";
    var tr = document.createElement("tr"), td = document.createElement("td");
    td.colSpan = 5; td.className = "dim"; td.textContent = T.error;
    tr.appendChild(td); rows.appendChild(tr);
  }

  // EMSC-CSEM's FDSN service answers the visitor's browser directly (CORS is open); its edge refuses requests that come from
  // Cloudflare's servers, so /api/quakes (USGS when EMSC is out of reach) is only the fallback.
  var RANGES = { "30d": [30, 2], "1y": [365, 3], "10y": [3653, 4] };
  var EQ = { ke: 1, se: 1, ue: 1, "": 1 };
  function fromEmsc(range) {
    var r = RANGES[range];
    var qs = "format=json&orderby=time&limit=3000&minlat=37.8&maxlat=42.6&minlon=44&maxlon=51.8&minmag=" + r[1] +
      "&starttime=" + new Date(Date.now() - r[0] * 864e5).toISOString().slice(0, 19);
    return fetch("https://www.seismicportal.eu/fdsnws/event/1/query?" + qs, { headers: { accept: "application/json" } })
      .then(function (res) { if (res.status === 204) return { features: [] }; if (!res.ok) throw new Error(res.status); return res.json(); })
      .then(function (j) {
        if (!Array.isArray(j.features)) throw new Error("shape");
        var ev = j.features.filter(function (f) { return EQ[String((f.properties || {}).evtype || "").toLowerCase()]; }).map(function (f) {
          var p = f.properties || {}, c = (f.geometry || {}).coordinates || [];
          var id = String(p.unid || f.id || "");
          var t = Date.parse(p.time);
          return { id: id, time: isNaN(t) ? null : new Date(t).toISOString(), lat: +(p.lat != null ? p.lat : c[1]), lon: +(p.lon != null ? p.lon : c[0]),
            depth: p.depth != null ? +p.depth : (c[2] != null ? -c[2] : null), mag: +p.mag, magtype: p.magtype || null,
            url: "https://www.seismicportal.eu/eventdetails.html?unid=" + encodeURIComponent(id) };
        }).filter(function (e) { return e.time && isFinite(e.mag) && isFinite(e.lat) && isFinite(e.lon); });
        ev.sort(function (a, b) { return Date.parse(b.time) - Date.parse(a.time); });
        return { range: range, source: { id: "emsc", name: "EMSC-CSEM SeismicPortal", license: "CC BY 4.0" }, fetched: new Date().toISOString(), events: ev };
      });
  }
  function fromApi(range) {
    return fetch("/api/quakes?range=" + range, { headers: { accept: "application/json" } })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); });
  }

  function load(range) {
    current = range;
    hideTip();
    Array.prototype.forEach.call(document.querySelectorAll(".qbar button"), function (b) {
      b.setAttribute("aria-pressed", b.getAttribute("data-r") === range ? "true" : "false");
    });
    if (cache[range]) { render(cache[range]); return; }
    document.getElementById("qld").textContent = T.loading;
    fromEmsc(range).catch(function () { return fromApi(range); })
      .then(function (d) { cache[range] = d; if (current === range) render(d); })
      .catch(function () { if (current === range) fail(); });
  }

  Array.prototype.forEach.call(document.querySelectorAll(".qbar button"), function (b) {
    b.addEventListener("click", function () { load(b.getAttribute("data-r")); });
  });
  box.addEventListener("click", hideTip);
  load("30d");
  setInterval(function () { delete cache["30d"]; if (current === "30d") load("30d"); }, 300000);
})();
