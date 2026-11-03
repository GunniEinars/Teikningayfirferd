# CORE-Q12 / CORE-Q12R / CORE-Q12R2 — Cross-Page Grid-System Correspondence, Fail-Closed Identity Authority and Evidence Integrity

**Status:** CORE-Q12R2 is implemented in source, unreleased, **independently
reviewed (uncommitted review: APPROVE, no findings)** and recorded in the local
CORE-Q12 checkpoint. It corrects the eight WARNING findings of the second
independent CORE-Q12R adversarial review without expanding engineering
functionality. The two original identity/project BLOCKERs remain resolved as
independently confirmed and are not reopened. It remains a read-only
correspondence projection: no comparison, finding, subject identity, review
decision, schema, Results UI, PDF report, provider, OCR/VLM or installed data is
created or changed.

**Date:** 2026-11-03 (Q12R2); 2026-11-02 (CORE-Q12/Q12R history)

**Repository:** `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`

---

## 1. Repository baseline and preservation

| Fact | Value |
|---|---|
| Branch | `review/stage3-source-freeze-2026-10-23` |
| Starting HEAD (parent of the checkpoint) | `631148bacb709a8a250dfd6ff7db3101e7b8b185` (CORE-Q11 checkpoint) |
| CORE-Q11 checkpoint present | yes (`git cat-file -t` = `commit`) |
| Pre-existing uncommitted paths at the start of Q12R | 64 (observed) |
| Reset / clean / stash / checkout / push / tag / package / distribute | none (one scoped local checkpoint commit at final acceptance, §32) |
| Installed production data | not read, not written |
| Provider / network / OCR / VLM | none in this slice |

The pre-existing CORE-AI, Results, CORE-REPORTS, CORE-Q10, CORE-Q11 and CORE-Q12
evidence was preserved. `snapshots/core_q12/data/preservation-q12r.json` records
the branch, HEAD, checkpoint presence, the working-tree status and hashes of the
CORE-Q12R-touched paths. The original CORE-Q12 `preservation.json` is preserved
unchanged; it describes the earlier Q12 baseline, not this correction.

**Verdict:** PROVEN. No unrelated path was modified by this slice.

---

## 2. Root cause of the two blockers

### BLOCKER 1 — identity and field authority were not fail-closed

`_evaluate_system_pair` enforced only a weaker subset of the documented native
rule:

1. `text_evidence_origin` rejected exactly `"ocr"`; `"fused"` passed.
2. The project-origin check was a set over `("project_number", "project")` and
   required only that one member was native. The compared value comes only from
   `project_number`, so a fused/OCR project number passed whenever the unrelated
   native project *name* was present.
3. `drawing_number` field origin was never checked and
   `ocr_only_titleblock_identity` was never read.
4. `identity_ok` accepted `agreement="filename_only"`.

All four were reproduced through the production PDF extraction/indexing path
with controlled persisted identity contracts. They are real code-path defects;
whether a specific production drawing carries `fused` evidence is an empirical
question, but the gate is documented as native-only and must fail closed.

### BLOCKER 2 — a missing project number was treated as agreement

The project checks were guarded by `if project_values:`. An empty tuple therefore
skipped the relationship comparison, and `independent_support` still claimed
"project/discipline agreement". A page with a native project name, discipline and
drawing number but no `project_number` could confirm.

---

## 3. Minimal production correction

`bim_engine/grid_correspondence.py` (`GRID_CORRESPONDENCE_VERSION` 1.1.0):

- Added `_authority_problem`, which requires, for each page actually used:
  - `text_evidence_origin == "native"`;
  - `titleblock_evidence_origin == "native"`;
  - `ocr_only_titleblock_identity` false;
  - a positive printed/title-block agreement (`agree` or `titleblock_only`,
    never `filename_only`);
  - `identity_ok` and a present printed identifier;
  - `project_number`, `discipline` and `drawing_number` origins each exactly
    `native`. A native `project` *name* is not authority for the number.
- Explicit OCR/fused authority returns `INSUFFICIENT_EVIDENCE`; an absent or
  unknown field origin returns `CORRESPONDENCE_CANDIDATE_REQUIRES_REVIEW`.
- Added `_project_authority_problem`, which requires exactly one non-empty
  canonical project number per page. It uses the existing production
  `_project_evidence` rule and `norm_identifier`, so placeholders, names and
  unparseable values cannot become project authority.
- The relationship project is canonicalised with the same rule; a page project
  must equal it exactly. Missing, multiple or conflicting values cannot confirm.
- Multiple differing `drawing_identities` rows for one page now fail closed as
  an ambiguous identity instead of silently selecting the last row.
- `STATUS_INSUFFICIENT_SCOPE` is included in the unresolved-state set.
- Per-system output now carries `source_authority`, `target_authority`,
  per-page unresolved observations and page-wide flags, the applied
  expected-source check, project ambiguity/problem state, and
  `printed_drawing_identifiers_distinct`.
- `independent_support` now contains only the existing shared-section
  relationship and the two page-scoped native classifications. Project/
  discipline agreement, source identity, native printed identity, shared axis
  labels, matched spans and spacing agreement are listed separately as
  `consistency_gates`, not counted again as independent corroboration.
- Relationship loading is deterministically ordered by source, target and
  comparison id; the sanitised package is sorted by SHEET label, orientation,
  edge and family.

No comparator, subject-admission rule, schema, finding pipeline or production
admission path was changed.

---

## 4. Correspondence authority requirements

A page pair is `CORRESPONDENCE_CONFIRMED_BY_SUPPORTED_EVIDENCE` only when all of
the following hold:

1. both pages have at least one independently confirmed native grid system in
   the same display orientation, border and axis family;
2. the shared canonical axis labels form one contiguous interval of at least
   three labels (at least two independent spans);
