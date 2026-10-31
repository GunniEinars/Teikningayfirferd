# WP8 - OFFLINE FULL REVIEW ACTIVATION AND RELEASE ACCEPTANCE

Date: 2026-10-31
Status: implemented in source; unreleased; not pushed; not independently reviewed.
Scope: the bounded local Full Review activation and installed qualification
acceptance only. No new analysis engine, comparator, provider, OCR model,
scheduler, schema or installed-data change.

Primary evidence: `snapshots/wp8/`.

---

## 1. Source and release baseline

- The authoritative repository was used. The working tree was clean before WP8.
- The base source was `40b0e35fffa0fa33f6ed9f35ae22b01c284d1300`, with the
  earlier local checkpoint `735cf53` preserved.
- No reset, force-push, history rewrite or deletion of historical evidence was
  performed.
- The qualification candidate is a separate `installed-dev` build installed to a
  disposable root. The existing 0.8.3 installation and
  `%LOCALAPPDATA%\Teikningayfirferd` production data were not modified.
- The candidate was built from the dirty working tree on the base commit
  (manifest `source_dirty=true`); the bounded WP8 change is committed locally
  as `894e5a0b20850df679fb81e58ce1b50a5bc483dc`, and a second clean candidate was
  built from that exact commit (`source_dirty=false`). The clean frozen engine
  reproduced the reference regression figures (sections 11 and 12). The
  acceptance UI run used the dirty-built candidate; the clean build is the
  traceable candidate for any later distribution decision. Manifest and hash
  details are in `snapshots/wp8/source-baseline.json`.

The acceptance candidate used:

- channel `qualification`, mode `installed`, id `wp8-2026-10-31`;
- application version `0.5.3` and DEV installation identity;
- 128 engine files;
- `bim_bridge.exe` SHA-256 `39ADDE67...CACDC1`;
- engine tree SHA-256 `b3b5e761...322aeb6`;
- installer SHA-256 `8F715BC9...766ACDA`.

The clean candidate (`wp8-2026-10-31-clean`, commit `894e5a0`) used:

- `bim_bridge.exe` SHA-256 `9973F9A6...C9F897`;
- engine tree SHA-256 `8ce8cafa...4279e8`;
- installer SHA-256 `3B2540DD...612512`.

## 2. Exact cause of `v2Available=false`

Classification **G**: a different, reproduced cause.

The local V2 runtime gate recognized only:

- the compiled `installed` distribution, or
- the portable/development `BIM_V2_DEV=1` opt-in.

The isolated `installed-dev` qualification distribution is neither. Its Rust
process reported no V2 runtime, the frontend therefore selected the legacy
V1 path, and the post-create Full Review start/resume controls required the
legacy cloud consent/API key.

Exact sites:

- `desktop/src-tauri/src/commands.rs`: `v2_runtime_available()` was
  `is_installed() || v2_dev_enabled()`.
- `desktop/src-tauri/src/bridge.rs`: `BIM_V2_PRODUCTION=1` was set only for
  `installed`; the qualification child received neither production nor DEV.
- `bim_review_engine/bim_engine/v2_dev_runtime.py`: `runtime_enabled()` had no
  qualification arm.
- `desktop/src/views/verkefni.ts`: `v2Mode`/`heildReady` fell back to the cloud
  consent gate when `v2Available` was false.

This was not a missing V2 engine, a missing frozen bridge command, or a missing
local execution component.

## 3. Existing local components reused

No new pipeline was created. The correction reuses:

- native PDF extraction and rotation-aware geometry;
- the existing local pinned OCR runtime and approved model bundle;
- drawing identity extraction and title-block evidence;
- dimension/subject association and the existing V1 native comparison;
- the existing V2 deterministic engineering layer and durable ledger;
- existing run, page, evidence, comparison, finding and human-review
  persistence;
- existing coverage, source-freshness and PDF report contracts;
- the existing grounded Icelandic review assistant.

## 4. Minimal correction

Implemented only the distribution/authorization gap:

1. `v2_runtime_available()` now recognizes the isolated `installed-dev`
   distribution. `v2_dev_available()` excludes it from the DEV panel even if a
   parent environment sets `BIM_V2_DEV`.
