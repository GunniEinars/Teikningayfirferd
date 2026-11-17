# SECURITY

Security and privacy assumptions, consent, credentials and transmission
boundaries. This describes the implemented behaviour.

## 0. Status in the installed 0.10.1 (2026-11-17)

- The local review (PDF reading, geometry, OCR, rules, both PDFs, the offline assistant) needs **no API key and
  sends nothing off the computer**; the sidebar footer and Settings show which local services are available.
- A bridge process that carries no credential explicitly **removes** the key variable from its environment, so an
  ambient key is never inherited by a credential-free run (`desktop/src-tauri/src/bridge.rs`); consent remains
  separate and content-bound (section 1). The optional AI path, a saved key and a real provider call were **not**
  exercised in the 0.10.1 acceptance, and the local vision model is not packaged.
- The installer is **unsigned**; Windows shows a warning on install. The installer was scanned with Microsoft
  Defender (custom scan, 2026-11-17): 0 detections. Signing and vendor determination remain open.
- The release exe confines full reviews to the canonical production data root (`paths::v2_allowed_root`), by design.
- Test builds and acceptance runs must never use the real data root or the owner's live projects; use a disposable
  copy with its registry repointed (`OPERATIONS.md` 1a).

## 1. Content-bound cloud consent

Cloud (DeepSeek) transmission requires **explicit, content-bound consent**:

- The user authorizes a specific **source folder** and **processing scope**.
- The grant is bound to a **fingerprint of the folder's current contents**: the
  canonical authorized project root, the **SHA-256 content hash of each selected
  PDF**, and related scope metadata.
- Because content is hashed, consent **cannot silently survive a content change**:
  if the drawings change after consent, the fingerprint no longer matches and
  transmission is refused.
- A saved API key is **not** authorization. Consent is separate and explicit.
- Authorization is consumed/checked at the boundary (grant → pre-transmission
  check → consume); it is never assumed.
- The system **fails closed**: if consent cannot be verified for the exact
  current content, no transmission occurs.

**Rule for all future work:** verify the exact current content fingerprint before
transmission. Historical authorization is **not** consent for changed files.

## 2. Source fingerprints

- Folder authorization uses SHA-256 over each selected PDF's bytes.
- The engine also fingerprints source files and request inputs for dedupe and
  audit (`visual_model_responses.request_fingerprint`, observation fingerprints).
- Fingerprints are integrity identifiers, not reversible content.

## 3. Cloud transmission boundaries

- Only an **authorized** run transmits content, and only rendered crops/text the
  task requires.
- The provider is DeepSeek via HTTPS; requests carry the user's key.
- Raw responses are stored locally for audit (`visual_model_responses`,
  `raw_response_store.py`); this is local persistence, not further transmission.
- **V2 pilot diagnostic capture** (`v2_diagnostic_capture.py`) is a separate,
  **default-off** diagnostic side channel. It is enabled only by
  `BIM_V2_LIVE_PILOT_DIAGNOSTIC_DIR` pointing **inside an authorized synthetic
  root** (fail-closed otherwise), writes one JSON document in that pilot
  directory, stores only redacted text and image **hashes** (via
  `raw_response_store.build_record` + `redaction.redact_text`), never a credential
  or `Authorization` header, and never touches the durable ledger, canonical
  evidence or `visual_observations`. Diagnostic artifacts must not be published to
  GitHub.
- **V2 localized live regime** is default-off and authorization-bound. The
  sanctioned live entry point enables overview->localized crops only when the
  content-bound authorization declares `BIM_V2_LIVE_PILOT_LOCALIZED=1`, and
  `run_v2_dev_analysis` fails closed if a caller requests localized escalation
  the authorization did not declare. A whole-page render is never accepted as
  localized proof and a reading outside the requested crop is refused.
