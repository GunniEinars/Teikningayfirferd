# BIM Drawing Ingestion & Extraction Engine — Phases 1–4

A standalone Python engine that ingests PDF engineering drawing collections into
a persistent, queryable SQLite database, then builds a structured
**drawing-intelligence layer** over it: drawing identities, title-block
metadata, section/detail markers, cross-drawing references and a run-scoped
relationship graph. Phase 3 adds a **deterministic discrepancy detection
engine** that turns that structured evidence into evidence-backed candidate
findings (with Icelandic technical descriptions). Phase 4 adds a
**provider-neutral visual AI layer** that renders real drawing pages/regions,
asks a configured visual model to describe the drawing and find *new* possible
inconsistencies, and re-assesses the Phase 3 candidates against the actual
image evidence.

Phase 1–3 run entirely offline: **no AI model, no API calls, no uploads.** Phase
4 defaults to a *null* provider that refuses every call; a live model is only
contacted when a provider is explicitly configured **and** authorized, and
never beyond the configured budget. No source drawing is ever uploaded by
default, and rendered images stay in controlled local engine storage
(`data/visual/`).

## What Phase 1 does

1. Recursively discovers every PDF under a source folder.
2. Counts PDF files separately from PDF pages.
3. Registers each file by SHA-256 content hash and each page by a stable
   content-derived id.
4. Extracts native PDF text with exact coordinates, plus page geometry
   (MediaBox, CropBox, rotation, rectangle) and text/font metadata.
5. Persists everything into SQLite with an explicit schema version.
6. Isolates each analysis *run* with its own immutable source manifest.
7. Resumes safely after interruption and never repeats completed extraction.
8. Detects changed source files (including changes during processing) and
   refuses to mix versions.
9. Produces JSON and human-readable coverage reports whose counts reconcile.

## What Phase 2 adds

1. **Drawing identity** from both the file name and the drawing's title block,
   with disagreements preserved (never silently resolved).
2. **Title-block metadata**: drawing number, type/title/category, discipline,
   scale, revision/issuance, project fields.
3. **Spatial text grouping** that rebuilds text runs from geometry (baseline,
   size, gap), so identifiers split across PDF spans are recovered without
   losing their original spans or bounding boxes.
4. **Marker and reference extraction**: callouts (marker glyph above a target
   drawing number), notes, and standalone references, each classified and
   confidence-scored.
5. **Persistent relationship graph** in SQLite (explicit nodes and edges),
   scoped to a run.
6. **Deterministic reconciliation** that resolves references across the whole
   collection after indexing — independent of processing order and repeatable.
7. **Honest uncertainty**: ambiguous, absent and partial matches are stored,
   never turned into false conclusions.


## Requirements

- Python 3.12
- PyMuPDF (`fitz`)
- pytest (tests only)

```
python -m pip install -r requirements.txt
```

## Layout

```
bim_review_engine/
  bim_engine/          engine package (importable, runnable as a module)
    constants.py       statuses, schema version, rule version, tunables
    config.py          runtime configuration
    discovery.py       recursive PDF discovery, SHA-256 hashing, manifest diff
    extraction.py      PyMuPDF text/geometry extraction (per page)
    storage.py         SQLite schema (v1 + v2) + transactional persistence
    controller.py      Phase 1 run/resume/recovery orchestration
    profiles.py        data-driven extraction profiles (drawing-number, labels)
    textgroups.py      deterministic spatial text-run reconstruction
    drawing_identity.py filename + title-block identity and metadata
    references.py      marker and drawing-reference extraction/classification
    index_store.py     Phase 2 persistence (identities, markers, graph)
    indexing.py        Phase 2 resumable, idempotent indexing controller
    reconcile.py       cross-drawing resolution + relationship graph
    findings.py        Phase 3 finding types, fingerprints, rule contract
    rules.py           deterministic detection rules (R-A1 … R-H1)
    findings_store.py  Phase 3 persistence (schema v3)
    detection.py       Phase 3 detection controller (run/resume/repeat)
    findings_report.py Phase 3 JSON contract, coverage and human output
    visual_rendering.py  Phase 4 PyMuPDF rendering + PDF↔pixel transforms
    vision.py          Phase 4 provider-neutral visual-model interface + auth
    visual_schema.py   Phase 4 prompt contracts + strict output validation
    visual_planning.py Phase 4 adaptive task planning + budget/estimation
    visual_store.py    Phase 4 persistence (schema v4)
    visual_discovery.py Phase 4 new-candidate synthesis + dedupe
    visual_controller.py Phase 4 orchestration (discovery/verify/compare/resume)
    visual_reporting.py Phase 4 structured + Icelandic reports and coverage
    reporting.py       coverage + index reports
    cli.py             command-line interface
    identity.py        content-derived page ids and manifest fingerprint
  tools/
    validate_collection.py   ground-truth precision/recall validation (Phase 2)
    validate_findings.py     Phase 3 finding precision/recall validation
  tests/               pytest suite (offline, synthetic PDFs)
  data/                generated database + reports (never source drawings)
```

