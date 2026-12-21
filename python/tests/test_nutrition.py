# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Unit tests for baking_calculators.nutrition."""

from __future__ import annotations

import math

import pytest

from baking_calculators.nutrition import (
    ALCOHOL_INGREDIENT_KEYS,
    ATWATER_EXEMPTIONS,
    BROWNED_BUTTER_EVAP_FRAC,
    DAILY_VALUES,
    EXAMPLE_NUTRITION_FORMULAS,
    INGREDIENTS,
    SCALER_INGREDIENT_MAP,
    compute_nutrition,
    find_ingredient,
    formula_to_nutrition_items,
    nutrition_summary_text,
)
from baking_calculators.scaler import BROWNED_BUTTER_LOSS, EXAMPLE_FORMULAS
from baking_calculators.util import js_round


def _close(a: float, b: float, eps: float = 1e-9) -> None:
    assert abs(a - b) < eps, f"{a} != {b}"


def test_data_integrity_over_all_ingredients() -> None:
    assert len(INGREDIENTS) >= 98
    exempt_keys = {e["key"] for e in ATWATER_EXEMPTIONS}
    for ex in ATWATER_EXEMPTIONS:
        assert ex["key"] in INGREDIENTS
        assert isinstance(ex["reason"], str) and len(ex["reason"]) > 5

    for key, d in INGREDIENTS.items():
        assert isinstance(d["name"], str) and d["name"]
        assert isinstance(d["category"], str) and d["category"]
        for field in ("kcal", "fat", "sat", "chol", "sod", "carb", "fib", "sug", "addSug", "prot"):
            val = d[field]
            assert math.isfinite(val) and val >= 0, f"{key}.{field}={val}"
        assert d["sug"] <= d["carb"], f"{key}: sug > carb"
        assert d["addSug"] <= d["sug"], f"{key}: addSug > sug"
        assert d["fib"] + d["sug"] <= d["carb"] + 0.05, f"{key}: fib+sug > carb"
        assert d["sat"] <= d["fat"], f"{key}: sat > fat"

        atwater = 4 * d["prot"] + 4 * (d["carb"] - d["fib"]) + 9 * d["fat"] + 2 * d["fib"]
        tol = max(25, 0.15 * d["kcal"])
        if key not in exempt_keys:
            assert abs(d["kcal"] - atwater) <= tol, f"{key}: kcal={d['kcal']} vs {atwater:.1f}"

    assert INGREDIENTS["whole_milk"]["sug"] == 4.8
    assert INGREDIENTS["heavy_cream"]["sug"] == 2.8
    assert INGREDIENTS["mango_fresh"]["sug"] == 13.4


def test_example_formulas_map_and_nutrition_consistent() -> None:
    assert len(EXAMPLE_NUTRITION_FORMULAS) == len(EXAMPLE_FORMULAS)
    for f in EXAMPLE_FORMULAS:
        items = formula_to_nutrition_items(f)
        assert len(items) == len(f["items"])
        for it in f["items"]:
            assert it["name"] in SCALER_INGREDIENT_MAP
            assert SCALER_INGREDIENT_MAP[it["name"]] in INGREDIENTS

    for nf in EXAMPLE_NUTRITION_FORMULAS:
        per_serv = compute_nutrition(nf["items"], {"servings": nf["servings"], "viewMode": "serving"})
        whole = compute_nutrition(nf["items"], {"servings": nf["servings"], "viewMode": "batch"})
        per_100 = compute_nutrition(nf["items"], {"servings": nf["servings"], "viewMode": "100g"})
        assert math.isfinite(per_serv["display"]["kcal"]) and per_serv["display"]["kcal"] > 0
        _close(per_serv["display"]["kcal"] * nf["servings"], whole["display"]["kcal"], 1e-6)
        _close(per_serv["display"]["weightG"] * nf["servings"], whole["totals"]["netG"], 1e-6)
        _close(per_100["display"]["weightG"], 100)
        _close(per_100["display"]["kcal"], (whole["totals"]["kcal"] / whole["totals"]["netG"]) * 100, 1e-6)
        mc = per_serv["macroCalories"]
        assert mc["fatPct"] + mc["carbPct"] + mc["protPct"] == 100


def test_browned_butter_evap_and_toggles() -> None:
    _close(BROWNED_BUTTER_EVAP_FRAC, BROWNED_BUTTER_LOSS)
    plain = compute_nutrition([{"key": "butter", "grams": 200, "tag": ""}], {"viewMode": "batch"})
    browned = compute_nutrition([{"key": "butter", "grams": 200, "tag": "bb"}], {"viewMode": "batch"})
    _close(browned["totals"]["kcal"], plain["totals"]["kcal"])
    _close(browned["totals"]["evapLoss"], 200 * BROWNED_BUTTER_EVAP_FRAC)
    _close(browned["totals"]["netG"], 200 - 200 * BROWNED_BUTTER_EVAP_FRAC)

    items = [
        {"key": "ap_flour", "grams": 100, "tag": ""},
        {"key": "granulated_sugar", "grams": 50, "tag": "finish"},
        {"key": "pecans_walnuts", "grams": 50, "tag": "optional"},
    ]
    _close(compute_nutrition(items, {"viewMode": "batch"})["totals"]["kcal"], 364 + 387 * 0.5)
    _close(
        compute_nutrition(items, {"viewMode": "batch", "includeFinish": False, "includeOptional": False})["totals"]["kcal"],
        364,
    )
    _close(
        compute_nutrition(items, {"viewMode": "batch", "includeFinish": True, "includeOptional": True})["totals"]["kcal"],
        364 + 387 * 0.5 + 672 * 0.5,
    )


def test_dv_alcohol_warning_and_validation() -> None:
    res = compute_nutrition(
        [{"key": "butter", "grams": 100}, {"key": "vanilla_extract", "grams": 10}],
        {"viewMode": "batch"},
    )
    assert res["dailyValues"]["fat"] == js_round(((81.1 + 0.01) / DAILY_VALUES["fat"]) * 100)
    assert res["hasAlcohol"] is True
    assert len(res["warnings"]) == 1
    assert "dark_rum" in ALCOHOL_INGREDIENT_KEYS

    txt = nutrition_summary_text("Test Cake", "slice", res)
    assert "Test Cake" in txt and "Calories:" in txt

    with pytest.raises(ValueError, match="Unknown ingredient"):
        find_ingredient("nope")
    with pytest.raises(ValueError, match="non-negative"):
        compute_nutrition([{"key": "ap_flour", "grams": -5}])
    with pytest.raises(ValueError, match="Unknown nutrition tag"):
        compute_nutrition([{"key": "ap_flour", "grams": 10, "tag": "bad"}])
    with pytest.raises(ValueError, match="Unknown view mode"):
        compute_nutrition([], {"viewMode": "cups"})
    with pytest.raises(ValueError, match="Multiplier"):
        compute_nutrition([], {"multiplier": 0})
    with pytest.raises(ValueError, match="Servings"):
        compute_nutrition([], {"servings": -1})
