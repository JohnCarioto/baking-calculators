// Baking nutrition calculator: per-100 g ingredient table, formula totals, FDA-style %DV and
// macro calorie splits.
//
// Data provenance:
//   Values in INGREDIENTS are per-100 g approximations in the style of USDA FoodData Central
//   (SR Legacy / Foundation), rounded for practical kitchen estimation. They are NOT a substitute
//   for laboratory analysis or regulatory nutrition labeling.
//
// Alcohol bake-off caveat:
//   Alcohol calories in spirits, liqueurs, and alcohol-based extracts (e.g., vanilla extract,
//   almond extract, dark rum) are counted at full pre-bake energy (~7 kcal/g ethanol) before any
//   evaporation or bake-off, so totals overstate the calories of the finished baked product.
//
// Data consistency adjustments from raw USDA per-100 g figures:
//   - whole_milk: sugars 5.1 -> 4.8 (clamped to carb 4.8). USDA carbohydrate-by-difference and
//     separately analyzed lactose can disagree by rounding; clamping sugars to total carbohydrate
//     keeps the nutrition label self-consistent.
//   - heavy_cream: sugars 2.9 -> 2.8 (clamped to carb 2.8; same carbohydrate-by-difference vs.
//     analyzed lactose rounding discrepancy).
//   - mango_fresh: sugars 13.7 -> 13.4 (clamped to carb - fib = 15.0 - 1.6 = 13.4 so that
//     fiber + sugars <= total carbohydrate; same USDA analytical vs. by-difference rounding).
//   - instant_yeast: added generic USDA SR Legacy active dry baker's yeast entry so every
//     ingredient in EXAMPLE_FORMULAS from scaler.js maps cleanly.

import { BROWNED_BUTTER_LOSS, EXAMPLE_FORMULAS, netDoughMass } from "./scaler.js";
import { toNumber } from "./util.js";

/**
 * Fraction of pre-browned butter mass lost as steam (~15.3% = 17% water * 90% evaporated).
 * Deducted from NET batch/serving weight only; calories and lipids are unchanged because water
 * contributes 0 kcal.
 */
export const BROWNED_BUTTER_EVAP_FRAC = BROWNED_BUTTER_LOSS;

/** FDA-style Daily Values (based on a 2,000 kcal/day reference diet). */
export const DAILY_VALUES = {
  fat: 78,
  sat: 20,
  chol: 300,
  sod: 2300,
  carb: 275,
  fib: 28,
  addSug: 50,
  prot: 50,
};

export const VIEW_MODES = ["serving", "batch", "100g"];
export const NUTRITION_TAGS = ["", "bb", "browned_butter", "finish", "optional"];

/** Ingredient keys that contain alcohol (counted pre-bake before evaporation). */
export const ALCOHOL_INGREDIENT_KEYS = [
  "vanilla_extract",
  "almond_extract",
  "dark_rum",
  "irish_cream_red",
  "stout_reduced",
];

/**
 * Ingredients intentionally exempt from the general 4/4/9/2 Atwater check
 * |kcal - (4*prot + 4*(carb - fib) + 9*fat + 2*fib)| <= max(25, 0.15*kcal).
 */
export const ATWATER_EXEMPTIONS = [
  { key: "vanilla_extract", reason: "Alcohol-based extract (~35% ABV ethanol adds ~7 kcal/g not in fat/carb/protein)." },
  { key: "almond_extract", reason: "Alcohol-based extract (~32% ABV ethanol adds ~7 kcal/g not in fat/carb/protein)." },
  { key: "dark_rum", reason: "Distilled spirit (40% ABV ethanol provides ~7 kcal/g with 0 g macronutrients)." },
  { key: "dutch_cocoa", reason: "USDA uses cocoa-specific Atwater factors reflecting lower digestibility of cocoa solids." },
  { key: "black_cocoa", reason: "Alkalized cocoa powder uses cocoa-specific Atwater factors with lower digestibility." },
  { key: "baking_powder", reason: "USDA carbohydrate-by-difference includes inorganic leavening salts alongside cornstarch." },
  { key: "cloves", reason: "USDA spice-specific Atwater factors; high insoluble fiber, essential oils and tannins." },
  { key: "allspice", reason: "USDA spice-specific Atwater factors; high insoluble fiber and non-caloric aromatics." },
];

