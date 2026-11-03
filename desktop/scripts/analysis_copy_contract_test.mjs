// Product-neutral analysis copy contract.
//
// Static, isolated checks over the Icelandic UI copy and the analysis view.
// They prevent provider branding from returning to the ordinary analysis page,
// while preserving explicit provider/data disclosure in the consent details and
// keeping the real provider settings intact.

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const srcDir = join(here, "..", "src");
const i18n = readFileSync(join(srcDir, "i18n.ts"), "utf8");
const view = readFileSync(join(srcDir, "views", "verkefni.ts"), "utf8");
const api = readFileSync(join(srcDir, "api.ts"), "utf8");
const settings = readFileSync(join(srcDir, "components", "settings.ts"), "utf8");
const status = readFileSync(join(srcDir, "analysis_status.ts"), "utf8");

function value(key) {
  const idx = i18n.indexOf(`"${key}":`);
  assert.ok(idx >= 0, `missing i18n key ${key}`);
  const rest = i18n.slice(idx + key.length + 3);
  const match = rest.match(/^\s*"((?:[^"\\]|\\.)*)"/s);
  assert.ok(match, `could not parse i18n value ${key}`);
  return match[1];
}

const exact = [
  ["analysis.title", "Heildaryfirferð teikninga"],
  ["analysis.level.heild", "Heildaryfirferð teikninga"],
  ["analysis.review.start", "Hefja heildaryfirferð teikninga"],
  ["analysis.heild.start", "Hefja heildaryfirferð teikninga"],
  ["analysis.v2live.title", "Gervigreindaraðstoð — valfrjáls"],
  ["analysis.ai.optional", "Gervigreindaraðstoð — valfrjáls"],
  ["analysis.offline.title", "Staðbundin greining"],
  ["analysis.offline.available", "Staðbundin greining er tiltæk án gervigreindar."],
  [
    "analysis.ai.skipped",
    "Gervigreindaraðstoð er ekki virk fyrir þetta teikningasafn. Staðbundin yfirferð heldur áfram.",
  ],
  ["analysis.v2live.authorize", "Heimila gervigreindargreiningu"],
  ["analysis.cloud.authorize", "Heimila gervigreindargreiningu"],
];
for (const [key, expected] of exact) {
  assert.equal(value(key), expected, `${key} wording`);
}

const ordinaryAnalysisKeys = [
  "analysis.title",
  "analysis.run",
  "analysis.review.start",
  "analysis.heild.start",
  "analysis.level.heild",
  "analysis.level.heild.desc",
  "analysis.mode.v2",
  "analysis.mode.v2.desc",
  "analysis.v2live.title",
  "analysis.v2live.authorize",
  "analysis.v2live.authorized",
  "analysis.v2live.run",
  "analysis.v2live.required",
  "analysis.cloud.title",
  "analysis.cloud.authorize",
  "analysis.cloud.authorized",
  "analysis.cloud.required",
  "analysis.ai.skipped",
  "analysis.pause.v2Unsupported",
  "analysis.resume.v1Unsupported",
];
for (const key of ordinaryAnalysisKeys) {
  const text = value(key);
  assert.ok(!/DeepSeek/i.test(text), `${key} must not name the provider`);
  assert.ok(!/\bV2\b/.test(text), `${key} must not expose V2 as product wording`);
  assert.ok(!/\bV1\b/.test(text), `${key} must not expose V1 as product wording`);
}

// Transparency is preserved in the detailed consent interaction.
const liveConsent = value("analysis.v2live.explain");
assert.match(liveConsent, /DeepSeek/, "live consent must identify the provider");
assert.match(liveConsent, /myndir/, "live consent must identify image data");
assert.match(liveConsent, /skurði/, "live consent must identify crop data");
assert.match(liveConsent, /PDF/, "live consent must state PDFs stay local");
assert.match(liveConsent, /gagnagrunnur/, "live consent must state the DB stays local");
assert.match(value("analysis.cloud.explain"), /DeepSeek/, "cloud consent names provider");
assert.match(value("wizard.ai.authorizeTitle"), /DeepSeek/, "wizard consent names provider");
assert.match(value("wizard.ai.authorizeBody"), /DeepSeek/, "wizard consent body names provider");

