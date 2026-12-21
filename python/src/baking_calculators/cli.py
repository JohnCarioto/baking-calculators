# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Command-line interface for baking-calculators."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys
from typing import Any, Sequence

from .fat_phase import (
    BUTTER_TYPES,
    FLOUR_PROFILES,
    PHASES,
    SWAP_FATS,
    butter_balance,
    predict_texture,
)
from .leavening import ACID_NV, ACID_ROWS, RISE_LEVELS, analyze_mix
from .physics import (
    PANS,
    REDUCTION_PRESETS,
    altitude_adjust,
    altitude_band,
    leavener_at_altitude,
    pan_conversion,
    reduction,
)
from .scaler import (
    EXAMPLE_FORMULAS,
    base_flour,
    validate_formula,
    formula_to_text,
    scale_for_flour,
    scale_for_yield,
    scale_formula,
)
from .spoon import GRAMS_PER_TSP, approx_spoon, spoon_eighths
from .util import fmt_grams, fmt_mass, js_to_fixed


def _finite_float(text: str) -> float:
    """argparse type: a finite decimal number (rejects nan and inf)."""
    try:
        value = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"invalid number: {text!r}") from None
    if not math.isfinite(value):
        raise argparse.ArgumentTypeError(f"number must be finite, got {text!r}")
    return value


def _print_json(data: Any) -> None:
    try:
        text = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False)
    except ValueError:
        raise ValueError("result is not a finite number for these inputs") from None
    print(text)


def _err(msg: str) -> int:
    print(f"error: {msg}", file=sys.stderr)
    return 2


def _cmd_formulas(args: argparse.Namespace) -> int:
    if args.json:
        _print_json(EXAMPLE_FORMULAS)
        return 0
    for f in EXAMPLE_FORMULAS:
        print(f"{f['id']:22s}  {f['name']} (base flour {fmt_grams(base_flour(f))} g, unit {f['unitG']} g)")
    return 0


def _load_formula(args: argparse.Namespace) -> dict[str, Any]:
    if args.formula:
        for f in EXAMPLE_FORMULAS:
            if f["id"] == args.formula:
                return f
        raise ValueError(f"Unknown formula id: {args.formula}")
    if args.file:
        path = Path(args.file)
        try:
            raw = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise ValueError(f"Cannot read formula file '{args.file}': {exc}") from exc
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON in '{args.file}': {exc}") from exc
        if not isinstance(data, dict):
            raise ValueError("Formula JSON must be an object")
        items = data.get("items")
        if isinstance(items, list) and not all(isinstance(it, dict) for it in items):
            raise ValueError("Every formula item must be a JSON object")
        problems = validate_formula(data)
        if problems:
            raise ValueError(problems[0])
        return data
    raise ValueError("Specify --formula ID or --file PATH")


def _cmd_scale(args: argparse.Namespace) -> int:
    formula = _load_formula(args)
    unit_g = args.unit_g if args.unit_g is not None else formula.get("unitG")
    if unit_g is None:
        raise ValueError("Specify --unit-g (formula has no default unitG)")

    if args.flour_g is not None:
        scale = scale_for_flour(formula, args.flour_g)
    elif args.yield_units is not None:
        scale = scale_for_yield(formula, args.yield_units, unit_g)
    elif args.scale is not None:
        scale = args.scale
    else:
        scale = 1.0

    if not (math.isfinite(scale) and scale > 0):
        raise ValueError("Scale must be a positive number")

    if args.text:
        print(formula_to_text(formula, scale))
        return 0

    result = scale_formula(formula, scale, unit_g)
    if args.json:
        _print_json(result)
        return 0

    name = formula.get("name", "Formula")
    print(f"{name} ({js_to_fixed(result['scale'], 2)}\u00d7)")
    print(f"{'Ingredient':36s} {'Grams':>10s} {'%':>8s}")
    print("-" * 56)
    for row in result["rows"]:
        tag = f" [{row['tag']}]" if row["tag"] else ""
        label = f"{row['name']}{tag}"
        print(f"{label:36s} {fmt_mass(row['grams']):>10s} {js_to_fixed(row['pct'], 1):>7s}%")
    print("-" * 56)
    print(f"Flour base:  {fmt_grams(result['flourG'])} g")
    print(f"Raw dough:   {fmt_grams(result['rawDough'])} g")
    if result["evapLoss"] > 0:
        print(f"Evap loss:   -{fmt_grams(result['evapLoss'])} g")
    print(f"Net dough:   {fmt_grams(result['netDough'])} g ({js_to_fixed(result['doughPct'], 1)}%)")
    if result["finishTotal"] > 0:
        print(f"Extras:      {fmt_grams(result['finishTotal'])} g")
        print(f"Total batch: {fmt_grams(result['totalBatch'])} g")
    print(f"Yield:       {js_to_fixed(result['yieldUnits'], 2)} \u00d7 {fmt_grams(result['unitG'])} g")
    for w in result["warnings"]:
        print(f"Warning: {w}")
    return 0


