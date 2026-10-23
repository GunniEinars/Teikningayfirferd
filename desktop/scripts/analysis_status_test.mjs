// Product-neutral analysis assistance status regression tests.
//
// These exercise the exact production state mapper (`src/analysis_status.ts`)
// with isolated fixtures. No provider call, project data or UI DOM is used.

import assert from "node:assert/strict";
import { assistancePresentation } from "../src/analysis_status.ts";

const cases = [
  {
    name: "valid content-bound authorization",
    input: { authorized: true, consentState: "authorized", aiKeyConfigured: true },
    state: "authorized",
    assistance: "analysis.ai.ready",
    key: null,
  },
  {
    name: "no API key and no consent",
    input: { authorized: false, consentState: "required", aiKeyConfigured: false },
    state: "consent_missing_no_key",
    assistance: "analysis.ai.skipped",
    key: "analysis.ai.keyMissing",
  },
  {
    name: "API key configured but no consent",
    input: { authorized: false, consentState: "required", aiKeyConfigured: true },
    state: "consent_missing_key_configured",
    assistance: "analysis.ai.skipped",
    key: "analysis.ai.keyConfiguredNoConsent",
  },
  {
    name: "consent stale after content change",
    input: { authorized: false, consentState: "stale", aiKeyConfigured: true },
    state: "consent_stale",
    assistance: "analysis.ai.skipped",
    key: "analysis.ai.keyConfiguredNoConsent",
  },
  {
    name: "key availability unknown while loading",
    input: { authorized: false, consentState: "required", aiKeyConfigured: null },
    state: "consent_missing_unknown_key",
    assistance: "analysis.ai.skipped",
    key: null,
  },
];

for (const test of cases) {
  const result = assistancePresentation(test.input);
  assert.equal(result.state, test.state, test.name);
  assert.equal(result.assistanceKey, test.assistance, test.name);
  assert.equal(result.keyKey, test.key, test.name);
  assert.equal(result.titleKey, "analysis.offline.title", test.name);
  assert.equal(result.offlineKey, "analysis.offline.available", test.name);
  assert.equal(result.tone, "info", `${test.name}: missing AI is informational`);
}

const authorized = assistancePresentation({
  authorized: true,
  consentState: "authorized",
  aiKeyConfigured: true,
});
assert.notEqual(
  authorized.state,
  "consent_missing_key_configured",
  "authorization must not be inferred from a key",
);

console.log(`Analysis assistance status OK: ${cases.length} states.`);
