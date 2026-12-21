// Butter phase, water restoration, fat swaps and a rule-of-thumb cookie texture model.

export const BUTTER_TYPES = [
  { id: "us", label: "US standard (~81% fat, 17% water)", fat: 0.81, water: 0.17 },
  { id: "euro", label: "European-style (~83% fat, 15% water)", fat: 0.83, water: 0.15 },
  { id: "high-moisture", label: "High-moisture (~80% fat, 18% water)", fat: 0.8, water: 0.18 },
];

/**
 * Butter heating phases. loss is the share of the butter's water that cooks off; the four
 * texture numbers are directional nudges used by predictTexture.
 */
export const PHASES = {
  soft: { label: "Softened (65\u00b0F)", loss: 0, cool: "65\u00b0F (18\u00b0C)", chill: "Optional (0\u201330 min)", spread: 0, chew: 0, crisp: 0, brown: 0,
    desc: "Intact emulsion in butter's narrow plastic range (60\u201370\u00b0F). Traps air during creaming for balanced lift." },
  slurry: { label: "Partially melted (100\u00b0F)", loss: 0.01, cool: "95\u00b0F (35\u00b0C)", chill: "15\u201330 min", spread: 5, chew: 15, crisp: 5, brown: 5,
    desc: "About 75% liquid with soft chunks, stirred smooth. Almost no water is lost; glossy tops and little chilling needed." },
  melted: { label: "Fully melted (125\u00b0F)", loss: 0.05, cool: "under 100\u00b0F (38\u00b0C)", chill: "30\u201360 min", spread: 18, chew: 20, crisp: 12, brown: 8,
    desc: "Breaks the water-in-oil emulsion. Sugar dissolves fast for shiny, crackled tops; chill the dough to prevent greasy spread." },
  simmer: { label: "Simmered (195\u00b0F)", loss: 0.25, cool: "under 100\u00b0F (38\u00b0C)", chill: "45\u201360 min", spread: 12, chew: 10, crisp: 15, brown: 12,
    desc: "Gentle bubbling drives off roughly 25% of the butter's water. Less gluten hydration gives a richer, shorter bite." },
  brown: { label: "Browned (270\u00b0F)", loss: 0.9, cool: "under 212\u00b0F, then under 100\u00b0F", chill: "60 min", spread: 8, chew: 18, crisp: 15, brown: 30,
    desc: "Toasts the milk solids at 250\u2013290\u00b0F and boils off about 90% of the water. Restoring part of that water (not all of it) keeps the dough cohesive without turning slack." },
};

/** Share of the lost water to add back. */
export const RESTORE_PRESETS = [
  { id: "standard", label: "Standard (72% of lost water, ~25 g for 227 g US butter, browned)", frac: 0.72 },
  { id: "partial", label: "Partial (43%, ~15 g for 227 g US butter, browned)", frac: 0.43 },
  { id: "full", label: "Full restore (100%)", frac: 1 },
  { id: "none", label: "No restore (0 g)", frac: 0 },
];

/** Secondary fats. All are treated as 100% fat with no water. */
export const SWAP_FATS = [
  { id: "none", label: "None (100% butter)" },
  { id: "shortening", label: "Vegetable shortening (high melt)" },
  { id: "oil", label: "Neutral liquid oil (canola, vegetable)" },
  { id: "coconut", label: "Virgin coconut oil (76\u00b0F melt)" },
  { id: "ghee", label: "Browned ghee (anhydrous butterfat)" },
];

export const FLOUR_PROFILES = [
  { id: "cake", label: "Cake or pastry (~8% protein)" },
  { id: "ap", label: "100% all-purpose (~11%)" },
  { id: "hybrid", label: "85% AP + 15% bread (~11.5%)" },
  { id: "bread", label: "50% AP + 50% bread (~12.5%)" },
];

export const OVEN_TEMPS = [
  { value: 325, label: "325\u00b0F (165\u00b0C): slow set, wide spread" },
  { value: 350, label: "350\u00b0F (177\u00b0C): balanced" },
  { value: 375, label: "375\u00b0F (190\u00b0C): fast edge set" },
];

export const CHILL_TIMES = [
  { value: 0, label: "None (bake immediately)" },
  { value: 30, label: "30 min (brief firm-up)" },
  { value: 60, label: "60 min (fat crystallization)" },
  { value: 720, label: "12\u201324 hr (deep hydration and flavor)" },
];

const find = (list, id, what) => {
  const hit = list.find((x) => x.id === id);
  if (!hit) throw new RangeError("Unknown " + what + ": " + id);
  return hit;
};

