import test from "node:test";
import assert from "node:assert/strict";
import {
  PANS, REDUCTION_PRESETS, panConversion, reduction, altitudeBand, leavenerAtAltitude, altitudeAdjust, findPan,
} from "../public/js/core/physics.js";

const close = (a, b, eps = 1e-9) => assert.ok(Math.abs(a - b) < eps, a + " != " + b);

test("pan ids are unique and data is sane", () => {
  assert.equal(new Set(PANS.map((p) => p.id)).size, PANS.length);
  for (const p of PANS) assert.ok(p.cups > 0 && p.depthIn > 0 && p.areaIn2 > 0, p.id);
  assert.throws(() => findPan("nope"), RangeError);
});

test("two 8x4 loaves to one 9x13", () => {
  const c = panConversion("loaf-8x4", 2, "rect-9x13", 1);
  close(c.volFrom, 12);
  close(c.volTo, 15);
  close(c.volumeRatio, 1.25);
  close(c.depthRatio, 0.8);
  close(c.areaRatio, 117 / 64);
  assert.equal(c.bakeTime, "Shorten 15\u201330%");
  assert.equal(c.unscaledFillPct, 80);
  assert.equal(c.overflowRisk, false);
});

test("pan conversion: identity, overflow, depth bands and bad counts", () => {
  const same = panConversion("round-9", 1, "round-9", 1);
  close(same.volumeRatio, 1);
  assert.equal(same.bakeTime, "Similar time");
  assert.equal(same.overflowRisk, false);
  const small = panConversion("rect-9x13", 1, "square-8", 1);
  assert.equal(small.overflowRisk, true);
  assert.equal(panConversion("jelly-roll", 1, "loaf-9x5", 1).bakeTime, "Extend 15\u201330%");
  const odd = panConversion("round-8", 0, "round-8", -3);
  close(odd.volumeRatio, 1); // counts below 1 are treated as 1
  assert.equal(panConversion("round-8", NaN, "round-8", 2).volFrom, 6);
  assert.throws(() => panConversion("nope", 1, "round-8", 1), RangeError);
});

test("reduction tare", () => {
  const r = reduction(650, 355, 42);
  assert.equal(r.pullAtG, 692);
  assert.equal(r.lostG, 313);
  close(r.pctLost, (313 / 355) * 100);
  close(r.concentration, 355 / 42);
  assert.equal(r.nothingToReduce, false);
  const none = reduction(0, 100, 150);
  assert.equal(none.lostG, 0);
  assert.equal(none.nothingToReduce, true);
  assert.throws(() => reduction(0, 0, 10), RangeError);
  assert.throws(() => reduction(0, 10, 0), RangeError);
  assert.throws(() => reduction(0, NaN, 10), RangeError);
  for (const p of REDUCTION_PRESETS) {
    assert.ok(p.targetG <= p.rawG, p.id);
    assert.doesNotThrow(() => reduction(500, p.rawG, p.targetG));
  }
});

test("altitude bands follow King Arthur's three ranges", () => {
  assert.equal(altitudeBand(0), -1);
  assert.equal(altitudeBand(2999), -1);
  assert.equal(altitudeBand(3000), 0);
  assert.equal(altitudeBand(4999), 0);
  assert.equal(altitudeBand(5000), 1);
  assert.equal(altitudeBand(6499), 1);
  assert.equal(altitudeBand(6500), 2);
  assert.equal(altitudeBand(12000), 2);
});

test("leavener chart rows match King Arthur's published values", () => {
  const rows = { 1: [7 / 8, 1 / 2, 1 / 4], 1.5: [1.25, 0.75, 0.5], 2: [1.5, 1, 0.75], 2.5: [1.75, 1.25, 1], 3: [2, 1.25, 1], 3.5: [2.5, 1.5, 1], 4: [2.5, 1.5, 1] };
  for (const [tsp, vals] of Object.entries(rows)) {
    vals.forEach((v, band) => close(leavenerAtAltitude(Number(tsp), [3000, 5000, 6500][band]), v, 1e-12));
    close(leavenerAtAltitude(Number(tsp), 1000), Number(tsp)); // sea level untouched
  }
});

