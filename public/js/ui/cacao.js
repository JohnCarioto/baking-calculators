import { $, el, setChildren, setDial, setWarnings, setPressed, cell } from "./dom.js";
import { toNumber } from "../core/util.js";
import { CACAO_PRESETS, MIN_CACAO_PCT, MAX_CACAO_PCT, rebalanceCacao } from "../core/cacao.js";

setChildren(
  $("chPresets"),
  CACAO_PRESETS.map((p, i) =>
    el("button", {
      type: "button",
      dataset: { id: p.id },
      "aria-pressed": i === 0 ? "true" : "false",
      text: p.label,
    })
  )
);

function update() {
  const massG = toNumber($("chMass").value, { min: 1, max: 1e6, fallback: 200 });
  const fromPct = toNumber($("chFrom").value, { min: MIN_CACAO_PCT, max: MAX_CACAO_PCT, fallback: 60 });
  const toPct = toNumber($("chTo").value, { min: MIN_CACAO_PCT, max: MAX_CACAO_PCT, fallback: 85 });

  const r = rebalanceCacao({ massG, fromPct, toPct });
  const fromRounded = Math.round(r.fromPct);
  const toRounded = Math.round(r.toPct);

  $("kUse").textContent = "Use " + toRounded + "% chocolate";
  setDial($("dUse"), r.newChocolateG.toFixed(0), " g");
  $("dUseSub").textContent = "Matches " + r.targetCacaoG.toFixed(0) + " g pure cacao mass";

  const sugSign = r.sugarDeltaG >= 0 ? "+" : "";
  setDial($("dSug"), sugSign + r.sugarDeltaG.toFixed(0), " g");
  $("dSugSub").textContent = r.sugarDeltaG >= 0 ? "Add granulated or brown sugar" : "Reduce recipe sugar";

  setDial($("dFat"), "0", " g");
  $("dFatSub").textContent = "Cocoa butter locked at " + r.cocoaButterG.toFixed(0) + " g";

  $("thOrig").textContent = "Original (" + fromRounded + "%)";
  $("thNew").textContent = "Rebalanced (" + toRounded + "%)";

  const chocDeltaText = (r.chocolateDeltaG > 0 ? "+" : "") + r.chocolateDeltaG.toFixed(0) + " g";
  const sugActionText = r.sugarDeltaG >= 0
    ? "Add +" + r.sugarDeltaG.toFixed(0) + " g sugar"
    : "Cut " + Math.abs(r.sugarDeltaG).toFixed(0) + " g recipe sugar";

  setChildren(
    $("chTable").tBodies[0],
    [
      el(
        "tr",
        {},
        el("td", { dataset: { l: "Component" } }, el("b", { text: "Chocolate" })),
        cell("Original", r.massG.toFixed(0) + " g", "num"),
        el("td", { class: "num", dataset: { l: "Rebalanced" } }, el("b", { text: r.newChocolateG.toFixed(0) + " g" })),
        cell("Action", chocDeltaText, "num")
      ),
      el(
        "tr",
        {},
        el("td", { dataset: { l: "Component" } }, el("b", { text: "Pure cacao mass" }), " (53% fat / 47% solids)"),
        cell("Original", r.targetCacaoG.toFixed(1) + " g", "num"),
        cell("Rebalanced", (r.newChocolateG * (r.toPct / 100)).toFixed(1) + " g", "num"),
        el("td", { class: "num", dataset: { l: "Action" } }, el("span", { class: "pill ok", text: "Exact match" }))
      ),
      el(
        "tr",
        {},
        el("td", { dataset: { l: "Component" } }, el("b", { text: "Sugar from chocolate" })),
        cell("Original", r.targetSugarG.toFixed(1) + " g", "num"),
        cell("Rebalanced", r.newSugarInChocG.toFixed(1) + " g", "num"),
        el("td", { class: "num", dataset: { l: "Action" } }, el("b", { text: sugActionText }))
      ),
    ]
  );

  $("chNote").textContent = r.note;
  setWarnings($("warn"), r.warnings);
}

$("chPresets").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  const preset = CACAO_PRESETS.find((p) => p.id === b.dataset.id);
  if (!preset) return;
  $("chFrom").value = String(preset.fromPct);
  $("chTo").value = String(preset.toPct);
  setPressed([...document.querySelectorAll("#chPresets button")], (x) => x === b);
  update();
});

["chMass", "chFrom", "chTo"].forEach((id) => {
  $(id).addEventListener("input", update);
  $(id).addEventListener("change", update);
});
update();