3. every shared consecutive span is a primary `grid_axis_span_confirmed`
   observation on both pages, with agreeing printed values and the same declared
   scale;
4. the scale-normalised millimetre spacings agree within the existing CORE-Q10
   `GRID_SPAN_VALUE_TOLERANCE` (0.1 %);
5. the stored coordinate progression has the same direction on both pages;
6. neither page has a page-wide unresolved axis identity, an unresolved same-pair
   reading, a duplicate/ambiguous axis identity, or more than one confirmed axis
   family on the same border;
7. both source identities are current (`page_sha == file_sha`, the page uid is
   reproduced, extraction is complete), and each page has native printed
   identity, native project number and native discipline field authority as
   described in section 3;
8. the page carries exactly one usable project number, equal to the relationship
   project;
9. an existing `shared_section_reference_context` relationship independently
   joins the pair.

A matching measurement alone is never enough. A missing relationship, a weaker
mention-only or drawing-reference relationship, a different scale cohort, a
missing/unknown field origin, a missing project number or a non-matching rotation
frame is at most a candidate. A contradiction (fused/OCR authority, duplicate
label, competing family, reversed progression, value/spacing disagreement,
project mismatch or identity ambiguity) is ambiguous or insufficient as
appropriate.

### 4.1 Independent versus dependent evidence

| Category | Examples | Role |
|---|---|---|
| A. Native per-page observations | page-scoped grid classification, native grid lines, printed values | Independent per page; a cross-page match is evidence of agreement, not of one physical grid by itself |
| B. Independent page relationship | `shared_section_reference_context` joining sibling plan pages | Independent of the grid classifier; required for confirmation |
| C. Consistency prerequisites | project/discipline agreement, current source identity, native printed identity/field authority | Preconditions already embedded in the relationship construction; recorded separately, not counted again as corroboration |
| D. Derived from one classifier | axis labels, coordinates, spacings, matched spans, scale-normalised agreement | Derived observations; never counted as additional independent support |

The two page-identity hashes are page-scoped opaque tokens. They do **not**
establish distinct printed drawing identifiers; the package records a separate
`printed_drawing_identifiers_distinct` boolean for truthful presentation only,
and does not use it as proof.

---

## 5. Source freshness and provenance

Three different states are now distinguished:

| State | Meaning | Current package |
|---|---|---|
| Internal run consistency | `page_sha == file_sha`, page uid reproduces, extraction complete | true |
| Agreement with the preserved CORE-Q11 source set | all 44 run-file hashes equal the preserved Q11 fresh set | true (`source_set_agreement: true`, 0 missing, 0 unexpected) |
| Verification against current on-disk bytes | re-hash the original source root | **not established** |

The package was rebuilt with `--expected-source-set` using
`snapshots/core_q12/data/expected-source-set.json` (the preserved CORE-Q11 fresh
source hashes). The no-source-root environment cannot verify current on-disk
bytes; the package explicitly records
`current_on_disk_source_verified: false` and
`source_freshness_scope: preserved_source_set_agreement_not_on_disk`. It does not
claim more.

Source manifest digest: `286a464a0a366e710e2edd19ad644960` (matches CORE-Q11).
Source-hash set digest: `a3a842a37ec9922de1362a62fffe6ecc58f78c2461044d9505b868039d677671`.
Expected-source-set digest: `d2afd5f63bd592b21bfb2aea2c41be16d808965a5ab252f3a3dccae2f653f934`.

No source PDF, file name, drawing number, project number or project name is
stored in the package.

---

## 6. CORE-Q11 reconciliation

Every non-ambiguous CORE-Q11 axis pair must now be contained in the applicable
Q12 shared-axis interval. A family/border match alone is insufficient. The 28
page-wide `SHEET-016` ambiguous records may map only to a Q12 record that is
itself ambiguous because of the same page-wide unresolved axis identity.

The package verifier independently re-reads the preserved Q11
`relationship_candidates` and recomputes:

- the 391 candidate population;
- each record's readiness, printed value, orientation, edge and axis pair;
- interval containment for every non-ambiguous record;
- the page-wide ambiguity requirement for every ambiguous record;
- the readiness/classification counts from the records themselves, not from a
  copied producer summary.

Result: **391 / 391 mapped, 0 unmapped**, with 7 READY -> confirmed, 356
REQUIRES_MORE_SOURCE_EVIDENCE -> candidate, and 28 AMBIGUOUS -> ambiguous. These
are the same counts as CORE-Q12, now with containment enforced rather than
assumed. The seven READY records are per-axis-pair relationships; they map to two
page-pair systems.

---

## 7. Refreshed real-data classification

Fresh 44-sheet run (`snapshots/core_q12/data/regression-fresh.json`):

| Metric | Value |
|---|---:|
| Pages | 44 |
| Dimension annotations | 2,983 |
| Supported annotations | 1,602 |
| Native subject observations | 55 |
| Existing equal comparisons | 13 |
| Existing findings | 0 |
| Pages with at least one confirmed grid system | 19 |

CORE-Q12R projection:

| Classification | Systems | Page pairs |
|---|---:|---:|
| `CORRESPONDENCE_CONFIRMED_BY_SUPPORTED_EVIDENCE` | **2** | **2** |
| `CORRESPONDENCE_CANDIDATE_REQUIRES_REVIEW` | 101 | 95 |
| `AMBIGUOUS_OR_COMPETING_GRID_SYSTEM` | 18 | 18 |
| `INSUFFICIENT_EVIDENCE` | 56 | 56 |
| `UNSUPPORTED` | 0 | 0 |
| **Total** | **177** | **171** |

