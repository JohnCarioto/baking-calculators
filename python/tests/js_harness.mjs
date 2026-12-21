// Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
// JS side of the JS/Python parity test. Reads a JSON array of calls from stdin, runs each against
// public/js/core/<module>.js, and prints a JSON array of results. Numbers that JSON cannot carry
// are encoded as {"$num": "NaN" | "Infinity" | "-Infinity" | "-0"}; thrown errors as {"$throw": message}.
import { fileURLToPath, pathToFileURL } from "node:url";
import path from "node:path";
import fs from "node:fs";

const coreDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..", "public", "js", "core");

function dec(v) {
  if (Array.isArray(v)) return v.map(dec);
  if (v && typeof v === "object") {
    if ("$num" in v) return v.$num === "NaN" ? NaN : v.$num === "Infinity" ? Infinity : v.$num === "-Infinity" ? -Infinity : -0;
    if ("$undef" in v) return undefined;
    return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, dec(x)]));
  }
  return v;
}

function enc(v) {
  if (typeof v === "number") {
    if (Number.isNaN(v)) return { $num: "NaN" };
    if (v === Infinity) return { $num: "Infinity" };
    if (v === -Infinity) return { $num: "-Infinity" };
    if (Object.is(v, -0)) return { $num: "-0" };
    return v;
  }
  if (v === undefined) return { $undef: 1 };
  if (Array.isArray(v)) return v.map(enc);
  if (v && typeof v === "object") return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, enc(x)]));
  return v;
}

const calls = JSON.parse(fs.readFileSync(0, "utf8"));
const mods = {};
const out = [];
for (const c of calls) {
  mods[c.module] ??= await import(pathToFileURL(path.join(coreDir, c.module + ".js")).href);
  try {
    const target = mods[c.module][c.fn];
    const value = typeof target === "function" ? target(...dec(c.args)) : target;
    out.push({ ok: enc(value) });
  } catch (e) {
    out.push({ $throw: String(e && e.message), $type: e && e.constructor && e.constructor.name });
  }
}
process.stdout.write(JSON.stringify(out));
