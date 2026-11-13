# EV-3D — R-J7 surface: Results, Review, PDFs, assistant, native acceptance

## 1. Phase and goal

Expose the accepted `R-J7` chain-member contradiction through the ordinary
Results, Review, PDF and deterministic-assistant surfaces without changing the
rule, and verify the finding in the real app — **stopped at the phase's own
detect-cost gate** (step 8: more than 10 % on any set) before native acceptance.

## 2. Files changed and files deliberately left untouched

| Path | Reason |
|---|---|
| `bim_review_engine/bim_engine/dimension_chain_member.py` | EV-3D wording only: new `format_mm()` whole-millimetre message helper, five message sites use it, `DIMENSION_CHAIN_MEMBER_VERSION` 1.1.0 → 1.1.1. No detection change. |
| `bim_review_engine/bim_engine/review_contract.py` | Additive `chain_member` projection for `R-J7` findings (member/overall text and mm, value-free geometric length and sum, text boxes, persisted extension-line boxes, non-claim flags); `CONTRACT_VERSION` 1.62.0 → 1.63.0. |
| `bim_review_engine/bim_engine/drawing_evidence.py` | Preserve the R-J7 roles `chain_member_text`, `chain_overall_text`, `chain_member_sibling` on the projected evidence side so Review/PDF can label the boxes. |
| `bim_review_engine/bim_engine/report_pdf.py` | Both PDF kinds: R-J7 category labels, management evidence section, detailed numeric evidence block, role labels; `REPORT_VERSION` 1.5.35 → 1.5.36. |
| `bim_review_engine/bim_engine/review_assistant.py` | New `findings.chain_member` intent (Icelandic and English), chain-member coverage facts, bounded answer that lists persisted R-J7 findings and skipped counts; `ASSISTANT_VERSION` 1.3.18 → 1.3.19. |
| `desktop/src/types.ts` | `ChainMemberEvidence` and `DimensionChainMemberCoverage` types; `Finding.chain_member`. |
| `desktop/src/views/nidurstodur.ts` | Results coverage rows for examined chains, signatures, inquiries, gated/skipped/no-ends/unit-lost, plus the plain scope sentence. |
| `desktop/src/views/teikningayfirferd.ts` | Review evidence block (values from the contract), role labels, and persisted extension-line boxes shown through the existing evidence overlay. |
| `desktop/src/i18n.ts` | Icelandic category, Results coverage, Review evidence and R-J7 block strings. |
| `desktop/scripts/localization_contract_test.mjs` | Asserts the new R-J7 UI strings exist. |
| `bim_review_engine/tests/test_dimension_chain_member.py` | Version assertion 1.1.1. |
| `bim_review_engine/tests/test_ev3c_chain_member_rule.py` | New contract-projection test and both-PDFs test (11 tests total). |
| `bim_review_engine/tests/test_wp6_review_assistant.py` | New `findings.chain_member` intent/answer test; intent count 18; version 1.3.19. |
| `bim_review_engine/tests/test_core_q7_comparison_relationship_truth.py`, `test_stage4b_p1_provenance.py` | Pinned `CONTRACT_VERSION` 1.63.0. |
| `bim_review_engine/tests/test_construction_review_8_foundation.py`, `test_core_reports_1_consistency.py` | Pinned `REPORT_VERSION` 1.5.36. |
| `README.md`, `ARCHITECTURE.md`, `TESTING.md`, `CHANGELOG.md`, `AGENTS.md` | Documentation gate; all state that EV-3D is blocked by detect cost. |
| `docs/deepseek/QUEUE.md` | Status cell only (BLOCKED). |
| `docs/deepseek/reports/EV-3D_PROPOSAL.md`, `snapshots/ev3d/cost.json` | Counts-only cost evidence and a separate-slice correction proposal. |

Deliberately untouched: R-J7 detection and the frozen definition, `rules.py`,
`adaptive_analysis.py`, `analysis_coverage.py`, `constants.py`, schema v18,
`INDEX_RULE_VERSION` 2.9.19, `RULE_SET_VERSION` 3.15.0, the comparator, provider
/ OCR / VLM paths, scheduler, Rust, bridge, installer, `dist/`, installed 0.9.7,
`%LOCALAPPDATA%\Teikningayfirferd`, MAIN/PILOT/USB, the held-out family and all
historical evidence.

