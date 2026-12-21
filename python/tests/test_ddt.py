# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Unit tests for baking_calculators.ddt."""

from __future__ import annotations

import pytest

from baking_calculators.ddt import (
    DEFAULT_INPUTS,
    ICE_LATENT_EQUIV_C,
    c_to_f,
    calculate_ddt,
    convert_ddt_inputs,
    delta_c_to_f,
    delta_f_to_c,
    f_to_c,
)


def _close(a: float, b: float, eps: float = 1e-9) -> None:
    assert abs(a - b) < eps, f"{a} != {b}"


def test_straight_and_preferment_ddt() -> None:
    s = calculate_ddt({"unit": "F", "ddt": 76, "room": 70, "flour": 68, "friction": 15, "usePreferment": False, "waterG": 350, "tap": 60})
    assert s["factor"] == 3
    _close(s["requiredWater"], 75)
    assert s["iceStatus"] == "no_ice"

    p = calculate_ddt({"unit": "F", "ddt": 76, "room": 70, "flour": 68, "friction": 15, "usePreferment": True, "preferment": 72, "waterG": 350, "tap": 60})
    assert p["factor"] == 4
    _close(p["requiredWater"], 79)


def test_zero_values_preserved_and_unit_conversion() -> None:
    z = calculate_ddt({"unit": "F", "ddt": 76, "room": 70, "flour": 68, "friction": 0, "waterG": 350, "tap": 60})
    _close(z["friction"], 0)
    _close(z["requiredWater"], 90)

    converted = convert_ddt_inputs(DEFAULT_INPUTS["F"], "F", "C")
    assert converted == DEFAULT_INPUTS["C"]
    _close(f_to_c(32), 0)
    _close(c_to_f(100), 212)
    _close(delta_f_to_c(18), 10)
    _close(delta_c_to_f(10), 18)


def test_ice_and_impossible_cases() -> None:
    ice = calculate_ddt({"unit": "C", "ddt": 22, "room": 26, "flour": 25, "friction": 10, "waterG": 400, "tap": 20})
    assert ice["iceStatus"] == "use_ice"
    expected_frac = (20 - 5) / (20 + ICE_LATENT_EQUIV_C)
    _close(ice["iceFraction"], expected_frac)
    _close(ice["iceG"], 400 * expected_frac)

    cold = calculate_ddt({"unit": "C", "ddt": 20, "room": 32, "flour": 30, "friction": 15, "waterG": 350, "tap": 15})
    assert cold["status"] == "below_freezing" and cold["impossible"] is True and cold["iceG"] is None

    hot = calculate_ddt({"unit": "C", "ddt": 40, "room": 5, "flour": 5, "friction": 0, "waterG": 350, "tap": 15})
    assert hot["status"] == "above_boiling" and hot["impossible"] is True and hot["iceG"] is None

    with pytest.raises(ValueError, match="Unknown temperature unit"):
        calculate_ddt({"unit": "K", "ddt": 24, "room": 20, "flour": 20, "friction": 5})
    with pytest.raises(ValueError, match="friction"):
        calculate_ddt({"unit": "F", "ddt": 76, "room": 70, "flour": 68, "friction": -1})
    with pytest.raises(ValueError, match="above 0 g"):
        calculate_ddt({"unit": "F", "ddt": 76, "room": 70, "flour": 68, "friction": 10, "waterG": 0})
