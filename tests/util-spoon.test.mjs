import test from "node:test";
import assert from "node:assert/strict";
import { toNumber, fmtMass, fmtGrams, round } from "../public/js/core/util.js";
import { approxSpoon, spoonEighths } from "../public/js/core/spoon.js";

test("toNumber clamps and falls back", () => {
  assert.equal(toNumber("12.5"), 12.5);
  assert.equal(toNumber("-4"), 0);
  assert.equal(toNumber("-4", { min: -10 }), -4);
  assert.equal(toNumber("abc", { fallback: 7 }), 7);
  assert.equal(toNumber("", { fallback: 3 }), 3);
  assert.equal(toNumber("Infinity", { fallback: 1 }), 1);
  assert.equal(toNumber("1e999", { fallback: 2 }), 2);
  assert.equal(toNumber(5e12, { max: 100 }), 100);
  assert.equal(toNumber(null, { fallback: 9 }), 9);
  assert.equal(toNumber(undefined), 0);
});

test("round and formatters", () => {
  assert.equal(round(1.2345, 2), 1.23);
  assert.equal(fmtMass(4.26), "4.3");
  assert.equal(fmtMass(20.2), "20");
  assert.equal(fmtMass(20.3), "20.5");
  assert.equal(fmtMass(49.9), "50");
  assert.equal(fmtMass(123.6), "124");
  assert.equal(fmtMass(NaN), "-");
  assert.equal(fmtGrams(9.96), "10.0");
  assert.equal(fmtGrams(10.4), "10");
});

test("approxSpoon", () => {
  assert.equal(approxSpoon(100, "unknown"), "weigh (g)");
  assert.equal(approxSpoon(null, null), "weigh (g)");
  assert.equal(approxSpoon(-1, "salt"), "-");
  assert.equal(approxSpoon(6, "salt"), "\u2248 1 tsp");
  assert.equal(approxSpoon(3, "salt"), "\u2248 1/2 tsp");
  assert.equal(approxSpoon(18, "salt"), "\u2248 1 Tbsp");
  assert.match(approxSpoon(0.3, "soda"), /pinch.*weigh 0\.3 g/);
  assert.match(approxSpoon(0.3, "salt"), /pinch.*scant 1\/4 tsp/);
  assert.match(approxSpoon(4.6, "soda"), /^\u2248 1 tsp$/);
  assert.match(approxSpoon(5, "soda"), /generous 1 tsp \(weigh 5\.0 g\)/);
  assert.equal(approxSpoon(0, "salt"), "-");
  assert.match(approxSpoon(0.1, "salt"), /small pinch/);
});

test("spoonEighths", () => {
  assert.equal(spoonEighths(0), "none");
  assert.equal(spoonEighths(-1), "none");
  assert.equal(spoonEighths(NaN), "none");
  assert.match(spoonEighths(0.05), /pinch/);
  assert.equal(spoonEighths(1), "\u2248 1 tsp");
  assert.equal(spoonEighths(0.5), "\u2248 \u00bd tsp");
  assert.equal(spoonEighths(1.25), "\u2248 1 + \u00bc tsp");
  assert.match(spoonEighths(0.45), /scant/);
});
