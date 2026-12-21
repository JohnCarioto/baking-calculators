# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Unit tests for baking_calculators.cli."""

from __future__ import annotations

import json
from pathlib import Path

from baking_calculators.cli import main


def test_cli_formulas(capsys) -> None:
    rc = main(["formulas"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "sandwich-loaf" in out
    assert "brown-butter-cookies" in out

    rc = main(["formulas", "--json"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert len(data) == 4
    assert data[0]["id"] == "sandwich-loaf"


def test_cli_scale_builtin_and_file(capsys, tmp_path: Path) -> None:
    rc = main(["scale", "--formula", "sandwich-loaf", "--scale", "1.5"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Sandwich loaf (1.50\u00d7)" in out
    assert "Bread flour" in out

    rc = main(["scale", "--formula", "sandwich-loaf", "--flour-g", "750", "--json"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert abs(data["scale"] - 1.5) < 1e-9
    assert abs(data["flourG"] - 750) < 1e-9

    rc = main(["scale", "--formula", "creamed-cookies", "--yield", "24", "--unit-g", "40", "--json"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert abs(data["yieldUnits"] - 24) < 1e-9

    rc = main(["scale", "--formula", "brown-butter-cookies", "--scale", "1.5", "--text"])
    assert rc == 0
    txt = capsys.readouterr().out
    assert txt.startswith("Brown-butter chocolate chunk cookies (1.50\u00d7")
    assert "Flaky salt [Finish]: 3.0 g (0.7%)" in txt

    # From JSON file
    custom = {
        "name": "Simple dough",
        "unitG": 100,
        "items": [
            {"name": "Flour", "grams": 200, "flour": True, "tag": ""},
            {"name": "Water", "grams": 130, "tag": ""},
        ],
    }
    p = tmp_path / "formula.json"
    p.write_text(json.dumps(custom), encoding="utf-8")
    rc = main(["scale", "--file", str(p), "--scale", "2", "--json"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert abs(data["netDough"] - 660) < 1e-9


def test_cli_pan(capsys) -> None:
    rc = main(["pan", "--list"])
    assert rc == 0
    assert "loaf-8x4" in capsys.readouterr().out

    rc = main(["pan", "--list", "--json"])
    assert rc == 0
    assert len(json.loads(capsys.readouterr().out)) == 11

    rc = main(["pan", "--from", "loaf-8x4", "--from-count", "2", "--to", "rect-9x13", "--to-count", "1", "--json"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert abs(data["volumeRatio"] - 1.25) < 1e-9
    assert data["overflowRisk"] is False

    rc = main(["pan", "--from", "rect-9x13", "--to", "square-8"])
    assert rc == 0
    assert "overflow risk" in capsys.readouterr().out


def test_cli_reduction(capsys) -> None:
    rc = main(["reduction", "--list"])
    assert rc == 0
    assert "stout" in capsys.readouterr().out

    rc = main(["reduction", "--pot-g", "650", "--raw-g", "355", "--target-g", "42", "--json"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert data["pullAtG"] == 692
    assert data["lostG"] == 313

    rc = main(["reduction", "--preset", "stout", "--pot-g", "500"])
    assert rc == 0
    assert "542 g" in capsys.readouterr().out


def test_cli_altitude(capsys) -> None:
    rc = main(
        [
            "altitude",
            "--feet",
            "5000",
            "--oven-f",
            "350",
            "--flour-g",
            "250",
            "--powder-g",
            "8",
            "--soda-g",
            "2.3",
            "--sugar-g",
            "200",
            "--liquid-g",
            "150",
            "--json",
        ]
    )
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert data["ovenToF"] == 365
    assert abs(data["powder"]["to"] - 4.0) < 1e-9

    rc = main(["altitude", "--feet", "5000", "--leavener-tsp", "2", "--json"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert data["band"] == 1
    assert abs(data["toTsp"] - 1.0) < 1e-9


def test_cli_fat_phase(capsys) -> None:
    rc = main(
        [
            "fat-phase",
            "--butter-g",
            "227",
            "--butter-type",
            "us",
            "--phase",
            "brown",
            "--restore-frac",
            "0.72",
            "--brown-sugar-pct",
            "60",
            "--oven-f",
            "375",
            "--chill-min",
            "60",
            "--flour",
            "hybrid",
            "--json",
        ]
    )
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert abs(data["balance"]["waterToAdd"] - 227 * 0.17 * 0.9 * 0.72) < 1e-9
    assert 5 <= data["texture"]["spread"] <= 98

    rc = main(["fat-phase", "--butter-g", "227", "--phase", "brown"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Profile:" in out
    assert "Warning:" in out


def test_cli_leavening(capsys) -> None:
    rc = main(["leavening", "--list-acids"])
    assert rc == 0
    assert "buttermilk" in capsys.readouterr().out

    rc = main(
        [
            "leavening",
            "--flour-g",
            "250",
            "--acid",
            "buttermilk=245",
            "--rise",
            "cake",
            "--pub-soda-g",
            "4.6",
            "--json",
        ]
    )
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert abs(data["plan"]["acid_demand_g"] - 2.3275) < 1e-9
    assert data["published"] is not None

    rc = main(["leavening", "--flour-g", "250", "--cocoa-g", "60", "--rise", "3.2"])
    assert rc == 0
    assert "Baking soda:" in capsys.readouterr().out


def test_cli_spoon(capsys) -> None:
    rc = main(["spoon", "6", "--kind", "salt"])
    assert rc == 0
    assert capsys.readouterr().out.strip() == "\u2248 1 tsp"

    rc = main(["spoon", "6", "--kind", "salt", "--json"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert data["approx"] == "\u2248 1 tsp"

    rc = main(["spoon", "0.5", "--eighths"])
    assert rc == 0
    assert capsys.readouterr().out.strip() == "\u2248 \u00bd tsp"

    rc = main(["spoon", "--list"])
    assert rc == 0
    assert "soda" in capsys.readouterr().out


def test_cli_errors_return_exit_code_2(capsys) -> None:
    # Unknown formula
    rc = main(["scale", "--formula", "does-not-exist"])
    assert rc == 2
    assert "Unknown formula" in capsys.readouterr().err

    # Library ValueError -> exit 2
    rc = main(["scale", "--formula", "sandwich-loaf", "--scale", "-1"])
    assert rc == 2
    assert "Scale must be a positive number" in capsys.readouterr().err

    rc = main(["pan", "--from", "nope", "--to", "round-8"])
    assert rc == 2
    assert "Unknown pan: nope" in capsys.readouterr().err

    rc = main(["reduction", "--raw-g", "0", "--target-g", "10"])
    assert rc == 2
    assert "above 0 g" in capsys.readouterr().err

    rc = main(["leavening", "--acid", "unicorn=10"])
    assert rc == 2
    assert "Unknown acid ingredient" in capsys.readouterr().err

    # Bad argparse arguments -> exit 2
    rc = main(["not-a-command"])
    assert rc == 2
    assert capsys.readouterr().err != ""


def test_cli_rejects_malformed_formula_files(tmp_path, capsys) -> None:
    bad = {
        "null-grams": {"name": "x", "unitG": 40, "items": [{"name": "F", "grams": 100, "flour": True}, {"name": "W", "grams": None}]},
        "no-grams": {"name": "x", "unitG": 40, "items": [{"name": "F", "grams": 100, "flour": True}, {"name": "W"}]},
        "non-object-item": {"name": "x", "unitG": 40, "items": [5]},
        "no-items": {"name": "x", "unitG": 40},
    }
    for name, formula in bad.items():
        path = tmp_path / (name + ".json")
        path.write_text(json.dumps(formula), encoding="utf-8")
        for extra in (["--yield", "10"], ["--flour-g", "500"], ["--scale", "2"], ["--scale", "2", "--text"], ["--scale", "2", "--json"]):
            assert main(["scale", "--file", str(path), *extra]) == 2, (name, extra)
            assert capsys.readouterr().err.startswith("error:"), (name, extra)


def test_cli_rejects_non_finite_and_bad_scale(capsys) -> None:
    for argv in (
        ["reduction", "--pot-g", "nan", "--raw-g", "355", "--target-g", "42", "--json"],
        ["reduction", "--raw-g", "inf", "--target-g", "42", "--json"],
        ["altitude", "--feet", "nan", "--oven-f", "350", "--flour-g", "250", "--powder-g", "8", "--soda-g", "2", "--sugar-g", "200", "--liquid-g", "150"],
        ["scale", "--formula", "sandwich-loaf", "--scale", "-1", "--text"],
        ["scale", "--formula", "sandwich-loaf", "--scale", "0", "--text"],
        ["scale", "--formula", "sandwich-loaf", "--scale", "nan"],
        ["leavening", "--flour-g", "250", "--acid", "buttermilk=nan"],
        ["leavening", "--flour-g", "250", "--acid", "buttermilk=inf"],
        ["leavening", "--flour-g", "250", "--rise", "inf"],
    ):
        assert main(argv) == 2, argv
        assert capsys.readouterr().err != "", argv


def test_cli_json_output_is_strict_json(capsys) -> None:
    assert main(["scale", "--formula", "sandwich-loaf", "--scale", "1.5", "--json"]) == 0
    json.loads(capsys.readouterr().out, parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))
