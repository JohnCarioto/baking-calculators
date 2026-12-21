// Flour protein blend solver: combine a lower-protein and higher-protein flour (or starch / vital
// wheat gluten) to reach an exact target protein percentage by mass.
//
// Mass balance:
//   f_high = (target - p_low) / (p_high - p_low)
//   f_low  = 1 - f_high
//   m_low  = totalMass * f_low
//   m_high = totalMass * f_high

import { toNumber } from "./util.js";

/** Common flours, starch and gluten with typical protein percentages by weight. */
export const FLOURS = [
  { id: "cornstarch", name: "Cornstarch (0.0% protein)", shortName: "Cornstarch", proteinPct: 0.0 },
  { id: "cake", name: "Cake flour (7.5%)", shortName: "Cake flour", proteinPct: 7.5 },
  { id: "pastry", name: "Pastry flour (8.5%)", shortName: "Pastry flour", proteinPct: 8.5 },
  { id: "soft-ap", name: "Southern / soft all-purpose flour (9.0%)", shortName: "Soft AP flour", proteinPct: 9.0 },
  { id: "standard-ap", name: "Standard all-purpose flour (10.5%)", shortName: "Standard AP flour", proteinPct: 10.5 },
  { id: "high-ap", name: "High-protein all-purpose flour (11.7%)", shortName: "High-protein AP flour", proteinPct: 11.7 },
  { id: "bread", name: "Bread flour (12.7%)", shortName: "Bread flour", proteinPct: 12.7 },
  { id: "whole-wheat", name: "Whole-wheat / graham flour (13.5%*)", shortName: "Whole-wheat / graham", proteinPct: 13.5 },
  { id: "high-gluten", name: "High-gluten flour (14.2%)", shortName: "High-gluten flour", proteinPct: 14.2 },
  { id: "vital-wheat-gluten", name: "Vital wheat gluten (75.0%)", shortName: "Vital wheat gluten", proteinPct: 75.0 },
];

/** Generic target-protein presets for common baked goods. */
export const PROTEIN_PRESETS = [
  { id: "cake", label: "Cake / tender muffin (8.0%)", targetPct: 8.0, lowId: "cake", highId: "standard-ap" },
  { id: "pastry", label: "Pastry / scone (9.5%)", targetPct: 9.5, lowId: "cornstarch", highId: "standard-ap" },
  { id: "cookie", label: "Standard cookie (10.5%)", targetPct: 10.5, lowId: "standard-ap", highId: "bread" },
  { id: "chewy-cookie", label: "Chewy cookie (11.9%)", targetPct: 11.9, lowId: "standard-ap", highId: "bread" },
  { id: "artisan-bread", label: "Artisan bread (13.0%)", targetPct: 13.0, lowId: "high-ap", highId: "high-gluten" },
];

/** Threshold above which cornstarch can impart a chalky mouthfeel. */
export const CORNSTARCH_MAX_SHARE = 0.15;

export function findFlour(id) {
  const flour = FLOURS.find((f) => f.id === id);
  if (!flour) throw new RangeError("Unknown flour: " + id);
  return flour;
}

/**
 * Solve the two-component flour blend for a target protein percentage.
 * Returns a structured result with ok/error/warnings instead of silently failing on invalid
 * combinations (same component, inverted order, target out of range, or non-positive mass).
 * Unknown flour IDs throw RangeError.
 *
 * @param {object} input
 * @param {number|string} input.totalMassG total flour system weight in grams (> 0)
 * @param {number|string} input.targetProteinPct desired protein percentage (0..100)
 * @param {string} input.lowId lower-protein flour id from FLOURS
 * @param {string} input.highId higher-protein flour id from FLOURS
 */
export function blendFlour(input) {
  const i = input || {};
  const low = findFlour(i.lowId);
  const high = findFlour(i.highId);

  const mass = toNumber(i.totalMassG, { min: -1e9, max: 1e9, fallback: NaN });
  const target = toNumber(i.targetProteinPct, { min: -1e9, max: 1e9, fallback: NaN });

  const fail = (error) => ({
    ok: false,
    error,
    warnings: [error],
    low,
    high,
    totalMassG: mass,
    targetProteinPct: target,
    lowFraction: null,
    highFraction: null,
    lowPct: null,
    highPct: null,
    lowMassG: null,
    highMassG: null,
    note: "",
  });

  if (!Number.isFinite(mass) || mass <= 0) {
    return fail("Total flour mass must be above 0 g.");
  }
  if (!Number.isFinite(target) || target < 0 || target > 100) {
    return fail("Target protein percentage must be between 0% and 100%.");
  }
  if (low.proteinPct >= high.proteinPct) {
    return fail("Select a lower-protein component strictly below your higher-protein component.");
  }
  if (target < low.proteinPct || target > high.proteinPct) {
    return fail(
      "Target " + target.toFixed(1) + "% is outside the blend range (" +
      low.proteinPct.toFixed(1) + "%\u2013" + high.proteinPct.toFixed(1) +
      "%). Pick a lower starch/cake flour or higher bread/vital wheat gluten component."
    );
  }

  const highFraction = (target - low.proteinPct) / (high.proteinPct - low.proteinPct);
  const lowFraction = 1 - highFraction;
  const lowMassG = mass * lowFraction;
  const highMassG = mass * highFraction;

  const warnings = [];
  if (low.proteinPct === 0 && lowFraction > CORNSTARCH_MAX_SHARE) {
    warnings.push("Cornstarch is above 15% of the total flour mass, which can give a chalky mouthfeel.");
  }

  let note;
  if (low.proteinPct === 0) {
    note = "Cornstarch note: keep cornstarch under 15% of total flour mass to avoid chalky mouthfeel.";
  } else if (high.proteinPct === 75) {
    note = "Vital wheat gluten note: hydrate thoroughly and rest dough 20+ min to prevent tough chew.";
  } else {
    note = "Blended wheat flours hydrate cleanly; higher-protein blends (>12%) benefit from 30\u201360 min chilling.";
  }

  return {
    ok: true,
    error: null,
    warnings,
    low,
    high,
    totalMassG: mass,
    targetProteinPct: target,
    lowFraction,
    highFraction,
    lowPct: lowFraction * 100,
    highPct: highFraction * 100,
    lowMassG,
    highMassG,
    note,
  };
}