The two confirmed systems are SHEET-010 / SHEET-012 (A8-A12, 4 spans, 1:50) and
SHEET-011 / SHEET-013 (A12-A15, 3 spans, 1:50). They remain confirmed because
their recorded identity/field authority is native, agreement is `agree`, each
page has one canonical project number, and the expected source hashes match. This
is an observed outcome, not a special case: no sheet pair is hard-coded and no
count is preserved artificially. If stronger evidence requirements reduced the
confirmed count, the reduction is reported truthfully.

---

## 8. Adversarial tests and package verification

### 8.1 Tests

| Suite | Result |
|---|---|
| `tests/test_core_q12_grid_correspondence.py` | **40 passed** (39 production-PDF integration + 1 rule-membership check) |
| `tests/test_core_q12_reconciliation.py` | **11 passed** |
| `tests/test_core_q10_grid_axes.py` | **24 passed** |
| `snapshots/core_q11/tests` | **17 passed** |
| Neighbouring dimension/spatial/report/Q7/Q3A regressions | **85 passed** |
| Combined focused Q12 + Q10 | **75 passed** |

All reported suites had **0 failures and 0 skips**.

New adversarial coverage includes:

- fused text origin, fused/OCR project number with a native project name, OCR
  drawing number, `ocr_only_titleblock_identity`, filename-only agreement;
- missing project number, conflicting project numbers, equivalent-normalized
  project numbers, valid project numbers;
- missing identity row, competing identity rows;
- mention-only relationship, reversed/180-degree rotation, equal printed values
  with mismatched native spacing;
- same-family disjoint axis sequences, duplicate label on a different border;
- expected source SHA-256 match and mismatch;
- the relationship loader's comparison-payload, cross-drawing graph and
  transitive shared-section paths, including a pair with no direct comparison
  row;
- Q11 out-of-interval axis pair and ambiguous page without a resolved pair;
- verifier rejection of fused authority, missing project, unresolved
  observation, out-of-interval reconciliation, source-set mismatch and
  untruthful independent support.

The production-PDF tests use real PDFs and the production extraction/indexing/
classification/projection path; one additional test asserts the unresolved-state
rule directly. The relationship-loader tests seed the persisted comparison and
graph contracts that the production layer writes; they do not seed a
correspondence conclusion.

### 8.2 Package verifier

`snapshots/core_q12/tools/verify_correspondence_package.py` now checks:

- version, authority and counts;
- every confirmed system's source/target native authority, required field
  origins, project count, project ambiguity/problem, unresolved observations,
  page-wide flags, shared interval, spans, scale and tolerance;
- truthful `independent_support` versus `consistency_gates`;
- expected-source state;
- deterministic ordering and duplicate absence;
- independent Q11 reconciliation with interval containment;
- source manifest/hash/expected-set agreement, per-sheet source-prefix
  binding to CORE-Q11 and freshness scope;
- static read-only checks on the builder (`mode=ro`) and projection (no write
  SQL);
- confidentiality.

Result (CORE-Q12R): **0 failures over 2,258 checks**. CORE-Q12R2 supersedes this
with 0 failures over **2,361 checks** (see §13). This is a stronger check than
the previous 254-check version; it does not treat a producer-asserted zero-write
counter as proof.

### 8.3 Reproducibility

Two consecutive builds from the same isolated database produced byte-identical
outputs:

- package SHA-256 `11F184D2B298E91A1B9288645F6B8053A1ABE3E1F3C1FC872E48F17E7719E077`;
- summary SHA-256 `1BBCB85B73432610496D6AB68946674489911AE48E9B6B5F6CC441F609A0720E`.

CORE-Q11 verifier on the fresh run: `passed: true`, 0 failures. CORE-Q10
reproduction: 108 confirmed observations, 98 unique primary pairs, 9 inset, 10
ambiguous geometry, 8 ambiguous axis identity, 1 scale refusal.

---

## 9. Adversarial review dispositions

| Finding | Disposition | Evidence |
|---|---|---|
| BLOCKER 1 — identity/field authority not fail-closed | **FIXED** | `_authority_problem`; tests for fused/OCR/filename-only/missing origins |
| BLOCKER 2 — missing project number confirmed | **FIXED** | `_project_authority_problem`; missing/conflicting/equivalent tests |
| WARNING 1 — independence narrative overstated | **FIXED** | `independent_support` vs `consistency_gates`; no token claim; verifier checks |
| WARNING 2 — source freshness was run-internal only | **FIXED / DOCUMENTED** | expected-source-set applied; on-disk state explicitly false |
| WARNING 3 — reconciliation family-granular, verifier copied counts | **FIXED** | interval containment; verifier recomputes from Q11 records |
| WARNING 4 — no loader/authority negative tests | **FIXED** | loader tests, authority tests, reconciliation tests |
| SUGGESTION 1 — package dropped authority/unresolved evidence | **FIXED** | sanitised authority, unresolved and expected-source summaries |
| SUGGESTION 2 — non-deterministic ordering | **FIXED** | SQL `ORDER BY`, sorted systems/pairs; two builds identical |
| SUGGESTION 3 — project normalization inconsistent | **FIXED** | `_project_evidence` / `norm_identifier`; `77 031` == `77031` test |
| SUGGESTION 4 — inaccurate decision-order documentation | **FIXED** | this report and ARCHITECTURE describe the actual order |
| SUGGESTION 5 — `STATUS_INSUFFICIENT_SCOPE` omitted | **FIXED** | added to `_UNRESOLVED_STATUSES`; membership test |
| SUGGESTION 6 — multiple identity rows silently selected | **FIXED** | multiple differing rows are ambiguous; test |
| SUGGESTION 7 — snapshot mojibake | **FIXED / DOCUMENTED** | README rewritten; persisted discipline bytes remain evidence, not a presentation label |

No unresolved review suggestion is silently omitted.

