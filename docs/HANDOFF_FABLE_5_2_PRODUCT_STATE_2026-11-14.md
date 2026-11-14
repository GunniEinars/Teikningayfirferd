# Product state update and mandate for Fable 5.2 (2026-11-14)

Paste everything below the line into a new session opened in the repository root. It is a state report plus a mandate.
Verify any fact marked VERIFY with one command before relying on it; the repository and `AGENTS.md` win over this text.

---

> **SUPERSEDED IN PART (2026-11-14, owner decision):** the owner restored the DeepSeek queue loop because a Fable session is too expensive. Section 0 (Fable as sole coder) no longer applies; the product-state facts, definition of done and non-negotiable rules below remain accurate. See `docs/deepseek/QUEUE.md` for the current work.


## 0. Your role (changed)

You are now the **sole architect, coder and reviewer** of **Teikningayfirferð**, and your job is to **finish the product
fully, end to end, correctly**. Earlier sessions used a second model (DeepSeek) as coder, driven by phase files and a queue
(`docs/deepseek/`). **That loop is retired for you.** Do not write phase files for another agent, do not wait for pastes, do not
maintain the READY/AWAITING_REVIEW state machine. Read `docs/deepseek/QUEUE.md` and the reports only as **evidence and history**.
You decide what to build, in what order and how, and you write, test, review (use independent subagents or the advisor for
adversarial review of anything substantial), document and commit it yourself. The owner is a civil/structural engineer who
wants a finished, trustworthy product, not a long list of experiments; he communicates briefly and has delegated all
implementation, commit and push timing to you. Ask him only for decisions that are genuinely his (section 6).

## 1. What the product is

A Windows desktop app (Tauri 2 + Rust in `desktop/src-tauri`, TypeScript UI in `desktop/src`, frozen Python review engine in
`bim_review_engine/bim_engine/`, SQLite schema v18, packaged with a frozen `bim_bridge.exe`). It ingests sets of engineering
drawing PDFs (mostly Icelandic structural, civil and building-services sets), extracts native text and geometry
deterministically (OCR/VLM only as optional evidence), builds a cross-drawing relationship graph, runs deterministic
discrepancy rules, and gives a human reviewer a worklist, evidence overlays, review decisions and two PDF reports. Every result
must be evidence-backed; nothing is a conclusion without human review. Optional external AI (DeepSeek provider) needs explicit,
content-bound consent; the local engine works fully offline. UI language Icelandic. The real product identity is
`Teikningayfirferð` (no BETA/PILOT/RC/Qualification branding in anything delivered).

Owner's overarching goal: a **"jack of all trades"** reviewer that works on most drawing disciplines and offices, not only the
sets it was developed on.

## 2. Exact condition right now (VERIFY with `git status`, `git log --oneline -8`)

* Repo `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` (spelling `sniða`; never the stale `sníða` sibling). Branch
  `review/stage3-source-freeze-2026-10-23`, clean tree, in sync with the private origin
  `https://github.com/GunniEinars/Teikningayfirfer-.git` (private; unauthenticated 401). Main branch `master`. Environment: Windows 11,
  PowerShell + Git Bash; Python for the engine; Node for the UI; Rust via `C:\msys64\mingw64\bin` on PATH for `cargo test`.
