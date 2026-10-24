# PHASE42 — Stage 4B-2R cross-producer evidence integrity and conservative admission

Date: 2026-10-24
Status: **STAGE 4B-2R REMEDIATION PASSED — READY FOR INDEPENDENT REVIEW**
Implementation commit: `e7d7d79`
Documentation successor commit: this documentation commit (SHA in git history)
Feature: Stage 4B-2/2R experimental V1 type-level dimension comparison
Default: **OFF** (`Config.native_dimension_comparison_enabled = False`)

This is the implementer's evidence record, not an independent review or
certification. The separate adversarial review of Stage 4B-2 remains historical
evidence and is not rewritten.

## 1. Baseline, authorization and recovery

- Authoritative repository:
  `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
- Starting HEAD: `c894b2ba78dd336b3ee11a668cba11666f4766e3` (reviewed
  documentation successor), branch `review/stage3-source-freeze-2026-10-23`.
- Starting worktree: clean; 637 tracked files; no untracked source or
  documentation.
- Reviewed implementation: `e4a122dfb9af4b8d79777ac9bdbee969d0913cd9`.
- Recovery checkpoint (created before any edit):
  `C:\Users\goe\Build\recovery\teikningayfirferd-pre-stage4b2r-2026-10-24T073500Z`
  - `repo-head.bundle` (all refs), SHA-256
    `68A95780C22ADF2B8A2D29950C3356400C5ED76FD95FA639950D0188F8B24D64`
  - `working-tree-source.zip` (637 tracked files), SHA-256
    `7156557E5B313E7F7DCD62C221F26ADB88ECA9F014C5688E7C197FABFA66EC49`
  - `MANIFEST.sha256` (637 entries) and `CHECKPOINT.txt`.
  - The bundle verified as complete; the archive was extracted and hashed to
    produce the manifest, then removed.
- Authorized scope: only the bounded D1-D6 remediation within the existing
  architecture. The owner authorized one implementation commit and one
  documentation successor commit, with no push, merge, installer, release or
  deployment.

## 2. Files and contracts changed

Implementation:

- `bim_review_engine/bim_engine/finding_provenance.py` (new) — producer
  classification, claim digest, provenance-variant merge/projection, summaries.
- `bim_review_engine/bim_engine/visual_store.py` —
  transactional first-write/refresh provenance merge, review invalidation audit,
  deterministic canonical row fields.
- `bim_review_engine/bim_engine/native_dimension_comparison.py` — conservative
  revision/project validation, index-rule-version gate, subject-anchor bound,
  preserved subject observations, provenance/evidence fields.
- `bim_review_engine/bim_engine/specialist_planning.py` — V2 deterministic
  producer marker and type-level scope for `COLUMN TYPE` candidates.
- `bim_review_engine/bim_engine/v2_finding_materialization.py` — producer marker,
  evidence class derived from the dimension skill's admission authority, truthful
  mechanical title/uncertainty for deterministic native candidates.
- `bim_review_engine/bim_engine/detection.py` — `DetectionOutcome.to_dict()`
  carries the real native comparison status.
- `bim_review_engine/bim_engine/review_contract.py` — per-finding producer/
  provenance, deterministic comparison grouping, V2 deterministic origin,
  native coverage/refusal projection, additive `analysis_coverage`.
- `bim_review_engine/bim_engine/report_pdf.py` — deterministic comparison labels,
  refusal/subject-anchor/coverage reporting.
- `desktop/bridge/bim_bridge.py` — status transported by `detect`, removed from
  `index`.

Tests:

- `bim_review_engine/tests/test_stage4b2r_remediation.py` (new, 27 tests).
- `bim_review_engine/tests/test_bridge_commands.py` — real subprocess contract.
- `bim_review_engine/tests/test_stage4b_p1_provenance.py` — contract version
  expectation 1.10.0.

No schema migration was added. No new comparator, graph, finding store, OCR or
provider path was added. No production database or installed state was touched.

## 3. D1 — cross-producer finding integrity

### 3.1 Reproduction on the reviewed implementation

The pre-fix code was extracted from `e4a122d` into a disposable temporary
directory and driven through the production fixture/detection/V2 paths. Observed
persisted/finding-projection data:

**V1 first, then V2 materialization**

| Step | scope | evidence_class | contract origin | provider visual count |
|---|---|---|---|---|
| After V1 | `type_level` | `None` | `native_dimension_comparison` | 0 |
| After V2 | `None` | `unvalidated` | `visual_discovery` | **2** |

**V2 first, then V1**

| Step | scope | evidence_class | contract origin | provider visual count |
|---|---|---|---|---|
| After V2 | `None` | `unvalidated` | `visual_discovery` | 2 |
| After V1 | `type_level` | `None` | `native_dimension_comparison` | 0 |

This confirms that the last writer determined the meaning, the native type-level
scope and evidence class were lost, and a deterministic V2 comparison was counted
as provider/visual work.

### 3.2 Correction

- `visual_findings` still keeps one logical row per `(run_id, fingerprint)`.
- Every producer's full comparison payload and provider/model/prompt/skill
  attribution is preserved under `comparison_json.provenance_variants`:
  `v1_native`, `v2_deterministic`, or `visual_discovery`.
- The canonical projection is ranked by evidence authority, evidence class,
  deterministic acquisition, anchor completeness, scope presence and
  scope-explicit display text. Only after those tie is direct persisted native
  acquisition preferred over a re-projection of the same evidence. There is no
  blanket producer precedence: weaker native evidence loses on the earlier ranks.
- A review survives a producer switch when the claim digest (subject, values,
  anchors' engineering fields, category/severity/confidence, target identifiers)
  is unchanged. A materially changed claim resets the current review state,
  bumps `review_revision`, and appends a `machine_claim_changed` event to the
  append-only `review_events` log. Historical decisions remain readable.
- Refresh runs in one transaction. A serialization failure leaves the existing
  row, variants and review unchanged.

### 3.3 Verified final behavior (both orders)

Final persisted/projection state is identical for V1→V2 and V2→V1:

```
projection_producer = v1_native
scope               = type_level
evidence_class      = verified
provider            = deterministic
provenance_variants = [v1_native, v2_deterministic]
contract origins    = [native_dimension_comparison, native_dimension_comparison]
provider_visual     = 0
```

The two producers' durable comparison records are retained; one logical
comparison per `comparison_key` is shown with both `provenance_kinds` (when the
V2 comparison was persisted). Repeated V1 and repeated V2 refreshes are
idempotent and keep both variants and the human review.

Regression coverage includes: V1→V2 comparison persistence, V1→V2 finding
materialization, V2→V1, repeated V1, repeated V2, accepted then materially
changed evidence, rejected then a new producer, failed-refresh rollback, stale
source after review, and distinct subjects that must not collide. Tests query
the real `visual_findings.comparison_json`, `review_events`, review contract and
report data.

## 4. D2 — conservative revision/project placeholders

Implemented a field-aware validation contract:

- Punctuation-only and known placeholders (`N/A`, mixed case, `NA`, `NIL`,
  `NONE`, `TBD`, `?`, `-`, `—`, …) are refused as `revision_placeholder` or
  `project_placeholder`.
- Unparseable values are refused as `revision_unparseable` /
  `project_unparseable`.
- A project number consisting only of zeros is a placeholder.
- Equal placeholders on both pages never establish compatibility.
- Multiple competing values remain `revision_ambiguous` / `project_ambiguous`.
- A revision `0` is accepted when the independent title-block evidence carries
  an explicit `REV`/`REVISION` token (or the production spatial `REV` pattern).
  A bare/unlabelled `0` fails closed because the evidence cannot distinguish it
  from a placeholder.
- `drawing_identities.revision_issue` is a fallback only when no issue/revision
  field exists, so it cannot erase the field's explicit `REV` evidence.

Verified: missing, mixed-case and punctuation placeholders, unlabelled zero,
explicit `REV 0`, mixed-case valid revision equality, competing project values,
normal equal/different revisions. Refusals persist `not_comparable` rows, emit
no finding and keep coverage partial.

## 5. D3 — bridge status transport

- `DetectionOutcome.to_dict()` now includes
  `native_dimension_comparison` (the actual report, or `None` when disabled).
- The bridge `detect` step includes that field.
- The bridge `index` step no longer reads a non-existent attribute or reports the
  field.

Real subprocess contract (`scan` → `index` → `detect`): `index` has no
`native_dimension_comparison` key; `detect` has the key and truthfully returns
`null` because installed/bridge analysis cannot enable the development flag. The
enabled-path serialisation is covered by `DetectionOutcome.to_dict` with real
status/counts. No activation wiring was added.

## 6. D4 — coverage and PDF truthfulness

- The review contract adds
  `coverage.native_dimension_comparison` with status, version,
  `engineering_complete`, stale flags, pairs considered/admitted/refused,
  refusal counts, advisory candidates and reason.
- It adds an additive `analysis_coverage` projection built with the existing
  `analysis_coverage.build_coverage_summary` (no second coverage model). A
  refused/deferred native comparison or failed detection pass is `partial`.
- The PDF summary distinguishes admitted, refused and subject-anchor-suppressed
  work; limitations state that refusal is not approval and that overall coverage
  is incomplete; inapplicable/unrelated pairs do not downgrade a completed
  collection.
- A comparator success alone never marks the run complete.

Verified persisted refusal → review contract → PDF text, and a completed
equal/inapplicable case that stays complete.

## 7. D5 — shared-mark fan-out

Measured on synthetic collections with one shared explicit mark, one subject per
property (width/depth):

| Pages | Shared-mark edges | Candidate pairs | Admitted comparisons | Suppressed by anchor | Findings (all different) |
|---:|---:|---:|---:|---:|---:|
| 2 | 1 | 2 | 2 | 0 | 2 |
| 3 | 3 | 6 | 4 | 2 | 4 |
| 5 | 10 | 20 | 8 | 12 | 8 |
| 8 | 28 | 56 | 14 | 42 | 14 |

Detection elapsed (single synthetic process): 8.9 ms, 9.9 ms, 23.8 ms and
23.7 ms respectively; comparison module duration 5.6, 6.6, 20.7 and 20.2 ms.
These are synthetic measurements, not real 44/116-sheet throughput estimates.

The edge graph remains O(P²): reconciliation still creates every page pair. The
Stage 4B-2R bound is the comparison/finding work per subject: one deterministic
anchor page (lowest `page_uid`) is compared with every other admitted page, so
the scalar equality/difference question is covered in O(P) comparisons. Every
distinct reading is preserved in `comparison_json.subject_observations`.
Refusals are still evaluated for all candidate pairs. No new graph or finding
architecture was introduced.

## 8. D6 — index version and stale evidence

- A completed index is not sufficient evidence. The adapter requires
  `index_run_meta.rule_version == INDEX_RULE_VERSION`.
- A completed legacy `0.0.0` index returns
  `deferred_index_incompatible` with reason
  `index_rule_version_incompatible:0.0.0!=2.6.0`, persists no comparison or
  finding, and makes coverage partial.
- A current-version index remains reusable with no migration; a two-page
  difference still produces two comparisons/findings.
- Changed source bytes/content-derived page ids and tagged-chain extractor
  generation are independently refused (`source_content_mismatch`,
  `observation_missing`).
- Historical rows are retained; nothing is deleted or rewritten.

## 9. Versions and cache isolation

- `NATIVE_DIMENSION_COMPARISON_VERSION` 1.0.0 → **1.1.0**
- `CONTRACT_VERSION` 1.9.0 → **1.10.0**
- `REPORT_VERSION` 1.2.0 → **1.3.0**
- `V2_FINDING_MATERIALIZATION_VERSION` 1.0.0 → **1.1.0**
- **Unchanged:** database schema, `INDEX_RULE_VERSION` (2.6.0),
  `RULE_SET_VERSION`, `COVERAGE_VERSION`, `SKILL_DIMENSION_CONSISTENCY_VERSION`.
- The V1 container identity changes through its behavioural version, so
  unreconfirmed old findings are stale rather than silently reused. Current
  caches stay valid under the unchanged index rule version.

## 10. Regression results (final commit `e7d7d79`)

Executed from `bim_review_engine`:

### Complete Python suite

`python -m pytest tests -q -rs`

**2123 passed, 12 skipped in 729.97 s (12:09).**

The reviewer's earlier `2,094 passed, 1 failed, 12 skipped` result did **not**
reproduce. The latency-sensitive Phase 5J test passed in three consecutive full
runs (two intermediate, one final). No unrelated production logic was changed to
suppress timing.

Skipped (12), truthfully:

1. `test_ocr_stage3_real.py:17` — `rapidocr` not installed.
2-3. `test_ocr_engine.py:317` — `rapidocr` not installed (2 parametrizations).
4. `test_ocr_engine.py:377` — `rapidocr` not installed.
5. `test_ocr_qualification.py:77` — `rapidocr` not installed.
6. `test_ocr_remediation.py:194` — symlink creation unavailable.
7. `test_phase4e4_contracts.py:720` — directory symlink privilege unavailable
   (`WinError 1314`).
8. `test_phase5b1_live_ab.py:196` — live A/B opt-in not set.
9. `test_phase5f_live_vision_qualification.py:41` — live vision opt-in not set.
10-12. `test_visual_real_offline.py:33,59,78` — real drawing collection absent.

### Focused Stage 4B-2/2R and related contract set

`test_tagged_dimension_chains`, `test_rules_phase3`, `test_detection`,
`test_phase4e4_contracts`, `test_phase5c_bridge_review`, `test_phase5c_review`,
`test_review_inventory`, `test_phase4c1_comparison`,
`test_v2_comparison_pipeline`, `test_v2_native_level_comparison`,
`test_phase5d_report`, `test_reporting`, `test_report_export_honesty`,
`test_stage4b_p1_provenance`, `test_stage4b2_native_dimension_comparison`,
`test_stage4b2r_remediation`, `test_bridge_commands`:
**248 passed, 1 skipped** before the last evidence-class/title additions; those
additions were then covered by 171 focused passes and the final full suite.

Additional persistence/review set (`test_visual_store`, Phase 4B/4D/4E, findings
store/framework, V2 corrective durability, orchestrator review, Phase 5E):
**153 passed**.

V2 integration set (`test_v2_desktop_integration`,
`test_v2_corrective_e1_dimension_bridge`, `test_v2_native_reuse_demo`):
**52 passed**.

### Desktop contracts

- `npm run typecheck` — passed.
- `npm run test:analysis` — passed (5 states).
- `npm run test:analysis-copy` — passed (11 exact strings, 20 neutral labels,
  consent disclosure preserved).
- `npm run test:layout` — **99/99 checks passed; LAYOUT CONTRACT: PASSED**.

Rust was not changed and no Rust test was run; the bridge JSON change is additive
and optional. No installer/release script was run.

## 11. Documentation

- `ARCHITECTURE.md` §23.3, §23.4, §23.6, §23.7 and new §23.8.
- `TESTING.md` new §6.6.
- `README.md` capability row and status narrative.
- `AGENTS.md` Stage 4B-2R authorization/status paragraph.
- `CHANGELOG.md` Stage 4B-2R entry.
- `PHASE41…` additive correction section (historical record preserved).
- This record.

**Non-claims.** No real customer-corpus accuracy, installed-GUI qualification,
OCR deployment, provider/AI testing, independent review or release certification
is claimed. The feature remains default-OFF.

## 12. State and safety confirmation

- No production SQLite database, installed project, `DEMO21`, review decision or
  audit event was read or modified.
- No migration was run against installed data.
- No provider/cloud call was made; no content was transmitted.
- No push, merge, installer build, tag, release or deployment occurred.
- Installed MAIN 0.7.8 and accepted offline 0.7.9 are unchanged.
- No secrets or client drawing content were added.

## 13. Known limitations / remaining blockers

- The feature is still a synthetic-fixture, default-OFF development slice. It is
  not wired to the bridge or installed analysis.
- D5 graph enumeration remains O(P²); only comparison/finding work is bounded.
  A genuinely linear graph or subject-index architecture would be a separate
  authorized change.
- The canonical cross-producer projection is deterministic and order-independent,
  but only two producers are exercised here (V1 native and V2 deterministic).
  Provider/visual producer variants are preserved by the same path but not newly
  exercised against a live provider.
- Revision `0` without independent `REV` token evidence fails closed; this is
  intentional and may require a future format-specific refinement if a genuine
  convention cannot emit the token.
- A project value containing no digit is refused as unparseable, and a
  project value consisting only of zeros is treated as a placeholder. These are
  conservative choices for the current project-number formats; a letter-only
  project convention would need explicit format evidence before admission.
- No independent adversarial review of this remediation has yet occurred.

## 14. Classification

**STAGE 4B-2R REMEDIATION PASSED — READY FOR INDEPENDENT REVIEW**

The implementer does not claim independent review, certification or production
readiness. Stage 4B-P2 and later remain unauthorized.
