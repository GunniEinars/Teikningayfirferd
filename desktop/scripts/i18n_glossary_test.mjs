/**
 * EV-15A: glossary contract for the truth-critical interface terms.
 *
 * The English interface must never be stronger than the Icelandic source:
 * a mechanical advisory note (`ábending`) is never called an error or a defect,
 * and an unreviewed item is never called confirmed.
 *
 * Runs with Node only: `node --experimental-strip-types`.
 */

import assert from "node:assert/strict";

import { en } from "../src/i18n_en.ts";
import { is } from "../src/i18n.ts";

const failures = [];
const check = (condition, message) => {
  if (!condition) failures.push(message);
};

// --- 1. `ábending` is an advisory note, never an error or a defect ---------
// The Icelandic itself sometimes says "ekki staðfest ... villa" in the same
// sentence; the sanctioned negated glossary phrase is removed before the
// strengthening check so only a real claim of an error is rejected.
const sanctionedNegations = [
  /not a confirmed design error/gi,
  /not a confirmed engineering error/gi,
];
const withoutSanctionedNegation = (text) =>
  sanctionedNegations.reduce((acc, pattern) => acc.replace(pattern, ""), text);
// `pilot.featureFeedback` uses "ábending" in the everyday sense "feedback", not
// as the mechanical advisory note; its Icelandic value must not be changed.
const advisoryExemptions = new Set(["pilot.featureFeedback"]);
let advisoryKeys = 0;
for (const [key, value] of Object.entries(is)) {
  if (!/ábending/i.test(value)) continue;
  if (advisoryExemptions.has(key)) continue;
  advisoryKeys += 1;
  const english = en[key] ?? "";
  check(
    /advisory/i.test(english),
    `${key}: Icelandic says "ábending"; English must say "advisory": ${english}`,
  );
  check(
    !/\b(error|errors|defect|defects|fault|faults|flaw|flaws)\b/i.test(
      withoutSanctionedNegation(english),
    ),
    `${key}: English must not strengthen "ábending" into an error/defect: ${english}`,
  );
}

// --- 2. `ekki staðfest hönnunarvilla` --------------------------------------
let notDesignErrorKeys = 0;
for (const [key, value] of Object.entries(is)) {
  if (!/ekki staðfest hönnunarvilla/i.test(value)) continue;
  notDesignErrorKeys += 1;
  check(
    (en[key] ?? "").toLowerCase().includes("not a confirmed design error"),
    `${key}: English must contain "not a confirmed design error": ${en[key]}`,
  );
}

// --- 3. `staðfest` is always a confirmation --------------------------------
let confirmedKeys = 0;
for (const [key, value] of Object.entries(is)) {
  if (!/staðfest/i.test(value)) continue;
  confirmedKeys += 1;
  check(
    /confirm/i.test(en[key] ?? ""),
    `${key}: Icelandic says "staðfest"; English must say "confirm": ${en[key]}`,
  );
}

// --- 4. `bíður mannlegrar yfirferðar` --------------------------------------
let awaitingKeys = 0;
for (const [key, value] of Object.entries(is)) {
  if (!/bíður mannlegrar yfirferðar/i.test(value)) continue;
  awaitingKeys += 1;
  check(
    (en[key] ?? "").toLowerCase().includes("awaiting human review"),
    `${key}: English must contain "awaiting human review": ${en[key]}`,
  );
}

// --- 5. Explicit truth-critical term pairs --------------------------------
const pairs = [
  ["settings.title", "Settings"],
  ["nav.results", "Results"],
  ["nav.projects", "Projects"],
  ["results.title", "Results"],
  ["nav.review", "Drawing review"],
  ["review.title", "Drawing review"],
  ["common.confirm", "Confirm"],
  ["review.actions.confirm.short", "Confirm"],
  ["review.save", "Save review"],
  ["review.history", "Review history"],
  ["severity.inquiry", "Inquiry"],
  ["results.review.notReviewed", "Unreviewed"],
  ["review.list.unreviewed", "Unreviewed"],
  ["report.title", "Review report"],
];
for (const [key, expected] of pairs) {
  check(is[key] !== undefined, `missing Icelandic key ${key}`);
  check(en[key] === expected, `${key}: expected "${expected}", got "${en[key]}"`);
}

// A few terms must never be rendered as a raw identifier or English prose in
// the Icelandic table (the source of truth for the glossary).
for (const required of [
  "app.name",
  "app.tagline",
  "review.title",
  "results.title",
  "nav.settings",
]) {
  check(typeof is[required] === "string" && is[required].trim() !== "", `missing Icelandic value ${required}`);
}

if (failures.length > 0) {
  console.error("i18n glossary failures:");
  for (const failure of failures) console.error(`- ${failure}`);
  process.exit(1);
}
console.log(
  `i18n glossary OK: ${advisoryKeys} advisory keys, ${confirmedKeys} confirmation keys, ` +
    `${notDesignErrorKeys} "not a design error" keys, ${awaitingKeys} awaiting-review keys.`,
);
