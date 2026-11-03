// Project-page analysis status projections.
//
// These exercise the exact production helpers (`src/analysis_view_state.ts`)
// with the source shapes produced by visual-status, review-contract and
// run-status. No DOM, project data or engine process is used.

import assert from "node:assert/strict";
import {
  isRecordedV1,
  ocrPlaceholder,
  progressPlaceholder,
  resumeNotice,
  selectReconciliation,
  v2ResumeModeRefused,
} from "../src/analysis_view_state.ts";

// A core run-status reconciliation has no V2 projection (the real observed
// shape). The contract and visual status do. The merged source must win.
const runOnly = { v1_complete: true, processing_complete: true };
const contractMerged = {
  v1_complete: true,
  processing_complete: true,
  v2: { status: "insufficient", complete: false, pending_tasks: 0 },
  v2_complete: false,
};
const visualMerged = {
  v2: { status: "completed", complete: true, pending_tasks: 0 },
  v2_complete: true,
};

assert.equal(
  selectReconciliation({ visual: visualMerged, contract: contractMerged, run: runOnly }),
  visualMerged,
  "the live visual/V2 poll is the first source",
);
assert.equal(
  selectReconciliation({ visual: undefined, contract: contractMerged, run: runOnly }),
  contractMerged,
  "the merged contract must win over a V2-less run-status fallback",
);
assert.equal(
  selectReconciliation({ visual: null, contract: undefined, run: runOnly }),
  runOnly,
  "the run-status fallback is still used when nothing else exists",
);
assert.equal(selectReconciliation({}), null, "no source is not an empty projection");
assert.equal(
  selectReconciliation({ visual: [], contract: null, run: "nope" }),
  null,
  "non-object values are ignored",
);

// Placeholder states: loading must never claim "not run", and a loaded
// contract with a missing run-status must not claim a clean start either.
assert.equal(
  progressPlaceholder({ loading: true, hasRun: false, hasJob: false, hasContract: false }),
  "loading",
);
assert.equal(
  progressPlaceholder({ loading: false, hasRun: false, hasJob: false, hasContract: true }),
  "unavailable",
);
assert.equal(
  progressPlaceholder({ loading: false, hasRun: false, hasJob: false, hasContract: false }),
  "not_started",
);
assert.equal(
  progressPlaceholder({ loading: true, hasRun: true, hasJob: false, hasContract: true }),
  "ready",
  "a loaded run wins over a stale loading flag",
);

assert.equal(ocrPlaceholder(true, false), "loading");
assert.equal(ocrPlaceholder(false, false), "unknown");
assert.equal(ocrPlaceholder(true, true), "ready");

// Resume guidance: historical V1 runs must direct the operator to a fresh
// full review, never to a resume the engine will refuse.
assert.equal(
  resumeNotice({
    production: true,
    recordedV1: true,
    active: false,
    paused: false,
    remaining: 42,
    resumable: false,
  }),
  "fresh_required",
);
assert.equal(
  resumeNotice({
    production: true,
    recordedV1: false,
    active: false,
    paused: false,
    remaining: 42,
    resumable: false,
  }),
  "resume_available",
);
assert.equal(
  resumeNotice({
    production: true,
    recordedV1: true,
    active: false,
    paused: true,
    remaining: 42,
    resumable: true,
  }),
  "none",
  "a paused run already has a Pause notice",
);
assert.equal(
  resumeNotice({
    production: true,
    recordedV1: true,
    active: true,
    paused: false,
    remaining: 42,
    resumable: true,
  }),
  "none",
  "an active run has nothing to resume",
);
assert.equal(
  resumeNotice({
    production: true,
    recordedV1: true,
    active: false,
    paused: false,
    remaining: 0,
    resumable: false,
  }),
  "none",
  "no outstanding work and no resumable checkpoint",
);

assert.equal(isRecordedV1({ analysis_mode: { mode: "v2_engineering" } }), false);
assert.equal(isRecordedV1({ analysis_mode: { mode: "v1" } }), true);
assert.equal(isRecordedV1({ analysis_mode: { mode: null } }), true);
assert.equal(isRecordedV1(null), false, "an absent contract is not a V1 claim");

assert.equal(
  v2ResumeModeRefused({
    active: false,
    analysis_mode: "v2_engineering",
    failure_kind: "analysis_mode_refused",
  }),
  true,
);
assert.equal(
  v2ResumeModeRefused({
    active: true,
    analysis_mode: "v2_engineering",
    failure_kind: "analysis_mode_refused",
  }),
  false,
  "an active job is not a terminal refusal",
);
assert.equal(
  v2ResumeModeRefused({
    active: false,
    analysis_mode: "v2_engineering",
    failure_kind: "v2_dev_refused",
  }),
  false,
);

console.log("Analysis view state OK: reconciliation, placeholders, resume guidance.");
