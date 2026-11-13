// Drawing Review list-view regression tests.
//
// These exercise the exact production helpers in `src/findings.ts` that decide
// which findings are visible in Virkar/Allar/Hafnað and which row becomes
// selected after the current row leaves the view, plus the real
// `src/state.ts` unsaved-draft guard (no DOM or project data is used; only
// `window` is stubbed for the toast timer).

import assert from "node:assert/strict";
import { registerHooks } from "node:module";
import {
  defaultReviewListMode,
  isUndecided,
  modeToRevealFinding,
  nextReviewListFinding,
  nextUndecidedFinding,
  reviewListFindings,
  reviewListIncludes,
  reviewSelectionAfterMutation,
} from "../src/findings.ts";

// `src/state.ts` uses extensionless relative imports (the bundler resolves
// them). Node needs the explicit `.ts` specifier, so map them at load time
// instead of changing production import style for the test harness.
registerHooks({
  resolve(specifier, context, nextResolve) {
    if (specifier.startsWith(".") && !/\.[cm]?[jt]s$/.test(specifier) && context.parentURL) {
      return nextResolve(`${specifier}.ts`, context);
    }
    return nextResolve(specifier, context);
  },
});

const { discardReviewDraft, on, openFindingInReview, selectFinding, setReviewListMode, shouldBlockSelection, state } = await import(
  "../src/state.ts"
);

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

// --- Óyfirfarið (undecided) view -------------------------------------------
// "open" is a distinct, explicitly recorded human review status in the engine
// (constants.REVIEW_STATUSES / REVIEW_TRANSITIONS, reported as "investigation"),
// not the absence of a decision. Only "unreviewed" rows (including a missing
// status) are undecided.
assert.equal(isUndecided(finding(1, "unreviewed")), true);
assert.equal(isUndecided(finding(1, "")), true);
assert.equal(isUndecided(finding(2, "accepted")), false);
assert.equal(isUndecided(finding(3, "open")), false);
assert.equal(isUndecided(finding(4, "rejected")), false);
assert.equal(isUndecided(finding(5, "deferred")), false);
assert.equal(isUndecided(finding(6, "resolved")), false);

// The existing fixture has exactly one undecided row (#1); the other views are
// unchanged by the new mode.
assert.deepEqual(ids(reviewListFindings(all, "unreviewed")), [1]);
assert.equal(reviewListFindings(all, "unreviewed").length, 1);
assert.deepEqual(ids(reviewListFindings(all, "active")), [1, 2, 3, 5, 6]);
assert.deepEqual(ids(reviewListFindings(all, "rejected")), [4, 7]);
assert.deepEqual(ids(reviewListFindings(all, "all")), [1, 2, 3, 4, 5, 6, 7]);
for (const f of all) {
  assert.equal(reviewListIncludes(f, "unreviewed"), isUndecided(f));
}

// A stale/historical finding keeps its row and its review, and stays visible
// in Allar, but it is not current pending work: it must not enter the
// undecided queue or its next-navigation. `isUndecided` itself is unchanged
// and still describes the persisted status alone.
const staleUndecided = { ...finding(9, "unreviewed"), machine_stale: true };
assert.equal(isUndecided(staleUndecided), true);
assert.equal(reviewListIncludes(staleUndecided, "unreviewed"), false);
assert.equal(reviewListIncludes(staleUndecided, "all"), true);
assert.equal(reviewListIncludes(staleUndecided, "active"), true);
assert.deepEqual(ids(reviewListFindings([...all, staleUndecided], "unreviewed")), [1]);
assert.equal(
  nextReviewListFinding([finding(2, "accepted"), staleUndecided], "unreviewed", "phase3_finding:2"),
  null,
);

// A workflow fixture with several unreviewed rows exercises navigation.
const undecidedFlow = [
  finding(1, "unreviewed"),
  finding(2, "accepted"),
  finding(3, "unreviewed"),
  finding(4, "rejected"),
  finding(5, "unreviewed"),
  finding(6, "deferred"),
  finding(7, "resolved"),
];

