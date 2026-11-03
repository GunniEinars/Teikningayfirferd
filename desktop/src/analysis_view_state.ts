// Pure projections for the project-page analysis status card.
//
// The same persisted run can be read from three sources: the visual/V2 status
// poll (merged completeness), the review contract (merged completeness) and the
// core run-status command (occurrence accountability only, with no V2
// projection). Choosing the first *available* source must never let the
// V2-less run-status reconciliation hide a real V2 result, and a request that
// is still in flight must never be presented as "not run".

export type ReconciliationRecord = Record<string, unknown>;

export interface ReconciliationSources {
  visual?: unknown;
  contract?: unknown;
  run?: unknown;
}

/**
 * Pick the first reconciliation that is actually present.
 *
 * Priority: the live visual/V2 poll, then the review contract (both carry the
 * merged V2 completeness), then the core run-status fallback. Passing `null`
 * or a non-object is ignored rather than treated as an empty projection.
 */
export function selectReconciliation(
  sources: ReconciliationSources,
): ReconciliationRecord | null {
  for (const value of [sources.visual, sources.contract, sources.run]) {
    if (value !== null && typeof value === "object" && !Array.isArray(value)) {
      return value as ReconciliationRecord;
    }
  }
  return null;
}

export type ProgressPlaceholder =
  | "loading"
  | "unavailable"
  | "not_started"
  | "ready";

export interface ProgressSources {
  loading: boolean;
  hasRun: boolean;
  hasJob: boolean;
  hasContract: boolean;
}

/**
 * What the progress card may claim when it has no run/job object.
 *
 * `loading` is the only truthful message while the project-scoped status
 * requests are in flight. A loaded contract with no usable run-status is an
 * unavailable projection, not proof that no analysis exists. `not_started` is
 * reserved for a project with no persisted contract or status at all.
 */
export function progressPlaceholder(sources: ProgressSources): ProgressPlaceholder {
  if (sources.hasRun || sources.hasJob) return "ready";
  if (sources.loading) return "loading";
  if (sources.hasContract) return "unavailable";
  return "not_started";
}

export type OcrPlaceholder = "loading" | "unknown" | "ready";

/** The OCR capability probe is separate from a run and may still be loading. */
export function ocrPlaceholder(loading: boolean, hasStatus: boolean): OcrPlaceholder {
  if (hasStatus) return "ready";
  return loading ? "loading" : "unknown";
}

export interface ResumeSources {
  production: boolean;
  recordedV1: boolean;
  active: boolean;
  paused: boolean;
  remaining: number;
  resumable: boolean;
}

export type ResumeNotice = "none" | "resume_available" | "fresh_required";

/**
 * Whether "Halda greiningu áfram" is a truthful next action.
 *
 * A historical (recorded-V1) run can never be resumed as the integrated V2
 * review — the engine refuses it by design. In that case the card must offer
 * the fresh full review, not a resume that is guaranteed to fail.
 */
export function resumeNotice(sources: ResumeSources): ResumeNotice {
  if (sources.active || sources.paused) return "none";
  if (!(sources.remaining > 0 || sources.resumable)) return "none";
  if (sources.production && sources.recordedV1) return "fresh_required";
  return "resume_available";
}

/** True when the contract describes a run that is not recorded as V2. */
export function isRecordedV1(
  contract: { analysis_mode?: { mode?: string | null } | null } | null | undefined,
): boolean {
  return Boolean(contract && contract.analysis_mode?.mode !== "v2_engineering");
}

/**
 * True when the engine refused to select V2 for an existing run on resume.
 *
 * `failure_kind` comes from the bridge envelope (`analysis_mode_refused`), not
 * from matching localized or engine prose, so the UI can give the correct next
 * action without weakening the engine's fail-closed guard.
 */
export function v2ResumeModeRefused(
  job:
    | {
        active?: boolean | null;
        analysis_mode?: string | null;
        failure_kind?: string | null;
      }
    | null
    | undefined,
): boolean {
  return Boolean(
    job &&
      !job.active &&
      job.analysis_mode === "v2_engineering" &&
      job.failure_kind === "analysis_mode_refused",
  );
}