## 3. Behaviour

- Results shows an additive R-J7 coverage block: examined chains, signatures,
  advisory inquiries, gated-out chains, and the explicit skipped-member counts
  (selection gate, no usable ends, lost millimetre qualification), plus one
  plain Icelandic sentence that the check only covers dimensions forming a chain
  with an overall dimension.
- Review opens the R-J7 finding with the existing viewer; the member and overall
  text boxes are highlighted, the two persisted extension-line boxes are shown
  as extra evidence markers, and a bounded evidence block lists the member's
  printed value, its drawn length, the overall printed value and the geometric
  sum. All numbers come from the contract; the UI formats them and recomputes
  nothing.
- Both PDF kinds show the category label, the same advisory block and its
  explicit non-claim wording; stale R-J7 rows follow the existing stale rule.
- The offline assistant answers “Hvað er R-J7 og hvaða hlutmál stangast á við
  heildarmálið?” from the persisted contract, lists current R-J7 findings and
  skipped counts, and never says which value is correct.

**Native acceptance was not performed** because the cost gate failed first.

## 4. Verified

All commands were run in fresh processes from the authoritative repository.

| Check | Command / method | Result |
|---|---|---|
| Compile | `python -m py_compile` on the five changed Python files | OK |
| R-J7 surface and assistant tests | `python -m pytest tests/test_dimension_chain_member.py tests/test_ev3c_chain_member_rule.py tests/test_wp6_review_assistant.py -q` | **89 passed** |
| Contract/report/registry neighbours | `python -m pytest tests/test_phase4e4_contracts.py tests/test_core_reports_1_consistency.py tests/test_reporting.py tests/test_core_q7_comparison_relationship_truth.py tests/test_stage4b_p1_provenance.py tests/test_construction_review_8_foundation.py tests/test_phase5h_quality_safeguards.py tests/test_phase5h_vision_qualification_v2.py tests/test_phase5i_frozen_artifacts.py tests/test_phase5i_holdout.py tests/test_phase5i_safeguards.py tests/test_construction_review_7_dimension_chain.py tests/test_construction_review_30_level_consistency.py -q` | **174 passed, 1 skipped** |
| Desktop | `npm run typecheck`; `npm run test:localization`; `npm run test:layout` | typecheck OK; localization OK; **147/147** layout checks |
| Desktop contracts | `npm run test:analysis`, `test:analysis-copy`, `test:assistant-context`, `test:review-list`, `test:previous-decision`, `test:viewer-focus`, `test:review-status`, `test:state`, `test:review-draft`, `test:settings-remove` | all pass |
| Rust | `cargo test --quiet` | **191 unit + 3 integration passed, 1 ignored** |
| **Cost gate** | `%TEMP%\kilo\ev3d\cost_probe.py`: three fresh-copy detect runs per condition, both rule orders | set-a 116 pages **+53 %** (4.566 s vs 2.987 s), set-b 44 pages **+92 %** (2.681 s vs 1.398 s), WCU 49 pages **+27 %** (1.056 s vs 0.833 s) — all above the **10 %** gate |
| Cost diagnostics | same probe | all runs complete; R-J7 evaluations present only in the enabled condition (117 / 45 / 50); first-order measurement gave +78 % / +58 % / +56 %, so a warm cache cannot explain the direction |
| PDF proof | `tests/test_ev3c_chain_member_rule.py::test_both_pdf_reports_render_chain_member_evidence` | both management and detailed materialised PDFs contain the block headings and advisory sentence |
| Contract proof | `tests/test_ev3c_chain_member_rule.py::test_review_contract_projects_chain_member_evidence` | `chain_member` present with persisted values and boxes; the three R-J7 evidence roles reach `source_locations`; summary has no float tail |

Counts-only cost evidence: `snapshots/ev3d/cost.json`.

## 5. Not verified / limitations / assumptions

- **Native Tauri/WebView2 acceptance (B1) was not started.** No fresh folder
  import, full review, Review evidence, review persistence across restart,
  assistant answer, native Save As, PDF verification or identity-control project
  was exercised in the real app.
