# PHASE 9 LIVE-QUALIFICATION CORRECTIVE ACTION — REPORT

**Scope.** Correct the specific engineering and orchestration defects the authorized
live DeepSeek V4.1 Flash qualification demonstrated, preserving the accepted
Phase 1–9 architecture, evidence authority and production isolation. **No live
provider call was made during this corrective action.** V2 remains disabled by
default. SLN21 / DEMO21 / installed data were not accessed or modified. No Phase 10.

**Verdict: CORRECTIVE ACTION REQUIRES MORE WORK.** One confirmed gap remains (the
localized-dimension → dimension-consistency bridge, §6/G below). Everything else is
implemented, tested and independently reviewed; the corrected coordinate contract,
reuse and fan-out controls are not yet exercised against a live model.

Evidence base used (read-only): the live qualification artifacts under
`%LOCALAPPDATA%\Temp\kilo\v2qual_83200a5` (DB, rendered request metadata, provider
diagnostics, Stage-A/B state).

---

## A. Exact root cause of the rejected crop coordinates

**PROVEN.** The 13 localized crops were supplied as ~**121×121 px** PNGs (a 72 pt
clip rendered at the shipped 120 dpi). The region-read contract:

* never stated the supplied image width/height;
* described a bounded crop as **"The entire page is supplied as the image"**;
* asked for pixel coordinates without defining the frame extent, origin or units.

The model answered in its own image-independent frame. The diagnostics show
`image_x/image_y` far outside 121 (e.g. `260,560`; `454,416`; two records used a
≈512 grid, two a ≈1000 grid), while the crop content was a real drawing region. The
shipped containment validator correctly rejected every reading
(`pixel (...) outside rendered image 121x121`). Failure classification:

| candidate | verdict |
|---|---|
| ambiguous prompt instructions | **contributing** |
| missing explicit crop pixel dimensions | **root cause** |
| internal model coordinate convention | **root cause** (no declared alternative) |
| rendering resolution | contributing (unreadable at 121 px) |
| incorrect coordinate transforms | **no** (transform was correct) |
| prompt/schema mismatch | contributing (crop described as a page) |

Not a validator defect; containment was never weakened.

## B. Corrected localized response contract and rendering strategy

**IMPLEMENTED.** New versioned module
`bim_review_engine/bim_engine/v2_localized_contract.py`
(`LOCALIZED_CONTRACT_VERSION = "1.0.0"`, `V2_REGION_READ_PROMPT_VERSION = "3.0.0"`):

* states the **exact supplied image width/height** (the **provider-delivered**
  dimensions, so a transport downscale is reflected);
* defines the origin (top-left) and units (pixels, y down);
* offers an explicit, declared **normalized `[0, 1]`** coordinate space **and** a
  normalized bounding box, alongside raw pixels;
* maps a declared normalized point/box deterministically to image pixels **before**
  the shipped (frozen) validator runs, so the validator does the PDF mapping and
  containment check unchanged;
* **fails closed**: an out-of-range normalized value or malformed box **discards**
  the reading; an out-of-bounds **raw pixel** is never reinterpreted as normalized
  (no guessed rescale). An explicit `coordinate_space:"pixel"` is honoured verbatim.

**Rendering (§2).** `LOCALIZED_CROP_DPI = 300` (72 pt → ~301 px, was ~121), the
source clip unchanged (a real bounded region, never enlarged), a deterministic
legibility record (`localized_crop_legibility`, `MIN_LEGIBLE_CROP_PX = 220`) and
`LOCALIZED_INSPECTION_VERSION = "2.0.0"` (in the request identity).

## C. Proof of source and coordinate validation

**VERIFIED (offline).**
`tests/test_v2_corrective_localized_contract.py` (16 tests) exercises the real
parser and the real `validate_discovery`:

* the exact live response shape (`image_x=260,y=560` on a small crop) is still
  `rejected` by the shipped validator;
* a declared normalized `0.5,0.5` maps to the crop centre and is admitted;
* out-of-range normalized values and malformed boxes are discarded;
* a provider-downscaled render maps in the **delivered** frame (regression for the
  double-scale defect found in review);
* an explicit `pixel` space is not overridden by an echoed box.

Integrated end-to-end (`tests/test_v2_corrective_integrated_localized.py`, raster
sheet): the live-style response admits **no** localized observation and the sheet
stays partial; the corrected normalized response is trusted, resolves the subject
and completes coverage honestly.

## D. Before/after equivalent whole-page dispatch counts

**IMPLEMENTED + VERIFIED (offline).** Content-level reuse keys a request on
`page + image SHA-256 + regime + clip + prompt/schema/contract versions +
provider/model` (`OUTCOME_REUSED_CONTENT`). A different question identifier no
longer justifies re-transmitting identical pixels.

