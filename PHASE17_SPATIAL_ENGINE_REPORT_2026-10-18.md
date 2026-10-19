# Phase 17 — PyMuPDF + Shapely spatial dimension engine (DEV)

Date: 2026-10-18
Branch: `feat/element-bound-column-dimensions`
Starting commit: `24b1c99ec2aba9f0b57f13d351ed287012d6b8c4` (accepted S2 candidate)
Production: `0.6.16`, untouched. No MAIN deployment.
Scope: local DEV only; the authentic SLN21 structural PDFs were used under the
operator's explicit authorization. No live model/provider dispatch occurred.

## 1. Source, branch isolation and acceptance state

- Clean tree at the accepted candidate before work.
- Final source commits on the DEV feature branch:
  - `737fac9` — spatial engine, schema v11, candidate audit, packaging, docs.
  - `45ada30` — forward Shapely/GEOS diagnostics through the Rust shell.
  - the report commit that adds this file.
- Working data for every acceptance run was a fresh disposable directory under
  `%TEMP%\kilo`. The installed production data root
  (`%LOCALAPPDATA%\Teikningayfirferd`) was only opened read-only for comparison
  of the accepted baseline. No production/historical project was migrated,
  resumed, reconciled or rewritten.
- Schema v11 was created only on disposable DEV databases. The production
  database remains at its original schema/version.

## 2. PyMuPDF extraction audit

Installed: PyMuPDF **1.27.2.3**, Python 3.12.10.

- `Page.get_cdrawings()` and `Page.get_drawings()` produced the same path/item
  content on the real corpus. `get_cdrawings()` is the raw-dict representation
  and avoids Python point wrappers.
- Across all 116 pages, raw vector extraction took **16.4 s** with
  `get_cdrawings()` versus **40.0 s** with `get_drawings()` (2.44×).
- Real pages are dense: the audit observed ~782,831 paths and ~1.7 M items across
  the collection; individual dense sheets carry tens of thousands of items.
- Available line styles are meaningful: solid, dashed patterns such as
  `[5.669 5.669] 0`, and zero-width `hair`. No PDF layers were present
  (`layer` empty on every sampled path), so layer-based selection is not a
  viable discriminator in this set.
- The persisted subset is bounded and deterministic: dashed strokes, short
  diagonal extension ticks, non-zero solid axis-aligned dimension/extension
  lines, short/medium solid callout leaders, and small curves, each with
  `path`/`item`/`seqno`/`style`/`width` provenance. Zero-width `hair` strokes are
  never footprint edges; curves are never straight footprint edges or leaders.
- Rotated pages do not bind vector geometry (unchanged conservative rule).
  Page coordinates are verbatim PDF points; no crop/scale transform is inferred.

## 3. Shapely/GEOS decision

Chosen: **Shapely 2.2.0** with **GEOS 3.14.1**, NumPy 2.5.2, Python 3.12.10.

- Official PyPI metadata: Shapely 2.2.0 requires Python ≥3.11 and NumPy ≥1.26;
  Windows `cp312`/`win_amd64` wheels are published with GEOS bundled. The project
  runtime is compatible without a Python upgrade.
- The frozen DEV engine reports `spatial_engine_importable: true`,
  `shapely_version: 2.2.0/GEOS-3.14.1`, and the bundle contains the GEOS DLLs and
  the third-party notices file.
- Licensing: Shapely is BSD-3-Clause; GEOS is LGPL-2.1-or-later. The obligations
  are recorded in `THIRD_PARTY_NOTICES.md`. The pre-existing PyMuPDF
  AGPL-3.0/commercial question is explicitly noted there and is not introduced
  by this change.

## 4. Performance measurements

Tool: `bim_review_engine/tools/benchmark_spatial_engine.py`, seven dense real
sheets, median of repeated measurements.

| Measurement | Previous | Spatial engine | Result |
|---|---:|---:|---|
| Rectangle search (7 dense sheets) | 2,508.9 ms | **83.3 ms** | **30.1× faster** |
| Raw vector extraction (116 pages) | 40.0 s (`get_drawings`) | **16.4 s** (`get_cdrawings`) | **2.44× faster** |
| Old physical rectangles preserved | — | all within 2 pt | candidate completeness retained |

Full disposable 116-PDF run (fresh database):

| Stage | Time |
|---|---:|
| Extraction | 57.7 s |
| Indexing (includes spatial detection + candidate audit) | 29.6 s |
| Planning | 121.2 s |
| Execution | 111.9 s |
| Persistence | 0.30 s |
| Peak traced Python memory | 133 MB |

The spatial layer is not the end-to-end bottleneck; planning/execution dominate.
Five additional dashed rectangle variants were found by the indexed search on
dense sheets; none was admitted without the full mark/leader/dual-axis/printed
note evidence chain.

## 5. Real 116-PDF geometry findings

