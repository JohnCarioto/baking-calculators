# baking-calculators

Zero-dependency Python library and CLI for baking math calculations:

- **Formula scaling** (`scaler`): baker's-percentage scaling, flour/yield targeting, browned-butter evaporation accounting, and plain-text export.
- **Baking physics** (`physics`): pan volume/depth/area conversion, reduction tare targets, and high-altitude adjustments.
- **Fat phase & texture** (`fat_phase`): butter heating phase water loss, water restoration, fat swaps, and directional cookie texture heuristics.
- **Leavening estimator** (`leavening`): acid neutralization soda demand, baking powder sizing, self-rising flour credits, and published recipe checks.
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
```

Pass `--json` to any subcommand for structured JSON output.

## Running Tests

From the repository root:

```bash
python3 -m pytest python/tests
```

## License

Apache License 2.0 (see `LICENSE` and `NOTICE`).
