# Work queue (state file)

**Bootstrap prompt — the same every time, paste it as the first message of a new DeepSeek
session:**

```
Work in C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða.
Read docs/deepseek/WORKFLOW.md completely, then docs/deepseek/QUEUE.md. Execute the first
queue entry whose Status is READY, following its phase file exactly and the manual's rules.
When finished: write the report to the path in the queue, set that entry's Status to
AWAITING_REVIEW (or BLOCKED), and stop. Do not start any other entry. Do not set ACCEPTED or READY.
```

Statuses: `READY` (reviewer released it) · `IN_PROGRESS` · `AWAITING_REVIEW` (agent done) ·
`NEEDS_FIX` (reviewer ordered a fix; a `<ID>-F` entry exists) · `ACCEPTED` · `BLOCKED` ·
`WAITING` (prompt written, depends on another entry) · `PLANNED` (no prompt yet; depends on a
gate) · `PARKED` · `OWNER` (owner action, not for the agent).
Only the reviewer sets `ACCEPTED`, `READY`, `NEEDS_FIX`, `WAITING`, `PLANNED`, `PARKED`.

Plan context: `docs/TEIKNINGAYFIRFERD_ENGINEERING_VALUE_PLAN.md` (product thesis and gates) and
`docs/TEIKNINGAYFIRFERD_PRODUCT_IMPROVEMENT_ROADMAP.md` (older roadmap; superseded where the
value plan says so). Track `EV` = engineering value. Source-only work so far is uncommitted.

| ID | Title | Status | Depends | Phase file | Report | commit |
|---|---|---|---|---|---|---|
| EV-0A | Inventory of real sets + native indexing into %TEMP% (counts only) | ACCEPTED | — | phases/EV-0A_inventory_and_index.md | reports/EV-0A.md | no |
| EV-0B | Printed-identity census + synthesis (yield gap) | ACCEPTED | EV-0A accepted | phases/EV-0B_census_and_synthesis.md | reports/EV-0B.md | no |
| EV-1A | Feasibility of in-place printed-value edits (mutation tooling) | ACCEPTED | EV-0B accepted | phases/EV-1A_mutation_feasibility.md | reports/EV-1A.md | no |
| EV-1B | Mutation ledger + harness + results (recall / blindness / noise) | ACCEPTED | EV-0B, EV-1A accepted | phases/EV-1B_ledger_harness_results.md | reports/EV-1B.md | no |
| EV-1C | Diagnose EV-1B misses, engine-confirmed labels, contradiction shadow count | ACCEPTED | EV-1B accepted | phases/EV-1C_diagnose_and_shadow_count.md | reports/EV-1C.md | no |
| EV-1C-F | Fix R-J1 plants (realised delta), re-plant in the admissible window, strict R-J6, correct the report | ACCEPTED | EV-1C reviewed | phases/EV-1C-F_rj1_replant_and_corrections.md | reports/EV-1C-F.md | no |
| EV-G1 | Gate: reviewer reads EV-0B + EV-1B + EV-1C + EV-1C-F and chooses the next pillar | ACCEPTED | EV-1C-F accepted | decision in log (2026-11-13) | — | — |
| EV-2A | Chain-localised contradiction: is a large single-segment typo separable? (read-only shadow count + planted typos) | ACCEPTED | EV-G1 | phases/EV-2A_chain_localised_contradiction.md | reports/EV-2A.md | no |
| EV-2B | Targeted chain-member plants (3 %-100 %) and per-plant drift of extent/qualification | ACCEPTED | EV-2A | phases/EV-2B_targeted_plants_and_drift.md | reports/EV-2B.md | no |
| EV-2C | Can a typo'd chain member be placed back in its chain from persisted alternative extents? (read-only) | ACCEPTED | EV-2B | phases/EV-2C_recover_drifted_members.md | reports/EV-2C.md | no |
| EV-2D | Rebuild the chain from persisted extension-line geometry (value-free), re-measure recall and noise (read-only) | ACCEPTED | EV-2C | phases/EV-2D_extent_from_persisted_terminations.md | reports/EV-2D.md | no |
| EV-2D-F | Fix the coordinate-frame error in ends_extent, re-measure recall, noise and population | ACCEPTED | EV-2D reviewed | phases/EV-2D-F_coordinate_frame_fix.md | reports/EV-2D-F.md | no |
| EV-3A | Chain-member contradiction: inert production-code shadow with parity gates (no finding, no wiring) | ACCEPTED | EV-2D-F | phases/EV-3A_chain_member_shadow.md | reports/EV-3A.md | no |
| EV-3B | One untuned run of the frozen chain-member definition on the held-out family (counts only) | ACCEPTED | EV-3A accepted + OWNER-3 | phases/EV-3B_heldout_single_run.md | reports/EV-3B.md | no |
| EV-3C | R-J7 chain-member contradiction: engine integration through the existing rule/finding lifecycle (advisory inquiry, bounding-box evidence, coverage truth) | ACCEPTED | EV-3B reported | phases/EV-3C_rj7_engine_integration.md | reports/EV-3C.md | no |
| EV-3D | R-J7 surface: Results, Review evidence, both PDFs, assistant, native acceptance | ACCEPTED | EV-3C accepted | phases/EV-3D_rj7_surface_and_native_acceptance.md | reports/EV-3D.md | no |
| EV-4A | View-scale versus its own dimensions: read-only shadow count + planted scale changes + owner locator | AWAITING_REVIEW | EV-3B reported | phases/EV-4A_view_scale_vs_dimensions.md | reports/EV-4A.md | no |
| EV-5A | Planted-error recall matrix across non-chain classes (answers OWNER-2 'known miss' by measurement) | ACCEPTED | EV-4A accepted | phases/EV-5A_planted_error_recall_matrix.md | reports/EV-5A.md |
| EV-4B | Scale-attribution yield: how much recall do wrong view-to-scale attributions cost (read-only shadow) | ACCEPTED | EV-4A accepted | phases/EV-4B_scale_attribution_yield.md | reports/EV-4B.md |
| EV-6A | Dimension checkability funnel: where do printed dimensions stop being checkable (read-only measurement) | ACCEPTED | EV-4B accepted | phases/EV-6A_dimension_checkability_funnel.md | reports/EV-6A.md |
| EV-6B | Annotated private crops (tick-terminated, contradicted, not-a-dimension) for reviewer adjudication | ACCEPTED | EV-6A accepted | phases/EV-6B_overlay_samples_for_reviewer.md | reports/EV-6B.md |
| EV-7A | Evidence overlays of the REAL findings on untouched sets, for reviewer precision adjudication (answers OWNER-2 'does anything read wrong') | ACCEPTED | EV-6B accepted | phases/EV-7A_real_findings_precision_samples.md | reports/EV-7A.md |
| EV-8A | Blind intake of new public drawing sets in every discipline (burðarþol, lagnir, loftræsting, rafmagn, arkitekt, brunahönnun, civil, scans): does the unchanged app work on unseen drawings? (owner-authorised limited downloads) | ACCEPTED | EV-7A accepted | phases/EV-8A_blind_intake_corpus.md | reports/EV-8A.md |
| EV-9A | Rule-layer precision fixes (PRODUCTION): R-I1 nested/overall extents, R-D1 placeholder target, R-E2 non-drawing field labels, R-D2 'could not check', R-J6 stray evidence box (investigate) | READY | EV-8A accepted | phases/EV-9A_rule_layer_precision_fixes.md | reports/EV-9A.md |
| EV-9B | Title-block truth sheet: 120 stratified pages prepared (read-only) for reviewer labelling; sealed families excluded | PLANNED | EV-9A accepted | phases/EV-9B_titleblock_truth_sheet.md | reports/EV-9B.md |
| EV-9C | Inert shadow title-block reader scored against the reviewer-labelled truth table (number, title, revision, project scored separately) | PLANNED | EV-9B labelled by reviewer | (reviewer writes) | — |
| EV-9D | Page role for text documents (registers, specification books): no dimension annotations; touches indexing and 5H/5I baselines | PLANNED | EV-9A accepted | (reviewer writes) | — |
| EV-9E | Project/discipline scoping of R-E1 and R-H1 (after the identity layer is settled) | PLANNED | EV-9C | (reviewer writes) | — |
| OWNER-4 | Second blind intake: fresh owner yes, link-checked source list, one project per family enforced, seal drawn before first run; needed to PROMOTE EV-9C/9E to production | OPEN | OWNER | (reviewer writes) | — |
| OWNER-3 | Authorize ONE held-out-family run of the frozen chain-member definition (burns the held-out; run only after EV-3A parity passes) | DONE | EV-3A | - | - | - |
| OWNER-1 | Authorize a commit checkpoint of the dirty tree (reviewer will not commit without it) | DONE (granted 2026-11-13: commit, push, tag; reviewer decides timing) | — | — | — |
| OWNER-2 | Judge existing real outputs: R-J6 13-09 vs 13-07 (-20 mm), R-I1 80 vs 140 mm at C50.344, 4 project-number inquiries (03076 vs 17184); name one known miss; say whether earlier drawing issues exist in the workflow | OWNER | — | — | — | — |
| DOC-1 | Slim AGENTS.md (move per-slice history to docs/history, keep <= ~200 lines, verify nothing is lost) — needs owner approval; AGENTS.md is ~290 KB and probably loaded into every session | DONE | OWNER approval | (reviewer writes) | — | — |
| 3C-3 | Bulk confirm of previous-decision candidates (accepted/deferred only) | PARKED | — | (prompt in conversation history) | — | no |
| EV-2+ | Evidence-backed pillars chosen at EV-G1: eiginleikayfirlýsingar og töflur (P2), teikningaskrá (P1), breytingastýring útgáfa (P4), staðfest tengsl (P5), skuggatalning veikra tengsla -> owner decision D1, PILOT with a drafter | PLANNED | EV-G1 | (reviewer writes) | — | — |

