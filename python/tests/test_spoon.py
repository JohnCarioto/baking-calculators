# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Unit tests for baking_calculators.spoon."""

from __future__ import annotations

import math
import re

from baking_calculators.spoon import GRAMS_PER_TSP, approx_spoon, spoon_eighths


def test_grams_per_tsp_constants() -> None:
    assert GRAMS_PER_TSP["soda"] == 4.6
    assert GRAMS_PER_TSP["powder"] == 4.0
    assert GRAMS_PER_TSP["salt"] == 6.0
    assert GRAMS_PER_TSP["yeast"] == 3.1


def test_approx_spoon() -> None:
    assert approx_spoon(100, "unknown") == "weigh (g)"
    assert approx_spoon(None, None) == "weigh (g)"
    assert approx_spoon(-1, "salt") == "-"
    assert approx_spoon(6, "salt") == "\u2248 1 tsp"
    assert approx_spoon(3, "salt") == "\u2248 1/2 tsp"
    assert approx_spoon(18, "salt") == "\u2248 1 Tbsp"
    assert re.search(r"pinch.*weigh 0\.3 g", approx_spoon(0.3, "soda"))
    assert re.search(r"pinch.*scant 1/4 tsp", approx_spoon(0.3, "salt"))
    assert re.search(r"^\u2248 1 tsp$", approx_spoon(4.6, "soda"))
    assert re.search(r"generous 1 tsp \(weigh 5\.0 g\)", approx_spoon(5, "soda"))
    assert approx_spoon(0, "salt") == "-"
    assert re.search(r"small pinch", approx_spoon(0.1, "salt"))
    # Non-integer tablespoons print cleanly without trailing .0
    assert approx_spoon(27, "salt") == "\u2248 1.5 Tbsp"
    assert approx_spoon(36, "salt") == "\u2248 2 Tbsp"


def test_spoon_eighths() -> None:
    assert spoon_eighths(0) == "none"
    assert spoon_eighths(-1) == "none"
    assert spoon_eighths(math.nan) == "none"
    assert re.search(r"pinch", spoon_eighths(0.05))
    assert spoon_eighths(1) == "\u2248 1 tsp"
    assert spoon_eighths(0.5) == "\u2248 \u00bd tsp"
    assert spoon_eighths(1.25) == "\u2248 1 + \u00bc tsp"
    assert re.search(r"scant", spoon_eighths(0.45))