function entry(name, kcal, fat, sat, chol, sod, carb, fib, sug, addSug, prot, category) {
  return { name, kcal, fat, sat, chol, sod, carb, fib, sug, addSug, prot, category };
}

/** Per-100 g reference nutrition table (99 generic baking ingredients). */
export const INGREDIENTS = {
  ap_flour: entry("All-Purpose Flour", 364, 1.0, 0.2, 0, 2, 76.3, 2.7, 0.3, 0, 10.3, "Flours & Starches"),
  bread_flour: entry("Bread Flour (12\u201314% protein)", 361, 1.7, 0.2, 0, 2, 72.5, 2.4, 0.3, 0, 12.0, "Flours & Starches"),
  whole_wheat_flour: entry("Whole-Wheat / Spelt Flour", 340, 2.5, 0.4, 0, 2, 72.0, 10.7, 0.4, 0, 13.2, "Flours & Starches"),
  graham_flour: entry("Whole-Wheat Graham Flour", 340, 2.5, 0.4, 0, 2, 72.0, 10.7, 0.4, 0, 13.2, "Flours & Starches"),
  cake_flour: entry("Cake Flour", 362, 0.9, 0.1, 0, 2, 78.0, 1.7, 0.3, 0, 8.2, "Flours & Starches"),
  oat_flour: entry("Fine Oat Flour", 404, 9.1, 1.6, 0, 19, 65.7, 6.5, 0.8, 0, 14.7, "Flours & Starches"),
  rolled_oats: entry("Old-Fashioned Rolled Oats", 379, 6.5, 1.1, 0, 6, 67.7, 10.1, 1.0, 0, 13.2, "Flours & Starches"),
  quick_oats: entry("Quick-Cooking Oats", 379, 6.5, 1.1, 0, 6, 67.7, 10.1, 1.0, 0, 13.2, "Flours & Starches"),
  almond_flour: entry("Blanched Almond Flour", 571, 50.0, 3.8, 0, 0, 21.4, 10.7, 3.6, 0, 21.4, "Flours & Starches"),
  coconut_flour: entry("Coconut Flour", 400, 13.3, 11.7, 0, 67, 60.0, 33.3, 20.0, 0, 20.0, "Flours & Starches"),
  tapioca_starch: entry("Tapioca Starch (Flour)", 358, 0.0, 0.0, 0, 1, 88.7, 0.9, 3.4, 0, 0.2, "Flours & Starches"),
  white_rice_flour: entry("Superfine White Rice Flour", 366, 1.4, 0.4, 0, 0, 80.1, 2.4, 0.1, 0, 5.9, "Flours & Starches"),
  sweet_rice_flour: entry("Sweet Rice Flour (Mochiko)", 370, 0.6, 0.2, 0, 4, 81.7, 2.8, 0.2, 0, 6.7, "Flours & Starches"),
  cornstarch: entry("Cornstarch", 381, 0.1, 0.0, 0, 9, 91.3, 0.9, 0.0, 0, 0.3, "Flours & Starches"),
  graham_crumbs: entry("Honey Graham Cracker Crumbs", 430, 10.1, 1.6, 0, 587, 77.6, 3.2, 24.5, 24.0, 6.9, "Flours & Starches"),
  malt_powder: entry("Non-Diastatic Malt Powder", 361, 0.6, 0.1, 0, 11, 85.0, 3.0, 14.0, 0, 5.0, "Flours & Starches"),

  butter: entry("Unsalted Butter", 717, 81.1, 51.4, 215, 11, 0.1, 0.0, 0.1, 0, 0.9, "Fats & Oils"),
  shortening: entry("Vegetable Shortening", 884, 100.0, 25.0, 0, 0, 0.0, 0.0, 0.0, 0, 0.0, "Fats & Oils"),
  neutral_oil: entry("Neutral Vegetable / Canola Oil", 884, 100.0, 7.4, 0, 0, 0.0, 0.0, 0.0, 0, 0.0, "Fats & Oils"),
  ghee: entry("Ghee (Clarified Butter)", 876, 99.5, 61.9, 256, 2, 0.0, 0.0, 0.0, 0, 0.3, "Fats & Oils"),
  coconut_oil: entry("Virgin Coconut Oil", 892, 99.1, 82.5, 0, 0, 0.0, 0.0, 0.0, 0, 0.0, "Fats & Oils"),
  beef_tallow: entry("Rendered Beef Tallow", 902, 100.0, 49.8, 109, 0, 0.0, 0.0, 0.0, 0, 0.0, "Fats & Oils"),
  peanut_butter: entry("Creamy Peanut Butter", 598, 51.4, 10.3, 0, 426, 22.3, 5.0, 10.5, 6.0, 22.2, "Fats & Oils"),

  granulated_sugar: entry("Granulated White Sugar", 387, 0.0, 0.0, 0, 1, 100.0, 0.0, 99.8, 99.8, 0.0, "Sugars & Sweeteners"),
  dark_brown_sugar: entry("Dark Brown Sugar (packed)", 380, 0.0, 0.0, 0, 28, 98.1, 0.0, 97.0, 97.0, 0.1, "Sugars & Sweeteners"),
  light_brown_sugar: entry("Light Brown Sugar (packed)", 380, 0.0, 0.0, 0, 28, 98.1, 0.0, 97.0, 97.0, 0.1, "Sugars & Sweeteners"),
  muscovado_sugar: entry("Light Brown Muscovado Sugar", 380, 0.0, 0.0, 0, 30, 97.5, 0.0, 96.0, 96.0, 0.1, "Sugars & Sweeteners"),
  confectioners_sugar: entry("Confectioners' (Powdered) Sugar", 389, 0.0, 0.0, 0, 2, 99.8, 0.0, 97.8, 97.8, 0.0, "Sugars & Sweeteners"),
  turbinado_sugar: entry("Coarse Turbinado Sugar", 399, 0.0, 0.0, 0, 1, 99.7, 0.0, 99.2, 99.2, 0.0, "Sugars & Sweeteners"),
  coconut_sugar: entry("Coconut Palm Sugar", 375, 0.0, 0.0, 0, 125, 93.8, 0.0, 75.0, 75.0, 0.0, "Sugars & Sweeteners"),
  molasses: entry("Unsulfured Dark Molasses", 290, 0.1, 0.0, 0, 37, 74.7, 0.0, 74.7, 74.7, 0.0, "Sugars & Sweeteners"),
  honey: entry("Pure Wildflower Honey", 304, 0.0, 0.0, 0, 4, 82.4, 0.2, 82.1, 82.1, 0.3, "Sugars & Sweeteners"),
  maple_syrup: entry("Pure Maple Syrup", 260, 0.1, 0.0, 0, 12, 67.0, 0.0, 60.5, 60.5, 0.0, "Sugars & Sweeteners"),
  soft_caramels: entry("Soft Caramels", 382, 8.1, 6.6, 7, 245, 77.0, 1.2, 66.4, 62.0, 4.6, "Sugars & Sweeteners"),
  gelatin_mix: entry("Sweetened Gelatin Dessert Mix", 381, 0.0, 0.0, 0, 353, 89.0, 0.0, 86.0, 86.0, 8.2, "Sugars & Sweeteners"),

  eggs: entry("Large Eggs (whole, shelled)", 143, 9.5, 3.1, 372, 142, 0.7, 0.0, 0.4, 0, 12.6, "Dairy & Eggs"),
  egg_yolk: entry("Egg Yolk", 322, 26.5, 9.6, 1085, 48, 3.6, 0.0, 0.6, 0, 15.9, "Dairy & Eggs"),
  egg_plus_yolk: entry("Whole Eggs + Extra Yolk (blend)", 188, 13.8, 4.7, 550, 118, 1.4, 0.0, 0.4, 0, 13.4, "Dairy & Eggs"),
  whole_milk: entry("Whole Milk", 61, 3.3, 1.9, 10, 43, 4.8, 0.0, 4.8, 0, 3.2, "Dairy & Eggs"),
  buttermilk: entry("Cultured Full-Fat Buttermilk", 62, 3.3, 2.0, 11, 105, 4.9, 0.0, 4.8, 0, 3.3, "Dairy & Eggs"),
  heavy_cream: entry("Heavy Whipping Cream (~36% fat)", 340, 36.1, 23.0, 114, 27, 2.8, 0.0, 2.8, 0, 2.8, "Dairy & Eggs"),
  sour_cream: entry("Full-Fat Sour Cream", 198, 19.4, 10.1, 59, 31, 4.6, 0.0, 3.4, 0, 2.4, "Dairy & Eggs"),
  greek_yogurt: entry("Plain Whole-Milk Greek Yogurt", 97, 5.0, 2.4, 13, 35, 4.0, 0.0, 4.0, 0, 9.0, "Dairy & Eggs"),
  dry_milk_powder: entry("Non-Fat Dry Milk Powder", 362, 0.8, 0.5, 20, 535, 52.0, 0.0, 52.0, 0, 36.2, "Dairy & Eggs"),
  gruyere: entry("Aged Gruy\u00e8re Cheese", 413, 32.3, 18.9, 110, 714, 0.4, 0.0, 0.4, 0, 29.8, "Dairy & Eggs"),
  hard_cheese: entry("Aged Hard Cheese (Parmesan / Cotija)", 392, 25.8, 16.4, 68, 1529, 3.2, 0.0, 0.9, 0, 35.8, "Dairy & Eggs"),
  almond_milk: entry("Unsweetened Almond Milk", 15, 1.1, 0.1, 0, 67, 0.6, 0.2, 0.0, 0, 0.6, "Dairy & Eggs"),
  coconut_yogurt: entry("Plain Coconut Yogurt", 85, 5.5, 4.8, 0, 25, 8.0, 1.5, 2.0, 0, 1.2, "Dairy & Eggs"),
  coconut_cream: entry("Full-Fat Canned Coconut Cream", 330, 34.7, 30.8, 0, 4, 6.7, 2.2, 3.3, 0, 3.6, "Dairy & Eggs"),

  dutch_cocoa: entry("Dutch-Process Cocoa Powder", 228, 13.7, 8.1, 0, 21, 57.9, 33.2, 1.8, 0, 19.6, "Chocolate & Cocoa"),
  black_cocoa: entry("Black Cocoa Powder", 200, 11.0, 6.5, 0, 50, 55.0, 33.0, 0.0, 0, 20.0, "Chocolate & Cocoa"),
  dark_choc_60: entry("60% Dark Chocolate (chips/chunks)", 546, 31.3, 18.5, 8, 24, 61.2, 7.0, 48.0, 48.0, 4.9, "Chocolate & Cocoa"),
  dark_choc_70: entry("70% Dark Chocolate", 598, 42.6, 24.5, 3, 20, 45.9, 10.9, 24.0, 24.0, 7.8, "Chocolate & Cocoa"),
  semi_sweet_choc: entry("Semi-Sweet Chocolate Chips", 500, 28.6, 17.9, 0, 0, 64.3, 7.1, 53.6, 53.6, 4.2, "Chocolate & Cocoa"),
  milk_choc: entry("Milk Chocolate Bar (40\u201345%)", 535, 29.7, 18.5, 23, 79, 59.4, 3.4, 51.5, 44.0, 7.7, "Chocolate & Cocoa"),
  white_choc: entry("White Chocolate (high cocoa butter)", 539, 32.1, 19.4, 21, 90, 59.2, 0.2, 59.0, 50.0, 5.9, "Chocolate & Cocoa"),

  marshmallows_dehyd: entry("Dehydrated Marshmallow Bits", 380, 0.0, 0.0, 0, 80, 92.0, 0.0, 76.0, 76.0, 2.0, "Inclusions & Fruit"),
  marshmallows_mini: entry("Mini Marshmallows", 318, 0.2, 0.1, 0, 80, 81.3, 0.1, 57.6, 57.6, 1.8, "Inclusions & Fruit"),
  pretzels_buttered: entry("Buttered Toasted Pretzels", 442, 17.0, 9.6, 39, 1020, 65.5, 2.3, 1.8, 0, 8.3, "Inclusions & Fruit"),
  peanuts_salted: entry("Roasted Salted Peanuts", 587, 49.7, 7.7, 0, 410, 21.3, 8.4, 4.9, 0, 24.4, "Inclusions & Fruit"),
  pecans_walnuts: entry("Toasted Pecans / Walnuts", 672, 68.6, 6.2, 0, 1, 13.8, 8.2, 3.3, 0, 12.2, "Inclusions & Fruit"),
  pistachios: entry("Roasted Unsalted Pistachios", 569, 45.8, 5.6, 0, 6, 27.7, 10.3, 7.7, 0, 21.0, "Inclusions & Fruit"),
  coconut_unsweet: entry("Toasted Unsweetened Coconut", 660, 64.5, 57.2, 0, 37, 23.7, 16.3, 7.4, 0, 6.9, "Inclusions & Fruit"),
  dried_cherries: entry("Dried Tart Cherries / Cranberries", 308, 1.1, 0.1, 0, 5, 82.8, 5.3, 72.6, 36.0, 0.2, "Inclusions & Fruit"),
  dried_berries_unsweet: entry("Freeze-Dried Tart Berries (unsweetened)", 340, 1.5, 0.1, 0, 10, 85.0, 15.0, 30.0, 0, 3.0, "Inclusions & Fruit"),
  banana_raw: entry("Mashed Ripe Bananas", 89, 0.3, 0.1, 0, 1, 22.8, 2.6, 12.2, 0, 1.1, "Inclusions & Fruit"),
  banana_reduced: entry("Reduced Banana Pur\u00e9e (~25% water removed)", 119, 0.4, 0.1, 0, 1, 30.4, 3.5, 16.3, 0, 1.5, "Inclusions & Fruit"),
  mango_fresh: entry("Fresh Diced Mango", 60, 0.4, 0.1, 0, 1, 15.0, 1.6, 13.4, 0, 0.8, "Inclusions & Fruit"),
  mango_powder: entry("Freeze-Dried Mango Powder", 350, 2.0, 0.5, 0, 5, 88.0, 9.0, 75.0, 0, 4.5, "Inclusions & Fruit"),
  apples_shredded: entry("Shredded Tart Apples (peeled)", 48, 0.1, 0.0, 0, 0, 12.8, 1.3, 10.1, 0, 0.3, "Inclusions & Fruit"),
  apples_sauteed: entry("Saut\u00e9ed Apples (with butter, reduced)", 150, 9.2, 5.8, 24, 2, 17.5, 1.8, 13.5, 0, 0.5, "Inclusions & Fruit"),
  chia_seeds: entry("Whole Black Chia Seeds", 486, 30.7, 3.3, 0, 16, 42.1, 34.4, 0.0, 0, 16.5, "Inclusions & Fruit"),
  sesame_seeds: entry("Toasted White Sesame Seeds", 573, 49.7, 7.0, 0, 11, 23.4, 11.8, 0.3, 0, 17.7, "Inclusions & Fruit"),
  pepitas: entry("Toasted Pepitas (Pumpkin Seeds)", 574, 49.0, 8.5, 0, 18, 14.7, 6.5, 1.3, 0, 29.8, "Inclusions & Fruit"),
  hemp_hearts: entry("Shelled Hemp Hearts", 553, 48.8, 4.6, 0, 5, 8.7, 4.0, 1.5, 0, 31.6, "Inclusions & Fruit"),
  beef_jerky_dry: entry("Dried Lean Beef Jerky", 410, 8.0, 3.2, 110, 180, 0.0, 0.0, 0.0, 0, 82.0, "Inclusions & Fruit"),

  water: entry("Water", 0, 0.0, 0.0, 0, 0, 0.0, 0.0, 0.0, 0, 0.0, "Liquids & Aromatics"),
  coffee: entry("Brewed Dark-Roast Coffee", 1, 0.0, 0.0, 0, 2, 0.0, 0.0, 0.0, 0, 0.1, "Liquids & Aromatics"),
  stout_reduced: entry("Reduced Imperial Stout Syrup", 260, 0.0, 0.0, 0, 35, 55.0, 0.0, 20.0, 0, 5.0, "Liquids & Aromatics"),
  irish_cream_red: entry("Reduced Irish Cream Liqueur", 420, 24.0, 15.0, 65, 120, 42.0, 0.0, 38.0, 36.0, 5.0, "Liquids & Aromatics"),
  vanilla_extract: entry("Pure Vanilla Extract", 288, 0.1, 0.0, 0, 9, 12.7, 0.0, 12.7, 12.7, 0.1, "Liquids & Aromatics"),
  almond_extract: entry("Pure Almond Extract", 250, 0.0, 0.0, 0, 5, 10.0, 0.0, 0.0, 0, 0.0, "Liquids & Aromatics"),
  dark_rum: entry("Dark Rum (80 proof)", 231, 0.0, 0.0, 0, 1, 0.0, 0.0, 0.0, 0, 0.0, "Liquids & Aromatics"),
  citrus_zest: entry("Fresh Orange / Lemon Zest", 97, 0.2, 0.0, 0, 3, 25.0, 10.6, 0.0, 0, 1.5, "Liquids & Aromatics"),

  baking_soda: entry("Baking Soda", 0, 0.0, 0.0, 0, 27360, 0.0, 0.0, 0.0, 0, 0.0, "Leaveners & Spices"),
  baking_powder: entry("Double-Acting Baking Powder", 53, 0.0, 0.0, 0, 10600, 27.7, 0.2, 0.0, 0, 0.0, "Leaveners & Spices"),
  cream_of_tartar: entry("Cream of Tartar", 258, 0.0, 0.0, 0, 52, 61.5, 0.2, 0.0, 0, 0.0, "Leaveners & Spices"),
  instant_yeast: entry("Instant / Active Dry Yeast", 325, 7.6, 1.0, 0, 51, 41.2, 26.9, 0.0, 0, 40.4, "Leaveners & Spices"),
  sea_salt: entry("Fine / Flaky Sea Salt", 0, 0.0, 0.0, 0, 38758, 0.0, 0.0, 0.0, 0, 0.0, "Leaveners & Spices"),
  cinnamon: entry("Ground Cinnamon", 247, 1.2, 0.3, 0, 10, 80.6, 53.1, 2.2, 0, 4.0, "Leaveners & Spices"),
  ginger: entry("Ground Ginger", 335, 4.2, 2.6, 0, 27, 71.6, 14.1, 3.4, 0, 9.0, "Leaveners & Spices"),
  cloves: entry("Ground Cloves", 274, 13.0, 4.0, 0, 277, 65.5, 33.9, 2.4, 0, 6.0, "Leaveners & Spices"),
  nutmeg: entry("Ground Nutmeg", 525, 36.3, 25.9, 0, 16, 49.3, 20.8, 3.0, 0, 5.8, "Leaveners & Spices"),
  cardamom: entry("Ground Cardamom", 311, 6.7, 0.7, 0, 18, 68.5, 28.0, 0.0, 0, 10.8, "Leaveners & Spices"),
  allspice: entry("Ground Allspice", 263, 8.7, 2.6, 0, 77, 72.1, 21.6, 0.0, 0, 6.1, "Leaveners & Spices"),
  black_pepper: entry("Black Pepper", 251, 3.3, 1.4, 0, 20, 64.0, 25.3, 0.6, 0, 10.4, "Leaveners & Spices"),
  rosemary: entry("Fresh Rosemary (minced)", 131, 5.9, 2.8, 0, 26, 20.7, 14.1, 0.0, 0, 3.3, "Leaveners & Spices"),
  dry_mustard: entry("Dry Mustard Powder", 508, 36.2, 2.0, 0, 13, 28.1, 12.2, 6.8, 0, 26.1, "Leaveners & Spices"),
  espresso_powder: entry("Instant Espresso Powder", 241, 0.5, 0.2, 0, 37, 41.1, 0.0, 0.0, 0, 12.2, "Leaveners & Spices"),
};