## Log (reviewer appends one line per decision)

- 2026-11-12: Phases 1A, 1B, 1B-R, 1V, 1S, 1C, 1D, 2A, 3.0, 3A, 3A-F, 3C-1, 3C-2 accepted in
  conversation (source-only, uncommitted, self-accepted, not independently reviewed). EV track created.
- 2026-11-12: EV-0A ACCEPTED by reviewer (report + inventory.json checked: counts only, no file
  names, held-out absent, figures agree with AGENTS.md: SET-A 24 comparisons, SET-B 18, 0 provider/OCR
  rows). Findings that change later phases: SET-B IS present (44 PDFs, Downloads zip); 11 of 18
  corpus families are raster-only (0 native pages) and cannot be censused natively; NO strict
  drawing-register page exists on any real set (2 structural table-like candidates: SET-A, WCU) so
  the register check (P1) is NOT evidence-backed; SET-A and SET-B have 0 shared identifiers (no
  duplicates); only USK23070155, USK24020089 and WCU share identifiers. EV-0B released.
- 2026-11-12: EV-0B ACCEPTED by reviewer (report, census.json privacy scan, test re-run: 1 passed). Findings:
  43 current comparisons, ALL equal (0 different); 38 current findings, 35 documentary; subject association is
  the binding constraint (4,240 supported annotations without a printed mark); consistent schedule/level checks
  are not persisted per identity (use completed_checks, not compared_today); property statements 12 comparable
  identities but only concrete cover has a comparison path, and a concrete class/steel grade differs legitimately
  per element, so P2 value is a type-level declaration check, not a dimension-error detector. Reviewer DISAGREES
  with the report's ranking of P5 (reviewer-confirmed links) as first: references are navigation-only and the census
  names subject identity, not links, as the bottleneck; ranking is deferred to EV-G1 after EV-1B measures recall.
  Disclosed privacy deviation (probe printed <=12-char identifier prefixes, no drawing numbers/titles/names; probe
  deleted) accepted as minor; rule unchanged: tool output = counts/classes only, never print identifier text.
  Detectable-in-principle population is small (element marks 4, levels 7, properties 12, schedule 11, grid 10 multi-sheet
  identities) so EV-1B results will be indicative, not statistical. EV-1A released.