Generated artifacts always live under the engine's `data/` directory
(`bim_review.sqlite3` and `data/reports/`). Source PDFs and the protected
historical artifacts are never modified.

## Quick start (Windows PowerShell)

Run commands from the `bim_review_engine` directory:

```powershell
Set-Location -LiteralPath "<...>\bim_review_engine"
```

### 1. Scan a drawing folder (discovery + manifest only)

```powershell
python -m bim_engine scan --source "..\Drawings (images and pdf)"
```

Prints the new `run_id`, file count, page count and manifest fingerprint.

### 2. Run full extraction

```powershell
python -m bim_engine run --source "..\Drawings (images and pdf)"
```

Creates a run, extracts every page, writes reports, and prints the coverage
summary. Exit code `0` = complete, `2` = finished with recorded failures.

### 3. Resume an interrupted run

```powershell
python -m bim_engine resume --run-id "run-20261008-201500-ab12cd34"
```

Pages left mid-flight by a crash are recovered automatically. If the source
folder changed since the run was created, resume refuses (exit code `3`) and
tells you to start a new run.

### 4. Inspect status

```powershell
python -m bim_engine status --run-id "run-20261008-201500-ab12cd34"
```

### 5. List runs

```powershell
python -m bim_engine runs
```

### 6. Export reports

```powershell
python -m bim_engine report --run-id "run-20261008-201500-ab12cd34"
```

Writes `data/reports/<run_id>_coverage.json` and `<run_id>_summary.txt`.

### Optional: custom database location

`--data-dir` is a global option placed **before** the subcommand:

```powershell
python -m bim_engine --data-dir "C:\bim-data" run --source "..\Drawings (images and pdf)"
```

### Limiting work (useful for testing / staged processing)

```powershell
python -m bim_engine run --source "..\Drawings (images and pdf)" --limit 20
python -m bim_engine resume --run-id "run-..." --limit 20
```

## Phase 2 quick start (Windows PowerShell)

Phase 2 works on an existing Phase 1 run. The schema migrates automatically from
v1 to v2 the first time the database is opened — no re-extraction happens.

### 1. Index a run (identities, markers, references) and reconcile

```powershell
python -m bim_engine index --run-id "run-20261008-201826-3005221d"
```

Indexes every not-yet-indexed page, persists the structured data, resolves
cross-drawing references and rebuilds the relationship graph, then writes
`data/reports/<run_id>_index.json` and `<run_id>_index.txt`.

### 2. Resume / limit indexing

```powershell
python -m bim_engine index --run-id "run-20261008-201826-3005221d" --limit 20
python -m bim_engine index --run-id "run-20261008-201826-3005221d" --no-reconcile
```

Interrupted indexing recovers automatically (in-flight pages are requeued).

### 3. Reconcile only

```powershell
python -m bim_engine reconcile --run-id "run-20261008-201826-3005221d"
```

Re-resolves references across the whole run. Repeatable and order-independent.

### 4. Rebuild derived indexes when the rules change

```powershell
python -m bim_engine reindex --run-id "run-20261008-201826-3005221d"
```

Regenerates all derived records from the preserved Phase 1 extraction; the
original `text_spans` are never touched.

### 5. Inspect indexing status and coverage

```powershell
python -m bim_engine index-status --run-id "run-20261008-201826-3005221d"
```

### 6. Inspect references for a drawing, or the unresolved ones

```powershell
python -m bim_engine refs --run-id "run-20261008-201826-3005221d" --drawing "77031-TC-902-20000-1-00-A41"
python -m bim_engine unresolved --run-id "run-20261008-201826-3005221d"
```

### 7. Validate against a labelled sample

```powershell
python tools\validate_collection.py --fixture <labelled-fixture.json>
```

Reports precision/recall for callout extraction against the supplied labelled
fixture. The developer-reviewed ground-truth fixture derived from the real
drawing collection is **not published** (confidential project data); pass your
own labelled fixture with `--fixture`.

### Extraction profiles

`--profile auto` (default) detects the title-block vocabulary on the page and
selects the matching profile; `--profile tekla_is` or `--profile default` force
one. Like `--data-dir`, `--profile` is a global option placed **before** the
subcommand:

```powershell
python -m bim_engine --profile tekla_is index --run-id "run-..."
```

New projects are supported by adding a profile in `profiles.py`, not by editing
the algorithms.

## Phase 3 quick start (Windows PowerShell)

Phase 3 runs deterministic, evidence-based discrepancy detection over an existing
Phase 2 run. It never re-extracts PDFs, never calls a model or the network, and
never mutates Phase 1/2 rows. The schema migrates additively from v2 to v3 the
first time the database is opened.

### 1. Run detection

```powershell
python -m bim_engine detect --run-id "run-20261008-201826-3005221d"
```

Evaluates every rule, writes
`data/reports/<run_id>_<detection_id>_finding_candidates.json`,
`..._findings.txt`, `..._rule_coverage.json/.txt`, and a run-scoped alias
`data/reports/<run_id>_finding_candidates.json`. Exit code `0` = all rules
completed, `2` = one or more rules failed, `1`/`4` = not found / not indexed.

