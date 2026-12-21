import { $, el, setChildren, setDial, setWarnings, setPressed, fillSelect } from "./dom.js";
import { toNumber } from "../core/util.js";
import {
  BUTTER_TYPES, PHASES, RESTORE_PRESETS, SWAP_FATS, FLOUR_PROFILES, OVEN_TEMPS, CHILL_TIMES,
  butterBalance, predictTexture,
} from "../core/fat-phase.js";

const state = { phase: "brown", restoreFrac: RESTORE_PRESETS[0].frac, swapMode: "fatEq" };

fillSelect($("butterType"), BUTTER_TYPES.map((b) => ({ value: b.id, label: b.label })), "us");
fillSelect($("swapType"), SWAP_FATS.map((f) => ({ value: f.id, label: f.label })), "none");
fillSelect($("ovenF"), OVEN_TEMPS, 375);
fillSelect($("chillM"), CHILL_TIMES, 60);
fillSelect($("flourMix"), FLOUR_PROFILES.map((f) => ({ value: f.id, label: f.label })), "hybrid");
setChildren($("phaseChips"), Object.entries(PHASES).map(([id, p]) =>
  el("button", { type: "button", "data-p": id, "aria-pressed": id === state.phase ? "true" : "false", text: p.label })));
setChildren($("restoreChips"), RESTORE_PRESETS.map((r, i) =>
  el("button", { type: "button", "data-r": r.id, "aria-pressed": i === 0 ? "true" : "false", text: r.label })));

const group = (id) => [...document.querySelectorAll("#" + id + " button")];

function update() {
  const swapType = $("swapType").value;
  const r = butterBalance({
    butterG: toNumber($("butterG").value, { min: 0, max: 1e5, fallback: 0 }),
    butterType: $("butterType").value,
    phase: state.phase,
    restoreFrac: state.restoreFrac,
    swapType,
    swapPct: toNumber($("swapPct").value, { min: 0, max: 100, fallback: 0 }),
    swapMode: state.swapMode,
  });
  const p = r.phase;

  setDial($("dAddWater"), Math.round(r.waterToAdd), " g");
  $("dWaterSub").textContent = r.totalWaterLost < 1.5
    ? "no water lost"
    : "\u2248 " + Math.round((r.waterToAdd / 15) * 4) / 4 + " Tbsp (of ~" + Math.round(r.totalWaterLost) + " g total lost)";
  setDial($("dPureFat"), Math.round(r.totalFat), " g");
  $("dFatDelta").textContent = Math.abs(r.extraFat) < 0.5
    ? "matches the 100% butter baseline"
    : (r.extraFat > 0 ? "+" : "") + Math.round(r.extraFat) + " g vs baseline (" + (r.extraFat > 0 ? "+" : "") + Math.round(r.extraFatPct) + "%)";
  $("dCool").textContent = p.cool;
  $("dChill").textContent = "Recommended chill: " + p.chill;
  $("phaseDesc").textContent = p.desc;
  $("restoreNote").textContent = "Restoring " + Math.round(r.restoreFrac * 100) + "% of the lost water (" + Math.round(r.waterToAdd) + " g). A full restore is " + Math.round(r.totalWaterLost) + " g.";

  if (r.swapPct > 0) {
    $("swapOut").replaceChildren(
      el("b", { text: "Use: " }),
      Math.round(r.keptG) + " g butter + " + Math.round(r.secondaryG) + " g " + SWAP_FATS.find((f) => f.id === swapType).label.split(" (")[0].toLowerCase()
        + (r.waterToAdd >= 2 ? " + " + Math.round(r.waterToAdd) + " g water or milk. " : ". "),
      el("i", { text: state.swapMode === "mass1to1" ? "(A 1:1 swap adds " + Math.round(r.extraFat) + " g of pure fat versus the butter baseline.)" : "(Exactly the same pure-fat mass as 100% butter.)" }));
  } else {
    $("swapOut").textContent = "Using 100% butter (" + Math.round(r.baselineFat) + " g of pure butterfat).";
  }
  setWarnings($("warn"), r.warnings);

  const brownPct = toNumber($("brownPct").value, { min: 0, max: 100, fallback: 60 });
  $("brownLbl").textContent = brownPct + "%";
  const t = predictTexture({
    phase: state.phase, brownSugarPct: brownPct, ovenF: Number($("ovenF").value), chillMin: Number($("chillM").value),
    flour: $("flourMix").value, extraFat: r.extraFat, restoreFrac: state.restoreFrac, swapType, swapPct: r.swapPct,
  });
  for (const [k, id] of [["spread", "Spread"], ["chew", "Chew"], ["crisp", "Crisp"], ["brown", "Brown"]]) {
    $("m" + id).textContent = t[k] + "%";
    $("b" + id).style.width = t[k] + "%";
  }
  $("verdict").replaceChildren(el("b", { text: "Predicted cookie profile: " }), t.profile);
}

$("phaseChips").addEventListener("click", (e) => {
  const b = e.target.closest("button"); if (!b) return;
  state.phase = b.dataset.p;
  setPressed(group("phaseChips"), (x) => x === b);
  update();
});
$("restoreChips").addEventListener("click", (e) => {
  const b = e.target.closest("button"); if (!b) return;
  state.restoreFrac = RESTORE_PRESETS.find((r) => r.id === b.dataset.r).frac;
  setPressed(group("restoreChips"), (x) => x === b);
  update();
});
$("swapModeChips").addEventListener("click", (e) => {
  const b = e.target.closest("button"); if (!b) return;
  state.swapMode = b.dataset.m;
  setPressed(group("swapModeChips"), (x) => x === b);
  update();
});
document.addEventListener("input", update);
document.addEventListener("change", update);
update();