/** Maps every ingredient name in scaler.js EXAMPLE_FORMULAS to its INGREDIENTS key. */
export const SCALER_INGREDIENT_MAP = {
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
};

const FORMULA_UNITS = {
  "sandwich-loaf": "slice",
  "creamed-cookies": "cookie",
  "brown-butter-cookies": "cookie",
  "vanilla-pound-cake": "slice",
};

const FORMULA_DEFAULT_SERVINGS = {
  "sandwich-loaf": 16,
};

export function findIngredient(key) {
  if (!Object.hasOwn(INGREDIENTS, key)) {
    throw new RangeError("Unknown ingredient: " + key);
  }
  return INGREDIENTS[key];
}

/**
 * Convert a generic formula object from scaler.js into nutrition items using SCALER_INGREDIENT_MAP.
 * Maps the scaler tag "browned_butter" to "bb".
 */
export function formulaToNutritionItems(formula) {
  if (!formula || !Array.isArray(formula.items)) {
    throw new RangeError("Formula must have an items array");
  }
  return formula.items.map((it) => {
    if (!Object.hasOwn(SCALER_INGREDIENT_MAP, it.name)) {
      throw new RangeError("Unmapped formula ingredient: " + it.name);
    }
    const key = SCALER_INGREDIENT_MAP[it.name];
    const tag = it.tag === "browned_butter" ? "bb" : (it.tag || "");
    return { key, grams: it.grams, tag };
  });
}

