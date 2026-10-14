# V2 SECOND LIVE DEEPSEEK SYNTHETIC PILOT — EXECUTION REPORT

Roadmap: `ARCHITECTURE_V2.md` §M (Phase 8). This report records the **second real
(paid, external) V2 DeepSeek pilot**, executed under the explicit, one-request
authorization in the operator request of 2026-10-14, using the corrected
region-read response contract from `V2_LIVE_PILOT_REMEDIATION_REPORT.md`.

Honesty legend: **PROVEN** = observed directly from code/runtime/durable state in
this session; **IMPLEMENTED** = production/qualification code added; **VERIFIED** =
a specific runtime path was exercised here; **NOT VERIFIED** = needs another
environment/provider/reviewer; **LIMITATION** = a boundary intentionally left in
place.

Related documents: [V2_LIVE_PILOT_REPORT.md](V2_LIVE_PILOT_REPORT.md) (first pilot),
[V2_LIVE_PILOT_REMEDIATION_REPORT.md](V2_LIVE_PILOT_REMEDIATION_REPORT.md) (contract
fix), [V2_LIVE_PILOT_PREP_REPORT.md](V2_LIVE_PILOT_PREP_REPORT.md),
[ARCHITECTURE_V2.md](ARCHITECTURE_V2.md) (§M), [AGENTS.md](AGENTS.md),
[GIT_WORKFLOW.md](GIT_WORKFLOW.md), [CHANGELOG.md](CHANGELOG.md).

---

## Verdict

**SECOND LIVE SYNTHETIC PILOT — PARTIALLY PASSED.**

The corrected **visual-evidence contract is PROVEN fixed**: unlike the first
pilot's `unusable_response` (7/7 observations rejected for lacking
`text_seen`/`evidence_text`), this run produced a schema-conformant response whose
committed observations all carried the mandatory evidence fields, were bound to the
source page by pixel→PDF coordinate mapping, and were classified by the evidence
ladder exactly as designed (5 trusted coordinate-approximate reads; 7 short labels
from the whole-page overview correctly **quarantined**, not trusted).

The pilot is **not** a full pass because the run did **not** complete the
model-assisted engineering review: the committed model observations were **not**
materialised into the canonical `visual_observations` evidence model, so the scanned
sheet's coverage requirement stayed **open** (`engineering_complete=false`,
`partial_coverage=true`, collection coverage 5/6). This is the **pre-declared,
out-of-scope Phase 6 canonical-routing boundary** documented in the remediation
report (§E) — it is an integration gap, **not** a model failure, **not** an engine
validation failure, and **not** a regression. The pilot was **not** expanded to
close it.

---

## 1. Pilot identity and source revision

**PROVEN.**

- Authoritative repository root: `…\Yfirferð teikninga númera sniða`
  (`git rev-parse --show-toplevel`).
- Git revision at execution: **`898e2bd261ba94c5f552059f75d88f29fe0fbd67`** (clean
  tree on entry; equal to `origin/master`).
- Pilot identity: `pilot-898e2bd-second`.
- Authorization mechanism: the established V2 live-pilot gates (no new mechanism).
- Content fingerprint (authorization-bound): `2518f1db4ea6c39503171fb0af648883374f677f6bf2b8ae92a4db9b5dc9aeb4`.
- Disposable synthetic root (only writable location):
  `C:\Users\goe\AppData\Local\Temp\kilo\v2pilot2_898e2bd`.

| Field | Value |
|---|---|
| pilot.kind | `second_live_deepseek_synthetic_pilot` (same three-sheet fixture) |
| run_id | `run-20261014-183651-2e689ff1` |
| content_fingerprint | `2518f1db…dc9aeb4` |
| snapshot_id | `fd8f1c0512608bf26a35225ca471a634010d88d5e87e5af0ac02a997756f6dd2` |
| plan_digest | `ecd9fcbd70a374da4f0e39199c0656bd37695d9dc7d2edef2b2d063ec9a6421a` |
| necessary regions | 1 (the scanned sheet) |
| unnecessary regions | 0 |
| authorization.max_requests | **1** (this experiment only) |
| provider_concurrency | 1 (single active dispatcher) |
| model / prompt / schema | `deepseek-flash` (DeepSeek-V4.1-Flash) / `5b.0` / `4.3.0` |
| region-read contract version | `2.0.0` |

---

## 2. Pre-dispatch verification (A2)

**PROVEN**, all performed **before** the single external request:

