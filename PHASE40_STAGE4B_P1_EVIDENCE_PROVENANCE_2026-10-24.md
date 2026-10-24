# PHASE 40 — Stage 4B-P1

## Finding-Level Evidence Provenance and Truthful Deferred Evaluation

**Date:** 2026-10-24
**Classification:** `STAGE 4B-P1 IMPLEMENTATION PASSED — READY FOR INDEPENDENT REVIEW`
**Authorization:** Project Owner / Authorized Operator, bounded written
instruction dated 2026-10-24. Only P1 (per-finding evidence provenance) and P2
(truthful R-C1 deferral explanation/documentation) are in scope.

**No production database, installed application, release artifact, provider,
cloud service or OCR flag was accessed or changed.**

---

## 1. Baseline and pre-edit checkpoint

| Item | Value |
|---|---|
| Repository root | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| HEAD before edits | `8ebd73d15c9525e7206fcfd2a4ba254d9510fe96` |
| Working tree before edits | clean except untracked `PHASE39_STAGE4A_READONLY_AUDIT_2026-10-23.md` |
| PHASE39 SHA-256 (original) | `6071B4281EB52C524ED271B5AA4E14AEEEFBA9B738F6B6010C90D72B297C60AC` |
| Bounded local implementation commit | `44e83476e4eee9d333ac648db61f9787d65afe42` (not pushed) |

Durable checkpoint:
`C:\Users\goe\Build\recovery\teikningayfirferd-pre-stage4b-p1-2026-10-24T003507Z`

The checkpoint contains `repo-head.bundle` (all refs), `working-tree-source.zip`
(632 files, `_stage/` entry prefix), `MANIFEST.sha256`, `HEAD.txt`,
`status-porcelain.txt`, `PHASE39.sha256.txt` and `CHECKPOINT.txt`.

| Integrity result | Value |
|---|---|
| `git bundle verify` | `ok` (all refs) |
| Bundle SHA-256 | `09434AB3564E607410605B7EDCFE9C8C284BCE9B96B02701119348CA4DB0C625` |
| Source zip SHA-256 | `90F1DE86459C46AC3037980DFA3AFEF5C6DBD6A15E1400E886028FD482A6F9BA` |
| Manifest files / zip entries | 632 / 632 |
| Manifest or zip hash mismatches | 0 |
| PHASE39 hash in checkpoint | `6071B4…C60AC` (matches the live file) |

