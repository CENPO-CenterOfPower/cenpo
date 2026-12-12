// Evaluation of the claim checker on claims built from the AZ-Fakt questions (population, area, wage, unemployment).
// For each question three claims are written (true value, +10 %, "təxminən" with the true value rounded) in Azerbaijani, and
// the true-value claim also in English; the checker must find the right place and indicator and report the right difference.
//   node pipeline/tests/factcheck_eval.mjs            prints the counts and every failure
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { load, find, IND, fold } from "../../functions/mcp.js";
import { checkClaim } from "../../functions/factcheck.js";
import { WORDS } from "../../functions/telegram.js";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const ctx = { request: { url: "https://cenpo.com/x" }, env: { ASSETS: { fetch: async (r) => new Response(fs.readFileSync(ROOT + "/web" + new URL(r.url).pathname), { headers: { "content-type": "application/json" } }) } } };
const d = await load(ctx);
const qa = fs.readFileSync(ROOT + "/datasets/az-fakt/qa.jsonl", "utf-8").trim().split("\n").map((l) => JSON.parse(l));
const byFull = new Map(d.units.map((u) => [u.full, u]));
const loc = (n) => n + (/[aıou][^aıouəeiöü]*$/i.test(n) ? "da" : "də");
const IND_OF = { population: "population", area: "area_km2", wage: "wage", unemployment: "unemployment" };
const fmt = (v) => String(v).replace(".", ",");
let total = 0, ok = 0, trueZero = 0, trueN = 0, closeOk = 0, closeN = 0;
const fails = [];
for (const q of qa.filter((x) => IND_OF[x.type])) {
  const full = q.question_az.split(/ üzrə| ərazisi/)[0].trim();
  const u = byFull.get(full);
  if (!u) { fails.push(["unit?", full]); continue; }
  const v = Number(q.answer), key = IND_OF[q.type];
  const name = u.name;
  const phr = { population: ["əhalisi", "nəfər"], area_km2: ["sahəsi", "km²"], wage: ["orta aylıq əmək haqqı", "manat"], unemployment: ["işsizlik səviyyəsi", "faiz"] }[key];
  const claims = [
    [`${loc(name)} ${phr[0]} ${fmt(v)} ${phr[1]}dir`, v, true],
    [`${name} ${phr[0]} ${fmt(Math.round(v * 11) / 10)} ${phr[1]}`, Math.round(v * 11) / 10, false],
    [`${loc(name)} təxminən ${fmt(v)} ${phr[1]}`.replace(/təxminən (\S+) (\S+)$/, `təxminən $1 $2 ${phr[0]}`), v, true],
  ];
  const en = { population: "population", area_km2: "area", wage: "average monthly wage", unemployment: "unemployment rate" }[key];
  const enUnit = { population: "people", area_km2: "km²", wage: "AZN", unemployment: "%" }[key];
  if (u.name_en) claims.push([`The ${en} in ${String(u.name_en).replace(/\s*-\s*total$/i, "")} is ${v} ${enUnit}`, v, true]);
  for (const [text, claimed, isTrue] of claims) {
    total++;
    const r = checkClaim(d, text, { find, fold, IND, WORDS });
    const good = r.status === "ok" && r.obj.full === full && r.indicator === key && Math.abs(r.claimed - claimed) < 1e-6;
    if (!good) { fails.push([text, r.status, r.place, r.indicator]); continue; }
    ok++;
    if (isTrue && !/təxminən/.test(text)) { trueN++; if (Math.abs(r.difference) < 1e-6) trueZero++; }
    if (/təxminən/.test(text)) { closeN++; if (r.close) closeOk++; }
  }
}
console.log(JSON.stringify({ claims: total, parsed_correctly: ok, true_claims: trueN, true_claims_zero_difference: trueZero, approximate_claims: closeN, approximate_marked_close: closeOk, failures: fails.length }));
for (const f of fails.slice(0, 25)) console.log("FAIL", JSON.stringify(f));