---

## 10. Implementer-led adversarial re-check

This is not independent acceptance. A bounded re-check challenged the corrected
gate with the reproduced counterexamples and searched for new ones. No remaining
BLOCKER was found. Remaining findings:

**WARNING**
1. Current on-disk source bytes were not verified because the original source
   root is not available in this environment. The package says so explicitly.
2. The shared-section relationship is itself constructed only after
   project/discipline/source/identity checks. It is independent of the grid
   classifier, but it is not independent of those prerequisites. The package now
   records that distinction instead of presenting the prerequisites as separate
   corroboration.

**SUGGESTION**
3. The printed-identifier distinctness flag is presentation evidence, not proof;
   the correspondence does not require two different printed identifiers.
4. The seven READY Q11 per-axis-pair records still map to two Q12 page-pair
   systems; this cardinality difference is expected and documented.
5. The sanitised systems are oriented by the page-uid pair order, so a pair may
   appear as SHEET-013 -> SHEET-011. The relationship is orientation-neutral; the
   report names both sheets without asserting a direction.
6. `source_discipline` / `target_discipline` preserve the persisted engine bytes
   rather than normalising them; they are evidence, not a presentation label.
   CORE-Q12R2 adds one-way equality witnesses and a `discipline_problem` flag but
   does not rewrite the persisted string. The real 44-sheet value is UTF-8
   `BURÐARVIRKI` (codepoints `B U R U+00D0 A R V I R K I`); a PowerShell
   `Get-Content | ConvertFrom-Json` display can render `BURÃARVIRKI` through a
   console encoding mismatch, but that is not the stored JSON byte sequence.

Independent adversarial acceptance is still required before this correction is
treated as accepted.

---

## 11. Remaining limitations

1. **Not engineering sign-off.** Two confirmed correspondences are deterministic
   evidence, not a structural engineer's approval.
2. **No comparison admission.** No `visual_comparison`, `visual_finding`, subject
   identity or review decision is created.
3. **No on-disk freshness proof.** The run agrees with the preserved Q11 source
   set; current disk bytes were not re-hashed.
4. **Only two confirmed page-pair systems.** The remaining 52 same-scale
   candidates have no independent relationship evidence; 49 are scale-cohort
   candidates.
5. **SHEET-016 page-wide ambiguity blocks 18 pairs.**
6. **56 partial overlaps** share only one canonical axis label.
7. **No Results/PDF grid presentation.** A confirmed correspondence has no
   `grid_span_length` property label, `grid_axis_span` element type or grid-axis
   evidence projection.
8. **Not independently reviewed.** This correction is a self-review; the
   implementer-led re-check is not independent acceptance.
9. **Full-suite limitation.** The single-process full Python suite was not run;
   the known long-lived CPython native-access limitation remains. Focused
   production-PDF, Q10, Q11, Q12 and neighbouring suites passed.
10. **Build/installer untouched.** No installer, packaging, release, push, tag or
    installed-data operation was performed.
11. **Q11 authority boundary.** The preserved CORE-Q11 package is treated as the
    authoritative source. The verifier detects an inconsistent readiness/summary,
    but a fully coherent rewrite of a Q11 evidence record together with every
    summary copy cannot be distinguished without an independent source read.

---

## 12. One bounded next recommendation

**CORE-Q13 — read-only grid-axis evidence presentation readiness (not
authorized).** Define the read-only presentation contract for the confirmed
correspondences (a `grid_span_length` property label, a `grid_axis_span` element
type and a grid-axis evidence projection in Results/PDF), while still writing no
comparison, finding or review row. It must not add a comparison adapter or
activate engineering admission. Separately, resolve the SHEET-016 page-wide
ambiguity at the source before broader grid correspondence evaluation. Do not
begin CORE-Q13 or a comparison-admission slice automatically.

---

## Final verdict

The projection now fails closed on fused/OCR/filename-only identity, per-field
authority, missing or conflicting project numbers, multiple identity rows and
unresolved grid scope. It distinguishes independent evidence from consistency
prerequisites, records the exact source-freshness scope, and enforces Q11-to-Q12
axis-pair containment. The two previously confirmed systems remain confirmed
because their recorded native authority is intact; no count was special-cased.
The package is reproducible and its verifier independently recomputes the
reconciliation invariants.

**CORE-Q12R HISTORICAL VERDICT: IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW**

Caveat: this is a self-review and an implementer-led adversarial re-check, not
independent adversarial acceptance, human engineering sign-off, production
certification or authorization to create grid-span comparisons.

---

# CORE-Q12R2 — Final Evidence Integrity, Verifier Hardening and Conservative Correspondence Corrections (2026-11-03)

## 13. Scope, baseline and change-impact map

CORE-Q12R2 resolves the eight WARNING findings of the second independent
CORE-Q12R adversarial review. It does not reopen the two original identity/project
BLOCKERs, which were independently confirmed resolved. It adds no comparator,
comparison admission, finding, subject identity, Results/PDF development, schema
change, provider/OCR/VLM route, installer, release or installed-data access.

| Fact | Value |
|---|---|
| Branch | `review/stage3-source-freeze-2026-10-23` |
| Pre-slice HEAD | `631148bacb709a8a250dfd6ff7db3101e7b8b185` (CORE-Q11 checkpoint) |
| Checkpoint type | `commit` |
| Reset / clean / stash / checkout / push / tag / package / distribute | none (one scoped local checkpoint commit at final acceptance, §32) |
| Installed production data | not read, not written |
| Provider / network / OCR / VLM | none in this slice |

Change-impact map (only these production/test/tool paths were edited):

