# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Baker's-percentage formula scaling."""

from __future__ import annotations

from typing import Any

from .util import js_div, js_is_finite, js_num_str, js_prop_num, js_round, js_str, js_to_fixed, js_to_number

# Butter is ~17% water and browning drives off ~90% of that water, so ~15.3% of its mass is lost.
BROWNED_BUTTER_LOSS: float = 0.17 * 0.9

_MISSING_TEXT = "undefined"  # JS prints a missing property as "undefined"
TAGS: list[str] = ["", "browned_butter", "finish", "optional"]

EXAMPLE_FORMULAS: list[dict[str, Any]] = [
    {
        "id": "sandwich-loaf",
        "name": "Sandwich loaf",
        "unitG": 500,
        "oven": "375\u00b0F (190\u00b0C)",
        "time": "30\u201335 min",
        "items": [
            {"name": "Bread flour", "grams": 500, "flour": True, "kind": None, "role": "Structure", "tag": ""},
            {"name": "Water", "grams": 330, "kind": None, "role": "Hydration (66%)", "tag": ""},
            {"name": "Instant yeast", "grams": 5, "kind": "yeast", "role": "Leavening", "tag": ""},
            {"name": "Fine salt", "grams": 10, "kind": "salt", "role": "Flavor and gluten control", "tag": ""},
            {"name": "Sugar", "grams": 25, "kind": None, "role": "Browning and softness", "tag": ""},
            {"name": "Butter, softened", "grams": 30, "kind": None, "role": "Tender crumb", "tag": ""},
        ],
    },
    {
        "id": "creamed-cookies",
        "name": "Creamed chocolate chip cookies",
        "unitG": 40,
        "oven": "350\u00b0F (177\u00b0C)",
        "time": "10\u201312 min",
        "items": [
            {"name": "All-purpose flour", "grams": 280, "flour": True, "kind": None, "role": "Structure", "tag": ""},
            {"name": "Butter, softened", "grams": 227, "kind": None, "role": "Fat and tenderness", "tag": ""},
            {"name": "Light brown sugar", "grams": 150, "kind": None, "role": "Moisture and chew", "tag": ""},
            {"name": "Granulated sugar", "grams": 100, "kind": None, "role": "Crisp edges", "tag": ""},
            {"name": "Large eggs", "grams": 100, "kind": None, "role": "Binding", "tag": ""},
            {"name": "Vanilla extract", "grams": 8, "kind": "extract", "role": "Aroma", "tag": ""},
            {"name": "Baking soda", "grams": 4, "kind": "soda", "role": "Spread and browning", "tag": ""},
            {"name": "Fine salt", "grams": 5, "kind": "salt", "role": "Flavor", "tag": ""},
            {"name": "Chocolate chips", "grams": 300, "kind": None, "role": "Melted pools", "tag": ""},
            {"name": "Flaky salt", "grams": 2, "kind": "salt", "role": "Finishing contrast", "tag": "finish"},
        ],
    },
    {
        "id": "brown-butter-cookies",
        "name": "Brown-butter chocolate chunk cookies",
        "unitG": 40,
        "oven": "375\u00b0F (190\u00b0C)",
        "time": "9\u201311 min (60 min chill)",
        "items": [
            {"name": "All-purpose flour", "grams": 280, "flour": True, "kind": None, "role": "Structure", "tag": ""},
            {
                "name": "Butter (weigh before browning)",
                "grams": 227,
                "kind": None,
                "role": "Fat; about 15% is lost as steam",
                "tag": "browned_butter",
            },
            {"name": "Cold water", "grams": 25, "kind": "water", "role": "Replaces part of the lost butter water", "tag": ""},
            {"name": "Dark brown sugar", "grams": 190, "kind": None, "role": "Moisture and chew", "tag": ""},
            {"name": "Granulated sugar", "grams": 100, "kind": None, "role": "Crisp edges", "tag": ""},
            {"name": "Large eggs", "grams": 100, "kind": None, "role": "Binding", "tag": ""},
            {"name": "Vanilla extract", "grams": 8, "kind": "extract", "role": "Aroma", "tag": ""},
            {"name": "Baking soda", "grams": 4.5, "kind": "soda", "role": "Spread and browning", "tag": ""},
            {"name": "Fine salt", "grams": 5.5, "kind": "salt", "role": "Flavor", "tag": ""},
            {"name": "Dark chocolate, chopped", "grams": 300, "kind": None, "role": "Melted pools", "tag": ""},
            {"name": "Chopped toasted nuts", "grams": 60, "kind": None, "role": "Crunch", "tag": "optional"},
            {"name": "Flaky salt", "grams": 2, "kind": "salt", "role": "Finishing contrast", "tag": "finish"},
        ],
    },
    {
        "id": "vanilla-pound-cake",
        "name": "Vanilla pound cake",
        "unitG": 120,
        "oven": "325\u00b0F (163\u00b0C)",
        "time": "60\u201370 min",
        "items": [
            {"name": "Cake flour", "grams": 250, "flour": True, "kind": None, "role": "Tender structure", "tag": ""},
            {"name": "Butter, softened", "grams": 250, "kind": None, "role": "Fat and aeration", "tag": ""},
            {"name": "Granulated sugar", "grams": 250, "kind": None, "role": "Sweetness and aeration", "tag": ""},
            {"name": "Large eggs", "grams": 250, "kind": None, "role": "Structure and emulsion", "tag": ""},
            {"name": "Whole milk", "grams": 60, "kind": None, "role": "Loosens the batter", "tag": ""},
            {"name": "Vanilla extract", "grams": 10, "kind": "extract", "role": "Aroma", "tag": ""},
            {"name": "Baking powder", "grams": 4, "kind": "powder", "role": "Lift", "tag": ""},
            {"name": "Fine salt", "grams": 3, "kind": "salt", "role": "Flavor", "tag": ""},
        ],
    },
]


