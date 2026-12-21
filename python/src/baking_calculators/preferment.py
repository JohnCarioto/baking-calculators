# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Preferment / sourdough overall baker's percentage calculator ported from public/js/core/preferment.js."""

from __future__ import annotations

import math
from typing import Any

from .util import js_is_finite, js_to_fixed, to_number

SEED_STARTER_FRACTION: float = 0.2

PREFERMENT_PRESETS: list[dict[str, Any]] = [
    {"id": "liquid-levain", "label": "Liquid levain (100% hyd, 20% flour)", "prefermentHydrationPct": 100, "prefermentFlourPct": 20},
    {"id": "stiff-levain", "label": "Stiff levain (60% hyd, 20% flour)", "prefermentHydrationPct": 60, "prefermentFlourPct": 20},
    {"id": "poolish", "label": "Poolish (100% hyd, 30% flour)", "prefermentHydrationPct": 100, "prefermentFlourPct": 30},
    {"id": "biga", "label": "Biga (55% hyd, 40% flour)", "prefermentHydrationPct": 55, "prefermentFlourPct": 40},
]


def calculate_preferment(input_data: dict[str, Any] | None) -> dict[str, Any]:
    """Unpack an overall dough formula into Stage 1 (preferment) and Stage 2 (final mix) weights."""
    i = input_data if isinstance(input_data, dict) else {}
    total_flour_g = to_number(i.get("totalFlourG"), {"min": -1e9, "max": 1e9, "fallback": math.nan})
    overall_hydration_pct = to_number(i.get("overallHydrationPct"), {"min": -1e9, "max": 1e9, "fallback": math.nan})
    salt_pct = to_number(i.get("saltPct"), {"min": -1e9, "max": 1e9, "fallback": math.nan})
    yeast_pct = to_number(i.get("yeastPct"), {"min": -1e9, "max": 1e9, "fallback": math.nan})
    preferment_flour_pct = to_number(i.get("prefermentFlourPct"), {"min": -1e9, "max": 1e9, "fallback": math.nan})
    preferment_hydration_pct = to_number(i.get("prefermentHydrationPct"), {"min": -1e9, "max": 1e9, "fallback": math.nan})

    if not js_is_finite(total_flour_g) or total_flour_g <= 0:
        raise ValueError("Total flour must be above 0 g")
    if (
        not js_is_finite(overall_hydration_pct) or overall_hydration_pct < 0
        or not js_is_finite(salt_pct) or salt_pct < 0
        or not js_is_finite(yeast_pct) or yeast_pct < 0
        or not js_is_finite(preferment_flour_pct) or preferment_flour_pct < 0
        or not js_is_finite(preferment_hydration_pct) or preferment_hydration_pct < 0
    ):
        raise ValueError("Percentages must be 0 or more")

    total_water_g = total_flour_g * (overall_hydration_pct / 100)
    total_salt_g = total_flour_g * (salt_pct / 100)
    total_yeast_g = total_flour_g * (yeast_pct / 100)

    preferment_flour_g = total_flour_g * (preferment_flour_pct / 100)
    preferment_water_g = preferment_flour_g * (preferment_hydration_pct / 100)
    preferment_total_g = preferment_flour_g + preferment_water_g
    seed_starter_g = preferment_flour_g * SEED_STARTER_FRACTION

    remaining_flour_g = total_flour_g - preferment_flour_g
    remaining_water_g = total_water_g - preferment_water_g
    total_dough_g = total_flour_g + total_water_g + total_salt_g + total_yeast_g

    flour_exceeded = preferment_flour_g > total_flour_g
    water_exceeded = preferment_water_g > total_water_g
    warnings: list[str] = []
    if flour_exceeded:
        warnings.append(
            "Preferment flour (" + js_to_fixed(preferment_flour_g, 0) + " g) exceeds total formula flour (" +
            js_to_fixed(total_flour_g, 0) + " g); remaining flour is " + js_to_fixed(remaining_flour_g, 0) +
            " g. Lower the preferment flour share to 100% or less."
        )
    if water_exceeded:
        warnings.append(
            "Preferment water (" + js_to_fixed(preferment_water_g, 0) + " g) exceeds total dough water (" +
            js_to_fixed(total_water_g, 0) + " g); remaining water is " + js_to_fixed(remaining_water_g, 0) +
            " g. Lower preferment hydration, lower preferment flour share, or raise overall hydration."
        )

    return {
        "totalFlourG": total_flour_g,
        "overallHydrationPct": overall_hydration_pct,
        "saltPct": salt_pct,
        "yeastPct": yeast_pct,
        "prefermentFlourPct": preferment_flour_pct,
        "prefermentHydrationPct": preferment_hydration_pct,
        "totalWaterG": total_water_g,
        "totalSaltG": total_salt_g,
        "totalYeastG": total_yeast_g,
        "prefermentFlourG": preferment_flour_g,
        "prefermentWaterG": preferment_water_g,
        "prefermentTotalG": preferment_total_g,
        "seedStarterG": seed_starter_g,
        "remainingFlourG": remaining_flour_g,
        "remainingWaterG": remaining_water_g,
        "totalDoughG": total_dough_g,
        "flourExceeded": flour_exceeded,
        "waterExceeded": water_exceeded,
        "warnings": warnings,
    }
