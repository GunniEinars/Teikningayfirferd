/**
 * EV-15B-5: engine text language selection.
 *
 * The desktop shows the engine's English (`x_en`) only in the English interface and only
 * when it exists; otherwise the Icelandic `x_is` text is shown (never a guessed
 * translation). Text analysed before 0.10.1 has no English and must fall back honestly.
 * The source checks pin that the views go through the picker, that stored/sent text stays
 * Icelandic, and that the notices that used to say "stays Icelandic" are gone.
 *
 * Runs with Node only: `node --experimental-strip-types`.
 */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

import { setLang } from "../src/lang.ts";
import {
  engineList,
  engineText,
  engineTextFirst,
  engineTextPlain,
  englishFallbackSummary,
  fallsBackToIcelandic,
  pickText,
} from "../src/engine_text.ts";
import { jobMessageLabel, jobPhaseLabel } from "../src/job_labels.ts";
import { en } from "../src/i18n_en.ts";
import { is } from "../src/i18n.ts";

const here = dirname(fileURLToPath(import.meta.url));
const src = (name) => readFileSync(join(here, "..", "src", name), "utf8");

const finding = {
  title_is: "Titill",
  title_en: "Title",
  summary_is: "Samantekt",
  summary_en: null,
  detail_is: "Smáatriði",
  detail_en: "",
};

// -- pure picker ------------------------------------------------------------
assert.equal(pickText("is", "is-text", "en-text"), "is-text", "Icelandic UI shows Icelandic");
assert.equal(pickText("en", "is-text", "en-text"), "en-text", "English UI shows English");
assert.equal(pickText("en", "is-text", null), "is-text", "no English sibling falls back");
assert.equal(pickText("en", "is-text", ""), "is-text", "an empty English sibling falls back");
assert.equal(pickText("en", null, "en-text"), "en-text", "English alone is shown");
assert.equal(pickText("en", null, null), "", "nothing is ever invented");
assert.equal(pickText("de", "is-text", "en-text"), "is-text", "any other value is Icelandic");

// -- language-aware helpers ------------------------------------------------
setLang("is");
assert.equal(engineText(finding, "title"), "Titill");
assert.equal(engineTextPlain("is-reason", "en-reason"), "is-reason");
assert.deepEqual(engineList(["a"], ["b"]), ["a"]);
assert.equal(fallsBackToIcelandic(finding, "summary"), false, "never a fallback in Icelandic");
assert.equal(englishFallbackSummary({ findings: 3, icelandic_only: 2 }), null);

setLang("en");
assert.equal(engineText(finding, "title"), "Title");
assert.equal(engineText(finding, "summary"), "Samantekt", "null English falls back");
assert.equal(engineText(finding, "detail"), "Smáatriði", "empty English falls back");
assert.equal(engineTextPlain("is-reason", "en-reason"), "en-reason");
assert.equal(engineTextPlain("is-reason", null), "is-reason");
assert.deepEqual(engineList(["a"], ["b"]), ["b"]);
assert.deepEqual(engineList(["a"], []), ["a"], "an empty English list falls back");
assert.deepEqual(engineList(["a"], undefined), ["a"]);
assert.equal(fallsBackToIcelandic(finding, "summary"), true);
assert.equal(fallsBackToIcelandic(finding, "title"), false);

// An English value of ANY candidate beats an Icelandic value of an earlier one.
const group = { subject_is: "Efni", subject_en: null, title_is: "Heiti", title_en: "Heading" };
assert.equal(engineTextFirst(group, ["subject", "title"]), "Heading");
setLang("is");
assert.equal(engineTextFirst(group, ["subject", "title"]), "Efni");
setLang("en");

assert.deepEqual(
  englishFallbackSummary({ findings: 10, english_complete: 6, english_partial: 1, icelandic_only: 3 }),
  { total: 10, missing: 4 },
);
assert.equal(englishFallbackSummary({ findings: 3, english_complete: 3 }), null, "all English: no notice");
assert.equal(englishFallbackSummary(null), null);
assert.equal(englishFallbackSummary(undefined), null, "an older engine without counts shows no notice");
setLang("is");

