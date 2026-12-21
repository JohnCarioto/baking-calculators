# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Small, dependency-free helpers shared by every calculator."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP, localcontext
import math
import re
from typing import Any

_UNSET: Any = object()

# Matches JavaScript parseFloat leading decimal float literal after Unicode whitespace / BOM.
_JS_WS = "\t\n\v\f\r \u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"
_PARSE_FLOAT_RE = re.compile(
    r"^[" + _JS_WS + r"]*([+-]?(?:Infinity|(?:(?:[0-9]+\.[0-9]*|\.[0-9]+|[0-9]+)(?:[eE][+-]?[0-9]+)?)))"
)


def js_is_finite(x: Any) -> bool:
    """Return True iff x is an int or float (not bool) and finite, like JS Number.isFinite."""
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return False
    try:
        return math.isfinite(x)
    except OverflowError:
        return False


def js_round(x: float) -> int | float:
    """Round half toward +Infinity like JS Math.round; return non-finite values unchanged."""
    if not js_is_finite(x):
        return float(x)
    xf = float(x)
    if abs(xf) >= 2.0**52:
        return xf  # already integral; keep it a float so formatting matches JS
    f = math.floor(xf)
    r = f + 1 if (xf - f) >= 0.5 else f
    if r == 0 and (xf < 0 or (xf == 0 and math.copysign(1.0, xf) < 0)):
        return -0.0  # JS Math.round(-0.4) is -0
    return r


_NUMBER_RE = re.compile(r"^[+-]?(?:Infinity|(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)$")
_MISSING: Any = object()


def js_to_number(x: Any) -> float:
    """JS ToNumber (what unary + or an arithmetic operator does): None -> 0, True -> 1, "" -> 0, junk -> NaN."""
    if x is None:
        return 0.0
    if isinstance(x, bool):
        return 1.0 if x else 0.0
    if isinstance(x, (int, float)):
        try:
            return float(x)
        except OverflowError:
            return math.inf if x > 0 else -math.inf
    if isinstance(x, str):
        s = x.strip(_JS_WS)
        if s == "":
            return 0.0
        if _NUMBER_RE.match(s):
            return float(s.replace("Infinity", "inf"))
        m = re.match(r"^0([xXoObB])([0-9a-fA-F]+)$", s)
        if m:
            base = {"x": 16, "o": 8, "b": 2}[m.group(1).lower()]
            try:
                return float(int(m.group(2), base))
            except ValueError:
                return math.nan
            except OverflowError:
                return math.inf
        return math.nan
    return math.nan


def js_prop_num(obj: Any, key: str) -> float:
    """ToNumber(obj[key]) where a missing key is undefined (NaN) and an explicit None is null (0)."""
    if not isinstance(obj, dict) or key not in obj:
        return math.nan
    return js_to_number(obj[key])


def js_str(x: Any) -> str:
    """String(x) as JS would build it when concatenating into a message (null, true, 1, NaN, text)."""
    if x is None:
        return "null"
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, (int, float)):
        return js_num_str(x)
    return str(x)


def js_floor(x: float) -> int | float:
    """Return floor(x) like JS Math.floor, returning non-finite floats unchanged."""
    if not js_is_finite(x):
        return float(x)
    return math.floor(x)


def js_min(*args: float) -> float:
    """JS Math.min: propagates NaN and prefers -0.0 over +0.0."""
    if not args:
        return math.inf
    best = args[0]
    if isinstance(best, float) and math.isnan(best):
        return math.nan
    for x in args[1:]:
        if isinstance(x, float) and math.isnan(x):
            return math.nan
        if x < best or (x == 0 and best == 0 and math.copysign(1.0, x) < 0):
            best = x
    return best


def js_max(*args: float) -> float:
    """JS Math.max: propagates NaN and prefers +0.0 over -0.0."""
    if not args:
        return -math.inf
    best = args[0]
    if isinstance(best, float) and math.isnan(best):
        return math.nan
    for x in args[1:]:
        if isinstance(x, float) and math.isnan(x):
            return math.nan
        if x > best or (x == 0 and best == 0 and math.copysign(1.0, x) > 0):
            best = x
    return best


def js_div(a: float, b: float) -> float:
    """IEEE-754 / JS division returning inf/-inf/nan instead of raising ZeroDivisionError."""
    af = float(a)
    bf = float(b)
    if math.isnan(af) or math.isnan(bf):
        return math.nan
    if bf == 0.0:
        if af == 0.0:
            return math.nan
        return math.copysign(math.inf, math.copysign(1.0, af) * math.copysign(1.0, bf))
    return af / bf


