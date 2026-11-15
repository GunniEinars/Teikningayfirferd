/**
 * EV-15A: Icelandic/English interface parity contract.
 *
 * The English interface is only safe if it is complete and truthful:
 *  - every key of the Icelandic table exists in English (and nothing extra);
 *  - each key keeps exactly the same placeholders;
 *  - no English value is empty;
 *  - the presentation vocabulary files have identical key paths;
 *  - only the exact value "en" selects English;
 *  - a missing English entry falls back to Icelandic, never to a raw key;
 *  - `tIs` is Icelandic whatever the interface language is.
 *
 * Runs with Node only: `node --experimental-strip-types`.
 */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

import { en } from "../src/i18n_en.ts";
import { is, t, tIs } from "../src/i18n.ts";
import { getLang, normalizeLang, setLang } from "../src/lang.ts";

const here = dirname(fileURLToPath(import.meta.url));
const failures = [];
const check = (condition, message) => {
  if (!condition) failures.push(message);
};

// --- 1. Key sets -----------------------------------------------------------
const isKeys = Object.keys(is).sort();
const enKeys = Object.keys(en).sort();
const missing = isKeys.filter((k) => !(k in en));
const extra = enKeys.filter((k) => !(k in is));
check(missing.length === 0, `missing English keys (${missing.length}): ${missing.slice(0, 20).join(", ")}`);
check(extra.length === 0, `extra English keys (${extra.length}): ${extra.slice(0, 20).join(", ")}`);

// --- 2. Placeholders and emptiness ----------------------------------------
const placeholder = /\{([A-Za-z0-9_]+)\}/g;
const placeholders = (value) => [...value.matchAll(placeholder)].map((m) => m[1]).sort();
for (const key of isKeys) {
  if (!(key in en)) continue;
  const a = placeholders(is[key]);
  const b = placeholders(en[key]);
  check(
    a.join(",") === b.join(","),
    `placeholder mismatch for ${key}: is=[${a}] en=[${b}]`,
  );
  check(en[key].trim().length > 0, `empty English value for ${key}`);
  check(is[key].trim().length > 0, `empty Icelandic value for ${key}`);
}

// --- 3. No untranslated Icelandic-only letters in English ------------------
// Allowed: the product name and a language's own name.
const allowed = ["Teikningayfirferð", "Íslenska"];
const icelandicOnly = /[þðæÞÐÆ]/;
for (const [key, value] of Object.entries(en)) {
  let stripped = value;
  for (const token of allowed) stripped = stripped.split(token).join("");
  check(!icelandicOnly.test(stripped), `Icelandic letter in English value ${key}: ${value}`);
}

// --- 4. Presentation vocabulary key-path parity ---------------------------
const presentationIs = JSON.parse(readFileSync(join(here, "..", "src", "presentation_is.json"), "utf8"));
const presentationEn = JSON.parse(readFileSync(join(here, "..", "src", "presentation_en.json"), "utf8"));

const paths = (value, prefix = "") => {
  const out = [];
  if (Array.isArray(value)) {
    value.forEach((item, index) => out.push(...paths(item, `${prefix}[${index}]`)));
  } else if (value && typeof value === "object") {
    for (const [key, item] of Object.entries(value)) {
      out.push(...paths(item, prefix ? `${prefix}.${key}` : key));
    }
  } else {
    out.push(prefix);
  }
  return out;
};
const isPaths = new Set(paths(presentationIs));
const enPaths = new Set(paths(presentationEn));
const missingPaths = [...isPaths].filter((p) => !enPaths.has(p));
const extraPaths = [...enPaths].filter((p) => !isPaths.has(p));
check(missingPaths.length === 0, `presentation_en missing paths: ${missingPaths.slice(0, 20).join(", ")}`);
check(extraPaths.length === 0, `presentation_en extra paths: ${extraPaths.slice(0, 20).join(", ")}`);
check(presentationIs.language === "is", "presentation_is language must be is");
check(presentationEn.language === "en", "presentation_en language must be en");

// --- 5. normalizeLang -----------------------------------------------------
setLang("is");
for (const [input, expected] of [
  ["en", "en"],
  ["is", "is"],
  ["EN", "is"],
  ["", "is"],
  [null, "is"],
  ["de", "is"],
  [undefined, "is"],
  [" en ", "is"],
]) {
  check(
    normalizeLang(input) === expected,
    `normalizeLang(${JSON.stringify(input)}) must be ${expected}, got ${normalizeLang(input)}`,
  );
}

// --- 6. Fallback to Icelandic when an English key is missing --------------
const fallbackKey = "common.save";
const savedEnglish = en[fallbackKey];
setLang("en");
delete en[fallbackKey];
try {
  check(t(fallbackKey) === is[fallbackKey], "a missing English key must fall back to Icelandic");
  check(t(fallbackKey) !== fallbackKey, "a missing English key must not render the raw key");
} finally {
  en[fallbackKey] = savedEnglish;
  setLang("is");
}
check(getLang() === "is", "setLang('is') must restore Icelandic");

// --- 7. tIs is unaffected by the interface language -----------------------
setLang("en");
const englishActive = t("common.save");
const icelandicText = tIs("common.save");
setLang("is");
check(icelandicText === "Vista", `tIs must return Icelandic, got ${icelandicText}`);
check(englishActive === "Save", `t must follow the active English table, got ${englishActive}`);
check(tIs("common.save") === t("common.save"), "with Icelandic active, tIs and t agree");

// Unknown keys are visible as keys, never blank (today's behaviour).
setLang("en");
check(t("no.such.key") === "no.such.key", "unknown key must render the key");
check(tIs("no.such.key") === "no.such.key", "unknown Icelandic key must render the key");
setLang("is");

if (failures.length > 0) {
  console.error("i18n parity failures:");
  for (const failure of failures) console.error(`- ${failure}`);
  process.exit(1);
}
console.log(
  `i18n parity OK: ${isKeys.length} keys in is and en, ` +
    `${isPaths.size} presentation paths, fallback and normalizeLang verified.`,
);
