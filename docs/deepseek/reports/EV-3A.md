# EV-3A — Inert production-code shadow of the chain-member contradiction check

## 1. Phase and goal

Implement, read-side and deliberately inert, the frozen EV-2A..EV-2D-F chain-member contradiction
signature in production code, and prove by parity gates that it reproduces the measured definition
without changing any existing behaviour, finding, UI, version or schema.

## 2. Files changed and files deliberately left untouched

| Path | Reason |
|---|---|
| `bim_review_engine/bim_engine/dimension_chain_member.py` | **New.** Pure read-side shadow: persisted-row reading through the production `dimension_chain._eligible_reading`, value-free `termination_json.ends` extent (stored frame first), reconstruction with the production grouping helpers, frozen v1 classification and the selection gate. `DIMENSION_CHAIN_MEMBER_VERSION = "1.0.0"` is owned by this module. Writes nothing. |
| `bim_review_engine/tools/chain_member_shadow.py` | **New.** DEV-only wrapper; counts-only JSON by default, optional explicit `--detail-out` private records. Not imported by the bridge, desktop, Rust or any pipeline step. |
| `bim_review_engine/tests/test_dimension_chain_member.py` | **New.** 14 tests on the production schema (signature, negatives, gate, stored-frame extent, fallback, value independence, diagonal refusal, read-only, reconstruction API, published-file privacy). |
| `snapshots/ev1/results_3a.json` | **New.** Counts only; no page identifiers, annotation keys, drawing text, values, paths or file names. |
| `docs/deepseek/reports/EV-3A.md` | **New.** This report. |
| `CHANGELOG.md`, `TESTING.md`, `ARCHITECTURE.md`, `AGENTS.md` | One EV-3A paragraph/row each (AGENTS ≤ 10 lines). |
| `docs/deepseek/QUEUE.md` | Status cell only. |

Deliberately untouched: every existing production Python/Rust/TypeScript file and every existing test
(no edits by this phase); `constants.py`, schema v18, migrations, `INDEX_RULE_VERSION`, rule-set,
contract, coverage, report and assistant versions; the bridge, desktop shell, Rust commands, adaptive
planner, detection, review contract, PDF and assistant; installed 0.9.7, `%LOCALAPPDATA%\Teikningayfirferd`,
MAIN/PILOT/USB; the held-out family; provider/OCR/VLM/network paths; `dist/`; historical evidence.

The working tree was already dirty with the owner's PHASE 3A/3C work. `git diff` on
`review_contract.py`, `storage.py`, `test_core_q7…`, `test_phase5c…` and `test_stage4b_p1…` is
pre-existing (`review_carry` projection, `CONTRACT_VERSION` 1.60.0 → 1.61.0, migration-backup work), not
EV-3A. A path grep confirms no production file outside the two new files mentions
`dimension_chain_member` or `chain_member_shadow`.

## 3. Behaviour

None for a user: measurement/shadow only. Nothing is wired, rendered or persisted. The only new
behaviour is a DEV-only command that prints counts for a disposable run.

### Frozen definition implemented

- **Readings.** The production `_eligible_reading` is called unchanged, over rows selected by
  `annotation_kind='linear_dimension'` with no `status` restriction. Two value-coupled conditions are
  released so a contradicted member is visible: `status` is not restricted to `supported` (SQL) and the
  value-derived `scale_agreement` flag is supplied as true (`_eligible_reading` otherwise filters it).
  Every other production condition is kept, plus the replay's structural conditions: a positive span,
  exactly two termination entries, two recorded boundaries, one plausible dimension line, native origin,
  no raster apparatus.
- **Extent.** `termination_json.ends` must contain exactly two `extension_line` entries, perpendicular
  within the production 0.6 pt tolerance in `termination_json.coordinate_orientation` (row column only
  as fallback). The anchors are copied from the persisted segment coordinates; selected
  `boundary0/boundary1` are the fallback. The printed value never chooses the extent.
- **Signature.** One reconstructed chain; exactly one member whose persisted
  `measurement_corroboration.status == "contradicted"`; every other member and the overall
  `corroborated`; the overall's drawn geometry equals the geometric sum within the production
  tolerances; the contradicted member's geometric length restores the printed overall within the
  production band.
- **Gate.** `candidate_selection.plausible_geometry_count == 1` and
  `candidate_selection.geometry_stable is True` on the contradicted member. A signature failing only
  the gate is `gated_out`, never a record.

### Reused vs widened

