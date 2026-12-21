import { $, el, setChildren, setDial, setWarnings, setPressed, fillSelect, cell } from "./dom.js";
import { toNumber, fmtMass } from "../core/util.js";
import { approxSpoon, GRAMS_PER_TSP } from "../core/spoon.js";
import {
  EXAMPLE_FORMULAS, TAGS, baseFlour, netDoughMass, validateFormula,
  scaleFormula, scaleForFlour, scaleForYield, formulaToText,
} from "../core/scaler.js";

const TAG_LABELS = { "": "Dough", browned_butter: "Pre-brown butter", finish: "Finish", optional: "Optional" };
const KIND_OPTIONS = [["", "Weigh only"], ...Object.keys(GRAMS_PER_TSP).map((k) => [k, k])];

let formula = structuredClone(EXAMPLE_FORMULAS[0]);
let scale = 1;
let unitG = formula.unitG;

fillSelect($("formulaSel"), EXAMPLE_FORMULAS.map((f, i) => ({ value: i, label: f.name })), 0);

const chips = [...document.querySelectorAll("#multChips button")];

function badge(tag) {
  if (tag === "finish") return el("span", { class: "badge", text: "Finish" });
  if (tag === "optional") return el("span", { class: "badge", text: "Optional" });
  if (tag === "browned_butter") return el("span", { class: "badge", text: "Pre-brown" });
  return null;
}

function currentFlourBase() {
  return baseFlour(formula);
}

/** Write the numbers the active input is not controlling back into the other inputs. */
function syncInputs(skip) {
  const base = currentFlourBase();
  const net = netDoughMass(formula);
  if (!(base > 0) || !(net > 0)) return;
  if (skip !== "baseFlour") $("baseFlour").value = String(Math.round(base * scale * 10) / 10);
  if (skip !== "targetYield") $("targetYield").value = String(Math.round((net * scale) / unitG));
  if (skip !== "unitMass") $("unitMass").value = String(unitG);
  setPressed(chips, (b) => Math.abs(parseFloat(b.dataset.m) - scale) < 0.01);
}

function render() {
  $("rTitle").textContent = formula.name || "Formula";
  $("dOven").textContent = formula.oven || "-";
  $("dTime").textContent = formula.time || "";
  const problems = validateFormula(formula);
  $("formError").textContent = problems.join(" ");
  if (problems.length) {
    setChildren($("ingTable").tBodies[0]);
    setDial($("dDough"), "-");
    setDial($("dYield"), "-");
    $("dFinish").textContent = "";
    $("dUnit").textContent = "";
    $("sysNote").textContent = "";
    setWarnings($("warn"), []);
    return;
  }
  const r = scaleFormula(formula, scale, unitG);
  const rows = r.rows.map((row) => {
    const name = el("td", { dataset: { l: "Ingredient" } }, el("b", { text: row.name }), badge(row.tag));
    return el("tr", { class: row.extra ? "finish-row" : "" }, name,
      cell("Scaled mass (g)", fmtMass(row.grams) + " g", "num"),
      cell("Baker's %", row.pct.toFixed(1) + "%", "num"),
      cell("Spoon guide", approxSpoon(row.grams, row.kind)),
      cell("Role", row.role));
  });
  const doughRows = rows.filter((_, i) => !r.rows[i].extra);
  const extraRows = rows.filter((_, i) => r.rows[i].extra);
  const lossNote = r.evapLoss > 0.5 ? "Net after about " + Math.round(r.evapLoss) + " g of browned-butter steam loss" : "Used for the portion yield";
  const sub1 = el("tr", { class: "sub-row" },
    cell("Ingredient", "Net dough / batter subtotal"), cell("Scaled mass (g)", Math.round(r.netDough) + " g", "num"),
    cell("Baker's %", r.doughPct.toFixed(1) + "%", "num"), cell("Notes", lossNote), el("td"));
  const out = [...doughRows, sub1, ...extraRows];
  if (extraRows.length) {
    out.push(el("tr", { class: "sub-row" },
      cell("Ingredient", "Total batch (with finishes and optional)"), cell("Scaled mass (g)", Math.round(r.totalBatch) + " g", "num"),
      cell("Baker's %", ((r.totalBatch / r.flourG) * 100).toFixed(1) + "%", "num"),
      cell("Notes", "Finishes and optional: " + Math.round(r.finishTotal) + " g"), el("td")));
  }
  setChildren($("ingTable").tBodies[0], out);

  setDial($("dDough"), Math.round(r.netDough), " g");
  $("dFinish").textContent = r.finishTotal > 0
    ? "+ " + Math.round(r.finishTotal) + " g finishes/optional (" + scale.toFixed(2) + "\u00d7)"
    : r.doughPct.toFixed(1) + "% net baker's % (" + scale.toFixed(2) + "\u00d7)";
  setDial($("dYield"), r.yieldUnits.toFixed(1), " portions");
  $("dUnit").textContent = "at " + unitG + " g dough per portion";
  $("sysNote").textContent = "Base flour as written: " + Math.round(currentFlourBase() * 10) / 10 + " g. Yield as written: " + (netDoughMass(formula) / unitG).toFixed(1) + " portions.";
  setWarnings($("warn"), r.warnings);
}

