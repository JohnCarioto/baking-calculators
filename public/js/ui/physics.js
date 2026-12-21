import { $, el, setChildren, setDial, setWarnings, setPressed, fillSelect, cell } from "./dom.js";
import { toNumber } from "../core/util.js";
import { PANS, REDUCTION_PRESETS, panConversion, reduction, altitudeAdjust } from "../core/physics.js";

let activeTab = "pan";
let redNote = REDUCTION_PRESETS[0].note;

fillSelect($("panFrom"), PANS.map((p) => ({ value: p.id, label: p.label })), "loaf-8x4"); // two 8x4 loaves = 12 cups
fillSelect($("panTo"), PANS.map((p) => ({ value: p.id, label: p.label })), "rect-9x13"); // one 9x13 = 15 cups
setChildren($("redPresets"), REDUCTION_PRESETS.map((p, i) =>
  el("button", { type: "button", "data-r": p.id, "aria-pressed": i === 0 ? "true" : "false", text: p.label })));

function setDial3(i, key, value, unit, sub, small = false) {
  $("k" + i).textContent = key;
  if (small) $("v" + i).textContent = value;
  else setDial($("v" + i), value, unit);
  $("t" + i).textContent = sub;
}

function updatePan() {
  const c = panConversion($("panFrom").value, toNumber($("panCountFrom").value, { min: 1, max: 99, fallback: 1 }),
    $("panTo").value, toNumber($("panCountTo").value, { min: 1, max: 99, fallback: 1 }));
  setDial3(1, "Volume scale factor", c.volumeRatio.toFixed(2), "\u00d7", c.volFrom.toFixed(1) + " cups \u2192 " + c.volTo.toFixed(1) + " cups");
  setDial3(2, "Target pan depth", Math.round(c.depthRatio * 100), "%", c.from.depthIn + "\u2033 \u2192 " + c.to.depthIn + "\u2033 (at matched fill)");
  setDial3(3, "Bake-time guidance", c.bakeTime, "", "Pull loaves and cakes at 200\u2013205\u00b0F internal", true);
  $("panDetails").replaceChildren(
    "Multiply every gram weight by ", el("b", { text: c.volumeRatio.toFixed(2) + "\u00d7" }),
    " to match pan capacity without overflow. (Scaling by floor area alone would suggest " + c.areaRatio.toFixed(2) + "\u00d7.) ",
    "If you keep 1\u00d7 batter without scaling, the target pans fill to ", el("b", { text: c.unscaledFillPct + "%" }), " of the original fill.");
  setWarnings($("warn"), c.overflowRisk
    ? ["Overflow warning: keeping 1\u00d7 batter in less total volume will overfill it. Scale down to " + c.volumeRatio.toFixed(2) + "\u00d7 or bake the extra batter as muffins."]
    : []);
}

function updateReduction() {
  const pot = toNumber($("potG").value, { min: 0, max: 1e5, fallback: 0 });
  const raw = toNumber($("rawG").value, { min: 1, max: 1e6, fallback: 1 });
  const end = toNumber($("targetEndG").value, { min: 1, max: 1e6, fallback: 1 });
  const r = reduction(pot, raw, end);
  setDial3(1, "Pull the pan at scale weight", Math.round(r.pullAtG), " g", pot + " g pan + " + end + " g reduced");
  setDial3(2, "Water evaporated", Math.round(r.lostG), " g", r.pctLost.toFixed(0) + "% mass reduction");
  setDial3(3, "Concentration factor", r.concentration.toFixed(2) + "\u00d7", "", "solids concentration", true);
  $("redDetails").textContent = redNote;
  setWarnings($("warn"), r.nothingToReduce ? ["The target is not lower than the raw mass, so there is nothing to reduce."] : []);
}

