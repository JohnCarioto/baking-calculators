# baking-calculators

Zero-dependency Python library and CLI for baking math calculations:

- **Formula scaling** (`scaler`): baker's-percentage scaling, flour/yield targeting, browned-butter evaporation accounting, and plain-text export.
- **Baking physics** (`physics`): pan volume/depth/area conversion, reduction tare targets, and high-altitude adjustments.
- **Fat phase & texture** (`fat_phase`): butter heating phase water loss, water restoration, fat swaps, and directional cookie texture heuristics.
- **Leavening estimator** (`leavening`): acid neutralization soda demand, baking powder sizing, self-rising flour credits, and published recipe checks.
- **Nutrition calculator** (`nutrition`): per-100 g reference table, per-serving/per-100 g/batch totals, FDA-style %DV, browned-butter evaporation, and macro calorie splits.
- **Flour protein blender** (`protein_blender`): two-component flour blend solver with structured error reporting and cornstarch/vital wheat gluten notes.
- **Chocolate cacao rebalancer** (`cacao_rebalancer`): cacao percentage swap mass balance locking cocoa butter and non-fat cocoa solids.
- **Desired dough temperature & ice** (`ddt`): 3-factor / 4-factor mix-water temperature, °F/°C conversion, and latent-heat ice-water splits.
- **Preferment baker's %** (`preferment`): Stage 1 preferment and Stage 2 final mix unpacking with negative-flour and negative-water guards.
- **Cake ratio balancer** (`cake_ratio`): practical batter ratio guidelines (sugar-to-flour, egg-to-fat, liquid-to-sugar, baking-powder ceiling) and true hydration.
- **Household spoon approximations** (`spoon`) and numeric/formatting helpers (`util`).

## Requirements

Python 3.10 or newer. No runtime dependencies.

## Usage

### Python API

```python
from baking_calculators import (
    EXAMPLE_FORMULAS,
    scale_formula,
    pan_conversion,
    reduction,
    altitude_adjust,
    butter_balance,
    predict_texture,
    analyze_mix,
    approx_spoon,
)

loaf = EXAMPLE_FORMULAS[0]
scaled = scale_formula(loaf, 1.5, loaf["unitG"])
print(scaled["netDough"], scaled["yieldUnits"])
```

### CLI

```bash
baking-calculators formulas
baking-calculators scale --formula sandwich-loaf --scale 1.5 --text
baking-calculators pan --from loaf-8x4 --from-count 2 --to rect-9x13 --to-count 1
baking-calculators reduction --pot-g 650 --raw-g 355 --target-g 42
baking-calculators altitude --feet 5000 --oven-f 350 --flour-g 250 --powder-g 8 --soda-g 2.3 --sugar-g 200 --liquid-g 150
baking-calculators fat-phase --butter-g 227 --phase brown --restore-frac 0.72
baking-calculators leavening --flour-g 250 --acid buttermilk=245 --rise cake
baking-calculators spoon 6 --kind salt
baking-calculators nutrition --formula creamed-cookies --mode serving
baking-calculators protein-blender --mass-g 280 --target-pct 11.9 --low standard-ap --high bread
baking-calculators cacao --mass-g 200 --from-pct 60 --to-pct 85
baking-calculators ddt --unit F --ddt 76 --room 70 --flour 68 --friction 15
baking-calculators preferment --flour-g 1000 --hydration 72 --pref-share 20 --pref-hydration 100
baking-calculators cake-ratio --style highratio --flour-g 250 --sugar-g 275 --fat-g 125 --eggs-g 150 --liquid-g 200 --powder-g 8
```

Pass `--json` to any subcommand for structured JSON output.

## Running Tests

From the repository root:

```bash
python3 -m pytest python/tests
```

## License

Apache License 2.0 (see `LICENSE` and `NOTICE`).