- No telemetry or analytics is sent anywhere.
- **Live V2 engineering analysis** (Phase 15) is a separate, explicit,
  content-bound regime. The operator grants a consent
  (`desktop/src-tauri/src/v2_consent.rs` → `bim_engine/v2_live_consent.py`,
  `BIM_V2_LIVE_CONSENT`) that declares the provider/model, the approved scope
  (whole-page `overview`, bounded `localized_crops`, and the intrinsic
  `crop_expansion` within the approved pages) and the exact **source-file SHA-256
  set**. The engine re-verifies the binding at the provider boundary before any
  render or transmission; a changed source invalidates the consent. A saved API
  key is **not** authorization. `max_requests=None` is the default (no arbitrary
  project spending cap); the finite per-content attempt budget, deduplication,
  reuse and cancellation safeguards are unaffected. The original PDFs and the
  project database remain local; the transmitted material is a rendered whole-page
  overview and/or bounded localized crops of the approved pages, plus the region
  prompt and the output schema. Consent never carries a secret or a drawing
  payload, and the consent document travels in the child *environment*, not argv.
- **V2 pause/resume (Stage 4C-1/4C-1R/4C-1R2) does not weaken consent or budget.**
  A pause neither revokes nor extends the recorded consent, and it starts no new
  request. The final dispatch gate re-checks the durable pause inside the intent
  transaction and immediately before the send; a never-sent reservation is released
  as `not_dispatched`. A durably stopped or terminally finished run refuses a new
  attempt at the same gate. A resume re-validates the durable run, lifecycle version
  and exact source snapshot before any render/transmission; changed source bytes are
  refused. A timeout, an ambiguous connection failure or an exception after the
  dispatch intent is `uncertain` (the request may have been transmitted): it is
  never replayed automatically and is never counted as completed. Only an explicit,
  request-scoped operator `release-uncertain` decision (exact fingerprint +
  non-empty reason) makes it retryable; the transition and its audit event are
  atomic, and the retry still passes the live-authorization/request-ceiling checks.
  Request accounting derives cumulative categories from the append-only attempt
  history: earlier failed/uncertain attempts are not erased by a later success, and
  release does not convert tentative cost into confirmed spend. A definitively
  unsent local refusal (no confirmed transport) is recorded diagnostically but
  consumes no external request, cost, request-ceiling or per-content retry
  allowance. Cumulative cost is reported separately from the current invocation,
  and an uncertain attempt is never labelled confirmed spend. A legacy/incomplete
  history is reported as `history_limited`/`unclassified_attempts`, never
  fabricated into a known-billed category. A synthetic
  `reclassified_legacy_unknown` marker is not proof that the older attempts were
  recorded: the durable attempt counter is reconciled, so a no-dispatch
  reclassification cannot reduce the conservative external-attempt total, the
  per-content retry allowance or the request ceiling, and it never turns an unknown
  legacy attempt into measured spend. Proven `not_dispatched` events stay
  non-external even when an ambiguous legacy counter exists.
- **Live V2 real-project trial data-root binding** (Phase 16). A live V2 consent
  also binds the exact **engine data directory** it may operate in (the project's
  own data root). This is the one narrow relaxation that lets the normal *DEV*
  application data root work without a disposable app-root override: the engine's
  data-directory authorization
  (`v2_dev_runtime.authorize_live_data_dir`) admits a non-synthetic root **only**
  when the run carries a valid, content-bound live authorization that names it.
  The offline/mock/offline-fixture path passes no authorization and therefore
  stays **synthetic-only**. The authorization never admits the installed release
  (`%LOCALAPPDATA%\Teikningayfirferd`) or portable (`.teikningayfirferd`)
  production roots — a bound root that is, or would contain, either is refused —
  and the shell additionally refuses a project whose data lives in a *foreign*
  distribution root. A record that predates this binding is treated as not
  granted and requires a fresh one-time consent.
- **Local annotation-review artifacts.** `tools/build_annotation_reference_set.py`
  renders source crops and a standalone `review.html`; these contain drawing
  content. Write the output outside Git, never transmit it to a provider as part
  of this milestone, and never commit crops, labels or reference-set JSON that
  could contain client drawing content. The generator reads the PDFs and the
  local database read-only.

## 4. DeepSeek key management

- The API key is stored **per Windows user** as a **DPAPI** blob
  (`deepseek_api_key.dpapi`) encrypted with the user's logon credentials and an
  application entropy value (`credentials.rs`). Another Windows user cannot read
  it.
