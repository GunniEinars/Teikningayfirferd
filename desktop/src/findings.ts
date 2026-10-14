/** Finding filtering and derived statistics (shared by results + review). */

import type { Finding } from "./types";
import type { ResultFilters } from "./state";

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
  return Array.from(new Set(out));
}

export function sideAvailable(side: { pdf?: { available?: boolean } } | null | undefined): boolean {
  return !!side?.pdf?.available;
}

export function hasTarget(f: Finding): boolean {
  return f.evidence.target_locations.length > 0 || !!f.evidence.target;
}

function availabilityMatch(f: Finding, mode: ResultFilters["availability"]): boolean {
  if (mode === "all") return true;
  const src = sideAvailable(f.evidence.source) || f.evidence.source_locations.some(sideAvailable);
  const tgt = sideAvailable(f.evidence.target) || f.evidence.target_locations.some(sideAvailable);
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
