# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Desired Dough Temperature (DDT) and ice-water split calculator ported from public/js/core/ddt.js."""

from __future__ import annotations

import math
from typing import Any

from .util import js_div, js_is_finite, js_str, round as util_round, to_number

ICE_LATENT_EQUIV_C: float = 79.8
YEAST_WARM_WARN_C: int = 43
COLD_WATER_C: int = 4

DEFAULT_INPUTS: dict[str, dict[str, float]] = {
    "F": {"ddt": 76, "room": 70, "flour": 68, "friction": 15, "preferment": 72, "waterG": 350, "tap": 60},
    "C": {"ddt": 24.4, "room": 21.1, "flour": 20.0, "friction": 8.3, "preferment": 22.2, "waterG": 350, "tap": 15.6},
}


def f_to_c(f: float) -> float:
    """Convert Fahrenheit to Celsius."""
    return ((f - 32) * 5) / 9


def c_to_f(c: float) -> float:
    """Convert Celsius to Fahrenheit."""
    return (c * 9) / 5 + 32


def delta_f_to_c(df: float) -> float:
    """Convert a Fahrenheit temperature difference to Celsius."""
    return (df * 5) / 9


def delta_c_to_f(dc: float) -> float:
    """Convert a Celsius temperature difference to Fahrenheit."""
    return (dc * 9) / 5


def _check_unit(unit: Any) -> None:
    if unit != "F" and unit != "C":
        raise ValueError("Unknown temperature unit: " + js_str(unit))


def _js_bool(x: Any) -> bool:
    if isinstance(x, float) and math.isnan(x):
        return False
    return bool(x)


def convert_ddt_inputs(inputs: dict[str, Any] | None, from_unit: str, to_unit: str) -> dict[str, Any]:
    """Convert DDT temperature inputs between Fahrenheit and Celsius, preserving waterG."""
    _check_unit(from_unit)
    _check_unit(to_unit)
    src = inputs if isinstance(inputs, dict) else {}
    defaults = DEFAULT_INPUTS[from_unit]
    ddt = to_number(src.get("ddt"), {"min": -200, "max": 300, "fallback": defaults["ddt"]})
    room = to_number(src.get("room"), {"min": -200, "max": 300, "fallback": defaults["room"]})
    flour = to_number(src.get("flour"), {"min": -200, "max": 300, "fallback": defaults["flour"]})
    friction = to_number(src.get("friction"), {"min": 0, "max": 200, "fallback": defaults["friction"]})
    preferment = to_number(src.get("preferment"), {"min": -200, "max": 300, "fallback": defaults["preferment"]})
    water_g = to_number(src.get("waterG"), {"min": 1, "max": 1e6, "fallback": defaults["waterG"]})
    tap = to_number(src.get("tap"), {"min": -200, "max": 300, "fallback": defaults["tap"]})

    if from_unit == to_unit:
        return {
            "ddt": ddt,
            "room": room,
            "flour": flour,
            "friction": friction,
            "preferment": preferment,
            "waterG": water_g,
            "tap": tap,
        }
    conv_t = f_to_c if to_unit == "C" else c_to_f
    conv_d = delta_f_to_c if to_unit == "C" else delta_c_to_f
    return {
        "ddt": util_round(conv_t(ddt), 1),
        "room": util_round(conv_t(room), 1),
        "flour": util_round(conv_t(flour), 1),
        "friction": util_round(conv_d(friction), 1),
        "preferment": util_round(conv_t(preferment), 1),
        "waterG": water_g,
        "tap": util_round(conv_t(tap), 1),
    }


