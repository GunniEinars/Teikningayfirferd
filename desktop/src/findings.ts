/** Finding filtering and derived statistics (shared by results + review). */

import type { Finding } from "./types";
import type { ResultFilters } from "./state";
import { previousDecisionView } from "./previous_decision.ts";

/**
 * The Drawing Review list is a review-state view, not the Results filter bar.
 * `active` is the default actionable list: every saved decision except a
 * rejection remains visible so accepted/open/deferred work is not lost.
 * `unreviewed` is the literal "no decision recorded yet" view. `previous` is
 * the opt-in queue of undecided findings that show a carried "Fyrri ákvörðun"
 * which a human still has to confirm.
 */
export type ReviewListMode = "active" | "all" | "unreviewed" | "rejected" | "previous";

function reviewListKey(f: Finding): string {
  return `${f.kind}:${f.finding_id}`;
}

/**
 * Whether a finding has no human review decision yet.
 *
 * Only `unreviewed` (or a missing status, which the engine treats as
 * `unreviewed`) is undecided. `open` is a distinct human review status with an
 * explicit recorded decision and is therefore never undecided here; neither are
 * accepted, deferred, resolved or rejected findings.
 */
export function isUndecided(f: Finding): boolean {
  return !f.review_status || f.review_status === "unreviewed";
}

/**
 * Whether a current, undecided finding still shows a carried previous decision.
 *
 * This is exactly the Review banner condition: stale/historical rows and rows
 * the examiner already reviewed expose no banner and never enter the opt-in
 * "Fyrri ákvörðun" list. `previousDecisionView` is the single authority for the
 * banner rules (candidate or needs-confirmation; rejected/resolved included as
 * needs) so this predicate cannot drift from it.
 */
export function hasPendingPreviousDecision(f: Finding): boolean {
  return (
    !f.machine_stale &&
    isUndecided(f) &&
    f.previous_decision != null &&
    previousDecisionView(f, false) != null
  );
}

/** Whether one finding belongs in the selected review-list view. */
export function reviewListIncludes(f: Finding, mode: ReviewListMode): boolean {
  if (mode === "all") return true;
  // The undecided queue is current reviewable work only. A stale/historical
  // finding (the latest pass no longer re-detects it) keeps its row and stays
  // visible in Allar, but it is not a pending decision for this review.
  if (mode === "unreviewed") return isUndecided(f) && !f.machine_stale;
  if (mode === "previous") return hasPendingPreviousDecision(f);
  if (mode === "rejected") return f.review_status === "rejected";
  return f.review_status !== "rejected";
}

/**
 * The review-list view that can show one specific finding.
 *
 * Opening a finding from Results must never leave a detail pane that the list
 * beside it excludes. The reviewer's chosen view is kept whenever it already
 * contains the finding; otherwise the list widens to Allar so the selected row
 * is visibly present. This never narrows a view and never changes a decision.
 */
export function modeToRevealFinding(f: Finding, mode: ReviewListMode): ReviewListMode {
  return reviewListIncludes(f, mode) ? mode : "all";
}

/** Findings for the selected review-list view, in contract order. */
export function reviewListFindings(findings: Finding[], mode: ReviewListMode): Finding[] {
  return findings.filter((f) => reviewListIncludes(f, mode));
}

/**
 * The next finding to select after `currentKey` leaves the selected view.
 *
 * When the current finding is still in the list this is the following row
 * (wrapping). When it has just been excluded, the nearest following row in
 * contract order is chosen, otherwise the nearest preceding row. Returning null
 * means the selected view is now empty.
 */
export function nextReviewListFinding(
  findings: Finding[],
  mode: ReviewListMode,
  currentKey: string | null,
): Finding | null {
  const visible = reviewListFindings(findings, mode);
  if (visible.length === 0) return null;
  const visibleIndex = visible.findIndex((f) => reviewListKey(f) === currentKey);
  if (visibleIndex >= 0) return visible[(visibleIndex + 1) % visible.length];
  const fullIndex = findings.findIndex((f) => reviewListKey(f) === currentKey);
  if (fullIndex >= 0) {
    for (let i = fullIndex + 1; i < findings.length; i += 1) {
      if (reviewListIncludes(findings[i], mode)) return findings[i];
    }
    for (let i = fullIndex - 1; i >= 0; i -= 1) {
      if (reviewListIncludes(findings[i], mode)) return findings[i];
    }
  }
  return visible[0];
}