- **8 chain rows = 4 occurrences × 2 subjects** (`cross_section_width`,
  `cross_section_depth`), all `S2 = 500 mm`, all validated:
  - A41: 2 occurrences (two vertically separated column footprints),
  - A43: 1 occurrence,
  - B41: 1 occurrence.
- **148 candidate records**:
  - 4 admitted,
  - 5 `ambiguous_footprint` (nested/multiple local footprints, including the real
    A41 `S3` composite),
  - 41 `footprint_without_dual_axis_chain`,
  - 38 `footprint_without_leader`,
  - 60 `mark_without_footprint`.
- The previously unresolved dimension pages remain largely unresolved for a
  concrete reason: a closed footprint or an explicit mark is present, but the
  printed chain on one or both axes is not supported by real extension evidence,
  or no separate leader establishes the element identity. These are preserved as
  intermediate evidence, not comparisons.
- The A41 `S3` candidate is instructive: a leader enters a composite/nested
  footprint. The engine records `ambiguous_footprint` and admits nothing; the
  nearest footprint is not taken as identity.

## 6. S2 baseline preservation

- Final 116-PDF disposable run: **330** `comparable_equal` comparisons.
- **324** non-S2 comparisons reproduced with an **identical semantic multiset**
  to the accepted production baseline (element identifier, property, direction,
  outcome, source/target page UIDs, raw/normalized values).
- **6** S2 comparisons added: width/depth across the three S2 plan pairs.
- The accepted production baseline remains **324**; no production row was
  changed. The 6 additions are the accepted S2 family.

## 7. Newly discovered authentic dimension associations

- The generalized engine discovers non-symmetric printed chains, solid
  footprints, solid/dashed leaders, and arbitrary-length chains in the real set.
- No **new admissible element/property subject** was found. The only additional
  real candidate that passed the graphical discovery stage (A41 `S3`,
  outer 2000 × 1000 solid footprint with a nested dashed 1000 × 300 footprint)
  was refused as ambiguous.
- S1/S4/S5/S6 column marks were discovered with footprints and/or leaders, but
  lacked a supported chain on both axes and remain intermediate candidates.

## 8. New legitimate element/property bindings

None beyond the accepted four `S2` occurrences. The engine does not convert a
geometric observation into an engineering comparison without the complete
admission chain.

## 9. Admitted, refused and ambiguous comparisons

- Admitted: 4 S2 occurrences (8 property readings) → 6 cross-drawing
  comparisons.
- Refused: 79 mark/footprint attempts with a recorded stage (`41` no dual-axis
  chain, `38` no separate leader).
- Observed only: 60 marks without a footprint.
- Ambiguous: 5 nested/multiple-footprint candidates, including A41 `S3`.
- No new AI comparison was admitted. All six new comparisons are native
  (`native_tagged_dimension_chain`), with zero provider requests.

## 10. False-positive / false-negative controls and limitations

Controls:
- Identity requires an explicit body mark, a **separate** leader (never a
  footprint edge or a stroke collinear with any local edge), a closed non-hairline
  footprint, a printed segment on both axes with extension ticks/endpoints at
  both boundaries, a printed mm declaration, and a printed column-class note.
- Nested/overlapping footprints are refused; one printed segment cannot
  dimension two footprints (`ambiguous_shared_chain`); a mark outside the printed
  note range (for example `S12` against `S1 til S11`) is quarantined.
- Same-page differing readings are preserved but quarantined.
- Legacy v1 geometry (dashed/ticks only) remains readable as an explicit subset,
  so pre-existing S2 chains are reproducible; solid-footprint generalization
  requires re-extraction.

Limitations:
- The candidate audit (`dimension_candidates`) is engine-level; the installed
  results UI displays comparisons and findings, not the full refusal catalogue.
- The 70 previously unresolved dimension pages still have no defensible
  element/property binding; the chain/leader/footprint evidence is recorded.
- Only type-level identity is asserted for `S2`; the engine does not claim that
  two physical instances are the same object.
- The `deepseek-flash` display version constant reads
  `DeepSeek-V4.1-Flash`; the official API identifier and served model are
  independently verified below.

## 11. DEV installed-GUI acceptance

- Two qualification builds were produced; the first
  (`sln21-spatial-20261018`) was superseded because the Rust diagnostics layer
  dropped the new Shapely fields. The accepted final DEV build is
  `sln21-spatial-20261018b`. Its build manifest records source commit
  `45ada30baa3f8962bbc3945692c8e4281f84e523`, `source_dirty: false`,
  `built_at_utc: 2026-10-18T18:19:16Z`; the later report commit is
  documentation-only and does not change the built payload.
