/**
 * Project-wizard presentation helpers regression test.
 *
 * These helpers only summarize data the engine already returned. The test pins
 * the two user-visible guarantees added by the workflow correction:
 *
 * 1. a selected folder is shown as a real PDF discovery preview (count, names,
 *    recursion, empty/error state), never as a silently "empty" picker;
 * 2. extracted metadata is presented as confirmed / ambiguous / missing, and a
 *    multi-project conflict is surfaced instead of inventing a value.
 */

import assert from "node:assert/strict";
import {
  FOLDER_PREVIEW_LIMIT,
  draftFieldState,
  draftFieldValue,
  folderName,
  projectIdentityConflict,
  summarizeFolder,
} from "../src/wizard_helpers.ts";

function inspection(overrides = {}) {
  return {
    folder: "C:\\data\\17184-Synthetic project",
    pdf_count: 3,
    total_bytes: 3000,
    files: [
      { rel_path: "A-101.pdf", name: "A-101.pdf", size_bytes: 1000 },
      { rel_path: "A-102.pdf", name: "A-102.pdf", size_bytes: 1000 },
      { rel_path: "undir\\A-103.pdf", name: "A-103.pdf", size_bytes: 1000 },
    ],
    unsupported: [],
    unsupported_count: 0,
    inaccessible: [],
    inaccessible_count: 0,
    subfolders: ["undir"],
    existing_registrations: [],
    ...overrides,
  };
}

// The folder picker selects a directory, so the wizard must prove discovery
// worked by naming the folder and the PDFs it found.
const preview = summarizeFolder(inspection());
assert.equal(preview.folderName, "17184-Synthetic project");
assert.equal(preview.pdfCount, 3);
assert.equal(preview.shown.length, 3);
assert.equal(preview.hiddenCount, 0);
assert.equal(preview.subfolderCount, 1);
assert.equal(preview.recursive, true);
assert.equal(preview.empty, false);
assert.equal(folderName("\\\\server\\share\\Drawings\\"), "Drawings");

const empty = summarizeFolder(
  inspection({ pdf_count: 0, total_bytes: 0, files: [], subfolders: [] }),
);
assert.equal(empty.empty, true);
assert.equal(empty.pdfCount, 0);

const many = summarizeFolder(
  inspection({
    pdf_count: FOLDER_PREVIEW_LIMIT + 4,
    files: Array.from({ length: FOLDER_PREVIEW_LIMIT + 4 }, (_, i) => ({
      rel_path: `D-${i}.pdf`,
      name: `D-${i}.pdf`,
      size_bytes: 1,
    })),
  }),
);
assert.equal(many.shown.length, FOLDER_PREVIEW_LIMIT);
assert.equal(many.hiddenCount, 4);

// Metadata states are distinct: a value found in all sampled drawings is
// confirmed; competing values are ambiguous; absence stays missing and is never
// filled with a guess.
const field = (overrides = {}) => ({
  key: "project",
  label_is: "Heiti verkefnis",
  value: null,
  confidence: 0,
  sources: [],
  conflicts: [],
  complete: false,
  ...overrides,
});
assert.equal(draftFieldState(field({ value: "Verk X", sources: [{ rel_path: "a.pdf" }], complete: true })), "confirmed");
assert.equal(draftFieldState(field({ value: "Verk X", conflicts: ["Verk Y"] })), "ambiguous");
assert.equal(draftFieldState(field()), "missing");
assert.equal(draftFieldState(field({ value: "Verk Z", visually_inferred: true })), "suggested");
// OCR-only evidence is local title-block text, not verified native text: it is
// prefilled and editable but must be confirmed.
assert.equal(draftFieldState(field({ value: "Verk OCR", source_kind: "ocr" })), "suggested");
assert.equal(draftFieldState(field({ value: "Verk N", source_kind: "pdf_text" })), "confirmed");
assert.equal(draftFieldState(null), "missing");

assert.equal(
  draftFieldValue([field({ value: "Verk X" })], "project"),
  "Verk X",
);
assert.equal(draftFieldValue([field({ value: "Verk X" })], "missing-key"), "");

// Only project identity conflicts are multi-project evidence. A drawing type or
// number that differs per sheet is normal and must not be called a conflict.
const conflict = projectIdentityConflict([
  field({ value: "Verk X", conflicts: ["Verk Y"] }),
  field({ key: "drawing_type", value: "Bygg | A | Plan", conflicts: ["Bygg | B | Snið"] }),
]);
assert.ok(conflict);
assert.deepEqual(conflict.keys, ["project"]);
assert.deepEqual(conflict.values, ["Verk X", "Verk Y"]);

assert.equal(
  projectIdentityConflict([
    field({ key: "drawing_type", value: "Bygg | A | Plan", conflicts: ["Bygg | B | Snið"] }),
  ]),
  null,
);

console.log("wizard helpers OK: preview, metadata states and multi-project conflict.");
