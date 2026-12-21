import test from "node:test";
import assert from "node:assert/strict";
import {
  ACID_NV, ACID_ROWS, EXAMPLES, RISE_LEVELS, acidSodaDemand, leaveningPlan, checkPublished, analyzeMix,
} from "../public/js/core/leavening.js";

const close = (a, b, eps = 1e-9) => assert.ok(Math.abs(a - b) < eps, a + " != " + b);
const mix = (o) => analyzeMix({ flourG: 250, flourType: "ap", cocoaG: 0, cocoaType: "natural cocoa", acidsG: {}, riseLevel: 3.2, extraPer100: 0, pubSodaG: 0, pubPowderG: 0, ...o });

test("acid demand: buttermilk + natural cocoa", () => {
  close(acidSodaDemand({ "buttermilk": 245, "natural cocoa": 40 }), 245 * 0.0095 + 40 * 0.025);
  assert.equal(acidSodaDemand({}), 0);
  assert.equal(acidSodaDemand({ "dutch cocoa": 500 }), 0);
  assert.throws(() => acidSodaDemand({ "unicorn tears": 5 }), RangeError);
  assert.throws(() => acidSodaDemand({ "toString": 5 }), RangeError);
});

test("plan with no acid is all powder at the rise level", () => {
  const p = leaveningPlan(250, {}, "cake");
  close(p.soda_g, 0);
  close(p.powder_g, 8); // 3.2 g per 100 g x 250 g
  close(p.powder_tsp, 2);
  close(p.target_powder_equiv_g, 8);
  assert.equal(p.over_target_g, 0);
});

test("soda gas is credited against the powder; extra soda does not count as lift", () => {
  const p = leaveningPlan(250, { "buttermilk": 100 }, "cake");
  close(p.soda_g, 0.95);
  close(p.powder_g, 8 - 0.95 * 3.7);
  const e = leaveningPlan(250, { "buttermilk": 100 }, "cake", 0, 1.5);
  close(e.soda_g, 0.95 + 1.5);
  close(e.powder_g, p.powder_g);
});

test("powder never goes negative; over_target reports the excess", () => {
  const p = leaveningPlan(100, { "cream of tartar": 20 }, "cookie");
  assert.equal(p.powder_g, 0);
  close(p.over_target_g, 20 * 0.45 * 3.7 - 2);
});

test("self-rising flour supplies its own powder", () => {
  const p = leaveningPlan(0, {}, 3.2, 250);
  close(p.built_in_powder_g, 250 * 0.048);
  assert.equal(p.powder_g, 0, "12 g built in already exceeds the 8 g target");
  close(p.over_target_g, 4);
  const q = leaveningPlan(0, {}, 5, 250);
  close(q.powder_g, 12.5 - 12);
  assert.throws(() => leaveningPlan(100, {}, "nope"), RangeError);
});

test("checkPublished", () => {
  const r = checkPublished(250, { "buttermilk": 245 }, 4.6, 0);
  close(r.leftover_soda_g, 4.6 - 2.3275);
  close(r.lift_powder_equiv_per_100g_flour, (100 * 2.3275 * 3.7) / 250);
  const short = checkPublished(250, { "buttermilk": 245 }, 1, 2);
  close(short.leftover_soda_g, 1 - 2.3275);
  close(short.lift_powder_equiv_per_100g_flour, (100 * (1 * 3.7 + 2)) / 250);
  assert.equal(checkPublished(0, {}, 1, 1).lift_powder_equiv_per_100g_flour, null);
});

test("every acid row has a value, and every built-in example analyzes cleanly", () => {
  for (const [key] of ACID_ROWS) assert.ok(key in ACID_NV, key);
  for (const e of EXAMPLES) {
    const r = analyzeMix({
      flourG: e.flour, flourType: "ap", cocoaG: e.cocoa || 0, cocoaType: e.cocoaType || "natural cocoa",
      acidsG: e.acids, riseLevel: e.rise, extraPer100: 0, pubSodaG: e.pub[0], pubPowderG: e.pub[1],
    });
    for (const v of Object.values(r.plan)) assert.ok(Number.isFinite(v), e.name);
    assert.ok(r.published, e.name);
    assert.ok(Number.isFinite(r.published.lift_powder_equiv_per_100g_flour), e.name);
  }
});

test("analyzeMix: self-rising flour, cocoa types and blank flour", () => {
  const sr = mix({ flourType: "sr", flourG: 250 });
  close(sr.plan.built_in_powder_g, 12);
  assert.equal(sr.total, 250);
  const nat = mix({ cocoaG: 60 });
  const dutch = mix({ cocoaG: 60, cocoaType: "dutch cocoa" });
  close(nat.plan.acid_demand_g, 1.5);
  assert.equal(dutch.plan.acid_demand_g, 0);
  assert.match(nat.warnings.join(" "), /natural cocoa/);
  const blank = mix({ flourG: 0 });
  assert.equal(blank.total, 0);
  assert.match(blank.warnings[0], /Enter the flour weight/);
  assert.equal(blank.plan.powder_g, 0);
  assert.equal(blank.sodaPer100, 0);
});

test("analyzeMix: extra soda scales with flour; over-target and high-powder warnings", () => {
  const e = mix({ extraPer100: 1 });
  close(e.plan.soda_g, 2.5);
  const over = mix({ flourG: 100, riseLevel: 2, acidsG: { "cream of tartar": 20 } });
  assert.match(over.warnings.join(" "), /acids alone give/);
  const rich = mix({ riseLevel: 6 });
  assert.match(rich.warnings.join(" "), /above 4\.5%/);
  assert.deepEqual(mix({}).warnings, []);
  assert.deepEqual(mix({ riseLevel: 5 }).warnings, [], "the biscuit preset is not a rich batter");
  assert.deepEqual(mix({ flourType: "sr", riseLevel: 4.9 }).warnings, [], "self-rising flour alone should not trigger the powder warning");
  assert.match(mix({ flourType: "sr", riseLevel: 3.2 }).warnings[0], /self-rising flour's built-in powder/);
  assert.deepEqual(mix({ acidsG: { buttermilk: 0, "sour cream": -5 } }).acids, {});
});

test("analyzeMix: published recipe verdict inputs", () => {
  const r = mix({ acidsG: { buttermilk: 245 }, pubSodaG: 4.6, pubPowderG: 0 });
  assert.ok(r.published.leftover_soda_g > 2);
  assert.equal(r.published.unreactedPctOfSoda, Math.round((100 * (4.6 - 2.3275)) / 4.6));
  assert.equal(mix({}).published, null);
  const noFlour = mix({ flourG: 0, pubSodaG: 2 });
  assert.equal(noFlour.published.lift_powder_equiv_per_100g_flour, null);
  const powderOnly = mix({ pubPowderG: 5 });
  assert.equal(powderOnly.published.unreactedPctOfSoda, 0);
});

test("rise levels", () => assert.deepEqual(RISE_LEVELS, { cookie: 2, cake: 3.2, biscuit: 5 }));
