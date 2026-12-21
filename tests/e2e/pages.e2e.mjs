// End-to-end checks in headless Chrome against the real static site (with its Content-Security-Policy).
// Skipped automatically when Chrome is not installed. Set CHROME_BIN to point at a specific binary.
import test, { before, after } from "node:test";
import assert from "node:assert/strict";
import { startServer } from "../../scripts/serve.mjs";
import { findChrome, launchBrowser, openPage } from "./cdp.mjs";
import { DEFAULT_INPUTS, calculateDdt } from "../../public/js/core/ddt.js";
import { INGREDIENTS } from "../../public/js/core/nutrition.js";

const chrome = findChrome();
const skip = chrome ? false : "Chrome not found";
let srv;
let browser;
before(async () => {
  if (skip) return;
  srv = await startServer(0);
  browser = await launchBrowser(chrome);
});
after(async () => {
  await browser?.close();
  srv?.server.close();
});

const PAGES = [
  "index.html",
  "scaler.html",
  "physics.html",
  "fat-phase.html",
  "leavening.html",
  "nutrition.html",
  "protein-blender.html",
  "cacao.html",
  "ddt.html",
  "preferment.html",
  "cake-ratio.html",
];

async function page(name) {
  return openPage(browser, srv.url + "/" + name);
}

// Helpers evaluated inside the page.
const text = (id) => "document.getElementById(" + JSON.stringify(id) + ").textContent";
const setValue = (id, v) => "(()=>{const e=document.getElementById(" + JSON.stringify(id) + ");e.value=" + JSON.stringify(String(v)) + ";e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}));})()";
const click = (sel) => "document.querySelector(" + JSON.stringify(sel) + ").click()";
const BAD = "(/\\bNaN\\b|Infinity|undefined|\\[object/).test(document.body.innerText)";

test("every page loads with no console errors, CSP violations or broken links", { skip }, async () => {
  for (const name of PAGES) {
    const p = await page(name);
    assert.deepEqual(p.problems, [], name);
    assert.equal(await p.eval(BAD), false, name + " shows NaN/undefined");
    const hrefs = await p.eval("[...document.querySelectorAll('a[href]')].map(a=>a.getAttribute('href')).filter(h=>!/^https?:/.test(h))");
    for (const h of hrefs) {
      const r = await fetch(srv.url + "/" + h);
      assert.equal(r.status, 200, name + " links to missing " + h);
    }
    const external = await p.eval("[...document.querySelectorAll('[src],link[href]')].map(e=>e.getAttribute('src')||e.getAttribute('href')).filter(h=>/^(https?:)?\\/\\//.test(h))");
    assert.deepEqual(external, [], name + " loads external resources");
    await p.close();
  }
});

test("hub links to all ten calculators", { skip }, async () => {
  const p = await page("index.html");
  const hrefs = await p.eval("[...document.querySelectorAll('.tile')].map(a=>a.getAttribute('href'))");
  assert.deepEqual(hrefs, [
    "scaler.html",
    "physics.html",
    "fat-phase.html",
    "leavening.html",
    "nutrition.html",
    "protein-blender.html",
    "cacao.html",
    "ddt.html",
    "preferment.html",
    "cake-ratio.html",
  ]);
  await p.close();
});

