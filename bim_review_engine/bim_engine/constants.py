"""Shared constants for the BIM drawing ingestion engine.

These values are deliberately explicit and stable. Downstream phases (Phase 2+)
may add to them, but Phase 1 code must never silently reinterpret them.
"""

from __future__ import annotations

ENGINE_NAME = "bim_review_engine"
ENGINE_VERSION = "0.4.0"

# Bump when the on-disk schema changes. Migrations live in storage.py.
# v1 = Phase 1 PDF ingestion/extraction.
# v2 = Phase 2 drawing identity, spatial grouping, markers, references, graph.
# v3 = Phase 3 discrepancy detection: rule definitions, detection runs, rule
#      evaluation coverage, finding candidates, finding evidence/groups.
# v4 = Phase 4 visual AI analysis: visual runs/tasks/renders/observations,
#      model-response diagnostics, candidate assessments, visually discovered
#      findings, cross-drawing visual comparisons, usage/cost and coverage.
# v5 = Phase 4B.1 hardening: additive `visual_regions` table tracking
#      higher-resolution re-inspection regions (required/resolved/unreadable).
# v6 = Phase 4C.1 comparison reliability: additive columns on
#      `visual_comparisons` (deterministic outcome, disagreement status,
#      comparison type, rule version) and `visual_symbols` (validation status);
#      no prior table is altered or dropped.
# v7 = Phase 4D.1 crop-aware comparison: additive columns on
#      `visual_observations` (structured element/property/value/unit/datum so a
#      per-side observation can be persisted and reused) and on
#      `visual_comparisons` (completeness/state, source/target observation ids,
#      bounded-follow-up flag). No prior table is altered or dropped.
# v8 = Phase 5C human review workflow: additive `review_revision` counter on
#      `findings` and `visual_findings` (optimistic concurrency) plus an
#      append-only `review_events` audit table that records every human review
#      decision. No prior table/column is altered, dropped or rewritten and no
#      existing review data is touched by the migration.
# v10 = element-bound dimension geometry: additive `page_geometry` (compact
#      vector primitives needed to bind printed dimension chains to physical
#      footprints) and `dimension_chains` (deterministic tagged-chain evidence).
#      No prior table/column is altered or dropped.
# v11 = spatial candidate audit: additive `dimension_candidates` (validated,
#      ambiguous and refused mark/footprint/chain evidence). No prior table,
#      column or row is altered, dropped or rewritten.
# v12 = general dimension-annotation evidence: additive `dimension_annotations`
#      (printed value + reconstructed line/terminations + scale check +
#      alternatives + optional geometric association / printed-note binding).
#      It never writes a comparison and never alters a prior row.
# v13 (Phase 19): drawing-view/scale evidence + unit and dimension semantics.
#      Purely additive: a new drawing_views table and nullable/defaulted
#      annotation columns. Historical v12 evidence is preserved verbatim.
# v14 (Stage 1 offline OCR foundation): additive `ocr_runs`, `ocr_regions`,
#      `ocr_lines`, `ocr_hypotheses`, `ocr_cache` and `analysis_completeness`
#      tables. OCR observations are raw evidence in dedicated tables; native
#      `text_spans` and every historical row are untouched. The default V1/V2
#      pipeline does not read or write these tables while the OCR feature flag
#      is OFF.
# v15 (Stage 3 remediation): additive run-scoped read-coverage table and
#      generation columns. `analysis_run_completeness` is keyed by analysis run
#      so a later run can never reinterpret an earlier run's coverage. OCR
#      region rows carry a stable plan/model/render `generation_id`; superseded
#      regions remain auditable but are excluded from current coverage. The
#      detection run records its deduplicated selected rule set. Every prior
#      table and row is preserved.
# v16 (Stage 3 correctness/performance closure): additive coverage-pass
#      history, an explicit identity-applicability dimension, and recorded
#      blank-region inspection. A pass id distinguishes the current
#      re-index/re-analysis pass from earlier passes of the same analysis run;
#      the v15 run-scoped table remains the current-row pointer and every pass
#      row is appended to an immutable history table. OCR regions record
#      whether the local blank/text pre-check inspected them. Every prior table
#      and row is preserved.
# v17 (Stage 3 narrow closure): additive `identity_snapshot_json` on the
#      run-scoped and pass-scoped coverage rows. The live `drawing_identities`
#      row is replaced on re-index, so a pass-scoped snapshot preserves the
#      identity and provenance that each pass actually interpreted. Historical
#      v16 rows keep NULL and are handled by the documented compatibility path;
#      no prior row is rewritten.
# v18 (Offline Core 2 universal input accountability): additive `run_inputs`
#      (one durable row per selected input occurrence, including unsupported,
#      unreadable, corrupt, encrypted and zero-page inputs) and
#      `run_input_pages` (per-occurrence mapping onto the existing shared
#      `run_pages` evidence). Identical content at different paths keeps a
#      distinct occurrence row while reusing the same page evidence; no prior
#      table, column or row is altered, dropped or reinterpreted.
# v19 (EV-15B bilingual engine text): additive `message_index` table mapping the
#      SHA-256 of an Icelandic finding/visual-finding text to the language-
#      independent message (catalogue key + params) that rendered it, so the
#      same stored finding can be shown in English. No prior table, column or
#      row is altered; historical findings have no row and render Icelandic.
SCHEMA_VERSION = 19