### 2. Run a single rule, limit, resume, or force re-evaluation

```powershell
python -m bim_engine detect --run-id "run-..." --rule R-B1
python -m bim_engine detect --run-id "run-..." --limit 2
python -m bim_engine detect --run-id "run-..." --resume
python -m bim_engine detect --run-id "run-..." --force
```

### 3. Inspect candidates and evidence

```powershell
python -m bim_engine findings --run-id "run-..." --severity inquiry
python -m bim_engine findings --run-id "run-..." --rule R-D1
python -m bim_engine finding --finding-id 17
python -m bim_engine detections --run-id "run-..."
```

### 4. Rule coverage and export

```powershell
python -m bim_engine rule-coverage --run-id "run-..."
python -m bim_engine export-findings --run-id "run-..." --out "C:\tmp\findings.json"
```

### 5. Record a human review decision (survives re-detection)

```powershell
python -m bim_engine review-finding --finding-id 17 --status accepted --note "staðfest"
```

### 6. Validate detection against a labelled fixture

```powershell
python tools\validate_findings.py --fixture <labelled-fixture.json>
```

The developer-reviewed fixture derived from the real drawing collection is
confidential and is **not published**; supply your own labelled fixture.

All Phase 1/2 commands remain unchanged and backward compatible.

## Phase 4 quick start (Windows PowerShell)

Phase 4 is **additive**: it never modifies Phase 1–3 rows, the deterministic
findings, or human review statuses. The schema migrates additively from v3 to v4
the first time the database is opened. Rendering and validation are fully
offline; a live model is only used with an explicit provider + authorization.

### 1. Plan a visual analysis and estimate cost (no model calls)

```powershell
python -m bim_engine visual-plan --run-id "run-20261008-201826-3005221d" --phase discovery
```

Persists a queued plan and prints the task breakdown and an **estimate** of
images/tokens/cost. Nothing is uploaded.

### 2. Render + validate the pipeline locally (still no model calls)

```powershell
python -m bim_engine visual-dry-run --run-id "run-20261008-201826-3005221d" --phase discovery --limit 6
```

Renders the planned pages/regions into `data/visual/<visual_run_id>/`, records
render + coordinate metadata, and confirms the request/schema wiring offline.

### 3. Run an authorized visual analysis

A live model is **opt-in**. Set the provider (and credentials via environment
variables), then authorize explicitly:

```powershell
$env:BIM_VISUAL_API_KEY = "<key>"      # never stored in the database or reports
python -m bim_engine visual-run --run-id "run-..." --phase full `
  --provider openai_compatible --model "<vision-model>" `
  --base-url "https://<endpoint>" --authorize `
  --max-tasks 200 --max-cost 5.0
```

A local-only backend (no upload) is also supported:

```powershell
python -m bim_engine visual-run --run-id "run-..." --phase discovery `
  --provider ollama --model llava --authorize
```

Without `--authorize`, a live provider is refused and the run is recorded as
`blocked`; the queued plan is preserved so it can be resumed later.

### 4. Reassess the Phase 3 candidates against the drawings

```powershell
python -m bim_engine visual-verify-candidates --run-id "run-..." --phase candidate_verification
```

### 5. Inspect, export and resume

```powershell
python -m bim_engine visual-status --run-id "run-..."
python -m bim_engine visual-observations --run-id "run-..."
python -m bim_engine visual-findings --run-id "run-..."
python -m bim_engine visual-finding --visual-finding-id 1
python -m bim_engine visual-export --run-id "run-..."
python -m bim_engine visual-coverage --run-id "run-..."
python -m bim_engine visual-resume --run-id "run-..."
```

### 6. Review a visual finding (machine assessment ≠ human approval)

```powershell
python -m bim_engine visual-review --visual-finding-id 1 --status accepted --note "staðfest"
```

### Provider configuration file

Instead of flags, pass a JSON config (secrets stay in environment variables —
only the *name* of the key variable may appear here):

```json
{ "provider": "openai_compatible", "model": "vision-model",
  "base_url": "https://<endpoint>", "api_key_env": "BIM_VISUAL_API_KEY",
  "authorized": true, "dpi": 144, "max_pixels": 8000000 }
```

```powershell
python -m bim_engine visual-run --run-id "run-..." --vision-config "C:\path\vision.json"
```

## Phase 4B quick start — direct DeepSeek V4.1 Flash cloud runtime

Phase 4B adds a **direct official DeepSeek API** provider (`deepseek-flash`,
DeepSeek-V4.1-Flash) on top of the existing provider-neutral Phase 4
infrastructure. Nothing else changes: the `openai_compatible` transport,
rendering, strict response validation, task persistence and budget controls are
reused, and the `null` provider remains the default.

