# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Unit tests for baking_calculators.cacao_rebalancer."""

from __future__ import annotations

import math

import pytest

from baking_calculators.cacao_rebalancer import (
    CACAO_PRESETS,
    COCOA_BUTTER_FRACTION,
    NONFAT_COCOA_SOLIDS_FRACTION,
    rebalance_cacao,
)


def _close(a: float, b: float, eps: float = 1e-9) -> None:
    assert abs(a - b) < eps, f"{a} != {b}"


def test_rebalance_60_to_85() -> None:
    r = rebalance_cacao({"massG": 200, "fromPct": 60, "toPct": 85})
    _close(r["targetCacaoG"], 120)
    _close(r["targetSugarG"], 80)
    _close(r["newChocolateG"], 120 / 0.85)
    _close(r["sugarDeltaG"], 80 - (120 / 0.85) * 0.15)
    _close(r["cocoaButterG"], 120 * COCOA_BUTTER_FRACTION)
    _close(r["nonfatSolidsG"], 120 * NONFAT_COCOA_SOLIDS_FRACTION)
    assert r["warnings"] == []


def test_downward_and_warnings_and_validation() -> None:
    down = rebalance_cacao({"massG": 200, "fromPct": 70, "toPct": 55})
    assert down["sugarDeltaG"] < 0
    _close(down["newChocolateG"] * 0.55, 140)

    milk = rebalance_cacao({"massG": 200, "fromPct": 40, "toPct": 70})
    assert len(milk["warnings"]) == 1

    for p in CACAO_PRESETS:
        r = rebalance_cacao({"massG": 200, "fromPct": p["fromPct"], "toPct": p["toPct"]})
        _close(r["newChocolateG"] * (p["toPct"] / 100), r["targetCacaoG"])

    for bad in (0, -5, "", math.nan, math.inf):
        with pytest.raises(ValueError):
            rebalance_cacao({"massG": bad, "fromPct": 60, "toPct": 85})
        with pytest.raises(ValueError):
            rebalance_cacao({"massG": 200, "fromPct": bad, "toPct": 85})
        with pytest.raises(ValueError):
            rebalance_cacao({"massG": 200, "fromPct": 60, "toPct": bad})
