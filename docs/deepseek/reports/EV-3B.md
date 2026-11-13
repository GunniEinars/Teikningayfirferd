# EV-3B — One untuned run of the frozen chain-member definition on the held-out family

## 1. Phase and goal

Run the frozen EV-2A..EV-2D-F chain-member contradiction definition, unchanged and exactly once, on
the authorized held-out family (OWNER-3), indexing it natively into a disposable root, and report
counts only so the untuned false-signature denominator is known.

## 2. Files changed and files deliberately left untouched

| Path | Reason |
|---|---|
| `snapshots/ev1/results_3b.json` | **New.** Counts only: index census, production R-J1 context counts, the shadow counts block, chain classes, refusal/exclusion classes and the trial denominator. No drawing text, identifier text, values, paths or file names (verified by string scan). |
| `docs/deepseek/reports/EV-3B.md` | **New.** This report. |
| `docs/deepseek/QUEUE.md` | Status cell only (`READY` → `IN_PROGRESS`; then `AWAITING_REVIEW`). |

Deliberately untouched: every production Python file, the EV-3A shadow module
(`dimension_chain_member.py`) and wrapper (`chain_member_shadow.py`) — used exactly as accepted,
not edited — every test, schema, flag, rule/version constant, documentation file, `CHANGELOG.md`,
`TESTING.md`, `ARCHITECTURE.md`, `AGENTS.md`, `dist/`, all existing `snapshots/` evidence, the
bridge/desktop/Rust shell, installed 0.9.7 and `%LOCALAPPDATA%\Teikningayfirferd`, MAIN/PILOT/USB,
provider/OCR/VLM/network paths, and the source drawing folder (only read to copy).

## 3. Behaviour

None: measurement only. No user-visible behaviour, API, finding, comparison, subject, review row,
contract, PDF, assistant answer, schema or version changed. Nothing was wired.

### Frozen definition (by reference)

The definition is the EV-3A one, used unchanged: production `_eligible_reading` with only the two
value-coupled conditions released (`status` not restricted to `supported`, value-derived
`scale_agreement` supplied as true); value-free extent from `termination_json.ends` (two
`extension_line` entries, perpendicular within 0.6 pt in `termination_json.coordinate_orientation`;
selected boundaries only as fallback); signature = one reconstructed chain with exactly one
`contradicted` member, all others and the overall `corroborated`, the overall drawn geometry equal
to the geometric sum within production tolerances, and the contradicted member's geometric length
restoring the printed overall within the production band; gate =
`candidate_selection.plausible_geometry_count == 1` and `geometry_stable is True`.

### Freeze evidence (step 1)

| File | SHA-256 before | SHA-256 after |
|---|---|---|
| `bim_review_engine/bim_engine/dimension_chain_member.py` | `36FFE2B1B873B257EE29F51864198274EB122ACDB15D3E16A7FC647100A292AF` | identical |
| `bim_review_engine/tools/chain_member_shadow.py` | `453AA34DDA985A8EF2CFE76D1848D79224BEF542500E71FF6B64A28C9FEBC3F8` | identical |
| `bim_review_engine/bim_engine/dimension_chain.py` | `7AA8017FC27364B401B764065A0B9FDAFBDE0915326F61EB000C80EFDDDEFB98` | identical |
| `bim_review_engine/bim_engine/dimension_annotations.py` | `753C8CC3B81751F457CCE4F81D129DFF2F060EB2667B55DD589AD041EDCDC64E` | identical |

Repository HEAD at the run: `4a8ac7002379d6535e517f7302cf0eddd49e9a11`.

### Index (step 2)

