# CONSTRUCTION REVIEW-21 — V1/V2 EXECUTION AUDIT

Date: 2026-11-10
Baseline run: `run-20261110-020650-f47ac4a5` (the preserved CR20 isolated GUI
run, 44-sheet structural collection), engine index rule **2.9.17** as recorded by
CR20; the run was not re-completed for this audit except where stated.

Evidence file: `snapshots/construction_review_21/v1_v2_execution_audit.json`.

## 1. What the preserved CR20 run actually executed

The persisted database proves the run is a **V1** run:

| Probe | Exact value |
|---|---|
| `run_events` containing `analysis_mode` | **none** |
| `v2_*` tables | **none** |
| review contract `analysis_mode.mode` | `v1` |
| review contract `analysis_mode.recorded` | `false` |
| review contract `analysis_mode.v2` | `null` |
| V1 full visual pass | `not_started`; `provider_state=no_visual_pass` |
| provider responses | `0` |
| persisted comparisons | 18 (`13` `type_level`, `5` `cross_page_grid_system`) |
| comparison outcomes | 18 `equal_comparable`; 0 different |

Therefore the UI label **V2 `Á ekki við` is the absence of a V2 mode record**, not
a V2 planner verdict. `CONSTRUCTION_REVIEW_20_NATIVE_ACCEPTANCE.md` additionally
described the V2 stage as a transient failure. The two observations are
consistent: a V2 attempt that fails before `select_analysis_mode` leaves no mode
record, and the contract then reports V2 as `null`.

## 2. Reproduced failure mode (not inferred)

Running the production bridge V2 entry point on a disposable copy of the same
database with `BIM_V2_DEV=1` and **no** `BIM_V2_SYNTHETIC_ROOTS` returns:

```json
{"ok": false, "error_kind": "v2_dev_unauthorized_data_dir",
 "error": "no authorized synthetic data root is configured; set BIM_V2_SYNTHETIC_ROOTS to one or more disposable synthetic directories before running V2"}
```

The disposable copy afterwards has **no** `analysis_mode` event and **no** `v2_*`
table. This reproduces the exact post-state of the CR20 GUI run. The bridge
authorizes the data root **before** selecting the analysis mode. Whether the CR20
GUI process actually lacked `BIM_V2_SYNTHETIC_ROOTS` is not recorded in the
persisted run; that specific environment detail is **inferred, not proven**.

Correction of the record: CR20's statement that “the V2 planner found 0 eligible
V2 comparison tasks” is **not supported by the preserved run**. The planner did
not execute there. Section 4 reports what the planner does when it does run.

## 3. Finding-count reconciliation (Phase E)

| Source | Count |
|---|---|
| `findings` table | 3 (`R-D1`, `R-H1`, `R-I1`) |
| `visual_findings` table | 4 (`conflicting_project_identity`) |
| raw total | **7** |
| review state | 6 `unreviewed`, 1 `accepted` (R-I1) |
| `counts.distinct_issue_groups` | **7** |
| `counts.finding_occurrences` | **7** |
| `counts.current` / `stale` | 7 / 0 |

The earlier “six” figure is not a distinct-issue-group count. The CR20 native
acceptance itself records **“7 findings, 6 needing review, 1 reviewed and
accepted”**. The six is the **unreviewed** count. The current
`FINDING_ISSUE_GROUPING_VERSION` 1.0.0 produces 7 distinct issues: the 4
project-identity visual findings each carry a unique finding identity and are not
collapsed, and the 3 rule findings have distinct keys. No historical row was
rewritten.

The former “2 983 annotations” reference figure is also superseded by the actual
current generation. Both preserved CR20 runs (CLI and GUI) contain **3 040**
dimension annotations with an identical distribution:

```
supported 1450 · ambiguous 1153 · observed 274 · refused 159 · partial 4
```

The 2 983 figure is an older reference-run total, not the CR20 run. The scale-cue
correction does not change this distribution (section 6).

## 4. What V2 applicability requires (read-only planner)

`plan_specialist_work` was run read-only on the preserved run with the current
source. Exact result:

