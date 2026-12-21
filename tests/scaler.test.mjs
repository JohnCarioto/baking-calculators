import test from "node:test";
import assert from "node:assert/strict";
import {
  EXAMPLE_FORMULAS, BROWNED_BUTTER_LOSS, baseFlour, netDoughMass, validateFormula,
  scaleFormula, scaleForFlour, scaleForYield, formulaToText,
} from "../public/js/core/scaler.js";

const byId = (id) => EXAMPLE_FORMULAS.find((f) => f.id === id);
const close = (a, b, eps = 1e-9) => assert.ok(Math.abs(a - b) < eps, a + " != " + b);

test("browned-butter loss is 17% water x 90% evaporated", () => close(BROWNED_BUTTER_LOSS, 0.153));

test("every built-in example is valid and scales", () => {
  for (const f of EXAMPLE_FORMULAS) {
    assert.deepEqual(validateFormula(f), [], f.id);
    const r = scaleFormula(f, 1, f.unitG);
    assert.ok(r.netDough > 0 && r.yieldUnits > 0, f.id);
    close(r.flourG, baseFlour(f));
    close(r.doughPct, (netDoughMass(f) / baseFlour(f)) * 100);
  }
});

test("sandwich loaf baker's percentages", () => {
  const f = byId("sandwich-loaf");
  const r = scaleFormula(f, 1, 500);
  assert.equal(r.rows[0].pct, 100);
  close(r.rows[1].pct, 66); // water
  close(r.rows[3].pct, 2); // salt
  close(r.netDough, 900);
  close(r.yieldUnits, 1.8);
});

test("browned butter lowers net dough; finishes and optional items are excluded from yield", () => {
  const f = byId("brown-butter-cookies");
  const nonExtra = f.items.filter((i) => i.tag !== "finish" && i.tag !== "optional").reduce((s, i) => s + i.grams, 0);
  close(netDoughMass(f), nonExtra - 227 * BROWNED_BUTTER_LOSS);
  const r = scaleFormula(f, 2, 40);
  close(r.finishTotal, (60 + 2) * 2);
  close(r.evapLoss, 227 * 2 * BROWNED_BUTTER_LOSS);
  close(r.totalBatch, r.netDough + r.finishTotal);
  close(r.netDough, netDoughMass(f) * 2);
  close(r.yieldUnits, (netDoughMass(f) * 2) / 40);
});

test("scale conversions round-trip", () => {
  for (const f of EXAMPLE_FORMULAS) {
    const s = scaleForFlour(f, baseFlour(f) * 1.7);
    close(s, 1.7);
    const y = scaleFormula(f, s, f.unitG).yieldUnits;
    close(scaleForYield(f, y, f.unitG), s, 1e-9);
  }
  const f = byId("creamed-cookies");
  close(scaleForYield(f, 24, 40) * netDoughMass(f), 24 * 40);
});

test("warnings at batch-size extremes", () => {
  const f = byId("creamed-cookies");
  assert.equal(scaleFormula(f, 1, 40).warnings.length, 0);
  assert.match(scaleFormula(f, 0.25, 40).warnings[0], /Small batch/);
  assert.match(scaleFormula(f, 3, 40).warnings[0], /Large batch/);
});

test("invalid formulas and inputs are rejected, not turned into NaN", () => {
  assert.ok(validateFormula(null).length);
  assert.ok(validateFormula({ items: [] }).length);
  const noFlour = { name: "x", items: [{ name: "Water", grams: 100, tag: "" }] };
  assert.match(validateFormula(noFlour)[0], /flour/);
  assert.throws(() => scaleFormula(noFlour, 1, 10), RangeError);
  const zeroFlour = { name: "x", items: [{ name: "Flour", grams: 0, flour: true, tag: "" }] };
  assert.ok(validateFormula(zeroFlour).length);
  const finishFlour = { name: "x", items: [{ name: "Dusting flour", grams: 10, flour: true, tag: "finish" }] };
  assert.ok(validateFormula(finishFlour).length, "a finish-tagged flour cannot be the 100% base");
  const neg = { name: "x", items: [{ name: "Flour", grams: 100, flour: true, tag: "" }, { name: "Salt", grams: -2, tag: "" }] };
  assert.match(validateFormula(neg)[0], /0 g or more/);
  const nan = { name: "x", items: [{ name: "Flour", grams: 100, flour: true, tag: "" }, { name: "Salt", grams: NaN, tag: "" }] };
  assert.ok(validateFormula(nan).length);
  const badTag = { name: "x", items: [{ name: "Flour", grams: 100, flour: true, tag: "bogus" }] };
  assert.match(validateFormula(badTag)[0], /Unknown ingredient tag/);
  const f = byId("sandwich-loaf");
  for (const bad of [0, -1, NaN, Infinity]) {
    assert.throws(() => scaleFormula(f, bad, 10), RangeError);
    assert.throws(() => scaleFormula(f, 1, bad), RangeError);
  }
});

test("a formula with only zero-mass dough besides flour still yields; extra-only formula has no net dough", () => {
  const f = { name: "x", items: [{ name: "Flour", grams: 100, flour: true, tag: "" }] };
  const r = scaleFormula(f, 1, 50);
  assert.equal(r.yieldUnits, 2);
  const g = { name: "y", items: [{ name: "Flour", grams: 100, flour: true, tag: "" }, { name: "Glaze", grams: 20, tag: "finish" }] };
  assert.equal(scaleFormula(g, 1, 50).finishTotal, 20);
});

test("formula names with HTML stay plain text", () => {
  const f = structuredClone(byId("sandwich-loaf"));
  f.name = "<img src=x onerror=alert(1)>";
  assert.ok(formulaToText(f, 1).startsWith("<img src=x onerror=alert(1)> (1.00\u00d7"));
});

test("formulaToText refuses invalid formulas instead of printing NaN/Infinity", () => {
  assert.throws(() => formulaToText({ name: "x", items: [{ name: "Water", grams: 5, tag: "" }] }, 1), RangeError);
  assert.throws(() => formulaToText({ name: "x", items: [{ name: "Flour", grams: 0, flour: true, tag: "" }] }, 1), RangeError);
});

test("formulaToText lists every item with tags", () => {
  const t = formulaToText(byId("brown-butter-cookies"), 1.5);
  assert.match(t, /^Brown-butter chocolate chunk cookies \(1\.50\u00d7 \| 375/);
  assert.match(t, /Flaky salt \[Finish\]: 3\.0 g \(0\.7%\)/);
  assert.match(t, /Chopped toasted nuts \[Optional\]: 90 g/);
  assert.equal(t.split("\n").length, 13);
});
