# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Leavening estimator: baking soda and baking powder sizing from recipe acids and rise target."""

from __future__ import annotations

import math
from typing import Any

from .spoon import GRAMS_PER_TSP
from .util import js_div, js_is_finite, js_max, js_min, js_prop_num, js_round, js_str, js_to_fixed, js_to_number

SODA_G_PER_TSP: float = GRAMS_PER_TSP["soda"]
POWDER_G_PER_TSP: float = GRAMS_PER_TSP["powder"]

POWDER_G_PER_G_SODA_GAS: float = 3.7

MOLASSES_NV: float = 0.7

ACID_NV: dict[str, float] = {
    "buttermilk": 0.95,
    "plain yogurt": 0.95,
    "sour cream": 1.0,
    "honey": 0.35,
    "molasses": MOLASSES_NV,
    "light brown sugar": 0.035 * MOLASSES_NV,
    "dark brown sugar": 0.065 * MOLASSES_NV,
    "natural cocoa": 2.5,
    "dutch cocoa": 0.0,
    "cream of tartar": 45.0,
    "lemon juice": 6.2,
    "vinegar (5%)": 7.0,
}

SELF_RISING_POWDER_PER_100G: float = 4.8

RISE_LEVELS: dict[str, float] = {"cookie": 2.0, "cake": 3.2, "biscuit": 5.0}

ACID_ROWS: list[list[str]] = [
    ["buttermilk", "Buttermilk", "1 cup \u2248 245 g"],
    ["plain yogurt", "Yogurt", "plain or Greek, 1 cup \u2248 245 g"],
    ["sour cream", "Sour cream", "1 cup \u2248 230 g"],
    ["light brown sugar", "Light brown sugar", "packed cup \u2248 213 g"],
    ["dark brown sugar", "Dark brown sugar", "packed cup \u2248 213 g"],
    ["molasses", "Molasses", "1 cup \u2248 337 g"],
    ["honey", "Honey", "1 cup \u2248 340 g"],
    ["cream of tartar", "Cream of tartar", "1 tsp \u2248 3 g"],
    ["lemon juice", "Lemon juice", "1 Tbsp \u2248 15 g"],
    ["vinegar (5%)", "Vinegar, 5%", "1 Tbsp \u2248 15 g"],
]

ACID_LABELS: dict[str, str] = {
    **{k: label for k, label, _ in ACID_ROWS},
    "natural cocoa": "Natural cocoa",
    "dutch cocoa": "Dutch-process cocoa",
}

ACID_BASIS: dict[str, str] = {
    "buttermilk": "\u00bd tsp per cup rule; 0.8\u20131% lactic acid gives 0.75\u20130.93",
    "plain yogurt": "\u00bd tsp per cup rule, same as buttermilk",
    "sour cream": "\u00bd tsp per cup rule",
    "honey": "1/12 to \u00bd tsp per cup measured; range 0.11\u20130.7",
    "molasses": "\u00bd tsp per cup; other sources up to 1 tsp (range 0.5\u20131.4)",
    "light brown sugar": "3.5% molasses \u00d7 0.7",
    "dark brown sugar": "6.5% molasses \u00d7 0.7",
    "natural cocoa": "estimate: a Joy of Baking swap implies 3.2, lab NaOH data about 2",
    "dutch cocoa": "already alkalized, pH 7\u20138",
    "cream of tartar": "neutralizing value 45; chemistry gives 44.6",
    "lemon juice": "4.7% citric acid \u00d7 1.31",
    "vinegar (5%)": "5% acetic acid \u00d7 1.40",
}

EXAMPLES: list[dict[str, Any]] = [
    {"name": "Chocolate cake, natural cocoa", "flour": 219, "cocoa": 60, "cocoaType": "natural cocoa", "acids": {}, "rise": 3.2, "pub": [6.9, 6.0]},
    {"name": "Buttermilk biscuits", "flour": 250, "acids": {"buttermilk": 180}, "rise": 5.0, "pub": [2.3, 8.0]},
    {"name": "Snickerdoodles", "flour": 330, "acids": {"cream of tartar": 6}, "rise": 2.0, "pub": [4.6, 0]},
    {"name": "Irish soda bread", "flour": 538, "acids": {"buttermilk": 368, "cream of tartar": 4.5}, "rise": 3.2, "pub": [6.9, 0]},
    {"name": "Dutch cocoa cookies", "flour": 250, "cocoa": 65, "cocoaType": "dutch cocoa", "acids": {"dark brown sugar": 200}, "rise": 2.0, "pub": [1.5, 4.0]},
]


def acid_soda_demand(acids: dict[str, float]) -> float:
    """Grams of baking soda the recipe's acids can neutralize."""
    total = 0.0
    for name, grams in acids.items():
        if name not in ACID_NV:
            raise ValueError("Unknown acid ingredient: " + js_str(name))
        total += (js_to_number(grams) * ACID_NV[name]) / 100
    return total