| Path | Change |
|---|---|
| `bim_review_engine/bim_engine/grid_correspondence.py` | `GRID_CORRESPONDENCE_VERSION` 1.2.0; shared-target admission; placeholder discipline/identifier rejection; equality witnesses; exact unresolved-scope semantics retained |
| `bim_review_engine/tests/_core_q12_fixture.py` | Real filename-only producer state; relationship identifiers; empty-discipline support |
| `bim_review_engine/tests/test_core_q12_grid_correspondence.py` | W3/W5/W6/W7 production-path cases and witness assertions |
| `bim_review_engine/tests/test_core_q12_reconciliation.py` | W1/W2/W3/W4/W8 strict verifier fixture and mutation matrix |
| `snapshots/core_q12/tools/build_correspondence_package.py` | Sanitised shared-target witnesses, discipline validity and equality witnesses |
| `snapshots/core_q12/tools/verify_correspondence_package.py` | Independent span-claim, Q11-readiness, shared-target, authority and equality verification |
| `snapshots/core_q12/tools/build_blocker_reproduction.py` | New reproducible generator for the blocker reproduction record |
| `snapshots/core_q12/tools/observe_sqlite_sidecars.py` | New truthful read-only sidecar observation |
| `snapshots/core_q12/tools/record_preservation_q12r2.py` | New Q12R2 baseline/hash recorder |
| `snapshots/core_q12/data/*`, `adversarial-checks.json` | Regenerated by deterministic tooling; no hand-edited counts |
| `CORE_Q12_CROSS_PAGE_GRID_CORRESPONDENCE_RESULT.md`, `snapshots/core_q12/README.md`, `ARCHITECTURE.md`, `CHANGELOG.md`, `TESTING.md`, `README.md` | Documented corrections |

The committed CORE-Q12 slice also includes one earlier test-support change:
`bim_review_engine/tests/_core_q10_fixture.py` gained an optional `mm_per_pt`
parameter and per-axis `label_x` support, both required by the CORE-Q12
production-PDF fixtures. It changes no production behavior and is recorded in the
Q12R2 preservation record.

Preservation is recorded in `snapshots/core_q12/data/preservation-q12r2.json`;
the earlier Q12/Q12R preservation records are preserved unchanged.

## 14. W1 — actual grid-span claims are verified

For every confirmed system the verifier now:

- requires a contiguous, canonical, ordered shared-axis interval of at least
  three labels;
- requires each matched span's `axis_pair` to be exactly the next consecutive
  pair in that interval, in order;
- requires the system labels to contain the shared interval and to be
  consequential and consistent with `family_key`;
- requires declared, source and target printed values to agree, with the same
  positive scale denominator;
- recomputes `source_grid_relative_error`, `target_grid_relative_error` and
  `spacing_relative_difference` from the stored spans and rejects a mismatch;
- checks the CORE-Q10 0.1 % tolerances and consistent coordinate progression;
- checks that each matched pair is present in the system's measured spans.

This rejects a changed axis pair, a fabricated 9999-mm value against unchanged
spans, a partial printed-value change, an unrelated label sequence and an altered
system family. The verifier reuses the production `canonical_axis_label` contract
and independently checks the necessary invariants; it does not copy the classifier.

## 15. W2 — Q11 readiness is recomputed from authority

The verifier now re-reads every one of the 391 authoritative CORE-Q11
`relationship_candidates` records and independently re-derives each readiness
decision from that record's own evidence (confirmed labels on both sides, printed
value vs native grid-line spans, page-wide ambiguity, exact same-pair unresolved
readings, shared-section context and validated inspection evidence). It requires:

- declared Q11 readiness == independently recomputed readiness for every record;
- each Q12 reconciliation record's `q11_readiness` == its Q11 source;
- reconciliation counts recomputed from the authoritative readiness values;
- equality across the authoritative records, the reconciliation records, the
  embedded package summary and the standalone summary JSON;
- separate equality with `snapshots/core_q11/readiness-summary.json`;
- mapped + unmapped = all candidates, no duplicate/missing/extra keys, and no
  contradictory unmapped count.

This rejects false reconciliation readiness, modified Q11 source readiness,
altered summary counts (embedded or standalone) and contradictory unmapped
counts. No expected readiness count is hardcoded.

## 16. W3/W4 — shared-target and authority evidence

The production projection now refuses confirmation when a shared-section
relationship has the correct basis label but:

- no shared target page set;
- no shared target identifier;
- a target set that includes either compared page.

The target count is derived from the actual target set, and the package records
one-way set witnesses for both the target pages and the target identifiers. The
verifier additionally requires:

- positive shared-target page and identifier counts and witnesses;
- printed identity present at both system and page level;
- page-level authority identical to system-level authority (origin, agreement,
  ambiguity, row count, source state, printed identity, project and discipline
  state, and every required field origin);
- exactly one usable project and discipline in the relationship;
- the exact documented independent-support role set
  (`relationship:shared_section_reference_context` plus the two page-scoped
  native classification roles). Any extra or substituted support role is rejected.

The actual two preserved confirmed pairs still have 2 shared target pages and 2
shared identifiers each, so they remain confirmed under the stricter rule.

## 17. W5 — placeholder discipline and printed identifiers

The existing conservative placeholder vocabulary and normalisation rules are
reused (`_PLACEHOLDER_COMPACT`, `_compact_token`, `norm_identifier`). A native
field origin no longer makes a meaningless value authoritative. `N/A`, `NA`,
`---`, `UNKNOWN`, `TBD`, an empty discipline, a non-alphanumeric discipline, a
placeholder printed identifier and an all-zero identifier are refused as
candidates. The sanitised package records `discipline_problem`,
`printed_identity_problem`, `discipline_valid` and the corresponding equality
witnesses; raw confidential project values remain excluded.

## 18. W6 — real filename-only producer state

