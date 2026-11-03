# CORE-AI-6 — Context-Aware Results Assistant Using Existing Review Navigation

**Status:** implemented in source, unreleased, not pushed, not independently
reviewed. Deterministic only. No model, provider, network, OCR, comparator,
evidence-store, schema, installer, package or installed-data change.

**Date:** 2026-11-02
**Repository:** authoritative root
`C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
**Branch:** `review/stage3-source-freeze-2026-10-23`
**Starting/ending HEAD:** `6a6af04ba2c57e95b5e8406fbf81eb3c27acf472`
**Starting/ending tree:** `b8b0dd90e8b37ae667f472a9f799f1996a96db0a`
**Evidence:** `snapshots/core_ai_6/`

The worktree was left modified/untracked; this increment made no commit. The
pre-existing CORE-Q8/Q9/Q10 and CORE-AI-1 through CORE-AI-5 documents,
`snapshots/core_ai_1..5/`, `snapshots/core_q8..q10/` and the untracked CORE-Q8
tests were preserved without rewriting their historical statements.

---

## 0. Verdict

| Question | Verdict |
|---|---|
| Did the existing assistant already have selected-record context? | **No.** `ask_review` accepted only `project_id` and `question`; the engine interpreted every question against the whole current contract. |
| Did Results already have a selected finding? | **Yes.** `state.selection.findingKey` is authoritative and already drives the row highlight and review workspace. |
| Did Results already have a selected comparison? | **No persistent selection.** Opening a comparison row showed the existing modal but did not remember the record for later questions. |
| Did existing finding/comparison navigation work? | **Yes at item level.** `openFindingInReview` and `openComparisonDetail` were already used by existing assistant answers. Finding existence was not checked by the old assistant link handler; comparison existence was. |
| What was the missing connection? | Pass the validated selected finding/comparison into the existing project-bound assistant transport, scope the existing facts to it, and revalidate the navigation target against the current contract. |
| Was a model integrated? | **No.** No model is loaded, no provider is called, no network request is made. |
| Is region-level evidence linking implemented? | **No.** This is the next bounded recommendation, not part of CORE-AI-6. |

**Final verdict:** the bounded production change is implemented and exercised at
the engine, real bridge, desktop helper/contract and Rust transport levels. The
installed/frozen GUI and the actual Tauri/WebView2 app were **not** executed on
this HEAD, so no installed release claim is made.

---

## 1. Repository and capability verification before implementation

The following source was inspected before changing it:

| Concern | Existing source | Finding |
|---|---|---|
| Assistant engine | `bim_review_engine/bim_engine/review_assistant.py` | 17 published Icelandic intents, two layers (`interpret_question`/`retrieve_facts`, `answer_question`), no model/network import. |
| Review contract | `bim_review_engine/bim_engine/review_contract.py` (`build_review_contract`) | Authoritative read-only projection; contains run identity, findings, comparisons, coverage and evidence. |
| Bridge | `desktop/bridge/bim_bridge.py` (`cmd_review_assistant`) | Reads the database read-only and builds the contract; caller cannot choose a database outside `--data-dir`/`--run-id`. |
| Rust transport | `desktop/src-tauri/src/commands.rs` (`ask_review`) | Resolves `project.engine_data_dir` and `project.run_id`; question could not select a run. |
| Frontend API/types | `desktop/src/api.ts`, `desktop/src/types.ts` | `askReview(projectId, question)`; no context parameter. |
| Results helper state | `desktop/src/state.ts` | `state.selection.findingKey` is the existing finding selection; project switch resets it. |
| Results UI | `desktop/src/views/nidurstodur.ts` | Finding row click → `openFindingInReview`; comparison row click → `openComparisonDetail`; assistant section opens links at item level. |
| Assistant freshness | `desktop/src/assistant_state.ts` | Review/source/comparison fingerprint invalidates cached answers. |
| Existing tests | `bim_review_engine/tests/test_wp6_review_assistant.py`, `desktop/scripts/assistant_contract_test.mjs`, `desktop/scripts/assistant_state_test.mjs`, `desktop/scripts/layout_contract_test.mjs`, Rust tests | 50 assistant tests, transport/contract checks, navigation-layout checks. |

CORE-AI-4 and CORE-AI-5 documented the same gap: no selected-finding context in
`ask_review`, no production follow-up reference resolution, and no per-record
navigation target validation. The code confirmed that gap rather than assuming it.

---

## 2. Exact missing functionality

1. `answer_question` had no optional selected-record argument and no validator.
2. `ask_review`/the bridge had no way to carry a finding or comparison reference.
3. Results had no comparison selection to carry; the comparison modal was
   transient.
4. Record-relative wording such as "útskýrðu þessa athugasemd" was interpreted
   as a project-wide list, not as a selected-record question, and there was no
   `clarification_required` path for an unselected "this".
5. Assistant finding links did not re-check that the finding still existed in the
   current contract before calling the existing navigation function.

The change closes only those connections. It does not create a second assistant,
viewer, evidence store, database, comparator or conversation-memory system.

---

## 3. Selected-record context contract

### 3.1 Shape

Finding context:

```json
{
  "kind": "finding",
  "project_id": "prj-…",
  "run_id": "run-…",
  "finding_kind": "phase3_finding",
  "finding_id": 5
}
```

Comparison context:

```json
{
  "kind": "comparison",
  "project_id": "prj-…",
  "run_id": "run-…",
  "comparison_id": 3
}
```

`ASSISTANT_CONTEXT_VERSION` is **1.0.0**. The context is optional; all existing
calls remain valid.

### 3.2 Validation order

1. **Rust** (`ask_review`): the context must be an object whose `project_id`
   equals the registered project and whose `run_id` equals that project's
   authoritative run. A foreign project or stale run is refused before the
   Python bridge is spawned.
2. **Bridge** (`review-assistant --context-json`): malformed JSON or a non-object
   is refused; otherwise the parsed object is passed to the engine.
3. **Engine** (`validate_context`):
   - requires a proven `project_id` argument and exact project match;
   - requires an explicit run id equal to `contract.run.run_id`;
   - requires a valid, positive finding or comparison id and the finding kind;
   - finds the record in the exact current contract;
   - refuses duplicate/ambiguous matches and `machine_stale` records;
   - never substitutes another run or answers project-wide.

A rejected context produces `status: "not_found"`, an explicit Icelandic reason
(`context_project_mismatch`, `context_run_mismatch`, `context_record_not_found`,
`context_record_stale`, …), no items, no links and no facts.

### 3.3 How Results selects a record

- **Finding:** the existing `state.selection.findingKey`. Selecting a finding in
  Results or the review workspace updates the context.
- **Comparison:** opening a comparison row/workspace remembers that row's
  identity, bound to the current project and run. The row receives a `selected`
  style and a `data-comparison-id` identity.
- The assistant card shows a small **Samhengi: …** line with a clear control.
  Clearing dismisses only that selection; a later explicit selection restores
  context.
- A project switch resets the finding selection and invalidates a comparison
  context whose project/run no longer matches.

### 3.4 Bounded question handling

`context.record` is an internal contextual mode, not a new published question
intent; the public contract remains exactly 17 intents.

| User wording | Mode |
|---|---|
| Explain this finding / Útskýrðu þessa athugasemd | `explain` |
| Why was this marked as an inquiry? | `status` (finding) |
| What evidence supports this observation? / Show the corresponding evidence | `evidence` |
| Which drawings are involved? | `drawings` |
| What was compared here? | `explain` (comparison) |
| Why was this comparison admitted or refused? | `admission` |
| Open this finding/comparison | `open` |

Rules:

- Explicit drawing, mark, finding-number, OCR, VLM, coverage and other existing
  intents keep their previous behaviour; context does not hijack them.
- A deictic phrase without a selected record returns `clarification_required`
  and never a project-wide answer.
- A question naming a finding while a comparison is selected (or vice versa)
  returns `clarification_required`.
- Ordinary questions with no selected record are unchanged.

---

## 4. Engineering authority and reviewer decisions

The context answers use only persisted contract fields.

- **Inquiry:** "skráð sem fyrirspurn … krefst yfirferðar, ekki staðfestur
  hönnunargalli".
- **Pending:** "bíður yfirferðar … ekki staðfest niðurstaða".
- **Rejected:** "hefur verið hafnað … ekki gild staðfest niðurstaða".
- **Accepted:** "mannleg ákvörðun, ekki sjálfvirk staðfesting".
- **Equal comparison:** values agree; this is not design approval.
- **Different comparison:** mechanical indication requiring review, not a
  confirmed design defect.
- **Admission/refusal:** uses the recorded `comparison_state`, `reason`,
  `evidence_authority` and `both_sides_examined`; if no reason is recorded, the
  answer says so.
- **Missing evidence:** explicitly says no located evidence is recorded; it does
  not invent a page, rectangle or coordinate.

No finding, comparison, review decision, evidence row or report is written or
modified.

---

## 5. Navigation reuse and validation

No new viewer or navigation function was added.

```
answer.evidence_links[0]
→ desktop/src/assistant_context.ts: resolveFindingTarget / resolveComparisonTarget
   - answer scope project/run vs current state
   - resolved context identity vs link identity
   - exact record existence in the current contract