# Semantic version of the Phase 2 indexing rule-set. Bump this whenever the
# extraction/classification rules change: pages indexed under an older version
# are considered stale and can be regenerated without touching Phase 1 data.
# v2.3.0 adds the general dimension-annotation evidence layer (schema v12).
# Bumping the rule version makes every existing page pending again, so a
# migrated run is actually re-indexed and the new table is populated; otherwise
# the inspector would read an existing run that has no annotation rows.
# v2.4.0 adds the view-local scale/unit evidence layer (schema v13). Existing
# pages become pending so the installed inspector cannot read a v12 index as if
# it carried view evidence.
# v2.5.0 (Phase 21) corrects view-heading joining and adds competing printed
# scale declarations plus the printed-text placement tie-break. Existing pages
# become pending so a Phase 19/20 index is not presented as Phase 21 evidence
# under an unchanged rule version.
# Stage 2 native generalisation changes drawing-identity, title-block-region and
# reference-candidate interpretation. Existing pages indexed under 2.5.0 become
# pending so a Phase 21/Stage 1 index is never presented as Stage 2 evidence.
# v2.7.0 corrects the native stroke cut-off (0.283 pt production dimension
# chains are now preserved) and the general printed-dimension annotation
# producer (2.3.0: view-title mark context, callout/profile exclusion). Existing
# indexes must be re-queued or a user keeps rows produced by the old geometry and
# old annotation rules under an unchanged rule version.
# v2.7.1 (CORE-Q1) corrects the general printed-dimension measurement boundary:
# a dimension-line stroke that runs on past both extension lines no longer
# decides the measured span when the located termination geometry reproduces the
# printed value at the declared scale (dimension-annotation rule 2.7.0). Existing
# indexes must be re-queued so no page keeps a span measured from stroke ends.
# v2.7.2 (CORE-Q2) makes the printed-mark subject rule fail closed when more than
# one *different* printed element mark is admissible inside the same measured
# closed footprint. The nearest label is no longer promoted to a subject
# (dimension-annotation rule 2.8.0). Existing indexes must be re-queued so no page
# keeps a subject chosen from two competing marks.
# v2.7.3 (CORE-Q3) classifies a printed V-family identifier by its evidenced
# role: a V label structurally inside a recognised view heading (view-kind word
# plus a local scale declaration) is a view label, never an element mark
# (dimension-annotation rule 2.9.0). Existing indexes must be re-queued so no page
# keeps a view identifier promoted to a type-level subject.
# v2.7.4 (CORE-Q4) replaces the storage-order `[:12]` perpendicular candidate
# window used by the closed-footprint reconstruction with a geometric candidate
# rule: only strokes that reach a real closing stroke spanning the measured width
# can be an edge of a rectangle the four-side validator would accept. A hatched
# section can no longer hide a real footprint side (dimension-annotation rule
# 2.10.0). Every retained candidate is still validated by rectangle_at, so no
# containment, scale or ambiguity rule is relaxed. Existing indexes must be
# re-queued so no page keeps a footprint lost to candidate ordering.
# 2.7.5 re-queues pages for the GENERALIZATION-2 layout-adaptive drawing-number
# extraction (field-context grammars, ambiguous label resolution, value-slot
# adaptation and prose guard).
# 2.9.0 re-queues pages for GENERALIZATION-3F: the raster OCR plan evaluates the
# page-oriented quarter-turn pair first and escalates only for a weak stage, and
# identity authority is restricted to the bounded title-block area (native text
# plus title-block-role OCR). The title-block prior set now covers both vertical
# halves of the right edge so a rotated scan's title block is no longer supplied
# only by body tiles.
# 2.9.8 re-queues pages for GENERALIZATION-4D: termination selection now ranks
# an extension line by its own anchor coordinate (the measured boundary) before
# the old centre/length tie-break, and the subject evidence layer adds the
# bounded leader-connected component-designation rule. Existing indexes must
# re-queue so persisted termination evidence and stage-E subjects are rebuilt
# under the corrected rule. No schema, comparator, provider or OCR-model change.
# 2.9.10 re-queues pages for GENERALIZATION-4F: an admitted printed callout's
# native pointer is localized to source drawing geometry, and persisted stage-F
# evidence distinguishes region/assembly context from a same-instance subject.
# Existing indexes must re-queue so the source-pointer evidence is rebuilt; no
# schema, comparator, provider, OCR-model or installed-data change.
# 2.9.11 re-queues pages for ADAPTIVE ENGINE-2A: an admitted grid-axis span now
# carries a value-independent measurement subject. Existing indexes must
# re-queue so the additive subject evidence is rebuilt; the annotation geometry,
# comparator, schema and comparison admission are unchanged.
# 2.9.12 re-queues pages for CONSTRUCTION REVIEW-4: native body-text drawing
# references in compact/prefixed identifier families (``P1 -11``, ``B1 036``,
# ``P0 000``, ``S-006``, ``B201``) are extracted after an explicit reference cue,
# and a sentence-ending period no longer hides a dotted reference. Existing
# indexes must re-queue so the references and their anchors are rebuilt; the
# comparator, schema and engineering comparison admission are unchanged.
# 2.9.13 re-queues pages for CONSTRUCTION REVIEW-15: scale recognition now also
# accepts imperial architectural scales (``1/8" = 1'-0"``) through the shared
# ``scale_convention`` parser. Existing indexes must re-queue so view/annotation
# scale evidence is rebuilt; the metric ratio path, comparator, schema and
# engineering comparison admission are unchanged. Length-measurement output on
# metric drawings is unchanged because the parser returns the same integers.
# 2.9.14 re-queues pages for CONSTRUCTION REVIEW-16: the dimension-annotation
# candidate gate now admits any printed text the unified ``engineering_quantity``
# parser classifies as a linear length (metric values with an explicit unit and
# imperial feet-and-inches notation), normalised to exact millimetres, instead of
# only bare 2-5 digit integers. Persisted annotations are rebuilt; the comparator,
# schema and comparison-admission rules are unchanged, and bare-integer metric
# output is unchanged.
# 2.9.15 adds the CONSTRUCTION REVIEW-17 native feature-line span subject
# evidence. Existing indexes are re-queued so every supported annotation is
# re-examined for a value-independent feature pair.
# 2.9.16 (CONSTRUCTION REVIEW-18) fixes which parallel dimension line a printed
# value labels: an independently unambiguous text placement now outranks the
# scale-agreement bonus, so changing the printed number can no longer select a
# different nearby line and measured extent. Existing indexes are re-queued so
# no page keeps a geometry selected by the printed value.
# 2.9.18 (CONSTRUCTION REVIEW-21) recognises a complete printed scale label
# that carries an explicit cue prefix (``SCALE: 1/4" = 1'-0"``). Existing
# indexes are re-queued so a page whose scale was previously unresolved is
# re-evaluated; the metric label path and every comparison rule are unchanged.
# 2.9.20 (EV-9A-F) is a references change: reference extraction now also rejects
# a token after a documented non-drawing field label and a token that a later
# drawing cue cannot target (blank placeholder, no cue before the token). The
# reference/marker rows are built during indexing, so existing indexes are
# re-queued and their references and anchors are rebuilt; the comparator, schema
# and comparison admission are unchanged.
# 2.9.21 (EV-11A) is a references change: a series mention and a printed
# date/time stamp are no longer extracted as single-sheet references. Existing
# indexes are re-queued and their references rebuilt; schema and comparison
# admission are unchanged.
# 2.9.22 (EV-9F) adds the file-level sheet-number guard: once a set is fully
# indexed, a persisted sheet number that repeats as a per-file constant or
# equals the page's project number is marked in the identity evidence and is
# not used as a sheet number by reference resolution or the cross-sheet rules.
# Existing indexes are re-queued so their evidence and resolutions are rebuilt;
# the identifier columns, schema and comparison admission are unchanged.
# 2.9.23 (EV-15B-7) changes scanned-sheet identity: the OCR title-block priors
# start at half the page width (a long identifier is no longer clipped), the
# OCR result score prefers the reading in which the identifier follows its
# label, a rotated scan's vertical text takes its stored axis (sign resolved
# from the title-block layout), and a scan whose title-block crop gave no
# qualified identity is retried once from the body-tile reads. Existing indexes
# are re-queued; schema and comparison admission are unchanged.
INDEX_RULE_VERSION = "2.9.23"

# Semantic version of the Phase 3 discrepancy rule-set. Findings are considered
# stale when the rule-set version changes; the audit trail of what was evaluated
# is preserved per detection pass.
# 3.3.0 adds R-I1: a supported dimension over the same closed footprint, view,
# orientation and explicit scale must not carry two different printed values.
# 3.4.0 changes R-D1 only: body-text printed references in compact/prefixed
# identifier families are classified by their printed drawing series instead of
# being treated as external. Other rules and their identity are unchanged.
# 3.6.0 adds R-J1: a consecutive termination-bounded dimension chain must sum to
# its parallel overall dimension. The chain relationship is established from
# dimension lines, terminations, view and scale, never from the printed values.
# 3.10.0 corrects R-J4 independence: two printed scale cohorts on one page are
# not two independent views. Same-page readings collapse to one representative,
# a disagreement refuses the claim, and the projection reports distinct claims
# separately from raw page-pair observations. Other rules are unchanged.
# 3.11.0 (CONSTRUCTION REVIEW-17) lets the millimetre dimension-chain and
# duplicate-extent arithmetic checks consume CR16's exact normalised imperial
# quantities (``explicit_imperial_value_notation``) as well as metric ones.
# 3.18.0 (EV-11A) changes R-D1 only: a foreign-prefix typo needs both prefixes to
# be at least four characters and one edit apart, and R-D1 is
# ``insufficient_evidence`` instead of clean when no collection identity exists.
# 3.19.2 (EV-14F) changes R-E1 only: two or more unread-project pages of one
# printed number are reported once, unscoped, instead of once per project group.
# 3.19.3 (EV-15B-8J) carries R-J3 (opening schedule 1.1.0) and R-J4 (opening
# property 1.1.0), whose page identity now reads the identity guard's effective
# view; no rule logic changed.
RULE_SET_VERSION = "3.19.3"

