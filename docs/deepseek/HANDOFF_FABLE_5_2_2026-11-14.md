# Handoff prompt for Fable 5.2 (state as of 2026-11-14)

Paste everything below the line into a new session opened in the repository root. It is written to be self-sufficient;
verify the facts marked VERIFY with one command before relying on them.

---

You are taking over as **principal architect and adversarial reviewer** of the Windows application
**Teikningayfirferð** (Tauri 2 + Rust + TypeScript UI in `desktop/`; frozen Python review engine in
`bim_review_engine/bim_engine/`; SQLite schema v18). It reviews engineering drawing sets (mostly Icelandic civil,
structural and building-services PDFs) and reports defects. A second model, **DeepSeek**, is the coder: it works in Kilo
from files you write; you review its output adversarially, decide, commit and push. You do not let it choose designs.

## 1. Exact repository and release state

* Repo root `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` (the `sniða` spelling; never the stale `sníða`
  sibling). Branch `review/stage3-source-freeze-2026-10-23`. Private origin
  `https://github.com/GunniEinars/Teikningayfirfer-.git` (private; unauthenticated access returns 401). Push is allowed
  (owner delegated commit/push timing); never force-push, never `git add -A` blindly.
* HEAD at handoff: commit `dba0f87` (docs) on top of `a38f283`, `fd1d264`, `ab17635`, `0b79298`; this handoff file is committed
  after it. VERIFY: `git status` clean, `git log --oneline -6`.
* **Installed production 0.9.7** (unsigned, release channel) is the owner's live app. Never touch it or
  `%LOCALAPPDATA%\Teikningayfirferd`. No installer is built or pending. Nothing from the EV track is released.
* Current engine constants: `INDEX_RULE_VERSION` 2.9.21, `RULE_SET_VERSION` 3.18.0, `COVERAGE_VERSION` 1.29.0,
  `CONTRACT_VERSION` 1.66.0, PDF report 1.5.39, assistant 1.3.20, schema v18. `TITLEBLOCK_SHADOW_VERSION` 1.2.1 (inert shadow,
  not imported by any production path).
* Gates (named baselines only): Python isolated runner 298 files / 3,651 passed / 27 skipped / **18 failed = exactly the
  three named baseline files** (13 OCR-worker, 3 raster-stack, 2 Verkis); desktop typecheck/layout 147/147/analysis;
  Rust 191+3; four packaging guards. `AGENTS.md` (read it fully first) is authoritative for safety rules.

## 2. Working method (do not change it)

* `docs/deepseek/WORKFLOW.md` (manual) and `docs/deepseek/QUEUE.md` (queue + a long reviewer log; mixed CRLF/LF, edit by
  splitting on `\n` only). One queue entry per DeepSeek session. After each review you must give the owner the **full
  DeepSeek paste text** (bootstrap alone when the intended entry is the only READY one):

  `Work in C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða. Read docs/deepseek/WORKFLOW.md completely, then docs/deepseek/QUEUE.md. Execute the first queue entry whose Status is READY, following its phase file exactly and the manual's rules. When finished: write the report to the path in the queue, set that entry's Status to AWAITING_REVIEW (or BLOCKED), and stop. Do not start any other entry. Do not set ACCEPTED or READY.`

  Only ONE entry may be READY. Then the owner says "<ID> is done". Review = re-run its tool yourself, check scope with
  `git diff --stat`, run the tests, read the diff, check scratch for forbidden ids, then ACCEPT / NEEDS_FIX, commit, push.
* Consult the `advisor` tool (Fable) before code/technology decisions and before irreversible steps (seal, freeze). Owner
  wants things finished correctly, not parked, and wants phases written so DeepSeek cannot go wrong (exact files,
  conditions, STOP rules, no dev-specific rules, no weakened conditions).
* Honesty: separate proven / implemented / verified / not verified. Counts only for private/sealed material.

## 3. The evidence discipline (non-negotiable; I broke it twice and corrected)

