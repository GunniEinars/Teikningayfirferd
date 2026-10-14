# SPECIALIST C — Visual AI and Evidence Reuse

Independent architecture research for **Teikningayfirferð** (Windows engineering
drawing review). This report is **read-only** with respect to production code,
config, tests and databases. I did not modify any module, rerun any task, or
touch `%LOCALAPPDATA%\Teikningayfirferd`.

Evidence labels: **[FACT-repo]** read from this repository; **[FACT-audit]** read
from the two 2026-10-13 DEMO21 documents; **[INFERENCE]** a reasoned conclusion
from facts; **[HYPOTHESIS]** an unverified cause. Where a number is inferred it is
marked *estimate*.

---

## Scope

I review the visual-AI task pipeline from first principles and ask how the model
can be made *more capable through better orchestration* (not restricted) while
spending each paid call on evidence native extraction cannot supply. In scope:

- the deterministic ingest path that already reads the PDF
  (`extraction.py`, `indexing.py`, `drawing_evidence.py`, `rules.py`);
- planning/rendering/provider/validation (`visual_planning.py`,
  `visual_rendering.py`, `visual_controller.py`, `visual_schema.py`, `vision.py`,
  `deepseek.py`);
- evidence/observation reuse (`visual_evidence.py`, `visual_discovery.py`,
  `visual_store.py`, `skill_evidence.py`, `visual_comparison.py`).

Out of scope: implementing anything; the paused 116-sheet run
(`prj-0000000000000000`) and the stopped historical `prj-1111111111111111`; any
provider call.

## Method & sources

1. **Repository trace (primary evidence).** I read the modules above in full or in
   the relevant functions, plus `ARCHITECTURE.md`, `SECURITY.md`, `AGENTS.md`,
   `ENGINEERING_SKILLS.md` and `constants.py` (`SCHEMA_VERSION = 9`,
   `PROMPT_VERSION = "5b.0"`, `VISUAL_SCHEMA_VERSION = "4.3.0"`).
2. **Operational measurement.** I read both 2026-10-13 DEMO21 documents:
   `AUDIT_LIVE_116_0.6.12_2026-10-13.md` and
   `AUDIT_WORKLOAD_EXPANSION_2026-10-13.md`.
3. **Cross-check.** Every quantitative claim below is either read from code or
   the audit; the audit's own estimates are labelled as such. I did not rely on
   any peer report for facts.

## Current pipeline assessment

### What works

- **Native evidence is preserved verbatim and is authoritative.** `extraction.py`
  stores every text span with a bounding box, origin, font/size and direction in
  a documented top-left, point coordinate frame; `indexing.py` builds
  `drawing_identities`, `markers` and `references`; `reconcile.py` resolves the
  relationship graph deterministically [FACT-repo]. `rules.R-A1…R-H1` never
  manufacture a defect: a partial match is recorded `ambiguous`/`insufficient`,
  and `R-C1`/`R-G1` explicitly *defer to visual* rather than guess [FACT-repo].
- **The model is a bounded perception tool.** It cannot schedule work; every
  response is parsed and validated (`visual_schema.py`) before storage, with a
  real pixel↔PDF transform (`visual_rendering.RenderedImage.provider_pixel_to_pdf`)
  and rejection of out-of-bounds coordinates (`_map_coordinate`) [FACT-repo].
- **Provenance is explicit and quarantine is real.** `recognition_basis`,
  `validation_status` and `structured.evidence_level` are computed at validation
  (`_validate_observation`, `evidence_level_for`); `VALID_UNTRUSTED` statuses are
  never materialised into findings; `qualify_potential` and
  `skill_evidence.assess_evidence` refuse a claim whose only support is a
  restatement of itself [FACT-repo].
- **Deterministic comparison is fail-closed and prefers persisted evidence.**
  `_store_comparison` builds the deterministic result from independently
  persisted per-side observations before it considers the model's comparison
  verdict [FACT-repo]; the graph is authoritative for a reference cross-check.
- **Failure and billing control are honest.** Truncation is *not* retried (the
  code comment says a retry would truncate again), the task is marked failed, and
  fully-formed observations before the cut are salvaged; request fingerprints
  prevent duplicate billable calls (audited 0 duplicate successes) [FACT-repo +
  FACT-audit].

