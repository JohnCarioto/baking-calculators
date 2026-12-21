import test from "node:test";
import assert from "node:assert/strict";
import { butterBalance, predictTexture, PHASES, BUTTER_TYPES, RESTORE_PRESETS } from "../public/js/core/fat-phase.js";

const close = (a, b, eps = 1e-9) => assert.ok(Math.abs(a - b) < eps, a + " != " + b);
const base = { butterG: 227, butterType: "us", phase: "brown", restoreFrac: 0.72, swapType: "none", swapPct: 0, swapMode: "fatEq" };

test("227 g US butter, browned, standard restore", () => {
  const r = butterBalance(base);
  close(r.baselineFat, 227 * 0.81);
  close(r.totalFat, 227 * 0.81);
  close(r.totalWaterLost, 227 * 0.17 * 0.9);
  close(r.waterToAdd, 227 * 0.17 * 0.9 * 0.72);
  assert.equal(Math.round(r.waterToAdd), 25);
  assert.equal(Math.round(butterBalance({ ...base, restoreFrac: 0.43 }).waterToAdd), 15);
  assert.equal(butterBalance({ ...base, restoreFrac: 0 }).waterToAdd, 0);
  close(butterBalance({ ...base, restoreFrac: 1 }).waterToAdd, r.totalWaterLost);
  assert.match(r.warnings[0], /Safety/);
});

test("restore presets cover 0 to 1", () => {
  assert.deepEqual(RESTORE_PRESETS.map((p) => p.frac), [0.72, 0.43, 1, 0]);
});

test("water loss rises with heat; soft butter loses none", () => {
  const losses = ["soft", "slurry", "melted", "simmer", "brown"].map((phase) => butterBalance({ ...base, phase }).totalWaterLost);
  assert.equal(losses[0], 0);
  for (let i = 1; i < losses.length; i++) assert.ok(losses[i] > losses[i - 1]);
  assert.equal(butterBalance({ ...base, phase: "soft" }).warnings.length, 0);
});

test("butter types change fat and water", () => {
  for (const t of BUTTER_TYPES) {
    const r = butterBalance({ ...base, butterType: t.id });
    close(r.baselineFat, 227 * t.fat);
    close(r.totalWaterLost, 227 * t.water * 0.9);
  }
});

test("fat-equivalent swap keeps total fat constant; 1:1 swap adds fat", () => {
  for (const swapType of ["shortening", "oil", "coconut", "ghee"]) {
    for (const swapPct of [0, 25, 50, 100]) {
      const eq = butterBalance({ ...base, swapType, swapPct });
      close(eq.totalFat, eq.baselineFat, 1e-9);
      close(eq.extraFat, 0, 1e-9);
      const one = butterBalance({ ...base, swapType, swapPct, swapMode: "mass1to1" });
      close(one.extraFat, 227 * (swapPct / 100) * (1 - 0.81), 1e-9);
    }
  }
  const half = butterBalance({ ...base, swapType: "oil", swapPct: 50 });
  close(half.keptG, 113.5);
  close(half.secondaryG, 113.5 * 0.81);
  // water that left with the replaced butter counts as lost, plus the kept butter's evaporation
  close(half.totalWaterLost, 113.5 * 0.17 * 0.9 + 113.5 * 0.17);
  assert.match(half.warnings.join(" "), /liquid oil/);
  const big = butterBalance({ ...base, swapType: "shortening", swapPct: 100, swapMode: "mass1to1" });
  assert.match(big.warnings.join(" "), /1:1 mass swap adds 43 g/);
});

test("swapType none ignores swapPct", () => {
  const r = butterBalance({ ...base, swapPct: 80 });
  assert.equal(r.swapPct, 0);
  close(r.totalFat, r.baselineFat);
});

test("edge inputs: zero butter, clamped percentages, unknown ids", () => {
  const z = butterBalance({ ...base, butterG: 0 });
  assert.equal(z.waterToAdd, 0);
  assert.equal(z.extraFatPct, 0);
  assert.equal(butterBalance({ ...base, butterG: -50 }).baselineFat, 0);
  assert.equal(butterBalance({ ...base, swapType: "oil", swapPct: 500 }).swapPct, 100);
  assert.equal(butterBalance({ ...base, swapType: "oil", swapPct: -5 }).swapPct, 0);
  close(butterBalance({ ...base, restoreFrac: 7 }).restoreFrac, 1);
  assert.throws(() => butterBalance({ ...base, butterType: "x" }), RangeError);
  assert.throws(() => butterBalance({ ...base, phase: "x" }), RangeError);
  assert.throws(() => butterBalance({ ...base, swapType: "lard" }), RangeError);
});

const tex = { phase: "brown", brownSugarPct: 60, ovenF: 375, chillMin: 60, flour: "hybrid", extraFat: 0, restoreFrac: 0.72, swapType: "none", swapPct: 0 };

test("texture scores are 5-98 and move in the expected direction", () => {
  const t = predictTexture(tex);
  for (const k of ["spread", "chew", "crisp", "brown"]) assert.ok(t[k] >= 5 && t[k] <= 98, k);
  assert.ok(typeof t.profile === "string" && t.profile.length > 10);
  assert.ok(predictTexture({ ...tex, ovenF: 325 }).spread > t.spread, "cooler oven spreads more");
  assert.ok(predictTexture({ ...tex, chillMin: 0 }).spread > t.spread, "chilling reduces spread");
  assert.ok(predictTexture({ ...tex, brownSugarPct: 100 }).chew > t.chew, "more brown sugar is chewier");
  assert.ok(predictTexture({ ...tex, flour: "bread" }).chew > predictTexture({ ...tex, flour: "cake" }).chew);
  assert.ok(predictTexture({ ...tex, swapType: "oil", swapPct: 100 }).spread > t.spread);
  assert.ok(predictTexture({ ...tex, swapType: "shortening", swapPct: 100 }).spread < t.spread);
  assert.ok(predictTexture({ ...tex, swapType: "ghee", swapPct: 100 }).brown > t.brown);
  assert.ok(predictTexture({ ...tex, restoreFrac: 0 }).chew < t.chew, "no water restore lowers chew for browned butter");
});

test("texture clamps extremes and tolerates out-of-range input", () => {
  const hot = predictTexture({ ...tex, ovenF: 1000, brownSugarPct: 5000, chillMin: 720 });
  for (const k of ["spread", "chew", "crisp", "brown"]) assert.ok(hot[k] <= 98 && hot[k] >= 5);
  const cold = predictTexture({ ...tex, ovenF: -500, brownSugarPct: -50, extraFat: -9 });
  for (const k of ["spread", "chew", "crisp", "brown"]) assert.ok(cold[k] <= 98 && cold[k] >= 5);
  assert.throws(() => predictTexture({ ...tex, phase: "nope" }), RangeError);
  assert.ok(Object.keys(PHASES).length === 5);
});