Verified facts (2026-10-08): base URL `https://api.deepseek.com`, endpoint
`/chat/completions`, model `deepseek-flash`, credential `DEEPSEEK_API_KEY`.
DeepSeek accepts **OpenAI-compatible image content parts** with a `detail`
level, **JSON Output** (`response_format: {"type":"json_object"}`) and
**thinking mode** (`thinking` + `reasoning_effort`, default effort `high`).
Pricing (per 1M tokens): peak input cache-miss $0.30 / cache-hit $0.006 /
output $1.20; off-peak is exactly half. Peak = 01:00–04:00 and 06:00–10:00 UTC,
Mon–Fri (Chinese public holidays are **not** modelled, so weekday peak windows
are treated conservatively).

### Security model

- Only `DEEPSEEK_API_KEY` is read, from the process environment (or a local,
  git-ignored `.env`). It is never printed, stored, reported or sent anywhere
  except the DeepSeek `Authorization` header.
- **Two independent gates** must both be open before a live call:
  1. `--authorize` (or `BIM_VISUAL_AUTHORIZED=1`) — opt in to paid provider use.
  2. `--authorize-collection` (or `BIM_CLOUD_DRAWINGS_AUTHORIZED=1`) —
     collection-specific consent to upload **these** drawings.
  A configured API key alone authorizes neither.

### 1. Configure the key without exposing it (Windows PowerShell)

Recommended: use a local `.env` file (never committed):

```powershell
Copy-Item .env.example .env
notepad .env            # paste DEEPSEEK_API_KEY=... and save
```

Session-only alternative that does not echo the key:

```powershell
$sec = Read-Host -AsSecureString "DEEPSEEK_API_KEY"
$env:DEEPSEEK_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
  [Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
```

### 2. Inspect configuration (never reveals the key)

```powershell
python -m bim_engine deepseek-check --provider deepseek
```

Prints provider/model/endpoint, whether the key is present (boolean only),
capabilities and the verified price schedule.

### 3. Synthetic, non-confidential connectivity test

```powershell
python -m bim_engine deepseek-check --provider deepseek --authorize --live
```

Sends one tiny **synthetic** image; no drawing is transmitted.

### 4. Dry-run estimate (no calls)

```powershell
python -m bim_engine visual-plan --run-id "<run-id>" --phase full --provider deepseek
```

### 5. Offline engineering benchmark (proves the harness, no calls)

```powershell
python -m bim_engine deepseek-benchmark               # perfect scripted responder
python -m bim_engine deepseek-benchmark --flawed      # proves false-positive detection
```

### 6. Authorized, bounded live pilot ($2 ceiling, request cap)

```powershell
python -m bim_engine deepseek-benchmark --live --run-id "<run-id>" `
  --authorize --authorize-collection `
  --max-requests 16 --max-cost 2.0 `
  --reasoning-effort high --image-detail high
```

### 7. Run / resume a bounded visual analysis

```powershell
python -m bim_engine visual-run --run-id "<run-id>" --phase full `
  --provider deepseek --authorize --authorize-collection `
  --max-tasks 40 --max-cost 2.0
python -m bim_engine visual-resume --run-id "<run-id>" --provider deepseek `
  --authorize --authorize-collection
python -m bim_engine visual-usage --run-id "<run-id>"
```

### Reasoning and image detail

- `--reasoning-effort low|high|max` (or `none` to disable thinking).
- `--image-detail low|high|original|auto`; `high`/`original` are preferred for
  small section numbers and dimensions (DeepSeek downscales `low` to 512×512).
- `--provider-retries N` bounds transient retries (default 2 for DeepSeek;
  429/5xx/timeouts are retried, `Retry-After` is honoured).

## Run isolation and changed inputs

- Each `run` gets a unique `run_id` and an immutable manifest of
  `relative path -> sha256`.
- Content identity is separate from run membership: identical PDF content is
  stored once and reused across runs, but each run keeps its own page states
  and provenance.
- If a file's bytes change after discovery, the affected file is invalidated
  (`source_changed`) and its pages are marked failed — mixed-version output is
  never recorded.
- `resume` re-validates the manifest and refuses to fold changed input into an
  existing run. Start a new run instead; unchanged content is reused by hash.

## Tests

```powershell
python -m pytest -q
```

Coverage includes recursive discovery, single/multipage PDFs, stable hashing and
page identity, text + bounding-box extraction, rotation, CropBox/MediaBox,
empty pages, corrupt and encrypted PDFs, interrupted-run recovery, idempotent
re-runs, changed-file detection, run isolation, database consistency, coverage
reconciliation, and protection of source files. All tests are local and
deterministic.

Phase 2 additionally covers: drawing-number grammar and profile detection,
filename/title-block disagreement, split text-span reconstruction, spatial
grouping, marker/reference classification with negative cases, legitimate
duplicate identifiers, target resolution (unique/self/ambiguous/absent),
cross-batch resolution, processing-order independence (including a shuffled
real-collection proof), SQLite v1→v2 migration, interrupted indexing recovery,
idempotent reindexing, rule-version changes, evidence-anchor preservation and
Phase 1 backward compatibility.

Phase 3 additionally covers: fingerprint stability (independent of rule version),
confidence/severity separation, every rule's positive/negative/applicability
cases, absent/external/truncated target classification, duplicate-identity and
ambiguous-target detection, deterministic re-execution, processing-order
independence, cross-batch convergence, reindexing, detection resume after an
interrupted rule, missing-anchor evidence fallback, run isolation of findings,
human review status preservation across reruns, SQLite v2→v3 migration, CLI
round-trips, and validation against the developer-reviewed Phase 3 fixture.

