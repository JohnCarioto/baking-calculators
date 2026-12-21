# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Unit tests for baking_calculators.util."""

from __future__ import annotations

import math

import pytest

from baking_calculators.util import (
    fmt_grams,
    fmt_mass,
    js_div,
    js_floor,
    js_is_finite,
    js_max,
    js_min,
    js_num_str,
    js_parse_float,
    js_round,
    js_to_fixed,
    round as js_util_round,
    to_number,
)


def test_to_number_clamps_and_falls_back() -> None:
    assert to_number("12.5") == 12.5
    assert to_number("-4") == 0
    assert to_number("-4", {"min": -10}) == -4
    assert to_number("-4", min=-10) == -4
    assert to_number("abc", {"fallback": 7}) == 7
    assert to_number("abc", fallback=7) == 7
    assert to_number("", {"fallback": 3}) == 3
    assert to_number("Infinity", {"fallback": 1}) == 1
    assert to_number("1e999", {"fallback": 2}) == 2
    assert to_number(5e12, {"max": 100}) == 100
    assert to_number(5e12, max=100) == 100
    assert to_number(None, {"fallback": 9}) == 9
    assert to_number(None) == 0


def test_to_number_parse_float_edge_cases() -> None:
    assert to_number("12abc") == 12.0
    assert to_number(".5") == 0.5
    assert to_number("  +.5xyz") == 0.5
    assert to_number("1e3") == 1000.0
    assert to_number("1e") == 1.0
    assert to_number("1e+") == 1.0
    assert to_number("1.e2") == 100.0
    assert to_number("0x10") == 0.0
    assert to_number("1_000") == 1.0
    assert to_number("infinity", {"fallback": 5}) == 5
    assert to_number(".", {"fallback": 5}) == 5
    assert to_number(True, {"fallback": 5}) == 5
    assert to_number(False, {"fallback": 5}) == 5
    assert to_number("\u00a0\ufeff 42.5g") == 42.5
    assert to_number(math.nan, {"fallback": 8}) == 8
    assert to_number(math.inf, {"fallback": 8}) == 8
    assert to_number(-math.inf, {"fallback": 8}) == 8
    assert to_number(10**400, {"fallback": 8}) == 8


def test_js_parse_float_direct() -> None:
    assert js_parse_float("12abc") == 12.0
    assert math.isnan(js_parse_float(""))
    assert js_parse_float(".5") == 0.5
    assert js_parse_float("Infinity") == math.inf
    assert js_parse_float("-Infinity99") == -math.inf
    assert math.isnan(js_parse_float("infinity"))
    assert js_parse_float("1e3") == 1000.0
    assert js_parse_float("0x10") == 0.0
    assert math.isnan(js_parse_float(None))
    assert math.isnan(js_parse_float(True))
    assert math.isnan(js_parse_float(False))


def test_round_and_formatters() -> None:
    assert js_util_round(1.2345, 2) == 1.23
    assert fmt_mass(4.26) == "4.3"
    assert fmt_mass(20.2) == "20"
    assert fmt_mass(20.3) == "20.5"
    assert fmt_mass(49.9) == "50"
    assert fmt_mass(123.6) == "124"
    assert fmt_mass(math.nan) == "-"
    assert fmt_mass(None) == "-"
    assert fmt_mass("5") == "-"
    assert fmt_mass(True) == "-"
    assert fmt_grams(9.96) == "10.0"
    assert fmt_grams(10.4) == "10"
    assert fmt_grams(math.inf) == "-"


def test_js_round_ties_and_edge_cases() -> None:
    # Half rounds toward +Infinity (not Python banker's rounding)
    assert js_round(0.5) == 1
    assert js_round(1.5) == 2
    assert js_round(2.5) == 3
    assert js_round(3.5) == 4
    assert js_round(-0.4) == 0
    assert js_round(-0.5) == 0
    assert js_round(-0.5000000000000001) == -1
    assert js_round(-1.5) == -1
    assert js_round(-2.5) == -2
    assert js_round(0.49999999999999994) == 0
    assert js_round(2**52 + 1) == 2**52 + 1
    assert math.isnan(js_round(math.nan))
    assert js_round(math.inf) == math.inf
    assert js_round(-math.inf) == -math.inf