- Installer:
  `dist/qualification/sln21-spatial-20261018b/Teikningayfirferd-Setup-0.5.3-qual-sln21-spatial-20261018b-x64.exe`
  SHA-256 `B993B76B871B9B073ACDB5C21D99D16275A51AAB1BE02D12A6001E6B858130A6`.
  Engine payload SHA-256
  `C64593A14CE314DA4D9CA3B0CB71DB069A3287206E6CAC2ABCD21EC4608C4015`.
- Installed side-by-side as `Teikningayfirferð DEV` and launched with a fresh
  disposable app/engine root. The installed bridge reported
  `shapely_version: 2.2.0/GEOS-3.14.1`.
- The installed GUI status bar showed
  `PyMuPDF 1.27.2.3 · Shapely 2.2.0/GEOS-3.14.1`.
- A disposable 3-sheet project (A41/A43/B41) showed **6 of 6** S2 comparisons:
  width and depth, raw/normalized `500 (500 mm)`, source/target drawings and
  page coordinates, `native_tagged_dimension_chain`, footprint/dimension-line
  evidence, `element_class=printed_column_note`, and
  `COLUMN TYPE S2` with explicit "type-level identity only".
- The full 116-PDF disposable project showed **330 of 330** comparisons,
  including the native `Botnplötur að neðan / concrete_cover` 40 mm and
  `Botnplötur að ofan / concrete_cover` 30 mm records. No regression in finding
  evidence navigation or native comparison display was observed.
- No production or historical project was migrated, resumed or modified.

## 12. DeepSeek 1017 integration compatibility

Official DeepSeek API documentation (verified 2026-10-18) states:

- the API model name is `deepseek-flash`;
- it is served by **DeepSeek-V4.1-Flash-1017**;
- legacy `deepseek-v4-flash` / `deepseek-v4-flash-vision-exp` names are accepted
  and route to the same model;
- the calling method is unchanged; the model supports vision.

The adapter already uses the working model ID `deepseek-flash` and does not use
an unverified version-specific ID. No live request was made. The next bounded
model task should use historical observations/offline fixtures and add
interpretive evidence only: candidate element identities, verified native
values, localized regions, geometric association candidates, related context,
structured output, and independent admission/refusal rules. It must never
override native geometry or certify a structural comparison.

## 13. Independent adversarial review

A separate adversarial review pass was run against `24b1c99` and the working
change. It found and the implementation fixed:

1. Old-v1 geometry could not be read after the extractor bump → legacy geometry
   is now accepted as an explicit subset, with a validation note; the S2 family
   remains reproducible without rewriting historical rows.
2. A stroke that was an edge/collinear with a *different* local footprint could
   be treated as a leader → all local footprint edges are excluded.
3. One printed segment could be claimed by two footprints → the shared claim is
   refused (`ambiguous_shared_chain`).
4. Curve chords were accepted as footprint edges/leaders/ticks → curves are
   excluded from those operations.
5. Nesting/overlap was checked only among leader-targeted footprints → all local
   footprints are checked.
6. Additional hardening: printed-note range enforcement, deterministic STRtree
   ordering, per-page candidate idempotence, and a production-path real-source
   comparison test.

Confirmed defects were corrected; the full suite and the real-source run were
re-executed afterward. This is an independent review pass, not a claim of
independent certification by the implementer.

## 14. Concrete engineering usefulness achieved

- The S2 dimensional comparison is now visible in the installed DEV GUI with
  full provenance: source/target PDFs, raw and normalized values, footprint,
  dimension line, leader, scale, matching basis and type-level semantics.
- The engine now discovers solid/dashed footprints and arbitrary printed chains
  instead of only the original symmetric dashed pattern, and refuses ambiguous
  composite geometry instead of guessing.
- The O(n²) rectangle search is replaced by an indexed search that is 30× faster
  on dense sheets, while preserving every old physical rectangle within 2 pt.
- 324 existing native comparisons remain reproducible; the increase to 330 is
  exactly the accepted S2 family.
- Every refusal is inspectable in `dimension_candidates`, so missing identity or
  missing chain evidence is a recorded engineering observation rather than a
  silent miss.

## 15. Exact next high-value development opportunity

Expose the candidate audit at the evidence level in the results UI: for the 41
footprints without a dual-axis chain and the 38 without a separate leader, show
the mark, footprint, nearby printed values and the exact missing gate, with a
"request clarification / mark as detail" action. This turns the largest remaining
unresolved set into actionable engineering questions without admitting a
comparison. The second opportunity is a labelled non-S2 dimension-chain subset
from the 70 unresolved pages to measure text-to-line association recall against
the strict gates.

## Final outcome

**SPATIAL ENGINE VERIFIED — NO ADDITIONAL ADMISSIBLE ENGINEERING COMPARISONS YET**

The engine is verified on the real 116-PDF corpus and in the installed DEV GUI;
the S2 family and all 324 native comparisons are preserved. No additional
authentic element/property subject can yet be admitted without weakening
identity or evidence. The refusal reasons and the candidate audit are the
foundation for the next real comparison.