## Schema

- **v1** — PDF ingestion/extraction (`source_files`, `pages`, `text_blocks`,
  `text_lines`, `text_spans`, `runs`, `run_files`, `run_pages`, ...).
- **v2** — drawing intelligence (`drawing_identities`, `titleblock_fields`,
  `text_groups`, `evidence_anchors`, `markers`, `references`,
  `reference_candidates`, `relationship_nodes`, `relationship_edges`,
  `index_states`, `index_run_meta`).
- **v3** — deterministic discrepancy detection (`rule_definitions`,
  `detection_runs`, `detection_states`, `rule_evaluations`, `findings`,
  `finding_groups`, `finding_drawings`, `finding_evidence`).
- **v4** — visual AI analysis (`visual_runs`, `visual_model_configs`,
  `visual_tasks`, `visual_renders`, `visual_observations`, `visual_symbols`,
  `visual_evidence_anchors`, `visual_model_responses`, `visual_comparisons`,
  `visual_assessments`, `visual_findings`, `visual_usage`, `visual_task_errors`,
  `visual_coverage`, `visual_links`).

Migration is additive: v1/v2/v3 rows are never dropped or rewritten, so existing
runs stay readable, the Phase 2 layer and Phase 3 findings can be regenerated
from the preserved extraction at any time, and every visual analysis pass is
stored under its own `visual_run_id` without overwriting an earlier pass.

Migration is also **atomic and idempotent**: each migration step and the version
bump commit in a single transaction, so an interrupted upgrade rolls back
completely and can be safely retried; an `ADD COLUMN` that already exists is
skipped so a database left partially migrated by an older build is repaired
rather than failing.

### Read-only reads never migrate (Phase 5C.1)

Reading a contract or a dashboard value never changes the project database.
`review-contract` and `drawing-evidence` (both the CLI commands and the desktop
bridge commands), run status, run listing and review-history reads open the
database **strictly read-only** (`mode=ro` + `PRAGMA query_only`) and never run
schema initialisation or migration. A historical (pre-v8) database is therefore
read as-is: `review-contract` still reports persisted review status and notes,
but marks `review_history.audit_events_available = false` and `review-history`
returns an explicit compatibility message instead of inventing any missing
historical event.

A migration is a separate, explicit write operation. Run
`python -m bim_engine upgrade-database --data-dir <dir>` (engine CLI) or
`python desktop/bridge/bim_bridge.py upgrade-database --data-dir <dir>` (bridge)
to migrate deliberately. Ordinary analysis/write commands perform the same
writable initialisation when they open the database.


### Phase 4 confidentiality and authorization

- The default provider is `null`: it refuses every call, so Phase 4 performs no
  network activity unless configured.
- A live provider requires an explicit opt-in (`--authorize` or
  `"authorized": true`); otherwise the run is recorded as `blocked`.
- Credentials are read from environment variables at call time and are never
  written to the database, reports, or logs.
- Rendered crops are cached under `data/visual/` and can be regenerated from the
  source PDFs; the original drawings are never modified.

## Phase 4 tests

Phase 4 adds offline tests for: rendering and exact PDF↔pixel coordinate
transforms (including rotation), adaptive resolution and tiling, strict
model-output validation, rejection of fabricated identifiers and out-of-bounds
coordinates, single-sided verdict constraints, provider authorization and
usage/cost parsing, budget enforcement, resume/retry, duplicate-call
protection, cross-batch persistence, run isolation, Phase 3 review-status
preservation, protected-file integrity, v3→v4 migration, and CLI round-trips.
All Phase 4 tests are local and deterministic; **live-model accuracy is NOT
inferred from these tests.**

## Phase 4B tests

Phase 4B adds offline tests for: DeepSeek model/endpoint selection, mixed
text/image serialization with `detail`, multiple-image requests, thinking /
`reasoning_effort` configuration, JSON Output, cache-hit/miss and reasoning-token
usage accounting, exact peak/off-peak pricing, bounded retries (429/5xx/timeout
with `Retry-After`), non-retryable auth failure, empty/invalid/truncated
responses, missing-key and authorization refusal, the collection-specific cloud
transmission gate, budget enforcement with real pricing, resume/recovery,
schema-error recording, the `.env` allow-list loader, the `deepseek-check`,
`visual-usage` and `deepseek-benchmark` CLI commands, and the benchmark harness
(perfect responder scores 100%; a deliberately flawed responder is caught). All
Phase 4B tests are offline and mocked; **no live DeepSeek call is made by the
automated suite.**

## Phase 4B.1 hardening

Phase 4B.1 addresses correctness problems the live synthetic pilot exposed. It is
additive; Phase 1–4B rows, reports and source drawings are untouched.

