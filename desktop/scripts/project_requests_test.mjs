// Cross-project request-generation regression tests.
//
// These exercise the exact production guard (`src/project_requests.ts`) that
// `state.ts` uses for every project-scoped loader. The failure mode being
// prevented is real: a slow IPC response for project A must never overwrite the
// shared UI model after the operator has selected project B (including an
// A -> B -> A sequence, where comparing ids alone would be insufficient).

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { ProjectRequestRegistry } from "../src/project_requests.ts";

const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function harness() {
  const selection = { value: null };
  const registry = new ProjectRequestRegistry(() => selection.value);
  const model = { contract: null };
  const loadContract = async (projectId, ms) => {
    const ticket = registry.begin("contract", projectId);
    await delay(ms);
    if (!ticket.isCurrent()) return false;
    model.contract = projectId;
    return true;
  };
  return { selection, registry, model, loadContract };
}

// 1. Project A -> Project B while A's slow response is in flight.
{
  const h = harness();
  h.selection.value = "A";
  const slowA = h.loadContract("A", 40);
  await delay(5);
  h.selection.value = "B";
  h.registry.invalidateProject();
  assert.equal(await h.loadContract("B", 1), true);
  assert.equal(h.model.contract, "B");
  assert.equal(await slowA, false);
  assert.equal(h.model.contract, "B", "A must not overwrite B");
}

// 2. A -> B -> A with out-of-order responses: the A response from the first
//    selection must not be mistaken for the new A selection.
{
  const h = harness();
  h.selection.value = "A";
  const firstA = h.loadContract("A", 40);
  await delay(5);
  h.selection.value = "B";
  h.registry.invalidateProject();
  const b = h.loadContract("B", 30);
  await delay(5);
  h.selection.value = "A";
  h.registry.invalidateProject();
  const secondA = h.loadContract("A", 1);
  assert.equal(await secondA, true);
  assert.equal(h.model.contract, "A");
  assert.equal(await b, false);
  assert.equal(await firstA, false);
  assert.equal(h.model.contract, "A");
}

// 3. Rapid repeated project switching: only the final selection may win.
{
  const h = harness();
  const pending = [];
  for (let i = 0; i < 25; i += 1) {
    h.selection.value = `P${i}`;
    h.registry.invalidateProject();
    pending.push(h.loadContract(`P${i}`, 30 - i));
  }
  const results = await Promise.all(pending);
  assert.equal(results.filter(Boolean).length, 1, "exactly one response wins");
  assert.equal(h.model.contract, "P24");
}

// 4. Same project, newer refresh: an older response cannot replace a newer one.
{
  const h = harness();
  h.selection.value = "A";
  const older = h.loadContract("A", 40);
  await delay(5);
  const newer = h.loadContract("A", 1);
  assert.equal(await newer, true);
  assert.equal(h.model.contract, "A");
  assert.equal(await older, false, "older same-project response is stale");
}

// 5. A superseded request failing must not clear a newer successful result.
{
  const h = harness();
  h.selection.value = "A";
  const failing = (async () => {
    const ticket = h.registry.begin("contract", "A");
    await delay(40);
    if (!ticket.isCurrent()) return false;
    h.model.contract = null;
    return true;
  })();
  await delay(5);
  const newer = h.loadContract("A", 1);
  assert.equal(await newer, true);
  assert.equal(await failing, false);
  assert.equal(h.model.contract, "A");
}

// 6. Selection revalidation survives a project that is selected again after a
//    long delay; a request for a non-selected project is never current.
{
  const h = harness();
  h.selection.value = "A";
  const wrong = h.registry.begin("contract", "B");
  assert.equal(wrong.isCurrent(), false);
  const right = h.registry.begin("contract", "A");
  assert.equal(right.isCurrent(), true);
  h.selection.value = "B";
  assert.equal(right.isCurrent(), false, "selection is checked dynamically");
}

console.log("project_requests_test: all cross-project generation checks passed");

// 7. Production wiring contract: the actual loaders in state.ts must use the
//    guard. The registry tests above prove the primitive; this assertion prevents
//    a loader from silently dropping its `isCurrent()` check later. It is
//    deliberately a narrow source contract, not a substitute for the ordering
//    tests above.
{
  const stateSource = readFileSync(new URL("../src/state.ts", import.meta.url), "utf8");
  const required = [
    "loadContract",
    "refreshRunStatus",
    "refreshVisualStatus",
    "refreshJob",
    "loadReviewHistory",
    "saveReview",
    "startAnalysis",
    "loadProjects",
  ];
  for (const name of required) {
    const start = stateSource.indexOf(`export async function ${name}`);
    assert.ok(start >= 0, `${name} not found in state.ts`);
    const next = stateSource.indexOf("\nexport ", start + 1);
    const body = stateSource.slice(start, next === -1 ? undefined : next);
    assert.match(body, /ticket\.isCurrent\(\)/, `${name} must check its request ticket`);
  }
  assert.doesNotMatch(
    stateSource,
    /state\.(contract|runStatus|visualStatus|job)\s*=\s*await\s/,
    "a project-scoped loader assigns a raw await result without a ticket",
  );
  assert.match(
    stateSource,
    /state\.reviewDraft = \{ \.\.\.draft, saving: true, dirty: false \}/,
    "saveReview must mark the submitted snapshot clean before awaiting",
  );
  assert.doesNotMatch(
    stateSource,
    /if \(!ticket\.isCurrent\(\)\) return true;/,
    "a stale review save must not report success (callers advance selection)",
  );

  // A start response must not share the `job` kind with `refreshJob`: a status
  // poll that begins while start_analysis is in flight would otherwise make the
  // newly started job's own response "stale", leaving a running backend job
  // untracked and the UI showing an older completed run.
  assert.match(
    stateSource,
    /projectRequests\.begin\("start", project\.id\)/,
    "startAnalysis must use its own request kind",
  );
}

console.log("state wiring contract: all guarded loaders present");

