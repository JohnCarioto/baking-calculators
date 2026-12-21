"""Reference implementation of the leavening estimator (same numbers as public/js/core/leavening.js).

The JavaScript version is what the web page runs. This file exists so the maths can be read,
run and checked independently: tests/leavening-parity.test.mjs runs both and compares them.

Method in two lines:
  1. Soda: add up the acid in the recipe, expressed as grams of baking soda it can
     neutralize, and use exactly that much soda (plus any extra you ask for).
  2. Powder: pick a rise level (grams of baking-powder-equivalent gas per 100 g
     flour), credit the gas the neutralized soda already makes, and fill the rest
     with baking powder.

Every number below is an assumption with its source, so you can change it.
"""

import json
import sys

# --- Spoon weights (g per level teaspoon) -----------------------------------
SODA_G_PER_TSP = 4.6    # Arm & Hammer's label (1/8 tsp = 0.6 g) gives 4.8
POWDER_G_PER_TSP = 4.0  # King Arthur weight chart

# --- Gas strength ------------------------------------------------------------
# 1 g baking soda, fully reacted with acid, releases 0.52 g CO2 (Bakerpedia,
# chemical leavening table). Double-acting powder releases about 0.14 g CO2
# per g (Clabber Girl spec: "typically more than 14.5%"). Ratio 0.52 / 0.14:
POWDER_G_PER_G_SODA_GAS = 3.7

# --- Acid content: grams of baking soda neutralized by 100 g of ingredient --
MOLASSES_NV = 0.7  # 1/2 tsp soda per cup (337 g) molasses (Bakerpedia); range 0.5-1.4
ACID_NV = {
    "buttermilk": 0.95,        # 1/2 tsp soda per cup (245 g) (Kitchen Savvy, The Bake School)
    "plain yogurt": 0.95,      # same rule as buttermilk (The Bake School)
    "sour cream": 1.0,         # 1/2 tsp soda per cup (230 g) (The Bake School)
    "honey": 0.35,             # 1/12 to 1/2 tsp per cup (340 g) (Lowe, Experimental Cookery)
    "molasses": MOLASSES_NV,
    "light brown sugar": 0.035 * MOLASSES_NV,  # ~3.5% molasses (store-bought, US)
    "dark brown sugar": 0.065 * MOLASSES_NV,   # ~6.5% molasses (store-bought, US)
    "natural cocoa": 2.5,      # Joy of Baking swap implies 3.2; NaOH study implies ~2
    "dutch cocoa": 0.0,        # already alkalized to pH 7-8
    "cream of tartar": 45.0,   # neutralizing value 45 (Bakerpedia); stoichiometry gives 44.6
    "lemon juice": 6.2,        # 4.7% citric acid (Penniston 2008) x 1.31 (citric, 3 H+)
    "vinegar (5%)": 7.0,       # 5% acetic acid x 1.40 (acetic, 1 H+)
}

# Self-rising flour carries its own powder: King Arthur's 1 1/2 tsp (6 g) per 120 g cup,
# about 4.8 g powder per 100 g of the finished self-rising flour.
SELF_RISING_POWDER_PER_100G = 4.8

# --- Rise levels: g baking-powder-equivalent per 100 g flour ----------------
RISE_LEVELS = {
    "cookie": 2.0,   # soda 0.4-0.6% of flour x 3.7 (Open Text BC, Baking Ingredients)
    "cake": 3.2,     # 1 tsp powder per cup (125 g) flour (The Bake School: 1/4 tsp soda per cup)
    "biscuit": 5.0,  # biscuits / pancakes: soda 1.2-2.0% x 3.7, ~1 Tbsp powder per 2 cups flour
}


def acid_soda_demand(acids_g):
    """Grams of baking soda the recipe's acids can neutralize.

    demand = sum over ingredients of (grams of ingredient x NV / 100),
    where NV is grams of soda neutralized by 100 g of that ingredient.
    """
    return sum(grams * ACID_NV[name] / 100 for name, grams in acids_g.items())


def leavening_plan(flour_g, acids_g, rise="cake", self_rising_g=0.0, extra_soda_g=0.0):
    """Soda to neutralize the acids, powder for the remaining lift.

    rise is a RISE_LEVELS name or a number (g powder-equivalent per 100 g flour).

    soda   = acid demand + extra soda (extra is for browning and spread only)
    target = rise level x flour / 100            (g powder-equivalent)
    powder = target - 3.7 x acid demand - powder already in self-rising flour
    """
    total_flour = flour_g + self_rising_g
    demand = acid_soda_demand(acids_g)
    level = RISE_LEVELS[rise] if isinstance(rise, str) else rise
    target = level * total_flour / 100
    soda_gas = demand * POWDER_G_PER_G_SODA_GAS
    built_in_powder = self_rising_g * SELF_RISING_POWDER_PER_100G / 100
    powder = max(0.0, target - soda_gas - built_in_powder)
    soda = demand + extra_soda_g
    return {
        "soda_g": soda,
        "soda_tsp": soda / SODA_G_PER_TSP,
        "powder_g": powder,
        "powder_tsp": powder / POWDER_G_PER_TSP,
        "acid_demand_g": demand,
        "target_powder_equiv_g": target,
        "gas_from_soda_powder_equiv_g": soda_gas,
        "built_in_powder_g": built_in_powder,
        "over_target_g": max(0.0, soda_gas + built_in_powder - target),
    }


def check_published(flour_g, acids_g, soda_g, powder_g=0.0):
    """How a published recipe's soda compares with its acids.

    leftover soda = soda used - acid demand  (positive: unreacted, more browning,
    soapy if large; negative: acid left over, tangier and paler).
    Leftover soda's own oven gas (it breaks down with heat) is not counted.
    """
    demand = acid_soda_demand(acids_g)
    gas = min(soda_g, demand) * POWDER_G_PER_G_SODA_GAS + powder_g
    return {
        "acid_demand_g": demand,
        "leftover_soda_g": soda_g - demand,
        "lift_powder_equiv_per_100g_flour": 100 * gas / flour_g if flour_g > 0 else None,
    }


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--json":
        # Read a list of cases from stdin, print one result per case (used by the parity test).
        cases = json.load(sys.stdin)
        out = []
        for c in cases:
            plan = leavening_plan(c["flour"], c["acids"], c["rise"], c.get("selfRising", 0), c.get("extraSoda", 0))
            chk = check_published(c["flour"] + c.get("selfRising", 0), c["acids"], c.get("pubSoda", 0), c.get("pubPowder", 0))
            out.append({"plan": plan, "check": chk})
        json.dump(out, sys.stdout)
    else:
        plan = leavening_plan(250, {"buttermilk": 245, "natural cocoa": 40}, rise="cake")
        for key, value in plan.items():
            print(f"{key:30s} {value:6.2f}")