### What wastes effort

1. **The same page is rendered and read more than once per dense sheet.** When a
   sheet needs tiling, `VisualPlanner.plan_discovery` always emits a
   `page_overview` *and* overlapping tiles that already cover the whole frame
   [FACT-repo]. The audited initial plan is 116 `page_overview` + 463 `tile`
   [FACT-audit]. By design an overview cannot produce a trusted small label
   (`verify_short_label_evidence` → `overview_only_small_text`), so its unique
   product is sheet-level view segmentation.
2. **A comparison pair is read up to three times.** Each pair gets two
   `observation_extract` tasks (one crop per side, `_render_for_task`) *and* one
   `cross_compare` task that re-renders four images — source full page + source
   crop + target full page + target crop [FACT-repo]. The initial plan contains
   1,166 `observation_extract` + 373 `cross_compare` [FACT-audit]. The crops the
   comparison re-uploads are the same crops the extraction tasks already read.
3. **Native evidence is prompt context, not a scheduling decision.** The planner
   never asks "does the native layer already answer this?" It passes the model a
   capped sample (60 spans, 40 markers, 40 references per page,
   `_page_text_context`) and asks it to re-report structure
   (`DISCOVERY_SCHEMA_DOC`). The 970 resolved references and 697 markers
   [FACT-audit] are already authoritative but are re-derived visually.
4. **Follow-up amplification.** One adaptive round added 5,184 `region_discovery`
   tasks (2.4× the plan), 92%/91% of flagged re-inspections already validator-
   accepted [FACT-audit]. Eligibility policy v2
   (`FOLLOWUP_POLICY_VERSION = 2`, `DEFAULT_FOLLOWUP_PER_PAGE_CAP = 25`) now
   bounds this, but the *seed* is still model/validator uncertainty rather than a
   native-evidence gap [FACT-repo].
5. **Output tokens dominate cost.** Measured 8.21M input vs 13.42M output tokens
   (~4,500 output tokens/call average) [FACT-audit]. This is the largest single
   efficiency lever, and truncation (`finish_reason=length`, 110/2,978 = 3.69% of
   requests) is the same underlying pressure [FACT-audit].
6. **Salvage is narrow.** `_salvage_truncated_response` recovers only
   `salvage_truncated_objects(text, "observations")` — not
   `potential_inconsistencies`, `markers`, `sheet_summary`, or
   `regions_requiring_deeper_inspection` [FACT-repo].
7. **No batching.** At most 4 images per request, though DeepSeek documents 600
   image inputs [FACT-repo]. Each task pays ~900 estimated prompt-overhead tokens
   (`PROMPT_OVERHEAD_TOKENS`) for a single orientation+context payload.

## Findings

- **F1. Native evidence is rich but under-used as a decision input [FACT-repo].**
  `text_spans`, `drawing_identities`, `markers`, `references` and the graph are
  available before any render, yet `plan_discovery`, `plan_cross_comparisons` and
  `plan_comparison_extractions` gate purely on graph structure, not on whether the
  native layer already resolved the question.
- **F2. Overview + tiles overlap [FACT-repo + FACT-audit].** 116 overviews and 463
  tiles for 116 sheets; tiles already cover the frame.
- **F3. Comparison triple-read [FACT-repo].** Two per-side extraction tasks plus
  one four-image comparison task per pair; the comparison's deterministic result
  already comes from the persisted observations.
- **F4. Truncation is the dominant failure and is terminal by design [FACT-audit].**
  110/2,978 requests (3.69%); no task-level retry; complete objects salvaged
  (**21 of 30** in the earlier audit, so salvaging more arrays would recover more
  value with no new call) [FACT-audit].
- **F5. Output-token pressure, with a plausible zero-reasoning-headroom cause
  [FACT-repo + HYPOTHESIS].** `DEFAULT_MAX_OUTPUT_TOKENS = 12288`; discovery/tile
  budgets are 12,288, extraction/comparison 8,192. `resolve_max_output_tokens`
  adds reasoning headroom *only when* `thinking` is explicitly set or
  `reasoning_effort` is named (`reasoning_output_headroom` returns 0 otherwise).
  If a run leaves both unset while DeepSeek's default thinking applies, reasoning
  tokens are drawn from the answer budget. The audited run records
  `image_detail`/`json_mode` but not `reasoning_effort` [FACT-audit]. I did **not**
  verify the run's effective thinking state; treat the causal link to truncation
  as a hypothesis, not a fact.
