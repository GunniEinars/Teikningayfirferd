/**
 * Small, pure state helpers for the grounded review assistant.
 *
 * The Results page is rebuilt on every run-status/contract poll. These helpers
 * let the assistant keep its last answer across a poll without letting a stale
 * answer survive a reviewer decision, source change or run change.
 */

import type { ReviewAssistantAnswer, ReviewContract } from "./types";

export interface AssistantMemoryEntry {
  question: string;
  answer: ReviewAssistantAnswer;
  fingerprint: string;
  /** Selected-record context key, or null when the answer was project-wide. */
  contextKey?: string | null;
}

/**
 * Freshness fingerprint for facts that can change an assistant answer without a
 * new run: reviewer decisions, current/stale finding counts, comparison
 * currentness and source freshness. Contract `generated_at` is deliberately not
 * used because every read rebuilds it.
 */
export function assistantFingerprint(contract: ReviewContract): string {
  const counts = contract.counts ?? {};
  const comparisons = contract.comparisons ?? {};
  const freshness = contract.source_freshness ?? {};
  return JSON.stringify({
    run: contract.run?.run_id ?? "",
    review: counts.by_review_status ?? {},
    findingStates: (contract.findings ?? []).map((finding) => [
      finding.kind,
      finding.finding_id,
      finding.review_status,
      finding.review_revision,
      finding.machine_stale === true,
    ]),
    current: counts.current ?? null,
    stale: counts.stale ?? null,
    comparisons: comparisons.current_count ?? null,
    comparisonStates: comparisons.by_state ?? {},
    source: {
      current: freshness.current ?? null,
      stale: freshness.stale ?? null,
      limited: freshness.verification_limited ?? null,
    },
  });
}

export function isAnswerFresh(
  entry: AssistantMemoryEntry,
  contract: ReviewContract,
): boolean {
  return entry.fingerprint === assistantFingerprint(contract);
}

/** The remembered answer belongs to the currently selected record, or to none. */
export function isAnswerContextCurrent(
  entry: AssistantMemoryEntry,
  contextKey: string | null,
): boolean {
  return (entry.contextKey ?? null) === contextKey;
}

/** Remove renderers whose host section is no longer attached. */
export function pruneDetachedRenderers<T extends { host: { isConnected: boolean } }>(
  renderers: Map<string, T>,
): void {
  for (const [key, entry] of renderers) {
    if (!entry.host.isConnected) renderers.delete(key);
  }
}