test("leavener interpolation is monotonic and bounded; extremes scale proportionally", () => {
  for (const feet of [3000, 5000, 7000]) {
    let prev = 0;
    for (let tsp = 0.05; tsp <= 6; tsp += 0.05) {
      const v = leavenerAtAltitude(tsp, feet);
      assert.ok(v >= prev - 1e-12, "monotonic at " + tsp + " tsp, " + feet + " ft");
      assert.ok(v <= tsp + 1e-12, "never more than sea level");
      prev = v;
    }
  }
  close(leavenerAtAltitude(1.25, 5000), 0.625); // halfway between 0.5 and 0.75
  close(leavenerAtAltitude(0.5, 7000), 0.125); // below 1 tsp scales the 1 tsp ratio
  close(leavenerAtAltitude(8, 5000), 3); // above 4 tsp scales the 4 tsp ratio
  assert.equal(leavenerAtAltitude(0, 5000), 0);
  assert.equal(leavenerAtAltitude(-1, 5000), 0);
  assert.equal(leavenerAtAltitude(NaN, 5000), 0);
});

const base = { ovenF: 350, flourG: 250, powderG: 8, sodaG: 2.3, sugarG: 200, liquidG: 150, leaveners: "powder" };

test("sea level changes nothing", () => {
  const a = altitudeAdjust({ ...base, feet: 0 });
  assert.equal(a.tempAddF, 0);
  assert.equal(a.powder.to, 8);
  assert.equal(a.soda.to, 2.3);
  assert.equal(a.flour.to, 250);
  assert.equal(a.sugar.to, 200);
  assert.equal(a.liquid.to, 150);
  assert.equal(a.bakeTime, "No change");
  close(a.boilF, 212);
});

test("5,000 ft: powder halves per chart (2 tsp -> 1 tsp), soda kept, other adjustments", () => {
  const a = altitudeAdjust({ ...base, feet: 5000 });
  close(a.powder.to, 4);
  close(a.powder.keep, 0.5);
  assert.equal(a.soda.to, 2.3);
  assert.equal(a.soda.cut, false);
  assert.equal(a.tempAddF, 15);
  assert.equal(a.ovenToF, 365);
  assert.equal(a.flour.to, 250 + 16); // +1 Tbsp at 3,500 and +1 per further 1,500 ft
  close(a.sugar.to, 200 - 12.5);
  close(a.liquid.to, 150 + 22 + 15);
  close(a.boilF, 212 - 9);
  assert.match(a.bakeTime, /Shorten/);
});

test("hand-computed leavener amounts in the non-proportional part of the chart", () => {
  // 8 g powder = 2 tsp; at 4,000 ft the chart says 1 1/2 tsp = 6 g (a wrong g-per-tsp wiring would give 6.3 g)
  close(altitudeAdjust({ ...base, feet: 4000 }).powder.to, 6.0);
  // 9.2 g soda = 2 tsp; 1 1/2 tsp = 6.9 g
  const both = altitudeAdjust({ ...base, feet: 4000, sodaG: 9.2, leaveners: "both" });
  close(both.soda.to, 6.9);
  close(altitudeAdjust({ ...base, feet: 4000, powderG: 12 }).powder.to, 8.0); // 3 tsp -> 2 tsp
});

test("both-leaveners mode also cuts soda per the chart", () => {
  const a = altitudeAdjust({ ...base, feet: 7000, leaveners: "both" });
  assert.equal(a.soda.cut, true);
  assert.ok(a.soda.to < 2.3);
  close(a.soda.to, leavenerAtAltitude(2.3 / 4.6, 7000) * 4.6);
  assert.equal(a.tempAddF, 25);
});

test("altitude edge cases: zero amounts, top of range, beyond chart", () => {
  const z = altitudeAdjust({ ...base, feet: 6000, powderG: 0, sodaG: 0, sugarG: 0, liquidG: 0, flourG: 0 });
  assert.equal(z.powder.to, 0);
  assert.equal(z.powder.keep, 1);
  assert.equal(z.sugar.to, 0);
  assert.ok(Number.isFinite(z.soda.keep));
  const top = altitudeAdjust({ ...base, feet: 12000 });
  assert.equal(top.warnings.length, 1);
  assert.ok(Number.isFinite(top.liquid.to) && top.liquid.to > 150);
  assert.equal(altitudeAdjust({ ...base, feet: 8000 }).warnings.length, 0);
  // flour: nothing below 3,500 ft even though temp/sugar/liquid start at 3,000 ft
  const mid = altitudeAdjust({ ...base, feet: 3200 });
  assert.equal(mid.flour.to, 250);
  assert.equal(mid.tempAddF, 15);
});