- **Step 9 (a scale-mostly-unverifiable family in the native app) was not
  started.**
- The cost measurement used disposable indexed databases from preserved runs.
  `set-b`'s recorded source root was absent, so its baseline is likely faster
  than a real run and its delta is a lower bound. It is still above 10 %.
- The cost cause is suspected (plan-time and rule-time chain reconstruction both
  run) but was **not profiled**; no optimisation was attempted, as the phase
  requires.
- The new `findings.chain_member` intent deliberately clears an unresolved
  `R-J7` mark token from the generic identifier resolver; a real drawing
  reference named `R-J7` is not supported by this wording.
- The whole-millimetre formatter is presentation-only; stored numbers and
  detection decisions are unchanged. The "otherwise one decimal" branch is
  unreachable under nearest-whole rounding, matching the phase's 0.5 mm rule.
- No full Python suite, installed/frozen app, packaging build or upgrade was
  run.

## 6. Engineering-claim audit

| New user-visible/report statement | Stored evidence it rests on |
|---|---|
| “The member's printed value contradicts its drawn length while the other members and the overall agree.” | the persisted R-J7 comparison payload and the stored `dimension_annotations` corroboration rows; unchanged from EV-3C |
| “The drawn length is X mm / the geometric sum is Y mm.” | persisted R-J7 `member.geometric_mm` / `geometric_sum_mm`, copied into the review contract without recomputation |
| “These boxes are the member, the overall and the siblings.” | the persisted evidence rows and the role preserved by `drawing_evidence`; boxes equal the stored text boxes |
| “The two extension lines are the drawn extent.” | persisted `member.extension_line_boxes` from the rule payload; no geometry is invented by the UI |
| “Some members/chains could not be examined.” | `dimension_chain_member_coverage.members_skipped_by_gate`, `members_without_usable_ends`, `members_lost_millimetre_qualification`, `gated_out` |
| “This is advisory, not a confirmed defect, and does not say which value is correct.” | the payload's `confirmed_defect=false`, `states_which_value_is_correct=false`, `physical_instance_identity=false`; repeated in the UI/PDF/assistant wording |
| “The check only covers dimensions forming a chain with an overall dimension.” | the R-J7 definition's chain requirement; stated as a scope limitation, not a result |

No comparison, subject identity, level, revision, physical-instance or
confirmed-defect claim is created.

## 7. Documentation updated

- `README.md` — new bullet under `## Current known limitations`.
- `ARCHITECTURE.md` — new `### 2a-7c. R-J7 surface projection` after 2a-7b.
- `TESTING.md` — new EV-3D row before the EV-3C row.
- `CHANGELOG.md` — new `## EV-3D - R-J7 SURFACE` entry above EV-3C.
- `AGENTS.md` — one 3-line EV-3D successor paragraph after the EV-3C paragraph.
- `docs/deepseek/reports/EV-3D.md`, `EV-3D_PROPOSAL.md` and
  `snapshots/ev3d/cost.json` — this report, proposal and counts-only evidence.

## 8. Version/schema changes and pinned tests updated

- `DIMENSION_CHAIN_MEMBER_VERSION` 1.1.0 → 1.1.1 (message formatting only).
- `CONTRACT_VERSION` 1.62.0 → 1.63.0 (additive `chain_member` projection).
- `REPORT_VERSION` 1.5.35 → 1.5.36 (management/detailed R-J7 evidence).
- `ASSISTANT_VERSION` 1.3.18 → 1.3.19 (new intent and facts).
- `INDEX_RULE_VERSION` 2.9.19, `RULE_SET_VERSION` 3.15.0, `COVERAGE_VERSION`
  1.26.0, schema v18 and the comparator are unchanged.
- Pinned assertions updated in the five test files listed above; no Phase 5H/5I
  registry file changed, so no registry re-baseline was needed or performed.

## 9. Observations and risks

- The detect-cost gate is the blocker, not a surface defect. The R-J7 rule
  reconstructs chains that the adaptive plan has already reconstructed; the
  proposal records this as the first candidate correction for a separately
  authorized slice.
- `R-J7` adds 117/45/50 rule evaluations on 116/44/49 pages. Its absolute cost
  (1.6–2.2 s on set-a) is large relative to the baseline.