test("scaler: multipliers, yield, editor, validation and HTML safety", { skip }, async () => {
  const p = await page("scaler.html");
  assert.equal(await p.eval("document.getElementById('baseFlour').value"), "500");
  assert.equal(await p.eval(text("dDough")), "900 g");
  await p.eval(click("#multChips button[data-m='2']"));
  assert.equal(await p.eval("document.getElementById('baseFlour').value"), "1000");
  assert.equal(await p.eval(text("dDough")), "1800 g");
  assert.equal(await p.eval("document.querySelector('#multChips button[aria-pressed=true]').dataset.m"), "2");
  // target yield drives the flour base
  await p.eval(setValue("targetYield", 3));
  assert.equal(await p.eval("document.getElementById('baseFlour').value"), "833.3");
  await p.eval(setValue("baseFlour", 250));
  assert.equal(await p.eval(text("dDough")), "450 g");
  // browned-butter example reports the steam loss and keeps finishes out of yield
  await p.eval("(()=>{const s=document.getElementById('formulaSel');s.value='2';s.dispatchEvent(new Event('change',{bubbles:true}));})()");
  await p.settle();
  assert.match(await p.eval("document.getElementById('ingTable').innerText"), /steam loss/);
  assert.match(await p.eval(text("dFinish")), /finishes\/optional/);
  // hostile text is shown literally, never executed
  await p.eval(setValue("fName", "<img src=x onerror=\"window.__pwned=1\">"));
  await p.eval(setValue("fOven", "<b>hot</b>"));
  await p.eval("(()=>{const i=document.querySelector('#editTable input[data-f=name]');i.value='<script>window.__pwned=2<\\/script>';i.dispatchEvent(new Event('input',{bubbles:true}));})()");
  await p.settle();
  assert.equal(await p.eval("window.__pwned"), undefined);
  assert.equal(await p.eval("document.querySelectorAll('#rTitle img, #ingTable img, #dOven b').length"), 0);
  assert.match(await p.eval(text("rTitle")), /^<img src=x/);
  assert.match(await p.eval(text("dOven")), /^<b>hot<\/b>$/);
  // zero, negative, blank and huge inputs never produce NaN
  for (const v of ["0", "-5", "", "abc", "1e999", "99999999999"]) {
    for (const id of ["baseFlour", "targetYield", "unitMass"]) {
      await p.eval(setValue(id, v));
      assert.equal(await p.eval(BAD), false, id + "=" + v);
    }
  }
  // editor: remove the flour line -> clear error, no crash; add it back
  await p.eval(setValue("baseFlour", 250));
  await p.eval(click("#editTable button[data-remove='0']"));
  assert.match(await p.eval(text("formError")), /flour/);
  assert.equal(await p.eval("document.querySelectorAll('#ingTable tbody tr').length"), 0);
  assert.equal(await p.eval(BAD), false);
  await p.eval(click("#addRow"));
  await p.eval("(()=>{const rows=document.querySelectorAll('#editTable tbody tr');const r=rows[rows.length-1];const g=r.querySelector('[data-f=grams]');g.value='-20';g.dispatchEvent(new Event('input',{bubbles:true}));const f=r.querySelector('[data-f=flour]');f.checked=true;f.dispatchEvent(new Event('change',{bubbles:true}));})()");
  // a negative mass is clamped to 0 g, so the formula still has no usable flour base
  assert.match(await p.eval(text("formError")), /flour/);
  await p.eval("(()=>{const rows=document.querySelectorAll('#editTable tbody tr');const g=rows[rows.length-1].querySelector('[data-f=grams]');g.value='100';g.dispatchEvent(new Event('input',{bubbles:true}));})()");
  assert.equal(await p.eval(text("formError")), "");
  assert.ok((await p.eval("document.querySelectorAll('#ingTable tbody tr').length")) >= 2);
  assert.equal(await p.eval(BAD), false);
  assert.deepEqual(p.problems, []);
  await p.close();
});

test("physics: tabs, pan conversion, reduction presets, altitude", { skip }, async () => {
  const p = await page("physics.html");
  assert.equal(await p.eval(text("v1")), "1.25×");
  assert.match(await p.eval(text("v3")), /Shorten/);
  assert.equal(await p.eval("document.getElementById('tab-red').hidden"), true);
  await p.eval(click("#btn-red"));
  assert.equal(await p.eval("document.getElementById('tab-red').hidden"), false);
  assert.equal(await p.eval("document.getElementById('tab-pan').hidden"), true);
  assert.equal(await p.eval(text("v1")), "692 g");
  await p.eval(click("#redPresets button[data-r='banana']"));
  assert.equal(await p.eval("document.getElementById('rawG').value"), "320");
  assert.equal(await p.eval(text("v2")), "80 g");
  assert.doesNotMatch(await p.eval("document.getElementById('redDetails').textContent"), /Recipe \d/);
  await p.eval(setValue("targetEndG", 9999));
  assert.match(await p.eval(text("warn")), /nothing to reduce/);
  await p.eval(click("#btn-alt"));
  assert.equal(await p.eval(text("k1")), "Water boiling point");
  assert.equal(await p.eval(text("v1")), "203.0°F");
  assert.match(await p.eval("document.getElementById('altTable').innerText"), /Baking powder\s+8\.0 g\s+4\.0 g/);
  await p.eval(setValue("elevFt", 1000));
  assert.match(await p.eval("document.getElementById('altTable').innerText"), /Baking powder\s+8\.0 g\s+8\.0 g/);
  await p.eval(setValue("altMode", "both"));
  await p.eval(setValue("elevFt", 7000));
  assert.match(await p.eval(text("v3")), /%/);
  for (const v of ["", "-9", "abc", "1e999", "999999"]) {
    for (const id of ["elevFt", "altTemp", "altFlour", "altBP", "altBS", "altSugar", "altLiq"]) {
      await p.eval(setValue(id, v));
      assert.equal(await p.eval(BAD), false, id + "=" + v);
    }
  }
  await p.eval(click("#btn-pan"));
  for (const v of ["", "-3", "0", "abc", "1e999"]) {
    for (const id of ["panCountFrom", "panCountTo"]) {
      await p.eval(setValue(id, v));
      assert.equal(await p.eval(BAD), false, id + "=" + v);
    }
  }
  assert.deepEqual(p.problems, []);
  await p.close();
});