function renderEditor() {
  $("fName").value = formula.name;
  $("fOven").value = formula.oven || "";
  $("fTime").value = formula.time || "";
  const rows = formula.items.map((it, i) => {
    const tag = el("select", { "aria-label": "Type" });
    fillSelect(tag, TAGS.map((t) => ({ value: t, label: TAG_LABELS[t] })), it.tag || "");
    const kind = el("select", { "aria-label": "Spoon guide" });
    fillSelect(kind, KIND_OPTIONS.map(([v, l]) => ({ value: v, label: l })), it.kind || "");
    return el("tr", { dataset: { i } },
      el("td", {}, el("input", { type: "text", "data-f": "name", "aria-label": "Ingredient", maxlength: 80, value: it.name })),
      el("td", {}, el("input", { type: "number", "data-f": "grams", "aria-label": "Grams", min: 0, step: "any", inputmode: "decimal", value: it.grams })),
      el("td", {}, el("input", { type: "checkbox", "data-f": "flour", "aria-label": "Is flour", checked: it.flour ? true : false })),
      el("td", {}, withData(tag, "tag")),
      el("td", {}, withData(kind, "kind")),
      el("td", {}, el("input", { type: "text", "data-f": "role", "aria-label": "Note", maxlength: 80, value: it.role || "" })),
      el("td", {}, el("button", { type: "button", class: "iconbtn", "data-remove": i, "aria-label": "Remove " + (it.name || "ingredient"), text: "\u00d7" })));
  });
  setChildren($("editTable").tBodies[0], rows);
}

function withData(node, field) {
  node.setAttribute("data-f", field);
  return node;
}

function loadFormula(f) {
  formula = structuredClone(f);
  scale = 1;
  unitG = f.unitG || 40;
  renderEditor();
  syncInputs();
  render();
}

$("formulaSel").addEventListener("change", (e) => loadFormula(EXAMPLE_FORMULAS[Number(e.target.value)]));

$("baseFlour").addEventListener("input", () => {
  const base = currentFlourBase();
  if (!(base > 0)) return;
  scale = scaleForFlour(formula, toNumber($("baseFlour").value, { min: 1, max: 1e7, fallback: base * scale }));
  syncInputs("baseFlour");
  render();
});
$("targetYield").addEventListener("input", () => {
  if (!(netDoughMass(formula) > 0)) return;
  const y = toNumber($("targetYield").value, { min: 1, max: 1e6, fallback: 1 });
  scale = scaleForYield(formula, y, unitG);
  syncInputs("targetYield");
  render();
});
$("unitMass").addEventListener("input", () => {
  unitG = toNumber($("unitMass").value, { min: 1, max: 1e5, fallback: unitG });
  syncInputs("unitMass");
  render();
});
$("multChips").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  scale = parseFloat(b.dataset.m);
  syncInputs();
  render();
});
$("copyBtn").addEventListener("click", async () => {
  const btn = $("copyBtn");
  let label = "Copied!";
  if (validateFormula(formula).length) label = "Fix the formula first";
  else {
    try {
      await navigator.clipboard.writeText(formulaToText(formula, scale));
    } catch {
      label = "Copy failed";
    }
  }
  btn.textContent = label;
  setTimeout(() => { btn.textContent = "Copy scaled formula"; }, 1500);
});

// Formula editor
function readRow(tr) {
  const item = formula.items[Number(tr.dataset.i)];
  for (const input of tr.querySelectorAll("[data-f]")) {
    const f = input.dataset.f;
    if (f === "grams") item.grams = toNumber(input.value, { min: 0, max: 1e7, fallback: 0 });
    else if (f === "flour") item.flour = input.checked;
    else if (f === "kind") item.kind = input.value || null;
    else item[f] = input.value;
  }
}
$("editTable").addEventListener("input", (e) => { const tr = e.target.closest("tr[data-i]"); if (tr) { readRow(tr); syncInputs(); render(); } });
$("editTable").addEventListener("change", (e) => { const tr = e.target.closest("tr[data-i]"); if (tr) { readRow(tr); syncInputs(); render(); } });
$("editTable").addEventListener("click", (e) => {
  const b = e.target.closest("button[data-remove]");
  if (!b) return;
  formula.items.splice(Number(b.dataset.remove), 1);
  renderEditor(); syncInputs(); render();
});
$("addRow").addEventListener("click", () => {
  formula.items.push({ name: "New ingredient", grams: 0, kind: null, role: "", tag: "" });
  renderEditor(); syncInputs(); render();
});
$("fName").addEventListener("input", (e) => { formula.name = e.target.value; render(); });
$("fOven").addEventListener("input", (e) => { formula.oven = e.target.value; render(); });
$("fTime").addEventListener("input", (e) => { formula.time = e.target.value; render(); });

loadFormula(EXAMPLE_FORMULAS[0]);
