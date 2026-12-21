# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Unit tests for baking_calculators.protein_blender."""

from __future__ import annotations

import math

import pytest

from baking_calculators.protein_blender import FLOURS, PROTEIN_PRESETS, blend_flour, find_flour


def _close(a: float, b: float, eps: float = 1e-9) -> None:
    assert abs(a - b) < eps, f"{a} != {b}"


def test_hand_checked_blend() -> None:
    r = blend_flour({"totalMassG": 280, "targetProteinPct": 11.9, "lowId": "standard-ap", "highId": "bread"})
    assert r["ok"] is True
    assert r["error"] is None
    assert r["warnings"] == []
    expected_hi = (11.9 - 10.5) / (12.7 - 10.5)
    _close(r["highFraction"], expected_hi)
    _close(r["lowFraction"], 1 - expected_hi)
    _close(r["highMassG"], 280 * expected_hi)
    _close(r["lowMassG"], 280 * (1 - expected_hi))


def test_zero_target_preserved() -> None:
    r = blend_flour({"totalMassG": 200, "targetProteinPct": 0, "lowId": "cornstarch", "highId": "standard-ap"})
    assert r["ok"] is True
    _close(r["lowMassG"], 200)
    _close(r["highMassG"], 0)
    assert len(r["warnings"]) == 1


def test_structured_errors_and_unknown_flours() -> None:
    same = blend_flour({"totalMassG": 280, "targetProteinPct": 10.5, "lowId": "standard-ap", "highId": "standard-ap"})
    assert same["ok"] is False and "strictly below" in same["error"]

    out = blend_flour({"totalMassG": 280, "targetProteinPct": 15.0, "lowId": "standard-ap", "highId": "bread"})
    assert out["ok"] is False and "outside the blend range" in out["error"]

    for bad_mass in (0, -5, "", math.nan):
        res = blend_flour({"totalMassG": bad_mass, "targetProteinPct": 11.5, "lowId": "standard-ap", "highId": "bread"})
        assert res["ok"] is False and "above 0 g" in res["error"]

    assert len(FLOURS) == 10
    for p in PROTEIN_PRESETS:
        res = blend_flour({"totalMassG": 280, "targetProteinPct": p["targetPct"], "lowId": p["lowId"], "highId": p["highId"]})
        assert res["ok"] is True
        assert res["warnings"] == [], p["id"]

    with pytest.raises(ValueError, match="Unknown flour"):
        find_flour("nope")
