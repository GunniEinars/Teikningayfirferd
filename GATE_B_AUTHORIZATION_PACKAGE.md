# GATE B — LIVE SYNTHETIC DEEPSEEK REQUALIFICATION: AUTHORIZATION PACKAGE

Status: **PREPARED OFFLINE — LIVE EXECUTION NOT AUTHORIZED.**
**Verdict: GATE B AUTHORIZATION PACKAGE READY — NO CALLS DISPATCHED.**

The two preflight blockers (request ceiling; no persistent prepared project) are
**corrected** in this revision (§6). The package is complete for a separate,
explicit, content-bound operator authorization.

Honesty legend: **PROVEN** = observed directly from code/runtime/tests here;
**IMPLEMENTED** = a production change was made; **VERIFIED** = a specific runtime
path was exercised here; **NOT VERIFIED** = needs another environment/provider/
reviewer; **LIMITATION** = a boundary intentionally left in place.

**No DeepSeek (or any) provider call was made by this task. No client drawing,
SLN21/DEMO21 file, installed database or credential was accessed or read. V2
remains off by default. No installer was built or launched. The historical paused
run and the stopped DEMO21 run were never touched. No authorization flag was
written into any manifest: the authorization state is `NONE`.**

Prepared in the canonical repository
`C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
(`git rev-parse --show-toplevel`), on `master`.

---

## 1. Accepted state verification

**PROVEN.**

| Item | Value |
|---|---|
| Accepted baseline revision | `520e375b9ceb2ad821fc2d595bfa8165a51d4d59` (Phase 11 "116-document offline rehearsal + document inventory") |
| `origin/master` at start of this correction | `520e375b9ceb2ad821fc2d595bfa8165a51d4d59` (equal; `master`) |
| This correction (not yet committed at preparation time) | adds the corrections in §6; the authoritative record is the immediately following commit and its `CHANGELOG.md` entry |
| Working tree at start of this correction | `CHANGELOG.md` modified + `GATE_B_AUTHORIZATION_PACKAGE.md` untracked (the prior, pre-correction package) — both preserved and carried forward, not discarded |

**Versions read directly from the shipped code** (not from documentation):

| Version | Value | Owner |
|---|---|---|
| V2 element binding | **1.1.0** | `v2_element_binding.ELEMENT_BINDING_VERSION` |
| Dimension adapter | **1.2.0** | `skill_dimension.DIMENSION_ADAPTER_VERSION` |
| Prompt | **5b.0** | `constants.PROMPT_VERSION` |
| Visual schema | **4.3.0** | `constants.VISUAL_SCHEMA_VERSION` |
| V2 region-read prompt | **3.4.0** | `v2_provider_boundary.V2_REGION_READ_PROMPT_VERSION` |
| V2 response schema | **1.1.0** | `v2_response_schema.V2_RESPONSE_SCHEMA_VERSION` |
| V2 response-schema digest | **8d772e6dd33304bfcf2de0e0cd52779a5640291ddd5817ad884793c0cd59cc9d** | recomputed == both accepted manifests |
| V2 provider boundary | **2.0.0** | `v2_provider_boundary.V2_PROVIDER_BOUNDARY_VERSION` |
| Localized contract / inspection | **1.0.0 / 2.1.0** | `v2_localized_contract` / `v2_localized_inspection` |
| Pipeline diagnostics / specialist planner | **2.2.0 / 1.3.0** | `v2_pipeline_diagnostics` / `specialist_planning` |
| Follow-up necessity policy | **5.0.0-uncertain-measurement-eligibility** | `orchestration.FOLLOWUP_NECESSITY_POLICY_VERSION` |
| Max content attempts | **2** | `v2_provider_integration.MAX_CONTENT_ATTEMPTS` |
| Model | **`deepseek-flash`** (`DeepSeek-V4.1-Flash`) | `deepseek.DEEPSEEK_MODEL_ID/_VERSION` |
| Endpoint | `https://api.deepseek.com/chat/completions` | `deepseek.DEEPSEEK_BASE_URL/_CHAT_PATH` |

`V2_PROVIDER_INTEGRATION_ENABLED = False` and `V2_PROVIDER_DISPATCH_ENABLED =
False` — dispatch is off unless the live-pilot authorization gate admits a live
provider (§4). The advertised observation fields (17) in the accepted manifest
equal `schema_field_names()` exactly.

**Accepted fixture identities (PROVEN; the content both accepted manifests bind):**