/** Built-in generic nutrition examples wired directly to scaler.js EXAMPLE_FORMULAS. */
export const EXAMPLE_NUTRITION_FORMULAS = EXAMPLE_FORMULAS.map((f) => {
  const defaultServings = Object.hasOwn(FORMULA_DEFAULT_SERVINGS, f.id)
    ? FORMULA_DEFAULT_SERVINGS[f.id]
    : Math.max(1, Math.round(netDoughMass(f) / f.unitG));
  return {
    id: f.id,
    name: f.name,
    servings: defaultServings,
    unit: FORMULA_UNITS[f.id] || "serving",
    items: formulaToNutritionItems(f),
  };
});

/**
 * Compute batch totals, per-item breakdown, display-mode values, FDA %DV and macro splits.
 *
 * @param {Array<{key: string, grams: number|string, tag?: string}>} items
 * @param {object} [options]
 * @param {number|string} [options.multiplier=1] batch scale multiplier (> 0)
 * @param {number|string} [options.servings=1] number of servings in the batch (> 0)
 * @param {"serving"|"batch"|"100g"} [options.viewMode="serving"]
 * @param {boolean} [options.includeFinish=true] include items tagged "finish"
 * @param {boolean} [options.includeOptional=false] include items tagged "optional"
 */
export function computeNutrition(items, options = {}) {
  if (!Array.isArray(items)) {
    throw new RangeError("Items must be an array");
  }
  const opts = options || {};
  const multiplier = opts.multiplier === undefined
    ? 1
    : toNumber(opts.multiplier, { min: -1e9, max: 1e9, fallback: NaN });
  const servings = opts.servings === undefined
    ? 1
    : toNumber(opts.servings, { min: -1e9, max: 1e9, fallback: NaN });
  const viewMode = opts.viewMode === undefined ? "serving" : opts.viewMode;
  const includeFinish = opts.includeFinish === undefined ? true : Boolean(opts.includeFinish);
  const includeOptional = opts.includeOptional === undefined ? false : Boolean(opts.includeOptional);

  if (!Number.isFinite(multiplier) || multiplier <= 0) {
    throw new RangeError("Multiplier must be a positive number");
  }
  if (!Number.isFinite(servings) || servings <= 0) {
    throw new RangeError("Servings must be a positive number");
  }
  if (!VIEW_MODES.includes(viewMode)) {
    throw new RangeError("Unknown view mode: " + viewMode);
  }

  const totals = {
    rawG: 0,
    evapLoss: 0,
    netG: 0,
    kcal: 0,
    fat: 0,
    sat: 0,
    chol: 0,
    sod: 0,
    carb: 0,
    fib: 0,
    sug: 0,
    addSug: 0,
    prot: 0,
  };

  let hasAlcohol = false;
  const rawRows = items.map((it) => {
    if (!it || typeof it !== "object") {
      throw new RangeError("Each item must be an object");
    }
    const d = findIngredient(it.key);
    const grams = toNumber(it.grams, { min: -1e9, max: 1e9, fallback: NaN });
    if (!Number.isFinite(grams) || grams < 0) {
      throw new RangeError("Ingredient mass must be a non-negative finite number");
    }
    const tag = it.tag === undefined || it.tag === null ? "" : it.tag;
    if (!NUTRITION_TAGS.includes(tag)) {
      throw new RangeError("Unknown nutrition tag: " + tag);
    }
    const scaledG = grams * multiplier;
    const active = !((tag === "finish" && !includeFinish) || (tag === "optional" && !includeOptional));
    const f = scaledG / 100;
    const kcal = d.kcal * f;
    const fat = d.fat * f;
    const sat = d.sat * f;
    const chol = d.chol * f;
    const sod = d.sod * f;
    const carb = d.carb * f;
    const fib = d.fib * f;
    const sug = d.sug * f;
    const addSug = d.addSug * f;
    const prot = d.prot * f;

    if (active) {
      const evap = (tag === "bb" || tag === "browned_butter") ? scaledG * BROWNED_BUTTER_EVAP_FRAC : 0;
      totals.rawG += scaledG;
      totals.evapLoss += evap;
      totals.netG += scaledG - evap;
      totals.kcal += kcal;
      totals.fat += fat;
      totals.sat += sat;
      totals.chol += chol;
      totals.sod += sod;
      totals.carb += carb;
      totals.fib += fib;
      totals.sug += sug;
      totals.addSug += addSug;
      totals.prot += prot;
      if (scaledG > 0 && ALCOHOL_INGREDIENT_KEYS.includes(it.key)) {
        hasAlcohol = true;
      }
    }

    return {
      key: it.key,
      name: d.name,
      category: d.category,
      tag,
      grams,
      scaledG,
      active,
      kcal,
      fat,
      sat,
      chol,
      sod,
      carb,
      fib,
      sug,
      addSug,
      prot,
    };
  });

  const rows = rawRows.map((r) => ({
    ...r,
    pctKcal: r.active && totals.kcal > 0 ? (r.kcal / totals.kcal) * 100 : 0,
  }));

  const divisor =
    viewMode === "serving"
      ? servings
      : viewMode === "100g"
        ? (totals.netG > 0 ? totals.netG / 100 : 1)
        : 1;

  const weightG =
    viewMode === "100g"
      ? (totals.netG > 0 ? 100 : 0)
      : totals.netG / divisor;

  const display = {
    weightG,
    kcal: totals.kcal / divisor,
    fat: totals.fat / divisor,
    sat: totals.sat / divisor,
    chol: totals.chol / divisor,
    sod: totals.sod / divisor,
    carb: totals.carb / divisor,
    fib: totals.fib / divisor,
    sug: totals.sug / divisor,
    addSug: totals.addSug / divisor,
    prot: totals.prot / divisor,
  };

  const dailyValues = {
    fat: Math.round((display.fat / DAILY_VALUES.fat) * 100),
    sat: Math.round((display.sat / DAILY_VALUES.sat) * 100),
    chol: Math.round((display.chol / DAILY_VALUES.chol) * 100),
    sod: Math.round((display.sod / DAILY_VALUES.sod) * 100),
    carb: Math.round((display.carb / DAILY_VALUES.carb) * 100),
    fib: Math.round((display.fib / DAILY_VALUES.fib) * 100),
    addSug: Math.round((display.addSug / DAILY_VALUES.addSug) * 100),
    prot: Math.round((display.prot / DAILY_VALUES.prot) * 100),
  };

  const fatKcal = display.fat * 9;
  const carbKcal = display.carb * 4;
  const protKcal = display.prot * 4;
  const macroSum = fatKcal + carbKcal + protKcal;
  let fatPct = 0;
  let carbPct = 0;
  let protPct = 0;
  if (macroSum > 0) {
    fatPct = Math.round((fatKcal / macroSum) * 100);
    carbPct = Math.round((carbKcal / macroSum) * 100);
    protPct = Math.max(0, 100 - fatPct - carbPct);
  }
  const macroCalories = { fatKcal, carbKcal, protKcal, fatPct, carbPct, protPct };

  const warnings = [];
  if (hasAlcohol) {
    warnings.push(
      "Alcohol-containing ingredients (spirits, liqueurs, or extracts) are counted before any evaporation or bake-off, so total calories may overstate the baked product."
    );
  }

  return {
    viewMode,
    multiplier,
    servings,
    includeFinish,
    includeOptional,
    totals,
    display,
    dailyValues,
    macroCalories,
    hasAlcohol,
    warnings,
    rows,
  };
}

