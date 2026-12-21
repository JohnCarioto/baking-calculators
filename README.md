# Baking Calculators

Ten interactive, engineering-minded baking calculators that run entirely in your browser. No build step, no dependencies, no tracking, nothing is sent anywhere.

These are works in progress. If you happen to find mistakes please let me know. I will be updating these as I test various recipes.

| Calculator | What it computes |
| --- | --- |
| **Baker's % Scaler** (`scaler.html`) | Scales a formula by flour weight, target portion count or batch multiplier. Shows baker's percentages, spoon guides, net dough mass, portion yield, and browned-butter steam loss (~15.3% of the butter's mass). Finishes and optional add-ins scale with the batch but stay out of the yield. Ships with four example formulas and an editor for your own. |
| **Baking Physics Toolkit** (`physics.html`) | (1) Pan-to-pan conversion by volume, with depth-based bake-time guidance and an overflow warning. (2) Reduction tare: the scale weight at which to pull a hot pan when reducing stout, liqueur, banana or apples. (3) High-altitude adjustments for oven temperature, bake time, leaveners, flour, sugar and liquid. |
| **Fat Phase & Cookie Texture Tuner** (`fat-phase.html`) | How much water softening, melting or browning removes from butter and how much to add back; fat-equivalent versus 1:1 swaps for shortening, oil, coconut oil and ghee; and a rule-of-thumb model of cookie spread, chew, crispness and browning. |
| **Leavening Calculator** (`leavening.html`) | Baking soda to cancel the acid in your mix (buttermilk, yogurt, brown sugar, molasses, honey, cocoa, cream of tartar, lemon juice, vinegar), then baking powder for the remaining lift, including self-rising flour. Also checks a published recipe's soda against its acids. Every constant is listed with its source on the page. |
| **Nutrition Calculator** (`nutrition.html`) | Per-serving, per-100 g and whole-batch calories, macros, sugar, sodium and FDA-style %DV from a 99-item USDA FoodData Central-style reference table, wired to the built-in generic formulas plus a custom sandbox mode, finish/optional toggles and browned-butter net-weight loss. |
| **Flour Protein Blender** (`protein-blender.html`) | Exact two-component blend weights to hit a target flour protein percentage using cornstarch, cake/pastry/AP/bread/whole-wheat/high-gluten flour or vital wheat gluten. |
| **Chocolate Cacao Rebalancer** (`cacao.html`) | Rebalances chocolate mass and recipe sugar when swapping between 55%, 60%, 70%, 85% and 100% chocolate while locking pure cacao mass and cocoa butter. |
| **Dough Water Temp & Ice (DDT)** (`ddt.html`) | Computes required mix-water temperature (3× straight dough or 4× with preferment) and latent-heat ice-water splits in °F or °C, with impossible-temperature and yeast-safety warnings. |
| **Preferment Baker's %** (`preferment.html`) | Unpacks levain, poolish or biga builds into Stage 1 preferment and Stage 2 final mix weights while preserving overall hydration, flagging negative remaining flour or water. |
| **Cake Ratio Balancer** (`cake-ratio.html`) | Evaluates cake and quick-bread batters against practical sugar-to-flour, egg-to-fat, liquid-to-sugar and 4% baking-powder guidelines, plus true free-water hydration. |

## Run it locally

```bash
npm start            # serves public/ at http://127.0.0.1:8080
```

Or open `public/index.html` through any static file server. (Opening the files directly with `file://` will not work, because browsers block ES modules there.)

## Tests

```bash
npm test             # unit tests for all calculation code (Node 22+ built-in test runner)
npm run test:e2e     # headless Chrome checks of every page; skipped if Chrome is missing
npm run check        # both
python3 -m pytest python/tests   # Python port tests and the JS/Python parity test (Node + pytest)
```

- The calculation code lives in `public/js/core/` as plain functions with no DOM access, so it is tested directly. The page code in `public/js/ui/` only reads inputs and renders results.
- `reference/leavening.py` is a second, readable Python implementation of the leavening method. `tests/leavening-parity.test.mjs` runs both on 200 generated cases and requires matching numbers, which catches drift between them (the hand-computed values in `tests/leavening.test.mjs` check the formulas themselves).
- The end-to-end tests load each page with the real Content-Security-Policy and fail on any console error, CSP violation, broken link, external request, `NaN`/`undefined` in the output, or unescaped HTML. They also feed zero, negative, blank, non-numeric and huge values into the scaler, altitude, pan, fat-phase and leavening inputs.

## Python package and CLI

The same math is also available as a zero-dependency Python package (Python 3.10+) in `python/`. It is a faithful port of `public/js/core/`: same constants, formulas, clamping, rounding and warning text, with the same data shapes (plain dicts and lists, with the JavaScript key names such as `unitG` and `volumeRatio`). JavaScript function names become snake_case (`scaleFormula` is `scale_formula`) and a JavaScript `RangeError` becomes a Python `ValueError` with the same message.

```bash
pip install ./python          # or: cd python && pip install -e ".[dev]"
python3 -m baking_calculators formulas      # same as: baking-calculators formulas
```

```python
from baking_calculators import EXAMPLE_FORMULAS, scale_formula

loaf = EXAMPLE_FORMULAS[0]
print(scale_formula(loaf, 1.5, loaf["unitG"])["netDough"])
```

CLI commands (add `--json` to any of them for structured output; invalid input exits with code 2):

```bash
baking-calculators formulas                                  # list the built-in example formulas
baking-calculators scale --formula sandwich-loaf --scale 1.5 --text
baking-calculators scale --formula creamed-cookies --flour-g 1000
baking-calculators scale --formula creamed-cookies --yield 48 --unit-g 40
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

## Keeping JS and Python in sync

`public/js/core/` and `python/src/baking_calculators/` must always give identical results across all 12 core modules (`util`, `spoon`, `scaler`, `physics`, `fat-phase`/`fat_phase`, `leavening`, `nutrition`, `protein-blender`/`protein_blender`, `cacao`/`cacao_rebalancer`, `ddt`, `preferment`, `cake-ratio`/`cake_ratio`). Any change to a formula, constant, preset, clamp, rounding rule or message in one must be made in the other in the same commit. `python/tests/test_js_parity.py` enforces this: it runs the real `public/js/core/*.js` modules under Node and the Python package on the same several thousand test vectors (all 10 calculators, `spoon` and `util`, plus every exported constant) and fails on any difference in values, keys or thrown error messages. See [CONTRIBUTING.md](CONTRIBUTING.md).

```bash
python3 -m pytest python/tests               # Python unit tests + JS/Python parity (needs Node)
```

## Deploy to Cloudflare Pages

The site is plain static files in `public/`.

- **Dashboard:** create a Pages project from this repository, leave the build command empty, and set the output directory to `public`.
- **CLI:**

  ```bash
  npx wrangler pages deploy public --project-name baking-calculators
  ```

`public/_headers` adds a strict Content-Security-Policy (same-origin scripts and styles only) and a few other security headers. Any other static host works too; reproduce those headers if it supports them.

## How the numbers are chosen

These are rules of thumb for baking, not laboratory results. Weigh ingredients, change one thing at a time and taste the result.

- **High altitude** follows [King Arthur's high-altitude guide](https://www.kingarthurbaking.com/learn/resources/high-altitude-baking) (leavener chart interpolated between its rows; temperature, sugar, liquid and flour rules). By default only baking powder is reduced and baking soda is kept to neutralize the recipe's acid; a toggle applies the chart to both.
- **Leavening** uses neutralizing values, gas yields and spoon weights documented on the page and in `reference/leavening.py`. Natural cocoa and molasses are the least certain inputs.
- **Pan volumes and the cookie texture model** are approximations. The texture scores compare variations of one recipe and have not been validated against measurements.

## Layout

```
public/            the deployable site (HTML, css/, js/core, js/ui, _headers)
reference/         second Python leavening implementation
scripts/serve.mjs  dependency-free static server used by npm start and the tests
tests/             unit tests, parity test, and tests/e2e headless-browser tests
python/            zero-dependency Python port of public/js/core/ (package, CLI, pytest suite and JS/Python parity test)
CONTRIBUTING.md    the JS/Python sync rule and porting conventions
```

## License & Attribution

Licensed under the [Apache License 2.0](LICENSE). Copyright 2026 John Carioto.

Attribution is required. If you redistribute this software, in source or binary form, with or without changes, you must keep the [NOTICE](NOTICE) file (or include its attribution text in your own NOTICE file, or in documentation or a display that ships with your work), as Section 4(d) of the license requires. Modified files must also carry a notice that you changed them (Section 4(b)).