# Semantic version of the generalized measurement-subject representation
# (ADAPTIVE ENGINE-2A / CONSTRUCTION REVIEW-17). It describes subject evidence
# that is independent of a closed object footprint; a change to the representation
# or its identity rule is a new version. 1.1.0 adds the native feature-line span
# class. It is not comparison or finding authority.
MEASUREMENT_SUBJECT_VERSION = "1.3.0"

# ---------------------------------------------------------------------------
# Run lifecycle states
# ---------------------------------------------------------------------------
RUN_CREATED = "created"          # row created, nothing scanned yet
RUN_DISCOVERED = "discovered"    # manifest written, extraction not started
RUN_RUNNING = "running"          # a worker is actively processing the run
# The run has no live worker and did not finish. These states are intentionally
# distinct from ``running`` so a stopped/crashed/partially processed run is
# never presented as still active, and from ``completed`` so an interrupted
# inventory can never be reported as a finished analysis.
RUN_STOPPED = "stopped"          # operator stopped the job
RUN_INTERRUPTED = "interrupted"  # worker/app terminated unexpectedly
RUN_PARTIAL = "partial"          # job ended cleanly but work remains (limits)
RUN_COMPLETED = "completed"      # all pages reached a terminal state, no failures
RUN_FAILED = "failed"            # finished but with failures / invalidated input

RUN_TERMINAL_STATES = (RUN_COMPLETED, RUN_FAILED)
# States from which a deliberate Full Review may continue the same run.
RUN_CONTINUABLE_STATES = (
    RUN_CREATED,
    RUN_DISCOVERED,
    RUN_RUNNING,
    RUN_STOPPED,
    RUN_INTERRUPTED,
    RUN_PARTIAL,
)

# ---------------------------------------------------------------------------
# Per-run file states (run_files.status)
# ---------------------------------------------------------------------------
FILE_DISCOVERED = "discovered"   # hashed, source identity recorded
FILE_PENDING = "pending"         # awaiting page work
FILE_PROCESSING = "processing"   # currently being read
FILE_EXTRACTED = "extracted"     # every page reached a terminal state
FILE_FAILED = "failed"           # unreadable / unsupported / corrupt
FILE_CHANGED = "changed"         # bytes changed after discovery (invalidated)
FILE_UNREADABLE = "unreadable"   # could not even be hashed

# ---------------------------------------------------------------------------
# Per-page extraction states (pages / run_pages status)
# ---------------------------------------------------------------------------
PAGE_PENDING = "pending"
PAGE_PROCESSING = "processing"
PAGE_EXTRACTED = "extracted"
PAGE_ALTERNATIVE_REQUIRED = "alternative_required"
PAGE_FAILED = "failed"

PAGE_TERMINAL_STATES = (PAGE_EXTRACTED, PAGE_ALTERNATIVE_REQUIRED, PAGE_FAILED)
PAGE_INCOMPLETE_STATES = (PAGE_PENDING, PAGE_PROCESSING)

# Pages with fewer than this many native characters are treated as drawings
# that will require alternative/visual processing in a later phase. They are
# still stored successfully (whatever text exists is preserved).
MIN_NATIVE_TEXT_CHARS = 20

# ---------------------------------------------------------------------------
# Phase 2 indexing states (index_states.status)
# ---------------------------------------------------------------------------
INDEX_PENDING = "pending"
INDEX_PROCESSING = "processing"
INDEX_INDEXED = "indexed"
INDEX_FAILED = "failed"
INDEX_TERMINAL_STATES = (INDEX_INDEXED, INDEX_FAILED)

# ---------------------------------------------------------------------------
# Reference classification. These are *context* labels, never engineering
# verdicts. A reference being unresolved is not a discrepancy.
# ---------------------------------------------------------------------------
REF_TITLE_BLOCK = "title_block_identity"   # the sheet's own printed number
REF_CALLOUT = "callout_target"             # marker glyph + target drawing no.
REF_NOTE = "note_reference"                # number embedded in prose/notes
REF_BODY = "body_standalone"               # standalone number, no marker found
REF_REVISION = "revision_reference"        # number inside a revision table
REF_INVALID = "invalid"                    # looked like a reference, unusable

REF_TYPES = (
    REF_TITLE_BLOCK,
    REF_CALLOUT,
    REF_NOTE,
    REF_BODY,
    REF_REVISION,
    REF_INVALID,
)

# Reference resolution states. Order-independent; derived from stored evidence.
RESOLVED_UNIQUE = "resolved_unique"
RESOLVED_SELF = "resolved_self"
AMBIGUOUS = "ambiguous"
TARGET_ABSENT = "target_absent"
INSUFFICIENT = "insufficient"
INVALID = "invalid"

RESOLUTION_STATES = (
    RESOLVED_UNIQUE,
    RESOLVED_SELF,
    AMBIGUOUS,
    TARGET_ABSENT,
    INSUFFICIENT,
    INVALID,
)

# Marker kinds. "unknown" is an honest default; we never invent a kind.
MARKER_SECTION = "section"
MARKER_DETAIL = "detail"
MARKER_ELEVATION = "elevation"
MARKER_VIEW = "view"
MARKER_UNKNOWN = "unknown"

MARKER_KINDS = (
    MARKER_SECTION,
    MARKER_DETAIL,
    MARKER_ELEVATION,
    MARKER_VIEW,
    MARKER_UNKNOWN,
)

# Relationship edge types.
EDGE_DRAWING_REFERENCES = "drawing_references_drawing"  # callout: A -> B
EDGE_DRAWING_MENTIONS = "drawing_mentions_drawing"       # note/body: A -> B
EDGE_MARKER_POINTS_TO = "marker_points_to_drawing"
EDGE_MARKER_BELONGS_TO = "marker_belongs_to_drawing"
EDGE_IDENTITY_OF_PAGE = "identity_of_page"
EDGE_SELF_REFERENCE = "drawing_self_reference"
# Two drawings carry the same explicit element mark (for example a column type
# S2) *and* a deterministic, source-bound dimension for that mark. This is a
# type-level relationship: it permits comparing a marked element's property, not
# asserting that two physical instances are the same object.
EDGE_SHARED_ELEMENT_MARK = "shared_element_mark"

# Edge basis: how strong the evidence is. "confirmed" is reserved for links
# proven by exact identity match *and* an explicit callout; a mere number match
# is "inferred".
EDGE_DIRECT = "direct"
EDGE_INFERRED = "inferred"
EDGE_CONFIRMED = "confirmed"
# A shared explicit element mark, bound to geometry on both sheets. It is
# resolved only for the property that carries the mark, never for arbitrary text
# that merely mentions the mark.
EDGE_ELEMENT_MARK = "element_mark"

EDGE_BASES = (EDGE_DIRECT, EDGE_INFERRED, EDGE_CONFIRMED, EDGE_ELEMENT_MARK)

# Identity agreement between filename and title-block sources.
IDENT_AGREE = "agree"
IDENT_DISAGREE = "disagree"
IDENT_FILENAME_ONLY = "filename_only"
IDENT_TITLEBLOCK_ONLY = "titleblock_only"
IDENT_NONE = "none"

# ---------------------------------------------------------------------------
# Error stages (processing_errors.stage)
# ---------------------------------------------------------------------------
STAGE_DISCOVERY = "discovery"
STAGE_OPEN = "open"
STAGE_PAGE = "page_extract"
STAGE_STORAGE = "storage"