- `native-a.pdf` = `c80335315229fbf0c367e30931c52277ce526548e4b19c686b8f08ac25260090`
- `scan-b.pdf` = `efbdfe17e19b902b97529ec9d7b66f55d003dd36995756a115b53a872789a25f`
- per-file fingerprint `df66fd3f1fa332c9b2e16543657d3fa5921eafd20a030cdecaf83cfc48094bf5`
- collection/content fingerprint `d48b0f03052198b8dbce29f049d9930c58e9805a2ad4fa1f959ff191574d47ef`
- source snapshot id `c1f95b3c39e4c9a18b033faf5d44aaacb134d0688bfa22c037f138d958b8a03b`

**Existing proposed Phase 9 relationship-requalification manifest** — inspected and
**reproducible/current**: `snapshots/phase9-relationship/deepseek-requalification-manifest.json`
(`status: PROPOSED`, `authorization: NONE`, `this_manifest_attempts: 0`);
`python -m tools.v2_relationship_manifest --check` → *"manifest is current"*, exit 0.
The **sibling** `snapshots/phase9-binding/deepseek-requalification-manifest.json`
already declares the same content with `declared_content_identities: 3` and
`max_external_requests: 6` — the corrected ceiling in this package matches it.

**Regression / synthetic baseline — reproduced here (offline, after the correction):**

| Suite | Command | Result |
|---|---|---|
| Full Python engine | `python -m pytest tests -q` | **1538 passed, 6 skipped** (baseline 1518+6, +20 new Gate B tests) |
| Gate B preparation + preflight | `pytest tests/test_gateb_preparation.py` | **20 passed** |
| Live-pilot guards + wiring | `pytest tests/test_v2_live_pilot.py tests/test_phase9_live_localized_wiring.py` | passed |
| Relationship reconciliation | `pytest tests/test_v2_relationship_reconciliation.py` | passed |
| Experiment ceiling + accounting | `pytest tests/test_phase9_pilot_experiment_ceiling.py tests/test_v2_pilot_accounting.py` | passed |

No fixture, model, prompt, schema, adapter, evidence-authority or production
default was changed. The only production changes are the preparation tool
(`tools/v2_gateb_prepare.py`) and a provider-free `open_run` seam added to the
existing pilot runner (`tools/v2_live_pilot_run.py`).

**Documentation conflict (reported, not repaired).** `PHASE11_116_READINESS_REPORT.md`
§P names the Gate B manifest as
`snapshots/phase9-corrective/deepseek-requalification-manifest.json`. The
*relationship* correction manifest is at
`snapshots/phase9-relationship/deepseek-requalification-manifest.json`; the
`phase9-corrective/` file is a different (earlier) manifest with different content
hashes. The §P path is stale. This is a documentation-only defect and is out of
scope; it is left unchanged and recorded here.

---

## 2. Live test content (accepted fixture, unchanged)

**Source: the existing accepted synthetic fixture** `tests/_v2_realistic_fixture.py`
(two sheets: `native-a.pdf` natively readable; `scan-b.pdf` the raster-only
corresponding sheet, generated by `scanned_from(...)` with no text layer). No
fixture was modified or added.

**Planted discrepancy (PROVEN from the fixture + passing end-to-end test):**

- Element **`GRID A-B`**: native `9400` vs raster-only `9700`.
- The raster sheet's drawn geometry places `9700` on the A–B grid dimension line,
  bracketed by the grid-axis bubbles **`A`** and **`B`**, with an unrelated
  section-marker numeral `1` in the same crop. The live shape the engine must
  reconcile is the mis-declaration **`GRID 1 - B`**; the engine reconstructs
  `GRID A-B` from the **located `A`/`B` labels alone** (`reconstruct_span_binding`),
  never by substituting the expected identifier.
- The resulting `9400` vs `9700` discrepancy surfaces as an **`interpreted`
  (AI-supported) candidate**, never a `verified` fact.

**Matching control (PROVEN, same two sheets):** element **`GRID B-C`** is `5000` on
both sheets; when read it must be admitted, compared equal and produce **no
finding**. Additional in-content negative material: `GRID C-D` (`3000`), a local
detail `2600`, and the bare marker `1` — none may be mis-bound to `GRID A-B`.

