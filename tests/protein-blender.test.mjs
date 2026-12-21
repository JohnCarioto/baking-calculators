import test from "node:test";
import assert from "node:assert/strict";
import { FLOURS, PROTEIN_PRESETS, blendFlour, findFlour } from "../public/js/core/protein-blender.js";

const close = (a, b, eps = 1e-9) => assert.ok(Math.abs(a - b) < eps, a + " != " + b);

test("hand-checked AP + bread flour blend for 11.9% target", () => {
  const r = blendFlour({ totalMassG: 280, targetProteinPct: 11.9, lowId: "standard-ap", highId: "bread" });
  assert.equal(r.ok, true);
  assert.equal(r.error, null);
  assert.deepEqual(r.warnings, []);
  const expectedHighFrac = (11.9 - 10.5) / (12.7 - 10.5);
  close(r.highFraction, expectedHighFrac);
  close(r.lowFraction, 1 - expectedHighFrac);
  close(r.highMassG, 280 * expectedHighFrac);
  close(r.lowMassG, 280 * (1 - expectedHighFrac));
  close(r.lowMassG + r.highMassG, 280);
  assert.match(r.note, /Blended wheat flours/);
});

test("legitimate zero target stays 0 and does not fall back to default", () => {
  const r = blendFlour({ totalMassG: 200, targetProteinPct: 0, lowId: "cornstarch", highId: "standard-ap" });
  assert.equal(r.ok, true);
  close(r.targetProteinPct, 0);
  close(r.lowFraction, 1);
  close(r.highFraction, 0);
  close(r.lowMassG, 200);
  close(r.highMassG, 0);
  assert.equal(r.warnings.length, 1);
  assert.match(r.warnings[0], /Cornstarch is above 15%/);
});

test("string '0' target stays 0 and vital wheat gluten note triggers", () => {
  const z = blendFlour({ totalMassG: "100", targetProteinPct: "0", lowId: "cornstarch", highId: "cake" });
  assert.equal(z.ok, true);
  close(z.lowMassG, 100);

  const vwg = blendFlour({ totalMassG: 500, targetProteinPct: 14.0, lowId: "standard-ap", highId: "vital-wheat-gluten" });
  assert.equal(vwg.ok, true);
  assert.match(vwg.note, /Vital wheat gluten/);
});

test("structured errors for invalid combinations instead of silent return", () => {
  const same = blendFlour({ totalMassG: 280, targetProteinPct: 10.5, lowId: "standard-ap", highId: "standard-ap" });
  assert.equal(same.ok, false);
  assert.match(same.error, /strictly below/);

  const inverted = blendFlour({ totalMassG: 280, targetProteinPct: 11.0, lowId: "bread", highId: "standard-ap" });
  assert.equal(inverted.ok, false);
  assert.match(inverted.error, /strictly below/);

  const tooHigh = blendFlour({ totalMassG: 280, targetProteinPct: 15.0, lowId: "standard-ap", highId: "bread" });
  assert.equal(tooHigh.ok, false);
  assert.match(tooHigh.error, /outside the blend range/);

  const tooLow = blendFlour({ totalMassG: 280, targetProteinPct: 8.0, lowId: "standard-ap", highId: "bread" });
  assert.equal(tooLow.ok, false);
  assert.match(tooLow.error, /outside the blend range/);

  for (const badMass of [0, -10, "", NaN]) {
    const res = blendFlour({ totalMassG: badMass, targetProteinPct: 11.5, lowId: "standard-ap", highId: "bread" });
    assert.equal(res.ok, false);
    assert.match(res.error, /above 0 g/);
  }
  for (const badTarget of [-1, 101, "", NaN]) {
    const res = blendFlour({ totalMassG: 280, targetProteinPct: badTarget, lowId: "standard-ap", highId: "bread" });
    assert.equal(res.ok, false);
    assert.match(res.error, /between 0% and 100%/);
  }
});

test("presets and flour lookup", () => {
  assert.equal(FLOURS.length, 10);
  for (const p of PROTEIN_PRESETS) {
    const r = blendFlour({ totalMassG: 280, targetProteinPct: p.targetPct, lowId: p.lowId, highId: p.highId });
    assert.equal(r.ok, true, p.id);
    assert.deepEqual(r.warnings, [], p.id);
  }
  assert.throws(() => findFlour("mystery"), RangeError);
  assert.throws(() => blendFlour({ totalMassG: 280, targetProteinPct: 11, lowId: "nope", highId: "bread" }), RangeError);
});