# Coordinate system documented on every page record. PyMuPDF/fitz uses a
# top-left origin with y increasing downward, measured in PDF points.
COORD_ORIGIN_TOPLEFT = "top-left"
COORD_UNIT_PT = "pt"

# Source PDFs are matched case-insensitively (Windows-hosted collections).
PDF_GLOB = "*.pdf"

# ---------------------------------------------------------------------------
# Phase 3 â€” discrepancy detection
#
# Detection outcomes are stored separately from extraction/index status. A rule
# may evaluate zero usable records; that must never be reported as coverage.
# ---------------------------------------------------------------------------

# Rule evaluation outcomes (rule_evaluations.outcome).
EVAL_CLEAN = "evaluated_clean"            # evaluated, no discrepancy detected
EVAL_CANDIDATE = "candidate_detected"     # candidate discrepancy detected
EVAL_NOT_APPLICABLE = "not_applicable"    # rule cannot apply to this scope
EVAL_INSUFFICIENT = "insufficient_evidence"  # evidence too weak to decide
EVAL_DEFERRED_VISUAL = "deferred_visual"  # requires visual/AI interpretation
EVAL_FAILED = "evaluation_failed"         # the rule raised while evaluating

EVALUATION_STATES = (
    EVAL_CLEAN,
    EVAL_CANDIDATE,
    EVAL_NOT_APPLICABLE,
    EVAL_INSUFFICIENT,
    EVAL_DEFERRED_VISUAL,
    EVAL_FAILED,
)

# Evidence confidence (how strongly the stored data supports a finding). This is
# deliberately separate from engineering severity.
CONF_VERIFIED = "verified_contradiction"   # machine-proven logical contradiction
CONF_STRONG = "strong_candidate"           # strong candidate, needs engineering confirmation
CONF_POSSIBLE = "possible_inconsistency"   # possible inconsistency
CONF_INSUFFICIENT = "insufficient_evidence"
CONF_VISUAL = "requires_visual_review"
# A documented revision change: both native readings and the explicit
# revision relationship are deterministic facts, but whether the change is an
# intentional design evolution or a transcription error requires human review.
# It is deliberately distinct from "possible inconsistency" so an ordinary
# revision is not counted or worded as an engineering defect.
CONF_REVISION_CHANGE = "revision_change"

CONFIDENCE_LEVELS = (
    CONF_VERIFIED,
    CONF_STRONG,
    CONF_POSSIBLE,
    CONF_INSUFFICIENT,
    CONF_VISUAL,
    CONF_REVISION_CHANGE,
)

# Engineering severity (how important the issue could be if confirmed). Never
# inferred from parsing confidence.
SEV_CRITICAL = "critical"
SEV_WARNING = "warning"
SEV_INQUIRY = "inquiry"

SEVERITY_LEVELS = (SEV_CRITICAL, SEV_WARNING, SEV_INQUIRY)

# Finding categories (rule groups).
CAT_IDENTITY = "conflicting_drawing_identity"
CAT_MARKER_TARGET = "conflicting_marker_target"
CAT_SECTION_DETAIL = "inconsistent_section_detail_identity"
CAT_UNRESOLVED = "missing_or_unresolved_target"
CAT_DUPLICATE = "unexpected_duplicate_identifier"
CAT_RELATIONSHIP = "broken_or_conflicting_relationship"
CAT_NUMBERING = "numbering_reference_consistency"
CAT_SET = "drawing_set_consistency"
#: CR6: an OCR-observed printed reference that needs reviewer confirmation. It is
#: documentary coordination, never an engineering defect, comparison or a
#: confirmed missing drawing.
CAT_OCR_DOCUMENTARY = "ocr_documentary_coordination"
#: CR7: a consecutive dimension chain whose printed segments do not sum to the
#: printed overall dimension. Arithmetic consistency evidence, not a confirmed
#: design defect.
CAT_DIMENSION_CHAIN = "dimension_chain_integrity"
#: CR8: a foundation-plan occurrence whose plan footprint differs from the
#: dedicated foundation type drawing. Type-level coordination evidence, not a
#: confirmed design defect and not a physical-instance identity.
CAT_FOUNDATION_PAD = "foundation_type_consistency"
#: CR10: a printed door/window type is referenced on a plan/elevation but is not
#: defined by the project's door/window schedule. Type-level documentary
#: coordination evidence, never a confirmed design defect and never a
#: physical-instance identity.
CAT_OPENING_SCHEDULE = "opening_schedule_consistency"
#: CR11: the same printed door/window type carries a different measured width or
#: height in two independently identified views within one compatible
#: measurement basis. Type-level property coordination evidence, never a
#: confirmed design defect and never a physical-instance identity.
CAT_OPENING_PROPERTY = "opening_property_consistency"
#: CR30: the same storey level (rank-aligned `GK` floor-level set) carries a
#: different printed elevation on two independently identified drawings of one
#: set/series. Type-level cross-drawing coordination evidence, never a confirmed
#: design defect, never a revision chronology and never a physical-instance
#: identity.
CAT_LEVEL_CONSISTENCY = "level_elevation_consistency"
#: EV-3C: exactly one member of a geometry-qualified dimension chain has a
#: printed value that contradicts its own drawn length, while every other member
#: and the overall agree with the geometry. Advisory consistency evidence, never
#: a confirmed design defect and never a statement of which value is correct.
CAT_DIMENSION_CHAIN_MEMBER = "dimension_chain_member_contradiction"

CATEGORIES = (
    CAT_IDENTITY,
    CAT_MARKER_TARGET,
    CAT_SECTION_DETAIL,
    CAT_UNRESOLVED,
    CAT_DUPLICATE,
    CAT_RELATIONSHIP,
    CAT_NUMBERING,
    CAT_SET,
    CAT_OCR_DOCUMENTARY,
    CAT_DIMENSION_CHAIN,
    CAT_FOUNDATION_PAD,
    CAT_OPENING_SCHEDULE,
    CAT_OPENING_PROPERTY,
    CAT_LEVEL_CONSISTENCY,
    CAT_DIMENSION_CHAIN_MEMBER,
)

# Machine vs human state. A finding is never "human confirmed" without an
# explicit review action recorded in the database.
MACHINE_DETECTED = "machine_detected"

REVIEW_UNREVIEWED = "unreviewed"
REVIEW_OPEN = "open"
REVIEW_ACCEPTED = "accepted"
REVIEW_REJECTED = "rejected"
REVIEW_RESOLVED = "resolved"
REVIEW_DEFERRED = "deferred"

REVIEW_STATUSES = (
    REVIEW_UNREVIEWED,
    REVIEW_OPEN,
    REVIEW_ACCEPTED,
    REVIEW_REJECTED,
    REVIEW_RESOLVED,
    REVIEW_DEFERRED,
)

# --- Phase 5C human review workflow ---------------------------------------
# The two finding namespaces a human can review. They share the review_status
# vocabulary above but live in different tables with independent integer id
# spaces, so a review write must always name the kind explicitly.
REVIEW_KIND_PHASE3 = "phase3_finding"
REVIEW_KIND_VISUAL = "visual_finding"
REVIEW_KINDS = (REVIEW_KIND_PHASE3, REVIEW_KIND_VISUAL)

# Every human review decision is recorded as an append-only event. `origin`
# states the provenance of the decision so a future enterprise identity layer
# can be distinguished from the local development identity.
REVIEW_ORIGIN_HUMAN_LOCAL = "human_reviewer_local"

# Bounds for the human explanation text (validated before any write).
REVIEW_NOTE_MAX_LEN = 4000