// nextUndecidedFinding walks strictly after the current row and wraps once.
assert.equal(nextUndecidedFinding(undecidedFlow, null)?.finding_id, 1);
assert.equal(nextUndecidedFinding(undecidedFlow, "phase3_finding:1")?.finding_id, 3);
assert.equal(nextUndecidedFinding(undecidedFlow, "phase3_finding:3")?.finding_id, 5);
assert.equal(nextUndecidedFinding(undecidedFlow, "phase3_finding:5")?.finding_id, 1);
// A decided current row still selects the next undecided row after it.
assert.equal(nextUndecidedFinding(undecidedFlow, "phase3_finding:2")?.finding_id, 3);
assert.equal(nextUndecidedFinding(undecidedFlow, "phase3_finding:4")?.finding_id, 5);
// A current row at the end wraps to the first undecided row.
assert.equal(nextUndecidedFinding(undecidedFlow, "phase3_finding:7")?.finding_id, 1);
// A key that is not in the list starts at the first undecided row.
assert.equal(nextUndecidedFinding(undecidedFlow, "phase3_finding:99")?.finding_id, 1);
// A single undecided row never returns itself, and no undecided rows is null.
assert.equal(nextUndecidedFinding([finding(1, "unreviewed")], "phase3_finding:1"), null);
assert.equal(nextUndecidedFinding([finding(2, "accepted"), finding(4, "rejected")], null), null);
assert.equal(nextUndecidedFinding([], null), null);

// After a row becomes accepted it leaves Óyfirfarið; the nearest following
// undecided row is selected, otherwise the nearest preceding one, and null is
// returned when none remain.
const accepted3 = undecidedFlow.map((f) =>
  f.finding_id === 3 ? { ...f, review_status: "accepted" } : f,
);
assert.equal(nextReviewListFinding(accepted3, "unreviewed", "phase3_finding:3")?.finding_id, 5);
const accepted5 = undecidedFlow.map((f) =>
  f.finding_id === 5 ? { ...f, review_status: "accepted" } : f,
);
assert.equal(nextReviewListFinding(accepted5, "unreviewed", "phase3_finding:5")?.finding_id, 3);
const acceptedAll = undecidedFlow.map((f) => ({ ...f, review_status: "accepted" }));
assert.equal(nextReviewListFinding(acceptedAll, "unreviewed", "phase3_finding:1"), null);

// --- Fyrri ákvörðun (previous-decision) view --------------------------------
// This opt-in view lists exactly the current, undecided findings that still
// show a carried previous decision and therefore wait for confirmation. It is
// informational: it never confirms anything and never changes the other views.
const previous = (classification, status, reason = null) => ({
  status,
  reviewed_by: "prófari",
  reviewed_at: "2026-11-12T12:00:00Z",
  note: "fyrri skýring",
  source_run_id: "run-a",
  source_run_started_at: "2026-11-12T11:00:00Z",
  source_finding_id: 1,
  source_kind: "phase3_finding",
  chain_depth: 1,
  classification,
  reason,
  carry_policy_version: "1.0.0",
});
const prevCandidate = {
  ...finding(21, "unreviewed"),
  previous_decision: previous("candidate", "accepted"),
};
const prevNeeds = {
  ...finding(22, "unreviewed"),
  previous_decision: previous("needs_confirmation", "accepted", "evidence_changed"),
};
const prevRejectedNeeds = {
  ...finding(23, "unreviewed"),
  previous_decision: previous("needs_confirmation", "rejected", "rejected_or_resolved_never_auto"),
};
const prevNoDecision = finding(24, "unreviewed");
const prevAlreadyReviewed = {
  ...finding(25, "accepted"),
  previous_decision: previous("candidate", "accepted"),
};
const prevStale = {
  ...finding(26, "unreviewed"),
  machine_stale: true,
  previous_decision: previous("candidate", "accepted"),
};
const prevConfirmed = { ...prevCandidate, review_status: "accepted" };
const prevSet = [
  prevCandidate,
  prevNeeds,
  prevRejectedNeeds,
  prevNoDecision,
  prevAlreadyReviewed,
  prevStale,
];

