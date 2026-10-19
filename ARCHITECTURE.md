# ARCHITECTURE

This document describes the actual architecture of TeikningayfirferÃ° as
implemented. Names and paths refer to real modules; if they diverge, fix the
document.

## 1. Top-level shape

```
â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚ Tauri 2 desktop shell (Rust, x86_64-pc-windows-gnu)            â”‚
â”‚  src-tauri/src/{lib,commands,bridge,jobs,registry,paths,...}.rsâ”‚
â”‚  TypeScript UI (desktop/src)  â”€â”€  IPC commands                 â”‚
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â–²â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
                â”‚ stdio JSON protocol (bim_bridge)
â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”´â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚ Frozen Python engine  (bim_bridge.exe, PyInstaller)            â”‚
â”‚  bim_engine: discovery â†’ extraction â†’ indexing â†’ reconcile â†’   â”‚
â”‚  rules/detection â†’ visual planning â†’ visual execution â†’        â”‚
â”‚  verification â†’ findings â†’ reporting                           â”‚
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â–²â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
                â”‚ SQLite (WAL), one file per project data root
        %LOCALAPPDATA%\Teikningayfirferd\engine\<project>\bim_review.sqlite3
```

The Rust shell never does engineering analysis. It launches the frozen engine,
streams progress, stores credentials in the Windows credential store, and
renders the UI. All analysis logic lives in Python.

### Runtime distributions and data roots

One binary is built as exactly one *distribution*, embedded at compile time by
`build.rs` from the Cargo feature the packaging configuration enables (it cannot
be changed by a runtime environment variable):

- `portable` - the development checkout / portable ZIP, data root
  `%USERPROFILE%\.teikningayfirferd`;
- `installed` - the release NSIS application, data root
  `%LOCALAPPDATA%\Teikningayfirferd`;
- `installed-dev` - the isolated DEV qualification application, data root
  `%LOCALAPPDATA%\Teikningayfirferd-DEV` and its own executable/process identity
  (`TeikningayfirferdDEV.exe`), so the DEV installer/uninstaller never matches
  the release process by name.

Each distribution owns a distinct root; none reads, registers, imports or
mutates another's root in place, and an explicit `BIM_APP_ROOT` /
`BIM_ENGINE_DATA_ROOT` override that resolves into another distribution's root is
refused. The DEV build additionally refuses to start unless its compiled-in
distribution matches the application identifier it was packaged with
(`desktop/src-tauri/src/paths.rs`); that guard runs at the very start of the
application's `run()`, before any WebView2/WebView or filesystem initialization.
Registry, settings, credential, authorization
and pending-deletion stores live under the same per-distribution app root, so the
runtime data namespace is isolated as a whole. See `BUILD.md` - "Side-by-side DEV
qualification installation".

### Desktop view navigation and viewport restoration

The shell has no router. Each view root (`verkefni`, `nidurstodur`,
`teikningayfirferd`, optional `v2dev`) is mounted once by
`desktop/src/main.ts`; `applyRoute` only toggles `display` and the sidebar
state. The actual scroll container is the active view's `.content` element (the
window itself never scrolls), so restoring `window.scrollY` would be wrong.

`desktop/src/navigation.ts` owns route-scoped viewport memory. A snapshot stores
the view, the selected project id, the `.content.scrollTop` and (for Results) the
stable finding key. `applyRoute` captures the outgoing view *before* hiding it.
Entering Results from a Drawing Review that was itself opened from Results
restores the snapshot after layout (two animation frames, then a
`ResizeObserver` only while delayed data is still changing the page height).
The saved offset is authoritative; the finding anchor is used only when that row
was visible when the operator left and a clamped/reflowed layout would hide it.
A row the operator had already scrolled past is never pulled back into view. A different project, a
direct entry into Drawing Review, or an ordinary sidebar visit starts at the top.
There are no sleeps or polling timers in this path.

The Results findings table carries `data-finding-key` on each row and a
`selected` class. Selection changes update those classes in place; the page is
not rebuilt, so filters, search text, comparison paging, expanded `<details>` and
the scroll position survive the round trip. See
`PHASE24_RELEASE_AUDIT_AND_NAVIGATION_FIX_2026-10-19.md`.

## 2. Frozen engine integration

- At release the Python engine is frozen with PyInstaller (onedir) into
  `desktop/src-tauri/engine/` (see `desktop/packaging/bim_bridge.spec` and
  `build_release.ps1`).
- The Rust side talks to `bim_bridge.exe` over a line-delimited JSON protocol
  (`desktop/src-tauri/src/bridge.rs`, `desktop/bridge/bim_bridge.py`).
- The staged engine tree is verified byte-identical to the fresh freeze before
  packaging; the `bim_bridge.exe` SHA-256 is recorded in the build manifest.

## 3. Persistence (SQLite)

- One SQLite database per project, opened in **WAL** mode with a busy timeout,
  so concurrent workers wait rather than fail.
- **Version-driven, additive migrations.** `_SCHEMA_V1_SQL … _SCHEMA_V10_SQL` in
  `bim_engine/storage.py`; `Database.init_schema()` builds a fresh database at
  the current version or applies ordered, non-destructive migrations
  (`Database._migrate`). Every migration step and the version stamp commit in a
  single transaction; `ALTER TABLE ADD COLUMN` statements already present are
  skipped, so a partially migrated file is repaired rather than failing.
- Reads of historical data use `Database.open_readonly` (no WAL, no DDL), so a
  read can never migrate or rewrite a database.
- No migration ever drops, rewrites or reinterprets an existing row.

Current schema version: **13** (`bim_engine/constants.py: SCHEMA_VERSION`).

Key tables: `source_files`, `pages`, `text_spans` (Phase 1);
`drawing_identities`, `markers`, `"references"`, `reference_candidates`,
`relationship_nodes`, `relationship_edges` (Phase 2); `findings`,
`rule_evaluations`, `review_events` (Phase 3/5C); `page_geometry`,
`dimension_chains` and `dimension_candidates` (v10/v11 native element-bound
dimension geometry and candidate audit); `dimension_annotations` (v12 general
printed-dimension annotation evidence) and `drawing_views` (v13 grounded
view/scale declarations; annotation rows carry the chosen view, applicable
scales, scale authority, unit status and notation/property status); `visual_runs`,
`visual_tasks`, `visual_observations`, `visual_comparisons`, `visual_findings`,
`visual_skill_runs`, `visual_usage` (Phase 4–8).

## 4. Drawing relationship graph

Built deterministically by `bim_engine/reconcile.py` from stored evidence:

