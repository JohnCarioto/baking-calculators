# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Baking physics helpers: pan conversion, reduction targets, and high-altitude adjustments."""

from __future__ import annotations

import math
from typing import Any

from .spoon import GRAMS_PER_TSP
from .util import js_div, js_floor, js_max, js_prop_num, js_round, js_str, js_to_number

PANS: list[dict[str, Any]] = [
    {"id": "loaf-8x4", "label": "8\u00d74 in loaf pan (6 cups, 2.5\u2033 deep)", "cups": 6, "depthIn": 2.5, "areaIn2": 32},
    {"id": "loaf-9x5", "label": "9\u00d75 in loaf pan (8 cups, 2.75\u2033 deep)", "cups": 8, "depthIn": 2.75, "areaIn2": 45},
    {"id": "square-8", "label": "8\u00d78 in square pan (8 cups, 2\u2033 deep)", "cups": 8, "depthIn": 2, "areaIn2": 64},
    {"id": "square-9", "label": "9\u00d79 in square pan (10 cups, 2\u2033 deep)", "cups": 10, "depthIn": 2, "areaIn2": 81},
    {"id": "rect-9x13", "label": "9\u00d713 in rectangular pan (15 cups, 2\u2033 deep)", "cups": 15, "depthIn": 2, "areaIn2": 117},
    {"id": "jelly-roll", "label": "15\u00d710 in jelly-roll pan (10 cups, 1\u2033 deep)", "cups": 10, "depthIn": 1, "areaIn2": 150},
    {"id": "round-8", "label": "8 in round cake pan (6 cups, 2\u2033 deep)", "cups": 6, "depthIn": 2, "areaIn2": 50.3},
    {"id": "round-9", "label": "9 in round cake pan (8 cups, 2\u2033 deep)", "cups": 8, "depthIn": 2, "areaIn2": 63.6},
    {"id": "round-10", "label": "10 in round cake pan (11 cups, 2\u2033 deep)", "cups": 11, "depthIn": 2, "areaIn2": 78.5},
    {"id": "muffin-12", "label": "12-cup standard muffin tin (6 cups total, 1.5\u2033 deep)", "cups": 6, "depthIn": 1.5, "areaIn2": 56},
    {"id": "muffin-24", "label": "24-cup mini muffin tin (3 cups total, 1\u2033 deep)", "cups": 3, "depthIn": 1, "areaIn2": 42},
]


def find_pan(pan_id: str) -> dict[str, Any]:
    """Return the pan dictionary matching pan_id or raise ValueError."""
    for p in PANS:
        if p["id"] == pan_id:
            return p
    raise ValueError("Unknown pan: " + js_str(pan_id))


def _coerce_pan_count(count: Any) -> float:
    f = js_floor(js_to_number(count))
    if f == 0 or (isinstance(f, float) and math.isnan(f)):
        f = 1
    return js_max(1, f)


def pan_conversion(from_id: str, from_count: float, to_id: str, to_count: float) -> dict[str, Any]:
    """Compare original and target pan setups and compute volume/depth/area ratios."""
    from_pan = find_pan(from_id)
    to_pan = find_pan(to_id)
    c1 = _coerce_pan_count(from_count)
    c2 = _coerce_pan_count(to_count)
    vol_from = from_pan["cups"] * c1
    vol_to = to_pan["cups"] * c2
    volume_ratio = js_div(vol_to, vol_from)
    depth_ratio = js_div(to_pan["depthIn"], from_pan["depthIn"])
    area_ratio = js_div(to_pan["areaIn2"] * c2, from_pan["areaIn2"] * c1)
    if depth_ratio < 0.88:
        bake_time = "Shorten 15\u201330%"
    elif depth_ratio > 1.12:
        bake_time = "Extend 15\u201330%"
    else:
        bake_time = "Similar time"
    unscaled_fill_pct = js_round(js_div(100, volume_ratio))
    overflow_risk = js_div(1, volume_ratio) > 1.15
    return {
        "from": from_pan,
        "to": to_pan,
        "volFrom": vol_from,
        "volTo": vol_to,
        "volumeRatio": volume_ratio,
        "depthRatio": depth_ratio,
        "areaRatio": area_ratio,
        "bakeTime": bake_time,
        "unscaledFillPct": unscaled_fill_pct,
        "overflowRisk": overflow_risk,
    }


REDUCTION_PRESETS: list[dict[str, Any]] = [
    {
        "id": "stout",
        "label": "Imperial stout",
        "rawG": 355,
        "targetG": 42,
        "note": "Simmer 12 oz (355 g) of imperial stout for 20\u201330 min to a ~40\u201345 g syrup. Going lower risks scorching the solids.",
    },
    {
        "id": "irish-cream",
        "label": "Irish cream liqueur",
        "rawG": 120,
        "targetG": 65,
        "note": "Simmer 120 ml of Irish cream liqueur gently for 5\u20137 min to ~65 g. Boiling harder can split the dairy.",
    },
    {
        "id": "banana",
        "label": "Banana pur\u00e9e (-25%)",
        "rawG": 320,
        "targetG": 240,
        "note": "Simmer 320 g of mashed ripe banana for 5\u20137 min until about 80 g of water evaporates (25% loss), concentrating the solids.",
    },
    {
        "id": "apple",
        "label": "Saut\u00e9ed apples (-30%)",
        "rawG": 189,
        "targetG": 125,
        "note": "Saut\u00e9 165 g diced apple with 14 g butter and 10 g lemon juice (189 g raw) for 4\u20135 min until the pan looks nearly dry (~125 g).",
    },
]


