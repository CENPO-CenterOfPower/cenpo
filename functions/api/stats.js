// CenPo visit statistics: https://cenpo.com/api/stats (Cloudflare Pages Function, read-only, CORS open).
// Aggregated numbers from Cloudflare Web Analytics (cookie-free, bots left out), for the "Visit statistics" section of the data
// page (/az/data/ …) and anyone else. Only totals: visits and page views per day, countries, pages, referring sites, device
// types. No IP addresses, no search queries, no single visitor; any group under MIN views is dropped, so nobody can be picked out.
//
//   GET /api/stats        the last 30 days (the default)
//   GET /api/stats?days=7 the last 7 days (1 to 90)
//
// Secrets (Pages project settings, Production): CF_API_TOKEN (read-only: Account Analytics Read), CF_ACCOUNT_ID, CF_SITE_TAG
// (the Web Analytics site tag of cenpo.com). Without them the answer is 503 {"status":"not_configured"} and the page says so.
// The answer is kept at Cloudflare's edge for an hour, so the analytics API sees a handful of requests whatever the traffic.

const MIN = 5;
const TTL = 3600;
const CORS = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Methods": "GET, OPTIONS" };
const GRAPHQL = "https://api.cloudflare.com/client/v4/graphql";

const QUERY = `query($acc: String!, $f: AccountRumPageloadEventsAdaptiveGroupsFilter_InputObject) {
  viewer { accounts(filter: { accountTag: $acc }) {
    days: rumPageloadEventsAdaptiveGroups(filter: $f, limit: 100, orderBy: [date_ASC]) { count sum { visits } dimensions { date } }
    countries: rumPageloadEventsAdaptiveGroups(filter: $f, limit: 20, orderBy: [count_DESC]) { count dimensions { countryName } }
    pages: rumPageloadEventsAdaptiveGroups(filter: $f, limit: 20, orderBy: [count_DESC]) { count dimensions { requestPath } }
    referrers: rumPageloadEventsAdaptiveGroups(filter: $f, limit: 20, orderBy: [count_DESC]) { count dimensions { refererHost } }
    devices: rumPageloadEventsAdaptiveGroups(filter: $f, limit: 5, orderBy: [count_DESC]) { count dimensions { deviceType } }
  } }
}`;

const json = (body, status, ttl) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": `public, max-age=${ttl}`, ...CORS },
  });

const keep = (rows, key, clean) =>
  (rows || [])
    .map((r) => ({ name: clean(r.dimensions[key]), views: r.count }))
    .filter((r) => r.name && r.views >= MIN);

export async function onRequest(ctx) {
  const { request, env } = ctx;
  if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: CORS });
  if (request.method !== "GET") return json({ status: "error", message: "GET only" }, 405, 60);
  if (!env.CF_API_TOKEN || !env.CF_ACCOUNT_ID || !env.CF_SITE_TAG) return json({ status: "not_configured" }, 503, 300);

  const url = new URL(request.url);
  const days = Math.min(90, Math.max(1, parseInt(url.searchParams.get("days") || "30", 10) || 30));
  const cacheKey = new Request(`${url.origin}/api/stats?days=${days}`);
  const cache = caches.default;
  const hit = await cache.match(cacheKey);
  if (hit) return hit;

  const end = new Date();
  const start = new Date(end.getTime() - days * 864e5);
  const f = { siteTag: env.CF_SITE_TAG, bot: 0, datetime_geq: start.toISOString(), datetime_leq: end.toISOString() };
  let data;
  try {
    const r = await fetch(GRAPHQL, {
      method: "POST",
      headers: { authorization: `Bearer ${env.CF_API_TOKEN}`, "content-type": "application/json" },
      body: JSON.stringify({ query: QUERY, variables: { acc: env.CF_ACCOUNT_ID, f } }),
    });
    data = await r.json();
    if (!r.ok || data.errors) throw new Error((data.errors && data.errors[0] && data.errors[0].message) || `HTTP ${r.status}`);
  } catch (e) {
    // never echo the token or the account id; the message is Cloudflare's own text
    return json({ status: "error", message: String(e.message || e).slice(0, 200) }, 502, 60);
  }
  const a = (((data.data || {}).viewer || {}).accounts || [])[0];
  if (!a) return json({ status: "error", message: "no analytics for this account" }, 502, 60);

  const perDay = (a.days || []).map((d) => ({ date: d.dimensions.date, views: d.count, visits: d.sum ? d.sum.visits : null }));
  const out = {
    status: "ok",
    updated: end.toISOString().slice(0, 16) + "Z",
    days,
    source: "Cloudflare Web Analytics (cookie-free, bots excluded)",
    totals: { views: perDay.reduce((s, d) => s + d.views, 0), visits: perDay.reduce((s, d) => s + (d.visits || 0), 0) },
    perDay,
    countries: keep(a.countries, "countryName", (x) => x),
    pages: keep(a.pages, "requestPath", (x) => (x ? String(x).split("?")[0].slice(0, 120) : "")),
    referrers: keep(a.referrers, "refererHost", (x) => (x ? String(x).slice(0, 80) : "")),
    devices: keep(a.devices, "deviceType", (x) => x),
  };
  const res = json(out, 200, TTL);
  ctx.waitUntil(cache.put(cacheKey, res.clone()));
  return res;
}