def _is_extra(item: dict[str, Any]) -> bool:
    tag = item.get("tag")
    return tag == "finish" or tag == "optional"


def base_flour(formula: dict[str, Any]) -> float:
    """Total mass of the flour items (the 100% base)."""
    total = 0.0
    for it in formula["items"]:
        grams = it.get("grams")
        if it.get("flour") and not _is_extra(it) and js_is_finite(grams):
            total += float(grams)
    return total


def validate_formula(formula: Any) -> list[str]:
    """Return problems that make a formula unusable (empty list means valid)."""
    if not isinstance(formula, dict) or not isinstance(formula.get("items"), list) or len(formula["items"]) == 0:
        return ["Add at least one ingredient."]
    problems: list[str] = []
    for it in formula["items"]:
        grams = it.get("grams")
        if not js_is_finite(grams) or grams < 0:
            problems.append("Every ingredient needs a mass of 0 g or more.")
        tag = it.get("tag")
        if (tag or "") not in TAGS:
            problems.append("Unknown ingredient tag: " + js_str(tag))
    if not (base_flour(formula) > 0):
        problems.append("Mark at least one regular flour ingredient with a mass above 0 g; it sets the 100% base.")
    return list(dict.fromkeys(problems))


def net_dough_mass(formula: dict[str, Any]) -> float:
    """Net dough or batter mass of the formula as written, minus browned-butter evaporation loss."""
    raw = 0.0
    brown = 0.0
    for it in formula["items"]:
        if _is_extra(it):
            continue
        grams = js_prop_num(it, "grams")
        raw += grams
        if it.get("tag") == "browned_butter":
            brown += grams
    return raw - brown * BROWNED_BUTTER_LOSS


def scale_for_flour(formula: dict[str, Any], target_flour_g: float) -> float:
    """Scale factor that makes the flour base equal target_flour_g."""
    return js_div(js_to_number(target_flour_g), base_flour(formula))


