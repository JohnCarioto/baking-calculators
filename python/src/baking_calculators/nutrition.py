# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Baking nutrition calculator ported from public/js/core/nutrition.js.

Data provenance:
  Values in INGREDIENTS are per-100 g approximations in the style of USDA FoodData Central
  (SR Legacy / Foundation), rounded for practical kitchen estimation. They are not a substitute
  for laboratory analysis or regulatory nutrition labeling.

Alcohol bake-off caveat:
  Alcohol calories in spirits, liqueurs, and alcohol-based extracts are counted before any
  evaporation or bake-off, so totals overstate the calories of the finished baked product.
"""

from __future__ import annotations

import math
from typing import Any

from .scaler import BROWNED_BUTTER_LOSS, EXAMPLE_FORMULAS, net_dough_mass
from .util import js_div, js_is_finite, js_max, js_num_str, js_round, js_str, js_to_fixed, to_number

BROWNED_BUTTER_EVAP_FRAC: float = BROWNED_BUTTER_LOSS

DAILY_VALUES: dict[str, int] = {
    "fat": 78,
    "sat": 20,
    "chol": 300,
    "sod": 2300,
    "carb": 275,
    "fib": 28,
    "addSug": 50,
    "prot": 50,
}

VIEW_MODES: list[str] = ["serving", "batch", "100g"]
NUTRITION_TAGS: list[str] = ["", "bb", "browned_butter", "finish", "optional"]

ALCOHOL_INGREDIENT_KEYS: list[str] = [
    "vanilla_extract",
    "almond_extract",
    "dark_rum",
    "irish_cream_red",
    "stout_reduced",
]

ATWATER_EXEMPTIONS: list[dict[str, str]] = [
    {"key": "vanilla_extract", "reason": "Alcohol-based extract (~35% ABV ethanol adds ~7 kcal/g not in fat/carb/protein)."},
    {"key": "almond_extract", "reason": "Alcohol-based extract (~32% ABV ethanol adds ~7 kcal/g not in fat/carb/protein)."},
    {"key": "dark_rum", "reason": "Distilled spirit (40% ABV ethanol provides ~7 kcal/g with 0 g macronutrients)."},
    {"key": "dutch_cocoa", "reason": "USDA uses cocoa-specific Atwater factors reflecting lower digestibility of cocoa solids."},
    {"key": "black_cocoa", "reason": "Alkalized cocoa powder uses cocoa-specific Atwater factors with lower digestibility."},
    {"key": "baking_powder", "reason": "USDA carbohydrate-by-difference includes inorganic leavening salts alongside cornstarch."},
    {"key": "cloves", "reason": "USDA spice-specific Atwater factors; high insoluble fiber, essential oils and tannins."},
    {"key": "allspice", "reason": "USDA spice-specific Atwater factors; high insoluble fiber and non-caloric aromatics."},
]


def _entry(
    name: str,
    kcal: float,
    fat: float,
    sat: float,
    chol: float,
    sod: float,
    carb: float,
    fib: float,
    sug: float,
    add_sug: float,
    prot: float,
    category: str,
) -> dict[str, Any]:
    return {
        "name": name,
        "kcal": kcal,
        "fat": fat,
        "sat": sat,
        "chol": chol,
        "sod": sod,
        "carb": carb,
        "fib": fib,
        "sug": sug,
        "addSug": add_sug,
        "prot": prot,
        "category": category,
    }


INGREDIENTS: dict[str, dict[str, Any]] = {
    "ap_flour": _entry("All-Purpose Flour", 364, 1.0, 0.2, 0, 2, 76.3, 2.7, 0.3, 0, 10.3, "Flours & Starches"),
    "bread_flour": _entry("Bread Flour (12\u201314% protein)", 361, 1.7, 0.2, 0, 2, 72.5, 2.4, 0.3, 0, 12.0, "Flours & Starches"),
    "whole_wheat_flour": _entry("Whole-Wheat / Spelt Flour", 340, 2.5, 0.4, 0, 2, 72.0, 10.7, 0.4, 0, 13.2, "Flours & Starches"),
    "graham_flour": _entry("Whole-Wheat Graham Flour", 340, 2.5, 0.4, 0, 2, 72.0, 10.7, 0.4, 0, 13.2, "Flours & Starches"),
    "cake_flour": _entry("Cake Flour", 362, 0.9, 0.1, 0, 2, 78.0, 1.7, 0.3, 0, 8.2, "Flours & Starches"),
    "oat_flour": _entry("Fine Oat Flour", 404, 9.1, 1.6, 0, 19, 65.7, 6.5, 0.8, 0, 14.7, "Flours & Starches"),
    "rolled_oats": _entry("Old-Fashioned Rolled Oats", 379, 6.5, 1.1, 0, 6, 67.7, 10.1, 1.0, 0, 13.2, "Flours & Starches"),
    "quick_oats": _entry("Quick-Cooking Oats", 379, 6.5, 1.1, 0, 6, 67.7, 10.1, 1.0, 0, 13.2, "Flours & Starches"),
    "almond_flour": _entry("Blanched Almond Flour", 571, 50.0, 3.8, 0, 0, 21.4, 10.7, 3.6, 0, 21.4, "Flours & Starches"),
    "coconut_flour": _entry("Coconut Flour", 400, 13.3, 11.7, 0, 67, 60.0, 33.3, 20.0, 0, 20.0, "Flours & Starches"),
    "tapioca_starch": _entry("Tapioca Starch (Flour)", 358, 0.0, 0.0, 0, 1, 88.7, 0.9, 3.4, 0, 0.2, "Flours & Starches"),
    "white_rice_flour": _entry("Superfine White Rice Flour", 366, 1.4, 0.4, 0, 0, 80.1, 2.4, 0.1, 0, 5.9, "Flours & Starches"),
    "sweet_rice_flour": _entry("Sweet Rice Flour (Mochiko)", 370, 0.6, 0.2, 0, 4, 81.7, 2.8, 0.2, 0, 6.7, "Flours & Starches"),
    "cornstarch": _entry("Cornstarch", 381, 0.1, 0.0, 0, 9, 91.3, 0.9, 0.0, 0, 0.3, "Flours & Starches"),
    "graham_crumbs": _entry("Honey Graham Cracker Crumbs", 430, 10.1, 1.6, 0, 587, 77.6, 3.2, 24.5, 24.0, 6.9, "Flours & Starches"),
    "malt_powder": _entry("Non-Diastatic Malt Powder", 361, 0.6, 0.1, 0, 11, 85.0, 3.0, 14.0, 0, 5.0, "Flours & Starches"),

    "butter": _entry("Unsalted Butter", 717, 81.1, 51.4, 215, 11, 0.1, 0.0, 0.1, 0, 0.9, "Fats & Oils"),
    "shortening": _entry("Vegetable Shortening", 884, 100.0, 25.0, 0, 0, 0.0, 0.0, 0.0, 0, 0.0, "Fats & Oils"),
    "neutral_oil": _entry("Neutral Vegetable / Canola Oil", 884, 100.0, 7.4, 0, 0, 0.0, 0.0, 0.0, 0, 0.0, "Fats & Oils"),
    "ghee": _entry("Ghee (Clarified Butter)", 876, 99.5, 61.9, 256, 2, 0.0, 0.0, 0.0, 0, 0.3, "Fats & Oils"),
    "coconut_oil": _entry("Virgin Coconut Oil", 892, 99.1, 82.5, 0, 0, 0.0, 0.0, 0.0, 0, 0.0, "Fats & Oils"),
    "beef_tallow": _entry("Rendered Beef Tallow", 902, 100.0, 49.8, 109, 0, 0.0, 0.0, 0.0, 0, 0.0, "Fats & Oils"),
    "peanut_butter": _entry("Creamy Peanut Butter", 598, 51.4, 10.3, 0, 426, 22.3, 5.0, 10.5, 6.0, 22.2, "Fats & Oils"),

    "granulated_sugar": _entry("Granulated White Sugar", 387, 0.0, 0.0, 0, 1, 100.0, 0.0, 99.8, 99.8, 0.0, "Sugars & Sweeteners"),
    "dark_brown_sugar": _entry("Dark Brown Sugar (packed)", 380, 0.0, 0.0, 0, 28, 98.1, 0.0, 97.0, 97.0, 0.1, "Sugars & Sweeteners"),
    "light_brown_sugar": _entry("Light Brown Sugar (packed)", 380, 0.0, 0.0, 0, 28, 98.1, 0.0, 97.0, 97.0, 0.1, "Sugars & Sweeteners"),
    "muscovado_sugar": _entry("Light Brown Muscovado Sugar", 380, 0.0, 0.0, 0, 30, 97.5, 0.0, 96.0, 96.0, 0.1, "Sugars & Sweeteners"),
    "confectioners_sugar": _entry("Confectioners' (Powdered) Sugar", 389, 0.0, 0.0, 0, 2, 99.8, 0.0, 97.8, 97.8, 0.0, "Sugars & Sweeteners"),
    "turbinado_sugar": _entry("Coarse Turbinado Sugar", 399, 0.0, 0.0, 0, 1, 99.7, 0.0, 99.2, 99.2, 0.0, "Sugars & Sweeteners"),
    "coconut_sugar": _entry("Coconut Palm Sugar", 375, 0.0, 0.0, 0, 125, 93.8, 0.0, 75.0, 75.0, 0.0, "Sugars & Sweeteners"),
    "molasses": _entry("Unsulfured Dark Molasses", 290, 0.1, 0.0, 0, 37, 74.7, 0.0, 74.7, 74.7, 0.0, "Sugars & Sweeteners"),
    "honey": _entry("Pure Wildflower Honey", 304, 0.0, 0.0, 0, 4, 82.4, 0.2, 82.1, 82.1, 0.3, "Sugars & Sweeteners"),
    "maple_syrup": _entry("Pure Maple Syrup", 260, 0.1, 0.0, 0, 12, 67.0, 0.0, 60.5, 60.5, 0.0, "Sugars & Sweeteners"),
    "soft_caramels": _entry("Soft Caramels", 382, 8.1, 6.6, 7, 245, 77.0, 1.2, 66.4, 62.0, 4.6, "Sugars & Sweeteners"),
    "gelatin_mix": _entry("Sweetened Gelatin Dessert Mix", 381, 0.0, 0.0, 0, 353, 89.0, 0.0, 86.0, 86.0, 8.2, "Sugars & Sweeteners"),

    "eggs": _entry("Large Eggs (whole, shelled)", 143, 9.5, 3.1, 372, 142, 0.7, 0.0, 0.4, 0, 12.6, "Dairy & Eggs"),
    "egg_yolk": _entry("Egg Yolk", 322, 26.5, 9.6, 1085, 48, 3.6, 0.0, 0.6, 0, 15.9, "Dairy & Eggs"),
    "egg_plus_yolk": _entry("Whole Eggs + Extra Yolk (blend)", 188, 13.8, 4.7, 550, 118, 1.4, 0.0, 0.4, 0, 13.4, "Dairy & Eggs"),
    "whole_milk": _entry("Whole Milk", 61, 3.3, 1.9, 10, 43, 4.8, 0.0, 4.8, 0, 3.2, "Dairy & Eggs"),
    "buttermilk": _entry("Cultured Full-Fat Buttermilk", 62, 3.3, 2.0, 11, 105, 4.9, 0.0, 4.8, 0, 3.3, "Dairy & Eggs"),
    "heavy_cream": _entry("Heavy Whipping Cream (~36% fat)", 340, 36.1, 23.0, 114, 27, 2.8, 0.0, 2.8, 0, 2.8, "Dairy & Eggs"),
    "sour_cream": _entry("Full-Fat Sour Cream", 198, 19.4, 10.1, 59, 31, 4.6, 0.0, 3.4, 0, 2.4, "Dairy & Eggs"),
    "greek_yogurt": _entry("Plain Whole-Milk Greek Yogurt", 97, 5.0, 2.4, 13, 35, 4.0, 0.0, 4.0, 0, 9.0, "Dairy & Eggs"),
    "dry_milk_powder": _entry("Non-Fat Dry Milk Powder", 362, 0.8, 0.5, 20, 535, 52.0, 0.0, 52.0, 0, 36.2, "Dairy & Eggs"),
    "gruyere": _entry("Aged Gruy\u00e8re Cheese", 413, 32.3, 18.9, 110, 714, 0.4, 0.0, 0.4, 0, 29.8, "Dairy & Eggs"),
    "hard_cheese": _entry("Aged Hard Cheese (Parmesan / Cotija)", 392, 25.8, 16.4, 68, 1529, 3.2, 0.0, 0.9, 0, 35.8, "Dairy & Eggs"),
    "almond_milk": _entry("Unsweetened Almond Milk", 15, 1.1, 0.1, 0, 67, 0.6, 0.2, 0.0, 0, 0.6, "Dairy & Eggs"),
    "coconut_yogurt": _entry("Plain Coconut Yogurt", 85, 5.5, 4.8, 0, 25, 8.0, 1.5, 2.0, 0, 1.2, "Dairy & Eggs"),
    "coconut_cream": _entry("Full-Fat Canned Coconut Cream", 330, 34.7, 30.8, 0, 4, 6.7, 2.2, 3.3, 0, 3.6, "Dairy & Eggs"),

    "dutch_cocoa": _entry("Dutch-Process Cocoa Powder", 228, 13.7, 8.1, 0, 21, 57.9, 33.2, 1.8, 0, 19.6, "Chocolate & Cocoa"),
    "black_cocoa": _entry("Black Cocoa Powder", 200, 11.0, 6.5, 0, 50, 55.0, 33.0, 0.0, 0, 20.0, "Chocolate & Cocoa"),
    "dark_choc_60": _entry("60% Dark Chocolate (chips/chunks)", 546, 31.3, 18.5, 8, 24, 61.2, 7.0, 48.0, 48.0, 4.9, "Chocolate & Cocoa"),
    "dark_choc_70": _entry("70% Dark Chocolate", 598, 42.6, 24.5, 3, 20, 45.9, 10.9, 24.0, 24.0, 7.8, "Chocolate & Cocoa"),
    "semi_sweet_choc": _entry("Semi-Sweet Chocolate Chips", 500, 28.6, 17.9, 0, 0, 64.3, 7.1, 53.6, 53.6, 4.2, "Chocolate & Cocoa"),
    "milk_choc": _entry("Milk Chocolate Bar (40\u201345%)", 535, 29.7, 18.5, 23, 79, 59.4, 3.4, 51.5, 44.0, 7.7, "Chocolate & Cocoa"),
    "white_choc": _entry("White Chocolate (high cocoa butter)", 539, 32.1, 19.4, 21, 90, 59.2, 0.2, 59.0, 50.0, 5.9, "Chocolate & Cocoa"),

    "marshmallows_dehyd": _entry("Dehydrated Marshmallow Bits", 380, 0.0, 0.0, 0, 80, 92.0, 0.0, 76.0, 76.0, 2.0, "Inclusions & Fruit"),
    "marshmallows_mini": _entry("Mini Marshmallows", 318, 0.2, 0.1, 0, 80, 81.3, 0.1, 57.6, 57.6, 1.8, "Inclusions & Fruit"),
    "pretzels_buttered": _entry("Buttered Toasted Pretzels", 442, 17.0, 9.6, 39, 1020, 65.5, 2.3, 1.8, 0, 8.3, "Inclusions & Fruit"),
    "peanuts_salted": _entry("Roasted Salted Peanuts", 587, 49.7, 7.7, 0, 410, 21.3, 8.4, 4.9, 0, 24.4, "Inclusions & Fruit"),
    "pecans_walnuts": _entry("Toasted Pecans / Walnuts", 672, 68.6, 6.2, 0, 1, 13.8, 8.2, 3.3, 0, 12.2, "Inclusions & Fruit"),
    "pistachios": _entry("Roasted Unsalted Pistachios", 569, 45.8, 5.6, 0, 6, 27.7, 10.3, 7.7, 0, 21.0, "Inclusions & Fruit"),
    "coconut_unsweet": _entry("Toasted Unsweetened Coconut", 660, 64.5, 57.2, 0, 37, 23.7, 16.3, 7.4, 0, 6.9, "Inclusions & Fruit"),
    "dried_cherries": _entry("Dried Tart Cherries / Cranberries", 308, 1.1, 0.1, 0, 5, 82.8, 5.3, 72.6, 36.0, 0.2, "Inclusions & Fruit"),
    "dried_berries_unsweet": _entry("Freeze-Dried Tart Berries (unsweetened)", 340, 1.5, 0.1, 0, 10, 85.0, 15.0, 30.0, 0, 3.0, "Inclusions & Fruit"),
    "banana_raw": _entry("Mashed Ripe Bananas", 89, 0.3, 0.1, 0, 1, 22.8, 2.6, 12.2, 0, 1.1, "Inclusions & Fruit"),
    "banana_reduced": _entry("Reduced Banana Pur\u00e9e (~25% water removed)", 119, 0.4, 0.1, 0, 1, 30.4, 3.5, 16.3, 0, 1.5, "Inclusions & Fruit"),
    "mango_fresh": _entry("Fresh Diced Mango", 60, 0.4, 0.1, 0, 1, 15.0, 1.6, 13.4, 0, 0.8, "Inclusions & Fruit"),
    "mango_powder": _entry("Freeze-Dried Mango Powder", 350, 2.0, 0.5, 0, 5, 88.0, 9.0, 75.0, 0, 4.5, "Inclusions & Fruit"),
    "apples_shredded": _entry("Shredded Tart Apples (peeled)", 48, 0.1, 0.0, 0, 0, 12.8, 1.3, 10.1, 0, 0.3, "Inclusions & Fruit"),
    "apples_sauteed": _entry("Saut\u00e9ed Apples (with butter, reduced)", 150, 9.2, 5.8, 24, 2, 17.5, 1.8, 13.5, 0, 0.5, "Inclusions & Fruit"),
    "chia_seeds": _entry("Whole Black Chia Seeds", 486, 30.7, 3.3, 0, 16, 42.1, 34.4, 0.0, 0, 16.5, "Inclusions & Fruit"),
    "sesame_seeds": _entry("Toasted White Sesame Seeds", 573, 49.7, 7.0, 0, 11, 23.4, 11.8, 0.3, 0, 17.7, "Inclusions & Fruit"),
    "pepitas": _entry("Toasted Pepitas (Pumpkin Seeds)", 574, 49.0, 8.5, 0, 18, 14.7, 6.5, 1.3, 0, 29.8, "Inclusions & Fruit"),
    "hemp_hearts": _entry("Shelled Hemp Hearts", 553, 48.8, 4.6, 0, 5, 8.7, 4.0, 1.5, 0, 31.6, "Inclusions & Fruit"),
    "beef_jerky_dry": _entry("Dried Lean Beef Jerky", 410, 8.0, 3.2, 110, 180, 0.0, 0.0, 0.0, 0, 82.0, "Inclusions & Fruit"),

    "water": _entry("Water", 0, 0.0, 0.0, 0, 0, 0.0, 0.0, 0.0, 0, 0.0, "Liquids & Aromatics"),
    "coffee": _entry("Brewed Dark-Roast Coffee", 1, 0.0, 0.0, 0, 2, 0.0, 0.0, 0.0, 0, 0.1, "Liquids & Aromatics"),
    "stout_reduced": _entry("Reduced Imperial Stout Syrup", 260, 0.0, 0.0, 0, 35, 55.0, 0.0, 20.0, 0, 5.0, "Liquids & Aromatics"),
    "irish_cream_red": _entry("Reduced Irish Cream Liqueur", 420, 24.0, 15.0, 65, 120, 42.0, 0.0, 38.0, 36.0, 5.0, "Liquids & Aromatics"),
    "vanilla_extract": _entry("Pure Vanilla Extract", 288, 0.1, 0.0, 0, 9, 12.7, 0.0, 12.7, 12.7, 0.1, "Liquids & Aromatics"),
    "almond_extract": _entry("Pure Almond Extract", 250, 0.0, 0.0, 0, 5, 10.0, 0.0, 0.0, 0, 0.0, "Liquids & Aromatics"),
    "dark_rum": _entry("Dark Rum (80 proof)", 231, 0.0, 0.0, 0, 1, 0.0, 0.0, 0.0, 0, 0.0, "Liquids & Aromatics"),
    "citrus_zest": _entry("Fresh Orange / Lemon Zest", 97, 0.2, 0.0, 0, 3, 25.0, 10.6, 0.0, 0, 1.5, "Liquids & Aromatics"),

    "baking_soda": _entry("Baking Soda", 0, 0.0, 0.0, 0, 27360, 0.0, 0.0, 0.0, 0, 0.0, "Leaveners & Spices"),
    "baking_powder": _entry("Double-Acting Baking Powder", 53, 0.0, 0.0, 0, 10600, 27.7, 0.2, 0.0, 0, 0.0, "Leaveners & Spices"),
    "cream_of_tartar": _entry("Cream of Tartar", 258, 0.0, 0.0, 0, 52, 61.5, 0.2, 0.0, 0, 0.0, "Leaveners & Spices"),
    "instant_yeast": _entry("Instant / Active Dry Yeast", 325, 7.6, 1.0, 0, 51, 41.2, 26.9, 0.0, 0, 40.4, "Leaveners & Spices"),
    "sea_salt": _entry("Fine / Flaky Sea Salt", 0, 0.0, 0.0, 0, 38758, 0.0, 0.0, 0.0, 0, 0.0, "Leaveners & Spices"),
    "cinnamon": _entry("Ground Cinnamon", 247, 1.2, 0.3, 0, 10, 80.6, 53.1, 2.2, 0, 4.0, "Leaveners & Spices"),
    "ginger": _entry("Ground Ginger", 335, 4.2, 2.6, 0, 27, 71.6, 14.1, 3.4, 0, 9.0, "Leaveners & Spices"),
    "cloves": _entry("Ground Cloves", 274, 13.0, 4.0, 0, 277, 65.5, 33.9, 2.4, 0, 6.0, "Leaveners & Spices"),
    "nutmeg": _entry("Ground Nutmeg", 525, 36.3, 25.9, 0, 16, 49.3, 20.8, 3.0, 0, 5.8, "Leaveners & Spices"),
    "cardamom": _entry("Ground Cardamom", 311, 6.7, 0.7, 0, 18, 68.5, 28.0, 0.0, 0, 10.8, "Leaveners & Spices"),
    "allspice": _entry("Ground Allspice", 263, 8.7, 2.6, 0, 77, 72.1, 21.6, 0.0, 0, 6.1, "Leaveners & Spices"),
    "black_pepper": _entry("Black Pepper", 251, 3.3, 1.4, 0, 20, 64.0, 25.3, 0.6, 0, 10.4, "Leaveners & Spices"),
    "rosemary": _entry("Fresh Rosemary (minced)", 131, 5.9, 2.8, 0, 26, 20.7, 14.1, 0.0, 0, 3.3, "Leaveners & Spices"),
    "dry_mustard": _entry("Dry Mustard Powder", 508, 36.2, 2.0, 0, 13, 28.1, 12.2, 6.8, 0, 26.1, "Leaveners & Spices"),
    "espresso_powder": _entry("Instant Espresso Powder", 241, 0.5, 0.2, 0, 37, 41.1, 0.0, 0.0, 0, 12.2, "Leaveners & Spices"),
}

SCALER_INGREDIENT_MAP: dict[str, str] = {
    "Bread flour": "bread_flour",
    "Water": "water",
    "Instant yeast": "instant_yeast",
    "Fine salt": "sea_salt",
    "Sugar": "granulated_sugar",
    "Butter, softened": "butter",
    "All-purpose flour": "ap_flour",
    "Light brown sugar": "light_brown_sugar",
    "Granulated sugar": "granulated_sugar",
    "Large eggs": "eggs",
    "Vanilla extract": "vanilla_extract",
    "Baking soda": "baking_soda",
    "Chocolate chips": "semi_sweet_choc",
    "Flaky salt": "sea_salt",
    "Butter (weigh before browning)": "butter",
    "Cold water": "water",
    "Dark brown sugar": "dark_brown_sugar",
    "Dark chocolate, chopped": "dark_choc_60",
    "Chopped toasted nuts": "pecans_walnuts",
    "Cake flour": "cake_flour",
    "Whole milk": "whole_milk",
    "Baking powder": "baking_powder",
}

_FORMULA_UNITS: dict[str, str] = {
    "sandwich-loaf": "slice",
    "creamed-cookies": "cookie",
    "brown-butter-cookies": "cookie",
    "vanilla-pound-cake": "slice",
}

_FORMULA_DEFAULT_SERVINGS: dict[str, int] = {
    "sandwich-loaf": 16,
}


def _js_bool(x: Any) -> bool:
    if isinstance(x, float) and math.isnan(x):
        return False
    return bool(x)


def find_ingredient(key: Any) -> dict[str, Any]:
    """Return per-100 g nutrition entry for key or raise ValueError."""
    if not isinstance(key, str) or key not in INGREDIENTS:
        raise ValueError("Unknown ingredient: " + js_str(key))
    return INGREDIENTS[key]


def formula_to_nutrition_items(formula: Any) -> list[dict[str, Any]]:
    """Convert a generic formula from scaler into nutrition item dicts."""
    if not isinstance(formula, dict) or not isinstance(formula.get("items"), list):
        raise ValueError("Formula must have an items array")
    out: list[dict[str, Any]] = []
    for it in formula["items"]:
        name = it.get("name") if isinstance(it, dict) else None
        if not isinstance(name, str) or name not in SCALER_INGREDIENT_MAP:
            raise ValueError("Unmapped formula ingredient: " + js_str(name))
        key = SCALER_INGREDIENT_MAP[name]
        raw_tag = it.get("tag")
        tag = "bb" if raw_tag == "browned_butter" else (raw_tag or "")
        out.append({"key": key, "grams": it.get("grams"), "tag": tag})
    return out


EXAMPLE_NUTRITION_FORMULAS: list[dict[str, Any]] = [
    {
        "id": f["id"],
        "name": f["name"],
        "servings": (
            _FORMULA_DEFAULT_SERVINGS[f["id"]]
            if f["id"] in _FORMULA_DEFAULT_SERVINGS
            else int(js_max(1, js_round(js_div(net_dough_mass(f), f["unitG"]))))
        ),
        "unit": _FORMULA_UNITS.get(f["id"], "serving"),
        "items": formula_to_nutrition_items(f),
    }
    for f in EXAMPLE_FORMULAS
]


def compute_nutrition(items: Any, options: dict[str, Any] | None = None) -> dict[str, Any]:
    """Compute batch totals, per-item breakdown, display values, FDA %DV and macro splits."""
    if not isinstance(items, list):
        raise ValueError("Items must be an array")
    opts = options if isinstance(options, dict) else {}
    multiplier = 1 if "multiplier" not in opts else to_number(opts["multiplier"], {"min": -1e9, "max": 1e9, "fallback": math.nan})
    servings = 1 if "servings" not in opts else to_number(opts["servings"], {"min": -1e9, "max": 1e9, "fallback": math.nan})
    view_mode = "serving" if "viewMode" not in opts else opts["viewMode"]
    include_finish = True if "includeFinish" not in opts else _js_bool(opts["includeFinish"])
    include_optional = False if "includeOptional" not in opts else _js_bool(opts["includeOptional"])

    if not js_is_finite(multiplier) or multiplier <= 0:
        raise ValueError("Multiplier must be a positive number")
    if not js_is_finite(servings) or servings <= 0:
        raise ValueError("Servings must be a positive number")
    if not isinstance(view_mode, str) or view_mode not in VIEW_MODES:
        raise ValueError("Unknown view mode: " + js_str(view_mode))

    totals: dict[str, float] = {
        "rawG": 0,
        "evapLoss": 0,
        "netG": 0,
        "kcal": 0,
        "fat": 0,
        "sat": 0,
        "chol": 0,
        "sod": 0,
        "carb": 0,
        "fib": 0,
        "sug": 0,
        "addSug": 0,
        "prot": 0,
    }

    has_alcohol = False
    raw_rows: list[dict[str, Any]] = []
    for it in items:
        if not isinstance(it, dict):
            raise ValueError("Each item must be an object")
        key = it.get("key")
        d = find_ingredient(key)
        grams = to_number(it.get("grams"), {"min": -1e9, "max": 1e9, "fallback": math.nan})
        if not js_is_finite(grams) or grams < 0:
            raise ValueError("Ingredient mass must be a non-negative finite number")
        raw_tag = it.get("tag")
        tag = "" if raw_tag is None else raw_tag
        if not isinstance(tag, str) or tag not in NUTRITION_TAGS:
            raise ValueError("Unknown nutrition tag: " + js_str(tag))

        scaled_g = grams * multiplier
        active = not ((tag == "finish" and not include_finish) or (tag == "optional" and not include_optional))
        f = scaled_g / 100
        kcal = d["kcal"] * f
        fat = d["fat"] * f
        sat = d["sat"] * f
        chol = d["chol"] * f
        sod = d["sod"] * f
        carb = d["carb"] * f
        fib = d["fib"] * f
        sug = d["sug"] * f
        add_sug = d["addSug"] * f
        prot = d["prot"] * f

        if active:
            evap = scaled_g * BROWNED_BUTTER_EVAP_FRAC if (tag == "bb" or tag == "browned_butter") else 0
            totals["rawG"] += scaled_g
            totals["evapLoss"] += evap
            totals["netG"] += scaled_g - evap
            totals["kcal"] += kcal
            totals["fat"] += fat
            totals["sat"] += sat
            totals["chol"] += chol
            totals["sod"] += sod
            totals["carb"] += carb
            totals["fib"] += fib
            totals["sug"] += sug
            totals["addSug"] += add_sug
            totals["prot"] += prot
            if scaled_g > 0 and key in ALCOHOL_INGREDIENT_KEYS:
                has_alcohol = True

        raw_rows.append(
            {
                "key": key,
                "name": d["name"],
                "category": d["category"],
                "tag": tag,
                "grams": grams,
                "scaledG": scaled_g,
                "active": active,
                "kcal": kcal,
                "fat": fat,
                "sat": sat,
                "chol": chol,
                "sod": sod,
                "carb": carb,
                "fib": fib,
                "sug": sug,
                "addSug": add_sug,
                "prot": prot,
            }
        )

    rows = [
        {
            **r,
            "pctKcal": js_div(r["kcal"], totals["kcal"]) * 100 if (r["active"] and totals["kcal"] > 0) else 0,
        }
        for r in raw_rows
    ]

    if view_mode == "serving":
        divisor = servings
    elif view_mode == "100g":
        divisor = totals["netG"] / 100 if totals["netG"] > 0 else 1
    else:
        divisor = 1

    if view_mode == "100g":
        weight_g = 100 if totals["netG"] > 0 else 0
    else:
        weight_g = js_div(totals["netG"], divisor)

    display = {
        "weightG": weight_g,
        "kcal": js_div(totals["kcal"], divisor),
        "fat": js_div(totals["fat"], divisor),
        "sat": js_div(totals["sat"], divisor),
        "chol": js_div(totals["chol"], divisor),
        "sod": js_div(totals["sod"], divisor),
        "carb": js_div(totals["carb"], divisor),
        "fib": js_div(totals["fib"], divisor),
        "sug": js_div(totals["sug"], divisor),
        "addSug": js_div(totals["addSug"], divisor),
        "prot": js_div(totals["prot"], divisor),
    }

    daily_values = {
        "fat": js_round(js_div(display["fat"], DAILY_VALUES["fat"]) * 100),
        "sat": js_round(js_div(display["sat"], DAILY_VALUES["sat"]) * 100),
        "chol": js_round(js_div(display["chol"], DAILY_VALUES["chol"]) * 100),
        "sod": js_round(js_div(display["sod"], DAILY_VALUES["sod"]) * 100),
        "carb": js_round(js_div(display["carb"], DAILY_VALUES["carb"]) * 100),
        "fib": js_round(js_div(display["fib"], DAILY_VALUES["fib"]) * 100),
        "addSug": js_round(js_div(display["addSug"], DAILY_VALUES["addSug"]) * 100),
        "prot": js_round(js_div(display["prot"], DAILY_VALUES["prot"]) * 100),
    }

    fat_kcal = display["fat"] * 9
    carb_kcal = display["carb"] * 4
    prot_kcal = display["prot"] * 4
    macro_sum = fat_kcal + carb_kcal + prot_kcal
    fat_pct = 0
    carb_pct = 0
    prot_pct = 0
    if macro_sum > 0:
        fat_pct = js_round(js_div(fat_kcal, macro_sum) * 100)
        carb_pct = js_round(js_div(carb_kcal, macro_sum) * 100)
        prot_pct = js_max(0, 100 - fat_pct - carb_pct)
    macro_calories = {
        "fatKcal": fat_kcal,
        "carbKcal": carb_kcal,
        "protKcal": prot_kcal,
        "fatPct": fat_pct,
        "carbPct": carb_pct,
        "protPct": prot_pct,
    }

    warnings: list[str] = []
    if has_alcohol:
        warnings.append(
            "Alcohol-containing ingredients (spirits, liqueurs, or extracts) are counted before any evaporation or bake-off, so total calories may overstate the baked product."
        )

    return {
        "viewMode": view_mode,
        "multiplier": multiplier,
        "servings": servings,
        "includeFinish": include_finish,
        "includeOptional": include_optional,
        "totals": totals,
        "display": display,
        "dailyValues": daily_values,
        "macroCalories": macro_calories,
        "hasAlcohol": has_alcohol,
        "warnings": warnings,
        "rows": rows,
    }


def nutrition_summary_text(name: str, unit: str, result: dict[str, Any]) -> str:
    """Plain-text nutrition summary for clipboard or CLI output."""
    r = result
    d = r["display"]
    if r["viewMode"] == "batch":
        label = "Whole batch (" + js_num_str(js_round(r["totals"]["netG"])) + " g net)"
    elif r["viewMode"] == "100g":
        label = "Per 100 g"
    else:
        label = (
            "Per " + js_str(unit) + " (" + js_num_str(r["servings"]) + " servings, ~" +
            js_num_str(js_round(d["weightG"])) + " g each)"
        )
    lines = [
        js_str(name) + " \u2014 Nutrition Estimate (" + label + ")",
        "Calories: " + js_num_str(js_round(d["kcal"])) + " kcal | Total Fat: " + js_to_fixed(d["fat"], 1) +
        " g (Sat: " + js_to_fixed(d["sat"], 1) + " g) | Cholesterol: " + js_num_str(js_round(d["chol"])) + " mg",
        "Sodium: " + js_num_str(js_round(d["sod"])) + " mg | Total Carbs: " + js_to_fixed(d["carb"], 1) +
        " g (Fiber: " + js_to_fixed(d["fib"], 1) + " g, Total Sugars: " + js_to_fixed(d["sug"], 1) +
        " g, Added Sugars: " + js_to_fixed(d["addSug"], 1) + " g) | Protein: " + js_to_fixed(d["prot"], 1) + " g",
        "(Whole batch: " + js_num_str(js_round(r["totals"]["kcal"])) + " kcal, " +
        js_num_str(js_round(r["totals"]["netG"])) + " g net mass)",
    ]
    return "\n".join(lines)
