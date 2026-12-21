# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Cake ratio and batter balance evaluator ported from public/js/core/cake-ratio.js."""

from __future__ import annotations

import math
from typing import Any

from .util import js_div, js_is_finite, js_num_str, js_round, js_str, js_to_fixed, to_number

BUTTER_WATER_FRACTION: float = 0.17
EGG_WATER_FRACTION: float = 0.75

CAKE_STYLES: dict[str, dict[str, Any]] = {
    "highratio": {"id": "highratio", "label": "High-ratio layer cake", "minSugarPct": 75, "maxSugarPct": 140},
    "pound": {"id": "pound", "label": "Classical pound cake", "minSugarPct": 75, "maxSugarPct": 105},
    "oil": {"id": "oil", "label": "Oil / chiffon cake", "minSugarPct": 75, "maxSugarPct": 130},
    "muffin": {"id": "muffin", "label": "Quick bread / muffin", "minSugarPct": 35, "maxSugarPct": 95},
}

FAT_TYPES: dict[str, dict[str, Any]] = {
    "butter": {"id": "butter", "label": "Butter (17% water)", "waterFraction": BUTTER_WATER_FRACTION},
    "oil": {"id": "oil", "label": "Oil / shortening (0% water)", "waterFraction": 0},
}

EGG_TO_FAT_MIN_RATIO: float = 0.9
LIQUID_TO_SUGAR_MIN_RATIO: float = 0.95
BAKING_POWDER_MAX_PCT: float = 4.05


