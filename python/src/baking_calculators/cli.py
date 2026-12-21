# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Command-line interface for baking-calculators."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys
from typing import Any, Sequence

from .cacao_rebalancer import CACAO_PRESETS, rebalance_cacao
from .cake_ratio import CAKE_STYLES, FAT_TYPES, evaluate_cake_ratio
from .ddt import DEFAULT_INPUTS, calculate_ddt
from .fat_phase import (
    BUTTER_TYPES,
    FLOUR_PROFILES,
    PHASES,
    SWAP_FATS,
    butter_balance,
    predict_texture,
)
from .leavening import ACID_NV, ACID_ROWS, RISE_LEVELS, analyze_mix
from .nutrition import (
    EXAMPLE_NUTRITION_FORMULAS,
    INGREDIENTS,
    VIEW_MODES,
    compute_nutrition,
    nutrition_summary_text,
)
from .physics import (
    PANS,
    REDUCTION_PRESETS,
    altitude_adjust,
    altitude_band,
    leavener_at_altitude,
    pan_conversion,
    reduction,
)
from .preferment import PREFERMENT_PRESETS, calculate_preferment
from .protein_blender import FLOURS, blend_flour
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
from .util import fmt_grams, fmt_mass, js_round, js_to_fixed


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


def _parse_nutrition_items(raw_items: Sequence[str] | None) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for raw in raw_items or []:
        if "=" not in raw:
            raise ValueError(f"Invalid --item entry '{raw}'; expected KEY=GRAMS[:TAG]")
        key, rest = raw.split("=", 1)
        key = key.strip()
        if ":" in rest:
            grams_str, tag = rest.split(":", 1)
            tag = tag.strip()
        else:
            grams_str, tag = rest, ""
        try:
            grams = float(grams_str.strip())
        except ValueError as exc:
            raise ValueError(f"Invalid gram value in --item '{raw}'") from exc
        if not math.isfinite(grams):
            raise ValueError(f"Invalid gram value in --item '{raw}'")
        out.append({"key": key, "grams": grams, "tag": tag})
    return out


def _cmd_nutrition(args: argparse.Namespace) -> int:
    if args.list_ingredients:
        if args.json:
            _print_json(INGREDIENTS)
            return 0
        for key, d in INGREDIENTS.items():
            print(f"{key:22s}  {d['name']:42s}  {d['kcal']:>4g} kcal/100g  ({d['category']})")
        return 0

    if args.list_formulas:
        if args.json:
            _print_json(EXAMPLE_NUTRITION_FORMULAS)
            return 0
        for f in EXAMPLE_NUTRITION_FORMULAS:
            print(f"{f['id']:22s}  {f['name']} ({f['servings']} {f['unit']}s)")
        return 0

    name = "Custom Formula"
    unit = "serving"
    items: list[dict[str, Any]] = []
    servings = args.servings

    if args.formula:
        hit = next((f for f in EXAMPLE_NUTRITION_FORMULAS if f["id"] == args.formula), None)
        if not hit:
            raise ValueError(f"Unknown formula id: {args.formula}")
        name = hit["name"]
        unit = hit["unit"]
        items.extend(hit["items"])
        if servings is None:
            servings = hit["servings"]

    if args.item:
        items.extend(_parse_nutrition_items(args.item))

    if not items:
        raise ValueError("Specify --formula ID or at least one --item KEY=GRAMS[:TAG] (or --list-ingredients / --list-formulas)")

    if servings is None:
        servings = 1

    result = compute_nutrition(
        items,
        {
            "multiplier": args.multiplier,
            "servings": servings,
            "viewMode": args.mode,
            "includeFinish": args.include_finish,
            "includeOptional": args.include_optional,
        },
    )
    if args.json:
        _print_json(result)
        return 0

    print(nutrition_summary_text(name, unit, result))
    dv = result["dailyValues"]
    mc = result["macroCalories"]
    print(
        f"%DV: Fat {dv['fat']}% | Sat {dv['sat']}% | Chol {dv['chol']}% | Na {dv['sod']}% | "
        f"Carb {dv['carb']}% | Fiber {dv['fib']}% | Added Sug {dv['addSug']}% | Prot {dv['prot']}%"
    )
    print(f"Macro kcal split: Fat {mc['fatPct']}% | Carb {mc['carbPct']}% | Prot {mc['protPct']}%")
    for w in result["warnings"]:
        print(f"Warning: {w}")
    return 0


