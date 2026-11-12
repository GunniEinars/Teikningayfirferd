/**
 * CR32 user-centred missing-drawing projection (pure, testable).
 *
 * A reference whose target drawing is not in the supplied collection is
 * documentary completeness evidence. This module groups the persisted
 * per-occurrence evidence by the missing target identifier so the Results view
 * can show exactly which drawings are absent, which supplied drawings reference
 * them, and whether the reviewer has already acknowledged the limitation.
 *
 * It never creates a finding, a comparison or a reference, and it never treats
 * the absence of a drawing as an engineering defect.
 */

import type { Finding } from "./types";

export interface MissingDrawingRow {
  /** The referenced drawing identifier that is not in the supplied collection. */
  identifier: string;
  /** Persisted resolution status (for example `target_absent`). */
  resolutionStatus: string;
  /** Number of recorded reference occurrences that point at this identifier. */
  occurrences: number;
  /** Supplied drawings that contain the reference. */
  sourceDrawings: string[];
  /** Reviewer states of the findings that carry the occurrence(s). */
  reviewStates: string[];
  /** A representative finding for navigation into Drawing Review. */
  representativeKind: string;
  representativeFindingId: number;
}

/**
 * Build one row per missing target identifier from document-completeness
 * findings. Malformed/ambiguous reference-quality findings are deliberately not
 * included here: they are a different user-facing class and remain visible in
 * the ordinary findings list.
 */
export function buildMissingDrawingRows(findings: Finding[]): MissingDrawingRow[] {
  const rows = new Map<string, MissingDrawingRow>();
  for (const finding of findings) {
    if (finding.issue_class !== "document_completeness") continue;
    if (finding.machine_stale) continue;
    const sources: string[] = [];
    for (const side of finding.evidence.source_locations.length
      ? finding.evidence.source_locations
      : finding.evidence.source
        ? [finding.evidence.source]
        : []) {
      if (side.observed_evidence === false) continue;
      if (side.drawing_identifier && !sources.includes(side.drawing_identifier)) {
        sources.push(side.drawing_identifier);
      }
    }
    for (const reference of finding.evidence?.target_references ?? []) {
      const identifier = reference.reference_identifier || reference.drawing_identifier;
      if (!identifier) continue;
      const row: MissingDrawingRow =
        rows.get(identifier) ?? {
          identifier,
          resolutionStatus:
            reference.stored_resolution_status || reference.resolution_status || "",
          occurrences: 0,
          sourceDrawings: [],
          reviewStates: [],
          representativeKind: finding.kind,
          representativeFindingId: finding.finding_id,
        };
      row.occurrences += Number(reference.occurrence_count ?? 1);
      for (const source of sources) {
        if (!row.sourceDrawings.includes(source)) row.sourceDrawings.push(source);
      }
      const state = finding.review_status || "unreviewed";
      if (!row.reviewStates.includes(state)) row.reviewStates.push(state);
      rows.set(identifier, row);
    }
  }
  return Array.from(rows.values()).sort((a, b) =>
    a.identifier.localeCompare(b.identifier),
  );
}
