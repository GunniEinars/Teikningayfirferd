/**
 * EV-14C — independent adversarial review probes for the desktop surfaces
 * changed since the 0.9.7 build input (943586d).
 *
 * Read-only review harness. Every probe imports the production modules (or reads
 * the production source where a behaviour is DOM-bound) and asserts the CORRECT
 * behaviour. A confirmed defect is an entry in EXPECTED_DEFECTS: its probe must
 * fail, and an unexpected pass is itself a failure of this script.
 *
 * No drawing, project, database, installed application or provider is touched.
 * Synthetic objects only. Run with:
 *   node --experimental-strip-types scripts/ev14c_review_probes.mjs
 */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { registerHooks } from "node:module";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

import {
  PREVIOUS_DECISION_GENERIC_REASON_KEY,
  confirmationNote,
  hasKnownReviewStatus,
  previousDecisionView,
} from "../src/previous_decision.ts";
import { formatMm, formatMmWithUnit } from "../src/format.ts";
import {
  defaultReviewListMode,
  hasPendingPreviousDecision,
  isUndecided,
  modeToRevealFinding,
  nextUndecidedFinding,
  reviewListIncludes,
} from "../src/findings.ts";
import {
  REVIEW_DRAFT_MAX_NOTE,
  REVIEW_DRAFT_PREFIX,
  REVIEW_DRAFT_TTL_MS,
  clearDraft,
  draftKey,
  loadDraft,
  loadDraftDetailed,
  saveDraft,
  sweepExpired,
} from "../src/review_draft_store.ts";
import { emptyReviewMulti } from "../src/review_multiselect.ts";
import { initialRemoveState, nextRemoveState } from "../src/settings_remove.ts";
import { t } from "../src/i18n.ts";

const HERE = dirname(fileURLToPath(import.meta.url));
const SRC = resolve(HERE, "..", "src");
const ROOT = resolve(HERE, "..", "..");
const source = (rel) => readFileSync(join(ROOT, rel), "utf8");

// ---------------------------------------------------------------------------
// Module hooks: the state store and the viewer import browser/Tauri modules.
// Only those specifiers are stubbed; the production modules under test are real.
// ---------------------------------------------------------------------------

const stub = (text) => `data:text/javascript,${encodeURIComponent(text)}`;
const API_STUB = stub(
  "export const api = globalThis.__EV14C_API__; export const errorMessage = (e) => String((e && e.message) || e);",
);
const VIEWER_STUBS = {
  pdfjs: stub(
    "export const GlobalWorkerOptions = {}; export default { GlobalWorkerOptions: {} };",
  ),
  api: stub("export const api = {}; export const errorMessage = (e) => String(e);"),
  i18n: stub("export const t = () => '';"),
  dom: stub(
    "export const clear = () => {}; export const h = () => null; export const icon = () => null;",
  ),
};

registerHooks({
  resolve(specifier, context, nextResolve) {
    const parent = context.parentURL || "";
    if (parent.includes("/src/state.ts") && specifier === "./api") {
      return { url: API_STUB, shortCircuit: true };
    }
    if (parent.includes("/src/pdf/viewer.ts")) {
      if (specifier === "pdfjs-dist" || specifier.includes("pdf.worker.min.mjs")) {
        return { url: VIEWER_STUBS.pdfjs, shortCircuit: true };
      }
      if (["../api", "../i18n", "../dom"].includes(specifier)) {
        return { url: VIEWER_STUBS[specifier.slice(3)], shortCircuit: true };
      }
    }
    if (
      parent.includes("/desktop/src/") &&
      specifier.startsWith(".") &&
      !/\.[cm]?[jt]s$/.test(specifier)
    ) {
      return nextResolve(`${specifier}.ts`, context);
    }
    return nextResolve(specifier, context);
  },
});

// ---------------------------------------------------------------------------
// Fake browser storage and API
// ---------------------------------------------------------------------------

class FakeStorage {
  constructor(entries = []) {
    this.map = new Map(entries);
    this.failRemove = false;
    this.failSet = false;
  }
  get length() {
    return this.map.size;
  }
  key(index) {
    return [...this.map.keys()][index] ?? null;
  }
  getItem(key) {
    return this.map.has(key) ? this.map.get(key) : null;
  }
  setItem(key, value) {
    if (this.failSet) throw new Error("QuotaExceededError");
    this.map.set(key, String(value));
  }
  removeItem(key) {
    if (this.failRemove) throw new Error("storage denied");
    this.map.delete(key);
  }
}

function installWindow(storage = new FakeStorage()) {
  globalThis.window = {
    localStorage: storage,
    setTimeout: (fn, ms) => setTimeout(fn, ms),
    clearTimeout: (handle) => clearTimeout(handle),
  };
  return storage;
}
installWindow();

const apiLog = [];
const delay = (ms) => new Promise((r) => setTimeout(r, ms));
const idle = (value) => async () => value;

/**
 * The stub module binds `api` to the object present at import time, so the
 * object identity is stable and each probe resets its methods in place.
 */
function defaultApi() {
  return {
    readReviewContract: async (id) => {
      apiLog.push(["readReviewContract", id]);
      return { run: { run_id: `run-${id}`, status: "completed" }, findings: [] };
    },
    runStatus: async (id) => {
      apiLog.push(["runStatus", id]);
      return { status: "completed" };
    },
    visualStatus: async (id) => {
      apiLog.push(["visualStatus", id]);
      return { status: "extracted" };
    },
    ocrStatus: async (id) => {
      apiLog.push(["ocrStatus", id]);
      return { state: "available" };
    },
    analysisJob: async (id) => {
      apiLog.push(["analysisJob", id]);
      return { active: false };
    },
    recoverInterrupted: async (...args) => {
      apiLog.push(["recoverInterrupted", ...args]);
      return {};
    },
    reconcileInterruptedRun: async (id) => {
      apiLog.push(["reconcileInterruptedRun", id]);
      return { changed: false };
    },
    startAnalysis: async (args) => {
      apiLog.push(["startAnalysis", args]);
      return { active: true };
    },
    listProjects: async () => [],
  };
}

const API = defaultApi();
globalThis.__EV14C_API__ = API;

function makeApi(overrides = {}) {
  for (const key of Object.keys(API)) delete API[key];
  Object.assign(API, defaultApi(), overrides);
  return API;
}