**Ground-truth leakage (PROVEN absent):**
`test_prompt_and_schema_state_the_same_family_axis_rule` asserts the rendered
region-read prompt **does not contain `GRID A-B`**. Ground truth is defined in the
fixture before analysis and never enters the provider request, parser or adapter.

**LIMITATION (held-out variant).** A held-out geometry/layout variant is **not
supported by the existing qualification infrastructure**: `realistic_dimension_pdf`
hard-codes `AXIS_LETTERS`/`AXIS_DIGITS` (A=176, B=416, C=656, D=896; 1=165, 2=365)
and the value coordinates; the Phase 11 rehearsal reuses the same fixture. Producing
a held-out variant would require a fixture change, which this task is forbidden to
make. Gate B therefore uses the existing bound content.

---

## 3. The corrected authorization manifest (draft)

The request ceiling is corrected to the actual three-content-identity plan. This
draft is for the operator to authorize verbatim; **[OPERATOR DECISION]** marks the
single authorization value the operator supplies. The authorization state remains
`NONE`; no flag is written anywhere.

```json
{
  "manifest_version": "1.0.0-gateb-corrected",
  "created": "2026-10-16",
  "status": "PROPOSED — CORRECTED (3 content identities / 6-request ceiling)",
  "authorization": "NONE — requires explicit, content-bound operator consent",
  "gate": "B — bounded live synthetic DeepSeek requalification of the GRID A-B relationship correction",
  "collection": {
    "kind": "fully synthetic; drawn grid/dimension geometry; no client material",
    "sheets": 2,
    "files": {
      "native-a.pdf": "c80335315229fbf0c367e30931c52277ce526548e4b19c686b8f08ac25260090",
      "scan-b.pdf":   "efbdfe17e19b902b97529ec9d7b66f55d003dd36995756a115b53a872789a25f"
    },
    "per_file_fingerprint": "df66fd3f1fa332c9b2e16543657d3fa5921eafd20a030cdecaf83cfc48094bf5",
    "collection_fingerprint": "d48b0f03052198b8dbce29f049d9930c58e9805a2ad4fa1f959ff191574d47ef",
    "source_snapshot_id": "c1f95b3c39e4c9a18b033faf5d44aaacb134d0688bfa22c037f138d958b8a03b",
    "eligible_for_transmission": {
      "files": 2, "pages": 2,
      "overview_reads": 1,
      "localized_crops": 2,
      "content_identities": 3,
      "note": "A localized crop is a 300 dpi sub-region of a page, not a new page; the two pages are the only files/pages eligible. The three content identities are the whole-page overview read and the two localized crops (the GRID A-B discrepancy and the GRID B-C matching control)."
    }
  },
  "rendering": {
    "overview_dpi": 120,
    "localized_crop_dpi": 300.0,
    "dimension_context_pt": 150.0,
    "localized_inspection_version": "2.1.0",
    "localized_contract_version": "1.0.0"
  },
  "provider": {
    "name": "deepseek",
    "endpoint": "https://api.deepseek.com/chat/completions",
    "model_id": "deepseek-flash",
    "model_version": "DeepSeek-V4.1-Flash",
    "provider_kind": "deepseek",
    "max_retries": 0,
    "thinking": false,
    "live_calls": 0,
    "versions": {
      "v2_provider_boundary": "2.0.0",
      "prompt_version": "5b.0",
      "response_schema_version": "4.3.0",
      "v2_response_schema_version": "1.1.0",
      "v2_response_schema_digest": "8d772e6dd33304bfcf2de0e0cd52779a5640291ddd5817ad884793c0cd59cc9d",
      "region_read_prompt_version": "3.4.0",
      "localized_contract_version": "1.0.0",
      "localized_inspection_version": "2.1.0",
      "dimension_adapter_version": "1.2.0",
      "element_binding_version": "1.1.0",
      "pipeline_diagnostics_version": "2.2.0",
      "specialist_planner_version": "1.3.0",
      "followup_necessity_policy_version": "5.0.0-uncertain-measurement-eligibility"
    }
  },
  "budget": {
    "content_identities": 3,
    "overview_reads": 1,
    "localized_crops": 2,
    "per_content_attempt_limit": 2,
    "max_provider_calls": 6,
    "max_provider_calls_is_a_ceiling_not_a_target": true,
    "ceiling_basis": "content_identities x MAX_CONTENT_ATTEMPTS (2): 3 identities (overview + the GRID A-B discrepancy crop + the GRID B-C matching-control crop) => 6. This is the engine's own bounded worst case and matches the sibling phase9-binding manifest (same fixture), which already declares declared_content_identities=3 and max_external_requests=6.",
    "no_transmission_outside_the_two_bound_files": true,
    "no_automatic_budget_expansion": true,
    "identity_count_note": "the three content identities are the engine's plan for a deterministic overview read (1 overview + 2 crops), independently confirmed offline. Only sub-regions of the two bound pages can ever be rendered, and the six-request ceiling is enforced before dispatch regardless of how many low-trust values the live model reports.",
    "max_output_tokens_per_request": 4096,
    "max_input_tokens_per_request_bound": 6000,
    "token_bound_note": "conservative per-request bound; the prior measured live call was 2556 input / 1390 output tokens.",
    "enforced_limit": "the request-count ceiling (6) is the hard, pre-dispatch enforced limit",
    "spending_estimate": {
      "peak_rate_per_call_usd": 0.0067152,
      "peak_rate_ceiling_usd": 0.040291,
      "basis": "peak DeepSeek-flash rate (input cache-miss $0.30/1M, output $1.20/1M) x (6000 input + 4096 output) x max_calls, rounded up; off-peak is half",
      "enforced": false,
      "note": "an upper-bound estimate only; the engine has no separate cost counter, so the monetary figure is not separately enforced. The enforced limit is the six-request ceiling."
    }
  },
  "accounting": {
    "proposed_maximum_calls": 6,
    "actually_dispatched_calls": 0,
    "reused_results": 0,
    "failed_attempts": 0,
    "total_tokens_used": 0,
    "estimated_cost_usd": 0.040291,
    "enforced_limits": ["request-count ceiling 6", "2 attempts per content identity"],
    "note": "dispatch-time accounting is produced by the run's own telemetry; the values here are the pre-dispatch (zero) state."
  },
  "escalation_and_cancellation": {
    "escalation": "overview -> ONE bounded 300 dpi localized crop per necessary low-trust dimension subject; enabled ONLY by BIM_V2_LIVE_PILOT_LOCALIZED=1 (default off)",
    "cancellation": "cooperative cancellation stops rendering and dispatch; committed results stay committed; a cancelled pass never over-claims completeness",
    "cancellation_cannot_duplicate": "a cancelled/replayed request that is already durably committed is reused with 0 dispatch (durable reuse precedes budget)",
    "duplicate_guard": "per-request-fingerprint reservation + content-key reuse; identical pixels are never re-transmitted"
  },
  "evaluation": {
    "TP": "the planted GRID A-B native 9400 vs raster 9700 surfaces as an interpreted candidate via RECONSTRUCTED binding",
    "FP": "any finding for GRID B-C (equal 5000) or for GRID C-D / the local detail / the section-marker numeral; any binding accepted without located bracketing labels",
    "FN": "the planted GRID A-B discrepancy not surfaced (e.g. adapter refuses the inconsistent declaration)",
    "unresolved": "a region whose evidence is inadequate stays an explicit open question (never a false completeness)",
    "pass_conditions": [
      "the live 'GRID 1 - B' mis-declaration is reconciled to GRID A-B from located geometry alone (never by substitution)",
      "the GRID A-B discrepancy is an AI-supported/interpreted candidate (evidence_class=interpreted), never a verified fact",
      "diagnostics distinguish a reconstructed binding from a declared-and-verified one",
      "the GRID B-C matching control is admitted, compared equal and NOT flagged (requires its own crop)",
      "a target_identifier is never read as the measured element; a recognised-but-wrong declaration fails closed",
      "identical pixels are not re-transmitted; a provider-disabled replay dispatches nothing",
      "every request is durably recorded before dispatch; the run stops within the authorized ceiling"
    ]
  },
  "negative_controls": [
    "GRID B-C 5000 (matching band): admitted, compared equal, no finding",
    "unrelated GRID C-D 3000 and local detail 2600: never bound to A-B",
    "the section-marker numeral 1: never read as an axis label / measured element",
    "recognised-but-wrong declaration, target_identifier-only reading, non-grid label, isolated value, ambiguous families: each refused (binding_not_supported / element_not_a_grid_span)"
  ],
  "data_transmission_boundaries": {
    "transmitted": "the rendered image of the synthetic sheet(s) + the synthetic region-read prompt + the versioned JSON schema",
    "never_transmitted": "client/employer drawings, real project metadata, credentials, historical SLN21 data, installed databases, the planted expected answer, native ground truth as a hint, or a preselected correct grid-span identifier presented as visual evidence",
    "scope": "exactly the two content hashes above, under the exact contract versions above; a hash/version mismatch fails closed before any render or request"
  },
  "abort_conditions": [
    "recomputed per-file SHA-256 / per-file fingerprint / collection fingerprint does not match this manifest",
    "any external request would exceed the authorized ceiling",
    "V2 is not explicitly enabled for this exact content (no authorization reuse)",
    "the run attempts to modify installed data, DEMO21, SLN21 or any paused run"
  ],
  "cumulative_external_attempt_accounting": {
    "previous_experiments": "CLOSED. Phase 9, corrective-action, binding and schema-escalation allowances are not reused.",
    "this_manifest_attempts": 0
  }
}
```

