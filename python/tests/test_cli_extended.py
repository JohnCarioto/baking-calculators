# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""CLI tests for the six new subcommands (nutrition, protein-blender, cacao, ddt, preferment, cake-ratio)."""

from __future__ import annotations

import json

from baking_calculators.cli import main


def test_cli_nutrition(capsys) -> None:
    assert main(["nutrition", "--list-formulas"]) == 0
    assert "sandwich-loaf" in capsys.readouterr().out

    assert main(["nutrition", "--list-ingredients", "--json"]) == 0
    assert len(json.loads(capsys.readouterr().out)) >= 98

    assert main(["nutrition", "--formula", "creamed-cookies"]) == 0
    out = capsys.readouterr().out
    assert "Calories:" in out and "%DV:" in out

    assert main(["nutrition", "--item", "ap_flour=200", "--item", "butter=100:bb", "--mode", "100g", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["viewMode"] == "100g"
    assert abs(data["display"]["weightG"] - 100) < 1e-9

    assert main(["nutrition", "--formula", "nope"]) == 2
    assert "Unknown formula" in capsys.readouterr().err
    assert main(["nutrition", "--item", "badformat"]) == 2
    assert capsys.readouterr().err != ""
    assert main(["nutrition", "--item", "unknown_key=100"]) == 2
    assert "Unknown ingredient" in capsys.readouterr().err


def test_cli_protein_blender(capsys) -> None:
    assert main(["protein-blender", "--list-flours"]) == 0
    assert "cornstarch" in capsys.readouterr().out

    assert main(["protein-blender", "--mass-g", "280", "--target-pct", "11.9", "--low", "standard-ap", "--high", "bread"]) == 0
    assert "11.9%" in capsys.readouterr().out

    assert main(["protein-blender", "--mass-g", "280", "--target-pct", "11.9", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["ok"] is True

    # Invalid range or same component -> exit 2
    assert main(["protein-blender", "--low", "bread", "--high", "bread"]) == 2
    assert capsys.readouterr().err != ""
    assert main(["protein-blender", "--target-pct", "20", "--low", "standard-ap", "--high", "bread"]) == 2
    assert capsys.readouterr().err != ""


def test_cli_cacao(capsys) -> None:
    assert main(["cacao", "--list-presets"]) == 0
    assert "60-to-85" in capsys.readouterr().out

    assert main(["cacao", "--mass-g", "200", "--from-pct", "60", "--to-pct", "85"]) == 0
    assert "Sugar adjust:" in capsys.readouterr().out

    assert main(["cacao", "--mass-g", "200", "--from-pct", "60", "--to-pct", "85", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert abs(data["targetCacaoG"] - 120) < 1e-9

    assert main(["cacao", "--mass-g", "0"]) == 2
    assert capsys.readouterr().err != ""
    assert main(["cacao", "--from-pct", "10"]) == 2
    assert capsys.readouterr().err != ""


def test_cli_ddt(capsys) -> None:
    assert main(["ddt", "--unit", "F", "--ddt", "76", "--room", "70", "--flour", "68", "--friction", "15"]) == 0
    assert "75.0\u00b0F" in capsys.readouterr().out

    assert main(["ddt", "--unit", "C", "--ddt", "22", "--room", "26", "--flour", "25", "--friction", "10", "--tap", "20", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["iceStatus"] == "use_ice"

    assert main(["ddt", "--friction", "-5"]) == 2
    assert capsys.readouterr().err != ""
    assert main(["ddt", "--water-g", "0"]) == 2
    assert capsys.readouterr().err != ""


def test_cli_preferment(capsys) -> None:
    assert main(["preferment", "--list-presets"]) == 0
    assert "poolish" in capsys.readouterr().out

    assert main(["preferment", "--flour-g", "1000", "--hydration", "72", "--pref-share", "20", "--pref-hydration", "100"]) == 0
    assert "Stage 1" in capsys.readouterr().out

    assert main(["preferment", "--flour-g", "1000", "--hydration", "70", "--pref-share", "50", "--pref-hydration", "160", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["waterExceeded"] is True
    assert data["remainingWaterG"] < 0

    assert main(["preferment", "--flour-g", "0"]) == 2
    assert capsys.readouterr().err != ""


def test_cli_cake_ratio(capsys) -> None:
    assert main(["cake-ratio", "--style", "highratio"]) == 0
    out = capsys.readouterr().out
    assert "4 / 4" in out and "[PASS]" in out

    assert main(["cake-ratio", "--style", "pound", "--sugar-g", "300", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["passCount"] < 4

    assert main(["cake-ratio", "--flour-g", "0"]) == 2
    assert capsys.readouterr().err != ""
    assert main(["cake-ratio", "--sugar-g", "-10"]) == 2
    assert capsys.readouterr().err != ""