- **Synthetic content and fingerprints.** The three synthetic PDFs were generated
  offline through the production extract→index path
  (`tools/v2_pilot_manifest.py` → `tests/_v2_pilot_fixture.project_deepseek_pilot`);
  the on-disk SHA-256 was **independently recomputed** and matched the manifest
  exactly:

  | Source | SHA-256 (recomputed = manifest) |
  |---|---|
  | `plan-a.pdf` (AR) | `fec7a323c13b4cc15c8151417df15746747a7537b0b10a5d54849d41f25c32fd` |
  | `burd-b.pdf` (ST) | `efa64adc35de1f6e61e10685f348764649c6cb07e4efe6e3512f5fac2c8e18d1` |
  | `scan-c.pdf` (VS) | `98578cd7217ef5205e149d9a4033ddb1566d4ff87b2867d5d878275faecb6ad2` |

- **Authorized pilot root**: `…\Temp\kilo\v2pilot2_898e2bd` (default-deny allowlist;
  the installed `%LOCALAPPDATA%\Teikningayfirferd` and portable
  `%USERPROFILE%\.teikningayfirferd` roots are refused even if listed).
- **Actual SQLite destination**: `…\v2pilot2_898e2bd\deepseek_pilot\data\bim_review.sqlite3`
  (inside the authorized root; a fresh disposable DB).
- **Gates**: `BIM_V2_DEV=1`, `BIM_V2_SYNTHETIC_ROOTS=<pilot root>`,
  `BIM_V2_LIVE_PILOT=1`, `BIM_V2_LIVE_PILOT_ID`, `BIM_V2_LIVE_PILOT_CONTENT`
  (the fingerprint above), `BIM_V2_LIVE_PILOT_MAX_REQUESTS=1`. No `BIM_VISUAL_*`,
  production, SLN21 or DEMO21 variable was set.
- **Credential mechanism**: `DEEPSEEK_API_KEY` present in the process environment
  (injected by the shell); read at call time by `vision.build_provider`; never
  printed, exported, copied or re-stored. A network-free construction probe
  (`build_deepseek_provider`) yielded `is_live=True`, `kind=deepseek`,
  `model=deepseek-flash`, `max_retries=0`; provenance never contains the key.
- **Expected visual question and region**: one necessary read of the raster-only
  scanned sheet (`scan-c.pdf`, page
  `071aabd89d049a5993977f9fa804265399edb0bd829215518db9e323b577f021`), region key
  `f4750410…22713f`, origin `native_evidence_incomplete`.
- **Request schema / required fields**: the dispatch now uses
  `v2_provider_integration.region_read_user_prompt`, which embeds the shared,
  versioned `visual_schema.DISCOVERY_SCHEMA_DOC` and states the mandatory evidence
  fields (`text_seen` verbatim, `evidence_text`, pixel `image_x`/`image_y`,
  `requires_further_inspection`), and that an observation with neither `text_seen`
  nor `evidence_text` is discarded.
- **Coordinates and source-page binding**: the render regime is the honest
  `page_overview`; the dispatch supplies a real `ValidationContext` carrying the
  render transform and the page's native text; the provider-normalized pixel→PDF
  mapping binds each observation to the source page.
- **Durable accounting before dispatch**: the plan's requirements are persisted in
  the durable ledger and the request ceiling is a hard pre-dispatch check
  (`live_requests >= max_live_requests`); a durable attempt is recorded for every
  paid call (including failures).
- **Reachability**: a harmless TCP connect to `api.deepseek.com:443` succeeded
  before the request (no API call, no content, no credential).

Negative controls confirmed the pilot could not reach installed, portable, SLN21 or
DEMO21 data through the allowlist.

---

## 3. Expected vs actual provider requests

**PROVEN.**

| | Value |
|---|---|
| Expected necessary live requests (manifest) | **1** |
| Authorized ceiling | **1** |
| Actual external attempts | **1** |
| Actual external requests (committed) | **1** |
| Retries | **0** (`max_retries=0`) |
| Duplicates / repeated dispatch | **0** |
| `provider_outcomes` | `{"dispatched": 1}` |
| durable `provider_request_count()` | **1** (`attempts=0 + completed=1`) |

The one-request ceiling was honoured exactly. The runner is a **single-pass**
runner (`run_v2_dev_analysis`), so the per-invocation ceiling equals the
experiment-wide ceiling; no second round, follow-up round or autonomous retry was
performed. Further live dispatch is **disabled** for the remainder of this
assignment.

