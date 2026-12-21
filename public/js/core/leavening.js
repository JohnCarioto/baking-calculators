// Leavening estimator: how much baking soda and baking powder a dry mix needs.
//
// Method:
//   1. Soda: add up the acid in the recipe, expressed as grams of baking soda it can neutralize,
//      and use exactly that much soda (plus any extra you ask for).
//   2. Powder: pick a rise level (grams of baking-powder-equivalent gas per 100 g flour), credit
//      the gas the neutralized soda already makes, and fill the rest with baking powder.
//
// Every constant below is an assumption with its source, so you can change it.
// reference/leavening.py holds the same numbers; a test keeps the two in step.

import { GRAMS_PER_TSP } from "./spoon.js";

export const SODA_G_PER_TSP = GRAMS_PER_TSP.soda; // 4.8 g by Arm & Hammer's label; 4.6 g used here
export const POWDER_G_PER_TSP = GRAMS_PER_TSP.powder; // King Arthur weight chart

/**
 * 1 g of soda fully reacted with acid releases 0.52 g CO2 (Bakerpedia). Double-acting powder
 * releases about 0.14 g CO2 per g (Clabber Girl spec: "typically more than 14.5%").
 * 0.52 / 0.14 = 3.7 g of powder per g of reacted soda.
 */
export const POWDER_G_PER_G_SODA_GAS = 3.7;

export const MOLASSES_NV = 0.7; // 1/2 tsp soda per cup (337 g) molasses; range 0.5-1.4

/** Grams of baking soda neutralized by 100 g of each ingredient. */
export const ACID_NV = {
  "buttermilk": 0.95,
  "plain yogurt": 0.95,
  "sour cream": 1.0,
  "honey": 0.35,
  "molasses": MOLASSES_NV,
  "light brown sugar": 0.035 * MOLASSES_NV, // ~3.5% molasses
  "dark brown sugar": 0.065 * MOLASSES_NV, // ~6.5% molasses
  "natural cocoa": 2.5,
  "dutch cocoa": 0.0,
  "cream of tartar": 45.0,
  "lemon juice": 6.2,
  "vinegar (5%)": 7.0,
};

/** Self-rising flour carries its own powder: King Arthur's 1 1/2 tsp (6 g) per 120 g cup, about 4.8 g per 100 g of the finished flour. */
export const SELF_RISING_POWDER_PER_100G = 4.8;

/** Rise levels: g baking-powder-equivalent gas per 100 g flour. */
export const RISE_LEVELS = { cookie: 2.0, cake: 3.2, biscuit: 5.0 };

/** Display data for the acid inputs: [key, label, measuring hint]. */
export const ACID_ROWS = [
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
];

export const ACID_LABELS = {
  ...Object.fromEntries(ACID_ROWS.map(([k, label]) => [k, label])),
  "natural cocoa": "Natural cocoa",
  "dutch cocoa": "Dutch-process cocoa",
};

/** Why each value is what it is (shown in the assumptions table). */
export const ACID_BASIS = {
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
};

export const EXAMPLES = [
  { name: "Chocolate cake, natural cocoa", flour: 219, cocoa: 60, cocoaType: "natural cocoa", acids: {}, rise: 3.2, pub: [6.9, 6.0] },
  { name: "Buttermilk biscuits", flour: 250, acids: { "buttermilk": 180 }, rise: 5.0, pub: [2.3, 8.0] },
  { name: "Snickerdoodles", flour: 330, acids: { "cream of tartar": 6 }, rise: 2.0, pub: [4.6, 0] },
  { name: "Irish soda bread", flour: 538, acids: { "buttermilk": 368, "cream of tartar": 4.5 }, rise: 3.2, pub: [6.9, 0] },
  { name: "Dutch cocoa cookies", flour: 250, cocoa: 65, cocoaType: "dutch cocoa", acids: { "dark brown sugar": 200 }, rise: 2.0, pub: [1.5, 4.0] },
];

/** Grams of soda the recipe's acids can neutralize. acids maps an ACID_NV key to grams. */
export function acidSodaDemand(acids) {
  let sum = 0;
  for (const [name, grams] of Object.entries(acids)) {
    if (!Object.hasOwn(ACID_NV, name)) throw new RangeError("Unknown acid ingredient: " + name);
    sum += (grams * ACID_NV[name]) / 100;
  }
  return sum;
}

/**
 * Soda to neutralize the acids, powder for the remaining lift.
 * rise is a RISE_LEVELS name or a number (g powder-equivalent per 100 g flour).
 *
 *   soda   = acid demand + extra soda (extra is for browning and spread only)
 *   target = rise level x flour / 100            (g powder-equivalent)
 *   powder = target - 3.7 x acid demand - powder already in self-rising flour
 */
