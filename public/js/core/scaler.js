// Baker's-percentage formula scaling.
//
// A formula is a list of items measured in grams. Flour items (flour: true) define the base mass
// (100%); every other item is shown as a percentage of that base. Items carry a tag:
//   ""               ordinary dough or batter ingredient
//   "browned_butter" butter weighed before browning; part of its water cooks off
//   "finish"         glaze, dip, coating or garnish: scales with the batch, excluded from yield
//   "optional"       optional add-in: scales with the batch, excluded from yield

/** Butter is ~17% water and browning drives off ~90% of that water, so ~15.3% of its mass is lost. */
export const BROWNED_BUTTER_LOSS = 0.17 * 0.9;

export const TAGS = ["", "browned_butter", "finish", "optional"];

/** Built-in example formulas (generic textbook-style formulas). */
export const EXAMPLE_FORMULAS = [
  {
    id: "sandwich-loaf",
    name: "Sandwich loaf",
    unitG: 500,
    oven: "375\u00b0F (190\u00b0C)",
    time: "30\u201335 min",
    items: [
      { name: "Bread flour", grams: 500, flour: true, kind: null, role: "Structure", tag: "" },
      { name: "Water", grams: 330, kind: null, role: "Hydration (66%)", tag: "" },
      { name: "Instant yeast", grams: 5, kind: "yeast", role: "Leavening", tag: "" },
      { name: "Fine salt", grams: 10, kind: "salt", role: "Flavor and gluten control", tag: "" },
      { name: "Sugar", grams: 25, kind: null, role: "Browning and softness", tag: "" },
      { name: "Butter, softened", grams: 30, kind: null, role: "Tender crumb", tag: "" },
    ],
  },
  {
    id: "creamed-cookies",
    name: "Creamed chocolate chip cookies",
    unitG: 40,
    oven: "350\u00b0F (177\u00b0C)",
    time: "10\u201312 min",
    items: [
      { name: "All-purpose flour", grams: 280, flour: true, kind: null, role: "Structure", tag: "" },
      { name: "Butter, softened", grams: 227, kind: null, role: "Fat and tenderness", tag: "" },
      { name: "Light brown sugar", grams: 150, kind: null, role: "Moisture and chew", tag: "" },
      { name: "Granulated sugar", grams: 100, kind: null, role: "Crisp edges", tag: "" },
      { name: "Large eggs", grams: 100, kind: null, role: "Binding", tag: "" },
      { name: "Vanilla extract", grams: 8, kind: "extract", role: "Aroma", tag: "" },
      { name: "Baking soda", grams: 4, kind: "soda", role: "Spread and browning", tag: "" },
      { name: "Fine salt", grams: 5, kind: "salt", role: "Flavor", tag: "" },
      { name: "Chocolate chips", grams: 300, kind: null, role: "Melted pools", tag: "" },
      { name: "Flaky salt", grams: 2, kind: "salt", role: "Finishing contrast", tag: "finish" },
    ],
  },
  {
    id: "brown-butter-cookies",
    name: "Brown-butter chocolate chunk cookies",
    unitG: 40,
    oven: "375\u00b0F (190\u00b0C)",
    time: "9\u201311 min (60 min chill)",
    items: [
      { name: "All-purpose flour", grams: 280, flour: true, kind: null, role: "Structure", tag: "" },
      { name: "Butter (weigh before browning)", grams: 227, kind: null, role: "Fat; about 15% is lost as steam", tag: "browned_butter" },
      { name: "Cold water", grams: 25, kind: "water", role: "Replaces part of the lost butter water", tag: "" },
      { name: "Dark brown sugar", grams: 190, kind: null, role: "Moisture and chew", tag: "" },
      { name: "Granulated sugar", grams: 100, kind: null, role: "Crisp edges", tag: "" },
      { name: "Large eggs", grams: 100, kind: null, role: "Binding", tag: "" },
      { name: "Vanilla extract", grams: 8, kind: "extract", role: "Aroma", tag: "" },
      { name: "Baking soda", grams: 4.5, kind: "soda", role: "Spread and browning", tag: "" },
      { name: "Fine salt", grams: 5.5, kind: "salt", role: "Flavor", tag: "" },
      { name: "Dark chocolate, chopped", grams: 300, kind: null, role: "Melted pools", tag: "" },
      { name: "Chopped toasted nuts", grams: 60, kind: null, role: "Crunch", tag: "optional" },
      { name: "Flaky salt", grams: 2, kind: "salt", role: "Finishing contrast", tag: "finish" },
    ],
  },
  {
    id: "vanilla-pound-cake",
    name: "Vanilla pound cake",
    unitG: 120,
    oven: "325\u00b0F (163\u00b0C)",
    time: "60\u201370 min",
    items: [
      { name: "Cake flour", grams: 250, flour: true, kind: null, role: "Tender structure", tag: "" },
      { name: "Butter, softened", grams: 250, kind: null, role: "Fat and aeration", tag: "" },
      { name: "Granulated sugar", grams: 250, kind: null, role: "Sweetness and aeration", tag: "" },
      { name: "Large eggs", grams: 250, kind: null, role: "Structure and emulsion", tag: "" },
      { name: "Whole milk", grams: 60, kind: null, role: "Loosens the batter", tag: "" },
      { name: "Vanilla extract", grams: 10, kind: "extract", role: "Aroma", tag: "" },
      { name: "Baking powder", grams: 4, kind: "powder", role: "Lift", tag: "" },
      { name: "Fine salt", grams: 3, kind: "salt", role: "Flavor", tag: "" },
    ],
  },
];