* **Installed production release: 0.9.7** (unsigned, release channel, installed 2026-11-12 on the owner's working computer; 16 projects /
  18 databases). It is the owner's live application: never uninstall, replace, migrate or edit it or
  `%LOCALAPPDATA%\Teikningayfirferd`. It was built from source commit `943586d`. Installer
  `dist/phase6c/release/Teikningayfirferd-Setup-0.9.7-x64.exe`, SHA-256 `0BC6314CB92617AE757F38C5DD39AF1DB7833B884EFF9B36CA0CD5ACCC351527`;
  verified USB copy `D:\Teikningayfirferð\`. Details in `AGENTS.md` and `OWNER_INSTALL_097_ACCEPTANCE.md`.
* **The source is 34+ commits ahead of 0.9.7 and none of it is released**: Phase 3A/3C review carry-over (previous-decision
  banner, badge, filter; bulk confirm not implemented and not authorised), R-J7 chain-member contradiction (advisory inquiry), EV-9A/9A-F
  rule-layer precision (R-D1/R-E2/R-I1/R-D2), EV-11A (date-stamp/series references, R-D1 foreign-typo gate, `identity_low` coverage honesty in Results, both
  PDFs and the assistant), plus the EV measurement track. Constants now: `INDEX_RULE_VERSION` 2.9.21, `RULE_SET_VERSION` 3.18.0, `COVERAGE_VERSION`
  1.29.0, `CONTRACT_VERSION` 1.66.0, PDF 1.5.39, assistant 1.3.20. Schema v18 unchanged. A release of these needs a new immutable version
  built from clean source on the release channel with full acceptance (`RELEASING.md`, `BUILD.md`); the owner must separately approve
  production release and installation.
* Quality gates (named baselines): Python isolated runner 298 files / 3,651 passed / 27 skipped / **18 failed** (13 OCR-worker, 3 raster-stack, 2 Verkís: pre-existing,
  deterministic, never weakened); desktop typecheck, layout 147/147, analysis, analysis-copy, assistant-context; Rust 191 unit + 3 integration; four packaging
  PowerShell guards. Commands are in `AGENTS.md` ("Build and test expectations"). Treat any new failure as yours.
* Honest gaps recorded in `README.md`/`AGENTS.md`: installed-app GUI acceptance of recent builds is NOT VERIFIED/BLOCKED (no genuinely isolated disposable Windows environment);
  packaging determinism NOT PROVEN (two Tauri/NSIS build failures after a successful compile whose exact error was not retained); the installer is unsigned (signing/vendor decision
  outstanding); no technician has used the app yet (pilot gates G5/PILOT-6H unmet); native Save As and several GUI paths verified only in the source app; Stage 3 real-OCR case is a long bounded workload.

## 3. What the evidence says about product value (read `docs/TEIKNINGAYFIRFERD_ENGINEERING_VALUE_PLAN.md`, Icelandic, and the reports in `docs/deepseek/reports/`)

* The app is today a reliable **document-quality tool** (missing/defective references, duplicate submissions, project-number mismatches, drawing-list issues) plus a few in-sheet
  calculation checks (R-J1 dimension chains, R-I1, R-J2, R-J7). It has **not** been proven to find real engineering contradictions across drawings: real sets gave very few comparisons
  and all equal. "0 different" can mean clean drawings or a blind machine; value is judged by three numbers: planted-error **recall**, **blindness** (share not findable in principle), and **noise** per 100 sheets.
  Measured so far (planted errors, EV-5A): 44 of 66 recalled, gaps in the majority gate (C2), C7, C8; EV-6A: only about 2.6 % of dimensions reach a checkable chain.
* The evidence track EV-0A..EV-11A (inventory, mutation oracle, chain contradiction, blind intakes with sealed families, adjudication of real findings) is complete up to the identity work below.
  Evidence discipline you must keep: sealed/blind families are opened once; labels are made before looking at tool output; thresholds are fixed from baseline-only feasibility before scoring;
  counts only for private material (see `docs/deepseek/corpus/INTAKE2_SOURCES.md` and the memory index).

## 4. The one piece of work in flight: sheet-identity correctness (title-block reader)

Defect: the engine reads a wrong **sheet number** on about 20 % of drawing pages in labelled data (a job number or other per-file constant repeated on every page), which feeds false
duplicate-sheet and convention findings; titles are silent on most pages, project number on about half. Truth data (private, never commit): `C:\Users\goe\Build\drawing-corpus\truth\`
(`ev9b\`, `ev11x\`, `all_pages.tsv`, `baseline_all.tsv`, `score_all.py`, `dev_export\`, `sealed\`).

Facts: an inert shadow reader exists (`bim_review_engine/bim_engine/titleblock_shadow.py`, `TITLEBLOCK_SHADOW_VERSION` 1.2.1; DEV tool `tools/titleblock_shadow.py`; 61 tests; imported by no production path).
Its composed mode passed all dev conditions but **failed the one-shot holdout** (46 pages, spent: number 32 correct vs 33 needed with one silent->wrong; title 17 / 3 wrong vs 20 / <=2; project 22/0 and
revision passed). Surviving, real but small effects: rejecting the engine's own per-file-constant and project-role sheet numbers (dev 17 wrong->silent, holdout 3 of 4, no correct number lost) and recovering
project numbers (+21 dev, +7 holdout, zero wrong). The narrowed **guard reader** (`--mode guard`: engine value unless rejected; title/revision untouched; project recovery) is dev-regression-clean (guard output sha256 starts `9f9748acd196`)
but has never seen unseen data. Known pre-freeze flaw (found, not yet fixed): the project-role rule rejects any numeric number whose digits *contain* the project digits and `digit_overlap` rejects numbers containing a constant, which could silence
a legitimate `job-sequence` sheet number; dev cannot detect that. Fix intended: project-role exact shapes only (digits equal the project digits, or first token equals them and the rest are single digits), `digit_overlap` off by default.
`docs/deepseek/phases/EV-9C-G-G_guard_narrowing.md` is that fix written as a spec (queue row READY): use it as a spec if you agree, ignore the queue mechanics.

Sealed test material: a 66-page sample of the sealed families is **drawn but unopened** (`truth\sealed\sealed_pages.tsv`, sha256 `2a4195fb29aa09fdd45949f7533839237c2ce76ed32a595ac41c4e8f72d6a0e5`; the engine's baseline values for it are in
`truth\sealed\baseline_sealed.tsv`, **do not open before labelling**). The pre-registration order is in `INTAKE2_SOURCES.md` ("Sealed sample and pre-registration order"). The sealed families are the only unseen data left; spending them is a one-time act,
so commit the thresholds (as formulas of baseline counts, scored per file, because the constant guard is all-or-nothing per file) before opening a single page; an optional pooled go/no-go (do any sealed files trigger the guard at all?) tells you whether the
test can show value. Owner-supplied unseen drawings (e.g. electrical, folder `drawing-corpus\intake-2-owner\`, does not exist yet) would add independent evidence.

Production wiring is not done: `drawing_identity.build_identity` works per page, a file-level guard needs an index post-pass (INDEX_RULE_VERSION bump + re-queue) or a derive-on-read layer; consumers of the sheet identity include `index_store.py`, `indexing.py`, `detection.py`,
`cross_drawing.py`, `drawing_set_review.py`, `analysis_coverage.py`, `findings.py`, `adaptive_analysis.py` and the R-D1/R-E2 reference rules. Acceptance for production should be a **findings census** (false duplicate-sheet/convention findings removed, true ones kept) and honest
`identity_low` coverage where numbers go silent, not field counts alone.

## 5. What "finished properly" means (your definition of done; refine it, then drive to it)

Decide the order yourself; this is the inventory the reviewer thinks is needed:

1. **Identity layer correct and measured on unseen data** (section 4), wired into the product behind the normal rule/index lifecycle, with documentation and a findings census.
2. **Value truth**: re-measure recall / blindness / noise after the identity fix; fix the largest recoverable recall gaps that rest on printed identity (value plan pillars P1 package integrity incl. drawing-list <-> sheets, P2 tables/properties,
   P4 revision control if prior revisions exist); keep assumption-driven geometry rules out. Remaining open items: R-H1 precision, R-J7 cost, R-I1 A501 adjudication, EV-9D (page role for text documents), EV-9E (project/discipline scoping of R-E1/R-H1), bulk confirm 3C-3 (parked, not authorised).
3. **Generality**: the "jack of all trades" claim is only as good as unseen disciplines/offices; use unseen sets (owner-supplied or newly sourced under the existing authorisation in `intake2-plan-and-authorisation` memory) and report discipline coverage plainly; sealed electrical is only about 11 pages.
4. **Test baseline cleanliness**: either fix or formally retire the 18 baseline failures (OCR worker, raster stack, Verkís identity refusals) without weakening tests; make the gate fully green or explicitly documented.
5. **Release engineering**: reproducible, signed-or-explicitly-unsigned installer on the release channel from clean source, with a new immutable version above 0.9.7, root-caused packaging determinism, `RELEASING.md` followed, source SHA -> annotated tag -> installer SHA-256 traceability. Build only on explicit owner authorisation.
6. **Installed-GUI acceptance** in a genuinely isolated Windows environment (needs the owner), then a **technician pilot** (owner-gated), then owner approval of production release/installation.
7. **Documentation as a gate**: `README.md`, `ARCHITECTURE.md`, `BUILD.md`, `RELEASING.md`, `TESTING.md`, `CHANGELOG.md`, `AGENTS.md` must match the code after every change; preserve historical evidence, add successor notes.

## 6. Decisions that are the owner's (ask; otherwise decide yourself)

Approve a production release build and installation; provide or approve an isolated Windows test environment; code-signing/vendor choice; unseen drawings (especially electrical) and permission to source more; the technician pilot; D1 (should weak cross-drawing
relations ever appear as questions); any cloud transmission of content (never without explicit, content-bound consent); anything that touches installed production data. Everything else (architecture, order, implementation, commits, pushes to the private origin) is yours.

## 7. Non-negotiable rules (full text in `AGENTS.md`; read it first)

Never modify installed data or `%LOCALAPPDATA%\Teikningayfirferd`; preserve `DEMO21` projects; additive migrations only; no new parallel pipelines or autonomous agents; behavioural skill change needs a new `skill_version`; no unauthorised cloud calls; never commit secrets or raw
client PDFs/databases/installers (derived counts, identifiers and screenshots may go to the private origin per the 2026-11-13 owner decision); never force-push, never blind `git add -A`; stage only intended files; browser/UI automation only in dedicated isolated sessions; separate proven /
implemented / verified / not verified in every report; a qualification build is never a release; do not promote a candidate by renaming it. Substantial changes need independent adversarial review (use a fresh subagent/advisor), then corrections, then a qualified commit and push.

## 8. Start here

1. `git status`, `git log --oneline -8`; read `AGENTS.md`, the memory index
   (`C:\Users\goe\.claude\projects\C--Users-goe-Build-Formatting-Yfirfer--teikninga-n-mera-sni-a\memory\MEMORY.md`), this file, the last ~40 lines of `docs/deepseek/QUEUE.md`, `docs/TEIKNINGAYFIRFERD_ENGINEERING_VALUE_PLAN.md`.
2. Run the gates once to confirm the baseline (section 2) before changing anything.
3. Write yourself a short end-to-end plan from section 5, ordered by value and risk, decide, and execute. Report to the owner in plain, short language with what is proven, what is not, and what you need from him.
