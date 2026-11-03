/**
 * Pure helpers for the optional selected-record assistant context.
 *
 * The Rust command validates the project/run binding and the engine validates
 * the record against the exact review contract. These helpers are the last
 * client-side guard: a navigation button only calls the existing Results
 * navigation function when the answer's scope, context identity and record all
 * still agree with the currently displayed contract.
 */

import type {
  AssistantEvidenceLink,
  ComparisonRecord,
  Finding,
  ReviewAssistantAnswer,
  ReviewAssistantContext,
  ReviewContract,
} from "./types";

export function findingContext(
  projectId: string,
  runId: string,
  finding: Pick<Finding, "kind" | "finding_id">,
): ReviewAssistantContext {
  return {
    kind: "finding",
    project_id: projectId,
    run_id: runId,
    finding_kind: finding.kind,
    finding_id: finding.finding_id,
  };
}

export function comparisonContext(
  projectId: string,
  runId: string,
  comparison: Pick<ComparisonRecord, "comparison_id">,
): ReviewAssistantContext {
  return {
    kind: "comparison",
    project_id: projectId,
    run_id: runId,
    comparison_id: comparison.comparison_id,
  };
}

export function assistantContextKey(context: ReviewAssistantContext): string {
  return context.kind === "finding"
    ? `finding:${context.project_id}:${context.run_id}:${context.finding_kind}:${context.finding_id}`
    : `comparison:${context.project_id}:${context.run_id}:${context.comparison_id}`;
}

/** The answer is usable only for the project/run that produced it. */
export function answerIsCurrent(
  answer: Pick<ReviewAssistantAnswer, "scope">,
  contract: Pick<ReviewContract, "run"> | null,
  projectId: string | null,
): boolean {
  if (!contract || !projectId) return false;
  if (answer.scope.project_id && answer.scope.project_id !== projectId) return false;
  return answer.scope.run_id === contract.run.run_id;
}

export function resolveFindingTarget(
  item: Pick<AssistantEvidenceLink, "kind" | "finding_kind" | "finding_id">,
  answer: ReviewAssistantAnswer,
  contract: ReviewContract | null,
  projectId: string | null,
): Finding | null {
  if (!answerIsCurrent(answer, contract, projectId) || !contract) return null;
  if (item.kind !== "finding") return null;
  const kind = item.finding_kind;
  const id = Number(item.finding_id ?? 0);
  if (!kind || !Number.isFinite(id) || id <= 0) return null;
  const selected = answer.context;
  if (
    selected?.status === "resolved" &&
    selected.kind === "finding" &&
    (selected.finding_kind !== kind || Number(selected.finding_id ?? 0) !== id)
  ) {
    return null;
  }
  return (
    contract.findings.find(
      (finding) => finding.kind === kind && Number(finding.finding_id) === id,
    ) ?? null
  );
}

export function resolveComparisonTarget(
  item: Pick<AssistantEvidenceLink, "kind" | "comparison_id">,
  answer: ReviewAssistantAnswer,
  contract: ReviewContract | null,
  projectId: string | null,
): ComparisonRecord | null {
  if (!answerIsCurrent(answer, contract, projectId) || !contract) return null;
  if (item.kind !== "comparison") return null;
  const id = Number(item.comparison_id ?? 0);
  if (!Number.isFinite(id) || id <= 0) return null;
  const selected = answer.context;
  if (
    selected?.status === "resolved" &&
    selected.kind === "comparison" &&
    Number(selected.comparison_id ?? 0) !== id
  ) {
    return null;
  }
  return (
    contract.comparisons.items.find(
      (comparison) => Number(comparison.comparison_id) === id,
    ) ?? null
  );
}