- nodes: `page`, `drawing_identity`, `marker`, `reference_target`;
- edges: `drawing_references_drawing` (callout), `drawing_mentions_drawing`
  (note/body), `marker_points_to_drawing`, `marker_belongs_to_drawing`,
  `identity_of_page`, `drawing_self_reference`, and `shared_element_mark`.

`shared_element_mark` is created only from validated native
`dimension_chains`: two drawings carry the same explicit element mark (for
example column type `S2`) with a geometrically bound cross-section reading. The
element class is confirmed by the printed note `Steyptar súlur S1 til S11 …`, not
merely assumed from the `S` glyph. It is a **type-level** relationship and
authorises only the marked element/property; the routing decision carries that
subject allow-list so an unrelated shared general note on the same pair is never
compared. It is not evidence that two physical instances are the same object.

Reference resolution is a pure function of the stored evidence and is
order-independent (`graph_signature`). A resolved target is only reached from an
explicit identity match or a compatible-parts match; anything partial is
`insufficient`/`ambiguous` (recorded with candidates), never auto-confirmed.
A number match alone never becomes a `confirmed` edge.

### 4.1 View-level printed references (Phase 20)

`bim_engine/view_references.py` extends the same graph with `drawing_view` nodes
and `view_references_view` edges. The edge type is **not** in
`RELATIONSHIP_EDGE_TYPES`; it is view-level navigation/context evidence and cannot
enter the page-level comparison scheduler.

An admitted link requires all of:

1. the printed drawing identifier resolves to one target page (existing
   `"references"` evidence);
2. the source callout is assigned to a grounded source view (page-scope or a
   closed frame containing it, or a uniquely nearest printed declaration anchor
   with a clear margin — never a distance-only guess);
3. the printed callout label equals the *complete* printed target-view heading
   label, with only an optional generic view-kind suffix such as `SNIÐ`. Dotted
   and hyphenated labels are not split, generic words are not identities, and a
   cross-reference-list mention does not admit a view;
4. the link is not the source view itself.

Ambiguous target drawings/views and unresolved source views remain explicit
refusal records with candidates and reasons; they never become edges. Reciprocal
view/page references are recorded as corroboration but never upgrade a link to
engineering instance identity. Target type-level printed subjects may be shown as
context; a property comparison has a separate, stricter gate (matched subject
signature, independently supported source property, explicit equal revisions and
identical explicit units) and Phase 20 writes **no** comparison record.

The read-only DEV inspector (`read_view_references` → bridge `view-references`)
returns the admitted links and bounded refusal summary; the installed production
shell refuses the command. See `PHASE20_VIEW_REFERENCES_REPORT_2026-10-18.md`.

**Phase 21 evidence enrichment.** Each admitted link/edge also carries the exact
source marker balloon bbox (`marker_bbox`, method/confidence) and a
`target_heading_kind` (`section_marker_bubble`, `printed_detail_label`,
`printed_view_label`) with the target heading marker bbox. A pure section
balloon is accepted only as part of a printed heading band that also contains a
`1:N` declaration; it is displayed as a marker bubble, not silently promoted to
a formal view title. The inspector highlights the union of the marker and
reference text on the source and the union of target heading and note on the
target, and lists bounded ambiguous/refused references with reasons.

View-membership ambiguity is evidence, not an invitation to pick a scale. An
annotation whose nearest declaration does not agree with the drawn span retains
the competing declarations (denominator, heading, anchor bbox, distance) in
`view.other_page_declarations`; the refusal states that they were not
substituted. All 43 Phase 19 demotions remain ambiguous under this rule. A
narrow printed-text placement tie-break may select between two parallel
candidates only when they share identical boundaries, both already agree with
the assigned scale, and the printed value is unambiguously beside one line.

### 4.2 Drawing-set reference coverage review (Phase 22)

`bim_engine/drawing_set_review.py` is a deterministic, read-time projection over
the same persisted references, drawing identities, drawing views and marker
evidence. It adds **no** graph database, no extraction pass, no schema migration,
no comparison and no Findings class.

`build_drawing_set_review(...)` reconciles every non-title-block printed
identifier into one of:

- a resolved view link (cross-drawing or same-drawing);
- a resolved document-level mention (a printed drawing identifier in a note or
  body text, with no view claim);
- a self reference or title-block identity (excluded from package issues); or
- one grouped review issue:
  - `referenced_target_not_supplied` — the exact printed identifier is not a
    supplied drawing;
  - `referenced_identifier_variant_supplied` — exact identifier absent, but one
    supplied identifier differs in exactly one segment and shares the final two
    segments;
  - `referenced_outside_project_series` — a variant whose differing segment is
    the project prefix;
  - `incomplete_reference_identifier` / `ambiguous_target_drawing` — the printed
    identifier is too short or matches several supplied drawings;
  - `target_resolution_incomplete` — `insufficient`, `pending`, invalid or any
    future non-terminal target status; never shown as present or absent;
  - `target_view_not_located` — target drawing present, no unique printed view
    heading matched the callout label;
  - `source_view_not_grounded` — the source callout could not be assigned to a
    grounded view without guessing;
  - explicit revision/ambiguous/unresolved view categories.

Each group carries a versioned, run-scoped stable `issue_key`, exact printed
reference, source page/bbox/marker, target availability, source and target
candidate context, evidence state (`confirmed_package_observation`,
`open_review_question`, `ambiguous_identifier`/`ambiguous_evidence`),
`review_status="unreviewed"`, and Icelandic checked/why/resolve text. Groups
deduplicate by evidence identity and retain **all** occurrences, so the UI shows
distinct targets, affected source drawings and referring locations separately.
`review_status` is not wired into the human review ledger; this is a separate
read-only issue class.

A missing target is never described as a required deliverable or a design error.
The bridge refuses stale persisted view evidence before building the review, and
the evidence tool verified the real 116-drawing corpus read-only. See
`PHASE22_DRAWING_SET_REFERENCE_REVIEW_2026-10-19.md`.

## 5. Cross-drawing intelligence (Phase 9)

`bim_engine/cross_drawing.py` is a **read-only projection** over the persisted
graph, identities, markers and references (no new source of truth, no new
pipeline). `build_cross_drawing_graph(db, run_id)` returns a `CrossDrawingGraph`:

- `DrawingNode` â€” identifier, discipline, type, category, revision, scale,
  agreement, evidence-backed `view_kinds`, provenance, confidence;
- `Relationship` â€” source/target, edge type, basis, confidence, reference id,
  marker kind, **resolution status copied verbatim**, provenance, stable
  `dedupe_key`;
