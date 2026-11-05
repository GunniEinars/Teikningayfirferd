// Bulk-review selection contract.
//
// These exercise the exact production helpers in `src/review_multiselect.ts`.
// No DOM, project data or database is used: the test proves stable-identity
// range math, filter/stale pruning and the eligible/ineligible split that the
// confirmation dialog shows to the reviewer.

import assert from "node:assert/strict";
import {
  clearReviewMulti,
  disableReviewMulti,
  emptyReviewMulti,
  enableReviewMulti,
  focusReviewMulti,
  moveReviewFocus,
  pruneReviewMulti,
  rangeReviewMulti,
  selectAllReviewMulti,
  splitBulkEligibility,
  toggleReviewMulti,
} from "../src/review_multiselect.ts";

const visible = ["phase3_finding:1", "phase3_finding:2", "phase3_finding:3", "visual_finding:4"];
const sel = (s) => s.selected;

// Entry is explicit and keeps the active evidence row as the initial focus.
let state = enableReviewMulti(emptyReviewMulti(), "phase3_finding:2");
assert.equal(state.active, true);
assert.deepEqual(sel(state), []);
assert.equal(state.anchor, "phase3_finding:2");
assert.equal(state.focused, "phase3_finding:2");

// Ordinary click toggles one row; a second click deselects it.
state = toggleReviewMulti(state, visible, "phase3_finding:1");
assert.deepEqual(sel(state), ["phase3_finding:1"]);
assert.equal(state.anchor, "phase3_finding:1");
state = toggleReviewMulti(state, visible, "phase3_finding:1");
assert.deepEqual(sel(state), []);

// Ctrl-click has the same stable toggle semantics and does not clear others.
state = toggleReviewMulti(state, visible, "phase3_finding:2");
state = toggleReviewMulti(state, visible, "visual_finding:4");
assert.deepEqual(sel(state), ["phase3_finding:2", "visual_finding:4"]);
assert.equal(state.anchor, "visual_finding:4");

// Shift-click selects the contiguous displayed range from the anchor.
state = toggleReviewMulti(state, visible, "phase3_finding:1");
state = rangeReviewMulti(state, visible, "phase3_finding:3", false);
assert.deepEqual(sel(state), [
  "phase3_finding:1",
  "phase3_finding:2",
  "phase3_finding:3",
]);
assert.equal(state.anchor, "phase3_finding:1");
assert.equal(state.focused, "phase3_finding:3");

// Repeated Shift-click shrinks/extends from the same anchor.
state = rangeReviewMulti(state, visible, "phase3_finding:2", false);
assert.deepEqual(sel(state), ["phase3_finding:1", "phase3_finding:2"]);
assert.equal(state.anchor, "phase3_finding:1");

// Ctrl+Shift extends without removing a pre-existing selection. The anchor is
// deliberately independent from those pre-selected rows.
state = {
  ...state,
  selected: ["phase3_finding:3", "visual_finding:4"],
  anchor: "phase3_finding:1",
  focused: "visual_finding:4",
};
state = rangeReviewMulti(state, visible, "phase3_finding:2", true);
assert.deepEqual(sel(state), [
  "phase3_finding:1",
  "phase3_finding:2",
  "phase3_finding:3",
  "visual_finding:4",
]);

// Select all is scoped to the currently visible filtered list.
const filtered = ["phase3_finding:2", "phase3_finding:3"];
let all = selectAllReviewMulti(state, filtered);
assert.deepEqual(sel(all), filtered);
assert.equal(all.anchor, "phase3_finding:2");

// Arrow movement changes focus only, never selection or engineering data.
const beforeMove = sel(all);
let moved = moveReviewFocus(all, filtered, 1);
assert.equal(moved.focused, "phase3_finding:3");
assert.deepEqual(sel(moved), beforeMove);
moved = moveReviewFocus(moved, filtered, 1);
assert.equal(moved.focused, "phase3_finding:3", "movement clamps at the end");
moved = moveReviewFocus(moved, filtered, -1);
assert.equal(moved.focused, "phase3_finding:2");

// Explicit focus does not alter membership.
const focused = focusReviewMulti(moved, filtered, "phase3_finding:3");
assert.equal(focused.focused, "phase3_finding:3");
assert.deepEqual(sel(focused), beforeMove);

// Escape's first step clears membership but retains explicit mode/focus.
const cleared = clearReviewMulti(focused);
assert.deepEqual(sel(cleared), []);
assert.equal(cleared.anchor, null);
assert.equal(cleared.active, true);
assert.equal(cleared.focused, "phase3_finding:3");

// Leaving the mode discards the selection.
const off = disableReviewMulti(cleared);
assert.equal(off.active, false);
assert.deepEqual(sel(off), []);

// A filter/run change prunes stale identities and never keeps hidden rows.
let stale = enableReviewMulti(emptyReviewMulti(), "phase3_finding:9");
stale = { ...stale, selected: ["phase3_finding:1", "phase3_finding:9"], anchor: "phase3_finding:9" };
const pruned = pruneReviewMulti(stale, ["phase3_finding:2", "phase3_finding:3"]);
assert.deepEqual(sel(pruned), []);
assert.equal(pruned.anchor, null);
assert.equal(pruned.focused, "phase3_finding:2");

// Eligible/ineligible split mirrors the engine's same-status/no-change rule.
const findings = [
  { key: "a", review_status: "unreviewed", review_note: null },
  { key: "b", review_status: "accepted", review_note: "existing" },
  { key: "c", review_status: "rejected", review_note: "old" },
  { key: "d", review_status: "deferred", review_note: null },
];
const keyOf = (f) => f.key;
let split = splitBulkEligibility(findings, ["a", "b", "c"], keyOf, "accepted", null);
assert.deepEqual(split.eligible.map(keyOf), ["a", "c"]);
assert.deepEqual(split.ineligible.map(keyOf), ["b"]);

// A shared note makes a same-status row eligible only when it actually differs.
split = splitBulkEligibility(findings, ["a", "b"], keyOf, "accepted", "existing");
assert.deepEqual(split.eligible.map(keyOf), ["a"]);
assert.deepEqual(split.ineligible.map(keyOf), ["b"]);
split = splitBulkEligibility(findings, ["a", "b"], keyOf, "accepted", "new shared note");
assert.deepEqual(split.eligible.map(keyOf), ["a", "b"]);

// A mixed review-state selection can be decided; every selected row is counted.
split = splitBulkEligibility(findings, ["a", "b", "c", "d"], keyOf, "resolved", null);
assert.equal(split.eligible.length, 4);
assert.equal(split.ineligible.length, 0);

// Several hundred visible rows remain bounded and stable.
const many = Array.from({ length: 300 }, (_, index) => `visual_finding:${index + 1}`);
let manyState = enableReviewMulti(emptyReviewMulti(), many[0]);
manyState = selectAllReviewMulti(manyState, many);
assert.equal(manyState.selected.length, 300);
manyState = rangeReviewMulti(manyState, many, many[299], false);
assert.deepEqual(manyState.selected, many);
const manyPruned = pruneReviewMulti(manyState, many.slice(0, 250));
assert.equal(manyPruned.selected.length, 250);

console.log("Bulk review selection OK: stable ids, Ctrl/Shift ranges, scoped Ctrl+A, pruning and eligibility.");