---

## 4. Actual DeepSeek response and validation

**PROVEN (from durable state and the redacted diagnostic capture).**

| | Value |
|---|---|
| HTTP | `200 OK` |
| finish_reason | `stop` (not truncated) |
| provider / model | `deepseek` / `deepseek-flash` |
| latency | 5738 ms (dispatch timing 5741.3 ms) |
| input / output tokens | 2556 / 1390 (total 3946) |
| cost (USD, off-peak ×0.5) | 0.001198584 |
| validation outcome | **`dispatched`** (usable, complete) |
| observations admitted | **12** (all carried `text_seen` **and** `evidence_text`) |

This is the decisive contrast with the first pilot: the first pilot's response
parsed but **every** observation was rejected (`unusable_response`,
`observation rejected: unsupported/empty`). This run's response carried the
required fields because the request now states the contract explicitly.

**Admitted observations, classified by the evidence ladder (durable `validation_status`):**

| # | `text_seen` | `validation_status` | Trusted? | `pdf_x`/`pdf_y` |
|---|---|---|---|---|
| 1 | `Allar viddir í mm nema annað se tekið fram.` (note) | `validated_coordinate_approximate` | yes (multi-char, coordinate-bound) | 70.9 / 181.8 |
| 2 | `9500` (dimension) | `overview_only_small_text` | **no — quarantined** | 305.1 / 648.8 |
| 3 | `Grunnmynd` (view id) | `validated_coordinate_approximate` | yes | 957.0 / 626.4 |
| 4 | `90071-VS-902-30200-1-00-A41` (sheet no.) | `validated_coordinate_approximate` | yes | 957.0 / 594.8 |
| 5 | `Grunnteikning` (type) | `validated_coordinate_approximate` | yes | 957.0 / 616.4 |
| 6 | `1:50` (scale) | `validated_coordinate_approximate` | yes | 1097.2 / 626.4 |
| 7–12 | `A`, `B`, `C`, `1`, `2`, `3` (grid) | `overview_only_small_text` | **no — quarantined** | mapped |

**Totals:** 5 `validated_coordinate_approximate`, 7 `overview_only_small_text`.
Every observation was coordinate-mapped into PDF space (non-null `pdf_x`/`pdf_y`)
and bound to the scanned page in its durable provenance
(`page_uid`/`region_key`/`question_id`/`origin`).

- The quarantined short labels are **not** trusted: a short numeric/single-char
  label read only from a full-page overview cannot become a trusted identifier
  (`overview_only_small_text`) — exactly the honest behaviour the remediation
  insisted on. The `9500` reading on the raster-only sheet is therefore retained as
  a **candidate**, not a verified fact.
- Icelandic text round-tripped correctly: `í`, `að`, `tekið`, `Mælikvarði` are
  intact in both the diagnostic capture and the durable observation payload.

---

## 5. Visual ground-truth comparison