test("fat phase: browned butter defaults, swaps and texture meters", { skip }, async () => {
  const p = await page("fat-phase.html");
  assert.equal(await p.eval(text("dAddWater")), "25 g");
  assert.equal(await p.eval(text("dPureFat")), "184 g");
  assert.match(await p.eval(text("warn")), /Safety/);
  await p.eval(click("#phaseChips button[data-p='soft']"));
  assert.equal(await p.eval(text("dAddWater")), "0 g");
  assert.equal(await p.eval(text("warn")), "");
  await p.eval(click("#phaseChips button[data-p='brown']"));
  await p.eval(setValue("swapType", "oil"));
  await p.eval(setValue("swapPct", 50));
  assert.match(await p.eval(text("swapOut")), /114 g butter \+ 92 g neutral liquid oil/);
  assert.match(await p.eval(text("dFatDelta")), /matches/);
  await p.eval(click("#swapModeChips button[data-m='mass1to1']"));
  assert.match(await p.eval(text("dFatDelta")), /^\+22 g/);
  const widths = await p.eval("['bSpread','bChew','bCrisp','bBrown'].map(i=>document.getElementById(i).style.width)");
  for (const w of widths) assert.match(w, /^\d+%$/);
  await p.eval(setValue("ovenF", 325));
  const spread = await p.eval(text("mSpread"));
  await p.eval(setValue("ovenF", 375));
  assert.ok(parseInt(spread) > parseInt(await p.eval(text("mSpread"))));
  for (const v of ["", "-5", "abc", "1e999", "500"]) {
    for (const id of ["butterG", "swapPct"]) {
      await p.eval(setValue(id, v));
      assert.equal(await p.eval(BAD), false, id + "=" + v);
    }
  }
  assert.deepEqual(p.problems, []);
  await p.close();
});

test("leavening: example, rise chips, published check, edge inputs", { skip }, async () => {
  const p = await page("leavening.html");
  assert.equal(await p.eval("document.getElementById('flour').value"), "219");
  assert.equal(await p.eval(text("soda")), "1.5 g"); // 60 g natural cocoa x 2.5%
  assert.match(await p.eval(text("sodaTsp")), /tsp/);
  await p.eval(click("#examples button[data-e='1']")); // buttermilk biscuits
  assert.equal(await p.eval("document.getElementById('rise').value"), "5");
  assert.equal(await p.eval("document.querySelector('#rises button[aria-pressed=true]').dataset.r"), "biscuit");
  assert.equal(await p.eval(text("soda")), "1.7 g");
  assert.match(await p.eval("document.getElementById('pubOut').innerText"), /unreacted/);
  await p.eval(click("#rises button[data-r='cookie']"));
  assert.equal(await p.eval("document.getElementById('rise').value"), "2");
  await p.eval(setValue("flourType", "sr"));
  assert.match(await p.eval("document.getElementById('steps').innerText"), /self-rising flour already has/);
  const widths = await p.eval("['barS','barR','barP','mark'].map(i=>document.getElementById(i).style.width||document.getElementById(i).style.left)");
  for (const w of widths) assert.match(w, /^[\d.]+%$/);
  for (const v of ["", "-4", "abc", "1e999", "0"]) {
    for (const id of ["flour", "cocoa", "rise", "extra", "pubSoda", "pubPowder", "a0", "a7"]) {
      await p.eval(setValue(id, v));
      assert.equal(await p.eval(BAD), false, id + "=" + v);
    }
  }
  assert.deepEqual(p.problems, []);
  await p.close();
});