2. The Rust bridge sets `BIM_V2_QUALIFICATION=1` and the exact shell-resolved
   `BIM_V2_QUALIFICATION_ROOT` on its own engine child. It strips the production,
   DEV, fixture, experimental OCR and VLM-related ambient flags.
3. The engine adds a qualification runtime with
   `authorize_qualification_data_dir`:
   - only the literal `BIM_V2_QUALIFICATION=1` enables it;
   - the shell must supply an absolute authorized root;
   - the data directory must lie inside that root;
   - the canonical release root and the portable/DEV root are refused;
   - a live consent is refused, so the qualification path is local/offline only.
4. The desktop job refuses a qualification project whose engine data directory is
   outside the candidate's resolved engine root before starting the job.
5. A live V2 authorization request is refused in the qualification distribution.

The installed release production-root confinement and the portable DEV opt-in
are unchanged. The frontend cannot set any runtime flag.

Files changed:

- `bim_review_engine/bim_engine/v2_dev_runtime.py`
- `bim_review_engine/tests/test_v2_production_runtime.py`
- `desktop/bridge/bim_bridge.py`
- `desktop/src-tauri/src/bridge.rs`
- `desktop/src-tauri/src/commands.rs`
- `desktop/src-tauri/src/v2_consent.rs`
- constructor-only test updates in `job_object.rs`, `jobs.rs`, `orphans.rs`
- documentation and this record.

## 5. Installed Full Review result

A new project was created through the actual Tauri/WebView2 UI with 44 PDF
drawings, no API key, no cloud consent and no network requirement. The local
Full Review started and completed with truthful limits:

- 44/44 pages assessed;
- 44 identities resolved, 0 ambiguous, 0 unresolved;
- 2,983 native engineering annotations;
- 4 pages required local OCR and 4 completed with usable text;
- 108 linked drawing pairs, 4 evaluated, 104 not eligible;
- 13 comparisons recorded, all equal, 0 different;
- 0 cross-view and 0 cross-revision comparisons admitted (no suitable evidence);
- 1 deterministic phase3 drawing-set consistency inquiry;
- 43 open conditional items disclosed as a real local binding limitation;
- 0 VLM-admitted comparisons;
- UI status `Lokid med takmorkunum` (`completed_with_limits`), V1 `Lokid`,
  V2 `insufficient` with 43 open mandatory questions;
- 0 provider requests and 0 provider-response rows.

The UI explicitly stated that local analysis completed without optional AI and
that no requests were sent to an external service.

The run is not presented as full engineering coverage. The 43 open conditional
items are disclosed in Results and in the saved report.

## 6. Zero-cloud evidence

- All completed runs: 0 provider requests, 0 provider responses.
- The installed `visual_model_responses` table has 0 rows.
- The UI API block reported no configured key.
- No Ollama, local VLM or external provider was started.
- The qualification runtime refuses a live consent by construction.
- The review assistant is computed from persisted records and made no network
  call.
- The saved PDF states "local analysis (no AI transmission)".

This is stronger than a zero counter after a no-op: the run actually performed
extraction, indexing, OCR, V1 comparison, V2 deterministic work and persisted
results.

## 7. Stop, restart and resume

### UI Stop during extraction

- Stop during actual processing ended the job and left no `bim_bridge.exe`
  process.
- The UI recorded `Stodvad` / "the analysis was stopped; it can be continued".
- Already persisted work remained readable.
- The UI did not declare completion.
- The core run row remained `running` immediately after the kill; this is a
  recovery gap, not a false success.

### Restart

- After an application restart the project and run were discovered.
- The UI warned that the analysis was incomplete and that results did not cover
  every drawing.
- The historical V1-recorded run could not be resumed as V2 by design.
- A new full review reused the same run, completed the remaining work and
  produced the same 13 comparisons / 1 finding without duplicates.

### Durable V2 stop and UI resume

A durable stop was issued through the same engine control the UI Stop calls at a
moment when the V2 ledger existed (88 pending tasks). The durable status became
`stopped`, `resumable=true`. The installed UI then resumed it with "Halda
greiningu afram":

- stopped cleared;
- 88/88 tasks completed;
- final V2 status `insufficient` (completed local execution with 43 open
  conditional items);
- 13 comparisons and 1 finding, no duplicates;
- 0 provider requests.

