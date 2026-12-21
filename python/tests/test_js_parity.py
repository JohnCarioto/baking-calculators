# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Cross-language parity test: run public/js/core/*.js under node and the Python port on the same
vectors and require identical results (values, keys, thrown messages).

Any formula or constant change made in only one language fails here. Requires node >= 18.
"""
from __future__ import annotations

import json
import math
import os
import random
import re
import shutil
import subprocess
from pathlib import Path

import pytest

import baking_calculators as bc
from baking_calculators import (
    cacao_rebalancer,
    cake_ratio,
    ddt,
    fat_phase,
    leavening,
    nutrition,
    physics,
    preferment,
    protein_blender,
    scaler,
    spoon,
    util,
)

ROOT = Path(__file__).resolve().parents[2]
HARNESS = Path(__file__).resolve().parent / "js_harness.mjs"
NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(NODE is None and not os.environ.get("CI"), reason="node is required for the JS/Python parity test")

NAN, INF = math.nan, math.inf
MODULES = {
    "util": util,
    "spoon": spoon,
    "scaler": scaler,
    "physics": physics,
    "fat-phase": fat_phase,
    "leavening": leavening,
    "nutrition": nutrition,
    "protein-blender": protein_blender,
    "cacao": cacao_rebalancer,
    "ddt": ddt,
    "preferment": preferment,
    "cake-ratio": cake_ratio,
}


def snake(name: str) -> str:
    if name == name.upper():  # constants keep their UPPER_CASE names
        return name
    return re.sub(r"([A-Z])", lambda m: "_" + m.group(1).lower(), name)


# ---- encoding shared with js_harness.mjs ---------------------------------------------------------
def enc(v):
    if isinstance(v, float):
        if math.isnan(v):
            return {"$num": "NaN"}
        if v == INF:
            return {"$num": "Infinity"}
        if v == -INF:
            return {"$num": "-Infinity"}
        if v == 0 and math.copysign(1, v) < 0:
            return {"$num": "-0"}
        return v
    if isinstance(v, (list, tuple)):
        return [enc(x) for x in v]
    if isinstance(v, dict):
        return {k: enc(x) for k, x in v.items()}
    return v


def dec(v):
    if isinstance(v, list):
        return [dec(x) for x in v]
    if isinstance(v, dict):
        if "$num" in v:
            return {"NaN": NAN, "Infinity": INF, "-Infinity": -INF, "-0": -0.0}[v["$num"]]
        return {k: dec(x) for k, x in v.items()}
    return v


def _parse_int(text):
    """JSON integers beyond 2**53 came from JS doubles, so read them as floats."""
    return float(text) if len(text) > 15 else int(text)


# ---- vectors -------------------------------------------------------------------------------------
rng = random.Random(20261221)  # deterministic, failures reproduce


def r(lo, hi, nd=None):
    x = rng.uniform(lo, hi)
    return round(x, nd) if nd is not None else x


def formula_variants():
    out = [json.loads(json.dumps(f)) for f in scaler.EXAMPLE_FORMULAS]
    out += [
        {"name": "empty", "items": []},
        {"name": "noflour", "items": [{"name": "Water", "grams": 100, "tag": ""}]},
        {"name": "badtag", "items": [{"name": "Flour", "grams": 100, "flour": True, "tag": "bogus"}]},
        {"name": "neg", "items": [{"name": "Flour", "grams": 100, "flour": True}, {"name": "X", "grams": -5}]},
        {"name": "finish flour", "items": [{"name": "Flour", "grams": 100, "flour": True, "tag": "finish"}]},
        {"name": "nullgrams", "items": [{"name": "Flour", "grams": 100, "flour": True}, {"name": "W", "grams": None}]},
        {"name": "nogram", "items": [{"name": "Flour", "grams": 100, "flour": True}, {"name": "W"}]},
        {"name": "min", "oven": "", "time": "", "items": [{"name": "Flour", "grams": 333.3, "flour": True}, {"name": "Butter", "grams": 111.1, "tag": "browned_butter"}]},
    ]
    return out


def build_calls():
    calls = []

    def add(mod, fn, *args):
        calls.append((mod, fn, list(args)))

    # constants (compared by value)
    for mod, names in {
        "scaler": ["BROWNED_BUTTER_LOSS", "TAGS", "EXAMPLE_FORMULAS"],
        "spoon": ["GRAMS_PER_TSP"],
        "physics": ["PANS", "REDUCTION_PRESETS"],
        "fat-phase": ["BUTTER_TYPES", "PHASES", "RESTORE_PRESETS", "SWAP_FATS", "FLOUR_PROFILES", "OVEN_TEMPS", "CHILL_TIMES"],
        "leavening": ["SODA_G_PER_TSP", "POWDER_G_PER_TSP", "POWDER_G_PER_G_SODA_GAS", "MOLASSES_NV", "ACID_NV",
                      "SELF_RISING_POWDER_PER_100G", "RISE_LEVELS", "ACID_ROWS", "ACID_LABELS", "ACID_BASIS", "EXAMPLES"],
        "nutrition": ["BROWNED_BUTTER_EVAP_FRAC", "DAILY_VALUES", "VIEW_MODES", "NUTRITION_TAGS", "ALCOHOL_INGREDIENT_KEYS",
                      "ATWATER_EXEMPTIONS", "INGREDIENTS", "SCALER_INGREDIENT_MAP", "EXAMPLE_NUTRITION_FORMULAS"],
        "protein-blender": ["FLOURS", "PROTEIN_PRESETS", "CORNSTARCH_MAX_SHARE"],
        "cacao": ["COCOA_BUTTER_FRACTION", "NONFAT_COCOA_SOLIDS_FRACTION", "MIN_CACAO_PCT", "MAX_CACAO_PCT", "CACAO_PRESETS"],
        "ddt": ["ICE_LATENT_EQUIV_C", "YEAST_WARM_WARN_C", "COLD_WATER_C", "DEFAULT_INPUTS"],
        "preferment": ["SEED_STARTER_FRACTION", "PREFERMENT_PRESETS"],
        "cake-ratio": ["BUTTER_WATER_FRACTION", "EGG_WATER_FRACTION", "CAKE_STYLES", "FAT_TYPES",
                       "EGG_TO_FAT_MIN_RATIO", "LIQUID_TO_SUGAR_MIN_RATIO", "BAKING_POWDER_MAX_PCT"],
    }.items():
        for n in names:
            add(mod, n)

    # util
    raws = ["12", "12abc", "", "  7.5 ", ".5", "-3", "1e3", "Infinity", "-Infinity", "NaN", "0x10", "abc", "+4", "5.", "1e", "1_000",
            0, -0.0, 3.7, -2, 1e12, 1e-9, NAN, INF, -INF, None, True, False, "1.5e+2x", "\t42", "--1", "٣"]
    for raw in raws:
        add("util", "toNumber", raw)
        add("util", "toNumber", raw, {"min": 1, "max": 100, "fallback": 7})
        add("util", "toNumber", raw, {"min": -5, "max": 5})
    for _ in range(100):
        add("util", "toNumber", str(r(-50, 2e9, 3)), {"min": r(-10, 10), "max": r(10, 1000), "fallback": r(0, 9, 1)})
    xs = [0.5, 1.5, 2.5, -0.5, -1.5, 0.125, 1.005, 2.675, 1e21, 0.0, -0.0, 5e-324, 123.456, NAN, INF, -INF, 0.045, 1.45, 8.345]
    for x in xs + [r(-300, 300, 4) for _ in range(120)]:
        for d in (0, 1, 2, 3):
            add("util", "round", x, d)
        add("util", "fmtMass", x)
        add("util", "fmtGrams", x)
    for x in [r(0, 12, 3) for _ in range(150)] + [r(0, 80, 2) for _ in range(150)] + [r(0, 5000, 1) for _ in range(60)]:
        add("util", "fmtMass", x)
        add("util", "fmtGrams", x)
    add("util", "fmtMass", 9.95)
    add("util", "fmtMass", 49.75)
    add("util", "fmtMass", 49.25)
    add("util", "fmtMass", 10.25)

    # spoon
    kinds = list(spoon.GRAMS_PER_TSP) + ["unknown", "", None]
    grams = [0, -1, NAN, INF, 0.01, 0.05, 0.1, 0.4, 0.5, 0.99, 1, 1.15, 1.2, 2.3, 4.6, 6.9, 9.2, 13.8, 14, 15, 30, 100, None, "5"]
    for k in kinds:
        for g in grams + [r(0, 60, 2) for _ in range(40)]:
            add("spoon", "approxSpoon", g, k)
    for t in [0, -1, NAN, INF, None, 0.01, 1 / 16, 0.0625, 0.0626, 0.125, 0.15, 0.2, 0.25, 0.375, 0.5, 0.75, 1, 1.01, 1.4, 2.6, 7.99] + [r(0, 8, 3) for _ in range(200)]:
        add("spoon", "spoonEighths", t)

    # scaler
    for f in formula_variants():
        add("scaler", "baseFlour", f)
        add("scaler", "validateFormula", f)
        add("scaler", "netDoughMass", f)
        for scale in [1, 0.25, 0.49, 0.5, 0.125, 1.005, 2.5, 2.51, 3, 7.3333, 0, -1, NAN, INF] + [r(0.05, 5) for _ in range(12)]:
            for unit in (40, 0, 120.5):
                add("scaler", "scaleFormula", f, scale, unit)
            add("scaler", "formulaToText", f, scale)
        for target in [500, 1000, 0, 123.4, NAN]:
            add("scaler", "scaleForFlour", f, target)
        for y, u in [(12, 40), (24, 40.5), (1, 500), (0, 40), (10, 0)]:
            add("scaler", "scaleForYield", f, y, u)
    add("scaler", "validateFormula", None)
    add("scaler", "validateFormula", {})
    add("scaler", "validateFormula", {"items": "x"})

    # physics
    pan_ids = [p["id"] for p in physics.PANS]
    counts = [1, 2, 3, 0, -2, 1.9, 2.5, NAN, INF, "3", None, True]
    for a in pan_ids:
        for b in pan_ids:
            add("physics", "panConversion", a, 1, b, 1)
        add("physics", "panConversion", a, rng.choice(counts), pan_ids[rng.randrange(len(pan_ids))], rng.choice(counts))
        add("physics", "findPan", a)
    add("physics", "panConversion", "nope", 1, "round-8", 1)
    add("physics", "findPan", "zzz")
    for _ in range(80):
        add("physics", "panConversion", rng.choice(pan_ids), rng.choice(counts), rng.choice(pan_ids), rng.choice(counts))
    for pot, raw, tgt in [(0, 355, 42), (500, 120, 65), (0, 100, 100), (0, 50, 100), (10, 0, 5), (10, 5, 0), (0, NAN, 4), (0, 100, NAN), (-5, 10, 2)]:
        add("physics", "reduction", pot, raw, tgt)
    for _ in range(80):
        add("physics", "reduction", r(0, 900, 1), r(0.1, 1000, 1), r(0.1, 1000, 1))
    feet_list = [-100, 0, 2999, 2999.9, 3000, 3500, 4999, 5000, 6499, 6500, 7999, 8000, 8001, 10000, 12000, NAN, INF, -INF, None]
    for ft in feet_list + [r(0, 12000) for _ in range(60)]:
        add("physics", "altitudeBand", ft)
        for tsp in [0, -1, 0.5, 1, 1.25, 1.5, 2.2, 2.5, 3, 3.5, 3.9, 4, 5, 10, NAN, INF, None]:
            add("physics", "leavenerAtAltitude", tsp, ft)
    for _ in range(80):
        add("physics", "leavenerAtAltitude", r(0, 6, 2), r(0, 12000))
    for _ in range(200):
        add("physics", "altitudeAdjust", {
            "feet": rng.choice([r(0, 12000), rng.choice(feet_list[:-4]), r(0, 12000, 0)]),
            "ovenF": rng.choice([325, 350, 375, 400, r(300, 450, 0)]),
            "flourG": r(0, 800, 0), "powderG": rng.choice([0, r(0, 15, 1)]), "sodaG": rng.choice([0, r(0, 10, 1)]),
            "sugarG": r(0, 500, 0), "liquidG": r(0, 600, 0),
            "leaveners": rng.choice(["powder", "both", "other"]),
        })

    for key in ("feet", "powderG", "sodaG", "flourG", "sugarG", "liquidG", "ovenF"):
        for lv in ("powder", "both"):
            vec = {"feet": 5200, "ovenF": 350, "flourG": 250, "powderG": 8, "sodaG": 2.3, "sugarG": 200, "liquidG": 150, "leaveners": lv}
            add("physics", "altitudeAdjust", {**vec, key: None})
    add("util", "fmtGrams", 2.0**60)
    add("spoon", "approxSpoon", 9.007199254740994e15 * 6.0, "salt")
    add("spoon", "approxSpoon", 2.0**53 * 6.0, "salt")

    # fat phase
    butters = [b["id"] for b in fat_phase.BUTTER_TYPES] + ["nope"]
    phases = list(fat_phase.PHASES) + ["nope"]
    swaps = [s["id"] for s in fat_phase.SWAP_FATS] + ["nope"]
    for _ in range(400):
        add("fat-phase", "butterBalance", {
            "butterG": rng.choice([0, -5, 227, r(0, 600, 1), NAN]),
            "butterType": rng.choice(butters), "phase": rng.choice(phases),
            "restoreFrac": rng.choice([0, 1, 0.43, 0.72, r(-0.5, 1.5, 2), NAN]),
            "swapType": rng.choice(swaps), "swapPct": rng.choice([0, 25, 50, 100, 130, -10, r(0, 100, 0)]),
            "swapMode": rng.choice(["fatEq", "mass1to1", "weird"]),
        })
    flours = [f["id"] for f in fat_phase.FLOUR_PROFILES] + ["other"]
    for _ in range(500):
        add("fat-phase", "predictTexture", {
            "phase": rng.choice(phases), "brownSugarPct": rng.choice([0, 50, 100, 150, -20, r(0, 100, 0), NAN]),
            "flour": rng.choice(flours), "extraFat": rng.choice([0, -3, 4.5, r(0, 40, 1), None]),
            "ovenF": rng.choice([325, 350, 375, 400, r(300, 450, 0)]),
            "chillMin": rng.choice([0, 29, 30, 59, 60, 719, 720, 1440, r(0, 1500, 0)]),
            "restoreFrac": rng.choice([0, 0.43, 1]),
            "swapType": rng.choice(swaps[:-1]), "swapPct": rng.choice([0, 20, 50, 100, r(0, 100, 0)]),
        })

    # leavening
    acid_keys = list(leavening.ACID_NV)
    risers = ["cookie", "cake", "biscuit", "nope", 0, 2, 3.2, 5, 6.5, NAN, None]
    for ex in leavening.EXAMPLES:
        add("leavening", "acidSodaDemand", ex["acids"])
    add("leavening", "acidSodaDemand", {})
    add("leavening", "acidSodaDemand", {"nonsense": 5})
    for _ in range(300):
        acids = {k: r(0, 400, 1) for k in acid_keys if rng.random() < 0.3}
        flour = rng.choice([0, r(0, 900, 0)])
        rise = rng.choice(risers)
        sr = rng.choice([0, 0, r(0, 500, 0)])
        extra = rng.choice([0, 0, r(0, 3, 1)])
        add("leavening", "acidSodaDemand", acids)
        add("leavening", "leaveningPlan", flour, acids, rise, sr, extra)
        add("leavening", "leaveningPlan", flour, acids, rise)
        add("leavening", "leaveningPlan", flour, acids)
        add("leavening", "checkPublished", flour, acids, r(0, 8, 1), rng.choice([0, r(0, 10, 1)]))
        add("leavening", "checkPublished", flour, acids, r(0, 8, 1))
    for lvl in [0, 2, 2.5, 2.6, 3.2, 4.4, 4.5, 5, 9, NAN, None, True, "5", "cake"]:
        add("leavening", "typicalSodaRange", lvl)
    for _ in range(400):
        add("leavening", "analyzeMix", {
            "flourG": rng.choice([0, r(0, 900, 0)]), "flourType": rng.choice(["ap", "bread", "cake", "ww", "sr"]),
            "cocoaG": rng.choice([0, 0, r(0, 100, 0)]), "cocoaType": rng.choice(["natural cocoa", "dutch cocoa"]),
            "acidsG": {k: rng.choice([0, r(0, 400, 1)]) for k in acid_keys if rng.random() < 0.3},
            "riseLevel": rng.choice([2.0, 3.2, 5.0, r(0.5, 6, 1), 0]),
            "extraPer100": rng.choice([0, r(0, 1.5, 2)]),
            "pubSodaG": rng.choice([0, 0, r(0, 8, 1)]), "pubPowderG": rng.choice([0, 0, r(0, 10, 1)]),
        })
    for ex in leavening.EXAMPLES:
        add("leavening", "analyzeMix", {
            "flourG": ex["flour"], "flourType": "ap", "cocoaG": ex.get("cocoa", 0), "cocoaType": ex.get("cocoaType", "natural cocoa"),
            "acidsG": ex["acids"], "riseLevel": ex["rise"], "extraPer100": 0.2, "pubSodaG": ex["pub"][0], "pubPowderG": ex["pub"][1],
        })
    add("leavening", "analyzeMix", {"flourG": 100, "flourType": "ap", "acidsG": None, "riseLevel": 3.2, "extraPer100": 0, "pubSodaG": 0, "pubPowderG": 0})
    # exact ties and thresholds
    for x in [0.25, 1.25, 0.125, 0.375, 2.5, 9.95, 49.75, 49.25, 10.25, 0.05, 0.15, 0.35, 1.005]:
        add("util", "fmtMass", x)
        add("util", "fmtGrams", x)
    for g in [0.25, 0.75, 1.25]:
        add("util", "round", g, 1)
    # 1:1 swap of all the butter adds extraFat = butterG - butterG * 0.81. Walk the floats around 5 / 0.19 so some
    # vectors sit exactly on the >= 5 warning threshold and its immediate neighbours.
    exact_hits = 0
    b = 5 / 0.19
    for _ in range(300):
        b = math.nextafter(b, -INF)
    for _ in range(600):
        b = math.nextafter(b, INF)
        extra = b - b * 0.81
        if abs(extra - 5) < 1e-12:
            exact_hits += extra == 5.0
            add("fat-phase", "butterBalance", {"butterG": b, "butterType": "us", "phase": "soft", "restoreFrac": 0.5,
                                              "swapType": "shortening", "swapPct": 100, "swapMode": "mass1to1"})
    assert exact_hits, "no vector lands exactly on extraFat == 5"
    for pct in [49, 49.9999, 50, 50.0001]:
        add("fat-phase", "butterBalance", {"butterG": 200, "butterType": "us", "phase": "melted", "restoreFrac": 0.5,
                                          "swapType": "oil", "swapPct": pct, "swapMode": "fatEq"})
    add("fat-phase", "predictTexture", {"phase": "soft", "brownSugarPct": 50, "flour": "ap", "ovenF": 350, "chillMin": 0, "swapType": "coconut", "swapPct": None})
    add("fat-phase", "predictTexture", {"phase": "soft", "brownSugarPct": 50, "flour": "ap", "ovenF": 350, "chillMin": 0, "swapType": "oil"})
    # missing keys behave like JS undefined; None behaves like null
    base_mix = {"flourG": 200, "flourType": "ap", "cocoaG": 0, "cocoaType": "natural cocoa", "acidsG": {"buttermilk": 100},
                "riseLevel": 3.2, "extraPer100": 0.2, "pubSodaG": 2, "pubPowderG": 3}
    add("leavening", "analyzeMix", base_mix)
    for key in base_mix:
        missing = {k: v for k, v in base_mix.items() if k != key}
        add("leavening", "analyzeMix", missing)
        add("leavening", "analyzeMix", {**missing, "cocoaG": 20} if key == "cocoaType" else {**base_mix, key: None})
    add("leavening", "analyzeMix", {**base_mix, "cocoaG": 30, "cocoaType": "natural cocoa", "acidsG": {}})
    add("leavening", "analyzeMix", {**base_mix, "pubPowderG": 0})
    add("leavening", "analyzeMix", {**base_mix, "pubSodaG": 0})

    # nutrition: every ingredient key, every example formula, toggles, modes, edge/error vectors
    ing_keys = list(nutrition.INGREDIENTS)
    for k in ing_keys:
        add("nutrition", "findIngredient", k)
        add("nutrition", "computeNutrition", [{"key": k, "grams": 100, "tag": ""}], {"viewMode": "batch"})
    add("nutrition", "findIngredient", "unknown_ing")
    for f in scaler.EXAMPLE_FORMULAS:
        add("nutrition", "formulaToNutritionItems", f)
    add("nutrition", "formulaToNutritionItems", None)
    add("nutrition", "formulaToNutritionItems", {"items": [{"name": "Unmapped Item", "grams": 10}]})
    for nf in nutrition.EXAMPLE_NUTRITION_FORMULAS:
        for mode in ("serving", "batch", "100g"):
            for inc_f in (True, False):
                for inc_o in (True, False):
                    add("nutrition", "computeNutrition", nf["items"], {
                        "multiplier": 1, "servings": nf["servings"], "viewMode": mode,
                        "includeFinish": inc_f, "includeOptional": inc_o,
                    })
                    res = nutrition.compute_nutrition(nf["items"], {
                        "multiplier": 1, "servings": nf["servings"], "viewMode": mode,
                        "includeFinish": inc_f, "includeOptional": inc_o,
                    })
                    add("nutrition", "nutritionSummaryText", nf["name"], nf["unit"], res)
    for bad_opts in (
        {"multiplier": 0}, {"multiplier": -1}, {"multiplier": NAN}, {"multiplier": ""}, {"multiplier": None},
        {"servings": 0}, {"servings": -3}, {"servings": INF}, {"viewMode": "cups"}, {"viewMode": None},
    ):
        add("nutrition", "computeNutrition", [{"key": "ap_flour", "grams": 100}], bad_opts)
    for bad_items in (
        "nope",
        [None],
        [{"key": "nope", "grams": 10}],
        [{"key": "ap_flour", "grams": -1}],
        [{"key": "ap_flour", "grams": NAN}],
        [{"key": "ap_flour", "grams": ""}],
        [{"key": "ap_flour", "grams": 10, "tag": "bad"}],
        [{"key": "butter", "grams": "0", "tag": "bb"}],
        [{"key": "butter", "grams": 227, "tag": "browned_butter"}],
        [],
    ):
        add("nutrition", "computeNutrition", bad_items, {"viewMode": "100g"})
    for _ in range(80):
        chosen = [{"key": rng.choice(ing_keys), "grams": rng.choice([0, r(0.5, 400, 1)]),
                   "tag": rng.choice(["", "", "bb", "finish", "optional"])} for _ in range(rng.randint(1, 5))]
        add("nutrition", "computeNutrition", chosen, {
            "multiplier": rng.choice([0.5, 1, 1.5, 2, r(0.25, 3, 2)]),
            "servings": rng.choice([1, 12, 24, r(1, 50, 0)]),
            "viewMode": rng.choice(["serving", "batch", "100g"]),
            "includeFinish": rng.choice([True, False]),
            "includeOptional": rng.choice([True, False]),
        })

    # protein-blender: every flour, presets, zeros, strings, errors, huge values
    flour_ids = [f["id"] for f in protein_blender.FLOURS]
    for fid in flour_ids + ["nope", None]:
        add("protein-blender", "findFlour", fid)
    for p in protein_blender.PROTEIN_PRESETS:
        add("protein-blender", "blendFlour", {"totalMassG": 280, "targetProteinPct": p["targetPct"], "lowId": p["lowId"], "highId": p["highId"]})
    for target in (0, "0", -1, 7.5, 10.5, 11.9, 12.7, 75, 100, 101, "", "abc", NAN, INF, None):
        add("protein-blender", "blendFlour", {"totalMassG": 280, "targetProteinPct": target, "lowId": "cornstarch", "highId": "vital-wheat-gluten"})
    for mass in (0, "0", -5, 1, 280, 1e6, 1e12, "", "abc", NAN, INF, None):
        add("protein-blender", "blendFlour", {"totalMassG": mass, "targetProteinPct": 11.5, "lowId": "standard-ap", "highId": "bread"})
    for _ in range(120):
        lo = rng.choice(flour_ids)
        hi = rng.choice(flour_ids)
        add("protein-blender", "blendFlour", {
            "totalMassG": rng.choice([0, -10, 280, r(10, 5000, 1)]),
            "targetProteinPct": rng.choice([0, r(0, 80, 2)]),
            "lowId": lo, "highId": hi,
        })

    # cacao: presets, boundaries, zeros, negatives, strings, huge values
    for p in cacao_rebalancer.CACAO_PRESETS:
        add("cacao", "rebalanceCacao", {"massG": 200, "fromPct": p["fromPct"], "toPct": p["toPct"]})
    for bad in (0, "0", -10, 29, 29.9, 30, 49.9, 50, 60, 85, 100, 100.1, "", "abc", NAN, INF, 1e8, None):
        add("cacao", "rebalanceCacao", {"massG": 200, "fromPct": bad, "toPct": 70})
        add("cacao", "rebalanceCacao", {"massG": 200, "fromPct": 60, "toPct": bad})
        add("cacao", "rebalanceCacao", {"massG": bad, "fromPct": 60, "toPct": 85})
    for _ in range(100):
        add("cacao", "rebalanceCacao", {"massG": r(1, 2000, 1), "fromPct": r(30, 100, 1), "toPct": r(30, 100, 1)})

    # ddt: converters, both units, zeros, strings, impossible cases, errors
    for x in (-40, 0, -0.0, 32, 68, 76, 100, 212, 1e6, NAN):
        add("ddt", "fToC", x)
        add("ddt", "cToF", x)
        add("ddt", "deltaFToC", x)
        add("ddt", "deltaCToF", x)
    for u1 in ("F", "C", "K"):
        for u2 in ("F", "C"):
            add("ddt", "convertDdtInputs", ddt.DEFAULT_INPUTS["F"], u1, u2)
            add("ddt", "convertDdtInputs", {"ddt": "0", "room": "0", "flour": "0", "friction": "0", "preferment": "0", "waterG": 350, "tap": "0"}, u1, u2)
    ddt_edge_cases = [
        {"unit": "F", "ddt": 76, "room": 70, "flour": 68, "friction": 15, "usePreferment": False, "waterG": 350, "tap": 60},
        {"unit": "F", "ddt": 76, "room": 70, "flour": 68, "friction": 0, "usePreferment": True, "preferment": 72, "waterG": 350, "tap": 60},
        {"unit": "C", "ddt": 22, "room": 26, "flour": 25, "friction": 10, "usePreferment": False, "waterG": 400, "tap": 20},
        {"unit": "C", "ddt": 20, "room": 32, "flour": 30, "friction": 15, "usePreferment": False, "waterG": 350, "tap": 15},
        {"unit": "C", "ddt": 40, "room": 5, "flour": 5, "friction": 0, "usePreferment": False, "waterG": 350, "tap": 15},
        {"unit": "C", "ddt": 28, "room": 18, "flour": 18, "friction": 2, "usePreferment": False, "waterG": 350, "tap": 15},
        {"unit": "C", "ddt": 24, "room": 21, "flour": 20, "friction": 8, "usePreferment": False, "waterG": 350, "tap": 0},
        {"unit": "C", "ddt": 24, "room": 21, "flour": 20, "friction": 8, "usePreferment": False, "waterG": 350, "tap": 105},
        {"unit": "C", "ddt": "24", "room": "0", "flour": "0", "friction": "0", "usePreferment": False, "waterG": "350", "tap": "15"},
        {"unit": "K", "ddt": 24, "room": 20, "flour": 20, "friction": 5},
        {"unit": "F", "ddt": 76, "room": 70, "flour": 68, "friction": -1},
        {"unit": "F", "ddt": 76, "room": 70, "flour": 68, "friction": 10, "waterG": 0},
        {"unit": "F", "ddt": "", "room": 70, "flour": 68, "friction": 10},
        {"unit": "F", "ddt": 76, "room": 70, "flour": 68, "friction": 10, "usePreferment": True, "preferment": None},
        {"unit": "F", "ddt": 76, "room": 70, "flour": 68, "friction": 10},
    ]
    for case in ddt_edge_cases:
        add("ddt", "calculateDdt", case)
    for _ in range(120):
        u = rng.choice(["F", "C"])
        lo, hi = (40, 100) if u == "F" else (-5, 45)
        add("ddt", "calculateDdt", {
            "unit": u,
            "ddt": r(lo, hi, 1), "room": r(lo, hi, 1), "flour": r(lo, hi, 1),
            "friction": rng.choice([0, r(0, 30, 1)]),
            "usePreferment": rng.choice([True, False]),
            "preferment": r(lo, hi, 1),
            "waterG": r(50, 2000, 0),
            "tap": r(lo, hi, 1),
        })

    # preferment: presets, zeros, waterExceeded, flourExceeded, errors
    for p in preferment.PREFERMENT_PRESETS:
        add("preferment", "calculatePreferment", {
            "totalFlourG": 1000, "overallHydrationPct": 72, "saltPct": 2, "yeastPct": 0,
            "prefermentFlourPct": p["prefermentFlourPct"], "prefermentHydrationPct": p["prefermentHydrationPct"],
        })
    for case in (
        {"totalFlourG": 1000, "overallHydrationPct": 70, "saltPct": 2, "yeastPct": 0, "prefermentFlourPct": 50, "prefermentHydrationPct": 160},
        {"totalFlourG": 1000, "overallHydrationPct": 70, "saltPct": 2, "yeastPct": 0, "prefermentFlourPct": 120, "prefermentHydrationPct": 50},
        {"totalFlourG": 1000, "overallHydrationPct": 60, "saltPct": 0, "yeastPct": 0, "prefermentFlourPct": 120, "prefermentHydrationPct": 100},
        {"totalFlourG": 500, "overallHydrationPct": "0", "saltPct": "0", "yeastPct": "0", "prefermentFlourPct": "0", "prefermentHydrationPct": "0"},
        {"totalFlourG": 0, "overallHydrationPct": 70, "saltPct": 2, "yeastPct": 0, "prefermentFlourPct": 20, "prefermentHydrationPct": 100},
        {"totalFlourG": -10, "overallHydrationPct": 70, "saltPct": 2, "yeastPct": 0, "prefermentFlourPct": 20, "prefermentHydrationPct": 100},
        {"totalFlourG": 1000, "overallHydrationPct": -1, "saltPct": 2, "yeastPct": 0, "prefermentFlourPct": 20, "prefermentHydrationPct": 100},
        {"totalFlourG": "", "overallHydrationPct": 70, "saltPct": 2, "yeastPct": 0, "prefermentFlourPct": 20, "prefermentHydrationPct": 100},
        {"totalFlourG": 1e7, "overallHydrationPct": 75, "saltPct": 2.2, "yeastPct": 0.5, "prefermentFlourPct": 25, "prefermentHydrationPct": 100},
    ):
        add("preferment", "calculatePreferment", case)
    for _ in range(100):
        add("preferment", "calculatePreferment", {
            "totalFlourG": r(100, 5000, 0),
            "overallHydrationPct": r(40, 120, 1),
            "saltPct": rng.choice([0, r(0, 4, 2)]),
            "yeastPct": rng.choice([0, r(0, 3, 2)]),
            "prefermentFlourPct": r(0, 130, 1),
            "prefermentHydrationPct": r(0, 180, 1),
        })

    # cake-ratio: all styles, both fat types, boundaries, zeros, errors
    cake_styles = list(cake_ratio.CAKE_STYLES)
    fat_types = list(cake_ratio.FAT_TYPES)
    for st in cake_styles + ["sponge", None]:
        for ft in fat_types + ["lard"]:
            add("cake-ratio", "evaluateCakeRatio", {
                "style": st, "flourG": 250, "sugarG": 275, "fatG": 125,
                "eggsG": 150, "liquidG": 200, "bakingPowderG": 8, "fatType": ft,
            })
    for bad_case in (
        {"flourG": 0, "sugarG": 100, "fatG": 100, "eggsG": 100, "liquidG": 100, "bakingPowderG": 4},
        {"flourG": -10, "sugarG": 100, "fatG": 100, "eggsG": 100, "liquidG": 100, "bakingPowderG": 4},
        {"flourG": 250, "sugarG": -1, "fatG": 100, "eggsG": 100, "liquidG": 100, "bakingPowderG": 4},
        {"flourG": "", "sugarG": 100, "fatG": 100, "eggsG": 100, "liquidG": 100, "bakingPowderG": 4},
        {"flourG": 250, "sugarG": 0, "fatG": 0, "eggsG": 0, "liquidG": 0, "bakingPowderG": 0},
        {"flourG": "250", "sugarG": "250", "fatG": "125", "eggsG": "112.5", "liquidG": "125", "bakingPowderG": "10.125"},
    ):
        add("cake-ratio", "evaluateCakeRatio", bad_case)
    for _ in range(120):
        add("cake-ratio", "evaluateCakeRatio", {
            "style": rng.choice(cake_styles),
            "flourG": r(50, 1000, 0),
            "sugarG": rng.choice([0, r(0, 600, 0)]),
            "fatG": rng.choice([0, r(0, 400, 0)]),
            "eggsG": rng.choice([0, r(0, 400, 0)]),
            "liquidG": rng.choice([0, r(0, 500, 0)]),
            "bakingPowderG": rng.choice([0, r(0, 20, 1)]),
            "fatType": rng.choice(fat_types),
        })
    return calls


def run_python(call):
    mod, fn, args = call
    m = MODULES[mod]
    target = getattr(m, snake(fn))
    try:
        value = target(*dec(enc(args))) if callable(target) else target
    except ValueError as e:
        return {"$throw": str(e), "$type": "RangeError"}  # the port maps RangeError -> ValueError
    except Exception as e:  # any other exception type is a parity failure
        return {"$pyerror": f"{type(e).__name__}: {e}"}
    return {"ok": value}


def same(a, b, path=""):
    """Return None when equal, else a short description of the first difference."""
    if isinstance(a, bool) or isinstance(b, bool):
        return None if (isinstance(a, bool) and isinstance(b, bool) and a == b) else f"{path}: {a!r} != {b!r}"
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if math.isnan(a) and math.isnan(b):
            return None
        if a == b and math.copysign(1, a) == math.copysign(1, b):
            return None
        return f"{path}: {a!r} != {b!r}"
    if isinstance(a, dict) and isinstance(b, dict):
        if list(a) != list(b):  # same keys in the same order
            return f"{path}: keys {list(a)} != {list(b)}"
        for k in a:
            d = same(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        if len(a) != len(b):
            return f"{path}: length {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = same(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    return None if a == b and type(a) is type(b) else f"{path}: {a!r} != {b!r}"


@pytest.fixture(scope="module")
def results():
    calls = build_calls()
    payload = json.dumps([{"module": m, "fn": f, "args": enc(a)} for m, f, a in calls])
    proc = subprocess.run([NODE, str(HARNESS)], input=payload, capture_output=True, text=True, cwd=ROOT, timeout=120)
    assert proc.returncode == 0, proc.stderr
    js = [dec(x) for x in json.loads(proc.stdout, parse_int=_parse_int)]
    assert len(js) == len(calls)
    return [(c, j, run_python(c)) for c, j in zip(calls, js)]


MODULE_NAMES = list(MODULES)


@pytest.mark.parametrize("mod", MODULE_NAMES)
def test_js_python_parity(results, mod):
    mine = [(c, j, p) for c, j, p in results if c[0] == mod]
    assert mine, "no vectors for " + mod
    failures = []
    for (m, fn, args), j, p in mine:
        d = same(j, p)
        if d:
            failures.append(f"{m}.{fn}({json.dumps(enc(args))[:200]}) -> {d}")
    assert not failures, f"{len(failures)}/{len(mine)} vectors differ; first:\n" + "\n".join(failures[:8])


def test_every_js_export_is_ported():
    """Every export of public/js/core/*.js has a Python counterpart."""
    missing = []
    for mod, pymod in MODULES.items():
        src = (ROOT / "public" / "js" / "core" / (mod + ".js")).read_text(encoding="utf8")
        for name in re.findall(r"^export (?:async )?(?:function|const|let) ([A-Za-z0-9_]+)", src, re.M):
            py = snake(name)
            if not hasattr(pymod, py):
                missing.append(f"{mod}.{name} -> {py}")
    assert not missing, missing


def test_vector_counts_are_substantial(results):
    per = {}
    for (m, _f, _a), _j, _p in results:
        per[m] = per.get(m, 0) + 1
    assert all(per.get(m, 0) >= 30 for m in MODULE_NAMES), per


def test_mutation_detection_catches_drift(monkeypatch):
    """Sanity check: mutating a constant in a new Python module breaks parity with JS."""
    # 1. Mutate cacao cocoa-butter fraction
    call1 = ("cacao", "rebalanceCacao", [{"massG": 200, "fromPct": 60, "toPct": 85}])
    clean1 = run_python(call1)
    monkeypatch.setattr(cacao_rebalancer, "COCOA_BUTTER_FRACTION", 0.55)
    mutated1 = run_python(call1)
    assert same(clean1, mutated1) is not None

    # 2. Mutate DDT latent heat equivalent
    call2 = ("ddt", "calculateDdt", [{"unit": "C", "ddt": 22, "room": 26, "flour": 25, "friction": 10, "waterG": 400, "tap": 20}])
    clean2 = run_python(call2)
    monkeypatch.setattr(ddt, "ICE_LATENT_EQUIV_C", 80.5)
    mutated2 = run_python(call2)
    assert same(clean2, mutated2) is not None

    # 3. Mutate cake-ratio baking-powder threshold
    call3 = ("cake-ratio", "evaluateCakeRatio", [{"style": "highratio", "flourG": 250, "sugarG": 275, "fatG": 125, "eggsG": 150, "liquidG": 200, "bakingPowderG": 10.0, "fatType": "butter"}])
    clean3 = run_python(call3)
    monkeypatch.setattr(cake_ratio, "BAKING_POWDER_MAX_PCT", 3.5)
    mutated3 = run_python(call3)
    assert same(clean3, mutated3) is not None
