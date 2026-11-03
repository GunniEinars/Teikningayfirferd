// CORE-AI-6: selected-record context keys and navigation-target validation.
// The production helper is imported directly; no copied implementation.

import assert from "node:assert/strict";
import {
  answerIsCurrent,
  assistantContextKey,
  comparisonContext,
  findingContext,
  resolveComparisonTarget,
  resolveFindingTarget,
} from "../src/assistant_context.ts";

const finding = { kind: "phase3_finding", finding_id: 5, title_is: "Fimm" };
const otherFinding = { kind: "visual_finding", finding_id: 5, title_is: "Sjónræn" };
const comparison = {
  comparison_id: 3,
  source_value: "1500",
  target_value: "1500",
  unit: "mm",
};
const otherComparison = { comparison_id: 4, source_value: "1500", target_value: "1510" };

const contract = {
  run: { run_id: "run-1" },
  findings: [finding, otherFinding],
  comparisons: { items: [comparison, otherComparison] },
};

const findingCtx = findingContext("prj-1", "run-1", finding);
const comparisonCtx = comparisonContext("prj-1", "run-1", comparison);
assert.deepEqual(findingCtx, {
  kind: "finding",
  project_id: "prj-1",
  run_id: "run-1",
  finding_kind: "phase3_finding",
  finding_id: 5,
});
assert.deepEqual(comparisonCtx, {
  kind: "comparison",
  project_id: "prj-1",
  run_id: "run-1",
  comparison_id: 3,
});
assert.notEqual(
  assistantContextKey(findingCtx),
  assistantContextKey(comparisonCtx),
  "finding and comparison context keys never collide",
);
assert.notEqual(
  assistantContextKey(findingCtx),
  assistantContextKey({ ...findingCtx, finding_kind: "visual_finding" }),
  "co-located finding ids from different kinds never collide",
);

function answer(context, overrides = {}) {
  return {
    scope: {
      project_id: "prj-1",
      run_id: "run-1",
      contract_version: "1.32.1",
      generated_at: "2026-11-02T00:00:00Z",
    },
    context,
    ...overrides,
  };
}

const current = answer({ status: "resolved", kind: "finding", finding_kind: "phase3_finding", finding_id: 5 });
const link = { kind: "finding", finding_kind: "phase3_finding", finding_id: 5 };
assert.equal(answerIsCurrent(current, contract, "prj-1"), true);
assert.equal(answerIsCurrent(current, contract, "prj-2"), false, "other project rejected");
assert.equal(
  answerIsCurrent(answer(null, { scope: { ...current.scope, run_id: "run-0" } }), contract, "prj-1"),
  false,
  "stale run rejected",
);

assert.deepEqual(
  resolveFindingTarget(link, current, contract, "prj-1"),
  finding,
  "the selected finding resolves to the existing Results record",
);
assert.equal(
  resolveFindingTarget(
    { ...link, finding_kind: "visual_finding", finding_id: 5 },
    current,
    contract,
    "prj-1",
  ),
  null,
  "a link that disagrees with the resolved context is rejected",
);
assert.equal(
  resolveFindingTarget({ ...link, finding_id: 99 }, current, contract, "prj-1"),
  null,
  "an unknown finding id is rejected",
);
assert.equal(
  resolveFindingTarget(link, current, contract, "prj-2"),
  null,
  "a cross-project answer cannot navigate",
);

const comparisonAnswer = answer({ status: "resolved", kind: "comparison", comparison_id: 3 });
const comparisonLink = { kind: "comparison", comparison_id: 3 };
assert.deepEqual(
  resolveComparisonTarget(comparisonLink, comparisonAnswer, contract, "prj-1"),
  comparison,
  "the selected comparison resolves to the existing Results record",
);
assert.equal(
  resolveComparisonTarget({ ...comparisonLink, comparison_id: 4 }, comparisonAnswer, contract, "prj-1"),
  null,
  "a comparison link that disagrees with the resolved context is rejected",
);
assert.equal(
  resolveComparisonTarget(comparisonLink, comparisonAnswer, { ...contract, run: { run_id: "run-2" } }, "prj-1"),
  null,
  "a run mismatch cannot navigate",
);

// No selected context: the answer is still project/run-checked, but the
// navigation target must simply be the actual record named by the answer.
const uncontextual = answer({ status: "absent" });
assert.deepEqual(
  resolveFindingTarget(link, uncontextual, contract, "prj-1"),
  finding,
  "an ordinary answer still resolves its own current link",
);

console.log("Assistant context OK: selected keys, project/run scope and navigation targets validated.");