// -- the views use the picker; stored and sent text stays Icelandic --------
const review = src("views/teikningayfirferd.ts");
const results = src("views/nidurstodur.ts");
const wizard = src("views/verkefni.ts");
for (const [name, text] of [
  ["review", review],
  ["results", results],
]) {
  assert.ok(text.includes('from "../engine_text"'), `${name} imports the picker`);
}
assert.ok(!/\bf\.title_is\b|finding\.title_is\b/.test(review), "review shows titles through the picker");
assert.ok(!/\bf\.title_is\b|f\.summary_is\b/.test(results), "results show findings through the picker");
assert.ok(results.includes("answer.answer || answer.answer_is"), "assistant answers use the requested language");
assert.ok(results.includes("answer.warnings ?? answer.warnings_is"), "assistant warnings use the requested language");
assert.ok(wizard.includes('engineText(f, "label")'), "wizard field labels use the picker");

// The assistant selected-record context and review notes are sent to the engine and stay
// Icelandic: they must not be built from the English display helpers.
const ctx = src("assistant_context.ts");
assert.ok(!ctx.includes("engine_text"), "assistant context never uses display text");

// -- notices that used to promise Icelandic are replaced --------------------
for (const [name, table] of [["is", is], ["en", en]]) {
  assert.ok(table["settings.language.notice"], `${name}: language notice exists`);
  assert.ok(table["results.englishFallback"], `${name}: results fallback notice exists`);
  assert.ok(table["results.englishFallbackAll"], `${name}: all-Icelandic notice exists`);
  assert.ok(!/1 (findings|niðurstöðum)/.test(table["results.englishFallbackAll"]), `${name}: no count in the all-Icelandic notice`);
  assert.ok(table["review.englishFallback"], `${name}: review fallback notice exists`);
}
assert.ok(!/remain in Icelandic/i.test(en["settings.language.notice"]), "no false 'remains Icelandic' promise");
assert.ok(!/áfram á íslensku/.test(is["settings.language.notice"]), "no false Icelandic promise");
// The new wording keeps the things that genuinely stay as they are.
assert.ok(/0\.10\.1/.test(en["settings.language.notice"]) && /external model/.test(en["settings.language.notice"]));
assert.ok(/0\.10\.1/.test(is["settings.language.notice"]) && /utanaðkomandi líkani/.test(is["settings.language.notice"]));
assert.ok(!/remain Icelandic in this release/.test(src("presentation_en.json")), "presentation note is current");
assert.ok(!/stays Icelandic and is not translated here/.test(src("i18n_en.ts")), "dictionary header is current");


// -- job phase labels (EV-15B-6): the Rust phase strings stay logic keys, only the display changes --
setLang("is");
assert.equal(jobPhaseLabel("Lokið"), "Lokið");
assert.equal(jobPhaseLabel("Eitthvað óþekkt"), "Eitthvað óþekkt", "an unknown phase is shown as received");
setLang("en");
for (const [phase, label] of [["Undirbúningur", "Preparing"], ["Lestur og greining", "Reading and analysis"], ["Greining teikninga og vensla", "Drawing and relationship analysis"], ["Ákvörðunarbundin greining", "Decision-bound analysis"], ["Myndgreining og samanburður teikninga", "Image analysis and drawing comparison"], ["Lokið", "Completed"], ["Lokið með takmörkunum", "Completed with limitations"], ["Í bið", "Paused"], ["Stöðvað", "Stopped"], ["Villa", "Error"]]) {
  assert.equal(jobPhaseLabel(phase), label, phase);
}
assert.equal(jobPhaseLabel("Eitthvað óþekkt"), "Eitthvað óþekkt");
assert.equal(jobMessageLabel("Greining hefst…"), "Starting analysis…");
assert.equal(jobMessageLabel("Greiningu lokið."), "Analysis completed.");
assert.equal(jobMessageLabel("Skref 3/7: Lestur og greining"), "Step 3/7: Reading and analysis");
assert.ok(/limitations/.test(jobMessageLabel("Yfirferð lokið með takmörkunum: eftir eru óleyst atriði eða skráðar takmarkanir.")));
assert.equal(jobMessageLabel("Dynamic Icelandic message 3/7"), "Dynamic Icelandic message 3/7");
setLang("is");
console.log("Engine text selection OK: English only when it exists, honest Icelandic fallback, stored text untouched.");
