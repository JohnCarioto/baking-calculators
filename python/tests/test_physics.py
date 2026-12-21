# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Unit tests for baking_calculators.physics."""

from __future__ import annotations

import math
import re

import pytest

from baking_calculators.physics import (
    PANS,
    REDUCTION_PRESETS,
    altitude_adjust,
    altitude_band,
    find_pan,
    leavener_at_altitude,
    pan_conversion,
    reduction,
)


def _close(a: float, b: float, eps: float = 1e-9) -> None:
    assert abs(a - b) < eps, f"{a} != {b}"


def test_pan_ids_unique_and_sane() -> None:
    assert len({p["id"] for p in PANS}) == len(PANS)
    for p in PANS:
        assert p["cups"] > 0 and p["depthIn"] > 0 and p["areaIn2"] > 0, p["id"]
    with pytest.raises(ValueError, match="Unknown pan: nope"):
        find_pan("nope")


def test_two_8x4_loaves_to_one_9x13() -> None:
    c = pan_conversion("loaf-8x4", 2, "rect-9x13", 1)
    _close(c["volFrom"], 12)
    _close(c["volTo"], 15)
    _close(c["volumeRatio"], 1.25)
    _close(c["depthRatio"], 0.8)
    _close(c["areaRatio"], 117 / 64)
    assert c["bakeTime"] == "Shorten 15\u201330%"
    assert c["unscaledFillPct"] == 80
    assert c["overflowRisk"] is False


def test_pan_conversion_identity_overflow_depth_bad_counts() -> None:
    same = pan_conversion("round-9", 1, "round-9", 1)
    _close(same["volumeRatio"], 1)
    assert same["bakeTime"] == "Similar time"
    assert same["overflowRisk"] is False

    small = pan_conversion("rect-9x13", 1, "square-8", 1)
    assert small["overflowRisk"] is True
    assert pan_conversion("jelly-roll", 1, "loaf-9x5", 1)["bakeTime"] == "Extend 15\u201330%"

    odd = pan_conversion("round-8", 0, "round-8", -3)
    _close(odd["volumeRatio"], 1)
    assert pan_conversion("round-8", math.nan, "round-8", 2)["volFrom"] == 6
    with pytest.raises(ValueError):
        pan_conversion("nope", 1, "round-8", 1)


def test_reduction_tare() -> None:
    r = reduction(650, 355, 42)
    assert r["pullAtG"] == 692
    assert r["lostG"] == 313
    _close(r["pctLost"], (313 / 355) * 100)
    _close(r["concentration"], 355 / 42)
    assert r["nothingToReduce"] is False

    none = reduction(0, 100, 150)
    assert none["lostG"] == 0
    assert none["nothingToReduce"] is True

    with pytest.raises(ValueError, match="Raw and target masses must be above 0 g"):
        reduction(0, 0, 10)
    with pytest.raises(ValueError):
        reduction(0, 10, 0)
    with pytest.raises(ValueError):
        reduction(0, math.nan, 10)
    for p in REDUCTION_PRESETS:
        assert p["targetG"] <= p["rawG"], p["id"]
        reduction(500, p["rawG"], p["targetG"])


def test_altitude_bands() -> None:
    assert altitude_band(0) == -1
    assert altitude_band(2999) == -1
    assert altitude_band(3000) == 0
    assert altitude_band(4999) == 0
    assert altitude_band(5000) == 1
    assert altitude_band(6499) == 1
    assert altitude_band(6500) == 2
    assert altitude_band(12000) == 2


def test_leavener_chart_rows() -> None:
    rows = {
        1.0: [7 / 8, 1 / 2, 1 / 4],
        1.5: [1.25, 0.75, 0.5],
        2.0: [1.5, 1, 0.75],
        2.5: [1.75, 1.25, 1],
        3.0: [2, 1.25, 1],
        3.5: [2.5, 1.5, 1],
        4.0: [2.5, 1.5, 1],
    }
    for tsp, vals in rows.items():
        for band, v in enumerate(vals):
            _close(leavener_at_altitude(tsp, [3000, 5000, 6500][band]), v, 1e-12)
        _close(leavener_at_altitude(tsp, 1000), tsp)