/**
 * Water and fat bookkeeping for a butter amount, heating phase and optional fat swap.
 * @param {object} i
 * @param {number} i.butterG baseline butter mass (g, 0 or more)
 * @param {string} i.butterType id from BUTTER_TYPES
 * @param {string} i.phase key of PHASES
 * @param {number} i.restoreFrac 0..1 share of the lost water to add back
 * @param {string} i.swapType id from SWAP_FATS
 * @param {number} i.swapPct percent of the butter replaced by the secondary fat (0..100)
 * @param {"fatEq"|"mass1to1"} i.swapMode fat-equivalent keeps total fat constant; 1:1 swaps grams
 */
export function butterBalance(i) {
  const butter = find(BUTTER_TYPES, i.butterType, "butter type");
  const phase = PHASES[i.phase];
  if (!phase) throw new RangeError("Unknown phase: " + i.phase);
  find(SWAP_FATS, i.swapType, "fat");
  const butterG = Math.max(0, i.butterG);
  const swapPct = i.swapType === "none" ? 0 : Math.min(100, Math.max(0, i.swapPct));
  const baselineFat = butterG * butter.fat;
  const replacedG = butterG * (swapPct / 100);
  const keptG = butterG - replacedG;
  const secondaryG = i.swapMode === "fatEq" ? replacedG * butter.fat : replacedG;
  const totalFat = keptG * butter.fat + secondaryG;
  const extraFat = totalFat - baselineFat;
  const evaporated = keptG * butter.water * phase.loss;
  const swapWaterMissing = replacedG * butter.water;
  const totalWaterLost = evaporated + swapWaterMissing;
  const restoreFrac = Math.min(1, Math.max(0, i.restoreFrac));
  const waterToAdd = totalWaterLost * restoreFrac;
  const warnings = [];
  if (i.phase === "brown" && keptG > 0) warnings.push("Safety: cool browned butter for 5 minutes (below 212\u00b0F) before stirring in water, so the hot fat does not spatter.");
  if (i.swapMode === "mass1to1" && extraFat >= 5) warnings.push("A 1:1 mass swap adds " + Math.round(extraFat) + " g of pure fat. Switch to fat-equivalent mode to avoid greasy spread.");
  if (i.swapType === "oil" && swapPct >= 50) warnings.push("With 50% or more liquid oil the dough cannot hold creaming air; chill 30\u201360 min to control spread.");
  return {
    butter, phase, swapPct, baselineFat, replacedG, keptG, secondaryG, totalFat, extraFat,
    extraFatPct: baselineFat > 0 ? (100 * extraFat) / baselineFat : 0,
    evaporated, swapWaterMissing, totalWaterLost, restoreFrac, waterToAdd, warnings,
  };
}

/**
 * Directional cookie texture model (0-100 scores). It is a rule-of-thumb heuristic for comparing
 * variations of one recipe, not a measurement or a validated prediction.
 */
export function predictTexture(i) {
  const p = PHASES[i.phase];
  if (!p) throw new RangeError("Unknown phase: " + i.phase);
  const brownSugarPct = Math.min(100, Math.max(0, i.brownSugarPct));
  const flr = i.flour;
  const extra = Math.max(0, i.extraFat || 0);
  let spread = 50 + p.spread + (50 - brownSugarPct) * 0.35 + (350 - i.ovenF) * 0.45 - (i.chillMin >= 60 ? 22 : i.chillMin >= 30 ? 12 : 0) + extra * 0.35;
  let chew = 55 + p.chew + (brownSugarPct - 50) * 0.38 + (flr === "bread" ? 18 : flr === "hybrid" ? 10 : flr === "cake" ? -18 : 0) - (i.phase === "brown" && i.restoreFrac === 0 ? 18 : 0);
  let crisp = 50 + p.crisp + (50 - brownSugarPct) * 0.35 + (i.ovenF - 350) * 0.4;
  let brown = 55 + p.brown + (brownSugarPct - 50) * 0.25 + (i.ovenF - 350) * 0.35 + (i.chillMin >= 720 ? 10 : 0);
  const swapPct = i.swapType === "none" ? 0 : i.swapPct;
  if (i.swapType === "shortening") { spread -= swapPct * 0.35; chew -= swapPct * 0.1; crisp -= swapPct * 0.15; }
  if (i.swapType === "oil") { spread += swapPct * 0.25; chew += swapPct * 0.15; crisp += swapPct * 0.1; }
  if (i.swapType === "ghee") { brown += swapPct * 0.15; }
  const clamp = (v) => Math.max(5, Math.min(98, Math.round(v)));
  const scores = { spread: clamp(spread), chew: clamp(chew), crisp: clamp(crisp), brown: clamp(brown) };
  const profile =
    (scores.spread > 65 ? "Thin and wide" : scores.spread < 38 ? "Thick and domed" : "Balanced dome") +
    ", " + (scores.chew > 65 ? "deeply chewy center" : scores.chew < 40 ? "short, tender bite" : "moderately chewy") +
    ", " + (scores.crisp > 65 ? "crisp caramelized perimeter." : "soft edges.");
  return { ...scores, profile };
}