- The key can also be provided via environment for development; the GUI never
  writes it into the repository.
- **Never** commit a key. Never log the key.

## 5. Windows credential handling

- Credentials are held in memory only for the duration of a request.
- The credential file lives under the per-user credential directory, not the
  repository or the drawing data root.
- A value shorter than the minimum plausible key length is rejected as a
  placeholder.

## 6. Data isolation

- Each project has its own SQLite database under its own project id.
- Reconciliation/graph and findings are scoped by `run_id`; a reference can never
  resolve across runs, and findings can never link records from two runs.
- The release-installed, portable/source and DEV-qualification data roots are
  separate, so one cannot overwrite another's data.
- **Distribution isolation is fail-closed.** One binary is built as exactly one
  distribution (a compile-time constant, not a runtime environment variable):
  `portable` (`%USERPROFILE%\.teikningayfirferd`), `installed`
  (`%LOCALAPPDATA%\Teikningayfirferd`) or `installed-dev`
  (`%LOCALAPPDATA%\Teikningayfirferd-DEV`). No distribution registers, imports
  or mutates another's root in place (the sole cross-distribution access is the
  user-selected, copies-only `migrate_project`, which never modifies its
  source). A `BIM_APP_ROOT` or `BIM_ENGINE_DATA_ROOT` override that resolves into
  another distribution's root - including through a junction/symlink alias, a
  case difference or a trailing-dot spelling - is refused before it is created,
  and a legacy app-data directory that resolves into another distribution's root
  is never imported. The DEV build refuses to start unless its compiled-in
  distribution matches the application identifier it was packaged with; that
  guard runs before any WebView2/WebView or filesystem initialization. The DEV
  application also has its own executable/process identity
  (`TeikningayfirferdDEV.exe`), so the DEV installer/uninstaller's
  running-process check (which matches by executable name, not by the uninstall
  registry key) cannot detect, prompt to close or terminate the running
  release application - and the release installer cannot match the DEV one.
- **Incompatible stores are never rewritten.** A `projects.json`, `settings.json`,
  `folder_authorizations.json` or `pending-deletions.json` whose declared schema
  version is newer than this build understands is refused with an explicit
  diagnostic and left byte-for-byte unchanged, so an older application can never
  silently discard a newer application's fields.

## 7. Safe migrations

- Migrations are **additive and atomic** (single transaction; interrupted
  migrations roll back). They never drop, rewrite or reinterpret a historical
  row.
- Reads of historical data use a read-only connection and perform no DDL.
- Validate any migration on a **disposable copy**, never on the installed
  database or `DEMO21`.

## 8. Untrusted input

- Model output is untrusted: it is validated against a strict schema; malformed
  output is rejected and recorded, never silently accepted. A model cannot
  validate its own claim by restating it. An untrusted validation status can
  never be materialised as a finding.
- Drawing text/PDF content is untrusted data, not instructions.
- The engine rejects unsafe run ids for the control file and keeps control-file
  paths inside the data directory (no path traversal).
- **Review-assistant questions are untrusted.** The text selects only an explicit
  intent and optional drawing/mark/finding reference from identifiers already
  present in the selected run's contract. It is never interpolated into SQL,
  never used as a filesystem path, never used to select a run and never sent to a
  provider. Unsupported or ambiguous questions are refused or clarified. The
  command opens the database read-only and performs no write. The UI probes the
  engine capability once; an unsupported/frozen engine disables the form with an
  explicit message and never falls back to an external provider.

## 9. Security and privacy assumptions

- The host Windows account is trusted; DPAPI protects the key at rest from other
  accounts.
- The user is responsible for having the right to send the drawings to the cloud
  provider; the system only enforces that consent is explicit and content-bound.
- No claim is made that provider-side handling meets any particular standard;
  that is the provider's responsibility.

## 10. Destructive filesystem operations (Phase 10)

Permanent project deletion and orphan cleanup are the only operations that
recursively remove a directory. They are confined to a small, auditable Rust
module (`deletion.rs`) and never accept a filesystem path from the frontend.

