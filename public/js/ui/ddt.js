import { $, el, setChildren, setDial, setWarnings, setPressed } from "./dom.js";
import { toNumber } from "../core/util.js";
import { DEFAULT_INPUTS, calculateDdt, convertDdtInputs } from "../core/ddt.js";

let unit = "F";

function readInputs() {
  const def = DEFAULT_INPUTS[unit];
  return {
    unit,
    ddt: toNumber($("ddtTarget").value, { min: -200, max: 300, fallback: def.ddt }),
    room: toNumber($("ddtRoom").value, { min: -200, max: 300, fallback: def.room }),
    flour: toNumber($("ddtFlour").value, { min: -200, max: 300, fallback: def.flour }),
    friction: toNumber($("ddtFric").value, { min: 0, max: 200, fallback: def.friction }),
    usePreferment: $("ddtUsePref").value === "1",
    preferment: toNumber($("ddtPref").value, { min: -200, max: 300, fallback: def.preferment }),
    waterG: toNumber($("iceWaterG").value, { min: 1, max: 1e6, fallback: def.waterG }),
    tap: toNumber($("iceTapT").value, { min: -200, max: 300, fallback: def.tap }),
  };
}

function update() {
  const usePref = $("ddtUsePref").value === "1";
  $("ddtPref").disabled = !usePref;
  $("prefWrap").classList.toggle("muted-field", !usePref);
  $("fricHint").textContent = unit === "F"
    ? "Hand mix: 2\u20135\u00b0F \u00b7 Stand low: 12\u201318\u00b0F \u00b7 High: 22\u201328\u00b0F"
    : "Hand mix: 1\u20133\u00b0C \u00b7 Stand low: 7\u201310\u00b0C \u00b7 High: 12\u201316\u00b0C";

  const r = calculateDdt(readInputs());
  const altTemp = unit === "F" ? r.requiredWaterC.toFixed(1) + "\u00b0C" : r.requiredWaterF.toFixed(1) + "\u00b0F";

  setDial($("dWater"), r.requiredWater.toFixed(1), "\u00b0" + unit);
  $("dWaterSub").textContent = altTemp + " \u00b7 " + r.statusText;
  setDial($("dFactor"), String(r.factor), "\u00d7");
  $("dFactorSub").textContent = r.usePreferment ? "4-factor (with preferment)" : "3-factor (straight dough)";

  const iceOut = $("iceOut");
  if (r.iceStatus === "use_ice") {
    const iceRounded = Math.round(r.iceG);
    const tapRounded = Math.round(r.tapWaterG);
    $("dIce").textContent = iceRounded + " g ice";
    $("dIceSub").textContent = "+ " + tapRounded + " g tap water (" + Math.round(r.waterG) + " g total)";
    setChildren(
      iceOut,
      el("span", { class: "pill warn", text: "Use ice-water blend" }),
      " Weigh ",
      el("b", { text: iceRounded + " g ice" }),
      " + ",
      el("b", { text: tapRounded + " g tap water" }),
      " (total " + Math.round(r.waterG) + " g) to hit " + r.requiredWater.toFixed(1) + "\u00b0" + unit + "."
    );
  } else if (r.iceStatus === "below_freezing") {
    $("dIce").textContent = "Below freezing";
    $("dIceSub").textContent = "Pre-chill flour or cut friction";
    setChildren(
      iceOut,
      el("span", { class: "pill err", text: "Below freezing (" + r.requiredWater.toFixed(1) + "\u00b0" + unit + ")" }),
      " Pre-chill flour in the fridge/freezer or reduce mixer speed to lower friction."
    );
  } else if (r.iceStatus === "above_boiling") {
    $("dIce").textContent = "Above boiling";
    $("dIceSub").textContent = "Impossible water temperature";
    setChildren(
      iceOut,
      el("span", { class: "pill err", text: "Above boiling (" + r.requiredWater.toFixed(1) + "\u00b0" + unit + ")" }),
      " Required water temperature exceeds boiling; warm the flour or kitchen, or lower the target DDT."
    );
  } else if (r.iceStatus === "tap_freezing" || r.iceStatus === "tap_boiling") {
    $("dIce").textContent = "Check tap";
    $("dIceSub").textContent = "Tap temperature out of liquid range";
    setChildren(
      iceOut,
      el("span", { class: "pill err", text: "Check tap temperature" }),
      " Enter a liquid cold tap water temperature between freezing (0\u00b0C / 32\u00b0F) and boiling (100\u00b0C / 212\u00b0F)."
    );
  } else {
    $("dIce").textContent = "No ice";
    $("dIceSub").textContent = "Warmer than cold tap water";
    setChildren(
      iceOut,
      el("span", { class: "pill ok", text: "No ice needed" }),
      " Required water (" + r.requiredWater.toFixed(1) + "\u00b0" + unit + ") is at or warmer than your cold tap (" + r.tap.toFixed(1) + "\u00b0" + unit + ")."
    );
  }

  setWarnings($("warn"), r.warnings);
}

$("ddtUnit").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b || b.dataset.u === unit) return;
  const next = b.dataset.u;
  const converted = convertDdtInputs(readInputs(), unit, next);
  unit = next;
  setPressed([...document.querySelectorAll("#ddtUnit button")], (x) => x === b);
  $("ddtTarget").value = String(converted.ddt);
  $("ddtRoom").value = String(converted.room);
  $("ddtFlour").value = String(converted.flour);
  $("ddtFric").value = String(converted.friction);
  $("ddtPref").value = String(converted.preferment);
  $("iceTapT").value = String(converted.tap);
  update();
});

["ddtTarget", "ddtRoom", "ddtFlour", "ddtFric", "ddtUsePref", "ddtPref", "iceWaterG", "iceTapT"].forEach((id) => {
  $(id).addEventListener("input", update);
  $(id).addEventListener("change", update);
});
update();
