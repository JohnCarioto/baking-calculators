# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Unit tests for baking_calculators.scaler."""

from __future__ import annotations

import copy
import math
import re

import pytest

from baking_calculators.scaler import (
    BROWNED_BUTTER_LOSS,
    EXAMPLE_FORMULAS,
    base_flour,
    formula_to_text,
    net_dough_mass,
    scale_for_flour,
    scale_for_yield,
    scale_formula,
    validate_formula,
)


def _by_id(fid: str) -> dict:
    return next(f for f in EXAMPLE_FORMULAS if f["id"] == fid)


def _close(a: float, b: float, eps: float = 1e-9) -> None:
    assert abs(a - b) < eps, f"{a} != {b}"


def test_browned_butter_loss() -> None:
    _close(BROWNED_BUTTER_LOSS, 0.153)


def test_every_built_in_example_is_valid_and_scales() -> None:
    for f in EXAMPLE_FORMULAS:
        assert validate_formula(f) == [], f["id"]
        r = scale_formula(f, 1, f["unitG"])
        assert r["netDough"] > 0 and r["yieldUnits"] > 0, f["id"]
        _close(r["flourG"], base_flour(f))
        _close(r["doughPct"], (net_dough_mass(f) / base_flour(f)) * 100)


def test_sandwich_loaf_bakers_percentages() -> None:
    f = _by_id("sandwich-loaf")
    r = scale_formula(f, 1, 500)
    assert r["rows"][0]["pct"] == 100
    _close(r["rows"][1]["pct"], 66)  # water
    _close(r["rows"][3]["pct"], 2)  # salt
    _close(r["netDough"], 900)
    _close(r["yieldUnits"], 1.8)


def test_browned_butter_and_extras() -> None:
    f = _by_id("brown-butter-cookies")
    non_extra = sum(i["grams"] for i in f["items"] if i["tag"] not in ("finish", "optional"))
    _close(net_dough_mass(f), non_extra - 227 * BROWNED_BUTTER_LOSS)
    r = scale_formula(f, 2, 40)
    _close(r["finishTotal"], (60 + 2) * 2)
    _close(r["evapLoss"], 227 * 2 * BROWNED_BUTTER_LOSS)
    _close(r["totalBatch"], r["netDough"] + r["finishTotal"])
    _close(r["netDough"], net_dough_mass(f) * 2)
    _close(r["yieldUnits"], (net_dough_mass(f) * 2) / 40)


def test_scale_conversions_round_trip() -> None:
    for f in EXAMPLE_FORMULAS:
        s = scale_for_flour(f, base_flour(f) * 1.7)
        _close(s, 1.7)
        y = scale_formula(f, s, f["unitG"])["yieldUnits"]
        _close(scale_for_yield(f, y, f["unitG"]), s, 1e-9)
    f = _by_id("creamed-cookies")
    _close(scale_for_yield(f, 24, 40) * net_dough_mass(f), 24 * 40)


def test_warnings_at_batch_size_extremes() -> None:
    f = _by_id("creamed-cookies")
    assert len(scale_formula(f, 1, 40)["warnings"]) == 0
    assert re.search(r"Small batch", scale_formula(f, 0.25, 40)["warnings"][0])
    assert re.search(r"Large batch", scale_formula(f, 3, 40)["warnings"][0])


def test_invalid_formulas_and_inputs_rejected() -> None:
    assert len(validate_formula(None)) > 0
    assert len(validate_formula({"items": []})) > 0
    no_flour = {"name": "x", "items": [{"name": "Water", "grams": 100, "tag": ""}]}
    assert re.search(r"flour", validate_formula(no_flour)[0])
    with pytest.raises(ValueError):
        scale_formula(no_flour, 1, 10)
    zero_flour = {"name": "x", "items": [{"name": "Flour", "grams": 0, "flour": True, "tag": ""}]}
    assert len(validate_formula(zero_flour)) > 0
    finish_flour = {"name": "x", "items": [{"name": "Dusting flour", "grams": 10, "flour": True, "tag": "finish"}]}
    assert len(validate_formula(finish_flour)) > 0
    neg = {
        "name": "x",
        "items": [
            {"name": "Flour", "grams": 100, "flour": True, "tag": ""},
            {"name": "Salt", "grams": -2, "tag": ""},
        ],
    }
    assert re.search(r"0 g or more", validate_formula(neg)[0])
    nan_f = {
        "name": "x",
        "items": [
            {"name": "Flour", "grams": 100, "flour": True, "tag": ""},
            {"name": "Salt", "grams": math.nan, "tag": ""},
        ],
    }
    assert len(validate_formula(nan_f)) > 0
    bad_tag = {"name": "x", "items": [{"name": "Flour", "grams": 100, "flour": True, "tag": "bogus"}]}
    assert re.search(r"Unknown ingredient tag", validate_formula(bad_tag)[0])
    f = _by_id("sandwich-loaf")
    for bad in [0, -1, math.nan, math.inf]:
        with pytest.raises(ValueError):
            scale_formula(f, bad, 10)
        with pytest.raises(ValueError):
            scale_formula(f, 1, bad)


def test_only_flour_and_extra_only_formula() -> None:
    f = {"name": "x", "items": [{"name": "Flour", "grams": 100, "flour": True, "tag": ""}]}
    r = scale_formula(f, 1, 50)
    assert r["yieldUnits"] == 2
    g = {
        "name": "y",
        "items": [
            {"name": "Flour", "grams": 100, "flour": True, "tag": ""},
            {"name": "Glaze", "grams": 20, "tag": "finish"},
        ],
    }
    assert scale_formula(g, 1, 50)["finishTotal"] == 20


def test_formula_names_with_html_stay_plain_text() -> None:
    f = copy.deepcopy(_by_id("sandwich-loaf"))
    f["name"] = "<img src=x onerror=alert(1)>"
    assert formula_to_text(f, 1).startswith("<img src=x onerror=alert(1)> (1.00\u00d7")


def test_formula_to_text_refuses_invalid_formulas() -> None:
    with pytest.raises(ValueError):
        formula_to_text({"name": "x", "items": [{"name": "Water", "grams": 5, "tag": ""}]}, 1)
    with pytest.raises(ValueError):
        formula_to_text({"name": "x", "items": [{"name": "Flour", "grams": 0, "flour": True, "tag": ""}]}, 1)


def test_formula_to_text_lists_every_item_with_tags() -> None:
    t = formula_to_text(_by_id("brown-butter-cookies"), 1.5)
    assert re.search(r"^Brown-butter chocolate chunk cookies \(1\.50\u00d7 \| 375", t)
    assert re.search(r"Flaky salt \[Finish\]: 3\.0 g \(0\.7%\)", t)
    assert re.search(r"Chopped toasted nuts \[Optional\]: 90 g", t)
    assert len(t.split("\n")) == 13
