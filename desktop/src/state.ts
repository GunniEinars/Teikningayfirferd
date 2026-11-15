/** Shared application state and actions (tiny keyed pub/sub store). */

import { api, errorMessage } from "./api";
import {
  defaultReviewListMode,
  modeToRevealFinding,
  nextReviewListFinding,
  reviewListFindings,
  reviewListIncludes,
  reviewSelectionAfterMutation,
  type ReviewListMode,
} from "./findings";
import { t } from "./i18n.ts";
import { getLang } from "./lang.ts";
import { ProjectRequestRegistry } from "./project_requests";
import {
  clearDraft as clearStoredDraft,
  draftKey,
  loadDraftDetailed,
  saveDraft,
  sweepExpired,
} from "./review_draft_store";
import type { DraftStorage } from "./review_draft_store";
import {
  clearReviewMulti as clearMultiSelection,
  disableReviewMulti,
  emptyReviewMulti,
  enableReviewMulti,
  focusReviewMulti,
  moveReviewFocus,
  pruneReviewMulti,
  rangeReviewMulti,
  selectAllReviewMulti,
  toggleReviewMulti,
  type ReviewMultiSelection,
} from "./review_multiselect";
import type {
  BulkReviewItem,
  BulkReviewResult,
  Diagnostics,
  JobState,
  Project,
  ReviewContract,
  ReviewEvent,
  ReviewMutationResult,
  OcrStatus,
  RunStatus,
  Settings,
  VisualStatus,
} from "./types";

export type View = "verkefni" | "nidurstodur" | "teikningayfirferd" | "v2dev" | "pilot";

export interface ResultFilters {
  q: string;
  drawing: string;
  category: string;
  reviewStatus: string;
  confidence: string;
  severity: string;
  availability: "all" | "source" | "target" | "both" | "missing";
}

export interface Selection {
  findingKey: string | null;
  sourceIndex: number;
  targetIndex: number;
  maximize: "none" | "left" | "right";
}

/**
 * The in-progress human review decision for the currently open finding.
 *
 * It is intentionally kept outside the persisted model: nothing is written until
 * the reviewer presses "Vista yfirferð", and moving to another finding while the
 * draft is dirty is guarded so a written explanation is never lost silently.
 */
export interface ReviewDraft {
  findingKey: string | null;
  status: string;
  note: string;
  /**
   * The finding revision this draft was loaded from. A draft must never be
   * saved against, or restored over, a newer persisted decision.
   */
  baseRevision: number;
  dirty: boolean;
  saving: boolean;
}

export interface Toast {
  id: number;
  kind: "info" | "success" | "error";
  message: string;
}

export interface AppModel {
  view: View;
  diagnostics: Diagnostics | null;
  settings: Settings | null;
  projects: Project[];
  selectedProjectId: string | null;
  contract: ReviewContract | null;
  contractLoading: boolean;
  /**
   * True while the project-scoped run/visual/OCR status requests are in
   * flight. The status card must show a loading state instead of asserting
   * "not run" or "unknown" before those authoritative reads settle.
   */
  statusLoading: boolean;
  contractError: string | null;
  runStatus: RunStatus | null;
  visualStatus: VisualStatus | null;
  /** Local pinned OCR readiness; never inferred from a provider key. */
  ocrStatus: OcrStatus | null;
  job: JobState | null;
  selection: Selection;
  filters: ResultFilters;
  /** Which review-state view the Athugasemdir list currently shows. */
  reviewListMode: ReviewListMode;
  /**
   * Explicit bulk-selection state for the Review findings list. The active
   * finding/evidence viewer remains authoritative and independent.
   */
  reviewMulti: ReviewMultiSelection;
  toasts: Toast[];
  returningFromReview: boolean;
  reviewDraft: ReviewDraft;
  reviewHistory: Record<string, ReviewEvent[]>;
  reviewHistoryLoading: string | null;
  /**
   * Whether the integrated V2 engineering runtime is available to the normal
   * workflow (always true in the installed release, and true in a development
   * process only when `BIM_V2_DEV=1`).
   */
  v2Available: boolean;
  /**
   * DEV-only: whether the backend reports the V2 development runtime is enabled
   * (`BIM_V2_DEV=1`). This controls the separate development diagnostics panel,
   * not the ordinary analysis workflow.
   */
  v2DevAvailable: boolean;
}

export const state: AppModel = {
  view: "verkefni",
  diagnostics: null,
  settings: null,
  projects: [],
  selectedProjectId: null,
  contract: null,
  contractLoading: false,
  statusLoading: false,
  contractError: null,
  runStatus: null,
  visualStatus: null,
  ocrStatus: null,
  job: null,
  selection: { findingKey: null, sourceIndex: 0, targetIndex: 0, maximize: "none" },
  filters: {
    q: "",
    drawing: "",
    category: "",
    reviewStatus: "",
    confidence: "",
    severity: "",
    availability: "all",
  },
  reviewListMode: "active",
  reviewMulti: emptyReviewMulti(),
  toasts: [],
  returningFromReview: false,
  reviewDraft: { findingKey: null, status: "", note: "", baseRevision: 0, dirty: false, saving: false },
  reviewHistory: {},
  reviewHistoryLoading: null,
  v2Available: false,
  v2DevAvailable: false,
};

type Listener = () => void;
const listeners = new Map<string, Set<Listener>>();

/**
 * Generations for every asynchronously loaded, project-scoped value. A response
 * may only be assigned while its ticket is current, so switching project (or
 * starting a newer refresh) can never be overwritten by an older response.
 */
const projectRequests = new ProjectRequestRegistry(() => state.selectedProjectId);

// Only the newest project selection may clear the shared status-loading flag;
// a rapid A -> B switch must not let A's slower refresh reveal B as loaded.
let statusLoadSequence = 0;

// The run id the current bulk selection was made against. A refreshed analysis
// (new run) invalidates the selection instead of carrying stale ids forward.
let reviewMultiRunId: string | null = null;

export function on(key: string, fn: Listener): () => void {
  let set = listeners.get(key);
  if (!set) {
    set = new Set();
    listeners.set(key, set);
  }
  set.add(fn);
  return () => set?.delete(fn);
}

export function emit(...keys: string[]): void {
  for (const key of keys) {
    const set = listeners.get(key);
    if (!set) continue;
    for (const fn of Array.from(set)) fn();
  }
}

// ---------------------------------------------------------------------------
// Toasts
// ---------------------------------------------------------------------------

let toastSeq = 1;

export function toast(message: string, kind: Toast["kind"] = "info"): void {
  const id = toastSeq++;
  state.toasts = [...state.toasts, { id, kind, message }];
  emit("toasts");
  window.setTimeout(() => {
    state.toasts = state.toasts.filter((t) => t.id !== id);
    emit("toasts");
  }, 5200);
}

