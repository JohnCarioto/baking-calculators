import { $, el, setChildren, setDial, setWarnings, setPressed, cell } from "./dom.js";
import { toNumber, fmtGrams } from "../core/util.js";
import { spoonEighths } from "../core/spoon.js";
import {
  ACID_NV, ACID_ROWS, ACID_LABELS, ACID_BASIS, RISE_LEVELS, EXAMPLES, POWDER_G_PER_G_SODA_GAS, analyzeMix,
} from "../core/leavening.js";

const RISE_BUTTONS = [["cookie", "Cookies"], ["cake", "Cakes, muffins"], ["biscuit", "Biscuits, pancakes"]];

setChildren($("acids"), ACID_ROWS.map(([key, name, hint], i) =>
  el("div", { class: "acidrow" },
    el("label", { for: "a" + i }, name, el("small", { text: hint })),
    el("input", { id: "a" + i, "data-k": key, type: "number", inputmode: "decimal", min: 0, step: 1, placeholder: "0" }))));
setChildren($("nvTable").tBodies[0], Object.keys(ACID_NV).map((k) => el("tr", {},
  cell("Ingredient", ACID_LABELS[k]),
  cell("Soda per 100 g", ACID_NV[k].toFixed(ACID_NV[k] < 0.1 ? 3 : 2), "num"),
  cell("Basis", ACID_BASIS[k]))));
setChildren($("rises"), RISE_BUTTONS.map(([k, name]) =>
  el("button", { type: "button", "data-r": k, "aria-pressed": "false", text: name + " \u00b7 " + RISE_LEVELS[k] })));
setChildren($("examples"), EXAMPLES.map((e, i) => el("button", { type: "button", "data-e": i, text: e.name })));

const num = (id, max = 1e7) => toNumber($(id).value, { min: 0, max, fallback: 0 });
const p2 = (x) => x.toFixed(2);

function track(name, value, lo, hi, max, unit) {
  const zone = el("div", { class: "zone" });
  zone.style.left = (100 * lo) / max + "%";
  zone.style.width = (100 * (hi - lo)) / max + "%";
  const dot = el("div", { class: "dot" });
  dot.style.left = Math.min(100, (100 * value) / max) + "%";
  return el("div", { class: "range" }, el("span", { text: name }), el("div", { class: "track" }, zone, dot),
    el("span", { text: p2(value) + " g per 100 g flour; typical " + lo + "\u2013" + hi + " " + unit }));
}

