// CenPo earthquake list: https://cenpo.com/api/quakes (Cloudflare Pages Function, read-only, no key, CORS open).
// Earthquakes in and around Azerbaijan for the earthquake page (/az/zelzeleler/, /en/earthquakes/ …) and anyone else.
//
//   GET /api/quakes?range=30d   last 30 days, magnitude 2 and above (the default)
//   GET /api/quakes?range=1y    last year, magnitude 3 and above
//   GET /api/quakes?range=10y   last 10 years, magnitude 4 and above
//
// Source: the EMSC-CSEM catalogue (FDSN event service of seismicportal.eu, CC BY 4.0: credit "EMSC-CSEM SeismicPortal,
// https://www.seismicportal.eu"); when EMSC does not answer, the USGS catalogue (public domain). Neither is Azerbaijan's
// official catalogue, which the Republican Seismic Survey Center keeps (seismology.az); magnitudes and locations there can
// differ. The answer is kept at Cloudflare's edge for a few minutes (30d) to hours (10y), so the catalogues see only a
// handful of requests whatever the page's traffic.

const BOX = { minlat: 37.8, maxlat: 42.6, minlon: 44.0, maxlon: 51.8 }; // Azerbaijan and the neighbouring regions
const RANGES = {
  "30d": { days: 30, minmag: 2, ttl: 180 },
  "1y": { days: 365, minmag: 3, ttl: 3600 },
  "10y": { days: 3653, minmag: 4, ttl: 21600 },
};
const SOURCES = {
  emsc: { id: "emsc", name: "EMSC-CSEM SeismicPortal", url: "https://www.seismicportal.eu", license: "CC BY 4.0",
          credit: "EMSC-CSEM SeismicPortal, https://www.seismicportal.eu" },
  usgs: { id: "usgs", name: "USGS Earthquake Hazards Program", url: "https://earthquake.usgs.gov", license: "Public domain",
          credit: "U.S. Geological Survey, https://earthquake.usgs.gov" },
};
const OFFICIAL = { name: "Republican Seismic Survey Center (RSSC), Azerbaijan", url: "https://seismology.az" };
const UA = "CenPo/1.0 (+https://cenpo.com; open data atlas of Azerbaijan)";
const EARTHQUAKE = new Set(["ke", "se", "ue", ""]); // EMSC event types: known, suspected, unknown; blasts are left out

const since = (days) => new Date(Date.now() - days * 864e5).toISOString().slice(0, 19);
const iso = (t) => { const d = new Date(t); return Number.isNaN(d.getTime()) ? null : d.toISOString(); };
const num = (x, d) => (x === null || x === undefined || x === "" || !Number.isFinite(+x) ? null : Math.round(+x * 10 ** d) / 10 ** d);

// Several ways to ask: the catalogue's edge has refused some of Cloudflare's request shapes (HTTP 502), so each is tried in turn.
const WAYS = [
  (ttl) => ({ headers: { accept: "application/json" } }),
  (ttl) => ({ headers: { accept: "application/json", "user-agent": UA }, cf: { cacheTtl: ttl, cacheEverything: true } }),
  (ttl) => ({}),
];

async function getJson(url, ttl) {
  const why = [];
  for (let i = 0; i < WAYS.length; i++) {
    try {
      const r = await fetch(url, WAYS[i](ttl));
      if (r.status === 204) return { features: [] }; // FDSN: no event matched
      if (r.ok) return await r.json();
      why.push(`#${i + 1} HTTP ${r.status}`);
    } catch (e) {
      why.push(`#${i + 1} ${String(e.message || e).slice(0, 60)}`);
    }
  }
  throw new Error(`${new URL(url).host}: ${why.join(", ")}`);
}

async function fromEmsc(r) {
  const q = new URLSearchParams({ format: "json", starttime: since(r.days), minmag: r.minmag, orderby: "time", limit: 3000, ...BOX });
  const j = await getJson(`https://www.seismicportal.eu/fdsnws/event/1/query?${q}`, r.ttl);
  if (!Array.isArray(j.features)) throw new Error("EMSC: unexpected answer");
  return j.features.filter((f) => EARTHQUAKE.has(String(f.properties?.evtype || "").toLowerCase())).map((f) => {
    const p = f.properties || {}, c = f.geometry?.coordinates || [];
    const id = String(p.unid || f.id || "");
    return { id, time: iso(p.time), lat: num(p.lat ?? c[1], 4), lon: num(p.lon ?? c[0], 4),
             depth: num(p.depth ?? (c[2] === undefined ? null : -c[2]), 1), mag: num(p.mag, 1), magtype: p.magtype || null,
             url: `https://www.seismicportal.eu/eventdetails.html?unid=${encodeURIComponent(id)}` };
  });
}

async function fromUsgs(r) {
  const q = new URLSearchParams({ format: "geojson", starttime: since(r.days), minmagnitude: r.minmag, orderby: "time", limit: 3000,
    eventtype: "earthquake", minlatitude: BOX.minlat, maxlatitude: BOX.maxlat, minlongitude: BOX.minlon, maxlongitude: BOX.maxlon });
  const j = await getJson(`https://earthquake.usgs.gov/fdsnws/event/1/query?${q}`, r.ttl);
  if (!Array.isArray(j.features)) throw new Error("USGS: unexpected answer");
  return j.features.map((f) => {
    const p = f.properties || {}, c = f.geometry?.coordinates || [];
    return { id: String(f.id || ""), time: iso(p.time), lat: num(c[1], 4), lon: num(c[0], 4), depth: num(c[2], 1),
             mag: num(p.mag, 1), magtype: p.magType || null, url: typeof p.url === "string" ? p.url : null };
  });
}

function reply(body, status, ttl) {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": ttl ? `public, max-age=${ttl}` : "no-store",
      "access-control-allow-origin": "*",
      "x-content-type-options": "nosniff",
    },
  });
}

export async function onRequestGet({ request, waitUntil }) {
  const url = new URL(request.url);
  const range = Object.hasOwn(RANGES, url.searchParams.get("range") || "") ? url.searchParams.get("range") : "30d";
  const r = RANGES[range];
  const key = new Request(`${url.origin}/api/quakes?range=${range}`);
  const cache = caches.default;
  const hit = await cache.match(key);
  if (hit) return hit;

  let events, source, note = null;
  try {
    events = await fromEmsc(r);
    source = SOURCES.emsc;
  } catch (e1) {
    try {
      events = await fromUsgs(r);
      source = SOURCES.usgs;
      note = `EMSC did not answer (${String(e1.message || e1).slice(0, 120)}); this is the USGS catalogue, which lists fewer small earthquakes.`;
    } catch (e2) {
      return reply({ error: "The earthquake catalogues did not answer; please try again in a few minutes.",
                     detail: [String(e1.message || e1), String(e2.message || e2)], official: OFFICIAL }, 502, 0);
    }
  }
  events = events
    .filter((e) => e.time && e.mag !== null && e.lat !== null && e.lon !== null)
    .sort((a, b) => Date.parse(b.time) - Date.parse(a.time));
  const body = {
    range, days: r.days, minmag: r.minmag, bbox: [BOX.minlon, BOX.minlat, BOX.maxlon, BOX.maxlat],
    source, note, official: OFFICIAL, fetched: new Date().toISOString(), count: events.length, events,
  };
  const res = reply(body, 200, r.ttl);
  waitUntil(cache.put(key, res.clone()));
  return res;
}