- **F6. Observation reuse already exists and is safe [FACT-repo].**
  `visual_observations` has `UNIQUE(visual_run_id, observation_fingerprint)`;
  `ValidatedObservation.compute_fingerprint` keys on page + type + normalized text
  + target + rounded coordinates (+ group/role). Identical reads from overlapping
  tiles collapse (`INSERT OR IGNORE`). Reuse is a storage property today, not a
  planning property.
- **F7. A model assertion cannot silently become a fact [FACT-repo].** The chain
  is: validation status → `VALID_UNTRUSTED` blocks materialisation;
  `qualify_potential` blocks vague/ungrounded/self-referential claims;
  `assess_evidence` blocks repetition and `numbers_only` "verification"; the
  deterministic comparison cannot be forced by an unrecognised `comparison_type`
  (`validate_comparison` drops it). A confirmed engineering defect is never
  produced by the model.
- **F8. There is a small provenance gap for long labels on overviews
  [FACT-repo].** `verify_short_label_evidence` guards *short* labels read from a
  `page_overview`, but `evidence_level_for` maps any `VALID_APPROXIMATE` reading
  with a coordinate to `OBS_EVIDENCE_LOCALIZED` regardless of `render_kind`. A
  long-form value read from an overview therefore earns the same comparability
  level as a high-resolution crop. The structured record already carries
  `render_kind`, so this is a policy gap, not a data gap.

## Candidate designs

### D1. Canonical drawing representation (read-only projection)

Add `bim_engine/drawing_model.py`: a pure, versioned `DrawingModel` that projects
the existing tables into one object per page — `page` (frame, cropbox, rotation,
units), `identity`, `dimensions[]` (value + unit + PDF coords + native span
anchor), `references[]` (raw/normalized id, resolution status, verified bbox),
`markers[]`, `regions[]` and `observations[]`. Model it on `cross_drawing.py`'s
read-only projection and `drawing_evidence.py`'s exactness policy
(`exact`/`approximate`/`sheet_only`) so no coordinate is invented. It introduces
no table and no second source of truth.

Use it for two purposes: (a) as the authoritative, compact context block placed
in every prompt (replacing the capped `_page_text_context` sample), and (b) as the
decision input to planning, so a task is scheduled only when `DrawingModel` cannot
answer it. This is the keystone for D2–D4.

### D2. Evidence reuse across tasks and specialists

1. **Make persisted observations the comparison substrate.** Change
   `_render_for_task` for `VTASK_CROSS_COMPARE` so that, when both sides already
   have a validated structured observation for the `comparison_group`, the task
   renders **no crops** and instead passes the persisted observations (as text)
   to a single interpretation/cross-check prompt. Keep the current four-image
   behaviour only when a side has no persisted observation. `_store_comparison`
   already reads `_persisted_side_observations`; this removes the duplicate
   *upload* while keeping the model-based cross-check.
2. **Reuse observations between specialists.** Specialist skills should read
   `visual_store.list_structured_observations` for the page/region rather than
   issuing their own read. The `observation_fingerprint` uniqueness makes this
   safe and idempotent. A skill's job becomes *validate/transform persisted
   evidence*, not *re-perceive the image*.
3. **Collapse overview/tile duplication.** When tiles fully cover the frame,
   either drop the separate overview image and derive view segmentation from a
   downscaled tile composite, or keep one cheap overview at a low `detail` level
   only for sheet orientation. This is the same information at a lower cost.

### D3. Targeted, native-first inspection

- **Seed regions from native geometry.** `markers` and `references` carry real
  bounding boxes; `visual_evidence.source_evidence`/`target_evidence` already turn
  them into anchors. Make `VisualPlanner.plan_followup_inspection` prefer a
  `region_discovery` crop only when a *native* anchor is unresolved
  (`resolution_status` in `ambiguous`/`target_absent`/`insufficient`) or a
  validator status is genuinely low-trust. The `DrawingModel` supplies the exact
  crop rect, replacing point-anchor `context_rect_around` guesses.