function update() {
  const acidsG = {};
  document.querySelectorAll("#acids input").forEach((input) => { acidsG[input.dataset.k] = num(input.id); });
  const level = num("rise", 100);
  const r = analyzeMix({
    flourG: num("flour"), flourType: $("flourType").value,
    cocoaG: num("cocoa"), cocoaType: $("cocoaType").value,
    acidsG, riseLevel: level, extraPer100: num("extra", 100),
    pubSodaG: num("pubSoda"), pubPowderG: num("pubPowder"),
  });
  const p = r.plan;

  setDial($("soda"), fmtGrams(p.soda_g), " g");
  $("sodaTsp").textContent = spoonEighths(p.soda_tsp);
  setDial($("powder"), fmtGrams(p.powder_g), " g");
  $("powderTsp").textContent = spoonEighths(p.powder_tsp);
  setPressed([...document.querySelectorAll("#rises button")], (b) => RISE_LEVELS[b.dataset.r] === level);

  const scale = Math.max(p.target_powder_equiv_g, p.gas_from_soda_powder_equiv_g + p.built_in_powder_g + p.powder_g, 0.001) * 1.1;
  const pct = (x) => (100 * x) / scale + "%";
  $("barS").style.width = pct(p.gas_from_soda_powder_equiv_g);
  $("barR").style.width = pct(p.built_in_powder_g);
  $("barP").style.width = pct(p.powder_g);
  $("mark").style.left = pct(p.target_powder_equiv_g);
  $("gasLab").textContent = "Lift: target " + fmtGrams(p.target_powder_equiv_g) + " g of baking powder's worth of gas";
  setWarnings($("warn"), r.warnings);

  const rows = Object.entries(r.acids);
  const body = rows.length
    ? rows.map(([k, v]) => el("tr", {}, cell("Ingredient", ACID_LABELS[k]), cell("Grams", fmtGrams(v), "num"), cell("Soda it cancels (g)", p2((v * ACID_NV[k]) / 100), "num")))
    : [el("tr", {}, cell("Ingredient", "No acidic ingredients"), cell("Grams", "", "num"), cell("Soda it cancels (g)", "0", "num"))];
  body.push(el("tr", {}, el("td", { dataset: { l: "Ingredient" } }, el("b", { text: "Total acid, as soda" })), cell("Grams", "", "num"), cell("Soda it cancels (g)", p2(p.acid_demand_g), "num")));
  setChildren($("acidTable").tBodies[0], body);

  const extraG = p.soda_g - p.acid_demand_g;
  const line = (...parts) => el("p", {}, ...parts);
  setChildren($("steps"),
    line("Soda = acid " + p2(p.acid_demand_g) + " g" + (extraG > 0.0001 ? " + extra " + p2(extraG) + " g" : "") + " = ", el("b", { text: p2(p.soda_g) + " g" })),
    line("Rise target = " + level + " \u00d7 " + fmtGrams(r.total) + " g flour \u00f7 100 = " + p2(p.target_powder_equiv_g) + " g of powder's worth"),
    line("Soda's gas = " + p2(p.acid_demand_g) + " \u00d7 " + POWDER_G_PER_G_SODA_GAS + " = " + p2(p.gas_from_soda_powder_equiv_g) + " g" + (p.built_in_powder_g ? "; self-rising flour already has " + p2(p.built_in_powder_g) + " g" : "")),
    line("Powder = " + p2(p.target_powder_equiv_g) + " \u2212 " + p2(p.gas_from_soda_powder_equiv_g + p.built_in_powder_g) + " = ", el("b", { text: p2(p.powder_g) + " g" }), p.over_target_g > 0.05 ? " (none needed)" : ""));

  if (r.total) {
    const [lo, hi, label] = r.sodaRange;
    setChildren($("ranges"), el("h2", { class: "gap", text: "Against typical amounts" }),
      track("Soda", r.sodaPer100, lo, hi, 2.5, label),
      track("Powder", r.powderPer100, 1, 4.5, 6, "(4.5 is a common ceiling for rich batters)"),
      el("p", { class: "note", text: "Low soda here is fine when the recipe has little acid; the typical ranges come from recipes that lean on soda." }));
  } else setChildren($("ranges"));

  const pub = r.published;
  if (pub) {
    const left = pub.leftover_soda_g;
    setChildren($("pubOut"),
      line("Its acid can cancel " + p2(pub.acid_demand_g) + " g of soda."),
      left > 0.05
        ? line(el("b", { text: p2(left) + " g soda left unreacted" }), " (" + pub.unreactedPctOfSoda + "% of its soda). That darkens, spreads and tenderizes; much past 1 g per 100 g flour can taste soapy.")
        : left < -0.05
          ? line(el("b", { text: p2(-left) + " g of soda's worth of acid left over." }), " Expect a tangier, paler result.")
          : line(el("b", { text: "Balanced." }), " The soda matches the acid."),
      line(pub.lift_powder_equiv_per_100g_flour === null
        ? "Enter your flour weight to see its lift per 100 g flour."
        : "Its lift: " + pub.lift_powder_equiv_per_100g_flour.toFixed(1) + " g of powder's worth per 100 g flour (your target is " + level + ")."));
  } else {
    setChildren($("pubOut"), el("p", { class: "note", text: "Enter its soda to see how much is left unreacted." }));
  }
}

function load(e) {
  $("flour").value = e.flour;
  $("flourType").value = "ap";
  $("cocoa").value = e.cocoa || "";
  $("cocoaType").value = e.cocoaType || "natural cocoa";
  document.querySelectorAll("#acids input").forEach((input) => { input.value = e.acids[input.dataset.k] || ""; });
  $("rise").value = e.rise;
  $("extra").value = 0;
  $("pubSoda").value = e.pub[0] || "";
  $("pubPowder").value = e.pub[1] || "";
  update();
}

document.addEventListener("input", update);
document.addEventListener("change", update);
$("rises").addEventListener("click", (ev) => { const b = ev.target.closest("button"); if (b) { $("rise").value = RISE_LEVELS[b.dataset.r]; update(); } });
$("examples").addEventListener("click", (ev) => { const b = ev.target.closest("button"); if (b) load(EXAMPLES[Number(b.dataset.e)]); });
load(EXAMPLES[0]);