assert.deepEqual(ids(reviewListFindings(prevSet, "previous")), [21, 22, 23]);
assert.equal(reviewListFindings(prevSet, "previous").length, 3);
assert.equal(reviewListIncludes(prevCandidate, "previous"), true);
assert.equal(reviewListIncludes(prevNeeds, "previous"), true);
assert.equal(reviewListIncludes(prevRejectedNeeds, "previous"), true);
assert.equal(reviewListIncludes(prevNoDecision, "previous"), false);
assert.equal(reviewListIncludes(prevAlreadyReviewed, "previous"), false);
assert.equal(reviewListIncludes(prevStale, "previous"), false);
// Confirming/deciding a row removes it from this view without touching its
// existing status badge or the other list views.
assert.equal(reviewListIncludes(prevConfirmed, "previous"), false);
assert.equal(reviewListIncludes(prevCandidate, "unreviewed"), true);
assert.equal(reviewListIncludes(prevCandidate, "active"), true);
assert.equal(reviewListIncludes(prevCandidate, "all"), true);
assert.equal(reviewListIncludes(prevCandidate, "rejected"), false);
assert.deepEqual(ids(reviewListFindings(prevSet, "unreviewed")), [21, 22, 23, 24]);
assert.deepEqual(ids(reviewListFindings(prevSet, "all")), [21, 22, 23, 24, 25, 26]);
assert.deepEqual(ids(reviewListFindings(prevSet, "rejected")), []);
// The new mode is opt-in only: the default mode is unchanged and a carried
// decision is still ordinary undecided work for next-undecided navigation.
assert.equal(defaultReviewListMode([prevCandidate]), "unreviewed");
assert.equal(nextUndecidedFinding([prevCandidate, finding(27, "accepted")], null)?.finding_id, 21);
// Opening a row from Results while this view is active: a listed finding keeps
// the view, an excluded one widens to Allar (the established 1B behaviour).
assert.equal(modeToRevealFinding(prevCandidate, "previous"), "previous");
assert.equal(modeToRevealFinding(prevAlreadyReviewed, "previous"), "all");
assert.equal(modeToRevealFinding(prevStale, "previous"), "all");
assert.equal(modeToRevealFinding(prevNoDecision, "previous"), "all");

// --- Revealing a finding opened from Results -------------------------------
// Results can open any finding, including one the chosen review view excludes
// (for example an accepted finding while "Óyfirfarið" is selected). The list
// mode must widen to Allar only in that case; a finding already inside the
// selected view never changes the reviewer's chosen view.
const revealStatuses = ["unreviewed", "open", "accepted", "deferred", "resolved", "rejected"];
const revealModes = ["active", "all", "unreviewed", "rejected", "previous"];
for (const mode of revealModes) {
  for (const status of revealStatuses) {
    const f = finding(100, status);
    assert.equal(
      modeToRevealFinding(f, mode),
      reviewListIncludes(f, mode) ? mode : "all",
      `reveal ${mode}/${status}`,
    );
  }
}
// Explicit boundary cases: the pre-existing rejected-in-active reveal is
// unchanged, and every other exclusion widens to Allar.
assert.equal(modeToRevealFinding(finding(1, "unreviewed"), "unreviewed"), "unreviewed");
assert.equal(modeToRevealFinding(finding(3, "open"), "unreviewed"), "all");
assert.equal(modeToRevealFinding(finding(2, "accepted"), "unreviewed"), "all");
assert.equal(modeToRevealFinding(finding(4, "rejected"), "active"), "all");
assert.equal(modeToRevealFinding(finding(2, "accepted"), "active"), "active");
assert.equal(modeToRevealFinding(finding(2, "accepted"), "rejected"), "all");
assert.equal(modeToRevealFinding(finding(4, "rejected"), "rejected"), "rejected");
assert.equal(modeToRevealFinding(finding(4, "rejected"), "all"), "all");
assert.equal(modeToRevealFinding(finding(8, ""), "unreviewed"), "unreviewed");

// --- Default review-list mode ----------------------------------------------
// A freshly opened project starts on the undecided queue when there is work
// without a recorded decision; otherwise it keeps the existing active view.
// A human "open" decision is not undecided, so it alone does not select it.
assert.equal(defaultReviewListMode([]), "active");
assert.equal(defaultReviewListMode([finding(1, "unreviewed")]), "unreviewed");
assert.equal(defaultReviewListMode([finding(2, "accepted"), finding(1, "")]), "unreviewed");
assert.equal(defaultReviewListMode(all), "unreviewed");
assert.equal(
  defaultReviewListMode([
    finding(2, "accepted"),
    finding(3, "open"),
    finding(4, "rejected"),
    finding(5, "deferred"),
    finding(6, "resolved"),
  ]),
  "active",
);
assert.equal(defaultReviewListMode([finding(3, "open")]), "active");

// --- Unsaved review draft guard --------------------------------------------
// The Tauri dialog replacement makes `window.confirm()` asynchronous (always
// truthy), so selection must refuse synchronously and keep the draft intact.
// These tests use the real production state module; only `window` is stubbed,
// and the stub throws if the dead confirm branch is ever called again.
globalThis.window = {
  setTimeout: () => 0,
  confirm: () => {
    throw new Error("selectFinding must not use window.confirm");
  },
};

// The pure predicate mirrors the production guard exactly.
assert.equal(shouldBlockSelection(false, "a", "b"), false);
assert.equal(shouldBlockSelection(true, "kind:1", "kind:1"), false);
assert.equal(shouldBlockSelection(true, "kind:1", "kind:2"), true);
assert.equal(shouldBlockSelection(true, null, "kind:2"), true);

const contractFindings = [
  { ...finding(1, "unreviewed"), review_note: null },
  { ...finding(2, "accepted"), review_note: "vistuð skýring" },
];