The fixture now models the real persisted producer state:
`agreement="filename_only"`, `titleblock_evidence_origin="none"`,
`field_origins={}`, `ocr_only_titleblock_identity=False`. The production result
is conservatively **`CORRESPONDENCE_CANDIDATE_REQUIRES_REVIEW`** because the
title-block authority is unproven; it is not forced to `INSUFFICIENT_EVIDENCE`.
The contradictory synthetic state (`filename_only` plus a claimed native
title-block origin) remains as an explicit inconsistent-contract test and is
`INSUFFICIENT_EVIDENCE`. The blocker reproduction record, README and this report
now state both results correctly.

## 19. W7 — `insufficient_grid_system_scope` semantics

`STATUS_INSUFFICIENT_SCOPE` is emitted for a supported annotation when an
associated axis label has no native grid line. The producer retains the axis
labels and the annotation pair. A production-PDF reproduction adds an A7 label
with no line and an A7-A8 dimension beside a confirmed A8-A12 system:

- the A7-A8 reading is recorded as `insufficient_grid_system_scope`;
- `source_unresolved_page_wide` is false;
- the independent A8-A12 system remains confirmed.

Therefore the justified rule is **same-pair/interval blocking, not page-wide
blocking**. A page-wide flag is used only when an unresolved observation has no
resolved axis pair. The documentation now states this decision rule; it does not
invent a producer capability.

## 20. W8 — auditable equality evidence

Each system now retains deterministic one-way witnesses:

- project: source, target and relationship;
- discipline: source, target and relationship;
- drawing identity: source and target (with the recorded distinctness boolean).

The witness contract is versioned (`1.0.0`) and names the canonical normalisation
(`project:norm_identifier_v1`, `discipline:uppercase_whitespace_v1`,
`drawing_identity:norm_identifier_v1`). Equal project/discipline witnesses across
all three roles, and a drawing-identity distinctness boolean consistent with the
two witnesses, are required for a confirmed system. Mutating one witness,
substituting a relationship witness, or making the two drawing witnesses equal
while claiming distinctness is rejected.

The evidence levels are explicitly distinguished:

| Level | What it proves | Status for this package |
|---|---|---|
| Producer-validated | The production projection compared the values during the run | YES — the engine's `_evaluate_system_pair` gate |
| Package-invariant-validated | The retained witnesses are internally equal and consistent | YES — verifier checks every confirmed system |
| Independently source-recomputed | The verifier re-read the raw source values/bytes and re-hashed them | **NO** — raw confidential values are not retained and current on-disk source bytes were not read |
| Not verified | Anything outside the above | Current on-disk source freshness; raw-value equality itself |

The witnesses are not a producer-asserted boolean: they are deterministic
functions of canonicalised values and are compared by the verifier. They do not
expose raw project numbers or drawing identifiers and are not claimed to prove
raw equality without authoritative local source access.

## 21. Six review suggestions — explicit disposition

| # | Suggestion | Disposition | Evidence / reasoning |
|---|---|---|---|
| 1 | SQLite `-wal`/`-shm` sidecars during a read-only builder run | **DOCUMENTED** | `data/sqlite-sidecar-observation.json` records a DB-only WAL copy gaining a 0-byte `-wal` and a 32 KiB `-shm` on first `mode=ro` read; database bytes unchanged. `immutable=1` was deliberately not used because the source can change. |
| 2 | Missing reproducible generator for `q12r-blocker-reproduction.json` | **FIXED** | `tools/build_blocker_reproduction.py` regenerates all 14 production-path cases deterministically. |
| 3 | Canonical README as a phase map / Q12 coverage | **FIXED** | `README.md` now has a compact CORE-Q12R2 capability row; ARCHITECTURE/CHANGELOG/TESTING carry the authoritative detail. |
| 4 | Report count 64 vs preservation record count 65 | **DOCUMENTED** | 64 was the pre-slice status line count; the Q12R preservation record's 65 includes the newly created Q12 result document itself. The preservation record is excluded from its own entry count. Q12R2 records its own baseline separately. |
| 5 | Statements claiming more verifier coverage than implemented | **FIXED** | The report/README/TESTING now state the implemented coverage and the actual count (2,361 checks, 0 failures), including what the verifier does *not* independently prove. |
| 6 | Persisted discipline mojibake vs normalized presentation | **DOCUMENTED** | The stored 44-sheet discipline is UTF-8 `BURÐARVIRKI` (U+00D0), verified by codepoint. The earlier `BURÃARVIRKI` rendering was a PowerShell console-encoding display artifact, not the JSON bytes. No normalisation is applied because the value is used only for equality/witness evidence; a presentation label is not part of admission. |

## 22. Rebuilt evidence and before/after counts

The package was rebuilt with the versioned tooling from the same isolated
44-sheet database and the preserved CORE-Q11 evidence. No generated JSON was
hand-edited.

| Metric | Before (CORE-Q12R) | After (CORE-Q12R2) |
|---|---:|---:|
| Page pairs evaluated | 171 | 171 |
| Systems evaluated | 177 | 177 |
| `CORRESPONDENCE_CONFIRMED_BY_SUPPORTED_EVIDENCE` | 2 | **2** |
| `CORRESPONDENCE_CANDIDATE_REQUIRES_REVIEW` | 101 | **101** |
| `AMBIGUOUS_OR_COMPETING_GRID_SYSTEM` | 18 | **18** |
| `INSUFFICIENT_EVIDENCE` | 56 | **56** |
| `UNSUPPORTED` | 0 | 0 |
| CORE-Q11 relationships mapped | 391 / 391 | **391 / 391** |
| Q11 7 / 356 / 28 -> confirmed/candidate/ambiguous | 7 / 356 / 28 | **7 / 356 / 28** |
| Verifier checks (0 failures) | 2,258 | **2,361** |