- **Adaptive, readability-driven tiling (default).** `render_page` no longer
  sends one under-resolved A1 sheet. The integrated planner
  (`visual_rendering.plan_render_regions`) chooses an overview for context plus
  overlapping tiles whenever the overview cannot sustain the smallest measured
  label at ≥ ~11 px *after the provider's own ~1300×1300 resize*. Tile size
  adapts to measured font size, page dimensions, density and the render pixel
  budget — it is not a fixed 3×3 grid. Disable with `--no-adaptive-tiling`.
- **Honest visual coverage.** Each page records overview-processed,
  tiles required/completed/failed, regions requiring higher resolution, regions
  resolved, regions still unreadable and whether coverage is complete. Full tile
  processing is explicitly *not* equated with finding every discrepancy.
- **Higher-resolution follow-ups.** `visual-followups` queues `region_discovery`
  tasks for failed tiles, model-flagged regions and quarantined identifiers;
  `visual-resume` executes them within budget.
- **Identifier evidence guard.** Claimed identifiers are checked against the
  manifest *and* the extracted source text. An unsupported identifier presented
  as read is **quarantined** (never becomes a finding); a legitimate
  external/unknown reference is retained as `unverified_target_reference`; an
  unreadable source requests a higher-resolution crop. The broadened detector
  catches malformed-but-number-like fabrications.
- **No benchmark answer leakage.** Ground truth never enters a model request; an
  integrity gate refuses leaking cases before any call.
- **Task-dependent output budgets + truncation.** Discovery/tile tasks get up to
  8192 output tokens, verification/comparison 4096. `finish_reason=length` is
  honoured explicitly: truncated output is never parsed as a complete analysis.
  Reasoning tokens are recorded as a subset of output (never double-counted).
- **Security.** Credential checks are presence-only (`key_present`); errors and
  diagnostics are scrubbed with `redaction.redact_text` (including a custom
  configured provider key). No value, prefix or length is ever printed.
- **Explicit live budget.** A live (paid) run refuses to start without a budget
  limit (`--max-cost` and/or `--max-tasks`, or config); `--allow-unbounded` is the
  only override. The plan estimate is surfaced on the run outcome.
- **Schema v5.** `visual_regions` is added through an explicit, version-gated
  migration (`SCHEMA_VERSION=5`, `_SCHEMA_V5_SQL`); opening a current-version
  database no longer runs schema DDL.
- **Test coverage.** 297 offline tests including adaptive default-path rendering,
  adaptive recovery, adaptive source-integrity, incomplete-coverage reporting,
  v4→v5 migration from a real-shaped database, fabricated/regrouped identifiers,
  benchmark leakage, truncated output, reasoning-token accounting, budget
  enforcement and secret redaction.

## Phase 4C.1 — cross-drawing comparison reliability

Phase 4C validated the live DeepSeek connection and the adaptive tiled extraction
path, but exposed two reliability limits: the model could read two conflicting
values correctly and still call the drawings *consistent*, and unequal values
were treated as contradictions without first establishing that they described
the same property of the same element. Phase 4C.1 corrects both. It is additive:
Phase 1–4C rows, reports and source drawings are untouched. The schema migrates
additively from v5 to v6.

- **Visual observation vs technical judgment.** Reading a label, identifying the
  engineering element/property, establishing comparability, comparing, evaluating
  significance and reporting are now distinct steps. Only the first four are
  machine decisions.
- **Structured observations.** Every observation carries its source page/drawing,
  view context, element identifier, property, exact observed label, normalized
  value, unit/datum/scale/revision context, PDF location, image evidence,
  native-text corroboration, interpretation confidence and verification status.
  Missing identity/datum/unit/revision is never invented.
- **Deterministic comparison layer** (`visual_comparison.py`). Compares only
  verified structured observations. Supported types: drawing/view identifier
  agreement, reference-target agreement, section/detail identifier consistency,
  matched numeric measurements and matched elevations/levels (unit- and
  datum-aware). Outcomes: `equal_comparable`, `different_comparable`,
  `not_comparable`, `insufficient_evidence`, `source_conflict`,
  `evaluation_error`. A difference alone is never a confirmed defect.
- **Verdict cross-check.** A DeepSeek verdict is checked against the
  deterministic result. `model_verdict_conflicts_with_evidence` is recorded and
  reported whenever the model claims consistency over a verified difference,
  claims a contradiction over non-comparable/insufficient evidence, or gives a
  definite one-sided verdict. A disputed "consistent" verdict never becomes a
  trusted visual link.
- **Short-label hardening.** Bare digits, 1–2 character section markers,
  abbreviated identifiers and resizing fragments are trusted only with localized
  high-resolution (tile/crop) evidence or native-text corroboration.
  Overview-only small text is quarantined and queued for a higher-resolution
  crop; it never becomes a finding. Legitimate short markers read from crops are
  preserved.
- **Expanded benchmark.** Independent synthetic comparison cases cover false
  consistency and false conflict, equivalent units, different datums, different
  elements, repeated section numbers, same reference in different views,
  conflicting references, mistranscribed short labels, low-resolution fragments
  and incomplete source information. Extraction accuracy is scored separately
  from comparison and verdict accuracy (`extraction_correct`,
  `comparison_correct`, `false_consistency`, `false_conflict`). Ground truth is
  never placed in a prompt.