const stateUrl = pathToFileURL(join(SRC, "state.ts")).href;
const state = await import(stateUrl);
const viewer = await import(pathToFileURL(join(SRC, "pdf", "viewer.ts")).href);

// ---------------------------------------------------------------------------
// Fixtures (synthetic only)
// ---------------------------------------------------------------------------

function pd(overrides = {}) {
  return {
    status: "accepted",
    reviewed_by: "prófari",
    reviewed_at: "2026-11-01T12:00:00",
    note: null,
    source_run_id: "run-old",
    source_run_started_at: "2026-11-01T09:00:00",
    source_finding_id: 7,
    source_kind: "phase3_finding",
    chain_depth: 1,
    classification: "candidate",
    reason: null,
    carry_policy_version: "1.0.0",
    ...overrides,
  };
}

function finding(overrides = {}) {
  return {
    finding_id: 1,
    kind: "phase3_finding",
    rule_id: "R-J7",
    category: "dimension_chain_member_contradiction",
    severity: "inquiry",
    confidence: "possible_inconsistency",
    review_status: "unreviewed",
    review_note: null,
    reviewed_by: null,
    reviewed_at: null,
    review_revision: 0,
    title_is: "",
    summary_is: "",
    detail_is: "",
    uncertainty_is: null,
    fingerprint: "fp-1",
    evidence: {
      source: null,
      target: null,
      source_locations: [],
      target_locations: [],
      linked_drawings: [],
    },
    previous_decision: null,
    ...overrides,
  };
}

function resetApp(projects = ["A", "B"]) {
  const s = state.state;
  s.projects = projects.map((id) => ({ id, name: id }));
  s.selectedProjectId = null;
  s.contract = null;
  s.contractError = null;
  s.contractLoading = false;
  s.statusLoading = false;
  s.job = null;
  s.runStatus = null;
  s.visualStatus = null;
  s.ocrStatus = null;
  s.selection = {
    findingKey: null,
    sourceIndex: 0,
    targetIndex: 0,
    maximize: "none",
  };
  s.reviewDraft = {
    findingKey: null,
    status: "",
    note: "",
    baseRevision: 0,
    dirty: false,
    saving: false,
  };
  s.reviewListMode = "active";
  s.reviewHistory = {};
  s.reviewHistoryLoading = null;
  s.reviewMulti = emptyReviewMulti();
  s.toasts = [];
  apiLog.length = 0;
}

const between = (text, start, end) => {
  const i = text.indexOf(start);
  if (i < 0) return "";
  const j = text.indexOf(end, i + start.length);
  return text.slice(i, j > 0 ? j : text.length);
};

const uniqueKeys = (text) => [
  ...new Set([...text.matchAll(/"([a-z][a-z0-9_]*)":/g)].map((m) => m[1])),
];

// ---------------------------------------------------------------------------
// Probe runner
// ---------------------------------------------------------------------------

// EV-14G fixed the five defects this harness proved. The list stays supported
// (an empty set is valid) so a future review can declare a new expected defect
// without changing the runner; no probe was deleted.
const EXPECTED_DEFECTS = new Set([]);

const outcomes = [];
async function probe(name, fn) {
  const expected = EXPECTED_DEFECTS.has(name);
  try {
    await fn();
    outcomes.push({ name, status: expected ? "UNEXPECTED_PASS" : "PASS" });
  } catch (error) {
    outcomes.push({
      name,
      status: expected ? "EXPECTED_DEFECT" : "FAIL",
      message: error?.message ?? String(error),
    });
  }
}

// ---------------------------------------------------------------------------
// 1. previous_decision.ts and the Review confirmation path
// ---------------------------------------------------------------------------

await probe("previous_decision_visibility_and_one_click_rules", () => {
  assert.equal(previousDecisionView(finding(), false), null, "no carried decision");
  assert.equal(
    previousDecisionView(
      finding({ review_status: "accepted", previous_decision: pd() }),
      false,
    ),
    null,
    "an already reviewed finding never shows the banner",
  );
  assert.equal(
    previousDecisionView(
      finding({ machine_stale: true, previous_decision: pd() }),
      false,
    ),
    null,
    "a machine-stale finding never shows the banner",
  );

  const candidate = previousDecisionView(finding({ previous_decision: pd() }), false);
  assert.equal(candidate?.kind, "candidate");
  assert.equal(candidate.canConfirm, true);
  assert.equal(candidate.canPrefill, true);

  const dirty = previousDecisionView(finding({ previous_decision: pd() }), true);
  assert.equal(dirty.kind, "candidate");
  assert.equal(dirty.canConfirm, false, "a dirty draft cannot confirm");
  assert.equal(dirty.canPrefill, false, "a dirty draft cannot prefill");

  for (const status of ["rejected", "resolved"]) {
    const degraded = previousDecisionView(
      finding({ previous_decision: pd({ status, classification: "candidate" }) }),
      false,
    );
    assert.equal(degraded.kind, "needs");
    assert.equal(degraded.canConfirm, false, `${status} is never confirmable`);
    assert.equal(
      degraded.reasonKey,
      "review.previous.reason.rejected_or_resolved_never_auto",
    );
  }

  const unknown = previousDecisionView(
    finding({
      previous_decision: pd({ classification: "needs_confirmation", reason: "future" }),
    }),
    false,
  );
  assert.equal(unknown.kind, "needs");
  assert.equal(unknown.canConfirm, false);
  assert.equal(unknown.reasonKey, PREVIOUS_DECISION_GENERIC_REASON_KEY);
});

await probe("previous_decision_does_not_offer_prefill_without_a_status", () => {
  // A chain_gap carry entry has status: null (review_carry.py:1102). "Nota sem
  // drög" would copy nothing but would save the confirmation note against an
  // unchanged `unreviewed` decision, so it must not be offered.
  const view = previousDecisionView(
    finding({
      previous_decision: pd({
        status: null,
        reviewed_by: null,
        reviewed_at: null,
        classification: "needs_confirmation",
        reason: "chain_gap",
      }),
    }),
    false,
  );
  assert.equal(view.kind, "needs");
  assert.equal(view.canPrefill, false, "nothing can be prefilled without a status");
  assert.equal(view.canConfirm, false, "nothing can be confirmed without a status");
  assert.equal(
    view.reasonKey,
    "review.previous.reason.chain_gap",
    "the banner still explains why it needs confirmation",
  );
  assert.equal(hasKnownReviewStatus(null), false);
  assert.equal(hasKnownReviewStatus(""), false);
  assert.equal(hasKnownReviewStatus("future_status"), false);
  assert.equal(hasKnownReviewStatus("accepted"), true);
  assert.equal(hasKnownReviewStatus("rejected"), true);
  // The prefill control is not rendered at all for a status-less entry.
  const review = source("desktop/src/views/teikningayfirferd.ts");
  const prefill = between(review, 'if (view.kind === "needs"', "return h(");
  assert.ok(
    prefill.includes("hasKnownReviewStatus(pd.status)"),
    "a status-less entry renders no prefill button",
  );
});

