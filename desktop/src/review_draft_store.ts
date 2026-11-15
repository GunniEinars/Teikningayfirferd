/**
 * Pure, storage-injectable persistence for unsaved human review drafts.
 *
 * A reviewer's in-progress status/note lives in `state.reviewDraft` until they
 * press "Vista yfirferð". This module keeps a copy in a browser storage object
 * so an application reload, a crash or a project switch does not lose it.
 *
 * Only the reviewer's own decision fields are stored: status, note, the finding
 * revision the draft is based on, and the save time. No drawing content, title
 * block, evidence or project metadata is written here.
 *
 * Every function accepts a `Storage`-like object so the behaviour is proven in
 * Node with a fake storage. Storage failures (quota, denied origin) are swallowed
 * and reported as an unsuccessful write; they never propagate to the UI.
 */

export const REVIEW_DRAFT_PREFIX = "bim.reviewDraft.v1:";
export const REVIEW_DRAFT_VERSION = 1;
export const REVIEW_DRAFT_MAX_NOTE = 20_000;
export const REVIEW_DRAFT_TTL_MS = 14 * 24 * 60 * 60 * 1000;

export interface DraftStorage {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
  readonly length?: number;
  key?(index: number): string | null;
}

export interface ReviewDraftRecord {
  version: number;
  status: string;
  note: string;
  baseRevision: number;
  savedAt: number;
}

export interface SaveDraftInput {
  status: string;
  note: string;
  /** Finding revision the draft is based on; never a newer observed revision. */
  baseRevision: number;
  savedAt: number;
  /** The persisted status of the finding; used to detect a status-only change. */
  savedStatus: string;
  /**
   * True when the UI draft currently differs from the persisted finding.
   * A clean draft is not meaningful and must not be stored.
   */
  dirty: boolean;
}

export type DraftDropReason =
  | "missing"
  | "unavailable"
  | "invalid"
  | "revision_mismatch"
  | "expired";

export interface DraftLoadResult {
  draft: ReviewDraftRecord | null;
  reason: DraftDropReason | "ok";
}

/** Stable key for one project + immutable run + finding identity. */
export function draftKey(projectId: string, runId: string, findingKey: string): string {
  return `${REVIEW_DRAFT_PREFIX}${projectId}:${runId}:${findingKey}`;
}

function hasPrefix(key: string): boolean {
  return key.startsWith(REVIEW_DRAFT_PREFIX);
}

/**
 * Remove one entry. Returns true only when the removal actually happened, so a
 * caller can keep the knowledge that the stored copy is still there (EV-14G F2).
 */
function remove(storage: DraftStorage, key: string): boolean {
  try {
    storage.removeItem(key);
    return true;
  } catch {
    /* storage full/denied: the caller still must not throw */
    return false;
  }
}

function parseRecord(raw: string | null): ReviewDraftRecord | null {
  if (raw === null) return null;
  let parsed: unknown;
  try {
    parsed = JSON.parse(raw);
  } catch {
    return null;
  }
  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) return null;
  const value = parsed as Record<string, unknown>;
  if (value.version !== REVIEW_DRAFT_VERSION) return null;
  if (typeof value.status !== "string") return null;
  if (typeof value.note !== "string") return null;
  if (typeof value.baseRevision !== "number" || !Number.isFinite(value.baseRevision)) {
    return null;
  }
  if (typeof value.savedAt !== "number" || !Number.isFinite(value.savedAt)) return null;
  return {
    version: REVIEW_DRAFT_VERSION,
    status: value.status,
    note: value.note,
    baseRevision: value.baseRevision,
    savedAt: value.savedAt,
  };
}

/**
 * Store the meaningful part of a dirty draft, or remove the stale entry.
 *
 * A draft is stored only when it is dirty AND carries a real note (after
 * trimming) or a changed status. An empty note with the saved status is not a
 * draft: any older entry for this finding is removed instead.
 * Returns true only when a record was actually written.
 */