- **The frontend names a registered project id (or an orphan directory name), not
  a path.** For a registered project the target must be a **direct child of the
  canonical engine data root** (its parent canonicalizes to the root), be
  **exclusively registered** to that project, and resolve, by canonical path,
  strictly inside the root. Ownership is the registration plus the confinement —
  not the directory name — so an imported directory directly under the root is
  deletable while an external directory fails closed. For an orphan there is no
  registration, so the name must additionally match and the engine must confirm
  the database. A junction, 8.3 short name, or path alias cannot redirect it.
- **Refused without exception:** an empty/relative path; a filesystem or drive
  root; the engine root itself; any parent or sibling directory; any path outside
  the engine root; a directory that a registered project shares with, contains, or
  is contained by; a directory that is, or contains, a reparse point
  (symlink/junction); and any directory whose resolved location overlaps **any**
  registered source drawing folder.
- **Ownership is verified, not inferred.** Registered deletion requires the id to
  be in `projects.json`. Orphan deletion requires the engine — over the same
  frozen bridge the app already uses — to confirm a readable project database; a
  directory name alone is never sufficient.
- **Lifecycle and concurrency.** An exclusive guard refuses to start an analysis
  while a remove/delete is in progress and refuses a remove/delete while an
  analysis is active or paused. For the orphan path the slow engine `runs` probe
  runs **before** the registry mutation lock (bounded by a timeout); the
  registration, ownership and confinement checks plus the filesystem removal then
  run **under** that lock, so a concurrent re-registration cannot make the app
  delete live data and a slow probe cannot block registry mutations.
- **Fail closed, honestly.** A locked or access-denied file aborts the operation
  with a bounded retry; the registration is kept and no success is reported. A
  partial cleanup is reported as a failure.
- **Crash tolerance.** The directory is removed before the registration, with a
  `pending-deletions.json` journal; startup reconciliation only completes an
  interrupted unregistration when the directory is already gone and never removes
  a directory.
- **Preserved always:** source PDFs and their folder; other projects and their
  data; the DeepSeek credential and settings; the global folder-authorization
  store; and reports the user exported outside the engine data directory. No
  forensic-erasure claim is made for externally copied data.

## 11. Evidence integrity (V2 foundation)

The Phase 1 V2 foundation adds an **evidence-integrity model** but no new
transmission surface, no new credential path and no new consent semantics. It is
off by default and performs no writes.

- **No model may set a verified fact.** The frozen "who may confirm what" matrix
  (`evidence_envelope.CONFIRMATION_MATRIX`) restricts a model of any kind to
  `ai_supported_candidate` / `uncertain_observation`; only deterministic code (or
  a specialist re-reading bound source spans) may set `verified_fact`, and only
  with a **replayable corroboration proof** (matched source text + span + source
  file hash) rather than a caller-supplied boolean. The orchestrator/synthesis
  producer may never raise an evidence level.
- **Revision-bound identity.** A claim's identity key includes the source file
  SHA-256, and its generation key binds provider/model/prompt/skill/schema
  versions. A changed source fingerprint (a new revision) or a changed generation
  **invalidates reuse**, so one revision's evidence can never be silently reused
  for another, and a prompt/skill/model change forces re-derivation.
- **No new transmission.** The layer imports no network stack, makes no provider
  call and reads no credential; the content-bound consent, re-hash-before-render
  and single-use-consume rules in §1–§5 are unchanged.

This is a hardening of the existing evidence discipline, not a replacement; no
existing guard (quarantine, fail-closed comparison, append-only review) is
weakened.

### 11.1 Stage 3 local OCR boundary (experimental, default OFF)

- Stage 3 OCR runs locally through RapidOCR/ONNX Runtime with the pinned local
  models. It imports no provider/network stack, requires no API key and makes no
  cloud request. A model cannot be downloaded at runtime.
- A frozen production sidecar fails closed unless it carries the explicit
  `QUALIFICATION_AUTHORIZED` marker. The bridge and Rust launcher remove ambient
  `BIM_OCR_*` variables for installed builds. The marker accepts exactly two
  explicit build switches: `-QualificationOcr` for the development qualification
  channel and `-ReleaseOcr` for the release-channel installed build. Neither
  switch is implied, and a marker produced by one authority is refused when the
  build verifies the other. The compiled approval record, not the switch string,
  is the model-payload trust anchor.
