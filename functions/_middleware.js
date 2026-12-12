// Some crawlers copy a URL together with the punctuation that follows it in
// llms.txt ("[Name](https://cenpo.com/en/x/): text") or in prose, and request
// /en/x/): or /mcp. . Send them to the clean address. GET and HEAD only.
const TAIL = /[)\]:;,.!?'"]+$/;

export async function onRequest(ctx) {
  const { request } = ctx;
  if (request.method === "GET" || request.method === "HEAD") {
    const url = new URL(request.url);
    let path = url.pathname;
    try { path = decodeURIComponent(path); } catch (_) {}
    const m = path.match(TAIL);
    // a real file name such as /sitemap.xml or /favicon.ico ends in a letter, so it never matches
    if (m && path.length > 1) {
      const clean = path.replace(TAIL, "");
      if (clean && clean !== path) {
        url.pathname = clean;
        return Response.redirect(url.toString(), 301);
      }
    }
  }
  return ctx.next();
}
