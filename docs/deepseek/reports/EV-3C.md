# EV-3C — R-J7 chain-member contradiction through the existing rule/finding lifecycle

## 1. Phase and goal

Wire the frozen EV-3A chain-member contradiction definition into the ordinary full-review
detect step as advisory rule `R-J7`, with locatable bounding-box evidence, truthful coverage of
what the check could not examine, idempotent lifecycle behaviour, no R-J1 change, and no UI,
PDF or assistant work.

## 2. Files changed and files deliberately left untouched

| Path | Reason |
|---|---|
| `bim_review_engine/bim_engine/dimension_chain_member.py` | EV-3A detection module extended (not rewritten) to `DIMENSION_CHAIN_MEMBER_VERSION` 1.1.0: locatable member/overall/sibling text boxes, persisted extension-line boxes, printed text, boundary/line provenance, extra coverage counters, `candidate_pages()`, `summarise_for_coverage()` and the `R-J7` rule class. The frozen signature, gate and value-free extent are unchanged. |
| `bim_review_engine/bim_engine/constants.py` | New category `dimension_chain_member_contradiction`; `RULE_SET_VERSION` 3.14.0 → 3.15.0. |
| `bim_review_engine/bim_engine/rules.py` | Registers `ChainMemberContradiction()` in `ALL_RULES`. |
| `bim_review_engine/bim_engine/adaptive_analysis.py` | Check-registry entry, selection on the same `is_chain_page` evidence as R-J1, and `pages_selected_for_chain_member_check` in the selection summary. |
| `bim_review_engine/bim_engine/analysis_coverage.py` | Additive `dimension_chain_member_coverage` block, explicit skipped-member limitations, `COVERAGE_VERSION` 1.25.0 → 1.26.0. |
| `bim_review_engine/bim_engine/review_contract.py` | `CONTRACT_VERSION` 1.61.0 → 1.62.0 (additive coverage block). The other diff in this file is the pre-existing owner `review_carry` work. |
| `bim_review_engine/tests/test_dimension_chain_member.py` | Version assertion 1.1.0; 10 new rule/coverage/lifecycle tests (24 total). |
| `bim_review_engine/tests/test_ev3c_chain_member_rule.py` | **New.** 9 production-path tests with materialised PDFs. |
| `bim_review_engine/tests/test_core_q7_comparison_relationship_truth.py`, `tests/test_stage4b_p1_provenance.py` | Only the pinned `CONTRACT_VERSION` assertion 1.61.0 → 1.62.0. |
| `snapshots/phase5h/phase5h-baseline-manifest.json`, `phase5h-reconstructed-raw-outputs.json`, `phase5h-regression-results.json`, `snapshots/phase5i/phase5i-integrity.json` | Re-baselined with the logged generators after the intentional `constants.py` change. No other snapshot file changed. |
| `snapshots/ev3c/results_3c.json` | **New.** Counts-only evidence. |
| `CHANGELOG.md`, `README.md`, `ARCHITECTURE.md`, `TESTING.md`, `AGENTS.md` | Documentation gate. |
| `docs/deepseek/QUEUE.md` | Status cell only. |

Deliberately untouched: desktop TypeScript, Rust, bridge command surface, PDF builders,
assistant, schema/migrations, `INDEX_RULE_VERSION` 2.9.19, comparator, provider/OCR/VLM,
scheduler, installer, `dist/`, installed 0.9.7, `%LOCALAPPDATA%\Teikningayfirferd`,
MAIN/PILOT/USB, the held-out family and all historical evidence.

## 3. Behaviour

A normal full-review detect step can now produce one advisory `R-J7` inquiry per gated chain
signature. The inquiry is titled „Hlutmál í víddarkeðju stemmir ekki við teiknaða lengd sína“,
has severity `inquiry`, and carries:
- the contradicted member's text box and the overall's text box, both on the cited page;
- the other members' text boxes;
- the member's printed value and value-free geometric length, the overall printed value and
  geometric sum, the stored-frame orientation, the declared scale, the anchor source
  (`ends`/`selected_boundaries`) and the two persisted extension-line boxes.