The ceiling value (`6`) is a **CEILING, not a target**: the engine dispatches only
for genuinely necessary content identities, reuses identical pixels without
re-billing, and stops with a visible, unresolved region if the ceiling is reached.

---

## 4. Offline preflight of the real pipeline (corrected workflow)

**VERIFIED offline; live dispatch disabled. Zero provider calls.**

The Gate B workflow is now executable offline end-to-end:

1. **Preparation (new, offline, fail-closed).** `tools/v2_gateb_prepare.py` builds
   the accepted synthetic pair through the production extract → index path and
   **preserves** the project in an authorized synthetic root, then records the exact
   source hashes, content identity, project/database path and planned acquisition
   coordinates. It takes no provider, reads no credential, makes no request, and
   writes no authorization flag.
2. **Runner open (provider-free seam).** `tools/v2_live_pilot_run.open_run` opens
   the prepared run under the same DEV gate and synthetic-root authorization,
   building the canonical snapshot without constructing a provider. The runner's
   live execution path (`run`) is unchanged in behaviour and still builds the
   provider only after `authorize_live_pilot`.
3. **Pipeline trace (mock, no network):** `native-a.pdf`/`scan-b.pdf` → overview
   render (120 dpi) → region escalation plan → bounded 300 dpi crop → model-response
   schema (`v2_response_schema` 1.1.0) → coordinate containment/mapping
   (`v2_localized_contract` 1.0.0) → canonical materialization
   (`v2_evidence_materialization`) → element binding (`v2_element_binding` 1.1.0,
   reconstruction) → dimension adapter (`skill_dimension` 1.2.0) → evidence
   authority (`interpreted` vs `verified`) → finding/report
   (`v2_qualification`, `v2_pipeline_diagnostics`).