- `missing_references` / `ambiguous_references` (including edge-less unresolved
  references);
- `resolved_page_pairs()` and `candidate_pairs()` â€” the **narrowed** candidate
  set (only pairs joined by stored evidence), consumed by the Phase 9 router so
  a collection is not treated as independent PDFs and unrelated drawings are
  never compared. The deterministic dimension comparison consumes the
  reconciled relationship-connected pairs; on a reconciled database these equal
  `resolved_page_pairs()` (guarded by
  `tests/test_phase9_skill_router.py::test_controller_compared_pairs_match_resolved_graph_pairs`).

`classify_view_kinds` uses located marker glyphs first and a title-block
category only as a fallback hint; with no evidence it returns `("unknown",)`.

## 6. DeepSeek execution

- Provider access is provider-neutral (`visual_controller.py`,
  `deepseek.py`, `ai_connection.py`). The controller plans tasks, renders crops,
  calls the provider, validates the raw response against a schema
  (`visual_schema.py`), persists the raw response (`raw_response_store.py`) and
  structured observations, then runs **deterministic** comparison
  (`visual_comparison.py`).
- The model never decides a finding; deterministic verification + human review
  do. Model output that fails validation is rejected/quarantined, never
  silently accepted.

## 7. Concurrent worker architecture

Implemented in `visual_controller.py` (Phase 7):

- a bounded worker pool (`max_concurrency`, clamped) with **atomic exactly-once
  task claiming** (`UPDATE â€¦ WHERE status='pending'` and a claim index);
- per-thread SQLite connections (short serialized WAL transactions);
- priority bands, dependency-safe dispatch, a shared 429 rate-limit brake, retry
  budgets, and per-request-fingerprint reservation to prevent duplicate billable
  calls;
- durable **Pause/Stop/Resume** via a control file, plus crash recovery
  (`recover_interrupted`) that never downgrades a paused run;
- authoritative live progress derived from the database;
- Rust-side Windows **job objects** (`job_object.rs`) ensure orphaned engine
  child processes are cleaned up.

A worker is an execution resource, not an autonomous agent. One skill may run on
many workers; one worker may run many skills.

## 8. Skill registry and routing

- `bim_engine/skills.py` â€” the versioned `Skill` contract, `SkillRegistry`, and
  the pure `route()` used since Phase 8.
- `bim_engine/skill_router.py` (Phase 9) â€” `SkillRouter` builds a `RoutingPlan`
  of `SkillDecision`s for page scope and relationship scope. Each decision
  records **why** a skill was selected (`reason`), why it was skipped
  (`skipped_reason`: `not_applicable` / `prerequisite_unmet` /
  `insufficient_context`), prerequisites, missing context, a stable
  `dedupe_key` and a `context_digest`. `RoutingPlan.summary()` is the bounded
  audit projection persisted on the skill-run provenance row.
- Shipped skills: `dimension_consistency` (v1.4.0) and
  `evidence_finding_validation` (v1.0.0). The dimension skill declares
  `relationship_scope = True`, so it is also scheduled across related pairs.
- See `ENGINEERING_SKILLS.md`.

## 9. Deterministic verification and evidence

- Deterministic comparison (`visual_comparison.py`, `skill_dimension.py`)
  operates only on validated structured observations with matching
  element/property/direction and, for cross-drawing work, an explicit
  relationship edge. It **fails closed** without relatedness.
- Native dimension element identity (`skill_dimension.extract_native_dimensions`,
  extractor v1.4.0) is derived only from a *structural* grid axis: the ISO
  drawing-frame border-ruler zone ticks and already-extracted section/detail
  marker glyphs are never treated as axes. An unclassified marker numeral with a
  leader dash or an adjacent full drawing-number reference is also excluded, and
  a candidate axis pair must be genuinely collinear (2 % of the sheet, not 5 %).
  An unassociated (or quarantined) token stays an honest, located uncertainty —
  never a fabricated `GRID a-b` element — and may justify a bounded, grounded
  visual read (below).
- **Native element-class specification notes** (`Undirstöður: 40 mm`,
  `Veggir að utanverðu: 40 mm`) are a separate native reading family. A
  declaration is admitted only inside the native `Steypuhulur:` (concrete cover)
  note block: from the heading's left edge across its value width, immediately
  below the heading. Spans left of that column and in the far-right
  metadata/revision column remain non-cover readings. The heading is the
  property declaration and only exact whitelisted element-class labels are
  admitted. `Slitplata að ofan` and `Ásteypulag á
  stálplötur` are layer thicknesses, not cover, and are not whitelisted. The
  value must carry an explicit millimetre unit and fall in the defensible
  10–100 mm cover range, and the label itself is the element-class identity
  (`property_name = concrete_cover`, direction `not_applicable`). Inside the
  block the label/value colon is optional. A repeated identical declaration on
  one page is deduplicated; a contradictory or malformed declaration on one page
  is preserved as `quarantined` with its real reason and is never compared. The
  whole block is consumed, so a split label/value line cannot become a bare
  measurement or a fabricated grid span. Equal cover values on two related
  drawings are completed comparisons; a difference is an advisory candidate.
  This family is native-only: a model reading is never substituted for the
  printed value. A cover specification is comparable in its own family but is
  not an ordinary dimension annotation: it does not suppress the
  `dimensions_not_comparable` question and does not remove the page from the V1
  model fallback for genuinely unreadable native dimensions.
- **Tagged level annotations** (`+59.75_TS50`) are a separate native reading:
  the printed tag is the element/property identity, the value is normalised to
  millimetres, and the title-block project number is the datum identity. A level
  is compared only when the same tag, the same project datum and an explicit
  page relationship edge are all present. An untagged level, a frame tick or a
  section-marker glyph never becomes level evidence. This rule is what produced
  the first real (agreeing) cross-sheet comparisons on the five SLN21 PDFs.
