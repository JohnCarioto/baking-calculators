import test from "node:test";
import assert from "node:assert/strict";
import { PREFERMENT_PRESETS, SEED_STARTER_FRACTION, calculatePreferment } from "../public/js/core/preferment.js";

const close = (a, b, eps = 1e-9) => assert.ok(Math.abs(a - b) < eps, a + " != " + b);

test("hand-checked liquid levain build", () => {
  const r = calculatePreferment({
    totalFlourG: 1000,
    overallHydrationPct: 72,
    saltPct: 2,
    yeastPct: 0,
    prefermentFlourPct: 20,
    prefermentHydrationPct: 100,
  });
  close(r.totalWaterG, 720);
  close(r.totalSaltG, 20);
  close(r.totalYeastG, 0);
  close(r.prefermentFlourG, 200);
  close(r.prefermentWaterG, 200);
  close(r.prefermentTotalG, 400);
  close(r.seedStarterG, 200 * SEED_STARTER_FRACTION);
  close(r.remainingFlourG, 800);
  close(r.remainingWaterG, 520);
  close(r.totalDoughG, 1740);
  assert.equal(r.flourExceeded, false);
  assert.equal(r.waterExceeded, false);
  assert.deepEqual(r.warnings, []);
});

test("waterExceeded and flourExceeded expose raw negative values and warnings without clamping", () => {
  // 50% preferment flour at 160% hydration = 800 g water vs 700 g total dough water -> -100 g remaining
  const wet = calculatePreferment({
    totalFlourG: 1000,
    overallHydrationPct: 70,
    saltPct: 2,
    yeastPct: 0,
    prefermentFlourPct: 50,
    prefermentHydrationPct: 160,
  });
  assert.equal(wet.waterExceeded, true);
  assert.equal(wet.flourExceeded, false);
  close(wet.remainingWaterG, -100);
  close(wet.remainingFlourG, 500);
  assert.equal(wet.warnings.length, 1);
  assert.match(wet.warnings[0], /exceeds total dough water/);

  // 120% preferment flour share -> -200 g remaining flour and also exceeds water
  const overFlour = calculatePreferment({
    totalFlourG: 1000,
    overallHydrationPct: 70,
    saltPct: 2,
    yeastPct: 0,
    prefermentFlourPct: 120,
    prefermentHydrationPct: 50,
  });
  assert.equal(overFlour.flourExceeded, true);
  assert.equal(overFlour.waterExceeded, false);
  close(overFlour.remainingFlourG, -200);
  close(overFlour.remainingWaterG, 100);
  assert.equal(overFlour.warnings.length, 1);
  assert.match(overFlour.warnings[0], /exceeds total formula flour/);
});

test("legitimate zeros stay 0, presets work, invalid inputs throw RangeError", () => {
  const zeroSalt = calculatePreferment({
    totalFlourG: 500,
    overallHydrationPct: 65,
    saltPct: 0,
    yeastPct: 0,
    prefermentFlourPct: 0,
    prefermentHydrationPct: 0,
  });
  close(zeroSalt.totalSaltG, 0);
  close(zeroSalt.prefermentTotalG, 0);
  close(zeroSalt.remainingFlourG, 500);

  for (const p of PREFERMENT_PRESETS) {
    const r = calculatePreferment({
      totalFlourG: 1000,
      overallHydrationPct: 72,
      saltPct: 2,
      yeastPct: 0.2,
      prefermentFlourPct: p.prefermentFlourPct,
      prefermentHydrationPct: p.prefermentHydrationPct,
    });
    assert.equal(r.waterExceeded, false, p.id);
    assert.equal(r.flourExceeded, false, p.id);
  }

  assert.throws(() => calculatePreferment({ totalFlourG: 0, overallHydrationPct: 70, saltPct: 2, yeastPct: 0, prefermentFlourPct: 20, prefermentHydrationPct: 100 }), RangeError);
  assert.throws(() => calculatePreferment({ totalFlourG: 1000, overallHydrationPct: -5, saltPct: 2, yeastPct: 0, prefermentFlourPct: 20, prefermentHydrationPct: 100 }), RangeError);
  assert.throws(() => calculatePreferment({ totalFlourG: "", overallHydrationPct: 70, saltPct: 2, yeastPct: 0, prefermentFlourPct: 20, prefermentHydrationPct: 100 }), RangeError);
});
