// Preferment / sourdough overall baker's percentage calculator.
//
// Unpacks a two-stage dough (levain, poolish, or biga + final mix) from overall baker's percentages
// while preserving total flour and total hydration:
//
//   totalWaterG      = totalFlourG * (overallHydrationPct / 100)
//   totalSaltG       = totalFlourG * (saltPct / 100)
//   totalYeastG      = totalFlourG * (yeastPct / 100)
//   prefermentFlourG = totalFlourG * (prefermentFlourPct / 100)
//   prefermentWaterG = prefermentFlourG * (prefermentHydrationPct / 100)
//   prefermentTotalG = prefermentFlourG + prefermentWaterG
//   seedStarterG     = prefermentFlourG * SEED_STARTER_FRACTION   (20% of preferment flour)
//   remainingFlourG  = totalFlourG - prefermentFlourG
//   remainingWaterG  = totalWaterG - prefermentWaterG
//   totalDoughG      = totalFlourG + totalWaterG + totalSaltG + totalYeastG
//
// Remaining flour and remaining water are never clamped silently; when the preferment demands more
// flour or water than the overall formula contains, raw negative values are returned alongside
// flourExceeded / waterExceeded flags and explicit warnings.

import { toNumber } from "./util.js";

/** Typical seed-starter inoculation as a fraction of preferment flour (20%). */
export const SEED_STARTER_FRACTION = 0.2;

export const PREFERMENT_PRESETS = [
  { id: "liquid-levain", label: "Liquid levain (100% hyd, 20% flour)", prefermentHydrationPct: 100, prefermentFlourPct: 20 },
  { id: "stiff-levain", label: "Stiff levain (60% hyd, 20% flour)", prefermentHydrationPct: 60, prefermentFlourPct: 20 },
  { id: "poolish", label: "Poolish (100% hyd, 30% flour)", prefermentHydrationPct: 100, prefermentFlourPct: 30 },
  { id: "biga", label: "Biga (55% hyd, 40% flour)", prefermentHydrationPct: 55, prefermentFlourPct: 40 },
];

/**
 * Unpack an overall dough formula into Stage 1 (preferment build) and Stage 2 (final mix) weights.
 *
 * @param {object} input
 * @param {number|string} input.totalFlourG total flour weight in grams (> 0)
 * @param {number|string} input.overallHydrationPct overall water as % of total flour (>= 0)
 * @param {number|string} input.saltPct salt as % of total flour (>= 0)
 * @param {number|string} input.yeastPct commercial yeast as % of total flour (>= 0)
 * @param {number|string} input.prefermentFlourPct share of total flour in preferment (>= 0)
 * @param {number|string} input.prefermentHydrationPct water as % of preferment flour (>= 0)
 */
export function calculatePreferment(input) {
  const i = input || {};
  const totalFlourG = toNumber(i.totalFlourG, { min: -1e9, max: 1e9, fallback: NaN });
  const overallHydrationPct = toNumber(i.overallHydrationPct, { min: -1e9, max: 1e9, fallback: NaN });
  const saltPct = toNumber(i.saltPct, { min: -1e9, max: 1e9, fallback: NaN });
  const yeastPct = toNumber(i.yeastPct, { min: -1e9, max: 1e9, fallback: NaN });
  const prefermentFlourPct = toNumber(i.prefermentFlourPct, { min: -1e9, max: 1e9, fallback: NaN });
  const prefermentHydrationPct = toNumber(i.prefermentHydrationPct, { min: -1e9, max: 1e9, fallback: NaN });

  if (!Number.isFinite(totalFlourG) || totalFlourG <= 0) {
    throw new RangeError("Total flour must be above 0 g");
  }
  if (
    !Number.isFinite(overallHydrationPct) || overallHydrationPct < 0 ||
    !Number.isFinite(saltPct) || saltPct < 0 ||
    !Number.isFinite(yeastPct) || yeastPct < 0 ||
    !Number.isFinite(prefermentFlourPct) || prefermentFlourPct < 0 ||
    !Number.isFinite(prefermentHydrationPct) || prefermentHydrationPct < 0
  ) {
    throw new RangeError("Percentages must be 0 or more");
  }

  const totalWaterG = totalFlourG * (overallHydrationPct / 100);
  const totalSaltG = totalFlourG * (saltPct / 100);
  const totalYeastG = totalFlourG * (yeastPct / 100);

  const prefermentFlourG = totalFlourG * (prefermentFlourPct / 100);
  const prefermentWaterG = prefermentFlourG * (prefermentHydrationPct / 100);
  const prefermentTotalG = prefermentFlourG + prefermentWaterG;
  const seedStarterG = prefermentFlourG * SEED_STARTER_FRACTION;

  const remainingFlourG = totalFlourG - prefermentFlourG;
  const remainingWaterG = totalWaterG - prefermentWaterG;
  const totalDoughG = totalFlourG + totalWaterG + totalSaltG + totalYeastG;

  const flourExceeded = prefermentFlourG > totalFlourG;
  const waterExceeded = prefermentWaterG > totalWaterG;
  const warnings = [];
  if (flourExceeded) {
    warnings.push(
      "Preferment flour (" + prefermentFlourG.toFixed(0) + " g) exceeds total formula flour (" +
      totalFlourG.toFixed(0) + " g); remaining flour is " + remainingFlourG.toFixed(0) +
      " g. Lower the preferment flour share to 100% or less."
    );
  }
  if (waterExceeded) {
    warnings.push(
      "Preferment water (" + prefermentWaterG.toFixed(0) + " g) exceeds total dough water (" +
      totalWaterG.toFixed(0) + " g); remaining water is " + remainingWaterG.toFixed(0) +
      " g. Lower preferment hydration, lower preferment flour share, or raise overall hydration."
    );
  }

  return {
    totalFlourG,
    overallHydrationPct,
    saltPct,
    yeastPct,
    prefermentFlourPct,
    prefermentHydrationPct,
    totalWaterG,
    totalSaltG,
    totalYeastG,
    prefermentFlourG,
    prefermentWaterG,
    prefermentTotalG,
    seedStarterG,
    remainingFlourG,
    remainingWaterG,
    totalDoughG,
    flourExceeded,
    waterExceeded,
    warnings,
  };
}
