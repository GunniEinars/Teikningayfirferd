// CR32: user-centred missing-drawing projection.
// The production helper is imported directly; no copied implementation.

import assert from "node:assert/strict";
import { buildMissingDrawingRows } from "../src/missing_drawings.ts";

function finding(overrides = {}) {
  const base = {
    finding_id: 1,
    kind: "phase3_finding",
    review_status: "unreviewed",
    machine_stale: false,
    issue_class: "document_completeness",
    evidence: {
      source: null,
      source_locations: [],
      target_locations: [],
      target_references: [],
      linked_drawings: [],
    },
  };
  return { ...base, ...overrides, evidence: { ...base.evidence, ...(overrides.evidence ?? {}) } };
}

const side = (drawing_identifier, observed = true) => ({
  role: "source",
  evidence_role: "reference",
  observed_evidence: observed,
  evidence_id: 1,
  drawing_identifier,
  page_uid: "p",
  page_index: 0,
  pdf: { rel_path: `${drawing_identifier}.pdf`, available: true },
  frame: {},
  location: {},
});

const ref = (identifier, occurrence_count, stored = "target_absent") => ({
  drawing_identifier: identifier,
  reference_identifier: identifier,
  resolution_status: "missing",
  stored_resolution_status: stored,
  resolved: false,
  page_uid: null,
  page_index: null,
  rel_path: null,
  pdf: { rel_path: null, available: false },
  observed_evidence: false,
  occurrence_count,
});

// 1. Grouping, occurrence summation and source collection.
const rows = buildMissingDrawingRows([
  finding({
    finding_id: 1,
    evidence: {
      source_locations: [side("TC-001"), side("TC-002")],
      target_references: [ref("TARGET-A", 3)],
    },
  }),
  finding({
    finding_id: 2,
    review_status: "deferred",
    evidence: {
      source_locations: [side("TC-002"), side("TC-003")],
      target_references: [ref("TARGET-B", 1)],
    },
  }),
]);
assert.equal(rows.length, 2, "one row per distinct target identifier");
assert.deepEqual(rows.map((r) => r.identifier), ["TARGET-A", "TARGET-B"], "sorted by identifier");
assert.equal(rows[0].occurrences, 3);
assert.deepEqual(rows[0].sourceDrawings, ["TC-001", "TC-002"]);
assert.deepEqual(rows[0].reviewStates, ["unreviewed"]);
assert.deepEqual(rows[1].reviewStates, ["deferred"]);
assert.equal(rows[0].resolutionStatus, "target_absent");
assert.equal(rows[0].representativeKind, "phase3_finding");
assert.equal(rows[0].representativeFindingId, 1);

// 2. A second finding for the same target merges occurrences and review states.
const merged = buildMissingDrawingRows([
  finding({ finding_id: 1, evidence: { target_references: [ref("TARGET-A", 2)] } }),
  finding({
    finding_id: 2,
    review_status: "accepted",
    evidence: { target_references: [ref("TARGET-A", 4)] },
  }),
]);
assert.equal(merged.length, 1);
assert.equal(merged[0].occurrences, 6);
assert.deepEqual(merged[0].reviewStates.sort(), ["accepted", "unreviewed"]);

// 3. A non-document-completeness finding never enters the missing-drawing card.
const quality = buildMissingDrawingRows([
  finding({
    finding_id: 9,
    issue_class: "documentary",
    evidence: { target_references: [ref("MALFORMED-1", 1, "invalid")] },
  }),
]);
assert.equal(quality.length, 0, "reference-quality stays in the ordinary findings list");

// 4. Stale findings and unobserved source locations are excluded.
const stale = buildMissingDrawingRows([
  finding({
    finding_id: 3,
    machine_stale: true,
    evidence: { target_references: [ref("TARGET-C", 1)] },
  }),
  finding({
    finding_id: 4,
    evidence: {
      source_locations: [side("TC-001", false), side("TC-004", true)],
      target_references: [ref("TARGET-D", 1)],
    },
  }),
]);
assert.deepEqual(stale.map((r) => r.identifier), ["TARGET-D"]);
assert.deepEqual(stale[0].sourceDrawings, ["TC-004"], "context-only source rows are not observations");

// 5. No target references means no row.
const none = buildMissingDrawingRows([finding({ finding_id: 5 })]);
assert.equal(none.length, 0);

console.log("missing-drawings contract: PASS");