test("nutrition: example formulas, view modes, toggles, custom sandbox and edge inputs", { skip }, async () => {
  const p = await page("nutrition.html");
  const initialCal = await p.eval(text("nfCal"));
  assert.ok(Number(initialCal) > 0);
  await p.eval(click("#modeChips button[data-mode='batch']"));
  const batchCal = await p.eval(text("nfCal"));
  assert.ok(Number(batchCal) > Number(initialCal));
  await p.eval(click("#modeChips button[data-mode='100g']"));
  assert.equal(await p.eval(text("nfServWt")), "100 g");
  await p.eval(click("#clearBtn"));
  assert.equal(await p.eval(text("nfCal")), "0");
  await p.eval(setValue("addIngGrams", 100));
  await p.eval(click("#addIngBtn"));
  assert.ok(Number(await p.eval(text("nfCal"))) > 0);
  // Typing a gram value through real text editing must keep focus, caret and decimals, and update the row.
  const EDIT_STATE = "(()=>{const a=document.activeElement;if(!a||!a.classList.contains('g-edit'))return 'lost';const tr=a.closest('tr');return a.dataset.idx+'|'+a.value+'|'+tr.children[2].textContent+'|'+document.getElementById('nfCal').textContent})()";
  const START_EDIT = "(()=>{const e=document.querySelector('#ingTable input.g-edit');e.focus();e.select();document.execCommand('delete');})()";
  const INSERT = (ch) => "document.execCommand('insertText', false, " + JSON.stringify(ch) + ")";
  await p.eval("document.getElementById('clearBtn').click()");
  await p.eval(click("#modeChips button[data-mode='batch']"));
  await p.eval(setValue("addIngSel", "ap_flour"));
  await p.eval(setValue("addIngGrams", 100));
  await p.eval(click("#addIngBtn"));
  await p.eval(setValue("addIngSel", "butter"));
  await p.eval(setValue("addIngGrams", 100));
  await p.eval(click("#addIngBtn"));
  const kcalPer100 = INGREDIENTS.ap_flour.kcal;
  const butterKcal = INGREDIENTS.butter.kcal;
  const TOTALS = "(()=>{const r=document.querySelector('#ingTable tbody tr:last-child');return r.children[1].textContent+'|'+r.children[2].textContent})()";
  for (const [typed, grams] of [["12.5", 12.5], ["0.5", 0.5], ["125", 125]]) {
    await p.eval(START_EDIT);
    for (const ch of typed) await p.eval(INSERT(ch));
    const [idx, val, rowKcal, labelKcal] = (await p.eval(EDIT_STATE)).split("|");
    assert.equal(idx, "0");
    assert.equal(val, typed);
    assert.equal(rowKcal, String(Math.round(kcalPer100 * grams / 100)));
    assert.equal(labelKcal, String(Math.round(kcalPer100 * grams / 100 + butterKcal)));
    assert.equal(await p.eval(TOTALS), Math.round(grams + 100) + " g|" + Math.round(kcalPer100 * grams / 100 + butterKcal));
  }
  for (const v of ["", "0", "-5", "abc", "1e999"]) {
    await p.eval(setValue("servInput", v));
    assert.equal(await p.eval(BAD), false, "servInput=" + v);
  }
  assert.deepEqual(p.problems, []);
  await p.close();
});

test("protein blender: presets, zero target, error banner and edge inputs", { skip }, async () => {
  const p = await page("protein-blender.html");
  const initialLow = await p.eval(text("dLow"));
  assert.match(initialLow, /101\.8 g/);
  await p.eval(click("#fpPresets button[data-p='cake']"));
  assert.notEqual(await p.eval(text("dLow")), initialLow);
  await p.eval(setValue("fpLow", "cornstarch"));
  await p.eval(setValue("fpTarget", 0));
  assert.match(await p.eval(text("dLow")), /280\.0 g/);
  assert.match(await p.eval(text("warn")), /Cornstarch/);
  await p.eval(setValue("fpLow", "bread"));
  await p.eval(setValue("fpHigh", "bread"));
  assert.match(await p.eval(text("warn")), /strictly below/);
  for (const v of ["", "0", "-5", "abc", "1e999"]) {
    for (const id of ["fpMass", "fpTarget"]) {
      await p.eval(setValue(id, v));
      assert.equal(await p.eval(BAD), false, id + "=" + v);
    }
  }
  assert.deepEqual(p.problems, []);
  await p.close();
});