Existing recovery checkpoints under `C:\Users\goe\Build\recovery\` were left
untouched.

---

## 2. Source baseline and changed files

Production:

- `bim_review_engine/bim_engine/review_contract.py`
  - `CONTRACT_VERSION` `1.7.0` → `1.8.0`.
  - Adds `_finding_provenance()` and projects its three values into each Phase 3
    finding's `evidence` object.
- `bim_review_engine/bim_engine/rules.py`
  - R-C1 `description_is` and deferred `reason` corrected. No rule logic,
    applicability, outcome, admission or finding generation changed.
- `bim_review_engine/bim_engine/qualification.py`
  - Fixture note corrected from “requires the visual path” to the actual missing
    correspondence contract.
- `desktop/src/types.ts`
  - `Evidence` declares the three optional finding-level fields as
    `string | null` / `Record<string, unknown> | null`.
  - Stale file-header contract-version comment removed.

Tests and documentation are listed in §7–§9.

---

## 3. P1 — finding-level provenance before and after

**Before.** `drawing_evidence.build_finding_evidence()` returned:

```text
origin
evidence_contract_version
evidence_semantics
finding
source / target
source_locations / target_locations
target_references
linked_drawings
```

`review_contract._phase3_findings()` copied only `source`, `target`,
`source_locations`, `target_locations`, `target_references` and
`linked_drawings` into each finding's `evidence` object. The top-level review
contract carried version/semantics, but each finding did not.

**After.** Each Phase 3 finding's `evidence` object contains, in addition to the
unchanged locator/link fields:

```json
{
  "origin": "phase3_finding",
  "evidence_contract_version": "1.2.0",
  "evidence_semantics": { "...": "..." },
  "source": null,
  "target": null,
  "source_locations": [],
  "target_locations": [],
  "target_references": [],
  "linked_drawings": []
}
```

Values are read from that finding's producer result, not synthesized from the
document-level constants. Non-empty string origin/version and a mapping semantics
object are preserved; missing, `null`, empty/whitespace or unexpected types are
reported as explicit `null`. No top-level value is substituted.

Visual findings continue to use `build_visual_finding_evidence()` and keep their
existing evidence shape; this slice does not change visual-finding trust or
provenance.

---

## 4. P1 — compatible serialization proof

`tests/test_stage4b_p1_provenance.py` exercised:

- real indexing/detection → `build_review_contract()`;
- every Phase 3 finding against `build_finding_evidence()` for exact equality of
  `source`, `target`, both location lists, `target_references` and
  `linked_drawings`;
- `json.dumps` → `json.loads` round trip;
- the real `desktop/bridge/bim_bridge.py review-contract` subprocess envelope;
- two findings with distinct producer values, proving no mixing;
- absent, partial, null and malformed optional metadata.

Observed serialized values from the test fixture: `origin=phase3_finding`,
`evidence_contract_version=1.2.0`, `evidence_semantics` equal to the producer's
mapping, for every Phase 3 finding. The top-level review contract fields remain
unchanged.

---

## 5. P2 — R-C1 deferral before and after

**Before.** R-C1 said, in substance, that Phase 2 records sheet identities but not
individual views/sections, so a callout number cannot be compared with a target
section, and referred the case to visual analysis.

**After.** The deferred reason states the actual limitation:

- printed target headings and individual sections/views **are** recorded;
- admitting a target view link requires the source callout label and target
  heading identity to match already;
- no independently grounded correspondence exists that would permit comparing a
  source label with a *different* target heading;
- R-C1 remains deferred until such a correspondence and contradiction contract
  is approved;
- no conclusion is drawn and no finding is emitted.

R-C1 still returns `EVAL_DEFERRED_VISUAL`, `applicable=0`, and no candidate. No
matching logic, link admission/refusal, rule result vocabulary, threshold, graph
relationship or finding generation changed. A pre-existing historical
`rule_evaluations` row was proven untouched by a later detection pass.

**Version decision.** No `R-C1.rule_version` or rule-set bump: the change is
diagnostic wording only, not a semantic or applicability change. Historical
persisted reasons remain as written. A future change that alters matching,
applicability or outcomes requires the normal rule-version decision.

---

## 6. Contract and compatibility decisions

| Decision | Result |
|---|---|
| Review data contract | Additive fields => minor bump `1.7.0` → `1.8.0` |
| Evidence locator contract | Unchanged `1.2.0`; producer shape unchanged |
| Schema / migrations | None; schema remains `v17` |
| `INDEX_RULE_VERSION` | Unchanged `2.6.0` |
| R-C1 / rule set | Unchanged; wording only |
| Discovery / evidence store / provider | None added or changed |
| Desktop Rust shell | Pass-through unchanged; TypeScript types widened optionally |
| Legacy review payloads | Still valid; missing optional provenance reads as absent/null |

---

## 7. Tests and verification

Focused:

```text
python -m pytest tests/test_stage4b_p1_provenance.py tests/test_rules_phase3.py -q
29 passed
```

Related contracts/rules/views:

```text
python -m pytest tests/test_phase4e4_contracts.py tests/test_phase5c_bridge_review.py \
  tests/test_phase5c_review.py tests/test_review_inventory.py \
  tests/test_view_references.py tests/test_drawing_views.py -q
