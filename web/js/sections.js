// The map's three sections: B2G (official data from government bodies), B2B (what companies declare) and B2C (private tools for people).
// Each has its own accent so a reader always knows which kind of data they are looking at: the line, glow and layer colours differ,
// while the relief underneath is the same. B2G keeps the original CenPo blue exactly. B2B and B2C hold no data yet (membership is a
// pilot), so their panel says so plainly instead of showing anything that looks official.
// rgb strings feed canvas rgba(); hex values feed CSS (see the html[data-section] rules in css/style.css).

export const SECTIONS = {
  b2g: { id: "b2g", rgb: "58,131,240", brightRgb: "101,161,254", border: "rgba(238,242,250,.92)", borderGlow: null, stateLine: "rgba(1,9,40,.55)" },
  b2b: { id: "b2b", rgb: "20,184,166", brightRgb: "94,234,212", border: "rgba(153,246,228,.96)", borderGlow: "20,184,166", stateLine: "rgba(45,212,191,.5)" },
  b2c: { id: "b2c", rgb: "139,92,246", brightRgb: "196,181,253", border: "rgba(221,214,254,.96)", borderGlow: "139,92,246", stateLine: "rgba(167,139,250,.5)" },
};
export const ORDER = ["b2g", "b2b", "b2c"];

let current = SECTIONS.b2g;
const listeners = new Set();

export const section = () => current;
export const isSection = (id) => Object.prototype.hasOwnProperty.call(SECTIONS, id);
export function setSection(id) {
  const next = isSection(id) ? SECTIONS[id] : SECTIONS.b2g;
  if (next === current) return false;
  current = next;
  for (const f of listeners) f(current);
  return true;
}
export const onSection = (f) => { listeners.add(f); return () => listeners.delete(f); };
