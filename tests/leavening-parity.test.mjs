// The page runs the JavaScript engine; reference/leavening.py is an independent implementation of the
// same method. This test runs both on the same inputs and requires matching numbers.
import test from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import path from "node:path";
import { leaveningPlan, checkPublished, ACID_NV } from "../public/js/core/leavening.js";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const py = ["python3", "python"].find((cmd) => spawnSync(cmd, ["--version"]).status === 0);

const keys = Object.keys(ACID_NV);
const cases = [];
let seed = 12345; // small deterministic generator, so failures reproduce
const rnd = () => (seed = (seed * 1664525 + 1013904223) % 4294967296) / 4294967296;
for (let i = 0; i < 200; i++) {
  const acids = {};
  for (const k of keys) if (rnd() < 0.3) acids[k] = Math.round(rnd() * 400 * 10) / 10;
  cases.push({
    flour: Math.round(rnd() * 800), acids, rise: i % 3 === 0 ? ["cookie", "cake", "biscuit"][i % 9 / 3] : Math.round(rnd() * 60) / 10,
    selfRising: rnd() < 0.2 ? Math.round(rnd() * 500) : 0, extraSoda: rnd() < 0.3 ? Math.round(rnd() * 30) / 10 : 0,
    pubSoda: Math.round(rnd() * 80) / 10, pubPowder: Math.round(rnd() * 100) / 10,
  });
}
cases.push({ flour: 0, acids: {}, rise: "cake", pubSoda: 1, pubPowder: 1 });

test("JavaScript and Python leavening engines agree", { skip: py ? false : "python not installed" }, () => {
  const run = spawnSync(py, [path.join(root, "reference", "leavening.py"), "--json"], { input: JSON.stringify(cases), encoding: "utf8" });
  assert.equal(run.status, 0, run.stderr);
  const expected = JSON.parse(run.stdout);
  assert.equal(expected.length, cases.length);
  cases.forEach((c, i) => {
    const plan = leaveningPlan(c.flour, c.acids, c.rise, c.selfRising || 0, c.extraSoda || 0);
    for (const [k, v] of Object.entries(expected[i].plan)) assert.ok(Math.abs(plan[k] - v) < 1e-9, "case " + i + " plan." + k + ": " + plan[k] + " vs " + v);
    const chk = checkPublished(c.flour + (c.selfRising || 0), c.acids, c.pubSoda, c.pubPowder);
    for (const [k, v] of Object.entries(expected[i].check)) {
      if (v === null) assert.equal(chk[k], null, "case " + i + " check." + k);
      else assert.ok(Math.abs(chk[k] - v) < 1e-9, "case " + i + " check." + k);
    }
  });
});
