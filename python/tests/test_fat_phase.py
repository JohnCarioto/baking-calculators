# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Unit tests for baking_calculators.fat_phase."""

from __future__ import annotations

import re

import pytest

from baking_calculators.fat_phase import (
    BUTTER_TYPES,
    PHASES,
    RESTORE_PRESETS,
    butter_balance,
    predict_texture,
)
from baking_calculators.util import js_round


def _close(a: float, b: float, eps: float = 1e-9) -> None:
    assert abs(a - b) < eps, f"{a} != {b}"


_BASE = {
    "butterG": 227,
    "butterType": "us",
    "phase": "brown",
    "restoreFrac": 0.72,
    "swapType": "none",
    "swapPct": 0,
    "swapMode": "fatEq",
}


def test_227g_us_butter_browned_standard_restore() -> None:
    r = butter_balance(_BASE)
    _close(r["baselineFat"], 227 * 0.81)
    _close(r["totalFat"], 227 * 0.81)
    _close(r["totalWaterLost"], 227 * 0.17 * 0.9)
    _close(r["waterToAdd"], 227 * 0.17 * 0.9 * 0.72)
    assert js_round(r["waterToAdd"]) == 25
    assert js_round(butter_balance({**_BASE, "restoreFrac": 0.43})["waterToAdd"]) == 15
    assert butter_balance({**_BASE, "restoreFrac": 0})["waterToAdd"] == 0
    _close(butter_balance({**_BASE, "restoreFrac": 1})["waterToAdd"], r["totalWaterLost"])
    assert re.search(r"Safety", r["warnings"][0])


def test_restore_presets_cover_0_to_1() -> None:
    assert [p["frac"] for p in RESTORE_PRESETS] == [0.72, 0.43, 1, 0]


def test_water_loss_rises_with_heat() -> None:
    losses = [butter_balance({**_BASE, "phase": ph})["totalWaterLost"] for ph in ["soft", "slurry", "melted", "simmer", "brown"]]
    assert losses[0] == 0
    for idx in range(1, len(losses)):
        assert losses[idx] > losses[idx - 1]
    assert len(butter_balance({**_BASE, "phase": "soft"})["warnings"]) == 0


def test_butter_types_change_fat_and_water() -> None:
    for t in BUTTER_TYPES:
        r = butter_balance({**_BASE, "butterType": t["id"]})
        _close(r["baselineFat"], 227 * t["fat"])
        _close(r["totalWaterLost"], 227 * t["water"] * 0.9)


def test_fat_equivalent_vs_1to1_swap() -> None:
    for swap_type in ["shortening", "oil", "coconut", "ghee"]:
        for swap_pct in [0, 25, 50, 100]:
            eq = butter_balance({**_BASE, "swapType": swap_type, "swapPct": swap_pct})
            _close(eq["totalFat"], eq["baselineFat"], 1e-9)
            _close(eq["extraFat"], 0, 1e-9)
            one = butter_balance({**_BASE, "swapType": swap_type, "swapPct": swap_pct, "swapMode": "mass1to1"})
            _close(one["extraFat"], 227 * (swap_pct / 100) * (1 - 0.81), 1e-9)

    half = butter_balance({**_BASE, "swapType": "oil", "swapPct": 50})
    _close(half["keptG"], 113.5)
    _close(half["secondaryG"], 113.5 * 0.81)
    _close(half["totalWaterLost"], 113.5 * 0.17 * 0.9 + 113.5 * 0.17)
    assert re.search(r"liquid oil", " ".join(half["warnings"]))

    big = butter_balance({**_BASE, "swapType": "shortening", "swapPct": 100, "swapMode": "mass1to1"})
    assert re.search(r"1:1 mass swap adds 43 g", " ".join(big["warnings"]))


def test_swap_type_none_ignores_swap_pct() -> None:
    r = butter_balance({**_BASE, "swapPct": 80})
    assert r["swapPct"] == 0
    _close(r["totalFat"], r["baselineFat"])


def test_edge_inputs_and_unknown_ids() -> None:
    z = butter_balance({**_BASE, "butterG": 0})
    assert z["waterToAdd"] == 0
    assert z["extraFatPct"] == 0
    assert butter_balance({**_BASE, "butterG": -50})["baselineFat"] == 0
    assert butter_balance({**_BASE, "swapType": "oil", "swapPct": 500})["swapPct"] == 100
    assert butter_balance({**_BASE, "swapType": "oil", "swapPct": -5})["swapPct"] == 0
    _close(butter_balance({**_BASE, "restoreFrac": 7})["restoreFrac"], 1)
    with pytest.raises(ValueError, match="Unknown butter type: x"):
        butter_balance({**_BASE, "butterType": "x"})
    with pytest.raises(ValueError, match="Unknown phase: x"):
        butter_balance({**_BASE, "phase": "x"})
    with pytest.raises(ValueError, match="Unknown fat: lard"):
        butter_balance({**_BASE, "swapType": "lard"})


_TEX = {
    "phase": "brown",
    "brownSugarPct": 60,
    "ovenF": 375,
    "chillMin": 60,
    "flour": "hybrid",
    "extraFat": 0,
    "restoreFrac": 0.72,
    "swapType": "none",
    "swapPct": 0,
}


def test_texture_scores_and_directions() -> None:
    t = predict_texture(_TEX)
    for k in ["spread", "chew", "crisp", "brown"]:
        assert 5 <= t[k] <= 98, k
    assert isinstance(t["profile"], str) and len(t["profile"]) > 10
    assert predict_texture({**_TEX, "ovenF": 325})["spread"] > t["spread"]
    assert predict_texture({**_TEX, "chillMin": 0})["spread"] > t["spread"]
    assert predict_texture({**_TEX, "brownSugarPct": 100})["chew"] > t["chew"]
    assert predict_texture({**_TEX, "flour": "bread"})["chew"] > predict_texture({**_TEX, "flour": "cake"})["chew"]
    assert predict_texture({**_TEX, "swapType": "oil", "swapPct": 100})["spread"] > t["spread"]
    assert predict_texture({**_TEX, "swapType": "shortening", "swapPct": 100})["spread"] < t["spread"]
    assert predict_texture({**_TEX, "swapType": "ghee", "swapPct": 100})["brown"] > t["brown"]
    assert predict_texture({**_TEX, "restoreFrac": 0})["chew"] < t["chew"]


def test_texture_clamps_extremes_and_rejects_bad_phase() -> None:
    hot = predict_texture({**_TEX, "ovenF": 1000, "brownSugarPct": 5000, "chillMin": 720})
    for k in ["spread", "chew", "crisp", "brown"]:
        assert 5 <= hot[k] <= 98
    cold = predict_texture({**_TEX, "ovenF": -500, "brownSugarPct": -50, "extraFat": -9})
    for k in ["spread", "chew", "crisp", "brown"]:
        assert 5 <= cold[k] <= 98
    with pytest.raises(ValueError, match="Unknown phase: nope"):
        predict_texture({**_TEX, "phase": "nope"})
    assert len(PHASES) == 5