**Limitation:** a UI Stop click during the short visual pass on this workload was
not captured. The durable stop was issued through the same engine control while
the shell job was still active. True UI-stop-during-visual remains
**NOT VERIFIED**.

## 8. Native, image-only and mixed corpora

- Native 44-sheet reference: as in section 5.
- Image-only synthetic corpus: completed with 0 comparisons and explicit "no
  comparable subject found from the available data; this is not a processing
  error". OCR-only evidence remained comparison-ineligible.
- Mixed native/image corpus: completed with 0 comparisons, two deterministic
  drawing-set consistency inquiries, and the same explicit limitation.

A separate full-page raster corpus was extremely slow in local OCR and was
stopped through the UI after more than 20 minutes without a crash. The correct
result there is a limitation, not an invented comparison. This is a performance
risk for large raster-only collections; see section 14.

## 9. Review and reports

- Comparison evidence is visible, including both sides, values, units, page
  coordinates and the advisory authority.
- Finding navigation and the review workspace are reachable.
- A reviewer decision was saved (rejected with a note) and persisted in the run.
- The grounded assistant answered from persisted counts: 13 comparisons, 13
  equal, 0 different.
- Coverage explanations and the 43 open conditional items are visible.
- A PDF report was generated and saved through the native Windows Save As
  dialog. It is 6 pages / 280,087 bytes, SHA-256
  `9F335705...9C3251F`, and states local analysis, 44/44 read coverage, 43 open
  conditional items and partial engineering coverage.

**Test-hygiene incident (disclosed):** the first native Save As automation
attempt accepted the operating system's previously used default folder outside
the isolated test root, and wrote the generated test report there. The generated
file was detected and deleted immediately; no source drawing, project database
or production data was changed. The report was regenerated into the isolated
temp report root and verified. See `snapshots/wp8/incidents.json`.

## 10. Crash containment and recovery

- Nine full-review attempts across nine disposable projects completed or were
  stopped without an observed `0xc0000005` (seven completed with limits, two
  paused/stopped, plus one durable V2 stop/resume cycle).
- No engine orphan remained after a UI stop.
- Partial work survived a killed job.
- A restart did not present the killed work as complete.
- The WP7-R Job Object / R1-B containment is unchanged.

This is workload evidence, not a root-cause fix. The unresolved long-lived
CPython access violation remains a release risk. The acceptance does not prove
that a long production worker cannot hit it; it shows that the tested jobs did
not and that no orphan remained after stop.

## 11. Frozen and installer compatibility

- The installed candidate's `bim_bridge.exe` and engine tree match the build
  manifest.
- A clean candidate was rebuilt from commit `894e5a0` with
  `source_dirty=false` and installed to a separate disposable root; its frozen
  engine reproduced 44/44 identities, 2,983 annotations, 13 equal comparisons,
  0 different, 1 finding and 43 open conditional items in 22.1 s of V2 work.
  A clean installed-UI smoke run (image-only tiny project) also completed with
  limits, 0 comparisons and the explicit no-comparable-subject message.
- The frozen engine exposes the local V2 path and the 17 assistant intents.
- The qualified OCR payload is present and performed real local OCR; the UI
  reported OCR available without a network.
- No `.gguf`/`.safetensors` VLM weights or Qwen/VLM assets are present.
- Legacy cloud code was not invoked: 0 provider requests/responses.
- The existing 0.8.3 installation files were not modified (last write times are
  before this acceptance); production user data was not modified.
- The qualification installer uses the DEV identity, separate data root, engine
  upgrade hook and `allowDowngrades=false`.
- No downgrade of the installed 0.8.3 application was published.
- No distribution, push or installation over the existing application was
  performed.

## 12. Engineering regression

Current run figures (source engine, dirty acceptance candidate and clean frozen
candidate agree):

- 44/44 identities;
- 2,983 native annotation rows;
- 13 equal comparisons;
- 0 differing comparisons;
- 1 deterministic finding;
- 0 VLM-admitted comparisons;
- 0 provider requests.

The current read-side subject-anchor projection reports 25 pair candidates
considered, 13 admitted and 12 suppressed, with 6 subject pages covered and 108
related page pairs. The historical WP5 figure of 55 subject associations came
from a different metric; this report does not claim to reproduce it and does not
manufacture comparisons to match it.

