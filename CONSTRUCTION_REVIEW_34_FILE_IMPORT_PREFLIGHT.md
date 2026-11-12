# CONSTRUCTION REVIEW-34 — File-import safety preflight

Date: 2026-11-11
Scope: the CR33 `choose_pdf_files` / `add_source_drawings` workflow in
`desktop/src-tauri/src/commands.rs`.

## Implemented behavior (before CR34)

- Native multi-PDF picker returns paths only.
- `add_source_drawings` holds the existing exclusive per-project job guard,
  resolves the project's registered source folder or verified relink root, and
  validates every selected file: absolute path, existing regular file, `.pdf`
  extension (case-insensitive), non-empty, ≤ 512 MiB, `%PDF-` header.
- A file already inside the collection is skipped; a pre-existing destination
  name is skipped and never overwritten; duplicate selected names are refused.
- The copy uses a unique `.bim-add-<pid>-<index>-<counter>.tmp` file, writes and
  fsyncs it, then renames it into place.
- The collection is all-or-nothing for one call: a failure removes the file
  added by that call and any temporary file.
- The originals are only read. The project `pdf_count`/`pdf_total_bytes` are
  refreshed; the previous run's `source_folder_hash` is deliberately unchanged
  so source freshness truthfully reports the change until re-analysis.

## Findings and bounded corrections

### 1. Recursive PDF recount could follow a junction cycle

`count_collection_pdfs` recursively walked the project folder. A junction or
other reparse point pointing back at an ancestor could make the walk loop or
recount the same tree indefinitely. `add_source_drawings` is a synchronous
command, so that would block the application.

Correction: the walk now checks `FILE_ATTRIBUTE_REPARSE_POINT` on each nested
directory (via `symlink_metadata`) and does not descend into reparse points. The
project root itself is still allowed to be a junction because it is canonicalized
once at entry. Normal directories are unchanged.

Verification: a real junction cycle (`target\loop → target`) returns the correct
single-PDF count; the test completes immediately. On the non-Windows path the
same guard uses `is_symlink`.

### 2. Rollback had no executable proof

The all-or-nothing claim is safety-critical. The copy operation is now a small
separate function (`copy_drawing_bytes`) used by production, and
`copy_source_drawings_with` accepts the copy function internally. The public
`copy_source_drawings` always passes the real implementation. This introduces no
production behavior change; it lets a test inject a failure on the second file.

Test result: first file copied, second copy fails → the call returns an error
containing “Engin skrá var bætt við”, the first destination is removed, the
second is absent, no `.tmp` remains, and the collection count is `(0, 0)`.

## Executed safety matrix

| Case | Result |
|---|---|
| Valid PDF copied | added; destination byte-identical; original byte-identical; no `.tmp` left |
| Invalid extension (`.txt`) | refused |
| Fake PDF (no `%PDF-` header) | refused |
| Zero-byte `.pdf` | refused (specific reason) |
| Uppercase `.PDF` extension | accepted |
| Duplicate selection of the same file | refused once, first selection only |
| Same file name, different content | first copied, second refused; no overwrite |
| Pre-existing destination with different content | skipped; existing bytes preserved |
| Case-insensitive existing name (`SHEET.PDF` vs `sheet.pdf`) | skipped; existing bytes preserved |
| Destination name already a directory | skipped intact; directory contents preserved |
| Source already inside the collection | skipped |
| Source reached through a junction into the collection | canonicalized and skipped; no duplicate at the root |
| Source through a junction to an external folder | resolved and copied correctly |
| Junction cycle during recount | not followed; finite correct count |
| Interrupted `.tmp` from an earlier crash | not counted, not reused, not overwritten |
| Injected mid-call copy failure | earlier additions rolled back; no partial collection |
| Active/paused analysis | blocked by the existing exclusive job guard (code-inspected; CR33 UI-verified) |

Rust test module: `commands::add_drawings_tests` — **11 tests**.
Full Rust suite: **191 unit passed, 1 ignored; 3 integration passed.**

## Real-path scope and limitations

- The executed tests call the same copy function the command calls, create real
  files, real junctions and real temporary files on disk, and verify bytes.
- The Tauri command wrapper (job guard, project resolution, registry refresh,
  response shape) was not driven through the UI in CR34. CR33 exercised the
  complete 115 → 116 UI journey and is the current source-app evidence for that
  wrapper.
- `add_source_drawings` copies on the command thread. A large multi-file
  selection can therefore keep the UI busy while bytes are copied. This is a
  responsiveness limitation, not a data-integrity defect; it was not changed in
  CR34.
- A process killed during a copy can leave a `.bim-add-*.tmp` file. It is not a
  PDF, is not counted, and is never reused. Automatic stale-temp cleanup was not
  added because two projects can share a source folder and an in-flight copy
  must never be deleted.
- Windows symlink creation is not permitted to this user; junction behavior was
  tested. The guard treats any reparse point the same way.
- Case-insensitive containment uses the Windows path key. A POSIX build keeps the
  existing case-sensitive behavior.

## No unrelated change

No engineering rule, comparator, subject identity, schema, provider, OCR model,
finding lifecycle, review table, report, installer or installed-data path was
changed. The only production changes are the reparse-point guard, the extracted
copy function, and the packaging deny-list entry described in
`CONSTRUCTION_REVIEW_34_ACCEPTANCE.md`.