The stricter evidence rules did not change any real classification: the two
confirmed pairs have genuine shared targets/identifiers, usable native
disciplines, distinct printed identities and native authority. The counts remain
comparison baselines, not special-cased outputs; no SHEET identifier is
special-cased.

## 23. Adversarial mutation matrix

Every previously demonstrated bypass now has a regression test starting from a
known valid artifact, mutating exactly one field or coherent group, running the
verifier and asserting a meaningful rejection; the unchanged artifact is checked
to pass in the same file/session.

| Mutation | Rejected by |
|---|---|
| Incorrect matched axis pair | `matched_axis_pairs_in_order` |
| Fabricated 9999-mm printed value (all three copies) | `source_grid_error_recomputed` (and tolerance checks) |
| Partial target printed-value change | `declared_value_equals_source_and_target` |
| Altered system labels | `system_labels_contain_shared_interval` |
| Altered system family key | `system_family_key_consistent` |
| False reconciliation readiness | `q11_reconciliation_records_match_source_readiness` |
| Modified Q11 source readiness | `q11_every_readiness_supported_by_record`, `q11_source_summary_counts_consistent` |
| Inconsistent standalone summary | `embedded_summary_equals_standalone`, `q11_reconciliation_counts_recomputed` |
| Inconsistent embedded summary | `embedded_summary_equals_standalone`, `q11_reconciliation_counts_recomputed` |
| Contradictory unmapped count | `q11_package_summary_unmapped_count` |
| Missing shared target | `shared_target_positive`, `shared_target_set_witness`, `shared_target_identifier_count_positive` |
| Contradictory printed identity (system) | `source_native_authority`, `source_page_authority_consistency` |
| Contradictory printed identity (page) | `source_page_authority_consistency` |
| Fused page origin with native system flag | `source_page_authority_consistency` |
| Placeholder discipline | `source_native_authority` |
| Forbidden independent support | `independent_support_allowed_categories` |
| Incorrect project equality witness | `project_equality_witness` |
| Incorrect discipline equality witness | `discipline_equality_witness` |
| Incorrect drawing-identity distinctness | `printed_identity_distinctness_truthful` |
| Missing equality-witness version | `equality_witness_version` |
| Divergent Q11 standalone summary | `q11_standalone_summary_counts_consistent` |

Production-path adversarial cases (real PDFs through extraction/index/detect/
projection, not verifier-only): empty shared-target set, empty shared identifiers,
target set including a compared page, placeholder discipline (`N/A`, `NA`, `---`,
`UNKNOWN`, `TBD`, empty), placeholder printed identifiers (`---`, `N/A`, `0000`),
real filename-only producer state (candidate), contradictory filename-only state
(insufficient), and the `insufficient_grid_system_scope` same-pair reproduction.

## 24. Q11 reconciliation proof

The verifier reports 0 failures over 2,361 checks. It independently recomputes
all 391 Q11 readiness values and all reconciliation totals from the authoritative
Q11 records. The package, embedded summary and standalone summary agree:
`7 READY -> 2 confirmed systems`, `356 REQUIRES_MORE -> 101 candidate systems`,
`28 AMBIGUOUS -> 18 ambiguous systems`, `0 unmapped`. Every non-ambiguous axis
pair is contained in the applicable Q12 shared interval. The 28 ambiguous records
still map only to the page-wide SHEET-016 ambiguity. No count is hardcoded in the
verifier.

## 25. Verifier trust boundary and evidence authority

The verifier is a separate process that re-reads the package, summary, Q11
records and Q11 inputs. Its trust boundary is:

- **Recomputed:** Q11 readiness decisions/totals, confirmed span pairs/order,
  printed-value equality, scale, grid/spacing errors, coordinate progression,
  family identity, Q11 interval containment, summary equality, page/sheet source
  prefixes and manifest hashes.
- **Shape-checked but not source-recomputed:** project/discipline equality
  witnesses, shared-target set witnesses and inspection-record validity. These are
  producer-generated deterministic evidence; the verifier checks internal
  consistency and mutation, not raw source equality.
- **Not claimed:** current on-disk source freshness and raw confidential value
  equality.

A producer-asserted zero-write counter is not proof; the write-isolation claim is
the builder's static read-only connection plus the static no-write-SQL check. A
producer-asserted equality boolean is not proof; the witnesses and authority
records are checked.

## 26. SQLite read-only sidecar observation

`data/sqlite-sidecar-observation.json` records the actual effect on a disposable
DB-only copy in WAL mode:

- initial: `bim_review.sqlite3` only;
- first `mode=ro` read: creates `bim_review.sqlite3-wal` (0 bytes) and
  `bim_review.sqlite3-shm` (32,768 bytes);
- second read: no size change; database file size unchanged.

`immutable=1` was not used. A read-only connection can still create/touch WAL
sidecars because SQLite must map the shared-memory index; the installed
`%LOCALAPPDATA%` root was never opened.

## 27. Repeat-build determinism

Two consecutive builds from the same isolated database produced byte-identical
files:

| Artifact | SHA-256 |
|---|---|
| `data/correspondence-package.json` | `2A76C190EECC98EE79E5DC985748699B07BDB93EA5BFE5B17D789D890E68000F` |
| `data/summary.json` | `80394ECFBE2E4AFDD08FD67CEE5B1944616B8AC8BF4E2154EEC92F6EBBC147D5` |
| `adversarial-checks.json` | `34155FC7C2609B2C3706C703A68016DF5FC99ABC68636860FE71D79E24B02C66` |
| `data/q12r-blocker-reproduction.json` | `9B7D39C2ECA68CFA8A334F37E0A045AC08D3736CD42FDE8AA9EE0314AAFF728D` |
| `data/sqlite-sidecar-observation.json` | `50086D528ACA5D368782463E4E656369AF139312AA8C466905E2D29929BA26BB` |