- **Element-bound dimension chains** (`bim_engine/tagged_dimensions.py`,
  extractor v2.0.0; `bim_engine/spatial_geometry.py`) bind a printed dimension
  segment to an explicit structural element mark only when *all* of the following
  native evidence agrees:
  - a body-area mark (for example `S2`);
  - a closed axis-aligned footprint made of real non-hairline solid or dashed
    strokes;
  - a **separate** leader stroke from the mark into exactly that footprint;
  - a printed dimension segment on **both** axes whose extension ticks (or
    perpendicular extension-line endpoints) and drawn size agree at the sheet's
    declared scale;
  - a printed millimetre declaration establishing the unit;
  - a printed note establishing the S-mark element class.

  The chain is no longer restricted to a symmetric three-value pattern or a
  dashed footprint; any number of printed values is supported, and the bounded
  segment is matched to the footprint edges. A footprint edge is never used as a
  leader. If a leader endpoint falls inside nested or multiple footprints, the
  candidate is recorded `ambiguous` and refused: the nearest footprint is not
  taken as engineering identity. The result is stored in `dimension_chains` with
  its footprint, chain boundaries, extension ticks, leader, tag bbox, scale,
  printed class note and path/item provenance. Every mark/footprint/chain attempt
  is also stored in `dimension_candidates` with its stage
  (`mark_without_footprint`, `footprint_without_leader`, `ambiguous_footprint`,
  `footprint_without_dual_axis_chain`, `admitted`/`quarantined`), so a geometric
  observation can be inspected without becoming an engineering comparison.
  Repeated occurrences of the same mark/property on one sheet are one
  corroborated reading, not independent subjects; differing same-page values are
  preserved but quarantined. Comparison requires a `shared_element_mark`
  relationship and is scoped to the marked element only; the family is
  native-only.

  Spatial association uses a Shapely 2.2 / GEOS 3.14 `STRtree` over normalized
  native primitives. The index answers proximity, rectangle closure, tick and
  containment queries only; it never admits an association. On the real SLN21 set
  the rule finds the same four `S2 = 500 × 500 mm` occurrences on three framing
  plans (A41, A43, B41), refuses the nested `S3` composite footprint on A41 as
  ambiguous, and admits no additional subject.
- **General printed-dimension annotations** (`bim_engine/dimension_annotations.py`,
  extractor v2.0.0; schema v13 `dimension_annotations` + `drawing_views`) are
  deliberately weaker than the S2 family and do not depend on it. The evidence
  stages are explicit:
  - **A — located printed value**: a standalone native integer text span with a
    dimension-compatible size and axis orientation;
  - **B — located annotation geometry**: the printed text is centred on a real
    dimension line (including a line broken around the text) with real
    perpendicular extension lines or termination ticks at both boundaries, and
    the drawn span agrees with a scale declaration grounded to the annotation's
    local view. The printed value is always the value source; PDF-point length is
    never converted into a new millimetre value;
  - **C — local geometric association**: the two measured boundaries coincide
    with the opposite edges of one closed native footprint. This is a geometric
    association only; the property remains `measured_extent_along_annotation_axis`,
    not width, thickness or spacing;
  - **D — printed-note local detail**: a printed size note such as
    `Steypt súla 500x500mm` plus supported horizontal/vertical annotations and a
    matching footprint in compatible local scale evidence. This is type-level
    local evidence (`identity_scope = type_level_local_detail`), not a physical
    instance identity and never a cross-drawing comparison. The note semantics
    live in `structural_notes.py` (`discipline = structural`,
    `specialization = cast_element_size_note`); the common layer preserves them
    as a property candidate, not as a universal structural classification;
  - **E/F** (element/property counterpart and V2 comparison admission) are not
    performed by this module. It never writes a comparison table. A Stage-C
    footprint that matches an already admitted S2 chain records a provenance
    link only (`linkage = existing_admitted_chain`, `new_comparison = false`).

  **View-local scale authority (v13).** A view is a printed declaration anchor,
  not an invented rectangle. `drawing_views` stores the page identity, heading
  and heading bbox, declaration bbox, a grounded anchor/region in original PDF
  coordinates (`region_basis = closed_frame | declaration_anchor | page_scope`),
  applicable scales, detail/section/plan kind, references, confidence and
  detection version. A real closed frame is used only when the PDF actually
  contains one. With several declarations, the printed value and measured span
  must agree with exactly one local declaration; the alternatives, distances and
  candidate views are preserved. If no unique agreement exists, the annotation
  stays `ambiguous` or `unknown` and scale-dependent validation is refused. A
  page-global declaration is accepted only when all standalone declarations on
  the page agree, or the drawing identity supplies the only scale.

  **Units and notation.** `printed_unit` is null unless the printed value or an
  applicable page declaration states a unit. A bare linear dimension in a scaled
  construction drawing is recorded as `inferred_construction_mm_convention`
  (explicitly inferred, never presented as authoritative). A component note
  such as `Þvermál stangar í mm` is not promoted to a page-level unit rule.
  `annotation_kind` distinguishes a line-supported linear dimension from an
  unclassified numeric annotation; diameter/radius/level/slope/spacing/component
  notation is classified as form only, never as a structural property.

  A closed-footprint side whose perpendicular strokes stop at the candidate and
  are closed by an opposite side is not treated as a separate dimension line;
  extension lines that pass through the candidate are treated as the normal
  dimension layout. Non-crossing extension lines can therefore be conservatively
  refused, and a footprint side with crossing construction lines is a known rare
  ambiguity. Rebar-spacing-looking values whose drawn span contradicts every
  local declaration remain `ambiguous`; they are not promoted. The DEV-only
  Results inspector reads the persisted rows through
  `dimension-annotations --dev-inspection`; the installed production shell
  refuses the command. See `PHASE19_VIEW_LOCAL_EVIDENCE_REPORT_2026-10-18.md`.
- Evidence classification (`skill_evidence.py`): `verified_fact`,
  `ai_supported_candidate`, `uncertain_observation`, `unsupported_claim`. A
  model cannot validate its own claim by restating it. Only a candidate that
  passes the evidence bar is materialised as a finding.

## 10. Human-review pipeline

- `findings.review_status` / `visual_findings.review_status` plus an append-only
  `review_events` audit (v8) with triggers that forbid UPDATE/DELETE. A
  correction appends a new event; history can never be erased.
- Optimistic concurrency via `review_revision`.

## 11. Security boundaries

See `SECURITY.md`. Summary: no cloud transmission without content-bound consent
recorded on the run; credentials in the Windows credential store, never in the
repository; content fingerprints verified before transmission; historical data
is read-only unless an explicit, atomic migration/upgrade command is run.

## 12. Runtime data flows

1. **Ingest:** `discovery` hashes PDFs â†’ `extraction` stores spans/geometry â†’
   `controller` drives the run and checkpointing.
2. **Index:** `indexing` writes identities/markers/references; `reconcile` builds
   the graph.
3. **Detect:** `detection`/`rules` produce findings with evidence anchors.
4. **Plan:** `visual_planning` turns the graph into bounded, deduplicated tasks.
5. **Execute:** concurrent workers call the provider and persist observations.
6. **Verify:** deterministic comparison + evidence validation.
7. **Learn:** the Phase 9 skill router (page + relationship scope) decides which
   skills are scheduled/persisted for each drawing and related pair and records
   its reasoning; the legacy plan-time skill-extraction fallback
   (`_skill_model_fallback_pages`) selects any model task.