await probe("previous_decision_status_type_accepts_the_engine_null", () => {
  const carry = source("bim_review_engine/bim_engine/review_carry.py");
  assert.match(carry, /\n\s+"status": None,/, "the engine emits a null status");
  const types = source("desktop/src/types.ts");
  const block = between(types, "export interface PreviousDecision {", "\n}");
  assert.match(block, /^\s*status: string \| null;$/m, "the type must allow null");
});

await probe("previous_decision_filter_matches_the_banner_condition", () => {
  const candidate = finding({ finding_id: 1, previous_decision: pd() });
  const needs = finding({
    finding_id: 2,
    previous_decision: pd({
      status: "accepted",
      classification: "needs_confirmation",
      reason: "evidence_changed",
    }),
  });
  const reviewed = finding({
    finding_id: 3,
    review_status: "accepted",
    previous_decision: pd(),
  });
  const stale = finding({ finding_id: 4, machine_stale: true, previous_decision: pd() });
  const plain = finding({ finding_id: 5 });
  const rows = [candidate, needs, reviewed, stale, plain];

  for (const row of rows) {
    assert.equal(
      reviewListIncludes(row, "previous"),
      hasPendingPreviousDecision(row),
      "the list filter must use the same predicate as the badge",
    );
  }
  const shown = rows.filter((row) => reviewListIncludes(row, "previous"));
  assert.deepEqual(
    shown.map((row) => row.finding_id),
    [1, 2],
    "only current undecided carried rows enter the filter",
  );
  assert.equal(isUndecided({ review_status: "open" }), false, "open is a decision");

  // Zero and many candidates are both handled.
  assert.equal([].filter((row) => reviewListIncludes(row, "previous")).length, 0);
  const many = Array.from({ length: 120 }, (_, i) =>
    finding({ finding_id: i + 1, previous_decision: pd() }),
  );
  assert.equal(many.filter((row) => reviewListIncludes(row, "previous")).length, 120);
});

await probe("next_undecided_navigation_wraps_once_and_never_returns_itself", () => {
  const first = finding({ finding_id: 1 });
  const second = finding({ finding_id: 2, review_status: "accepted" });
  const third = finding({ finding_id: 3 });
  const rows = [first, second, third];
  assert.equal(nextUndecidedFinding(rows, "phase3_finding:1")?.finding_id, 3);
  assert.equal(nextUndecidedFinding(rows, "phase3_finding:3")?.finding_id, 1);
  assert.equal(nextUndecidedFinding([first], "phase3_finding:1"), null);
  assert.equal(nextUndecidedFinding([], null), null);
});

await probe("default_review_view_ignores_stale_and_empty_sets", () => {
  assert.equal(defaultReviewListMode([]), "active");
  assert.equal(defaultReviewListMode([finding({ review_status: "accepted" })]), "active");
  assert.equal(defaultReviewListMode([finding()]), "unreviewed");
  assert.equal(modeToRevealFinding(finding({ review_status: "rejected" }), "active"), "all");
  assert.equal(modeToRevealFinding(finding(), "unreviewed"), "unreviewed");

  // The stale exclusion belongs to the caller: state.selectProject filters
  // machine_stale rows before choosing the starting view.
  const app = source("desktop/src/state.ts");
  const block = between(app, "const loadedContract = state.contract", "if (state.reviewListMode !== initialReviewMode)");
  assert.ok(block.includes("filter((f) => !f.machine_stale)"), "stale rows are excluded first");
});

await probe("confirmation_uses_the_manual_decision_path", () => {
  const view = source("desktop/src/views/teikningayfirferd.ts");
  const confirm = between(view, "if (confirmable) {", "if (view.kind === \"needs\")");
  assert.ok(confirm.includes("setReviewNote(confirmationNote(pd))"));
  assert.ok(confirm.includes("chooseReviewStatus(pd.status)"));
  assert.ok(confirm.includes("await saveReview()"), "confirmation is a normal save");

  const store = source("desktop/src/state.ts");
  const save = between(store, "export async function saveReview()", "export async function applyBulkReview");
  assert.ok(save.includes("await api.reviewFinding({"));
  assert.ok(save.includes("expectedRevision: finding.review_revision"));
});

await probe("confirmation_note_states_origin_and_never_affirms_a_defect", () => {
  const note = confirmationNote(pd({ note: "Skoðað" }));
  assert.ok(note.startsWith("Staðfest eftir endurgreiningu."));
  assert.ok(note.includes("Fyrri ákvörðun: Samþykkt"));
  assert.equal(note.split("\n").length, 2);
  assert.equal(note.split("\n")[1], "Skoðað");
  const long = confirmationNote(pd({ note: "x".repeat(400) }));
  assert.equal(long.split("\n")[1].length, 300);
});

// ---------------------------------------------------------------------------
// 2. review_draft_store.ts and the draft lifecycle
// ---------------------------------------------------------------------------

await probe("draft_key_is_scoped_and_round_trips", () => {
  const key = draftKey("prj-a", "run-1", "visual_finding:7");
  assert.equal(key, `${REVIEW_DRAFT_PREFIX}prj-a:run-1:visual_finding:7`);
  assert.notEqual(key, draftKey("prj-b", "run-1", "visual_finding:7"));
  assert.notEqual(key, draftKey("prj-a", "run-2", "visual_finding:7"));
  assert.notEqual(key, draftKey("prj-a", "run-1", "visual_finding:8"));

  const storage = new FakeStorage();
  const now = 1_800_000_000_000;
  assert.equal(
    saveDraft(storage, key, {
      status: "accepted",
      note: "Drög",
      baseRevision: 2,
      savedAt: now,
      savedStatus: "unreviewed",
      dirty: true,
    }),
    true,
  );
  assert.deepEqual(loadDraft(storage, key, { currentRevision: 2, nowMs: now }), {
    version: 1,
    status: "accepted",
    note: "Drög",
    baseRevision: 2,
    savedAt: now,
  });
  assert.deepEqual(Object.keys(JSON.parse(storage.getItem(key))).sort(), [
    "baseRevision",
    "note",
    "savedAt",
    "status",
    "version",
  ]);
});

