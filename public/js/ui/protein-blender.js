import { $, el, setChildren, setDial, setWarnings, setPressed, fillSelect, cell } from "./dom.js";
import { toNumber } from "../core/util.js";
import { FLOURS, PROTEIN_PRESETS, blendFlour } from "../core/protein-blender.js";

const flourOptions = FLOURS.map((f) => ({ value: f.id, label: f.name }));
fillSelect($("fpLow"), flourOptions, "standard-ap");
fillSelect($("fpHigh"), flourOptions, "bread");

setChildren(
  $("fpPresets"),
  PROTEIN_PRESETS.map((p) =>
    el("button", {
      type: "button",
      dataset: { p: p.id },
      "aria-pressed": p.id === "chewy-cookie" ? "true" : "false",
      text: p.label,
    })
  )
);

function update() {
  const massRaw = $("fpMass").value;
  const targetRaw = $("fpTarget").value;
  const totalMassG = massRaw.trim() === "" ? NaN : toNumber(massRaw, { min: -1e6, max: 1e6, fallback: NaN });
  const targetProteinPct = targetRaw.trim() === "" ? NaN : toNumber(targetRaw, { min: -100, max: 200, fallback: NaN });

  const r = blendFlour({
    totalMassG,
    targetProteinPct,
    lowId: $("fpLow").value,
    highId: $("fpHigh").value,
  });

  setWarnings($("warn"), r.warnings);

  if (!r.ok) {
    $("dLow").textContent = "-";
    $("dLowSub").textContent = r.low.shortName;
    $("dHigh").textContent = "-";
    $("dHighSub").textContent = r.high.shortName;
    $("dTarget").textContent = "-";
    $("dTargetSub").textContent = "Adjust inputs to solve blend";
    setChildren($("fpTable").tBodies[0]);
    $("fpNote").textContent = "";
    return;
  }

  setDial($("dLow"), r.lowMassG.toFixed(1), " g");
  $("dLowSub").textContent = r.lowPct.toFixed(1) + "% \u00b7 " + r.low.shortName;
  setDial($("dHigh"), r.highMassG.toFixed(1), " g");
  $("dHighSub").textContent = r.highPct.toFixed(1) + "% \u00b7 " + r.high.shortName;
  setDial($("dTarget"), r.targetProteinPct.toFixed(1), "%");
  $("dTargetSub").textContent = "Total blend: " + r.totalMassG.toFixed(0) + " g";

  setChildren(
    $("fpTable").tBodies[0],
    [
      el(
        "tr",
        {},
        el("td", { dataset: { l: "Component" } }, el("b", { text: r.low.name })),
        cell("Protein %", r.low.proteinPct.toFixed(1) + "%", "num"),
        cell("Baker's %", r.lowPct.toFixed(1) + "%", "num"),
        el("td", { class: "num", dataset: { l: "Weigh (g)" } }, el("b", { text: r.lowMassG.toFixed(1) + " g" }))
      ),
      el(
        "tr",
        {},
        el("td", { dataset: { l: "Component" } }, el("b", { text: r.high.name })),
        cell("Protein %", r.high.proteinPct.toFixed(1) + "%", "num"),
        cell("Baker's %", r.highPct.toFixed(1) + "%", "num"),
        el("td", { class: "num", dataset: { l: "Weigh (g)" } }, el("b", { text: r.highMassG.toFixed(1) + " g" }))
      ),
      el(
        "tr",
        { class: "sub-row" },
        cell("Component", "Total flour system"),
        cell("Protein %", r.targetProteinPct.toFixed(1) + "%", "num"),
        cell("Baker's %", "100.0%", "num"),
        cell("Weigh (g)", r.totalMassG.toFixed(0) + " g", "num")
      ),
    ]
  );

  $("fpNote").textContent = r.note;
}

$("fpPresets").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  const preset = PROTEIN_PRESETS.find((p) => p.id === b.dataset.p);
  if (!preset) return;
  setPressed([...document.querySelectorAll("#fpPresets button")], (x) => x === b);
  $("fpTarget").value = String(preset.targetPct);
  $("fpLow").value = preset.lowId;
  $("fpHigh").value = preset.highId;
  update();
});

["fpMass", "fpTarget", "fpLow", "fpHigh"].forEach((id) => {
  $(id).addEventListener("input", update);
  $(id).addEventListener("change", update);
});
update();