/**
 * The next undecided finding after `currentKey` in contract order, wrapping once.
 *
 * The row strictly after the current one is preferred; when there is none the
 * search wraps to the start. The current finding is never returned, so a single
 * undecided row (or a current row that is the only undecided one) yields null.
 * A null or unknown current key starts at the first undecided row.
 */
export function nextUndecidedFinding(
  findings: Finding[],
  currentKey: string | null,
): Finding | null {
  const undecided = findings.filter(isUndecided);
  if (undecided.length === 0) return null;
  if (!currentKey) return undecided[0];
  const currentIndex = findings.findIndex((f) => reviewListKey(f) === currentKey);
  if (currentIndex < 0) return undecided[0];
  for (let i = currentIndex + 1; i < findings.length; i += 1) {
    if (isUndecided(findings[i])) return findings[i];
  }
  for (let i = 0; i < currentIndex; i += 1) {
    if (isUndecided(findings[i])) return findings[i];
  }
  return null;
}

/**
 * The initial review-list view for a newly opened project.
 *
 * When any finding still has no recorded human decision, the review should
 * start on that queue; otherwise the established actionable ("active") view is
 * kept. An empty list stays on "active".
 */
export function defaultReviewListMode(findings: Finding[]): ReviewListMode {
  return findings.some(isUndecided) ? "unreviewed" : "active";
}

export interface ReviewSelectionAfterMutation {
  /** Keep the current finding selected; it still belongs to the view or has an unsaved draft. */
  keepCurrent: boolean;
  /** The row to select when the current one leaves the view; null clears the view. */
  next: Finding | null;
}

/**
 * Resolve the selected finding after an authoritative review-status change.
 *
 * The selected view (Virkar/Óyfirfarið/Allar/Hafnað) is authoritative and is never changed
 * here. A finding that still belongs to that view, or whose reviewer draft has
 * unsaved edits, stays selected. Otherwise the nearest visible row is chosen
 * with the same rule used by manual previous/next navigation.
 */
export function reviewSelectionAfterMutation(
  findings: Finding[],
  mode: ReviewListMode,
  currentKey: string | null,
  preserveCurrent: boolean,
): ReviewSelectionAfterMutation {
  const current = currentKey
    ? findings.find((f) => reviewListKey(f) === currentKey) ?? null
    : null;
  if (!current) return { keepCurrent: false, next: null };
  if (preserveCurrent || reviewListIncludes(current, mode)) {
    return { keepCurrent: true, next: null };
  }
  return { keepCurrent: false, next: nextReviewListFinding(findings, mode, currentKey) };
}

export function findingDrawings(f: Finding): string[] {
  const out: string[] = [];
  const push = (id: string | null | undefined, path: string | null | undefined) => {
    if (id) out.push(id);
    if (path) out.push(path);
  };
  push(f.evidence.source?.drawing_identifier, f.evidence.source?.pdf.rel_path);
  push(f.evidence.target?.drawing_identifier, f.evidence.target?.pdf.rel_path);
  for (const s of f.evidence.source_locations) push(s.drawing_identifier, s.pdf.rel_path);
  for (const s of f.evidence.target_locations) push(s.drawing_identifier, s.pdf.rel_path);
  for (const r of f.evidence.target_references ?? []) {
    push(r.drawing_identifier, r.pdf?.rel_path ?? r.rel_path);
  }
  return Array.from(new Set(out));
}

/** Actual observed source drawing identifiers (never a marker label). */
export function sourceDrawings(f: Finding): string[] {
  const out: string[] = [];
  for (const s of f.evidence.source_locations.length
    ? f.evidence.source_locations
    : f.evidence.source
      ? [f.evidence.source]
      : []) {
    if (s.observed_evidence === false) continue;
    if (s.drawing_identifier && !out.includes(s.drawing_identifier)) out.push(s.drawing_identifier);
  }
  return out;
}