It creates no comparison, subject, review decision or schema row, and it never states which
value is correct. Coverage adds `analysis_coverage.dimension_chain_member_coverage` with
`qualified_chains`, `signature_chains`, `advisory_inquiries`, `gated_out`,
`contradicted_readings`, `gate_passing_contradicted`, `members_skipped_by_gate`,
`members_without_usable_ends`, `members_lost_millimetre_qualification`,
`chains_overall_not_corroborated`, refused/excluded reasons and the advisory authority. When
any of those skipped counts is non-zero, the coverage limitations say so explicitly; zero
findings is not presented as a clean chain review.

**Draft Icelandic wording for reviewer approval (used verbatim in the rule):**

> „Á teikningunni {label} stemmir hlutmálið {x} mm ekki við teiknaða lengd sína ({y} mm), en
> önnur hlutmál keðjunnar og heildarmálið {z} mm stemma við teiknaða rúmfræði. Vinsamlegast
> staðfestið hvort hlutmálið eða teiknuð lengd er rétt.“

The detail text repeats only persisted evidence, says the check is a machine advisory and not
a confirmed design error, and does not choose a correct value.

## 4. Verified

All commands were run from the authoritative repository with fresh processes.

| Check | Command / method | Result |
|---|---|---|
| Compile | `python -m py_compile` on the six changed production files | OK |
| New rule tests | `python -m pytest tests/test_ev3c_chain_member_rule.py tests/test_dimension_chain_member.py -q` | **33 passed** (9 production-path + 24 module) |
| Focused regression | `python -m pytest tests/test_ev3c_chain_member_rule.py tests/test_dimension_chain_member.py tests/test_construction_review_7_dimension_chain.py tests/test_construction_review_30_level_consistency.py tests/test_construction_review_8_foundation.py tests/test_adaptive_analysis.py tests/test_detection.py tests/test_rules_phase3.py tests/test_phase4e4_contracts.py tests/test_core_reports_1_consistency.py tests/test_core_q7_comparison_relationship_truth.py tests/test_stage4b_p1_provenance.py tests/test_phase5h_quality_safeguards.py tests/test_phase5h_vision_qualification_v2.py tests/test_phase5i_frozen_artifacts.py tests/test_phase5i_holdout.py tests/test_phase5i_safeguards.py -q` | **247 passed, 1 skipped** |
| Assistant/review neighbours | `python -m pytest tests/test_wp6_review_assistant.py tests/test_phase5c_review.py tests/test_bulk_review.py tests/test_review_carry.py -q` | **112 passed** |
| Contract/report neighbours | `python -m pytest tests/test_adaptive_analysis.py tests/test_phase4e4_contracts.py tests/test_core_reports_1_consistency.py tests/test_reporting.py tests/test_core_q7_comparison_relationship_truth.py tests/test_stage4b_p1_provenance.py -q` | **66 passed, 1 skipped** |
| Additional contract/migration | `python -m pytest tests/test_phase4d1_review_fixes.py tests/test_post_install_presentation_truth.py tests/test_stage4b2r_remediation.py tests/test_migration.py -q` | **64 passed** |
| Phase 5H/5I after re-baseline | `python -m pytest tests/test_phase5h_quality_safeguards.py tests/test_phase5h_vision_qualification_v2.py tests/test_phase5i_frozen_artifacts.py tests/test_phase5i_holdout.py tests/test_phase5i_safeguards.py -q` | **59 passed** |
| **A1 planted proof** | `%TEMP%\kilo\ev3c\a1_replant.py`: selected the 12 eligible plans from the EV-2A `ledger3`/`plant3` and EV-2B `ledger2`/`work2` roots, re-applied the EV-1A in-place edits to fresh source copies, and ran the full ordinary pipeline (`scan → extract → index → detect --native-dimension-comparison`) per phase/family batch, then repeated the identity control | 16 plans inspected, **12 eligible**, **12 planted** in 4 batches; **10 R-J7 findings** on the mutated roots (ev2a/set-a 1, ev2a/set-b 2, ev2b/set-a 4, ev2b/set-b 3); **0** findings on the identity controls; 0 batch errors |
| **A2 untouched** | `%TEMP%\kilo\ev3c\a2_untouched.py`: R-J7 through `DetectionController.detect(..., rule_ids=[R-J7])` on a disposable copy of each of the 10 untouched native families | **10 families, 0 findings, 2 `gated_out`** (2 raw signatures), all 10 source databases byte-identical before/after |
| **A3 R-J1 unchanged** | `%TEMP%\kilo\ev3a\p1_parity.py` before and after the change over the same 18 disposable databases | **18/18 result digests identical** and **18/18 database hashes identical**; totals 634 chains, 629 exact, 5 within rounding, **0 disagreements**, 704 pages, 20,315 readings |
| **A4 evidence** | `%TEMP%\kilo\ev3c\a4_verify.py` over the 10 replanted findings, comparing each finding-evidence box with the cited annotation's stored `text_bbox_json` on the cited page | **10/10 member boxes, 10/10 overall boxes, 20/20 exact stored-bbox matches, 20/20 on the cited page** |
| **A5 lifecycle** | `tests/test_ev3c_chain_member_rule.py::test_repeat_detection_is_idempotent_and_preserves_review` through the production detection and `FindingsStore.set_review_status` | repeat detect keeps one finding and the same id; `accepted` survives re-detect and re-index; no duplicate |
| Shadow parity after the 1.1.0 bump | `%TEMP%\kilo\ev3a\p2_plants.py` and `p3_noise.py` on the same roots | 16 plants, 12 eligible, **10 gated signatures** (set-a 5/7, set-b 5/5); 497 untouched pages, **2 without gate, 0 with gate, 2 `gated_out`** |
| Contract coverage projection | `build_coverage_summary` on a disposable untouched-family copy, then `CoverageSummary.to_dict()` | `dimension_chain_member_coverage` present; `qualified_chains=9`, `advisory_inquiries=0` for that family |

