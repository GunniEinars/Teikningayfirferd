# Phase 18 — General structural dimension intelligence (DEV)

Date: 2026-10-18
Branch: `feat/element-bound-column-dimensions`
Starting source commit: `ecbdab49fade5da54371be2d6cb84f3953d9f690`
Final source commit: the DEV commit that adds this report (see `git log -1`).
Production: `Teikningayfirferð 0.6.16` remained untouched. No live provider
dispatch was authorized or performed.

## 1. Verdict

**DIMENSION EXTRACTION IMPROVED — ENGINEERING IDENTITY STILL UNRESOLVED**

The new layer reconstructs real printed dimension annotations independently of
the strict S2 family, including type-level printed-note local details on real
detail sheets. It does **not** establish a new cross-drawing element/property
identity, and it has no independent engineer-labelled accuracy set. It must not
be described as a general engineering-identity capability or as certified.

## 2. Starting state and preservation

- Canonical repository root confirmed; working tree clean at the starting commit.
- Authorized real corpus: 116 structural PDFs from the operator-authorized local
  development collection. No synthetic drawing is the primary corpus.
- Existing baseline: 8 `dimension_chains`, 148 `dimension_candidates`, 330
  `visual_comparisons` (the accepted comparison baseline), schema v11.
- The new work is additive schema v12. No prior table, column or row is altered,
  dropped or rewritten. A disposable v11→v12 copy was migrated and re-indexed;
  the source v11 database was opened read-only and left unchanged.
- Production `%LOCALAPPDATA%\Teikningayfirferd` was not read or modified. The
  installed release and historical runs/projects/consents/ledgers were not
  touched.

## 3. Implemented architecture

`bim_engine/dimension_annotations.py` (extractor 1.0.0) separates the evidence
stages explicitly:

- **A — located printed value**: native standalone integer span, dimension-size,
  axis-aligned, outside the title block/scale strip.
- **B — located annotation geometry**: printed text centred on a real dimension
  line (including a line broken around the text), real perpendicular extension
  lines/ticks at both boundaries, and a drawn span that agrees with a scale
  declared on the same sheet. The printed value is always the value source; the
  PDF-point span is never converted into a new millimetre value.
- **C — local geometric association**: the measured boundaries coincide with the
  opposite edges of one closed native footprint. Property remains
  `measured_extent_along_annotation_axis`; it is not called width/thickness/
  spacing.
- **D — printed-note local detail**: a printed size note plus supported H/V
  annotations and a matching closed footprint in the same detail view. This is
  `type_level_local_detail`; it is not a physical instance identity.
- **E/F** are not performed. The module never writes a comparison table. A
  Stage-C footprint matching an already validated chain records
  `linkage = existing_admitted_chain`, `new_comparison = false` only.

Key deterministic guards:

- A closed-footprint side is not treated as a separate dimension line. A
  candidate is an edge only when its perpendicular strokes **stop at** the
  candidate and are closed by an opposite side; extension lines that pass
  through a dimension line are not edges.
- A value whose line has termination geometry but no scale agreement stays
  `ambiguous` (for example a rebar-spacing-looking value beside a 500 mm line).
- Scale labels must be standalone `1:N` native spans; an embedded `1:52 kN`
  load note is not a declared drawing scale.
- Values with no plausible line are persisted as `observed` stage-A rows with
  null line/boundaries and an explicit reason, so the audit is complete.
- `SpatialIndex.rectangle_at` verifies four real drawn sides at exact expected
  bounds; no nearest-edge inference.
- `INDEX_RULE_VERSION` was bumped to 2.3.0 so migrated existing runs actually
  become pending and are re-indexed.

## 4. Real-source evidence corpus and selected examples

