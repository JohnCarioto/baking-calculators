# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Unit tests for baking_calculators.cake_ratio."""

from __future__ import annotations

import pytest

from baking_calculators.cake_ratio import (
    BAKING_POWDER_MAX_PCT,
    BUTTER_WATER_FRACTION,
    CAKE_STYLES,
    EGG_TO_FAT_MIN_RATIO,
    EGG_WATER_FRACTION,
    FAT_TYPES,
    LIQUID_TO_SUGAR_MIN_RATIO,
    evaluate_cake_ratio,
)


def _close(a: float, b: float, eps: float = 1e-9) -> None:
    assert abs(a - b) < eps, f"{a} != {b}"


_BASE = {
    "style": "highratio",
    "flourG": 250,
    "sugarG": 275,
    "fatG": 125,
    "eggsG": 150,
    "liquidG": 200,
    "bakingPowderG": 8,
    "fatType": "butter",
}


def test_balanced_high_ratio_passes() -> None:
    r = evaluate_cake_ratio(_BASE)
    assert r["passCount"] == 4
    assert r["totalChecks"] == 4
    assert r["warnings"] == []
    _close(r["sugarPct"], 110)
    _close(r["fatWaterG"], 125 * BUTTER_WATER_FRACTION)
    _close(r["totalFreeLiquidG"], 200 + 150 * EGG_WATER_FRACTION + 125 * BUTTER_WATER_FRACTION)
    assert EGG_TO_FAT_MIN_RATIO == 0.9
    assert LIQUID_TO_SUGAR_MIN_RATIO == 0.95
    assert BAKING_POWDER_MAX_PCT == 4.05
    assert len(CAKE_STYLES) == 4 and len(FAT_TYPES) == 2


def test_rule_flags_and_validation() -> None:
    assert evaluate_cake_ratio({**_BASE, "style": "pound"})["checks"][0]["ok"] is False
    assert evaluate_cake_ratio({**_BASE, "style": "muffin", "sugarG": 50})["checks"][0]["ok"] is False
    assert evaluate_cake_ratio({**_BASE, "eggsG": 100, "fatG": 125})["checks"][1]["ok"] is False
    assert evaluate_cake_ratio({**_BASE, "liquidG": 50})["checks"][2]["ok"] is False
    assert evaluate_cake_ratio({**_BASE, "bakingPowderG": 10.5})["checks"][3]["ok"] is False

    oil = evaluate_cake_ratio({**_BASE, "fatType": "oil", "fatG": 0})
    assert oil["fatWaterG"] == 0 and oil["eggToFatPct"] is None and oil["checks"][1]["ok"] is True

    with pytest.raises(ValueError, match="Unknown cake style"):
        evaluate_cake_ratio({**_BASE, "style": "sponge"})
    with pytest.raises(ValueError, match="Unknown fat type"):
        evaluate_cake_ratio({**_BASE, "fatType": "lard"})
    with pytest.raises(ValueError, match="Flour mass"):
        evaluate_cake_ratio({**_BASE, "flourG": 0})
    with pytest.raises(ValueError, match="Ingredient masses"):
        evaluate_cake_ratio({**_BASE, "sugarG": -1})