→ existing openFindingInReview(kind, id)
  or existing openComparisonDetail(record)
```

`openFindingInReview` still opens the existing review workspace and
`openComparisonDetail` still opens the existing two-pane PDF.js modal. No PDF
coordinate, marked image or evidence region is generated. Region-level evidence
selection (the second occurrence) remains unimplemented.

---

## 6. Files and functions changed

| File | Change |
|---|---|
| `bim_review_engine/bim_engine/review_assistant.py` | `ASSISTANT_VERSION` 1.2.0; `ASSISTANT_CONTEXT_VERSION`/capability; `validate_context`; `context.record` intent/modes; context-scoped `retrieve_facts`; finding/comparison context answers; `answer_question(context=...)`; context metadata in the answer; `assistant_info` context contract. |
| `desktop/bridge/bim_bridge.py` | `--context-json`, strict JSON/object parsing, forwarding to `answer_question`. |
| `desktop/src-tauri/src/commands.rs` | `ask_review(..., context: Option<Value>)`; authoritative project/run comparison; conditional `--context-json`. |
| `desktop/src/api.ts`, `desktop/src/types.ts` | Optional `ReviewAssistantContext`; typed answer context block and context-selected link flag. |
| `desktop/src/assistant_context.ts` | Pure context keys and navigation-target validation. |
| `desktop/src/assistant_state.ts` | Remembered answers are bound to the selected-record context key, so a selection change cannot display a previous record's answer. |
| `desktop/src/views/nidurstodur.ts` | Selected finding/comparison context, context chip/clear, context-aware request/cache key, validated navigation. |
| `desktop/src/i18n.ts`, `desktop/src/styles/components.css` | Context labels and selected comparison-row style. |
| `desktop/package.json` | `test:assistant-context`. |
| `build_release.ps1` | Frozen-engine gate requires `selected_record_context` and context contract 1.0.0. |
| `bim_review_engine/tests/test_core_ai_6_context_assistant.py` | 21 focused tests, including a real bridge subprocess. |
| `desktop/scripts/assistant_context_test.mjs` | Navigation/context identity tests against the production helper. |
| `desktop/scripts/assistant_contract_test.mjs` | Version/context/transport checks; published intent count remains 17. |
| `desktop/scripts/layout_contract_test.mjs` | Selection-handler assertion updated for the context branch. |
| `bim_review_engine/tests/test_wp6_review_assistant.py` | Only the intentional `ASSISTANT_VERSION` expectation changed. |

No change was made to `review_contract.py`, comparators, evidence provenance,
schema/migrations, OCR/VLM/provider code, report generation or installed data.

---

## 7. Tests and acceptance evidence

### Python

- `tests/test_wp6_review_assistant.py`: **50 passed**.
- `tests/test_core_ai_6_context_assistant.py`: **21 passed**, including:
  selected finding, selected comparison, correct navigation target, unknown
  identity, stale run, cross-project, stale record, ambiguous reference, missing
  evidence, rejected/pending/accepted distinction, inquiry wording, admission
  reason, no-context compatibility, and a real `bim_bridge.py` subprocess.
- Adjacent focused suite (`test_core_q7…` + WP6 + CORE-AI-6): **88 passed**.
- Neighboring Results/contract/PDF suites: **63 passed, 1 skipped**.
- Full single-process suite (`python -m pytest tests -q`): **2799 passed, 20
  skipped, 1 failed**. The one failure is the previously documented
  `test_detection.py::test_package_has_no_network_or_ai_imports`
  (`run_liveness.py: socket`); it is unrelated to this increment and is not
  reported as a new regression.

### Desktop

- `npm run typecheck`: passed.
- `test:layout`: **128/128** checked.
- `test:analysis`, `test:analysis-copy`, `test:assistant`,
  `test:assistant-context`, `test:assistant-state`, `test:localization`,
  `test:review-status`, `test:review-list`: passed.
- `test:layout:browser`: the **Results interaction** check passed; the run
  reported **7 failures** in project-page reachability and the existing
  navigation-restore check. They are recorded as observed and are **not**
  claimed as a pass or proven pre-existing. No installed GUI was involved.
  **Superseded in part by CORE-AI-6R (2026-11-02):** four of these were a
  confirmed CORE-AI-6 regression (clearing the engine-unavailable notice on a
  context change broke saved-scroll restore) and are corrected; the three
  `verkefni` cases reproduce on the unmodified HEAD baseline as a test-harness
  closed-`<details>` visibility defect and were not modified. See
  `CORE_AI_6R_BROWSER_NAVIGATION_ACCEPTANCE.md`.

### Rust

- `cargo test --quiet`: 170 unit passed / 1 ignored; 3 integration passed.

### What is proven vs not

**Proven by execution:** the engine accepts and rejects context as specified; the
real bridge carries `--context-json` and revalidates it; the TypeScript helper
rejects cross-project, stale-run, context-mismatched and unknown targets; the
Rust tests pass; the rendered Results interaction check passes.

**Not verified:** the actual installed/frozen GUI on this HEAD; a manual
Tauri/WebView2 click-through of the context chip; native Save As; packaging of a
new engine; any provider/OCR/VLM path.

---

## 8. Latency

From `snapshots/core_ai_6/context_latency.json` (500 in-process iterations; 3
real bridge samples):

| Operation | Mean | Median | p95 |
|---|---:|---:|---:|
| No-context overview, in-process | 0.147 ms | 0.125 ms | 0.232 ms |
| Selected finding explain, in-process | 0.167 ms | 0.166 ms | 0.250 ms |
| Selected comparison explain, in-process | 0.168 ms | 0.160 ms | 0.264 ms |
| Selected finding evidence, in-process | 0.185 ms | 0.156 ms | 0.277 ms |
| Bridge, no context, end-to-end | 947.3 ms | 922.3 ms | 1010.0 ms |
| Bridge, selected finding, end-to-end | 1050.0 ms | 1018.0 ms | 1204.0 ms |

The bridge figure is dominated by process spawn and contract rebuild, not context
resolution. Context resolution adds no database query, no contract rebuild and no
model load. Engineering analysis, Results opening, the comparison modal and PDF
viewing remain independent of the assistant.

---

## 9. Remaining limitations

- No region/evidence-index link: the selected finding/comparison opens at its
  existing first evidence location.
- Comparison context requires opening the comparison row/workspace; there is no
  separate persistent comparison-selection list.
- No conversation history or pronoun-only multi-turn resolution beyond the
  explicit selected-record context. "What about the other one?" is not guessed.
- An invalid context on an ordinary non-context question is ignored rather than
  forcing a new clarification; it is never used.
- The published language remains Icelandic; a few English deictic phrasings are
  recognized for the bounded context actions, but this is not general English
  support.
- One synthetic small run and one 44-sheet-shaped contract were measured; no
  large-project p95, multi-window concurrency or installed GUI measurement was
  performed.
- The rendered browser check has 7 unrelated-looking failures; the exact
  pre-change baseline was not re-run in a clean checkout, so they are reported
  without a causal claim. **CORE-AI-6R re-ran the HEAD baseline safely:** four
  were a CORE-AI-6 regression (now fixed), three are a pre-existing
  closed-`<details>` audit defect. **The actual Tauri/WebView2 source app was
  subsequently exercised by CORE-AI-6R** on isolated roots for the complete
  contextual finding/comparison path; installed/frozen GUI remains unverified.

---

## 10. Documentation maintenance report

### Inspected

`README.md`, `ARCHITECTURE.md`, `BUILD.md`, `TESTING.md`, `AGENTS.md`,
`CHANGELOG.md`, `CORE_AI_4_RESULTS_CHAT_INTEGRATION_BASELINE.md`,
`CORE_AI_5_TOOL_AUGMENTED_RESULTS_QA_QUALIFICATION.md`,
`snapshots/core_ai_4/`, `snapshots/core_ai_5/`, `desktop/scripts/*assistant*`,
`desktop/scripts/layout_contract_test.mjs`, `desktop/package.json`.

### Updated

| File | Correction |
|---|---|
| `README.md` | Assistant row now describes CORE-AI-6, 71 assistant tests, optional validated context and the absence of installed-GUI proof; documentation map links this result. |
| `ARCHITECTURE.md` | §12.2 transport now includes optional context; added the context contract, validation, bounded modes, navigation revalidation and the CORE-AI-6/no-model boundary. |
| `BUILD.md` | Packaging gate now names the selected-record capability and context contract version. |
| `TESTING.md` | Added the CORE-AI-6 command row and §1.0q with exact Python/desktop/browser/Rust evidence and limitations. |
| `AGENTS.md` | Added the CORE-AI-6 current-state note and the desktop context test command. |
| `CHANGELOG.md` | Added the CORE-AI-6 entry and version changes. |
| `CORE_AI_6_CONTEXT_AWARE_RESULTS_ASSISTANT_RESULT.md` | This record. |
| `snapshots/core_ai_6/` | Latency, verification and reproduction evidence. |

### Corrected stale statements

- The assistant was previously described as item-level navigation only with no
  selected-finding context. It now has an optional validated selected-record
  context; the 17 published intents and the absence of a model are unchanged.
- The assistant test count in the README was 50; it is now 70 when the CORE-AI-6
  file is included. The existing WP6 file still contains its 50 tests.
- BUILD.md previously checked only `review_assistant` and 17 intents; it now
  also checks the context capability/version so a stale engine cannot be paired
  with the new optional request.

### Deliberately not rewritten

- Historical CORE-AI-1 through CORE-AI-5 conclusions and measurements are
  preserved. CORE-AI-5 remains an evaluation-only NO-GO for a model path.
- Historical WP/PHASE reports and prior installed evidence are not reinterpreted
  as new verification.

---

## 11. Next bounded recommendation (not started)

**Add an optional, validated evidence-index context** for a selected finding or
comparison, so a supported answer can open the specific existing source/target
occurrence (for example the second source location) through the existing
`PdfPane.setEvidence`/`focusEvidence` path. It should:

1. carry a bounded `source_index`/`target_index` on the same validated context;
2. allow only indices that exist in the persisted evidence record;
3. keep `openFindingInReview`/`openComparisonDetail` as the only navigation
   entry points;
4. add negative tests for missing, out-of-range, stale and cross-record indices;
5. change no comparator, evidence store, schema, provider, OCR or model path.

Do not begin that slice automatically, and do not treat this result as an
independent review or a release acceptance.

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW**