8. **Report:** `report_pdf.py` / `findings_report.py` export JSON + PDF.
   **Branding (Phase 25):** the Verkís template places the operator-supplied
   authentic `bim_engine/assets/verkis-logo.png` (SHA-256
   `f2969ea6f5a042fbd0a636850890eb8d87e0eef48ce9dd80170e3d3cdbd38e19`) at its
   true aspect ratio on every page. `bim_bridge.spec` packages the asset and
   fails the build if it is absent; `verkis_logo_path()` re-verifies the digest
   and fails the export closed rather than drawing a substitute. User-facing
   comparison and reason wording comes from one shared contract,
   `desktop/src/presentation_is.json`, read by both `desktop/src/presentation.ts`
   and `bim_engine/presentation_is.py`. The contract only maps internal
   identifiers to Icelandic labels; it never rewrites persisted evidence or
   comparison state.
9. **Review:** a human accepts/rejects each finding; the decision is appended to
   `review_events`. The read-only review contract (`review_contract.py`,
   `CONTRACT_VERSION` **1.6.0**) additionally carries a complete **document
   inventory** — every registered source file with its status, native drawing
   identifier, per-page states, processed-vs-incomplete counts and a
   `needs_alternative` flag for a sheet with no native text — and the run's
   explicit **analysis mode** (V1 default / opt-in V2 engineering) with the V2
   coverage/unresolved-question summary. It is a pure projection over
   `run_files`/`run_pages`/`drawing_identities`/`run_events` and adds no new
   source of truth; the Rust shell pipes the whole contract through unchanged.
   The finding evidence locator (`drawing_evidence.py`,
   `CONTRACT_VERSION` **1.2.0**) distinguishes the **actual source drawing** that
   contains a printed marker/reference from the **referenced target identifier**:
   `source_locations` carry the page's canonical drawing identity (never a marker
   label or the referenced identifier), `target_references` report resolution
   status and a real target PDF when one exists, and `target_locations` entries
   with `observed_evidence: false` are explicitly reference context rather than
   invented target-side observations. A missing/ambiguous target never borrows
   the source PDF.

## 13. Project lifecycle: removal, deletion and orphan cleanup (Phase 10)

The Tauri shell exposes three deliberately distinct project-lifecycle operations.
All three live in the Rust shell; none of them touches engineering data through
the engine, and none accepts a filesystem path from the frontend.

- **Remove from application** (`commands::remove_project`, non-destructive):
  drops only the `projects.json` entry (`Registry::remove`). Every file on disk is
  preserved. Refused while an analysis is active or paused in the session
  (`JobManager::begin_exclusive`).
- **Permanent deletion** (`commands::delete_project_data`, `deletion.rs`): removes
  the app-owned engine data directory (typically
  `<engine-data-root>/<project-id>`: `bim_review.sqlite3` and its WAL/SHM
  sidecars, `visual/` evidence and caches, `reports/`) and then the registration.
  A pure classifier (`plan_deletion`) proves the target before anything is
  removed: it must be a **direct child of the canonical engine data root**,
  **exclusively registered** to the project (no other registration shares,
  contains or is contained by it), and resolve strictly inside the root, without
  overlapping any registered source folder. Ownership is the registration plus
  that confinement, not the directory name, so an imported project under the root
  is deletable while an external directory fails closed; see `SECURITY.md` Â§10.
- **Orphaned-data cleanup** (`commands::scan_orphaned_projects` /
  `commands::delete_orphaned_project_data`, `orphans.rs`): a read-only scan (run
  off the command thread) lists the immediate children of the engine data root
  that no registration points at, classifying each as *orphaned* (a readable
  project database â€” deletable), *ambiguous* (no/invalid database, unexpected
  name), or *unsafe* (a link or an unreadable tree). Deletion probes the engine
  (bounded, before the lock) and then re-verifies registration, ownership and
  confinement under the registry mutation lock immediately before removal.

**Crash tolerance.** Permanent deletion is ordered filesystem-first,
registry-second, with a durable `pending-deletions.json` journal written before the
directory is removed. `deletion::reconcile_pending_deletions` runs once at startup
and only completes an interrupted unregistration when the directory is already
gone; it never removes a directory and never guesses at data.

**Re-import / fresh analysis.** A fresh project is created by `create_project`,
which calls the engine `scan` to build a brand-new engine database and run under a
new `prj-*` id. It carries no historical rows. Content-bound cloud consent is
re-derived from the *current* registry, so deleting the old registration and
re-importing the same drawings does not inherit the deleted project's consent. A
new analysis defaults to a new visual run (`resume = false`), so a historical run
is never silently resumed.

## 14. Adaptive follow-up eligibility and workload control (DEMO21 remediation)

After the main pass, `VisualController.run` may queue bounded higher-resolution
follow-up rounds (`region_discovery` crops) for unresolved areas. One such round
on the 116-sheet DEMO21 run added 5,184 tasks (2.4x the initial plan). The
planner (`bim_engine/visual_planning.py`) now applies **eligibility policy v2**
before enqueueing:

- **Concrete unresolved only.** A paid crop is scheduled only for: a failed
  discovery task; an observation whose `validation_status` is low-trust
  (`quarantined_unverified_identifier`, `overview_only_small_text`,
  `unverified_target_reference`, `incomplete_output`); a **first-pass**
  model-requested region; a comparison gap; or an incomplete/unreadable page.
  An observation the deterministic validator already accepted is never
  re-inspected merely because the model set `requires_further_inspection`.
- **Anti-amplification.** A `(page, 64 pt cell)` already targeted by a
  `region_discovery` task in the run is never re-scheduled; a follow-up's own
  model request is excluded. At most `DEFAULT_FOLLOWUP_PER_PAGE_CAP` (25) crops
  per drawing per round, by reason priority.
- **Versioned + auditable.** Every follow-up task carries
  `context.followup_policy_version`; `stats["skipped_by_reason"]` records why
  candidates were skipped; the bridge emits `visual_followup_estimate` and
  (when an operator budget would be exceeded) `visual_followup_approval_required`.
- **Operator control.** `--max-followup-tasks` is an approved ceiling: a round
  that would exceed it is not enqueued and the proposed workload/cost is
  returned. `VisualPlanner.followup_estimate_for` reports added tasks by kind and
  drawing, an estimated incremental cost (grounded in the run's measured
  per-crop cost), already-incurred cost and remaining rounds.