Counts-only evidence: `snapshots/ev3c/results_3c.json`.

## 5. Not verified / limitations / assumptions

- The planted proof is small and **non-blind**: the 12 eligible plants are the EV-2A/EV-2B
  chains, not a statistical sample of real drafting errors. Two of the 12 eligible plants are
  known misses because the edited row loses millimetre qualification; this slice did not
  recover them.
- The untouched false-signature rate is **not established**. EV-3A/EV-3B recorded 2 raw
  signatures on 497 pages, both removed by the gate, but the denominator is small (EV-3A: 11
  gate-passing contradicted readings in a reconstructed chain; 3 when the usable-ends
  condition is added) and the rule-of-three bound from EV-3B is about 75 %.
- The gate (`plausible_geometry_count = 1`, `geometry_stable = true`) was chosen after seeing
  two untouched cases, and about 20 % of chain members fail it. Scope is about 2 % of included
  readings. These are the EV-2D-F/EV-3A limitations, unchanged.
- The extent copy is value-free; that the upstream dimension-line selector itself never used
  the printed value is not shown here (CR18/CR19 measured value-influenced selection). The
  current signature requires the member's own recorded selection to be stable on exactly one
  plausible geometry.
- The A2 run selected only R-J7 on each disposable database copy, so it did not exercise the
  other rules' source-file dependencies; it is a focused production-path detection run, not a
  complete full-review pass on those families.
- No native Tauri/WebView2 GUI, PDF report, assistant, bridge command, Rust, installer or
  installed-data check was made; those belong to EV-3D. No full Python suite was run (manual
  rule), no OCR/provider/network was used, and the held-out family was not touched.

## 6. Engineering-claim audit

