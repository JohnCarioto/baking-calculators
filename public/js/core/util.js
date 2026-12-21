// Small, dependency-free helpers shared by every calculator.

/**
 * Parse a form value (string or number) into a finite number clamped to [min, max].
 * Anything that is not a finite number (empty string, NaN, Infinity) returns fallback.
 */
export function toNumber(raw, { min = 0, max = 1e9, fallback = 0 } = {}) {
  const n = typeof raw === "number" ? raw : parseFloat(raw);
  if (!Number.isFinite(n)) return fallback;
  return Math.min(max, Math.max(min, n));
}

/** Round x to the given number of decimals. */
export function round(x, decimals = 0) {
  const f = 10 ** decimals;
  return Math.round(x * f) / f;
}

/** Format a mass in grams: tenths under 10 g, nearest half gram under 50 g, whole grams above. */
export function fmtMass(g) {
  if (!Number.isFinite(g)) return "-";
  if (g < 10) return g.toFixed(1);
  if (g < 50) {
    const r = Math.round(g * 2) / 2;
    return r.toFixed(Number.isInteger(r) ? 0 : 1);
  }
  return String(Math.round(g));
}

/** Format grams for a result dial: tenths under 10 g, whole grams otherwise. */
export function fmtGrams(g) {
  if (!Number.isFinite(g)) return "-";
  return g < 10 ? g.toFixed(1) : String(Math.round(g));
}
