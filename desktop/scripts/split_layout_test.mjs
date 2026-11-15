// EV-16B-1: split-layout visibility regression tests.
//
// Reproduces the reported sequence: maximise left, then maximise right. The old
// renderer hid the source pane when maximising right without restoring the
// target pane it had hidden when maximising left, so both viewers went blank.

import assert from "node:assert/strict";
import { splitVisibility } from "../src/split_layout.ts";

const seen = (max) => {
  const v = splitVisibility(max);
  return [v.source && "source", v.target && "target", v.splitter && "splitter"]
    .filter(Boolean)
    .join(",");
};

const walk = ["left", "right", "none", "left", "right"];
const expected = [
  "source",
  "target",
  "source,target,splitter",
  "source",
  "target",
];

for (let i = 0; i < walk.length; i += 1) {
  assert.equal(
    seen(walk[i]),
    expected[i],
    `after ${walk.slice(0, i + 1).join(" -> ")} the visible set must be ${expected[i]}`,
  );
}

// The exact reported defect: from side-by-side, maximise left and then
// maximise right. At no step may both viewers be hidden.
const sequence = ["none", "left", "right", "none", "left", "right"];
for (const max of sequence) {
  const v = splitVisibility(max);
  assert.equal(typeof v.source, "boolean");
  assert.equal(typeof v.target, "boolean");
  assert.equal(typeof v.splitter, "boolean");
  assert.ok(
    v.source || v.target,
    `maximise=${max} must leave at least one drawings pane visible`,
  );
  assert.equal(
    v.splitter,
    v.source && v.target,
    "the splitter is visible exactly when both panes are visible",
  );
}

// Two panes only in the side-by-side state.
assert.equal(seen("none"), "source,target,splitter");

console.log("split layout: 6 sequence steps + 6 state invariants passed");
