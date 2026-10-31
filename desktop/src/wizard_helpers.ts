/**
 * Project-wizard presentation helpers.
 *
 * These are pure functions over the engine's existing folder/metadata contracts.
 * They do not discover files, parse title blocks or persist anything; they only
 * decide what the wizard shows for data the engine already returned.
 */

import type { DraftField, FolderFile, FolderInspection } from "./types";

/** How many discovered filenames are shown before the expandable full list. */
export const FOLDER_PREVIEW_LIMIT = 12;

export interface FolderPreview {
  /** Last path segment (works for Windows, UNC and forward-slash paths). */
  folderName: string;
  pdfCount: number;
  totalBytes: number;
  /** The first `FOLDER_PREVIEW_LIMIT` discovered PDFs, in engine order. */
  shown: FolderFile[];
  /** How many discovered PDFs are not in `shown`. */
  hiddenCount: number;
  subfolderCount: number;
  /** The engine discovery is recursive; this makes that explicit in the UI. */
  recursive: boolean;
  empty: boolean;
  inaccessibleCount: number;
  unsupportedCount: number;
}

export function folderName(path: string): string {
  const parts = String(path || "")
    .split(/[\\/]+/)
    .filter((part) => part.length > 0);
  return parts.length > 0 ? parts[parts.length - 1] : String(path || "");
}

export function summarizeFolder(inspection: FolderInspection): FolderPreview {
  const files = inspection.files ?? [];
  const shown = files.slice(0, FOLDER_PREVIEW_LIMIT);
  return {
    folderName: folderName(inspection.folder),
    pdfCount: Number(inspection.pdf_count ?? files.length ?? 0),
    totalBytes: Number(inspection.total_bytes ?? 0),
    shown,
    hiddenCount: Math.max(0, files.length - shown.length),
    subfolderCount: (inspection.subfolders ?? []).length,
    recursive: true,
    empty: Number(inspection.pdf_count ?? 0) === 0,
    inaccessibleCount: Number(inspection.inaccessible_count ?? 0),
    unsupportedCount: Number(inspection.unsupported_count ?? 0),
  };
}

/**
 * How one extracted metadata field should be presented.
 *
 * `ambiguous` means the sampled drawings disagree; `missing` means nothing was
 * found in the sample. Neither is silently resolved by the application. An
 * OCR-only value is `suggested`: it is local evidence from the title block, but
 * it is not verified native text and must remain confirmable/editable.
 */
export type WizardFieldState = "confirmed" | "ambiguous" | "missing" | "suggested";

export function draftFieldState(field: DraftField | null | undefined): WizardFieldState {
  if (!field) return "missing";
  if ((field.conflicts ?? []).length > 0) return "ambiguous";
  if (!field.value) return "missing";
  if (field.source_kind === "ocr") return "suggested";
  if (field.visually_inferred) return "suggested";
  return "confirmed";
}

export function draftFieldValue(
  fields: DraftField[],
  key: string,
): string {
  const field = fields.find((f) => f.key === key);
  return field?.value ?? "";
}

export interface ProjectIdentityConflict {
  keys: string[];
  /** Every competing value, in engine order. */
  values: string[];
}

/**
 * A folder that mixes drawings from more than one project is a real conflict,
 * not a normal per-drawing difference. Only the project identity fields are
 * considered; a drawing's own number or type legitimately differs per sheet.
 */
export function projectIdentityConflict(
  fields: DraftField[],
): ProjectIdentityConflict | null {
  const identityKeys = ["project", "project_number"];
  const keys: string[] = [];
  const values: string[] = [];
  for (const key of identityKeys) {
    const field = fields.find((f) => f.key === key);
    if (!field || (field.conflicts ?? []).length === 0) continue;
    keys.push(key);
    for (const value of [field.value, ...field.conflicts]) {
      if (value && !values.includes(value)) values.push(value);
    }
  }
  return keys.length > 0 ? { keys, values } : null;
}