* Measured (`test_second_question_on_the_same_page_content_is_not_retransmitted`):
  two questions on the same page image → **1 provider call, 1 reused** (was 2).
* Live baseline: **7** redundant whole-page retransmissions. After the fix: the
  second read of the same content is reused → **0** re-transmissions for identical
  content. (Live behaviour is NOT VERIFIED; only the mechanism is proven offline.)
* Distinct crops/pages are never conflated (different clips/SHAs), enforced by
  `test_distinct_region_content_is_never_conflated` and a content-key unit test.

## E. Before/after follow-up fan-out measurements

**IMPLEMENTED + VERIFIED (offline).**
`FOLLOWUP_NECESSITY_POLICY_VERSION = "4.0.0-engineering-relevance"`: a weak
(low-trust) reading authorizes a paid re-inspection only when it is
engineering-relevant (measurement/reference type, a real length family, or a
≥3-digit / decimal quantity). A bare grid marker/fragment (`A`, `1`, `B`, `1A`,
`2x`) stays recorded and audit-visible but is not, on its own, a mandatory
inspection.

* Measured (`test_weak_reading_engineering_relevance`): `A`/`1`/`B`/`1A`/`2x` →
  exploratory (not mandatory); `9500`/`5400 mm`/`1.5`/typed note → mandatory.
* Live baseline: pending follow-ups **20 → 41** (40 low-trust + 1 native) because
  each weak short label became a mandatory crop. The mechanism (a weak non-
  engineering marker authorizing a crop) is **suppressed** by the relevance gate.
  The exact live 41 is NOT re-measured (no live run); offline reductions are shown
  and the policy is version-pinned.

## F. Corrected end-to-end offline localized acquisition

**VERIFIED (offline).** `tests/_v2_phase9_rehearsal.py` drives the sanctioned
entry point with a contract-compliant instrumented mock: 3 justified localized
crops, 3 subjects resolved, the unreadable sheet stays open
(`unresolved_mandatory=1`, `raw_open_origins=["native_evidence_incomplete"]`), a
repeat pass dispatches **0** and re-dispatches no localized crop. 11/11 rehearsal
tests pass.

## G. Model-dependent synthetic engineering discrepancy fixture

**IMPLEMENTED (comparison layer) — production bridge NOT wired.** New
`tests/_v2_corrective_fixture.py` + `tests/test_v2_corrective_model_dependent.py`:
`native-a.pdf` (native `GRID A-B = 9400`, default unit mm) vs raster-only
`scan-b.pdf` (`GRID A-B = 9700`), a matching control band (`GRID B-C = 5000`) and
unrelated nearby grid labels. Proven: the scanned sheet has **no native text layer**
(0 spans) so native-only cannot detect the conflict; a correctly validated
localized reading supports the deterministic comparison function the
`dimension_consistency` skill calls (`compare_dimension_pairs`); the control band
does not fire; a mis-bound element does not fire; a bare marker is incomparable.