/** Plain-text nutrition summary for clipboard or CLI output. */
export function nutritionSummaryText(name, unit, result) {
  const r = result;
  const d = r.display;
  const label =
    r.viewMode === "batch"
      ? "Whole batch (" + Math.round(r.totals.netG) + " g net)"
      : r.viewMode === "100g"
        ? "Per 100 g"
        : "Per " + unit + " (" + r.servings + " servings, ~" + Math.round(d.weightG) + " g each)";
  const lines = [
    name + " \u2014 Nutrition Estimate (" + label + ")",
    "Calories: " + Math.round(d.kcal) + " kcal | Total Fat: " + d.fat.toFixed(1) + " g (Sat: " + d.sat.toFixed(1) + " g) | Cholesterol: " + Math.round(d.chol) + " mg",
    "Sodium: " + Math.round(d.sod) + " mg | Total Carbs: " + d.carb.toFixed(1) + " g (Fiber: " + d.fib.toFixed(1) + " g, Total Sugars: " + d.sug.toFixed(1) + " g, Added Sugars: " + d.addSug.toFixed(1) + " g) | Protein: " + d.prot.toFixed(1) + " g",
    "(Whole batch: " + Math.round(r.totals.kcal) + " kcal, " + Math.round(r.totals.netG) + " g net mass)",
  ];
  return lines.join("\n");
}