Verified properties:

- **Persistent preparation + isolation:** PROVEN — `tests/test_gateb_preparation.py`
  (20 tests): the project is persisted and readable; protected/installed roots and
  directory links (symlinks/junctions) into them are refused; a nonempty unrelated
  destination is never overwritten; reuse happens only for the same hash-verified
  identity.
- **Hash binding:** PROVEN — the prepared per-file hashes, content fingerprint and
  source snapshot id equal the accepted `phase9-binding` manifest exactly.
- **Runner compatibility:** PROVEN — `open_run` opens the prepared project and
  recomputes the identical content fingerprint; the runner `run` completes against
  the prepared project with only a deterministic mock (no network).
- **Three content identities / six-attempt ceiling:** PROVEN — when the overview
  reports both `GRID A-B` and `GRID B-C`, the engine raises **3 content identities**
  (1 overview + 2 crops) and plans both crop subjects (`necessary_follow_ups == 2`);
  `MAX_CONTENT_ATTEMPTS (2) × 3 = 6`.
- **Matching-control inclusion:** PROVEN — the A-B positive path surfaces the
  planted discrepancy as `interpreted`; the B-C control is admitted, compared equal
  and produces no finding.
- **No ground-truth leak into the prompt or parser:** PROVEN by
  `test_prompt_and_schema_state_the_same_family_axis_rule` (`"GRID A-B" not in prompt`).
- **No hidden dispatch during preparation:** PROVEN — preparation runs with
  `socket.socket.connect`, `socket.create_connection` and `vision.build_provider`
  patched to raise, and never sets `BIM_V2_LIVE_PILOT`.
- **Budget exhaustion fails closed:** PROVEN — with a ceiling of two and a planned
  two-crop pass, one crop is dispatched and the other records
  `pilot_budget_exhausted`, with `engineering_complete=False` and
  `partial_coverage=True`.
