// Industry and education map: one switch between two views (bubbles and the matching table).
(function () {
  var bar = document.getElementById("lbar");
  if (!bar) return;
  var map = document.getElementById("lmap");
  function show(m) {
    ["ind", "edu"].forEach(function (k) {
      var on = k === m;
      var g = map.querySelector(".lyr-" + k), s = document.getElementById("lt-" + k);
      if (g) { if (on) g.removeAttribute("hidden"); else g.setAttribute("hidden", ""); }
      if (s) s.hidden = !on;
    });
    bar.querySelectorAll("button").forEach(function (b) { b.setAttribute("aria-pressed", b.dataset.m === m ? "true" : "false"); });
    try { history.replaceState(null, "", "#" + m); } catch (e) {}
  }
  bar.addEventListener("click", function (e) {
    var b = e.target.closest("button");
    if (b) show(b.dataset.m);
  });
  var h = (location.hash || "").slice(1);
  if (h === "edu" || h === "ind") show(h);
})();
