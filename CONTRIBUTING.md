# Contributing

Thanks for helping with Baking Calculators. The calculation code exists twice, once for the browser and once as a Python package, and the two must never drift apart.

## The sync rule

Any change to a formula, constant, preset table, clamp, rounding rule, unit conversion, warning or label text must update **both**:

- `public/js/core/` (JavaScript, used by the web pages), and
- `python/src/baking_calculators/` (Python package and CLI)

in the same commit, and must pass the cross-language parity test:

```bash
python3 -m pytest python/tests/test_js_parity.py
```

The parity test runs the real JavaScript modules under Node and the Python port on the same generated vectors and fails on any difference. If you add a new exported function or constant, port it, add it to the vector lists in `python/tests/test_js_parity.py` (the test also fails if a JavaScript export has no Python counterpart), and add unit tests on both sides.

`reference/leavening.py` is a separate, readable implementation of the leavening method used by `tests/leavening-parity.test.mjs`; keep it in agreement with the leavening constants too.

## Porting conventions

- JavaScript names become snake_case in Python; constants keep their UPPER_CASE names.
- Data stays as plain dicts and lists with the JavaScript key names (`unitG`, `volumeRatio`, `soda_g`).
- A JavaScript `RangeError` becomes a Python `ValueError` with the identical message.
- Match JavaScript numerics: `Math.round` rounds halves toward +Infinity, `toFixed` rounds the exact binary value half up, `parseFloat` reads a numeric prefix, and division by zero gives Infinity or NaN instead of raising. Use the `js_*` helpers in `util.py` instead of `round()`, `format()` or `float()`.
- Keep floating-point expressions in the same order as the JavaScript so results match exactly.
- The Python package has no runtime dependencies. Keep it that way.

## Known deviations (deliberate)

The parity contract covers numbers, `NaN`/`Infinity`, `None` (JS `null`), keys missing from an input dict (JS `undefined`) and numeric strings where JavaScript would convert them. These cases are not reproduced:

- A numeric string passed to a parameter that JavaScript adds with `+` (JavaScript concatenates, for example `"100" + 0` is `"1000"`; Python adds).
- Non-number types (strings, booleans) passed as the scale to `formula_to_text` (JavaScript throws a `TypeError`).
- JavaScript's inherited-property lookups (`PHASES["constructor"]`, `GRAMS_PER_TSP["toString"]`): Python raises `ValueError` or returns "weigh (g)", which is the intended behavior.
- A missing input key that JavaScript would return as `undefined` is returned as `None` by `altitude_adjust`.

## Before you open a pull request

```bash
npm test                     # JavaScript unit tests
npm run test:e2e             # headless-browser tests (needs Chrome)
python3 -m pytest python/tests    # Python unit tests and the JS/Python parity test
```

## License

By contributing you agree that your contribution is licensed under the Apache License 2.0 (see [LICENSE](LICENSE)). Keep the [NOTICE](NOTICE) file intact.