def _cmd_pan(args: argparse.Namespace) -> int:
    if args.list:
        if args.json:
            _print_json(PANS)
            return 0
        for p in PANS:
            print(f"{p['id']:12s}  {p['label']}")
        return 0

    if not args.from_id or not args.to_id:
        raise ValueError("Specify --from ID and --to ID (or use --list)")
    result = pan_conversion(args.from_id, args.from_count, args.to_id, args.to_count)
    if args.json:
        _print_json(result)
        return 0

    print(f"From: {result['from']['label']} (total {result['volFrom']} cups)")
    print(f"To:   {result['to']['label']} (total {result['volTo']} cups)")
    print(f"Volume ratio (scale factor): {js_to_fixed(result['volumeRatio'], 3)}\u00d7")
    print(f"Depth ratio:                 {js_to_fixed(result['depthRatio'], 3)}\u00d7")
    print(f"Area ratio:                  {js_to_fixed(result['areaRatio'], 3)}\u00d7")
    print(f"Bake time:                   {result['bakeTime']}")
    print(f"Unscaled fill:               {result['unscaledFillPct']}%")
    if result["overflowRisk"]:
        print("Warning: overflow risk if batter is not scaled down.")
    return 0


def _cmd_reduction(args: argparse.Namespace) -> int:
    if args.list:
        if args.json:
            _print_json(REDUCTION_PRESETS)
            return 0
        for p in REDUCTION_PRESETS:
            print(f"{p['id']:12s}  {p['label']}: {p['rawG']} g -> {p['targetG']} g")
        return 0

    raw_g = args.raw_g
    target_g = args.target_g
    if args.preset:
        hit = next((p for p in REDUCTION_PRESETS if p["id"] == args.preset), None)
        if not hit:
            raise ValueError(f"Unknown reduction preset: {args.preset}")
        if raw_g is None:
            raw_g = hit["rawG"]
        if target_g is None:
            target_g = hit["targetG"]

    if raw_g is None or target_g is None:
        raise ValueError("Specify --raw-g and --target-g (or --preset ID, or --list)")

    result = reduction(args.pot_g, raw_g, target_g)
    if args.json:
        _print_json(result)
        return 0

    print(f"Pull pan at:   {fmt_grams(result['pullAtG'])} g (pot + target)")
    print(f"Moisture lost: {fmt_grams(result['lostG'])} g ({js_to_fixed(result['pctLost'], 1)}%)")
    print(f"Concentration: {js_to_fixed(result['concentration'], 2)}\u00d7")
    if result["nothingToReduce"]:
        print("Note: target mass is at or above raw mass; nothing to reduce.")
    return 0