await probe("draft_corrupt_expired_and_foreign_keys_are_handled", () => {
  const now = 1_800_000_000_000;
  const key = draftKey("prj-a", "run-1", "phase3_finding:1");
  const corrupt = new FakeStorage([[key, "{not json"]]);
  assert.equal(loadDraftDetailed(corrupt, key, { currentRevision: 0, nowMs: now }).draft, null);
  assert.equal(corrupt.getItem(key), null, "corrupt entry is removed");

  const oldVersion = new FakeStorage([
    [key, JSON.stringify({ version: 2, status: "accepted", note: "x", baseRevision: 0, savedAt: now })],
  ]);
  assert.equal(loadDraft(oldVersion, key, { currentRevision: 0, nowMs: now }), null);
  assert.equal(oldVersion.getItem(key), null);

  const expired = new FakeStorage();
  saveDraft(expired, key, {
    status: "accepted",
    note: "x",
    baseRevision: 0,
    savedAt: now - REVIEW_DRAFT_TTL_MS - 1,
    savedStatus: "unreviewed",
    dirty: true,
  });
  const drop = loadDraftDetailed(expired, key, { currentRevision: 0, nowMs: now });
  assert.equal(drop.reason, "expired");
  assert.equal(expired.getItem(key), null);

  const revision = new FakeStorage();
  saveDraft(revision, key, {
    status: "accepted",
    note: "x",
    baseRevision: 1,
    savedAt: now,
    savedStatus: "unreviewed",
    dirty: true,
  });
  assert.equal(
    loadDraftDetailed(revision, key, { currentRevision: 2, nowMs: now }).reason,
    "revision_mismatch",
    "a newer persisted decision wins",
  );

  const userKey = "bim.unrelated.settings";
  const sweep = new FakeStorage([[userKey, "{\"x\":1}"], [key, "{broken"]]);
  assert.equal(sweepExpired(sweep, now), 1);
  assert.equal(sweep.getItem(userKey), "{\"x\":1}", "non-prefixed keys are never touched");
});

await probe("draft_storage_failures_never_throw", () => {
  const key = draftKey("prj-a", "run-1", "phase3_finding:1");
  const storage = new FakeStorage();
  storage.failSet = true;
  assert.equal(
    saveDraft(storage, key, {
      status: "accepted",
      note: "x",
      baseRevision: 0,
      savedAt: 1,
      savedStatus: "unreviewed",
      dirty: true,
    }),
    false,
  );
  assert.equal(
    saveDraft(storage, key, {
      status: "accepted",
      note: "x".repeat(REVIEW_DRAFT_MAX_NOTE + 1),
      baseRevision: 0,
      savedAt: 1,
      savedStatus: "unreviewed",
      dirty: true,
    }),
    false,
    "an oversize note is refused, never truncated",
  );
  const denied = new FakeStorage();
  denied.failRemove = true;
  assert.doesNotThrow(() => clearDraft(denied, key));
});

await probe("draft_store_never_calls_the_bridge", () => {
  const store = source("desktop/src/review_draft_store.ts");
  assert.ok(!/\bapi\./.test(store));
  assert.ok(!/\binvoke\b/.test(store));
  assert.ok(!/\bfetch\b/.test(store));
  const app = source("desktop/src/state.ts");
  const scheduled = between(app, "function scheduleDraftSave()", "function flushDraftSave()");
  assert.ok(!/\bapi\./.test(scheduled), "a background draft write touches storage only");
});

await probe("draft_discard_clears_a_stored_draft", () => {
  resetApp(["P"]);
  const storage = installWindow(new FakeStorage());
  const now = Date.now();
  const p = state.state;
  p.selectedProjectId = "P";
  p.contract = { run: { run_id: "R1", status: "completed" }, findings: [finding()] };
  p.selection = { ...p.selection, findingKey: "phase3_finding:1" };
  const key = draftKey("P", "R1", "phase3_finding:1");
  storage.setItem(
    key,
    JSON.stringify({ version: 1, status: "accepted", note: "drög", baseRevision: 0, savedAt: now }),
  );
  state.resetReviewDraft("phase3_finding", 1);
  assert.equal(state.state.reviewDraft.dirty, true, "the draft is restored");
  state.discardReviewDraft();
  assert.equal(state.state.reviewDraft.dirty, false, "the draft is discarded");
  assert.equal(storage.getItem(key), null, "the stored copy is removed");
});

await probe("discard_draft_is_not_undone_by_a_failed_storage_remove", () => {
  resetApp(["P"]);
  const storage = installWindow(new FakeStorage());
  const p = state.state;
  p.selectedProjectId = "P";
  p.contract = { run: { run_id: "R1", status: "completed" }, findings: [finding()] };
  p.selection = { ...p.selection, findingKey: "phase3_finding:1" };
  const key = draftKey("P", "R1", "phase3_finding:1");
  storage.setItem(
    key,
    JSON.stringify({
      version: 1,
      status: "accepted",
      note: "drög",
      baseRevision: 0,
      savedAt: Date.now(),
    }),
  );
  state.resetReviewDraft("phase3_finding", 1);
  assert.equal(state.state.reviewDraft.dirty, true);
  storage.failRemove = true;
  state.discardReviewDraft();
  assert.equal(
    state.state.reviewDraft.dirty,
    false,
    "a failed storage remove must not resurrect the discarded draft",
  );
});

// ---------------------------------------------------------------------------
// 3. state.ts: project open, polling, invalid responses, project-switch race
// ---------------------------------------------------------------------------

const CONTRACT_FOR = (id) => ({
  run: { run_id: `run-${id}`, status: "completed" },
  findings: [],
  analysis_mode: { mode: "v2_engineering" },
});

await probe("opening_a_project_performs_only_read_only_reads", async () => {
  resetApp();
  installWindow();
  makeApi({
    readReviewContract: async (id) => {
      apiLog.push(["readReviewContract", id]);
      return CONTRACT_FOR(id);
    },
  });
  await state.selectProject("A");
  assert.ok(apiLog.length >= 5, "non-vacuous: the open path called the bridge");
  const methods = new Set(apiLog.map(([name]) => name));
  assert.deepEqual(
    [...methods].sort(),
    ["analysisJob", "ocrStatus", "readReviewContract", "runStatus", "visualStatus"],
    "opening a project must be read-only",
  );
  assert.ok(!methods.has("recoverInterrupted"));
  assert.ok(!methods.has("reconcileInterruptedRun"));
  assert.ok(!methods.has("startAnalysis"));
});