- A qualified frozen engine validates and loads the **same** bundled approved
  model directory. An explicit `--ocr-model-dir` is refused unless it is an
  absolute canonical path resolving to exactly that directory (no `..`,
  symlink, junction or alias); the loader re-verifies the manifest and all model
  identities/digests against the compiled approval record before constructing
  the backend. A self-consistent alternate manifest is never a substitute for
  the approved payload, and a refusal never falls back to a provider. Source
  development keeps the explicit override.
- OCR source bytes are resolved and SHA-256 verified through the registered
  project-file resolver **before any durable OCR run/region is created**. The
  verified bytes are then copied into a per-runtime immutable snapshot and the
  snapshot hash is checked again; rendering/inference read only that snapshot, so
  a concurrent in-place replacement cannot alter the bytes under inference. The
  original file stat is rechecked at the page boundary. A changed, missing or
  unregistered source is refused before inference; a mid-processing change
  invalidates the current generation's observations. OCR text is never
  attributed to a different source hash, and a changed source cannot leave
  pending evidence tied to the old generation.
- OCR coverage is pass-scoped (`analysis_run_passes`,
  `analysis_run_pass_completeness`, schema v17) and OCR regions carry a
  plan/model/render generation. A later pass cannot overwrite or inherit an
  earlier pass's coverage or identity; each pass stores the compact
  identity/provenance it interpreted. Superseded/failed regions remain
  auditable but are excluded from current evidence.
- Snapshot cleanup is app-owned and conservative. The runtime writes an
  ownership marker (kind, layout, random root id, pid, host, analysis run id)
  and removes only its own root on close. Startup reclamation is bounded and
  requires a valid marker, a path directly under
  `<data_dir>/ocr_source_snapshots/`, no symlink/junction/reparse point, and
  either a dead same-host owner or an age beyond the configured staleness
  threshold when the owner cannot be checked. Active PIDs, unowned paths and
  unrelated files are never deleted. The snapshot directory is created
  owner-only where the platform supports it (POSIX `0700`; Windows inherits the
  per-user profile ACL). A snapshot is a cache of already-authorized local
  bytes; it is not a new authorization boundary, and source SHA-256
  verification is never weakened.
- Observation retrieval requires an explicit region, generation or analysis-run
  scope. An unscoped page-only query is refused, and normal queries exclude
  failed/superseded regions; the audit path must pass `include_invalidated=True`
  deliberately. This prevents invalidated OCR bytes from entering identities,
  references, graph edges or findings.
- Identities carry provenance. Filename-only recognition is not treated as
  title-block confirmation, and non-drawing pages are explicitly
  `not_applicable` rather than silently unresolved. Rotation/skew candidate selection and deskew are local
  image transforms; they add no network or provider surface.
- OCR evidence is stored only in the local SQLite `ocr_*` tables and the existing
  identity/reference evidence contracts. It is not transmitted anywhere.
- Enabling the OCR flags cannot trigger a provider request. Any live DeepSeek
  call still requires the existing explicit, content-bound consent and
  fingerprint verification. Historical consent is not consent for changed files.
- OCR confidence is not a verified engineering fact; the deterministic verifier
  and the existing review boundary remain authoritative.
- Offline Core 1 admits OCR numeric observations into the existing dimension
  evidence layer only when the observation is OCR-only or an explicitly retained
  native/OCR conflict, is above the configured confidence floor, and is numeric.
  Agreement observations are not duplicated. The annotation evidence records the
  observation id, region, confidence, engine/model/render provenance, page/source
  hash and admission class. The wider OCR text-size band applies only to
  explicitly OCR-originated spans.