def _cmd_altitude(args: argparse.Namespace) -> int:
    if args.leavener_tsp is not None:
        band = altitude_band(args.feet)
        adjusted_tsp = leavener_at_altitude(args.leavener_tsp, args.feet)
        result = {"feet": args.feet, "band": band, "fromTsp": args.leavener_tsp, "toTsp": adjusted_tsp}
        if args.json:
            _print_json(result)
            return 0
        print(f"Elevation: {args.feet} ft (band {band})")
        print(f"Leavener:  {js_to_fixed(args.leavener_tsp, 3)} tsp -> {js_to_fixed(adjusted_tsp, 3)} tsp ({spoon_eighths(adjusted_tsp)})")
        return 0

    result = altitude_adjust(
        {
            "feet": args.feet,
            "ovenF": args.oven_f,
            "flourG": args.flour_g,
            "powderG": args.powder_g,
            "sodaG": args.soda_g,
            "sugarG": args.sugar_g,
            "liquidG": args.liquid_g,
            "leaveners": args.leaveners,
        }
    )
    if args.json:
        _print_json(result)
        return 0

    print(f"Elevation: {fmt_grams(result['feet'])} ft (band {result['band']}, boiling {js_to_fixed(result['boilF'], 1)}\u00b0F)")
    print(f"Oven:      {fmt_grams(result['ovenToF'])}\u00b0F (+{result['tempAddF']}\u00b0F)")
    print(f"Bake time: {result['bakeTime']}")
    print(f"Powder:    {fmt_mass(result['powder']['from'])} g -> {fmt_mass(result['powder']['to'])} g")
    print(f"Soda:      {fmt_mass(result['soda']['from'])} g -> {fmt_mass(result['soda']['to'])} g")
    print(f"Flour:     {fmt_mass(result['flour']['from'])} g -> {fmt_mass(result['flour']['to'])} g")
    print(f"Sugar:     {fmt_mass(result['sugar']['from'])} g -> {fmt_mass(result['sugar']['to'])} g")
    print(f"Liquid:    {fmt_mass(result['liquid']['from'])} g -> {fmt_mass(result['liquid']['to'])} g")
    for w in result["warnings"]:
        print(f"Warning: {w}")
    return 0


def _cmd_fat_phase(args: argparse.Namespace) -> int:
    bal = butter_balance(
        {
            "butterG": args.butter_g,
            "butterType": args.butter_type,
            "phase": args.phase,
            "restoreFrac": args.restore_frac,
            "swapType": args.swap_type,
            "swapPct": args.swap_pct,
            "swapMode": args.swap_mode,
        }
    )
    tex = predict_texture(
        {
            "phase": args.phase,
            "brownSugarPct": args.brown_sugar_pct,
            "ovenF": args.oven_f,
            "chillMin": args.chill_min,
            "flour": args.flour,
            "extraFat": bal["extraFat"],
            "restoreFrac": bal["restoreFrac"],
            "swapType": args.swap_type,
            "swapPct": bal["swapPct"],
        }
    )
    if args.json:
        _print_json({"balance": bal, "texture": tex})
        return 0

    print(f"Butter:         {bal['butter']['label']} | Phase: {bal['phase']['label']}")
    print(f"Kept butter:    {fmt_mass(bal['keptG'])} g | Secondary fat: {fmt_mass(bal['secondaryG'])} g")
    print(f"Total fat:      {fmt_mass(bal['totalFat'])} g (extra: {fmt_mass(bal['extraFat'])} g)")
    print(f"Water lost:     {fmt_mass(bal['totalWaterLost'])} g (evap {fmt_mass(bal['evaporated'])} g, swap {fmt_mass(bal['swapWaterMissing'])} g)")
    print(f"Water to add:   {fmt_mass(bal['waterToAdd'])} g ({js_to_fixed(bal['restoreFrac'] * 100, 0)}%)")
    print(
        f"Texture scores: spread={tex['spread']}, chew={tex['chew']}, crisp={tex['crisp']}, brown={tex['brown']}"
    )
    print(f"Profile:        {tex['profile']}")
    for w in bal["warnings"]:
        print(f"Warning: {w}")
    return 0


def _parse_rise_level(raw: str) -> float:
    if raw in RISE_LEVELS:
        return RISE_LEVELS[raw]
    try:
        val = float(raw)
    except ValueError as exc:
        raise ValueError(f"Unknown rise level: {raw}") from exc
    if not math.isfinite(val):
        raise ValueError(f"Unknown rise level: {raw}")
    return val


def _parse_acids(items: Sequence[str] | None) -> dict[str, float]:
    acids: dict[str, float] = {}
    for item in items or []:
        if "=" not in item:
            raise ValueError(f"Invalid --acid entry '{item}'; expected KEY=GRAMS")
        key, val_str = item.split("=", 1)
        key = key.strip()
        try:
            grams = float(val_str.strip())
        except ValueError as exc:
            raise ValueError(f"Invalid gram value in --acid '{item}'") from exc
        if not math.isfinite(grams):
            raise ValueError(f"Invalid gram value in --acid '{item}'")
        acids[key] = acids.get(key, 0.0) + grams
    return acids


