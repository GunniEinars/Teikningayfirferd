// WP6-C-R: answer-freshness and renderer-lifecycle contract.
//
// Run with Node's type stripping so the production TypeScript helper is the
// code under test, not a copied implementation.

import assert from "node:assert/strict";
import {
  assistantFingerprint,
  isAnswerContextCurrent,
  isAnswerFresh,
  pruneDetachedRenderers,
} from "../src/assistant_state.ts";

function contract(overrides = {}) {
  return {
    contract: "bim_review_engine.drawing_review",
    contract_version: "1.29.0",
    generated_at: "2026-10-31T00:00:00Z",
    run: { run_id: "run-1" },
    findings: [
      {
        kind: "phase3_finding",
        finding_id: 1,
        review_status: "unreviewed",
        review_revision: 1,
        machine_stale: false,
      },
    ],
    counts: {
      total: 1,
      by_review_status: { unreviewed: 1 },
      current: 1,
      stale: 0,
    },
    comparisons: { current_count: 13, by_current_state: { comparable_equal: 13 } },
    source_freshness: { current: true, stale: false, verification_limited: false },
    ...overrides,
  };
}

const base = contract();
const entry = {
  question: "Hvað fannst?",
  answer: { answer_is: "x" },
  fingerprint: assistantFingerprint(base),
};

assert.equal(isAnswerFresh(entry, contract()), true, "unchanged facts are fresh");
assert.equal(isAnswerFresh(entry, contract({ generated_at: "later" })), true, "generated_at alone is not freshness");
assert.equal(isAnswerContextCurrent(entry, null), true, "a project-wide answer has no record context");
assert.equal(
  isAnswerContextCurrent({ ...entry, contextKey: "finding:prj:run-1:phase3_finding:1" }, null),
  false,
  "a selected-record answer is not reused after the selection is cleared",
);
assert.equal(
  isAnswerContextCurrent(
    { ...entry, contextKey: "finding:prj:run-1:phase3_finding:1" },
    "finding:prj:run-1:phase3_finding:1",
  ),
  true,
  "the same selected record keeps its answer",
);

const rejected = contract({
  counts: { total: 1, by_review_status: { rejected: 1 }, current: 1, stale: 0 },
});
assert.equal(isAnswerFresh(entry, rejected), false, "reviewer decision invalidates the answer");

const patchedContract = contract({
  findings: [
    {
      kind: "phase3_finding",
      finding_id: 1,
      review_status: "rejected",
      review_revision: 2,
      machine_stale: false,
    },
  ],
});
assert.equal(
  isAnswerFresh(entry, patchedContract),
  false,
  "in-place review patch invalidates the answer even when counts are stale",
);

const stale = contract({
  source_freshness: { current: false, stale: true, verification_limited: false },
});
assert.equal(isAnswerFresh(entry, stale), false, "source change invalidates the answer");

const comparisonChanged = contract({
  comparisons: { current_count: 12, by_current_state: { comparable_equal: 12 } },
});
assert.equal(isAnswerFresh(entry, comparisonChanged), false, "comparison change invalidates the answer");

const renderers = new Map([
  ["live", { host: { isConnected: true } }],
  ["detached", { host: { isConnected: false } }],
]);
pruneDetachedRenderers(renderers);
assert.deepEqual([...renderers.keys()], ["live"], "detached renderers are pruned");

console.log("Assistant state OK: reviewer/source/comparison/context changes invalidate answers; detached renderers are pruned.");
