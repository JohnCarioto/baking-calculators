// Baking physics helpers: pan conversion, reduction targets and high-altitude adjustments.
import { GRAMS_PER_TSP } from "./spoon.js";

// ---------------------------------------------------------------------------------------------
// 1. Pan volume and depth
// ---------------------------------------------------------------------------------------------

/** Common pans: nominal capacity in US cups, interior depth in inches, floor area in square inches. */
export const PANS = [
  { id: "loaf-8x4", label: "8\u00d74 in loaf pan (6 cups, 2.5\u2033 deep)", cups: 6, depthIn: 2.5, areaIn2: 32 },
  { id: "loaf-9x5", label: "9\u00d75 in loaf pan (8 cups, 2.75\u2033 deep)", cups: 8, depthIn: 2.75, areaIn2: 45 },
  { id: "square-8", label: "8\u00d78 in square pan (8 cups, 2\u2033 deep)", cups: 8, depthIn: 2, areaIn2: 64 },
  { id: "square-9", label: "9\u00d79 in square pan (10 cups, 2\u2033 deep)", cups: 10, depthIn: 2, areaIn2: 81 },
  { id: "rect-9x13", label: "9\u00d713 in rectangular pan (15 cups, 2\u2033 deep)", cups: 15, depthIn: 2, areaIn2: 117 },
  { id: "jelly-roll", label: "15\u00d710 in jelly-roll pan (10 cups, 1\u2033 deep)", cups: 10, depthIn: 1, areaIn2: 150 },
  { id: "round-8", label: "8 in round cake pan (6 cups, 2\u2033 deep)", cups: 6, depthIn: 2, areaIn2: 50.3 },
  { id: "round-9", label: "9 in round cake pan (8 cups, 2\u2033 deep)", cups: 8, depthIn: 2, areaIn2: 63.6 },
  { id: "round-10", label: "10 in round cake pan (11 cups, 2\u2033 deep)", cups: 11, depthIn: 2, areaIn2: 78.5 },
  { id: "muffin-12", label: "12-cup standard muffin tin (6 cups total, 1.5\u2033 deep)", cups: 6, depthIn: 1.5, areaIn2: 56 },
  { id: "muffin-24", label: "24-cup mini muffin tin (3 cups total, 1\u2033 deep)", cups: 3, depthIn: 1, areaIn2: 42 },
];

export function findPan(id) {
  const pan = PANS.find((p) => p.id === id);
  if (!pan) throw new RangeError("Unknown pan: " + id);
  return pan;
}

/**
 * Compare the original pan setup with the target one.
 * volumeRatio is the factor to multiply every gram weight by so the target pans fill to the same
 * fraction as the originals.
 */
export function panConversion(fromId, fromCount, toId, toCount) {
  const from = findPan(fromId);
  const to = findPan(toId);
  const c1 = Math.max(1, Math.floor(fromCount) || 1);
  const c2 = Math.max(1, Math.floor(toCount) || 1);
  const volFrom = from.cups * c1;
  const volTo = to.cups * c2;
  const volumeRatio = volTo / volFrom;
  const depthRatio = to.depthIn / from.depthIn;
  const areaRatio = (to.areaIn2 * c2) / (from.areaIn2 * c1);
  const bakeTime = depthRatio < 0.88 ? "Shorten 15\u201330%" : depthRatio > 1.12 ? "Extend 15\u201330%" : "Similar time";
  const unscaledFillPct = Math.round(100 / volumeRatio);
  const overflowRisk = 1 / volumeRatio > 1.15;
  return { from, to, volFrom, volTo, volumeRatio, depthRatio, areaRatio, bakeTime, unscaledFillPct, overflowRisk };
}

// ---------------------------------------------------------------------------------------------
// 2. Reduction tare
// ---------------------------------------------------------------------------------------------

export const REDUCTION_PRESETS = [
  { id: "stout", label: "Imperial stout", rawG: 355, targetG: 42,
    note: "Simmer 12 oz (355 g) of imperial stout for 20\u201330 min to a ~40\u201345 g syrup. Going lower risks scorching the solids." },
  { id: "irish-cream", label: "Irish cream liqueur", rawG: 120, targetG: 65,
    note: "Simmer 120 ml of Irish cream liqueur gently for 5\u20137 min to ~65 g. Boiling harder can split the dairy." },
  { id: "banana", label: "Banana pur\u00e9e (-25%)", rawG: 320, targetG: 240,
    note: "Simmer 320 g of mashed ripe banana for 5\u20137 min until about 80 g of water evaporates (25% loss), concentrating the solids." },
  { id: "apple", label: "Saut\u00e9ed apples (-30%)", rawG: 189, targetG: 125,
    note: "Saut\u00e9 165 g diced apple with 14 g butter and 10 g lemon juice (189 g raw) for 4\u20135 min until the pan looks nearly dry (~125 g)." },
];

/**
 * Where to stop a reduction when the hot pan sits on the scale.
 * @param {number} potG empty pan weight, g (0 or more)
 * @param {number} rawG starting mass of the ingredient, g (above 0)
 * @param {number} targetG wanted mass after reducing, g (above 0)
 */