**Confirmed gap (independent review E-1).** The V2 `dimension_consistency` skill
gathers only **native** dimensions (`drawing.dimensions`); there is no production
bridge converting a trusted localized visual observation into a
`DimensionObservation`. The fixture proves the comparison layer, **not** production
reachability. Wiring the bridge is a remaining integration step (recorded in the
proposed manifest's `prerequisites`).

## H. Canonical evidence and Engineering Skill integration

**VERIFIED (offline).** Trusted localized observations materialize into the existing
canonical store (`visual_observations`, `render_kind=region`); no parallel store was
added. `_OBSERVATION_TRUSTED` is the single source of truth for trust; coverage and
envelopes are recomputed from canonical evidence. Phase 8 canonical-materialization
and Phase 9 coverage suites pass.

## I. Per-question coverage and unresolved-work correctness

**VERIFIED (offline).** The integrated test shows the corrected localized read
resolves its subject and closes the page-readability requirement
(`unresolved_mandatory=0`, `engineering_complete=True`); the live-style response
leaves the sheet partial with the weak reading still auditable. A resolved dimension
does not close unrelated questions (coverage is per subject/identity). Contradictions
and quarantined readings remain visible in the ledger.

## J. Durable finding/replay assessment

**ASSESSED — projection design, not a gap (ARCHITECTURE_V2 §M.7).** The V2 dev
report's `findings` list is an **advisory projection** recomputed deterministically
from canonical evidence; it is deliberately not a second source of truth. The
**authoritative** candidate findings are durably persisted by the production
pipeline (Phase 3 detection → `findings`; Phase 4 visual discovery →
`visual_findings`). `test_v2_corrective_findings_durability.py` shows the projection
is recomputed identically after reopening the database through a separate
connection. (It does not run a second OS process and does not read persisted
finding rows — stated honestly in the test.)

## K. Independent adversarial review findings and fixes

**Three focused independent reviewers** (coordinate geometry; reuse/fan-out;
evidence/durability) ran read-only. Confirmed findings and disposition:

| id | finding | fix |
|---|---|---|
| F1 (A/B) | normalized mapping used **render** pixels, but the shipped validator expects the **provider-delivered** frame → wrong PDF coord on any provider-downscaled render | `geometry_from_render` now records `provider_img_*`; regression test added |
| F3 (A/B) | a refused normalized coordinate was admitted **coordinate-less** (trusted) | refused readings are now **discarded** (fail closed) |
| F5 (A/B) | truncation/salvage path bypassed the contract | contract applied to salvaged objects |
| F6 (A/B) | explicit `pixel` space overridden by an echoed box | `pixel` honoured verbatim |
| F4 (A/B), C2 | `LOCALIZED_CONTRACT_VERSION` not in request/content identity | added to `_request_fingerprint` and `_content_key` |
| C1 | content attempt ceiling counted rows, not attempts | now sums the durable `attempts` column |
| C3 | in-memory reuse marked a truncated read resolved | reuse now reflects completeness |
| C4/C5 | relevance filter treated `1A`/`2x` as measurements; ignored `evidence_text` | requires a real length family; considers `evidence_text` |
| E-2 | fixture used unitless readings (artifact) | fixture now uses the production default unit on both sides |
| E-3/F-1 | fixture/test docstrings overclaimed | corrected to the comparison layer; durability claim scoped |
| F-2 | manifest workload internally inconsistent | corrected and regenerated |
| E-1 | localized-dimension bridge absent | **NOT fixed — reported as the remaining gap** |

## L. Complete regression results

* **Python:** `python -m pytest tests -q` — **1409 passed, 6 skipped** (final run
  includes the 5 new corrective test modules; 38 corrective tests).
* **Desktop:** `npm run typecheck` → 0; `npm run test:layout` → 27/27 PASSED.
* **Rust:** `cargo test` → 104 passed, 1 ignored, doc-tests OK.
* Failing-first: the new contract/fan-out/integrated tests **fail against the
  pre-change code** (verified by stashing the implementation; the contract module
  and constants did not exist / normalized coordinates were not mapped).

## M. Git commits and remote synchronization

**Commit `d3369e3`** ("fix(v2): Phase 9 live-qualification corrective action —
localized coordinate contract, reuse & fan-out control") on the authoritative root
(`…númera sniða`, confirmed by `git rev-parse --show-toplevel`); pushed to
`origin/master` and verified synchronized (`origin/master == HEAD`). Only synthetic
fixtures, sanitized code, tests, docs and the PROPOSED manifest are committed. No
raw provider captures, credentials, runtime databases, client drawings or
confidential assets. V2 remains disabled by default.

## N. New proposed live DeepSeek qualification manifest

`snapshots/phase9-corrective/deepseek-requalification-manifest.json`
(status **PROPOSED — NOT AUTHORIZED**), built reproducibly by
`tools/v2_corrective_manifest.py`:

* 2 fully synthetic sheets; exact per-file SHA-256; content fingerprint
  `dc2d229e890e1eafb193d3b20ee0be6c2445afb182709fcb9e8dfe1b24444cff`;
* workload: 2 overview reads, 1 justified crop (GRID A-B) + 1 control crop
  (GRID B-C); **max 4 external requests**;
* authorization: explicit content-bound consent, no reuse of the Phase 9
  authorization, V2 off by default, stop after the run;
* `prerequisites`: the localized-dimension bridge must be wired first for the
  model-dependent discrepancy measure to be achievable.

It does **not** amend the previous authorized manifest and authorizes nothing.

## O. Remaining limitations and risks

1. **Localized-dimension bridge (E-1) — the blocking gap.** Without it the
   model-dependent discrepancy is not reachable through the V2 skill.
2. **No live verification.** The corrected contract, reuse and fan-out are proven
   against an instrumented mock only; the real model's compliance with the newly
   stated normalized contract is unverified.
3. **Relevance heuristics** can still suppress a genuine 1–2 digit dimension read as
   a generic token (documented; defaults to relevant when no subject is resolvable).
4. **Noise-tolerant `_content_key` granularity:** the boundary-level `task_kind` is
   in the key, not the per-origin kind; regimes differ by image SHA today, but the
   guarantee is coarser than the docstring implies (documented).
5. **Attempt ceiling** is per content + contract identity; a genuinely new
   strategy/contract is required to retry a permanently unreadable region.

## P. Final verdict

**CORRECTIVE ACTION REQUIRES MORE WORK** — the confirmed localized-dimension bridge
(§6/G) must be implemented and re-reviewed, then re-verified offline, before a
targeted live requalification.
