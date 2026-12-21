// Desired Dough Temperature (DDT) and ice-water split calculator.
//
// Formulas:
//   Straight dough (3-factor):
//     waterTemp = 3 * DDT - roomTemp - flourTemp - frictionFactor
//   With preferment / levain (4-factor):
//     waterTemp = 4 * DDT - roomTemp - flourTemp - frictionFactor - prefermentTemp
//
//   Ice-water substitution (when 0 degC <= requiredWaterC < tapWaterC):
//     Latent heat of fusion of ice (334 J/g) / specific heat of water (4.184 J/(g*degC))
//     gives an equivalent cooling constant of 79.8 degC.
//     iceFraction = (tapWaterC - requiredWaterC) / (tapWaterC + 79.8)
//     iceG        = waterG * iceFraction
//     tapWaterG   = waterG - iceG

import { round, toNumber } from "./util.js";

/** Latent heat of fusion (334 J/g) divided by water specific heat (4.184 J/g/degC) in degC. */
export const ICE_LATENT_EQUIV_C = 79.8;

/** Warm-water caution threshold in degC (~110 degF). */
export const YEAST_WARM_WARN_C = 43;

/** Very-cold water threshold in degC (~39.2 degF). */
export const COLD_WATER_C = 4;

/** Unit-appropriate sensible defaults (Celsius values converted from Fahrenheit defaults). */
export const DEFAULT_INPUTS = {
  F: { ddt: 76, room: 70, flour: 68, friction: 15, preferment: 72, waterG: 350, tap: 60 },
  C: { ddt: 24.4, room: 21.1, flour: 20.0, friction: 8.3, preferment: 22.2, waterG: 350, tap: 15.6 },
};

export function fToC(f) {
  return ((f - 32) * 5) / 9;
}

export function cToF(c) {
  return (c * 9) / 5 + 32;
}

export function deltaFToC(df) {
  return (df * 5) / 9;
}

export function deltaCToF(dc) {
  return (dc * 9) / 5;
}

function checkUnit(unit) {
  if (unit !== "F" && unit !== "C") {
    throw new RangeError("Unknown temperature unit: " + unit);
  }
}

/**
 * Convert a set of DDT temperature inputs between Fahrenheit and Celsius, preserving waterG.
 * Temperature deltas (friction) convert by the 5/9 or 9/5 scale factor without the 32 offset.
 */
export function convertDdtInputs(inputs, fromUnit, toUnit) {
  checkUnit(fromUnit);
  checkUnit(toUnit);
  const src = inputs || {};
  const defaults = DEFAULT_INPUTS[fromUnit];
  const ddt = toNumber(src.ddt, { min: -200, max: 300, fallback: defaults.ddt });
  const room = toNumber(src.room, { min: -200, max: 300, fallback: defaults.room });
  const flour = toNumber(src.flour, { min: -200, max: 300, fallback: defaults.flour });
  const friction = toNumber(src.friction, { min: 0, max: 200, fallback: defaults.friction });
  const preferment = toNumber(src.preferment, { min: -200, max: 300, fallback: defaults.preferment });
  const waterG = toNumber(src.waterG, { min: 1, max: 1e6, fallback: defaults.waterG });
  const tap = toNumber(src.tap, { min: -200, max: 300, fallback: defaults.tap });

  if (fromUnit === toUnit) {
    return { ddt, room, flour, friction, preferment, waterG, tap };
  }
  const convT = toUnit === "C" ? fToC : cToF;
  const convD = toUnit === "C" ? deltaFToC : deltaCToF;
  return {
    ddt: round(convT(ddt), 1),
    room: round(convT(room), 1),
    flour: round(convT(flour), 1),
    friction: round(convD(friction), 1),
    preferment: round(convT(preferment), 1),
    waterG,
    tap: round(convT(tap), 1),
  };
}

/**
 * Calculate required mix-water temperature and optional ice-water split.
 * Legitimate zero values (e.g. friction = 0, room = 0 degC) are preserved and never replaced by defaults.
 *
 * @param {object} input
 * @param {"F"|"C"} [input.unit="F"]
 * @param {number|string} input.ddt desired dough temperature
 * @param {number|string} input.room room temperature
 * @param {number|string} input.flour flour temperature
 * @param {number|string} input.friction mixer friction factor (>= 0)
 * @param {boolean} [input.usePreferment=false] whether a preferment / levain is included (4-factor)
 * @param {number|string} [input.preferment] preferment temperature (used when usePreferment is true)
 * @param {number|string} [input.waterG=350] total mix water mass in grams (> 0)
 * @param {number|string} [input.tap] cold tap water temperature in the chosen unit
 */