export function reduction(potG, rawG, targetG) {
  if (!(rawG > 0) || !(targetG > 0)) throw new RangeError("Raw and target masses must be above 0 g");
  const lostG = Math.max(0, rawG - targetG);
  return {
    pullAtG: potG + targetG,
    lostG,
    pctLost: (100 * lostG) / rawG,
    concentration: rawG / targetG,
    nothingToReduce: targetG >= rawG,
  };
}

// ---------------------------------------------------------------------------------------------
// 3. High altitude
// ---------------------------------------------------------------------------------------------

// King Arthur's leavener chart: teaspoons of baking powder or soda to use at each elevation band
// (3,000-5,000 ft, 5,000-6,500 ft, 6,500-8,000 ft), per original amount in teaspoons.
const LEAVENER_CHART = [
  [1, [7 / 8, 1 / 2, 1 / 4]],
  [1.5, [1.25, 0.75, 0.5]],
  [2, [1.5, 1, 0.75]],
  [2.5, [1.75, 1.25, 1]],
  [3, [2, 1.25, 1]],
  [3.5, [2.5, 1.5, 1]],
  [4, [2.5, 1.5, 1]],
];

/** Elevation band index for the leavener chart: -1 below 3,000 ft, otherwise 0, 1 or 2. */
export function altitudeBand(feet) {
  if (feet < 3000) return -1;
  if (feet < 5000) return 0;
  if (feet < 6500) return 1;
  return 2;
}

/** Teaspoons of leavener to use at this elevation when the sea-level recipe calls for tsp teaspoons. */
export function leavenerAtAltitude(tsp, feet) {
  const band = altitudeBand(feet);
  if (!(tsp > 0)) return 0;
  if (band < 0) return tsp;
  const first = LEAVENER_CHART[0];
  const last = LEAVENER_CHART[LEAVENER_CHART.length - 1];
  if (tsp <= first[0]) return tsp * (first[1][band] / first[0]);
  if (tsp >= last[0]) return tsp * (last[1][band] / last[0]);
  for (let i = 1; i < LEAVENER_CHART.length; i++) {
    const [t1, v1] = LEAVENER_CHART[i];
    const [t0, v0] = LEAVENER_CHART[i - 1];
    if (tsp <= t1) {
      const f = (tsp - t0) / (t1 - t0);
      return v0[band] + f * (v1[band] - v0[band]);
    }
  }
  return tsp;
}

/**
 * Adjust a sea-level recipe for elevation (rules of thumb from King Arthur's high-altitude guide).
 * @param {object} i
 * @param {number} i.feet elevation, 0-12000
 * @param {number} i.ovenF sea-level oven temperature
 * @param {number} i.flourG, i.powderG, i.sodaG, i.sugarG, i.liquidG sea-level amounts in grams
 * @param {"powder"|"both"} i.leaveners which leaveners to cut: baking powder only keeps the soda
 *        that neutralizes the recipe's acid; "both" follows the chart for soda too.
 */
export function altitudeAdjust(i) {
  const feet = i.feet;
  const band = altitudeBand(feet);
  const high = feet >= 3000;
  const cutSoda = i.leaveners === "both";
  const powderTsp = i.powderG / GRAMS_PER_TSP.powder;
  const sodaTsp = i.sodaG / GRAMS_PER_TSP.soda;
  const powderTo = leavenerAtAltitude(powderTsp, feet) * GRAMS_PER_TSP.powder;
  const sodaTo = cutSoda ? leavenerAtAltitude(sodaTsp, feet) * GRAMS_PER_TSP.soda : i.sodaG;
  const tempAdd = !high ? 0 : feet >= 6500 ? 25 : 15;
  // +1 Tbsp (~8 g) flour at 3,500 ft, and one more per additional 1,500 ft.
  const flourAdd = feet < 3500 ? 0 : 8 * (1 + Math.floor((feet - 3500) / 1500));
  // -1 Tbsp (12.5 g) sugar per cup (200 g).
  const sugarCut = high ? i.sugarG * (12.5 / 200) : 0;
  // +1.5 Tbsp (~22 g) liquid at 3,000 ft, plus 1.5 tsp (~7.5 g) per additional 1,000 ft.
  const liquidAdd = high ? 22 + ((feet - 3000) / 1000) * 7.5 : 0;
  const warnings = [];
  if (feet > 8000) warnings.push("King Arthur's chart stops at 8,000 ft; results above that are extrapolated, so test and adjust.");
  return {
    feet,
    band,
    boilF: 212 - (feet / 1000) * 1.8,
    tempAddF: tempAdd,
    ovenToF: i.ovenF + tempAdd,
    bakeTime: high ? "Shorten by about 5\u20138 min per 30 min of baking" : "No change",
    powder: { from: i.powderG, to: powderTo, keep: i.powderG > 0 ? powderTo / i.powderG : 1 },
    soda: { from: i.sodaG, to: sodaTo, keep: i.sodaG > 0 ? sodaTo / i.sodaG : 1, cut: cutSoda },
    flour: { from: i.flourG, to: i.flourG + flourAdd },
    sugar: { from: i.sugarG, to: i.sugarG - sugarCut },
    liquid: { from: i.liquidG, to: i.liquidG + liquidAdd },
    warnings,
  };
}
