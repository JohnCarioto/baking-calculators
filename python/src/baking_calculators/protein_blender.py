# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Flour protein blend solver ported from public/js/core/protein-blender.js."""

from __future__ import annotations

import math
from typing import Any

from .util import js_div, js_is_finite, js_str, js_to_fixed, to_number

FLOURS: list[dict[str, Any]] = [
    {"id": "cornstarch", "name": "Cornstarch (0.0% protein)", "shortName": "Cornstarch", "proteinPct": 0.0},
    {"id": "cake", "name": "Cake flour (7.5%)", "shortName": "Cake flour", "proteinPct": 7.5},
    {"id": "pastry", "name": "Pastry flour (8.5%)", "shortName": "Pastry flour", "proteinPct": 8.5},
    {"id": "soft-ap", "name": "Southern / soft all-purpose flour (9.0%)", "shortName": "Soft AP flour", "proteinPct": 9.0},
    {"id": "standard-ap", "name": "Standard all-purpose flour (10.5%)", "shortName": "Standard AP flour", "proteinPct": 10.5},
    {"id": "high-ap", "name": "High-protein all-purpose flour (11.7%)", "shortName": "High-protein AP flour", "proteinPct": 11.7},
    {"id": "bread", "name": "Bread flour (12.7%)", "shortName": "Bread flour", "proteinPct": 12.7},
    {"id": "whole-wheat", "name": "Whole-wheat / graham flour (13.5%*)", "shortName": "Whole-wheat / graham", "proteinPct": 13.5},
    {"id": "high-gluten", "name": "High-gluten flour (14.2%)", "shortName": "High-gluten flour", "proteinPct": 14.2},
    {"id": "vital-wheat-gluten", "name": "Vital wheat gluten (75.0%)", "shortName": "Vital wheat gluten", "proteinPct": 75.0},
]

PROTEIN_PRESETS: list[dict[str, Any]] = [
    {"id": "cake", "label": "Cake / tender muffin (8.0%)", "targetPct": 8.0, "lowId": "cake", "highId": "standard-ap"},
    {"id": "pastry", "label": "Pastry / scone (9.5%)", "targetPct": 9.5, "lowId": "cornstarch", "highId": "standard-ap"},
    {"id": "cookie", "label": "Standard cookie (10.5%)", "targetPct": 10.5, "lowId": "standard-ap", "highId": "bread"},
    {"id": "chewy-cookie", "label": "Chewy cookie (11.9%)", "targetPct": 11.9, "lowId": "standard-ap", "highId": "bread"},
    {"id": "artisan-bread", "label": "Artisan bread (13.0%)", "targetPct": 13.0, "lowId": "high-ap", "highId": "high-gluten"},
]

CORNSTARCH_MAX_SHARE: float = 0.15


def find_flour(flour_id: Any) -> dict[str, Any]:
    """Return the flour entry matching flour_id or raise ValueError."""
    for f in FLOURS:
        if f["id"] == flour_id:
            return f
    raise ValueError("Unknown flour: " + js_str(flour_id))


def blend_flour(input_data: dict[str, Any] | None) -> dict[str, Any]:
    """Solve the two-component flour blend for a target protein percentage."""
    i = input_data if isinstance(input_data, dict) else {}
    low = find_flour(i.get("lowId"))
    high = find_flour(i.get("highId"))

    mass = to_number(i.get("totalMassG"), {"min": -1e9, "max": 1e9, "fallback": math.nan})
    target = to_number(i.get("targetProteinPct"), {"min": -1e9, "max": 1e9, "fallback": math.nan})

    def _fail(error: str) -> dict[str, Any]:
        return {
            "ok": False,
            "error": error,
            "warnings": [error],
            "low": low,
            "high": high,
            "totalMassG": mass,
            "targetProteinPct": target,
            "lowFraction": None,
            "highFraction": None,
            "lowPct": None,
            "highPct": None,
            "lowMassG": None,
            "highMassG": None,
            "note": "",
        }

    if not js_is_finite(mass) or mass <= 0:
        return _fail("Total flour mass must be above 0 g.")
    if not js_is_finite(target) or target < 0 or target > 100:
        return _fail("Target protein percentage must be between 0% and 100%.")
    if low["proteinPct"] >= high["proteinPct"]:
        return _fail("Select a lower-protein component strictly below your higher-protein component.")
    if target < low["proteinPct"] or target > high["proteinPct"]:
        return _fail(
            "Target " + js_to_fixed(target, 1) + "% is outside the blend range (" +
            js_to_fixed(low["proteinPct"], 1) + "%\u2013" + js_to_fixed(high["proteinPct"], 1) +
            "%). Pick a lower starch/cake flour or higher bread/vital wheat gluten component."
        )

    high_fraction = js_div(target - low["proteinPct"], high["proteinPct"] - low["proteinPct"])
    low_fraction = 1 - high_fraction
    low_mass_g = mass * low_fraction
    high_mass_g = mass * high_fraction

    warnings: list[str] = []
    if low["proteinPct"] == 0 and low_fraction > CORNSTARCH_MAX_SHARE:
        warnings.append("Cornstarch is above 15% of the total flour mass, which can give a chalky mouthfeel.")

    if low["proteinPct"] == 0:
        note = "Cornstarch note: keep cornstarch under 15% of total flour mass to avoid chalky mouthfeel."
    elif high["proteinPct"] == 75:
        note = "Vital wheat gluten note: hydrate thoroughly and rest dough 20+ min to prevent tough chew."
    else:
        note = "Blended wheat flours hydrate cleanly; higher-protein blends (>12%) benefit from 30\u201360 min chilling."

    return {
        "ok": True,
        "error": None,
        "warnings": warnings,
        "low": low,
        "high": high,
        "totalMassG": mass,
        "targetProteinPct": target,
        "lowFraction": low_fraction,
        "highFraction": high_fraction,
        "lowPct": low_fraction * 100,
        "highPct": high_fraction * 100,
        "lowMassG": low_mass_g,
        "highMassG": high_mass_g,
        "note": note,
    }
