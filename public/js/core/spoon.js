// Convert grams to household spoon measures (approximate; weighing is always better).

/** Grams per level US teaspoon for the ingredients the calculators know about. */
export const GRAMS_PER_TSP = {
  soda: 4.6,
  powder: 4.0,
  salt: 6.0,
  creamTartar: 3.0,
  spice: 2.6,
  extract: 5.0,
  cornstarch: 2.8,
  milkPowder: 2.8,
  espresso: 2.0,
  water: 5.0,
  yeast: 3.1,
};

/**
 * Describe grams of an ingredient as spoons, in quarter-teaspoon steps (tablespoons above 3 tsp).
 * Leaveners also get their gram weight when the spoon measure is only approximate.
 * Returns "weigh (g)" when the ingredient has no spoon density.
 */
export function approxSpoon(grams, kind) {
  const perTsp = GRAMS_PER_TSP[kind];
  if (!perTsp) return "weigh (g)";
  if (!Number.isFinite(grams) || grams <= 0) return "-";
  const leavener = kind === "soda" || kind === "powder";
  const tsp = grams / perTsp;
  if (tsp >= 3) {
    const tbsp = Math.round((tsp / 3) * 4) / 4;
    return "\u2248 " + tbsp + " Tbsp";
  }
  if (tsp < 0.2) {
    const base = tsp < 0.1 ? "1 small pinch" : "1 generous pinch";
    return leavener
      ? base + " (weigh " + grams.toFixed(1) + " g)"
      : base + " (acceptable: scant 1/4 tsp)";
  }
  const quarters = Math.round(tsp * 4);
  const whole = Math.floor(quarters / 4);
  const frac = ["", "1/4", "1/2", "3/4"][quarters % 4];
  const diff = tsp - quarters / 4;
  const modifier = Math.abs(diff) < 0.04 ? "" : diff < 0 ? "scant " : "generous ";
  const text = modifier + (whole ? whole + (frac ? " " + frac : "") : frac) + " tsp";
  return leavener && modifier ? "\u2248 " + text + " (weigh " + grams.toFixed(1) + " g)" : "\u2248 " + text;
}

/** Eighth-teaspoon version used by the leavening calculator, where small amounts matter more. */
export function spoonEighths(tsp) {
  if (!Number.isFinite(tsp) || tsp <= 0) return "none";
  const eighths = Math.round(tsp * 8);
  if (eighths === 0) return "a pinch (under \u215b tsp)";
  const whole = Math.floor(eighths / 8);
  const rest = eighths % 8;
  const frac = ["", "\u215b", "\u00bc", "\u00bc + \u215b", "\u00bd", "\u00bd + \u215b", "\u00be", "\u00be + \u215b"][rest];
  const off = tsp - eighths / 8;
  const word = Math.abs(off) < 0.03 ? "" : off < 0 ? "scant " : "generous ";
  return "\u2248 " + word + (whole ? whole + (frac ? " + " + frac : "") : frac) + " tsp";
}