| New user-visible/report statement | Stored evidence it rests on |
|---|---|
| “The member's printed value contradicts its drawn length while the other members and overall agree.” | the member's persisted `measurement_corroboration.status = contradicted`; every other member and the overall `corroborated`; the overall's drawn geometry equal to the geometric sum; the contradicted member's geometric length restoring the printed overall; all from persisted `dimension_annotations` rows |
| “The drawn length is X mm.” | persisted `termination_json.ends` extension-line pair in the stored frame (selected boundaries only as fallback), multiplied by the declared scale; the printed value never selects it |
| “The finding is advisory, not a confirmed defect, and does not say which value is correct.” | the payload records `confirmed_defect=false`, `states_which_value_is_correct=false`, `physical_instance_identity=false`; the message asks the reviewer |
| “Some members/chains could not be examined.” | the coverage counters `members_skipped_by_gate`, `members_without_usable_ends`, `members_lost_millimetre_qualification`, `gated_out`, `chains_overall_not_corroborated`, plus refused/excluded reason counts from the persisted rule evaluations |
| “This finding is on this page and these boxes contain the cited text.” | `finding_evidence` boxes equal the cited annotations' persisted `text_bbox_json`; A4 verified 20/20 |

No comparison, subject identity, level, revision, physical-instance or confirmed-defect claim
is created.

## 7. Documentation updated

- `CHANGELOG.md` — section `## EV-3C - R-J7 CHAIN-MEMBER CONTRADICTION RULE`.
- `README.md` — first bullet under `## Current known limitations`.
- `ARCHITECTURE.md` — subsection `### 2a-7b. R-J7 chain-member contradiction rule` after 2a-7a.
- `TESTING.md` — row `**EV-3C R-J7 chain-member contradiction rule**`.
- `AGENTS.md` — one EV-3C paragraph (12 lines) after the EV-3A paragraph.
- `docs/deepseek/reports/EV-3C.md` and `snapshots/ev3c/results_3c.json` — this report and
  counts-only evidence.

## 8. Version/schema changes and pinned tests updated

- `DIMENSION_CHAIN_MEMBER_VERSION` 1.0.0 → 1.1.0 (evidence fields, coverage counters, rule).
- `RULE_SET_VERSION` 3.14.0 → 3.15.0.
- `COVERAGE_VERSION` 1.25.0 → 1.26.0 (additive coverage block).
- `CONTRACT_VERSION` 1.61.0 → 1.62.0 (additive coverage block).
- `INDEX_RULE_VERSION` 2.9.19 and schema v18 unchanged; no migration.
- Pinned assertions updated: `tests/test_dimension_chain_member.py` (1.1.0),
  `tests/test_core_q7_comparison_relationship_truth.py` and
  `tests/test_stage4b_p1_provenance.py` (1.62.0).
- Phase 5H/5I registry re-baselined with the existing logged generators
  (`tools/generate_phase5h_artifacts.py`, then `tools/generate_phase5i_artifacts.py`); only the
  `constants.py` hash and its dependent manifest/integrity lines changed. No hash was
  hand-edited.

## 9. Observations and risks

- R-J1 and R-J7 are disjoint by construction: R-J1 needs every member `supported` with scale
  agreement, while R-J7 exists only when a member is contradicted. On the 18 EV roots the R-J1
  result is byte-identical.
- The R-J7 reconstruction deliberately releases the SQL `status = supported` filter and the
  value-derived `scale_agreement` flag, exactly as the accepted EV-3A definition does. This is
  not a weakening of R-J1's admission gate; it is the separate check's stated evidence rule.
- Coverage counts `members_without_usable_ends` across all included readings, not only
  contradicted members. That is conservative (it can only add a limitation), and the wording
  says “members or chains”, not “contradicted members”.
- Out of scope and untouched: the dirty tree still contains the owner's PHASE 3A/3C and
  migration-backup work; nothing was staged, committed, reverted or pushed. The stale accented
  sibling `…sníða` exists but is not the authoritative repository; all work was done in the
  `.git` root `…sniða`.

## 10. Confirmation

No production data, installed application, `%LOCALAPPDATA%\Teikningayfirferd`, MAIN/PILOT/USB,
installer, released artifact or held-out family was opened or modified. No network, provider,
OCR, VLM or model inference ran. Nothing was staged, committed, pushed or tagged. The 12
planted typos, identity controls and 10 untouched families were disposable copies under
`%TEMP%\kilo\ev3c\`; the original source databases were verified byte-identical. No other queue
entry was started.

VERDICT: PASS — self-acceptance only, not independent review.