Production pipeline, native only, from a copy under `%TEMP%\kilo\ev3b\heldout\src\` into a fresh
disposable data root: `scan` → `pipeline --step extract` → `index` → `detect
--native-dimension-comparison` → `run-status`, the same profile and flags as EV-0A. No OCR, no
provider, no VLM, no network.

| Measure | Count |
|---|---|
| PDFs | 6 |
| Pages | 35 |
| Native-text pages / raster pages | 25 / 10 |
| Pages carrying dimension annotations | 4 |
| Dimension annotations | 189 |
| — status | 176 `ambiguous`, 6 `observed`, 7 `refused`, **0 `supported`** |
| — kind | 184 `linear_dimension`, 5 `unclassified_numeric_annotation` |
| — `scale_agreement` true | **0 of 189** |
| — view scale | 143 `explicit`, 46 `unresolved` |
| — unit | 1 `explicit_metric_value_unit`, 137 `inferred_construction_mm_convention`, 51 `unresolved` |
| Run status | `completed` (0 run errors; 25 pages `extracted`, 10 `alternative_required`) |
| Comparisons / visual findings / rule findings | 0 / 0 / 2 |
| Provider responses / OCR lines | 0 / 0 |
| Wall time (per step, includes process start) | scan 0.88 s, extract 13.94 s, index 6.24 s, detect 1.17 s (≈22.2 s total) |

The 10 non-native pages were recorded `alternative_required` and were **not** OCR'd.

### Shadow run (steps 3–5) — the single authorized run

One invocation of the accepted wrapper, exit 0, counts only:

| Count | Value |
|---|---|
| Readings included | 130 |
| Chains examined | 2 |
| All-members-agree chains | 0 |
| Contradicted readings | 117 |
| Gate-passing contradicted readings | 108 |
| With usable ends | 100 |
| In a reconstructed chain | **4** |
| In a reconstructed chain, with usable ends | 4 |
| Signature without the gate | **0** |
| `gated_out` | 0 |
| Signature with the gate | **0** |
| Chain classes | `two_or_more_contradicted` 2; every other class 0 |
| Refused | `single_member_run_not_a_chain` 67, `no_parallel_overall_dimension` 22 |
| Excluded readings | `unit_not_millimetre` 47, `two_real_terminations_missing` 7 |

Cross-checks against persisted rows (counts only): 184 native linear annotations − 47 excluded for
non-millimetre unit − 7 excluded for missing terminations = 130 included; 124 persisted
`contradicted` linear rows, of which 117 fall inside the included set; 141 rows carry gate counts
`plausible_geometry_count=1, geometry_stable=True`, and 108 of the included contradicted readings
pass the gate.

### Denominator (step 4)

**The held-out family exercises the check on 4 trials; this is NOT a validation of the
false-signature rate.** The rule-of-three 95 % upper bound on the false-signature rate is
**3 / 4 = 75 %**. This is below the 10-trial floor stated in the phase, so the phase's own caution
applies verbatim.

Context only: the production R-J1 rule completes **0** chains on this family (0 eligible readings,
0 pages examined by R-J1), because no annotation reached `supported`. That is the ordinary
consequence of the 0-of-189 scale agreement and 176 ambiguous rows, not an R-J1 failure.

### Signature with the gate (step 5)

None: 0 signatures with or without the gate, and 0 `gated_out`. The private detail file was created
by the wrapper at `%TEMP%\kilo\ev3b\detail_heldout.json` and contains 0 records; it was not opened.
No chain is classified as a typo or a defect, and nothing needs human adjudication from this run.

## 4. Verified

| Check | Command / method | Result |
|---|---|---|
| Freeze hashes | `Get-FileHash -Algorithm SHA256` on the four files, before and after | 4/4 identical; values in §3 |
| Index | `bim_bridge.py scan`, then `pipeline` for steps `extract`, `index`, `detect --native-dimension-comparison`, then `run-status` | exit 0 each; run `completed`; 6 files, 35 pages, 0 errors |
| Page census | EV-0A's accepted `snapshots/ev0/tools/ev0_census.py` `directory_census` imported read-only | 6 PDFs, 35 pages, 25 native, 10 raster, 0 read errors |
| Persisted counts | read-only SQLite (`mode=ro`) over the disposable database | annotations/status/kind/scale/unit/comparisons/findings/provider/OCR as in §3 |
| Production R-J1 context | read-only `dimension_chain.detect_dimension_chains` through a `.conn` adapter | 0 pages examined, 0 eligible readings, 0 chains, 0 disagreements |
| Shadow | `python tools/chain_member_shadow.py --data-root <disposable> --detail-out %TEMP%\kilo\ev3b\detail_heldout.json` | exit 0, 0.70 s, counts in §3; **run exactly once** |
| Consistency | arithmetic cross-checks above | 130 = 184 − 47 − 7; 117 of 124 persisted contradicted rows included; 108 of 141 gate-passing rows contradicted |
| Results file | `ConvertFrom-Json` parse and string scan for `USK`, `.pdf`, `\\`, `run-`, `C:\`, `TEMP`, `detail_` | parses; 0 matches for every forbidden string |
| Tree state | `git status --porcelain` on the four frozen files plus the EV paths | four frozen files unmodified (two are EV-3A untracked files, two tracked and clean); only new EV-3B files plus existing untracked docs |

No test suite was run: no source, tool or test changed. The EV-3A shadow was used as accepted.

## 5. Not verified / limitations / assumptions

- **Denominator.** 4 trials; the rule-of-three bound is 75 %. This run cannot distinguish a low
  false-signature rate from a high one. It also cannot detect a rate below roughly 50 % with any
  confidence.
- **The check is barely exercised on this family by construction.** No chain has all members
  agreeing (0), and both reconstructed chains have two or more contradicted members, so the
  one-contradicted-member signature cannot occur there. The 0-signature result is therefore mostly
  a statement about the family's evidence shape, not about the definition's precision.
- **Why so little context.** All 189 native annotations are value-disagreeing with their drawn
  spans (`scale_agreement` true on 0), 176 are `ambiguous`, and no row is `supported`. Under the
  production gate R-J1 has 0 eligible readings. Whether this is a property of the drawing set or of
  the indexer's scale/value convention on it was not investigated (out of scope and outside
  counts-only evidence).
- **Coverage.** 10 of 35 pages are raster and were not OCR'd (not authorized); only 4 pages carry
  annotations. The result covers the native part of one family only.
- **Untuned** means the gate was never chosen or adjusted on this family in the EV track. The
  family is named in earlier project documentation (CR4) as a declared held-out case, so this run
  is not evidence that the bytes were never seen by any earlier project activity; it is evidence
  that the frozen definition had not been tuned on them.
- The shadow intentionally releases two value-coupled production filters, which is why 130 readings
  are included while production has 0 eligible readings. The two numbers measure different
  populations and must not be compared.
- Per-step wall times include interpreter startup; a single indexing run was made.
- No human adjudication exists for the 2 reconstructed chains, and none is claimed.

## 6. Engineering-claim audit

No new user-visible or product-report statement exists; nothing is wired, persisted or shown.

| Statement in this report / `results_3b.json` | Stored evidence |
|---|---|
| "The family was indexed natively, 35 pages, 25 native / 10 raster" | `runs`/`run_files`/`run_pages` rows of the disposable run plus the EV-0A census helper's PyMuPDF page text-length test; counts only |
| "189 annotations, 176 ambiguous / 6 observed / 7 refused / 0 supported" | persisted `dimension_annotations.status` for the run |
| "0 of 189 scale agreement" | persisted `dimension_annotations.scale_agreement` |
| "Shadow included 130 readings, examined 2 chains, 117 contradicted, 108 gate-passing, 4 in a chain, 0 signatures" | the shadow's own counts over persisted `dimension_annotations.evidence_json`, `termination_json`, `candidate_selection` and `measurement_corroboration` |
| "Production R-J1 completes 0 chains" | read-only `detect_dimension_chains` over the same persisted rows |
| "No provider or OCR activity" | `visual_model_responses` and `ocr_lines` are 0 in the disposable database |
| "The untuned figure rests on 4 trials" | `in_reconstructed_chain = 4`; rule-of-three arithmetic |

No finding, comparison, subject, authority tier, question or review decision was created. The
report never states which value, if any, is correct.

## 7. Documentation updated

None. The phase's allowed-file list forbids documentation changes and this phase changes no
behaviour, version or requirement, so the documentation gate in WORKFLOW.md §4.8 does not apply.
Only the report, the counts-only results file and the queue status cell were written.

## 8. Version/schema changes and pinned tests updated

None. `DIMENSION_CHAIN_MEMBER_VERSION` remains 1.0.0 (defined in the untouched new module); no
schema, migration, `INDEX_RULE_VERSION`, rule-set, contract, coverage, report, assistant or PDF
version changed. No pinned test string was touched and no test was edited.

## 9. Observations and risks

- **What this gives EV-3C/EV-3D.** The untuned false-signature figure deserves **little weight**:
  N = 4 and a 75 % rule-of-three ceiling. Zero gated signatures were observed, so there is nothing
  to adjudicate before release; the absence of a signature at N = 4 is consistent with the EV-3A
  figures but does not independently confirm them. This informs wording and coverage honesty, not
  whether the check may be built (the owner decided on 2026-11-13 to build it for real value).
- **Coverage is the real signal here.** This family looks like a case where nearly every native
  reading is value-disagreeing or unit-unresolved, so the chain check has almost no corroborated
  context and the production chain rule finds no chain at all. That strengthens the EV-3C design
  requirement to count members the check could not examine and to present that as partial coverage,
  rather than implying a complete chain review.
- **Unit qualification is a dominant limiter** on this family: 47 of 184 native linear readings were
  excluded as `unit_not_millimetre`, and 51 rows carry `unit_status=unresolved`. This is consistent
  with the EV-2B/EV-2D unit-loss misses and is not new.
- **No defect in the shadow module or wrapper was observed**; neither was edited and the run was not
  repeated.
- Out of scope and untouched: the dirty working tree (PHASE 3A/3C and other owner work) was
  preserved; nothing was staged, committed or reverted.

## 10. Confirmation

The held-out family was copied and indexed **once** into `%TEMP%\kilo\ev3b\heldout\`, and the
frozen shadow was run **once**; it was not re-indexed or re-run. No production data, installed
application, installed database, MAIN/PILOT/USB artifact or other protected path was opened or
modified. No network call, provider request, OCR inference, VLM or model ran. No installer was
built or installed. Nothing was staged, committed, pushed or tagged. The four frozen source files
are byte-identical before and after. No other queue entry was started, and no status other than
EV-3B's was edited.

VERDICT: PASS — self-acceptance only, not independent review.
