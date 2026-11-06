// Drawing Review list-view regression tests.
//
// These exercise the exact production helpers in `src/findings.ts` that decide
// which findings are visible in Virkar/Allar/Hafnað and which row becomes
// selected after the current row leaves the view. No DOM or project data is used.

import assert from "node:assert/strict";
import {
  nextReviewListFinding,
  reviewListFindings,
  reviewListIncludes,
  reviewSelectionAfterMutation,
} from "../src/findings.ts";

const finding = (id, review_status, severity = "inquiry") => ({
  finding_id: id,
  kind: "phase3_finding",
  review_status,
  severity,
  category: "conflicting_marker_target",
  confidence: "possible_inconsistency",
  title_is: `Finding ${id}`,
  summary_is: "",
  detail_is: "",
  review_note: null,
  reviewed_by: null,
  reviewed_at: null,
  review_revision: 0,
  fingerprint: `fp-${id}`,
  evidence: {},
});

const all = [
  finding(1, "unreviewed"),
  finding(2, "accepted"),
  finding(3, "open"),
  finding(4, "rejected"),
  finding(5, "deferred"),
  finding(6, "resolved"),
  finding(7, "rejected"),
];

const ids = (rows) => rows.map((f) => f.finding_id);

// Every saved decision except rejection remains actionable in the default view.
assert.deepEqual(ids(reviewListFindings(all, "active")), [1, 2, 3, 5, 6]);
assert.deepEqual(ids(reviewListFindings(all, "rejected")), [4, 7]);
assert.deepEqual(ids(reviewListFindings(all, "all")), [1, 2, 3, 4, 5, 6, 7]);
assert.equal(reviewListFindings(all, "active").length, 5);
assert.equal(reviewListFindings(all, "rejected").length, 2);
assert.equal(reviewListFindings(all, "all").length, 7);

// The status label is the saved status, so each row keeps its own semantics.
assert.equal(reviewListIncludes(finding(8, "unreviewed"), "active"), true);
assert.equal(reviewListIncludes(finding(8, "open"), "active"), true);
assert.equal(reviewListIncludes(finding(8, "accepted"), "active"), true);
assert.equal(reviewListIncludes(finding(8, "deferred"), "active"), true);
assert.equal(reviewListIncludes(finding(8, "resolved"), "active"), true);
assert.equal(reviewListIncludes(finding(8, "rejected"), "active"), false);

// A rejected current row is removed from Virkar: the nearest following active
// row is selected, and a last-row rejection falls back to the nearest preceding
// active row instead of becoming a blank detail.
assert.equal(nextReviewListFinding(all, "active", "phase3_finding:4")?.finding_id, 5);
assert.equal(nextReviewListFinding(all, "active", "phase3_finding:7")?.finding_id, 6);
assert.equal(nextReviewListFinding(all, "active", "phase3_finding:1")?.finding_id, 2);

// A row that is still visible advances normally and wraps at the end.
assert.equal(nextReviewListFinding(all, "active", "phase3_finding:6")?.finding_id, 1);
assert.equal(nextReviewListFinding(all, "all", "phase3_finding:7")?.finding_id, 1);
assert.equal(nextReviewListFinding(all, "rejected", "phase3_finding:7")?.finding_id, 4);

// Changing a rejected row back to accepted leaves the Hafnað view; the next
// rejected row is selected. Changing it while viewing Allar keeps it visible.
const reactivated = all.map((f) =>
  f.finding_id === 4 ? { ...f, review_status: "accepted" } : f,
);
assert.equal(nextReviewListFinding(reactivated, "rejected", "phase3_finding:4")?.finding_id, 7);
assert.equal(reviewListIncludes(reactivated.find((f) => f.finding_id === 4), "active"), true);

// Empty views and a missing selection are deterministic.
assert.equal(nextReviewListFinding([], "active", null), null);
assert.equal(nextReviewListFinding([finding(9, "rejected")], "active", "phase3_finding:9"), null);
assert.equal(nextReviewListFinding(all, "active", null)?.finding_id, 1);

// A persisted status change never changes the selected view.
// Allar keeps the row (including a rejection); Virkar/Hafnað move within the
// same view and clear it only when no row still matches.
assert.deepEqual(reviewSelectionAfterMutation(all, "all", "phase3_finding:4", false), {
  keepCurrent: true,
  next: null,
});
assert.deepEqual(reviewSelectionAfterMutation(all, "active", "phase3_finding:4", false), {
  keepCurrent: false,
  next: all[4],
});
assert.equal(
  reviewSelectionAfterMutation(all, "active", "phase3_finding:4", false).next?.finding_id,
  5,
);
assert.deepEqual(reviewSelectionAfterMutation(all, "rejected", "phase3_finding:4", false), {
  keepCurrent: true,
  next: null,
});
assert.equal(
  reviewSelectionAfterMutation(reactivated, "rejected", "phase3_finding:4", false).next?.finding_id,
  7,
);
assert.deepEqual(reviewSelectionAfterMutation(reactivated, "rejected", "phase3_finding:4", true), {
  keepCurrent: true,
  next: null,
});
assert.deepEqual(
  reviewSelectionAfterMutation([finding(9, "rejected")], "active", "phase3_finding:9", false),
  { keepCurrent: false, next: null },
);

console.log("Review list view OK: active/all/rejected, statuses, save-following and filter-preserving selection.");