- **Reconciliation.** `VisualPlanner.followup_reconciliation` is a read-only
  classifier of *pending* follow-up tasks by their recorded provenance;
  `VisualStore.cancel_pending_tasks` applies it idempotently (pending-only guard)
  for a versioned, auditable in-place correction of a paused run. No schema
  change is required.

The policy constants live in `visual_planning.py`, not `constants.py`, so the
frozen Phase-5H constants artifact is not disturbed.

## 15. Proposed next-generation architecture (research, not implemented)

[`ARCHITECTURE_V2.md`](ARCHITECTURE_V2.md) is a **decision-ready proposal** for a
next-generation architecture (a hybrid intelligent engineering orchestrator with
a canonical shared evidence model and deterministic-first Engineering Skills).
It is **research**: it changes no production code and does not alter the
architecture described above. It documents the current architecture's limits
(from the 2026-10-13 DEMO21 workload and health audits) and a staged
implementation plan, with five companion independent specialist reports under
[`architecture_v2/`](architecture_v2/). Production implementation is deferred
until that package is reviewed.

## 16. V2 canonical evidence foundation (Phases 1–2, off by default)

The approved first two implementation phases of `ARCHITECTURE_V2.md` add a **pure,
read-only, versioned** foundation layer. It introduces **no table, no migration
(`SCHEMA_VERSION` stays 9), no scheduler, no provider gate and no autonomous
agent**, and it is not imported on the live execution path. It is disabled by
default (`evidence_envelope.V2_EVIDENCE_FOUNDATION_ENABLED is False`) and changes
no legacy behaviour.

| Module | Responsibility |
|---|---|
| `bim_engine/evidence_envelope.py` | Provenance-complete `EvidenceEnvelope`: stable **identity keys** (`run, source_sha256, page_uid, evidence_kind, normalized value, relationship edge`) and **generation keys** (provider/model/prompt/skill/schema), immutable `SourceRef`s, replayable `CorroborationProof`s, and the frozen "who may confirm what" matrix. Owns the new V2 evidence vocabulary so the frozen Phase-5H `constants.py` is untouched. |
| `bim_engine/drawing_model.py` | Canonical `DrawingModel`/`CollectionModel` projection over existing Phase 1–4 evidence (spans, identities, markers, references, relationship graph, regions, observations), with a deterministic `fingerprint()`, a derived unresolved-question ledger, and `EVIDENCE_CONTRACT` extension points (vector geometry / annotations declared, not fabricated). Phase 2 adds the shared `native_span_anchor_key` and the public `drawing_envelopes` accessor. |
| `bim_engine/orchestration.py` | Orchestrator/worker/Skill execution **contracts** (`AnalysisRequirement`, `EvidenceAvailability`, `SharedEvidenceUse`, `FollowUpDecision`, `CoverageStatus`, `SpecialistResult`, `TaskDependency`, `OrchestrationPlan`) plus pure decision functions. Phase 3 adds `AnalysisRequirement.evidence_scopes()` (a relationship-scope requirement needs its evidence on **both** endpoints), `AnalysisRequirement.required_evidence_levels` (an optional usable-evidence allow-list), a `materialize_allowed` guard in `resolve_requirements` (an unsupported claim or a proof-less `verified_fact` is not evidence), and `SpecialistResult.observations`/`detail` for structured results. Still no executor here. |
| `bim_engine/native_evidence.py` (Phase 2) | Native-PDF → canonical-evidence adapters: a live-`PageExtraction` → canonical text/frame adapter that shares the projection's anchor identity; `ExtractionCompleteness` (explicit incomplete-extraction/uncertainty, incl. projection truncation); `NativeSourceRegion` (evidence-bearing source bboxes with provenance); and the composed `NativeEvidenceBundle`. Reuses the production parsers; writes nothing. |
| `bim_engine/semantic_corroboration.py` (Phase 2) | Replayable semantic corroboration: a frozen capability matrix (proof type → claim kind → required aspects), deterministic per-kind verifiers that re-derive the claim from the drawing's own native evidence, and a fail-closed promotion gate. Only deterministic producers verify; model/ambiguous/unresolved/mislocated claims never do. |
| `bim_engine/specialist_planning.py` (Phase 3) | Evidence-driven specialist planning/routing/execution: projects the canonical `CollectionModel` into routing contexts, derives requirements from the *selected* deterministic Skill routing, checks canonical evidence prerequisites (both endpoints for relationship scope), dependency-orders the specialists, executes the deterministic engineering analysis over the canonical evidence (`compare_dimension_pairs`, `assess_evidence`, `build_dimension_candidate`) with no re-extraction and no provider call, preserves structured results/candidates/contradictions/unresolved questions, and assembles a reproducible coverage/decision record (`SpecialistPlan`, `SpecialistExecution`, `FollowUpProposal`). Off by default; writes nothing. |

Invariants enforced by construction (and by tests): a model may never set
`verified_fact`; `verified_fact` requires a replayable corroboration proof, not a
boolean; **a `verified_fact` additionally requires a semantic proof that re-derives
the claim from the source** (`semantic_promotion_allowed`); the orchestrator never
raises an evidence level; identity merges, while a changed source fingerprint or
producer generation invalidates reuse; missing evidence stays distinguishable from
confirmed absence.

Sequencing: the original roadmap Stage 1 (evidence reuse / output efficiency /
resilience) is **deferred, not cancelled** — see `ARCHITECTURE_V2.md` §M. Phases 1
and 2 are contract/projection/verification layers; they do not enable any
unfinished V2 pipeline or orchestrator runtime.

## 17. Opt-in V2 engineering analysis mode (Phase 12, off by default)

The corrected V2 engineering layer is now reachable through the **normal
application workflow** as an explicit, opt-in *analysis mode* — without a parallel
project database, scheduler, evidence system or application. The mode reuses the
existing run, ingestion, durable V2 orchestration and review/report contract.

**Selection and identity.** A new run may select the mode at `start_analysis`
(`StartAnalysisReq.analysis_mode`), which forwards `--analysis-mode` through
`jobs.rs` to the bridge `pipeline --step visual`. Two modes exist:

- `v1` (default, absent) — the shipped `extract|index|detect|visual` pipeline,
  byte-for-byte unchanged;
- `v2_engineering` — the *visual step* runs the integrated V2 layer
  (`v2_dev_runtime.run_v2_dev_analysis`, two passes: an overview read then an
  evidence-driven localized escalation) instead of the V1 `VisualController`.