def _cmd_leavening(args: argparse.Namespace) -> int:
    if args.list_acids:
        if args.json:
            _print_json({"acids": ACID_NV, "rows": ACID_ROWS})
            return 0
        for key, label, hint in ACID_ROWS:
            print(f"{key:20s}  {label:20s}  NV={ACID_NV[key]:.4g}  ({hint})")
        print(f"{'natural cocoa':20s}  {'Natural cocoa':20s}  NV={ACID_NV['natural cocoa']:.4g}")
        print(f"{'dutch cocoa':20s}  {'Dutch-process cocoa':20s}  NV={ACID_NV['dutch cocoa']:.4g}")
        return 0

    rise_level = _parse_rise_level(args.rise)
    acids_g = _parse_acids(args.acid)
    result = analyze_mix(
        {
            "flourG": args.flour_g,
            "flourType": args.flour_type,
            "cocoaG": args.cocoa_g,
            "cocoaType": args.cocoa_type,
            "acidsG": acids_g,
            "riseLevel": rise_level,
            "extraPer100": args.extra_per_100,
            "pubSodaG": args.pub_soda_g,
            "pubPowderG": args.pub_powder_g,
        }
    )
    if args.json:
        _print_json(result)
        return 0

    plan = result["plan"]
    print(f"Flour total:   {fmt_grams(result['total'])} g")
    print(f"Baking soda:   {fmt_mass(plan['soda_g'])} g ({spoon_eighths(plan['soda_tsp'])})")
    print(f"Baking powder: {fmt_mass(plan['powder_g'])} g ({spoon_eighths(plan['powder_tsp'])})")
    print(f"Acid demand:   {fmt_mass(plan['acid_demand_g'])} g soda")
    if plan["built_in_powder_g"] > 0:
        print(f"Built-in SR:   {fmt_mass(plan['built_in_powder_g'])} g powder")
    if plan["over_target_g"] > 0:
        print(f"Over target:   +{fmt_mass(plan['over_target_g'])} g powder-equiv")
    if result["published"] is not None:
        pub = result["published"]
        lift = "-" if pub["lift_powder_equiv_per_100g_flour"] is None else js_to_fixed(pub["lift_powder_equiv_per_100g_flour"], 2)
        print(
            f"Published:     leftover soda {fmt_mass(pub['leftover_soda_g'])} g "
            f"({pub['unreactedPctOfSoda']}% unreacted), lift {lift} g/100g"
        )
    for w in result["warnings"]:
        print(f"Warning: {w}")
    return 0