Reused by import from `bim_engine.dimension_chain`: `ChainReading`, `_eligible_reading`,
`_cluster_by_line`, `_line_segments`, `_contiguous_runs`, `_overall_candidates`,
`_printed_precision_mm`, `_rounding_allowance_mm`, the `REFUSAL_*` constants and the tolerances
`MIN_CHAIN_SEGMENTS`, `LINE_TOLERANCE_PT` (inside the helpers), `CONTIGUITY_TOLERANCE_PT` and
`OVERALL_ENDPOINT_TOLERANCE_PT` (inside the helpers); the corroboration band uses
`dimension_annotations.SCALE_AGREEMENT_TOLERANCE`. The extension-line perpendicularity test mirrors
production's `dimension_annotations._termination_anchor` because the persisted JSON is a plain dict,
not the internal `_Termination` dataclass; it is the same 0.6 pt test and stored-frame handling, and
the EV-2D-F corrected replay is the reference.

### P1–P5 parity

| Gate | Result |
|---|---|
| **P1 no change to existing behaviour** | 18 disposable databases (10 unmutated families + the EV-2A/2B identity/mutated roots): production R-J1 output **digest identical before/after on all 18**; totals identical: 634 qualified chains, 629 exact, 5 within rounding, 0 disagreements, 20,315 eligible readings, 704 pages. |
| **P2 planted recall** | 16 plants, **12 eligible**, signature **10/12 with the gate** (set-a 5/7, set-b 5/5), **10/12 without the gate**, gate removes 0; the same 2 misses; 4 plants ineligible by the parent definition. |
| **P3 untouched noise** | 10 families, 497 pages: signature **2 without the gate, 0 with the gate, 2 `gated_out`**; 760 contradicted readings, 481 gate-passing, 202 with a usable ends extent, **11 in a reconstructed chain** (**3** if chain membership is conditioned on a usable ends extent; reviewer count was 13 — see §5); 144 chains, 63 all-members-agree. |
| **P4 determinism** | Two consecutive module runs produced identical counts and records on the only family with signatures and on a planted mutated root. |
| **P5 read-only** | All 18 database files byte-identical before/after; the module issues no write and the in-test `total_changes` is unchanged. |

**Known misses (documented, not fixed):** a mutated member that loses millimetre or view/scale
qualification (the 2 eligible misses); rows with no recorded stored frame (2,529 rows fall back to the
row column per EV-2D-F); dimensions without two perpendicular extension lines (2,406 rows in EV-2D-F);
chains whose overall is not corroborated; the roughly 20 % of members that fail the gate; and the
signature's scope of about 2 % of included readings.

## 4. Verified

| Check | Command | Result |
|---|---|---|
| Compile | `python -m py_compile bim_review_engine\bim_engine\dimension_chain_member.py bim_review_engine\tools\chain_member_shadow.py` | OK |
| New tests | `cd bim_review_engine; python -m pytest tests\test_dimension_chain_member.py -q` | **14 passed** |
| Focused + neighbours | `python -m pytest tests\test_dimension_chain_member.py tests\test_construction_review_7_dimension_chain.py tests\test_dimension_annotations.py tests\test_phase5h_quality_safeguards.py tests\test_phase5h_vision_qualification_v2.py tests\test_phase5i_frozen_artifacts.py tests\test_phase5i_holdout.py tests\test_phase5i_safeguards.py -q` | **102 passed** (30.3 s) |
| P1 | private harness over 18 disposable DBs (production `detect_dimension_chains`, counts + SHA-256 of the full result) | digests identical; totals identical |
| P2 | private harness over the EV-2A/2B ledgers and batch roots | 12 eligible, 10 gated signatures, set-a 5/7, set-b 5/5 |
| P3 | private harness over the 10 unmutated native families | 497 pages, counts in §3 |
| P4 | two module runs, two roots | identical |
| P5 | SHA-256 of 18 databases before/after | identical |
| Wrapper | `python tools\chain_member_shadow.py --data-root <disposable set-b> --detail-out %TEMP%\kilo\ev3a\detail_probe.json` | exit 0, counts-only stdout |
| Import isolation | grep `dimension_chain_member|chain_member_shadow` across `bim_engine`, `tools`, `desktop/bridge`, `desktop/src-tauri/src`, `desktop/src` | only the two new files |
| Scope | `git status --porcelain` on the EV paths | new files untracked; only the four docs + queue cell modified by this phase |

## 5. Not verified / limitations / assumptions

- **P1 baseline timing.** The "before" digest was recorded after the new module file existed but before
  it was referenced anywhere; production R-J1 does not import it and production source is unchanged, so
  the run is genuinely the production path. Disclosed rather than implied.