const resetState = () => {
  state.contract = { findings: contractFindings.map((f) => ({ ...f })) };
  state.projects = [];
  state.selectedProjectId = null;
  state.selection = { findingKey: "phase3_finding:1", sourceIndex: 0, targetIndex: 0, maximize: "none" };
  state.reviewDraft = {
    findingKey: "phase3_finding:1",
    status: "deferred",
    note: "óvistuð breyting",
    dirty: true,
    saving: false,
  };
  state.toasts = [];
};

// Dirty + different key: refuse, keep selection and draft, show the toast.
resetState();
assert.equal(selectFinding("phase3_finding", 2), false);
assert.equal(state.selection.findingKey, "phase3_finding:1");
assert.equal(state.reviewDraft.findingKey, "phase3_finding:1");
assert.equal(state.reviewDraft.dirty, true);
assert.equal(state.reviewDraft.note, "óvistuð breyting");
assert.equal(state.reviewDraft.status, "deferred");
assert.equal(state.toasts.length, 1);
assert.equal(state.toasts[0].kind, "info");
assert.equal(
  state.toasts[0].message,
  "Óvistuð athugasemd — vistaðu eða hentu henni áður en þú skiptir um athugasemd.",
);

// Dirty + same key: selection is not blocked and the draft is re-initialised.
resetState();
assert.equal(selectFinding("phase3_finding", 1), true);
assert.equal(state.selection.findingKey, "phase3_finding:1");
assert.equal(state.reviewDraft.dirty, false);
assert.equal(state.reviewDraft.status, "unreviewed");
assert.equal(state.reviewDraft.note, "");
assert.equal(state.toasts.length, 0);

// Not dirty + different key: selection changes normally.
resetState();
state.reviewDraft = { ...state.reviewDraft, dirty: false };
assert.equal(selectFinding("phase3_finding", 2), true);
assert.equal(state.selection.findingKey, "phase3_finding:2");
assert.equal(state.reviewDraft.findingKey, "phase3_finding:2");
assert.equal(state.reviewDraft.status, "accepted");
assert.equal(state.reviewDraft.note, "vistuð skýring");
assert.equal(state.toasts.length, 0);

// Discarding restores the persisted status/note, clears dirty and emits.
resetState();
let draftEmits = 0;
const offDraft = on("reviewDraft", () => {
  draftEmits += 1;
});
discardReviewDraft();
offDraft();
assert.equal(draftEmits, 1);
assert.equal(state.reviewDraft.dirty, false);
assert.equal(state.reviewDraft.status, "unreviewed");
assert.equal(state.reviewDraft.note, "");
assert.equal(state.selection.findingKey, "phase3_finding:1");

// Discarding a clean draft is a no-op (and emits nothing).
resetState();
state.reviewDraft = { ...state.reviewDraft, dirty: false };
let cleanEmits = 0;
const offClean = on("reviewDraft", () => {
  cleanEmits += 1;
});
discardReviewDraft();
offClean();
assert.equal(cleanEmits, 0);
assert.equal(state.reviewDraft.dirty, false);

// The two existing callers already restore their own state on a refusal.
// openFindingInReview widens the list for the accepted target, then restores
// the previous mode and never leaves Results.
resetState();
state.reviewListMode = "unreviewed";
state.view = "nidurstodur";
openFindingInReview("phase3_finding", 2);
assert.equal(state.reviewListMode, "unreviewed");
assert.equal(state.view, "nidurstodur");
assert.equal(state.selection.findingKey, "phase3_finding:1");
assert.equal(state.reviewDraft.dirty, true);

// setReviewListMode selecting a visible row in the new view is refused too,
// and the previous view is restored.
resetState();
state.contract.findings.push({ ...finding(3, "rejected"), review_note: null });
state.reviewListMode = "all";
state.selection = { findingKey: "phase3_finding:2", sourceIndex: 0, targetIndex: 0, maximize: "none" };
state.reviewDraft = {
  findingKey: "phase3_finding:2",
  status: "unreviewed",
  note: "óvistuð breyting",
  dirty: true,
  saving: false,
};
setReviewListMode("rejected");
assert.equal(state.reviewListMode, "all");
assert.equal(state.selection.findingKey, "phase3_finding:2");
assert.equal(state.reviewDraft.dirty, true);
assert.equal(state.reviewDraft.note, "óvistuð breyting");

console.log(
  "Review list view OK: active/all/rejected/unreviewed, statuses, save-following, next-undecided, " +
    "reveal-mode widening, the undecided default mode and the unsaved-draft selection guard.",
);
