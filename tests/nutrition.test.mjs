import test from "node:test";
import assert from "node:assert/strict";
import { EXAMPLE_FORMULAS, BROWNED_BUTTER_LOSS } from "../public/js/core/scaler.js";
import {
  ALCOHOL_INGREDIENT_KEYS,
  ATWATER_EXEMPTIONS,
  BROWNED_BUTTER_EVAP_FRAC,
  DAILY_VALUES,
  EXAMPLE_NUTRITION_FORMULAS,
  INGREDIENTS,
  SCALER_INGREDIENT_MAP,
  computeNutrition,
  findIngredient,
  formulaToNutritionItems,
  nutritionSummaryText,
} from "../public/js/core/nutrition.js";

const close = (a, b, eps = 1e-9) => assert.ok(Math.abs(a - b) < eps, a + " != " + b);

test("data integrity across every entry in INGREDIENTS", () => {
  const keys = Object.keys(INGREDIENTS);
  assert.ok(keys.length >= 98, "expected at least 98 ingredients");

  const exemptKeys = new Set(ATWATER_EXEMPTIONS.map((e) => e.key));
  for (const ex of ATWATER_EXEMPTIONS) {
    assert.ok(Object.hasOwn(INGREDIENTS, ex.key), "exemption key missing from INGREDIENTS: " + ex.key);
    assert.ok(typeof ex.reason === "string" && ex.reason.length > 5, "exemption needs reason: " + ex.key);
  }

  for (const [key, d] of Object.entries(INGREDIENTS)) {
    assert.ok(typeof d.name === "string" && d.name.length > 0, key + " name");
    assert.ok(typeof d.category === "string" && d.category.length > 0, key + " category");
    for (const field of ["kcal", "fat", "sat", "chol", "sod", "carb", "fib", "sug", "addSug", "prot"]) {
      assert.ok(Number.isFinite(d[field]) && d[field] >= 0, key + "." + field + "=" + d[field]);
    }
    assert.ok(d.sug <= d.carb, key + ": sug " + d.sug + " > carb " + d.carb);
    assert.ok(d.addSug <= d.sug, key + ": addSug " + d.addSug + " > sug " + d.sug);
    assert.ok(d.fib + d.sug <= d.carb + 0.05, key + ": fib+sug " + (d.fib + d.sug) + " > carb " + d.carb);
    assert.ok(d.sat <= d.fat, key + ": sat " + d.sat + " > fat " + d.fat);

    const atwater = 4 * d.prot + 4 * (d.carb - d.fib) + 9 * d.fat + 2 * d.fib;
    const tol = Math.max(25, 0.15 * d.kcal);
    const diff = Math.abs(d.kcal - atwater);
    if (!exemptKeys.has(key)) {
      assert.ok(diff <= tol, key + ": kcal=" + d.kcal + " vs Atwater=" + atwater.toFixed(1) + " (tol=" + tol.toFixed(1) + ")");
    }
  }

  // Specific required fixes
  assert.equal(INGREDIENTS.whole_milk.sug, 4.8);
  assert.equal(INGREDIENTS.whole_milk.carb, 4.8);
  assert.equal(INGREDIENTS.heavy_cream.sug, 2.8);
  assert.equal(INGREDIENTS.heavy_cream.carb, 2.8);
  assert.equal(INGREDIENTS.mango_fresh.sug, 13.4);
  assert.ok(INGREDIENTS.mango_fresh.fib + INGREDIENTS.mango_fresh.sug <= INGREDIENTS.mango_fresh.carb + 1e-9);
});

test("every scaler EXAMPLE_FORMULAS item maps cleanly and produces consistent nutrition", () => {
  assert.equal(EXAMPLE_NUTRITION_FORMULAS.length, EXAMPLE_FORMULAS.length);
  for (const f of EXAMPLE_FORMULAS) {
    const items = formulaToNutritionItems(f);
    assert.equal(items.length, f.items.length, f.id);
    for (const it of f.items) {
      assert.ok(Object.hasOwn(SCALER_INGREDIENT_MAP, it.name), "missing map for " + it.name);
      assert.ok(Object.hasOwn(INGREDIENTS, SCALER_INGREDIENT_MAP[it.name]));
    }
  }

  for (const nf of EXAMPLE_NUTRITION_FORMULAS) {
    const perServing = computeNutrition(nf.items, { servings: nf.servings, viewMode: "serving" });
    const wholeBatch = computeNutrition(nf.items, { servings: nf.servings, viewMode: "batch" });
    const per100g = computeNutrition(nf.items, { servings: nf.servings, viewMode: "100g" });

    assert.ok(Number.isFinite(perServing.display.kcal) && perServing.display.kcal > 0, nf.id);
    close(perServing.display.kcal * nf.servings, wholeBatch.display.kcal, 1e-6);
    close(perServing.display.weightG * nf.servings, wholeBatch.totals.netG, 1e-6);
    close(per100g.display.weightG, 100);
    close(per100g.display.kcal, (wholeBatch.totals.kcal / wholeBatch.totals.netG) * 100, 1e-6);
    assert.equal(perServing.macroCalories.fatPct + perServing.macroCalories.carbPct + perServing.macroCalories.protPct, 100);
  }
});