export function saveDraft(
  storage: DraftStorage,
  key: string,
  input: SaveDraftInput,
): boolean {
  if (!hasPrefix(key)) return false;
  try {
    const meaningful =
      input.dirty && (input.note.trim() !== "" || input.status !== input.savedStatus);
    if (!meaningful) {
      remove(storage, key);
      return false;
    }
    if (input.note.length > REVIEW_DRAFT_MAX_NOTE) {
      // Refuse an implausibly large note. The current stored draft is left as
      // it was; nothing is truncated and no drawing content is ever included.
      return false;
    }
    if (!Number.isFinite(input.baseRevision) || !Number.isFinite(input.savedAt)) {
      return false;
    }
    const record: ReviewDraftRecord = {
      version: REVIEW_DRAFT_VERSION,
      status: input.status,
      note: input.note,
      baseRevision: input.baseRevision,
      savedAt: input.savedAt,
    };
    storage.setItem(key, JSON.stringify(record));
    return true;
  } catch {
    return false;
  }
}

/**
 * Load a draft, removing it when it can no longer be trusted.
 *
 * Invalid JSON/schema, a different base revision (the finding was reviewed
 * elsewhere since this draft was written) and age over 14 days all return
 * `null` and remove the entry. A newer persisted decision is never silently
 * overwritten by an older draft.
 */
export function loadDraftDetailed(
  storage: DraftStorage,
  key: string,
  opts: { currentRevision: number; nowMs: number },
): DraftLoadResult {
  if (!hasPrefix(key)) return { draft: null, reason: "invalid" };
  let raw: string | null;
  try {
    raw = storage.getItem(key);
  } catch {
    return { draft: null, reason: "unavailable" };
  }
  if (raw === null) return { draft: null, reason: "missing" };
  const record = parseRecord(raw);
  if (!record) {
    remove(storage, key);
    return { draft: null, reason: "invalid" };
  }
  if (record.baseRevision !== opts.currentRevision) {
    remove(storage, key);
    return { draft: null, reason: "revision_mismatch" };
  }
  if (opts.nowMs - record.savedAt > REVIEW_DRAFT_TTL_MS) {
    remove(storage, key);
    return { draft: null, reason: "expired" };
  }
  return { draft: record, reason: "ok" };
}

/** `null` unless a trusted, current, unexpired draft exists. */
export function loadDraft(
  storage: DraftStorage,
  key: string,
  opts: { currentRevision: number; nowMs: number },
): ReviewDraftRecord | null {
  return loadDraftDetailed(storage, key, opts).draft;
}

/**
 * Remove one stored draft. Returns true when no stored entry remains for the
 * key (a removal that throws is reported as false, never surfaced as an error).
 */
export function clearDraft(storage: DraftStorage, key: string): boolean {
  if (!hasPrefix(key)) return true;
  return remove(storage, key);
}

/**
 * Remove every expired or invalid prefixed draft. Non-prefixed storage keys are
 * never read, changed or removed. Returns the number of entries removed.
 */
export function sweepExpired(storage: DraftStorage, nowMs: number): number {
  let keys: string[] = [];
  try {
    const length = typeof storage.length === "number" ? storage.length : 0;
    if (typeof storage.key !== "function" || length <= 0) return 0;
    for (let i = 0; i < length; i += 1) {
      const key = storage.key(i);
      if (typeof key === "string" && hasPrefix(key)) keys.push(key);
    }
  } catch {
    return 0;
  }
  let removed = 0;
  for (const key of keys) {
    let raw: string | null;
    try {
      raw = storage.getItem(key);
    } catch {
      continue;
    }
    const record = parseRecord(raw);
    if (!record || nowMs - record.savedAt > REVIEW_DRAFT_TTL_MS) {
      remove(storage, key);
      removed += 1;
    }
  }
  return removed;
}