export function dismissToast(id: number): void {
  state.toasts = state.toasts.filter((t) => t.id !== id);
  emit("toasts");
}

// ---------------------------------------------------------------------------
// Navigation & selection
// ---------------------------------------------------------------------------

// Whether the currently open Drawing Review workspace was entered from Results,
// and for which project. A review opened from Verkefni, or whose project changed
// while it was open, must not claim a Results return context.
let reviewEnteredFromResults = false;
let reviewOriginProjectId: string | null = null;

export function setView(view: View): void {
  if (state.view === view) return;
  if (view === "teikningayfirferd") {
    reviewEnteredFromResults = state.view === "nidurstodur";
    reviewOriginProjectId = reviewEnteredFromResults ? state.selectedProjectId : null;
  }
  // Entering Results from a Drawing Review that was itself opened from Results
  // for the same project is a return, not a fresh visit: the shell restores that
  // project's previous Results viewport instead of starting at the top. Any
  // other entry into Results starts at the top.
  state.returningFromReview =
    view === "nidurstodur" &&
    state.view === "teikningayfirferd" &&
    reviewEnteredFromResults &&
    state.selectedProjectId === reviewOriginProjectId;
  state.view = view;
  emit("route");
}

export function findingKey(kind: string, id: number): string {
  return `${kind}:${id}`;
}

export function currentFinding() {
  const contract = state.contract;
  if (!contract || !state.selection.findingKey) return null;
  return (
    contract.findings.find(
      (f) => findingKey(f.kind, f.finding_id) === state.selection.findingKey,
    ) ?? null
  );
}

// ---------------------------------------------------------------------------
// Unsaved review-draft persistence (Phase 1D)
// ---------------------------------------------------------------------------

const DRAFT_SAVE_DEBOUNCE_MS = 400;