def evaluate_cake_ratio(input_data: dict[str, Any] | None) -> dict[str, Any]:
    """Evaluate a cake or quick-bread batter against four practical formulation guidelines."""
    i = input_data if isinstance(input_data, dict) else {}
    style_id = "highratio" if "style" not in i else i["style"]
    fat_type_id = "butter" if "fatType" not in i else i["fatType"]

    if not isinstance(style_id, str) or style_id not in CAKE_STYLES:
        raise ValueError("Unknown cake style: " + js_str(style_id))
    if not isinstance(fat_type_id, str) or fat_type_id not in FAT_TYPES:
        raise ValueError("Unknown fat type: " + js_str(fat_type_id))

    style = CAKE_STYLES[style_id]
    fat_type = FAT_TYPES[fat_type_id]

    flour_g = to_number(i.get("flourG"), {"min": -1e9, "max": 1e9, "fallback": math.nan})
    sugar_g = to_number(i.get("sugarG"), {"min": -1e9, "max": 1e9, "fallback": math.nan})
    fat_g = to_number(i.get("fatG"), {"min": -1e9, "max": 1e9, "fallback": math.nan})
    eggs_g = to_number(i.get("eggsG"), {"min": -1e9, "max": 1e9, "fallback": math.nan})
    liquid_g = to_number(i.get("liquidG"), {"min": -1e9, "max": 1e9, "fallback": math.nan})
    baking_powder_g = to_number(i.get("bakingPowderG"), {"min": -1e9, "max": 1e9, "fallback": math.nan})

    if not js_is_finite(flour_g) or flour_g <= 0:
        raise ValueError("Flour mass must be above 0 g")
    if (
        not js_is_finite(sugar_g) or sugar_g < 0
        or not js_is_finite(fat_g) or fat_g < 0
        or not js_is_finite(eggs_g) or eggs_g < 0
        or not js_is_finite(liquid_g) or liquid_g < 0
        or not js_is_finite(baking_powder_g) or baking_powder_g < 0
    ):
        raise ValueError("Ingredient masses must be 0 g or more")

    fat_water_g = fat_g * fat_type["waterFraction"]
    sugar_pct = js_div(sugar_g, flour_g) * 100
    fat_pct = js_div(fat_g, flour_g) * 100
    baking_powder_pct = js_div(baking_powder_g, flour_g) * 100
    total_free_liquid_g = liquid_g + eggs_g * EGG_WATER_FRACTION + fat_water_g
    true_hydration_pct = js_div(total_free_liquid_g, flour_g) * 100
    total_liquid_mass_g = liquid_g + eggs_g
    egg_to_fat_pct = js_div(eggs_g, fat_g) * 100 if fat_g > 0 else None

    if sugar_pct > style["maxSugarPct"]:
        sugar_msg = "Excess sugar weakens starch gelatinization and risks center collapse."
    elif sugar_pct < style["minSugarPct"]:
        sugar_msg = "Low sugar yields a drier, breadier crumb."
    else:
        sugar_msg = "Within structural balance window."

    egg_ok = eggs_g >= fat_g * EGG_TO_FAT_MIN_RATIO
    liq_ok = total_liquid_mass_g >= sugar_g * LIQUID_TO_SUGAR_MIN_RATIO
    bp_ok = baking_powder_pct <= BAKING_POWDER_MAX_PCT

    checks = [
        {
            "id": "sugar-to-flour",
            "name": "Sugar-to-Flour Ratio",
            "val": js_to_fixed(sugar_pct, 0) + "% (target " + js_num_str(style["minSugarPct"]) + "\u2013" + js_num_str(style["maxSugarPct"]) + "%)",
            "ok": sugar_pct >= style["minSugarPct"] and sugar_pct <= style["maxSugarPct"],
            "msg": sugar_msg,
        },
        {
            "id": "egg-to-fat",
            "name": "Egg-to-Fat Emulsion Rule (Eggs \u2265 Fat)",
            "val": "Eggs " + js_num_str(eggs_g) + " g vs Fat " + js_num_str(fat_g) + " g (" + (js_to_fixed(egg_to_fat_pct, 0) if egg_to_fat_pct is not None else "\u221e") + "%)",
            "ok": egg_ok,
            "msg": (
                "Fat exceeds egg binding capacity \u2014 risk of curdled batter or greasy, dense streak."
                if not egg_ok
                else "Sufficient egg protein & lecithin to emulsify fat phase."
            ),
        },
        {
            "id": "liquid-to-sugar",
            "name": "Liquid-to-Sugar Dissolution (Eggs + Liquid \u2265 Sugar)",
            "val": js_num_str(js_round(total_liquid_mass_g)) + " g liquid+eggs vs " + js_num_str(sugar_g) + " g sugar",
            "ok": liq_ok,
            "msg": (
                "Insufficient moisture to dissolve sugar \u2014 expect crusty top and tight, dry crumb."
                if not liq_ok
                else "Adequate solvent to dissolve sucrose and gelatinize starch."
            ),
        },
        {
            "id": "baking-powder-ceiling",
            "name": "Baking Powder Ceiling (\u2264 4.0% of Flour)",
            "val": js_to_fixed(baking_powder_pct, 2) + "% (" + js_to_fixed(baking_powder_g, 1) + " g / " + js_num_str(flour_g) + " g flour)",
            "ok": bp_ok,
            "msg": (
                "Exceeds optimal 4.0% ceiling \u2014 risk of coarse gas tunneling, metallic taste, and post-bake collapse."
                if not bp_ok
                else "Cleanly within optimal expansion ceiling."
            ),
        },
    ]

    pass_count = sum(1 for c in checks if c["ok"])
    total_checks = len(checks)
    warnings = [c["name"] + ": " + c["msg"] for c in checks if not c["ok"]]

    return {
        "style": style,
        "fatType": fat_type,
        "flourG": flour_g,
        "sugarG": sugar_g,
        "fatG": fat_g,
        "eggsG": eggs_g,
        "liquidG": liquid_g,
        "bakingPowderG": baking_powder_g,
        "sugarPct": sugar_pct,
        "fatPct": fat_pct,
        "bakingPowderPct": baking_powder_pct,
        "fatWaterG": fat_water_g,
        "totalFreeLiquidG": total_free_liquid_g,
        "trueHydrationPct": true_hydration_pct,
        "totalLiquidMassG": total_liquid_mass_g,
        "eggToFatPct": egg_to_fat_pct,
        "passCount": pass_count,
        "totalChecks": total_checks,
        "checks": checks,
        "warnings": warnings,
    }