def _cmd_protein_blender(args: argparse.Namespace) -> int:
    if args.list_flours:
        if args.json:
            _print_json(FLOURS)
            return 0
        for f in FLOURS:
            print(f"{f['id']:20s}  {f['name']}")
        return 0

    result = blend_flour(
        {
            "totalMassG": args.mass_g,
            "targetProteinPct": args.target_pct,
            "lowId": args.low,
            "highId": args.high,
        }
    )
    if not result["ok"]:
        raise ValueError(result["error"])
    if args.json:
        _print_json(result)
        return 0

    print(
        f"Target: {js_to_fixed(result['targetProteinPct'], 1)}% protein "
        f"(total {js_to_fixed(result['totalMassG'], 0)} g)"
    )
    print(
        f"Low:    {result['low']['name']:42s} {js_to_fixed(result['lowMassG'], 1):>8s} g "
        f"({js_to_fixed(result['lowPct'], 1)}%)"
    )
    print(
        f"High:   {result['high']['name']:42s} {js_to_fixed(result['highMassG'], 1):>8s} g "
        f"({js_to_fixed(result['highPct'], 1)}%)"
    )
    print(f"Note:   {result['note']}")
    for w in result["warnings"]:
        print(f"Warning: {w}")
    return 0


def _cmd_cacao(args: argparse.Namespace) -> int:
    if args.list_presets:
        if args.json:
            _print_json(CACAO_PRESETS)
            return 0
        for p in CACAO_PRESETS:
            print(f"{p['id']:12s}  {p['label']}")
        return 0

    result = rebalance_cacao({"massG": args.mass_g, "fromPct": args.from_pct, "toPct": args.to_pct})
    if args.json:
        _print_json(result)
        return 0

    sign = "+" if result["sugarDeltaG"] >= 0 else ""
    print(f"Original:     {js_to_fixed(result['massG'], 0)} g at {js_to_fixed(result['fromPct'], 0)}% cacao")
    print(f"Use instead:  {js_to_fixed(result['newChocolateG'], 0)} g at {js_to_fixed(result['toPct'], 0)}% cacao")
    print(f"Sugar adjust: {sign}{js_to_fixed(result['sugarDeltaG'], 0)} g")
    print(
        f"Pure cacao:   {js_to_fixed(result['targetCacaoG'], 1)} g "
        f"({js_to_fixed(result['cocoaButterG'], 1)} g cocoa butter, {js_to_fixed(result['nonfatSolidsG'], 1)} g solids)"
    )
    for w in result["warnings"]:
        print(f"Warning: {w}")
    return 0


def _cmd_ddt(args: argparse.Namespace) -> int:
    unit = args.unit
    defaults = DEFAULT_INPUTS[unit]
    use_pref = args.use_preferment or (args.preferment is not None)
    payload: dict[str, Any] = {
        "unit": unit,
        "ddt": defaults["ddt"] if args.ddt is None else args.ddt,
        "room": defaults["room"] if args.room is None else args.room,
        "flour": defaults["flour"] if args.flour is None else args.flour,
        "friction": defaults["friction"] if args.friction is None else args.friction,
        "usePreferment": use_pref,
        "preferment": defaults["preferment"] if args.preferment is None else args.preferment,
        "waterG": defaults["waterG"] if args.water_g is None else args.water_g,
        "tap": defaults["tap"] if args.tap is None else args.tap,
    }
    result = calculate_ddt(payload)
    if args.json:
        _print_json(result)
        return 0

    alt = f"{js_to_fixed(result['requiredWaterC'], 1)}\u00b0C" if unit == "F" else f"{js_to_fixed(result['requiredWaterF'], 1)}\u00b0F"
    print(f"Required mix water: {js_to_fixed(result['requiredWater'], 1)}\u00b0{unit} ({alt}) [{result['factor']}\u00d7 factor]")
    print(f"Status:             {result['statusText']}")
    if result["iceStatus"] == "use_ice":
        print(
            f"Ice-water split:    {js_round(result['iceG'])} g ice + {js_round(result['tapWaterG'])} g tap water "
            f"(total {js_to_fixed(result['waterG'], 0)} g)"
        )
    elif result["iceStatus"] == "no_ice":
        print("Ice-water split:    No ice needed")
    else:
        print(f"Ice-water split:    Unavailable ({result['iceStatus']})")
    for w in result["warnings"]:
        print(f"Warning: {w}")
    return 0


