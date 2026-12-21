import { $, el, setChildren, setDial, setWarnings, setPressed, cell } from "./dom.js";
import { toNumber } from "../core/util.js";
import {
  EXAMPLE_NUTRITION_FORMULAS,
  INGREDIENTS,
  computeNutrition,
  nutritionSummaryText,
} from "../core/nutrition.js";

let activeRecipe = EXAMPLE_NUTRITION_FORMULAS[1]; // Creamed chocolate chip cookies
let activeItems = [];
let mult = 1;
let viewMode = "serving";

function initSelectors() {
  const sel = $("recipeSel");
  const builtInGroup = el("optgroup", { label: "Built-in Example Formulas" });
  EXAMPLE_NUTRITION_FORMULAS.forEach((r, idx) => {
    builtInGroup.append(el("option", { value: String(idx), text: r.name }));
  });
  const customGroup = el("optgroup", { label: "Custom Sandbox" });
  customGroup.append(el("option", { value: "custom", text: "Custom Formula (Build from Scratch)" }));
  setChildren(sel, builtInGroup, customGroup);
  sel.value = "1";

  const addSel = $("addIngSel");
  const byCategory = new Map();
  Object.entries(INGREDIENTS)
    .sort((a, b) => a[1].name.localeCompare(b[1].name))
    .forEach(([key, d]) => {
      if (!byCategory.has(d.category)) {
        byCategory.set(d.category, el("optgroup", { label: d.category }));
      }
      byCategory.get(d.category).append(
        el("option", { value: key, text: d.name + " (" + d.kcal + " kcal/100g)" })
      );
    });
  setChildren(addSel, [...byCategory.values()]);

  $("dbSummary").textContent = "Ingredient nutrition reference table (" + Object.keys(INGREDIENTS).length + " ingredients \u00b7 per 100 g)";
}

function loadRecipe(val) {
  if (val === "custom") {
    activeRecipe = { id: "custom", name: "Custom Formula", servings: 12, unit: "serving", items: [] };
    activeItems = [];
  } else {
    activeRecipe = EXAMPLE_NUTRITION_FORMULAS[Number(val)] || EXAMPLE_NUTRITION_FORMULAS[0];
    activeItems = activeRecipe.items.map((it) => ({ key: it.key, grams: it.grams, tag: it.tag }));
  }
  mult = 1;
  setPressed([...document.querySelectorAll("#multChips button")], (b) => b.dataset.m === "1");
  $("servInput").value = String(activeRecipe.servings);
  $("unitLbl").textContent = activeRecipe.unit + (activeRecipe.servings === 1 ? "" : "s");
  $("rTitle").textContent = activeRecipe.name;
  render();
}

function currentOptions() {
  const servings = toNumber($("servInput").value, { min: 1, max: 1e5, fallback: 1 });
  return {
    multiplier: mult,
    servings,
    viewMode,
    includeFinish: $("chkFinish").checked,
    includeOptional: $("chkOpt").checked,
  };
}