- **Schema v6.** `visual_comparisons` gains the deterministic outcome,
  comparison type, disagreement status, deterministic detail and rule version;
  `visual_symbols` gains the short-label validation status. All prior rows are
  preserved; a disputed model verdict is preserved in the report and status.

## Phase 4D.1 — crop-aware, two-sided comparison

Phase 4D validated the live DeepSeek connection but exposed two production limits:
cross-drawing comparisons sent two **under-resolved full pages** (so small
technical labels were unreadable), and a single model response had to supply every
structured field for **both** drawings, so an omitted field produced inconsistent
`insufficient_evidence` outcomes. Phase 4D.1 corrects both. It is additive: Phase
1–4D rows, reports and source drawings are untouched. The schema migrates
additively from v6 to v7.

- **Crop-aware evidence selection** (`visual_evidence.py`). For every
  cross-drawing pair the planner locates a high-resolution **source crop** from the
  Phase 2 reference/marker coordinates and a high-resolution **target crop** from a
  reciprocal persisted anchor on the target page. A target region is **never
  guessed**: when no reliable target-view location exists, the target is shown as
  whole-page context only and the limitation is recorded.
- **Comparison request** now carries whole-page context for both sides **plus** the
  located crops (up to 4 images), instead of two low-resolution full pages.
- **Two-sided observation extraction** (`VTASK_OBSERVATION_EXTRACT`). Each side of a
  pair is extracted from its own crop with a dedicated prompt, validated and
  **persisted independently** (`visual_observations` gains
  comparison_type/element/property/unit/datum/role/group). The deterministic
  comparison **prefers these persisted observations** and reuses them instead of
  requiring one response to carry every field for both drawings.
- **Comparison-scoped observation identity.** A structured comparison observation's
  persistence key includes its comparison group and side, so it is never
  deduplicated against a discovery observation at the same coordinates and the
  same value may take part in several comparison groups. Discovery observation
  identities are unchanged.
- **Explicit comparison semantics.** Both persisted sides must declare the same
  comparison type (or neither must declare one and the values must imply it);
  otherwise the comparison fails closed as `not_comparable` rather than silently
  picking one side's type or preferring an elevation because a datum is present.
- **Bounded follow-ups.** If one side has no structured value, the comparison is
  reported `insufficient_evidence` (never weakened to a whole-identity fallback)
  and a single `comparison_missing_observation` region is recorded for that side;
  `visual-followups` surfaces it. A whole analysis is never regenerated for one
  missing optional field.
- **Comparison completeness + final state** (`completeness_json`,
  `comparison_state`). Ten independent flags are tracked (source/target evidence,
  source/target values, identity, unit/datum compatibility, deterministic
  completion, model interpretation, disagreement, follow-up). Final states:
  `comparable_equal`, `comparable_different`, `not_comparable`,
  `insufficient_evidence`, `conflicting_source_observations`,
  `model_verdict_conflicts_with_evidence`, `incomplete_or_failed`. A difference is
  never a confirmed engineering defect and a model verdict never overrides the
  deterministic result.
- **Schema v7.** Additive columns on `visual_observations` and
  `visual_comparisons`; no prior table is dropped or rewritten.
- **Pilot readiness.** A read-only real-pilot specification is prepared at
  `data/phase4d1/PHASE_4D1_PILOT_SPEC.md` (+ `pilot_manifest.json`). It stops at
  the cloud-authorization gate: no source data is transmitted without explicit
  collection authorization, and no human-reviewed ground truth exists for the
  collection, so no real-project accuracy is claimed.

## Phase 4E.1 — comparison semantics & finding quality

Phase 4E exposed two engineering-quality defects: every cross-drawing comparison
failed closed with a spurious `model_verdict_conflicts_with_evidence`, and
independent discovery over-reported (33 advisory findings for a synthetic set
with ~3 controlled discrepancies). Phase 4E.1 corrects both without weakening any
evidence, authorization or budget safeguard. It is additive; Phase 1–4E rows,
reports and source drawings are untouched.

- **Explicit semantic-compatibility decision.** `visual_comparison.assess_compatibility`
  is a separate step before any value comparison, returning `compatible`,
  `incompatible`, `insufficient_metadata`, `conflicting_source_evidence` or
  `invalid_observation` with a reason. Identifier comparisons require the *same
  element identity* (a shared generic view label is not a slot); a self-referencing
  `reference_target` is invalid; the decision is persisted with the comparison.
- **Matched-pair selection.** The controller no longer compares one arbitrarily
  ranked observation per side. It searches all persisted per-side observations for
  a genuinely compatible pair. If none exists: a declared **numeric/elevation**
  measurement still fails closed (never masked by an identifier fallback), while
  identifier-only fragments fall through to the authoritative Phase 2
  relationship-graph comparison.
