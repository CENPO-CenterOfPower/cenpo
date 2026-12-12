// Fixed cases for the claim checker: what it matches and what it must refuse. Exit code 1 on any mismatch.
import fs from "node:fs";
import path from "node:path";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { load, find, IND, fold } from "../../functions/mcp.js";
import { checkClaim } from "../../functions/factcheck.js";
import { WORDS } from "../../functions/telegram.js";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const ctx = { request: { url: "https://cenpo.com/x" }, env: { ASSETS: { fetch: async (r) => new Response(fs.readFileSync(ROOT + "/web" + new URL(r.url).pathname), { headers: { "content-type": "application/json" } }) } } };
const d = await load(ctx);
const run = (t) => checkClaim(d, t, { find, fold, IND, WORDS });
const near = (a, b) => Math.abs(a - b) < 1e-6;

let r = run("Şəkidə orta aylıq əmək haqqı 900 manatdır");
assert.equal(r.status, "ok"); assert.equal(r.indicator, "wage"); assert.ok(near(r.official, 699.4)); assert.ok(near(r.difference_pct, 900 / 699.4 - 1));
r = run("Bakıda işsizlik 5 faizdir");                                   // percent claims are compared in percentage points
assert.equal(r.status, "ok"); assert.equal(r.in_percentage_points, true); assert.ok(near(r.difference, 5 - 4.4));
r = run("Bakının əhalisi 2019-da 2,3 milyon nəfər idi");                // a year picks the census figure
assert.equal(r.status, "ok"); assert.equal(r.indicator, "population_2019"); assert.equal(r.year, 2019); assert.ok(near(r.claimed, 2.3e6));
r = run("Şəkidə 2020-ci ildə orta əmək haqqı 600 manat idi");           // wage history
assert.equal(r.status, "ok"); assert.equal(r.year, 2020);
r = run("Laçın sahəsi 2013 km²");                                        // a 4-digit figure with a unit is not a year
assert.equal(r.status, "ok"); assert.ok(near(r.claimed, 2013));
r = run("Naxçıvan şəhərinin əhalisi 98100 nəfərdir");                    // city, not the economic region of the same name
assert.equal(r.status, "ok"); assert.equal(r.kind, "unit");
r = run("Quba rayonunda əhalinin gəlirləri 500 milyon manatdır");        // totals are stored in thousand AZN
assert.equal(r.status, "ok"); assert.ok(r.official > 1e8);
for (const [text, status] of [
  ["Gəncə Şəkidən zəngindir", "no_number"], ["Gəncə və Şəkinin əhalisi 500 min nəfərdir", "comparison"],
  ["Şəkidə əmək haqqı 900 manat, işsizlik 5 faiz", "many_numbers"], ["Bakının əhalisi 3 milyon manatdır", "unit_mismatch"],
  ["Bakıda işsizlik 2030-da 3 faiz olacaq", "year_unavailable"], ["Şəkidə 900 manat", "no_indicator"],
  ["Əmək haqqı 900 manatdır", "no_place"], ["Xankəndidə adambaşına investisiya 5000 manatdır", "no_value"],
]) assert.equal(run(text).status, status, text);
console.log("factcheck cases ok");