| Metric | Value |
|---|---|
| drawings / dimensions | 44 / 3 357 |
| comparable dimensions | 123 |
| resolved page pairs in the graph | 131 |
| routing decisions | 88 (all selected) |
| requirements | **88 page-scope**, **0 relationship-scope** |
| requirements by skill | 44 `dimension_consistency`, 44 `evidence_finding_validation` |
| contexts with comparison subjects | **6** |
| comparison subject slots | **6** |
| subject identities | `GRIDA-C/B/D`, `GRIDB-A/B`, `GRID5-5` × `SPAN_LENGTH` (H/V) |
| questions | 93 (50 reference resolution, 43 dimensions not comparable) |

V2 `dimension_consistency` is a relationship-scope skill with
`requires_shared_subject=True`. A pair is planned only when both pages have
selected the skill **and share a value-independent
`(element_identifier, property, direction)` subject**. The six subject slots are
page-scoped grid-axis spans produced by the V2 drawing-model extractor; no
resolved pair shares one. Hence **0 relationship requirements** and no V2
comparison task.

This is not a planner defect in the sense of a crash, and it is not caused by an
empty evidence store: the V1 native comparison on the same run admits its 18
comparisons through a **different** persisted evidence path
(`general_annotation_dimensions` + `shared_section_reference_context` sibling
pairs + `grid_subject_comparison`). The V2 drawing model does not project those
two evidence families into its `dimensions`, and the V2 router's resolved pair
set does not include the shared-section sibling pairs.

Classification: **existing but incompletely integrated**. A repair would touch
the V2 drawing model, router pair set, orchestrator shared-analysis input and
possibly the V2 evidence policy. That is a broader change than this slice's
authorization, and the V2 evidence policy explicitly withholds
`native_tagged_dimension_chain` corroboration. It was therefore **not implemented
in CR21**. It is recorded as the next bounded candidate (see
`CONSTRUCTION_REVIEW_21_ACCEPTANCE.md`, next improvement).

## 5. V1 `heild` flag/consent boundary

`jobs.rs` forwards `--native-dimension-comparison` on a non-V2 detect step
(lines 604–621). `cargo test` (this slice) re-ran the existing
`heild_detect_requests_native_dimension_comparison_in_v1` and
`offline_full_review_flags_are_forwarded_to_every_pipeline_step` tests: **179
passed, 1 ignored**, plus 3 integration tests. The live V1 cloud/AI `heild` path
was **not** run, and no provider was contacted. Flag forwarding is
unit-verified; a live V1 cloud run remains **NOT VERIFIED** by design.

## 6. Effect of the CR21 correction on this run

The 44-sheet run was re-indexed on a disposable copy under
`INDEX_RULE_VERSION 2.9.18`:

| Metric | 2.9.17 (preserved) | 2.9.18 (re-indexed copy) |
|---|---|---|
| annotations | 3 040 | 3 040 |
| status distribution | 1450/1153/274/159/4 | 1450/1153/274/159/4 |
| views | 293 | 293 |
| view scale status | 291 explicit / 1 ambiguous / 1 unresolved | 291 explicit / 1 ambiguous / 1 unresolved |
| V1 comparisons | 18 | 18 |
| `equal_comparable` | 18 | 18 |

The metric path is unchanged. The correction is additive only for a sheet whose
scale label carries an explicit cue prefix.

The re-index created a new comparison visual run. The first post-re-index
detect left the 5 deduplicated grid comparisons in the superseded run and the
contract reported 13 current / 5 stale. The generation-scoped persistence
correction (section 1 of the implementation record) makes a re-admitted V1
claim current under the new run and selects the **newest** matching dedupe row.
On a fresh copy the first pass after re-index inserts 18 and the contract
reports **18 current / 0 stale / 10 distinct claims**; a repeat in the same run
inserts 0, deduplicates 18 and leaves the contract at 18 current / 0 stale /
10 claims.

## 7. Results distinction

Results and the contract distinguish:

- V1 execution (`Lokið`) from V2 execution (`v2=null` → `Á ekki við`);
- comparisons stored (18, all equal) from findings (7, all advisory inquiries);
- `engineering_rules` completion (the available rules ran) from engineering
  coverage (partial, with 10 limitations).

What the product does **not** do is record “a V2 pass was requested and refused”.
That is the observed truth gap, and it is why CR20 could describe a transient V2
failure and a final `Á ekki við` without the contract showing a refusal. The
slice records this rather than silently presenting it as applicability.