# Allowed human review-state transitions. Any non-identity move between two
# known review statuses is permitted: a reviewer may legitimately correct an
# earlier decision, and the append-only audit trail preserves the history rather
# than forbidding the correction. Identity moves are handled separately (a
# same-status edit is only accepted when the explanation changes).
REVIEW_TRANSITIONS: dict[str, tuple[str, ...]] = {
    REVIEW_UNREVIEWED: (
        REVIEW_OPEN, REVIEW_ACCEPTED, REVIEW_REJECTED, REVIEW_DEFERRED, REVIEW_RESOLVED,
    ),
    REVIEW_OPEN: (
        REVIEW_UNREVIEWED, REVIEW_ACCEPTED, REVIEW_REJECTED, REVIEW_DEFERRED, REVIEW_RESOLVED,
    ),
    REVIEW_ACCEPTED: (
        REVIEW_UNREVIEWED, REVIEW_OPEN, REVIEW_REJECTED, REVIEW_DEFERRED, REVIEW_RESOLVED,
    ),
    REVIEW_REJECTED: (
        REVIEW_UNREVIEWED, REVIEW_OPEN, REVIEW_ACCEPTED, REVIEW_DEFERRED, REVIEW_RESOLVED,
    ),
    REVIEW_DEFERRED: (
        REVIEW_UNREVIEWED, REVIEW_OPEN, REVIEW_ACCEPTED, REVIEW_REJECTED, REVIEW_RESOLVED,
    ),
    REVIEW_RESOLVED: (
        REVIEW_UNREVIEWED, REVIEW_OPEN, REVIEW_ACCEPTED, REVIEW_REJECTED, REVIEW_DEFERRED,
    ),
}

# Detection-pass lifecycle (detection_runs.status).
DET_RUNNING = "running"
DET_COMPLETED = "completed"
DET_FAILED = "completed_with_failures"

# Per-rule detection state (detection_states.status).
DET_RULE_PENDING = "pending"
DET_RULE_RUNNING = "running"
DET_RULE_COMPLETED = "completed"
DET_RULE_FAILED = "failed"

# Side of a comparison an evidence record belongs to.
SIDE_SOURCE = "source"
SIDE_TARGET = "target"
SIDE_CONTEXT = "context"

# How a drawing participates in a finding.
REL_SOURCE = "source"
REL_TARGET = "target"
REL_CONTEXT = "context"


# ---------------------------------------------------------------------------
# Phase 4 â€” visual AI analysis
#
# Visual analysis is a *separate, additive layer*. It never mutates Phase 1-3
# rows: observations, assessments and visually discovered findings are stored in
# their own tables, keyed by a content-derived fingerprint, so a later pass with
# a different model/prompt adds rows rather than overwriting earlier results.
# ---------------------------------------------------------------------------

# Semantic version of the visual prompt templates. Bump when a prompt changes.
# 4.2.0 adds the per-side structured-observation extraction prompt used by the
# crop-aware two-sided comparison path.
# 4.3.0 (Phase 4E.1) makes the observation vocabulary explicit: one observation
# per (element, property) slot, comparison_type declared only when the element
# and property are identified, and a cross-reference distinguished from a
# drawing's own title-block number.
# 4.4.0 (Phase 4E.3) requires a member mark and its immediately adjacent value to
# be emitted as ONE structured observation, canonicalises the property name, and
# asks for concise output so a dense sheet is not truncated.
# 5b.0 (Phase 5B) replaces the shared system instruction with a compact,
# explicitly versioned "Senior Structural & Construction Drawing Review
# Specialist" methodology (observation vs inference, uncertainty preservation).
# The response schemas, validators and deterministic comparison rules are
# unchanged, so this is a shared-instruction version bump only.
PROMPT_VERSION = "5b.0"

# Semantic version of the strict response schemas this engine validates against.
# 4.1.0 adds the structured observation fields (element/property/unit/datum) that
# the comparison layer persists and reuses.
# 4.2.0 (Phase 4E.1) adds the semantic-compatibility outcome and the split
# model/evidence disagreement classification.
# 4.3.0 (Phase 4E.3) adds the provider-normalized coordinate transform and the
# deterministic fragmented-observation consolidation + truncated-output salvage.
VISUAL_SCHEMA_VERSION = "4.3.0"

# Semantic version of the deterministic visual post-processing / fingerprinting
# rules (discovery, dedupe, evidence validation) and of the deterministic
# cross-observation comparison layer (Phase 4C.1 / 4D.1).
# 4.3.0 (Phase 4E.1) adds explicit semantic-compatibility decisions, compatible-
# pair selection and evidence-gated discovery qualification.
# 4.4.0 (Phase 4E.3) adds value-conflict evidence gating for the
# conflicting_dimension / conflicting_technical_note categories.
VISUAL_RULE_VERSION = "4.4.0"

# -- visual analysis runs (visual_runs.phase) -------------------------------
VIS_PHASE_DISCOVERY = "discovery"                # Pass A: per-page/region
VIS_PHASE_VERIFY = "candidate_verification"      # Phase 3 candidate reassessment
VIS_PHASE_COMPARE = "cross_comparison"           # Pass B: cross-drawing
VIS_PHASE_FULL = "full"                          # A, then B, then verification

VISUAL_PHASES = (
    VIS_PHASE_DISCOVERY,
    VIS_PHASE_VERIFY,
    VIS_PHASE_COMPARE,
    VIS_PHASE_FULL,
)

# -- visual run status (visual_runs.status) ---------------------------------
VIS_STATUS_PLANNED = "planned"
VIS_STATUS_RUNNING = "running"
VIS_STATUS_COMPLETED = "completed"
VIS_STATUS_COMPLETED_WITH_FAILURES = "completed_with_failures"
VIS_STATUS_BLOCKED = "blocked"        # no authorized provider available
VIS_STATUS_FAILED = "failed"
VIS_STATUS_CANCELLED = "cancelled"
# A cooperative Pause settles in-flight work and stops dispatching new tasks
# without ending the analysis: it is an honest, resumable, non-terminal state.
VIS_STATUS_PAUSED = "paused"
#: A user-initiated cooperative stop. Work already committed is preserved and
#: the remaining tasks stay pending/resumable; this is a durable terminal
#: *outcome* for the current process, not a failed analysis.
VIS_STATUS_STOPPED = "stopped"
#: The owning process disappeared (crash/kill) without a user stop. Also
#: resumable when a legitimate checkpoint remains; never presented as completed.
VIS_STATUS_INTERRUPTED = "interrupted"

VISUAL_RUN_TERMINAL = (
    VIS_STATUS_COMPLETED,
    VIS_STATUS_COMPLETED_WITH_FAILURES,
    VIS_STATUS_FAILED,
    VIS_STATUS_CANCELLED,
    VIS_STATUS_BLOCKED,
)

# -- visual task kinds (visual_tasks.task_kind) -----------------------------
VTASK_PAGE_OVERVIEW = "page_overview"        # full-sheet discovery
VTASK_REGION_DISCOVERY = "region_discovery"  # higher-resolution crop
VTASK_TILE = "tile"                          # one tile of a large sheet
VTASK_CANDIDATE_VERIFY = "candidate_verify"  # Phase 3 candidate verification
VTASK_CROSS_COMPARE = "cross_compare"        # source vs target comparison
# Phase 4D.1: extract structured observations for ONE side of a cross-drawing
# comparison so both sides are persisted independently and can be reused.
VTASK_OBSERVATION_EXTRACT = "observation_extract"

VISUAL_TASK_KINDS = (
    VTASK_PAGE_OVERVIEW,
    VTASK_REGION_DISCOVERY,
    VTASK_TILE,
    VTASK_CANDIDATE_VERIFY,
    VTASK_CROSS_COMPARE,
    VTASK_OBSERVATION_EXTRACT,
)