- **Cancellation preserves state; replay dispatches nothing:** PROVEN — a
  pre-set cancel dispatches nothing and leaves questions open; after committed
  results a further pass reuses them with 0 dispatch.
- **Historical SLN21/DEMO21 never touched:** PROVEN — `authorize_synthetic_data_dir`
  is default-deny and refuses any path inside/containing
  `%LOCALAPPDATA%\Teikningayfirferd`, `%LOCALAPPDATA%\...DEV...` or
  `%USERPROFILE%\.teikningayfirferd`. `open_run` authorizes the data dir it opens
  (which contains the database); the live analysis additionally authorizes both the
  configured data dir and the actual database directory before any write
  (`_authorize_run_targets`). All preparation/preflight runs used disposable
  synthetic roots only.

---

## 5. Operator authorization request

### A. Exact synthetic material proposed for transmission
Two locally generated synthetic PyMuPDF sheets, `native-a.pdf` (natively readable)
and `scan-b.pdf` (raster-only, no text layer) from `tests/_v2_realistic_fixture.py`.

### B. Complete content SHA-256 identities
- `native-a.pdf` = `c80335315229fbf0c367e30931c52277ce526548e4b19c686b8f08ac25260090`
- `scan-b.pdf` = `efbdfe17e19b902b97529ec9d7b66f55d003dd36995756a115b53a872789a25f`
- per-file fingerprint `df66fd3f…48094bf5`; collection fingerprint
  `d48b0f03…574d47ef`; source snapshot id `c1f95b3c…58b8a03b`.

### C. DeepSeek model and request types
`deepseek` / `deepseek-flash` (`DeepSeek-V4.1-Flash`) at
`https://api.deepseek.com/chat/completions`; one **whole-page overview** read and
one **bounded 300 dpi localized region** read per necessary dimension subject;
`thinking=false`, `max_retries=0`, JSON output.

### D. Maximum number of new billable requests
**6** — a **CEILING, not a target** (§3 budget/accounting). For the declared scope
(the `GRID A-B` positive path plus the `GRID B-C` matching control) the
engine-consistent maximum is 6 (`3 identities × 2 attempts`). This is **not**
authorization to execute six requests. The three content identities are the
engine's expected plan (independently confirmed offline); only sub-regions of the
two bound pages can ever be transmitted, and if the live model reports additional
low-trust values they consume the same six-request ceiling — never more — with the
run stopping honestly (unresolved regions) if the ceiling is reached.

### E. Maximum attempts per content identity
**2** (`v2_provider_integration.MAX_CONTENT_ATTEMPTS`). Six total is the worst case
if every one of the three identities is retried to its per-identity limit.

### F. Maximum estimated and enforced spending limit
The **enforced** limit is the request-count ceiling (6). Worst-case spend at peak
rate (input bound 6000 + output 4096 tokens/call) is **≤ $0.0403 for six calls**
(the engine has no separate cost counter; the prior measured live call was
$0.0012). The estimate is not separately enforced — it is derived from the
provider's published peak rates and the request/response limits available to the
implementation, and is **not** a cost guarantee.

### G. What counts as TP, FP, FN and unresolved
TP = the planted `GRID A-B` `9400`/`9700` discrepancy surfaced via reconstructed
binding as `interpreted`. FP = any `GRID B-C`/`GRID C-D`/detail/marker finding or
any binding without located bracketing labels. FN = the planted discrepancy not
surfaced. Unresolved = an inadequately-evidenced region kept as an explicit open
question.

### H. How the result will prove or fail the relationship correction
Pass = the live `GRID 1 - B` mis-declaration is reconciled to `GRID A-B` from
located geometry (not by substitution), the discrepancy is `interpreted` (never
`verified`), diagnostics report a reconstructed binding, and the `GRID B-C` control
is admitted/compared with no finding. Fail = the discrepancy stays unsurfaced, or a
false binding/finding appears, or the control is flagged.

### I. Data safety and confidentiality assessment
Synthetic-only content; exact-hash-bound; default-deny synthetic root; no
client/installed/SLN21/DEMO21 data; credential read at call time and never printed
or stored; no transmission outside the two hashes under the named contract versions.

### J. New provider response vs replay
**New (PROVEN by construction):** the current region-read contract is 3.4.0; the
request fingerprint includes the contract/schema versions, the provider/model and
the source digest; and the run uses the fresh prepared DB, which contains no
committed `provider_visual_read` result. No committed result can be substituted. A
provider-disabled replay dispatches nothing.