The selected mode is recorded **append-only** on the run (`v2_analysis_mode.py`,
`run_events.kind = "analysis_mode_selected"`) with the exact pipeline version set.
A run with no record is V1. `select_analysis_mode` **fails closed**: a run may
never silently change mode, and a resume of a run created as V1 may not become V2.

**Findings integration.** `v2_finding_materialization.py` routes the V2 synthesis
*candidates* into the **existing** `visual_findings` table (via
`VisualStore.upsert_visual_finding`, keyed idempotently on the candidate
fingerprint, under the deterministic materialized visual-run id), so the review
contract, the results view and the PDF report display them with their comparison
payload and evidence authority (`ai_supported_candidate` vs `verified_native`) —
no second evidence model and no promotion of a candidate to a verified fact.

**Fail-closed runtime boundaries.** In the installed release, a full review
automatically selects the V2 layer; the ordinary user makes no native/AI or mode
decision. The release shell sets `BIM_V2_PRODUCTION=1` on its own engine child,
and `v2_dev_runtime.authorize_production_data_dir` admits only the canonical
release data root (`%LOCALAPPDATA%\Teikningayfirferd`), refusing the DEV
qualification and portable roots. A development/qualification process instead
sets `BIM_V2_DEV=1` and remains confined to an authorized synthetic root (or, for
a real-project trial, the DEV application root under a bound live consent). The
two runtimes never share a writable root. The shell and engine independently
enforce the gate; the frontend cannot set either flag.

**Production live routing.** The production path constructs no provider unless a
valid, content-bound consent is present. Without one it performs the
deterministic/native synthesis and reports that AI-capable tasks did not execute;
it never silently claims the most comprehensive review. With one it uses the
existing DeepSeek adapter and the evidence-driven follow-up queue (see §18).

**Development real-project trial data root (Phase 16).** A development run that
carries a valid, content-bound live authorization may operate in the exact engine
data directory that authorization binds, so the *normal DEV application data
root* works without a disposable app-root override. The choice is made by the
**presence of an authorization** — the offline fixture/mock path passes none and
stays synthetic-only. The bound root is refused when it is, or would contain, the
installed release (`%LOCALAPPDATA%\Teikningayfirferd`) or portable
(`.teikningayfirferd`) production root; only the DEV qualification root
(`%LOCALAPPDATA%\Teikningayfirferd-DEV`) can be a trial root, and the shell
additionally refuses a project whose data lives in a foreign distribution root.
`v2_dev_runtime.authorize_live_data_dir` is the single entry point;
`_authorize_run_targets` routes to it only when a live authorization is present.

**DEV offline response fixture (normal route).** Because the V2 pass builds no
live provider, a synthetic GUI run can only surface the interpreted `GRID A-B`
discrepancy if it is given deterministic model-like readings. The normal route
therefore accepts a **structured response file**: `bim_engine/v2_offline_fixture.py`
owns a versioned JSON document (provider-response objects keyed by the same
request identity the shipped `ScriptedVisionProvider` supports), confined to an
authorized synthetic root (`authorize_synthetic_path`, real-path resolved so a
symlink/junction escape is refused), schema-checked, and **bound to the run's
source/acquisition identities** (its `page_uids` and source SHA-256 set). The
shell forwards it only for the V2 visual step and only from the process-scoped
`BIM_V2_OFFLINE_RESPONSES` variable (never a frontend field), as
`pipeline --step visual --offline-responses <file>`. A missing, malformed,
out-of-root or wrongly-bound fixture fails closed (`v2_dev_refused`) and leaves the
engineering questions unresolved; it is mutually exclusive with the Python-only
`--offline-responder` test seam (which the shell never forwards, so no arbitrary
`module:attr` import is exposed to the application). An absent fixture dispatches
nothing. The run records whether a fixture was used
(`analysis_mode.v2.provider_fixture`, durable across a later fixture-less replay),
and the review contract surfaces a synthetic-provenance note so a fixture-derivable
finding is never presented as a live-model reading. No provider credential is
read and no network call is made by this path.

**Honest completeness.** The V2 step envelope carries `engineering_complete` /
`partial_coverage`; `jobs.rs` lifts a partial result (`visual_incomplete`) so the
job shows "Lokið að hluta", and the review contract's `analysis_mode.v2` projection
carries the unresolved-question count; `report_pdf.py` copies that projection and
adds an explicit incomplete-review caveat. A partial V2 result is never presented
as a completed engineering review.

**Required relationships and comparisons.** A relationship between a native
drawing and its raster counterpart is discovered *only* from genuine printed
evidence (`references.extract_markers_and_references` → `reconcile`), never from an
injected row; a re-`index` therefore cannot lose a real relationship, and an
unsupported edge cannot survive one. Completion additionally requires that a
comparison that the evidence makes necessary actually happened: an
alternative-read page (native text insufficient) whose conclusive, model-localized,
element-bound reading is comparison-ready but which has **no resolved relationship
to a counterpart drawing** raises the mandatory
`required_comparison_not_performed` question
(`v2_engineering_policy.COMPARISON_NOT_PERFORMED_ORIGIN`, emitted by
`specialist_planning._required_comparison_questions`). The rule is deliberately
narrow — it never marks a natively-readable drawing, or an unreadable page whose
model reading is not element-bound, incomplete merely for lacking
cross-references — and its resolution is a resolved relationship edge (not a
further page read), so it justifies no paid perception.
See [`PHASE14_GUI_ACCEPTANCE_BLOCKER_FIX_REPORT.md`](PHASE14_GUI_ACCEPTANCE_BLOCKER_FIX_REPORT.md).

## 18. Live V2 DeepSeek provider mode (Phase 15, explicit content-bound consent)

The opt-in V2 engineering mode (§17) can use the **existing** live DeepSeek
provider integration through the *normal* desktop route when the operator grants
an explicit, content-bound consent. No second provider stack, scheduler, evidence
model or results store is added: the live path reuses
`vision.build_provider`/`deepseek`, the Phase 9 provider boundary, the durable
ledger and the review/report contract.

**Consent (`bim_engine/v2_live_consent.py`).** A versioned JSON document
(`BIM_V2_LIVE_CONSENT`, injected by the shell into the analysis child
*environment*) declares the authorization id, provider/model (`deepseek` /
`deepseek-flash`), the approved **scope** (whole-page `overview`, bounded
`localized_crops`, and the intrinsic `crop_expansion` within the approved pages),
and the exact **source-file SHA-256 set**. `max_requests` is `None` by default —
**no arbitrary project spending cap** — or an explicit positive ceiling for a
bounded experiment. The engine re-verifies the binding at the backend provider
boundary: it must match either the Gate B internal content fingerprint *or* the
run's exact source-identity set, and the declared regime must match the requested
one, before any render/transmission (`v2_dev_runtime._authorization_binds_to_snapshot`
→ `LiveAnalysisAuthorization`/`V2LiveConsent`). An available API key is never
implied consent; a changed source file invalidates the consent.

