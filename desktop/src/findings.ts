/** Finding filtering and derived statistics (shared by results + review). */

import type { Finding } from "./types";
import type { ResultFilters } from "./state";

/**
 * The Drawing Review list is a review-state view, not the Results filter bar.
 * `active` is the default actionable list: every saved decision except a
 * rejection remains visible so accepted/open/deferred work is not lost.
 */
export type ReviewListMode = "active" | "all" | "rejected";

function reviewListKey(f: Finding): string {
  return `${f.kind}:${f.finding_id}`;
}

/** Whether one finding belongs in the selected review-list view. */
export function reviewListIncludes(f: Finding, mode: ReviewListMode): boolean {
  if (mode === "all") return true;
  if (mode === "rejected") return f.review_status === "rejected";
  return f.review_status !== "rejected";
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

export interface ReviewSelectionAfterMutation {
  /** Keep the current finding selected; it still belongs to the view or has an unsaved draft. */
  keepCurrent: boolean;
  /** The row to select when the current one leaves the view; null clears the view. */
  next: Finding | null;
}

/**
 * Resolve the selected finding after an authoritative review-status change.
 *
 * The selected view (Virkar/Allar/Hafnað) is authoritative and is never changed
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
        f.title_is,
        f.summary_is,
        f.detail_is,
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