def js_num_str(x: int | float) -> str:
    """Format a number like JS String(number)."""
    if isinstance(x, int) and not isinstance(x, bool):
        if abs(x) < 10**21:
            return str(x)
        x = float(x)
    xf = float(x)
    if math.isnan(xf):
        return "NaN"
    if math.isinf(xf):
        return "Infinity" if xf > 0 else "-Infinity"
    if xf == 0.0:
        return "0"
    if xf.is_integer() and abs(xf) < 1e21:
        if abs(xf) < 2.0**53:
            return str(int(xf))
        return str(int(Decimal(repr(xf))))
    s = repr(xf)
    if "e" in s:
        mantissa, exp_str = s.split("e")
        exp = int(exp_str)
        if -6 <= exp <= -1:
            sign = "-" if mantissa.startswith("-") else ""
            digits = mantissa.lstrip("-").replace(".", "")
            return sign + "0." + ("0" * (-exp - 1)) + digits
        return f"{mantissa}e+{exp}" if exp >= 0 else f"{mantissa}e{exp}"
    return s


def js_to_fixed(x: int | float, digits: int = 0) -> str:
    """Format a number with fixed decimal places like JS Number.prototype.toFixed."""
    if not isinstance(digits, int) or isinstance(digits, bool) or digits < 0 or digits > 100:
        raise ValueError("toFixed() digits argument must be between 0 and 100")
    xf = float(x)
    if math.isnan(xf):
        return "NaN"
    if math.isinf(xf):
        return "Infinity" if xf > 0 else "-Infinity"
    if abs(xf) >= 1e21:
        return js_num_str(xf)
    # In JS toFixed, -0 < 0 is false, so -0 formats as "0.0...", while -0.0001 < 0 is true -> "-0.00".
    if xf < 0:
        sign = "-"
        val = Decimal(-xf)
    else:
        sign = ""
        val = Decimal(0.0 if xf == 0.0 else xf)
    with localcontext() as ctx:
        ctx.prec = max(150, digits + 40)
        q = val.quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)
    return sign + format(q, "f")


def js_parse_float(raw: Any) -> float:
    """Parse a value with JavaScript parseFloat semantics."""
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        try:
            return float(raw)
        except OverflowError:
            return math.inf if raw > 0 else -math.inf
    if raw is None:
        s = "null"
    elif isinstance(raw, bool):
        s = "true" if raw else "false"
    elif isinstance(raw, str):
        s = raw
    else:
        s = str(raw)
    m = _PARSE_FLOAT_RE.match(s)
    if not m:
        return math.nan
    return float(m.group(1))


def to_number(
    raw: Any,
    opts: dict[str, Any] | None = None,
    *,
    min: Any = _UNSET,
    max: Any = _UNSET,
    fallback: Any = _UNSET,
) -> Any:
    """Parse a form value into a finite number clamped to [min, max], or fallback if not finite."""
    if opts is not None:
        if min is _UNSET and "min" in opts:
            min = opts["min"]
        if max is _UNSET and "max" in opts:
            max = opts["max"]
        if fallback is _UNSET and "fallback" in opts:
            fallback = opts["fallback"]
    lo = 0 if min is _UNSET else min
    hi = 1e9 if max is _UNSET else max
    fb = 0 if fallback is _UNSET else fallback

    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        try:
            n = float(raw)
        except OverflowError:
            n = math.inf if raw > 0 else -math.inf
    else:
        n = js_parse_float(raw)
    if not js_is_finite(n):
        return fb
    return js_min(hi, js_max(lo, n))


def round(x: float, decimals: int = 0) -> float:
    """Round x to the given number of decimals (matching JS util.round)."""
    try:
        f = 10.0**decimals
    except OverflowError:
        f = math.inf
    return js_div(js_round(float(x) * f), f)


def fmt_mass(g: Any) -> str:
    """Format a mass in grams: tenths under 10 g, nearest half gram under 50 g, whole grams above."""
    if not js_is_finite(g):
        return "-"
    gf = float(g)
    if gf < 10:
        return js_to_fixed(gf, 1)
    if gf < 50:
        r = js_round(gf * 2) / 2
        return js_to_fixed(r, 0 if float(r).is_integer() else 1)
    return js_num_str(js_round(gf))


def fmt_grams(g: Any) -> str:
    """Format grams for a result dial: tenths under 10 g, whole grams otherwise."""
    if not js_is_finite(g):
        return "-"
    gf = float(g)
    return js_to_fixed(gf, 1) if gf < 10 else js_num_str(js_round(gf))