def test_js_to_fixed_ties_and_negatives() -> None:
    assert js_to_fixed(0.5, 0) == "1"
    assert js_to_fixed(1.5, 0) == "2"
    assert js_to_fixed(2.5, 0) == "3"
    assert js_to_fixed(-0.5, 0) == "-1"
    assert js_to_fixed(-1.5, 0) == "-2"
    assert js_to_fixed(-0.4, 0) == "-0"
    assert js_to_fixed(0.125, 2) == "0.13"
    assert js_to_fixed(-0.125, 2) == "-0.13"
    # IEEE-754 1.005 is 1.004999999999999893..., so JS (1.005).toFixed(2) === "1.00"
    assert js_to_fixed(1.005, 2) == "1.00"
    assert js_to_fixed(-0.0001, 2) == "-0.00"
    assert js_to_fixed(0, 1) == "0.0"
    assert js_to_fixed(-0.0, 1) == "0.0"
    assert js_to_fixed(1e-7, 7) == "0.0000001"
    assert js_to_fixed(math.nan, 2) == "NaN"
    assert js_to_fixed(math.inf, 2) == "Infinity"
    assert js_to_fixed(-math.inf, 2) == "-Infinity"
    with pytest.raises(ValueError):
        js_to_fixed(1.0, -1)
    with pytest.raises(ValueError):
        js_to_fixed(1.0, 101)


def test_js_num_str() -> None:
    assert js_num_str(0) == "0"
    assert js_num_str(-0.0) == "0"
    assert js_num_str(2.0) == "2"
    assert js_num_str(-5.0) == "-5"
    assert js_num_str(0.75) == "0.75"
    assert js_num_str(1.5) == "1.5"
    assert js_num_str(1e-5) == "0.00001"
    assert js_num_str(1e-6) == "0.000001"
    assert js_num_str(1e-7) == "1e-7"
    assert js_num_str(1e20) == "100000000000000000000"
    assert js_num_str(1e21) == "1e+21"
    assert js_num_str(math.nan) == "NaN"
    assert js_num_str(math.inf) == "Infinity"
    assert js_num_str(-math.inf) == "-Infinity"


def test_js_helpers_finite_floor_min_max_div() -> None:
    assert js_is_finite(0) is True
    assert js_is_finite(1.5) is True
    assert js_is_finite(True) is False
    assert js_is_finite(False) is False
    assert js_is_finite("5") is False
    assert js_is_finite(None) is False
    assert js_is_finite(math.nan) is False
    assert js_is_finite(math.inf) is False

    assert js_floor(2.9) == 2
    assert js_floor(-2.1) == -3
    assert math.isnan(js_floor(math.nan))
    assert js_floor(math.inf) == math.inf

    assert math.isnan(js_min(1, math.nan))
    assert math.isnan(js_min(math.nan, 1))
    assert math.isnan(js_max(1, math.nan))
    assert math.isnan(js_max(math.nan, 1))
    assert math.copysign(1.0, js_min(-0.0, 0.0)) < 0
    assert math.copysign(1.0, js_max(-0.0, 0.0)) > 0

    assert js_div(1, 0.0) == math.inf
    assert js_div(1, -0.0) == -math.inf
    assert js_div(-1, 0.0) == -math.inf
    assert js_div(-1, -0.0) == math.inf
    assert math.isnan(js_div(0.0, 0.0))
    assert math.isnan(js_div(math.nan, 2))


def test_js_num_str_large_integer_floats() -> None:
    from baking_calculators.util import js_num_str

    assert js_num_str(2.0**53) == "9007199254740992"
    assert js_num_str(9007199254740994.0) == "9007199254740994"
    assert js_num_str(2.0**60) == "1152921504606847000"
    assert js_num_str(1e20) == "100000000000000000000"
    assert js_num_str(1e21) == "1e+21"