# -- visual task status (visual_tasks.status) -------------------------------
VTASK_PENDING = "pending"
VTASK_RUNNING = "running"
VTASK_COMPLETED = "completed"
VTASK_FAILED = "failed"
VTASK_SKIPPED = "skipped"       # planned but not run (e.g. budget/limit)
VTASK_CANCELLED = "cancelled"

VTASK_TERMINAL = (VTASK_COMPLETED, VTASK_FAILED, VTASK_SKIPPED, VTASK_CANCELLED)

# -- task-dependent output-token budgets ------------------------------------
# Complex visual reasoning (whole-sheet discovery, dense tiles) needs more
# headroom than simple extraction/verification; a single fixed budget either
# truncates thinking-mode reasoning or wastes tokens on trivial tasks. These are
# *configured* budgets, not provider maxima.
#
# Phase 4E.3: with thinking mode enabled the provider counts the reasoning tokens
# *inside* ``max_tokens``. Phase 4E.2 measured 3,300-4,200 reasoning tokens on the
# dense plan sheet, which consumed most of an 8,192 / 4,096 budget and truncated
# the structured JSON. These budgets therefore include explicit reasoning
# headroom on top of the JSON the task must return.
DEFAULT_MAX_OUTPUT_TOKENS = 12288
# Connectivity probes are a short, bounded extraction.
OUTPUT_TOKENS_SIMPLE = 512
OUTPUT_TOKENS_BY_TASK = {
    VTASK_PAGE_OVERVIEW: 12288,
    VTASK_TILE: 12288,
    VTASK_REGION_DISCOVERY: 12288,
    VTASK_CANDIDATE_VERIFY: 8192,
    VTASK_CROSS_COMPARE: 8192,
    VTASK_OBSERVATION_EXTRACT: 8192,
    "connectivity_check": OUTPUT_TOKENS_SIMPLE,
    # The connection probe is invoked as ``connection_check`` (see
    # ai_connection.CONNECTION_TASK_KIND); keep the key so the map is not
    # silently bypassed by a naming mismatch.
    "connection_check": OUTPUT_TOKENS_SIMPLE,
}

# Reasoning ("thinking") headroom, in output tokens, added *on top of* a task's
# answer budget when thinking is enabled. DeepSeek counts reasoning tokens
# *inside* ``max_tokens``, so a low explicit budget (e.g. a legacy 1024) would
# otherwise be consumed by reasoning before the structured JSON is emitted and
# the task would truncate. ``none`` disables thinking and reserves nothing.
REASONING_OUTPUT_HEADROOM_BY_EFFORT = {
    "none": 0,
    "low": 2048,
    "high": 4096,
    "max": 8192,
}

# -- provider-side normalization (DeepSeek vision guide, verified 2026-10-08) -
# Any image larger than roughly a 1300x1300 total-pixel budget is downscaled by
# the provider before inference. Effective label legibility therefore depends on
# this budget, not on the render dpi alone.
PROVIDER_NORMALIZE_MAX_PIXELS = 1300 * 1300     # ~1.69 Mpx
# Minimum *effective* label height (after provider resize) that is treated as
# readable for small engineering labels. Empirical threshold ~10-12 px.
MIN_EFFECTIVE_LABEL_PX = 11.0
# Fallback label height (pt) when the page has no measurable identifier text.
# The real collection uses ~9.45 pt (3.33 mm) in-drawing drawing numbers.
DEFAULT_LABEL_HEIGHT_PT = 9.45
DEFAULT_TILE_OVERLAP_PT = 36.0                  # ~12.7 mm bleed across tile edges

# -- page visual-coverage tracking ------------------------------------------
COVERAGE_FULL = "full"
COVERAGE_PARTIAL = "partial"
COVERAGE_NOT_COVERED = "not_covered"
COVERAGE_FAILED = "failed"
COVERAGE_INCOMPLETE = "incomplete_unreadable"

# Region resolution states (visual_regions.status)
REGION_REQUIRED = "required"
REGION_RESOLVED = "resolved"
REGION_UNREADABLE = "unreadable"
REGION_UNSUPPORTED = "unsupported"


# -- visual observation types (visual_observations.observation_type) --------
OBS_VIEW = "drawing_view"
OBS_SECTION_MARKER = "section_detail_marker"
OBS_VIEW_IDENTIFIER = "view_identifier"
OBS_CROSS_REFERENCE = "cross_reference"
OBS_DIMENSION = "dimension"
OBS_ELEVATION_MARKER = "elevation_marker"
OBS_MEMBER_ID = "structural_member_identifier"
OBS_MATERIAL = "material_annotation"
OBS_NOTE = "technical_note"
OBS_SYMBOL = "graphical_symbol"
OBS_TEXT = "visible_text"
OBS_POTENTIAL_INCONSISTENCY = "potential_inconsistency"

VISUAL_OBSERVATION_TYPES = (
    OBS_VIEW,
    OBS_SECTION_MARKER,
    OBS_VIEW_IDENTIFIER,
    OBS_CROSS_REFERENCE,
    OBS_DIMENSION,
    OBS_ELEVATION_MARKER,
    OBS_MEMBER_ID,
    OBS_MATERIAL,
    OBS_NOTE,
    OBS_SYMBOL,
    OBS_TEXT,
    OBS_POTENTIAL_INCONSISTENCY,
)

# -- observation / finding confidence vocabulary ----------------------------
VCONF_HIGH = "high"
VCONF_MEDIUM = "medium"
VCONF_LOW = "low"

VISUAL_CONFIDENCE_LEVELS = (VCONF_HIGH, VCONF_MEDIUM, VCONF_LOW)

# -- output validation status (visual_observations.validation_status) -------
VALID_OK = "validated"
VALID_APPROXIMATE = "validated_coordinate_approximate"
VALID_UNVERIFIED_REF = "unverified_target_reference"
# An identifier-like value the model presented as *read from the image* but that
# is not supported by the extracted source text or the manifest. Quarantined:
# retained for review but never allowed to become a finding.
VALID_QUARANTINED = "quarantined_unverified_identifier"
# Output that could not be trusted as complete (e.g. finish_reason=length).
VALID_INCOMPLETE = "incomplete_output"
VALID_REJECTED = "rejected"
VALID_SCHEMA_ERROR = "schema_error"

# Phase 4C.1 short-label hardening. A bare digit / 1-2 character marker /
# identifier fragment is only trusted when it has localized high-resolution
# evidence or native-text corroboration. Overview-only small text is never
# promoted to a trusted identifier.
VALID_SHORT_LABEL_SUPPORTED = "short_label_localized_supported"
VALID_OVERVIEW_ONLY_SMALL_TEXT = "overview_only_small_text"

# Phase 5H contextual-identifier hardening. A value the model emitted as a
# cross-drawing ``target_identifier`` that is actually a contextual annotation
# printed on the sheet â€” a view title, a scale label, or the project number â€”
# rather than another drawing's identifier. It is retained verbatim as an
# observation but is never a reference target and can never be materialised into
# a (missing-drawing / broken-relationship) finding.
VALID_CONTEXTUAL_LABEL = "contextual_label_not_reference"

# Statuses that must never be materialised into a finding.
VALID_UNTRUSTED = (
    VALID_QUARANTINED,
    VALID_OVERVIEW_ONLY_SMALL_TEXT,
    VALID_CONTEXTUAL_LABEL,
    VALID_REJECTED,
    VALID_SCHEMA_ERROR,
    VALID_INCOMPLETE,
)

VALIDATION_STATUSES = (
    VALID_OK,
    VALID_APPROXIMATE,
    VALID_UNVERIFIED_REF,
    VALID_QUARANTINED,
    VALID_SHORT_LABEL_SUPPORTED,
    VALID_OVERVIEW_ONLY_SMALL_TEXT,
    VALID_CONTEXTUAL_LABEL,
    VALID_INCOMPLETE,
    VALID_REJECTED,
    VALID_SCHEMA_ERROR,
)