await probe("opening_a_paused_run_never_recovers_or_reindexes", async () => {
  resetApp();
  installWindow();
  makeApi({
    readReviewContract: async (id) => {
      apiLog.push(["readReviewContract", id]);
      return CONTRACT_FOR(id);
    },
    analysisJob: async (id) => {
      apiLog.push(["analysisJob", id]);
      return { active: false, paused: true };
    },
    runStatus: async (id) => {
      apiLog.push(["runStatus", id]);
      return { status: "paused" };
    },
    visualStatus: async (id) => {
      apiLog.push(["visualStatus", id]);
      return { status: "paused", task_states: { running: 0 } };
    },
  });
  await state.selectProject("A");
  assert.ok(apiLog.length >= 5, "non-vacuous: the paused open path called the bridge");
  assert.ok(!apiLog.some(([name]) => name === "recoverInterrupted"));
  assert.ok(!apiLog.some(([name]) => name === "reconcileInterruptedRun"));
  assert.ok(!apiLog.some(([name]) => name === "startAnalysis"));
});

await probe("a_null_contract_response_degrades_to_an_explicit_error", async () => {
  resetApp();
  installWindow();
  makeApi({
    readReviewContract: async (id) => {
      apiLog.push(["readReviewContract", id]);
      return null;
    },
  });
  await state.selectProject("A");
  assert.ok(apiLog.some(([name]) => name === "readReviewContract"), "non-vacuous: the response was requested");
  assert.equal(state.state.contract, null);
  assert.equal(typeof state.state.contractError, "string");
  assert.ok(state.state.contractError.length > 0, "an explicit error is recorded");
  // EV-14G O3: the client-side TypeError never reaches the operator.
  assert.equal(state.state.contractError, t("error.contractShape"));
  assert.ok(
    !/Cannot read|undefined|null \(reading/.test(state.state.contractError),
    "no raw English JavaScript shape error",
  );
});

await probe("a_localized_bridge_error_still_reaches_the_operator", async () => {
  // The fixed sentence must not replace a real, localized shell message.
  resetApp();
  installWindow();
  makeApi({
    readReviewContract: async () => {
      apiLog.push(["readReviewContract", "A"]);
      // The shell serialises `{message, detail}`; this one is localized.
      throw { message: "Greiningargögn fundust ekki.", detail: "trace" };
    },
  });
  await state.selectProject("A");
  assert.equal(state.state.contract, null);
  assert.equal(state.state.contractError, "Greiningargögn fundust ekki.");
});

await probe("a_contract_missing_the_new_fields_does_not_throw", async () => {
  resetApp();
  installWindow();
  const bare = finding({ previous_decision: undefined, chain_member: undefined });
  makeApi({
    readReviewContract: async (id) => {
      apiLog.push(["readReviewContract", id]);
      return {
        run: { run_id: `run-${id}`, status: "completed" },
        findings: [bare],
        analysis_mode: { mode: "v2_engineering" },
      };
    },
  });
  await state.selectProject("A");
  assert.equal(state.state.contractError, null);
  assert.equal(state.state.contract.run.run_id, "run-A");
  assert.equal(previousDecisionView(bare, false), null, "no new field: no banner");
  assert.equal(reviewListIncludes(bare, "unreviewed"), true);
  assert.equal(defaultReviewListMode([bare]), "unreviewed");
});

await probe("a_late_contract_response_does_not_overwrite_the_new_project", async () => {
  resetApp();
  installWindow();
  makeApi({
    readReviewContract: async (id) => {
      apiLog.push(["readReviewContract", id]);
      await delay(id === "A" ? 60 : 1);
      return CONTRACT_FOR(id);
    },
    runStatus: async (id) => {
      apiLog.push(["runStatus", id]);
      await delay(id === "A" ? 60 : 1);
      return { status: "completed" };
    },
    visualStatus: async (id) => {
      apiLog.push(["visualStatus", id]);
      await delay(id === "A" ? 60 : 1);
      return { status: "extracted" };
    },
    ocrStatus: async (id) => {
      apiLog.push(["ocrStatus", id]);
      await delay(id === "A" ? 60 : 1);
      return { state: "available" };
    },
    analysisJob: async (id) => {
      apiLog.push(["analysisJob", id]);
      await delay(id === "A" ? 60 : 1);
      return { active: false };
    },
  });
  const a = state.selectProject("A");
  await delay(10);
  const b = state.selectProject("B");
  await Promise.all([a, b]);
  assert.equal(state.state.selectedProjectId, "B");
  assert.equal(state.state.contract.run.run_id, "run-B", "A must not win");
});

await probe("late_project_selection_does_not_recover_the_previous_project", async () => {
  resetApp();
  installWindow();
  const old = new Date(Date.now() - 600_000).toISOString();
  makeApi({
    readReviewContract: async (id) => {
      apiLog.push(["readReviewContract", id]);
      await delay(id === "A" ? 80 : 1);
      return CONTRACT_FOR(id);
    },
    runStatus: async (id) => {
      apiLog.push(["runStatus", id]);
      await delay(id === "A" ? 80 : 1);
      return { status: id === "B" ? "running" : "completed" };
    },
    visualStatus: async (id) => {
      apiLog.push(["visualStatus", id]);
      await delay(id === "A" ? 80 : 1);
      return id === "B"
        ? { status: "running", task_states: { running: 1 }, last_activity_at: old }
        : { status: "extracted" };
    },
    ocrStatus: async (id) => {
      apiLog.push(["ocrStatus", id]);
      await delay(id === "A" ? 80 : 1);
      return { state: "available" };
    },
    analysisJob: async (id) => {
      apiLog.push(["analysisJob", id]);
      await delay(id === "A" ? 80 : 1);
      return { active: false };
    },
  });
  const a = state.selectProject("A");
  await delay(10);
  const b = state.selectProject("B");
  await Promise.all([a, b]);
  const recovered = apiLog.filter(([name]) => name === "recoverInterrupted");
  const reconciled = apiLog.filter(([name]) => name === "reconcileInterruptedRun");
  assert.ok(
    recovered.some(([, projectId]) => projectId === "B"),
    "non-vacuous: the newly selected project's own stale visual run is recovered",
  );
  assert.ok(
    reconciled.some(([, projectId]) => projectId === "B"),
    "non-vacuous: the newly selected project's own stale run is reconciled",
  );
  const touchedPrevious = [...recovered, ...reconciled].filter(
    ([, projectId]) => projectId === "A",
  );
  assert.deepEqual(
    touchedPrevious,
    [],
    "a stale selection continuation must not write to the previous project",
  );
});

await probe("review_revision_is_projected_for_both_finding_kinds", () => {
  const contract = source("bim_review_engine/bim_engine/review_contract.py");
  const phase3 = between(contract, "def _phase3_findings(", "def _all_visual_run_ids(");
  const visual = between(contract, "def _visual_findings(", "def _coverage_and_uncertainty(");
  assert.match(phase3, /"review_revision":/);
  assert.match(visual, /"review_revision":/);
  assert.match(phase3, /if "review_revision" in f\.keys\(\) else 0/);
});

// ---------------------------------------------------------------------------
// 4. settings.ts / settings_remove.ts
// ---------------------------------------------------------------------------

await probe("settings_remove_state_machine_never_deletes_on_arm_cancel_or_timeout", () => {
  assert.deepEqual(initialRemoveState, { armed: false, shouldDelete: false });
  assert.deepEqual(nextRemoveState(initialRemoveState, "click-remove"), {
    armed: true,
    shouldDelete: false,
  });
  assert.deepEqual(nextRemoveState({ armed: true, shouldDelete: false }, "click-remove"), {
    armed: true,
    shouldDelete: false,
  });
  assert.deepEqual(nextRemoveState({ armed: true, shouldDelete: false }, "click-confirm"), {
    armed: false,
    shouldDelete: true,
  });
  assert.deepEqual(nextRemoveState({ armed: false, shouldDelete: true }, "click-confirm"), {
    armed: false,
    shouldDelete: false,
  });
  for (const event of ["cancel", "timeout", "rerender"]) {
    assert.deepEqual(nextRemoveState({ armed: true, shouldDelete: false }, event), {
      armed: false,
      shouldDelete: false,
    });
  }
});

await probe("settings_never_renders_a_stored_key_or_uses_a_browser_dialog", () => {
  const settings = source("desktop/src/components/settings.ts");
  assert.ok(!/window\.(confirm|alert|prompt)\s*\(/.test(settings));
  assert.ok(!/\bconsole\./.test(settings), "no console output in the settings drawer");
  assert.match(settings, /type: "password"/, "the key field is masked");
  assert.match(settings, /keyInput\.value = ""/, "the field is cleared after saving");

  const api = source("desktop/src/api.ts");
  assert.ok(!/getAiKey|readAiKey/.test(api), "no command returns a saved key");
  const types = source("desktop/src/types.ts");
  const ai = between(types, "export interface AiSettings {", "\n}");
  assert.match(ai, /has_stored_key: boolean;/);
  assert.ok(!/api_key|apiKey|secret/i.test(ai), "the safe view has no key field");

  const commands = source("desktop/src-tauri/src/commands.rs");
  const del = between(commands, "pub fn delete_ai_key(", "\n}");
  assert.match(del, /store\.delete\(\)\?/);
  const creds = source("desktop/src-tauri/src/credentials.rs");
  const credDelete = between(creds, "pub fn delete(&self)", "pub fn resolve(&self)");
  assert.match(credDelete, /fs::remove_file\(&self\.path\)\?/);
  assert.match(creds, /const CREDENTIAL_FILE: &str = "deepseek_api_key\.dpapi";/);
});

await probe("settings_confirmation_is_a_distinct_control", () => {
  const settings = source("desktop/src/components/settings.ts");
  const removeHandler = between(settings, "const removeBtn = h(", "const cancelRemoveBtn");
  assert.ok(
    !/removeDecision\(removeArmed, "click-confirm"\)/.test(removeHandler),
    "the arming button must not double as the confirming control (a double-click would delete)",
  );
});

// ---------------------------------------------------------------------------
// 5. Icelandic text added since 0.9.7
// ---------------------------------------------------------------------------

await probe("new_previous_and_rj7_text_is_icelandic_and_truthful", () => {
  const keys = [
    "review.previous.candidate.title",
    "review.previous.candidate.body",
    "review.previous.needs.title",
    "review.previous.needs.body",
    "review.previous.confirm",
    "review.previous.prefill",
    "review.previous.dirtyBlocked",
    "review.previous.confirmNote",
    "review.previous.reason.chain_gap",
    "review.previous.reason.generic",
    "review.list.unreviewed",
    "review.list.previous",
    "review.list.emptyPrevious.title",
    "review.list.emptyPrevious.body",
    "review.nextUndecided",
    "review.chainMember.heading",
    "review.chainMember.memberPrinted",
    "review.chainMember.memberDrawn",
    "review.chainMember.overallPrinted",
    "review.chainMember.geometricSum",
    "review.chainMember.note",
    "results.startReview.title",
    "results.startReview.count",
    "results.startReview.button",
    "results.coverage.chainMemberChains",
    "results.coverage.chainMemberScope",
    "results.coverage.chainMemberScale",
    "results.coverage.chainMemberScaleNote",
    "category.dimension_chain_member_contradiction",
    "review.draft.restored",
    "review.draft.conflict",
    "review.unsaved.blocked",
    "review.unsaved.discardDraft",
  ];
  const english = /\b(the|and|equal|comparable|comparison|review|source|target|model|status|value|evidence)\b/i;
  for (const key of keys) {
    const value = t(key);
    assert.notEqual(value, key, `missing i18n text: ${key}`);
    assert.ok(value.trim().length > 0, `empty i18n text: ${key}`);
    // Parameter placeholders are not user-visible English.
    const plain = value.replace(/\{[a-z]+\}/g, "");
    assert.ok(!english.test(plain), `English leakage in ${key}: ${value}`);
  }
  assert.ok(t("review.chainMember.note").includes("ekki staðfest hönnunarvilla"));
  assert.ok(t("review.previous.candidate.body").includes("ekki verið yfirfærð sjálfkrafa"));
  assert.ok(t("review.previous.dirtyBlocked").includes("Vistaðu"));
});

await probe("new_view_code_uses_localized_text_only", () => {
  const view = source("desktop/src/views/teikningayfirferd.ts");
  const banner = between(view, "function previousDecisionBanner(", "function reviewPanel(");
  const chain = between(view, "function chainMemberDetailSection(", "// The human-review decisions offered");
  const start = between(
    source("desktop/src/views/nidurstodur.ts"),
    "function startReviewSection(",
    "function summarySection(",
  );
  for (const [name, block] of [
    ["previousDecisionBanner", banner],
    ["chainMemberDetailSection", chain],
    ["startReviewSection", start],
  ]) {
    assert.ok(block.length > 0, `${name} block found`);
    assert.ok(!/text: "[^"]*[A-Za-z]{3,} [A-Za-z]{3,}[^"]*"/.test(block), `${name} has a raw English literal`);
  }
});

// ---------------------------------------------------------------------------
// 6. Contract field parity (UI reads vs engine emits)
// ---------------------------------------------------------------------------

await probe("contract_field_parity_ui_reads_vs_engine_emits", () => {
  const contract = source("bim_review_engine/bim_engine/review_contract.py");
  const phase3 = uniqueKeys(between(contract, "def _phase3_findings(", "def _all_visual_run_ids("));
  const visual = uniqueKeys(between(contract, "def _visual_findings(", "def _coverage_and_uncertainty("));
  const phase3All = new Set([
    ...phase3,
    "previous_decision",
    "input_occurrences",
    "source_input_ids",
    // EV-15B: `_attach_english_text` adds these siblings to every finding by name.
    ...["title", "summary", "detail", "uncertainty"].map((n) => `${n}_en`),
  ]);
  assert.ok(
    /def _attach_english_text\(/.test(contract) && /finding\[f"\{name\}_en"\]/.test(contract),
    "the English siblings are emitted by _attach_english_text",
  );

  const fn = contract.slice(contract.indexOf("def build_review_contract("));
  const end = fn.indexOf("\ndef ");
  const body = end > 0 ? fn.slice(0, end) : fn;
  const retStart = body.indexOf('        "contract": CONTRACT_TYPE,');
  assert.ok(retStart > 0, "the contract return dict is found");
  const topLevel = new Set();
  for (const line of body.slice(retStart).split("\n")) {
    const m = line.match(/^        "([a-z][a-z0-9_]*)":/);
    if (m) topLevel.add(m[1]);
  }
  const uiFiles = [
    "desktop/src/findings.ts",
    "desktop/src/views/nidurstodur.ts",
    "desktop/src/views/teikningayfirferd.ts",
  ];
  const findingReads = new Set();
  const contractReads = new Set();
  for (const file of uiFiles) {
    const text = source(file);
    for (const m of text.matchAll(/\bf\.([a-z_][a-z0-9_]*)/g)) findingReads.add(m[1]);
    for (const m of text.matchAll(/\bcontract\.([a-z_][a-z0-9_]*)/g)) contractReads.add(m[1]);
  }
  assert.ok(findingReads.size >= 10, "non-vacuous: the UI reads real finding fields");
  assert.ok(contractReads.size >= 8, "non-vacuous: the UI reads real contract fields");
  assert.ok(phase3All.size >= 20, "non-vacuous: the engine emits phase-3 fields");
  assert.ok(visual.length >= 25, "non-vacuous: the engine emits visual finding fields");
  assert.ok(topLevel.size >= 35, "non-vacuous: the engine emits top-level contract fields");

  const missingFinding = [...findingReads].filter((f) => !phase3All.has(f));
  const missingContract = [...contractReads].filter((f) => !topLevel.has(f));
  assert.deepEqual(missingFinding, [], "a field the UI reads is not emitted by the engine");
  assert.deepEqual(missingContract, [], "a contract field the UI reads is not emitted");

  console.log(
    `  field parity: ${findingReads.size} f.* fields, ${contractReads.size} contract.* fields; ` +
      `engine phase3 ${phase3All.size}, visual ${visual.length}, top-level ${topLevel.size}; 0 missing`,
  );
});

await probe("required_finding_fields_are_emitted_for_both_kinds", () => {
  const types = source("desktop/src/types.ts");
  const start = types.indexOf("export interface Finding {");
  let depth = 0;
  let end = -1;
  for (let i = types.indexOf("{", start); i < types.length; i += 1) {
    if (types[i] === "{") depth += 1;
    else if (types[i] === "}") {
      depth -= 1;
      if (depth === 0) {
        end = i;
        break;
      }
    }
  }
  const body = types.slice(start, end + 1);
  const required = [];
  for (const line of body.split("\n")) {
    const m = line.match(/^  ([a-z_][a-z0-9_]*)(\??):/);
    if (m && m[2] !== "?") required.push(m[1]);
  }
  assert.equal(required.length, 16, "the required Finding fields are enumerated");

  const contract = source("bim_review_engine/bim_engine/review_contract.py");
  const phase3 = uniqueKeys(between(contract, "def _phase3_findings(", "def _all_visual_run_ids("));
  const visual = uniqueKeys(between(contract, "def _visual_findings(", "def _coverage_and_uncertainty("));
  const missing = [];
  for (const field of required) {
    if (!phase3.includes(field)) missing.push(`phase3.${field}`);
    if (!visual.includes(field)) missing.push(`visual.${field}`);
  }
  assert.deepEqual(missing, [], "every required field is emitted for both finding kinds");
  console.log(`  required fields: 16/16 in phase3 and visual`);
});

// ---------------------------------------------------------------------------
// 7. Evidence focus geometry and the R-J7 extent boxes
// ---------------------------------------------------------------------------

await probe("evidence_focus_expands_tiny_boxes_and_normalises_extents", () => {
  const rect = (x0, y0, x1, y1) => ({
    x0,
    y0,
    x1,
    y1,
    width: Math.abs(x1 - x0),
    height: Math.abs(y1 - y0),
  });
  const near = (a, b, label) => assert.ok(Math.abs(a - b) < 1e-9, `${label}: ${a} != ${b}`);

  assert.equal(viewer.EVIDENCE_MIN_FOCUS_PT, 120);
  const point = viewer.expandFocusRect(rect(300, 400, 300, 400));
  near(point.width, 120, "point width");
  near(point.height, 120, "point height");
  near(point.x0, 240, "point x0");
  near(point.y0, 340, "point y0");

  const reversed = viewer.expandFocusRect(rect(300, 300, 100, 200));
  near(reversed.x0, 100, "reversed x0");
  near(reversed.y0, 200, "reversed y0");
  near(reversed.width, 200, "reversed width");

  const tinyNegative = viewer.expandFocusRect(rect(-50, -60, -40, -50));
  near(tinyNegative.width, 120, "tiny negative width expanded");
  near(tinyNegative.height, 120, "tiny negative height expanded");
  near(tinyNegative.x0, -105, "tiny negative x0");
  near(tinyNegative.y0, -115, "tiny negative y0");

  const readableNegative = viewer.expandFocusRect(rect(-50, -60, 10, 20));
  near(readableNegative.width, 60, "a readable negative rect is normalised, not expanded");
  near(readableNegative.height, 80, "a readable negative rect keeps its height");
  near(readableNegative.x0, -50, "readable negative x0");

  const readable = viewer.expandFocusRect(rect(100, 200, 300, 300));
  near(readable.width, 200, "readable width preserved");
  near(readable.height, 100, "readable height preserved");
});

await probe("chain_member_extent_boxes_stay_on_the_member_page", () => {
  const engine = source("bim_review_engine/bim_engine/dimension_chain_member.py");
  assert.ok(
    engine.includes(
      '"same_page_same_view_same_orientation_same_scale_"',
    ),
    "R-J7 is a same-page, same-view chain",
  );
  const evidence = between(engine, "evidence: list[EvidenceRef] = [", "for ordinal, (text, bbox)");
  const refs = [...evidence.matchAll(/EvidenceRef\(/g)].length;
  const pages = [...evidence.matchAll(/page_uid=page_uid,/g)].length;
  assert.equal(refs, 2, "member and overall boxes are the two primary evidence refs");
  assert.equal(pages, refs, "every R-J7 evidence ref uses the single chain page");
  const ui = source("desktop/src/views/teikningayfirferd.ts");
  assert.ok(
    ui.includes("const boxes = finding.chain_member?.member.extension_line_boxes ?? [];"),
    "the UI uses only the persisted R-J7 boxes",
  );
  assert.ok(ui.includes("if (!source || !source.pdf.rel_path || boxes.length === 0) return [];"));
});

// ---------------------------------------------------------------------------
// 8. EV-14G additions: nullable R-J7 values and the resume disclosure
// ---------------------------------------------------------------------------

await probe("chain_member_null_values_render_as_unknown", () => {
  // EV-14F replaces a non-finite persisted R-J7 number with null; the surface
  // must show the unknown marker instead of a number or a thrown exception.
  const chainMember = {
    rule_id: "R-J7",
    member: {
      printed_text: null,
      printed_mm: null,
      geometric_mm: null,
      extension_line_boxes: null,
    },
    overall: {
      printed_text: null,
      printed_mm: null,
      geometric_sum_mm: null,
    },
  };
  for (const value of [
    chainMember.member.printed_mm,
    chainMember.member.geometric_mm,
    chainMember.overall.printed_mm,
    chainMember.overall.geometric_sum_mm,
    Number.NaN,
    Number.POSITIVE_INFINITY,
    undefined,
  ]) {
    assert.equal(formatMm(value), "—", "an unknown millimetre value renders as —");
    assert.equal(formatMmWithUnit(value), "—", "no unit is appended to the marker");
  }
  assert.equal(formatMm(1300), "1.300", "a real value keeps its Icelandic grouping");
  assert.equal(formatMmWithUnit(1299.6), "1.300 mm", "a real value keeps its unit");

  const types = source("desktop/src/types.ts");
  const block = between(types, "export interface ChainMemberEvidence {", "\nexport interface Finding {");
  assert.ok(block.length > 0, "the chain-member interface is found");
  assert.match(block, /geometric_mm\?: number \| null;/, "the drawn length may be null");
  assert.match(block, /geometric_sum_mm\?: number \| null;/, "the geometric sum may be null");
  assert.match(block, /extension_line_boxes\?: number\[\]\[\] \| null;/, "boxes may be null");

  const review = source("desktop/src/views/teikningayfirferd.ts");
  const section = between(
    review,
    "function chainMemberDetailSection(",
    "// The human-review decisions offered",
  );
  assert.ok(section.length > 0, "the R-J7 detail section is found");
  assert.ok(
    section.includes("formatMmWithUnit(member.geometric_mm)") &&
      section.includes("formatMmWithUnit(overall.geometric_sum_mm)"),
    "the detail renders millimetres through the null-safe unit helper",
  );
  assert.ok(
    !/\$\{formatMm\([^)]*\)\} mm/.test(section),
    "an unknown value is never printed as '— mm'",
  );
});

await probe("resume_notice_discloses_reindexing", () => {
  const projectView = source("desktop/src/views/verkefni.ts");
  const notice = between(
    projectView,
    'resumeStatus === "resume_available"',
    "if (run && run.status",
  );
  assert.ok(notice.length > 0, "the resume notice path is found");
  assert.ok(
    notice.includes("analysis.resumeReindex"),
    "resuming tells the reviewer that indexing re-runs",
  );
  assert.equal(
    t("analysis.resumeReindex"),
    "Þegar greiningu er haldið áfram er auðkenni og skipulag teikninga lesið aftur.",
  );
  assert.ok(
    t("analysis.resume").includes("Halda greiningu áfram"),
    "the button label is unchanged",
  );
});

// ---------------------------------------------------------------------------
// Summary
// ---------------------------------------------------------------------------

for (const outcome of outcomes) {
  if (outcome.status === "PASS") {
    console.log(`PASS  ${outcome.name}`);
  } else if (outcome.status === "EXPECTED_DEFECT") {
    console.log(`EXPECTED DEFECT  ${outcome.name}  (${outcome.message})`);
  } else if (outcome.status === "FAIL") {
    console.log(`FAIL  ${outcome.name}  (${outcome.message})`);
  } else {
    console.log(`UNEXPECTED PASS  ${outcome.name}  (the defect may be fixed; remove it from EXPECTED_DEFECTS)`);
  }
}

const counted = (status) => outcomes.filter((o) => o.status === status).length;
console.log(
  `EV-14C probes: ${counted("PASS")} passed, ${counted("EXPECTED_DEFECT")} expected defects confirmed, ` +
    `${counted("FAIL")} failed, ${counted("UNEXPECTED_PASS")} unexpected passes. ` +
    `Expected defects declared: ${EXPECTED_DEFECTS.size}.`,
);

if (counted("FAIL") > 0 || counted("UNEXPECTED_PASS") > 0) {
  process.exitCode = 1;
}
