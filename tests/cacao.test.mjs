import test from "node:test";
import assert from "node:assert/strict";
import { CACAO_PRESETS, COCOA_BUTTER_FRACTION, NONFAT_COCOA_SOLIDS_FRACTION, rebalanceCacao } from "../public/js/core/cacao.js";

const close = (a, b, eps = 1e-9) => assert.ok(Math.abs(a - b) < eps, a + " != " + b);

test("hand-checked 60% -> 85% rebalance on 200 g chocolate", () => {
  const r = rebalanceCacao({ massG: 200, fromPct: 60, toPct: 85 });
  close(r.targetCacaoG, 120);
  close(r.targetSugarG, 80);
  close(r.newChocolateG, 120 / 0.85);
  close(r.newSugarInChocG, (120 / 0.85) * 0.15);
  close(r.sugarDeltaG, 80 - (120 / 0.85) * 0.15);
  close(r.cocoaButterG, 120 * COCOA_BUTTER_FRACTION);
  close(r.nonfatSolidsG, 120 * NONFAT_COCOA_SOLIDS_FRACTION);
  assert.ok(r.sugarDeltaG > 0);
  assert.deepEqual(r.warnings, []);
});

test("downward swap cuts sugar and identity swap changes nothing", () => {
  const down = rebalanceCacao({ massG: 200, fromPct: 70, toPct: 55 });
  assert.ok(down.newChocolateG > 200);
  assert.ok(down.sugarDeltaG < 0);
  close(down.newChocolateG * 0.55, 140);

  const same = rebalanceCacao({ massG: 250, fromPct: 70, toPct: 70 });
  close(same.newChocolateG, 250);
  close(same.chocolateDeltaG, 0);
  close(same.sugarDeltaG, 0);
});

test("presets, milk-chocolate warning, and strict input validation (no || default)", () => {
  for (const p of CACAO_PRESETS) {
    const r = rebalanceCacao({ massG: 200, fromPct: p.fromPct, toPct: p.toPct });
    close(r.newChocolateG * (p.toPct / 100), r.targetCacaoG);
  }
  const milk = rebalanceCacao({ massG: 200, fromPct: 40, toPct: 70 });
  assert.equal(milk.warnings.length, 1);
  assert.match(milk.warnings[0], /Below 50% cacao/);

  for (const bad of [0, -10, "", NaN, Infinity]) {
    assert.throws(() => rebalanceCacao({ massG: bad, fromPct: 60, toPct: 85 }), RangeError);
    assert.throws(() => rebalanceCacao({ massG: 200, fromPct: bad, toPct: 85 }), RangeError);
    assert.throws(() => rebalanceCacao({ massG: 200, fromPct: 60, toPct: bad }), RangeError);
  }
  assert.throws(() => rebalanceCacao({ massG: 200, fromPct: 29, toPct: 85 }), RangeError);
  assert.throws(() => rebalanceCacao({ massG: 200, fromPct: 60, toPct: 101 }), RangeError);
});