def calculate_ddt(input_data: dict[str, Any] | None) -> dict[str, Any]:
    """Calculate required mix-water temperature and optional ice-water split."""
    i = input_data if isinstance(input_data, dict) else {}
    unit = "F" if "unit" not in i else i["unit"]
    _check_unit(unit)
    use_preferment = _js_bool(i.get("usePreferment"))

    ddt = to_number(i.get("ddt"), {"min": -1e9, "max": 1e9, "fallback": math.nan})
    room = to_number(i.get("room"), {"min": -1e9, "max": 1e9, "fallback": math.nan})
    flour = to_number(i.get("flour"), {"min": -1e9, "max": 1e9, "fallback": math.nan})
    friction = to_number(i.get("friction"), {"min": -1e9, "max": 1e9, "fallback": math.nan})
    if use_preferment:
        preferment = to_number(i.get("preferment"), {"min": -1e9, "max": 1e9, "fallback": math.nan})
    else:
        preferment = to_number(i.get("preferment"), {"min": -1e9, "max": 1e9, "fallback": DEFAULT_INPUTS[unit]["preferment"]})
    if "waterG" not in i:
        water_g = DEFAULT_INPUTS[unit]["waterG"]
    else:
        water_g = to_number(i["waterG"], {"min": -1e9, "max": 1e9, "fallback": math.nan})
    if "tap" not in i:
        tap = DEFAULT_INPUTS[unit]["tap"]
    else:
        tap = to_number(i["tap"], {"min": -1e9, "max": 1e9, "fallback": math.nan})

    if not js_is_finite(ddt) or not js_is_finite(room) or not js_is_finite(flour):
        raise ValueError("DDT, room temperature, and flour temperature must be finite numbers")
    if not js_is_finite(friction) or friction < 0:
        raise ValueError("Mixer friction factor must be 0 or more")
    if use_preferment and not js_is_finite(preferment):
        raise ValueError("Preferment temperature must be a finite number")
    if not js_is_finite(water_g) or water_g <= 0:
        raise ValueError("Total mix water must be above 0 g")
    if not js_is_finite(tap):
        raise ValueError("Tap water temperature must be a finite number")

    factor = 4 if use_preferment else 3
    required_water = factor * ddt - room - flour - friction - (preferment if use_preferment else 0)
    required_water_c = f_to_c(required_water) if unit == "F" else required_water
    required_water_f = required_water if unit == "F" else c_to_f(required_water)
    tap_c = f_to_c(tap) if unit == "F" else tap

    warnings: list[str] = []
    status = "normal"
    status_text = "Standard tap water range"
    impossible = False

    if required_water_c > 100:
        status = "above_boiling"
        status_text = "Impossible (above boiling, >100\u00b0C / 212\u00b0F) \u2014 warm the flour or room, or lower the target dough temperature"
        impossible = True
        warnings.append(
            "Required water temperature exceeds boiling (100\u00b0C / 212\u00b0F). "
            "Warm the flour or kitchen, or lower the desired dough temperature."
        )
    elif required_water_c < 0:
        status = "below_freezing"
        status_text = "Below freezing (<0\u00b0C / 32\u00b0F) \u2014 pre-chill flour or reduce mixer friction"
        impossible = True
        warnings.append(
            "Required water temperature is below freezing (0\u00b0C / 32\u00b0F). "
            "Liquid water alone cannot hit this DDT; pre-chill flour in the fridge/freezer or reduce mixer speed to lower friction."
        )
    elif required_water_c > YEAST_WARM_WARN_C:
        status = "warm"
        status_text = "Warm water (>110\u00b0F / 43\u00b0C) \u2014 verify yeast safety (<120\u00b0F / 49\u00b0C)"
        warnings.append(
            "Required mix water is warm (>43\u00b0C / 110\u00b0F). Keep yeast below 49\u00b0C (120\u00b0F) to avoid thermal injury."
        )
    elif required_water_c < COLD_WATER_C:
        status = "very_cold"
        status_text = "Very cold \u2014 use Ice-Water Split below"

    ice_status = "no_ice"
    ice_fraction: float | None = 0
    ice_g: float | None = 0
    tap_water_g: float | None = water_g

    if tap_c <= 0:
        ice_status = "tap_freezing"
        warnings.append(
            "Cold tap water temperature is at or below freezing (0\u00b0C / 32\u00b0F); "
            "enter a liquid tap water temperature above freezing for an ice-water split."
        )
    elif tap_c > 100:
        ice_status = "tap_boiling"
        warnings.append(
            "Tap water temperature is above boiling (100\u00b0C / 212\u00b0F); check the value and temperature unit."
        )
    elif required_water_c < 0:
        ice_status = "below_freezing"
        ice_fraction = None
        ice_g = None
        tap_water_g = None
    elif required_water_c > 100:
        ice_status = "above_boiling"
        ice_fraction = None
        ice_g = None
        tap_water_g = None
    elif required_water_c < tap_c:
        raw_frac = js_div(tap_c - required_water_c, tap_c + ICE_LATENT_EQUIV_C)
        if raw_frac < 0 or raw_frac > 1:
            ice_status = "impossible_ice"
            ice_fraction = None
            ice_g = None
            tap_water_g = None
            warnings.append("Ice-water blend fraction is out of physical bounds.")
        else:
            ice_status = "use_ice"
            ice_fraction = raw_frac
            ice_g = water_g * ice_fraction
            tap_water_g = water_g - ice_g
    else:
        ice_status = "no_ice"
        ice_fraction = 0
        ice_g = 0
        tap_water_g = water_g

    return {
        "unit": unit,
        "factor": factor,
        "usePreferment": use_preferment,
        "ddt": ddt,
        "room": room,
        "flour": flour,
        "friction": friction,
        "preferment": preferment,
        "requiredWater": required_water,
        "requiredWaterC": required_water_c,
        "requiredWaterF": required_water_f,
        "status": status,
        "statusText": status_text,
        "impossible": impossible,
        "waterG": water_g,
        "tap": tap,
        "tapC": tap_c,
        "iceStatus": ice_status,
        "iceFraction": ice_fraction,
        "iceG": ice_g,
        "tapWaterG": tap_water_g,
        "warnings": warnings,
    }