test("cacao rebalancer: defaults, presets, sugar adjustment and edge inputs", { skip }, async () => {
  const p = await page("cacao.html");
  assert.equal(await p.eval(text("dUse")), "141 g");
  assert.equal(await p.eval(text("dSug")), "+59 g");
  await p.eval(click("#chPresets button[data-id='70-to-55']"));
  assert.equal(await p.eval(text("dUse")), "255 g");
  assert.match(await p.eval(text("dSug")), /^-/);
  for (const v of ["", "0", "-5", "abc", "1e999"]) {
    for (const id of ["chMass", "chFrom", "chTo"]) {
      await p.eval(setValue(id, v));
      assert.equal(await p.eval(BAD), false, id + "=" + v);
    }
  }
  assert.deepEqual(p.problems, []);
  await p.close();
});

test("ddt: 3x/4x factor, unit conversion, zero friction, ice split and edge inputs", { skip }, async () => {
  const p = await page("ddt.html");
  assert.equal(await p.eval(text("dWater")), "75.0°F");
  await p.eval(setValue("ddtFric", 0));
  assert.equal(await p.eval(text("dWater")), "90.0°F");
  await p.eval(click("#ddtUnit button[data-u='C']"));
  assert.match(await p.eval(text("dWater")), /°C$/);
  await p.eval(setValue("ddtTarget", 22));
  await p.eval(setValue("ddtRoom", 26));
  await p.eval(setValue("ddtFlour", 25));
  await p.eval(setValue("ddtFric", 10));
  await p.eval(setValue("iceTapT", 20));
  assert.match(await p.eval(text("iceOut")), /Use ice-water blend/);
  // Blank fields in Celsius mode must fall back to the Celsius defaults, not the Fahrenheit ones.
  for (const id of ["ddtTarget", "ddtRoom", "ddtFlour", "ddtFric"]) await p.eval(setValue(id, ""));
  const expectedC = calculateDdt({ unit: "C", ...DEFAULT_INPUTS.C, usePreferment: false });
  assert.equal(await p.eval(text("dWater")), expectedC.requiredWater.toFixed(1) + "°C");
  // A legitimate 0 friction stays 0 (it is not replaced by the default).
  await p.eval(setValue("ddtTarget", 24));
  await p.eval(setValue("ddtRoom", 21));
  await p.eval(setValue("ddtFlour", 20));
  await p.eval(setValue("ddtFric", 0));
  assert.equal(await p.eval(text("dWater")), "31.0°C");
  for (const v of ["", "0", "-5", "abc", "1e999"]) {
    for (const id of ["ddtTarget", "ddtRoom", "ddtFlour", "ddtFric", "iceWaterG", "iceTapT"]) {
      await p.eval(setValue(id, v));
      assert.equal(await p.eval(BAD), false, id + "=" + v);
    }
  }
  assert.deepEqual(p.problems, []);
  await p.close();
});

test("preferment: presets, water/flour exceeded warnings and edge inputs", { skip }, async () => {
  const p = await page("preferment.html");
  assert.equal(await p.eval(text("dDough")), "1740 g");
  assert.equal(await p.eval(text("dFinalW")), "520 g");
  await p.eval(click("#pfPresets button[data-id='biga']"));
  assert.equal(await p.eval(text("dPref")), "620 g");
  await p.eval(setValue("pfShare", 60));
  await p.eval(setValue("pfPrefHyd", 150));
  assert.match(await p.eval(text("warn")), /exceeds total dough water/);
  assert.match(await p.eval(text("dFinalW")), /^-/);
  for (const v of ["", "0", "-5", "abc", "1e999"]) {
    for (const id of ["pfFlour", "pfHyd", "pfSalt", "pfYeast", "pfShare", "pfPrefHyd"]) {
      await p.eval(setValue(id, v));
      assert.equal(await p.eval(BAD), false, id + "=" + v);
    }
  }
  assert.deepEqual(p.problems, []);
  await p.close();
});

test("cake ratio: score, style change, rule flags and edge inputs", { skip }, async () => {
  const p = await page("cake-ratio.html");
  assert.equal(await p.eval(text("dScore")), "4 / 4");
  await p.eval(setValue("ckStyle", "pound"));
  assert.equal(await p.eval(text("dScore")), "3 / 4");
  assert.match(await p.eval(text("warn")), /Sugar-to-Flour/);
  for (const v of ["", "0", "-5", "abc", "1e999"]) {
    for (const id of ["ckFlour", "ckSugar", "ckFat", "ckEggs", "ckLiq", "ckBP"]) {
      await p.eval(setValue(id, v));
      assert.equal(await p.eval(BAD), false, id + "=" + v);
    }
  }
  assert.deepEqual(p.problems, []);
  await p.close();
});
