# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Convert grams to household spoon measures (approximate; weighing is always better)."""

from __future__ import annotations

from typing import Any

from .util import js_floor, js_is_finite, js_num_str, js_round, js_to_fixed

GRAMS_PER_TSP: dict[str, float] = {
    "soda": 4.6,
    "powder": 4.0,
    "salt": 6.0,
    "creamTartar": 3.0,
    "spice": 2.6,
    "extract": 5.0,
    "cornstarch": 2.8,
    "milkPowder": 2.8,
    "espresso": 2.0,
    "water": 5.0,
    "yeast": 3.1,
}

_QUARTER_FRACS = ["", "1/4", "1/2", "3/4"]
_EIGHTH_FRACS = [
    "",
    "\u215b",
    "\u00bc",
    "\u00bc + \u215b",
    "\u00bd",
    "\u00bd + \u215b",
    "\u00be",
    "\u00be + \u215b",
]


def approx_spoon(grams: Any, kind: Any) -> str:
    """Describe grams of an ingredient as spoons in quarter-teaspoon steps (Tbsp above 3 tsp)."""
    per_tsp = GRAMS_PER_TSP.get(kind) if isinstance(kind, str) else None
    if not per_tsp:
        return "weigh (g)"
    if not js_is_finite(grams) or grams <= 0:
        return "-"
    gf = float(grams)
    leavener = kind == "soda" or kind == "powder"
    tsp = gf / per_tsp
    if tsp >= 3:
        tbsp = js_round((tsp / 3) * 4) / 4
        return "\u2248 " + js_num_str(tbsp) + " Tbsp"
    if tsp < 0.2:
        base = "1 small pinch" if tsp < 0.1 else "1 generous pinch"
        if leavener:
            return base + " (weigh " + js_to_fixed(gf, 1) + " g)"
        return base + " (acceptable: scant 1/4 tsp)"
    quarters = js_round(tsp * 4)
    whole = js_floor(quarters / 4)
    frac = _QUARTER_FRACS[int(quarters) % 4]
    diff = tsp - quarters / 4
    modifier = "" if abs(diff) < 0.04 else ("scant " if diff < 0 else "generous ")
    amount = (js_num_str(whole) + (" " + frac if frac else "")) if whole else frac
    text = modifier + amount + " tsp"
    if leavener and modifier:
        return "\u2248 " + text + " (weigh " + js_to_fixed(gf, 1) + " g)"
    return "\u2248 " + text


def spoon_eighths(tsp: Any) -> str:
    """Eighth-teaspoon spoon measure used by the leavening calculator."""
    if not js_is_finite(tsp) or tsp <= 0:
        return "none"
    tf = float(tsp)
    eighths = js_round(tf * 8)
    if eighths == 0:
        return "a pinch (under \u215b tsp)"
    whole = js_floor(eighths / 8)
    rest = int(eighths) % 8
    frac = _EIGHTH_FRACS[rest]
    off = tf - eighths / 8
    word = "" if abs(off) < 0.03 else ("scant " if off < 0 else "generous ")
    amount = (js_num_str(whole) + (" + " + frac if frac else "")) if whole else frac
    return "\u2248 " + word + amount + " tsp"
