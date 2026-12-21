# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Butter phase, water restoration, fat swaps, and rule-of-thumb cookie texture model."""

from __future__ import annotations

import math
from typing import Any

from .util import js_div, js_max, js_min, js_num_str, js_prop_num, js_round, js_str, js_to_number

BUTTER_TYPES: list[dict[str, Any]] = [
    {"id": "us", "label": "US standard (~81% fat, 17% water)", "fat": 0.81, "water": 0.17},
    {"id": "euro", "label": "European-style (~83% fat, 15% water)", "fat": 0.83, "water": 0.15},
    {"id": "high-moisture", "label": "High-moisture (~80% fat, 18% water)", "fat": 0.8, "water": 0.18},
]

PHASES: dict[str, dict[str, Any]] = {
    "soft": {
        "label": "Softened (65\u00b0F)",
        "loss": 0,
        "cool": "65\u00b0F (18\u00b0C)",
        "chill": "Optional (0\u201330 min)",
        "spread": 0,
        "chew": 0,
        "crisp": 0,
        "brown": 0,
        "desc": "Intact emulsion in butter's narrow plastic range (60\u201370\u00b0F). Traps air during creaming for balanced lift.",
    },
    "slurry": {
        "label": "Partially melted (100\u00b0F)",
        "loss": 0.01,
        "cool": "95\u00b0F (35\u00b0C)",
        "chill": "15\u201330 min",
        "spread": 5,
        "chew": 15,
        "crisp": 5,
        "brown": 5,
        "desc": "About 75% liquid with soft chunks, stirred smooth. Almost no water is lost; glossy tops and little chilling needed.",
    },
    "melted": {
        "label": "Fully melted (125\u00b0F)",
        "loss": 0.05,
        "cool": "under 100\u00b0F (38\u00b0C)",
        "chill": "30\u201360 min",
        "spread": 18,
        "chew": 20,
        "crisp": 12,
        "brown": 8,
        "desc": "Breaks the water-in-oil emulsion. Sugar dissolves fast for shiny, crackled tops; chill the dough to prevent greasy spread.",
    },
    "simmer": {
        "label": "Simmered (195\u00b0F)",
        "loss": 0.25,
        "cool": "under 100\u00b0F (38\u00b0C)",
        "chill": "45\u201360 min",
        "spread": 12,
        "chew": 10,
        "crisp": 15,
        "brown": 12,
        "desc": "Gentle bubbling drives off roughly 25% of the butter's water. Less gluten hydration gives a richer, shorter bite.",
    },
    "brown": {
        "label": "Browned (270\u00b0F)",
        "loss": 0.9,
        "cool": "under 212\u00b0F, then under 100\u00b0F",
        "chill": "60 min",
        "spread": 8,
        "chew": 18,
        "crisp": 15,
        "brown": 30,
        "desc": "Toasts the milk solids at 250\u2013290\u00b0F and boils off about 90% of the water. Restoring part of that water (not all of it) keeps the dough cohesive without turning slack.",
    },
}

RESTORE_PRESETS: list[dict[str, Any]] = [
    {"id": "standard", "label": "Standard (72% of lost water, ~25 g for 227 g US butter, browned)", "frac": 0.72},
    {"id": "partial", "label": "Partial (43%, ~15 g for 227 g US butter, browned)", "frac": 0.43},
    {"id": "full", "label": "Full restore (100%)", "frac": 1},
    {"id": "none", "label": "No restore (0 g)", "frac": 0},
]

SWAP_FATS: list[dict[str, Any]] = [
    {"id": "none", "label": "None (100% butter)"},
    {"id": "shortening", "label": "Vegetable shortening (high melt)"},
    {"id": "oil", "label": "Neutral liquid oil (canola, vegetable)"},
    {"id": "coconut", "label": "Virgin coconut oil (76\u00b0F melt)"},
    {"id": "ghee", "label": "Browned ghee (anhydrous butterfat)"},
]

FLOUR_PROFILES: list[dict[str, Any]] = [
    {"id": "cake", "label": "Cake or pastry (~8% protein)"},
    {"id": "ap", "label": "100% all-purpose (~11%)"},
    {"id": "hybrid", "label": "85% AP + 15% bread (~11.5%)"},
    {"id": "bread", "label": "50% AP + 50% bread (~12.5%)"},
]

OVEN_TEMPS: list[dict[str, Any]] = [
    {"value": 325, "label": "325\u00b0F (165\u00b0C): slow set, wide spread"},
    {"value": 350, "label": "350\u00b0F (177\u00b0C): balanced"},
    {"value": 375, "label": "375\u00b0F (190\u00b0C): fast edge set"},
]

CHILL_TIMES: list[dict[str, Any]] = [
    {"value": 0, "label": "None (bake immediately)"},
    {"value": 30, "label": "30 min (brief firm-up)"},
    {"value": 60, "label": "60 min (fat crystallization)"},
    {"value": 720, "label": "12\u201324 hr (deep hydration and flavor)"},
]


def _find(items: list[dict[str, Any]], item_id: Any, what: str) -> dict[str, Any]:
    for x in items:
        if x["id"] == item_id:
            return x
    raise ValueError("Unknown " + what + ": " + js_str(item_id))