**PROVEN** (independent ground truth re-derived from the fixture, not from the
model's answer).

| Ground-truth item | Expected | Observed | Result |
|---|---|---|---|
| Planted natively-readable conflict | `GRID A-B` 7200 vs 7500 (plan-a ↔ burd-b) | finding `GRID A-B` `[7500, 7200]`, `evidence_class=verified`, skill `dimension_consistency` | **matched** |
| Must **not** fire | `GRID B-C` (equivalent 5400) | no such finding | **no false positive** |
| Provider calls for natively-answerable work | 0 | the conflict is a deterministic native finding; the single provider call targeted only the scanned sheet | **matched** |
| Scanned-sheet identifier | `90071-VS-902-30200-1-00-A41` | model read that exact sheet number (validated, coordinate-approximate) | **matched** |
| Scanned-sheet dimension | `9500` under GRID A-B (raster-only) | model read `9500` (admitted but **quarantined** as a short whole-page label) | **matched but not trusted** — correct |
| Necessary visual inspections | 1 (the scanned sheet) | `necessary_follow_ups=1`, `unnecessary_follow_ups=0`, `rendered_regions=1` | **matched** |
| Open-question origin | `native_evidence_incomplete` | the single open question has that origin | **matched** |

The model **correctly read legible engineering information from a page whose native
text layer is empty** (drawing number, drawing type, scale, note, grid labels,
dimension) — a genuine visual contribution. Its short dimension reading was
nevertheless correctly quarantined, so no false precision is claimed.

---

## 6. Canonical evidence admission and specialist consumption

**PROVEN (with an explicit gap).**

- The provider result was committed **exactly once** to the durable ledger:
  one `provider_visual_read` row, `status=completed`, `attempts=0`, carrying 12
  serialized observations and full provenance.
- **The observations were NOT materialised into the canonical evidence model.**
  The `visual_observations` table exists and contains **0 rows** after the run.
  Consequently no canonical evidence was created, no specialist consumed model
  evidence, and the scanned sheet's readability requirement is **not satisfied**.
  This is the documented Phase 6 boundary (remediation report §E:
  "the V2 dev runtime … does not materialise them into the canonical
  `visual_observations` table; routing model evidence into synthesis remains the
  documented Phase 6 boundary").
- The `resolved_question` transport signal on the committed result is `true`
  (at least one observation was admitted). As previously disclosed, it is an inert
  per-task signalling field and did **not** close the engineering question: the
  question ledger keeps the scanned sheet **open**.

**Distinction (per the mission's A4):**

| Layer | State |
|---|---|
| Correctly formed DeepSeek response | **yes** |
| Admissible, source-bound model observation | **yes** (12; 5 trusted, 7 quarantined) |
| Evidence accepted by the canonical model | **no** (0 rows in `visual_observations`) |
| Evidence consumed by an Engineering Skill | **no** |
| Engineering question genuinely resolved | **no** |
| Overall engineering coverage completed | **no** (5/6) |

---

## 7. Coverage and unresolved questions

**PROVEN.**

- `execution_status = "insufficient"`, `engineering_complete = false`,
  `partial_coverage = true`.
- Scanned page coverage: `planned=1, resolved=0, open_questions=1,
  completeness="not_covered"`.
- Collection coverage: `planned=6, resolved=5, completeness="partial"`.
- **Exactly one unresolved question**, correctly preserved open:
  `can the content of page 071aabd8…f021 be read at all? its native extraction was
  insufficient and requires an alternative read` (origin `native_evidence_incomplete`).
- The scanned sheet is **not** presented as resolved. The report does **not** claim
  a completed model-assisted engineering review.

---

## 8. Amplification, duplication and performance

**PROVEN.**

- `rendered_regions=1`, `necessary_follow_ups=1`, `unnecessary_follow_ups=0`,
  `provider_requests=1`, `live_requests=1` — no amplification, no duplicate or
  unnecessary work, no follow-up rounds.
- Durable counts: `completed=6, deferred=1` (the deferred row is a
  non-necessary follow-up; no provider call), all others 0.
- Internal timings (ms): plan 2.9, durable-plan 0.7, orchestrate 3.4,
  durable-mirror 0.8, render 106.6, **provider dispatch 5741.3**. Provider latency
  dominates; nothing else is anomalous.
- Cost 0.001198584 USD — well inside the manifest's conservative upper bound
  (0.002758 USD).

---

## 9. Isolation and confidentiality

**PROVEN.**

- The only database written was the disposable pilot DB inside the authorized
  temp root. The installed root `%LOCALAPPDATA%\Teikningayfirferd` (newest file
  modified 2026-10-13, 23:28) and the portable root
  `%USERPROFILE%\.teikningayfirferd` (newest file modified 2026-10-12, 11:19) were
  **not** modified: both predate the 2026-10-14 18:36–18:37 pilot window.
  (An independent reviewer confirmed no engine database outside the pilot root was
  written in the window; the only near-window writes were unrelated IDE/pytest
  temporary stores that touch no data root.)
- SLN21 and DEMO21 were never referenced; no installed data was readable through
  the allowlist.
- The only content transmitted to DeepSeek was the rendered image of one
  **synthetic** scanned sheet, plus the synthetic prompt. No client, employer or
  installed content was transmitted.
- The diagnostic capture (opt-in, inside the synthetic root) is redacted
  (credential scrubbing; images stored as hashes only), contains synthetic content
  only, is **not** canonical evidence and is **not** committed.

---

## 10. Independent review

An independent read-only **adversarial review** (falsification mandate; separate
reviewer, read-only, no network, DB reads via `sqlite3` immutable/read-only)
re-verified this report's claims **directly against the durable database, the
diagnostic capture and the code** (not merely the JSON):

| Claim | Verdict |
|---|---|
| 1. Exactly one external request; one `provider_visual_read` row (`completed`, `attempts=0`); `provider_request_count()=1`; no retry/duplicate | **SUPPORTED** |
| 2. Schema-conformant response; every committed observation has `text_seen`/`evidence_text`; first-pilot defect did not recur | **SUPPORTED** |
| 3. Short labels from `page_overview` quarantined; multi-char reads `validated_coordinate_approximate` with non-null coords; honest regime | **SUPPORTED** |
| 4. `engineering_complete=false` / `partial_coverage=true`; scanned page `not_covered`; `visual_observations` = 0 rows (integration gap, not a run bug) | **SUPPORTED** |
| 5. Only finding `GRID A-B` (7200/7500, `verified`); no `GRID B-C`; follow-ups 1/0; `rendered_regions=1` | **SUPPORTED** (report-layer; see caveat) |
| 6. Only the pilot DB written; installed/portable roots predate the pilot | **SUPPORTED** (with caveat) |

**No claim was refuted.** Reviewer caveats, recorded honestly here:

1. The `GRID A-B` values (7200/7500) and `rendered_regions` are **report-level**
   (computed from the execution's synthesis candidates), not persisted in a
   `findings`/`visual_renders` table; they are corroborated by the execution path
   and the fixture ground truth, not by a durable row.
2. A non-provider durable row is `deferred` with reason
   `missing evidence kinds: visual_observation` — i.e. the run **behaved as its
   documented boundary specifies**; the integration gap is designed-in, not a crash.
3. Minor observations (not defects in this pilot): `1:50` is a trusted 4-character
   read from the whole-page overview (scale ratios are deliberately excluded from the
   short-label quarantine rule; it is used in no finding); the `v2_orchestration_runs`
   lifecycle row remained `planned` rather than advanced (governance-only; it does not
   affect coverage or evidence).

The reviewer found **no defect** in the pilot's evidence handling, accounting or
confinement.

---

## 11. Failures, limitations and unexpected behaviour

**PROVEN unless noted.**

1. **No contract failure (the point of the re-test).** The response was
   schema-conformant and usable; the first pilot's defect did **not** recur. No
   correction to the engine or contract was required.
2. **LIMITATION (integration, pre-declared) — coverage not completed.** Committed
   model observations are not routed into the canonical evidence model
   (`visual_observations` = 0), so model evidence cannot satisfy coverage. This is
   the documented Phase 6 boundary; wiring it is a separate, larger change and was
   deliberately **not** started (AGENTS.md: no new parallel pipelines).
3. **LIMITATION (unchanged) — short labels from a whole page are not trusted.**
   Closing the scanned sheet's readability gap by *trusting* a short dimension would
   require a genuinely localized high-resolution crop regime (future work); the
   pilot correctly did **not** weaken the ladder to force a pass.
4. **LIMITATION (unchanged) — `resolved_question` is an inert transport signal**
   (disclosed in the remediation report §E), not a coverage ledger input.
5. **LIMITATION (unchanged) — crash-window duplication.** A hard process kill
   between request transmission and the first durable write cannot be recorded
   locally (no provider-side idempotency key). No duplication occurred here.
6. **Not a sandbox** (unchanged, documented boundary).

---

## 12. Verdict and recommendation

**SECOND LIVE SYNTHETIC PILOT — PARTIALLY PASSED.**

- The corrected **visual-evidence contract is PROVEN** (admissible, source-bound,
  correctly-classified observations; quarantined short labels).
- **Useful visual evidence was acquired** from a genuinely unreadable (raster-only)
  page and its pipeline treatment was demonstrated accurately.
- **Full model-assisted engineering coverage was NOT achieved**, because the
  canonical evidence-routing step is not implemented — an integration gap, not a
  failure of the model or the validator.

Recommendation (consistent with the remediation report §K): the next step is a
**separately authorized** change to route committed model observations into the
canonical evidence model (the Phase 6 synthesis boundary) — so that coverage can
move from `partial` to `complete` for such a page. That step is **out of scope** for
this pilot and must not be started without new authorization. Do **not** build an
installer, enable V2 by default, or begin Phase 8 on the strength of this pilot.

---

## Revision and artifacts

- Execution revision: `898e2bd261ba94c5f552059f75d88f29fe0fbd67`.
- Pilot data (synthetic only, isolated, **not** committed): the disposable root
  `%TEMP%\kilo\v2pilot2_898e2bd` (PDFs, manifest, manifest report, disposable
  SQLite DB with the durable provider result, and the redacted diagnostic capture).

**Exactly one external DeepSeek request was made.** No client, employer or
installed content was transmitted.

**SECOND LIVE SYNTHETIC PILOT — PARTIALLY PASSED**