// Provider identity remains in Settings.
assert.equal(value("settings.ai.provider.deepseek"), "DeepSeek");
assert.match(settings, /settings\.ai\.provider\.deepseek/);
assert.match(settings, /saveAiKey|deleteAiKey/, "provider key management remains available");

// The analysis page keeps offline primary, uses the neutral status mapper, and
// never downgrades missing optional AI to a warning.
assert.match(view, /assistancePresentation\(/);
assert.match(view, /assistance\.offlineKey/);
assert.match(view, /assistance\.assistanceKey/);
assert.match(view, /callout \$\{assistance\.tone\}/);
assert.match(status, /analysis\.offline\.available/);
assert.match(status, /analysis\.ai\.skipped/);
assert.ok(
  !/callout warning[\s\S]{0,160}analysis\.ai\.skipped/.test(view),
  "missing optional AI must not use warning styling",
);

// Consent and provider dispatch remain unchanged.
assert.match(view, /setCloudAuthorization\(project\.id/);
assert.match(view, /setV2LiveAuthorization\(project\.id/);
assert.match(view, /analysis_mode:\s*"v2_engineering",[\s\S]{0,140}cloud:\s*true/);
assert.match(view, /provider:\s*"deepseek"/);

// Offline Core 2: local OCR is implemented and is surfaced as a real local
// capability with an explicit limitation, never as a provider feature.
assert.match(value("analysis.ocr.title"), /Staðbundin OCR/);
assert.match(value("analysis.ocr.available"), /staðbundin|líkön/i);
assert.match(value("analysis.ocr.limited"), /takmarkaðar|fullgreindar/i);
assert.match(value("analysis.ocr.unavailable"), /\{reason\}/);
assert.ok(!/DeepSeek/i.test(value("analysis.ocr.available")));
assert.ok(!/ský|cloud/i.test(value("analysis.ocr.available")));
assert.match(view, /ocrCallout\(\)/);
assert.match(view, /state\.ocrStatus/);
assert.match(api, /ocrStatus:\s*\(projectId: string\)/);

// The primary description names implemented local capabilities, not a promise
// that every drawing can be fully interpreted.
const heildDesc = value("analysis.level.heild.desc");
assert.match(heildDesc, /á staðnum/);
assert.match(heildDesc, /vísanir/);
assert.match(heildDesc, /vensl/);
assert.ok(
  !/allar teikningar|fullkomlega|tryggir fulla|ókvalific/i.test(heildDesc),
  "analysis description must not claim universal/complete interpretation",
);

// Results must distinguish a completed local analysis with optional AI not used
// from a genuine unsupported local comparison. The coverage values themselves
// are unchanged; only the explanatory copy is asserted here.
const resultsView = readFileSync(join(srcDir, "views", "nidurstodur.ts"), "utf8");
assert.match(resultsView, /results\.mode\.v2\.localOnly/);
assert.match(resultsView, /results\.mode\.v2\.nativeGap/);
assert.match(value("results.mode.v2.localOnly"), /gervigreind/i);
const nativeGap = value("results.mode.v2.nativeGap");
assert.match(nativeGap, /staðbundinni bindingu/);
assert.match(nativeGap, /mannlega yfirferð/);
assert.ok(
  !/Gervigreindarlestur|gervigreindarlestur/.test(nativeGap),
  "the native-gap note must not imply AI reading is the closing path",
);

console.log(
  `Analysis copy contract OK: ${exact.length} exact strings, ` +
    `${ordinaryAnalysisKeys.length} neutral analysis labels, consent disclosure preserved.`,
);
