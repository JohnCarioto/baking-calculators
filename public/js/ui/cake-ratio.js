import { $, el, setChildren, setDial, setWarnings, fillSelect, cell } from "./dom.js";
import { toNumber } from "../core/util.js";
import { CAKE_STYLES, FAT_TYPES, evaluateCakeRatio } from "../core/cake-ratio.js";

fillSelect(
  $("ckStyle"),
  Object.values(CAKE_STYLES).map((s) => ({ value: s.id, label: s.label })),
  "highratio"
);
fillSelect(
  $("ckFatType"),
  Object.values(FAT_TYPES).map((f) => ({ value: f.id, label: f.label })),
  "butter"
);

function update() {
  const r = evaluateCakeRatio({
    style: $("ckStyle").value,
    flourG: toNumber($("ckFlour").value, { min: 1, max: 1e6, fallback: 250 }),
    sugarG: toNumber($("ckSugar").value, { min: 0, max: 1e6, fallback: 0 }),
    fatG: toNumber($("ckFat").value, { min: 0, max: 1e6, fallback: 0 }),
    eggsG: toNumber($("ckEggs").value, { min: 0, max: 1e6, fallback: 0 }),
    liquidG: toNumber($("ckLiq").value, { min: 0, max: 1e6, fallback: 0 }),
    bakingPowderG: toNumber($("ckBP").value, { min: 0, max: 1e5, fallback: 0 }),
    fatType: $("ckFatType").value,
  });

  $("dScore").textContent = r.passCount + " / " + r.totalChecks;
  $("dScoreSub").textContent = r.passCount === r.totalChecks ? "Structurally balanced batter" : "Review flagged guidelines below";
  setDial($("dHyd"), r.trueHydrationPct.toFixed(0), "%");
  $("dHydSub").textContent = Math.round(r.totalFreeLiquidG) + " g total free water";
  setDial($("dSug"), r.sugarPct.toFixed(0), "%");
  $("dSugSub").textContent = "Fat: " + r.fatPct.toFixed(0) + "% \u00b7 BP: " + r.bakingPowderPct.toFixed(1) + "%";

  setChildren(
    $("ckTable").tBodies[0],
    r.checks.map((c) =>
      el(
        "tr",
        {},
        el("td", { dataset: { l: "Rule" } }, el("b", { text: c.name })),
        cell("Measured value", c.val),
        el("td", { dataset: { l: "Status" } }, el("span", { class: "pill " + (c.ok ? "ok" : "warn"), text: c.ok ? "PASS" : "FLAG" })),
        cell("Assessment", c.msg)
      )
    )
  );

  setWarnings($("warn"), r.warnings);
}

["ckStyle", "ckFlour", "ckSugar", "ckFat", "ckEggs", "ckLiq", "ckBP", "ckFatType"].forEach((id) => {
  $(id).addEventListener("input", update);
  $(id).addEventListener("change", update);
});
update();