function render(keepRows = false) {
  const opts = currentOptions();
  const res = computeNutrition(activeItems, opts);
  const d = res.display;
  const dv = res.dailyValues;
  const mc = res.macroCalories;
  const t = res.totals;
  const servings = res.servings;
  const unitPlural = activeRecipe.unit + (servings === 1 ? "" : "s");
  $("unitLbl").textContent = unitPlural;

  const modeLabel = viewMode === "serving" ? "Serving" : viewMode === "100g" ? "100 g" : "Batch";
  $("kCal").textContent = "Calories / " + modeLabel.toLowerCase();
  setDial($("dCal"), Math.round(d.kcal), " kcal");
  $("dCalSub").textContent = Math.round(t.kcal).toLocaleString("en-US") + " kcal whole batch (" + servings + " " + unitPlural + ")";

  setDial($("dMacro"), d.fat.toFixed(1) + " \u00b7 " + d.carb.toFixed(1) + " \u00b7 " + d.prot.toFixed(1), " g");
  $("mbFat").style.width = mc.fatPct + "%";
  $("mbCarb").style.width = mc.carbPct + "%";
  $("mbProt").style.width = mc.protPct + "%";
  $("dMacroPct").textContent = "Fat " + mc.fatPct + "% \u00b7 Carb " + mc.carbPct + "% \u00b7 Prot " + mc.protPct + "% (by kcal)";

  setDial($("dSug"), d.sug.toFixed(1), " g sug");
  $("dNa").textContent = "Added: " + d.addSug.toFixed(1) + " g (" + dv.addSug + "% DV) \u00b7 Na: " + Math.round(d.sod) + " mg (" + dv.sod + "% DV)";

  $("kMass").textContent = viewMode === "batch" ? "Net batch weight" : viewMode === "100g" ? "Reference weight" : "Serving weight";
  setDial($("dMass"), Math.round(d.weightG), " g");
  $("dMassSub").textContent = "Net batch: " + Math.round(t.netG) + " g (raw: " + Math.round(t.rawG) + " g)";

  setWarnings($("warn"), res.warnings);

  // FDA-style Nutrition Facts Panel
  $("nfServings").textContent = viewMode === "batch"
    ? "1 full batch (" + servings + " " + unitPlural + ")"
    : servings + " servings per batch";
  $("nfServLbl").textContent = viewMode === "100g" ? "Reference amount" : viewMode === "batch" ? "Batch size" : "Serving size";
  $("nfServWt").textContent = viewMode === "100g"
    ? "100 g"
    : viewMode === "batch"
      ? "Full batch (" + Math.round(t.netG) + "g)"
      : "1 " + activeRecipe.unit + " (" + Math.round(d.weightG) + "g)";
  $("nfAmtLbl").textContent = "Amount per " + modeLabel.toLowerCase();
  $("nfCal").textContent = String(Math.round(d.kcal));
  $("nfFat").textContent = d.fat.toFixed(1) + "g";
  $("nfFatDv").textContent = dv.fat + "%";
  $("nfSat").textContent = d.sat.toFixed(1) + "g";
  $("nfSatDv").textContent = dv.sat + "%";
  $("nfChol").textContent = Math.round(d.chol) + "mg";
  $("nfCholDv").textContent = dv.chol + "%";
  $("nfSod").textContent = Math.round(d.sod) + "mg";
  $("nfSodDv").textContent = dv.sod + "%";
  $("nfCarb").textContent = d.carb.toFixed(1) + "g";
  $("nfCarbDv").textContent = dv.carb + "%";
  $("nfFib").textContent = d.fib.toFixed(1) + "g";
  $("nfFibDv").textContent = dv.fib + "%";
  $("nfSug").textContent = d.sug.toFixed(1) + "g";
  $("nfAddSug").textContent = d.addSug.toFixed(1) + "g";
  $("nfAddSugDv").textContent = dv.addSug + "%";
  $("nfProt").textContent = d.prot.toFixed(1) + "g";
  $("nfProtDv").textContent = dv.prot + "%";

  // Ingredient table
  const tbody = $("ingTable").tBodies[0];
  if (!res.rows.length) {
    setChildren(
      tbody,
      el("tr", {}, el("td", { colspan: "10", class: "note", text: "No ingredients yet. Add any ingredient from the reference table below." }))
    );
    return;
  }

  const trs = res.rows.map((r, idx) => {
    const trClass = [
      !r.active ? "opt-off" : "",
      r.tag === "finish" || r.tag === "optional" ? "finish-row" : "",
    ].filter(Boolean).join(" ");

    const badgeText = r.tag === "finish" ? "Finish" : r.tag === "optional" ? "Optional" : (r.tag === "bb" || r.tag === "browned_butter") ? "Pre-Brown" : "";
    const nameTd = el("td", { dataset: { l: "Ingredient" } }, el("b", { text: r.name }));
    if (badgeText) nameTd.append(el("span", { class: "badge", text: badgeText }));

    const massInput = el("input", {
      class: "g-edit",
      type: "number",
      inputmode: "decimal",
      min: "0",
      step: "0.5",
      value: String(Number(r.scaledG.toFixed(1))),
      "aria-label": r.name + " mass in grams",
      dataset: { idx: String(idx) },
    });

    const delBtn = el("button", {
      type: "button",
      class: "iconbtn",
      "aria-label": "Remove " + r.name,
      dataset: { del: String(idx) },
      text: "\u00d7",
    });

    return el(
      "tr",
      { class: trClass || undefined },
      nameTd,
      el("td", { class: "num", dataset: { l: "Mass (g)" } }, massInput),
      cell("kcal", String(Math.round(r.kcal)), "num"),
      cell("% kcal", r.active && t.kcal > 0 ? r.pctKcal.toFixed(1) + "%" : "\u2014", "num"),
      cell("Fat", r.fat.toFixed(1), "num"),
      cell("Carb", r.carb.toFixed(1), "num"),
      cell("Sug", r.sug.toFixed(1), "num"),
      cell("Prot", r.prot.toFixed(1), "num"),
      cell("Na (mg)", String(Math.round(r.sod)), "num"),
      el("td", { class: "num" }, delBtn)
    );
  });

  trs.push(
    el(
      "tr",
      { class: "sub-row" },
      cell("Ingredient", "Active batch total (net " + Math.round(t.netG) + " g)"),
      cell("Mass (g)", Math.round(t.rawG) + " g", "num"),
      cell("kcal", String(Math.round(t.kcal)), "num"),
      cell("% kcal", t.kcal > 0 ? "100%" : "0%", "num"),
      cell("Fat", t.fat.toFixed(1), "num"),
      cell("Carb", t.carb.toFixed(1), "num"),
      cell("Sug", t.sug.toFixed(1), "num"),
      cell("Prot", t.prot.toFixed(1), "num"),
      cell("Na (mg)", String(Math.round(t.sod)), "num"),
      el("td")
    )
  );
  if (keepRows && tbody.children.length === trs.length) {
    // Editing a gram value: patch the computed cells in place so the field being typed in is never
    // replaced (replacing it would drop focus, caret position and partial text such as "12.").
    trs.forEach((fresh, i) => {
      const old = tbody.children[i];
      old.className = fresh.className;
      [...old.children].forEach((td, j) => {
        if (td.querySelector("input, button")) return;
        if (j === 0 && i < trs.length - 1) return;
        td.textContent = fresh.children[j].textContent;
      });
    });
    return;
  }
  setChildren(tbody, trs);
}

