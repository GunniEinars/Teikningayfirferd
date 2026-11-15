/**
 * PHASE 3C-1 — pure presentation helpers for a carried previous decision.
 *
 * The engine's review contract exposes `previous_decision` per finding and a
 * `review_carry` aggregate. That projection is read-only: it never applies a
 * decision. This module turns one projection into the banner state the Review
 * pane renders and into the Icelandic provenance note that a human may save.
 *
 * It is deliberately free of DOM and application state so the exact rules are
 * unit-tested:
 *
 * - no banner when there is no previous decision, the examiner already reviewed
 *   the current finding, or the finding is machine-stale;
 * - a one-click confirm is offered only for an `accepted`/`deferred` candidate
 *   whose draft is clean and whose finding is still unreviewed;
 * - `rejected`/`resolved` are never confirmable, even if a malformed contract
 *   claimed `candidate` (defence in depth);
 * - an unknown reason or classification is presented as the generic
 *   "not confirmed" explanation and never throws.
 */

import { formatDate, formatDateIcelandic } from "./format.ts";
import { t, tIs, vocab } from "./i18n.ts";
import type { Finding, PreviousDecision } from "./types";

/** One banner projection. `bodyParams` feeds the localized body text. */
export interface PreviousDecisionView {
  kind: "candidate" | "needs";
  titleKey: string;
  bodyParams: Record<string, string>;
  reasonKey: string | null;
  canConfirm: boolean;
  canPrefill: boolean;
  previous: PreviousDecision;
}

export const PREVIOUS_DECISION_CANDIDATE_TITLE_KEY = "review.previous.candidate.title";
export const PREVIOUS_DECISION_NEEDS_TITLE_KEY = "review.previous.needs.title";
export const PREVIOUS_DECISION_CONFIRM_KEY = "review.previous.confirm";
export const PREVIOUS_DECISION_PREFILL_KEY = "review.previous.prefill";
export const PREVIOUS_DECISION_DIRTY_KEY = "review.previous.dirtyBlocked";
export const PREVIOUS_DECISION_NOTE_KEY = "review.previous.confirmNote";

/** The closed engine reason enum mapped to controlled Icelandic text. */
const REASON_KEYS: Record<string, string> = {
  rejected_or_resolved_never_auto: "review.previous.reason.rejected_or_resolved_never_auto",
  evidence_changed: "review.previous.reason.evidence_changed",
  version_changed: "review.previous.reason.version_changed",
  version_unproven: "review.previous.reason.version_unproven",
  context_changed: "review.previous.reason.context_changed",
  context_unproven: "review.previous.reason.context_unproven",
  current_stale: "review.previous.reason.current_stale",
  current_source_unverified: "review.previous.reason.current_source_unverified",
  chain_gap: "review.previous.reason.chain_gap",
};

export const PREVIOUS_DECISION_GENERIC_REASON_KEY = "review.previous.reason.generic";

/** i18n keys for every known reason; unknown values map to the generic key. */
export function reasonKey(reason: string | null | undefined): string {
  if (!reason) return PREVIOUS_DECISION_GENERIC_REASON_KEY;
  return REASON_KEYS[reason] ?? PREVIOUS_DECISION_GENERIC_REASON_KEY;
}

/** Reason text for rendering, always a real Icelandic sentence. */
export function reasonText(reason: string | null | undefined): string {
  return t(reasonKey(reason));
}

/**
 * EV-14G F1: the engine's closed review-status vocabulary.
 *
 * A carry entry can arrive with `status: null` (a `chain_gap` entry has no prior
 * decision value), and a malformed contract can carry an empty or unknown
 * value. Prefill is offered only for a known status: "Nota sem drög" with no
 * status would copy nothing and would save the confirmation note against an
 * unchanged `unreviewed` decision.
 */
export const KNOWN_REVIEW_STATUSES: readonly string[] = Object.freeze([
  "unreviewed",
  "open",
  "accepted",
  "rejected",
  "resolved",
  "deferred",
]);

export function hasKnownReviewStatus(status: string | null | undefined): status is string {
  return typeof status === "string" && KNOWN_REVIEW_STATUSES.includes(status);
}