103 passed, 1 skipped
```

The skip is the pre-existing host-dependent scenario in that group; it is not a
Stage 4B-P1 assertion.

Desktop:

```text
npm run typecheck                  passed
npm run test:layout                99/99 passed
npm run test:analysis              passed (5 states)
npm run test:analysis-copy         passed (11 exact strings, 20 labels)
```

Rust/Tauri (`cargo test`, Windows GNU target):

```text
157 passed, 1 ignored, 0 failed
```

Full Python engine suite:

```text
2074 passed, 12 skipped, 0 failed (677.74 s)
```

The earlier pre-final-documentation run reported one expected failure: the new
README link to this record did not resolve yet. After this file was created, the
documentation gate passed (4/4) and the full suite above was rerun clean.

No real-OCR benchmark, live provider call, GUI launch, installer build or
production-data test was performed; none is needed for the touched contracts.
No test claimed live/provider or production validation.

---

## 8. PHASE39 successor correction

`PHASE39_STAGE4A_READONLY_AUDIT_2026-10-23.md` is preserved byte-for-byte as
historical audit evidence (SHA-256
`6071B4281EB52C524ED271B5AA4E14AEEEFBA9B738F6B6010C90D72B297C60AC`).

Its proposed Stage 4B-1 slice I1 is **not implementable as written**. I1 assumed a
synthetic fixture with one admitted view link and a *different* marker/view
identifier could produce a finding. Under the existing admission semantics, a
view link is admitted only when the source callout label and target heading
identity already match. A "different label" admitted-link fixture therefore
cannot be constructed without weakening admission or presupposing the answer.

This supersedes the I1 acceptance premise, not the rest of the audit. No R-C1
detection capability is claimed. R-C1 remains deferred pending an independently
grounded view/section correspondence contract.

---

## 9. Documentation updated

- `ARCHITECTURE.md` — review contract `1.8.0`, per-finding vs top-level
  provenance, §12.1 R-C1 deferral semantics, historical Stage 3 status wording.
- `TESTING.md` — §6.4 Stage 4B-P1 regressions and exact commands.
- `README.md` — PHASE39/PHASE40 links and current authorization/limitation text.
- `AGENTS.md` — bounded Stage 4B-P1 authorization and no-automatic-P2 rule.
- `CHANGELOG.md` — additive Stage 4B-P1 entry.
- This record.

---

## 10. Proposed next engineering capability — design only

### Question

Can an existing source-drawing object, callout, section or view be matched to a
target-drawing object **independently of the property value that will later be
compared**?

### Recommended bounded slice: explicit shared element mark as correspondence

Use the **already-persisted explicit element mark** (for example a printed beam
or column mark) plus the existing V2 dimension/relationship primitives. Do not
start with view-label mismatch; that remains blocked on the R-C1 correspondence
contract above.

Separate the four questions explicitly:

**A. Establish correspondence.**
Match two observations only when both sides independently print the same
explicit element mark, the same property identity and the same measurement
direction, and their pages are related by an existing relationship edge
(`shared_element_mark` or the established related-page set). Correspondence is
keyed by printed mark/property/direction, never by the measured value.

**B. Admit independent observations on both sides.**
Reuse the existing native dimension observations and property admission rules:
type-level identity where required, `note_binding_supported` on the source side,
explicit unit and unit basis, compatible revision and datum. A target note that
merely echoes the source is not independent source identity evidence.

**C. Compare the property/measurement.**
Only after A and B succeed, use the existing deterministic comparison
(`compare_dimension_pairs` / `compare_observations`) with its existing tolerance
and normalization. The value is never part of the correspondence key.

**D. Produce an evidence-backed candidate finding.**
A difference may produce an advisory candidate carrying both existing evidence
locators, the correspondence basis and per-finding provenance. An equal result is
a performed comparison, not a finding. Refused/ambiguous/unpaired cases produce
no finding.

### Reused components

- `drawing_views` / `ViewIdentity` — printed target heading and view grounding;
- `ViewReferenceLink` — source/target drawing identity, evidence bboxes and
  existing admission/refusal vocabulary (used for evidence, not for the new
  correspondence key);
- `dimension_annotations` / `dimension_chains` — native printed dimensions,
  property identity, unit basis, datum and type-level scope;
- `EDGE_SHARED_ELEMENT_MARK` and the existing relationship graph — related
  drawings;
- `compare_dimension_pairs` / `compare_observations` — deterministic comparison;
- `FindingsStore` and the review contract — candidate/evidence persistence and
  human review.

### Why this is non-tautological

The correspondence key is the independently printed **mark/property/direction**;
the compared value is a separate observation. A difference cannot be created by
constructing the match from the value. Ambiguous or coincidental marks still
require an explicit relationship edge and fail closed.

### Fail-closed conditions

No explicit mark on either side; one-sided mark; duplicate/ambiguous mark;
missing or inconsistent property identity or direction; missing explicit unit,
unit basis or datum; revision incompatibility; unrelated pages; instance
identity where only type-level identity is supported; conflicting relation
edges; or a source property that is not independently supported. Any of these
yields no pair and no finding, with an explicit refusal record.

**No implementation, schema change or rule-version change is authorized by this
proposal.** The next step is an owner-authorized design/feasibility proof that
the existing `dimension_*`/relationship schema is sufficient. A new schema must
not be invented before that proof.

---

## 11. Safety confirmation

- No file under `%LOCALAPPDATA%\Teikningayfirferd` was read or written.
- No provider endpoint was contacted; no credential was read or used.
- No OCR flag was enabled; no real-OCR benchmark was run.
- No installer, release build, tag, push or merge was produced.
- Installed MAIN 0.7.8 and accepted offline installer 0.7.9 are untouched.
- Stage 3 frozen commit `f8de9c6e…`, its annotated review tag and the owner-
  acceptance successor commit `8ebd73d…` are preserved.

---

## 12. Limitations and acceptance readiness

- This is an implementation self-report, not an independent adversarial review,
  not human/organizational certification and not a production release gate.
- The full-suite run quoted in §7 is the final clean post-documentation run.
- R-C1 remains deferred. No R-C1 detection, contradiction evaluation, property
  comparison persistence, R-G1 improvement or new engineering capability is
  claimed.
- Only the next slice’s **design** is proposed; it is not implemented.
- Independent review should focus on: projection value source vs top-level
  substitution, malformed/absent metadata behavior, JSON/bridge boundary,
  preservation of all locator fields, and that R-C1 behavior is unchanged.

**Verdict:** `STAGE 4B-P1 IMPLEMENTATION PASSED — READY FOR INDEPENDENT REVIEW`
