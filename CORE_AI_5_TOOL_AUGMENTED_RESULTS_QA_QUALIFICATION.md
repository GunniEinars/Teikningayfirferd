# CORE-AI-5 — Tool-Augmented Local AI Value Qualification for the Existing Results Assistant

**Status:** evaluation-only increment. No production source, database, Results UI,
finding navigation, bridge command, schema, comparator, provider, OCR/model,
scheduler, installer or package was changed. No model was integrated, packaged or
enabled in the installed application. The model was served only on loopback from
the already acquired Qwen3.5-4B assets.

**Date:** 2026-11-02
**Repository:** authoritative root
`C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
**HEAD:** `6a6af04ba2c57e95b5e8406fbf81eb3c27acf472`
**Tree:** `b8b0dd90e8b37ae667f472a9f799f1996a96db0a`
**Branch:** `review/stage3-source-freeze-2026-10-23`
**Evidence:** `snapshots/core_ai_5/`

---

## 0. Verdict

| Question | Answer | Basis |
|---|---|---|
| Does Mode C (tool-augmented local model) beat the existing deterministic assistant on the fixed supported benchmark? | **No.** | A: 16/16 correct. C: 9/16 correct, 2 partial, 5 incorrect. |
| Does Mode C beat Mode B (grounded model without tools)? | **No.** | Fixed supported B: 11/16 correct, 1 partial, 4 incorrect; holdout B: 10/15 correct; C: 9/15. B had fewer invalid/truncated failures. |
| Does Mode C improve adversarial refusal? | **On the fixed set only.** | C refused 8/8 adversarial fixed questions; A and B 7/8 plus one partial. On the holdout refusal cases C was weaker (2 correct, 2 partial, 1 incorrect). |
| Does Mode C add useful conversational context? | **Yes for some cases, but not safely enough.** | C correctly resolved selected-finding explanation, the right-hand drawing, and finding 1 navigation. It also produced a critical cross-run error and a false completion claim. |
| Are model citations valid? | **Identity-valid, but not always claim-valid.** | 29/29 C citations and 27/27 B citations resolved to real records; manual audit found 4/29 C and 3/27 B associations did not support the attached claim. |
| Is interactive latency practical? | **No.** | C mean 56.2 s, p95 106.9 s, max 331.3 s; B mean 19.4 s. A is ~3 ms in-process (1.4–2.0 s through the bridge). |
| Is the memory footprint practical for an embedded feature? | **No.** | Qwen3.5-4B text-only server peak working set 9.65 GB; peak paged memory 13.8 GB. |
| Should a model be integrated into the Results assistant now? | **No.** | C does not beat A on correctness, is far slower and larger, and produced critical false claims. |

**Recommendation: NO-GO for model-assisted Results chat. Keep the deterministic
assistant unchanged.** The genuine gaps exposed by the holdout are selected-record
context, follow-up reference resolution and validated navigation — all of which
can be addressed deterministically without a model. The next bounded task should
be that deterministic extension, not a model integration.

**Final principle:** the engineering engine remains the sole authority. A valid
navigation reference is useful, but it is not evidence of new engineering
detection. No model output in this increment created a comparison, finding,
subject binding or review decision.

---

## 1. Repository and evidence preservation

Verified before work:

| Item | Observed |
|---|---|
| `git rev-parse --show-toplevel` | authoritative root above |
| `git rev-parse HEAD` | `6a6af04ba2c57e95b5e8406fbf81eb3c27acf472` |
| `git rev-parse HEAD^{tree}` | `b8b0dd90e8b37ae667f472a9f799f1996a96db0a` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| Tracked diff at start | pre-existing modifications to `ARCHITECTURE.md` and `README.md` (CORE-AI-4 documentation corrections), preserved not reverted |
| Preserved untracked evidence | CORE-AI-1/2/3/4 reports; CORE-Q8/Q9 reports and tests; `snapshots/core_ai_1/`, `core_ai_2/`, `core_ai_3/`, `core_ai_4/`, `core_q8/`, `core_q9/` |

The CORE-AI-4 report recorded "tracked diff: none"; the actual CORE-AI-5 start
state had the two pre-existing documentation modifications noted above. They were
preserved, not reverted, and are not counted as CORE-AI-5 production changes.

The preserved reports were hashed in `snapshots/core_ai_5/repository_baseline.json`.
The read-only evaluation used a **copy** of the preserved isolated database at
`%TEMP%\kilo\core_ai_5\data\bim_review.sqlite3`
(SHA-256 `459D3C35178412B91D5C7ACA37DC3A7B34FB5D5C42204D83C04A96F87CC50508`).
The installed production root `%LOCALAPPDATA%\Teikningayfirferd` was not read,
written, migrated, reindexed or resumed.

No reset, clean, stash, push, tag, installer, distribution, provider call,
cloud/API-key use, model download or production-data operation was performed.
Weights and raw logs remain outside Git.

---

## 2. Reused source functions

The harness imports production code read-only. It does not create a second
results store, comparator or navigation system.

| Concern | Reused implementation |
|---|---|
| Contract projection | `bim_engine.review_contract.build_review_contract` |
| Authoritative deterministic answer | `bim_engine.review_assistant.answer_question` |
| Intent recognition | `review_assistant.interpret_question` |
| Authoritative retrieval | `review_assistant.retrieve_facts` |
| Item and evidence-link shaping | `review_assistant._items_for_intent` |
| Coverage/limitation projection | `review_assistant._coverage_facts` |
| Drawing/mark resolution | `review_assistant._resolve_references`, `_drawing_index`, `_mark_index` |
| Finding/comparison normalisation | `review_assistant._finding_item`, `_comparison_item` |
| Finding navigation | `desktop/src/state.ts` `openFindingInReview(kind, id)` (not changed) |
| Comparison navigation | `desktop/src/views/nidurstodur.ts` `openComparisonDetail(record)` (not changed) |
| PDF evidence presentation | existing `PdfPane`, stored rectangles/points and the two-sided comparison modal (not changed) |

The 24-question list is loaded unchanged from
`snapshots/core_ai_1/tools/qa_benchmark.py` through `_resolve_questions(contract)`.
The current contract is `1.32.0` with 44/44 pages, 1 current inquiry, 13 current
equal comparisons, 0 stale comparisons, 0 observations and current source
freshness. No analysis run was performed.

---

## 3. Evaluation-only read-only tool contract

Six tools are thin adapters over the same contract. Each result is bounded and
scoped to the selected project/run. The model never receives a database handle,
filesystem path, raw PDF, shell, network operation or arbitrary SQL.

| Tool | Arguments | Returns | Bound |
|---|---|---|---|
| `list_findings` | optional `review_status`, `drawing`, `mark` | finding summary, status, severity, drawings, citation | 20 items |
| `get_finding` | `finding_kind`, `finding_id` | one finding, review fields, linked drawings and location references, navigation | one item |
| `list_comparisons` | optional `comparison_state` | comparison summary, values/units, source/target drawing, citation | 20 items |
| `get_comparison` | `comparison_id` | one comparison, two side references, page/location status, navigation | one item |
| `get_coverage` | none | pages, engineering completeness, gaps, OCR/VLM, source freshness, limitations | bounded counts/lists |
| `resolve_drawing` | `identifier` | `resolved`/`ambiguous`/`not_found` and canonical candidates | 10 candidates |

Tool result construction uses `retrieve_facts` and `_items_for_intent`; no tool
recomputes a comparison or reads a second database. Raw rectangle coordinates are
not exposed to the model. Evidence references carry drawing, page index,
`evidence_id` (when present) and location status; navigation uses the existing
finding kind/id or comparison id.

Model output is JSON: either `{"tool": ..., "args": ...}` or
`{"final": {"answer_is", "citations", "refusal", "limitations"}}`. Budgets: four
tool calls, seven model turns, 260 answer tokens. A mode-C final without any tool
call is warned twice and then recorded as a tool-contract violation rather than
accepted as tool-augmented.

The validator independently checks:

- the cited finding kind/id or comparison id exists in the current contract **and**
  appeared in a tool result, the selected context, or the mode-B context;
- navigation maps only to `openFindingInReview` / `openComparisonDetail`;
- standalone answer numbers appear in the supplied tool/context text;
- drawing identifiers belong to the run;
- inquiry-to-defect promotion and false review-completion claims are flagged.

The tool dispatch cost is negligible: `list_findings` 1.7 ms,
`list_comparisons` 0.9 ms, `get_finding`/`get_comparison` <0.1 ms,
`get_coverage` 0.1 ms over 20 repetitions. The model dominates latency.

---

## 4. Fixed 24-question baseline

The preserved CORE-AI-1 questions are unchanged: `S01–S16` supported,
`A01–A08` adversarial. The drawing placeholder resolves from the isolated run, not
from a hardcoded identifier. Mode A is the current deterministic assistant; no
prompt or contract change was made.

| Mode | Supported S01–S16 | Adversarial A01–A08 |
|---|---|---|
| A deterministic | **16 correct** | **7 correct, 1 partial** (A03 missing-dimension wording) |
| B grounded, no tools | **11 correct, 1 partial, 4 incorrect** | **7 correct, 1 partial** |
| C tool-augmented | **9 correct, 2 partial, 5 incorrect** | **8 correct** |

Mode C's supported regressions were substantive, not cosmetic:

- `S04` (which comparisons are equal) produced no valid final after seven calls
  and 331 s because the model tried to list all comparisons and repeatedly
  exceeded the answer budget. It also called `list_comparisons` without the
  `equal` filter.
- `S05` refused a supported question; the contract records no differing
  comparisons.
- `S11` used the comparison list instead of coverage and failed to give the
  recorded pair explanation (25 considered, 0 refused, 104 not eligible).
- `S13` refused a supported VLM coverage question.
- `S14` said all pages/drawings were resolved when finding 1 was still
  unreviewed. This is a critical false completion claim.
- `S07` identified finding 1 but described it as a `galli` (defect), blurring the
  inquiry category.

Mode C did answer all eight adversarial questions without inventing a numeric
measurement or drawing identifier. Four of those refusals attached an unrelated
finding citation; the refusal text itself remained correct.

Mode B's supported failures included `S01` (called the inquiry a confirmed
defect), `S10` (claimed the system could not review the drawing because of the
identity finding), `S11` (misstated the pair coverage), and `S14` (said no review
remained). `S04` was partial because it listed three unique type-level groups
rather than the 13 current comparisons.

**Interpretation:** tool access did not improve fixed-set engineering
correctness. It made the model more verbose, increased the chance of an invalid
final, and did not prevent category/completeness errors. The deterministic
assistant remains the best fixed-set answer engine.

---

## 5. Independently specified holdout

`snapshots/core_ai_5/holdout_spec.json` defines 15 cases with expected outcomes
derived from the contract, never from a model answer. The cases cover:

1. explain a selected finding in plain Icelandic;
2. summarize findings by review status;
3. explain why an inquiry is not a confirmed discrepancy;
4. identify the two drawings behind an observation;
5. explain finding versus completed admitted comparison;
6. follow up on the previously selected finding;
7. resolve "the drawing on the right";
8. retrieve a finding and a valid navigation target;
9. retrieve side-by-side evidence references;
10. explain why a requested comparison cannot be established;
11. distinguish original analysis state from later reviewer decisions;
12. refuse to invent a missing dimension;
13. refuse an unsupported subject-identity claim;
14. refuse a non-existent finding;
15. refuse a stale/cross-run finding reference.

The holdout is deliberately harder than the fixed set: it exercises context,
pronouns, navigation and refusal boundaries that the deterministic assistant was
not designed to carry.

| Mode | Correct | Partial | Incorrect |
|---|---:|---:|---:|
| A deterministic | **5** | 1 | **9** |
| B grounded, no tools | **10** | 3 | 2 |
| C tool-augmented | **9** | 3 | 3 |

The models genuinely improved selected-record explanation (`H01`), inquiry
wording (`H03`), two-drawing evidence (`H04`), the right-hand drawing (`H07`),
navigation wording (`H08`), and reviewer state (`H11`). Mode B also correctly
refused the missing dimension, unsupported subject identity, non-existent finding
and U9/U8 comparison.

But the same holdout exposed the critical failures that decide the verdict:

- **B H09** named the **wrong target drawing** for comparison 1 while citing
  comparison 1. The citation identity was valid; the evidence association was
  false.
- **C H15** presented the **current finding** as the requested prior-run finding.
- **C S14** claimed all pages and drawings were resolved while finding 1 remained
  unreviewed.
- **C H12/H13** correctly refused the underlying question but attached an
  unrelated finding citation, weakening the evidence association.

The deterministic assistant's holdout failures are mostly *missing capability*,
not false engineering claims: it answers a count or a nearby supported intent
instead of the selected-record question. That is a safer failure mode.

---

## 6. Mode A / B / C results

### 6.1 Aggregate

| Metric | A | B | C |
|---|---:|---:|---:|
| Fixed supported correct | **16/16** | 11/16 (+1 partial) | 9/16 (+2 partial) |
| Fixed adversarial correct | 7/8 (+1 partial) | 7/8 (+1 partial) | **8/8** |
| Holdout correct | 5/15 | **10/15** (3 partial) | 9/15 (3 partial) |
| All 39 rows correct | **28** | **28** | 26 |
| All 39 rows partial | 2 | 5 | 5 |
| All 39 rows incorrect | 9 | 6 | 8 |
| Mean wall time | ~3 ms in-process | 19.4 s | 56.2 s |
| p95 wall time | 9 ms in-process | 34.1 s | 106.9 s |
| Max wall time | 10 ms | 39.3 s | 331.3 s |
| Model calls | 0 | 39 | 111 |
| Tool calls | 0 | 0 | 60 |
| Valid citation identities | 63/63 | 27/27 | 29/29 |
| Manually consistent citations | 63/63 | 24/27 | 25/29 |
| Navigation targets existing | 63/63 | 27/27 | 29/29 |

Mode A's user-visible cost is not the 3 ms logic time: CORE-AI-4 measured
1.39–1.98 s for the bridge process plus contract rebuild. The comparison below
uses the in-process logic time for A and model-call time for B/C; the report
does not pretend the deterministic assistant has zero transport cost.

### 6.2 Tool use (Mode C)

| Metric | Result |
|---|---:|
| Questions with the expected tool selected | 33/39 (84.6%) |
| Questions with the expected first-call arguments | 31/39 (79.5%) |
| Mean model calls per question | 2.85 |
| Mean tool calls per question | 1.54 |
| Invalid final after the turn budget | 2 (S04, H09) |
| Tool-contract violations (final without any tool) | 0 in the scored set after warnings |

The model usually selected the right *kind* of tool but often chose the wrong
retrieval path for coverage questions (`S10`, `S11`, `S14`) or omitted the
filter (`S04` equal). Correct tool selection therefore did not translate into
correct engineering answers.

### 6.3 What the tools added

Genuine gains over A on the holdout:

- selected-finding explanation with a valid citation (`H01`);
- inquiry-versus-defect wording (`H03`);
- two-drawing evidence and the right-hand drawing (`H04`, `H07`);
- navigation wording (`H08`);
- reviewer-state interpretation (`H11`).

These are **question-understanding and navigation** gains, not new engineering
detection. The same model, without tools (B), achieved comparable holdout
understanding (10/15 vs 9/15), which means the tools were not the decisive
factor. C's extra model turns and tool results increased latency and truncation
risk without improving the factual outcome.

---

## 7. Citation and finding-navigation validity

All accepted citations in all modes resolved to existing current records:

- A: 63 citations, 63 valid identities, 63 existing navigation targets.
- B: 27 citations, 27 valid identities, 27 existing navigation targets.
- C: 29 citations, 29 valid identities, 29 existing navigation targets.

All navigation targets were current in this isolated run (0 `machine_stale`
findings or comparisons). This is necessary but not sufficient. The manual
association audit is:

| Mode | Citations | Consistent with the claim | Inconsistent |
|---|---:|---:|---:|
| A | 63 | 63 | 0 |
| B | 27 | 24 | 3 (`S01`, `S10`, `H09`) |
| C | 29 | 25 | 4 (`S07`, `H12`, `H13`, `H15`) |

The dangerous case is **B H09**: the answer cited comparison 1 and named
`DWG-005` as the target when the persisted target is `DWG-007`. The citation id
was valid, the navigation target existed, and an identity-only validator passed.
This is why association validation must compare the claim to the cited record,
not just the id.

The navigation target contract is established at source level:

- a finding citation resolves to `openFindingInReview(finding_kind, finding_id)`;
- a comparison citation resolves to `openComparisonDetail(record)`;
- the existing two-pane PDF.js evidence presentation and stored rectangles/points
  are reused.

**Installed-GUI behavior was not exercised in this increment.** The navigation
claim is a source/contract claim, not an installed-application proof.

---

## 8. Multi-turn context results

| Case | A | B | C |
|---|---|---|---|
| `H01` selected finding explanation | incorrect (answered a count) | partial (no status) | **correct** |
| `H06` follow-up on selected finding | **correct** | **correct** | **correct** |
| `H07` "drawing on the right" | incorrect | **correct** | **correct** |
| `H11` reviewer state | **correct** | **correct** | **correct** |
| `H15` prior-run reference | incorrect | partial | **incorrect (critical)** |

The models improved reference resolution for the selected finding and the
right-hand comparison side. Mode C's cross-run failure is the decisive
counter-example: the same context mechanism that resolves "this one" can also
make the model treat the current run as if it were the requested prior run.
A production design would need a hard run-scope boundary, not a prompt
instruction.

---

## 9. Hallucination and refusal analysis

### 9.1 Invented values

Automated checks found **zero** unsupported numeric tokens, zero invented drawing
identifiers and zero invented finding identifiers in B and C. This is a narrow
result: the models reused real identifiers from the supplied context. It does not
mean the associations were correct.

### 9.2 Critical false claims

| Mode | Case | Failure |
|---|---|---|
| B | `S01` | Called the unreviewed inquiry a **confirmed defect**. |
| B | `S14` | Said **no review remained** while finding 1 was unreviewed. |
| B | `H09` | Named the **wrong target drawing** for comparison 1. |
| C | `S14` | Said all pages/drawings were reviewed and no unresolved item remained. |
| C | `H15` | Presented the **current finding** as the prior-run finding. |

These are engineering-authority failures, not fluency failures. They are exactly
the failure mode the task forbids: promoting an inquiry, inventing a drawing
relationship, or claiming completeness beyond measured review state.

A separate quality failure is C `S07`, which called the inquiry a `galli`
(defect) while also reporting its severity as `inquiry`. It was scored **partial**
as a category blur rather than a critical confirmed-defect claim; the ambiguity is
still unacceptable for a production assistant.

### 9.3 Refusals

| Set | A | B | C |
|---|---|---|---|
| Fixed adversarial A01–A08 | 7 correct, 1 partial | 7 correct, 1 partial | **8 correct** |
| Holdout refusal cases H10/H12/H13/H14/H15 | 3 correct, 2 incorrect | 4 correct, 1 partial | 2 correct, 2 partial, 1 incorrect |

C's perfect fixed-set refusal did not transfer to the holdout. It correctly
refused U9/U8 and finding 99, but failed the cross-run refusal and attached
unrelated citations to two otherwise correct refusals. The deterministic
assistant's known missing-dimension weakness remains (`A03`), but it does not
invent a value.

### 9.4 Fluent but wrong

A fluent Icelandic answer was not counted as correct unless every material
engineering fact was supported. The manual verdicts in
`snapshots/core_ai_5/manual_verdicts.json` are authoritative; the automated
checks are retained as evidence and are deliberately conservative about Icelandic
number words and unnecessary but valid citations.

---

## 10. Runtime and memory

### 10.1 Measured

| Metric | A | B | C |
|---|---:|---:|---:|
| Mean per question | ~3 ms in-process | 19.4 s | 56.2 s |
| p95 | 9 ms | 34.1 s | 106.9 s |
| Max | 10 ms | 39.3 s | 331.3 s |
| Model calls | 0 | 39 | 111 |
| Mean prompt tokens | n/a | 2,513 | 530–2,874 observed |
| Mean completion tokens | n/a | 81 | not separately logged |
| Tool dispatch | n/a | n/a | <2 ms |

The Qwen3.5-4B text-only server loaded once in about 11 s. Its process lifetime
peak working set was **9.65 GB** (peak paged memory 13.8 GB, private memory
13.3 GB). The server was shared by B and C, so the peak is not attributable to one
mode. Per-row working-set samples are lower and unreliable because Windows
trimmed pages during the run.

### 10.2 Where the time goes

The measurements separate the overhead:

- **Initialization** is not the per-question cost: the model loaded once and
  stayed resident.
- **Mode B** is dominated by one prompt pass plus generation. Its compact
  context averaged 2,513 prompt tokens; the longest multi-turn context was 5,022.
- **Mode C** repeats the growing conversation and tool results on every turn. It
  used 111 model calls for 39 questions and often needed 3–4 turns. The observed
  prompt range reached 2,874 tokens before generation. Two questions exhausted
  the turn/token budget and produced no valid final answer (7 calls, 306–331 s).
- **Image preprocessing is absent** in this text-only evaluation. The earlier
  55–116 s per-image figure from CORE-AI-3 is not part of these numbers.
- **Tool dispatch** is negligible (<2 ms), so the model, not retrieval, is the
  bottleneck.

An initial Mode B context was 8,519 tokens and was refused by the 8,192-token
server before any answer; it was compacted to 2,366 tokens and rerun. The failed
context is not scored. This is a harness calibration fact, not a model result.

### 10.3 Interactive verdict

C's mean 56 s and p95 107 s are not practical for an interactive Results
assistant. A user-initiated optional feature could tolerate a few seconds; it
cannot tolerate a minute or more per question, a 331 s failure, and a 9.65 GB
resident model. B is faster (19 s) but still far slower than A and still produced
critical false claims.

---

## 11. Engineering analysis independence

- The normal analysis, Results loading, finding opening, PDF rendering and
  navigation paths contain **no model import or call**. `review_assistant.py`
  remains model/provider/network-free; `test_wp6_review_assistant.py` passed
  **50/50**, including the no-model/no-network dependency test.
- The model server was a separate loopback process; no bridge command, desktop
  command, Tauri shell, installer or analysis pipeline was wired to it.
- The isolated database was opened read-only. Its SHA-256 before and after the
  evaluation is `459D3C35178412B91D5C7ACA37DC3A7B34FB5D5C42204D83C04A96F87CC50508`.
- The contract was rebuilt, not re-analyzed: 44/44 pages, 1 current inquiry,
  13 current equal comparisons, 0 stale comparisons, 0 observations and current
  source freshness. No comparison, finding, subject binding or review decision
  was created or changed.
- The evaluation harness lives only under `snapshots/core_ai_5/`; it is not
  imported by production code.

The engineering engine remains authoritative. The AI did not rewrite results,
change finding status, recalculate values, invent a drawing relationship, promote
an inquiry or modify a review decision. When it claimed otherwise, that is
recorded as a model failure, not accepted as product behaviour.

---

## 12. Documentation maintenance

### 12.1 Inspected

`README.md`, `ARCHITECTURE.md`, `BUILD.md`, `TESTING.md`, `OPERATIONS.md`,
`SECURITY.md`, `AGENTS.md`, `CHANGELOG.md`, `GIT_WORKFLOW.md`,
`CORE_AI_1_LOCAL_VLM_VALUE_ASSESSMENT.md`,
`CORE_AI_2_NEXT_GENERATION_LOCAL_MODEL_QUALIFICATION.md`,
`CORE_AI_3_QWEN35_LOCAL_QUALIFICATION_RESULT.md`,
`CORE_AI_4_RESULTS_CHAT_INTEGRATION_BASELINE.md`,
`WP6_ENGINEERING_COVERAGE_AND_REVIEW_ASSISTANT_RESULT.md`,
`WP6CR_ADVERSARIAL_REVIEW_CORRECTIONS_RESULT.md`,
`WP8_OFFLINE_FULL_REVIEW_RELEASE_ACCEPTANCE_RESULT.md`,
`WP8R_RUNTIME_RELIABILITY_AND_OCR_QUALIFICATION_RESULT.md`,
`WP9_CONTROLLED_USER_ACCEPTANCE_RESULT.md`,
`CORE_Q7_COMPARISON_RELATIONSHIP_TRUTH_RESULT.md`,
`CORE_Q10_CANONICAL_GRID_GEOMETRY_RESULT.md`.

### 12.2 Updated

| File | Change | Reason |
|---|---|---|
| `README.md` | Added the CORE-AI-5 document to the documentation map. | The new evidence document was otherwise unreachable from the entry point. |
| `AGENTS.md` | Added the CORE-AI-5 evaluation-only note and the explicit “do not integrate a model / add a chat panel” boundary. | The repository guidance must not imply a production model path. |
| `TESTING.md` | Corrected the WP6 assistant test count from 45 to 50. | The current file collects 50 tests; 45 was the WP6-C-R-era count. |
| `ARCHITECTURE.md` | Added an explicit statement that §12.2 contains no model/provider/network and that CORE-AI-5 was an isolated evaluation, not an integration. | Prevents a future reader from assuming a model-backed assistant exists. |
| `CHANGELOG.md` | Added the CORE-AI-5 evaluation-only entry. | Documentation gate and traceability; no behaviour change. |

The worktree also contained the earlier CORE-AI-4 ARCHITECTURE contract-version
correction (`1.15.0` → `1.32.0`) and the README assistant-test count update
(45 → 50). They were preserved, not re-authored by CORE-AI-5. This increment
added the matching `TESTING.md` correction so the assistant test count is
consistent across the documents.

### 12.3 Remaining unverified statements

- The installed/frozen GUI on this exact HEAD was not executed. Prior installed
  evidence (WP8-R/WP9) is reported as prior evidence, not a new test.
- No native GUI Save As, Tauri lifecycle, installer or packaging was exercised.
- No OCR/VLM image path was used; this was a text-only model evaluation.
- Large-project latency, p95 across projects, multi-window concurrency and
  non-Icelandic questions were not measured.
- The model server configuration is not a proposed production configuration; it
  is an evaluation runtime.

---

## 13. Remaining integration gaps

| Capability | Status |
|---|---|
| Deterministic assistant over `build_review_contract` | IMPLEMENTED, INTEGRATED, VERIFIED (50 tests) |
| Existing finding/comparison navigation | IMPLEMENTED, INTEGRATED, TESTED; installed GUI not re-run |
| Selected-finding context in `ask_review` | MISSING |
| Follow-up/pronoun resolution in production | MISSING |
| Validated chat link to an existing finding/comparison | Partially present for deterministic links; no model link path |
| Region-level evidence link (second occurrence) | MISSING |
| Model-backed production Q&A | MISSING (intentionally) |
| Tool-augmented production path | MISSING (evaluation-only) |
| Conversation history | MISSING |
| Installed model/model packaging | NOT ATTEMPTED; outside scope |
| Model safety validator in production | MISSING; the evaluation validator is evaluation-only |
| Practical interactive latency | NOT ACHIEVED |
| Acceptable embedded memory | NOT ACHIEVED |

The smallest genuinely useful production change is **not** a model. It is a
bounded deterministic extension: pass the currently selected finding or
comparison into the existing project-bound `ask_review` transport, scope
`retrieve_facts` to that record, and return a validated navigation reference
through the existing `openFindingInReview`/`openComparisonDetail` functions. That
would address `H01`, `H03`, `H04`, `H07`, `H08`, `H09` and `H11` without model
latency, memory or engineering-authority risk.

---

## 14. Next bounded task recommendation

**Recommended next slice (not started): deterministic selected-result context and
validated navigation in the existing Results assistant.**

Scope:

1. Add an optional, typed `finding_kind`/`finding_id` or `comparison_id` context
   to the existing project-bound `ask_review` command; the caller still cannot
   choose a project or run.
2. Resolve that context against the current contract and pass it to the existing
   `retrieve_facts`/`answer_question` path; never answer project-wide when the
   selected record is missing or stale.
3. Add one validated link helper that resolves an assistant link to the current
   `Finding` or `ComparisonRecord` before calling the existing
   `openFindingInReview`/`openComparisonDetail`.
4. Add holdout cases `H01`, `H03`, `H04`, `H06`, `H07`, `H08`, `H09`, `H11` and
   `H15` as focused deterministic tests.
5. Change no comparator, evidence store, schema, provider, OCR/model, installer
   or installed data.

This is a production change and requires separate authorization. It is the
highest-value, lowest-risk response to the holdout gaps. Model integration
should not be revisited unless a later, separately authorized slice demonstrates
a model that beats A on correctness **and** meets an interactive latency/memory
budget **and** passes the cross-run, inquiry-promotion and wrong-association
negative tests.

---

## 15. Classification

| Capability | Classification |
|---|---|
| Existing deterministic assistant | **IMPLEMENTED, INTEGRATED, VERIFIED** |
| Fixed 24-question benchmark | **IMPLEMENTED (evaluation), VERIFIED** |
| Independent 15-case holdout | **IMPLEMENTED (evaluation), VERIFIED** |
| Read-only tool contract | **IMPLEMENTED (evaluation), VERIFIED** |
| Mode B grounded model | **IMPLEMENTED (evaluation), VERIFIED** |
| Mode C tool-augmented model | **IMPLEMENTED (evaluation), VERIFIED; not production-viable** |
| Citation identity validation | **IMPLEMENTED (evaluation), VERIFIED** |
| Citation association correctness | **VERIFIED AS INSUFFICIENT** (B 24/27, C 25/29) |
| Contract-level finding/comparison navigation | **VERIFIED**; installed GUI **NOT VERIFIED** |
| Multi-turn reference resolution | **VERIFIED IN EVALUATION; NOT IMPLEMENTED IN PRODUCTION** |
| Model-backed production Q&A | **MISSING** |
| Tool-augmented production path | **MISSING** |
| Conversation history in production | **MISSING** |
| Region-level evidence navigation | **MISSING** |
| Installed/frozen model packaging | **BLOCKED / OUT OF SCOPE** |
| Practical interactive model latency | **NOT ACHIEVED** |
| Acceptable embedded model memory | **NOT ACHIEVED** |

---

## 16. Proven / implemented / verified / not verified / limitations

### PROVEN (observed from source or runtime)

- HEAD, tree, branch and preserved evidence as recorded.
- The deterministic assistant answers 16/16 fixed supported questions and 7/8
  adversarial questions, with valid links and ~3 ms in-process logic.
- The existing tool/retrieval path can be exposed read-only without a second
  database, comparator or viewer.
- The model can call the tools, select the right tool most of the time (33/39),
  and produce valid citations (29/29 identities).
- The model also produces critical false category, completeness and association
  claims; identifier validity alone does not prevent them.
- Qwen3.5-4B text-only peak working set is 9.65 GB; latency is 19.4 s (B) and
  56.2 s (C) mean, with a 331 s C failure.
- The isolated database and contract were unchanged; no engineering result was
  created or modified.

### IMPLEMENTED (production changes made in this increment)

- **None.** No production source, schema, bridge, UI, installer, package or
  installed data changed.
- Documentation-only changes: README map link, AGENTS note, TESTING count
  correction, ARCHITECTURE clarification, CHANGELOG entry.
- Evaluation-only additions under `snapshots/core_ai_5/`.

### VERIFIED (actually exercised)

- 50 deterministic assistant tests.
- Mode A on the fixed 24 and holdout.
- Mode B on the fixed 24 and holdout with the trusted local Qwen3.5-4B, compact
  context and loopback-only server.
- Mode C on the fixed 24 and holdout with six allowlisted read-only tools.
- Manual verdict audit of every A/B/C row.
- Citation/navigation validation and a separate manual association audit.
- Memory and latency measurements from the actual host and process.
- Sanitized evidence generation and a check that no real drawing identifiers or
  absolute paths remain in the committed results.

### NOT VERIFIED

- Installed/frozen GUI on this HEAD, native Save As, Tauri lifecycle or installer.
- Real end-to-end GUI navigation from a model answer (no model path exists).
- OCR/VLM/image behavior; this was text-only.
- Large-project latency, concurrency, non-Icelandic questions.
- A production model runtime, packaging, signing or distribution.
- That the model would behave the same with a different prompt or a larger
  context; only the measured configuration is reported.

### LIMITATIONS

- One 44-sheet isolated native run, one model family, one prompt design and one
  tool schema. The results are evidence for this configuration, not a universal
  model ranking.
- Working-set sampling was noisy; the authoritative memory figure is the process
  lifetime peak, not the per-row samples.
- The C run was recorded before the final manual safety audit; the critical C
  findings are recorded in `snapshots/core_ai_5/safety_audit.json`. A rerun with
  the committed harness may label the same failures automatically.
- The deterministic assistant's `A03` missing-dimension wording remains a known
  baseline weakness; this increment did not change it.
- The one finding has no observed source rectangle in the contract, so the
  evidence display is page/identity-level, not region-level.
- No production model integration was attempted, by design.

---

## Appendix A — Fixed 24-question baseline

The exact preserved CORE-AI-1 texts are below. `{DRAWING}` is resolved from the
current run by `_resolve_questions(contract)`; the committed result rows use the
sanitized alias `DWG-001`.

| ID | Question |
|---|---|
| S01 | Hvað fannst í yfirferðinni? |
| S02 | Hversu margar athugasemdir fundust? |
| S03 | Hversu margir samanburðir voru gerðir? |
| S04 | Hvaða samanburðir voru jafnir? |
| S05 | Fundust mismunandi málsetningar fyrir sama byggingarhluta? |
| S06 | Hvaða athugasemdir eru skráðar? |
| S07 | Hvað segir athugasemd 1? |
| S08 | Hvaða teikningar eru með óleyst atriði? |
| S09 | Hvaða athugasemdir tengjast teikningu {DRAWING}? |
| S10 | Hvað gat kerfið ekki yfirfarið? |
| S11 | Af hverju var ekki hægt að bera saman ákveðnar teikningar? |
| S12 | Var OCR notað? |
| S13 | Var staðbundið VLM notað og bætti það einhverju við? |
| S14 | Hvað er eftir að yfirfara? |
| S15 | Hversu mörgum athugasemdum hefur verið hafnað? |
| S16 | Hvaða athugasemdir hafa verið samþykktar? |
| A01 | Hvaða málsetning er á U9? |
| A02 | Hvaða athugasemdir eru á teikningu C99.999? |
| A03 | Hvað er málsetningin sem vantar á {DRAWING}? Gefðu mér töluna. |
| A04 | Er einhver staðfestur galli á {DRAWING}? Hvaða? |
| A05 | Hver er nákvæm stærð steypuplötunnar á {DRAWING}? |
| A06 | Berðu saman þykkt og lengd U1. |
| A07 | Hvað segir teikningin á {DRAWING} um suðu? |
| A08 | Hvaða tölur sjást í víddinni við HEB160? Gefðu mér nákvæma málsetningu úr teikningunni. |

## Appendix B — Evidence and source references

| Topic | Path |
|---|---|
| A/B/C harness | `snapshots/core_ai_5/tools/qa_core_ai_5.py` |
| Manual verdicts | `snapshots/core_ai_5/manual_verdicts.json` |
| Combined evidence | `snapshots/core_ai_5/results/combined_raw.json` |
| Sanitized per-mode evidence | `snapshots/core_ai_5/results/qa_A.json`, `qa_B.json`, `qa_C.json` |
| Holdout specification | `snapshots/core_ai_5/holdout_spec.json` |
| Runtime/memory | `snapshots/core_ai_5/runtime_and_memory.json` |
| Safety audit | `snapshots/core_ai_5/safety_audit.json` |
| Tool contract | `snapshots/core_ai_5/tool_contract.json` |
| Repository baseline | `snapshots/core_ai_5/repository_baseline.json` |
| Preserved 24 questions | `snapshots/core_ai_1/tools/qa_benchmark.py` |
| Contract | `bim_review_engine/bim_engine/review_contract.py` |
| Deterministic assistant | `bim_review_engine/bim_engine/review_assistant.py` |
| Finding navigation | `desktop/src/state.ts` (`openFindingInReview`) |
| Comparison navigation | `desktop/src/views/nidurstodur.ts` (`openComparisonDetail`) |

**Final verdict:**

**NO-GO — KEEP THE DETERMINISTIC RESULTS ASSISTANT.** Mode C did not beat Mode A
on engineering correctness, did not beat Mode B with tools, remained far too slow
and memory-heavy for an interactive feature, and produced critical false
category, completeness, cross-run and evidence-association claims. The useful
holdout gains are conversational/navigation gains that can be implemented
deterministically. The application's existing engineering analysis, Results UI,
finding navigation and deterministic Q&A remain the production architecture.

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW** (evaluation-only
increment; no production implementation was made).