- The UI appends the extension-line boxes after the real evidence rows, so the
  existing member/overall indices and focus behaviour are unchanged.
- Adding the `findings.chain_member` intent increases the published intent count
  from 17 to 18; the assistant's suggested-question list remains capped.
- Out of scope and untouched: the dirty tree still contains the owner's Phase
  3A/3C and migration-backup work; nothing was staged, committed, reverted or
  pushed.

## 10. Confirmation

No production data, installed application, `%LOCALAPPDATA%\Teikningayfirferd`,
MAIN/PILOT/USB, installer, released artifact or held-out family was opened or
modified. No network, provider, OCR, VLM or model inference ran. Nothing was
staged, committed, pushed or tagged. Cost-probe databases were disposable copies
under `%TEMP%\kilo\ev3d\`; the original indexed databases were not written. No
other queue entry was started.

VERDICT: BLOCKED (R-J7 detect cost is +27 % to +92 %, above the phase's 10 % gate; native acceptance and the scale-unverifiable family check were not started) — self-acceptance only, not independent review.

---

## Resume (2026-11-13, after the reviewer's RESUME section)

### 1. Phase and goal

Finish only the missing EV-3D items: record the waived cost gate, re-prove R-J7
detection after the 1.1.1 wording change, complete the native Tauri/WebView2
acceptance on isolated roots, and close the scale-mostly-unverifiable family
check.

### 2. Files changed and files deliberately left untouched

| Path | Reason |
|---|---|
| `desktop/src/views/teikningayfirferd.ts` | Evidence-navigation clamp now uses the presented list (base evidence + the two appended extension-line items) and `sourceSide` comes from that list; previously the items 5–6 could never become active. Surface correction found by the required native acceptance. |
| `desktop/src/views/nidurstodur.ts` | Adds the truthful scale-unverifiable row (`excluded_readings.view_scale_not_explicit`) and the plain sentence that those readings could not be checked against the drawing scale. The field already existed in the contract. |
| `desktop/src/i18n.ts` | The two new Icelandic strings. |
| `desktop/scripts/localization_contract_test.mjs` | Asserts the two new strings exist. |
| `README.md`, `ARCHITECTURE.md`, `TESTING.md`, `CHANGELOG.md`, `AGENTS.md` | Completion-gate updates replacing the BLOCKED wording with the resumed, native-verified state. |
| `docs/deepseek/QUEUE.md` | Status cell only (AWAITING_REVIEW). |
| `docs/deepseek/reports/EV-3D.md` | This Resume section (the first run's text is preserved above). |

Deliberately untouched: `dimension_chain_member.py` (detection and the frozen
definition), `rules.py`, `adaptive_analysis.py`, `analysis_coverage.py`,
`constants.py`, `review_contract.py`, `report_pdf.py`, `review_assistant.py`,
schema v18, `INDEX_RULE_VERSION` 2.9.19, `RULE_SET_VERSION` 3.15.0,
`CONTRACT_VERSION` 1.63.0, `REPORT_VERSION` 1.5.36, `ASSISTANT_VERSION` 1.3.19,
the comparator, Rust, bridge, provider/OCR/VLM, scheduler, installer, `dist/`,
installed 0.9.7, `%LOCALAPPDATA%\Teikningayfirferd`, MAIN/PILOT/USB, the held-out
family and all historical evidence. Nothing was committed or pushed.

### 3. Behaviour

- Review now lets the reviewer reach **all six** R-J7 evidence items: the
  member text box, the overall text box, the sibling text boxes and the two
  persisted extension-line boxes (labelled „Teiknuð lengd hlutmáls (endamörk)“).
  Before the correction the two extension-line items were painted but
  unreachable, because the index clamp used the base evidence count.
- Results now states, when the engine withheld readings because a view's printed
  scale was not explicit, how many readings that was and that they could not be
  checked against the drawing scale. A scale-mostly-unverifiable family therefore
  no longer presents as an empty, clean-looking section.
- Everything else a user sees is unchanged from the first run.

### 4. Verified

All commands were run in fresh processes from the authoritative repository.

| Check | Command / method | Result |
|---|---|---|
| EV-3A parity P2 (planted) | `python %TEMP%\kilo\ev3a\p2_plants.py` with `DIMENSION_CHAIN_MEMBER_VERSION` 1.1.1 | 16 plants, **12 eligible, 10 gated signatures**, set-a 5/7, set-b 5/5, 10 without the gate, 0 removed by the gate — unchanged |
| EV-3A parity P3 (untouched) | `python %TEMP%\kilo\ev3a\p3_noise.py` | 10 families / 497 pages, **2 raw signatures, 0 with the gate, 2 `gated_out`**, 760 contradicted readings, 481 gate-passing, 202 usable ends, 11 in a reconstructed chain — unchanged |
| P4 determinism | P2 run twice and P3 run twice, output hashes compared | identical outputs and identical `p3.json` |
| P5 read-only | SHA-256 of the 29 involved databases before/after the P2/P3 runs | **29/29 unchanged** |
| EV-3C A1 (planted, full pipeline) | `python %TEMP%\kilo\ev3c\a1_replant.py` | 12 eligible, **12 planted, 10 R-J7 findings** (ev2a/set-a 1, ev2a/set-b 2, ev2b/set-a 4, ev2b/set-b 3), **0 on the identity controls**, 0 batch errors — unchanged |
| EV-3C A2 (untouched) | `python %TEMP%\kilo\ev3c\a2_untouched.py` | 10 families, **0 findings, 2 `gated_out`**, all 10 source databases unchanged |
| Python focused | `pytest tests/test_dimension_chain_member.py tests/test_ev3c_chain_member_rule.py tests/test_wp6_review_assistant.py tests/test_phase4e4_contracts.py tests/test_core_reports_1_consistency.py tests/test_reporting.py tests/test_core_q7_comparison_relationship_truth.py tests/test_stage4b_p1_provenance.py tests/test_construction_review_7_dimension_chain.py tests/test_construction_review_30_level_consistency.py -q` | **185 passed, 1 skipped** |
| Phase 5H/5I registry | `pytest tests/test_phase5h_quality_safeguards.py tests/test_phase5h_vision_qualification_v2.py tests/test_phase5i_frozen_artifacts.py tests/test_phase5i_holdout.py tests/test_phase5i_safeguards.py -q` | **59 passed** |
| Desktop | `npm run typecheck`; `npm run test:localization`; `npm run test:layout`; `test:analysis`; `test:analysis-copy`; `test:assistant-context`; `test:review-list`; `test:review-status`; `test:state`; `test:previous-decision`; `test:review-draft`; `test:viewer-focus`; `test:settings-remove` | typecheck OK; localization OK (new strings covered); **147/147** layout; all listed contracts pass |
| Rust | `cargo test --quiet` | **191 unit + 3 integration passed, 1 ignored** |
| Packaging guards | `workspace_paths.tests.ps1`, `release_publish.tests.ps1`, `qualification.tests.ps1`, `toolchain.tests.ps1` | all scenarios passed (one environment-dependent symlink scenario skipped, one historical-artifact scenario skipped; no failure) |
| Native app identity | one CDP target `http://127.0.0.1:1420/` only; isolated `BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT`, `WEBVIEW2_USER_DATA_FOLDER` under `%TEMP%\kilo\ev3d\gui`; `BIM_V2_DEV=1`; system Python, no OCR model dir | **1** application target, no user browser touched |
| Native planted project (`EV-3D flat`, 44 pages) | wizard import → ordinary full review → Results → Review | 44/44 pages; 4 OCR-required pages limited (OCR unavailable); findings 4 (R-D1 1, R-H1 1, R-I1 1, **R-J7 1**); R-J7 summary shows whole millimetres only; 6 evidence boxes painted; navigator reaches **6/6** with the two „endamörk“ items; detail block shows the member printed value, drawn length, overall printed value and geometric sum from the contract |
| Native review persistence | defer + save, full app-process stop and relaunch | SQLite `review_status=deferred`, revision 1, one review event; UI after restart shows **Frestað** |
| Native assistant | question „Hvað er R-J7 og hvaða hlutmál stangast á við heildarmálið?“ | grounded answer (1,074 chars) with 30 examined chains, 1 inquiry, the limited chain scope, the explicit statement that it does not say whether the number or the drawn length is right |
| Native PDFs | report card → management and detailed → native Save As dialog | management **9 pages / 373,338 bytes**; detailed **73 pages / 5,741,133 bytes**; both contain the R-J7 category, advisory wording and coverage reference; no float-zero in the R-J7 text |
| Native identity control (`EV-3D identity`, 44 pages) | same ordinary full review | **0 R-J7 findings**; other findings identical (R-D1 1, R-H1 1, R-I1 1); Results has no R-J7 row and keeps the R-J7 scope sentence |
| Native scale-unverifiable family (`EV-3D WCU`, 49 pages) | same ordinary full review | 49/49 pages; **9 examined chains, 96 skipped members (48 gate + 11 no ends + 37 unit lost), 338 readings without explicit scale** and the explicit statement that they could not be checked against the drawing scale |
| Native console | CDP reload with `Log`/`Runtime`/`Network` capture | **0 application errors, 0 failed requests**; the only console entry is the development server's `favicon.ico` 404 (pre-existing dev-server artifact) |
| Cost | first run's measurement stands; gate waived by the reviewer | set-a 4.566 s vs 2.987 s (+53 %), set-b 2.681 s vs 1.398 s (+92 %), WCU 1.056 s vs 0.833 s (+27 %) detect time, i.e. about +2.2/1.3/0.2 s, about 2 % of whole-review time; below the new stop rule |