def scale_for_yield(formula: dict[str, Any], yield_units: float, unit_g: float) -> float:
    """Scale factor that yields the requested number of portions of unit_g each."""
    net = net_dough_mass(formula)
    if not (net > 0):
        raise ValueError("Formula has no net dough mass")
    return js_div(js_to_number(yield_units) * js_to_number(unit_g), net)


def scale_formula(formula: dict[str, Any], scale: float, unit_g: float) -> dict[str, Any]:
    """Scale a formula and compute rows, totals, yield, and batch-size warnings."""
    problems = validate_formula(formula)
    if problems:
        raise ValueError(problems[0])
    if not js_is_finite(scale) or not (scale > 0):
        raise ValueError("Scale must be a positive number")
    if not js_is_finite(unit_g) or not (unit_g > 0):
        raise ValueError("Portion mass must be a positive number")

    scale_f = js_to_number(scale)
    unit_g_f = js_to_number(unit_g)
    base = base_flour(formula)
    flour_g = base * scale_f
    raw_dough = 0.0
    brown_mass = 0.0
    finish_total = 0.0
    rows: list[dict[str, Any]] = []
    for it in formula["items"]:
        it_grams = js_prop_num(it, "grams")
        grams = it_grams * scale_f
        extra = _is_extra(it)
        if extra:
            finish_total += grams
        else:
            raw_dough += grams
            if it.get("tag") == "browned_butter":
                brown_mass += grams
        rows.append(
            {
                "name": it.get("name"),
                "grams": grams,
                "pct": (it_grams / base) * 100,
                "kind": it.get("kind") or None,
                "role": it.get("role") or "",
                "tag": it.get("tag") or "",
                "extra": extra,
            }
        )
    evap_loss = brown_mass * BROWNED_BUTTER_LOSS
    net_dough = raw_dough - evap_loss
    warnings: list[str] = []
    if scale_f < 0.5:
        warnings.append("Small batch (under 0.5\u00d7): weigh eggs by the gram and use a 0.1 g scale for leaveners.")
    if scale_f > 2.5:
        warnings.append(
            "Large batch (over 2.5\u00d7): split the mixing if your mixer bowl is under 5 qt, so the ingredients combine evenly."
        )
    return {
        "scale": scale_f,
        "flourG": flour_g,
        "rows": rows,
        "rawDough": raw_dough,
        "evapLoss": evap_loss,
        "netDough": net_dough,
        "doughPct": js_div(net_dough, flour_g) * 100,
        "finishTotal": finish_total,
        "totalBatch": net_dough + finish_total,
        "yieldUnits": js_div(net_dough, unit_g_f),
        "unitG": unit_g_f,
        "warnings": warnings,
    }


def formula_to_text(formula: dict[str, Any], scale: float) -> str:
    """Plain-text version of a scaled formula, suitable for clipboard output."""
    problems = validate_formula(formula)
    if problems:
        raise ValueError(problems[0])
    base = base_flour(formula)
    scale_f = js_to_number(scale)
    oven = formula.get("oven")
    time = formula.get("time")
    head = (
        js_str(formula.get("name", _MISSING_TEXT))
        + " ("
        + js_to_fixed(scale_f, 2)
        + "\u00d7"
        + (" | " + js_str(oven) if oven else "")
        + (" | " + js_str(time) if time else "")
        + ")"
    )
    lines = [head]
    for it in formula["items"]:
        tag = it.get("tag")
        label = " [Finish]" if tag == "finish" else (" [Optional]" if tag == "optional" else "")
        it_grams = js_prop_num(it, "grams")
        g = it_grams * scale_f
        mass_str = js_to_fixed(g, 1) if g < 10 else js_num_str(js_round(g))
        pct_str = js_to_fixed((it_grams / base) * 100, 1)
        lines.append("- " + js_str(it.get("name", _MISSING_TEXT)) + label + ": " + mass_str + " g (" + pct_str + "%)")
    return "\n".join(lines)