function updateAltitude() {
  const feet = toNumber($("elevFt").value, { min: 0, max: 12000, fallback: 0 });
  const a = altitudeAdjust({
    feet,
    ovenF: toNumber($("altTemp").value, { min: 200, max: 550, fallback: 350 }),
    flourG: toNumber($("altFlour").value, { min: 0, max: 1e5, fallback: 0 }),
    powderG: toNumber($("altBP").value, { min: 0, max: 1e3, fallback: 0 }),
    sodaG: toNumber($("altBS").value, { min: 0, max: 1e3, fallback: 0 }),
    sugarG: toNumber($("altSugar").value, { min: 0, max: 1e5, fallback: 0 }),
    liquidG: toNumber($("altLiq").value, { min: 0, max: 1e5, fallback: 0 }),
    leaveners: $("altMode").value,
  });
  const one = (x) => x.toFixed(1) + " g";
  const rows = [
    ["Oven temp", a.ovenToF - a.tempAddF + "\u00b0F", a.ovenToF + "\u00b0F", "Sets the structure before the gas over-expands (+15 to 25\u00b0F; the upper end above 6,500 ft here)"],
    ["Bake time", "-", a.bakeTime, "Higher heat finishes sooner"],
    ["Baking powder", one(a.powder.from), one(a.powder.to), a.band < 0 ? "No change below 3,000 ft" : "Cut " + Math.round((1 - a.powder.keep) * 100) + "% per King Arthur's chart; baked goods rise faster at altitude"],
    ["Baking soda", one(a.soda.from), a.soda.cut ? one(a.soda.to) : one(a.soda.to) + " (unchanged)",
      a.soda.cut ? "Reduced per the chart; the recipe's acid may now be left over (tangier, paler)" : "Kept so the recipe's acid stays neutralized (avoids a sour, pale crumb)"],
    ["Flour", Math.round(a.flour.from) + " g", Math.round(a.flour.to) + " g", "Strengthens the structure (+1 Tbsp at 3,500 ft, +1 Tbsp per additional 1,500 ft)"],
    ["Sugar", Math.round(a.sugar.from) + " g", Math.round(a.sugar.to) + " g", "Evaporation concentrates sugar and weakens structure (-1 Tbsp per cup)"],
    ["Liquid", Math.round(a.liquid.from) + " g", Math.round(a.liquid.to) + " g", "Offsets faster evaporation (+1.5 Tbsp at 3,000 ft, +1.5 tsp per additional 1,000 ft)"],
  ];
  setChildren($("altTable").tBodies[0], rows.map(([p, s, adj, why]) => el("tr", {},
    el("td", { dataset: { l: "Parameter" } }, el("b", { text: p })),
    cell("Sea level", s, "num"), cell("Adjusted", adj, "num"), cell("Why", why))));
  setDial3(1, "Water boiling point", a.boilF.toFixed(1), "\u00b0F", "at " + feet.toLocaleString("en-US") + " ft elevation");
  setDial3(2, "Oven temperature", a.ovenToF, "\u00b0F", a.tempAddF ? "+" + a.tempAddF + "\u00b0F vs sea level" : "same as sea level");
  setDial3(3, "Baking powder", a.band < 0 ? "No cut" : Math.round((1 - a.powder.keep) * 100) + "% less", "", a.band < 0 ? "below 3,000 ft" : "powder " + one(a.powder.from) + " \u2192 " + one(a.powder.to), true);
  setWarnings($("warn"), a.warnings);
}

function update() {
  if (activeTab === "pan") updatePan();
  else if (activeTab === "red") updateReduction();
  else updateAltitude();
}

const tabButtons = [...document.querySelectorAll(".tabs button")];
tabButtons.forEach((b) => b.addEventListener("click", () => {
  activeTab = b.dataset.tab;
  tabButtons.forEach((x) => x.setAttribute("aria-selected", x.dataset.tab === activeTab ? "true" : "false"));
  document.querySelectorAll(".panel").forEach((p) => { p.hidden = p.id !== "tab-" + activeTab; });
  update();
}));

$("redPresets").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  const preset = REDUCTION_PRESETS.find((p) => p.id === b.dataset.r);
  $("rawG").value = preset.rawG;
  $("targetEndG").value = preset.targetG;
  redNote = preset.note;
  setPressed([...document.querySelectorAll("#redPresets button")], (x) => x === b);
  update();
});

document.addEventListener("input", update);
document.addEventListener("change", update);
update();