def _cmd_preferment(args: argparse.Namespace) -> int:
    if args.list_presets:
        if args.json:
            _print_json(PREFERMENT_PRESETS)
            return 0
        for p in PREFERMENT_PRESETS:
            print(f"{p['id']:16s}  {p['label']}")
        return 0

    result = calculate_preferment(
        {
            "totalFlourG": args.flour_g,
            "overallHydrationPct": args.hydration,
            "saltPct": args.salt_pct,
            "yeastPct": args.yeast_pct,
            "prefermentFlourPct": args.pref_share,
            "prefermentHydrationPct": args.pref_hydration,
        }
    )
    if args.json:
        _print_json(result)
        return 0

    print(f"Total dough:     {js_round(result['totalDoughG'])} g (100% F, {result['overallHydrationPct']}% W, {result['saltPct']}% salt)")
    print(
        f"Stage 1 (pref):  {js_to_fixed(result['prefermentFlourG'], 0)} g flour + "
        f"{js_to_fixed(result['prefermentWaterG'], 0)} g water = {js_to_fixed(result['prefermentTotalG'], 0)} g "
        f"(seed starter ~{js_to_fixed(result['seedStarterG'], 0)} g)"
    )
    print(
        f"Stage 2 (final): {js_to_fixed(result['remainingFlourG'], 0)} g flour + "
        f"{js_to_fixed(result['remainingWaterG'], 0)} g water + {js_to_fixed(result['prefermentTotalG'], 0)} g preferment + "
        f"{js_to_fixed(result['totalSaltG'], 1)} g salt"
        + (f" + {js_to_fixed(result['totalYeastG'], 1)} g yeast" if result["totalYeastG"] > 0 else "")
    )
    for w in result["warnings"]:
        print(f"Warning: {w}")
    return 0