def _cmd_spoon(args: argparse.Namespace) -> int:
    if args.list:
        if args.json:
            _print_json(GRAMS_PER_TSP)
            return 0
        for k, v in GRAMS_PER_TSP.items():
            print(f"{k:14s}  {v} g/tsp")
        return 0

    if args.grams is None:
        raise ValueError("Provide GRAMS (or use --list)")
    if args.eighths:
        approx = spoon_eighths(args.grams)
        if args.json:
            _print_json({"tsp": args.grams, "approx": approx})
        else:
            print(approx)
        return 0

    approx = approx_spoon(args.grams, args.kind)
    if args.json:
        _print_json({"grams": args.grams, "kind": args.kind, "approx": approx})
    else:
        print(approx)
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build the argparse parser for baking-calculators."""
    parser = argparse.ArgumentParser(
        prog="baking-calculators",
        description="Pure-math baking calculators (scaling, pans, reductions, altitude, fat phase, leavening, spoons).",
    )
    parser.add_argument("--json", action="store_true", default=False, help="Output full JSON instead of text.")
    sub = parser.add_subparsers(dest="command", required=True)

    json_flag = dict(action="store_true", default=argparse.SUPPRESS, help="Output full JSON instead of text.")

    # formulas
    p_formulas = sub.add_parser("formulas", help="List built-in example formulas.")
    p_formulas.add_argument("--json", **json_flag)
    p_formulas.set_defaults(func=_cmd_formulas)

    # scale
    p_scale = sub.add_parser("scale", help="Scale a built-in or JSON formula.")
    p_scale.add_argument("--json", **json_flag)
    src = p_scale.add_mutually_exclusive_group(required=True)
    src.add_argument("--formula", metavar="ID", help="Built-in example formula id.")
    src.add_argument("--file", metavar="PATH", help="Path to a formula JSON file.")
    mode = p_scale.add_mutually_exclusive_group()
    mode.add_argument("--scale", type=_finite_float, metavar="X", help="Scale multiplier.")
    mode.add_argument("--flour-g", type=_finite_float, metavar="G", help="Target flour base mass in grams.")
    mode.add_argument("--yield", dest="yield_units", type=_finite_float, metavar="N", help="Target number of portions.")
    p_scale.add_argument("--unit-g", type=_finite_float, metavar="G", help="Portion mass in grams (defaults to formula unitG).")
    p_scale.add_argument("--text", action="store_true", help="Print plain-text clipboard format.")
    p_scale.set_defaults(func=_cmd_scale)

    # pan
    p_pan = sub.add_parser("pan", help="Compare pan volumes and depths, or list pans.")
    p_pan.add_argument("--json", **json_flag)
    p_pan.add_argument("--list", action="store_true", help="List available pan ids.")
    p_pan.add_argument("--from", dest="from_id", metavar="ID", help="Original pan id.")
    p_pan.add_argument("--from-count", type=_finite_float, default=1, metavar="N", help="Original pan count (default 1).")
    p_pan.add_argument("--to", dest="to_id", metavar="ID", help="Target pan id.")
    p_pan.add_argument("--to-count", type=_finite_float, default=1, metavar="N", help="Target pan count (default 1).")
    p_pan.set_defaults(func=_cmd_pan)

    # reduction
    p_red = sub.add_parser("reduction", help="Compute reduction tare weight and concentration.")
    p_red.add_argument("--json", **json_flag)
    p_red.add_argument("--list", action="store_true", help="List reduction presets.")
    p_red.add_argument("--preset", metavar="ID", help="Use a built-in reduction preset.")
    p_red.add_argument("--pot-g", type=_finite_float, default=0.0, metavar="G", help="Empty pan mass in grams (default 0).")
    p_red.add_argument("--raw-g", type=_finite_float, metavar="G", help="Starting ingredient mass in grams.")
    p_red.add_argument("--target-g", type=_finite_float, metavar="G", help="Target reduced mass in grams.")
    p_red.set_defaults(func=_cmd_reduction)

    # altitude
    p_alt = sub.add_parser("altitude", help="High-altitude recipe and leavener adjustments.")
    p_alt.add_argument("--json", **json_flag)
    p_alt.add_argument("--feet", type=_finite_float, required=True, metavar="FT", help="Elevation in feet.")
    p_alt.add_argument("--oven-f", type=_finite_float, default=350.0, metavar="F", help="Sea-level oven temp in F (default 350).")
    p_alt.add_argument("--flour-g", type=_finite_float, default=250.0, metavar="G", help="Sea-level flour mass in g (default 250).")
    p_alt.add_argument("--powder-g", type=_finite_float, default=0.0, metavar="G", help="Sea-level baking powder in g (default 0).")
    p_alt.add_argument("--soda-g", type=_finite_float, default=0.0, metavar="G", help="Sea-level baking soda in g (default 0).")
    p_alt.add_argument("--sugar-g", type=_finite_float, default=0.0, metavar="G", help="Sea-level sugar in g (default 0).")
    p_alt.add_argument("--liquid-g", type=_finite_float, default=0.0, metavar="G", help="Sea-level liquid in g (default 0).")
    p_alt.add_argument("--leaveners", choices=["powder", "both"], default="powder", help="Leaveners to cut (default powder).")
    p_alt.add_argument(
        "--leavener-tsp",
        type=_finite_float,
        metavar="TSP",
        help="Directly compute adjusted leavener teaspoons for a sea-level tsp amount.",
    )
    p_alt.set_defaults(func=_cmd_altitude)

    # fat-phase
    p_fat = sub.add_parser("fat-phase", help="Butter phase water/fat balance and cookie texture prediction.")
    p_fat.add_argument("--json", **json_flag)
    p_fat.add_argument("--butter-g", type=_finite_float, default=227.0, metavar="G", help="Baseline butter mass in g (default 227).")
    p_fat.add_argument("--butter-type", choices=[b["id"] for b in BUTTER_TYPES], default="us", help="Butter type (default us).")
    p_fat.add_argument("--phase", choices=list(PHASES.keys()), default="brown", help="Butter heating phase (default brown).")
    p_fat.add_argument("--restore-frac", type=_finite_float, default=0.72, metavar="F", help="Fraction of lost water to restore 0..1 (default 0.72).")
    p_fat.add_argument("--swap-type", choices=[s["id"] for s in SWAP_FATS], default="none", help="Secondary fat swap (default none).")
    p_fat.add_argument("--swap-pct", type=_finite_float, default=0.0, metavar="PCT", help="Percent of butter replaced 0..100 (default 0).")
    p_fat.add_argument("--swap-mode", choices=["fatEq", "mass1to1"], default="fatEq", help="Swap mode (default fatEq).")
    p_fat.add_argument("--brown-sugar-pct", type=_finite_float, default=50.0, metavar="PCT", help="Brown sugar share 0..100 (default 50).")
    p_fat.add_argument("--oven-f", type=_finite_float, default=350.0, metavar="F", help="Oven temp in F (default 350).")
    p_fat.add_argument("--chill-min", type=_finite_float, default=0.0, metavar="MIN", help="Dough chill time in minutes (default 0).")
    p_fat.add_argument("--flour", choices=[f["id"] for f in FLOUR_PROFILES], default="ap", help="Flour profile (default ap).")
    p_fat.set_defaults(func=_cmd_fat_phase)

    # leavening
    p_leav = sub.add_parser("leavening", help="Estimate baking soda and baking powder for a dry mix.")
    p_leav.add_argument("--json", **json_flag)
    p_leav.add_argument("--list-acids", action="store_true", help="List supported acid ingredient keys.")
    p_leav.add_argument("--flour-g", type=_finite_float, default=250.0, metavar="G", help="Flour mass in g (default 250).")
    p_leav.add_argument("--flour-type", choices=["ap", "bread", "cake", "ww", "sr"], default="ap", help="Flour type (default ap).")
    p_leav.add_argument("--cocoa-g", type=_finite_float, default=0.0, metavar="G", help="Cocoa mass in g (default 0).")
    p_leav.add_argument("--cocoa-type", choices=["natural cocoa", "dutch cocoa"], default="natural cocoa", help="Cocoa type.")
    p_leav.add_argument("--acid", action="append", metavar="KEY=GRAMS", help="Acid ingredient and grams (repeatable).")
    p_leav.add_argument("--rise", default="cake", metavar="LEVEL", help="Rise level: cookie, cake, biscuit, or number (default cake).")
    p_leav.add_argument("--extra-per-100", type=_finite_float, default=0.0, metavar="G", help="Extra soda g per 100 g flour (default 0).")
    p_leav.add_argument("--pub-soda-g", type=_finite_float, default=0.0, metavar="G", help="Published recipe baking soda in g (default 0).")
    p_leav.add_argument("--pub-powder-g", type=_finite_float, default=0.0, metavar="G", help="Published recipe baking powder in g (default 0).")
    p_leav.set_defaults(func=_cmd_leavening)

    # spoon
    p_spoon = sub.add_parser("spoon", help="Approximate household spoon measure from grams.")
    p_spoon.add_argument("--json", **json_flag)
    p_spoon.add_argument("--list", action="store_true", help="List known ingredient kinds and g/tsp.")
    p_spoon.add_argument("grams", nargs="?", type=_finite_float, help="Mass in grams (or teaspoons with --eighths).")
    p_spoon.add_argument("--kind", default=None, help="Ingredient kind (e.g. salt, soda, powder, yeast).")
    p_spoon.add_argument("--eighths", action="store_true", help="Treat input as teaspoons and format in eighth-tsp steps.")
    p_spoon.set_defaults(func=_cmd_spoon)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point returning process exit code (0 on success, 2 on invalid input)."""
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 2
    try:
        return args.func(args)
    except ValueError as exc:
        return _err(str(exc))
    except (TypeError, KeyError, AttributeError) as exc:
        return _err(f"invalid input ({type(exc).__name__}: {exc})")