### K. Prepared project / database path and preparation command
- Prepared project root: `C:\Users\goe\AppData\Local\Temp\kilo\gate-b-synthetic\gate-b`
- Manifest: `…\gate-b\gate-b-preparation.json`
- Data dir: `…\gate-b\realistic_conflict\data`
- Database: `…\gate-b\realistic_conflict\data\bim_review.sqlite3`
  (sha256 `0c0106a347f509ee982c04ded042b8ea03dc87bf0ef3a962619e056adbd56099`
  recomputed after the connection closed; **not committed**)
- Prepared `run_id`: `run-20261016-083835-99b3d19e`
- Preparation command (reproducible):

```powershell
$env:BIM_V2_DEV = "1"
$env:BIM_V2_SYNTHETIC_ROOTS = "C:\Users\goe\AppData\Local\Temp\kilo\gate-b-synthetic"
python tools\v2_gateb_prepare.py --out "C:\Users\goe\AppData\Local\Temp\kilo\gate-b-synthetic\gate-b"
# idempotent reuse of the same validated identity:
python tools\v2_gateb_prepare.py --out "...\gate-b" --reuse
```

### L. Offline preflight and isolation evidence
See §4 and §7. Preparation is offline and default-deny; the runner seam builds no
provider; the three-identity/6-request plan, the matching control, ground-truth
non-leakage, budget exhaustion, cancellation and replay were all exercised offline.

### M. Maximum billable requests — subject to separate approval
**6** (§D), enforced by the provider boundary before dispatch, under exactly the two
bound files and the named contract versions. No content outside the two bound files
can be transmitted; extra low-trust values reported from those same pages consume
the same ceiling and can never exceed it.

### N. Token limits, pricing assumptions and spending estimate / enforceable ceiling
Max output 4096 tokens/request; conservative input bound 6000 tokens/request; peak
rates input cache-miss $0.30/1M and output $1.20/1M; six-call upper bound
**≤ $0.0403**. The enforceable limit is the six-request ceiling; the monetary figure
is an estimate, not a guarantee.

### O. Actual dispatch-disabled state
`V2_PROVIDER_INTEGRATION_ENABLED=False`, `V2_PROVIDER_DISPATCH_ENABLED=False`; the
prepared manifest records `authorization: NONE`, `dispatch_enabled: false`,
`provider_calls_made: 0`. No credential was read during preparation.

### P. Expected GRID A-B discrepancy and GRID B-C matching control
`GRID A-B` native `9400` vs raster `9700` (interpreted candidate); `GRID B-C`
`5000` both sheets (admitted, equal, no finding).

### Q. Source provenance and evidence-authority requirements
Synthetic fixture provenance; every model observation is source-bound and
coordinate-contained; the discrepancy remains `interpreted` (needs human review),
never `verified`.

### R. Cancellation and replay safeguards
Cooperative cancellation stops render and dispatch; committed results stay
committed; durable/content reuse precedes budget, so a replay dispatches nothing.

### S. Exact future execution command (NOT executed)
```powershell
$env:BIM_V2_DEV                     = "1"
$env:BIM_V2_SYNTHETIC_ROOTS         = "C:\Users\goe\AppData\Local\Temp\kilo\gate-b-synthetic"
$env:BIM_V2_LIVE_PILOT              = "1"
$env:BIM_V2_LIVE_PILOT_ID           = "gateb-<pilot-id>"   # operator-chosen audit id
$env:BIM_V2_LIVE_PILOT_CONTENT      = "d48b0f03052198b8dbce29f049d9930c58e9805a2ad4fa1f959ff191574d47ef"
$env:BIM_V2_LIVE_PILOT_MAX_REQUESTS = "6"
# pass 1 — whole-page overview
python tools\v2_live_pilot_run.py --data-dir "C:\Users\goe\AppData\Local\Temp\kilo\gate-b-synthetic\gate-b\realistic_conflict\data" --run-id "run-20261016-083835-99b3d19e"
# pass 2 — overview -> localized escalation (same cumulative ceiling, same DB)
$env:BIM_V2_LIVE_PILOT_LOCALIZED    = "1"
python tools\v2_live_pilot_run.py --data-dir "C:\Users\goe\AppData\Local\Temp\kilo\gate-b-synthetic\gate-b\realistic_conflict\data" --run-id "run-20261016-083835-99b3d19e"
# DEEPSEEK_API_KEY is injected by the shell's credential mechanism; never set here
```