test("browned butter deducts evaporation from net weight only, not calories", () => {
  close(BROWNED_BUTTER_EVAP_FRAC, BROWNED_BUTTER_LOSS);
  close(BROWNED_BUTTER_EVAP_FRAC, 0.153);
  const plain = computeNutrition([{ key: "butter", grams: 200, tag: "" }], { viewMode: "batch" });
  const browned = computeNutrition([{ key: "butter", grams: 200, tag: "bb" }], { viewMode: "batch" });
  close(browned.totals.kcal, plain.totals.kcal);
  close(browned.totals.fat, plain.totals.fat);
  close(browned.totals.evapLoss, 200 * BROWNED_BUTTER_EVAP_FRAC);
  close(browned.totals.netG, 200 - 200 * BROWNED_BUTTER_EVAP_FRAC);
  // Per-100g calories are therefore higher for browned butter due to concentrated solids/fat
  const plain100 = computeNutrition([{ key: "butter", grams: 200, tag: "" }], { viewMode: "100g" });
  const brown100 = computeNutrition([{ key: "butter", grams: 200, tag: "bb" }], { viewMode: "100g" });
  assert.ok(brown100.display.kcal > plain100.display.kcal);
});

test("finish and optional toggles exclude/include items as requested", () => {
  const items = [
    { key: "ap_flour", grams: 100, tag: "" },
    { key: "granulated_sugar", grams: 50, tag: "finish" },
    { key: "pecans_walnuts", grams: 50, tag: "optional" },
  ];
  const def = computeNutrition(items, { viewMode: "batch" }); // finish=true, optional=false
  close(def.totals.kcal, 364 + 387 * 0.5);
  const neither = computeNutrition(items, { viewMode: "batch", includeFinish: false, includeOptional: false });
  close(neither.totals.kcal, 364);
  const both = computeNutrition(items, { viewMode: "batch", includeFinish: true, includeOptional: true });
  close(both.totals.kcal, 364 + 387 * 0.5 + 672 * 0.5);
});

test("FDA %DV, alcohol warning, empty list, summary text and validation", () => {
  const res = computeNutrition(
    [{ key: "butter", grams: 100 }, { key: "vanilla_extract", grams: 10 }],
    { viewMode: "batch" }
  );
  assert.equal(res.dailyValues.fat, Math.round(((81.1 + 0.01) / DAILY_VALUES.fat) * 100));
  assert.equal(res.hasAlcohol, true);
  assert.equal(res.warnings.length, 1);
  assert.match(res.warnings[0], /evaporation|bake-off/i);
  assert.ok(ALCOHOL_INGREDIENT_KEYS.includes("dark_rum"));

  const empty100 = computeNutrition([], { viewMode: "100g" });
  assert.equal(empty100.display.kcal, 0);
  assert.equal(empty100.display.weightG, 0);
  assert.equal(empty100.macroCalories.fatPct, 0);

  const summary = nutritionSummaryText("Test Loaf", "slice", res);
  assert.match(summary, /Test Loaf/);
  assert.match(summary, /Calories:/);

  assert.throws(() => findIngredient("nope"), RangeError);
  assert.throws(() => computeNutrition("not-array"), RangeError);
  assert.throws(() => computeNutrition([{ key: "nope", grams: 10 }]), RangeError);
  assert.throws(() => computeNutrition([{ key: "ap_flour", grams: -1 }]), RangeError);
  assert.throws(() => computeNutrition([{ key: "ap_flour", grams: NaN }]), RangeError);
  assert.throws(() => computeNutrition([{ key: "ap_flour", grams: 10, tag: "bogus" }]), RangeError);
  assert.throws(() => computeNutrition([], { multiplier: 0 }), RangeError);
  assert.throws(() => computeNutrition([], { servings: -2 }), RangeError);
  assert.throws(() => computeNutrition([], { viewMode: "cups" }), RangeError);
});