def test_leavener_interpolation_monotonic_and_extremes() -> None:
    for feet in [3000, 5000, 7000]:
        prev = 0.0
        tsp = 0.05
        while tsp <= 6.0:
            v = leavener_at_altitude(tsp, feet)
            assert v >= prev - 1e-12, f"monotonic at {tsp} tsp, {feet} ft"
            assert v <= tsp + 1e-12, "never more than sea level"
            prev = v
            tsp += 0.05
    _close(leavener_at_altitude(1.25, 5000), 0.625)
    _close(leavener_at_altitude(0.5, 7000), 0.125)
    _close(leavener_at_altitude(8, 5000), 3)
    assert leavener_at_altitude(0, 5000) == 0
    assert leavener_at_altitude(-1, 5000) == 0
    assert leavener_at_altitude(math.nan, 5000) == 0


_BASE = {
    "ovenF": 350,
    "flourG": 250,
    "powderG": 8,
    "sodaG": 2.3,
    "sugarG": 200,
    "liquidG": 150,
    "leaveners": "powder",
}


def test_sea_level_changes_nothing() -> None:
    a = altitude_adjust({**_BASE, "feet": 0})
    assert a["tempAddF"] == 0
    assert a["powder"]["to"] == 8
    assert a["soda"]["to"] == 2.3
    assert a["flour"]["to"] == 250
    assert a["sugar"]["to"] == 200
    assert a["liquid"]["to"] == 150
    assert a["bakeTime"] == "No change"
    _close(a["boilF"], 212)


def test_5000_ft_adjustments() -> None:
    a = altitude_adjust({**_BASE, "feet": 5000})
    _close(a["powder"]["to"], 4)
    _close(a["powder"]["keep"], 0.5)
    assert a["soda"]["to"] == 2.3
    assert a["soda"]["cut"] is False
    assert a["tempAddF"] == 15
    assert a["ovenToF"] == 365
    assert a["flour"]["to"] == 250 + 16
    _close(a["sugar"]["to"], 200 - 12.5)
    _close(a["liquid"]["to"], 150 + 22 + 15)
    _close(a["boilF"], 212 - 9)
    assert re.search(r"Shorten", a["bakeTime"])


def test_hand_computed_leavener_amounts() -> None:
    _close(altitude_adjust({**_BASE, "feet": 4000})["powder"]["to"], 6.0)
    both = altitude_adjust({**_BASE, "feet": 4000, "sodaG": 9.2, "leaveners": "both"})
    _close(both["soda"]["to"], 6.9)
    _close(altitude_adjust({**_BASE, "feet": 4000, "powderG": 12})["powder"]["to"], 8.0)


def test_both_leaveners_mode_cuts_soda() -> None:
    a = altitude_adjust({**_BASE, "feet": 7000, "leaveners": "both"})
    assert a["soda"]["cut"] is True
    assert a["soda"]["to"] < 2.3
    _close(a["soda"]["to"], leavener_at_altitude(2.3 / 4.6, 7000) * 4.6)
    assert a["tempAddF"] == 25


def test_altitude_edge_cases() -> None:
    z = altitude_adjust({**_BASE, "feet": 6000, "powderG": 0, "sodaG": 0, "sugarG": 0, "liquidG": 0, "flourG": 0})
    assert z["powder"]["to"] == 0
    assert z["powder"]["keep"] == 1
    assert z["sugar"]["to"] == 0
    assert math.isfinite(z["soda"]["keep"])

    top = altitude_adjust({**_BASE, "feet": 12000})
    assert len(top["warnings"]) == 1
    assert math.isfinite(top["liquid"]["to"]) and top["liquid"]["to"] > 150
    assert len(altitude_adjust({**_BASE, "feet": 8000})["warnings"]) == 0

    mid = altitude_adjust({**_BASE, "feet": 3200})
    assert mid["flour"]["to"] == 250
    assert mid["tempAddF"] == 15