- **Split model/evidence disagreement.** `model_verdict_conflicts_with_evidence`
  (class A: a definite verdict contradicting *verified comparable* evidence) is
  now distinct from `model_claim_unsupported_by_evidence` (class B: a definite
  claim where comparability could not be established). New comparison state
  `model_claim_unsupported`. Only a *verified agreeing* verdict becomes a trusted
  visual link.
- **Discovery evidence gate + consolidation.** A potential inconsistency is never
  automatically a finding. It must name a concrete category, carry a real evidence
  statement and be attributed to a target or a localized coordinate. Vague
  categories are retained as observations. Equivalent candidates (same category +
  target) reported from repeated tiles/responses are consolidated. Severity is
  advisory: an AI-only hypothesis is an `inquiry`; only native-text corroboration
  raises it to `warning`, and nothing is ever `critical` or human-confirmed.
- **Recognition basis.** `visual_schema.recognition_basis` distinguishes real
  visual recognition (`visual`) from native-text corroboration
  (`native_text_only`) so a model is never credited for reading text it could only
  have obtained from the supplied native-text context.
- **Rebuilt hallucination benchmark.** Six separated cases: fabricated identifier
  absent everywhere; genuine identifier visible only in the PDF text layer;
  genuine identifier visible in the image; partially readable; malformed/truncated;
  legitimate external reference. Ground truth never enters a prompt.
- **Realistic non-confidential fixture.** `data/phase4e1/phase4e1_realistic_synth.py`
  builds a six-sheet synthetic structural set (plan + elevations + detail + general
  notes) with controlled discrepancies and legitimate non-error cases, exercised
  end to end by `data/phase4e1/phase4e1_offline_e2e.py` (offline) and
  `data/phase4e1/phase4e1_live_pilot.py` (bounded live synthetic pilot).
- **Versions.** `PROMPT_VERSION=4.3.0`, `VISUAL_SCHEMA_VERSION=4.2.0`,
  `VISUAL_RULE_VERSION=4.3.0`, comparison rule `4.3.0`.

## Phase 4E.4 — reliability check & drawing-evidence contract

Phase 4E.4 is a narrow reliability assessment plus the read-only contracts the
upcoming Tauri Drawing Review workspace will consume. It is additive; Phase 1–4E
rows, reports, the 116-sheet collection and the dashboard are untouched. The
schema stays at **v7** — no migration.

- **Legitimate repeated-marker discrimination.** A repeated section/elevation
  marker number is a genuine cross-drawing ambiguity only when the persisted
  Phase 2 reference graph resolves it to **more than one distinct target**. When
  a repeated-marker hypothesis names only numbers that resolve to a single target
  (and at least one of them truly repeats), it is a demonstratably legitimate
  repeat and is retained as a raw observation instead of being promoted to a
  `conflicting_marker_target` / `numbering_reference_consistency` finding. Genuinely
  ambiguous numbers are preserved; an uncertain hypothesis (no verifiable marker
  number) is always kept (fail-closed). A `visual_marker_conflict_refuted` run
  event records each refusal. See `visual_discovery.repeated_marker_conflict_refuted`.
- **Drawing Evidence Locator contract** (`drawing_evidence.py`,
  `CONTRACT_VERSION 1.1.0`). A versioned, read-only JSON document describing where
  each Phase 3 finding / Phase 4 visual comparison lives: run id, finding/evidence
  id, project-local relative PDF path, content hash, page index, drawing
  identifier, original PDF rectangle, CropBox/rotation coordinate frame, source
  text and native-span anchor, linked target evidence, confidence, provenance and
  an explicit `exact` / `approximate` / `sheet_only` status. Geometry is never
  invented: `exact` requires a native PDF text-layer bbox; model-estimated
  positions are always `approximate`; a drawing with no coordinates is
  `sheet_only`. Both sides of a cross-drawing finding are emitted, and **every**
  recorded evidence row is preserved (`source`/`target` are the deterministic
  primary location; `source_locations`/`target_locations` contain all of them).
  The page/file index is built once per document and reused across findings.
- **Safe local project-file resolver** (`project_files.py`, `RESOLVER_VERSION
  1.0.0`). Locates a registered PDF inside its authorized project root, re-verifies
  its content hash (and size), resolves a moved file by user-directed relinking
  only when the candidate is inside an authorized root **and** its bytes match the
  stored identity, and refuses absolute paths, drive letters, UNC paths, `..`
  traversal and symlink/junction escapes. A model-supplied path is never opened.
- **Drawing Review workspace contract** (`review_contract.py`,
  `CONTRACT_VERSION 1.0.0`). The read-only data contract for the future UI:
  findings list (Phase 3 and visual kept distinct), finding details, source/target
  evidence, PDF location + viewer/zoom metadata, review status and comments, and
  coverage/uncertainty. It pins the desktop build facts as static metadata: **Tauri
  2, Windows GNU target `x86_64-pc-windows-gnu` exclusively, no MSVC tooling,
  `WebView2Loader.dll` packaged** for restricted corporate Windows hosts.
- **CLI (read-only unless relinking).** `drawing-evidence`, `review-contract` and
  `source-file` (`--relink-to` performs a verified, audited relink).
- **No Tauri UI is implemented in this phase.**