# -- Phase 3 candidate visual assessment outcomes ---------------------------
ASSESS_CORROBORATED = "visually_corroborated_contradiction"
ASSESS_PLAUSIBLE = "plausible_discrepancy_needs_review"
ASSESS_LEGITIMATE = "legitimate_convention_no_discrepancy_supported"
ASSESS_INSUFFICIENT = "insufficient_visual_evidence"
ASSESS_UNABLE = "unable_to_evaluate"

ASSESSMENT_OUTCOMES = (
    ASSESS_CORROBORATED,
    ASSESS_PLAUSIBLE,
    ASSESS_LEGITIMATE,
    ASSESS_INSUFFICIENT,
    ASSESS_UNABLE,
)

# -- cross-drawing comparison outcome ---------------------------------------
CMP_CONSISTENT = "consistent"
CMP_CONTRADICTION = "contradiction"
CMP_INSUFFICIENT = "insufficient_evidence"
CMP_UNABLE = "unable_to_evaluate"

COMPARISON_OUTCOMES = (CMP_CONSISTENT, CMP_CONTRADICTION, CMP_INSUFFICIENT, CMP_UNABLE)

# -- Phase 4C.1 deterministic comparison layer ------------------------------
#
# The deterministic layer is *separate* from the model verdict. A difference is
# never by itself an engineering defect, and two unequal numbers are only a
# contradiction once comparability (same element, same property, compatible
# units/datum, valid evidence) has been established.
COMPARISON_TYPE_DRAWING_VIEW = "drawing_view_identifier"
COMPARISON_TYPE_REFERENCE_TARGET = "reference_target"
COMPARISON_TYPE_SECTION_DETAIL = "section_detail_identifier"
COMPARISON_TYPE_NUMERIC = "numeric_measurement"
COMPARISON_TYPE_ELEVATION = "elevation_level"

COMPARISON_TYPES = (
    COMPARISON_TYPE_DRAWING_VIEW,
    COMPARISON_TYPE_REFERENCE_TARGET,
    COMPARISON_TYPE_SECTION_DETAIL,
    COMPARISON_TYPE_NUMERIC,
    COMPARISON_TYPE_ELEVATION,
)

# Deterministic (machine) evaluation result of comparing two verified
# structured observations. Stored separately from any engineering approval.
DCMP_EQUAL = "equal_comparable"
DCMP_DIFFERENT = "different_comparable"
DCMP_NOT_COMPARABLE = "not_comparable"
DCMP_INSUFFICIENT = "insufficient_evidence"
DCMP_SOURCE_CONFLICT = "source_conflict"
DCMP_ERROR = "evaluation_error"

DETERMINISTIC_COMPARISON_OUTCOMES = (
    DCMP_EQUAL,
    DCMP_DIFFERENT,
    DCMP_NOT_COMPARABLE,
    DCMP_INSUFFICIENT,
    DCMP_SOURCE_CONFLICT,
    DCMP_ERROR,
)

# Cross-check between a model verdict and the deterministic comparison result.
#
# Phase 4E.1 splits the former single ``model_verdict_conflicts_with_evidence``
# bucket into two classifications that must not collapse into each other:
#
# * ``DISAGREE_MODEL_VS_EVIDENCE`` (class A) â€” the model's definite verdict
#   directly contradicts *verified, comparable* evidence (it claims consistency
#   over a verified difference, or a contradiction over verified equal values).
# * ``DISAGREE_UNSUPPORTED`` (class B) â€” the model makes a definite claim while
#   the evidence cannot establish comparability at all. This is an unsupported
#   conclusion that requires review; it is not proof that the model's claim is
#   false, so it is reported separately and never becomes a trusted link.
DISAGREE_AGREE = "model_verdict_agrees_with_evidence"
DISAGREE_MODEL_VS_EVIDENCE = "model_verdict_conflicts_with_evidence"
DISAGREE_UNSUPPORTED = "model_claim_unsupported_by_evidence"
DISAGREE_NOT_CROSS_CHECKED = "not_cross_checked"

VERDICT_DISAGREEMENT_STATES = (
    DISAGREE_AGREE,
    DISAGREE_MODEL_VS_EVIDENCE,
    DISAGREE_UNSUPPORTED,
    DISAGREE_NOT_CROSS_CHECKED,
)

# Phase 4E.1: the *separate* compatibility decision taken BEFORE any value
# comparison (visual_comparison.assess_compatibility). Only a COMPATIBLE pair may
# proceed to a deterministic value comparison; every other outcome is recorded
# with its reason instead of being coerced into comparable semantics.
COMPAT_COMPATIBLE = "compatible"
COMPAT_INCOMPATIBLE = "incompatible"
COMPAT_INSUFFICIENT_METADATA = "insufficient_metadata"
COMPAT_SOURCE_CONFLICT = "conflicting_source_evidence"
COMPAT_INVALID = "invalid_observation"

COMPATIBILITY_OUTCOMES = (
    COMPAT_COMPATIBLE,
    COMPAT_INCOMPATIBLE,
    COMPAT_INSUFFICIENT_METADATA,
    COMPAT_SOURCE_CONFLICT,
    COMPAT_INVALID,
)


# Phase 4D.1: the final, reportable comparison state. Derived from the
# deterministic outcome, the verdict cross-check and completeness â€” never from
# the model verdict alone. A numerical difference is never automatically a
# confirmed engineering discrepancy, hence "comparable_different" (not "defect").
CSTATE_COMPARABLE_EQUAL = "comparable_equal"
CSTATE_COMPARABLE_DIFFERENT = "comparable_different"
CSTATE_NOT_COMPARABLE = "not_comparable"
CSTATE_INSUFFICIENT = "insufficient_evidence"
CSTATE_SOURCE_CONFLICT = "conflicting_source_observations"
CSTATE_MODEL_CONFLICT = "model_verdict_conflicts_with_evidence"
CSTATE_UNSUPPORTED = "model_claim_unsupported"
CSTATE_INCOMPLETE = "incomplete_or_failed"

COMPARISON_STATES = (
    CSTATE_COMPARABLE_EQUAL,
    CSTATE_COMPARABLE_DIFFERENT,
    CSTATE_NOT_COMPARABLE,
    CSTATE_INSUFFICIENT,
    CSTATE_SOURCE_CONFLICT,
    CSTATE_MODEL_CONFLICT,
    CSTATE_UNSUPPORTED,
    CSTATE_INCOMPLETE,
)

# Side of a cross-drawing comparison a persisted structured observation belongs
# to (visual_observations.comparison_role).
CMP_ROLE_SOURCE = "source"
CMP_ROLE_TARGET = "target"

CMP_ROLES = (CMP_ROLE_SOURCE, CMP_ROLE_TARGET)

# Source-evidence strength levels for a structured observation. Only the first
# three can participate in a comparable pair; the rest are unsupported/uncertain.
OBS_EVIDENCE_LOCALIZED = "evidence_localized"          # high-res crop/tile + coords
OBS_EVIDENCE_SOURCE_TEXT = "evidence_source_text"      # corroborated by native text
OBS_EVIDENCE_VERIFIED = "evidence_verified"            # localized + source text
OBS_EVIDENCE_UNVERIFIED = "evidence_unverified"        # plausible but unsupported
OBS_EVIDENCE_QUARANTINED = "evidence_quarantined"      # fabricated/overview-only
OBS_EVIDENCE_INFERENCE = "evidence_model_inference"    # inference only

