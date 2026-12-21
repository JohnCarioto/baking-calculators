import test from "node:test";
import assert from "node:assert/strict";
import {
  BAKING_POWDER_MAX_PCT,
  BUTTER_WATER_FRACTION,
  CAKE_STYLES,
  EGG_TO_FAT_MIN_RATIO,
  EGG_WATER_FRACTION,
  FAT_TYPES,
  LIQUID_TO_SUGAR_MIN_RATIO,
  evaluateCakeRatio,
} from "../public/js/core/cake-ratio.js";

const close = (a, b, eps = 1e-9) => assert.ok(Math.abs(a - b) < eps, a + " != " + b);

const BASE = {
  style: "highratio",
  flourG: 250,
  sugarG: 275,
  fatG: 125,
  eggsG: 150,
  liquidG: 200,
  bakingPowderG: 8,
  fatType: "butter",
};

test("hand-checked balanced high-ratio cake passes all 4 checks", () => {
  const r = evaluateCakeRatio(BASE);
  assert.equal(r.passCount, 4);
  assert.equal(r.totalChecks, 4);
  assert.deepEqual(r.warnings, []);
  close(r.sugarPct, 110);
  close(r.fatPct, 50);
  close(r.bakingPowderPct, 3.2);
  close(r.fatWaterG, 125 * BUTTER_WATER_FRACTION);
  close(r.totalFreeLiquidG, 200 + 150 * EGG_WATER_FRACTION + 125 * BUTTER_WATER_FRACTION);
  close(r.trueHydrationPct, (r.totalFreeLiquidG / 250) * 100);
  close(r.totalLiquidMassG, 350);
  close(r.eggToFatPct, 120);
});

test("each rule flags accurately across boundaries and styles", () => {
  // Exported constants match documented thresholds
  assert.equal(EGG_TO_FAT_MIN_RATIO, 0.9);
  assert.equal(LIQUID_TO_SUGAR_MIN_RATIO, 0.95);
  assert.equal(BAKING_POWDER_MAX_PCT, 4.05);
  assert.equal(Object.keys(CAKE_STYLES).length, 4);
  assert.equal(Object.keys(FAT_TYPES).length, 2);

  // Pound cake max sugar is 105%, so 110% flags
  const poundHigh = evaluateCakeRatio({ ...BASE, style: "pound" });
  assert.equal(poundHigh.checks[0].ok, false);
  assert.match(poundHigh.checks[0].msg, /Excess sugar/);

  // Muffin min sugar is 35%, so 50 g / 250 g = 20% flags low sugar
  const muffinLow = evaluateCakeRatio({ ...BASE, style: "muffin", sugarG: 50 });
  assert.equal(muffinLow.checks[0].ok, false);
  assert.match(muffinLow.checks[0].msg, /Low sugar/);

  // Egg-to-fat violation
  const lowEgg = evaluateCakeRatio({ ...BASE, eggsG: 100, fatG: 125 });
  assert.equal(lowEgg.checks[1].ok, false);

  // Liquid-to-sugar violation
  const dry = evaluateCakeRatio({ ...BASE, liquidG: 50, eggsG: 150, sugarG: 275 });
  assert.equal(dry.checks[2].ok, false);

  // Baking powder ceiling violation (> 4.05%)
  const overBP = evaluateCakeRatio({ ...BASE, bakingPowderG: 10.5 });
  assert.equal(overBP.checks[3].ok, false);

  // Oil fat type contributes 0 water; 0 fat gives null eggToFatPct and passes egg-to-fat rule
  const oilZeroFat = evaluateCakeRatio({ ...BASE, fatType: "oil", fatG: 0 });
  assert.equal(oilZeroFat.fatWaterG, 0);
  assert.equal(oilZeroFat.eggToFatPct, null);
  assert.equal(oilZeroFat.checks[1].ok, true);
  assert.match(oilZeroFat.checks[1].val, /\u221e/);
});

test("invalid inputs throw RangeError", () => {
  assert.throws(() => evaluateCakeRatio({ ...BASE, style: "sponge" }), RangeError);
  assert.throws(() => evaluateCakeRatio({ ...BASE, fatType: "lard" }), RangeError);
  assert.throws(() => evaluateCakeRatio({ ...BASE, flourG: 0 }), RangeError);
  assert.throws(() => evaluateCakeRatio({ ...BASE, flourG: -10 }), RangeError);
  assert.throws(() => evaluateCakeRatio({ ...BASE, sugarG: -1 }), RangeError);
  assert.throws(() => evaluateCakeRatio({ ...BASE, flourG: "" }), RangeError);
});
