// GET /api/geo: the visitor's country, read from Cloudflare's own request data (request.cf.country). Nothing is stored,
// no IP address is returned or logged. The map uses it once to pick the first language (js/i18n.js).
export async function onRequestGet({ request }) {
  const cf = request.cf || {};
  const c = typeof cf.country === "string" && /^[A-Z]{2}$/.test(cf.country) ? cf.country : "";
  return new Response(JSON.stringify({ country: c }), {
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "private, no-store" },
  });
}
