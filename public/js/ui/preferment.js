import { $, el, setChildren, setDial, setWarnings, setPressed, cell } from "./dom.js";
import { toNumber } from "../core/util.js";
import { PREFERMENT_PRESETS, calculatePreferment } from "../core/preferment.js";

setChildren(
  $("pfPresets"),
  PREFERMENT_PRESETS.map((p, i) =>
    el("button", {
      type: "button",
      dataset: { id: p.id },
      "aria-pressed": i === 0 ? "true" : "false",
      text: p.label,
    })
  )
);

function update() {
  const r = calculatePreferment({
    totalFlourG: toNumber($("pfFlour").value, { min: 1, max: 1e6, fallback: 1000 }),
    overallHydrationPct: toNumber($("pfHyd").value, { min: 0, max: 500, fallback: 72 }),
    saltPct: toNumber($("pfSalt").value, { min: 0, max: 50, fallback: 2 }),
    yeastPct: toNumber($("pfYeast").value, { min: 0, max: 20, fallback: 0 }),
    prefermentFlourPct: toNumber($("pfShare").value, { min: 0, max: 500, fallback: 20 }),
    prefermentHydrationPct: toNumber($("pfPrefHyd").value, { min: 0, max: 500, fallback: 100 }),
  });

  setDial($("dDough"), Math.round(r.totalDoughG), " g");
  $("dDoughSub").textContent = "Overall: 100% F \u00b7 " + r.overallHydrationPct + "% W \u00b7 " + r.saltPct + "% salt";
  setDial($("dPref"), Math.round(r.prefermentTotalG), " g");
  $("dPrefSub").textContent = r.prefermentFlourPct + "% flour share at " + r.prefermentHydrationPct + "% hydration";
  setDial($("dFinalW"), Math.round(r.remainingWaterG), " g");
  $("dFinalWSub").textContent = r.waterExceeded
    ? "Warning: preferment exceeds target water"
    : r.flourExceeded
      ? "Warning: preferment exceeds total flour"
      : "Add with " + Math.round(r.remainingFlourG) + " g remaining flour";

  setChildren(
    $("pfStage1").tBodies[0],
    [
      el("tr", {}, el("td", { dataset: { l: "Ingredient" } }, el("b", { text: "Preferment flour" })), el("td", { class: "num", dataset: { l: "Mass (g)" } }, el("b", { text: r.prefermentFlourG.toFixed(0) + " g" }))),
      el("tr", {}, el("td", { dataset: { l: "Ingredient" } }, el("b", { text: "Preferment water" })), el("td", { class: "num", dataset: { l: "Mass (g)" } }, el("b", { text: r.prefermentWaterG.toFixed(0) + " g" }))),
      el("tr", {}, cell("Ingredient", "Seed starter (at 20% of pref flour)"), cell("Mass (g)", r.seedStarterG.toFixed(0) + " g (or 0.2% instant yeast)", "num")),
      el("tr", { class: "sub-row" }, cell("Ingredient", "Total preferment yield"), cell("Mass (g)", r.prefermentTotalG.toFixed(0) + " g", "num")),
    ]
  );

  const stage2Rows = [
    el("tr", {}, el("td", { dataset: { l: "Ingredient" } }, el("b", { text: "Remaining flour" })), el("td", { class: "num", dataset: { l: "Mass (g)" } }, el("b", { text: r.remainingFlourG.toFixed(0) + " g" }))),
    el("tr", {}, el("td", { dataset: { l: "Ingredient" } }, el("b", { text: "Remaining water" })), el("td", { class: "num", dataset: { l: "Mass (g)" } }, el("b", { text: r.remainingWaterG.toFixed(0) + " g" }))),
    el("tr", {}, el("td", { dataset: { l: "Ingredient" } }, el("b", { text: "Ripe preferment (Stage 1)" })), el("td", { class: "num", dataset: { l: "Mass (g)" } }, el("b", { text: r.prefermentTotalG.toFixed(0) + " g" }))),
    el("tr", {}, el("td", { dataset: { l: "Ingredient" } }, el("b", { text: "Fine sea salt (" + r.saltPct + "%)" })), el("td", { class: "num", dataset: { l: "Mass (g)" } }, el("b", { text: r.totalSaltG.toFixed(1) + " g" }))),
  ];
  if (r.totalYeastG > 0) {
    stage2Rows.push(
      el("tr", {}, el("td", { dataset: { l: "Ingredient" } }, el("b", { text: "Instant yeast (" + r.yeastPct + "%)" })), el("td", { class: "num", dataset: { l: "Mass (g)" } }, el("b", { text: r.totalYeastG.toFixed(1) + " g" })))
    );
  }
  stage2Rows.push(
    el("tr", { class: "sub-row" }, cell("Ingredient", "Total final dough"), cell("Mass (g)", r.totalDoughG.toFixed(0) + " g", "num"))
  );
  setChildren($("pfStage2").tBodies[0], stage2Rows);

  setWarnings($("warn"), r.warnings);
}

$("pfPresets").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  const preset = PREFERMENT_PRESETS.find((p) => p.id === b.dataset.id);
  if (!preset) return;
  setPressed([...document.querySelectorAll("#pfPresets button")], (x) => x === b);
  $("pfPrefHyd").value = String(preset.prefermentHydrationPct);
  $("pfShare").value = String(preset.prefermentFlourPct);
  update();
});

["pfFlour", "pfHyd", "pfSalt", "pfYeast", "pfShare", "pfPrefHyd"].forEach((id) => {
  $(id).addEventListener("input", update);
  $(id).addEventListener("change", update);
});
update();