- **Require a native-evidence gap for a paid re-crop.** Extend
  `FOLLOWUP_NEEDS_INSPECTION_STATUSES` handling with a "no native explanation
  exists" predicate, so a label that the native text layer already contains is
  never re-cropped. This makes policy v3 a *marginal-evidence* test rather than a
  pure status test.
- **Bound the follow-up by measured marginal resolution.** `plan_render_regions`
  already computes `effective_label_px`; require a minimum gain over the image
  already seen, not merely "a strict sub-region" (`_crop_subregion`).

### D4. Output efficiency and batching

- **Per-task thinking policy.** In `_build_request`, set `thinking` per task kind
  rather than globally: keep reasoning for `page_overview`/`tile` discovery;
  disable (or `low`) for `observation_extract`, `candidate_verify` and
  `region_discovery`, which are bounded extractions. Always record the effective
  `thinking`/`reasoning_effort` in `vision_config.provenance()` so truncation
  attribution is verifiable. This directly attacks F5 and the output-token
  dominance.
- **Batch regions/images.** `VisionRequest.images` and
  `PlannedTask.n_images` already support multiple images; `max_images_per_request`
  is 4. Batch several tiles of one sheet, or several regions with the same
  question, into one request to amortise the ~900-token prompt overhead per task.
- **Chunked structured output.** Cap item counts in the prompt (the prompts
  already say "most relevant only") and, on a near-limit response, re-ask a
  *narrower* chunk (e.g. `markers` only, then `observations` only) instead of
  repeating the identical request. A reduced request will not "truncate again",
  so this does not contradict the existing no-retry rationale.

### D5. Truncation and malformed-response resilience

- **Salvage every array.** Generalise `_salvage_truncated_response` to iterate
  `("observations", "potential_inconsistencies", "markers",
  "regions_requiring_deeper_inspection")` and, when present, a partial
  `sheet_summary`. `salvage_truncated_objects` already parses complete objects
  inside a possibly-cut array; only the caller is narrow. Salvaged rows must keep
  `requires_further_inspection = True` and the existing advisory note.
- **Size the budget from measured per-kind output.** Replace the static
  `OUTPUT_TOKENS_BY_TASK` defaults for the failing kinds with a value derived from
  the run's measured output distribution (the `visual_usage` table already stores
  per-task tokens), so a dense sheet is not systematically under-budgeted.
- **Partial-JSON escalation.** When `extract_json_detailed` succeeds only via
  `"recovered"` or `salvage`, record it (already done) and *widen* the next round
  to a chunked follow-up rather than silently treating the salvaged set as
  coverage. Coverage must stay honestly `incomplete` (`_update_coverage` already
  supports this).

## Trade-offs

| Lever | Benefit | Cost / risk |
|---|---|---|
| D2.1 reuse persisted obs for comparison | Removes up to 373 four-image uploads; deterministic path unchanged | Loses the model's fresh second look; keep for sides without observations |
| D2.3 drop/cheapen overview | ~116 fewer full-sheet reads | Weakens sheet-level view segmentation; mitigate with low-detail overview or tile composite |
| D3 native-first gating | Fewer paid crops; crops land on real native anchors | Requires `DrawingModel` to be complete; a missing native row must fail *open to inspection*, never to "resolved" |
| D4 per-task thinking off | Large output-token reduction on bounded tasks | May reduce recall on dense sheets; must be measured per kind, not assumed |
| D4 batching | Amortises prompt overhead; fewer calls | Larger single request → larger blast radius on one failure; keep per-image provenance |
| D5 salvage all arrays | Recovers already-paid output | Recovered potential inconsistencies are rarer; never count as coverage |

## Failure modes

- **D1 projection drift.** If `DrawingModel` is not a pure function of the DB and
  a pinned version, two replays diverge. Mitigation: `stable_hash`-based stable
  ordering and an explicit model version, mirroring `cross_drawing.py`.
- **D2.1 hides a genuine disagreement.** If persisted observations are wrong, the
  model's independent second look is the only cross-check. Mitigation: never skip
  the model read when either side's observation is `VALID_UNVERIFIED_REF`,
  quarantined, or has no coordinate.
