# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Unit tests for baking_calculators.preferment."""

from __future__ import annotations

import pytest

from baking_calculators.preferment import PREFERMENT_PRESETS, SEED_STARTER_FRACTION, calculate_preferment


def _close(a: float, b: float, eps: float = 1e-9) -> None:
    assert abs(a - b) < eps, f"{a} != {b}"


def test_liquid_levain_build() -> None:
    r = calculate_preferment(
        {
            "totalFlourG": 1000,
            "overallHydrationPct": 72,
            "saltPct": 2,
            "yeastPct": 0,
            "prefermentFlourPct": 20,
            "prefermentHydrationPct": 100,
        }
    )
    _close(r["prefermentFlourG"], 200)
    _close(r["prefermentWaterG"], 200)
    _close(r["prefermentTotalG"], 400)
    _close(r["seedStarterG"], 200 * SEED_STARTER_FRACTION)
    _close(r["remainingFlourG"], 800)
    _close(r["remainingWaterG"], 520)
    _close(r["totalDoughG"], 1740)
    assert r["waterExceeded"] is False
    assert r["flourExceeded"] is False
    assert r["warnings"] == []


def test_water_and_flour_exceeded_guards() -> None:
    wet = calculate_preferment(
        {
            "totalFlourG": 1000,
            "overallHydrationPct": 70,
            "saltPct": 2,
            "yeastPct": 0,
            "prefermentFlourPct": 50,
            "prefermentHydrationPct": 160,
        }
    )
    assert wet["waterExceeded"] is True
    assert wet["flourExceeded"] is False
    _close(wet["remainingWaterG"], -100)
    assert len(wet["warnings"]) == 1

    over_flour = calculate_preferment(
        {
            "totalFlourG": 1000,
            "overallHydrationPct": 70,
            "saltPct": 2,
            "yeastPct": 0,
            "prefermentFlourPct": 120,
            "prefermentHydrationPct": 50,
        }
    )
    assert over_flour["flourExceeded"] is True
    _close(over_flour["remainingFlourG"], -200)
    assert len(over_flour["warnings"]) == 1


def test_presets_and_validation() -> None:
    for p in PREFERMENT_PRESETS:
        r = calculate_preferment(
            {
                "totalFlourG": 1000,
                "overallHydrationPct": 72,
                "saltPct": 2,
                "yeastPct": 0,
                "prefermentFlourPct": p["prefermentFlourPct"],
                "prefermentHydrationPct": p["prefermentHydrationPct"],
            }
        )
        assert not r["waterExceeded"] and not r["flourExceeded"]

    with pytest.raises(ValueError, match="Total flour"):
        calculate_preferment({"totalFlourG": 0, "overallHydrationPct": 72, "saltPct": 2, "yeastPct": 0, "prefermentFlourPct": 20, "prefermentHydrationPct": 100})
    with pytest.raises(ValueError, match="Percentages"):
        calculate_preferment({"totalFlourG": 1000, "overallHydrationPct": -1, "saltPct": 2, "yeastPct": 0, "prefermentFlourPct": 20, "prefermentHydrationPct": 100})