def _cmd_cake_ratio(args: argparse.Namespace) -> int:
    result = evaluate_cake_ratio(
        {
            "style": args.style,
            "flourG": args.flour_g,
            "sugarG": args.sugar_g,
            "fatG": args.fat_g,
            "eggsG": args.eggs_g,
            "liquidG": args.liquid_g,
            "bakingPowderG": args.powder_g,
            "fatType": args.fat_type,
        }
    )
    if args.json:
        _print_json(result)
        return 0

    print(f"Style:      {result['style']['label']} ({result['fatType']['label']})")
    print(f"Score:      {result['passCount']} / {result['totalChecks']}")
    print(
        f"Hydration:  {js_to_fixed(result['trueHydrationPct'], 0)}% "
        f"({js_round(result['totalFreeLiquidG'])} g free water) | Sugar {js_to_fixed(result['sugarPct'], 0)}% | "
        f"Fat {js_to_fixed(result['fatPct'], 0)}% | BP {js_to_fixed(result['bakingPowderPct'], 2)}%"
    )
    for c in result["checks"]:
        badge = "PASS" if c["ok"] else "FLAG"
        print(f"  [{badge}] {c['name']}: {c['val']} -- {c['msg']}")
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

    # nutrition
    p_nut = sub.add_parser("nutrition", help="Estimate recipe nutrition, FDA %DV, and macro splits.")
    p_nut.add_argument("--json", **json_flag)
    p_nut.add_argument("--list-ingredients", action="store_true", help="List available ingredient keys.")
    p_nut.add_argument("--list-formulas", action="store_true", help="List built-in example formulas.")
    p_nut.add_argument("--formula", metavar="ID", help="Built-in example formula id.")
    p_nut.add_argument("--item", action="append", metavar="KEY=GRAMS[:TAG]", help="Ingredient entry (repeatable; optional tag bb/finish/optional).")
    p_nut.add_argument("--multiplier", type=_finite_float, default=1.0, metavar="X", help="Batch multiplier (default 1).")
    p_nut.add_argument("--servings", type=_finite_float, default=None, metavar="N", help="Servings per batch.")
    p_nut.add_argument("--mode", choices=VIEW_MODES, default="serving", help="Display mode (default serving).")
    p_nut.add_argument("--include-finish", action=argparse.BooleanOptionalAction, default=True, help="Include finish items (default true).")
    p_nut.add_argument("--include-optional", action=argparse.BooleanOptionalAction, default=False, help="Include optional items (default false).")
    p_nut.set_defaults(func=_cmd_nutrition)

    # protein-blender
    p_pb = sub.add_parser("protein-blender", help="Blend two flours to reach a target protein percentage.")
    p_pb.add_argument("--json", **json_flag)
    p_pb.add_argument("--list-flours", action="store_true", help="List available flour ids.")
    p_pb.add_argument("--mass-g", type=_finite_float, default=280.0, metavar="G", help="Total flour mass in g (default 280).")
    p_pb.add_argument("--target-pct", type=_finite_float, default=11.9, metavar="PCT", help="Target protein percentage (default 11.9).")
    p_pb.add_argument("--low", default="standard-ap", metavar="ID", help="Lower-protein flour id (default standard-ap).")
    p_pb.add_argument("--high", default="bread", metavar="ID", help="Higher-protein flour id (default bread).")
    p_pb.set_defaults(func=_cmd_protein_blender)

    # cacao
    p_cac = sub.add_parser("cacao", help="Rebalance chocolate weight and sugar when swapping cacao percentages.")
    p_cac.add_argument("--json", **json_flag)
    p_cac.add_argument("--list-presets", action="store_true", help="List common cacao swap presets.")
    p_cac.add_argument("--mass-g", type=_finite_float, default=200.0, metavar="G", help="Recipe chocolate mass in g (default 200).")
    p_cac.add_argument("--from-pct", type=_finite_float, default=60.0, metavar="PCT", help="Original chocolate cacao %% (default 60).")
    p_cac.add_argument("--to-pct", type=_finite_float, default=85.0, metavar="PCT", help="Target chocolate cacao %% (default 85).")
    p_cac.set_defaults(func=_cmd_cacao)

    # ddt
    p_ddt = sub.add_parser("ddt", help="Desired dough temperature (DDT) water temperature and ice split.")
    p_ddt.add_argument("--json", **json_flag)
    p_ddt.add_argument("--unit", choices=["F", "C"], default="F", help="Temperature unit F or C (default F).")
    p_ddt.add_argument("--ddt", type=_finite_float, default=None, metavar="T", help="Desired dough temperature.")
    p_ddt.add_argument("--room", type=_finite_float, default=None, metavar="T", help="Room temperature.")
    p_ddt.add_argument("--flour", type=_finite_float, default=None, metavar="T", help="Flour temperature.")
    p_ddt.add_argument("--friction", type=_finite_float, default=None, metavar="T", help="Mixer friction factor.")
    p_ddt.add_argument("--use-preferment", action="store_true", help="Use 4-factor formula with preferment.")
    p_ddt.add_argument("--preferment", type=_finite_float, default=None, metavar="T", help="Preferment temperature (enables 4-factor mode).")
    p_ddt.add_argument("--water-g", type=_finite_float, default=None, metavar="G", help="Total mix water mass in g (default 350).")
    p_ddt.add_argument("--tap", type=_finite_float, default=None, metavar="T", help="Cold tap water temperature.")
    p_ddt.set_defaults(func=_cmd_ddt)

    # preferment
    p_pref = sub.add_parser("preferment", help="Unpack preferment (levain/poolish/biga) and final mix weights.")
    p_pref.add_argument("--json", **json_flag)
    p_pref.add_argument("--list-presets", action="store_true", help="List preferment presets.")
    p_pref.add_argument("--flour-g", type=_finite_float, default=1000.0, metavar="G", help="Total flour mass in g (default 1000).")
    p_pref.add_argument("--hydration", type=_finite_float, default=72.0, metavar="PCT", help="Overall hydration %% (default 72).")
    p_pref.add_argument("--salt-pct", type=_finite_float, default=2.0, metavar="PCT", help="Salt %% of total flour (default 2.0).")
    p_pref.add_argument("--yeast-pct", type=_finite_float, default=0.0, metavar="PCT", help="Commercial yeast %% of total flour (default 0.0).")
    p_pref.add_argument("--pref-share", type=_finite_float, default=20.0, metavar="PCT", help="Preferment flour share %% (default 20).")
    p_pref.add_argument("--pref-hydration", type=_finite_float, default=100.0, metavar="PCT", help="Preferment hydration %% (default 100).")
    p_pref.set_defaults(func=_cmd_preferment)

    # cake-ratio
    p_cake = sub.add_parser("cake-ratio", help="Audit cake and quick-bread batter ratios against practical guidelines.")
    p_cake.add_argument("--json", **json_flag)
    p_cake.add_argument("--style", choices=list(CAKE_STYLES.keys()), default="highratio", help="Cake style (default highratio).")
    p_cake.add_argument("--flour-g", type=_finite_float, default=250.0, metavar="G", help="Flour mass in g (default 250).")
    p_cake.add_argument("--sugar-g", type=_finite_float, default=275.0, metavar="G", help="Sugar mass in g (default 275).")
    p_cake.add_argument("--fat-g", type=_finite_float, default=125.0, metavar="G", help="Fat mass in g (default 125).")
    p_cake.add_argument("--eggs-g", type=_finite_float, default=150.0, metavar="G", help="Whole eggs mass in g (default 150).")
    p_cake.add_argument("--liquid-g", type=_finite_float, default=200.0, metavar="G", help="Added liquid mass in g (default 200).")
    p_cake.add_argument("--powder-g", type=_finite_float, default=8.0, metavar="G", help="Baking powder mass in g (default 8.0).")
    p_cake.add_argument("--fat-type", choices=list(FAT_TYPES.keys()), default="butter", help="Fat type (default butter).")
    p_cake.set_defaults(func=_cmd_cake_ratio)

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