OBSERVATION_EVIDENCE_LEVELS = (
    OBS_EVIDENCE_LOCALIZED,
    OBS_EVIDENCE_SOURCE_TEXT,
    OBS_EVIDENCE_VERIFIED,
    OBS_EVIDENCE_UNVERIFIED,
    OBS_EVIDENCE_QUARANTINED,
    OBS_EVIDENCE_INFERENCE,
)

# Evidence levels strong enough to take part in a deterministic comparison.
OBSERVATION_COMPARABLE_EVIDENCE = (
    OBS_EVIDENCE_LOCALIZED,
    OBS_EVIDENCE_SOURCE_TEXT,
    OBS_EVIDENCE_VERIFIED,
)

# -- Phase 8 Engineering Skills --------------------------------------------
#
# A skill is a versioned, self-contained engineering-analysis capability with an
# explicit applicability contract, required context, a model instruction/output
# contract and deterministic validation rules. Skills are selected per drawing by
# the router; only applicable skills are scheduled. The skill identifier and
# version are persisted with every analysis record they produce so a historical
# result is never silently reinterpreted by a newer skill version.
SKILL_API_VERSION = "1.0.0"

# Dimension consistency: extract individual dimensions, normalise units, match
# comparable dimensions across related drawings and surface genuine numerical
# discrepancies as investigation *candidates* (never a confirmed defect).
SKILL_DIMENSION_CONSISTENCY = "dimension_consistency"
# 1.3.0 adds native concrete-cover specification notes as a distinct
# element-class property comparison family and hardens section-marker/axis
# identity. 1.4.0 scopes the family to the native ``Steypuhulur:`` note block
# and removes non-cover layer-thickness labels from the whitelist (see
# ``DIM_BASIS_NATIVE_SPECIFICATION``).
# 1.7.0 (CORE 3B) admits a narrowly proven cross-revision type-level pair and
# classifies a changed value as a revision change, not as a contradiction. The
# comparator and the V2 skill policy are unchanged; only the V1 admission and
# result classification changed.
SKILL_DIMENSION_CONSISTENCY_VERSION = "1.7.0"

# Evidence & finding validation: validate the evidentiary support for an AI or
# deterministic observation and classify it as a verified fact, an AI-supported
# candidate or an uncertain observation. A model can never validate its own
# unsupported claim by repeating it.
SKILL_EVIDENCE_VALIDATION = "evidence_finding_validation"
SKILL_EVIDENCE_VALIDATION_VERSION = "1.0.0"

# Canonical visual category for a dimension conflict candidate. It is already
# understood by the discovery qualification/dedupe vocabulary (CATEGORY_MAP) and
# is reported below `critical`; it is never an auto-confirmed engineering defect.
VCAT_DIMENSION_CONFLICT = "conflicting_dimension"
# A supported measurement change between two explicitly identified revisions of
# the same base drawing. It is a review question about design evolution, not a
# contradiction finding; it must never be labelled as a confirmed defect.
VCAT_REVISION_CHANGE = "revision_dimension_change"

# Dimension direction (a comparable dimension declares its measurement axis).
DIM_DIRECTION_HORIZONTAL = "horizontal"
DIM_DIRECTION_VERTICAL = "vertical"
DIM_DIRECTION_UNKNOWN = "unknown"
# A level/elevation annotation is neither a horizontal nor a vertical span.
DIM_DIRECTION_LEVEL = "level"
# A scalar specification (e.g. concrete cover) has no measurement orientation.
DIM_DIRECTION_NOT_APPLICABLE = "not_applicable"

# How a dimension observation was obtained (evidence provenance for the skill).
DIM_BASIS_NATIVE_AXIS_SPAN = "native_text_axis_span"
DIM_BASIS_NATIVE_MEASUREMENT = "native_text_measurement"
DIM_BASIS_NATIVE_LEVEL = "native_text_level_annotation"
# A native specification note declares a named element-class property (e.g.
# "UndirstÃ¶Ã°ur: 40 mm" concrete cover), not a dimension-line measurement.
DIM_BASIS_NATIVE_SPECIFICATION = "native_text_specification_note"
# A printed dimension chain bound to an explicit element mark and a closed
# footprint through dimension-line/extension-tick and leader geometry.
DIM_BASIS_NATIVE_TAGGED_CHAIN = "native_tagged_dimension_chain"
# Offline Core 1R: the *printed number* in an otherwise native tagged chain was
# recovered by local OCR. Every geometric gate (explicit mark, closed footprint,
# separate leader, dual-axis extension ticks, drawn-size/scale agreement,
# printed mm unit and element-class note) remains native and independent of the
# OCR confidence. This is a distinct basis so no consumer can mistake it for a
# fully native text reading.
DIM_BASIS_OCR_CORROBORATED_CHAIN = "ocr_corroborated_tagged_dimension_chain"
DIM_BASIS_MODEL_LOCALIZED = "model_localized_crop"

# Version of the deterministic tagged-dimension-chain extractor. A behavioural
# change requires a new version (never silently reinterpret historical chains).
# 2.0.0: indexed spatial geometry, solid/dashed footprints, arbitrary-length
#        printed chains, leader/edge disambiguation, nested-footprint refusal,
#        printed column-note element-class evidence and candidate audit.
# 2.1.0: the minimum retained solid stroke is 0.2 pt instead of 0.3 pt. Reference
#        production drawings print their dimension chains at exactly 0.283 pt;
#        the old cut-off discarded the real dimension line and left only the
#        heavier element edge as a candidate.
# 2.2.0: native vector geometry is preserved for /Rotate 90/180/270 pages in
#        the same stored CropBox frame as text. Chain orientation is classified
#        on the displayed sheet while every persisted coordinate and evidence
#        anchor remains in the stored frame. Geometry produced by 2.1.0 never
#        contains rotated-page chains and must be re-extracted.
TAGGED_DIMENSION_EXTRACTOR_VERSION = "2.2.0"

# Geometry captured by these older extractors is a *valid subset* of the current
# format (dashed strokes and extension ticks). It can still reproduce the S2
# family, but it cannot support solid-footprint generalization until the page is
# re-extracted. It is accepted explicitly, never silently reinterpreted as the
# complete current geometry.
LEGACY_TAGGED_GEOMETRY_VERSIONS = ("1.0.0",)

# Evidence & finding validation classification (skill:evidence_finding_validation).
EVID_VERIFIED_FACT = "verified_fact"
EVID_AI_SUPPORTED_CANDIDATE = "ai_supported_candidate"
EVID_UNCERTAIN_OBSERVATION = "uncertain_observation"
EVID_UNSUPPORTED = "unsupported_claim"

# -- provider kinds ---------------------------------------------------------
PROVIDER_NULL = "null"                      # refuses every call (default)
PROVIDER_SCRIPTED = "scripted_fixture"      # deterministic test/fixture backend
PROVIDER_OPENAI_COMPATIBLE = "openai_compatible"  # generic vision HTTP endpoint
PROVIDER_OLLAMA = "ollama"                  # local-only vision backend
PROVIDER_DEEPSEEK = "deepseek"              # direct official DeepSeek cloud API

# -- provider authorization -------------------------------------------------
AUTH_NOT_AUTHORIZED = "not_authorized"
AUTH_AUTHORIZED = "authorized"

# -- visual provider transport status (vision.VisionResponse) ---------------
VRESP_OK = "ok"
VRESP_ERROR = "error"
VRESP_TIMEOUT = "timeout"
VRESP_REFUSED = "refused"          # not authorized / not configured
VRESP_RATE_LIMITED = "rate_limited"
VRESP_INCOMPLETE = "incomplete"    # provider stopped early (finish_reason=length)

# Visual image cache directory name (under data_dir). Generated images never
# leave controlled local engine storage.
VISUAL_DIR_NAME = "visual"