No verified differing-comparison fixture was present in this isolated
collection. The 0-different result is observed, not proof that differing
comparisons cannot occur; the existing deterministic comparison tests remain the
positive coverage for differing/refusal semantics.

## 13. Tests run

- Focused Python (V2 runtime, bridge, desktop integration, offline Core 2,
  worker pilot, frozen OCR/installer): 88 passed, 22 skipped.
- Broader V2/bridge/contract/Core 3B subset: 81 passed.
- Rust: 169 unit + 3 integration passed; 1 ignored.
- Desktop typecheck and layout/analysis/analysis-copy contracts: passed.
- Packaging: installer hooks, release publication, qualification channel and
  toolchain provenance: passed.
- Qualification build: passed (both the acceptance candidate and the clean
  commit candidate).
- Clean frozen-engine 44-sheet proof: 44/44 identities, 2,983 annotations,
  13 equal / 0 different comparisons, 1 finding, 43 open conditional items,
  22.1 s V2 work.

Not run:

- a single-process full Python suite (the known long-lived CPython crash risk is
  unchanged; the prior WP7-R isolated coverage remains the relevant evidence);
- an upgrade over the existing 0.8.3 installation;
- a UI Stop click captured during the visual pass.

## 14. Remaining limitations and release risks

1. **True UI stop during the visual pass is not verified.** The durable stop and
   UI resume were verified through the same engine control, but the visual pass
   was too short to capture the UI Stop button on this workload.
2. **Interrupted pre-V2/V1 core status.** A killed extraction/index run can leave
   the core run row `running`; the UI correctly warns and a new full review
   completes it, but there is no automatic clean `interrupted` projection for
   that pre-V2 state. This is a recovery/UX gap, not a false completion.
3. **Large raster-only OCR performance.** A full-page raster corpus took more
   than 20 minutes for 4 pages and was stopped. Small image-only and mixed pages
   completed quickly and correctly with limitations. Technicians with large
   raster-only sets need an explicit performance expectation.
4. **The native CPython access violation is not fixed.** WP7-R containment is
   unchanged; this acceptance did not reproduce a crash.
5. **The historical 55 subject-association figure is not directly comparable**
   with the current read-side metric.
6. **The acceptance UI matrix was run on the dirty-built candidate** on the base
   commit. The bounded change is now committed as `894e5a0`; a clean candidate
   was rebuilt from that commit, installed separately and smoke-tested through
   the installed UI (an image-only project completed with limits and no
   comparisons). The clean frozen engine also reproduced the full 44-sheet
   reference figures. The complete stop/resume/native matrix was not repeated on
   the clean candidate.
7. **PDF text extraction encoding.** The saved report rendered and opened
   correctly, but console-based text extraction of Icelandic glyphs produced
   replacement characters in the test harness. This was not investigated as a
   PDF font/ToUnicode defect; visual/manual PDF inspection remains the
   acceptance check.

## 15. Recommendation

The offline Full Review path is now working in the isolated installed
qualification candidate: it starts, performs real local extraction/OCR/V1/V2
engineering work, persists truthful results, needs no cloud consent or API key,
and survives a restart and a durable V2 stop/resume cycle without duplicate
results.

Before controlled technician deployment:

1. Repeat the complete installed stop/resume/native matrix on the clean
   `894e5a0` candidate; its engine reference proof and a clean installed UI smoke
   already pass.
2. Close the UI-stop-during-visual verification gap (or document the supported
   stop window explicitly).
3. Decide whether the pre-V2 `running` row after a kill should be reconciled to
   `interrupted` automatically, rather than requiring a new full review.
4. Set a performance bound or user-facing expectation for large raster-only OCR.
5. Run the independent adversarial review required by `AGENTS.md`; this record is
   a builder's acceptance, not independent certification.

---

## FINAL VERDICT

**B - OFFLINE REVIEW PATH CORRECTED; SPECIFIC INSTALLED OR STABILITY GAPS
REMAIN**

The offline path is verified. The remaining gaps are specific lifecycle and
performance items, plus the unchanged native-CPython stability risk; they are not
a reason to claim the offline review is still blocked, and they are not a reason
to claim full release certification.