export function calculateDdt(input) {
  const i = input || {};
  const unit = i.unit === undefined ? "F" : i.unit;
  checkUnit(unit);
  const usePreferment = Boolean(i.usePreferment);

  const ddt = toNumber(i.ddt, { min: -1e9, max: 1e9, fallback: NaN });
  const room = toNumber(i.room, { min: -1e9, max: 1e9, fallback: NaN });
  const flour = toNumber(i.flour, { min: -1e9, max: 1e9, fallback: NaN });
  const friction = toNumber(i.friction, { min: -1e9, max: 1e9, fallback: NaN });
  const preferment = usePreferment
    ? toNumber(i.preferment, { min: -1e9, max: 1e9, fallback: NaN })
    : toNumber(i.preferment, { min: -1e9, max: 1e9, fallback: DEFAULT_INPUTS[unit].preferment });
  const waterG = i.waterG === undefined
    ? DEFAULT_INPUTS[unit].waterG
    : toNumber(i.waterG, { min: -1e9, max: 1e9, fallback: NaN });
  const tap = i.tap === undefined
    ? DEFAULT_INPUTS[unit].tap
    : toNumber(i.tap, { min: -1e9, max: 1e9, fallback: NaN });

  if (!Number.isFinite(ddt) || !Number.isFinite(room) || !Number.isFinite(flour)) {
    throw new RangeError("DDT, room temperature, and flour temperature must be finite numbers");
  }
  if (!Number.isFinite(friction) || friction < 0) {
    throw new RangeError("Mixer friction factor must be 0 or more");
  }
  if (usePreferment && !Number.isFinite(preferment)) {
    throw new RangeError("Preferment temperature must be a finite number");
  }
  if (!Number.isFinite(waterG) || waterG <= 0) {
    throw new RangeError("Total mix water must be above 0 g");
  }
  if (!Number.isFinite(tap)) {
    throw new RangeError("Tap water temperature must be a finite number");
  }

  const factor = usePreferment ? 4 : 3;
  const requiredWater = factor * ddt - room - flour - friction - (usePreferment ? preferment : 0);
  const requiredWaterC = unit === "F" ? fToC(requiredWater) : requiredWater;
  const requiredWaterF = unit === "F" ? requiredWater : cToF(requiredWater);
  const tapC = unit === "F" ? fToC(tap) : tap;

  const warnings = [];
  let status = "normal";
  let statusText = "Standard tap water range";
  let impossible = false;

  if (requiredWaterC > 100) {
    status = "above_boiling";
    statusText = "Impossible (above boiling, >100\u00b0C / 212\u00b0F) \u2014 warm the flour or room, or lower the target dough temperature";
    impossible = true;
    warnings.push("Required water temperature exceeds boiling (100\u00b0C / 212\u00b0F). Warm the flour or kitchen, or lower the desired dough temperature.");
  } else if (requiredWaterC < 0) {
    status = "below_freezing";
    statusText = "Below freezing (<0\u00b0C / 32\u00b0F) \u2014 pre-chill flour or reduce mixer friction";
    impossible = true;
    warnings.push("Required water temperature is below freezing (0\u00b0C / 32\u00b0F). Liquid water alone cannot hit this DDT; pre-chill flour in the fridge/freezer or reduce mixer speed to lower friction.");
  } else if (requiredWaterC > YEAST_WARM_WARN_C) {
    status = "warm";
    statusText = "Warm water (>110\u00b0F / 43\u00b0C) \u2014 verify yeast safety (<120\u00b0F / 49\u00b0C)";
    warnings.push("Required mix water is warm (>43\u00b0C / 110\u00b0F). Keep yeast below 49\u00b0C (120\u00b0F) to avoid thermal injury.");
  } else if (requiredWaterC < COLD_WATER_C) {
    status = "very_cold";
    statusText = "Very cold \u2014 use Ice-Water Split below";
  }

  let iceStatus = "no_ice";
  let iceFraction = 0;
  let iceG = 0;
  let tapWaterG = waterG;

  if (tapC <= 0) {
    iceStatus = "tap_freezing";
    warnings.push("Cold tap water temperature is at or below freezing (0\u00b0C / 32\u00b0F); enter a liquid tap water temperature above freezing for an ice-water split.");
  } else if (tapC > 100) {
    iceStatus = "tap_boiling";
    warnings.push("Tap water temperature is above boiling (100\u00b0C / 212\u00b0F); check the value and temperature unit.");
  } else if (requiredWaterC < 0) {
    iceStatus = "below_freezing";
    iceFraction = null;
    iceG = null;
    tapWaterG = null;
  } else if (requiredWaterC > 100) {
    iceStatus = "above_boiling";
    iceFraction = null;
    iceG = null;
    tapWaterG = null;
  } else if (requiredWaterC < tapC) {
    const rawFrac = (tapC - requiredWaterC) / (tapC + ICE_LATENT_EQUIV_C);
    if (rawFrac < 0 || rawFrac > 1) {
      iceStatus = "impossible_ice";
      iceFraction = null;
      iceG = null;
      tapWaterG = null;
      warnings.push("Ice-water blend fraction is out of physical bounds.");
    } else {
      iceStatus = "use_ice";
      iceFraction = rawFrac;
      iceG = waterG * iceFraction;
      tapWaterG = waterG - iceG;
    }
  } else {
    iceStatus = "no_ice";
    iceFraction = 0;
    iceG = 0;
    tapWaterG = waterG;
  }

  return {
    unit,
    factor,
    usePreferment,
    ddt,
    room,
    flour,
    friction,
    preferment,
    requiredWater,
    requiredWaterC,
    requiredWaterF,
    status,
    statusText,
    impossible,
    waterG,
    tap,
    tapC,
    iceStatus,
    iceFraction,
    iceG,
    tapWaterG,
    warnings,
  };
}
