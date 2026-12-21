// Cake ratio and batter balance evaluator.
//
// Every threshold below is a practical rule-of-thumb formulation guideline, not a physical law.
// Real batters can break a guideline and still bake well when method, emulsifiers, pan size or
// ingredients (such as fruit puree or cocoa) compensate.

import { toNumber } from "./util.js";

/** Approximate free water fraction in standard US butter (~17%). Oil and shortening carry 0%. */
export const BUTTER_WATER_FRACTION = 0.17;

/** Approximate free water fraction in whole shelled eggs (~75%). */
export const EGG_WATER_FRACTION = 0.75;

/**
 * Practical sugar-to-flour percentage windows by batter style (baker's % of flour weight).
 * - High-ratio layer cakes carry sugar equal to or above flour weight (often 100-140%) because
 *   emulsifiers and finely milled cake flour support high sugar and liquid loads.
 * - Classical pound cakes sit near equal weights of flour, sugar, fat and eggs (~100%).
 * - Oil/chiffon cakes tolerate generous sugar (up to ~130%) alongside liquid oil and whipped eggs.
 * - Quick breads and muffins carry less sugar (35-95%) for a sturdier, less sweet crumb.
 */
export const CAKE_STYLES = {
  highratio: { id: "highratio", label: "High-ratio layer cake", minSugarPct: 75, maxSugarPct: 140 },
  pound: { id: "pound", label: "Classical pound cake", minSugarPct: 75, maxSugarPct: 105 },
  oil: { id: "oil", label: "Oil / chiffon cake", minSugarPct: 75, maxSugarPct: 130 },
  muffin: { id: "muffin", label: "Quick bread / muffin", minSugarPct: 35, maxSugarPct: 95 },
};

/** Fat types distinguished by their free water contribution to batter hydration. */
export const FAT_TYPES = {
  butter: { id: "butter", label: "Butter (17% water)", waterFraction: BUTTER_WATER_FRACTION },
  oil: { id: "oil", label: "Oil / shortening (0% water)", waterFraction: 0 },
};

/**
 * Practical egg-to-fat emulsion guideline: derived from the classical "eggs >= fat" cake rule
 * with a 10% tolerance (0.90). Egg protein and yolk lecithin stabilize the fat-in-water emulsion;
 * far less egg than fat raises the risk of a curdled batter or dense, greasy streak.
 */
export const EGG_TO_FAT_MIN_RATIO = 0.9;

/**
 * Practical liquid-to-sugar dissolution guideline: derived from the classical "eggs + liquid >=
 * sugar" cake rule with a 5% tolerance (0.95). Enough water phase is needed to dissolve sucrose
 * and leave free water for starch gelatinization.
 */
export const LIQUID_TO_SUGAR_MIN_RATIO = 0.95;

/**
 * Practical baking-powder ceiling (% of flour weight): 4.0% with a 0.05% rounding margin (4.05%).
 * Going above ~4% chemical leavener in a cake batter risks coarse tunneling, metallic off-flavors
 * and over-expansion followed by center collapse.
 */
export const BAKING_POWDER_MAX_PCT = 4.05;

/**
 * Evaluate a cake or quick-bread batter against the four practical formulation guidelines.
 *
 * @param {object} input
 * @param {"highratio"|"pound"|"oil"|"muffin"} [input.style="highratio"]
 * @param {number|string} input.flourG flour weight in grams (> 0)
 * @param {number|string} input.sugarG sugar weight in grams (>= 0)
 * @param {number|string} input.fatG fat (butter/oil) weight in grams (>= 0)
 * @param {number|string} input.eggsG whole eggs weight in grams (>= 0)
 * @param {number|string} input.liquidG added liquid (milk/water) weight in grams (>= 0)
 * @param {number|string} input.bakingPowderG baking powder weight in grams (>= 0)
 * @param {"butter"|"oil"} [input.fatType="butter"]
 */