export function leaveningPlan(flourG, acids, rise = "cake", selfRisingG = 0, extraSodaG = 0) {
  const total = flourG + selfRisingG;
  const demand = acidSodaDemand(acids);
  const level = typeof rise === "string" ? RISE_LEVELS[rise] : rise;
  if (!Number.isFinite(level)) throw new RangeError("Unknown rise level: " + rise);
  const target = (level * total) / 100;
  const sodaGas = demand * POWDER_G_PER_G_SODA_GAS;
  const builtIn = (selfRisingG * SELF_RISING_POWDER_PER_100G) / 100;
  const powder = Math.max(0, target - sodaGas - builtIn);
  const soda = demand + extraSodaG;
  return {
    soda_g: soda,
    soda_tsp: soda / SODA_G_PER_TSP,
    powder_g: powder,
    powder_tsp: powder / POWDER_G_PER_TSP,
    acid_demand_g: demand,
    target_powder_equiv_g: target,
    gas_from_soda_powder_equiv_g: sodaGas,
    built_in_powder_g: builtIn,
    over_target_g: Math.max(0, sodaGas + builtIn - target),
  };
}

/**
 * How a published recipe's soda compares with its acids.
 *
 *   leftover soda = soda used - acid demand  (positive: unreacted, more browning, soapy if large;
 *   negative: acid left over, tangier and paler).
 * Leftover soda's own oven gas (it breaks down with heat) is not counted.
 * lift is null when there is no flour to measure it against.
 */
export function checkPublished(flourG, acids, sodaG, powderG = 0) {
  const demand = acidSodaDemand(acids);
  const gas = Math.min(sodaG, demand) * POWDER_G_PER_G_SODA_GAS + powderG;
  return {
    acid_demand_g: demand,
    leftover_soda_g: sodaG - demand,
    lift_powder_equiv_per_100g_flour: flourG > 0 ? (100 * gas) / flourG : null,
  };
}

/** Typical soda range, in g per 100 g flour, for a given rise level. */
export function typicalSodaRange(level) {
  return level <= 2.5 ? [0.4, 0.6, "for cookies"] : level >= 4.5 ? [1.2, 2.0, "for biscuits and pancakes"] : [0.5, 1.0, "for cakes"];
}

/**
 * Everything the page shows, from raw form values.
 * @param {object} f
 * @param {number} f.flourG
 * @param {string} f.flourType "ap" | "bread" | "cake" | "ww" | "sr" (only self-rising changes the math)
 * @param {number} f.cocoaG, f.cocoaType "natural cocoa" | "dutch cocoa"
 * @param {Record<string, number>} f.acidsG grams per ACID_NV key (zeros are ignored)
 * @param {number} f.riseLevel g powder-equivalent gas per 100 g flour
 * @param {number} f.extraPer100 extra soda, g per 100 g flour
 * @param {number} f.pubSodaG, f.pubPowderG a published recipe to check (0 when blank)
 */
export function analyzeMix(f) {
  const selfRising = f.flourType === "sr" ? f.flourG : 0;
  const flour = f.flourType === "sr" ? 0 : f.flourG;
  const total = flour + selfRising;
  const acids = {};
  for (const [k, v] of Object.entries(f.acidsG || {})) if (v > 0) acids[k] = v;
  if (f.cocoaG > 0) acids[f.cocoaType] = (acids[f.cocoaType] || 0) + f.cocoaG;

  const plan = leaveningPlan(flour, acids, f.riseLevel, selfRising, (f.extraPer100 * total) / 100);
  const warnings = [];
  if (!total) warnings.push("Enter the flour weight to size the rise.");
  if (plan.over_target_g > 0.05) {
    const sodaForTarget = Math.max(0, (plan.target_powder_equiv_g - plan.built_in_powder_g) / POWDER_G_PER_G_SODA_GAS);
    if (plan.built_in_powder_g > 0) warnings.push("The acids and the self-rising flour's built-in powder already give " + plan.over_target_g.toFixed(1) + " g of powder's worth more lift than your target, so no added powder is needed.");
    else warnings.push("The acids alone give " + plan.over_target_g.toFixed(1) + " g of powder's worth more lift than your target. Fully neutralizing is still the balanced choice; for less rise, use " + sodaForTarget.toFixed(1) + " g soda and accept a tangier, paler result.");
  }
  if (total && f.riseLevel !== RISE_LEVELS.biscuit && f.flourType !== "sr" && (100 * (plan.powder_g + plan.built_in_powder_g)) / total > 4.5) {
    warnings.push("Baking powder is above 4.5% of the flour, a common ceiling for rich batters, where cakes can rise and then fall.");
  }
  if (acids["natural cocoa"] > 0 && (acids["natural cocoa"] * ACID_NV["natural cocoa"]) / 100 > 0.5 * plan.acid_demand_g) {
    warnings.push("Most of the acid here is natural cocoa, the least certain value (it could be 20% lower or 30% higher).");
  }

  const sodaPer100 = total ? (100 * plan.soda_g) / total : 0;
  const powderPer100 = total ? (100 * (plan.powder_g + plan.built_in_powder_g)) / total : 0;
  let published = null;
  if (f.pubSodaG > 0 || f.pubPowderG > 0) {
    published = checkPublished(total, acids, f.pubSodaG, f.pubPowderG + plan.built_in_powder_g);
    published.unreactedPctOfSoda = f.pubSodaG > 0 ? Math.round((100 * published.leftover_soda_g) / f.pubSodaG) : 0;
  }
  return { total, acids, plan, warnings, sodaPer100, powderPer100, sodaRange: typicalSodaRange(f.riseLevel), published };
}