def butter_balance(i: dict[str, Any]) -> dict[str, Any]:
    """Water and fat bookkeeping for a butter amount, heating phase, and optional fat swap."""
    butter = _find(BUTTER_TYPES, i.get("butterType"), "butter type")
    phase_key = i.get("phase")
    phase = PHASES.get(phase_key) if isinstance(phase_key, str) else None
    if not phase:
        raise ValueError("Unknown phase: " + js_str(phase_key))
    swap_type = i.get("swapType")
    _find(SWAP_FATS, swap_type, "fat")

    butter_g = js_max(0, js_prop_num(i, "butterG"))
    swap_pct = 0 if swap_type == "none" else js_min(100, js_max(0, js_prop_num(i, "swapPct")))
    baseline_fat = butter_g * butter["fat"]
    replaced_g = butter_g * (swap_pct / 100)
    kept_g = butter_g - replaced_g
    swap_mode = i.get("swapMode")
    secondary_g = replaced_g * butter["fat"] if swap_mode == "fatEq" else replaced_g
    total_fat = kept_g * butter["fat"] + secondary_g
    extra_fat = total_fat - baseline_fat
    evaporated = kept_g * butter["water"] * phase["loss"]
    swap_water_missing = replaced_g * butter["water"]
    total_water_lost = evaporated + swap_water_missing
    restore_frac = js_min(1, js_max(0, js_prop_num(i, "restoreFrac")))
    water_to_add = total_water_lost * restore_frac

    warnings: list[str] = []
    if phase_key == "brown" and kept_g > 0:
        warnings.append(
            "Safety: cool browned butter for 5 minutes (below 212\u00b0F) before stirring in water, so the hot fat does not spatter."
        )
    if swap_mode == "mass1to1" and extra_fat >= 5:
        warnings.append(
            "A 1:1 mass swap adds "
            + js_num_str(js_round(extra_fat))
            + " g of pure fat. Switch to fat-equivalent mode to avoid greasy spread."
        )
    if swap_type == "oil" and swap_pct >= 50:
        warnings.append(
            "With 50% or more liquid oil the dough cannot hold creaming air; chill 30\u201360 min to control spread."
        )

    return {
        "butter": butter,
        "phase": phase,
        "swapPct": swap_pct,
        "baselineFat": baseline_fat,
        "replacedG": replaced_g,
        "keptG": kept_g,
        "secondaryG": secondary_g,
        "totalFat": total_fat,
        "extraFat": extra_fat,
        "extraFatPct": js_div(100 * extra_fat, baseline_fat) if baseline_fat > 0 else 0,
        "evaporated": evaporated,
        "swapWaterMissing": swap_water_missing,
        "totalWaterLost": total_water_lost,
        "restoreFrac": restore_frac,
        "waterToAdd": water_to_add,
        "warnings": warnings,
    }


def predict_texture(i: dict[str, Any]) -> dict[str, Any]:
    """Directional cookie texture heuristic returning 5-98 scores and a descriptive profile."""
    phase_key = i.get("phase")
    p = PHASES.get(phase_key) if isinstance(phase_key, str) else None
    if not p:
        raise ValueError("Unknown phase: " + js_str(phase_key))

    brown_sugar_pct = js_min(100, js_max(0, js_prop_num(i, "brownSugarPct")))
    flr = i.get("flour")
    raw_extra = i.get("extraFat")
    if raw_extra is None or raw_extra == 0 or (isinstance(raw_extra, float) and math.isnan(raw_extra)):
        extra_val = 0.0
    else:
        extra_val = js_to_number(raw_extra)
    extra = js_max(0, extra_val)
    oven_f = js_prop_num(i, "ovenF")
    chill_min = js_prop_num(i, "chillMin")
    restore_frac = i.get("restoreFrac")

    chill_spread = 22 if chill_min >= 60 else (12 if chill_min >= 30 else 0)
    flour_chew = 18 if flr == "bread" else (10 if flr == "hybrid" else (-18 if flr == "cake" else 0))
    brown_dry_penalty = 18 if (phase_key == "brown" and restore_frac == 0) else 0

    spread = 50 + p["spread"] + (50 - brown_sugar_pct) * 0.35 + (350 - oven_f) * 0.45 - chill_spread + extra * 0.35
    chew = 55 + p["chew"] + (brown_sugar_pct - 50) * 0.38 + flour_chew - brown_dry_penalty
    crisp = 50 + p["crisp"] + (50 - brown_sugar_pct) * 0.35 + (oven_f - 350) * 0.4
    brown = 55 + p["brown"] + (brown_sugar_pct - 50) * 0.25 + (oven_f - 350) * 0.35 + (10 if chill_min >= 720 else 0)

    swap_type = i.get("swapType")
    swap_pct = 0.0 if swap_type == "none" else js_prop_num(i, "swapPct")
    if swap_type == "shortening":
        spread -= swap_pct * 0.35
        chew -= swap_pct * 0.1
        crisp -= swap_pct * 0.15
    if swap_type == "oil":
        spread += swap_pct * 0.25
        chew += swap_pct * 0.15
        crisp += swap_pct * 0.1
    if swap_type == "ghee":
        brown += swap_pct * 0.15

    def _clamp(v: float) -> int | float:
        return js_max(5, js_min(98, js_round(v)))

    scores = {
        "spread": _clamp(spread),
        "chew": _clamp(chew),
        "crisp": _clamp(crisp),
        "brown": _clamp(brown),
    }
    spread_txt = "Thin and wide" if scores["spread"] > 65 else ("Thick and domed" if scores["spread"] < 38 else "Balanced dome")
    chew_txt = "deeply chewy center" if scores["chew"] > 65 else ("short, tender bite" if scores["chew"] < 40 else "moderately chewy")
    crisp_txt = "crisp caramelized perimeter." if scores["crisp"] > 65 else "soft edges."
    profile = spread_txt + ", " + chew_txt + ", " + crisp_txt
    return {**scores, "profile": profile}