- 2026-11-12: EV-1A ACCEPTED by reviewer (report read, test re-run 2 passed, redaction already uses images/graphics NONE).
  315 attempts / 291 successes; text-level edit 315/315 (native text, same place, production extractor reads new value);
  24 strict-pixel failures (22 USK24030047, 1 USK23050295, 1 WCU) with unestablished cause; 0 original fonts reusable
  (glyph shapes differ; the engine reads native text so recall is unaffected by font, recorded as stratum anyway).
  Reviewer requirement added to EV-1B: edit side-effects must not be confused with detections, so every run needs an
  IDENTITY control (same pipeline, old_text -> old_text) as the baseline, and a mutation is only CAUGHT against that
  control. EV-1B released.
- 2026-11-12: EV-1B ACCEPTED by reviewer (report + results.json read, 13 tests re-run, results.json has no paths/file names,
  tracked production files unchanged). Results: 50 plans, 10 clean phase-strict detectable, cross-sheet recall 0/10; 3 catches all
  same-page R-I1 (outside the phase's own detectability definition; reported separately, good); identity control delta 0/0; noise
  0.402 per 100 sheets (2 findings); 18 outside-tolerance misses are mostly admission refusals (a value that contradicts its own
  span/scale becomes `ambiguous` and vanishes). Reviewer caveats: (1) miss reasons for levels, properties and chain members are
  classifier FALLBACK labels, not engine diagnoses; (2) `detectable_in_principle` is a census label that ignores the engine's own gates
  (R-J6 native project authority, R-J1 chain qualification), so 10 may be optimistic; (3) R-J1 sum chains and R-J6 were never planted
  as classes, so the engine's real in-sheet checks are untested; (4) SHOWN_AS_QUESTION could not occur on the V1 path. Conclusion so
  far: a planted dimension typo is mostly invisible; the open question is whether "printed value contradicts drawn span/scale" is
  separable from natural ambiguity (1,113 ambiguous of 2,983 annotations on one set). EV-1C released to answer that with counts.
- 2026-11-13: EV-1C NEEDS_FIX (EV-1C-F released). Tests re-run (15 passed), no tracked production file changed, results_1c.json has
  no paths. Row-level check on the preserved temp roots found the R-J1 plants are wrong: the realised change of the planted
  segment was +92 / -42 / +98 / -41 %, not the planned 0.17 / 3.1 % (engine read exactly what was planted; identity and mutated
  rows share the same single stable line and span). So the report's claim "a 1 mm change became ambiguous because it selects a
  different extent" is FALSE and the "admission/value-driven selection is the prerequisite" recommendation is unsupported.
  Reviewer's own design flaw: the phase put "outside" at >=3 %, above the 2 % admission tolerance (excluded by design), and
  "inside" within the rounding allowance (equal by design); the window where R-J1 can fire was never planted. The other 46 ledger
  plans match their planned delta (3 mismatches to identify). Kept as valid: engine-confirmed denominator (8 of 11, 3 census_only),
  level rank-reorder diagnosis, step-4 shadow count (but 750/100 sheets on one set suggests the signature captures structure, not
  contradiction: "this signature fails", not "the idea fails"; no further phase on it), R-J6 2 caught / 1 shown elsewhere /
  1 undetectable (not 50 %). The 0/8 strict figure measures targeting; real recall evidence is only the step-3 plants. R-J6
  attribution also accepts a rank-only match; EV-1C-F reports it strict.
- 2026-11-13: EV-1C-F ACCEPTED (34 tests re-run; tracked files unchanged; realised deltas of the re-planted R-J1 chains
  verified against the ledger: window 0.93-1.33 %, above_admission 4 %, within 0.07-0.67 %, all equal to plan). Cause of the earlier
  wrong plan: a leaked loop variable (planted another segment's number). Results: R-J1 within allowance 0/4 (equal by design),
  admissible window (allowance, 2 %] 4/4 caught, above admission 0/4 (refused at admission, by design); 114 of 138 real chains have a
  non-empty window. R-J6 2/4 only via the rank fallback, 0/4 strict (the R-J6 payload carries no marker bbox). EV-1B outside-tolerance
  count is 19, not 18; no conclusion weakens.
- 2026-11-13: EV-G1 ACCEPTED (reviewer decision). Evidence summary: documentary/package checks work; value-consuming checks catch only
  small errors (R-I1 same-page, R-J1 in the 1-2 % window, R-J6 partially); realistic typos (>= 3 %) are invisible because a reading that
  contradicts its own span is demoted to `ambiguous` and never shown; the single-annotation contradiction signature is not separable;
  P2 (properties/tables) has no comparison path for the strict property plans. DECISION: no new pillar is built yet. EV-2A tests the one
  specific remaining bet (chain-localised contradiction) as a read-only shadow count with planted realistic typos; build only if it is
  rare on untouched sheets AND fires on planted typos. P1/P4/P5 stay bets (no measured catch). OWNER-2 (judge the real R-J6 -20 mm,
  R-I1 80 vs 140 mm and project-number outputs, name a known miss) remains the only non-synthetic value evidence and is requested.
- 2026-11-13: EV-2A ACCEPTED as a measurement, with reviewer corrections (46 EV tests re-run, tracked files unchanged, results_2a.json counts only;
  realised changes of all 8 planted typos re-computed from the private ledger and equal their declared change; buckets: swap and extra-zero above 100 %,
  dropped digit about -90 %, wrong digit 25-35 %). Findings: (1) a production R-J1 chain cannot contain a contradicted member (status must be `supported`
  and scale agreement true), so the signature exists only as a read-only reconstruction; it occurs twice on 497 untouched sheets (both set-b, unadjudicated)
  and in 1 of 8 planted typos (R-J1 0/8, shown anywhere 0/8). (2) Row-level check, identity row vs mutated row for all 8 plants: only 4 of 8 plants sat in a chain that was
  `all_members_agree` before mutation (the other 4 are targeting failures), so the signature is 1 of 4 eligible plants, not 1 of 8. (3) 5 of 8 mutated rows changed
  extent or lost view/scale/unit qualification relative to their identity row, including two extent shifts at equal text length; with a clean identity control the
  only difference is the printed value, so the report's "edit side effect" is unsupported and the engine's qualification/extent selection appears to depend on the
  printed value (the EV-1C hypothesis, withdrawn then for the wrong plants, now supported by correct ones; n is tiny). (4) Report slip: "5 contradicted members in a
  reconstructed chain" should read 3. (5) Only magnitudes of about 25 % and above were planted; nothing between the 2 % admission tolerance and 25 % was measured, so
  "large typos are not detectable" is NOT closed below 25 %. The earlier plan to close the typo line is withdrawn; EV-2B released to measure targeted plants in the
  3 %-100 % range with per-plant drift classification. The two untouched signatures go to OWNER-2 as real-world items once EV-2B writes a private locator.
- 2026-11-13: EV-2B ACCEPTED (66 EV tests re-run, tracked files unchanged, results_2b.json counts/buckets only with 0 percent strings; magnitude buckets 4/3/1
  re-computed from the private ledger; reviewer re-derived every per-plant identity-vs-mutated state independently and it matches). Results: targetable population 110 members
  in 53 chains (set-a 90, set-b 18, one more family 2; 7 families 0), all value-free; 8 targeted plants (3-10 % x4, 10-100 % x3, above 100 % x1): signature 4/8, R-J1 0/8,
  shown anywhere 0/8; signature fires 4/4 when the member keeps its extent and 0/4 when it drifts. Reviewer additions the report missed: drift is family-specific, combining
  EV-2A+EV-2B set-a keeps extent 7 of 9 plants, set-b 0 of 7; in set-b the mutated member's boundaries move outward on both sides by a similar small amount at unchanged text
  length, which looks like the engine choosing between two anchor conventions with the printed value deciding. The 2 untouched set-b signatures both had two plausible lines,
  so they may be selection artefacts, not real inconsistencies (a private locator exists at TEMP/kilo/ev2b/untouched_signatures.json for the owner). Scope limit to state to the
  owner: only about 2 % of included readings are targetable chain members (110 of about 5,300 readings in the three families), so even a working signature covers a small share of
  dimensions. "Large typos are not detectable" is now narrowed: in drawings whose extent selection is value-independent (set-a style) a 3-100 % typo on a chain member is separable;
  in set-b style it is not. EV-2C released to test, read-only, whether persisted alternative extents let a drifted member be placed back by contiguity without using its value.
- 2026-11-13: EV-2C ACCEPTED as a measurement with its headline REJECTED (82 EV tests re-run, tracked files unchanged, results_2c.json no percent strings). Counts that stand:
  alternatives in plausible_extents/alternatives_json exist on many rows (set-a 1,135 of 3,279, set-b 1,386 of 3,040), drifted plants 7 none / 6 extent / 2 qualification / 1 both,
  signature 5 of 12 eligible plants with or without contiguity placement, noise 2 of 497 pages, both untouched signatures removed by the plausible_geometry_count = 1 gate.
  REJECTED claim: "the pre-typo extent is not persisted on any of the seven extent-shifted typos". Reviewer opened the persisted termination_json of the extent-shifted EV-2B plants:
  identity row boundary_basis = dimension_line_termination, typo row boundary_basis = dimension_line_stroke; termination_json.ends holds the same two extension_line segments with full
  coordinates in both rows, and those coordinates equal the identity row's boundaries exactly; the typo row's selected boundaries are the dimension-line stroke endpoints (overshoot of a few
  pt each side). Mechanism is therefore established: CORE-Q1 measures between the real terminations only when the termination span reproduces the printed value (2 % tolerance) and
  otherwise falls back to the stroke endpoints, which breaks contiguity with the neighbouring chain members. The pre-typo extent IS persisted and value-free. EV-2C only checked
  plausible_extents and alternatives_json. EV-2D released: rebuild the chain from termination_json.ends coordinates uniformly (never conditional on the printed value), then
  re-measure recall, noise and the targetable population, and append the correction to the EV-2C report.
- 2026-11-13: EV-2D NEEDS_FIX (EV-2D-F released). 93 EV tests re-run, tracked files unchanged, results_2d.json has 0 percent strings and no file names. Reviewer check of the
  persisted termination_json on every extent-shifted plant: all 7 have two extension_line segments exactly perpendicular in the STORED frame (skew below 0.5 pt), so the report's
  "4 of 7 drifted plants carry diagonal termination strokes" is false. Cause: ends_extent reads the row column orientation (engineering/display, H) instead of
  termination_json.coordinate_orientation (stored frame, V on rotated sheets), so horizontal extension lines get the vertical-line test and are labelled diagonal (same
  stored-frame versus display-frame class as WP2A). The three set-b plants called diagonal are exactly the rows where the two orientations differ. Consequently "recall 5 -> 7 of 12", the
  faithfulness counts, and possibly noise/population are unreliable until re-measured; expected corrected recall is higher (up to 10 of 12; the two set-a misses are unit-qualification
  losses) but unmeasured. Kept as valid: persistence of the ends and its value-independence on 15 of 16 plants, the stroke-basis mechanism, set-a 5/7 and the 2 untouched signatures
  (both selection ambiguity, no printed inconsistency; to be re-checked after the fix). Disclosed privacy deviation (an early probe printed a locator file name and two raw
  coordinates into the session, nothing reached the repo) accepted as minor; rule restated for probes.
- 2026-11-13: EV-2D-F ACCEPTED (EV-2D closed with its correction). 97 EV tests re-run, tracked files unchanged, results_2d.json 0 percent strings and no file names; reviewer
  confirmed on the roots that all seven extent-shifted plants have perpendicular extension lines in the stored frame. Corrected figures: usable ends 3,942 -> 4,746, frame-mismatch
  rows 1,067 of which 804 now usable, genuinely skewed ends 0; planted signature on the 12 eligible plants 5 -> 10 (set-a 5/7, set-b 5/5), both selection gates pass all 10; the 2 misses are
  mutated rows that lost millimetre qualification; untouched noise unchanged at 2 signatures on 497 pages, both removed by plausible_geometry_count = 1 and by geometry_stable = true
  (0 survive), targetable population unchanged (110 members in 53 chains, about 2 % of included readings). Both untouched signatures: no usable ends pair, contradicted member within 5 %
  of its geometry, two plausible lines, not printed inconsistencies. Reading: with the value-free ends anchor and the stability gate, a 3-100 % typo on a chain member is seen on 10 of 12
  eligible plants with 0 untouched false signatures; limits: small non-blind sample, gate chosen after seeing the 2 noise cases, 2 % of readings in scope, unit-qualification loss, no human
  adjudication, reconstruction is a replay not production. The typo line is now an evidence-backed candidate for a read-side production slice (decision pending).
- 2026-11-13: Reviewer corrections to the EV-2D-F log line after two independent checks (reviewer script over the unmutated roots). (1) The 0 untouched false signatures rests on a small
  denominator: 760 contradicted readings, 481 pass the gate, 202 of those have a usable ends extent, only 13 sit in a reconstructed chain (set-b 330 pass the gate but only 57 have usable
  ends and 9 sit in a chain); so the false-signature rate is not shown to be below about 20 % per such trial. (2) The gate is not free: 121 of 151 members of the 63 all-members-agree
  chains pass it, so about 20 % of members can never be flagged; EV-2B's targetable population already had the gate, and the planted recall of 10 of 12 holds for gate-passing members
  only. The gate was chosen after seeing the two untouched cases, so the untouched figure is tuned. DECISION (reviewer): "evidence-backed candidate" is withdrawn; build shadow-first
  (EV-3A): an inert read-side production-code implementation of the frozen definition with parity gates (no existing file modified, planted 10 of 12, untouched 2 without gate and
  0 with it, determinism, read-only), no finding, no wiring, no UI. A user-visible question is blocked until parity passes AND one untuned held-out run (OWNER-3) passes. OWNER-2 does
  not block the shadow.
- 2026-11-13: EV-3A ACCEPTED. New tests 14 passed re-run; git status: only three new source files (module, tool wrapper, test) and the four documentation files changed, no existing source or
  test modified, module reuses production dimension_chain helpers by import, no INSERT/UPDATE/DELETE, nothing imports it. Reviewer ran the wrapper on set-a and set-b: contradicted
  readings 104/529, gate-passing 80/330, usable ends 79/57, set-b signature 2 without the gate and 0 with it (gated_out 2), set-a 0: identical to the reviewer's own independent
  counts. DeepSeek reports 11 gate-passing contradicted readings in a reconstructed chain (reviewer's replay count 13, 3-4 when ends-conditioned): lower denominator, same conclusion, the
  0 untouched false signatures still rests on about a dozen trials. The shadow now exists in production code and is inert. NEXT GATE: EV-3B (one untuned held-out run) needs OWNER-3.
  Not licensed yet: any user-visible question, finding, UI or contract change.
- 2026-11-13: OWNER-3 GRANTED by the owner in chat ("Yes, authorize EV-3B"): ONE run of the frozen chain-member definition on case-USK23080234, as specified in phases/EV-3B_heldout_single_run.md.
  EV-3B released (READY). The owner also asked that the product be built for real value, not around restrictions, and that the advisor shape the finish: the reviewer will prepare the user-facing
  integration in parallel behind a default-OFF flag so no time is lost while the held-out gate runs.
- 2026-11-13: Owner asked that the product be built for real value and not around restrictions; advisor (Fable 5.2) reviewed the plan. Clarification recorded: "no user-visible output until the
  held-out run passes" was reviewer sequencing, NOT a project rule. The held-out run (EV-3B) will exercise only a handful of trials, so it informs wording and release but does not gate
  building; what stays is the owner's own evidence rule (advisory question, never a defect claim, never saying which value is right). EV-3B step 6 reworded accordingly. Plan: EV-3C (engine,
  rule R-J7 through the existing lifecycle, bounding-box evidence for member and overall, coverage that counts members it could not check) then EV-3D (Results, Review, both PDFs, assistant,
  native acceptance); end state is ON in the normal full review. EV-3C must not edit dimension_chain_member.py until EV-3B has recorded its hashes. Scope check by the reviewer: of 4,043
  readings with a usable extension-line pair, 3,630 agree with their drawn length within 2 %; of the 202 gate-passing contradicted readings only 15 are within 2-10 % and 172 deviate more
  than 10 % (129 more than 50 %), so a general "value far from drawn length" inquiry is noise-dominated (consistent with EV-1C) and the product stays with chains. New lead (EV-4A): 7 views
  (6 in set-a, 6 with a standard implied scale) whose dimensions consistently disagree with the declared scale by one ratio, a wrong-scale-label signature that needs no chain. Research
  (one bounded search, vendor-heavy, no citable study): common drawing errors are schedule vs plan mismatches, broken cross-references, plan vs detail dimension conflicts and grid drift,
  which the engine already covers through R-J2..R-J4, R-D1, R-J6 and the grid correspondence; the lever is presentation and coverage truth, not new detectors.
- 2026-11-13: EV-3B ACCEPTED. Reviewer re-computed the SHA-256 of the four frozen files now and they equal the report's recorded before/after values; results_3b.json has no paths, file names or percent
  strings; git status shows nothing new from the held-out family and no existing file modified. Held-out family: 6 PDFs, 35 pages (25 native, 10 raster), 189 annotations on 4 pages, 130 readings,
  2 chains, 117 contradicted (90 % of readings), 108 gate-passing, 100 with a usable ends extent, only 4 in a reconstructed chain, 0 signatures with or without the gate; production R-J1
  completes 0 chains because 0 of 189 annotations agree with their declared scale. Reading: the held-out exercises the check on 4 trials, so it is NOT a validation of the false-signature rate
  (rule-of-three bound about 75 %) and no gated signature needs adjudication; it does show a real family where native dimensions almost never agree with the declared view scale (so EV-4A and
  the EV-3C coverage block matter: the product must say "scale could not be verified" instead of reading as clean). The result informs wording and release, it does not block the build.
  EV-3C released (READY).
- 2026-11-13: EV-3C ACCEPTED. Reviewer re-ran 33 new tests (9 production-path rule tests + 24 module tests) and the 59 Phase 5H/5I registry tests: all pass. Scope check: source changes are
  exactly dimension_chain_member.py (1.1.0), constants.py (new category, RULE_SET_VERSION 3.15.0), rules.py (one registration), adaptive_analysis.py (check registry + page selection on the same
  chain pages as R-J1), analysis_coverage.py (1.26.0), review_contract.py (1.62.0); desktop, Rust, bridge, schema and INDEX_RULE_VERSION untouched; the Phase 5H/5I baseline change is 5 one-line
  hash edits. Independent check on the preserved A1 databases (full production pipeline scan -> detect): R-J7 findings 10 on the mutated roots (set-a 1+4, set-b 2+3) and 0 on all four
  identity controls; the sampled finding is severity inquiry, category dimension_chain_member_contradiction, Icelandic text asks the reviewer to confirm which of the printed dimension or
  the drawn length is right, uncertainty text says the indication does not say which number is right and is not a confirmed design error; payload says confirmed_defect false. Open items
  carried into EV-3D: the summary prints the geometric length with a float tail ("1300.0 mm"), and R-J7's added detect cost was not measured. Not verified: native GUI, PDFs, assistant (EV-3D).
  EV-3D released with those two items and a scale-mostly-unverifiable-family check added.
- 2026-11-13: EV-3D first run BLOCKED at the reviewer's own cost gate; gate WAIVED by the reviewer (it was written against detect time, a few seconds of a 45-102 s review). Measured R-J7 cost: set-a
  +1.6 to +2.2 s, set-b +0.9 to +1.3 s, WCU +0.2 to +0.4 s, i.e. about 2 % of whole-review time on set-a, 2-3 % on set-b, under 1 % on WCU (inventory extract+index+detect: about 102 s, 45 s, 63 s). Reviewer
  re-ran the surface work: 115 focused tests pass, typecheck passes, layout 147/147 passes, no scope surprise (R-J7 detection untouched except whole-millimetre message formatting, 1.1.1; surface in the
  contract 1.63.0, report 1.5.36, assistant 1.3.19, drawing_evidence and the desktop types/i18n/Results/Review). Surface accepted as implemented. NOT yet evidenced: re-run of the EV-3A parity and the EV-3C A1/A2
  counts after the 1.1.1 wording change, and the whole native acceptance (never started). EV-3D set back to READY with a RESUME section; the detect-cost optimisation proposal (plan-time and rule-time
  chain reconstruction paid twice) stays a low-priority backlog item (EV-5X), not needed now.
- 2026-11-13: EV-3D ACCEPTED after reviewer re-run (focused 117 passed, typecheck, 147/147 layout, localization). Reviewer fixed the pre-existing nested-source-folder defect DeepSeek found (`project_files._registered_row` now also looks up the forward-slash registered form; new test `test_resolve_source_resolves_registered_file_in_subfolder`). Commit policy: the EV measurement artefacts (`docs/deepseek/**`, `snapshots/ev0`, `snapshots/ev1`) name real client families/project numbers and are NOT committed (kept local, excluded); synthetic fixtures were re-prefixed to a neutral project number.
- 2026-11-13: COMMITTED locally (894081d subfolder fix; 9db2f8a Phase 3A/3C + EV-3 R-J7). PUSH NOT DONE: the review branch is 294 commits ahead of origin/master and its history contains client identifiers (project number in 23 commits, the 21031 prefix in 31, family names in 14, an employer OneDrive path in 1), 134 screenshots of unverified content and an employer logo asset. GIT_WORKFLOW section 5 requires stop-and-report. Remediation (owner decision): push a clean single-commit orphan branch with identifiers scrubbed from the tree, not this history. No tag.
- 2026-11-13: OWNER DECISION: client identifiers, drawing metadata, screenshots and derived results are allowed in the private repo (GIT_WORKFLOW section 5). Branch review/stage3-source-freeze-2026-10-23 pushed to origin (private, unauthenticated 404 verified). No tag (no versioned installer). Supersedes the earlier push block. EV-4A released: READY.
- 2026-11-13: AGENTS.md slimmed losslessly (291,842 -> ~25 KB; every original line verified present in AGENTS.md or docs/history/AGENTS_SLICE_HISTORY.md). EV-5A written (PLANNED, runs after EV-4A; the owner delegated the 'known miss / does the output read wrong' questions to measurement).

- 2026-11-13: EV-4A ACCEPTED (13 tests, scope clean, counts reproduced). REVIEWER FINDING: opened the 7 standard-implied candidates in the real PDFs: all on A1 sheets, and every one's page also prints the implied scale as another declaration, with exact ratios (1.9999/0.5000/0.4000). They are engine view-to-scale attribution mistakes on multi-scale sheets, NOT drafting errors; a 'scale label wrong' rule would raise false inquiries today (0 real positives in 497 sheets; planted recall 6/6 is irrelevant without real positives). The real cost is lost recall: misattributed views fail scale corroboration (plant: supported 133->32). EV-4B written to measure that yield. EV-5A released as READY (recall matrix first, it tells where the real misses are).
- 2026-11-13: EV-5A ACCEPTED after reviewer re-run (5 tests pass; git scope = 4 new files + queue status; ledger tallies equal the public counts: 66 planted / 44 caught expected / 22 missed; held-out family absent from all artefacts). Recall: C1 11/11, C3 12/12, C5 9/9, C6 6/6, C4 1/1 (n=1), C2 5/12 (6 misses = project-scope majority gate in one family that prints several project numbers; 1 undetermined), C7 0/6 (all in a set-wide repeated number exempted from R-E1; no revision-consistency rule exists), C8 0/9 (no rule consumes the scale label; EV-4A showed it must not until attribution is reliable). Reviewer caveats (not defects of the measurement): (a) two C5 plants share one page, contrary to the report's 'one plant per page per batch' - C5 is effectively 8 independent sites + 1; (b) results_5a.json not_established says C4 has no clean target while 1 plant was made (n=1 is the true statement); (c) the C7 sample is a single family where the number repeats set-wide, so it measures 'no revision-consistency check', not 'duplicate sheet with two revisions'; (d) reviewer opinion: per-sheet revision letters legitimately differ in practice, so a bare revision mismatch must NOT become a rule - the valuable check would be title-block revision vs the sheet's own revision table. Conclusion: the identity, reference, extent, opening-mark and level checks catch what they model; the real gaps are the project-scope gate (C2) and the absent title-block/revision-table consistency and scale-label checks. EV-4B released (READY).
- 2026-11-13: EV-4B ACCEPTED after independent re-run (34 tests incl. EV-4A pass; census reproduced byte-identical to results_4b.json; scope = 4 new files + queue cell). Result: all 7 standard-implied candidates have the implied scale persisted elsewhere on the page, but downstream yield is 0 chain readings and 0 R-I1 readings, a whole-view re-attribution would demote 4 correct readings, and no value-free spatial rule exists (assigned declaration nearer 7/7). Decision: NO scale re-attribution fix and NO scale-label rule; the EV-4A 'lost recall' framing is corrected (cost = 42 readings' corroboration status only). Reviewer observation: 297 of 3,691 non-candidate readings (8 %) agree with no declaration at all and R-J7 covers ~2 % of readings, so dimension-check COVERAGE, not scale attribution, is the lever; EV-6A (checkability funnel) written and released (READY).
- 2026-11-13: EV-6A ACCEPTED (20 tests pass; census reproduced identical to results_6a.json; scope = 4 new files + queue cell). Funnel of 9,683 annotations: 2,293 not linear dimensions; 1,178 unit; 338 no view (all bench-wcu); 1,831 no usable extension-line pair (1,753 arrow/tick-terminated with geometry persisted); 1,110 not corroborated (705 agree at declared scale but fail the independent-extent gate; 310 contradicted); 2,680 corroborated but not in a chain (1,430 no parallel overall; 1,136 single-member run); 253 (2.6 %) in 73 qualified chains. Upper bound if tick/arrow readings were accepted: +10 chains, 2 R-I1 groups. Reviewer visual check: 3 of 3 readable sampled tick/arrow-terminated readings are real dimensions with drawn extension lines (so the largest recoverable loss is an extractor limitation, not non-dimensions); one locator crop was blank (frame mismatch, unexplained in EV-6A). EV-6A's claim that the 2,293 S1 rows are structural 'not dimensions' is a correlate, not verified. EV-6B written and released: private annotated overlays for 3 populations (tick-terminated 24, contradicted 40, not-a-dimension 20) with a frame guard, for reviewer adjudication of whether persisted boundaries are the true extension lines, the precision of a standalone contradiction check, and whether S1 rows are really not dimensions.
- 2026-11-13: EV-6B ACCEPTED (9 tests pass; scope = 4 new files + queue cell; 84/84 frames ok, 0 failed). REVIEWER ADJUDICATION BY EYE of the private overlays (A all 24, B 20 of 40, C 12 of 20; rough, one reviewer, not a statistical estimate): (A) tick/arrow-terminated 'no usable extension-line pair': about 40-45 % are not dimensions at all (US feet-inch level tags, scale-bar numbers, room numbers, detail-reference circles) yet carry persisted 'selected boundaries'; of the real dimensions only about 5 of 13 have plausible boundaries (others far away, wrong, or none). Persisted boundaries on this population are about 20 % reliable. DECISION: do NOT accept tick/arrow terminators on the current selection; a real fix would need a genuine dimension-geometry extractor (dimension line + two terminators + two extension lines), not a wider gate. (B) contradicted readings: 0 of 20 viewed are real drafting mismatches; about 8 are non-dimensions, about 5 wrong extent, 1 clear wrong view scale (implied 20.0 on a 1:50-labelled detail). DECISION: NO standalone 'dimension contradicts its own drawn span' rule; R-J7's chain gate is what keeps precision. (C) unclassified numeric annotations: most are table cells, fire-rating minutes and tags (structural), but at least 2-3 of 12 viewed are real dimensions with arrows/ticks that were never recognised as dimensions (a grid spacing, a room dimension): a real, accidental recall loss, size unmeasured. Conclusion: the dimension track has reached diminishing returns on this corpus (the planted-error table shows the cross-sheet checks already catch what they model; the dimension layer is where geometry is unreliable and untouched real positives are 0). EV-7A written and released: overlays of the app's REAL findings on untouched sets so the reviewer can judge whether they read as right.
- 2026-11-13: OWNER requirement: the app must be a jack-of-all-trades analyser of bulk drawings from different offices and disciplines. Reviewer research written to docs/deepseek/corpus/INTAKE_SOURCES.md (candidate public sources per discipline; all URLs UNVERIFIED; no reuse licence stated by the sources). OWNER AUTHORISED (chat, 2026-11-13) limited downloads for private local testing: at most 12 families, 80 PDFs, 2 GB, listed domains only, outside the repo, never committed, no logins/registration/crawling; the Reykjavik scanned-drawing archive stays manual (owner picks max 5 files per discipline). EV-8A written (PLANNED until EV-7A is accepted); EV-8B (planted-error matrix on the blind families) planned after it. Corpus finding: existing native corpus has almost no rafmagn (one family), no loftraesting, no brunahonnun, no civil, no landscape, no scanned seruppdraettir.
- 2026-11-13: EV-7A ACCEPTED (6 tests pass; samples re-run identical to results_7a.json; scope = 4 new files + queue cell). Census on 497 untouched sheets: 42 signals (R-D1 25, R-E1 9, R-E2 1, R-H1 1, R-I1 1, R-J6 1, project-identity 4; 40 inquiry / 2 warning; 0 R-J7), about 1 per 12 sheets. REVIEWER ADJUDICATION BY EYE of the private overlays (one reviewer, rough): TRUE/useful: 4 of 4 project-identity findings (a set-b delivery contains 4 structural sheets of another project, same Verkis title block, different project number and name); R-J6 (-20 mm GK level between two sheets; one of its three evidence boxes shows an unrelated level - evidence-box defect to investigate); a REAL drafting typo found by R-D1 (a sheet reference printed with a wrong project prefix 31031 instead of 21031) and a truncated reference (3-004 for 3-00-004); R-D1 'referenced sheet not in the delivered set' findings read correctly and carefully worded (explicitly 'not a confirmed design error') but depend on the delivery being complete; R-E1 x8 on one family look like two issue dates of the same sheet in one folder (plausible, wording not checked). FALSE POSITIVES: R-E2 on bench-wcu (a title-block 'Review ID' treated as a drawing reference); R-D1 on a legend entry with a blank placeholder ('RISER E-1 ON DWG --'); R-I1 80 vs 140 mm (the 140 is the overall of the 30+80+30 chain, the 80 is the middle member - different intervals, not the same measured interval). Not judged: R-H1. Conclusion: low volume (about 1 per 12 sheets), real finds (a typo, mixed-project sheets), 3 clear false positives of 28 sampled. Planted recall for R-I1 (9/9) does not protect precision: its 'same measured interval' test is too weak on real chains. Candidate precision fixes (not yet ordered, to be combined with EV-8A findings to avoid thrash): R-E2 title-block review/ID tokens, R-D1 placeholder 'DWG --', R-I1 interval identity vs chain overall, R-J6 evidence boxes. EV-8A released (READY).
- 2026-11-13: EV-8A returned (19 tests pass). SEAL RECORDED BEFORE OPENING ANY OVERLAY: families sorted by sha256('ev8a-seal:'+code); the first four are SEALED: i1-f02, i1-f04, i1-f05, i1-f06 (counts only; no overlay, title-block crop or finding adjudication may be opened for them; no fix may be tuned on them; they validate later fixes). Open for adjudication/ground truth: i1-f01, i1-f03, i1-f07, i1-f08, i1-f10, i1-f12, i1-f13, i1-f16.
- 2026-11-13: EV-8A ACCEPTED after advisor-guided review (19 tests pass; scope = 5 new/edited intake files + queue cell; checks done: 19 files / 149,122,210 bytes on disk, the 261 MB row is 'refused file_too_large' and not on disk, 5 HTTP 404 and 1 unreachable, every domain in the private manifest is on the authorised list, empty folders f09/f11/f14/f15 are the unfilled slots; INTAKE_SOURCES/MANIFEST edits read and honest). EVIDENCE: (1) f12 and f13 title blocks are NATIVE text and contain the sheet number ('Blað:' field value; a bare 'NNNN-NN-NNNN' value) yet the extractor returned none: a deterministic locator/label-vocabulary gap, no OCR or VLM needed. (2) When a number is extracted it is mostly right (f08 4/4 sampled; f10 A106 and A-101 right) but the Arkiteo layout (value printed before the 'Teikninganúmer:' label) is missed 3/3 and the revision field is garbage on f10 (an address) and f07. (3) FALSE-ACCUSATION PATH: f07 R-E1 warnings fire on '1.161.242 1' (project number plus a digit) and '1280863' (not a sheet number) because the real number was missed on the Verkteikning pages. (4) f08 R-E1 (6 of 7) and f10 R-H1 are cross-file artefacts: the 'families' hold unrelated projects' PDFs (f08 3 PDFs, f10 3 PDFs); numbers like B-01/D-01 repeat across different Vegagerdin projects: a project-scoping question, not rule imprecision. (5) f07 R-H1 17 on one file: a multi-discipline Eskias set legitimately mixes numbering conventions (EDR/LAV/OKV/CDR), so R-H1 is FP-prone. (6) 0 qualified chains remains on blind sets, but ~85 % of the 8,555 annotations come from a text register (f16), a specification book (f01) and two civil sets; on building-drawing families f05/f06/f10/f12/f13 there are only about 840 annotations and chain-eligible readings are tiny: do not read '0 chains' as a measured generalisation failure of the chain check; the real defect is 2,475 'dimension annotations' on a text register (page role). LIMITS OF THE INTAKE: four of twelve family slots went to text documents; rafmagn and loftraesting are thin (f13 and f05 only) with unverified labels; no scans, no foreign MEP, one landscape, one fire-design family; EV-8A ran without OCR so raster pages say nothing about the installed app ('OCR lane not exercised'). The 12-family authorisation is spent. DECISIONS (advisor-agreed, deterministic, no new tech): EV-9A released (READY) = rule-layer fixes independent of identity; EV-9B = truth sheet; EV-9C = inert shadow reader; EV-9D = page role; EV-9E = R-E1/R-H1 scoping after the identity layer. PROMOTION GATE: sealed families f05/f06 hold only 9 pages and f02 one finding, so neither the shadow reader nor the scoping fix can be PROMOTED to production until a second intake exists (OWNER-4: fresh owner yes, link-checked list, one project per family, seal drawn before the first run). Writing/validating them in shadow is not blocked.