function statusLabel(status: string | null | undefined): string {
  return vocab("reviewStatus", status);
}

function reviewerLabel(pd: PreviousDecision): string {
  const name = (pd.reviewed_by || "").trim();
  return name || "–";
}

function reviewedDate(pd: PreviousDecision): string {
  return formatDate(pd.reviewed_at);
}

function isConfirmableStatus(status: string | null | undefined): boolean {
  return status === "accepted" || status === "deferred";
}

/** True only while this finding has no human decision and is not stale. */
function isUnreviewedCurrent(finding: Finding): boolean {
  if (finding.review_status && finding.review_status !== "unreviewed") return false;
  return !finding.machine_stale;
}

/**
 * Build the banner state for one finding.
 *
 * `draftDirty` is the live `state.reviewDraft.dirty` value. A dirty draft can
 * never confirm or prefill; the caller disables the controls and explains why.
 */
export function previousDecisionView(
  finding: Finding,
  draftDirty: boolean,
): PreviousDecisionView | null {
  const pd = finding.previous_decision;
  if (!pd) return null;
  if (!isUnreviewedCurrent(finding)) return null;

  const common = {
    previous: pd,
    bodyParams: {
      status: statusLabel(pd.status),
      date: reviewedDate(pd),
      reviewer: reviewerLabel(pd),
    },
    // EV-14G F1: a status-less or unknown-status entry keeps the banner and its
    // reason text but can never prefill a draft.
    canPrefill: !draftDirty && hasKnownReviewStatus(pd.status),
  };

  if (pd.classification === "candidate" && isConfirmableStatus(pd.status)) {
    return {
      ...common,
      kind: "candidate",
      titleKey: PREVIOUS_DECISION_CANDIDATE_TITLE_KEY,
      reasonKey: null,
      canConfirm: !draftDirty,
    };
  }

  // A `candidate` carrying rejected/resolved (or any non-confirmable status) is
  // a contract defect; it is presented as needs-confirmation, never confirmed.
  const degradedReason =
    pd.classification === "candidate" && !isConfirmableStatus(pd.status)
      ? pd.status === "rejected" || pd.status === "resolved"
        ? "rejected_or_resolved_never_auto"
        : pd.reason
      : pd.reason;

  return {
    ...common,
    kind: "needs",
    titleKey: PREVIOUS_DECISION_NEEDS_TITLE_KEY,
    reasonKey: reasonKey(degradedReason),
    canConfirm: false,
  };
}

/** Maximum characters of the previous note appended to a confirmation note. */
export const CONFIRMATION_NOTE_SUFFIX_MAX = 300;

/**
 * Remove raw HTML and control characters from a human note before it is folded
 * into a new provenance note. The result is plain text; it is rendered with
 * `textContent`, so this is defence in depth rather than the XSS boundary.
 */
function plainNote(value: string | null | undefined): string {
  if (!value) return "";
  return value
    .replace(/\r\n?/g, "\n")
    .replace(/<[^>]*>/g, " ")
    .replace(/[<>]/g, " ")
    // eslint-disable-next-line no-control-regex
    .replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/g, "")
    .replace(/[ \t]+\n/g, "\n")
    .trim();
}

function truncateSuffix(value: string): string {
  if (value.length <= CONFIRMATION_NOTE_SUFFIX_MAX) return value;
  return `${value.slice(0, CONFIRMATION_NOTE_SUFFIX_MAX - 1).trimEnd()}\u2026`;
}

/**
 * The Icelandic provenance note saved when a human confirms a carried decision.
 *
 * It states the origin explicitly (the decision was carried, not re-derived) and
 * appends the previous human note on a new line when one exists.
 */
export function confirmationNote(pd: PreviousDecision): string {
  // EV-15A: this text is saved as a review note, so every part of it stays
  // Icelandic regardless of the interface language.
  const head = tIs(PREVIOUS_DECISION_NOTE_KEY, {
    status: tIs(`reviewStatus.${pd.status}`),
    date: formatDateIcelandic(pd.reviewed_at),
    reviewer: reviewerLabel(pd),
  });
  const previous = plainNote(pd.note);
  if (!previous) return head;
  return `${head}\n${truncateSuffix(previous)}`;
}