export function evaluateCakeRatio(input) {
  const i = input || {};
  const styleId = i.style === undefined ? "highratio" : i.style;
  const fatTypeId = i.fatType === undefined ? "butter" : i.fatType;

  if (!Object.hasOwn(CAKE_STYLES, styleId)) {
    throw new RangeError("Unknown cake style: " + styleId);
  }
  if (!Object.hasOwn(FAT_TYPES, fatTypeId)) {
    throw new RangeError("Unknown fat type: " + fatTypeId);
  }

  const style = CAKE_STYLES[styleId];
  const fatType = FAT_TYPES[fatTypeId];

  const flourG = toNumber(i.flourG, { min: -1e9, max: 1e9, fallback: NaN });
  const sugarG = toNumber(i.sugarG, { min: -1e9, max: 1e9, fallback: NaN });
  const fatG = toNumber(i.fatG, { min: -1e9, max: 1e9, fallback: NaN });
  const eggsG = toNumber(i.eggsG, { min: -1e9, max: 1e9, fallback: NaN });
  const liquidG = toNumber(i.liquidG, { min: -1e9, max: 1e9, fallback: NaN });
  const bakingPowderG = toNumber(i.bakingPowderG, { min: -1e9, max: 1e9, fallback: NaN });

  if (!Number.isFinite(flourG) || flourG <= 0) {
    throw new RangeError("Flour mass must be above 0 g");
  }
  if (
    !Number.isFinite(sugarG) || sugarG < 0 ||
    !Number.isFinite(fatG) || fatG < 0 ||
    !Number.isFinite(eggsG) || eggsG < 0 ||
    !Number.isFinite(liquidG) || liquidG < 0 ||
    !Number.isFinite(bakingPowderG) || bakingPowderG < 0
  ) {
    throw new RangeError("Ingredient masses must be 0 g or more");
  }

  const fatWaterG = fatG * fatType.waterFraction;
  const sugarPct = (sugarG / flourG) * 100;
  const fatPct = (fatG / flourG) * 100;
  const bakingPowderPct = (bakingPowderG / flourG) * 100;
  const totalFreeLiquidG = liquidG + eggsG * EGG_WATER_FRACTION + fatWaterG;
  const trueHydrationPct = (totalFreeLiquidG / flourG) * 100;
  const totalLiquidMassG = liquidG + eggsG;
  const eggToFatPct = fatG > 0 ? (eggsG / fatG) * 100 : null;

  const checks = [
    {
      id: "sugar-to-flour",
      name: "Sugar-to-Flour Ratio",
      val: sugarPct.toFixed(0) + "% (target " + style.minSugarPct + "\u2013" + style.maxSugarPct + "%)",
      ok: sugarPct >= style.minSugarPct && sugarPct <= style.maxSugarPct,
      msg:
        sugarPct > style.maxSugarPct
          ? "Excess sugar weakens starch gelatinization and risks center collapse."
          : sugarPct < style.minSugarPct
            ? "Low sugar yields a drier, breadier crumb."
            : "Within structural balance window.",
    },
    {
      id: "egg-to-fat",
      name: "Egg-to-Fat Emulsion Rule (Eggs \u2265 Fat)",
      val: "Eggs " + eggsG + " g vs Fat " + fatG + " g (" + (eggToFatPct !== null ? eggToFatPct.toFixed(0) : "\u221e") + "%)",
      ok: eggsG >= fatG * EGG_TO_FAT_MIN_RATIO,
      msg:
        eggsG < fatG * EGG_TO_FAT_MIN_RATIO
          ? "Fat exceeds egg binding capacity \u2014 risk of curdled batter or greasy, dense streak."
          : "Sufficient egg protein & lecithin to emulsify fat phase.",
    },
    {
      id: "liquid-to-sugar",
      name: "Liquid-to-Sugar Dissolution (Eggs + Liquid \u2265 Sugar)",
      val: Math.round(totalLiquidMassG) + " g liquid+eggs vs " + sugarG + " g sugar",
      ok: totalLiquidMassG >= sugarG * LIQUID_TO_SUGAR_MIN_RATIO,
      msg:
        totalLiquidMassG < sugarG * LIQUID_TO_SUGAR_MIN_RATIO
          ? "Insufficient moisture to dissolve sugar \u2014 expect crusty top and tight, dry crumb."
          : "Adequate solvent to dissolve sucrose and gelatinize starch.",
    },
    {
      id: "baking-powder-ceiling",
      name: "Baking Powder Ceiling (\u2264 4.0% of Flour)",
      val: bakingPowderPct.toFixed(2) + "% (" + bakingPowderG.toFixed(1) + " g / " + flourG + " g flour)",
      ok: bakingPowderPct <= BAKING_POWDER_MAX_PCT,
      msg:
        bakingPowderPct > BAKING_POWDER_MAX_PCT
          ? "Exceeds optimal 4.0% ceiling \u2014 risk of coarse gas tunneling, metallic taste, and post-bake collapse."
          : "Cleanly within optimal expansion ceiling.",
    },
  ];

  const passCount = checks.filter((c) => c.ok).length;
  const totalChecks = checks.length;
  const warnings = checks.filter((c) => !c.ok).map((c) => c.name + ": " + c.msg);

  return {
    style,
    fatType,
    flourG,
    sugarG,
    fatG,
    eggsG,
    liquidG,
    bakingPowderG,
    sugarPct,
    fatPct,
    bakingPowderPct,
    fatWaterG,
    totalFreeLiquidG,
    trueHydrationPct,
    totalLiquidMassG,
    eggToFatPct,
    passCount,
    totalChecks,
    checks,
    warnings,
  };
}
