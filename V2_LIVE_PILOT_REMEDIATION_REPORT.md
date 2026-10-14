# V2 LIVE PILOT — RESPONSE-CONTRACT REMEDIATION REPORT

Focused remediation of the visual evidence contract failure observed in the first
live DeepSeek synthetic pilot. **No live API call was made in this remediation.**
The evidence ladder is unchanged and is applied more strictly than before: the
observed failure shape is still rejected, and the engine does not manufacture trust
for a reading it cannot bind. The scanned sheet is not "made to pass".

Baseline entering the remediation: `07181f2` (the pilot report commit). V2 remains
off by default; no installed data, SLN21, or DEMO21 was touched; no installer was
built; Phase 8 was not started.

---

## A. Proven root cause (evidence vs inference)

**PROVEN (from code + an offline reproduction of the exact failure shape).**

The failure was in our integration, not (only) the model.

1. **The V2 dispatch request carried no output schema and no evidence contract.**
   `bim_engine/v2_provider_integration.build_provider_task` built the user prompt
   as an ad-hoc one-liner ("… inspect the drawing and report every reading you can
   read, with its location. Question: …"). The shared, versioned discovery schema
   (`visual_schema.DISCOVERY_SCHEMA_DOC`) — the only thing that names the mandatory
   fields `observations[].text_seen` and `evidence_text` — was **never included**;
   `discovery_user_prompt` was never called on the V2 path. The system prompt only
   said "Respond with a single JSON object and nothing else."
   - Read-only proof: the pre-fix request (`git show HEAD:…v2_provider_integration.py`)
     contains **none** of the tokens `observations`, `text_seen`, `evidence_text`,
     `confidence` (only the system methodology, which does not name the JSON fields).
   - Consequently the model returned structured JSON (HTTP 200, `finish_reason=stop`,
     `method=whole`) whose observation objects used non-contracted keys, so
     `visual_schema._validate_observation` rejected each at the first gate
     (`if not text_seen and not evidence: return None`) — the observed
     `observation rejected: unsupported/empty` (7 of 7).
   - Reproduction: a body shaped like the model's output
     (`{"observations":[{"type":…,"value":…,"location":…,"description":…}]}`)
     against the pilot fixture yields exactly `unusable_response` (1) and leaves the
     region open.

2. **The V2 dispatch supplied a bare `ValidationContext` (latent adapter defect).**
   `v2_dev_runtime._run_pass` built `ValidationContext(page_uid=page)` with
   `render=None`, `render_kind=None`, `source_text=""` and no identifiers. Even a
   schema-perfect reading with coordinates therefore could not be coordinate-mapped
   (rejected), and identifier evidence could not be corroborated or quarantined.

3. **The render regime must be honest.** A "necessary" V2 region is a *whole page*
   (the follow-up's only source is `page:<uid>`; there is no crop geometry), so it
   must be labelled `page_overview`. This report's first draft had labelled it
   `region_discovery` to match V1's unreadable-page fallback; an independent review
   proved that this newly exposes a false-acceptance path —
   `visual_schema.verify_short_label_evidence` trusts **any** short label read from a
   high-resolution regime *without* requiring any coordinate, and
   `evidence_level_for` then forces `localized=True`, so a bare fabricated numeric
   dimension could become `ai_supported_candidate`. That is corrected here: the
   regime is `page_overview`, so a short label from a whole page is quarantined
   (`overview_only_small_text`) instead of trusted.

**Explicitly not the cause (checked):** the provider transport, response-format
selection (`json_object`), JSON extraction/truncation salvage, and the durable
exactly-once accounting all behaved correctly. The model emitted valid JSON; it was
never asked for the fields the validator requires.

---

## B. Prompt / schema / adapter corrections (IMPLEMENTED)

| Area | Change |
|---|---|
| Request contract | New `v2_provider_integration.region_read_user_prompt` names the exact region, page and unresolved question (with its reason code) and embeds the shared `DISCOVERY_SCHEMA_DOC` plus an explicit, versioned evidence contract: verbatim `text_seen`; visual `evidence_text`; pixel `image_x`/`image_y`; uncertainty via `requires_further_inspection`; empty/no observation when nothing is legible; and the statement that an observation with neither `text_seen` nor `evidence_text` is discarded. A conciseness rule was added to bound output size. |
| Versioning / identity | New `v2_provider_boundary.V2_REGION_READ_PROMPT_VERSION = "2.0.0"` is part of the request fingerprint and of the committed provenance, and is recorded on the dispatch plan and task. A result produced under a superseded contract is never reused as current. |
| Validation adapter | A necessary V2 read now supplies the real `ValidationContext`: the render transform (provider-normalized pixel→PDF mapping), the render kind, the page's native extracted text (untrusted corroboration only), and known/allowed/manifest identifiers. |
| Render regime | Kept the honest **`page_overview`** (a whole page is not a localized crop). A short numeric label from a whole-page image is therefore quarantined, not trusted; a genuinely localized crop is required to trust a short label. |
| Evidence ladder | **Unchanged and not weakened.** No mandatory field removed, no aliasing added, no source text manufactured, no model statement promoted to a verified fact, no short label trusted from a whole-page read. |

The fix is "correct the prompt/request schema so the model provides the evidence
required" (the mission's default), not a lossy normalisation.

---

## C. Visual fixture verification and independent ground truth (PROVEN)

Built the exact pilot collection through the production extract→index path and
inspected the sources and the submitted image independently of any model response:

| Source | Native text | Role |
|---|---|---|
| `plan-a.pdf` (AR) | 173 chars; contains `7200`, `5400` | planted conflict side A |
| `burd-b.pdf` (ST) | 173 chars; contains `7500`, `5400` | planted conflict side B |
| `scan-c.pdf` (VS) | **0 chars, 1 image** (raster-only) | the necessary visual read |

- The scanned sheet's visual ground truth is re-derived independently by
  regenerating the same source drawing the scanner rasterised
  (`drawing_pdf(number=…-VS, dimensions=((AB,"9500"),))`), whose text layer contains
  `9500` under GRID A-B at ≈(282 pt, 697 pt), 12 pt font; the scan is a faithful
  full-page raster of that source (same 1191×842 pt page frame).
- The scan is **not blank**: at 150 dpi it is 2482×1755 px with substantial non-white
  ink. It genuinely carries legible engineering information.
- The image the V2 pilot submits: 1985×1404 px → provider-normalized to
  1546×1093 px (scale 0.779); a 12 pt label is ≈**15.6 px** tall to the model
  (plan target `MIN_EFFECTIVE_LABEL_PX = 11`), i.e. legible.
- Independent regression:
  `test_v2_response_contract.py::test_fixture_scanned_sheet_is_genuinely_unreadable_natively`.

---

## D. Offline evidence-validation results (VERIFIED)

Deterministic mock responses, real synthetic render, no network:

| Response shape | Outcome | Admitted? |
|---|---|---|
| Observed pilot shape (`type/value/location/description`) | `unusable_response` | no — region stays open |
| `observations: []` | `unusable_response` | no |
| Non-JSON body | `malformed_response` | no |
| Truncated body (complete object salvaged) | `truncated_salvaged` | retained, **not** resolved/committed |
| Short label `9500` from a whole-page image (with coords) | admitted but `overview_only_small_text` / `evidence_quarantined` | **not trusted** |
| Coordinate-bound non-fragment read (note/view label) | `validated`/`validated_coordinate_approximate`, `evidence_localized`, `recognition_basis=visual` | **yes** |
| Only `evidence_text` (no `text_seen`) | dispatched | yes |
| Coordinates outside the image | `rejected` / `evidence_quarantined` | not trusted |
| Fabricated identifier on a text page | `quarantined_unverified_identifier` | not trusted |
| Mixed outcomes in one response | trusted + rejected preserved; the field-less one dropped | partial |
| Repeated identical request | `reused_durable_result` | no re-bill |

Regression module: `tests/test_v2_response_contract.py` (16 tests). The
**non-vacuous gate tests** (they fail against the pre-fix contract/adapter) are
`test_region_read_prompt_carries_the_schema_and_evidence_fields` (the pre-fix prompt
has no `text_seen`/`evidence_text`/`observations`),
`test_region_read_request_contract_version_is_part_of_identity` (the pre-fix
fingerprint lacks the contract version) and
`test_short_label_from_a_whole_page_read_is_quarantined_not_trusted` (the pre-fix
bare context yielded `rejected`, and the withdrawn intermediate regime yielded
`short_label_localized_supported`). The remaining tests are guard tests that hold
before and after this change (they exercise unchanged validator/accounting paths)
and are not evidence of the fix by themselves.

---

## E. Canonical evidence and coverage integration results (VERIFIED / LIMITATION)

- **VERIFIED (consumption path).** An admitted, coordinate-bound observation projects
  to the canonical evidence model as an `ai_supported_candidate` visual-observation
  envelope, and a genuine readability-gap requirement
  (`derive_evidence_gap_requirements`) becomes **satisfied** once such evidence
  exists; a quarantined observation does **not** satisfy it. Regressions:
  `test_trusted_observation_satisfies_the_gap_requirement` /
  `test_quarantined_observation_does_not_satisfy_the_gap_requirement`.
- **Coverage is not inflated.** A committed provider read leaves
  `engineering_complete=false`, `partial_coverage=true`: a syntactically valid object
  never closes the scanned sheet. Regression:
  `test_short_label_from_a_whole_page_read_is_quarantined_not_trusted`.
- **LIMITATION (unchanged boundary).** The V2 dev runtime commits validated
  observations to the durable provider ledger but does **not** materialise them into
  the canonical `visual_observations` table; routing model evidence into synthesis
  remains the documented Phase 6 boundary. Wiring that routing is a separate, larger
  change and was deliberately not started here (AGENTS.md: no new parallel
  pipelines).
- **LIMITATION (recorded).** `resolved_question` on a committed provider result is
  true whenever at least one observation was admitted (even a quarantined one). It is
  an inert per-task transport signal — stored in the durable payload and returned on
  the outcome, not consumed by the coverage/question ledger — so it cannot close an
  engineering question. Tightening it would change the Phase 6 contract.

---

## F. Diagnostic capture and confidentiality (IMPLEMENTED / VERIFIED)

New `bim_engine/v2_diagnostic_capture.py`:

- **Default off.** `diagnostic_capture_from_env` returns `None` unless
  `BIM_V2_LIVE_PILOT_DIAGNOSTIC_DIR` is set (opt-in).
- **Synthetic-only, fail-closed at the factory *and* the class.** The directory must
  resolve inside an authorized synthetic root (`BIM_V2_SYNTHETIC_ROOTS`) and not
  be/contain an installed or portable production root, else `V2DiagnosticError`;
  `save(path=…)` independently re-confines the write to the capture's own directory.
- **Credential-scrubbing (best-effort, honestly labelled).** Records are built by
  `raw_response_store.build_record`; free text is scrubbed via
  `redaction.redact_text` — now also covering `Authorization:`/`x-api-key`/`api_key=`
  header shapes without knowing the value — known secret env values, and `Bearer`/
  `sk-…` token shapes. Images are stored as hashes only; the provider-controlled
  `usage.raw` object is not retained; no `Authorization` header is present in a
  `VisionResponse`. A credential whose value is under an unknown name and whose shape
  is unrecognised cannot be detected by value — the document is therefore labelled
  sensitive and must never be published.
- **Separate from evidence.** One JSON document inside the pilot directory; never the
  durable ledger, canonical evidence or `visual_observations`. A capture fault is
  swallowed (the analysis is unaffected).
- **Wired** optionally through `dispatch_task` → `dispatch_provider_requests` →
  `run_v2_dev_analysis` → `run_live_pilot` → `tools/v2_live_pilot_run.py`. Default
  `None`.

Regression module: `tests/test_v2_diagnostic_capture.py` (9 tests), including
credential-injection, header-shape, confinement and capture-fault-isolation tests.

---

## G. Provider recovery and attempt accounting (VERIFIED)

- The paid HTTP-200 `unusable_response` is durably counted exactly once per external
  attempt (`provider_request_count` +1), recorded as a retryable failure, and
  **never** committed as a verified result.
- **Fail-safe on failure (correction):** an exception from `provider.analyze` (the
  request may already have been transmitted) or from response validation now records
  a durable attempt before re-raising, so the experiment-wide ceiling cannot be
  under-counted; repeated invocations do not multiply external requests.
- Offline replay (`provider=None`) dispatches nothing externally and renders nothing.
- Provider-side exactly-once is **not** claimed; a crash after request transmission
  is reported accurately. Regression module: `tests/test_v2_pilot_accounting.py`
  (4 tests), incl. `test_a_dispatch_that_raises_is_still_durably_counted`.
- **RESIDUAL (inherent):** a hard process kill in the interval between the HTTP
  request being transmitted and the first durable write cannot be recorded locally
  (no provider-side idempotency key is used). This is stated, not hidden; the first
  pilot's own crash occurred *after* the durable record and was correctly counted.

---

## H. Independent review findings

Three independent adversarial reviews (read-only, falsification mandate) assessed
the request contract, adapter correctness, false acceptance/rejection,
identity/versioning, backward compatibility, capture confidentiality/confinement and
attempt accounting. Confirmed defects were corrected with non-vacuous regressions.

### H.1 Contract / adapter review

| id | Severity | Finding | Correction |
|---|---|---|---|
| F1 | **HIGH (proven)** | Labelling the full-page render `region_discovery` made **any** short label trusted with no required coordinate (`verify_short_label_evidence` falls through to `VALID_SHORT_LABEL_SUPPORTED` for any high-res kind; `evidence_level_for` then forces `localized=True`); a fabricated bare dimension could become `ai_supported_candidate`. | Reverted the regime to `page_overview`: a short label from a whole-page image is quarantined. Regression: `test_short_label_from_a_whole_page_read_is_quarantined_not_trusted` (+ `test_out_of_bounds_coordinates_are_not_trusted`). |
| F2 | MED (proven) | A full-page render labelled a "higher-resolution crop" overstates resolution. | Same correction (honest `page_overview`); a genuinely localized crop remains the future path to trusting a short label. |
| F3 | MED (proven) | Durable reuse keys only on the fingerprint; an edit to the prompt text without bumping the version constant would silently reuse stale results. | Documented; the version constant is the identity component and a test proves a bump changes the fingerprint (`test_region_read_request_contract_version_is_part_of_identity`). Prompt text must be treated as version-bumping. |
| F4 | LOW (proven) | One assertion in the prompt test was vacuous (`requires_further_inspection` also appears in the system prompt). | Assertions now target `task.user_prompt` only. |
| F5 | LOW (proven) | The new prompt dropped the conciseness rule (truncation risk). | A conciseness/no-padding rule was added. |

**Could not break:** long-identifier fabrication (→ unverified/quarantined);
out-of-bounds coordinates (→ rejected); malformed/empty/truncated (→
unusable/malformed/truncated); backward compatibility (all new parameters default,
dataclass fields appended with defaults); the version bump changes identity.

### H.2 Capture / accounting review

| id | Severity | Finding | Correction |
|---|---|---|---|
| F6 | MED (proven) | A capture fault aborted the pass (claiming it could not). | Capture call wrapped; a diagnostic fault is swallowed. Regression: `test_capture_fault_never_alters_the_analysis`. |
| F7 | HIGH/MED (proven) | A dispatch that raised between `analyze` and the durable record lost the attempt → ceiling could be under-counted. | Fail-safe attempt record on `analyze`/validation exception (see G). Regression: `test_a_dispatch_that_raises_is_still_durably_counted`. |
| F1 | MED (proven) | Redaction only covered four env names + `Bearer`/`sk-` shapes; the docstring overclaimed. | Added header/assignment-shape redaction; docstring and the document's `credential_redaction` field state the residual honestly. Regression: `test_auth_header_shapes_are_redacted_without_knowing_the_value`. |
| F3/F4 | MED/LOW (proven) | Confinement lived in the factory, not the class; the test was vacuous. | `save()` re-confines to the capture directory; the test now attempts a real outside write. |
| F9 | LOW (proven) | The accounting tests exercise pre-existing durability code. | Docstring reworded to "verification"; the new fail-safe path is covered by its own test. |

**Could not break:** disabled-by-default; env-var traversal and symlink/junction
escape; missing synthetic root; unusable HTTP-200 counted once and never committed;
reuse without duplicate billing; no evidence-path write; exactly-once not claimed.

### H.3 Third contract/adapter reviewer (reviewed a superseded revision)

The first, long-running contract/adapter reviewer returned after commit `cfe6063`
and had reviewed the **withdrawn intermediate revision** (before the regime revert
and the capture-fault fix). Its live findings against that revision are therefore
already resolved: F1 (capture fault aborts the analysis) → fixed and covered by
`test_capture_fault_never_alters_the_analysis`; F6 (full-page render labelled
`region_discovery` widens short-label trust) → fixed by the regime revert and
covered by `test_short_label_from_a_whole_page_read_is_quarantined_not_trusted`.

Two accuracy points still applied and were corrected here:
- **F2** — the CHANGELOG/report claimed *all* new tests fail pre-fix. Corrected to
  name only the non-vacuous gate tests (above); the rest are guard tests valid
  before and after.
- **F4** — "a fabricated identifier is quarantined" is only true on a page with
  native text; on a raster-only page with no native text the identifier is recorded
  `unverified_target_reference` (never a trusted target). The wording was softened.

Its remaining points were assessed as non-applicable or already handled:
- **F5** (provider-normalized coordinate branch untested) — the pilot page's render
  is 1985×1404 → 1546×1093 px, so `provider_scale < 1.0` **is** exercised; the
  localized-text test admits `validated_coordinate_approximate`, which only occurs
  on that branch, and asserts a non-null mapped `pdf_x/pdf_y`.
- **F3** (`resolved_question: True` for an all-rejected response) — pre-existing
  Phase 6 semantics, disclosed as a LIMITATION (E) rather than changed; the new
  tests do **not** assert it, so it is not newly locked in.
- **F7** — `region_read_prompt_version` is not carried into the diagnostic-capture
  record (it is in the durable payload/provenance); the class-level confinement was
  added (H.2 F3/F4).

---

## I. Full regression results

| Suite | Result |
|---|---|
| Engine `python -m pytest tests -q` | **1258 passed, 6 skipped** |
| Rust `cargo test` (desktop/src-tauri) | **107 passed, 1 ignored** |
| Desktop `npm run typecheck` | passed |
| Desktop `npm run test:layout` | **27/27 checks passed** |

New/changed engine tests: `test_v2_response_contract.py` (16),
`test_v2_diagnostic_capture.py` (9), `test_v2_pilot_accounting.py` (4). No existing
test was weakened. `test_phase5i_frozen_artifacts` still passes — `visual_schema.py`
and `constants.py` were deliberately **not** modified (the F1 fix was achieved by
correcting the render regime, not the frozen validator).

---

## J. Git commit and remote verification

Baseline `07181f2`. Changes are committed and pushed to `origin`
(`https://github.com/GunniEinars/Teikningayfirfer-.git`); commit hash and remote
verification are recorded in the task completion message. No runtime provider
response, secret, or client content is committed; diagnostic artifacts live only in
the pilot directory (outside the repository).

---

## K. Revised proposal for ONE separately authorized live synthetic re-test

Scope: **one** live run, same synthetic fixture, corrected contract, explicitly
authorized. No new experiment; the cumulative counter continues from the prior
pilot's 2.

- **Preconditions.** `BIM_V2_DEV=1`; `BIM_V2_SYNTHETIC_ROOTS=<disposable synthetic
  root>`; `BIM_V2_LIVE_PILOT=1` with `ID`/`CONTENT`(current fingerprint)/`MAX_REQUESTS`;
  `DEEPSEEK_API_KEY` present (never printed/stored).
- **Ceiling.** `BIM_V2_LIVE_PILOT_MAX_REQUESTS=3` (one necessary region ⇒ expected
  **1** external request; ≤2 on a retryable failure; fail-safe accounting).
- **Diagnostic capture.** `BIM_V2_LIVE_PILOT_DIAGNOSTIC_DIR=<pilot root>/diagnostics`
  (inside the synthetic root), so the raw—redacted—body is retained this time.
- **Expected cost.** Prompt text grows from ≈0.4k to ≈1.4k input tokens (the schema);
  ≈1.4k in / ≤1k out ⇒ ≈$0.001–0.002.
- **Revised success criteria.** The re-test passes if the response is
  **schema-conformant** and either:
  1. the engine admits at least one **coordinate-bound, genuinely localized** reading
     (a note / view label / identifier → `evidence_localized`, `recognition_basis=visual`),
     which is a real visual contribution to the readability question; **or**
  2. the model honestly reports that nothing is legible
     (`requires_further_inspection` / empty `observations`) — and the scanned sheet
     correctly stays an open question.
  A *short numeric dimension* read from the whole-page image is expected to be
  **quarantined** (`overview_only_small_text`) — that is a correct, not a failing,
  outcome. Closing the scanned sheet's readability gap then requires the canonical
  routing step (out of scope here).
- **Abort conditions.** Any content-fingerprint mismatch, missing gate, ceiling
  reached, or an unexpected request ⇒ stop, no retry.
- **Out of scope.** Enabling V2 for production, routing model evidence into
  synthesis, an adaptive tiling/localized-crop regime (the future path to trusting a
  short label), installer/release, Phase 8.

**This re-test is not authorized by this task and must not be run without a fresh,
explicit operator authorization.**

---

## Final verdict

**READY FOR SECOND LIVE SYNTHETIC PILOT AUTHORIZATION.**

The response-contract root cause is proven and corrected at the narrowest
authoritative layer (the request contract and its validation adapter). No evidence
was weakened — and one newly-exposed false-acceptance path was removed by keeping
the render regime honest. Genuine, coordinate-bound visual evidence is admitted as a
trustworthy localized candidate while unusable evidence is rejected and short labels
from a whole-page image are quarantined. The diagnostic capture and attempt
accounting are bounded, confidential and durable; the canonical-coverage routing
boundary is stated explicitly rather than hidden.