## 28. Regression results

| Suite | Result |
|---|---|
| `tests/test_core_q12_grid_correspondence.py` | **55 passed** |
| `tests/test_core_q12_reconciliation.py` | **33 passed** |
| `tests/test_core_q10_grid_axes.py` | **24 passed** |
| Combined focused Q12 + Q10 | **112 passed** |
| `snapshots/core_q11/tests` | **17 passed** |
| Neighbouring dimension/spatial/report/Q7/Q3A regressions | **81 passed** |
| Package verifier | **0 failures over 2,361 checks** |
| Repeat builds / blocker reproduction | byte-identical |

No environment-related skips occurred in these focused suites. The complete
single-process Python suite was not run; the known long-lived CPython native-access
limitation remains outside this slice. The installed/frozen GUI, installer and
native Save As were not exercised.

## 29. Canonical Markdown maintenance

- `CORE_Q12_CROSS_PAGE_GRID_CORRESPONDENCE_RESULT.md`: this Q12R2 record.
- `snapshots/core_q12/README.md`: file inventory, reproduction, authority,
  fail-closed behavior, trust boundary, sidecars and limitations.
- `AGENTS.md`: CORE-Q12 status/authority block (final Q12R2 state).
- `ARCHITECTURE.md`: confirmation rule, verifier trust boundary, insufficient-scope
  semantics and equality-witness boundary.
- `CHANGELOG.md`: Q12R2 correction summary.
- `TESTING.md`: Q12R2 commands, counts and evidence.
- `README.md`: canonical capability row (the canonical README functions as an
  entry-point/status map; it now carries Q12 coverage).

Statements about independent evidence, authority, fail-closed classification,
verifier coverage, run-internal vs preserved-source vs on-disk freshness, SQLite
read-only behavior, Results/PDF limitations and engineering sign-off/comparison
admission boundaries were reviewed and corrected.

## 30. Remaining limitations

1. **Not engineering sign-off.** Two confirmed correspondences are deterministic
   evidence, not structural-engineer approval.
2. **No comparison admission.** No `visual_comparison`, `visual_finding`, subject
   identity or review decision is created.
3. **No on-disk freshness proof.** The run agrees with the preserved Q11 source
   set; current disk bytes were not re-hashed.
4. **Raw-value equality is not independently source-recomputed.** The package has
   one-way witnesses and authority records, not raw project/discipline/drawing
   values.
5. **Only two confirmed page-pair systems.** The remaining evidence is candidate,
   ambiguous or insufficient for the documented reasons.
6. **SHEET-016 page-wide ambiguity blocks 18 pairs.**
7. **No Results/PDF grid presentation.** A confirmed correspondence still has no
   `grid_span_length` label, `grid_axis_span` element type or grid-axis evidence
   projection.
8. **Review status.** The independent uncommitted review returned APPROVE with no
   findings. That acceptance is for the bounded read-only slice only; it is not
   engineering sign-off, production certification or authorization to admit a
   comparison.
9. **Full-suite limitation.** The complete single-process Python suite was not run.
10. **Build/installer untouched.** No installer, packaging, release, push or tag
    was created; the only repository action is the scoped local checkpoint.
11. **Q11 authority boundary.** The preserved CORE-Q11 package is treated as the
    authoritative source. The verifier detects an inconsistent readiness/summary,
    but a fully coherent rewrite of a Q11 evidence record together with every
    summary copy cannot be distinguished without an independent source read.

## 31. Independent review scope and outcome

The review scope was the change-impact map in §13. The independent reviewer
specifically attempted to reproduce:

- the old verifier bypasses now in §23 (changed axis pair, 9999 value, altered
  labels, false/modified Q11 readiness, summary/count divergence, empty shared
  targets, contradictory printed identity, fused page origin with native system
  flag, forbidden support role, placeholder discipline, real filename-only state,
  incorrect equality witness);
- the production-path empty-shared-target and placeholder-discipline
  classifications;
- the same-pair `insufficient_grid_system_scope` decision.

The independent uncommitted review was performed on this scope and returned
APPROVE with no findings. The implementation test run alone did not authorize the
commit; the reviewed content and the final evidence reconciliation are recorded in
a scoped local checkpoint.

**CORE-Q12R2 IMPLEMENTATION GATES PASSED — INDEPENDENT REVIEW APPROVED — RECORDED IN A LOCAL CORE-Q12 CHECKPOINT**

## 32. Final evidence acceptance (2026-11-03)

- **Independent review:** APPROVE, no findings, on the uncommitted CORE-Q12R2
  implementation and evidence.
- **Evidence reconciliation:** the preserved package independently reproduces 44
  pages, 171 page pairs, 177 systems, 2 confirmed / 101 candidate / 18 ambiguous /
  56 insufficient / 0 unsupported; all 391 CORE-Q11 relationships map
  (7/356/28) with 0 unmapped.
- **Verifier:** 0 failures over 2,361 checks, byte-identical output to the
  committed evidence check file.
- **Deterministic rebuilds:** package, summary, blocker reproduction and SQLite
  sidecar observation are byte-identical to the recorded artifacts.
- **Scope:** no comparison, finding, subject identity, review decision, schema,
  Results UI, PDF report, provider, OCR/VLM, installer or installed-data change.
- **Preserved limitations:** current on-disk source bytes were still not
  re-hashed; raw-value equality and inspection-record validity are
  package-invariant checks, not independent source re-reads; the full
  single-process Python suite was not run; installed/frozen GUI and native Save As
  were not exercised.
- **Boundary:** a correspondence confirmation is not engineering sign-off and does
  not authorize a comparison. CORE-Q13 was not started.