def reduction(pot_g: float, raw_g: float, target_g: float) -> dict[str, Any]:
    """Compute target scale weight, moisture loss, and concentration for a reduction."""
    if (
        isinstance(raw_g, bool)
        or not isinstance(raw_g, (int, float))
        or isinstance(target_g, bool)
        or not isinstance(target_g, (int, float))
        or not (raw_g > 0)
        or not (target_g > 0)
    ):
        raise ValueError("Raw and target masses must be above 0 g")
    pot_f = js_to_number(pot_g)
    raw_f = js_to_number(raw_g)
    target_f = js_to_number(target_g)
    lost_g = js_max(0, raw_f - target_f)
    return {
        "pullAtG": pot_f + target_f,
        "lostG": lost_g,
        "pctLost": js_div(100 * lost_g, raw_f),
        "concentration": js_div(raw_f, target_f),
        "nothingToReduce": target_f >= raw_f,
    }


_LEAVENER_CHART: list[tuple[float, list[float]]] = [
    (1, [7 / 8, 1 / 2, 1 / 4]),
    (1.5, [1.25, 0.75, 0.5]),
    (2, [1.5, 1, 0.75]),
    (2.5, [1.75, 1.25, 1]),
    (3, [2, 1.25, 1]),
    (3.5, [2.5, 1.5, 1]),
    (4, [2.5, 1.5, 1]),
]


def altitude_band(feet: float) -> int:
    """Elevation band index for the leavener chart: -1 below 3,000 ft, else 0, 1, or 2."""
    feet = js_to_number(feet)
    if feet < 3000:
        return -1
    if feet < 5000:
        return 0
    if feet < 6500:
        return 1
    return 2


def leavener_at_altitude(tsp: float, feet: float) -> float:
    """Teaspoons of leavener to use at elevation feet given sea-level tsp."""
    band = altitude_band(feet)
    tsp = js_to_number(tsp)
    if not (tsp > 0):
        return 0
    if band < 0:
        return tsp
    first = _LEAVENER_CHART[0]
    last = _LEAVENER_CHART[-1]
    if tsp <= first[0]:
        return tsp * (first[1][band] / first[0])
    if tsp >= last[0]:
        return tsp * (last[1][band] / last[0])
    for idx in range(1, len(_LEAVENER_CHART)):
        t1, v1 = _LEAVENER_CHART[idx]
        t0, v0 = _LEAVENER_CHART[idx - 1]
        if tsp <= t1:
            f = (tsp - t0) / (t1 - t0)
            return v0[band] + f * (v1[band] - v0[band])
    return tsp


def altitude_adjust(i: dict[str, Any]) -> dict[str, Any]:
    """Adjust a sea-level recipe for elevation."""
    feet = js_prop_num(i, "feet")
    oven_f = js_prop_num(i, "ovenF")
    flour_g = js_prop_num(i, "flourG")
    powder_g = js_prop_num(i, "powderG")
    soda_g = js_prop_num(i, "sodaG")
    sugar_g = js_prop_num(i, "sugarG")
    liquid_g = js_prop_num(i, "liquidG")

    band = altitude_band(feet)
    high = feet >= 3000
    cut_soda = i.get("leaveners") == "both"
    powder_tsp = powder_g / GRAMS_PER_TSP["powder"]
    soda_tsp = soda_g / GRAMS_PER_TSP["soda"]
    powder_to = leavener_at_altitude(powder_tsp, feet) * GRAMS_PER_TSP["powder"]
    soda_to = leavener_at_altitude(soda_tsp, feet) * GRAMS_PER_TSP["soda"] if cut_soda else i.get("sodaG")
    temp_add = 0 if not high else (25 if feet >= 6500 else 15)
    flour_add = 0 if feet < 3500 else 8 * (1 + js_floor((feet - 3500) / 1500))
    sugar_cut = sugar_g * (12.5 / 200) if high else 0
    liquid_add = 22 + ((feet - 3000) / 1000) * 7.5 if high else 0
    warnings: list[str] = []
    if feet > 8000:
        warnings.append(
            "King Arthur's chart stops at 8,000 ft; results above that are extrapolated, so test and adjust."
        )
    return {
        "feet": i.get("feet"),
        "band": band,
        "boilF": 212 - (feet / 1000) * 1.8,
        "tempAddF": temp_add,
        "ovenToF": oven_f + temp_add,
        "bakeTime": "Shorten by about 5\u20138 min per 30 min of baking" if high else "No change",
        "powder": {"from": i.get("powderG"), "to": powder_to, "keep": js_div(powder_to, powder_g) if powder_g > 0 else 1},
        "soda": {
            "from": i.get("sodaG"),
            "to": soda_to,
            "keep": js_div(soda_to, soda_g) if soda_g > 0 else 1,
            "cut": cut_soda,
        },
        "flour": {"from": i.get("flourG"), "to": flour_g + flour_add},
        "sugar": {"from": i.get("sugarG"), "to": sugar_g - sugar_cut},
        "liquid": {"from": i.get("liquidG"), "to": liquid_g + liquid_add},
        "warnings": warnings,
    }