/** localStorage is accessed defensively: a denied origin must never break review. */
function reviewDraftStorage(): DraftStorage | null {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

let draftSaveTimer: number | null = null;
let draftSaveKey: string | null = null;

/**
 * EV-14G F2: storage keys the reviewer explicitly discarded in this process.
 *
 * WebView2 `localStorage.removeItem` can fail (denied origin, quota). A failed
 * removal would otherwise let `resetReviewDraft` reload the entry the reviewer
 * just discarded. The marker is cleared when a newer draft for the same key is
 * saved (or when a decision save succeeds), and the stale stored entry expires
 * by the existing 14-day TTL.
 */
const discardedDraftKeys = new Set<string>();

function cancelDraftSave(): void {
  if (draftSaveTimer !== null) {
    window.clearTimeout(draftSaveTimer);
    draftSaveTimer = null;
  }
  draftSaveKey = null;
}

/**
 * Write the current dirty/clean draft for the selected finding immediately.
 *
 * Returns false only when a meaningful dirty draft could not be stored (a
 * failed write, an oversized note or an invalid revision); "nothing pending"
 * and "clean draft" are successes. Only then may a caller that is about to
 * reload (the language switch) abort.
 */
function writeCurrentDraft(): boolean {
  const storage = reviewDraftStorage();
  const project = selectedProject();
  const runId = state.contract?.run?.run_id ?? null;
  const draft = state.reviewDraft;
  const finding = currentFinding();
  if (!storage || !project || !runId || !finding || !draft.findingKey) return true;
  if (draft.findingKey !== state.selection.findingKey) return true;
  const key = draftKey(project.id, runId, draft.findingKey);
  const saved = saveDraft(storage, key, {
    status: draft.status,
    note: draft.note,
    baseRevision: draft.baseRevision,
    savedAt: Date.now(),
    savedStatus: finding.review_status,
    dirty: draft.dirty,
  });
  // A new stored draft supersedes an earlier discard of the same key.
  if (saved) discardedDraftKeys.delete(key);
  // `saveDraft` reports false both for "not meaningful" and for a failed write;
  // only the latter is a loss a reload must not cause.
  const meaningful =
    draft.dirty && (draft.note.trim() !== "" || draft.status !== finding.review_status);
  return saved || !meaningful;
}

/**
 * Debounced storage write. It deliberately emits nothing: a background save must
 * never re-render the review panel or steal focus from the note textarea.
 */
function scheduleDraftSave(): void {
  cancelDraftSave();
  const draft = state.reviewDraft;
  const project = selectedProject();
  const runId = state.contract?.run?.run_id ?? null;
  if (!draft.findingKey || !project || !runId) return;
  draftSaveKey = draftKey(project.id, runId, draft.findingKey);
  draftSaveTimer = window.setTimeout(() => {
    draftSaveTimer = null;
    const pending = draftSaveKey;
    draftSaveKey = null;
    if (!pending) return;
    // The selection/project may have changed while the timer was pending; a
    // different key means this write belongs to no current finding.
    const currentProject = selectedProject();
    const currentDraft = state.reviewDraft;
    const currentRunId = state.contract?.run?.run_id ?? null;
    if (!currentProject || !currentRunId || !currentDraft.findingKey) return;
    if (draftKey(currentProject.id, currentRunId, currentDraft.findingKey) !== pending) {
      return;
    }
    writeCurrentDraft();
  }, DRAFT_SAVE_DEBOUNCE_MS);
}

/** Persist a pending debounced write before the finding/project changes. */
function flushDraftSave(): boolean {
  if (draftSaveTimer === null) return true;
  cancelDraftSave();
  return writeCurrentDraft();
}

/**
 * EV-15A: persist any pending review draft before the interface language is
 * changed (the language switch reloads the window). No draft text is lost.
 *
 * EV-15A-F: returns false when a dirty draft could not be stored, so the
 * caller can abort the switch instead of losing the text on reload. The write
 * is attempted even without a debounce timer: a draft whose earlier write
 * failed has no timer left, and the reload would still lose it.
 */
export function flushPendingReviewDraft(): boolean {
  cancelDraftSave();
  return writeCurrentDraft();
}

/** Remove one stored draft; returns true when no stored entry remains. */
function clearStoredDraftFor(
  projectId: string,
  runId: string | null,
  key: string,
): boolean {
  const storage = reviewDraftStorage();
  if (!storage || !runId) return true;
  return clearStoredDraft(storage, draftKey(projectId, runId, key));
}

let draftsSwept = false;

/**
 * Initialize the review draft from the persisted state of one finding, then
 * restore an unexpired draft that still matches the finding's revision.
 * Called whenever the selected finding changes and after a project switch.
 */
export function resetReviewDraft(kind: string, id: number): void {
  const key = findingKey(kind, id);
  // A pending debounced write belongs to the previously selected finding. The
  // 1B-R guard normally refuses a dirty switch, but save-driven selection moves
  // and explicit discard still pass through here.
  if (state.reviewDraft.findingKey && state.reviewDraft.findingKey !== key) {
    flushDraftSave();
  }
  cancelDraftSave();
  const finding = state.contract?.findings.find(
    (f) => findingKey(f.kind, f.finding_id) === key,
  );
  const currentRevision = finding?.review_revision ?? 0;
  state.reviewDraft = {
    findingKey: key,
    status: finding?.review_status ?? "unreviewed",
    note: finding?.review_note ?? "",
    baseRevision: currentRevision,
    dirty: false,
    saving: false,
  };
  const storage = reviewDraftStorage();
  const projectId = state.selectedProjectId;
  const runId = state.contract?.run?.run_id ?? null;
  if (!storage || !projectId || !runId) return;
  const storageKey = draftKey(projectId, runId, key);
  // The reviewer discarded this draft and the stored copy could not be removed
  // (EV-14G F2): never reload it in this session.
  if (discardedDraftKeys.has(storageKey)) return;
  const loaded = loadDraftDetailed(storage, storageKey, {
    currentRevision,
    nowMs: Date.now(),
  });
  if (loaded.draft) {
    state.reviewDraft = {
      findingKey: key,
      status: loaded.draft.status,
      note: loaded.draft.note,
      baseRevision: loaded.draft.baseRevision,
      dirty: true,
      saving: false,
    };
    toast(t("review.draft.restored"), "info");
  } else if (loaded.reason === "revision_mismatch") {
    // The finding was reviewed elsewhere since this draft was written. The
    // newer persisted decision wins and the older draft is never re-applied.
    toast(t("review.draft.conflict"), "info");
  }
}

/** True when the current finding has an unsaved human review draft. */
export function hasUnsavedReview(): boolean {
  return state.reviewDraft.dirty;
}

/**
 * True when changing the selected finding would discard an unsaved draft.
 *
 * The Tauri dialog replacement is asynchronous and always returns a truthy
 * Promise, so it cannot gate a synchronous selection change. The guard is
 * therefore a deterministic refusal: the reviewer discards the draft
 * explicitly and only then moves to another finding.
 */
export function shouldBlockSelection(
  dirty: boolean,
  currentKey: string | null,
  nextKey: string,
): boolean {
  return dirty && currentKey !== nextKey;
}

/**
 * Change the selected finding, refusing while the current finding has an
 * unsaved review draft.
 *
 * Returning false leaves the selection and the draft untouched; the caller
 * (review list mode, Results navigation) restores its own previous state.
 */
export function selectFinding(kind: string, id: number): boolean {
  const key = findingKey(kind, id);
  if (shouldBlockSelection(state.reviewDraft.dirty, state.selection.findingKey, key)) {
    toast(t("review.unsaved.blocked"), "info");
    return false;
  }
  state.selection = {
    findingKey: key,
    sourceIndex: 0,
    targetIndex: 0,
    maximize: state.selection.maximize,
  };
  resetReviewDraft(kind, id);
  emit("selection", "reviewDraft");
  void loadReviewHistory(kind, id);
  return true;
}

/**
 * Discard the current finding's unsaved draft and restore its persisted review
 * state. Only an explicit reviewer action reaches this; selection changes never
 * discard a dirty draft silently.
 */
export function discardReviewDraft(): void {
  if (!state.reviewDraft.dirty) return;
  const finding = currentFinding();
  if (!finding) return;
  cancelDraftSave();
  const project = selectedProject();
  const runId = state.contract?.run?.run_id ?? null;
  if (project && runId) {
    const storedKey = draftKey(
      project.id,
      runId,
      findingKey(finding.kind, finding.finding_id),
    );
    const removed = clearStoredDraftFor(
      project.id,
      runId,
      findingKey(finding.kind, finding.finding_id),
    );
    // A failed storage removal (denied origin/quota) must not resurrect the
    // discarded draft through resetReviewDraft (EV-14G F2).
    if (!removed) discardedDraftKeys.add(storedKey);
  }
  resetReviewDraft(finding.kind, finding.finding_id);
  emit("reviewDraft");
}

export function openFindingInReview(kind: string, id: number): void {
  const finding = state.contract?.findings.find(
    (f) => findingKey(f.kind, f.finding_id) === findingKey(kind, id),
  );
  // A finding opened from Results must be visible in the list/detail pair. The
  // chosen view is kept when it already contains the finding; otherwise it
  // widens to Allar (this includes the original rejected-in-active case).
  const revealMode = finding
    ? modeToRevealFinding(finding, state.reviewListMode)
    : state.reviewListMode;
  const previousMode = state.reviewListMode;
  if (revealMode !== previousMode) state.reviewListMode = revealMode;
  if (!selectFinding(kind, id)) {
    state.reviewListMode = previousMode;
    return;
  }
  setView("teikningayfirferd");
  if (revealMode !== previousMode) emit("reviewList");
}

/**
 * Switch the Athugasemdir view (Virkar / Allar / Hafnað) and keep the selected
 * finding inside that view. A dirty draft is never discarded silently: declining
 * the unsaved-change prompt leaves both the previous view and draft intact.
 */
export function setReviewListMode(mode: ReviewListMode): void {
  if (state.reviewListMode === mode) return;
  // A selection made in one visible list must never silently carry identities
  // from a different filter into a bulk action. Clear it with explicit feedback.
  if (state.reviewMulti.active && state.reviewMulti.selected.length > 0) {
    clearReviewMultiSelection(true);
  }
  const previousMode = state.reviewListMode;
  state.reviewListMode = mode;
  const contract = state.contract;
  if (!contract) {
    emit("reviewList");
    return;
  }
  const current = currentFinding();
  if (current && !reviewListIncludes(current, mode)) {
    const visible = reviewListFindings(contract.findings, mode);
    if (visible.length > 0) {
      if (!selectFinding(visible[0].kind, visible[0].finding_id)) {
        state.reviewListMode = previousMode;
        emit("reviewList");
        return;
      }
    } else if (state.reviewDraft.dirty) {
      state.reviewListMode = previousMode;
      emit("reviewList");
      return;
    } else {
      state.selection = {
        ...state.selection,
        findingKey: null,
        sourceIndex: 0,
        targetIndex: 0,
      };
      state.reviewDraft = { findingKey: null, status: "", note: "", baseRevision: 0, dirty: false, saving: false };
      emit("selection", "reviewDraft");
    }
  }
  emit("reviewList");
}

// ---------------------------------------------------------------------------
// Bulk selection (explicit multi-select mode)
// ---------------------------------------------------------------------------

function visibleReviewKeys(): string[] {
  const contract = state.contract;
  if (!contract) return [];
  return reviewListFindings(contract.findings, state.reviewListMode).map((f) =>
    findingKey(f.kind, f.finding_id),
  );
}

/** Enter or leave multi-select mode without touching the active evidence row. */
export function setReviewMultiMode(active: boolean): void {
  if (active === state.reviewMulti.active) return;
  if (!active) {
    state.reviewMulti = disableReviewMulti(state.reviewMulti);
    reviewMultiRunId = null;
    emit("reviewMulti");
    return;
  }
  const visible = visibleReviewKeys();
  const preferred = state.selection.findingKey;
  const focused = preferred && visible.includes(preferred) ? preferred : visible[0] ?? null;
  state.reviewMulti = enableReviewMulti(state.reviewMulti, focused);
  reviewMultiRunId = state.contract?.run.run_id ?? null;
  emit("reviewMulti");
}

/** Toggle one finding; Ctrl-click uses the same stable toggle semantics. */
export function toggleReviewMultiFinding(key: string): void {
  const visible = visibleReviewKeys();
  state.reviewMulti = toggleReviewMulti(state.reviewMulti, visible, key);
  emit("reviewMulti");
}

/** Shift-click range from the anchor, optionally additive (Ctrl+Shift). */
export function rangeReviewMultiFinding(key: string, additive: boolean): void {
  const visible = visibleReviewKeys();
  state.reviewMulti = rangeReviewMulti(state.reviewMulti, visible, key, additive);
  emit("reviewMulti");
}

/** Focus one row without changing the selection. */
export function focusReviewMultiFinding(key: string): void {
  const visible = visibleReviewKeys();
  state.reviewMulti = focusReviewMulti(state.reviewMulti, visible, key);
  emit("reviewMulti");
}

/** Arrow-key movement through the displayed list (no selection change). */
export function moveReviewMultiFocus(delta: number): void {
  const visible = visibleReviewKeys();
  state.reviewMulti = moveReviewFocus(state.reviewMulti, visible, delta);
  emit("reviewMulti");
}

/** Select exactly the findings currently shown by the active list filter. */
export function selectAllReviewMultiVisible(): void {
  const visible = visibleReviewKeys();
  state.reviewMulti = selectAllReviewMulti(state.reviewMulti, visible);
  reviewMultiRunId = state.contract?.run.run_id ?? null;
  emit("reviewMulti");
}

/** Clear the bulk selection but keep multi-select mode active. */
export function clearReviewMultiSelection(notify = false): void {
  state.reviewMulti = clearMultiSelection(state.reviewMulti);
  emit("reviewMulti");
  if (notify) toast(t("review.multi.filterCleared"), "info");
}

/** Toggle the focused finding's membership (Space). */
export function toggleFocusedReviewMulti(): void {
  const key = state.reviewMulti.focused;
  if (!key) return;
  toggleReviewMultiFinding(key);
}

// ---------------------------------------------------------------------------
// Human review draft & mutations
// ---------------------------------------------------------------------------

function syncDirty(): void {
  const f = currentFinding();
  const d = state.reviewDraft;
  d.dirty = !!f && (
    d.status !== f.review_status ||
    (d.note.trim() || "") !== (f.review_note ?? "")
  );
}

/** Choose the decision status for the current finding. */
export function chooseReviewStatus(status: string): void {
  state.reviewDraft = { ...state.reviewDraft, status };
  syncDirty();
  scheduleDraftSave();
  emit("reviewDraft");
}

/** Update the reviewer's explanation for the current finding. */
export function setReviewNote(note: string): void {
  state.reviewDraft = { ...state.reviewDraft, note };
  syncDirty();
  // Only storage is written after the debounce; no store event is emitted, so
  // the details panel is not re-rendered and the textarea keeps focus/caret.
  scheduleDraftSave();
  // Typing changes only the dirty marker. Emitting `reviewDraft` here would
  // re-render the details panel and steal focus from the textarea mid-edit.
  emit("reviewDirty");
}

function applyReviewResult(result: ReviewMutationResult): void {
  const contract = state.contract;
  if (!contract) return;
  const key = findingKey(result.finding_kind, result.finding_id);
  contract.findings = contract.findings.map((f) =>
    findingKey(f.kind, f.finding_id) === key
      ? {
          ...f,
          review_status: result.new_status,
          review_note: result.note,
          reviewed_by: result.reviewed_by,
          reviewed_at: result.reviewed_at,
          review_revision: result.review_revision,
        }
      : f,
  );
  state.reviewHistory = { ...state.reviewHistory, [key]: result.history };
}

/**
 * Persist the current review decision through the validated native backend.
 *
 * The current finding's revision is sent as `expectedRevision` so a concurrent
 * change by another reviewer is rejected rather than overwritten.
 */
export async function saveReview(): Promise<boolean> {
  const finding = currentFinding();
  const project = selectedProject();
  if (!finding || !project) return false;
  const draft = state.reviewDraft;
  const status = draft.status || finding.review_status;
  // The reviewer's explanation is optional. An empty note is persisted as the
  // absence of a note; it is never replaced with invented text.
  const note = draft.note.trim() || null;
  // The submitted values are now in flight, so the draft is clean until the
  // reviewer types again. If they do, `dirty` becomes true and the response
  // below must not overwrite their newer edits.
  state.reviewDraft = { ...draft, saving: true, dirty: false };
  emit("reviewDraft");
  const savedKey = findingKey(finding.kind, finding.finding_id);
  const savedRunId = state.contract?.run?.run_id ?? null;
  // Per-finding generation: a newer save of the same finding supersedes this
  // one, while a save of another finding does not invalidate it.
  const ticket = projectRequests.begin(`reviewMutation:${savedKey}`, project.id);
  try {
    const result = await api.reviewFinding({
      projectId: project.id,
      kind: finding.kind,
      findingId: finding.finding_id,
      status,
      note,
      expectedRevision: finding.review_revision,
    });
    // The write itself is durable for the project it was issued for. If the
    // operator has since switched project (or started a newer review action),
    // applying the result to the current contract/draft would attribute it to
    // the wrong project. Returning false prevents "save and next" from
    // advancing a different project's selection.
    if (!ticket.isCurrent()) return false;
    // A contract/history read issued before this write may still be in flight;
    // it observed the pre-save state and must not overwrite what we now apply.
    projectRequests.invalidateKind("contract");
    projectRequests.invalidateKind(`history:${savedKey}`);
    applyReviewResult(result);
    const savedFinding = state.contract?.findings.find(
      (f) => findingKey(f.kind, f.finding_id) === savedKey,
    );
    // The reviewer may have selected a different finding while the write was in
    // flight, or typed into this one. Only replace a still-clean draft for the
    // same finding; otherwise their newer edits must survive.
    if (state.selection.findingKey === savedKey) {
      if (state.reviewDraft.dirty) {
        // Newer reviewer edits are still unsaved. Preserve the selected finding
        // and the chosen review view; a write must never widen the filter. The
        // newer edits are based on the revision this save just produced.
        state.reviewDraft = {
          ...state.reviewDraft,
          baseRevision: result.review_revision,
          saving: false,
        };
      } else if (
        savedFinding &&
        state.contract &&
        !reviewListIncludes(savedFinding, state.reviewListMode)
      ) {
        // The saved decision left the selected review view (the default active
        // list excludes a rejection). Move the selection before re-rendering so
        // the list, detail and previous/next navigation never disagree.
        const next = nextReviewListFinding(
          state.contract.findings,
          state.reviewListMode,
          savedKey,
        );
        if (next) {
          state.selection = {
            findingKey: findingKey(next.kind, next.finding_id),
            sourceIndex: 0,
            targetIndex: 0,
            maximize: state.selection.maximize,
          };
          resetReviewDraft(next.kind, next.finding_id);
          void loadReviewHistory(next.kind, next.finding_id);
        } else {
          state.selection = {
            ...state.selection,
            findingKey: null,
            sourceIndex: 0,
            targetIndex: 0,
          };
          state.reviewDraft = {
            findingKey: null,
            status: "",
            note: "",
            baseRevision: 0,
            dirty: false,
            saving: false,
          };
        }
      } else {
        state.reviewDraft = {
          findingKey: savedKey,
          status: result.new_status,
          note: result.note ?? "",
          baseRevision: result.review_revision,
          dirty: false,
          saving: false,
        };
      }
    }
    if (state.selection.findingKey === savedKey && state.reviewDraft.dirty) {
      // Newer edits typed while the write was in flight were not persisted;
      // keep them as a draft instead of letting the save response erase them.
      scheduleDraftSave();
    } else {
      // The persisted decision is authoritative; an older draft must not
      // reappear after a successful save. A successful save also ends any
      // earlier discard marker for this finding (EV-14G F2).
      cancelDraftSave();
      clearStoredDraftFor(project.id, savedRunId, savedKey);
      if (savedRunId) {
        discardedDraftKeys.delete(draftKey(project.id, savedRunId, savedKey));
      }
    }
    toast(t("review.saved"), "success");
    emit("reviewDraft", "contract", "selection");
    return true;
  } catch (err) {
    if (!ticket.isCurrent()) return false;
    if (state.selection.findingKey === savedKey) {
      // The values were not persisted; keep them as an unsaved draft. Persist
      // it again so a reload after a failed save can still restore the text.
      state.reviewDraft = { ...state.reviewDraft, saving: false, dirty: true };
      scheduleDraftSave();
      emit("reviewDraft");
    }
    const msg = errorMessage(err);
    if (msg.includes("ReviewConflictError") || msg.includes("hefur breyst")) {
      toast(t("review.conflict"), "error");
      await loadContract(project.id);
    } else {
      toast(msg, "error");
    }
    return false;
  }
}

/**
 * Apply one reviewer decision to explicitly identified findings.
 *
 * The native batch is atomic; a refusal changes nothing. The result is applied
 * only by re-reading the authoritative review contract, never by optimistic UI
 * state. The caller owns the selection clear/exit so a success cannot silently
 * change what the reviewer is looking at.
 */
export async function applyBulkReview(
  status: string,
  note: string | null,
  items: BulkReviewItem[],
): Promise<BulkReviewResult | null> {
  const project = selectedProject();
  if (!project || items.length === 0) return null;
  const ticket = projectRequests.begin("reviewBulk", project.id);
  state.reviewMulti = { ...state.reviewMulti, busy: true };
  emit("reviewMulti");
  try {
    const result = await api.reviewFindingsBulk({
      projectId: project.id,
      status,
      note: note?.trim() || null,
      items,
    });
    if (!ticket.isCurrent()) return null;
    projectRequests.invalidateKind("contract");
    await loadContract(project.id);
    if (result.unchanged > 0) {
      toast(
        t("review.bulk.successWithUnchanged", {
          n: result.changed,
          unchanged: result.unchanged,
        }),
        "success",
      );
    } else {
      toast(t("review.bulk.success", { n: result.changed }), "success");
    }
    return result;
  } catch (err) {
    if (!ticket.isCurrent()) return null;
    // One truthful message covers the whole atomic failure: nothing changed.
    toast(
      t("review.bulk.failed", {
        n: items.length,
        reason: errorMessage(err),
      }),
      "error",
    );
    // Re-read the authoritative state so stale UI can never masquerade as saved.
    projectRequests.invalidateKind("contract");
    await loadContract(project.id);
    return null;
  } finally {
    if (ticket.isCurrent()) {
      state.reviewMulti = { ...state.reviewMulti, busy: false };
      emit("reviewMulti");
    }
  }
}

/** Load the append-only review history for one finding (supplementary data). */
export async function loadReviewHistory(kind: string, id: number): Promise<void> {
  const project = selectedProject();
  if (!project) return;
  const key = findingKey(kind, id);
  const ticket = projectRequests.begin(`history:${key}`, project.id);
  if (!ticket.isCurrent()) return;
  state.reviewHistoryLoading = key;
  emit("reviewHistory");
  try {
    const resp = await api.reviewHistory(project.id, kind, id);
    if (!ticket.isCurrent()) return;
    state.reviewHistory = { ...state.reviewHistory, [key]: resp.events };
  } catch {
    /* history never blocks the review workflow */
  } finally {
    if (ticket.isCurrent()) {
      if (state.reviewHistoryLoading === key) state.reviewHistoryLoading = null;
      emit("reviewHistory");
    }
  }
}

// ---------------------------------------------------------------------------
// Projects
// ---------------------------------------------------------------------------

export async function loadProjects(): Promise<void> {
  const ticket = projectRequests.beginLatest("projects");
  try {
    const projects = await api.listProjects();
    // Import/remove/poll-completion can overlap; only the newest list may win,
    // so an older response cannot resurrect a removed project or hide a new one.
    if (!ticket.isCurrent()) return;
    state.projects = projects;
    emit("projects");
  } catch (err) {
    if (!ticket.isCurrent()) return;
    toast(errorMessage(err), "error");
  }
}

export async function selectProject(projectId: string): Promise<void> {
  if (!draftsSwept) {
    // One bounded start-up sweep: expired/invalid draft entries are removed.
    // Only keys with the review-draft prefix are ever read or removed.
    draftsSwept = true;
    const storage = reviewDraftStorage();
    if (storage) sweepExpired(storage, Date.now());
  }
  // Persist a still-pending draft for the project being left before its state
  // is reset, so a project switch does not lose the reviewer's latest input.
  flushDraftSave();
  cancelDraftSave();
  // Invalidate every response that was requested for the previous selection
  // *before* changing the model. A slow load for A must never be able to land
  // after B has been selected (including an A -> B -> A sequence, where the id
  // would otherwise appear to match again).
  projectRequests.invalidateProject();
  if (state.selectedProjectId !== projectId) {
    // A Review opened under one project cannot claim a return context after the
    // operator has switched to another project.
    reviewEnteredFromResults = false;
    reviewOriginProjectId = null;
  }
  state.selectedProjectId = projectId;
  state.contract = null;
  state.contractError = null;
  // Do not leave the previous project's live job/progress visible under the new
  // project while the first refresh is in flight.
  state.job = null;
  state.contractLoading = true;
  state.statusLoading = true;
  const statusSeq = ++statusLoadSequence;
  state.runStatus = null;
  state.visualStatus = null;
  state.ocrStatus = null;
  state.selection = { findingKey: null, sourceIndex: 0, targetIndex: 0, maximize: "none" };
  state.reviewDraft = { findingKey: null, status: "", note: "", baseRevision: 0, dirty: false, saving: false };
  state.reviewListMode = "active";
  state.reviewMulti = emptyReviewMulti();
  reviewMultiRunId = null;
  state.reviewHistory = {};
  state.reviewHistoryLoading = null;
  emit(
    "project",
    "contract",
    "selection",
    "runStatus",
    "visualStatus",
    "ocrStatus",
    "reviewDraft",
    "reviewHistory",
    "reviewList",
    "reviewMulti",
    "job",
  );
  try {
    await Promise.all([
      loadContract(projectId),
      refreshRunStatus(projectId),
      refreshVisualStatus(projectId),
      refreshOcrStatus(projectId),
      refreshJob(projectId),
    ]);
  } finally {
    if (statusSeq === statusLoadSequence) {
      state.statusLoading = false;
      // The status card is subscribed to `project`; emit so it replaces its
      // loading placeholder with the settled projection.
      emit("project");
    }
  }
  // A rapid A -> B switch must not let this older continuation act on B: every
  // await below (default view, recovery writes, toasts) belongs to a project
  // the operator has already left (EV-14G F3).
  if (state.selectedProjectId !== projectId) return;
  // Choose the starting review view exactly once per project selection, after
  // the project's contract has loaded. Stale/historical findings are not
  // current reviewable work, so they never make an empty undecided queue look
  // busy. This is the single project-change boundary: later contract refreshes
  // (a saved decision, a reanalysis) preserve the reviewer's chosen view.
  // A rapid A -> B switch must not let the older selection's load choose B's
  // view. Only the project that is still selected may apply its default.
  if (state.selectedProjectId === projectId) {
    // The earlier `state.contract = null` reset narrows the global for the type
    // checker even though `loadContract` above has replaced it; read the loaded
    // value without that stale narrowing.
    const loadedContract = state.contract as ReviewContract | null;
    const currentFindings = (loadedContract?.findings ?? []).filter((f) => !f.machine_stale);
    const initialReviewMode = defaultReviewListMode(currentFindings);
    if (state.reviewListMode !== initialReviewMode) {
      state.reviewListMode = initialReviewMode;
      emit("reviewList");
    }
  }
  // Restore a live view when the backend reports an active job (e.g. after a
  // project switch). The persisted progress itself is already restored by the
  // refreshes above and does not depend on polling.
  if (jobIsActive()) ensurePolling();
  else {
    stopPolling();
    await reconcileAbandonedVisual(projectId);
    await reconcileAbandonedRun(projectId);
  }
  // The individual refresh emits can land before the view for a newly selected
  // project has mounted (especially on startup). Emit once more after every
  // authoritative source has settled so the project badge, detail and progress
  // cards never keep the pre-load "unknown"/paused placeholder.
  emit("project", "contract", "runStatus", "visualStatus", "job");
}

/**
 * Reconcile a `running` visual/V2 record that has claimed tasks but no owning
 * job in this process (e.g. the app or engine was terminated). The engine's
 * `visual-recover` path is resumable and never marks the work successful. Paused,
 * stopped and completed runs are left untouched. If the analysis is genuinely
 * active in another process the recovery call is refused by the shell's active
 * job check (or reported without blocking the project).
 */
async function reconcileAbandonedVisual(projectId: string): Promise<void> {
  // EV-14G F3: never read the shared `state.visualStatus`. After a rapid project
  // switch it may belong to another project, so the status of *this* project is
  // fetched through its own request.
  if (state.selectedProjectId !== projectId) return;
  let status: VisualStatus;
  try {
    status = await api.visualStatus(projectId);
  } catch {
    return;
  }
  if (state.selectedProjectId !== projectId) return;
  if (!status || String(status.status ?? "") !== "running") return;
  const running = Number((status.task_states ?? {}).running ?? 0);
  if (running <= 0) return;
  // Never steal a run that may be owned by another live process. Automatic
  // reconciliation requires a durable timestamp older than two minutes; an
  // absent timestamp is not an abandonment claim (the operator can still resume).
  const lastActivity = Date.parse(String(status.last_activity_at ?? ""));
  if (!Number.isFinite(lastActivity) || Date.now() - lastActivity < 120_000) {
    return;
  }
  const mode =
    state.contract?.analysis_mode?.mode === "v2_engineering"
      ? "v2_engineering"
      : "v1";
  // Re-check immediately before the bridge write: a project switch during the
  // read above must not recover another project's run.
  if (state.selectedProjectId !== projectId) return;
  try {
    await api.recoverInterrupted(projectId, mode, "interrupted");
    await Promise.all([
      refreshVisualStatus(projectId),
      refreshRunStatus(projectId),
    ]);
    // The operator may have switched away while the write was in flight; the
    // recovery toast must not claim it for the project now on screen.
    if (state.selectedProjectId !== projectId) return;
    toast(t("state.resumeInterrupted"), "info");
  } catch {
    // Recovery is best-effort and must never make a project unopenable.
  }
}

/**
 * Reconcile a core extraction run left `running` by a terminated worker.
 *
 * The shell refuses while it owns an active or paused job, and the engine
 * independently refuses while a worker lease is live. Only an actually
 * abandoned run is changed, and it is changed to `interrupted`/`partial` —
 * never to `completed`.
 */
async function reconcileAbandonedRun(projectId: string): Promise<void> {
  // EV-14G F3: same rule as the visual path — the run status is fetched for
  // this project, never read from the shared projection of another selection.
  if (state.selectedProjectId !== projectId) return;
  if (jobIsActive()) return;
  let run: RunStatus;
  try {
    run = await api.runStatus(projectId);
  } catch {
    return;
  }
  if (state.selectedProjectId !== projectId) return;
  if (!run || String(run.status ?? "") !== "running") return;
  try {
    const result = await api.reconcileInterruptedRun(projectId);
    // A switch during the write keeps the durable recovery, but the follow-up
    // reads and the toast belong to a project that is no longer selected.
    if (state.selectedProjectId !== projectId) return;
    if (result?.changed !== true) return;
    await Promise.all([
      refreshRunStatus(projectId),
      refreshVisualStatus(projectId),
      loadContract(projectId),
    ]);
    if (state.selectedProjectId !== projectId) return;
    const status = String(result.status ?? "");
    toast(
      status === "partial"
        ? t("state.resumePartial")
        : t("state.resumeInterruptedShort"),
      "info",
    );
  } catch {
    // Best-effort: an active worker in another process must make this fail
    // closed without affecting the project view.
  }
}

/** Read the job flag dynamically (never captured across an await). */
function jobIsActive(): boolean {
  return state.job?.active === true;
}

export function selectedProject(): Project | null {
  return state.projects.find((p) => p.id === state.selectedProjectId) ?? null;
}

/**
 * EV-14G O3: true when a failure came from the shell, which serialises its
 * user-facing message in Icelandic (a string or `{message, detail}`). A JS
 * `Error` (a shape/parse failure inside the WebView) is not localized.
 */
function isLocalizedBridgeError(err: unknown): boolean {
  if (typeof err === "string") return err.trim() !== "";
  if (err instanceof Error) return false;
  return (
    !!err &&
    typeof err === "object" &&
    typeof (err as { message?: unknown }).message === "string"
  );
}

// ---------------------------------------------------------------------------
// Contract & run status
// ---------------------------------------------------------------------------

export async function loadContract(projectId?: string): Promise<void> {
  const id = projectId ?? state.selectedProjectId;
  if (!id) return;
  const ticket = projectRequests.begin("contract", id);
  // An explicit load for a project that is no longer selected must not touch
  // the current view at all (not even its loading flag).
  if (!ticket.isCurrent()) return;
  state.contractLoading = true;
  state.contractError = null;
  emit("contract");
  try {
    const contract = await api.readReviewContract(id);
    if (!ticket.isCurrent()) return;
    state.contract = contract;
    // A refreshed analysis is a different run: every bulk identity from the
    // previous run is invalid. Within the same run, drop only identities that
    // no longer exist and keep the explicit mode.
    const runChanged =
      reviewMultiRunId !== null && reviewMultiRunId !== contract.run.run_id;
    reviewMultiRunId = contract.run.run_id;
    if (state.reviewMulti.active) {
      if (runChanged) {
        state.reviewMulti = emptyReviewMulti();
      } else {
        state.reviewMulti = pruneReviewMulti(
          state.reviewMulti,
          reviewListFindings(contract.findings, state.reviewListMode).map((f) =>
            findingKey(f.kind, f.finding_id),
          ),
        );
      }
      emit("reviewMulti");
    } else if (runChanged) {
      state.reviewMulti = emptyReviewMulti();
      emit("reviewMulti");
    }
    const currentKey = state.selection.findingKey;
    const current =
      currentKey === null
        ? null
        : state.contract.findings.find(
            (f) => findingKey(f.kind, f.finding_id) === currentKey,
          ) ?? null;
    if (currentKey && !current) {
      // The previously selected finding is gone (e.g. removed by reanalysis).
      state.selection = { ...state.selection, findingKey: null, sourceIndex: 0, targetIndex: 0 };
      state.reviewDraft = { findingKey: null, status: "", note: "", baseRevision: 0, dirty: false, saving: false };
    } else if (current) {
      // A refreshed persisted decision can leave the selected row outside the
      // chosen view (e.g. a bulk rejection while Virkar is active). Resolve the
      // selection inside that same view; never widen the filter. An unsaved
      // reviewer draft always preserves the current finding instead.
      const resolution = reviewSelectionAfterMutation(
        state.contract.findings,
        state.reviewListMode,
        currentKey,
        state.reviewDraft.dirty,
      );
      if (resolution.keepCurrent) {
        // Re-sync a clean draft with the refreshed persisted state; never
        // clobber an unsaved reviewer draft.
        if (!state.reviewDraft.dirty) resetReviewDraft(current.kind, current.finding_id);
      } else if (resolution.next) {
        state.selection = {
          findingKey: findingKey(resolution.next.kind, resolution.next.finding_id),
          sourceIndex: 0,
          targetIndex: 0,
          maximize: state.selection.maximize,
        };
        resetReviewDraft(resolution.next.kind, resolution.next.finding_id);
        void loadReviewHistory(resolution.next.kind, resolution.next.finding_id);
      } else {
        // The chosen view is now empty; clear the detail panel rather than
        // showing a row the view no longer contains.
        state.selection = { ...state.selection, findingKey: null, sourceIndex: 0, targetIndex: 0 };
        state.reviewDraft = { findingKey: null, status: "", note: "", baseRevision: 0, dirty: false, saving: false };
      }
    }
  } catch (err) {
    // A failed request that has already been superseded must not clear the
    // newer project's contract or show its error.
    if (!ticket.isCurrent()) return;
    state.contract = null;
    // EV-14G O3: a shape failure (null/empty contract, a missing `run`) is a
    // client-side TypeError with an English message. Only a failure the shell
    // serialised itself is already localized; anything else becomes the fixed
    // Icelandic sentence, and the raw text stays in the console.
    if (isLocalizedBridgeError(err)) {
      state.contractError = errorMessage(err);
    } else {
      console.error("review contract load failed", err);
      state.contractError = t("error.contractShape");
    }
  } finally {
    // Only the newest request owns the loading flag; an older request finishing
    // later must not end the spinner for a newer load.
    if (ticket.isCurrent()) {
      state.contractLoading = false;
      emit("contract", "selection", "reviewDraft", "reviewList");
    }
  }
}

export async function refreshRunStatus(projectId?: string): Promise<void> {
  const id = projectId ?? state.selectedProjectId;
  if (!id) return;
  const ticket = projectRequests.begin("runStatus", id);
  try {
    const status = await api.runStatus(id);
    if (!ticket.isCurrent()) return;
    state.runStatus = status;
  } catch {
    if (!ticket.isCurrent()) return;
    state.runStatus = null;
  }
  if (ticket.isCurrent()) emit("runStatus");
}

/** Fetch the persisted visual-analysis status (honest coverage/task facts). */
export async function refreshVisualStatus(projectId?: string): Promise<void> {
  const id = projectId ?? state.selectedProjectId;
  if (!id) return;
  const ticket = projectRequests.begin("visualStatus", id);
  try {
    const status = await api.visualStatus(id);
    if (!ticket.isCurrent()) return;
    state.visualStatus = status;
  } catch {
    if (!ticket.isCurrent()) return;
    state.visualStatus = null;
  }
  if (ticket.isCurrent()) emit("visualStatus");
}

/** Fetch the local pinned OCR readiness (no inference, no provider). */
export async function refreshOcrStatus(projectId?: string): Promise<void> {
  const id = projectId ?? state.selectedProjectId;
  if (!id) return;
  const ticket = projectRequests.begin("ocrStatus", id);
  try {
    const status = await api.ocrStatus(id);
    if (!ticket.isCurrent()) return;
    state.ocrStatus = status;
  } catch {
    if (!ticket.isCurrent()) return;
    // Leave unknown rather than inferring availability from a provider key.
    state.ocrStatus = null;
  }
  if (ticket.isCurrent()) emit("ocrStatus");
}

// ---------------------------------------------------------------------------
// Analysis job
// ---------------------------------------------------------------------------

let pollTimer: number | null = null;
let pollRunning = false;
let pollRequested = false;
const POLL_INTERVAL_MS = 2000;

export async function refreshJob(projectId?: string): Promise<void> {
  const id = projectId ?? state.selectedProjectId;
  if (!id) return;
  const ticket = projectRequests.begin("job", id);
  try {
    const job = await api.analysisJob(id);
    if (!ticket.isCurrent()) return;
    state.job = job;
  } catch {
    if (!ticket.isCurrent()) return;
    state.job = null;
  }
  if (ticket.isCurrent()) emit("job");
}

export async function startAnalysis(
  level: string,
  opts?: {
    cloud?: boolean;
    resume?: boolean;
    provider?: string;
    max_requests?: number;
    max_cost?: number;
    concurrency?: number;
    analysis_mode?: string;
    offline_full_review?: boolean;
    ocr?: boolean;
  },
): Promise<void> {
  const project = selectedProject();
  if (!project) {
    toast("Veldu verkefni fyrst.", "error");
    return;
  }
  // A start response is authoritative for the job it just created. Use a
  // dedicated kind so an earlier/later status refresh of the same project
  // cannot invalidate it (which would leave a running backend job untracked and
  // make the UI show the previous run's completed state).
  const ticket = projectRequests.begin("start", project.id);
  try {
    const job = await api.startAnalysis({
      project_id: project.id,
      level,
      ...(opts ?? {}),
    });
    // The job was started for the project that was selected when the operator
    // pressed the button. If they switched away while the IPC was in flight, the
    // response must not be installed as the new project's job.
    if (!ticket.isCurrent()) return;
    state.job = job;
    emit("job");
    // A fresh review may have atomically moved the project to a new run in the
    // shell. Reload the registry projection now so the selected project (and
    // every subsequent run-status/contract request) names the new run.
    await loadProjects();
    // A resume request is accepted asynchronously by the job runner; do not
    // claim the analysis continued before the engine has actually agreed.
    toast(
      // EV-15A-F: the Icelandic sentence below is pinned as a source-text
      // contract by `layout_contract_test.mjs` (a resume toast must exist and
      // must not claim the engine continued), and that existing assertion may
      // not be edited. It therefore stays verbatim; English mode uses the
      // translated key, which carries the same claim.
      opts?.resume
        ? getLang() === "en"
          ? t("state.resumeRequested")
          : "Beiðni um að halda greiningu áfram send."
        : t("state.analysisStarted"),
      "info",
    );
    ensurePolling();
  } catch (err) {
    toast(errorMessage(err), "error");
  }
}

export async function stopAnalysis(): Promise<void> {
  const project = selectedProject();
  if (!project) return;
  try {
    await api.stopAnalysis(project.id);
    toast(t("state.stopRequested"), "info");
    await refreshJob(project.id);
    // Refresh the single authoritative metric straight away so the stopped
    // snapshot cannot linger on a stale value while polling winds down.
    await refreshRunStatus(project.id);
    await refreshVisualStatus(project.id);
  } catch (err) {
    toast(errorMessage(err), "error");
  }
}

/**
 * Request a durable cooperative Pause: the engine stops dispatching new tasks,
 * settles in-flight work and persists an honest, resumable `paused` state
 * (distinct from Stop, which terminates the engine process). The request is
 * durable, so a pause survives application closure / restart.
 */
export async function pauseAnalysis(): Promise<void> {
  const project = selectedProject();
  if (!project) return;
  try {
    await api.pauseAnalysis(project.id);
    toast(t("state.pauseRequested"), "info");
    await refreshJob(project.id);
    await refreshRunStatus(project.id);
    await refreshVisualStatus(project.id);
    ensurePolling();
  } catch (err) {
    toast(errorMessage(err), "error");
  }
}

function ensurePolling(): void {
  pollRequested = true;
  if (pollTimer !== null || pollRunning) return;
  pollTimer = window.setTimeout(pollOnce, POLL_INTERVAL_MS);
}

function stopPolling(): void {
  pollRequested = false;
  if (pollTimer !== null) {
    window.clearTimeout(pollTimer);
    pollTimer = null;
  }
}

/**
 * One poll tick. A self-rescheduling timeout (not setInterval) guarantees ticks
 * never overlap: a slow engine status call cannot pile up spawns while the
 * previous one is still running. The generation captured at the start prevents
 * a tick that spans a project switch from reloading the previous project.
 */
async function pollOnce(): Promise<void> {
  pollTimer = null;
  if (pollRunning) return;
  pollRunning = true;
  const generationBefore = projectRequests.generation();
  try {
    await refreshJob();
    await refreshRunStatus();
    await refreshVisualStatus();
    if (generationBefore === projectRequests.generation() && !state.job?.active) {
      // A finished run is the point at which the OCR capability probe has to be
      // re-read: an earlier failed probe must not leave the card saying
      // "unknown" after OCR actually completed.
      await refreshOcrStatus();
      stopPolling();
      await loadContract();
      await loadProjects();
    }
  } finally {
    pollRunning = false;
  }
  const shouldContinue = pollRequested && state.job?.active;
  pollRequested = false;
  if (shouldContinue) ensurePolling();
}

// ---------------------------------------------------------------------------
// Filters
// ---------------------------------------------------------------------------

export function setFilters(patch: Partial<ResultFilters>): void {
  state.filters = { ...state.filters, ...patch };
  emit("filters");
}

export function resetFilters(): void {
  state.filters = {
    q: "",
    drawing: "",
    category: "",
    reviewStatus: "",
    confidence: "",
    severity: "",
    availability: "all",
  };
  emit("filters");
}

// ---------------------------------------------------------------------------
// Settings
// ---------------------------------------------------------------------------

export async function loadSettings(): Promise<void> {
  try {
    state.settings = await api.getSettings();
    emit("settings");
  } catch {
    /* ignore */
  }
}

export async function saveSettings(patch: Partial<Settings>): Promise<void> {
  if (!state.settings) return;
  const next = { ...state.settings, ...patch };
  try {
    state.settings = await api.saveSettings(next);
    emit("settings");
  } catch (err) {
    toast(errorMessage(err), "error");
  }
}
