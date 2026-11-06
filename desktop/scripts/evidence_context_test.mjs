// PDF evidence generation guard.
//
// Reproduces the cross-project race: two updatePanes calls start in order, the
// old project's slow PDF load finishes after the new project's update began.
// Only the newest update for the still-current project/run may touch the pane.

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  PaneEvidenceGuard,
  paneEvidenceContextKey,
} from "../src/pdf/evidence_context.ts";

const guard = new PaneEvidenceGuard();

const projectA = { projectId: "prj-A", runId: "run-A1" };
const projectB = { projectId: "prj-B", runId: "run-B1" };
const projectASecondRun = { projectId: "prj-A", runId: "run-A2" };

// First load starts.
const a = guard.begin(projectA);
assert.equal(a.changed, true);
assert.equal(guard.isCurrent(a.seq, projectA), true);

// Project switch invalidates the old in-flight load before its await resumes.
const b = guard.begin(projectB);
assert.equal(b.changed, true);
assert.equal(guard.isCurrent(a.seq, projectA), false);
assert.equal(guard.isCurrent(b.seq, projectB), true);

// The old load cannot become current again even if its project is selected.
assert.equal(guard.isCurrent(a.seq, projectA), false);

// A same-project re-analysis (new run id) is a different evidence generation.
const a2 = guard.begin(projectASecondRun);
assert.equal(a2.changed, true);
assert.equal(guard.isCurrent(b.seq, projectB), false);
assert.equal(guard.isCurrent(a2.seq, projectASecondRun), true);

// An unchanged project/run remains stable: selection changes within one run do
// not invalidate the loaded document, so the pane can reuse it.
const a3 = guard.begin(projectASecondRun);
assert.equal(a3.changed, false);
assert.equal(guard.isCurrent(a2.seq, projectASecondRun), false);
assert.equal(guard.isCurrent(a3.seq, projectASecondRun), true);

// A late completion from the first generation is still refused.
assert.equal(guard.isCurrent(a.seq, projectA), false);
assert.equal(guard.isCurrent(b.seq, projectB), false);

// Teardown / explicit invalidation refuses every outstanding await.
guard.invalidate();
assert.equal(guard.isCurrent(a3.seq, projectASecondRun), false);
const afterInvalidate = guard.begin(projectASecondRun);
assert.equal(afterInvalidate.changed, true);
assert.equal(guard.isCurrent(afterInvalidate.seq, projectASecondRun), true);

// The key is exact: a null run id is not the same as any concrete run id.
assert.notEqual(
  paneEvidenceContextKey({ projectId: "prj-A", runId: null }),
  paneEvidenceContextKey({ projectId: "prj-A", runId: "run-A1" }),
);

// The production review view must actually use the guard, scope by run id and
// re-check the generation after every asynchronous pane operation.
const viewSource = readFileSync(
  new URL("../src/views/teikningayfirferd.ts", import.meta.url),
  "utf8",
);
assert.match(viewSource, /paneEvidenceGuard\.begin\(paneContext\)/);
assert.match(viewSource, /state\.contract\?\.run\.run_id/);
assert.ok(
  (viewSource.match(/if \(!stillCurrent\(\)\) return;/g) ?? []).length >= 4,
  "every awaited pane operation must re-check the evidence generation",
);
assert.ok(
  !viewSource.includes("panesProjectId"),
  "project-only stale tracking must not remain",
);

console.log("evidence_context_test: ok");
