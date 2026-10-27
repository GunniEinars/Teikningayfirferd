// One authoritative execution-status projection for Results surfaces.
//
// The extraction `run.status` can say `completed` while the V2 engineering
// execution failed, stopped or was interrupted. A failed execution must win
// over extraction-stage completion; successful execution with unresolved
// mandatory questions is only an engineering-coverage limitation.
//
// This intentionally contains no UI text and no per-component branching so the
// Results header, summary card and coverage note cannot disagree.

export type ReviewExecutionStatus =
  | "failed"
  | "stopped"
  | "interrupted"
  | "paused"
  | "running"
  | "completed_with_failures"
  | "completed"
  | "insufficient"
  | "unknown";

export interface ReviewStatusContract {
  run?: { status?: string | null } | null;
  analysis_mode?: {
    mode?: string | null;
    v1?: {
      execution_status?: string | null;
      provider_state?: string | null;
      full_visual?: { available?: boolean | null; status?: string | null } | null;
    } | null;
    v2?: {
      execution_status?: string | null;
      durable_status?: string | null;
      engineering_complete?: boolean | null;
    } | null;
  } | null;
}

function normalized(value: unknown): string {
  return typeof value === "string" ? value.trim().toLowerCase() : "";
}

export function contractExecutionStatus(
  contract: ReviewStatusContract | null | undefined,
): ReviewExecutionStatus {
  const v2 = contract?.analysis_mode?.v2;
  const execution = normalized(v2?.execution_status);
  const durable = normalized(v2?.durable_status);
  const raw = normalized(contract?.run?.status);

  if (execution === "failed" || durable === "error") return "failed";
  if (execution === "interrupted" || durable === "interrupted") {
    return "interrupted";
  }
  if (execution === "stopped" || durable === "stopped" || durable === "cancelled") {
    return "stopped";
  }
  if (
    execution === "paused" ||
    execution === "pause_requested" ||
    durable === "paused" ||
    durable === "pausing"
  ) {
    return "paused";
  }
  if (execution === "running" || durable === "running" || durable === "planned") {
    return "running";
  }
  // A plain execution state (including a failed extraction/visual pass) must
  // not be softened into an engineering-coverage-only warning.
  if (raw === "failed" || raw === "error") return "failed";
  if (raw === "interrupted") return "interrupted";
  if (raw === "stopped" || raw === "cancelled") return "stopped";
  if (raw === "paused" || raw === "pausing") return "paused";
  if (raw === "running" || raw === "queued") return "running";

  // The persisted V1 full visual pass must not be softened by an extraction-stage
  // `completed` status. This mirrors the PDF projection exactly.
  const v1 = contract?.analysis_mode?.v1;
  const v1Execution = normalized(v1?.execution_status);
  const v1Available = Boolean(v1?.full_visual?.available);
  if (v1Available) {
    if (v1Execution === "failed") return "failed";
    if (v1Execution === "interrupted") return "interrupted";
    if (v1Execution === "stopped") return "stopped";
    if (v1Execution === "paused") return "paused";
    if (v1Execution === "running") return "running";
    if (v1Execution === "completed_with_failures") {
      return "completed_with_failures";
    }
    // Partial page coverage is a coverage limitation, not a successful
    // end-to-end execution.
    if (v1Execution === "completed_with_limits") {
      return "completed_with_failures";
    }
    if (v1Execution === "unknown") return "unknown";
  }

  // A successful execution that still has open mandatory work is incomplete
  // engineering coverage, not a failed execution.
  if (execution === "insufficient") return "completed_with_failures";
  if (v2 && v2.engineering_complete === false) return "completed_with_failures";

  if (raw === "completed" || raw === "complete") return "completed";
  if (execution) return execution as ReviewExecutionStatus;
  return "unknown";
}

export function isTerminalReviewStatus(status: ReviewExecutionStatus): boolean {
  return status === "completed" || status === "completed_with_failures";
}
