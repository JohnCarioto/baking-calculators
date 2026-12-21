# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Chocolate cacao-percentage rebalancer ported from public/js/core/cacao.js."""

from __future__ import annotations

import math
from typing import Any

from .util import js_div, js_is_finite, to_number

COCOA_BUTTER_FRACTION: float = 0.53
NONFAT_COCOA_SOLIDS_FRACTION: float = 0.47
MIN_CACAO_PCT: int = 30
MAX_CACAO_PCT: int = 100

CACAO_PRESETS: list[dict[str, Any]] = [
    {"id": "60-to-85", "label": "60% \u2192 85% extra dark", "fromPct": 60, "toPct": 85},
    {"id": "70-to-100", "label": "70% \u2192 100% unsweetened", "fromPct": 70, "toPct": 100},
    {"id": "60-to-55", "label": "60% \u2192 55% semi-sweet", "fromPct": 60, "toPct": 55},
    {"id": "70-to-55", "label": "70% \u2192 55% semi-sweet", "fromPct": 70, "toPct": 55},
]


def rebalance_cacao(input_data: dict[str, Any] | None) -> dict[str, Any]:
    """Rebalance chocolate weight and recipe sugar when substituting cacao percentages."""
    i = input_data if isinstance(input_data, dict) else {}
    mass_g = to_number(i.get("massG"), {"min": -1e9, "max": 1e9, "fallback": math.nan})
    from_pct = to_number(i.get("fromPct"), {"min": -1e9, "max": 1e9, "fallback": math.nan})
    to_pct = to_number(i.get("toPct"), {"min": -1e9, "max": 1e9, "fallback": math.nan})

    if not js_is_finite(mass_g) or mass_g <= 0:
        raise ValueError("Recipe chocolate mass must be above 0 g")
    if not js_is_finite(from_pct) or from_pct < MIN_CACAO_PCT or from_pct > MAX_CACAO_PCT:
        raise ValueError("Original cacao percentage must be between 30% and 100%")
    if not js_is_finite(to_pct) or to_pct < MIN_CACAO_PCT or to_pct > MAX_CACAO_PCT:
        raise ValueError("Target cacao percentage must be between 30% and 100%")

    p1 = from_pct / 100
    p2 = to_pct / 100
    target_cacao_g = mass_g * p1
    target_sugar_g = mass_g * (1 - p1)
    new_chocolate_g = js_div(target_cacao_g, p2)
    chocolate_delta_g = new_chocolate_g - mass_g
    new_sugar_in_choc_g = new_chocolate_g * (1 - p2)
    sugar_delta_g = target_sugar_g - new_sugar_in_choc_g
    cocoa_butter_g = target_cacao_g * COCOA_BUTTER_FRACTION
    nonfat_solids_g = target_cacao_g * NONFAT_COCOA_SOLIDS_FRACTION

    warnings: list[str] = []
    if from_pct < 50 or to_pct < 50:
        warnings.append(
            "Below 50% cacao (milk or sweet chocolate), dairy solids replace part of the cacao mass, so the 53% cocoa butter balance is only approximate."
        )

    note = (
        "Applies to melted chocolate emulsions (brownies, ganache, fudge crinkles). "
        "For chopped chocolate chunks or chips, you can swap 1:1 by weight without rebalancing dough sugar."
    )

    return {
        "massG": mass_g,
        "fromPct": from_pct,
        "toPct": to_pct,
        "targetCacaoG": target_cacao_g,
        "targetSugarG": target_sugar_g,
        "newChocolateG": new_chocolate_g,
        "chocolateDeltaG": chocolate_delta_g,
        "newSugarInChocG": new_sugar_in_choc_g,
        "sugarDeltaG": sugar_delta_g,
        "cocoaButterG": cocoa_butter_g,
        "nonfatSolidsG": nonfat_solids_g,
        "warnings": warnings,
        "note": note,
    }
