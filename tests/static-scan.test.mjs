import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const PUBLIC_DIR = path.join(ROOT, "public");

function walk(dir) {
  const out = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) out.push(...walk(full));
    else out.push(full);
  }
  return out;
}

const UNSAFE_PATTERNS = [
  { name: "innerHTML", re: /\binnerHTML\b/ },
  { name: "outerHTML", re: /\bouterHTML\b/ },
  { name: "insertAdjacentHTML", re: /\binsertAdjacentHTML\b/ },
  { name: "document.write", re: /\bdocument\.write\b/ },
  { name: "eval(", re: /\beval\s*\(/ },
  { name: "new Function(", re: /\bnew\s+Function\s*\(/ },
  { name: "googleapis", re: /googleapis/i },
  { name: "gstatic", re: /gstatic/i },
];

const FORBIDDEN_BOOK_WORDS = [
  { name: "cookbook", re: /\bcookbook\b/i },
  { name: "Companion", re: /\bcompanion\b/i },
  { name: "Vercel", re: /\bvercel\b/i },
  { name: "Ch <digit>", re: /\bCh\s+\d/i },
  { name: "Tier 1/2/3", re: /\bTier\s+[123]\b/i },
  { name: "Engineering Baking", re: /Engineering\s+Baking/i },
];

// Existing allowed external reference URLs in public/leavening.html (<details> Sources section)
const ALLOWED_LEAVENING_URLS = new Set([
  "https://bakerpedia.com/?p=30303",
  "https://bakeschool.com/focus-on-baking-soda/",
  "https://kitchensavvy.com/baking-soda-and-buttermilk",
  "https://chestofbooks.com/food/science/Experimental-Cookery/Batters-And-Doughs-Part-2.html",
  "https://bakerpedia.com/?p=3528",
  "https://joyofbaking.com/cocoa.html",
  "https://pmc.ncbi.nlm.nih.gov/articles/PMC11339982/",
  "https://pubmed.ncbi.nlm.nih.gov/18290732/",
  "https://www.webstaurantstore.com/documents/specsheets/clabber_girl_dabp_spec.pdf",
  "https://opentextbc.ca/ingredients/chapter/sodium-bicarbonate/",
  "https://www.kingarthurbaking.com/blog/2024/01/18/self-rising-flour",
]);

// SVG xmlns is an XML namespace URI, not a fetched external resource
const ALLOWED_XMLNS_URLS = new Set(["http://www.w3.org/2000/svg"]);

function stripJsComments(code) {
  return code.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:\\])\/\/.*$/gm, "$1");
}

test("public/ contains no unsafe DOM/eval APIs, external CDNs or unauthorized external URLs", () => {
  const files = walk(PUBLIC_DIR);
  assert.ok(files.length >= 15);
  const violations = [];
  for (const file of files) {
    const rel = path.relative(ROOT, file);
    const content = fs.readFileSync(file, "utf8");
    const codeText = file.endsWith(".js") || file.endsWith(".mjs") ? stripJsComments(content) : content;
    for (const pat of UNSAFE_PATTERNS) {
      if (pat.re.test(codeText)) violations.push(rel + ": matched " + pat.name);
    }
    const urls = content.match(/https?:\/\/[^\s"'<>)]+/g) || [];
    for (const u of urls) {
      if (ALLOWED_XMLNS_URLS.has(u)) continue;
      if (rel === "public/leavening.html" && ALLOWED_LEAVENING_URLS.has(u)) continue;
      violations.push(rel + ": unexpected external URL " + u);
    }
  }
  assert.deepEqual(violations, []);
});

test("public/ contains no forbidden cookbook/book terminology", () => {
  const files = walk(PUBLIC_DIR);
  const violations = [];
  for (const file of files) {
    const rel = path.relative(ROOT, file);
    const content = fs.readFileSync(file, "utf8");
    for (const pat of FORBIDDEN_BOOK_WORDS) {
      if (pat.re.test(content)) violations.push(rel + ": matched " + pat.name);
    }
  }
  assert.deepEqual(violations, []);
});