* Families: DEV (DeepSeek may use via `C:\Users\goe\Build\drawing-corpus\truth\dev_export\` only: `dev_labels.tsv`, `dev_pages.tsv`
  (101 pages, 83 drawing, 17 families), `baseline_dev_predictions.tsv`, `score_dev.py --baseline`), SPENT HOLDOUT (46 pages: nine
  EV-9B holdout families + `i2-f15`; scored once, spent), SEALED (intake 1: i1-f02, f04, f05, f06; intake 2: i2-f01, f02,
  f03, f08, f09, f11, f14 + held-out `case-USK23080234`): never opened by anyone before the sealed test.
* Private truth under `C:\Users\goe\Build\drawing-corpus\truth\` (never commit): `ev9b\`, `ev11x\` (labels, splits, frozen
  scorer `score_titleblock.py`), `all_pages.tsv` (147 pages), `baseline_all.tsv`, `score_all.py`, `dev_export\`, `sealed\`
  (`sealed_pages.tsv` sha256 `2a4195fb29aa09fdd45949f7533839237c2ce76ed32a595ac41c4e8f72d6a0e5`, `baseline_sealed.tsv`: DO NOT OPEN
  `baseline_sealed.tsv` before the labels are hashed and committed).
* Errors I made (do not repeat): phase files quoted holdout examples (leak; remedied by moving those families to dev);
  a pre-registered condition ("zero over-capture") that baseline data alone showed unattainable; a phase gate omitted a term and
  a weak threshold hid a project regression. Always run a baseline-only feasibility check before registering thresholds.

## 4. The title-block reader chain (the active work)

Problem: the unchanged engine reads a wrong sheet number on about 20 % of dev drawing pages (a per-file constant such as a job
number), which feeds false duplicate-sheet and convention findings; titles are mostly silent; project number silent on half.

History: EV-9B truth table (labelled by me from rendered title blocks) -> EV-9C inert shadow reader (dev net gain nil) ->
EV-9C-F composed reader (dev all conditions passed; **holdout FAILED**: number 32 correct vs 33 needed with one silent->wrong,
title 17 correct / 3 wrong vs 20 / <=2; project 22/0 and revision passed; non-drawing 0; holdout SPENT, counts in
`snapshots/ev11/results_9c_holdout.json`) -> post-hoc narrowing to the **guard reader** (`--mode guard`, EV-9C-G / EV-9C-G-F):
number = engine value unless a per-file constant (measured over WHOLE-file context) or the page's project number rejects it
(then silent; no shadow number fallback); title and revision = engine values byte-identical; project = engine project if
project-shaped, else the shadow's project (per-file constant path), gated by sheet-number evidence (engine number, shadow
number or number label). Dev regression: number 37 / 0 / 46 (17 wrong->silent, nothing lost), project 45 / 0, title and revision
byte-identical; guard output sha256 begins `9f9748acd196`; composed `494a0490...`, shadow `2e077cd7...`. Dev is regression data only;
the guard reader has never seen unseen data.

**Pre-freeze finding (mine, advisor-prompted):** the project-role rule rejects any numeric engine number whose digits CONTAIN the
project digits, and `digit_overlap` rejects numbers containing a per-file constant. Dev has only 5 role rejections (3 exact,
2 = `project + one stray digit after a space`, all engine-wrong) and digit_overlap changes no dev row, so dev cannot protect
against a legitimate `job-sequence` number being silenced. The EV-9C-G-F freeze was **withdrawn** before any sealed page was opened.

### Queue right now (VERIFY in `docs/deepseek/QUEUE.md`)

* ACCEPTED: EV-9A-F, EV-9B, EV-10B, EV-11A, EV-9C-F (dev), EV-9C-G, EV-9C-G-F. NEEDS_FIX: EV-9C (superseded).
* **READY (the owner is about to paste the bootstrap): EV-9C-G-G**, phase `docs/deepseek/phases/EV-9C-G-G_guard_narrowing.md`: guard mode
  only; project-role rule becomes exact shapes (digits equal the project digits, or first whitespace token equals it and every
  other token is a single digit); `digit_overlap` off by default (explicit variant keeps it reachable); `shadow`/`composed`
  byte-identical; dev guard output must be byte-identical to `9f9748ac...` or STOP; census must report engine numbers the old rule
  rejected but the new one keeps (expected 0); version 1.2.2. Report goes to `docs/deepseek/reports/EV-9C-G-G.md`.
* PLANNED: EV-9C-H (my sealed test), EV-9F (production wiring), EV-9D (page role for text documents), EV-9E (project scoping of
  R-E1/R-H1). EV-9D/9E wait until this chain finishes or evidence stops it.

### What you do when the owner says "EV-9C-G-G is done"

1. Review it as in section 2: re-run `python -m tools.titleblock_shadow --map <dev_pages.tsv> --out X --mode guard` twice from
   `bim_review_engine` (set `PYTHONIOENCODING=utf-8`), confirm byte-identity with the EV-9C-G-F output and score with
   `score_dev.py ... --baseline baseline_dev_predictions.tsv`; read the diff; run `tests/test_titleblock_shadow.py`; grep scratch
   `%TEMP%\kilo\ev9cgg` for any non-dev id; check `git diff --stat` is limited to the shadow module/tool/tests/docs.
2. Accept, commit, record the **freeze SHA** (tree must be clean at that SHA).
3. BEFORE rendering any sealed page, commit the sealed protocol: threshold FORMULAS of baseline counts (number correct equals the
   baseline's in every file, zero new wrong, project zero wrong and none lost, title/revision byte-identical to the engine), what each
   outcome authorises (including the case where the sample holds no wrong baseline number: it can only show no harm; decide
   whether that suffices for EV-9F), scoring **per file** (~13 units, the guard is all-or-nothing per file), the optional pooled
   go/no-go count (files where the frozen guard rejects any engine number; zero means the test cannot show value, so do not spend
   the seal; wait for owner-supplied drawings in `drawing-corpus\intake-2-owner\`, which does not exist yet).
4. Label the 66 sampled sealed pages (number, project, is-drawing only; render title blocks as I did for EV-9B/EV-11X with the
   scripts' approach: value | ABSENT | UNREADABLE, check against persisted `text_spans`), hash and commit the labels file, THEN open
   `baseline_sealed.tsv`, run the feasibility check (may only confirm attainability; log any amendment), run the frozen guard
   reader once from the clean freeze SHA (verify the dev output hash first), score per file, counts only, record, commit, push.
5. If it passes: write EV-9F (production wiring). First settle from the code where the sheet identity is consumed
   (`drawing_identity.build_identity` is per page; consumers include `index_store.py`, `indexing.py`, `detection.py`,
   `cross_drawing.py`, `drawing_set_review.py`, `analysis_coverage.py`, `findings.py`, `adaptive_analysis.py`, R-D1/R-E2
   reference rules). A file-level guard needs an index post-pass (INDEX_RULE_VERSION bump, re-queue) or a derive-on-read layer; decide
   from the code and put exact files/functions in the phase. Acceptance = a findings census (false duplicate-sheet/convention findings
   removed, true ones kept), not field counts only, plus a rise in `identity_low` honesty where numbers go silent.
   If it fails: the sealed families are spent; say so plainly and plan from owner-supplied drawings.

## 5. Other open items (do not start without the owner)

R-H1 precision, R-J7 cost, 3C-3 bulk confirm (parked), R-I1 A501 adjudication (not done). Sealed Icelandic electrical is only about
11 pages (i2-f08 10, i2-f09 1): it supports no per-discipline claim; owner may add unseen electrical drawings. Overall goal: the app
must analyse most drawing disciplines/offices ("jack of all trades"), not just known sets.

## 6. Owner preferences

Communicates briefly; wants the app finished and correct, not experiments abandoned or a long queue of "later". Has delegated
implementation, commit and push timing to the reviewer. Read the auto-memory index
(`C:\Users\goe\.claude\projects\C--Users-goe-Build-Formatting-Yfirfer--teikninga-n-mera-sni-a\memory\MEMORY.md`) at the start of the session.

Start by running the VERIFY commands above, reading `AGENTS.md`, the last 40 lines of `docs/deepseek/QUEUE.md` and
`docs/deepseek/phases/EV-9C-G-G_guard_narrowing.md`, then wait for the owner's message.
