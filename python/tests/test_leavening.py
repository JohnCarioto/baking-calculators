# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Unit tests for baking_calculators.leavening."""

from __future__ import annotations

import math
import re

import pytest

from baking_calculators.leavening import (
    ACID_NV,
    ACID_ROWS,
    EXAMPLES,
    RISE_LEVELS,
    acid_soda_demand,
    analyze_mix,
    check_published,
    leavening_plan,
)
from baking_calculators.util import js_round


def _close(a: float, b: float, eps: float = 1e-9) -> None:
    assert abs(a - b) < eps, f"{a} != {b}"


def _mix(overrides: dict) -> dict:
    base = {
        "flourG": 250,
        "flourType": "ap",
        "cocoaG": 0,
        "cocoaType": "natural cocoa",
        "acidsG": {},
        "riseLevel": 3.2,
        "extraPer100": 0,
        "pubSodaG": 0,
        "pubPowderG": 0,
    }
    return analyze_mix({**base, **overrides})


def test_acid_demand_buttermilk_and_natural_cocoa() -> None:
    _close(acid_soda_demand({"buttermilk": 245, "natural cocoa": 40}), 245 * 0.0095 + 40 * 0.025)
    assert acid_soda_demand({}) == 0
    assert acid_soda_demand({"dutch cocoa": 500}) == 0
    with pytest.raises(ValueError, match="Unknown acid ingredient: unicorn tears"):
        acid_soda_demand({"unicorn tears": 5})
    with pytest.raises(ValueError, match="Unknown acid ingredient: toString"):
        acid_soda_demand({"toString": 5})


def test_plan_with_no_acid_is_all_powder() -> None:
    p = leavening_plan(250, {}, "cake")
    _close(p["soda_g"], 0)
    _close(p["powder_g"], 8)
    _close(p["powder_tsp"], 2)
    _close(p["target_powder_equiv_g"], 8)
    assert p["over_target_g"] == 0


def test_soda_gas_credited_extra_soda_not_lift() -> None:
    p = leavening_plan(250, {"buttermilk": 100}, "cake")
    _close(p["soda_g"], 0.95)
    _close(p["powder_g"], 8 - 0.95 * 3.7)
    e = leavening_plan(250, {"buttermilk": 100}, "cake", 0, 1.5)
    _close(e["soda_g"], 0.95 + 1.5)
    _close(e["powder_g"], p["powder_g"])


def test_powder_never_negative_over_target() -> None:
    p = leavening_plan(100, {"cream of tartar": 20}, "cookie")
    assert p["powder_g"] == 0
    _close(p["over_target_g"], 20 * 0.45 * 3.7 - 2)


def test_self_rising_flour() -> None:
    p = leavening_plan(0, {}, 3.2, 250)
    _close(p["built_in_powder_g"], 250 * 0.048)
    assert p["powder_g"] == 0
    _close(p["over_target_g"], 4)
    q = leavening_plan(0, {}, 5, 250)
    _close(q["powder_g"], 12.5 - 12)
    with pytest.raises(ValueError, match="Unknown rise level: nope"):
        leavening_plan(100, {}, "nope")


def test_check_published() -> None:
    r = check_published(250, {"buttermilk": 245}, 4.6, 0)
    _close(r["leftover_soda_g"], 4.6 - 2.3275)
    _close(r["lift_powder_equiv_per_100g_flour"], (100 * 2.3275 * 3.7) / 250)
    short = check_published(250, {"buttermilk": 245}, 1, 2)
    _close(short["leftover_soda_g"], 1 - 2.3275)
    _close(short["lift_powder_equiv_per_100g_flour"], (100 * (1 * 3.7 + 2)) / 250)
    assert check_published(0, {}, 1, 1)["lift_powder_equiv_per_100g_flour"] is None


def test_every_acid_row_and_example() -> None:
    for key, _, _ in ACID_ROWS:
        assert key in ACID_NV
    for e in EXAMPLES:
        r = analyze_mix(
            {
                "flourG": e["flour"],
                "flourType": "ap",
                "cocoaG": e.get("cocoa", 0),
                "cocoaType": e.get("cocoaType", "natural cocoa"),
                "acidsG": e["acids"],
                "riseLevel": e["rise"],
                "extraPer100": 0,
                "pubSodaG": e["pub"][0],
                "pubPowderG": e["pub"][1],
            }
        )
        for v in r["plan"].values():
            assert math.isfinite(v), e["name"]
        assert r["published"] is not None, e["name"]
        assert math.isfinite(r["published"]["lift_powder_equiv_per_100g_flour"]), e["name"]


def test_analyze_mix_sr_cocoa_blank_flour() -> None:
    sr = _mix({"flourType": "sr", "flourG": 250})
    _close(sr["plan"]["built_in_powder_g"], 12)
    assert sr["total"] == 250

    nat = _mix({"cocoaG": 60})
    dutch = _mix({"cocoaG": 60, "cocoaType": "dutch cocoa"})
    _close(nat["plan"]["acid_demand_g"], 1.5)
    assert dutch["plan"]["acid_demand_g"] == 0
    assert re.search(r"natural cocoa", " ".join(nat["warnings"]))

    blank = _mix({"flourG": 0})
    assert blank["total"] == 0
    assert re.search(r"Enter the flour weight", blank["warnings"][0])
    assert blank["plan"]["powder_g"] == 0
    assert blank["sodaPer100"] == 0


def test_analyze_mix_extra_soda_and_warnings() -> None:
    e = _mix({"extraPer100": 1})
    _close(e["plan"]["soda_g"], 2.5)
    over = _mix({"flourG": 100, "riseLevel": 2, "acidsG": {"cream of tartar": 20}})
    assert re.search(r"acids alone give", " ".join(over["warnings"]))
    rich = _mix({"riseLevel": 6})
    assert re.search(r"above 4\.5%", " ".join(rich["warnings"]))
    assert _mix({})["warnings"] == []
    assert _mix({"riseLevel": 5})["warnings"] == []
    assert _mix({"flourType": "sr", "riseLevel": 4.9})["warnings"] == []
    assert re.search(r"self-rising flour's built-in powder", _mix({"flourType": "sr", "riseLevel": 3.2})["warnings"][0])
    assert _mix({"acidsG": {"buttermilk": 0, "sour cream": -5}})["acids"] == {}


def test_analyze_mix_published_verdict() -> None:
    r = _mix({"acidsG": {"buttermilk": 245}, "pubSodaG": 4.6, "pubPowderG": 0})
    assert r["published"]["leftover_soda_g"] > 2
    assert r["published"]["unreactedPctOfSoda"] == js_round((100 * (4.6 - 2.3275)) / 4.6)
    assert _mix({})["published"] is None
    no_flour = _mix({"flourG": 0, "pubSodaG": 2})
    assert no_flour["published"]["lift_powder_equiv_per_100g_flour"] is None
    powder_only = _mix({"pubPowderG": 5})
    assert powder_only["published"]["unreactedPctOfSoda"] == 0


def test_rise_levels() -> None:
    assert RISE_LEVELS == {"cookie": 2, "cake": 3.2, "biscuit": 5}
