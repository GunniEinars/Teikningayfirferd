# CONSTRUCTION REVIEW-16 — Scope and Baseline

Date: 2026-11-09
Slice: Universal engineering measurement intelligence — metric first,
internationally capable.
State: implemented in source, uncommitted, unreleased, not pushed, not
independently reviewed.

## 1. Canonical source and protection

| item | value |
|------|-------|
| repository root | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` |
| branch | `review/stage3-source-freeze-2026-10-23` |
| HEAD | `dab60c9b1ebc567211cd8ab9ce9a6f1ded16fc4b` |
| working tree at start | 52 modified + 110 untracked tracked-by-git entries, plus untracked directories |

No reset, stash, discard, stage, commit, push, tag, install or release was
performed. The accumulated AE-2A and CR1–CR15 work is preserved in place. No
installed application data (`%LOCALAPPDATA%\Teikningayfirferd*`), MAIN 0.9.5,
PILOT 0.5.3, accepted USB artifact or protected drawing was touched.

All runtime evaluation used disposable data directories under
`C:\Users\goe\AppData\Local\Temp\kilo\`. Benchmark source bytes remain outside
Git under `C:\Users\goe\Build\_teikningayfirferd_benchmarks\` and the
authorized Icelandic development corpus under
`C:\Users\goe\Build\drawing-corpus\generalization-1\`.

## 2. Versions before this slice

| constant | before |
|----------|--------|
| `INDEX_RULE_VERSION` | 2.9.13 |
| `DIMENSION_ANNOTATION_VERSION` | 2.16.0 |
| `SCALE_CONVENTION_VERSION` | 1.0.0 |
| `RULE_SET_VERSION` | 3.10.0 |
| schema | v18 |

## 3. Baseline defect statement

CR15 established that the real 49-page WCU imperial set produced 288 dimension
annotations and **0** comparison-eligible readings. The CR15 record attributed
the primary gap to scale recognition (fixed) and recorded imperial linear units
as deliberately unsupported.

This slice re-examined the persisted CR15 database
(`corpus/analysis/native-cr15/data/wcu_upper_campus/bim_review.sqlite3`) and the
real text spans before changing production code. The measured funnel:

| stage | observed |
|-------|----------|
| native text spans | 21,657 |
| spans containing imperial notation (`'`, `"`, fraction) | 2,074 |
| real imperial dimension forms among them | `9' - 0"` (35), `10' - 6"` (26), `3 1/2"` (13), `2'-10"` (11), `8" / 12"` (12, slope), etc. |
| annotations persisted | 288 |
| — of which bare integers | 288 |
| — of which imperial notation | **0** |
| annotation kinds | 96 `linear_dimension`, 192 `unclassified_numeric_annotation` |
| statuses | 192 `observed`, 81 `ambiguous`, 15 `refused`, **0 `supported`** |
| `comparison_eligible` | 0 |
| comparisons | 0 |

**Root cause (proven from source and persisted data).** The
`dimension_annotations` candidate loop gated on `_NUMBER_RE = ^\d{2,5}$` and then
called `float(span.text)`, and `_candidate_lines` parsed the same way. A genuine
imperial text (`9' - 0"`) never matched the gate, so it was discarded before any
dimension-line search. The retired 288 rows were the bare tokens that happened to
match (`20`, `9484`, `120`, `2700`, …); the 96 that found a line failed scale
agreement because their value was never an imperial length.

The unit model was also millimetres-only: `unit_status_for` returns `mm` or
`unresolved`, and the scale check is
`span_pt * 25.4 / 72 * denominator` compared with the printed value. This is
correct for a normalised millimetre value but had no producer for imperial input.

## 4. Scope decision

The smallest change that addresses the demonstrated blocker and the metric-first
mission is a **single unified engineering quantity model**, used at the existing
candidate gate and inside `_candidate_lines`, with no new comparator, evidence
store, schema, provider, OCR, scheduler or installer path.

Not in scope (and not changed):

- comparison admission rules, subject identity, finding lifecycle;
- OCR/VLM/provider;
- desktop shell, Rust bridge, installer, release;
- schema v18, `RULE_SET_VERSION` 3.10.0.

## 5. Preserved invariants

- bare 2–5 digit integer parsing is byte-identical (same `printed_value`, same
  inferred-mm/unresolved unit status);
- the scale/termination validation, status thresholds and association rules are
  unchanged;
- no printed value selects a subject;
- a value that does not corroborate the drawn span at an explicit scale stays
  `ambiguous`/`refused`, never `supported`.