function isExtra(item) {
  return item.tag === "finish" || item.tag === "optional";
}

/** Total mass of the flour items (the 100% base). */
export function baseFlour(formula) {
  return formula.items.reduce((sum, it) => sum + (it.flour && !isExtra(it) && Number.isFinite(it.grams) ? it.grams : 0), 0);
}

/** Problems that make a formula unusable (empty list means it is fine). */
export function validateFormula(formula) {
  if (!formula || !Array.isArray(formula.items) || formula.items.length === 0) {
    return ["Add at least one ingredient."];
  }
  const problems = [];
  for (const it of formula.items) {
    if (!Number.isFinite(it.grams) || it.grams < 0) problems.push("Every ingredient needs a mass of 0 g or more.");
    if (!TAGS.includes(it.tag || "")) problems.push("Unknown ingredient tag: " + it.tag);
  }
  if (!(baseFlour(formula) > 0)) problems.push("Mark at least one regular flour ingredient with a mass above 0 g; it sets the 100% base.");
  return [...new Set(problems)];
}

/** Net dough or batter mass of the formula as written: ordinary items plus butter, minus browning loss. */
export function netDoughMass(formula) {
  let raw = 0;
  let brown = 0;
  for (const it of formula.items) {
    if (isExtra(it)) continue;
    raw += it.grams;
    if (it.tag === "browned_butter") brown += it.grams;
  }
  return raw - brown * BROWNED_BUTTER_LOSS;
}

/** Scale factor that makes the flour base equal targetFlourG. */
export function scaleForFlour(formula, targetFlourG) {
  return targetFlourG / baseFlour(formula);
}

/** Scale factor that yields the requested number of portions of unitG each. */
export function scaleForYield(formula, yieldUnits, unitG) {
  const net = netDoughMass(formula);
  if (!(net > 0)) throw new RangeError("Formula has no net dough mass");
  return (yieldUnits * unitG) / net;
}

/**
 * Scale a formula and compute every number the table shows.
 * @param {object} formula
 * @param {number} scale multiplier applied to every gram weight (must be > 0)
 * @param {number} unitG dough portion mass in grams (must be > 0)
 */
export function scaleFormula(formula, scale, unitG) {
  const problems = validateFormula(formula);
  if (problems.length) throw new RangeError(problems[0]);
  if (!(scale > 0) || !Number.isFinite(scale)) throw new RangeError("Scale must be a positive number");
  if (!(unitG > 0) || !Number.isFinite(unitG)) throw new RangeError("Portion mass must be a positive number");

  const base = baseFlour(formula);
  const flourG = base * scale;
  let rawDough = 0;
  let brownMass = 0;
  let finishTotal = 0;
  const rows = formula.items.map((it) => {
    const grams = it.grams * scale;
    if (isExtra(it)) finishTotal += grams;
    else {
      rawDough += grams;
      if (it.tag === "browned_butter") brownMass += grams;
    }
    return {
      name: it.name,
      grams,
      pct: (it.grams / base) * 100,
      kind: it.kind || null,
      role: it.role || "",
      tag: it.tag || "",
      extra: isExtra(it),
    };
  });
  const evapLoss = brownMass * BROWNED_BUTTER_LOSS;
  const netDough = rawDough - evapLoss;
  const warnings = [];
  if (scale < 0.5) warnings.push("Small batch (under 0.5\u00d7): weigh eggs by the gram and use a 0.1 g scale for leaveners.");
  if (scale > 2.5) warnings.push("Large batch (over 2.5\u00d7): split the mixing if your mixer bowl is under 5 qt, so the ingredients combine evenly.");
  return {
    scale,
    flourG,
    rows,
    rawDough,
    evapLoss,
    netDough,
    doughPct: (netDough / flourG) * 100,
    finishTotal,
    totalBatch: netDough + finishTotal,
    yieldUnits: netDough / unitG,
    unitG,
    warnings,
  };
}

/** Plain-text version of a scaled formula, for the clipboard. */
export function formulaToText(formula, scale) {
  const problems = validateFormula(formula);
  if (problems.length) throw new RangeError(problems[0]);
  const base = baseFlour(formula);
  const head = formula.name + " (" + scale.toFixed(2) + "\u00d7" + (formula.oven ? " | " + formula.oven : "") + (formula.time ? " | " + formula.time : "") + ")";
  const lines = [head];
  for (const it of formula.items) {
    const label = it.tag === "finish" ? " [Finish]" : it.tag === "optional" ? " [Optional]" : "";
    const g = it.grams * scale;
    lines.push("- " + it.name + label + ": " + (g < 10 ? g.toFixed(1) : String(Math.round(g))) + " g (" + ((it.grams / base) * 100).toFixed(1) + "%)");
  }
  return lines.join("\n");
}
