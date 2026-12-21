// Chocolate cacao-percentage rebalancer.
//
// Standard dark chocolate mass balance:
//   cacao mass = ~53% cocoa butter + ~47% non-fat cocoa solids; remainder is sugar.
//   targetCacao    = massG * (fromPct / 100)
//   targetSugar    = massG * (1 - fromPct / 100)
//   newChocolateG  = targetCacao / (toPct / 100)
//   newSugarInChoc = newChocolateG * (1 - toPct / 100)
//   sugarDeltaG    = targetSugar - newSugarInChoc  (> 0: add sugar; < 0: reduce recipe sugar)

import { toNumber } from "./util.js";

/** Approximate cocoa butter share of pure cacao mass in dark chocolate. */
export const COCOA_BUTTER_FRACTION = 0.53;

/** Approximate non-fat cocoa solids share of pure cacao mass in dark chocolate. */
export const NONFAT_COCOA_SOLIDS_FRACTION = 0.47;

export const MIN_CACAO_PCT = 30;
export const MAX_CACAO_PCT = 100;

export const CACAO_PRESETS = [
  { id: "60-to-85", label: "60% \u2192 85% extra dark", fromPct: 60, toPct: 85 },
  { id: "70-to-100", label: "70% \u2192 100% unsweetened", fromPct: 70, toPct: 100 },
  { id: "60-to-55", label: "60% \u2192 55% semi-sweet", fromPct: 60, toPct: 55 },
  { id: "70-to-55", label: "70% \u2192 55% semi-sweet", fromPct: 70, toPct: 55 },
];

/**
 * Rebalance chocolate weight and recipe sugar when substituting one cacao percentage for another
 * while keeping pure cacao mass (and therefore cocoa butter and cocoa solids) constant.
 *
 * @param {object} input
 * @param {number|string} input.massG chocolate mass called for by the recipe (g, > 0)
 * @param {number|string} input.fromPct cacao percentage called for by the recipe (30..100)
 * @param {number|string} input.toPct cacao percentage of the chocolate on hand (30..100)
 */
export function rebalanceCacao(input) {
  const i = input || {};
  const massG = toNumber(i.massG, { min: -1e9, max: 1e9, fallback: NaN });
  const fromPct = toNumber(i.fromPct, { min: -1e9, max: 1e9, fallback: NaN });
  const toPct = toNumber(i.toPct, { min: -1e9, max: 1e9, fallback: NaN });

  if (!Number.isFinite(massG) || massG <= 0) {
    throw new RangeError("Recipe chocolate mass must be above 0 g");
  }
  if (!Number.isFinite(fromPct) || fromPct < MIN_CACAO_PCT || fromPct > MAX_CACAO_PCT) {
    throw new RangeError("Original cacao percentage must be between 30% and 100%");
  }
  if (!Number.isFinite(toPct) || toPct < MIN_CACAO_PCT || toPct > MAX_CACAO_PCT) {
    throw new RangeError("Target cacao percentage must be between 30% and 100%");
  }

  const p1 = fromPct / 100;
  const p2 = toPct / 100;
  const targetCacaoG = massG * p1;
  const targetSugarG = massG * (1 - p1);
  const newChocolateG = targetCacaoG / p2;
  const chocolateDeltaG = newChocolateG - massG;
  const newSugarInChocG = newChocolateG * (1 - p2);
  const sugarDeltaG = targetSugarG - newSugarInChocG;
  const cocoaButterG = targetCacaoG * COCOA_BUTTER_FRACTION;
  const nonfatSolidsG = targetCacaoG * NONFAT_COCOA_SOLIDS_FRACTION;

  const warnings = [];
  if (fromPct < 50 || toPct < 50) {
    warnings.push("Below 50% cacao (milk or sweet chocolate), dairy solids replace part of the cacao mass, so the 53% cocoa butter balance is only approximate.");
  }

  const note = "Applies to melted chocolate emulsions (brownies, ganache, fudge crinkles). For chopped chocolate chunks or chips, you can swap 1:1 by weight without rebalancing dough sugar.";

  return {
    massG,
    fromPct,
    toPct,
    targetCacaoG,
    targetSugarG,
    newChocolateG,
    chocolateDeltaG,
    newSugarInChocG,
    sugarDeltaG,
    cocoaButterG,
    nonfatSolidsG,
    warnings,
    note,
  };
}