**Unbounded, but not unsafe.** `v2_provider_integration.dispatch_provider_requests`
treats `max_requests=None` as "run to the natural end of the finite, de-duplicated
work queue". The reliability safeguards are unaffected: the finite
`MAX_CONTENT_ATTEMPTS` per content identity, request/content deduplication,
canonical/durable reuse, controlled concurrency, cooperative cancellation and the
durable exactly-once result commitment all still bound the work.

**Measured cost.** `V2DevReport` reports `provider_usage` (tokens, images,
external requests, content reuse) and a conservative peak/cache-miss
`estimated_cost_usd`; both are recorded on the run's analysis-mode event and
surfaced in the review contract (`analysis_mode.v2`). They are *reported*, never
enforced as a project cap.

**Shell enforcement.** `desktop/src-tauri/src/v2_consent.rs` owns the per-project
`V2ConsentStore` (content-bound, no secrets). `start_analysis` requires a recorded
consent bound to the project's current content identity **and** a resolvable
credential when a live request is requested; the consent document travels through
the bridge environment (`Bridge::with_v2_live_consent`), never argv. Granting and
revoking consent are available in the installed release as well as in the DEV
application; the GUI shows a live-consent block that names the transmitted
material (whole-page overview and/or bounded localized crops of the approved
pages) and states that the original PDFs and project database stay local. In the
installed release the application decides automatically whether a justified
region is read: a valid consent means the planner's necessary follow-ups are
dispatched, and no consent means the native review runs with an explicit
disclosure that AI was skipped. A live consent and an offline fixture remain
mutually exclusive (no silent fallback).

**Boundary retained.** The development `--live-provider module:attr` and
offline-fixture seams remain DEV-only; the installed release refuses them even if
a local process supplies one. Production admits only the shipped DeepSeek adapter
under a valid content-bound consent.
See [`PHASE15_LIVE_V2_DESKTOP_INTEGRATION_REPORT.md`](PHASE15_LIVE_V2_DESKTOP_INTEGRATION_REPORT.md).

## 18. V2 real cross-drawing comparison persistence

The completed 116-drawing V2 acceptance run exposed a gap between *performing* a
deterministic cross-drawing comparison and *persisting/exposing* it. The planner
had scheduled one relationship requirement per stored edge (301), the specialist
had computed equalities and conflicts, but only conflict candidates were mirrored:
equal outcomes (including the proven `+41.10_TS.10` tagged-level equalities) left
no durable record, and the review contract reported zero comparisons.

The corrected path is:

1. **Eligibility** - `SkillRouter` consults the comparable
   `(element, property, direction)` slots projected by `build_skill_contexts`.
   A paired skill with `requires_shared_subject` (currently
   `dimension_consistency`) is scheduled only when both endpoints share at least
   one slot. An edge alone is *eligibility for investigation*, not comparability.
2. **Execution** - the relationship dimension executor returns explicit
   `pair_comparison` observations for equal, conflicting, incompatible and refused
   attempts. Each carries both source anchors (page, drawing identifier, pdf x/y,
   raw/normalised value, unit, basis, datum, evidence text) and the evidence
   authority (`verified_native` or `ai_supported_candidate`).
3. **Persistence** - `bim_engine/v2_comparison.py` writes the records through the
   canonical `visual_comparisons` store
   (`comparison_kind='v2_dimension_consistency'`) exactly once per deterministic
   comparison key. Equal records stay comparisons; only a supported conflict feeds
   the existing advisory candidate/finding path.
4. **Lifecycle** - the V2 orchestration row moves `planned -> running` and then to
   `completed` / `insufficient` / `cancelled` / `error`. A technically completed
   pass with unresolved mandatory questions is `insufficient`; the materialized
   visual run records `completed_at`.
5. **Questions** - the complete question set is persisted in `v2_questions`
   (bounded previews may remain in events, but the canonical list is complete).
6. **Visibility** - `review_contract` exposes the V2 materialization run id, the
   comparison records and their two-sided evidence, the persisted observation
   count, pair coverage (candidate/planned/compared/refused/unexamined/not
   eligible) and the full question ledger. Each comparison item additionally
   carries drawing identifiers, page indices and PDF rel paths, raw/normalised
   readings, unit/unit basis, datum, basis, approximate flags and the canonical
   `EvidenceSide` objects used by the drawing workspace. Results renders them in
   a dedicated, filterable/paged section that keeps equal, different,
   not-comparable and raw-model observations distinct and never turns equality
   into a finding; the Project page derives the V2 comparison stage from this
   persisted coverage (V1 projects keep the legacy stage). `report_pdf` renders
   the same outcomes separately from findings with both drawing identities,
   values and units, basis/datum, page/point evidence and human-verification
   caveats, and marks incomplete coverage truthfully.

The relationship graph's candidate count is not the comparison count. A pair with
no shared comparable subject is reported as **not eligible**, never as examined or
as evidence of agreement.

**Comparison-run provenance is separate from AI dispatch.** A canonical V2
materialization run is exposed as `v2_visual_run_id`; a deterministic-only pass
leaves that field `null`. The durable container that actually holds the
comparison rows is exposed as `comparison_materialization_run_id`; the full set
of containers is `comparison_materialization_run_ids`, and
`comparison_materialization_deterministic` is true only when every container is
deterministic. `comparison_materialization_deterministic_run_ids` names the
deterministic subset, so a mixed run still states which rows imply no provider
read. When the comparison container(s) differ from the canonical visual run, the
contract adds an explicit note: deterministic containers say no external AI
visual read is implied, while any other container only reports the storage
identity and leaves provider/live provenance to the separate fields.
This is a naming/semantics correction, not a new provider path.

In Results, textual authority and coordinate precision are separate badges:
`Native texti` / `AI-studningur` describes how the value was read, while
`Áætluð staðsetning` / `Punktstaðsetning` is derived only from the recorded
location status/rect/point. A native point-only anchor therefore never reads as
an "unverified reading", and the AI-support warning is driven by the reading's
model/non-corroborated provenance (V1 or V2), never by coordinate precision.
Comparison filters are scoped to the selected project: they survive ordinary
navigation and in-project refreshes, and reset only when `selectedProjectId`
changes.