function renderDbTable(filter = "") {
  const q = filter.trim().toLowerCase();
  const tbody = $("dbTable").tBodies[0];
  const entries = Object.values(INGREDIENTS)
    .filter((v) => !q || v.name.toLowerCase().includes(q) || v.category.toLowerCase().includes(q))
    .sort((a, b) => a.category.localeCompare(b.category) || a.name.localeCompare(b.name));

  setChildren(
    tbody,
    entries.map((v) =>
      el(
        "tr",
        {},
        el("td", { dataset: { l: "Ingredient" } }, el("b", { text: v.name })),
        cell("Category", v.category),
        cell("kcal", String(v.kcal), "num"),
        cell("Fat (g)", String(v.fat), "num"),
        cell("Sat (g)", String(v.sat), "num"),
        cell("Chol (mg)", String(v.chol), "num"),
        cell("Na (mg)", String(v.sod), "num"),
        cell("Carb (g)", String(v.carb), "num"),
        cell("Fib (g)", String(v.fib), "num"),
        cell("Sug (g)", String(v.sug), "num"),
        cell("Add Sug", String(v.addSug), "num"),
        cell("Prot (g)", String(v.prot), "num")
      )
    )
  );
}

$("recipeSel").addEventListener("change", (e) => loadRecipe(e.target.value));
$("servInput").addEventListener("input", () => render());
$("chkFinish").addEventListener("change", () => render());
$("chkOpt").addEventListener("change", () => render());

$("multChips").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  mult = toNumber(b.dataset.m, { min: 0.1, max: 100, fallback: 1 });
  setPressed([...document.querySelectorAll("#multChips button")], (x) => x === b);
  $("servInput").value = String(Math.max(1, Math.round(activeRecipe.servings * mult)));
  render();
});

$("modeChips").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  viewMode = b.dataset.mode;
  setPressed([...document.querySelectorAll("#modeChips button")], (x) => x === b);
  render();
});

$("ingTable").addEventListener("input", (e) => {
  if (!e.target.matches("input.g-edit")) return;
  const idx = Number(e.target.dataset.idx);
  const val = toNumber(e.target.value, { min: 0, max: 1e6, fallback: 0 });
  if (activeItems[idx]) {
    activeItems[idx].grams = val / mult;
    render(true);
  }
});

$("ingTable").addEventListener("click", (e) => {
  const btn = e.target.closest("button[data-del]");
  if (!btn) return;
  activeItems.splice(Number(btn.dataset.del), 1);
  render();
});

$("addIngBtn").addEventListener("click", () => {
  const key = $("addIngSel").value;
  const g = toNumber($("addIngGrams").value, { min: 0.1, max: 1e6, fallback: 50 });
  activeItems.push({ key, grams: g / mult, tag: "" });
  render();
});

$("resetBtn").addEventListener("click", () => loadRecipe($("recipeSel").value));
$("clearBtn").addEventListener("click", () => {
  $("recipeSel").value = "custom";
  loadRecipe("custom");
});

$("dbFilter").addEventListener("input", (e) => renderDbTable(e.target.value));

$("copyBtn").addEventListener("click", () => {
  const res = computeNutrition(activeItems, currentOptions());
  const txt = nutritionSummaryText(activeRecipe.name, activeRecipe.unit, res);
  navigator.clipboard?.writeText(txt).catch(() => {});
  $("copyBtn").textContent = "Copied!";
  setTimeout(() => { $("copyBtn").textContent = "Copy summary"; }, 1500);
});

$("printBtn").addEventListener("click", () => window.print());

initSelectors();
renderDbTable();
loadRecipe("1");