def leavening_plan(
    flour_g: float,
    acids: dict[str, float],
    rise: str | float = "cake",
    self_rising_g: float = 0,
    extra_soda_g: float = 0,
) -> dict[str, float]:
    """Compute baking soda to neutralize acids and baking powder for remaining lift."""
    total = js_to_number(flour_g) + js_to_number(self_rising_g)
    demand = acid_soda_demand(acids)
    level = RISE_LEVELS.get(rise) if isinstance(rise, str) else rise
    if not js_is_finite(level):
        raise ValueError("Unknown rise level: " + js_str(rise))
    level_f = js_to_number(level)
    target = (level_f * total) / 100
    soda_gas = demand * POWDER_G_PER_G_SODA_GAS
    built_in = (js_to_number(self_rising_g) * SELF_RISING_POWDER_PER_100G) / 100
    powder = js_max(0, target - soda_gas - built_in)
    soda = demand + js_to_number(extra_soda_g)
    return {
        "soda_g": soda,
        "soda_tsp": soda / SODA_G_PER_TSP,
        "powder_g": powder,
        "powder_tsp": powder / POWDER_G_PER_TSP,
        "acid_demand_g": demand,
        "target_powder_equiv_g": target,
        "gas_from_soda_powder_equiv_g": soda_gas,
        "built_in_powder_g": built_in,
        "over_target_g": js_max(0, soda_gas + built_in - target),
    }


def check_published(
    flour_g: float,
    acids: dict[str, float],
    soda_g: float,
    powder_g: float = 0,
) -> dict[str, float | None]:
    """Compare a published recipe's soda and powder against its acids and flour mass."""
    demand = acid_soda_demand(acids)
    soda_f = js_to_number(soda_g)
    powder_f = js_to_number(powder_g)
    flour_f = js_to_number(flour_g)
    gas = js_min(soda_f, demand) * POWDER_G_PER_G_SODA_GAS + powder_f
    return {
        "acid_demand_g": demand,
        "leftover_soda_g": soda_f - demand,
        "lift_powder_equiv_per_100g_flour": js_div(100 * gas, flour_f) if flour_f > 0 else None,
    }


def typical_soda_range(level: Any) -> list[Any]:
    """Typical soda range in g per 100 g flour for a given rise level."""
    lvl = js_to_number(level)
    if lvl <= 2.5:
        return [0.4, 0.6, "for cookies"]
    if lvl >= 4.5:
        return [1.2, 2.0, "for biscuits and pancakes"]
    return [0.5, 1.0, "for cakes"]


def analyze_mix(f: dict[str, Any]) -> dict[str, Any]:
    """Full leavening analysis from raw form values, including warnings and published check."""
    flour_type = f.get("flourType")
    flour_g = js_prop_num(f, "flourG")
    self_rising = flour_g if flour_type == "sr" else 0.0
    flour = 0.0 if flour_type == "sr" else flour_g
    total = flour + self_rising
    total_truthy = bool(total) and not math.isnan(total)

    acids: dict[str, float] = {}
    for k, v in (f.get("acidsG") or {}).items():
        if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
            acids[k] = v
    cocoa_g = js_prop_num(f, "cocoaG")
    if cocoa_g > 0:
        cocoa_type = f.get("cocoaType", "undefined")  # JS: a missing key becomes the property name "undefined"
        acids[cocoa_type] = (acids.get(cocoa_type) or 0) + cocoa_g

    rise_level = f.get("riseLevel", "cake")  # JS: a missing key hits the default parameter
    extra_per_100 = js_prop_num(f, "extraPer100")
    plan = leavening_plan(flour, acids, rise_level, self_rising, (extra_per_100 * total) / 100)

    warnings: list[str] = []
    if not total_truthy:
        warnings.append("Enter the flour weight to size the rise.")
    if plan["over_target_g"] > 0.05:
        soda_for_target = js_max(0, (plan["target_powder_equiv_g"] - plan["built_in_powder_g"]) / POWDER_G_PER_G_SODA_GAS)
        if plan["built_in_powder_g"] > 0:
            warnings.append(
                "The acids and the self-rising flour's built-in powder already give "
                + js_to_fixed(plan["over_target_g"], 1)
                + " g of powder's worth more lift than your target, so no added powder is needed."
            )
        else:
            warnings.append(
                "The acids alone give "
                + js_to_fixed(plan["over_target_g"], 1)
                + " g of powder's worth more lift than your target. Fully neutralizing is still the balanced choice; for less rise, use "
                + js_to_fixed(soda_for_target, 1)
                + " g soda and accept a tangier, paler result."
            )
    if (
        total_truthy
        and rise_level != RISE_LEVELS["biscuit"]
        and flour_type != "sr"
        and (100 * (plan["powder_g"] + plan["built_in_powder_g"])) / total > 4.5
    ):
        warnings.append(
            "Baking powder is above 4.5% of the flour, a common ceiling for rich batters, where cakes can rise and then fall."
        )
    nat_cocoa = acids.get("natural cocoa", 0)
    if nat_cocoa > 0 and (nat_cocoa * ACID_NV["natural cocoa"]) / 100 > 0.5 * plan["acid_demand_g"]:
        warnings.append(
            "Most of the acid here is natural cocoa, the least certain value (it could be 20% lower or 30% higher)."
        )

    soda_per_100 = js_div(100 * plan["soda_g"], total) if total_truthy else 0
    powder_per_100 = js_div(100 * (plan["powder_g"] + plan["built_in_powder_g"]), total) if total_truthy else 0

    pub_soda = js_prop_num(f, "pubSodaG")
    pub_powder = js_prop_num(f, "pubPowderG")

    published: dict[str, Any] | None = None
    if pub_soda > 0 or pub_powder > 0:
        published = check_published(total, acids, pub_soda, pub_powder + plan["built_in_powder_g"])
        published["unreactedPctOfSoda"] = (
            js_round(js_div(100 * published["leftover_soda_g"], pub_soda)) if pub_soda > 0 else 0
        )

    return {
        "total": total,
        "acids": acids,
        "plan": plan,
        "warnings": warnings,
        "sodaPer100": soda_per_100,
        "powderPer100": powder_per_100,
        "sodaRange": typical_soda_range(rise_level),
        "published": published,
    }