Detailed overlays and exact coordinates are local-only, outside Git:
`C:\Users\goe\TeikningayfirferdAcceptance\phase18-dimension-annotations-20261018\`.
No confidential drawing content is committed.

Developer-selected, provisional examples (categories only in the committed
report; the exact local-only corpus is outside Git):

- Framing-plan family (S2 controls): two S2 columns (`500 × 500`) reconstructed
  as four supported annotations and linked to four validated chains; `9600`
  grid dimensions; a `2000/750/500` chain; a left `250` supported; a right
  `250` refused because the drawn span is about 297 mm at 1:50; a `200`
  rebar-spacing-looking callout ambiguous because its nearby line spans about
  500 mm.
- Column-detail sheet: three printed cast-column size notes (`500 × 500`,
  `1000 × 300`, `1000 × 1000`) each bind 4 annotations across 2 local views
  (12 annotations, 3 notes). Two further printed notes (`300 × 300` and
  `300 × 150`) are not bound because one axis on each detail remains ambiguous
  (two plausible collinear lines or a footprint side).
- Wall-column detail sheet: a printed wall-column size note binds 2 annotations
  in one view.
- Section sheet: 274 annotation rows; a developer sample of 10 supported rows
  was checked in the overlay. No obviously wrong text-to-line association was
  observed in that sample.

The nested composite case remains an ambiguity/refusal case. It is not used as
a predetermined success target.

## 5. Measured outcome on the real 116-PDF run

Recomputed from the persisted native text/vector rows:

| Measure | Count |
|---|---:|
| Printed evidence rows (stage A) | 3,200 |
| Values with a plausible line candidate (B attempt) | 2,927 |
| Values without a line candidate (stage A only) | 273 |
| Supported annotations | 2,622 |
| Ambiguous annotations | 123 |
| Refused annotations (line but no scale/termination agreement) | 179 |
| Partial annotations | 3 |
| Geometric associations (associated) | 432 |
| Ambiguous geometry associations | 19 |
| Stage C annotations | 418 |
| Stage D note-bound annotations | 14 |
| Distinct printed notes bound | 4 |

These are **coverage/evidence counts**, not precision or recall. The 432
geometric associations are annotation-level associations from the new layer; the
existing 148 S2 candidate outcomes remain a separate, unchanged audit. There are
no independent engineer labels, so precision/recall are undefined. The developer
overlay review found no obviously wrong text-to-line association in the selected
sample, but the sample is not statistically representative.

### Ambiguities and refusals (examples)

- Printed `250` right of a framing plan: drawn span ≈297 mm at 1:50; refused,
  not silently corrected.
- Printed `200` near rebar notation: nearby line ≈500 mm at 1:50; ambiguous.
- Detail `300x300` / `300x150`: one axis has two plausible collinear lines or a
  footprint side; not note-bound.
- 273 values have no plausible line at all; they are retained as `observed`
  stage-A evidence rows and are not counted as supported annotations.

No discrepancy was fabricated to satisfy acceptance.

## 6. New legitimate connections

- **Printed dimension → correct dimension-line geometry**: demonstrated on real
  plan, detail and section sheets (2,622 supported annotations).
- **Dimension annotation → defensible property**: Stage C associates the printed
  extent with a closed footprint's opposite edges, but deliberately leaves the
  engineering property generic.
- **Dimension annotation → type-level local detail**: 4 printed notes and 14
  annotations on real detail sheets, with the printed value, both axes and the
  drawn footprint agreeing at the declared scale.
- **No new cross-drawing comparison**: no non-S2 subject with a defensible
  instance identity and a legitimate counterpart was established. The 330
  existing comparison rows were preserved. The S2 linkage rows are provenance
  only and emit no comparison.
- **One-sided observations are useful intermediate evidence**; they are not
  presented as cross-drawing comparisons.

## 7. DEV reviewer inspection

A minimal DEV-only Results section reads the persisted evidence through
`dimension-annotations --dev-inspection`. It shows printed value, stage, status,
orientation, dimension line/boundaries, declared scale/error, termination,
geometric/note association, alternatives, exact reason, and a focused PDF region
using the page's real `page_rect`/`cropbox` frame. Existing Findings and
Comparisons views are unchanged.

The production installed shell refuses the Tauri command before the bridge is
spawned; the bridge also refuses without the explicit DEV flag. No schema
migration occurs on a read-only inspection.

## 8. Performance and memory

- Standalone annotation recomputation over 116 pages: **9.7 s**
  (≈83 ms/page) on the development workstation after the targeted
  `rectangles_with_axis_bounds` optimization.
- Full disposable re-index of 116 pages (S2 detection + annotation detection +
  storage + existing index writes): **32.3 s** (≈279 ms/page) in the final direct
  per-page run, and **39.0 s** through the normal scheduler `index_run` (including
  marker/reference/identity/edge writes); earlier association variants measured
  15.7 s. These are reported rather than hiding the run-to-run variance. It
  produces 3,200 evidence rows.
- Python `tracemalloc` peak for the annotation stage: **14.8 MB** (instrumented
  run inflated to 60 s; the non-instrumented run is the timing above). This is
  below the prior full-run traced peak of ≈133 MB.
- Prior extraction (≈57.7 s), indexing/spatial (≈29.6 s), planning (≈121.2 s)
  and execution (≈111.9 s) totals remain the baseline; extraction and the
  comparator were not rewritten.
- Planning/execution profile on the existing 295-requirement real run:
  **43.7 s planning / 6.5 s execution** under `cProfile` overhead. Planning is
  dominated by `_drawing_envelopes` recomputed 8,236 times for 70 follow-up
  proposals (**35.1 s**) and `stable_hash` (**≈24 s**). This is a clear candidate
  for a bounded per-plan page-envelope cache, but no planner rewrite was done in
  this milestone.
- The annotation graph uses the page-level spatial index directly, pairs the
  known measured boundaries, and verifies exact four-sided closure; it does not
  build a new Shapely index per annotation and does not duplicate all PDF strokes
  into SQLite.

## 9. DeepSeek V4.1 Flash 1017 readiness (offline only)

`bim_engine/dimension_interpretation.py` builds a deterministic, provider-neutral
task from a real annotation: printed value, line/boundaries, scale evidence,
terminations, association, note binding, alternatives, and the exact
missing-evidence questions. The task says `live_dispatch_authorized = false`,
`proposal_only = true`, `may_create_comparison = false`, and forbids the model
from claiming an element instance, counterpart, or admitted comparison. The
API model identifier remains `deepseek-flash` subject to official provider
verification; the release label is a proposal only.

No live DeepSeek transmission was performed. Historical provider observations
and offline fixtures were not used to create any comparison. A future paid
experiment requires source-bound project consent and a controlled benchmark.

## 10. Adversarial review and corrections

An independent fresh-context adversarial reviewer inspected the working tree,
the real evidence and the tests. Confirmed findings and corrections:

1. **Blocker — existing runs would not be re-indexed.** `INDEX_RULE_VERSION` was
   bumped to 2.3.0. A normal `index_run` on a migrated v11 copy reports 116/116
   pending, completes 116/116 pages, marks every page `2.3.0`, produces 3,200
   evidence rows and preserves 330 comparisons.
2. **Major — legitimate dimension lines could be rejected as footprint edges.**
   The edge rule now requires the perpendicular strokes to stop at the candidate
   and be closed by an opposite side; extension lines that pass through the line
   do not make it an edge. Supported annotations increased from 2,528 to 2,622;
   ambiguous decreased from 217 to 123. A regression test covers the
   extension-line layout.
3. **Major — stage-A values disappeared when no line was found.** They are now
   persisted as `observed` rows (273), with null line/boundaries and an explicit
   reason.
4. **Major — embedded ratios were parsed as scales.** Scale labels now require a
   standalone `1:N` native span; `1:52 kN` is not a scale. A negative test
   covers this.
5. **Major — the inspector's PDF region used an empty frame.** The bridge now
   emits the page `page_rect`/`cropbox`/`mediabox`/rotation and the UI uses it.
6. **Minor — geometry provenance was null.** The geometry version is passed
   explicitly from indexing.
7. **Minor — S2 linkage ignored the printed value.** Linkage now requires the
   chain value/unit to agree.
8. **Minor — read errors looked like empty evidence.** Only a missing table
   yields an empty tuple; other schema errors surface.
9. **Minor — note-binding overwrite.** Updates resolve the current row and never
   overwrite an existing binding silently.
10. **Minor — changelog wording, missing report, and an Icelandic typo.** Fixed
    in this change.

A second independent adversarial re-review of these corrections returned
`NO BLOCKING DEFECT FOUND` within the DEV evidence scope. It confirmed the
schema, gate, no-comparison and preservation properties and identified only
non-blocking edge cases: non-crossing extension lines can be conservatively
refused; a footprint side with crossing construction lines is a synthetic
ambiguity not observed in this corpus; scale labels are intentionally limited to
a bare `1:N` span; and note-binding ties still resolve to the first valid note.
These are recorded in §12 rather than hidden. The reviewer did not certify
production readiness.

## 11. Verification performed

- `cd bim_review_engine; python -m pytest tests -q` — **1,760 passed, 6 skipped**
  in 554 s. Targeted dimension, migration, spatial, tagged-chain and
  interpretation tests pass (67 passed).
- `cd desktop; npm run typecheck` — pass.
- `cd desktop; npm run test:layout` — 75/75 pass.
- `cd desktop/src-tauri; cargo test` with the MinGW PATH — 143 unit tests + 3
  integration tests pass (1 ignored pre-existing helper).
- Packaging: `workspace_paths.tests.ps1`, `release_publish.tests.ps1`,
  `qualification.tests.ps1`, `toolchain.tests.ps1` — all scenarios pass.
- Disposable v11→v12 migration and 116-page re-index — schema 12, 3,200
  evidence rows, 8 chains / 148 candidates / 330 comparisons preserved (same
  keys/semantic content; per-page stores re-create chain/candidate timestamps;
  comparison rows byte-identical). A normal scheduler `index_run` (not a direct
  per-page loop) completed 116/116, marked every page `2.3.0`, and finished with
  0 pending / 0 failed.
- DEV bridge gate: `dimension-annotations` refuses without `--dev-inspection`
  and returns evidence with the frame when present.
- DEV qualification installer built from clean source commit
  `d3c7f28fc5950ffa8f3be57511a422ae89bc0cf5`:
  `Teikningayfirferd-Setup-0.5.3-qual-qual-phase18-20261018-x64.exe`,
  SHA-256 `96D3FE290E5F74FEF7D300286EC15DC30EF666BDD0A064EA639274E659085C0E`,
  engine SHA-256 `5CD18C5BB62A36748E6DB5C105FF89F7A1C021FEE30AF87F9891A216E09B490D`.
  The manifest records `source_dirty = false`, the correct DEV installation
  identity and PyMuPDF 1.27.2.3 / Shapely 2.2.0 / GEOS 3.14.1. The frozen
  `bim_bridge.exe` from that build successfully executed
  `dimension-annotations --dev-inspection` and returned the persisted evidence
  with the page frame.
- No installer was installed and no installed-GUI acceptance was performed in
  this run; that remains NOT VERIFIED. No production database, installed release
  data or provider was touched.

## 12. Remaining limitations

- No independent engineer-labelled reference set; precision/recall and
  representative accuracy cannot be claimed.
- Scale assignment is page-global. Forty-eight of 116 pages contain more than
  one scale token; a line is not yet proven to use the scale of its own view.
- Printed units are assumed to be millimetres for this layer; no general printed
  unit parser is implemented.
- Note binding is distance/view-proximity plus matching geometry, not a full
  view segmentation. It is deliberately type-level.
- `rectangle_at` requires a single stroke spanning each side; split/dashed sides
  and the 1 pt tolerance are not exhaustively characterised.
- Non-crossing extension lines that stop exactly at the candidate and are closed
  by an object edge can be conservatively refused as a possible footprint side
  (recall limitation). A footprint side with construction/grid lines crossing it
  is a known synthetic ambiguity; the current rule treats crossing extension
  lines as a dimension line.
- Scale labels must be a bare `1:N` native span. Prefixed or suffixed labels are
  rejected by design to avoid reading load notes as scales; this is a coverage
  limitation.
- Note-binding ties between equally close notes still resolve deterministically
  to the first valid note rather than surfacing a multi-note ambiguity.
- No new cross-drawing non-S2 comparison; type-versus-instance identity remains
  unresolved.
- The DEV inspector is a minimal evidence list, not a full review workflow; no
  reviewer annotations are stored.
- The planning cost is dominated by repeated envelope construction; the
  recommended bounded cache was not implemented in this milestone.
- No production/MAIN merge, tag or release is implied.

## 13. Recommended next milestone

Build a small, independently engineer-labelled non-S2 dimension-annotation
reference set (roughly 50–100 annotations spanning plan, section and detail
sheets, including rebar spacing, offsets, walls/slabs/beams and ambiguous
composites) and use it to measure precision/recall and to calibrate view-local
scale assignment. Do not expand AI dispatch or add more raw candidate detectors
before that reference set exists.