/** Referenced target identifiers, kept separate from source drawings. */
export function targetReferences(f: Finding) {
  return f.evidence.target_references ?? [];
}

export function targetReferenceLabel(f: Finding): string {
  const refs = targetReferences(f);
  if (refs.length === 0) {
    return f.evidence.target?.drawing_identifier || f.evidence.target?.pdf.rel_path || "";
  }
  return refs.map((r) => r.drawing_identifier).join("; ");
}

export function targetUnresolved(f: Finding): boolean {
  return targetReferences(f).some((r) => !r.pdf?.available);
}

export function sideAvailable(side: { pdf?: { available?: boolean } } | null | undefined): boolean {
  return !!side?.pdf?.available;
}

export function hasTarget(f: Finding): boolean {
  return (
    f.evidence.target_locations.length > 0 ||
    (f.evidence.target_references?.length ?? 0) > 0 ||
    !!f.evidence.target
  );
}

function availabilityMatch(f: Finding, mode: ResultFilters["availability"]): boolean {
  if (mode === "all") return true;
  const src = sideAvailable(f.evidence.source) || f.evidence.source_locations.some(sideAvailable);
  const tgt =
    sideAvailable(f.evidence.target) ||
    f.evidence.target_locations.some(sideAvailable) ||
    targetReferences(f).some((r) => r.pdf?.available);
  switch (mode) {
    case "source":
      return src;
    case "target":
      return tgt;
    case "both":
      return src && tgt;
    case "missing":
      return !src || (hasTarget(f) && !tgt);
    default:
      return true;
  }
}

export function applyFilters(findings: Finding[], filters: ResultFilters): Finding[] {
  const q = filters.q.trim().toLowerCase();
  return findings.filter((f) => {
    if (filters.category && f.category !== filters.category) return false;
    if (filters.reviewStatus && f.review_status !== filters.reviewStatus) return false;
    if (filters.confidence && f.confidence !== filters.confidence) return false;
    if (filters.severity && f.severity !== filters.severity) return false;
    if (filters.drawing) {
      const drawings = findingDrawings(f);
      if (!drawings.some((d) => d.toLowerCase().includes(filters.drawing.toLowerCase())))
        return false;
    }
    if (!availabilityMatch(f, filters.availability)) return false;
    if (q) {
      const hay = [
        // Both languages are searchable so a reviewer finds what they see, whichever
        // language the interface shows (EV-15B-5).
        f.title_is,
        f.summary_is,
        f.detail_is,
        f.title_en ?? "",
        f.summary_en ?? "",
        f.detail_en ?? "",
        String(f.finding_id),
        f.rule_id ?? "",
        f.category,
        ...findingDrawings(f),
      ]
        .join(" ")
        .toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
}

export interface FindingStats {
  total: number;
  needsReview: number;
  reviewed: number;
  insufficient: number;
  /** Counts by human review status (engine vocabulary). */
  byStatus: Record<string, number>;
}

export function findingStats(findings: Finding[]): FindingStats {
  let needsReview = 0;
  let reviewed = 0;
  let insufficient = 0;
  const byStatus: Record<string, number> = {};
  for (const f of findings) {
    const status = f.review_status || "unreviewed";
    byStatus[status] = (byStatus[status] ?? 0) + 1;
    if (status === "unreviewed" || status === "open") needsReview++;
    if (["accepted", "rejected", "resolved"].includes(status)) reviewed++;
    if (f.confidence === "insufficient_evidence") insufficient++;
  }
  return { total: findings.length, needsReview, reviewed, insufficient, byStatus };
}

export function uniqueValues(findings: Finding[], key: (f: Finding) => string): string[] {
  const set = new Set<string>();
  for (const f of findings) {
    const v = key(f);
    if (v) set.add(v);
  }
  return Array.from(set).sort((a, b) => a.localeCompare(b, "is"));
}

export function uniqueDrawings(findings: Finding[]): string[] {
  const set = new Set<string>();
  for (const f of findings) {
    for (const d of findingDrawings(f)) {
      if (d.toLowerCase().endsWith(".pdf")) set.add(d);
    }
  }
  return Array.from(set).sort((a, b) => a.localeCompare(b, "is"));
}