### T. Remaining limitations
1. LIMITATION: no held-out geometry variant exists (§2); the content duplicates the
   Phase 11 replay coordinates.
2. Gate B proves fresh provider compatibility with the corrected pipeline; it does
   not establish generalization to arbitrary real drawings.
3. The prepared synthetic path lives under `%TEMP%\kilo\` (disposable, never
   committed); it is reproducible from the preparation command in §K.

### U. The precise operator authorization text required before any dispatch
> I authorize the Gate B live synthetic DeepSeek requalification against exactly
> the two synthetic files `native-a.pdf`
> (`c80335315229fbf0c367e30931c52277ce526548e4b19c686b8f08ac25260090`) and
> `scan-b.pdf` (`efbdfe17e19b902b97529ec9d7b66f55d003dd36995756a115b53a872789a25f`),
> collection fingerprint
> `d48b0f03052198b8dbce29f049d9930c58e9805a2ad4fa1f959ff191574d47ef`, using
> `deepseek-flash` at `https://api.deepseek.com/chat/completions`, under the
> contract versions in this package, with a **maximum of six (6) billable requests**
> (a ceiling, not a target; two attempts per content identity) and no requests
> outside these content identities. I understand the estimate is ≤ $0.0403 and is
> not separately enforced, and that the enforced limit is the six-request ceiling.

**State of authorization: `NONE`. No authorization flag is written anywhere. The
gate stays closed until the operator supplies the text above.**

---

## 6. Corrections applied (both preflight blockers resolved)

**Correction 1 — the request ceiling.** The draft ceiling was `4` (two measured
identities × two attempts). But the declared scope requires the `GRID B-C` matching
control to be admitted/compared/not-flagged, which needs its own localized crop.
The offline probe (§4) confirms the engine plans **3 content identities → 1 overview
+ 2 crops**, so the engine-consistent bound is **6** (`3 × 2`), exactly what the
sibling `phase9-binding` manifest already declares for the same fixture. The draft
manifest in §3 is corrected to `max_provider_calls: 6`, states explicitly that six
is a **ceiling not a target**, and separates proposed maximum calls / actually
dispatched / reused / failed / token usage / cost estimate / enforced limits.

**Correction 2 — no persistent prepared project.** `v2_live_pilot_run.py` requires a
pre-existing DB in an authorized root, and `v2_relationship_manifest.py` built (and
discarded) the bound project in a temporary directory. `tools/v2_gateb_prepare.py`
now materializes the exact bound content into a persistent, isolated synthetic root
and records the identity, and `tools/v2_live_pilot_run.py` exposes a provider-free
`open_run` seam reused by both preparation and preflight.

**Also reported (not blocking):** the `PHASE11_116_READINESS_REPORT.md` §P manifest
path is stale (§1).

---

## 7. Test evidence (offline)

`tests/test_gateb_preparation.py` (**20 passed**) covers: persistent preparation and
readable project; correct project identity bound to the accepted manifests; the
persisted database hash; protected-root refusal (including directory links);
exact fixture hash binding; duplicate/nonempty-prepared-destination behaviour
(including refusal of a manifest pointing outside the authorized root and of a
tampered database hash, and byte-identical reuse); runner compatibility (open
without provider; full run with a mock only); three-content planning; the
six-attempt bound; matching-control inclusion; zero provider dispatch during
preflight; budget exhaustion failing closed; cancellation; and replay.

Full engine regression: **1538 passed, 6 skipped**.

---

## FINAL VERDICT

**GATE B AUTHORIZATION PACKAGE READY — NO CALLS DISPATCHED**

The two blockers are corrected: the content/attempt budget is the engine-consistent
**three-identity / six-request ceiling** (a ceiling, not a target), and a persistent,
fail-closed, offline preparation now materializes and preserves the exact bound
synthetic project for the existing pilot runner. The prepared database exists at its
documented isolated path
(`C:\Users\goe\AppData\Local\Temp\kilo\gate-b-synthetic\gate-b\realistic_conflict\data`),
the offline preflight confirms the plan, the matching control, zero leakage, zero
preparation dispatch, and budget/cancellation/replay behaviour, and the full
regression is green.

**No external request was made. The authorization state is `NONE`. Stop and wait for
the operator's explicit, content-bound authorization (§5 U).**