- **P3 `in_reconstructed_chain` differs from the reviewer count.** The reviewer recorded 13. With the
  production reconstruction and persisted keys the defensible counts are **11** (gate-passing
  contradicted readings that are members of a reconstructed chain, any anchor) and **3** (the same,
  requiring a usable ends extent, which is the nested reading of "only 202 of those … only 13 sit in a
  reconstructed chain"). I could not reproduce 13 from any tested nesting; both lower figures make the
  untouched 0 rest on a **smaller** denominator than the phase recorded, i.e. the caution is stronger,
  not weaker. The 2 untouched signatures, 0 survivors and both gates are unchanged.
- Small, non-blind sample; no statistical claim. No human adjudication of any chain.
- The persisted termination set is the one the selector chose. The **extent** copy is value-free; that
  the selector itself did not use the printed value is not shown here (CR18/CR19 measured value-influenced
  line selection).
- The reconstruction is not the production chain set by construction (144 reconstructed vs 138
  production chains is the parent measurement); a signature inside a production-refused partition would
  not be counted.
- Per the phase, no native GUI, installer, full suite, Rust, desktop or OCR/provider run was made.
- The module imports several private production helpers; their signatures are covered by the unchanged
  production tests, and any future rename would fail loudly at import.

## 6. Engineering-claim audit

No new user-visible statement, finding, comparison, subject, review decision, authority tier or
question exists; nothing is wired. Every count rests on persisted disposable rows:

| Statement | Stored evidence |
|---|---|
| "A signature exists on this reconstructed chain" | persisted `dimension_annotations` rows: `measurement_corroboration.status`, `candidate_selection.plausible_geometry_count`/`geometry_stable`, `termination_json.ends` segment coordinates and `coordinate_orientation`, printed values and declared scales |
| "The extent is value-free" | only `termination_json.ends` coordinates and the stored-frame orientation are read for the extent; the printed value is used only after the extent is fixed, for the arithmetic comparison |
| "Production R-J1 behaviour is unchanged" | identical SHA-256 of the complete production result on 18 databases before/after, and unchanged database hashes |
| "The gate removes both untouched signatures and no planted signature" | the gate fields on the contradicted member's persisted row; 2/2 untouched removed, 10/10 planted kept |
| "The 2 misses are qualification losses" | the module's exclusion counter contains `unit_not_millimetre` on the mutated roots; EV-2D-F recorded the same reason |

## 7. Documentation updated

- `CHANGELOG.md` — new top section `## EV-3A - INERT CHAIN-MEMBER CONTRADICTION SHADOW`.
- `TESTING.md` — new row `**EV-3A inert chain-member contradiction shadow**` before the CR7 row.
- `ARCHITECTURE.md` — new subsection `### 2a-7a. Inert chain-member contradiction shadow (EV-3A, 2026-11-13)` before `### 2a-8. Foundation/footing type…`.
- `AGENTS.md` — one paragraph (9 lines) before `## Documentation is a release gate`.

## 8. Version/schema changes and pinned tests updated

None. `DIMENSION_CHAIN_MEMBER_VERSION` 1.0.0 is defined in the new module only; it is not a
`constants.py` registry entry and no `INDEX_RULE_VERSION`, rule-set, contract, coverage, report,
assistant or schema version changed. No pinned test string was touched. The Phase 5H/5I registry tests
pass unchanged (**102 passed** in the combined focused run), so no re-baseline was needed.

## 9. Observations and risks

- If this were ever exposed, the one-sentence reviewer question would be: *“Does the printed value of
  this chain member match the geometry between its own extension lines, while every other member and
  the overall agree?”* It is **not** exposed: no finding, question, UI text, contract row or report
  row is produced.
- The untouched denominator is small and the gate was chosen after seeing the two untouched cases
  (parent disclosure). This shadow proves the definition, not the false-positive rate; one untuned
  held-out run (OWNER-3) remains the gate before any user-visible question.
- Importing private production helpers is a deliberate reuse choice; the phase requires reuse over
  copying, but it couples the shadow to those helper names.
- Out-of-scope observation: the dirty tree still contains the owner's PHASE 3A/3C and migration-backup
  work; this phase did not stage, commit or alter it.

## 10. Confirmation

No production data, installed application, MAIN/PILOT/USB or held-out family was touched. No network,
provider, OCR, VLM or installer was used. Nothing was staged, committed, pushed or tagged. No other
queue entry was started.

VERDICT: PASS — self-acceptance only, not independent review.
