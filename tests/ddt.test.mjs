import test from "node:test";
import assert from "node:assert/strict";
import {
  DEFAULT_INPUTS,
  ICE_LATENT_EQUIV_C,
  cToF,
  calculateDdt,
  convertDdtInputs,
  deltaCToF,
  deltaFToC,
  fToC,
} from "../public/js/core/ddt.js";

const close = (a, b, eps = 1e-9) => assert.ok(Math.abs(a - b) < eps, a + " != " + b);

test("hand-checked 3-factor straight dough and 4-factor preferment", () => {
  const s = calculateDdt({ unit: "F", ddt: 76, room: 70, flour: 68, friction: 15, usePreferment: false, waterG: 350, tap: 60 });
  assert.equal(s.factor, 3);
  close(s.requiredWater, 75);
  close(s.requiredWaterC, fToC(75));
  assert.equal(s.status, "normal");
  assert.equal(s.iceStatus, "no_ice");
  assert.equal(s.iceG, 0);

  const p = calculateDdt({ unit: "F", ddt: 76, room: 70, flour: 68, friction: 15, usePreferment: true, preferment: 72, waterG: 350, tap: 60 });
  assert.equal(p.factor, 4);
  close(p.requiredWater, 79);
});

test("legitimate 0 values stay 0 instead of falling back to defaults", () => {
  const zeroFric = calculateDdt({ unit: "F", ddt: 76, room: 70, flour: 68, friction: 0, waterG: 350, tap: 60 });
  close(zeroFric.friction, 0);
  close(zeroFric.requiredWater, 3 * 76 - 70 - 68 - 0); // 90 degF, not 75

  const zeroStr = calculateDdt({ unit: "C", ddt: "24", room: "0", flour: "20", friction: "0", waterG: 350, tap: "15" });
  close(zeroStr.room, 0);
  close(zeroStr.friction, 0);
  close(zeroStr.requiredWater, 3 * 24 - 0 - 20 - 0); // 52 degC
});

test("unit-appropriate defaults and bidirectional conversion", () => {
  close(DEFAULT_INPUTS.C.ddt, 24.4);
  close(DEFAULT_INPUTS.C.friction, 8.3);
  const toC = convertDdtInputs(DEFAULT_INPUTS.F, "F", "C");
  assert.deepEqual(toC, DEFAULT_INPUTS.C);
  const backF = convertDdtInputs(toC, "C", "F");
  assert.ok(Math.abs(backF.ddt - DEFAULT_INPUTS.F.ddt) <= 0.2);
  assert.ok(Math.abs(backF.friction - DEFAULT_INPUTS.F.friction) <= 0.2);
  close(cToF(0), 32);
  close(fToC(212), 100);
  close(deltaFToC(18), 10);
  close(deltaCToF(10), 18);
});

test("ice-water latent heat blend and impossible cases", () => {
  // Celsius mode: DDT=22, room=26, flour=25, fric=10 -> reqW = 66 - 61 = 5 degC; tap = 20 degC
  const ice = calculateDdt({ unit: "C", ddt: 22, room: 26, flour: 25, friction: 10, waterG: 400, tap: 20 });
  close(ice.requiredWaterC, 5);
  assert.equal(ice.iceStatus, "use_ice");
  const expectedFrac = (20 - 5) / (20 + ICE_LATENT_EQUIV_C);
  close(ice.iceFraction, expectedFrac);
  close(ice.iceG, 400 * expectedFrac);
  close(ice.tapWaterG, 400 - 400 * expectedFrac);

  // Below freezing -> impossible
  const cold = calculateDdt({ unit: "C", ddt: 20, room: 32, flour: 30, friction: 15, waterG: 350, tap: 15 });
  assert.equal(cold.status, "below_freezing");
  assert.equal(cold.impossible, true);
  assert.equal(cold.iceStatus, "below_freezing");
  assert.equal(cold.iceG, null);
  assert.ok(cold.warnings.length > 0);

  // Above boiling -> impossible
  const hot = calculateDdt({ unit: "C", ddt: 40, room: 5, flour: 5, friction: 0, waterG: 350, tap: 15 });
  assert.equal(hot.status, "above_boiling");
  assert.equal(hot.impossible, true);
  assert.equal(hot.iceStatus, "above_boiling");
  assert.equal(hot.iceG, null);

  // Warm water yeast caution
  const warm = calculateDdt({ unit: "C", ddt: 28, room: 18, flour: 18, friction: 2, waterG: 350, tap: 15 });
  assert.equal(warm.status, "warm");
  assert.equal(warm.impossible, false);
  assert.match(warm.warnings[0], /49/);

  // Tap at/below freezing
  const tapCold = calculateDdt({ unit: "C", ddt: 24, room: 21, flour: 20, friction: 8, waterG: 350, tap: 0 });
  assert.equal(tapCold.iceStatus, "tap_freezing");
  assert.ok(tapCold.warnings.length > 0);
});

test("invalid inputs throw RangeError", () => {
  assert.throws(() => calculateDdt({ unit: "K", ddt: 24, room: 20, flour: 20, friction: 5 }), RangeError);
  assert.throws(() => calculateDdt({ unit: "F", ddt: 76, room: 70, flour: 68, friction: -1 }), RangeError);
  assert.throws(() => calculateDdt({ unit: "F", ddt: 76, room: 70, flour: 68, friction: 10, waterG: 0 }), RangeError);
  assert.throws(() => calculateDdt({ unit: "F", ddt: "", room: 70, flour: 68, friction: 10 }), RangeError);
  assert.throws(() => convertDdtInputs(DEFAULT_INPUTS.F, "F", "K"), RangeError);
});