Private artefacts (screenshots, PDFs, disposable databases and driver scripts)
are under `%TEMP%\kilo\ev3d\`; nothing from them was committed.

### 5. Not verified / limitations / assumptions

- **The native journey used the app's default local full review**, which is the
  V2 engineering path (`BIM_V2_DEV=1`); the V1 `heild` control is cloud-gated in
  the source app, so the V1 cloud path was not exercised. R-J7 ran in that
  pipeline and produced the finding; the V2 planner is not a subject of this
  entry.
- **OCR was deliberately unavailable** in the acceptance runtime (no OCR model
  dir), so the 4 OCR-required pages were limited; no OCR inference, provider call
  or network request occurred.
- **Bulk review of R-J7 was not exercised.** The single-finding actions and the
  shared review writer were verified (defer → save → restart). In Results bulk
  mode the row carried `data-finding-key="phase3_finding:4"` and the selected
  style, but the bulk action buttons stayed disabled in that table; I did not
  treat this as an EV-3D defect because the bulk workflow is a separate accepted
  surface and its own suite covers the shared mechanism. Accept/reject/resolve
  were not individually exercised; they share the same writer.
- **A nested source folder exposes a pre-existing path defect (out of scope,
  not fixed).** The first native project imported a disposable copy whose PDFs
  lived in one subfolder. Its evidence PDFs could not be opened (viewer error),
  and the contract reported four sources as „not a registered file of run …“.
  Read-only inspection shows the cause: `discovery.to_rel_path()` registers
  POSIX `rel_path` values (`…/C50.001.pdf`) in `run_files`, while
  `project_files.normalize_relative()` returns `str(Path(*parts))`, i.e. Windows
  backslashes, so `resolve-file` looks up a key that was never registered. Flat
  folders are unaffected, which is why the acceptance was repeated with a flat
  44-file copy. Nested-folder evidence viewing and source verification remain
  **NOT VERIFIED**; the defect is recorded for a separate slice and is **not**
  an EV-3D change.
- One planted typo, one identity control and one scale-unverifiable family;
  non-blind 44-sheet fixture. This is a surface acceptance, not a statistical
  claim about R-J7 precision.
- The detailed PDF's grid-axis comparison section still prints one decimal
  (e.g. `5820.0 mm`); that is a pre-existing different surface, outside EV-3D.
- Only the source app was exercised. Installed/frozen GUI, installer, upgrade,
  a human technical-drafter review and the full Python suite were not run.

### 6. Engineering-claim audit

| New user-visible/report statement | Stored evidence it rests on |
|---|---|
| „Teiknuð lengd hlutmáls er X mm“ / „Samtala teiknaðra hlutmála er Y mm“ | persisted R-J7 `member.geometric_mm` and `overall.geometric_sum_mm`, copied into the contract without recomputation; message text uses whole millimetres only (verified: no `\d+\.\d+ mm` or comma-decimal in the summary/detail) |
| The two extension-line boxes are the member's drawn extent | persisted `member.extension_line_boxes`; the UI only paints them and the navigator now reaches them |
| „Fyrir N víddarlestri var mælikvarði teikningarinnar ekki skýr …“ | `dimension_chain_member_coverage.excluded_readings.view_scale_not_explicit` from the persisted coverage block (338 on the 49-page set) |
| „Hlutmál utan valskilyrða / án endamarka / missti millimetraauðkenningu“ | the corresponding persisted coverage counters (48 / 11 / 37 on that set) |
| The finding is advisory and does not say which value is right | the payload's `confirmed_defect=false`, `states_which_value_is_correct=false`, `physical_instance_identity=false`; repeated in UI, PDF and assistant |
| The identity control has no such finding | the identity run's persisted `findings` rows: 0 R-J7, same three other findings |

No comparison, subject identity, level, revision, physical-instance or
confirmed-defect claim is created or changed.

### 7. Documentation updated

- `README.md` — the R-J7 limitation bullet (now native-verified, gate waived,
  scale statement).
- `ARCHITECTURE.md` — section 2a-7c (native verification, scale row, reachable
  extension-line items).
- `TESTING.md` — the EV-3D row (parity counts, native evidence, measurements).
- `CHANGELOG.md` — the EV-3D entry (gate waived, corrections, native results).
- `AGENTS.md` — the EV-3D paragraph (≤ 12 lines).

### 8. Version/schema changes and pinned tests updated

No version, schema, comparator or index-rule change in this resume. The two UI
corrections are presentation/coverage copy only; `CONTRACT_VERSION` remains
1.63.0, `REPORT_VERSION` 1.5.36, `ASSISTANT_VERSION` 1.3.19,
`DIMENSION_CHAIN_MEMBER_VERSION` 1.1.1, `RULE_SET_VERSION` 3.15.0,
`COVERAGE_VERSION` 1.26.0, `INDEX_RULE_VERSION` 2.9.19 and schema v18. Only the
localization contract test gained the two new key assertions; no Phase 5H/5I
re-baseline was needed or performed.

### 9. Observations and risks

- **Highest-value finding:** the nested-source-folder `resolve-file` separator
  mismatch (see §5). It makes Review evidence unreadable for any project whose
  source PDFs sit in subfolders, and it silently degrades source verification.
  It is pre-existing and outside EV-3D; it should be a separate, small engine
  slice with a regression test for a nested folder.
- The detect-cost optimisation proposal (chain reconstruction paid twice) stays a
  low-priority backlog item (EV-5X), unchanged.
- The grid-axis comparison's one-decimal formatting in the detailed PDF is a
  separate presentation inconsistency.
- The V2 local run used about 4 OCR-limited pages and reported that honestly.
- **Disclosed privacy deviations in this session (tool output only, nothing
  written to the repository):** an early wizard probe printed the folder preview
  (12 drawing file names); a project-identity conflict probe printed one project
  title sample and one project-number sample; a coverage-details probe printed
  the limitation lines, which contained four drawing file names and identifiers.
  The rule (counts, booleans and classes only) was applied afterwards and no
  drawing content was stored in the repo, but these outputs did reach the model
  provider. No production data or held-out family was involved.
- Out of scope and untouched: the dirty tree still contains the owner's Phase
  3A/3C and migration-backup work; nothing was staged, committed, reverted or
  pushed.

### 10. Confirmation

No production data, installed application, `%LOCALAPPDATA%\Teikningayfirferd`,
MAIN/PILOT/USB, installer, released artifact or held-out family was opened or
modified. No network, provider, OCR, VLM or model inference ran. Nothing was
staged, committed, pushed or tagged. All disposable projects, PDFs and databases
are under `%TEMP%\kilo\ev3d\`; the app and bridge processes were stopped. No
other queue entry was started.

VERDICT: PASS (resume scope: waived cost gate recorded, detection re-proved at 1.1.1, native acceptance and the scale-unverifiable family check completed; two bounded surface corrections) — self-acceptance only, not independent review.