- **D3 fail-closed inversion.** A "native gap" predicate that is too permissive
  will suppress a real crop (recall loss); too strict reintroduces the 2.4×
  fan-out. Mitigation: version the policy, count every skip
  (`stats["skipped_by_reason"]`), and gate on measured marginal gain.
- **D4 thinking-off on the wrong kind.** Disabling reasoning on `tile` would hurt
  dense-sheet discovery. Mitigation: task-kind allowlist, never a global switch.
- **D5 salvage over-promotion.** A salvaged `potential_inconsistency` from a
  truncated response must not become a finding on the strength of being salvaged.
  Mitigation: keep `requires_further_inspection=True` and let
  `qualify_potential`/`assess_evidence` run unchanged; coverage stays incomplete.
- **F8 evidence-level gap.** Overview-derived long-label coordinates qualifying as
  `evidence_localized` could let a low-resolution read enter a deterministic
  comparison. Mitigation: pass `render_kind` into `evidence_level_for` and
  downgrade non-high-resolution renders.

## Recommendation

Adopt, in order (each is additive and reuses the one scheduler/DB/review path):

1. **D1 `drawing_model.py`** — the canonical, read-only representation. It is the
   prerequisite that makes the rest safe.
2. **D5 salvage-all-arrays and per-kind budgets first** — the lowest-risk,
   highest-certainty win; it recovers value already paid for and reduces the
   3.69% truncation class without touching prompts.
3. **D4 per-task thinking policy + batching**, with the effective thinking setting
   recorded in provenance so F5 is measured rather than assumed.
4. **D2.1 comparison reuse** and **D2.3 overview collapse**, gated on the
   fail-closed conditions above.
5. **D3 native-first targeted inspection** as policy v3, versioned and audited.

Do **not** weaken the evidence chain (F7) to gain efficiency: the deterministic
comparison, quarantine statuses and `assess_evidence` are the system's strongest
asset. Every design here keeps the model a perception tool that produces
candidates, never conclusions.

Rough expected effect (estimates grounded in measured per-crop cost
≈ $0.00291 and the audited task mix): comparison reuse saves up to ~373 calls'
worth of image uploads; overview collapse saves ~116 full-sheet reads; salvage and
per-kind budgets recover a share of the 110 truncated responses with no new call;
per-task thinking-off is the largest token lever but its size is unmeasured here.
None of these numbers is a measured post-change result.

## Open questions

1. What is the run's actual effective `thinking`/`reasoning_effort` for the
   failing kinds? Without it, the output-token and truncation causes remain
   hypotheses. (Readable from persisted `visual_model_configs` / responses.)
2. How much of each page's structured output does the native layer already
   contain? A deterministic join of `text_spans`/`references` against
   `visual_observations` would quantify the redundant share before any design is
   built.
3. Does batching multiple regions into one request change model recall (attention
   dilution) on dense sheets? Needs an A/B, not an assertion.
4. Should `DrawingModel` also carry the reconciled graph as authoritative
   reference context, so the model verifies rather than re-derives references?
5. For D3, what minimum `effective_label_px` gain justifies a paid re-crop, and
   can it be derived from measured data rather than chosen?
6. Does the D2.1 comparison-reuse path change the `visual_verdict_disagreement`
   rate (the model no longer sees the image fresh)? Measurable on synthetic
   fixtures.

## Confidence & limitations

- **High confidence** in F1–F4, F6–F8 and all code-anchored claims: read directly
  from source and constants.
- **High confidence** in the audit figures cited (calls, tokens, cost, truncation,
  task mix, 5,184 follow-ups) — they are provider-reported or DB-derived
  [FACT-audit].
- **Medium confidence** in F5's causal framing: output-token dominance is
  measured; the zero-reasoning-headroom link to truncation is a hypothesis I did
  not verify against the live run's effective thinking configuration.
- **Not verified here:** post-change recall/cost; whether the paused run will fire
  a second follow-up round; the exact native-vs-visual redundancy share; and the
  behaviour of any design on the 116 dense sheets. No benchmark was run, no
  provider call was made, no production state was touched.
- This is **independent architecture research**, not an adversarial code review,
  not certification, and not authorization to implement. Adoption still requires
  the independent adversarial review and release process in `AGENTS.md`.