- Offline Core 1R adds a separate, stricter comparison boundary. Only an
  **OCR-only supported dimension number** may be tested by the existing
  tagged-dimension detector, and only when the native explicit element mark,
  closed footprint, separate leader, dual-axis extension ticks, native declared
  scale, native printed-mm declaration and native element-class note corroborate
  it. OCR text such as `S2`, `5000 mm`, class notes, identifiers and scales is
  preserved as evidence but is not a dimension-number candidate and cannot
  establish comparison context. That Level C chain may enter the existing
  deterministic V1 type-level comparison with a distinct
  `ocr_corroborated_tagged_dimension_chain` basis and an advisory
  `ocr_corroborated_candidate` authority. Each chain persists per-component
  provenance; an OCR-involved chain without an explicit native context record is
  quarantined, and V2 `include_ocr=False` excludes it. OCR confidence is not an
  admission signal; Level A/B values remain advisory and are never compared; a
  native/OCR conflict alternative is not promoted, so native text remains
  authoritative. The comparison is still a human-review candidate, never a
  confirmed defect. The OCR-assisted finding keeps its own producer/origin and is
  not projected as V2 or purely native evidence.
- Offline Core 2 forwards an explicit typed `offline_full_review`/`ocr` profile
  from the source desktop through Rust to the bridge. The engine still enforces
  the frozen-build marker: an installed/frozen build without it refuses OCR.
  OCR remains local pinned RapidOCR/ONNX Runtime; the profile selects no
  provider, imports no network stack, requires no API key and cannot infer cloud
  authorization from a key. The `ocr-status` command reports readiness without
  inference, migration or network access. An OCR-dependent page that fails or is
  limited is reported as such, never as fully analyzed. The installed 0.7.9
  shell is not wired for this profile; packaging/release remains a separate
  authorization.
- Stage 3 packaging is not part of the installed release; Stage 6 must verify
  bundled model integrity and offline clean-machine behaviour.


## 12. Reporting

If you find a security or correctness defect, fix it and add a regression test;
for a release, an independent adversarial review must cover the change before
ship.

## 13. Repository and source-control hygiene

The GitHub repository is **private**, but a private repository is **not**
authorization to upload employer/client-owned material. Source control follows
`GIT_WORKFLOW.md`:

- **Never commit or push** real client/company drawings or rendered page images,
  client-identifying project metadata, production analysis results, installed
  databases (`.db`/`.sqlite3`/`-wal`/`-shm`), credentials/secrets, generated
  installers/archives, build caches, or agent/session artifacts.
- Synthetic fixtures and non-sensitive benchmark/qualification JSON are allowed;
  `tests/_pdf_fixture.py` and the `SYNTH-*` acceptance assets are deliberately
  free of real client identifiers.
- `.gitignore` does not remove content already in history. Before any first push,
  inspect existing commits for confidential material; if found, **stop** and get
  an explicit remediation decision (see `GIT_WORKFLOW.md` §5 and §10).
- Installers are distributed via GitHub Releases, not committed; publication
  requires explicit authorization while the repository is private.

- **Stage 4C-2 worker concurrency does not weaken consent, ceiling or ownership.**
  The new provider-dispatch worker count is default-1, development-only and never
  forwarded by the installed shell. Omission means 1; an explicit `0`, negative,
  boolean, float or malformed/non-integer value is refused by the shared engine
  validator and both bridge boundaries, never coerced. The count is not read from
  any environment variable. When explicitly enabled, every worker still
  passes the same content-bound live authorization check at the provider boundary,
  and each intent is reserved inside one `BEGIN IMMEDIATE` transaction before the
  call. The live request ceiling and the per-content attempt ceiling are evaluated
  in that same transaction, so concurrent workers cannot both observe spare budget
  and then spend it. A row without a live-provider flag is treated as possibly
  live for the request ceiling; in-flight reservations consume the content
  attempt budget. The live-ceiling admission scan is not exercised by the
  synthetic benchmark and costs ≈93.9 ms per admission on a database with
  ≈20,003 historical provider rows (reviewer measurement); the ceiling remains
  authoritative and is not replaced by a cached count. A reservation committed
  before Pause may finish; no new reservation is admitted after the durable pause
  boundary. A crash leaves the row `uncertain` and it is never replayed
  automatically. No SQLite transaction is held across a network call, each worker
  uses its own thread-affine connection, and there is still exactly one owning
  application process per run. The synthetic benchmark's artificial latency is not
  evidence of real provider throughput or provider-side concurrency limits.
