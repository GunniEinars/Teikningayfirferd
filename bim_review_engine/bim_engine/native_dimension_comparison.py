"""Stage 4B-2 — ordinary V1 reuse of the existing type-level comparison.

This module is an *integration adapter*, not a second comparison engine. It
does not parse a drawing, build geometry, re-extract a page or call a provider.
It reads the native tagged-dimension evidence that V1 already admitted at index
time, projects it through the existing
:func:`bim_engine.skill_dimension.native_tagged_dimension_observations` value
adapter, and calls the existing
:func:`bim_engine.skill_dimension.compare_dimension_pairs`.

Two boundaries are deliberately strict and fail closed:

* **Correspondence is type-level.** A comparison subject is the explicitly
  printed element mark (for example ``COLUMN TYPE S2``), the declared property
  (cross-section width/depth) and the measurement direction. The compared value
  is never part of the correspondence key, and no pair is admitted merely
  because two values happen to be equal.
* **The only admitted drawing relationship is an existing persisted
  ``shared_element_mark`` edge.** That edge was produced by V1 reconciliation
  from the same independent, validated mark/property evidence on both pages.

Revision/project/source comparability is established from existing title-block
and run evidence. Missing, ambiguous or differing revisions/projects refuse the
pair; they are never equated or invented. Refusals are persisted as performed
but not-comparable comparisons and are never turned into a finding.

An equal comparison is a completed comparison with no finding. A genuine
difference reuses the existing advisory candidate
(:func:`bim_engine.skill_dimension.build_dimension_candidate`) and the existing
``visual_findings`` admission/review store. It is explicitly labelled
type-level and never claims a physical-instance defect or a confirmed design
error.
"""

from __future__ import annotations

import json
import re
import time
from collections import Counter
from dataclasses import dataclass, replace
from types import SimpleNamespace
from typing import Any, Mapping

from .constants import (
    COMPARISON_TYPE_ELEVATION,
    COMPARISON_TYPE_NUMERIC,
    CONF_REVISION_CHANGE,
    INDEX_RULE_VERSION,
    CSTATE_COMPARABLE_DIFFERENT,
    CSTATE_COMPARABLE_EQUAL,
    CSTATE_NOT_COMPARABLE,
    DCMP_DIFFERENT,
    DCMP_EQUAL,
    DCMP_NOT_COMPARABLE,
    DIM_BASIS_MODEL_LOCALIZED,
    DIM_BASIS_NATIVE_TAGGED_CHAIN,
    DIM_BASIS_OCR_CORROBORATED_CHAIN,
    DIM_DIRECTION_HORIZONTAL,
    DIM_DIRECTION_VERTICAL,
    EDGE_DRAWING_MENTIONS,
    EDGE_DRAWING_REFERENCES,
    EDGE_SHARED_ELEMENT_MARK,
    IDENT_AGREE,
    IDENT_TITLEBLOCK_ONLY,
    PAGE_EXTRACTED,
    REF_CALLOUT,
    REF_NOTE,
    SCHEMA_VERSION,
    SEV_INQUIRY,
    SKILL_DIMENSION_CONSISTENCY,
    SKILL_DIMENSION_CONSISTENCY_VERSION,
    VALID_OK,
    VCAT_REVISION_CHANGE,
    VIS_STATUS_COMPLETED,
    VIS_STATUS_FAILED,
)
from .cross_drawing import build_cross_drawing_graph
from .identity import page_uid as make_page_uid
from .identity_guard import effective_identity
from .index_store import IndexStore, stable_hash
from .profiles import norm_identifier
from .skill_dimension import (
    DIM_BASIS_NATIVE_GENERAL_ANNOTATION,
    DimensionObservation,
    build_dimension_candidate,
    compare_dimension_pairs,
    dimension_subject,
    general_annotation_dimensions,
    native_tagged_dimension_observations,
)
from .storage import Database
from .tagged_dimensions import (
    ELEMENT_TYPE_COLUMN,
    PROPERTY_DEPTH,
    PROPERTY_WIDTH,
    TAGGED_DIMENSION_EXTRACTOR_VERSION,
    UNIT_BASIS_PRINTED_MM,
    chain_evidence_compatibility,
)
from .cross_view_comparison import (
    CROSS_VIEW_COMPARISON_VERSION,
    CROSS_VIEW_CORRESPONDENCE,
    CROSS_VIEW_SCOPE,
    build_cross_view_inputs,
    compare_cross_view,
)
from .duplicate_submission import (
    DUPLICATE_SUBMISSION_ADMISSION_REASON,
    DUPLICATE_SUBMISSION_BASIS,
    DUPLICATE_SUBMISSION_CALIBRATION,
    DUPLICATE_SUBMISSION_CORRESPONDENCE,
    DUPLICATE_SUBMISSION_GEOMETRY_TOLERANCE_PT,
    DUPLICATE_SUBMISSION_MATCHING_BASIS,
    DUPLICATE_SUBMISSION_MIN_STRUCTURAL_JACCARD,
    DUPLICATE_SUBMISSION_PROPERTY,
    DUPLICATE_SUBMISSION_SCOPE,
    DUPLICATE_SUBMISSION_STATUS_COMPLETED,
    DUPLICATE_SUBMISSION_STATUS_FAILED,
    DUPLICATE_SUBMISSION_STATUS_NOT_APPLICABLE,
    DUPLICATE_SUBMISSION_VERSION,
    DuplicateSubmissionCorrespondence,
    DuplicateSubmissionResult,
    duplicate_submission_engineering_gap,
    find_duplicate_submission_correspondences,
)
from .grid_subject_comparison import (
    GRID_SUBJECT_COMPARISON_AUTHORITY,
    GRID_SUBJECT_COMPARISON_SCOPE,
    GRID_SUBJECT_COMPARISON_VERSION,
    GRID_SUBJECT_CORRESPONDENCE,
    GRID_SUBJECT_STATUS_COMPLETED,
    GRID_SUBJECT_STATUS_FAILED,
    GRID_SUBJECT_STATUS_NOT_APPLICABLE,
    GRID_SUBJECT_STATUS_NOT_EVALUATED,
    GridSubjectResult,
    find_grid_subject_correspondences,
)
from .project_property_consistency import (
    PROJECT_PROPERTY_AUTHORITY,
    PROJECT_PROPERTY_CONSISTENCY_VERSION,
    PROJECT_PROPERTY_CORRESPONDENCE,
    PROJECT_PROPERTY_SCOPE,
    ProjectPropertyResult,
    build_project_identity_candidate,
    build_property_conflict_candidate,
    build_same_page_property_candidate,
    find_project_property_correspondences,
    project_property_engineering_gap,
)
from .view_references import (
    VIEW_LINK_AMBIGUOUS,
    VIEW_LINK_REFUSED,
    build_view_reference_graph,
)
from .visual_store import VisualStore

#: Behavioural version of this V1 integration. A change to the admitted
#: correspondence, revision rule or persisted payload requires a new version.
#: 1.2.0 adds the Offline Core 1R OCR-assisted observation source. It is
#: opt-in (``ocr_engineering_comparison_enabled``) and admits only chains that
#: native geometry, scale and an explicit element mark already corroborate.
#: 1.3.0 adds the semantic evidence-compatibility gate: a run carrying chains or
#: OCR annotations from an older evidence-admission interpretation is deferred
#: for revalidation instead of being compared from legacy rows.
#: 1.4.0 adds the CORE 3A bounded same-sheet cross-view pass. It reuses the same
#: persisted chains and comparator; it does not open view-reference property
#: comparison, cross-page view inference or any new component recognition.
#: 1.5.0 (CORE 3A-R) orients cross-view evidence to the actual comparator pair and
#: records quarantined same-mark candidates as coverage limitations. The
#: comparator, admission gates and durable schema are unchanged.
#: 1.6.0 (CORE 3B) adds the explicit cross-revision admission. Two pages of the
#: same base drawing with distinct, explicit, complete revisions may enter the
#: same type-level comparator through the existing shared-mark subject. The
#: result is projected as a revision change, never as a confirmed defect. The
#: comparator, evidence store, schema and V2 policy are unchanged.
#: 1.7.0 (CORE 3B-R) corrects the base-identity proof: cross-revision admission
#: now requires a complete, non-placeholder, unambiguous *printed* title-block
#: identifier on both pages and never treats a filename-only identity or a
#: persisted competing-title-block ambiguity as a base drawing. The comparator,
#: evidence store, schema, V2 policy and OCR admission rules are unchanged.
#: 1.8.0 (CORE 3B-F) adds evidence-authority gating: an OCR-only printed
#: identity, an unverified identity origin, or a non-native revision/project
#: field cannot authorize a revision pair. Native and fused title-block identity
#: remain admitted; native required fields remain admitted. No comparator,
#: evidence store or schema change.
#: 1.9.0 adds the general printed-annotation adapter: an admitted annotation
#: (line + terminations + agreeing scale) with a conservative printed element-mark
#: association can enter the same comparator as an advisory type-level subject.
#: No new comparator, evidence store, schema or provider path is introduced.
#: 1.10.0 bounds the annotation pair admission to sibling plan sheets that call
#: out the same section/detail sheet (the reference foundation plan is split
#: across ``1/4``..``4/4``). The pair must share discipline/project, both pages
#: must have current source identity, and the subject already requires the same
#: printed mark/property/direction/unit/scale. A different sheet number's issue
#: letter is not a revision claim; only a same-sheet revision pair keeps the
#: CORE 3B proof requirement. The comparator is unchanged.
#: 1.11.0 admits the WP2B member-profile subject: a printed structural-profile
#: designation alongside an admitted elongated member footprint, with the
#: dimension measuring the member's transverse side, is projected through the
#: same general-annotation adapter as a type-level advisory subject. It uses a
#: distinct ``member_transverse_extent`` property, so it can never mix with a
#: printed type-mark's ``marked_element_extent``. No comparator, evidence store,
#: schema or provider path changes.
#: 1.12.0 consumes the WP4B footprint-relative element-mark binding. The
#: comparator itself is unchanged; the annotation evidence feeding it now keeps
#: real type marks printed in the near-edge band of a closed pad, so the same
#: type-level comparison path sees more subject pages.
#: 1.13.0 (CORE-Q5) makes an existing printed view reference a *scope constraint*
#: on cross-drawing page-level subject binding. When a callout joins two sheets
#: with different printed identifiers, a subject comparison is admitted only
#: when the callout resolves to exactly one target view and both readings belong
#: to the referenced source/target views. An ambiguous, refused or unreadable
#: view reference refuses the subject comparison instead of falling back to the
#: whole page. The comparator, evidence store, schema and revision rules are
#: unchanged.
#: 1.14.0 (CORE-Q7) separates comparison-level view relationship keys from the
#: per-reading observation view. The record always writes
#: ``source_observation_view_key``/``target_observation_view_key``; the existing
#: ``source_view_key``/``target_view_key`` names now carry only a validated
#: relationship view pair (same-sheet cross-view evidence or an admitted printed
#: view reference). This changes persisted payload semantics, never comparison
#: admission, identity or values.
#: 1.15.0 (GENERALIZATION-4A) adds the duplicate-submission correspondence pass:
#: two different source documents that agree on native printed project/title/
#: scale, have distinct submission dates, meet a calibrated page-structure floor
#: and share at least one unique exact native dimension geometry may enter the
#: same comparator as a type-level ``duplicate_submission_layout`` subject. It is
#: not an authoritative printed drawing identity, never uses the printed value to
#: select the pair, and does not change the comparator, evidence store, schema or
#: V2 policy.
#: 1.16.0 (CONSTRUCTION REVIEW-1) adds the cross-page grid-axis-span pass: inside
#: a CORE-Q12 *confirmed* grid-system correspondence it matches the same
#: value-independent canonical axis pair on both pages and feeds the two printed
#: readings through the same comparator and store. The printed value is never
#: used to select the pair, a shared label or equal value never creates a
#: correspondence, and a page with two different readings for one axis pair is
#: refused. The comparator, evidence store, schema and V2 policy are unchanged.
#: 1.17.0 (CONSTRUCTION REVIEW-2) additionally consumes the value-independent
#: structural grid correspondence. Correspondence no longer requires the printed
#: span values to agree; they are compared afterwards, so a genuine difference
#: reaches the unchanged comparator as an advisory inquiry. The accepted
#: CORE-Q12 value-agreement rule is preserved unchanged (default mode).
#: 1.18.0 (CONSTRUCTION REVIEW-3) adds the project-scoped explicit-property pass.
#: A native printed project number and drawing-number series establish the scope;
#: a minority printed project number is an advisory documentary inquiry.  Within
#: the resolved scope, native tagged levels and concrete-cover declarations are
#: compared by their own printed identity through the unchanged comparator.  The
#: printed value is never used for correspondence; a difference is advisory.  No
#: schema, comparator, provider, OCR model or V2 policy changes.
#: 1.19.0 (CONSTRUCTION REVIEW-20) persists the page-level relationship evidence
#: (`page_relationship`) that explains why two drawings are comparable without
#: claiming a view relationship or a physical instance.
#: 1.20.0 (CONSTRUCTION REVIEW-24) separates "different revisions of one base
#: drawing" from "two distinct, explicitly cross-referenced drawings whose
#: revision histories are independent". A page pair joined by a resolved printed
#: drawing reference/mention, with distinct complete printed identifiers, equal
#: project, native revision fields and native type-level evidence on both sides,
#: may enter the existing comparator when the revision letters differ. This is a
#: type-level comparison, never a revision claim, never a physical-instance
#: identity; the same-base revision rule (CORE 3B) is unchanged. No comparator,
#: evidence store, schema, provider, OCR model or V2 policy change.
#: 1.21.0 (CONSTRUCTION REVIEW-25) confirms that a *page-level* reference proves
#: only that two drawings are related; it does not prove that the marked subjects
#: correspond. CR24's admission is therefore narrowed: the same different-sheet
#: revision compatibility now also requires the existing subject-local
#: view-reference binding (printed callout to one target view with both readings
#: inside the referenced views). A general body note, a mention, a reference to a
#: drawing whose referenced view carries a different subject, and same-mark reuse
#: between unrelated elements are refused with the precise missing evidence.
#: The comparator, evidence store, schema, provider, OCR model and V2 policy are
#: unchanged; only the admission authority for the cross-drawing path is stricter.
NATIVE_DIMENSION_COMPARISON_VERSION = "1.22.0"

#: Basis recorded on a comparison admitted because two *distinct* drawings are
#: explicitly cross-referenced and have independent revision histories. It is
#: deliberately distinct from a proven same-base revision pair.
CROSS_DRAWING_REVISION_BASIS = (
    "different_sheet_identifiers_explicit_cross_drawing_reference"
)
#: The only relationship authority that may admit the cross-drawing path. A
#: resolved page reference is necessary but not sufficient: the subject must be
#: bound through the CORE-Q5 subject-local printed callout to exactly one target
#: view, with both readings inside the referenced views.
CROSS_DRAWING_RELATIONSHIP_AUTHORITY = "subject_local_admitted_view_reference"
CROSS_DRAWING_REFUSAL_SUBJECT_LOCAL_UNPROVEN = (
    "cross_drawing_subject_local_reference_unproven"
)
_CROSS_DRAWING_TYPE_LEVEL_PROPERTIES = frozenset(
    {
        "MARKED_ELEMENT_EXTENT",
        "CROSS_SECTION_WIDTH",
        "CROSS_SECTION_DEPTH",
        "MEMBER_TRANSVERSE_EXTENT",
    }
)

#: Behavioural version of the CORE-Q5 view-reference scope constraint. It is
#: recorded on every comparison it gates and included in the comparison input
#: identity, so a change to the binding rule cannot silently refresh older rows.
VIEW_REFERENCE_BINDING_VERSION = "1.0.0"

VIEW_REFERENCE_STATUS_COMPLETED = "completed"
VIEW_REFERENCE_STATUS_NOT_APPLICABLE = "not_applicable"
VIEW_REFERENCE_STATUS_EVIDENCE_STALE = "evidence_stale"
VIEW_REFERENCE_STATUS_FAILED = "failed"

_VIEW_REFERENCE_NEUTRAL_STATUSES = frozenset(
    {VIEW_REFERENCE_STATUS_COMPLETED, VIEW_REFERENCE_STATUS_NOT_APPLICABLE}
)

#: A refused view reference is a *subject-binding* refusal, distinct from a
#: revision/project refusal. The names are persisted on the comparison record and
#: counted in the pass report; they never become a finding.
VIEW_REFERENCE_REFUSAL_AMBIGUOUS = "view_reference_ambiguous"
VIEW_REFERENCE_REFUSAL_REFUSED = "view_reference_refused"
VIEW_REFERENCE_REFUSAL_UNRESOLVED = "view_reference_unresolved"
VIEW_REFERENCE_REFUSAL_SUBJECT_OUTSIDE_VIEW = (
    "view_reference_subject_outside_view"
)
VIEW_REFERENCE_REFUSAL_EVIDENCE_UNAVAILABLE = (
    "view_reference_evidence_unavailable"
)
VIEW_REFERENCE_REFUSAL_EVIDENCE_STALE = "view_reference_evidence_stale"

VIEW_REFERENCE_SCOPE = "cross_drawing_view_reference"
VIEW_REFERENCE_CORRESPONDENCE = (
    "printed_callout+unique_target_view+explicit_element_mark"
)

# Container/event vocabulary lives with the integration module so the frozen
# historical Phase 5H `constants.py` artifact is not rewritten by this slice.
NATIVE_DIMENSION_COMPARISON_PHASE = "v1_native_dimension_comparison"
NATIVE_DIMENSION_COMPARISON_KIND = "v1_native_dimension_consistency"
NATIVE_DIMENSION_COMPARISON_EVENT_KIND = "native_dimension_comparison"
NATIVE_DIMENSION_COMPARISON_STATUS_DISABLED = "disabled"
NATIVE_DIMENSION_COMPARISON_STATUS_DEFERRED_INDEX_INCOMPLETE = (
    "deferred_index_incomplete"
)
NATIVE_DIMENSION_COMPARISON_STATUS_DEFERRED_INDEX_INCOMPATIBLE = (
    "deferred_index_incompatible"
)
NATIVE_DIMENSION_COMPARISON_STATUS_DEFERRED_EVIDENCE_INCOMPATIBLE = (
    "deferred_evidence_incompatible"
)
NATIVE_DIMENSION_COMPARISON_STATUS_COMPLETED = "completed"
NATIVE_DIMENSION_COMPARISON_STATUS_FAILED = "failed"

#: The same-sheet cross-view pass has its own status inside the page-level
#: comparison report. Only these two values leave engineering coverage
#: unaffected; every other value (failed, stopped, interrupted, not started, a
#: future lifecycle value) is an explicit engineering gap and must never be
#: projected as complete coverage. A legacy report without the key is neutral.
CROSS_VIEW_STATUS_COMPLETED = "completed"
CROSS_VIEW_STATUS_NOT_APPLICABLE = "not_applicable"

_CROSS_VIEW_NEUTRAL_STATUSES = frozenset(
    {CROSS_VIEW_STATUS_COMPLETED, CROSS_VIEW_STATUS_NOT_APPLICABLE}
)

#: CORE 3B cross-revision pass vocabulary. It shares the page-pair comparator,
#: evidence store and finding lifecycle; the status only reports whether the
#: explicit revision-pair evaluation was applicable and complete.
#: 1.2.0 (CORE 3B-F) makes identity evidence authority part of the proof: a
#: printed drawing number supplied only by OCR, or a required revision/project
#: field whose persisted evidence origin is not native, refuses the pair.
CROSS_REVISION_COMPARISON_VERSION = "1.2.0"
CROSS_REVISION_SCOPE = "cross_revision_type_level"
CROSS_REVISION_CORRESPONDENCE = (
    "explicit_element_mark+shared_element_mark_edge+drawing_revision_of"
)
CROSS_REVISION_STATUS_COMPLETED = "completed"
CROSS_REVISION_STATUS_NOT_APPLICABLE = "not_applicable"
CROSS_REVISION_STATUS_NOT_EVALUATED = "not_evaluated"
CROSS_REVISION_STATUS_FAILED = "failed"

_CROSS_REVISION_NEUTRAL_STATUSES = frozenset(
    {
        CROSS_REVISION_STATUS_COMPLETED,
        CROSS_REVISION_STATUS_NOT_APPLICABLE,
    }
)

# Cross-revision refusal reasons. They are additive diagnostics recorded on the
# refused comparison record and in the pass counts; the historical pair-level
# reason for a revision difference remains ``revision_mismatch`` so existing
# callers and contracts are not silently reclassified.
CROSS_REVISION_REFUSAL_BASE_UNPROVEN = "revision_pair_base_unproven"
CROSS_REVISION_REFUSAL_CONTEXT_MISMATCH = "revision_pair_context_mismatch"
CROSS_REVISION_REFUSAL_CONTEXT_UNPROVEN = "revision_pair_context_unproven"
CROSS_REVISION_REFUSAL_PROJECT_UNPROVEN = "revision_pair_project_unproven"
CROSS_REVISION_REFUSAL_IDENTITY_UNPROVEN = "revision_pair_identity_unproven"
# CORE 3B-R printed-identity vocabulary. A cross-revision relationship can only
# be established from a printed title-block identifier; a filename is supporting
# context, never a base drawing. Missing, ambiguous and placeholder printed
# identities are distinct refusals so a downstream reviewer can tell them apart.
CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_MISSING = (
    "revision_pair_printed_identity_missing"
)
CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_AMBIGUOUS = (
    "revision_pair_printed_identity_ambiguous"
)
CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_PLACEHOLDER = (
    "revision_pair_printed_identity_placeholder"
)
# CORE 3B-F evidence-authority vocabulary. A persisted title-block identifier is
# not proof of *native* evidence: an OCR-only identity (or one whose origin is
# not recorded as native/fused) cannot be the base authority for a revision
# claim. A required revision/project field whose persisted per-field origin is
# not native is likewise unresolved. These are distinct from a missing value.
CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_OCR_SUPPORTED = (
    "revision_pair_printed_identity_ocr_supported"
)
CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_AUTHORITY_UNPROVEN = (
    "revision_pair_printed_identity_authority_unproven"
)
CROSS_REVISION_REFUSAL_EVIDENCE_AUTHORITY_UNPROVEN = (
    "revision_pair_evidence_authority_unproven"
)
CROSS_REVISION_REFUSAL_SOURCE_UNPROVEN = "revision_pair_source_unproven"
CROSS_REVISION_REFUSAL_OCR_UNSUPPORTED = "revision_pair_ocr_evidence_unsupported"


def cross_revision_engineering_gap(record: Any) -> str | None:
    """Return the cross-revision status when it cannot establish coverage.

    A legacy report without the key never ran this evaluation and is neutral.
    ``completed`` and ``not_applicable`` are neutral; every explicit failure or
    non-evaluated state is a gap. This mirrors
    :func:`cross_view_engineering_gap` without inventing a second coverage
    model.
    """

    if record is None:
        return None
    if isinstance(record, Mapping):
        raw = record.get("cross_revision_status")
    else:
        raw = getattr(record, "cross_revision_status", None)
    status = str(raw or "").strip().lower()
    if not status or status in _CROSS_REVISION_NEUTRAL_STATUSES:
        return None
    return status


def cross_view_engineering_gap(record: Any) -> str | None:
    """Return the cross-view status when it cannot establish complete coverage.

    ``record`` is a persisted report mapping (or the report object). A missing
    key is a legacy report that never ran a cross-view pass and is neutral; an
    explicit non-completed status is a gap. An execution failure is never
    converted into a fabricated finding or a failed whole review.
    """

    if record is None:
        return None
    if isinstance(record, Mapping):
        raw = record.get("cross_view_status")
    else:
        raw = getattr(record, "cross_view_status", None)
    status = str(raw or "").strip().lower()
    if not status or status in _CROSS_VIEW_NEUTRAL_STATUSES:
        return None
    return status


_GRID_CORRESPONDENCE_NEUTRAL_STATUSES = frozenset(
    {"completed", "not_applicable", "not_evaluated"}
)


def grid_correspondence_engineering_gap(record: Any) -> str | None:
    """Return a truthful grid-correspondence coverage gap, if any.

    A set with no confirmed grid-system correspondence has nothing this pass can
    admit, so ``not_applicable``/``not_evaluated`` are neutral. A failed pass or
    a refused candidate is an explicit gap and keeps engineering coverage
    partial. This mirrors the existing cross-view/cross-revision gap helpers and
    adds no second coverage model.
    """

    if record is None:
        return None
    if isinstance(record, Mapping):
        status = str(record.get("grid_correspondence_status") or "").strip()
        refused = int(record.get("grid_correspondence_pairs_refused") or 0)
    else:
        status = str(
            getattr(record, "grid_correspondence_status", "") or ""
        ).strip()
        refused = int(getattr(record, "grid_correspondence_pairs_refused", 0) or 0)
    if status == "failed":
        return "grid_correspondence_failed"
    if status and status not in _GRID_CORRESPONDENCE_NEUTRAL_STATUSES:
        return f"grid_correspondence_{status}"
    if refused > 0:
        return "grid_correspondence_candidate_refused"
    return None


_TYPE_LEVEL_PREFIX = "COLUMN TYPE "
_ALLOWED_PROPERTIES = frozenset({PROPERTY_WIDTH, PROPERTY_DEPTH})
_PROPERTY_DIRECTION = {
    PROPERTY_WIDTH: DIM_DIRECTION_HORIZONTAL,
    PROPERTY_DEPTH: DIM_DIRECTION_VERTICAL,
}

# Refusal reasons are stable and explicit. They are stored in the comparison
# record and counted; they are never converted into a finding.
REFUSAL_IDENTITY = "identity_missing_or_conflicting"
REFUSAL_SOURCE = "source_content_mismatch"
REFUSAL_REVISION_MISSING = "revision_missing"
REFUSAL_REVISION_AMBIGUOUS = "revision_ambiguous"
REFUSAL_REVISION_MISMATCH = "revision_mismatch"
REFUSAL_REVISION_PLACEHOLDER = "revision_placeholder"
REFUSAL_REVISION_UNPARSEABLE = "revision_unparseable"
REFUSAL_PROJECT_MISSING = "project_missing"
REFUSAL_PROJECT_AMBIGUOUS = "project_ambiguous"
REFUSAL_PROJECT_MISMATCH = "project_mismatch"
REFUSAL_PROJECT_PLACEHOLDER = "project_placeholder"
REFUSAL_PROJECT_UNPARSEABLE = "project_unparseable"
REFUSAL_OBSERVATION_MISSING = "observation_missing"

# Placeholder vocabulary is deliberately conservative: these tokens carry no
# engineering revision/project meaning and can never establish compatibility.
_PLACEHOLDER_COMPACT = frozenset(
    {
        "NA", "N/A", "N.A.", "NIL", "NULL", "NONE", "NOTAPPLICABLE",
        "TBD", "TBC", "TBA", "UNKNOWN", "EKKI", "EKKITIL", "?",
        "??", "???",
    }
)
_REVISION_TOKEN_RE = re.compile(r"^[A-Z0-9][A-Z0-9._/\-]{0,15}$")
_PROJECT_TOKEN_RE = re.compile(r"^[A-Z0-9][A-Z0-9._/\-]{0,31}$")

#: Deterministic precedence when two sides have different printed-identity
#: problems. An ambiguous identity is the strongest refusal; a placeholder is
#: more specific than a missing value; a conflicting/unproven agreement is last.
_PRINTED_IDENTITY_REASON_PRIORITY = {
    CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_AMBIGUOUS: 0,
    CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_PLACEHOLDER: 1,
    CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_MISSING: 2,
    CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_OCR_SUPPORTED: 3,
    CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_AUTHORITY_UNPROVEN: 4,
    CROSS_REVISION_REFUSAL_IDENTITY_UNPROVEN: 5,
}


@dataclass(frozen=True)
class NativeComparisonReport:
    """Counts and status of one deterministic V1 comparison pass."""

    status: str
    run_id: str
    version: str = NATIVE_DIMENSION_COMPARISON_VERSION
    index_digest: str | None = None
    comparison_input_digest: str | None = None
    visual_run_id: str | None = None
    pairs_considered: int = 0
    pairs_admitted: int = 0
    pairs_refused: int = 0
    pairs_suppressed_by_subject_anchor: int = 0
    subject_pages_covered: int = 0
    #: Number of page pairs the existing relationship graph already relates.
    #: This is the honest denominator for "no comparable subject": if it is
    #: zero there was nothing to compare, not a missing analysis result.
    related_page_pairs: int = 0
    related_page_pairs_without_subject: int = 0
    #: CR31 read-only gap breakdown: for each related page pair without a
    #: qualified subject, why no subject correspondence was available.  This is
    #: a coverage explanation, never a comparison.
    related_page_pairs_without_subject_by_reason: Mapping[str, int] | None = None
    pair_selection: str = "all_pairs"
    equal_comparisons: int = 0
    different_comparisons: int = 0
    incompatible_comparisons: int = 0
    advisory_candidates: int = 0
    comparisons_inserted: int = 0
    comparisons_deduplicated: int = 0
    findings_inserted: int = 0
    findings_refreshed: int = 0
    duplicate_findings_avoided: int = 0
    refusal_counts: Mapping[str, int] | None = None
    refusal_examples: tuple[dict[str, Any], ...] = ()
    # Offline Core 1R additive accounting. `ocr_observations` counts the
    # geometry-corroborated OCR-assisted chains that entered this pass;
    # `ocr_assisted_comparisons` counts durable pair records that involved one;
    # `ocr_assisted_findings` counts operator-facing advisory candidates that
    # involved one. None of these is a confirmed native text reading.
    ocr_comparison_enabled: bool = False
    ocr_observations: int = 0
    ocr_assisted_comparisons: int = 0
    ocr_assisted_findings: int = 0
    # CORE 3A additive accounting. The cross-view pass is same-sheet and
    # type-level; it is not a second pipeline. `not_applicable` means no page in
    # the run had two independently identified closed-frame views.
    cross_view_status: str = "not_applicable"
    cross_view_version: str = CROSS_VIEW_COMPARISON_VERSION
    cross_view_reason: str | None = None
    cross_view_pages_considered: int = 0
    cross_view_pairs_considered: int = 0
    cross_view_pairs_admitted: int = 0
    cross_view_pairs_refused: int = 0
    cross_view_refusal_events: int = 0
    # CORE 3A-R units of counting. ``cross_view_pairs_*`` above historically
    # counts engineering property comparisons, not views or view pairs. These
    # additive fields make each unit explicit so UI/report copy cannot relabel a
    # comparison count as a view count.
    cross_view_distinct_views: int = 0
    cross_view_view_pairs_considered: int = 0
    cross_view_view_pairs_admitted: int = 0
    cross_view_property_comparisons_considered: int = 0
    cross_view_property_comparisons_admitted: int = 0
    #: Same-mark candidates the chain extractor quarantined but which could not
    #: be compared. Counted once per subject/property/limitation, never once per
    #: duplicated chain row. They produce no finding and leave coverage partial.
    cross_view_quarantined_candidates: int = 0
    cross_view_equal_comparisons: int = 0
    cross_view_different_comparisons: int = 0
    cross_view_incompatible_comparisons: int = 0
    cross_view_findings_inserted: int = 0
    cross_view_findings_refreshed: int = 0
    cross_view_refusal_counts: Mapping[str, int] | None = None
    cross_view_refusal_examples: tuple[dict[str, Any], ...] = ()
    # CORE 3B additive accounting. The pass uses the same page-pair comparator
    # and finding store; these fields only make the revision-pair admission and
    # its refusals/limitations explicit. A revision change is not a defect.
    cross_revision_status: str = CROSS_REVISION_STATUS_NOT_EVALUATED
    cross_revision_version: str = CROSS_REVISION_COMPARISON_VERSION
    cross_revision_reason: str | None = None
    cross_revision_pairs_considered: int = 0
    cross_revision_pairs_admitted: int = 0
    cross_revision_pairs_refused: int = 0
    cross_revision_pairs_suppressed_by_subject_anchor: int = 0
    cross_revision_equal_comparisons: int = 0
    cross_revision_different_comparisons: int = 0
    cross_revision_incompatible_comparisons: int = 0
    cross_revision_findings_inserted: int = 0
    cross_revision_findings_refreshed: int = 0
    cross_revision_quarantined_candidates: int = 0
    cross_revision_refusal_counts: Mapping[str, int] | None = None
    cross_revision_refusal_examples: tuple[dict[str, Any], ...] = ()
    cross_revision_quarantine_examples: tuple[dict[str, Any], ...] = ()
    # CORE-Q5 printed view-reference scope constraint. It does not create a new
    # comparison pass: it filters the existing cross-drawing page-pair candidates
    # using the already-admitted printed callout evidence.
    view_reference_status: str = VIEW_REFERENCE_STATUS_NOT_APPLICABLE
    view_reference_version: str = VIEW_REFERENCE_BINDING_VERSION
    view_reference_reason: str | None = None
    view_reference_subject_pairs_considered: int = 0
    view_reference_subject_pairs_admitted: int = 0
    view_reference_subject_pairs_refused: int = 0
    view_reference_refusal_counts: Mapping[str, int] | None = None
    view_reference_refusal_examples: tuple[dict[str, Any], ...] = ()
    # GENERALIZATION-4A duplicate-submission correspondence. It is a separate
    # admission pass over persisted native evidence, sharing the same comparator,
    # comparison container and finding lifecycle. ``screened`` pairs did not meet
    # the candidate definition; only a ``refused`` candidate is a coverage gap.
    duplicate_submission_status: str = DUPLICATE_SUBMISSION_STATUS_NOT_APPLICABLE
    duplicate_submission_version: str = DUPLICATE_SUBMISSION_VERSION
    duplicate_submission_reason: str | None = None
    duplicate_submission_pairs_considered: int = 0
    duplicate_submission_pairs_admitted: int = 0
    duplicate_submission_pairs_refused: int = 0
    duplicate_submission_pairs_screened: int = 0
    duplicate_submission_dimension_matches_considered: int = 0
    duplicate_submission_dimension_matches_admitted: int = 0
    duplicate_submission_dimension_matches_ambiguous: int = 0
    duplicate_submission_unmatched_dimensions: int = 0
    duplicate_submission_equal_comparisons: int = 0
    duplicate_submission_different_comparisons: int = 0
    duplicate_submission_incompatible_comparisons: int = 0
    duplicate_submission_findings_inserted: int = 0
    duplicate_submission_findings_refreshed: int = 0
    duplicate_submission_refusal_counts: Mapping[str, int] | None = None
    duplicate_submission_refusal_examples: tuple[dict[str, Any], ...] = ()
    duplicate_submission_screened_counts: Mapping[str, int] | None = None
    duplicate_submission_screened_examples: tuple[dict[str, Any], ...] = ()
    duplicate_submission_annotation_refusal_counts: (
        Mapping[str, int] | None
    ) = None
    duplicate_submission_correspondence_examples: tuple[
        dict[str, Any], ...
    ] = ()
    duplicate_submission_calibration: Mapping[str, Any] | None = None
    # CONSTRUCTION REVIEW-1 cross-page grid-axis-span correspondence. It is a
    # bounded admission pass over the read-only CORE-Q12 correspondence; it
    # shares the same comparator, comparison container and finding lifecycle.
    grid_correspondence_status: str = "not_evaluated"
    grid_correspondence_version: str = "1.0.0"
    grid_correspondence_reason: str | None = None
    grid_correspondence_systems_confirmed: int = 0
    grid_correspondence_value_agreement_systems_confirmed: int = 0
    grid_correspondence_value_independent_systems_confirmed: int = 0
    grid_correspondence_page_pairs_confirmed: int = 0
    grid_correspondence_pairs_considered: int = 0
    grid_correspondence_pairs_admitted: int = 0
    grid_correspondence_value_independent_pairs_admitted: int = 0
    grid_correspondence_pairs_with_value_difference: int = 0
    grid_correspondence_pairs_refused: int = 0
    grid_correspondence_distinct_axis_pairs: int = 0
    grid_correspondence_equal_comparisons: int = 0
    grid_correspondence_different_comparisons: int = 0
    grid_correspondence_incompatible_comparisons: int = 0
    grid_correspondence_findings_inserted: int = 0
    grid_correspondence_findings_refreshed: int = 0
    grid_correspondence_refusal_counts: Mapping[str, int] | None = None
    grid_correspondence_refusal_examples: tuple[dict[str, Any], ...] = ()
    grid_correspondence_correspondence_contract_version: str | None = None
    #: CONSTRUCTION REVIEW-3 project-scoped explicit-property result.  The nested
    #: mapping is spread into ``to_dict`` so the contract can project it without
    #: adding a second report object.
    project_property: Mapping[str, Any] | None = None
    duration_ms: float = 0.0
    reason: str | None = None

    @property
    def complete(self) -> bool:
        return self.status in (
            NATIVE_DIMENSION_COMPARISON_STATUS_COMPLETED,
            NATIVE_DIMENSION_COMPARISON_STATUS_DISABLED,
        )

    @property
    def engineering_complete(self) -> bool:
        """Whether the comparison leaves engineering coverage complete.

        The comparison can *run* to completion while some candidate subjects
        were refused (missing/ambiguous/differing revision, project or current
        source) or while a relevant same-mark cross-view candidate was
        quarantined by the chain extractor. A refusal or quarantine is an
        explicit gap in coverage, not agreement, so it must not let the run
        present itself as fully analyzed.
        """
        has_comparison = (
            self.pairs_considered > 0
            or self.cross_view_pairs_admitted > 0
            or self.cross_revision_pairs_admitted > 0
            or self.grid_correspondence_pairs_admitted > 0
        )
        # A relationship graph with candidate pairs but no comparable subject at
        # all is a coverage gap. A sheet set with no related page pairs has
        # nothing to compare, so that absence is not an analysis failure.
        no_subject_gap = (
            not has_comparison and self.related_page_pairs_without_subject > 0
        )
        return (
            self.complete
            and not no_subject_gap
            and self.pairs_refused == 0
            and cross_view_engineering_gap(self) is None
            and self.cross_view_pairs_refused == 0
            and not int(self.cross_view_refusal_events or 0)
            and not int(self.cross_view_quarantined_candidates or 0)
            and cross_revision_engineering_gap(self) is None
            and not int(self.cross_revision_quarantined_candidates or 0)
            and not self.view_reference_limited
            and duplicate_submission_engineering_gap(self) is None
            and not int(self.duplicate_submission_pairs_refused or 0)
            and grid_correspondence_engineering_gap(self) is None
            and project_property_engineering_gap(self.project_property) is None
        )

    @property
    def engineering_gap_reason(self) -> str | None:
        """A deterministic reason when engineering coverage is not complete."""
        if self.engineering_complete:
            return None
        if not self.complete:
            return self.reason or f"status:{self.status}"
        if (
            self.related_page_pairs_without_subject > 0
            and self.pairs_considered <= 0
            and self.cross_view_pairs_admitted <= 0
            and self.cross_revision_pairs_admitted <= 0
        ):
            return "no_comparable_subjects"
        if self.view_reference_subject_pairs_refused:
            return "view_reference_refused"
        if self.pairs_refused:
            return "pairs_refused"
        if cross_view_engineering_gap(self) is not None:
            return "cross_view_engineering_gap"
        if self.cross_view_pairs_refused or self.cross_view_refusal_events:
            return "cross_view_refused"
        if self.cross_view_quarantined_candidates:
            return "cross_view_quarantined_candidate"
        if cross_revision_engineering_gap(self) is not None:
            return "cross_revision_engineering_gap"
        if self.cross_revision_quarantined_candidates:
            return "cross_revision_quarantined_candidate"
        if duplicate_submission_engineering_gap(self) is not None:
            return "duplicate_submission_engineering_gap"
        if self.duplicate_submission_pairs_refused:
            return "duplicate_submission_refused"
        if grid_correspondence_engineering_gap(self) is not None:
            return "grid_correspondence_engineering_gap"
        if project_property_engineering_gap(self.project_property) is not None:
            return "project_property_engineering_gap"
        return "engineering_coverage_incomplete"

    @property
    def grid_correspondence_limited(self) -> bool:
        return bool(
            grid_correspondence_engineering_gap(self) is not None
            or self.grid_correspondence_pairs_refused
        )

    @property
    def cross_view_limited(self) -> bool:
        return bool(
            cross_view_engineering_gap(self) is not None
            or self.cross_view_pairs_refused
            or self.cross_view_refusal_events
            or self.cross_view_quarantined_candidates
        )

    @property
    def cross_revision_limited(self) -> bool:
        return bool(
            cross_revision_engineering_gap(self) is not None
            or self.cross_revision_pairs_refused
            or self.cross_revision_quarantined_candidates
        )

    @property
    def view_reference_limited(self) -> bool:
        return bool(
            self.view_reference_status not in _VIEW_REFERENCE_NEUTRAL_STATUSES
            or self.view_reference_subject_pairs_refused
        )

    @property
    def duplicate_submission_limited(self) -> bool:
        return bool(
            duplicate_submission_engineering_gap(self) is not None
            or self.duplicate_submission_pairs_refused
        )

    @property
    def project_property_limited(self) -> bool:
        return bool(
            project_property_engineering_gap(self.project_property) is not None
            or bool((self.project_property or {}).get("project_property_limited"))
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "run_id": self.run_id,
            "version": self.version,
            "index_digest": self.index_digest,
            "comparison_input_digest": self.comparison_input_digest,
            "visual_run_id": self.visual_run_id,
            "pairs_considered": self.pairs_considered,
            "pairs_admitted": self.pairs_admitted,
            "pairs_refused": self.pairs_refused,
            "pairs_suppressed_by_subject_anchor": (
                self.pairs_suppressed_by_subject_anchor
            ),
            "subject_pages_covered": self.subject_pages_covered,
            "related_page_pairs": self.related_page_pairs,
            "related_page_pairs_without_subject": (
                self.related_page_pairs_without_subject
            ),
            "related_page_pairs_without_subject_by_reason": dict(
                self.related_page_pairs_without_subject_by_reason or {}
            ),
            "pair_selection": self.pair_selection,
            "equal_comparisons": self.equal_comparisons,
            "different_comparisons": self.different_comparisons,
            "incompatible_comparisons": self.incompatible_comparisons,
            "advisory_candidates": self.advisory_candidates,
            "comparisons_inserted": self.comparisons_inserted,
            "comparisons_deduplicated": self.comparisons_deduplicated,
            "findings_inserted": self.findings_inserted,
            "findings_refreshed": self.findings_refreshed,
            "duplicate_findings_avoided": self.duplicate_findings_avoided,
            "refusal_counts": dict(self.refusal_counts or {}),
            "refusal_examples": list(self.refusal_examples),
            "ocr_comparison_enabled": bool(self.ocr_comparison_enabled),
            "ocr_observations": int(self.ocr_observations),
            "ocr_assisted_comparisons": int(self.ocr_assisted_comparisons),
            "ocr_assisted_findings": int(self.ocr_assisted_findings),
            "cross_view_status": self.cross_view_status,
            "cross_view_version": self.cross_view_version,
            "cross_view_reason": self.cross_view_reason,
            "cross_view_pages_considered": int(self.cross_view_pages_considered),
            "cross_view_pairs_considered": int(self.cross_view_pairs_considered),
            "cross_view_pairs_admitted": int(self.cross_view_pairs_admitted),
            "cross_view_pairs_refused": int(self.cross_view_pairs_refused),
            "cross_view_refusal_events": int(self.cross_view_refusal_events),
            "cross_view_distinct_views": int(self.cross_view_distinct_views),
            "cross_view_view_pairs_considered": int(
                self.cross_view_view_pairs_considered
            ),
            "cross_view_view_pairs_admitted": int(
                self.cross_view_view_pairs_admitted
            ),
            "cross_view_property_comparisons_considered": int(
                self.cross_view_property_comparisons_considered
            ),
            "cross_view_property_comparisons_admitted": int(
                self.cross_view_property_comparisons_admitted
            ),
            "cross_view_quarantined_candidates": int(
                self.cross_view_quarantined_candidates
            ),
            "cross_view_limited": bool(self.cross_view_limited),
            "cross_view_equal_comparisons": int(self.cross_view_equal_comparisons),
            "cross_view_different_comparisons": int(
                self.cross_view_different_comparisons
            ),
            "cross_view_incompatible_comparisons": int(
                self.cross_view_incompatible_comparisons
            ),
            "cross_view_findings_inserted": int(self.cross_view_findings_inserted),
            "cross_view_findings_refreshed": int(self.cross_view_findings_refreshed),
            "cross_view_findings": int(
                self.cross_view_findings_inserted + self.cross_view_findings_refreshed
            ),
            "cross_view_refusal_counts": dict(self.cross_view_refusal_counts or {}),
            "cross_view_refusal_examples": list(self.cross_view_refusal_examples),
            "cross_revision_status": self.cross_revision_status,
            "cross_revision_version": self.cross_revision_version,
            "cross_revision_reason": self.cross_revision_reason,
            "cross_revision_pairs_considered": int(
                self.cross_revision_pairs_considered
            ),
            "cross_revision_pairs_admitted": int(
                self.cross_revision_pairs_admitted
            ),
            "cross_revision_pairs_refused": int(self.cross_revision_pairs_refused),
            "cross_revision_pairs_suppressed_by_subject_anchor": int(
                self.cross_revision_pairs_suppressed_by_subject_anchor
            ),
            "cross_revision_equal_comparisons": int(
                self.cross_revision_equal_comparisons
            ),
            "cross_revision_different_comparisons": int(
                self.cross_revision_different_comparisons
            ),
            "cross_revision_incompatible_comparisons": int(
                self.cross_revision_incompatible_comparisons
            ),
            "cross_revision_findings_inserted": int(
                self.cross_revision_findings_inserted
            ),
            "cross_revision_findings_refreshed": int(
                self.cross_revision_findings_refreshed
            ),
            "cross_revision_findings": int(
                self.cross_revision_findings_inserted
                + self.cross_revision_findings_refreshed
            ),
            "cross_revision_quarantined_candidates": int(
                self.cross_revision_quarantined_candidates
            ),
            "cross_revision_refusal_counts": dict(
                self.cross_revision_refusal_counts or {}
            ),
            "cross_revision_refusal_examples": list(
                self.cross_revision_refusal_examples
            ),
            "cross_revision_quarantine_examples": list(
                self.cross_revision_quarantine_examples
            ),
            "cross_revision_limited": bool(self.cross_revision_limited),
            "view_reference_status": self.view_reference_status,
            "view_reference_version": self.view_reference_version,
            "view_reference_reason": self.view_reference_reason,
            "view_reference_subject_pairs_considered": int(
                self.view_reference_subject_pairs_considered
            ),
            "view_reference_subject_pairs_admitted": int(
                self.view_reference_subject_pairs_admitted
            ),
            "view_reference_subject_pairs_refused": int(
                self.view_reference_subject_pairs_refused
            ),
            "view_reference_refusal_counts": dict(
                self.view_reference_refusal_counts or {}
            ),
            "view_reference_refusal_examples": list(
                self.view_reference_refusal_examples
            ),
            "view_reference_limited": bool(self.view_reference_limited),
            "duplicate_submission_status": self.duplicate_submission_status,
            "duplicate_submission_engineering_gap": (
                duplicate_submission_engineering_gap(self)
            ),
            "duplicate_submission_version": self.duplicate_submission_version,
            "duplicate_submission_reason": self.duplicate_submission_reason,
            "duplicate_submission_pairs_considered": int(
                self.duplicate_submission_pairs_considered
            ),
            "duplicate_submission_pairs_admitted": int(
                self.duplicate_submission_pairs_admitted
            ),
            "duplicate_submission_pairs_refused": int(
                self.duplicate_submission_pairs_refused
            ),
            "duplicate_submission_pairs_screened": int(
                self.duplicate_submission_pairs_screened
            ),
            "duplicate_submission_dimension_matches_considered": int(
                self.duplicate_submission_dimension_matches_considered
            ),
            "duplicate_submission_dimension_matches_admitted": int(
                self.duplicate_submission_dimension_matches_admitted
            ),
            "duplicate_submission_dimension_matches_ambiguous": int(
                self.duplicate_submission_dimension_matches_ambiguous
            ),
            "duplicate_submission_unmatched_dimensions": int(
                self.duplicate_submission_unmatched_dimensions
            ),
            "duplicate_submission_equal_comparisons": int(
                self.duplicate_submission_equal_comparisons
            ),
            "duplicate_submission_different_comparisons": int(
                self.duplicate_submission_different_comparisons
            ),
            "duplicate_submission_incompatible_comparisons": int(
                self.duplicate_submission_incompatible_comparisons
            ),
            "duplicate_submission_findings_inserted": int(
                self.duplicate_submission_findings_inserted
            ),
            "duplicate_submission_findings_refreshed": int(
                self.duplicate_submission_findings_refreshed
            ),
            "duplicate_submission_findings": int(
                self.duplicate_submission_findings_inserted
                + self.duplicate_submission_findings_refreshed
            ),
            "duplicate_submission_refusal_counts": dict(
                self.duplicate_submission_refusal_counts or {}
            ),
            "duplicate_submission_refusal_examples": list(
                self.duplicate_submission_refusal_examples
            ),
            "duplicate_submission_screened_counts": dict(
                self.duplicate_submission_screened_counts or {}
            ),
            "duplicate_submission_screened_examples": list(
                self.duplicate_submission_screened_examples
            ),
            "duplicate_submission_annotation_refusal_counts": dict(
                self.duplicate_submission_annotation_refusal_counts or {}
            ),
            "duplicate_submission_correspondence_examples": list(
                self.duplicate_submission_correspondence_examples
            ),
            "duplicate_submission_calibration": dict(
                self.duplicate_submission_calibration or {}
            ),
            "duplicate_submission_limited": bool(
                self.duplicate_submission_limited
            ),
            "grid_correspondence_status": self.grid_correspondence_status,
            "grid_correspondence_version": self.grid_correspondence_version,
            "grid_correspondence_reason": self.grid_correspondence_reason,
            "grid_correspondence_systems_confirmed": int(
                self.grid_correspondence_systems_confirmed
            ),
            "grid_correspondence_value_agreement_systems_confirmed": int(
                self.grid_correspondence_value_agreement_systems_confirmed
            ),
            "grid_correspondence_value_independent_systems_confirmed": int(
                self.grid_correspondence_value_independent_systems_confirmed
            ),
            "grid_correspondence_page_pairs_confirmed": int(
                self.grid_correspondence_page_pairs_confirmed
            ),
            "grid_correspondence_pairs_considered": int(
                self.grid_correspondence_pairs_considered
            ),
            "grid_correspondence_pairs_admitted": int(
                self.grid_correspondence_pairs_admitted
            ),
            "grid_correspondence_value_independent_pairs_admitted": int(
                self.grid_correspondence_value_independent_pairs_admitted
            ),
            "grid_correspondence_pairs_with_value_difference": int(
                self.grid_correspondence_pairs_with_value_difference
            ),
            "grid_correspondence_pairs_refused": int(
                self.grid_correspondence_pairs_refused
            ),
            "grid_correspondence_distinct_axis_pairs": int(
                self.grid_correspondence_distinct_axis_pairs
            ),
            "grid_correspondence_equal_comparisons": int(
                self.grid_correspondence_equal_comparisons
            ),
            "grid_correspondence_different_comparisons": int(
                self.grid_correspondence_different_comparisons
            ),
            "grid_correspondence_incompatible_comparisons": int(
                self.grid_correspondence_incompatible_comparisons
            ),
            "grid_correspondence_findings_inserted": int(
                self.grid_correspondence_findings_inserted
            ),
            "grid_correspondence_findings_refreshed": int(
                self.grid_correspondence_findings_refreshed
            ),
            "grid_correspondence_refusal_counts": dict(
                self.grid_correspondence_refusal_counts or {}
            ),
            "grid_correspondence_refusal_examples": list(
                self.grid_correspondence_refusal_examples
            ),
            "grid_correspondence_correspondence_contract_version": (
                self.grid_correspondence_correspondence_contract_version
            ),
            "grid_correspondence_limited": bool(
                self.grid_correspondence_limited
            ),
            **dict(self.project_property or {}),
            "project_property_engineering_gap": (
                project_property_engineering_gap(self.project_property)
            ),
            "project_property_limited": bool(self.project_property_limited),
            "engineering_complete": bool(self.engineering_complete),
            "engineering_gap_reason": self.engineering_gap_reason,
            "duration_ms": round(float(self.duration_ms), 3),
            "reason": self.reason,
        }


@dataclass(frozen=True)
class _PageContext:
    page_uid: str
    page_index: int
    rel_path: str
    source_identifier: str | None
    normalized_identifier: str
    titleblock_identifier: str | None
    titleblock_normalized_identifier: str
    filename_identifier: str | None
    identifier_source: str
    identity_agreement: str
    identity_ambiguity: str | None
    titleblock_evidence_origin: str | None
    ocr_only_titleblock_identity: bool
    revision_evidence_origins: tuple[str, ...]
    project_evidence_origins: tuple[str, ...]
    drawing_type: str | None
    drawing_category: str | None
    discipline: str | None
    drawing_title: str | None
    scale: str | None
    revision: str | None
    revision_ambiguous: bool
    revision_problem: str | None
    project: str | None
    project_ambiguous: bool
    project_problem: str | None
    source_ok: bool
    identity_ok: bool

    def refusal_for_pair(self, other: "_PageContext") -> str | None:
        if not self.identity_ok or not other.identity_ok:
            return REFUSAL_IDENTITY
        if not self.source_ok or not other.source_ok:
            return REFUSAL_SOURCE
        if self.revision_ambiguous or other.revision_ambiguous:
            return REFUSAL_REVISION_AMBIGUOUS
        if self.revision_problem or other.revision_problem:
            return (
                REFUSAL_REVISION_PLACEHOLDER
                if "placeholder" in {
                    self.revision_problem, other.revision_problem,
                }
                else REFUSAL_REVISION_UNPARSEABLE
            )
        if self.revision is None or other.revision is None:
            return REFUSAL_REVISION_MISSING
        if self.revision != other.revision:
            return REFUSAL_REVISION_MISMATCH
        if self.project_ambiguous or other.project_ambiguous:
            return REFUSAL_PROJECT_AMBIGUOUS
        if self.project_problem or other.project_problem:
            return (
                REFUSAL_PROJECT_PLACEHOLDER
                if "placeholder" in {
                    self.project_problem, other.project_problem,
                }
                else REFUSAL_PROJECT_UNPARSEABLE
            )
        if self.project is None or other.project is None:
            return REFUSAL_PROJECT_MISSING
        if self.project != other.project:
            return REFUSAL_PROJECT_MISMATCH
        return None


def _compact_token(value: Any) -> str:
    return re.sub(r"\s+", "", str(value or "").strip()).upper()


def _revision_evidence(
    value: Any, *, method: str | None = None, label_text: str | None = None
) -> tuple[str | None, str | None]:
    """Classify one revision/issue value.

    Returns ``(normalized_value, problem)`` where ``problem`` is ``placeholder``
    or ``unparseable``. A bare numeric zero is only accepted when the field's own
    label is an explicit ``REV``/``REVISION`` token; otherwise the available
    evidence cannot distinguish a legitimate initial revision from a placeholder,
    so the pair fails closed. This preserves genuinely supported ``REV 0`` fields.
    """
    text = str(value or "").strip()
    if not text:
        return None, None
    compact = _compact_token(text)
    if compact in _PLACEHOLDER_COMPACT:
        return None, "placeholder"
    if not re.search(r"[A-Z0-9]", compact):
        return None, "placeholder"
    upper = text.upper()
    if compact == "0":
        label = str(label_text or "").upper()
        if "REV" in label or method == "titleblock_spatial_pattern":
            return upper, None
        return None, "placeholder"
    if not _REVISION_TOKEN_RE.fullmatch(upper):
        return None, "unparseable"
    return upper, None


def _project_evidence(
    value: Any, *, method: str | None = None, label_text: str | None = None
) -> tuple[str | None, str | None]:
    """Classify one project-number value (fail closed on placeholders)."""
    text = str(value or "").strip()
    if not text:
        return None, None
    compact = _compact_token(text)
    if compact in _PLACEHOLDER_COMPACT:
        return None, "placeholder"
    if not re.search(r"[A-Z0-9]", compact):
        return None, "placeholder"
    normalized = norm_identifier(text)
    if not normalized:
        return None, "placeholder"
    if re.fullmatch(r"0+", normalized):
        # A project identified only by zero is not a usable project number.
        return None, "placeholder"
    if not re.search(r"[0-9]", normalized):
        return None, "unparseable"
    if not _PROJECT_TOKEN_RE.fullmatch(normalized):
        return None, "unparseable"
    return normalized, None



def _printed_identity_problem(context: _PageContext) -> str | None:
    """Return why one page has no usable printed base identity, or ``None``.

    The printed title-block identifier is the only base-drawing authority for a
    cross-revision claim. A filename identity is supporting context and never a
    substitute; a persisted competing-title-block ambiguity is an unresolved
    identity even when the identity layer selected one primary number. The
    placeholder vocabulary is the same conservative token set already used for
    revision/project evidence.

    CORE 3B-F: a persisted identifier is not proof of native evidence. The
    identity evidence records whether the title block was read natively, fused,
    or only by OCR. An OCR-only identity (``ocr_only_titleblock_identity`` or
    ``titleblock_evidence_origin="ocr"``) cannot authorize a revision claim, and
    an identity whose origin is not recorded as ``native``/``fused`` is
    unverifiable and fails closed. Filename agreement is never corroboration.
    """

    if context.identity_ambiguity:
        return CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_AMBIGUOUS
    raw = str(context.titleblock_identifier or "").strip()
    normalized = str(context.titleblock_normalized_identifier or "").strip()
    if not raw or not normalized:
        return CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_MISSING
    compact = _compact_token(raw)
    if (
        compact in _PLACEHOLDER_COMPACT
        or normalized in _PLACEHOLDER_COMPACT
        or not re.search(r"[A-Z0-9]", normalized)
        or re.fullmatch(r"0+", normalized)
    ):
        return CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_PLACEHOLDER
    origin = str(context.titleblock_evidence_origin or "").strip().lower()
    if context.ocr_only_titleblock_identity or origin == "ocr":
        # The title-block number itself was supplied only by OCR. Reusing it as
        # the base drawing would let one OCR reading bind two sheets.
        return CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_OCR_SUPPORTED
    if origin not in ("native", "fused"):
        # ``none``, a missing field on a legacy row, or an unrecognised future
        # value does not establish native/fused authority. Fail closed.
        return CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_AUTHORITY_UNPROVEN
    if context.identity_agreement not in (IDENT_AGREE, IDENT_TITLEBLOCK_ONLY):
        # ``filename_only`` has already failed the printed-identity requirement;
        # this is the residual non-conflicting/admitted identity check for a
        # filename/title-block disagreement or an unclassified agreement value.
        return CROSS_REVISION_REFUSAL_IDENTITY_UNPROVEN
    return None


def _required_field_authority_problem(context: _PageContext) -> str | None:
    """Return why a required revision/project field lacks native authority.

    The base drawing number and the revision/project values are independent
    evidence obligations. A native drawing number does not corroborate a value
    that OCR supplied, and a filename agreement proves neither. The identity
    layer now persists a per-field origin; an absent origin (a legacy row) is
    unresolved, not native, and fails closed.

    ``fused`` is deliberately not admitted for these fields: within one field it
    means OCR contributed part of the value, not that an independent native
    reading corroborated it. Native and fused *title-block identity* remain
    admitted by :func:`_printed_identity_problem`; only the required scalar
    fields are held to native origin.
    """

    for origins in (
        context.revision_evidence_origins,
        context.project_evidence_origins if context.project is not None else None,
    ):
        if origins is None:
            continue
        if not origins or any(origin != "native" for origin in origins):
            return CROSS_REVISION_REFUSAL_EVIDENCE_AUTHORITY_UNPROVEN
    return None


def _required_field_authority_refusal(
    left: _PageContext, right: _PageContext
) -> str | None:
    for context in (left, right):
        problem = _required_field_authority_problem(context)
        if problem:
            return problem
    return None


def _printed_identity_refusal(
    left: _PageContext, right: _PageContext
) -> str | None:
    problems = [
        problem
        for problem in (
            _printed_identity_problem(left),
            _printed_identity_problem(right),
        )
        if problem
    ]
    if not problems:
        return None
    return min(
        problems,
        key=lambda problem: _PRINTED_IDENTITY_REASON_PRIORITY.get(problem, 99),
    )


def _same_printed_base_identifier(
    left: _PageContext, right: _PageContext
) -> bool:
    return bool(
        not _printed_identity_problem(left)
        and not _printed_identity_problem(right)
        and left.titleblock_identifier
        and right.titleblock_identifier
        and left.titleblock_normalized_identifier
        and left.titleblock_normalized_identifier
        == right.titleblock_normalized_identifier
    )


def _cross_drawing_reference_matches(
    left: _PageContext,
    right: _PageContext,
    pair: frozenset[str],
    graph: Any,
) -> list[Any]:
    """Resolved printed references that name the *other* compared page.

    A page reference is relationship evidence only. It is neither a subject
    identity nor proof that the two marked subjects correspond; callers must
    still require the subject-local view-reference binding. This helper exists so
    a refusal can state precisely that the page-level reference exists but the
    subject-local authority is missing.
    """

    if graph is None or len(pair) != 2:
        return []
    if left.page_uid not in pair or right.page_uid not in pair:
        return []
    if not left.source_identifier or not right.source_identifier:
        return []
    if norm_identifier(left.source_identifier) == norm_identifier(right.source_identifier):
        return []
    identifiers = {
        left.page_uid: norm_identifier(left.source_identifier),
        right.page_uid: norm_identifier(right.source_identifier),
    }
    first, second = tuple(sorted(pair))
    matches: list[Any] = []
    for relationship in graph.relationships_between(first, second):
        if not getattr(relationship, "is_resolved", False):
            continue
        if getattr(relationship, "edge_type", None) not in (
            EDGE_DRAWING_REFERENCES,
            EDGE_DRAWING_MENTIONS,
        ):
            continue
        # Only an explicit printed reference/callout may supply the relationship.
        # A bare body number or a title-block identity is not an explicit
        # cross-drawing reference and must not unlock a revision difference.
        if str(getattr(relationship, "reference_type", "") or "") not in (
            REF_CALLOUT,
            REF_NOTE,
        ):
            continue
        # A fallback/inferred edge is not an independently observed printed
        # relationship. Only a direct (or explicitly confirmed) edge may unlock
        # the revision difference.
        if str(getattr(relationship, "basis", "") or "") == "inferred":
            continue
        source_page = str(getattr(relationship, "source_page_uid", "") or "")
        target_page = str(getattr(relationship, "target_page_uid", "") or "")
        if {source_page, target_page} != pair:
            continue
        target_identifier = norm_identifier(
            str(getattr(relationship, "target_identifier", "") or "")
        )
        if not target_identifier or target_identifier != identifiers.get(target_page):
            continue
        matches.append(relationship)
    return matches


def _cross_drawing_revision_evidence(
    left: _PageContext,
    right: _PageContext,
    pair: frozenset[str],
    graph: Any,
    observations: Mapping[tuple[str, tuple], DimensionObservation],
    subject: tuple,
    *,
    subject_local_admitted: bool = False,
) -> dict[str, Any] | None:
    """Evidence for a type-level comparison across two distinct drawings.

    The existing revision rule refuses any pair whose revision strings differ.
    That rule is correct for two revisions of one base drawing, but two
    *different* sheets normally have independent revision histories. This helper
    admits the latter only when all of the following hold:

    * the same subject pair is already bound by the subject-local CORE-Q5
      view-reference gate (a printed callout to exactly one target view, with
      both readings inside the referenced views);
    * a resolved printed drawing reference joins exactly the two pages;
    * each page carries a complete printed identifier and the identifiers differ;
    * both pages carry the same native project identity;
    * both revision fields are present, unambiguous, native and different;
    * the subject is a native printed type-level subject (never a level/grid or
      OCR reading) present on both pages.

    A page-level note/mention is *not* sufficient: it proves only that two
    drawings are related, not that the same marked element/property is the
    subject in both. The helper does not create identity, does not read the
    compared value and does not claim a revision chronology. The same-base
    revision path (CORE 3B) remains the only owner of "this is revision N of
    drawing X".
    """

    if not subject_local_admitted:
        return None
    if graph is None or len(pair) != 2 or not subject:
        return None
    if left.page_uid not in pair or right.page_uid not in pair:
        return None
    if not (left.source_ok and right.source_ok and left.identity_ok and right.identity_ok):
        return None
    if not left.project or not right.project or left.project != right.project:
        return None
    if left.project_ambiguous or right.project_ambiguous:
        return None
    if left.project_problem or right.project_problem:
        return None
    if not left.revision or not right.revision or left.revision == right.revision:
        return None
    if left.revision_ambiguous or right.revision_ambiguous:
        return None
    if left.revision_problem or right.revision_problem:
        return None
    if "native" not in left.revision_evidence_origins:
        return None
    if "native" not in right.revision_evidence_origins:
        return None
    if left.ocr_only_titleblock_identity or right.ocr_only_titleblock_identity:
        return None
    if not left.source_identifier or not right.source_identifier:
        return None
    if norm_identifier(left.source_identifier) == norm_identifier(right.source_identifier):
        return None
    if _same_printed_base_identifier(left, right):
        return None
    if _printed_identity_refusal(left, right) is not None:
        return None
    property_name = norm_identifier(str(subject[1] if len(subject) > 1 else ""))
    if property_name not in _CROSS_DRAWING_TYPE_LEVEL_PROPERTIES:
        return None
    if not str(subject[0] or "").upper().startswith("TYPELEVEL:"):
        return None
    source = observations.get((left.page_uid, subject))
    target = observations.get((right.page_uid, subject))
    if source is None or target is None:
        return None
    for observation in (source, target):
        if observation.validation_status != VALID_OK:
            return None
        if observation.basis not in (
            DIM_BASIS_NATIVE_GENERAL_ANNOTATION,
            DIM_BASIS_NATIVE_TAGGED_CHAIN,
        ):
            return None
        if observation.basis == DIM_BASIS_NATIVE_TAGGED_CHAIN and (
            "explicit_element_mark" not in str(observation.matching_basis or "")
        ):
            return None
    if not (source.page_uid in pair and target.page_uid in pair):
        return None

    matches = _cross_drawing_reference_matches(left, right, pair, graph)
    if not matches:
        return None

    def rank(item: Any) -> tuple:
        edge_priority = 0 if item.edge_type == EDGE_DRAWING_REFERENCES else 1
        return (
            edge_priority,
            -(float(item.confidence or 0.0)),
            str(item.reference_type or ""),
            str(item.edge_key or ""),
        )

    chosen = sorted(matches, key=rank)[0]
    return {
        "kind": "cross_drawing_revision",
        "basis": CROSS_DRAWING_REVISION_BASIS,
        "relationship_authority": CROSS_DRAWING_RELATIONSHIP_AUTHORITY,
        "edge_type": chosen.edge_type,
        "edge_basis": chosen.basis,
        "reference_type": chosen.reference_type,
        "reference_id": chosen.reference_id,
        "resolution_status": chosen.resolution_status,
        "confidence": chosen.confidence,
        "source_page_uid": left.page_uid,
        "target_page_uid": right.page_uid,
        "source_identifier": left.source_identifier,
        "target_identifier": right.source_identifier,
        "source_revision": left.revision,
        "target_revision": right.revision,
        "source_discipline": left.discipline,
        "target_discipline": right.discipline,
        "project": left.project,
        "revision_order_known": False,
        "revision_claim": False,
        "revision_semantics": "independent_drawing_revision_histories_no_order",
        "same_base_revision_pair": False,
        "physical_instance_correspondence": False,
        "value_used_for_correspondence": False,
        "advisory_authority": "advisory_type_level",
    }


def _identity_evidence_summary(
    left: _PageContext,
    right: _PageContext,
    *,
    admitted: bool,
    admission_reason: str | None,
) -> dict[str, Any]:
    """Structured identity provenance for an admitted or refused revision pair.

    The record is bound to the exact ``page_uid`` pair. It never promotes a
    filename to a printed base and never hides a competing-title-block
    ambiguity; the selected primary identifier is only one field.
    """

    def side(context: _PageContext) -> dict[str, Any]:
        return {
            "page_uid": context.page_uid,
            "page_index": context.page_index,
            "rel_path": context.rel_path,
            "printed_titleblock_identifier": context.titleblock_identifier,
            "normalized_printed_titleblock_identifier": (
                context.titleblock_normalized_identifier or None
            ),
            "filename_identifier": context.filename_identifier,
            "identifier_source": context.identifier_source or None,
            "agreement": context.identity_agreement or None,
            "ambiguity": context.identity_ambiguity,
            "titleblock_evidence_origin": context.titleblock_evidence_origin,
            "ocr_only_titleblock_identity": bool(
                context.ocr_only_titleblock_identity
            ),
            "revision_evidence_origins": list(
                context.revision_evidence_origins
            ),
            "project_evidence_origins": list(
                context.project_evidence_origins
            ),
        }

    return {
        "admitted": bool(admitted),
        "admission_reason": admission_reason,
        "identity_basis": "printed_titleblock_identifier",
        "ambiguity_evaluated": True,
        "competing_titleblock_identifiers": bool(
            left.identity_ambiguity or right.identity_ambiguity
        ),
        "source": side(left),
        "target": side(right),
    }


def _revision_proof_side(context: _PageContext) -> dict[str, Any]:
    return {
        "page_uid": context.page_uid,
        "page_index": context.page_index,
        "rel_path": context.rel_path,
        "source_identifier": context.source_identifier,
        "titleblock_identifier": context.titleblock_identifier,
        "normalized_titleblock_identifier": (
            context.titleblock_normalized_identifier or None
        ),
        "filename_identifier": context.filename_identifier,
        "identity_agreement": context.identity_agreement or None,
        "identity_ambiguity": context.identity_ambiguity,
        "identifier_source": context.identifier_source or None,
        "titleblock_evidence_origin": context.titleblock_evidence_origin,
        "ocr_only_titleblock_identity": bool(
            context.ocr_only_titleblock_identity
        ),
        "revision_evidence_origins": list(context.revision_evidence_origins),
        "project_evidence_origins": list(context.project_evidence_origins),
        "revision": context.revision,
        "project": context.project,
        "drawing_type": context.drawing_type,
        "drawing_category": context.drawing_category,
        "discipline": context.discipline,
        "scale": context.scale,
    }


def _revision_pair_proof(
    left: _PageContext, right: _PageContext
) -> tuple[dict[str, Any] | None, str | None]:
    """Prove that two pages are explicit revisions of the same base drawing.

    The proof is deliberately built only from already persisted title-block
    evidence. It never parses a revision suffix out of an identifier and never
    guesses a base number: the *whole printed* drawing identifier must be equal
    on both pages, and the distinct revisions must be explicit, non-placeholder
    values in the issue/revision fields. A drawing number that embeds the
    revision (for example ``...-A41``) is therefore refused unless the revision
    fields independently prove it, which this slice does not infer.

    A filename identity is never a printed base-drawing identity. A page whose
    identity layer reports ``filename_only``, whose printed title-block number is
    missing/placeholder, whose title-block evidence is OCR-only or of unverified
    origin, or whose persisted identity evidence contains a
    competing-title-block ambiguity is refused explicitly. The revision and
    project fields are checked independently: each must carry native per-field
    evidence, so a native drawing number cannot corroborate an OCR-read
    revision/project value. The proof also requires the same project, current
    source bytes and at least one positively agreeing drawing-context field
    (discipline, type or category) with no conflicting context field. Missing,
    ambiguous or conflicting evidence fails closed with an explicit reason.
    """

    if left.revision is None or right.revision is None:
        return None, CROSS_REVISION_REFUSAL_BASE_UNPROVEN
    if left.revision == right.revision:
        # Not a cross-revision pair; the ordinary same-revision path owns it.
        return None, None
    if left.revision_ambiguous or right.revision_ambiguous:
        return None, CROSS_REVISION_REFUSAL_BASE_UNPROVEN
    if left.revision_problem or right.revision_problem:
        return None, CROSS_REVISION_REFUSAL_BASE_UNPROVEN
    printed_problem = _printed_identity_refusal(left, right)
    if printed_problem:
        return None, printed_problem
    field_authority_problem = _required_field_authority_refusal(left, right)
    if field_authority_problem:
        return None, field_authority_problem
    if not left.identity_ok or not right.identity_ok:
        return None, CROSS_REVISION_REFUSAL_IDENTITY_UNPROVEN
    if not left.source_ok or not right.source_ok:
        return None, CROSS_REVISION_REFUSAL_SOURCE_UNPROVEN
    if (
        not left.titleblock_normalized_identifier
        or not right.titleblock_normalized_identifier
    ):
        # Defensive: a printed identity that passed the checks above is always
        # normalized, but a malformed context must still fail closed.
        return None, CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_MISSING
    if (
        left.titleblock_normalized_identifier
        != right.titleblock_normalized_identifier
    ):
        # Similar-looking numbers are not evidence of a common base drawing.
        return None, CROSS_REVISION_REFUSAL_BASE_UNPROVEN
    if (
        not left.project
        or not right.project
        or left.project_ambiguous
        or right.project_ambiguous
        or left.project_problem
        or right.project_problem
        or left.project != right.project
    ):
        return None, CROSS_REVISION_REFUSAL_PROJECT_UNPROVEN

    agreements: list[str] = []
    for name, a, b in (
        ("discipline", left.discipline, right.discipline),
        ("drawing_type", left.drawing_type, right.drawing_type),
        ("drawing_category", left.drawing_category, right.drawing_category),
    ):
        na, nb = norm_identifier(a), norm_identifier(b)
        if not na or not nb:
            continue
        if na != nb:
            return None, CROSS_REVISION_REFUSAL_CONTEXT_MISMATCH
        agreements.append(name)
    if not agreements:
        # No positive drawing-purpose evidence is not the same as compatible
        # purpose. Fail closed rather than pairing two same-numbered sheets whose
        # title blocks carry no usable context.
        return None, CROSS_REVISION_REFUSAL_CONTEXT_UNPROVEN

    admission_reason = (
        "complete_unambiguous_printed_titleblock_identifier_equal+"
        "distinct_explicit_revisions+same_project+compatible_drawing_context"
    )
    proof = {
        "kind": "drawing_revision_of",
        "basis": (
            "same_explicit_base_identifier+distinct_explicit_revisions+"
            "same_project+compatible_drawing_context"
        ),
        "admission_reason": admission_reason,
        "version": CROSS_REVISION_COMPARISON_VERSION,
        "base_identifier": left.titleblock_identifier,
        "normalized_base_identifier": left.titleblock_normalized_identifier,
        "identity_evidence": _identity_evidence_summary(
            left,
            right,
            admitted=True,
            admission_reason=admission_reason,
        ),
        "context_agreement": agreements,
        "revision_order_known": False,
        "revision_order_basis": "not_established_by_authoritative_metadata",
        "comparator_orientation": "ascending_page_uid",
        "advisory_authority": "advisory_type_level_revision_change",
        "source": _revision_proof_side(left),
        "target": _revision_proof_side(right),
    }
    return proof, None


def _revision_proof_for_comparator(
    proof: Mapping[str, Any] | None,
    source_page_uid: str,
    target_page_uid: str,
) -> dict[str, Any] | None:
    """Orient a revision proof to the comparator's actual source/target pair.

    The proof is built in ascending page-uid order, which is also the existing
    comparator orientation. A mismatch is never silently paired with the wrong
    revision: the proof is swapped only when both page ids prove the swap, and is
    otherwise discarded.
    """

    if not isinstance(proof, Mapping):
        return None
    source_side = proof.get("source")
    target_side = proof.get("target")
    if not isinstance(source_side, Mapping) or not isinstance(target_side, Mapping):
        return None
    proof_source = str(source_side.get("page_uid") or "")
    proof_target = str(target_side.get("page_uid") or "")
    if proof_source == source_page_uid and proof_target == target_page_uid:
        return dict(proof)
    if proof_source == target_page_uid and proof_target == source_page_uid:
        swapped = dict(proof)
        swapped["source"] = dict(target_side)
        swapped["target"] = dict(source_side)
        # The pair-level identity provenance must move with the sides it
        # describes; otherwise a swapped orientation would attach one page's
        # printed identifier/path to the other revision.
        identity_evidence = proof.get("identity_evidence")
        if isinstance(identity_evidence, Mapping):
            swapped_identity = dict(identity_evidence)
            swapped_identity["source"] = identity_evidence.get("target")
            swapped_identity["target"] = identity_evidence.get("source")
            swapped["identity_evidence"] = swapped_identity
        swapped["orientation_swapped"] = True
        return swapped
    return None


def _proven_revision_page_pairs(
    contexts: Mapping[str, _PageContext],
) -> dict[frozenset[str], dict[str, Any]]:
    """All proven explicit revision pairs among the run's pages.

    Pages are grouped by the complete normalized *printed* identifier and project
    number first, so only pages that already claim the same printed base drawing
    are considered. A filename-only identity is deliberately not a group key: it
    cannot establish a revision family. The number of pages sharing one base
    drawing is small; the resulting proofs are used for subject admission and
    for the bounded quarantine accounting. They are never persisted as a second
    relationship graph.
    """

    groups: dict[tuple[str, str], list[_PageContext]] = {}
    for context in contexts.values():
        if (
            not context.titleblock_normalized_identifier
            or not context.project
            or not context.revision
        ):
            continue
        groups.setdefault(
            (context.titleblock_normalized_identifier, context.project), []
        ).append(context)
    out: dict[frozenset[str], dict[str, Any]] = {}
    for group in groups.values():
        ordered = sorted(group, key=lambda context: context.page_uid)
        for index in range(len(ordered)):
            for other_index in range(index + 1, len(ordered)):
                proof, _reason = _revision_pair_proof(
                    ordered[index], ordered[other_index]
                )
                if proof:
                    out[
                        frozenset(
                            (
                                ordered[index].page_uid,
                                ordered[other_index].page_uid,
                            )
                        )
                    ] = proof
    return out


def _revision_side_with_anchor(
    side: Mapping[str, Any], anchor: Mapping[str, Any] | None
) -> dict[str, Any]:
    """Attach the comparator's exact value/chain evidence to one revision side."""

    out = dict(side)
    if not isinstance(anchor, Mapping):
        return out
    geometry = anchor.get("evidence_geometry")
    geometry = geometry if isinstance(geometry, Mapping) else {}
    out.update(
        {
            "value": anchor.get("value"),
            "raw_value": anchor.get("raw_value"),
            "unit": anchor.get("unit"),
            "unit_basis": anchor.get("unit_basis"),
            "pdf_x": anchor.get("pdf_x"),
            "pdf_y": anchor.get("pdf_y"),
            "chain_key": geometry.get("chain_key"),
            "scale": geometry.get("scale") or side.get("scale"),
            "evidence_basis": anchor.get("basis"),
            "validation_status": anchor.get("validation_status"),
        }
    )
    return out


def _duplicate_submission_side_with_anchor(
    side: Mapping[str, Any], anchor: Mapping[str, Any] | None
) -> dict[str, Any]:
    """Attach the comparator's exact value/geometry evidence to one submission."""

    out = dict(side)
    if not isinstance(anchor, Mapping):
        return out
    geometry = anchor.get("evidence_geometry")
    geometry = geometry if isinstance(geometry, Mapping) else {}
    out.update(
        {
            "value": anchor.get("value"),
            "raw_value": anchor.get("raw_value"),
            "unit": anchor.get("unit"),
            "unit_basis": anchor.get("unit_basis"),
            "pdf_x": anchor.get("pdf_x"),
            "pdf_y": anchor.get("pdf_y"),
            "text_bbox": geometry.get("text_bbox"),
            "evidence_bbox": geometry.get("evidence_bbox"),
            "dimension_line": geometry.get("dimension_line"),
            "boundaries": geometry.get("boundaries"),
            "declared_scale": geometry.get("declared_scale")
            or side.get("scale"),
            "annotation_key": geometry.get("annotation_key"),
            "evidence_basis": anchor.get("basis"),
            "validation_status": anchor.get("validation_status"),
        }
    )
    return out


def _grid_side_with_anchor(
    side: Mapping[str, Any], anchor: Mapping[str, Any] | None
) -> dict[str, Any]:
    """Attach the comparator's exact value/geometry evidence to one grid side."""

    out = dict(side)
    if not isinstance(anchor, Mapping):
        return out
    geometry = anchor.get("evidence_geometry")
    geometry = geometry if isinstance(geometry, Mapping) else {}
    out.update(
        {
            "value": anchor.get("value"),
            "raw_value": anchor.get("raw_value"),
            "unit": anchor.get("unit"),
            "unit_basis": anchor.get("unit_basis"),
            "pdf_x": anchor.get("pdf_x"),
            "pdf_y": anchor.get("pdf_y"),
            "evidence_basis": anchor.get("basis"),
            "validation_status": anchor.get("validation_status"),
            "grid_line_span_mm": geometry.get("grid_line_span_mm"),
            "printed_value_documentary": geometry.get("printed_value_documentary"),
            "scale_denominator": geometry.get("scale_denominator"),
            "grid_system_id": geometry.get("grid_system_id"),
        }
    )
    return out


def _cross_revision_quarantine_analysis(
    db: Database,
    run_id: str,
    contexts: Mapping[str, _PageContext],
    proven_pairs: Mapping[frozenset[str], Mapping[str, Any]],
    observations: Mapping[str, DimensionObservation],
) -> tuple[int, tuple[dict[str, Any], ...]]:
    """Count quarantined same-subject evidence on proven revision pairs.

    A quarantined chain never creates a ``shared_element_mark`` edge, so it
    cannot enter the comparator. It is still relevant evidence when the same
    explicit mark/property/direction exists on another explicit revision of the
    same base drawing. This records that limitation once per
    ``(revision pair, subject)`` and never turns it into a finding.

    Only current-extractor, evidence-compatible rows are counted. Legacy rows
    are history, not current unresolved evidence.
    """

    admitted: dict[str, set[tuple[str, str, str]]] = {}
    for observation in observations.values():
        admitted.setdefault(observation.page_uid, set()).add(
            dimension_subject(observation)
        )
    quarantined: dict[str, set[tuple[str, str, str]]] = {}
    statuses: dict[tuple[str, tuple[str, str, str]], set[str]] = {}
    try:
        rows = db.conn.execute(
            "SELECT page_uid, element_mark, property_name, direction, "
            "validation_status, extractor_version, chain_json "
            "FROM dimension_chains WHERE run_id = ? AND validation_status != ?",
            (run_id, VALID_OK),
        ).fetchall()
    except Exception:
        return 0, ()
    for row in rows:
        if (
            str(row["extractor_version"] or "")
            != TAGGED_DIMENSION_EXTRACTOR_VERSION
        ):
            continue
        property_name = str(row["property_name"] or "")
        direction = str(row["direction"] or "")
        if property_name not in _ALLOWED_PROPERTIES:
            continue
        try:
            import json

            chain_payload = json.loads(row["chain_json"] or "{}")
        except (TypeError, ValueError):
            continue
        compatible, _reason = chain_evidence_compatibility(chain_payload)
        if not compatible:
            continue
        page_uid = str(row["page_uid"] or "")
        mark = str(row["element_mark"] or "").strip()
        if not page_uid or not mark:
            continue
        subject = (
            norm_identifier(f"{_TYPE_LEVEL_PREFIX}{mark}"),
            norm_identifier(property_name),
            direction,
        )
        quarantined.setdefault(page_uid, set()).add(subject)
        statuses.setdefault((page_uid, subject), set()).add(
            str(row["validation_status"] or "quarantined")
        )

    examples: list[dict[str, Any]] = []
    count = 0
    for pair, proof in sorted(
        proven_pairs.items(), key=lambda item: tuple(sorted(item[0]))
    ):
        if not isinstance(proof, Mapping):
            continue
        pages = tuple(sorted(pair))
        if len(pages) != 2:
            continue
        left, right = pages
        left_subjects = admitted.get(left, set()) | quarantined.get(left, set())
        right_subjects = admitted.get(right, set()) | quarantined.get(right, set())
        for subject in sorted(left_subjects & right_subjects):
            if subject in admitted.get(left, set()) and subject in admitted.get(
                right, set()
            ):
                # Already a comparator subject (equal/different/incompatible).
                continue
            left_quarantined = subject in quarantined.get(left, set())
            right_quarantined = subject in quarantined.get(right, set())
            if not (left_quarantined or right_quarantined):
                continue
            count += 1
            if len(examples) < 10:
                proof_source = (
                    proof.get("source")
                    if isinstance(proof.get("source"), Mapping)
                    else {}
                )
                proof_target = (
                    proof.get("target")
                    if isinstance(proof.get("target"), Mapping)
                    else {}
                )
                examples.append(
                    {
                        "reason": "quarantined_cross_revision_evidence",
                        "subject": {
                            "element": subject[0],
                            "property": subject[1],
                            "direction": subject[2],
                        },
                        "source_page_uid": left,
                        "target_page_uid": right,
                        "source_revision": proof_source.get("revision"),
                        "target_revision": proof_target.get("revision"),
                        "base_identifier": proof.get("base_identifier"),
                        "quarantined_sides": sorted(
                            side
                            for side, value in (
                                ("source", left_quarantined),
                                ("target", right_quarantined),
                            )
                            if value
                        ),
                        "validation_status": sorted(
                            statuses.get((left, subject), set())
                            | statuses.get((right, subject), set())
                        ),
                    }
                )
    return count, tuple(examples)


def _pair_key(a: str, b: str) -> frozenset[str]:
    return frozenset((a, b))


def _contexts(db: Database, run_id: str) -> dict[str, _PageContext]:
    store = IndexStore(db)
    rows = db.conn.execute(
        """
        SELECT rp.page_uid, rp.page_index,
               rf.rel_path, rf.sha256 AS run_file_sha256,
               p.sha256 AS page_sha256, p.extraction_status
        FROM run_pages rp
        JOIN run_files rf ON rf.run_file_id = rp.run_file_id
        JOIN pages p ON p.page_uid = rp.page_uid
        WHERE rp.run_id = ?
        ORDER BY rp.page_uid
        """,
        (run_id,),
    ).fetchall()
    fields_by_page: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for row in db.conn.execute(
        "SELECT page_uid, field_key, field_value, method, label_text "
        "FROM titleblock_fields WHERE run_id = ? "
        "ORDER BY page_uid, field_key, rowid",
        (run_id,),
    ):
        key = str(row["field_key"] or "")
        value = str(row["field_value"] or "").strip()
        if not value:
            continue
        fields_by_page.setdefault(str(row["page_uid"]), {}).setdefault(key, []).append(
            {
                "value": value,
                "method": str(row["method"] or ""),
                "label_text": str(row["label_text"] or ""),
            }
        )

    out: dict[str, _PageContext] = {}
    for row in rows:
        puid = str(row["page_uid"])
        identity_row = store.get_identity_for_page(run_id, puid)
        # EV-9F: pair pages only through an identity the guard has not rejected.
        # A rejected number is not a printed drawing identity, so every
        # identifier column reads blank here exactly as for a page without a
        # number; the printed columns themselves are unchanged in the database.
        identity = (
            dict(effective_identity(identity_row))
            if identity_row is not None
            else None
        )
        fields = fields_by_page.get(puid, {})
        # Identity ambiguity lives in the persisted identity evidence, not in the
        # ``agreement`` vocabulary: ``agreement`` is one of agree/disagree/
        # filename_only/titleblock_only/none. Read the evidence explicitly and
        # independently re-derive competing admitted title-block identifiers so
        # this admission cannot be fooled by a selected primary value.
        identity_evidence: dict[str, Any] = {}
        if identity:
            try:
                parsed_evidence = json.loads(identity.get("evidence_json") or "{}")
                if isinstance(parsed_evidence, Mapping):
                    identity_evidence = dict(parsed_evidence)
            except (TypeError, ValueError):
                identity_evidence = {}
        # Per-field evidence authority persisted by the identity layer. A field
        # missing from this map (notably a legacy identity row written before the
        # map existed) is ``unknown`` and fails closed for cross-revision use.
        field_origins: dict[str, str] = {}
        raw_field_origins = identity_evidence.get("titleblock_field_origins")
        if isinstance(raw_field_origins, Mapping):
            for field_key, field_origin in raw_field_origins.items():
                key = str(field_key or "").strip()
                origin = str(field_origin or "").strip().lower()
                if key and origin:
                    field_origins[key] = origin

        def _field_origin(key: str) -> str:
            return field_origins.get(key, "unknown")

        identity_ambiguity = (
            str(identity_evidence.get("ambiguity") or "").strip() or None
        )
        if identity_ambiguity is None:
            competing_titleblock: set[str] = set()
            for hypothesis in identity_evidence.get("identifier_hypotheses") or ():
                if not isinstance(hypothesis, Mapping):
                    continue
                if not hypothesis.get("admitted"):
                    continue
                if not str(hypothesis.get("source") or "").startswith(
                    "titleblock"
                ):
                    continue
                normalized_hypothesis = str(
                    hypothesis.get("normalized") or ""
                ).strip()
                if normalized_hypothesis:
                    competing_titleblock.add(normalized_hypothesis)
            if len(competing_titleblock) > 1:
                identity_ambiguity = (
                    "multiple competing title-block identifiers: "
                    + ", ".join(sorted(competing_titleblock))
                )
        titleblock_identifier = (
            str(identity.get("titleblock_identifier") or "").strip() or None
            if identity
            else None
        )

        revision_values: set[str] = set()
        revision_origins: set[str] = set()
        revision_problem: str | None = None
        for key in ("issue", "revision"):
            for item in fields.get(key, ()):
                normalized, problem = _revision_evidence(
                    item.get("value"),
                    method=item.get("method"),
                    label_text=item.get("label_text"),
                )
                if normalized:
                    revision_values.add(normalized)
                    revision_origins.add(_field_origin(key))
                elif problem and revision_problem is None:
                    revision_problem = problem
        identity_revision_value = (
            identity.get("revision_issue") if identity else None
        )
        # ``drawing_identities.revision_issue`` is derived from the same title-block
        # fields. Re-validating it without the field's label would lose the
        # explicit ``REV`` evidence (notably a legitimate revision ``0``), so it is
        # only a fallback when the page has no issue/revision field at all.
        if identity_revision_value and not fields.get("issue") and not fields.get(
            "revision"
        ):
            identity_revision, identity_problem = _revision_evidence(
                identity_revision_value
            )
            if identity_revision:
                revision_values.add(identity_revision)
                # The fallback value came from the identity's issue field; use
                # its persisted per-field origin when available.
                fallback_origin = field_origins.get("issue") or field_origins.get(
                    "revision"
                )
                revision_origins.add(fallback_origin or "unknown")
            elif identity_problem and revision_problem is None:
                revision_problem = identity_problem
        revision_ambiguous = len(revision_values) > 1
        revision = next(iter(revision_values)) if len(revision_values) == 1 else None

        project_values: set[str] = set()
        project_origins: set[str] = set()
        project_problem: str | None = None
        for item in fields.get("project_number", ()):
            normalized, problem = _project_evidence(
                item.get("value"),
                method=item.get("method"),
                label_text=item.get("label_text"),
            )
            if normalized:
                project_values.add(normalized)
                project_origins.add(_field_origin("project_number"))
            elif problem and project_problem is None:
                project_problem = problem
        project_ambiguous = len(project_values) > 1
        project = next(iter(project_values)) if len(project_values) == 1 else None

        page_sha = str(row["page_sha256"] or "")
        file_sha = str(row["run_file_sha256"] or "")
        page_index = int(row["page_index"] or 0)
        # A page_uid is content-derived. If either hash or the page index no
        # longer reproduces it, the persisted evidence is not the current source.
        source_ok = bool(
            page_sha
            and file_sha
            and page_sha == file_sha
            and make_page_uid(page_sha, page_index) == puid
            and str(row["extraction_status"] or "") == PAGE_EXTRACTED
        )
        agreement = str((identity or {}).get("agreement") or "")
        identity_ok = bool(
            identity
            and str(identity.get("full_identifier") or "").strip()
            and agreement not in ("disagree", "ambiguous", "conflict")
        )
        out[puid] = _PageContext(
            page_uid=puid,
            page_index=page_index,
            rel_path=str(row["rel_path"] or ""),
            source_identifier=(
                str(identity.get("full_identifier") or "").strip() or None
                if identity
                else None
            ),
            normalized_identifier=(
                str(identity.get("normalized_identifier") or "").strip()
                if identity
                else ""
            ),
            titleblock_identifier=titleblock_identifier,
            titleblock_normalized_identifier=norm_identifier(
                titleblock_identifier
            ),
            filename_identifier=(
                str(identity.get("filename_identifier") or "").strip() or None
                if identity
                else None
            ),
            identifier_source=(
                str(identity.get("identifier_source") or "") if identity else ""
            ),
            identity_agreement=(
                str(identity.get("agreement") or "") if identity else ""
            ),
            identity_ambiguity=identity_ambiguity,
            titleblock_evidence_origin=(
                str(
                    identity_evidence.get("titleblock_evidence_origin") or ""
                ).strip()
                or None
            ),
            ocr_only_titleblock_identity=bool(
                identity_evidence.get("ocr_only_titleblock_identity")
            ),
            revision_evidence_origins=tuple(sorted(revision_origins)),
            project_evidence_origins=tuple(sorted(project_origins)),
            drawing_type=(
                str(identity.get("drawing_type") or "").strip() or None
                if identity
                else None
            ),
            drawing_category=(
                str(identity.get("drawing_category") or "").strip() or None
                if identity
                else None
            ),
            discipline=(
                str(identity.get("discipline") or "").strip() or None
                if identity
                else None
            ),
            drawing_title=(
                str(identity.get("drawing_title") or "").strip() or None
                if identity
                else None
            ),
            scale=(
                str(identity.get("scale") or "").strip() or None
                if identity
                else None
            ),
            revision=revision,
            revision_ambiguous=revision_ambiguous,
            revision_problem=revision_problem,
            project=project,
            project_ambiguous=project_ambiguous,
            project_problem=project_problem,
            source_ok=source_ok,
            identity_ok=identity_ok,
        )
    return out


def _admitted_observations(
    db: Database,
    run_id: str,
    contexts: Mapping[str, _PageContext],
    *,
    include_ocr: bool,
    include_general_annotations: bool = True,
) -> dict[str, DimensionObservation]:
    out: dict[str, DimensionObservation] = {}
    admitted_bases = {DIM_BASIS_NATIVE_TAGGED_CHAIN}
    if include_ocr:
        admitted_bases.add(DIM_BASIS_OCR_CORROBORATED_CHAIN)
    for puid, ctx in contexts.items():
        for observation in native_tagged_dimension_observations(
            db, run_id, puid, ctx.source_identifier, include_ocr=include_ocr
        ):
            if observation.basis not in admitted_bases:
                continue
            if observation.basis == DIM_BASIS_OCR_CORROBORATED_CHAIN:
                # Fail closed: an OCR-assisted observation must still carry the
                # complete native geometric provenance and the exact element
                # correspondence. OCR confidence is never sufficient evidence.
                geometry = dict(observation.evidence_geometry or {})
                provenance = geometry.get("ocr_provenance")
                if (
                    geometry.get("evidence_origins") != ["ocr"]
                    or not isinstance(provenance, Mapping)
                    or not provenance.get("observation_id")
                    or not provenance.get("ocr_source_file_sha256")
                    or not provenance.get("ocr_render_id")
                ):
                    continue
            if observation.validation_status != VALID_OK:
                continue
            if observation.element_type != ELEMENT_TYPE_COLUMN:
                continue
            if observation.unit != "mm" or observation.unit_basis != UNIT_BASIS_PRINTED_MM:
                continue
            if observation.property_name not in _ALLOWED_PROPERTIES:
                continue
            if not str(observation.element_identifier or "").startswith(
                _TYPE_LEVEL_PREFIX
            ):
                continue
            if "explicit_element_mark" not in str(observation.matching_basis or ""):
                continue
            out[stable_hash(
                "v1-native-observation",
                observation.page_uid,
                observation.element_identifier,
                observation.property_name,
                observation.direction,
                observation.value,
                observation.unit,
                observation.unit_basis,
            )] = observation
    if include_general_annotations:
        # General printed-dimension annotations are projected through the same
        # comparison contract. Only an admitted annotation (line + terminations
        # + agreeing declared scale) with a conservative printed-mark
        # association is present in this adapter.
        for puid, ctx in contexts.items():
            for observation in general_annotation_dimensions(
                db, run_id, puid, ctx.source_identifier
            ):
                out[stable_hash(
                    "v1-native-observation",
                    observation.page_uid,
                    observation.element_identifier,
                    observation.property_name,
                    observation.direction,
                    observation.value,
                    observation.unit,
                    observation.unit_basis,
                )] = observation
    return out


#: A printed title that identifies a sheet as a section/detail sheet. Two plan
#: sheets that both call out the same section/detail sheet are working from the
#: same engineering context (for example the four quadrants of one foundation
#: plan that all point at the same section sheet). This is used only to admit
#: general-annotation subjects that already carry the same printed mark,
#: property, direction, unit and scale; it never invents a mark or a value.
_SECTION_OR_DETAIL_TITLE_RE = re.compile(
    r"(?:SNI[DÐ]|DEILI|SECTION|DETAIL)", re.IGNORECASE
)


def _shared_section_context_pairs(
    graph: Any,
    contexts: Mapping[str, "_PageContext"] | None,
) -> tuple[set[frozenset[str]], dict[tuple[tuple, frozenset[str]], dict[str, Any]]]:
    """Sibling plan pages that call out the same section/detail sheet.

    A direct graph pair remains the primary relation. This second, bounded
    admission covers sheets of one drawing split across several pages (the
    reference-production foundation plan is printed as ``1/4``..``4/4``); they
    are not directly related to one another, but each calls out the same
    section/detail sheet. The pair must share discipline and project, both pages
    must have current source identity, and the shared target must itself be a
    section/detail sheet. No pair is inferred from a mere mention or a
    title-block note.
    """
    if graph is None or not contexts:
        return set(), {}
    reference_targets: dict[str, set[str]] = {}
    for relationship in getattr(graph, "relationships", ()):
        if relationship.edge_type != EDGE_DRAWING_REFERENCES:
            continue
        if not relationship.is_resolved:
            continue
        src = relationship.source_page_uid
        tgt = relationship.target_page_uid
        if not src or not tgt or src == tgt:
            continue
        if src not in contexts or tgt not in contexts:
            continue
        reference_targets.setdefault(src, set()).add(tgt)
    section_targets = {
        puid
        for puid, ctx in contexts.items()
        if ctx.drawing_title
        and _SECTION_OR_DETAIL_TITLE_RE.search(ctx.drawing_title)
    }
    if not section_targets:
        return set(), {}
    pairs: set[frozenset[str]] = set()
    evidence: dict[tuple[tuple, frozenset[str]], dict[str, Any]] = {}
    pages = sorted(reference_targets)
    for index, first in enumerate(pages):
        for second in pages[index + 1 :]:
            shared = reference_targets[first] & reference_targets[second]
            if not shared or first == second:
                continue
            shared_sections = shared & section_targets
            if not shared_sections:
                continue
            a = contexts[first]
            b = contexts[second]
            if not (a.source_ok and b.source_ok and a.identity_ok and b.identity_ok):
                continue
            if not a.discipline or a.discipline != b.discipline:
                continue
            if not a.project or a.project != b.project:
                continue
            if a.project_ambiguous or b.project_ambiguous:
                continue
            pairs.add(frozenset((first, second)))
            evidence[frozenset((first, second))] = {
                "edge_basis": "shared_section_reference_context",
                "shared_target_page_uids": sorted(shared_sections),
                "shared_target_identifiers": sorted(
                    str(contexts[puid].source_identifier or "")
                    for puid in shared_sections
                    if contexts.get(puid)
                ),
                "discipline": a.discipline,
                "project": a.project,
            }
    return pairs, evidence


def shared_section_context_pairs(
    db: Database,
    run_id: str,
    *,
    graph: Any = None,
) -> tuple[
    set[frozenset[str]], dict[frozenset[str], dict[str, Any]]
]:
    """Public, read-only access to the existing shared-section sibling relation.

    This is the **single** owner of the "two pages of one plan call out the same
    section/detail sheet" relationship. The V1 native comparison and the V2
    specialist planner both consume it, so the two execution paths cannot drift
    into different correspondence authorities. It performs no comparison and
    writes nothing.
    """
    graph = graph or build_cross_drawing_graph(db, run_id)
    contexts = _contexts(db, run_id)
    return _shared_section_context_pairs(graph, contexts)


def _page_relationship_evidence(
    graph: Any, pair: frozenset[str]
) -> dict[str, Any] | None:
    """Page-level relationship that joins two compared drawings.

    This is deliberately *not* a view relationship and it never claims a
    physical-instance correspondence. CORE-Q7 reserves the comparison-level
    ``relationship`` block for a validated view/view-reference relationship, so
    a page-level printed reference or shared-section relation is retained here as
    separate provenance on the comparison record. The printed reference and its
    resolution are copied from the existing relationship graph (never inferred);
    the printed value is never part of the correspondence.
    """

    if graph is None or len(pair) != 2:
        return None
    first, second = tuple(pair)
    resolved = [
        item
        for item in graph.relationships_between(first, second)
        if item.is_resolved and item.target_page_uid
    ]
    if not resolved:
        return None
    # Deterministic preference: a shared element mark is the strongest
    # type-level relation, then a confirmed/direct reference. Within one class
    # use confidence and then the stored edge identity, never iteration order.
    def rank(item: Any) -> tuple:
        edge_priority = 0 if item.edge_type == EDGE_SHARED_ELEMENT_MARK else 1
        return (
            edge_priority,
            -(item.confidence or 0.0),
            str(item.edge_type),
            str(item.source_page_uid),
            str(item.target_page_uid),
            str(item.edge_key or ""),
        )

    chosen = sorted(resolved, key=rank)[0]
    payload: dict[str, Any] = {
        "kind": "page_relationship",
        "edge_type": chosen.edge_type,
        "edge_basis": chosen.basis,
        "confidence": chosen.confidence,
        "resolution_status": chosen.resolution_status,
        "reference_id": chosen.reference_id,
        "reference_type": chosen.reference_type,
        "target_identifier": chosen.target_identifier,
        "marker_kind": chosen.marker_kind,
        "relationship_source_page_uid": chosen.source_page_uid,
        "relationship_target_page_uid": chosen.target_page_uid,
        "compared_page_uids": sorted(pair),
        "view_relationship_established": False,
        "physical_instance_correspondence": False,
        "value_used_for_correspondence": False,
    }
    if chosen.evidence:
        payload["edge_evidence"] = dict(chosen.evidence)
    return payload


def _general_annotation_subjects(
    observations: Mapping[str, DimensionObservation],
    graph: Any,
    contexts: Mapping[str, "_PageContext"] | None = None,
) -> tuple[
    dict[tuple, set[frozenset[str]]],
    dict[tuple[tuple, frozenset[str]], dict[str, Any]],
    dict[tuple[tuple, frozenset[str]], dict[str, Any]],
]:
    """Related page pairs that share a general-annotation type-level subject.

    A pair is admitted only when both pages carry the same printed mark and the
    same property/direction, and the existing relationship graph already joins
    those pages, or when both pages are sibling parts of one plan that call out
    the same section/detail sheet. No mark, value or relationship is invented
    and no same-value shortcut is used.

    Returns the admitted pairs, the validated relationship payload for each
    (subject, pair), and the separate page-level relationship provenance. The
    latter is never promoted into the CORE-Q7 ``relationship`` block because a
    page-level printed reference or shared-section relation establishes no
    view-to-view correspondence.
    """
    related = graph.resolved_page_pairs() if graph is not None else frozenset()
    shared_pairs, shared_evidence = _shared_section_context_pairs(graph, contexts)
    if not related and not shared_pairs:
        return {}, {}, {}
    pages_by_subject: dict[tuple, set[str]] = {}
    for observation in observations.values():
        if observation.basis != DIM_BASIS_NATIVE_GENERAL_ANNOTATION:
            continue
        pages_by_subject.setdefault(
            dimension_subject(observation), set()
        ).add(observation.page_uid)
    out: dict[tuple, set[frozenset[str]]] = {}
    relationship_by_pair: dict[tuple[tuple, frozenset[str]], dict[str, Any]] = {}
    page_relationship_by_pair: dict[
        tuple[tuple, frozenset[str]], dict[str, Any]
    ] = {}
    for subject, pages in pages_by_subject.items():
        pairs = {
            pair
            for pair in related
            if len(pair) == 2 and pair <= pages
        }
        for pair in pairs:
            page_relationship = _page_relationship_evidence(graph, pair)
            if page_relationship is not None:
                page_relationship_by_pair[(subject, pair)] = page_relationship
        for pair in shared_pairs:
            if pair <= pages:
                pairs.add(pair)
                relationship_by_pair[(subject, pair)] = {
                    **dict(shared_evidence.get(pair) or {}),
                    "element_mark": _subject_mark(subject),
                    "properties": [subject[1]] if len(subject) > 1 else [],
                    "shared_context_basis": "same_section_or_detail_reference",
                }
        if pairs:
            out[subject] = pairs
    return out, relationship_by_pair, page_relationship_by_pair


def _view_reference_evidence(
    links: tuple[Any, ...],
    subject: tuple,
    *,
    admitted: bool,
    reason: str | None = None,
) -> dict[str, Any]:
    """Compact, two-sided provenance for one view-reference subject binding."""

    first = links[0] if links else None
    target_view = (
        first.target_view_resolution.target_view
        if first is not None
        else None
    )
    source_view = first.source_view if first is not None else None
    source_page = first.source_page_uid if first is not None else None
    target_page = first.target_page_uid if first is not None else None
    payload: dict[str, Any] = {
        "kind": VIEW_REFERENCE_SCOPE,
        "version": VIEW_REFERENCE_BINDING_VERSION,
        "binding_status": "admitted" if admitted else reason,
        "correspondence_basis": VIEW_REFERENCE_CORRESPONDENCE,
        "value_independent_identity": True,
        "revision_claim": False,
        "element_mark": subject[0] if subject else None,
        "property_name": subject[1] if len(subject) > 1 else None,
        "direction": subject[2] if len(subject) > 2 else None,
        "source_page_uid": source_page,
        "target_page_uid": target_page,
        "source_drawing_identifier": (
            first.source_drawing_identifier if first is not None else None
        ),
        "target_drawing_identifier": (
            first.target_drawing_identifier if first is not None else None
        ),
        "source_view_key": source_view.view_key if source_view else None,
        "target_view_key": target_view.view_key if target_view else None,
        "source_view_heading": source_view.heading if source_view else None,
        "target_view_heading": target_view.heading if target_view else None,
        "printed_callout_labels": sorted(
            {
                str(link.printed_marker_label or "")
                for link in links
                if link.printed_marker_label
            }
        ),
        "reference_ids": sorted({int(link.reference_id) for link in links}),
        "link_keys": sorted({str(link.link_key) for link in links}),
        "target_view_resolution_basis": (
            first.target_view_resolution.basis if first is not None else None
        ),
        "evidence_bbox": (
            list(first.evidence_bbox)
            if first is not None and first.evidence_bbox
            else None
        ),
        "marker_bbox": (
            list(first.marker_bbox)
            if first is not None and first.marker_bbox
            else None
        ),
    }
    if not admitted and reason:
        payload["refusal_reason"] = reason
    return payload


def _view_reference_subject_gate(
    db: Database,
    run_id: str,
    contexts: Mapping[str, "_PageContext"],
    observations: Mapping[str, DimensionObservation],
    subjects: Mapping[tuple, set[frozenset[str]]],
    relationship_evidence: Mapping[tuple[tuple, frozenset[str]], Mapping[str, Any]],
    graph: Any | None = None,
) -> dict[str, Any]:
    """Apply the printed view reference as a scope constraint on subject binding.

    Only a cross-drawing pair that already carries a general-annotation subject
    and has no independent relationship evidence is scoped here. A pair that is
    joined *only* by printed drawing callouts may only compare readings that
    belong to the referenced source view and the uniquely resolved target view.
    An ambiguous, refused or unresolved callout refuses the subject comparison
    instead of silently falling back to the whole page.

    A pair that the existing graph joins by another relation (an explicit
    drawing mention or a shared section/detail context) keeps that independent
    relation; a callout never overrides it. This preserves the established
    CORE-Q1..Q4 and CORE 3B admissions while closing the page-level fallback for
    callout-only cross-drawing pairs.

    This function performs no comparison and writes nothing. It returns a
    deterministic gate map consumed by the existing page-pair loop.
    """

    independent_pairs: set[frozenset[str]] = set()
    if graph is not None:
        for relationship in getattr(graph, "relationships", ()):
            if not relationship.is_resolved or not relationship.target_page_uid:
                continue
            if relationship.edge_type == EDGE_DRAWING_REFERENCES:
                continue
            if relationship.source_page_uid == relationship.target_page_uid:
                continue
            independent_pairs.add(
                frozenset(
                    (relationship.source_page_uid, relationship.target_page_uid)
                )
            )

    scoped: list[tuple[tuple, frozenset[str]]] = []
    for subject, pairs in subjects.items():
        for pair in pairs:
            if (subject, pair) in relationship_evidence:
                # Shared-mark / shared-section context is independent evidence.
                continue
            if pair in independent_pairs:
                # An explicit mention or other graph relation already joins the
                # pages; the existing admission rule remains authoritative.
                continue
            pages = tuple(sorted(pair))
            left = contexts.get(pages[0])
            right = contexts.get(pages[1])
            if left is None or right is None:
                continue
            if _same_printed_base_identifier(left, right):
                # A revision relationship is owned by the existing CORE 3B proof.
                continue
            scoped.append((subject, pair))
    if not scoped:
        return {
            "status": VIEW_REFERENCE_STATUS_NOT_APPLICABLE,
            "reason": "no_cross_drawing_subject_pair",
            "pairs": {},
            "counts": {
                "considered": 0,
                "admitted": 0,
                "refused": 0,
                "refusal_counts": {},
            },
            "refusal_examples": (),
        }

    # Cheap prefilter: the view projection is only needed when a resolved
    # printed callout actually joins one of the scoped page pairs. This keeps a
    # large drawing set from paying the reference-resolution cost when its
    # subject pairs are joined by mentions or shared section contexts only.
    scoped_pairs = {pair for _subject, pair in scoped}
    callout_pairs: set[frozenset[str]] = set()
    for row in db.conn.execute(
        "SELECT page_uid, resolved_target_page_uid FROM 'references' "
        "WHERE run_id=? AND reference_type=? AND resolved_target_page_uid IS NOT NULL",
        (run_id, REF_CALLOUT),
    ):
        source_page = row[0]
        target_page = row[1]
        if not source_page or not target_page or source_page == target_page:
            continue
        pair = frozenset((source_page, target_page))
        if pair in scoped_pairs:
            callout_pairs.add(pair)
    if not callout_pairs:
        return {
            "status": VIEW_REFERENCE_STATUS_NOT_APPLICABLE,
            "reason": "no_printed_callout_between_subject_pages",
            "pairs": {},
            "counts": {
                "considered": 0,
                "admitted": 0,
                "refused": 0,
                "refusal_counts": {},
            },
            "refusal_examples": (),
        }
    scoped = [(subject, pair) for subject, pair in scoped if pair in callout_pairs]

    try:
        projection = build_view_reference_graph(db, IndexStore(db), run_id)
    except Exception as exc:  # fail closed: never claim a view-scoped binding
        reason = VIEW_REFERENCE_REFUSAL_EVIDENCE_UNAVAILABLE
        pairs = {
            key: {
                "admitted": False,
                "reason": reason,
                "evidence": _view_reference_evidence(
                    (), key[0], admitted=False, reason=reason
                ),
            }
            for key in scoped
        }
        return {
            "status": VIEW_REFERENCE_STATUS_FAILED,
            "reason": f"{type(exc).__name__}: {exc}",
            "pairs": pairs,
            "counts": {
                "considered": len(pairs),
                "admitted": 0,
                "refused": len(pairs),
                "refusal_counts": {reason: len(pairs)},
            },
            "refusal_examples": (),
        }
    if projection.stale_evidence:
        reason = VIEW_REFERENCE_REFUSAL_EVIDENCE_STALE
        pairs = {
            key: {
                "admitted": False,
                "reason": reason,
                "evidence": _view_reference_evidence(
                    (), key[0], admitted=False, reason=reason
                ),
            }
            for key in scoped
        }
        return {
            "status": VIEW_REFERENCE_STATUS_EVIDENCE_STALE,
            "reason": "; ".join(projection.stale_reasons) or reason,
            "pairs": pairs,
            "counts": {
                "considered": len(pairs),
                "admitted": 0,
                "refused": len(pairs),
                "refusal_counts": {reason: len(pairs)},
            },
            "refusal_examples": (),
        }

    links_by_pair: dict[frozenset[str], list[Any]] = {}
    for link in projection.links:
        if link.reference_type != REF_CALLOUT:
            continue
        source_page = link.source_page_uid
        target_page = link.target_page_uid
        if not source_page or not target_page or source_page == target_page:
            continue
        pair = frozenset((source_page, target_page))
        if pair in scoped_pairs:
            links_by_pair.setdefault(pair, []).append(link)

    # The observation's own persisted view assignment is independent evidence of
    # which view the reading belongs to. Only the native general-annotation
    # adapter (the same source that formed the candidate pair) is used here; an
    # OCR-derived or note-derived subject never authorizes this binding.
    in_view: set[tuple[str, tuple, str]] = set()
    for observation in observations.values():
        if observation.basis != DIM_BASIS_NATIVE_GENERAL_ANNOTATION:
            continue
        if not observation.view_key:
            continue
        in_view.add(
            (
                observation.page_uid,
                dimension_subject(observation),
                str(observation.view_key),
            )
        )

    gate: dict[tuple[tuple, frozenset[str]], dict[str, Any]] = {}
    refusal_counts: dict[str, int] = {}
    refusal_examples: list[dict[str, Any]] = []
    for subject, pair in scoped:
        links = tuple(links_by_pair.get(pair, ()))
        if not links:
            # No printed callout joins this pair; the existing relationship rule
            # (mention, shared section context, ...) is unchanged.
            continue
        admitted_links: list[Any] = []
        statuses: list[str] = []
        for link in links:
            if not link.admitted:
                statuses.append(link.relationship_status)
                continue
            source_view = link.source_view
            target_view = link.target_view_resolution.target_view
            if source_view is None or target_view is None:
                statuses.append(link.relationship_status)
                continue
            oriented = (
                link.source_page_uid,
                link.target_page_uid,
                source_view.view_key,
                target_view.view_key,
            )
            reverse = (
                link.target_page_uid,
                link.source_page_uid,
                target_view.view_key,
                source_view.view_key,
            )
            if (
                (oriented[0], subject, oriented[2]) in in_view
                and (oriented[1], subject, oriented[3]) in in_view
            ) or (
                (reverse[0], subject, reverse[2]) in in_view
                and (reverse[1], subject, reverse[3]) in in_view
            ):
                admitted_links.append(link)

        if admitted_links:
            gate[(subject, pair)] = {
                "admitted": True,
                "reason": None,
                "evidence": _view_reference_evidence(
                    tuple(admitted_links), subject, admitted=True
                ),
            }
            continue

        if any(link.admitted for link in links):
            reason = VIEW_REFERENCE_REFUSAL_SUBJECT_OUTSIDE_VIEW
        elif VIEW_LINK_AMBIGUOUS in statuses:
            reason = VIEW_REFERENCE_REFUSAL_AMBIGUOUS
        elif VIEW_LINK_REFUSED in statuses:
            reason = VIEW_REFERENCE_REFUSAL_REFUSED
        else:
            reason = VIEW_REFERENCE_REFUSAL_UNRESOLVED
        gate[(subject, pair)] = {
            "admitted": False,
            "reason": reason,
            "evidence": _view_reference_evidence(links, subject, admitted=False, reason=reason),
        }
        refusal_counts[reason] = refusal_counts.get(reason, 0) + 1
        if len(refusal_examples) < 10:
            pages = tuple(sorted(pair))
            refusal_examples.append(
                {
                    "reason": reason,
                    "element_mark": subject[0],
                    "property_name": subject[1] if len(subject) > 1 else None,
                    "direction": subject[2] if len(subject) > 2 else None,
                    "source_page_uid": pages[0],
                    "target_page_uid": pages[1],
                    "target_view_resolution": sorted(
                        {
                            str(link.target_view_resolution.status)
                            for link in links
                        }
                    ),
                }
            )

    if not gate:
        return {
            "status": VIEW_REFERENCE_STATUS_NOT_APPLICABLE,
            "reason": "no_printed_callout_between_subject_pages",
            "pairs": {},
            "counts": {
                "considered": 0,
                "admitted": 0,
                "refused": 0,
                "refusal_counts": {},
            },
            "refusal_examples": (),
        }
    admitted_count = sum(1 for item in gate.values() if item["admitted"])
    return {
        "status": VIEW_REFERENCE_STATUS_COMPLETED,
        "reason": None,
        "pairs": gate,
        "counts": {
            "considered": len(gate),
            "admitted": admitted_count,
            "refused": len(gate) - admitted_count,
            "refusal_counts": refusal_counts,
        },
        "refusal_examples": tuple(refusal_examples),
    }


def _subject_mark(subject: tuple) -> str:
    identifier = str(subject[0] if subject else "")
    return identifier.split(":", 1)[1] if identifier.upper().startswith("TYPELEVEL:") else identifier


def _edge_subjects(graph: Any) -> tuple[dict[tuple, set[frozenset[str]]], dict[tuple, dict]]:
    """Shared-mark edge evidence grouped by the type-level comparison subject."""

    by_subject: dict[tuple, set[frozenset[str]]] = {}
    edge_by_subject_pair: dict[tuple, dict] = {}
    for relationship in graph.relationships:
        if relationship.edge_type != EDGE_SHARED_ELEMENT_MARK:
            continue
        if not relationship.is_resolved:
            continue
        src = relationship.source_page_uid
        tgt = relationship.target_page_uid
        if not src or not tgt or src == tgt:
            continue
        evidence = relationship.evidence or {}
        if str(evidence.get("element_type") or "") != ELEMENT_TYPE_COLUMN:
            continue
        mark = str(evidence.get("element_mark") or "").strip()
        subject_identifier = str(evidence.get("subject_identifier") or "").strip()
        if not subject_identifier and mark:
            subject_identifier = f"{_TYPE_LEVEL_PREFIX}{mark}"
        if not subject_identifier:
            continue
        properties = evidence.get("properties")
        if not isinstance(properties, (list, tuple)):
            properties = ()
        for prop in properties:
            property_name = str(prop or "").strip()
            if property_name not in _ALLOWED_PROPERTIES:
                continue
            subject = (
                norm_identifier(subject_identifier),
                norm_identifier(property_name),
                _PROPERTY_DIRECTION[property_name],
            )
            pair = _pair_key(src, tgt)
            by_subject.setdefault(subject, set()).add(pair)
            edge_by_subject_pair[(subject, pair)] = {
                "edge_key": relationship.edge_key,
                "edge_basis": relationship.basis,
                "element_mark": mark,
                "properties": list(properties),
                "evidence": dict(evidence),
            }
    return by_subject, edge_by_subject_pair


def _comparison_anchor(observation: DimensionObservation | None) -> Mapping[str, Any] | None:
    if observation is None:
        return None
    return {
        "page_uid": observation.page_uid,
        "source_identifier": observation.source_identifier,
        "raw_value": observation.raw_value,
        "value": observation.value,
        "unit": observation.unit,
        "family": observation.family,
        "direction": observation.direction,
        "element_identifier": observation.element_identifier,
        "property_name": observation.property_name,
        "datum": observation.datum,
        "basis": observation.basis,
        "unit_basis": observation.unit_basis,
        "validation_status": observation.validation_status,
        "validation_note": observation.validation_note,
        "pdf_x": observation.pdf_x,
        "pdf_y": observation.pdf_y,
        "evidence_text": observation.evidence_text,
        "approximate": observation.basis == DIM_BASIS_MODEL_LOCALIZED,
        "element_type": observation.element_type,
        "matching_basis": observation.matching_basis,
        "evidence_geometry": (
            dict(observation.evidence_geometry)
            if observation.evidence_geometry
            else None
        ),
    }


def _comparison_subject_phrase(observation: DimensionObservation | None) -> str:
    """The truthful subject phrase used in the operator-facing reason text."""
    if observation is not None and str(
        getattr(observation, "basis", "") or ""
    ) == DUPLICATE_SUBMISSION_BASIS:
        return "duplicate-submission layout dimension/direction"
    if observation is not None and "member_profile_designation" in str(
        getattr(observation, "matching_basis", "") or ""
    ):
        return "profile-designated member type/property/direction"
    return "explicitly marked element/property/direction"


def _submission_label(side: Mapping[str, Any]) -> str:
    """A truthful human label for one duplicate-submission side.

    No printed drawing number is invented. The source file name, page and
    printed submission date are the facts the reviewer can verify.
    """

    rel_path = str(side.get("rel_path") or "")
    file_name = re.split(r"[\\/]", rel_path)[-1] if rel_path else "óþekkt skrá"
    page_index = side.get("page_index")
    page = (
        f"blaðsíða {int(page_index) + 1}"
        if isinstance(page_index, int)
        else "blaðsíða óþekkt"
    )
    date = str(side.get("submission_date") or "").strip()
    date_text = f", innsending {date}" if date else ""
    return f"{file_name} ({page}{date_text})"


def _comparison_type_for(observation: DimensionObservation | None) -> str | None:
    if observation is None:
        return None
    return (
        COMPARISON_TYPE_ELEVATION
        if observation.family == "level"
        else COMPARISON_TYPE_NUMERIC
    )


def _orient_cross_drawing_revision(
    payload: Mapping[str, Any] | None,
    source_page_uid: str,
    target_page_uid: str,
) -> dict[str, Any] | None:
    """Orient cross-drawing evidence to the comparator's actual side order."""

    if not payload:
        return None
    oriented = dict(payload)
    source = str(oriented.get("source_page_uid") or "")
    target = str(oriented.get("target_page_uid") or "")
    if source == source_page_uid and target == target_page_uid:
        return oriented
    if source == target_page_uid and target == source_page_uid:
        for left_key, right_key in (
            ("source_page_uid", "target_page_uid"),
            ("source_identifier", "target_identifier"),
            ("source_revision", "target_revision"),
            ("source_discipline", "target_discipline"),
        ):
            oriented[left_key], oriented[right_key] = (
                oriented.get(right_key),
                oriented.get(left_key),
            )
        oriented["side_orientation"] = "swapped_to_comparator"
        return oriented
    # The evidence is bound to the pair, but its explicit side attribution could
    # not be matched to the comparator. Do not present a guessed orientation.
    oriented["side_orientation"] = "unverified"
    return oriented


def _comparison_record(
    *,
    run_id: str,
    outcome: str,
    comparison_state: str,
    reason: str,
    source: DimensionObservation | None,
    target: DimensionObservation | None,
    delta: float | None = None,
    source_page_uid: str | None = None,
    target_page_uid: str | None = None,
    relationship: Mapping[str, Any] | None = None,
    page_relationship: Mapping[str, Any] | None = None,
    source_context: _PageContext | None = None,
    target_context: _PageContext | None = None,
    subject_observations: Any | None = None,
    pair_selection: str = "all_pairs",
    view_evidence: Mapping[str, Any] | None = None,
    revision_pair: Mapping[str, Any] | None = None,
    revision_refusal: Mapping[str, Any] | None = None,
    cross_drawing_revision: Mapping[str, Any] | None = None,
    duplicate_submission: Mapping[str, Any] | None = None,
    grid_correspondence: Mapping[str, Any] | None = None,
) -> Mapping[str, Any]:
    """Mirror the existing durable comparison shape for cross-run dedupe.

    The key prefix and key inputs intentionally match the existing V2 durable
    comparison record: the *same* logical evidence pair has one comparison
    identity regardless of which V1/V2 path observed it. The payload additionally
    names the V1 pipeline, scope and correspondence basis so provenance is never
    confused.
    """

    src = _comparison_anchor(source)
    tgt = _comparison_anchor(target)
    src_page = source.page_uid if source else (source_page_uid or "")
    tgt_page = target.page_uid if target else (target_page_uid or "")
    oriented_cross_drawing = _orient_cross_drawing_revision(
        cross_drawing_revision, src_page, tgt_page
    )
    ocr_sides = sorted(
        side
        for side, obs in (("source", source), ("target", target))
        if obs is not None and obs.basis == DIM_BASIS_OCR_CORROBORATED_CHAIN
    )
    ocr_involved = bool(ocr_sides)
    annotation_involved = any(
        obs is not None and obs.basis == DIM_BASIS_NATIVE_GENERAL_ANNOTATION
        for obs in (source, target)
    )
    member_profile_involved = any(
        obs is not None
        and "member_profile_designation"
        in str(getattr(obs, "matching_basis", "") or "")
        for obs in (source, target)
    )
    cross_view = bool(view_evidence)
    duplicate_submission_scope = bool(duplicate_submission)
    grid_correspondence_scope = bool(grid_correspondence)
    oriented_revision_pair = _revision_proof_for_comparator(
        revision_pair, src_page, tgt_page
    )
    cross_revision = bool(oriented_revision_pair)
    pipeline = (
        "v1_ocr_assisted"
        if ocr_involved
        else "v1_grid_correspondence"
        if grid_correspondence_scope
        else "v1_duplicate_submission"
        if duplicate_submission_scope
        else "v1_general_annotation"
        if annotation_involved
        else "v1_cross_view"
        if cross_view
        else "v1_cross_revision"
        if cross_revision
        else "v1_native"
    )
    # Where each measurement was observed is per-side evidence. It is not proof
    # that the two views correspond, so it is never stored under the comparison
    # relationship field names.
    source_observation_view_key = str((source.view_key if source else "") or "")
    target_observation_view_key = str((target.view_key if target else "") or "")
    key_inputs = [
        "v2-comparison",
        SKILL_DIMENSION_CONSISTENCY_VERSION,
        outcome,
        src_page,
        tgt_page,
        (source.element_identifier if source else ""),
        (source.property_name if source else ""),
        (source.direction if source else ""),
        (round(float(source.value), 3) if source else ""),
        (source.unit if source else ""),
        (source.datum if source else ""),
        (round(float(source.pdf_x or 0), 2) if source else ""),
        (round(float(source.pdf_y or 0), 2) if source else ""),
        (target.page_uid if target else ""),
        (round(float(target.value), 3) if target else ""),
        (target.unit if target else ""),
        (target.datum if target else ""),
        (round(float(target.pdf_x or 0), 2) if target else ""),
        (round(float(target.pdf_y or 0), 2) if target else ""),
    ]
    if cross_view:
        # Only the new same-sheet claim carries view identity. Appending empty
        # view keys to every existing page-level claim would change its durable
        # comparison identity and break V1/V2 deduplication.
        key_inputs.extend(
            [source_observation_view_key, target_observation_view_key]
        )
    if cross_revision and oriented_revision_pair is not None:
        # A revision change is a different engineering context from the same
        # value on the same revision. Include the proven base and both explicit
        # revisions so a revision edit creates a new claim identity rather than
        # silently refreshing the old one.
        proof_source = oriented_revision_pair.get("source") or {}
        proof_target = oriented_revision_pair.get("target") or {}
        key_inputs.extend(
            [
                oriented_revision_pair.get("normalized_base_identifier") or "",
                proof_source.get("revision") or "",
                proof_target.get("revision") or "",
            ]
        )
    if duplicate_submission_scope:
        # The correspondence identity is part of the durable comparison identity.
        # A changed project/title/scale/source pair or a changed matched geometry
        # is a different claim and must not silently refresh an older row.
        duplicate_payload = dict(duplicate_submission or {})
        duplicate_identity = dict(duplicate_payload.get("identity") or {})
        key_inputs.extend(
            [
                DUPLICATE_SUBMISSION_VERSION,
                duplicate_payload.get("correspondence_basis") or "",
                duplicate_identity.get("project_identity_sha256") or "",
                duplicate_identity.get("drawing_title_sha256") or "",
                duplicate_identity.get("scale") or "",
                tuple(duplicate_identity.get("source_sha256") or ()),
                source_observation_view_key,
                target_observation_view_key,
            ]
        )
    if grid_correspondence_scope:
        # A changed confirmed grid system, axis pair or per-side scale cohort is
        # a different claim and must not silently refresh an older row. The
        # printed value is already part of the comparator identity above.
        grid_payload = dict(grid_correspondence or {})
        key_inputs.extend(
            [
                str(grid_payload.get("version") or ""),
                str(grid_payload.get("correspondence_version") or ""),
                str(grid_payload.get("system_id") or ""),
                str(grid_payload.get("orientation") or ""),
                tuple(grid_payload.get("axis_pair") or ()),
                str(
                    (grid_payload.get("source") or {}).get("scale_denominator")
                    or ""
                ),
                str(
                    (grid_payload.get("target") or {}).get("scale_denominator")
                    or ""
                ),
            ]
        )
    key = stable_hash(*key_inputs)
    relationship_payload = dict(relationship or {})
    # Comparison-level view keys mean one thing only: a view relationship that
    # was independently established for this pair. A same-sheet cross-view pass
    # provides its own validated pair; a CORE-Q5 printed view reference provides
    # one only after the gate admitted the subject binding. A page-level
    # shared-section or body-mention relation establishes no view correspondence
    # and therefore carries no comparison-level view keys.
    relationship_source_view_key = ""
    relationship_target_view_key = ""
    if cross_view:
        source_view = (
            view_evidence.get("source_view")
            if isinstance(view_evidence.get("source_view"), Mapping)
            else {}
        )
        target_view = (
            view_evidence.get("target_view")
            if isinstance(view_evidence.get("target_view"), Mapping)
            else {}
        )
        relationship_source_view_key = str(
            source_view.get("view_key")
            or source_observation_view_key
            or ""
        )
        relationship_target_view_key = str(
            target_view.get("view_key")
            or target_observation_view_key
            or ""
        )
        if not relationship_payload:
            relationship_payload = {
                "kind": "same_sheet_cross_view_explicit_element_mark",
                "page_uid": src_page,
                "source_view_key": relationship_source_view_key,
                "target_view_key": relationship_target_view_key,
                "correspondence_basis": CROSS_VIEW_CORRESPONDENCE,
            }
    elif (
        str(relationship_payload.get("kind") or "") == VIEW_REFERENCE_SCOPE
        and str(relationship_payload.get("binding_status") or "") == "admitted"
    ):
        relationship_source_view_key = str(
            relationship_payload.get("source_view_key") or ""
        )
        relationship_target_view_key = str(
            relationship_payload.get("target_view_key") or ""
        )
    revision_pair_payload: dict[str, Any] | None = None
    if cross_revision and oriented_revision_pair is not None:
        revision_pair_payload = dict(oriented_revision_pair)
        revision_pair_payload["source"] = _revision_side_with_anchor(
            oriented_revision_pair.get("source") or {}, src
        )
        revision_pair_payload["target"] = _revision_side_with_anchor(
            oriented_revision_pair.get("target") or {}, tgt
        )
        revision_pair_payload["element_identifier"] = (
            (source.element_identifier if source else None)
            or (target.element_identifier if target else None)
        )
        revision_pair_payload["property_name"] = (
            (source.property_name if source else None)
            or (target.property_name if target else None)
        )
        revision_pair_payload["direction"] = (
            (source.direction if source else None)
            or (target.direction if target else None)
        )
        # The numeric difference is reported as a magnitude only. Its sign is
        # the comparator's page-uid orientation, never a revision chronology.
        revision_pair_payload["delta"] = delta
        # Stored self-check: the revision label, page, value, unit and chain key
        # on each side must be the exact comparator evidence for that side.
        source_side = revision_pair_payload.get("source") or {}
        target_side = revision_pair_payload.get("target") or {}
        source_anchor = src or {}
        target_anchor = tgt or {}
        source_geometry = source_anchor.get("evidence_geometry") or {}
        target_geometry = target_anchor.get("evidence_geometry") or {}
        revision_pair_payload["attribution_consistent"] = bool(
            source_side.get("page_uid") == source_anchor.get("page_uid")
            and target_side.get("page_uid") == target_anchor.get("page_uid")
            and source_side.get("value") == source_anchor.get("value")
            and target_side.get("value") == target_anchor.get("value")
            and (source_side.get("unit") or "") == (source_anchor.get("unit") or "")
            and (target_side.get("unit") or "") == (target_anchor.get("unit") or "")
            and (
                not source_side.get("chain_key")
                or not source_geometry.get("chain_key")
                or source_side.get("chain_key") == source_geometry.get("chain_key")
            )
            and (
                not target_side.get("chain_key")
                or not target_geometry.get("chain_key")
                or target_side.get("chain_key") == target_geometry.get("chain_key")
            )
        )
    duplicate_submission_payload: dict[str, Any] | None = None
    if duplicate_submission_scope:
        duplicate_submission_payload = dict(duplicate_submission or {})
        duplicate_submission_payload["source"] = (
            _duplicate_submission_side_with_anchor(
                duplicate_submission_payload.get("source") or {}, src
            )
        )
        duplicate_submission_payload["target"] = (
            _duplicate_submission_side_with_anchor(
                duplicate_submission_payload.get("target") or {}, tgt
            )
        )
        duplicate_submission_payload["element_identifier"] = (
            (source.element_identifier if source else None)
            or (target.element_identifier if target else None)
        )
        duplicate_submission_payload["property_name"] = (
            (source.property_name if source else None)
            or (target.property_name if target else None)
        )
        duplicate_submission_payload["direction"] = (
            (source.direction if source else None)
            or (target.direction if target else None)
        )
        duplicate_submission_payload["delta"] = delta
        duplicate_source = duplicate_submission_payload.get("source") or {}
        duplicate_target = duplicate_submission_payload.get("target") or {}
        duplicate_submission_payload["attribution_consistent"] = bool(
            duplicate_source.get("page_uid") == src_page
            and duplicate_target.get("page_uid") == tgt_page
            and duplicate_source.get("value")
            == ((src or {}).get("value"))
            and duplicate_target.get("value")
            == ((tgt or {}).get("value"))
            and (duplicate_source.get("unit") or "")
            == (((src or {}).get("unit")) or "")
            and (duplicate_target.get("unit") or "")
            == (((tgt or {}).get("unit")) or "")
        )
        # Preserve the adapter's explicit identity classification: the
        # correspondence is never itself a drawing identity, but if the identity
        # layer already resolved the same native printed number on both documents
        # that corroboration is kept rather than erased.
        duplicate_submission_payload["not_a_drawing_identity"] = True
        duplicate_submission_payload.setdefault(
            "authoritative_drawing_number", False
        )
        duplicate_submission_payload.setdefault("printed_sheet_identifier", None)
        duplicate_submission_payload.setdefault(
            "printed_identity_is_correspondence", False
        )
    grid_correspondence_payload: dict[str, Any] | None = None
    if grid_correspondence_scope:
        grid_correspondence_payload = dict(grid_correspondence or {})
        grid_correspondence_payload["source"] = _grid_side_with_anchor(
            grid_correspondence_payload.get("source") or {}, src
        )
        grid_correspondence_payload["target"] = _grid_side_with_anchor(
            grid_correspondence_payload.get("target") or {}, tgt
        )
        grid_correspondence_payload["element_identifier"] = (
            (source.element_identifier if source else None)
            or (target.element_identifier if target else None)
        )
        grid_correspondence_payload["property_name"] = (
            (source.property_name if source else None)
            or (target.property_name if target else None)
        )
        grid_correspondence_payload["direction"] = (
            (source.direction if source else None)
            or (target.direction if target else None)
        )
        grid_correspondence_payload["delta"] = delta
        grid_source = grid_correspondence_payload.get("source") or {}
        grid_target = grid_correspondence_payload.get("target") or {}
        grid_correspondence_payload["attribution_consistent"] = bool(
            grid_source.get("page_uid") == src_page
            and grid_target.get("page_uid") == tgt_page
            and grid_source.get("value") == ((src or {}).get("value"))
            and grid_target.get("value") == ((tgt or {}).get("value"))
            and (grid_source.get("unit") or "")
            == (((src or {}).get("unit")) or "")
            and (grid_target.get("unit") or "")
            == (((tgt or {}).get("unit")) or "")
        )
        grid_correspondence_payload.setdefault(
            "same_physical_grid_line_claimed", False
        )
        grid_correspondence_payload.setdefault("physical_instance_identity", False)
        grid_correspondence_payload.setdefault(
            "printed_value_used_for_identity", False
        )
    return {
        "kind": "pair_comparison",
        "comparison_family": "dimension_consistency",
        "comparison_pipeline": pipeline,
        "pipeline": pipeline,
        "evidence_class": (
            "ocr_geometry_corroborated"
            if ocr_involved
            else "native_geometry_grid_correspondence"
            if grid_correspondence_scope
            else "native_geometry_layout_correspondence"
            if duplicate_submission_scope
            else "native_geometry_mark_association"
            if annotation_involved
            else "verified"
        ),
        "provenance_class": (
            "deterministic_ocr_corroborated"
            if ocr_involved
            else "deterministic_native_advisory"
            if annotation_involved or duplicate_submission_scope
            else "deterministic_native"
        ),
        "ocr_assisted": ocr_involved,
        "ocr_corroborated_sides": ocr_sides,
        "scope": (
            GRID_SUBJECT_COMPARISON_SCOPE
            if grid_correspondence_scope
            else DUPLICATE_SUBMISSION_SCOPE
            if duplicate_submission_scope
            else CROSS_REVISION_SCOPE
            if cross_revision
            else CROSS_VIEW_SCOPE
            if cross_view
            else "type_level"
        ),
        "classification": (
            "revision_change"
            if cross_revision and outcome == DCMP_DIFFERENT
            else "duplicate_submission_change"
            if duplicate_submission_scope and outcome == DCMP_DIFFERENT
            else "duplicate_submission_layout"
            if duplicate_submission_scope
            else "grid_axis_span_disagreement"
            if grid_correspondence_scope and outcome == DCMP_DIFFERENT
            else "grid_axis_span_agreement"
            if grid_correspondence_scope
            else "member_profile_association"
            if member_profile_involved
            else "mark_association"
            if annotation_involved
            else None
        ),
        "correspondence_basis": (
            GRID_SUBJECT_CORRESPONDENCE
            if grid_correspondence_scope
            else DUPLICATE_SUBMISSION_CORRESPONDENCE
            if duplicate_submission_scope
            else CROSS_REVISION_CORRESPONDENCE
            if cross_revision
            else CROSS_VIEW_CORRESPONDENCE
            if cross_view
            else "member_profile_designation+dimension_line_association"
            if member_profile_involved
            else "printed_element_mark+dimension_line_association+explicit_cross_drawing_reference"
            if annotation_involved and oriented_cross_drawing
            else "printed_element_mark+dimension_line_association"
            if annotation_involved
            else "explicit_element_mark+shared_element_mark_edge+explicit_cross_drawing_reference"
            if oriented_cross_drawing
            else "explicit_element_mark+shared_element_mark_edge"
        ),
        "advisory_authority": (
            GRID_SUBJECT_COMPARISON_AUTHORITY
            if grid_correspondence_scope
            else "advisory_type_level_duplicate_submission"
            if duplicate_submission_scope
            else "advisory_type_level_revision_change"
            if cross_revision
            else "advisory_type_level_cross_view"
            if cross_view
            else None
        ),
        "comparison_method": "skill_dimension.compare_dimension_pairs",
        "native_dimension_comparison_version": NATIVE_DIMENSION_COMPARISON_VERSION,
        "cross_view": dict(view_evidence) if view_evidence else None,
        "revision_pair": revision_pair_payload,
        "revision_pair_refusal": (
            dict(revision_refusal) if revision_refusal else None
        ),
        "revision_basis": (
            CROSS_DRAWING_REVISION_BASIS
            if oriented_cross_drawing
            else "proven_same_base_revision_pair"
            if cross_revision
            else None
        ),
        "cross_drawing_revision": (
            dict(oriented_cross_drawing) if oriented_cross_drawing else None
        ),
        "duplicate_submission": duplicate_submission_payload,
        "grid_correspondence": grid_correspondence_payload,
        "comparison_key": key,
        "run_id": run_id,
        "source_page_uid": src_page or None,
        "target_page_uid": tgt_page or None,
        # Comparison-level view keys are validated relationship evidence only.
        "source_view_key": relationship_source_view_key or None,
        "target_view_key": relationship_target_view_key or None,
        # The exact view each reading was observed in. This proves observation
        # location, never correspondence to the other side's view.
        "source_observation_view_key": source_observation_view_key or None,
        "target_observation_view_key": target_observation_view_key or None,
        "skill_id": SKILL_DIMENSION_CONSISTENCY,
        "skill_version": SKILL_DIMENSION_CONSISTENCY_VERSION,
        "comparison_type": _comparison_type_for(source or target),
        "outcome": outcome,
        "comparison_state": comparison_state,
        "subject_key": stable_hash(
            "v2-dimension-subject",
            (source.element_identifier if source else None)
            or (target.element_identifier if target else None)
            or "",
            (source.property_name if source else None)
            or (target.property_name if target else None)
            or "",
            (source.direction if source else None)
            or (target.direction if target else None)
            or "",
        ),
        "comparison_group": "|".join(
            filter(
                None,
                [
                    (source.element_identifier if source else None)
                    or (target.element_identifier if target else None),
                    (source.property_name if source else None)
                    or (target.property_name if target else None),
                ],
            )
        ),
        "element_type": (
            (source.element_type if source else None)
            or (target.element_type if target else None)
        ),
        "reason": reason,
        "element_identifier": (
            (source.element_identifier if source else None)
            or (target.element_identifier if target else None)
        ),
        "property_name": (
            (source.property_name if source else None)
            or (target.property_name if target else None)
        ),
        "direction": (
            (source.direction if source else None)
            or (target.direction if target else None)
        ),
        "source": src,
        "target": tgt,
        "delta": round(float(delta), 6) if delta is not None else None,
        "evidence_authority": (
            "no_source_evidence"
            if source is None and target is None
            else "ai_supported_candidate"
            if (
                (source is not None and source.basis == DIM_BASIS_MODEL_LOCALIZED)
                or (target is not None and target.basis == DIM_BASIS_MODEL_LOCALIZED)
            )
            else "ocr_corroborated_candidate"
            if ocr_involved
            else "native_mark_association_candidate"
            if annotation_involved
            else "verified_native"
        ),
        "relationship": relationship_payload,
        # A page-level printed reference or shared-section relation is kept
        # separate from the CORE-Q7 ``relationship`` block. It records why the
        # drawings are related without claiming a view correspondence, a
        # physical-instance identity or a value-derived correspondence.
        "page_relationship": (
            dict(page_relationship) if page_relationship else None
        ),
        # Every distinct supporting observation for the subject, even when the
        # bounded subject-anchor selection does not perform every pairwise
        # comparison. This preserves the evidence without multiplying duplicate
        # operator-facing questions.
        "subject_observations": [dict(item) for item in (subject_observations or [])],
        "pair_selection": pair_selection,
        "source_revision": source_context.revision if source_context else None,
        "target_revision": target_context.revision if target_context else None,
        "source_project": source_context.project if source_context else None,
        "target_project": target_context.project if target_context else None,
    }


def _comparison_state(value: str) -> str:
    return {
        DCMP_EQUAL: CSTATE_COMPARABLE_EQUAL,
        DCMP_DIFFERENT: CSTATE_COMPARABLE_DIFFERENT,
        DCMP_NOT_COMPARABLE: CSTATE_NOT_COMPARABLE,
    }.get(value, CSTATE_NOT_COMPARABLE)


def _ensure_visual_run(
    store: VisualStore,
    run_id: str,
    *,
    index_digest: str,
    input_digest: str,
) -> str:
    vrid = stable_hash(
        "v1-native-dimension-comparison-run",
        NATIVE_DIMENSION_COMPARISON_VERSION,
        run_id,
        index_digest,
        input_digest,
    )
    existing = store.get_visual_run(vrid)
    if existing:
        return vrid
    run_row = store.db.get_run(run_id)
    run = dict(run_row) if run_row is not None else {}
    store.create_visual_run(
        vrid,
        run_id,
        phase=NATIVE_DIMENSION_COMPARISON_PHASE,
        provider="deterministic",
        model=None,
        model_version=None,
        prompt_version=NATIVE_DIMENSION_COMPARISON_VERSION,
        response_schema_version=NATIVE_DIMENSION_COMPARISON_VERSION,
        visual_rule_version=NATIVE_DIMENSION_COMPARISON_VERSION,
        engine_version=NATIVE_DIMENSION_COMPARISON_VERSION,
        schema_version=SCHEMA_VERSION,
        visual_config=None,
        manifest_fingerprint=run.get("source_root_hash"),
        index_digest=index_digest,
        detection_id=None,
        authorized=True,
        is_live=False,
        budget=None,
        status="running",
        notes=(
            "V1 deterministic type-level dimension comparison over persisted "
            "native evidence; no provider call, no OCR and no visual job."
        ),
    )
    return vrid


def _persist_record(
    store: VisualStore,
    vrid: str,
    run_id: str,
    record: Mapping[str, Any],
) -> bool:
    outcome = str(record.get("outcome") or "")
    state = str(record.get("comparison_state") or _comparison_state(outcome))
    cmp = SimpleNamespace(
        outcome=outcome,
        confidence="high" if outcome == DCMP_EQUAL else "medium",
        explanation_is=str(record.get("reason") or ""),
        source_value=(
            (record.get("source") or {}).get("value")
            if isinstance(record.get("source"), Mapping)
            else None
        ),
        target_value=(
            (record.get("target") or {}).get("value")
            if isinstance(record.get("target"), Mapping)
            else None
        ),
        limitations_is="",
    )
    source = record.get("source") if isinstance(record.get("source"), Mapping) else None
    target = record.get("target") if isinstance(record.get("target"), Mapping) else None
    result = store.record_comparison_once(
        vrid,
        run_id,
        source_page_uid=record.get("source_page_uid"),
        target_page_uid=record.get("target_page_uid"),
        relationship_edge_id=None,
        both_sides_examined=bool(source and target),
        cmp=cmp,
        observation_id=None,
        comparison_kind=NATIVE_DIMENSION_COMPARISON_KIND,
        comparison_type=record.get("comparison_type"),
        deterministic_outcome=outcome,
        deterministic=dict(record),
        rule_version=SKILL_DIMENSION_CONSISTENCY_VERSION,
        comparison_state=state,
        completeness={
            "attempted": True,
            "comparison_pipeline": record.get("pipeline") or "v1_native",
            "scope": record.get("scope") or "type_level",
            "correspondence_basis": (
                record.get("correspondence_basis")
                or "explicit_element_mark+shared_element_mark_edge"
            ),
            "cross_view": record.get("cross_view"),
            "revision_pair": record.get("revision_pair"),
            "revision_pair_refusal": record.get("revision_pair_refusal"),
            "source_view_key": record.get("source_view_key"),
            "target_view_key": record.get("target_view_key"),
            "source_observation_view_key": record.get(
                "source_observation_view_key"
            ),
            "target_observation_view_key": record.get(
                "target_observation_view_key"
            ),
            "ocr_assisted": bool(record.get("ocr_assisted")),
            "ocr_corroborated_sides": list(
                record.get("ocr_corroborated_sides") or ()
            ),
            "subject_key": record.get("subject_key"),
            "comparison_group": record.get("comparison_group"),
            "relationship": record.get("relationship"),
        },
        source_region={"evidence": source} if source else None,
        target_region={"evidence": target} if target else None,
        skill_id=SKILL_DIMENSION_CONSISTENCY,
        skill_version=SKILL_DIMENSION_CONSISTENCY_VERSION,
    )
    return bool(result[1])


def _enrich_candidate(candidate: Any, record: Mapping[str, Any]) -> Any:
    ocr_assisted = bool(record.get("ocr_assisted"))
    cross_view = dict(record.get("cross_view") or {})
    cross_view_scope = bool(cross_view)
    revision_pair = dict(record.get("revision_pair") or {})
    cross_revision_scope = bool(revision_pair)
    cross_drawing_revision = dict(record.get("cross_drawing_revision") or {})
    cross_drawing_scope = bool(cross_drawing_revision)
    duplicate_submission = dict(record.get("duplicate_submission") or {})
    duplicate_submission_scope = bool(duplicate_submission)
    annotation_scope = (
        str(record.get("pipeline") or "") == "v1_general_annotation"
    )
    comparison = dict(candidate.comparison or {})
    comparison.update(
        {
            "pipeline": record.get("pipeline") or "v1_native",
            "scope": (
                DUPLICATE_SUBMISSION_SCOPE
                if duplicate_submission_scope
                else CROSS_REVISION_SCOPE
                if cross_revision_scope
                else CROSS_VIEW_SCOPE
                if cross_view_scope
                else "type_level"
            ),
            "element_type": record.get("element_type") or ELEMENT_TYPE_COLUMN,
            "correspondence_basis": (
                DUPLICATE_SUBMISSION_CORRESPONDENCE
                if duplicate_submission_scope
                else CROSS_REVISION_CORRESPONDENCE
                if cross_revision_scope
                else CROSS_VIEW_CORRESPONDENCE
                if cross_view_scope
                else "printed_element_mark+dimension_line_association"
                if annotation_scope
                else "explicit_element_mark+shared_element_mark_edge"
            ),
            "comparison_method": "skill_dimension.compare_dimension_pairs",
            "comparison_engine_version": NATIVE_DIMENSION_COMPARISON_VERSION,
            "native_dimension_comparison_version": (
                NATIVE_DIMENSION_COMPARISON_VERSION
            ),
            "cross_view_comparison_version": (
                CROSS_VIEW_COMPARISON_VERSION if cross_view_scope else None
            ),
            "cross_view": cross_view or None,
            "revision_pair": revision_pair or None,
            "revision_pair_refusal": record.get("revision_pair_refusal"),
            "revision_basis": record.get("revision_basis"),
            "cross_drawing_revision": (
                cross_drawing_revision or None
            ),
            "cross_drawing_reference": cross_drawing_scope,
            "duplicate_submission": duplicate_submission or None,
            "duplicate_submission_version": (
                DUPLICATE_SUBMISSION_VERSION
                if duplicate_submission_scope
                else None
            ),
            "duplicate_submission_change": (
                duplicate_submission_scope
                and str(record.get("outcome") or "") == DCMP_DIFFERENT
            ),
            "revision_pair_version": (
                CROSS_REVISION_COMPARISON_VERSION
                if cross_revision_scope
                else None
            ),
            "base_identifier": (
                revision_pair.get("base_identifier")
                if cross_revision_scope
                else None
            ),
            "revision_order_known": (
                bool(revision_pair.get("revision_order_known"))
                if cross_revision_scope
                else None
            ),
            "revision_order_basis": (
                revision_pair.get("revision_order_basis")
                if cross_revision_scope
                else None
            ),
            "revision_change": cross_revision_scope,
            "advisory_authority": (
                "advisory_type_level_duplicate_submission"
                if duplicate_submission_scope
                else "advisory_type_level_revision_change"
                if cross_revision_scope
                else "advisory_type_level_cross_view"
                if cross_view_scope
                else "advisory_type_level_printed_mark_association"
                if annotation_scope
                else "advisory_type_level_type_comparison"
            ),
            "source_view_key": (
                record.get("source_view_key")
                or (
                    (cross_view.get("source_view") or {}).get("view_key")
                    if cross_view_scope
                    else None
                )
            ),
            "target_view_key": (
                record.get("target_view_key")
                or (
                    (cross_view.get("target_view") or {}).get("view_key")
                    if cross_view_scope
                    else None
                )
            ),
            "source_observation_view_key": record.get(
                "source_observation_view_key"
            ),
            "target_observation_view_key": record.get(
                "target_observation_view_key"
            ),
            "evidence_class": record.get("evidence_class") or "verified",
            "provenance_class": (
                record.get("provenance_class") or "deterministic_native"
            ),
            "ocr_assisted": ocr_assisted,
            "ocr_corroborated_sides": list(
                record.get("ocr_corroborated_sides") or ()
            ),
            "subject_observations": record.get("subject_observations"),
            "pair_selection": record.get("pair_selection", "subject_anchor"),
            "source_revision": record.get("source_revision"),
            "target_revision": record.get("target_revision"),
            "source_project": record.get("source_project"),
            "target_project": record.get("target_project"),
            "source_submission": (
                duplicate_submission.get("source")
                if duplicate_submission_scope
                else None
            ),
            "target_submission": (
                duplicate_submission.get("target")
                if duplicate_submission_scope
                else None
            ),
            "relationship": record.get("relationship"),
            "type_level_scope_note_is": (
                "Samanburður á skilgreindri gerð (t.d. S2) milli tveggja "
                "skýrt aðgreindra útgáfa sömu grunnteikningar, ekki einstakri "
                "steypu, súlu eða öðrum líkamlegum eintaki. Breyting milli "
                "útgáfa getur verið viljandi hönnunarbreyting."
                if cross_revision_scope
                else "Samanburður á skilgreindri gerð (t.d. S2) milli tveggja "
                "sjónarhorna á sömu teikningu, ekki einstakri steypu, súlu eða "
                "öðrum líkamlegum eintaki."
                if cross_view_scope
                else "Samanburður á skilgreindri gerð (t.d. S2) milli teikninga, "
                "ekki einstakri steypu, súlu eða öðrum líkamlegum eintaki."
            ),
            "source_value": (record.get("source") or {}).get("value"),
            "target_value": (record.get("target") or {}).get("value"),
            "source_unit": (record.get("source") or {}).get("unit"),
            "target_unit": (record.get("target") or {}).get("unit"),
            "source_raw_value": (record.get("source") or {}).get("raw_value"),
            "target_raw_value": (record.get("target") or {}).get("raw_value"),
        }
    )
    uncertainty = (
        f"{candidate.uncertainty_is} "
        + (
            "Annar samanburðarhliðanna er tala sem staðbundið OCR las; hún "
            "var studd óháðri frumtextarúmfræði, endum málsetningarlína, "
            "mælikvarða og skýrri einingu, en OCR-lesningin sjálf er vélræn og "
            "krefst yfirferðar. "
            if ocr_assisted
            else ""
        )
        + "Samanburðurinn er á skilgreindri gerð, ekki einstakri einingu; "
        "hann staðfestir ekki hönnunarvillu og er aðeins vísbending sem þarf "
        "verkfræðilega yfirferð."
    ).strip()
    if annotation_scope:
        uncertainty = (
            f"{uncertainty} Annar eða báðir hlutar koma úr almennri "
            "málsetningarskráningu sem var tengd prentuðu gerðarmerki með "
            "rúmfræði málsetningarlínunnar; tengingin er ályktun, ekki staðfest "
            "eign tengingar, og verður að vera yfirfarin af verkfræðingi."
        )
    if cross_view_scope:
        uncertainty = (
            f"{uncertainty} Samanburðurinn er innan sömu teikningar milli "
            "tveggja sjónarhorna sem voru hvort um sig staðfest með prentuðu "
            "fyrirsögn, skýrum mælikvarða og lokuðum ramma; hann er samt sem "
            "áður aðeins vísbending um gerðarstig og staðfestir ekki hönnunarvillu."
        )
    property_label = {
        "cross_section_width": "breidd",
        "cross_section_depth": "dýpt",
        "cross_section_area": "flatarmál",
        "member_transverse_extent": "þverbreidd við prentað prófílsmerki",
        "marked_element_extent": "málsett lengd við prentað merki",
        "layout_corresponding_extent": "málsetning á sama rúmfræðilega stað",
    }.get(str(record.get("property_name") or ""), "")
    title_prefix = (
        f"Mögulegt ósamræmi í málsetningu ({property_label})"
        if property_label
        else "Mögulegt ósamræmi í málsetningu"
    )
    if cross_revision_scope:
        source_side = dict(revision_pair.get("source") or {})
        target_side = dict(revision_pair.get("target") or {})
        source_revision = str(source_side.get("revision") or "—")
        target_revision = str(target_side.get("revision") or "—")
        base_identifier = str(revision_pair.get("base_identifier") or "—")
        element = str(record.get("element_identifier") or "tilgreind gerð")
        unit = str(source_side.get("unit") or target_side.get("unit") or "mm")

        def _revision_reading(side: Mapping[str, Any]) -> str:
            value = side.get("value")
            side_unit = str(side.get("unit") or unit)
            return (
                f"{value:g} {side_unit}"
                if isinstance(value, (int, float))
                else f"{value if value is not None else '—'} {side_unit}"
            )

        def _revision_location(side: Mapping[str, Any]) -> str:
            page_index = side.get("page_index")
            page_label = (
                f"blaðsíða {int(page_index) + 1}"
                if isinstance(page_index, int)
                else "blaðsíða óþekkt"
            )
            coordinates = ""
            if side.get("pdf_x") is not None and side.get("pdf_y") is not None:
                coordinates = (
                    f", staðsetning {float(side['pdf_x']):.1f}, "
                    f"{float(side['pdf_y']):.1f} pt"
                )
            chain = str(side.get("chain_key") or "")
            chain_text = f", keðja {chain[:12]}" if chain else ""
            return page_label + coordinates + chain_text

        source_reading = _revision_reading(source_side)
        target_reading = _revision_reading(target_side)
        delta_value = revision_pair.get("delta")
        delta_text = (
            f"Munur að stærð: {abs(float(delta_value)):g} {unit}. Formerkið er "
            "reikningslegt og segir ekki til um röð útgáfa."
            if isinstance(delta_value, (int, float))
            else "Munur að stærð er ekki reiknaður í þessari niðurstöðu."
        )
        comparison.update(
            {
                "canonical_category": VCAT_REVISION_CHANGE,
                "visual_category": VCAT_REVISION_CHANGE,
                "classification": "revision_change",
                "revision_change": True,
                "base_identifier": base_identifier,
                "source_revision": source_revision,
                "target_revision": target_revision,
                "revision_order_known": False,
                "revision_order_basis": (
                    "not_established_by_authoritative_metadata"
                ),
                "source_identifier": source_side.get("source_identifier"),
                "target_identifier": target_side.get("source_identifier"),
                "source_page_index": source_side.get("page_index"),
                "target_page_index": target_side.get("page_index"),
                "source_scale": source_side.get("scale"),
                "target_scale": target_side.get("scale"),
                "source_chain_key": source_side.get("chain_key"),
                "target_chain_key": target_side.get("chain_key"),
                "advisory_authority": "advisory_type_level_revision_change",
            }
        )
        summary_is = (
            f"Breyting á málsetningu milli teikningaútgáfa: "
            f"{element} ({property_label or 'málsetning'}) er "
            f"{source_reading} í útgáfu {source_revision} en "
            f"{target_reading} í útgáfu {target_revision} af sama "
            f"grunnteikningi ({base_identifier}). Þetta er breyting milli "
            "útgáfa, ekki staðfest hönnunarvilla, og krefst mannlegrar yfirferðar."
        )
        detail_is = (
            f"Hvað fannst: málsetning {element} "
            f"({property_label or 'málsetning'}) er {source_reading} í útgáfu "
            f"{source_revision} en {target_reading} í útgáfu {target_revision}.\n"
            f"{delta_text}\n"
            f"Grunnteikning: {base_identifier}. Báðar hliðar bera sama prentaða "
            "teikningarnúmer; útgáfuauðkennin eru skýr og aðgreind.\n"
            f"Hvar upplýsingarnar eru staðsettar: útgáfa {source_revision}, "
            f"{_revision_location(source_side)}; útgáfa {target_revision}, "
            f"{_revision_location(target_side)}.\n"
            "Röð útgáfa er ekki staðfest af heimildum; hvorki er fullyrt að "
            "önnur útgáfan sé nýrri né að breytingin sé leiðrétting.\n"
            "Heimild: deterministic samanburður á frumtexta og skráðri "
            "S-keðju beggja útgáfa; bæði gildin eru native og engin "
            "gervigreindar- eða OCR-lesning er notuð í þessari niðurstöðu.\n"
            "Þetta er gerðarstigssamanburður, ekki staðfesting á einstakri "
            "steypu eða súlu. Breyting milli útgáfa getur verið viljandi "
            "hönnunarbreyting eða óviljandi misræmi; þetta er ekki hönnunarvilla."
        )
        reviewer_action_is = (
            "Opnaðu báðar útgáfurnar, staðfestu að S-merkingin vísi til sömu "
            "skilgreindu gerðar og berðu málsetninguna saman við breytingaskrá, "
            "hönnunargögn og aðrar viðeigandi teikningar. Ákvarðaðu hvort "
            "breytingin er viljandi hönnunarbreyting eða óviljandi misræmi."
        )
        revision_uncertainty = (
            "Greind breyting milli tveggja skýrt aðgreindra útgáfa er vélræn "
            "niðurstaða úr native málsetningargögnum; hún staðfestir ekki "
            "hönnunarvillu og segir ekki til um hvor útgáfan er nýrri eða rétt. "
            "Samanburðurinn er á skilgreindri gerð, ekki einstakri einingu, og "
            "krefst mannlegrar verkfræðilegrar yfirferðar."
        )
        return replace(
            candidate,
            category=VCAT_REVISION_CHANGE,
            canonical_category=VCAT_REVISION_CHANGE,
            severity=SEV_INQUIRY,
            confidence=CONF_REVISION_CHANGE,
            title_is=(
                f"Breyting á málsetningu milli teikningaútgáfa"
                + (f" ({property_label})" if property_label else "")
                + " — gerðarstig"
            ),
            summary_is=summary_is,
            detail_is=detail_is,
            reviewer_action_is=reviewer_action_is,
            comparison=comparison,
            uncertainty_is=revision_uncertainty,
            fingerprint=stable_hash(
                "vfind-revision-change",
                candidate.fingerprint,
                base_identifier,
                source_revision,
                target_revision,
            ),
            duplicate_group_key=stable_hash(
                "vgroup-revision-change",
                VCAT_REVISION_CHANGE,
                norm_identifier(record.get("element_identifier") or ""),
                record.get("direction") or "",
            ),
        )
    if cross_view_scope:
        source_view = dict(cross_view.get("source_view") or {})
        target_view = dict(cross_view.get("target_view") or {})
        source_heading = str(
            source_view.get("view_heading")
            or source_view.get("view_key")
            or "sjónarhorn 1"
        )
        target_heading = str(
            target_view.get("view_heading")
            or target_view.get("view_key")
            or "sjónarhorn 2"
        )
        element = str(record.get("element_identifier") or "tilgreind gerð")
        source_value = (record.get("source") or {}).get("value")
        target_value = (record.get("target") or {}).get("value")
        unit = (record.get("source") or {}).get("unit") or "mm"
        summary_is = (
            f"Mögulegt ósamræmi í {property_label or 'málsetningu'} fyrir "
            f"{element} milli sjónarhorna „{source_heading}“ og "
            f"„{target_heading}“ á sömu teikningu: {source_value} {unit} á "
            f"móti {target_value} {unit}."
        )
        detail_is = (
            f"Í sjónarhorninu „{source_heading}“ á sömu teikningu var "
            f"{element} {property_label or 'málsetning'} mæld {source_value} "
            f"{unit}. Í sjónarhorninu „{target_heading}“ var sama skýra "
            f"S-merkingin mæld {target_value} {unit}. Bæði sjónarhornin eru "
            "afmörkuð með lokuðum ramma, prentaðri fyrirsögn og sama skýra "
            "mælikvarða; sömu einingar og sama málsetningargrunnur gilda. "
            + (
                "Annar eða báðir hlutar byggja á staðbundinni OCR-greiningu sem "
                "hefur verið studd af óháðum native rúmfræðigögnum; OCR-confidence "
                "eitt sér veitir ekki aðgang. "
                if ocr_assisted
                else ""
            )
            + "Þetta er gerðarstigssamanburður, ekki staðfesting á einstakri "
            "steypu eða súlu."
        )
        reviewer_action_is = (
            "Opnaðu teikninguna, staðfestu að sjónarhornin tvö séu óháð og að "
            "S-merkingin vísi til sömu skilgreindu gerðar. Berðu síðan "
            "málsetninguna saman við hönnunargögn og aðrar viðeigandi teikningar."
        )
        return replace(
            candidate,
            title_is=(
                f"{title_prefix} milli sjónarhorna á sömu teikningu "
                + (
                    "(gerðarstig, OCR-studningur)"
                    if ocr_assisted
                    else "(gerðarstig)"
                )
            ),
            summary_is=summary_is,
            detail_is=detail_is,
            reviewer_action_is=reviewer_action_is,
            comparison=comparison,
            uncertainty_is=uncertainty,
        )
    if duplicate_submission_scope:
        submission_source = dict(duplicate_submission.get("source") or {})
        submission_target = dict(duplicate_submission.get("target") or {})
        identity = dict(duplicate_submission.get("identity") or {})
        source_value = (record.get("source") or {}).get("value")
        target_value = (record.get("target") or {}).get("value")
        unit = (record.get("source") or {}).get("unit") or "mm"
        source_label = _submission_label(submission_source)
        target_label = _submission_label(submission_target)
        delta_value = duplicate_submission.get("delta")
        delta_text = (
            f"Munur að stærð: {abs(float(delta_value)):g} {unit}."
            if isinstance(delta_value, (int, float))
            else "Munur að stærð er ekki reiknaður í þessari niðurstöðu."
        )
        jaccard = identity.get("page_structure_jaccard")
        jaccard_text = (
            f"Blaðbyggingarlíking: {float(jaccard):.4f} "
            f"(viðmið {float(identity.get('structural_floor') or 0.0):.2f})."
            if isinstance(jaccard, (int, float))
            else "Blaðbyggingarlíking er ekki skráð."
        )
        summary_is = (
            f"Mögulegur munur milli tvítekinna innsendinga sömu teikningar: "
            f"sama málsetningin við sama rúmfræðilega stað er {source_value} "
            f"{unit} í {source_label} en {target_value} {unit} í "
            f"{target_label}. Þetta er ekki staðfest hönnunarvilla."
        )
        detail_is = (
            f"Hvað fannst: málsetning ({property_label or 'málsetning'}) við "
            f"rúmfræðilega staðsetningu {duplicate_submission.get('element_identifier') or ''} "
            f"er {source_value} {unit} í annarri innsendingunni og "
            f"{target_value} {unit} í hinni. {delta_text}\n"
            f"Hvaða skjöl eiga í hlut: {source_label} og {target_label}. "
            "Bæði eru frá sama verkefni, bera sama prentaða teikningaheiti og "
            "sama mælikvarða, en hafa ólíka innsendingardagsetningu og ólíka "
            "upprunaskrá. Annað eða bæði skjölin bera ekki auðkenni prentaðs "
            "teikninganúmers; þessi samsvörun er því skráð sem tvítekin "
            "innsending, ekki sem staðfest teikninganúmer.\n"
            f"{jaccard_text}\n"
            "Samsvörunin byggir á native verkfræðigögnum: sama verkefni, sama "
            "teikningaheiti, sami mælikvarði, ólíkar innsendingar og nákvæmlega "
            "sama málsetningarlína og sama afmörkun á báðum blaðsíðum. Prentaða "
            "tölugildið var ekki notað til að velja parið; það er aðeins borið "
            "saman eftir að samsvörunin er staðfest.\n"
            "Þetta er gerðarstigssamanburður á tveimur innsendingum sama "
            "teikningshluta, ekki staðfesting á einstakri byggingareiningu. "
            "Þetta er ekki staðfest hönnunarvilla og segir ekki til um hvor "
            "innsendingin er rétt."
        )
        reviewer_action_is = (
            "Opnaðu báðar innsendingarnar, staðfestu að um sama teikningshluta "
            "sé að ræða og ákvarðaðu hvor innsendingin er gild eða hvort "
            "málsetningin á að vera sú sama. Ekki líta á muninn sem staðfesta "
            "hönnunarvillu fyrr en hann hefur verið yfirfarinn."
        )
        return replace(
            candidate,
            title_is=(
                f"Mögulegur munur milli tvítekinna innsendinga "
                f"({property_label or 'málsetning'}) — gerðarstig"
            ),
            summary_is=summary_is,
            detail_is=detail_is,
            reviewer_action_is=reviewer_action_is,
            severity=SEV_INQUIRY,
            comparison=comparison,
            uncertainty_is=(
                "Samsvörunin er vélræn niðurstaða úr native teikningagögnum "
                "tveggja ólíkra upprunaskráa. Hún staðfestir ekki hönnunarvillu, "
                "segir ekki til um hvort innsendingin er nýrri eða rétt og "
                "krefst mannlegrar verkfræðilegrar yfirferðar."
            ),
            fingerprint=stable_hash(
                "vfind-duplicate-submission",
                candidate.fingerprint,
                duplicate_submission.get("element_identifier") or "",
                identity.get("project_identity_sha256") or "",
                identity.get("drawing_title_sha256") or "",
            ),
            duplicate_group_key=stable_hash(
                "vgroup-duplicate-submission",
                norm_identifier(
                    duplicate_submission.get("element_identifier") or ""
                ),
                record.get("direction") or "",
            ),
        )
    return replace(
        candidate,
        title_is=(
            f"{title_prefix} milli teikninga (gerðarstig, "
            "prentað gerðarmerki)"
            if annotation_scope
            else f"{title_prefix} milli teikninga (gerðarstig, OCR-studningur)"
            if ocr_assisted
            else f"{title_prefix} milli teikninga (gerðarstig)"
        ),
        summary_is=(
            f"{candidate.summary_is} Tengt prentuðu gerðarmerki með "
            "rúmfræðilegri nálægð við málsetningarlínuna; tengingin er "
            "vísbending og krefst yfirferðar."
            if annotation_scope
            else candidate.summary_is
        ),
        comparison=comparison,
        uncertainty_is=uncertainty,
    )


def _cross_view_subject_observations(
    inputs: Any, subject: tuple[str, str, str]
) -> list[dict[str, Any]]:
    values: list[dict[str, Any]] = []
    for observation in inputs.observations:
        if dimension_subject(observation) != subject:
            continue
        values.append(
            {
                "page_uid": observation.page_uid,
                "view_key": observation.view_key,
                "source_identifier": observation.source_identifier,
                "value": observation.value,
                "raw_value": observation.raw_value,
                "unit": observation.unit,
                "unit_basis": observation.unit_basis,
                "direction": observation.direction,
                "element_identifier": observation.element_identifier,
                "property_name": observation.property_name,
                "basis": observation.basis,
                "validation_status": observation.validation_status,
                "pdf_x": observation.pdf_x,
                "pdf_y": observation.pdf_y,
            }
        )
    values.sort(
        key=lambda item: (
            str(item.get("view_key") or ""),
            float(item.get("value") or 0.0),
        )
    )
    return values


def _run_cross_view_pass(
    db: Database,
    run_id: str,
    *,
    contexts: Mapping[str, _PageContext],
    include_ocr: bool,
    store: VisualStore,
    vrid: str,
) -> dict[str, Any]:
    """Run and persist the bounded same-sheet cross-view pass.

    The pass has its own counts and failure status, but it shares the same
    comparison container, comparison identity family, finding store and
    fingerprint lifecycle as the page-level pass. An error is reported as a
    coverage gap, never as a completed comparison.
    """

    source_identifier_by_page = {
        page_uid: context.source_identifier for page_uid, context in contexts.items()
    }
    try:
        inputs = build_cross_view_inputs(
            db,
            run_id,
            page_uids=tuple(contexts),
            source_identifier_by_page=source_identifier_by_page,
            include_ocr=include_ocr,
        )
        if not inputs.pages_considered:
            return {
                "status": "not_applicable",
                "reason": "no_page_with_two_identified_views",
                "pages_considered": 0,
                "pairs_considered": 0,
                "pairs_admitted": 0,
                "pairs_refused": 0,
                "refusal_events": 0,
                "refusal_counts": {},
                "refusal_examples": (),
                "equal": 0,
                "different": 0,
                "incompatible": 0,
                "comparisons_inserted": 0,
                "comparisons_deduplicated": 0,
                "findings_inserted": 0,
                "findings_refreshed": 0,
                "distinct_views": 0,
                "view_pairs_considered": 0,
                "view_pairs_admitted": 0,
                "quarantined_candidates": 0,
            }
        analysis = compare_cross_view(inputs)
        records: list[Mapping[str, Any]] = []
        conflicts: list[tuple[Any, Mapping[str, Any], Mapping[str, Any]]] = []

        for conflict in analysis.conflicts:
            source = conflict.source
            target = conflict.target
            evidence = analysis.evidence_for(source, target)
            if not evidence:
                continue
            subject = dimension_subject(source)
            record = _comparison_record(
                run_id=run_id,
                outcome=DCMP_DIFFERENT,
                comparison_state=CSTATE_COMPARABLE_DIFFERENT,
                reason=(
                    "deterministic same-sheet cross-view comparison: the same "
                    "explicitly marked type/property/direction resolves to "
                    "different values in two independently identified views at "
                    "the same declared scale"
                ),
                source=source,
                target=target,
                delta=conflict.delta,
                source_context=contexts.get(source.page_uid),
                target_context=contexts.get(target.page_uid),
                subject_observations=_cross_view_subject_observations(
                    inputs, subject
                ),
                pair_selection="same_sheet_view_anchor",
                view_evidence=evidence,
            )
            records.append(record)
            conflicts.append((conflict, record, evidence))

        for a, b in analysis.equal_pairs:
            subject = dimension_subject(a)
            evidence = analysis.evidence_for(a, b)
            if not evidence:
                continue
            records.append(
                _comparison_record(
                    run_id=run_id,
                    outcome=DCMP_EQUAL,
                    comparison_state=CSTATE_COMPARABLE_EQUAL,
                    reason=(
                        "deterministic same-sheet cross-view comparison: the same "
                        "explicitly marked type/property/direction resolves to "
                        "equal values in two independently identified views"
                    ),
                    source=a,
                    target=b,
                    source_context=contexts.get(a.page_uid),
                    target_context=contexts.get(b.page_uid),
                    subject_observations=_cross_view_subject_observations(
                        inputs, subject
                    ),
                    pair_selection="same_sheet_view_anchor",
                    view_evidence=evidence,
                )
            )

        for a, b in analysis.incompatible_pairs:
            subject = dimension_subject(a)
            evidence = analysis.evidence_for(a, b)
            if not evidence:
                continue
            records.append(
                _comparison_record(
                    run_id=run_id,
                    outcome=DCMP_NOT_COMPARABLE,
                    comparison_state=CSTATE_NOT_COMPARABLE,
                    reason=(
                        "deterministic same-sheet cross-view comparison refused: "
                        "the two view-scoped readings are not compatible"
                    ),
                    source=a,
                    target=b,
                    source_context=contexts.get(a.page_uid),
                    target_context=contexts.get(b.page_uid),
                    subject_observations=_cross_view_subject_observations(
                        inputs, subject
                    ),
                    pair_selection="same_sheet_view_anchor",
                    view_evidence=evidence,
                )
            )

        inserted = deduplicated = 0
        for record in records:
            if _persist_record(store, vrid, run_id, record):
                inserted += 1
            else:
                deduplicated += 1

        findings_inserted = findings_refreshed = 0
        for conflict, record, evidence in conflicts:
            source = conflict.source
            context = contexts.get(source.page_uid)
            candidate = build_dimension_candidate(
                conflict,
                run_id=run_id,
                source_identifier=source.source_identifier,
                rel_path=context.rel_path if context else None,
                page_index=context.page_index if context else None,
                target_identifier=None,
                dedupe_index=None,
            )
            candidate = _enrich_candidate(candidate, record)
            candidate = replace(
                candidate,
                fingerprint=stable_hash(
                    "vfind-cross-view",
                    candidate.fingerprint,
                    str((evidence.get("source_view") or {}).get("view_key") or ""),
                    str((evidence.get("target_view") or {}).get("view_key") or ""),
                ),
            )
            _finding_id, is_new = store.upsert_visual_finding(
                vrid,
                run_id,
                fingerprint=candidate.fingerprint,
                category=candidate.category,
                confidence=candidate.confidence,
                severity=candidate.severity,
                title_is=candidate.title_is,
                summary_is=candidate.summary_is,
                detail_is=candidate.detail_is,
                reviewer_action_is=candidate.reviewer_action_is,
                uncertainty_is=candidate.uncertainty_is,
                source_identifier=candidate.source_identifier,
                source_page_uid=candidate.source_page_uid,
                target_identifiers=candidate.target_identifiers,
                target_page_uids=candidate.target_page_uids,
                comparison=candidate.comparison,
                observation_id=None,
                provider="deterministic",
                model=None,
                prompt_version=NATIVE_DIMENSION_COMPARISON_VERSION,
                response_schema_version=NATIVE_DIMENSION_COMPARISON_VERSION,
                duplicate_of_finding_id=None,
                duplicate_group_key=candidate.duplicate_group_key,
                skill_id=SKILL_DIMENSION_CONSISTENCY,
                skill_version=SKILL_DIMENSION_CONSISTENCY_VERSION,
            )
            if is_new:
                findings_inserted += 1
            else:
                findings_refreshed += 1

        refusal_events = sum(int(v) for v in inputs.refusal_counts.values())
        admitted = len(inputs.allowed_subject_pairs)
        refused_pairs = max(0, int(inputs.pairs_considered) - admitted)
        quarantined = int(inputs.quarantined_candidates)
        return {
            "status": "completed",
            "reason": (
                None
                if inputs.allowed_subject_pairs
                else "quarantined_cross_view_candidate"
                if quarantined
                else "no_admitted_same_sheet_view_pairs"
            ),
            "pages_considered": int(inputs.pages_considered),
            "pairs_considered": int(inputs.pairs_considered),
            "pairs_admitted": admitted,
            "pairs_refused": refused_pairs,
            "refusal_events": refusal_events,
            "refusal_counts": dict(inputs.refusal_counts),
            "refusal_examples": tuple(inputs.refusals),
            "equal": len(analysis.equal_pairs),
            "different": len(analysis.conflicts),
            "incompatible": len(analysis.incompatible_pairs),
            "comparisons_inserted": inserted,
            "comparisons_deduplicated": deduplicated,
            "findings_inserted": findings_inserted,
            "findings_refreshed": findings_refreshed,
            "distinct_views": int(inputs.distinct_views),
            "view_pairs_considered": int(inputs.view_pairs_considered),
            "view_pairs_admitted": len(inputs.allowed_pairs),
            "quarantined_candidates": quarantined,
        }
    except Exception as exc:  # fail closed; never claim coverage
        return {
            "status": "failed",
            "reason": f"{type(exc).__name__}: {exc}",
            "pages_considered": 0,
            "pairs_considered": 0,
            "pairs_admitted": 0,
            "pairs_refused": 0,
            "refusal_events": 0,
            "refusal_counts": {},
            "refusal_examples": (),
            "equal": 0,
            "different": 0,
            "incompatible": 0,
            "comparisons_inserted": 0,
            "comparisons_deduplicated": 0,
            "findings_inserted": 0,
            "findings_refreshed": 0,
            "distinct_views": 0,
            "view_pairs_considered": 0,
            "view_pairs_admitted": 0,
            "quarantined_candidates": 0,
        }


def _run_duplicate_submission_pass(
    db: Database,
    run_id: str,
    *,
    result: DuplicateSubmissionResult,
    contexts: Mapping[str, _PageContext],
    store: VisualStore,
    vrid: str,
) -> dict[str, Any]:
    """Compare the dimensions of proven duplicate submissions.

    The correspondence itself is established by
    :func:`bim_engine.duplicate_submission.find_duplicate_submission_correspondences`
    from value-blind native evidence. This function only feeds the resulting
    observations through the *unchanged* ``compare_dimension_pairs`` and persists
    through the existing comparison/finding records. A refusal is persisted, never
    turned into a finding; an equality creates no finding.
    """

    report = result.to_report()
    if result.status == DUPLICATE_SUBMISSION_STATUS_FAILED:
        return {
            **report,
            "equal": 0,
            "different": 0,
            "incompatible": 0,
            "comparisons_inserted": 0,
            "comparisons_deduplicated": 0,
            "findings_inserted": 0,
            "findings_refreshed": 0,
        }

    records: list[Mapping[str, Any]] = []
    conflicts: list[tuple[Any, Mapping[str, Any]]] = []
    equal = different = incompatible = 0
    for correspondence in result.correspondences:
        if not correspondence.observations:
            continue
        analysis = compare_dimension_pairs(
            correspondence.observations,
            connected_pairs=frozenset({correspondence.pair}),
        )
        for conflict in analysis.conflicts:
            pair = _pair_key(conflict.source.page_uid, conflict.target.page_uid)
            if pair != correspondence.pair:
                continue
            record = _comparison_record(
                run_id=run_id,
                outcome=DCMP_DIFFERENT,
                comparison_state=CSTATE_COMPARABLE_DIFFERENT,
                reason=(
                    "deterministic duplicate-submission comparison: the same "
                    "native dimension geometry on two different submissions of "
                    "one drawing resolves to different printed values"
                ),
                source=conflict.source,
                target=conflict.target,
                delta=conflict.delta,
                source_context=contexts.get(conflict.source.page_uid),
                target_context=contexts.get(conflict.target.page_uid),
                subject_observations=[
                    _comparison_anchor(obs)
                    for obs in correspondence.observations
                    if obs.page_uid == conflict.source.page_uid
                    or obs.page_uid == conflict.target.page_uid
                ],
                pair_selection="duplicate_submission_geometry",
                duplicate_submission=correspondence.proof,
            )
            records.append(record)
            conflicts.append((conflict, record))
            different += 1
        for a, b in analysis.equal_pairs:
            pair = _pair_key(a.page_uid, b.page_uid)
            if pair != correspondence.pair:
                continue
            records.append(
                _comparison_record(
                    run_id=run_id,
                    outcome=DCMP_EQUAL,
                    comparison_state=CSTATE_COMPARABLE_EQUAL,
                    reason=(
                        "deterministic duplicate-submission comparison: the same "
                        "native dimension geometry on two different submissions of "
                        "one drawing resolves to equal printed values"
                    ),
                    source=a,
                    target=b,
                    source_context=contexts.get(a.page_uid),
                    target_context=contexts.get(b.page_uid),
                    subject_observations=[
                        _comparison_anchor(obs)
                        for obs in correspondence.observations
                        if obs.page_uid == a.page_uid or obs.page_uid == b.page_uid
                    ],
                    pair_selection="duplicate_submission_geometry",
                    duplicate_submission=correspondence.proof,
                )
            )
            equal += 1
        for a, b in analysis.incompatible_pairs:
            pair = _pair_key(a.page_uid, b.page_uid)
            if pair != correspondence.pair:
                continue
            records.append(
                _comparison_record(
                    run_id=run_id,
                    outcome=DCMP_NOT_COMPARABLE,
                    comparison_state=CSTATE_NOT_COMPARABLE,
                    reason=(
                        "deterministic duplicate-submission comparison refused: "
                        "the two matched readings are not compatible for a "
                        "supported comparison"
                    ),
                    source=a,
                    target=b,
                    source_context=contexts.get(a.page_uid),
                    target_context=contexts.get(b.page_uid),
                    subject_observations=[
                        _comparison_anchor(obs)
                        for obs in correspondence.observations
                        if obs.page_uid == a.page_uid or obs.page_uid == b.page_uid
                    ],
                    pair_selection="duplicate_submission_geometry",
                    duplicate_submission=correspondence.proof,
                )
            )
            incompatible += 1

    inserted = deduplicated = 0
    for record in records:
        if _persist_record(store, vrid, run_id, record):
            inserted += 1
        else:
            deduplicated += 1

    findings_inserted = findings_refreshed = 0
    for conflict, record in conflicts:
        source = conflict.source
        context = contexts.get(source.page_uid)
        candidate = build_dimension_candidate(
            conflict,
            run_id=run_id,
            source_identifier=source.source_identifier,
            rel_path=context.rel_path if context else None,
            page_index=context.page_index if context else None,
            target_identifier=None,
            dedupe_index=None,
        )
        candidate = _enrich_candidate(candidate, record)
        _finding_id, is_new = store.upsert_visual_finding(
            vrid,
            run_id,
            fingerprint=candidate.fingerprint,
            category=candidate.category,
            confidence=candidate.confidence,
            severity=candidate.severity,
            title_is=candidate.title_is,
            summary_is=candidate.summary_is,
            detail_is=candidate.detail_is,
            reviewer_action_is=candidate.reviewer_action_is,
            uncertainty_is=candidate.uncertainty_is,
            source_identifier=candidate.source_identifier,
            source_page_uid=candidate.source_page_uid,
            target_identifiers=candidate.target_identifiers,
            target_page_uids=candidate.target_page_uids,
            comparison=candidate.comparison,
            observation_id=None,
            provider="deterministic",
            model=None,
            prompt_version=NATIVE_DIMENSION_COMPARISON_VERSION,
            response_schema_version=NATIVE_DIMENSION_COMPARISON_VERSION,
            duplicate_of_finding_id=None,
            duplicate_group_key=candidate.duplicate_group_key,
            skill_id=SKILL_DIMENSION_CONSISTENCY,
            skill_version=SKILL_DIMENSION_CONSISTENCY_VERSION,
        )
        if is_new:
            findings_inserted += 1
        else:
            findings_refreshed += 1

    return {
        **report,
        "equal": equal,
        "different": different,
        "incompatible": incompatible,
        "comparisons_inserted": inserted,
        "comparisons_deduplicated": deduplicated,
        "findings_inserted": findings_inserted,
        "findings_refreshed": findings_refreshed,
    }


def _run_grid_correspondence_pass(
    db: Database,
    run_id: str,
    *,
    result: GridSubjectResult,
    contexts: Mapping[str, "_PageContext"],
    store: VisualStore,
    vrid: str,
) -> dict[str, Any]:
    """Compare grid-axis spans inside confirmed cross-page grid correspondence.

    The correspondence itself is established by
    :func:`bim_engine.grid_subject_comparison.find_grid_subject_correspondences`
    from the read-only CORE-Q12 projection and the already-persisted admitted
    measurement subjects. This function only feeds the resulting observations
    through the *unchanged* ``compare_dimension_pairs`` and persists through the
    existing comparison/finding records. A refusal is persisted, never turned
    into a finding; an equality creates no finding.
    """

    report = result.to_report()
    if result.status == GRID_SUBJECT_STATUS_FAILED:
        return {
            **report,
            "equal": 0,
            "different": 0,
            "incompatible": 0,
            "comparisons_inserted": 0,
            "comparisons_deduplicated": 0,
            "findings_inserted": 0,
            "findings_refreshed": 0,
        }

    records: list[Mapping[str, Any]] = []
    conflicts: list[tuple[Any, Mapping[str, Any]]] = []
    equal = different = incompatible = 0
    for correspondence in result.confirmations:
        if not correspondence.observations:
            continue
        analysis = compare_dimension_pairs(
            correspondence.observations,
            connected_pairs=frozenset({correspondence.pair}),
        )
        for conflict in analysis.conflicts:
            pair = _pair_key(conflict.source.page_uid, conflict.target.page_uid)
            if pair != correspondence.pair:
                continue
            record = _comparison_record(
                run_id=run_id,
                outcome=DCMP_DIFFERENT,
                comparison_state=CSTATE_COMPARABLE_DIFFERENT,
                reason=(
                    "deterministic cross-page grid-system comparison: the same "
                    "value-independent canonical axis pair inside a structurally "
                    "qualified grid-system correspondence carries different "
                    "printed values. The correspondence did not require the "
                    "values to agree; the difference is an advisory inquiry, not "
                    "a confirmed defect"
                ),
                source=conflict.source,
                target=conflict.target,
                delta=conflict.delta,
                source_context=contexts.get(conflict.source.page_uid),
                target_context=contexts.get(conflict.target.page_uid),
                subject_observations=[
                    _comparison_anchor(obs)
                    for obs in correspondence.observations
                    if obs.page_uid == conflict.source.page_uid
                    or obs.page_uid == conflict.target.page_uid
                ],
                pair_selection="grid_system_correspondence",
                grid_correspondence=correspondence.proof,
            )
            records.append(record)
            conflicts.append((conflict, record))
            different += 1
        for a, b in analysis.equal_pairs:
            pair = _pair_key(a.page_uid, b.page_uid)
            if pair != correspondence.pair:
                continue
            records.append(
                _comparison_record(
                    run_id=run_id,
                    outcome=DCMP_EQUAL,
                    comparison_state=CSTATE_COMPARABLE_EQUAL,
                    reason=(
                        "deterministic cross-page grid-system comparison: the same "
                        "value-independent canonical axis pair inside a structurally "
                        "qualified grid-system correspondence carries equal printed "
                        "values"
                    ),
                    source=a,
                    target=b,
                    source_context=contexts.get(a.page_uid),
                    target_context=contexts.get(b.page_uid),
                    subject_observations=[
                        _comparison_anchor(obs)
                        for obs in correspondence.observations
                        if obs.page_uid == a.page_uid or obs.page_uid == b.page_uid
                    ],
                    pair_selection="grid_system_correspondence",
                    grid_correspondence=correspondence.proof,
                )
            )
            equal += 1
        for a, b in analysis.incompatible_pairs:
            pair = _pair_key(a.page_uid, b.page_uid)
            if pair != correspondence.pair:
                continue
            records.append(
                _comparison_record(
                    run_id=run_id,
                    outcome=DCMP_NOT_COMPARABLE,
                    comparison_state=CSTATE_NOT_COMPARABLE,
                    reason=(
                        "deterministic cross-page grid-system comparison refused: "
                        "the two matched readings are not compatible for a "
                        "supported comparison"
                    ),
                    source=a,
                    target=b,
                    source_context=contexts.get(a.page_uid),
                    target_context=contexts.get(b.page_uid),
                    subject_observations=[
                        _comparison_anchor(obs)
                        for obs in correspondence.observations
                        if obs.page_uid == a.page_uid or obs.page_uid == b.page_uid
                    ],
                    pair_selection="grid_system_correspondence",
                    grid_correspondence=correspondence.proof,
                )
            )
            incompatible += 1

    inserted = deduplicated = 0
    for record in records:
        if _persist_record(store, vrid, run_id, record):
            inserted += 1
        else:
            deduplicated += 1

    findings_inserted = findings_refreshed = 0
    for conflict, record in conflicts:
        source = conflict.source
        context = contexts.get(source.page_uid)
        candidate = build_dimension_candidate(
            conflict,
            run_id=run_id,
            source_identifier=source.source_identifier,
            rel_path=context.rel_path if context else None,
            page_index=context.page_index if context else None,
            target_identifier=None,
            dedupe_index=None,
        )
        candidate = _enrich_candidate(candidate, record)
        _finding_id, is_new = store.upsert_visual_finding(
            vrid,
            run_id,
            fingerprint=candidate.fingerprint,
            category=candidate.category,
            confidence=candidate.confidence,
            severity=candidate.severity,
            title_is=candidate.title_is,
            summary_is=candidate.summary_is,
            detail_is=candidate.detail_is,
            reviewer_action_is=candidate.reviewer_action_is,
            uncertainty_is=candidate.uncertainty_is,
            source_identifier=candidate.source_identifier,
            source_page_uid=candidate.source_page_uid,
            target_identifiers=candidate.target_identifiers,
            target_page_uids=candidate.target_page_uids,
            comparison=candidate.comparison,
            observation_id=None,
            provider="deterministic",
            model=None,
            prompt_version=NATIVE_DIMENSION_COMPARISON_VERSION,
            response_schema_version=NATIVE_DIMENSION_COMPARISON_VERSION,
            duplicate_of_finding_id=None,
            duplicate_group_key=candidate.duplicate_group_key,
            skill_id=SKILL_DIMENSION_CONSISTENCY,
            skill_version=SKILL_DIMENSION_CONSISTENCY_VERSION,
        )
        if is_new:
            findings_inserted += 1
        else:
            findings_refreshed += 1

    return {
        **report,
        "equal": equal,
        "different": different,
        "incompatible": incompatible,
        "comparisons_inserted": inserted,
        "comparisons_deduplicated": deduplicated,
        "findings_inserted": findings_inserted,
        "findings_refreshed": findings_refreshed,
    }


def _project_property_record(
    *,
    run_id: str,
    conflict: Any,
    outcome: str,
    comparison_state: str,
    reason: str,
    project_key: str | None,
    contexts: Mapping[str, "_PageContext"],
) -> dict[str, Any]:
    source = conflict.source
    target = conflict.target
    record = dict(
        _comparison_record(
            run_id=run_id,
            outcome=outcome,
            comparison_state=comparison_state,
            reason=reason,
            source=source,
            target=target,
            delta=conflict.delta,
            source_context=contexts.get(source.page_uid),
            target_context=contexts.get(target.page_uid) if target else None,
            subject_observations=[
                _comparison_anchor(obs)
                for obs in (source, target)
                if obs is not None
            ],
            pair_selection="project_property_correspondence",
        )
    )
    payload = {
        "kind": "project_property_comparison",
        "scope": PROJECT_PROPERTY_SCOPE,
        "correspondence_basis": PROJECT_PROPERTY_CORRESPONDENCE,
        "advisory_authority": PROJECT_PROPERTY_AUTHORITY,
        "project_scope": project_key,
        "property_name": conflict.property_name,
        "element_identifier": conflict.element_identifier,
        "direction": source.direction,
        "source_page_uid": source.page_uid,
        "target_page_uid": target.page_uid if target else None,
        "source_value": source.value,
        "target_value": target.value if target else None,
        "source_raw_value": source.raw_value,
        "target_raw_value": target.raw_value if target else None,
        "unit": source.unit,
        "delta": conflict.delta,
        "datum": source.datum,
        "physical_instance_identity": False,
        "printed_value_used_for_identity": False,
        "source": {
            "page_uid": source.page_uid,
            "drawing_identifier": source.source_identifier,
            "x": source.pdf_x,
            "y": source.pdf_y,
            "value": source.value,
            "raw_value": source.raw_value,
            "unit": source.unit,
            "evidence_text": source.evidence_text,
        },
        "target": (
            {
                "page_uid": target.page_uid,
                "drawing_identifier": target.source_identifier,
                "x": target.pdf_x,
                "y": target.pdf_y,
                "value": target.value,
                "raw_value": target.raw_value,
                "unit": target.unit,
                "evidence_text": target.evidence_text,
            }
            if target
            else None
        ),
        "project_property_version": PROJECT_PROPERTY_CONSISTENCY_VERSION,
    }
    record.update(
        {
            "comparison_pipeline": "v1_project_property",
            "pipeline": "v1_project_property",
            "scope": PROJECT_PROPERTY_SCOPE,
            "classification": (
                "project_property_disagreement"
                if outcome == DCMP_DIFFERENT
                else "project_property_agreement"
            ),
            "correspondence_basis": PROJECT_PROPERTY_CORRESPONDENCE,
            "advisory_authority": PROJECT_PROPERTY_AUTHORITY,
            "provenance_class": "deterministic_native",
            "project_property": payload,
            "native_dimension_comparison_version": NATIVE_DIMENSION_COMPARISON_VERSION,
        }
    )
    return record


def _run_project_property_pass(
    db: Database,
    run_id: str,
    *,
    result: ProjectPropertyResult,
    contexts: Mapping[str, "_PageContext"],
    store: VisualStore,
    vrid: str,
) -> dict[str, Any]:
    """Persist the CR3 project-property comparisons and advisory findings."""

    report = result.to_report()
    if result.status not in ("completed", "not_applicable"):
        return {
            **report,
            "comparisons_inserted": 0,
            "comparisons_deduplicated": 0,
            "findings_inserted": 0,
            "findings_refreshed": 0,
        }

    records: list[Mapping[str, Any]] = []
    for confirmation in result.property_confirmations:
        if confirmation.target is None:
            continue
        project_key = result.page_project_keys.get(confirmation.source.page_uid)
        records.append(
            _project_property_record(
                run_id=run_id,
                conflict=confirmation,
                outcome=DCMP_EQUAL,
                comparison_state=CSTATE_COMPARABLE_EQUAL,
                reason=(
                    "deterministic project-scoped explicit-property comparison: "
                    "the same printed property identity carries the same native "
                    "printed value on two sheets of one resolved project scope"
                ),
                project_key=project_key,
                contexts=contexts,
            )
        )
    conflict_records: list[tuple[Any, Mapping[str, Any]]] = []
    for conflict in result.property_conflicts:
        if conflict.target is None:
            continue
        project_key = result.page_project_keys.get(conflict.source.page_uid)
        record = _project_property_record(
            run_id=run_id,
            conflict=conflict,
            outcome=DCMP_DIFFERENT,
            comparison_state=CSTATE_COMPARABLE_DIFFERENT,
            reason=(
                "deterministic project-scoped explicit-property comparison: the "
                "same printed property identity carries different native printed "
                "values on two sheets of one resolved project scope. The "
                "correspondence did not require the values to agree; the "
                "difference is an advisory inquiry, not a confirmed defect"
            ),
            project_key=project_key,
            contexts=contexts,
        )
        records.append(record)
        conflict_records.append((conflict, record))

    inserted = deduplicated = 0
    for record in records:
        if _persist_record(store, vrid, run_id, record):
            inserted += 1
        else:
            deduplicated += 1

    findings_inserted = findings_refreshed = 0
    all_candidates: list[tuple[Any, Mapping[str, Any] | None]] = []
    for conflict, record in conflict_records:
        project_key = result.page_project_keys.get(conflict.source.page_uid)
        candidate = build_property_conflict_candidate(
            conflict, run_id=run_id, project_key=project_key
        )
        comparison = dict(candidate.comparison or {})
        comparison.update(
            {
                "comparison_key": record.get("comparison_key"),
                "comparison_state": record.get("comparison_state"),
                "outcome": record.get("outcome"),
                "pipeline": "v1_project_property",
                "scope": PROJECT_PROPERTY_SCOPE,
                "correspondence_basis": PROJECT_PROPERTY_CORRESPONDENCE,
                "advisory_authority": PROJECT_PROPERTY_AUTHORITY,
                "native_dimension_comparison_version": (
                    NATIVE_DIMENSION_COMPARISON_VERSION
                ),
                "source": (record.get("project_property") or {}).get("source"),
                "target": (record.get("project_property") or {}).get("target"),
            }
        )
        candidate.comparison = comparison
        all_candidates.append((candidate, record))

    for conflict in result.same_page_conflicts:
        project_key = result.page_project_keys.get(conflict.page_uid)
        source_identifier = None
        if conflict.readings:
            source_identifier = conflict.readings[0].source_identifier
        candidate = build_same_page_property_candidate(
            conflict,
            run_id=run_id,
            project_key=project_key,
            source_identifier=source_identifier,
        )
        candidate.comparison["pipeline"] = "v1_project_property"
        candidate.comparison["native_dimension_comparison_version"] = (
            NATIVE_DIMENSION_COMPARISON_VERSION
        )
        all_candidates.append((candidate, None))

    for conflict in result.identity_conflicts:
        candidate = build_project_identity_candidate(conflict, run_id=run_id)
        candidate.comparison["pipeline"] = "v1_project_property"
        candidate.comparison["native_dimension_comparison_version"] = (
            NATIVE_DIMENSION_COMPARISON_VERSION
        )
        all_candidates.append((candidate, None))

    for candidate, _record in all_candidates:
        _finding_id, is_new = store.upsert_visual_finding(
            vrid,
            run_id,
            fingerprint=candidate.fingerprint,
            category=candidate.category,
            confidence=candidate.confidence,
            severity=candidate.severity,
            title_is=candidate.title_is,
            summary_is=candidate.summary_is,
            detail_is=candidate.detail_is,
            reviewer_action_is=candidate.reviewer_action_is,
            uncertainty_is=candidate.uncertainty_is,
            source_identifier=candidate.source_identifier,
            source_page_uid=candidate.source_page_uid,
            target_identifiers=candidate.target_identifiers,
            target_page_uids=candidate.target_page_uids,
            comparison=candidate.comparison,
            observation_id=None,
            provider="deterministic",
            model=None,
            prompt_version=NATIVE_DIMENSION_COMPARISON_VERSION,
            response_schema_version=NATIVE_DIMENSION_COMPARISON_VERSION,
            duplicate_of_finding_id=None,
            duplicate_group_key=candidate.duplicate_group_key,
            skill_id=SKILL_DIMENSION_CONSISTENCY,
            skill_version=SKILL_DIMENSION_CONSISTENCY_VERSION,
        )
        if is_new:
            findings_inserted += 1
        else:
            findings_refreshed += 1

    return {
        **report,
        "project_property_findings_inserted": findings_inserted,
        "project_property_findings_refreshed": findings_refreshed,
        "comparisons_inserted": inserted,
        "comparisons_deduplicated": deduplicated,
        "findings_inserted": findings_inserted,
        "findings_refreshed": findings_refreshed,
    }


def latest_native_dimension_comparison(
    db: Database, run_id: str
) -> Mapping[str, Any] | None:
    """Latest persisted Stage 4B-2 pass report for the review contract."""

    try:
        row = db.conn.execute(
            "SELECT detail FROM run_events WHERE run_id = ? AND kind = ? "
            "ORDER BY event_id DESC LIMIT 1",
            (run_id, NATIVE_DIMENSION_COMPARISON_EVENT_KIND),
        ).fetchone()
    except Exception:
        return None
    if not row or not row["detail"]:
        return None
    try:
        import json

        payload = json.loads(row["detail"])
    except Exception:
        return None
    return payload if isinstance(payload, Mapping) else None


def _record_event(db: Database, run_id: str, report: NativeComparisonReport) -> None:
    import json

    try:
        db.add_event(
            run_id,
            NATIVE_DIMENSION_COMPARISON_EVENT_KIND,
            json.dumps(report.to_dict(), sort_keys=True, ensure_ascii=False),
        )
    except Exception:
        # The comparison report is still returned; a missing event makes the
        # caller's coverage conservative, never more complete.
        pass


def _empty_report(
    run_id: str,
    status: str,
    *,
    reason: str | None = None,
    started: float | None = None,
) -> NativeComparisonReport:
    if status == NATIVE_DIMENSION_COMPARISON_STATUS_DISABLED:
        cross_revision_status = CROSS_REVISION_STATUS_NOT_APPLICABLE
        grid_correspondence_status = GRID_SUBJECT_STATUS_NOT_APPLICABLE
    elif status == NATIVE_DIMENSION_COMPARISON_STATUS_FAILED:
        cross_revision_status = CROSS_REVISION_STATUS_FAILED
        grid_correspondence_status = GRID_SUBJECT_STATUS_FAILED
    else:
        cross_revision_status = CROSS_REVISION_STATUS_NOT_EVALUATED
        grid_correspondence_status = GRID_SUBJECT_STATUS_NOT_EVALUATED
    return NativeComparisonReport(
        status=status,
        run_id=run_id,
        reason=reason,
        cross_revision_status=cross_revision_status,
        cross_revision_reason=reason,
        grid_correspondence_status=grid_correspondence_status,
        grid_correspondence_version=GRID_SUBJECT_COMPARISON_VERSION,
        grid_correspondence_reason=reason,
        duration_ms=((time.perf_counter() - started) * 1000.0) if started else 0.0,
    )


def run_native_dimension_comparison(
    db: Database,
    run_id: str,
    *,
    config: Any | None = None,
    index_store: IndexStore | None = None,
    graph: Any | None = None,
    include_ocr: bool | None = None,
) -> NativeComparisonReport:
    """Run the deterministic V1 type-level comparison for one indexed run.

    The function is idempotent: comparison rows are keyed by the existing
    durable comparison identity and findings by their existing fingerprint, so a
    resumed detection pass or a later V2 comparison does not create a duplicate
    operator-facing issue.

    ``ocr_engineering_comparison_enabled`` (Offline Core 1R qualification mode)
    may enable this pass without the Stage 4B-2 native flag and admits only
    geometry-corroborated OCR-assisted chains in addition to native chains.
    """

    started = time.perf_counter()
    native_enabled = bool(
        config is not None
        and getattr(config, "native_dimension_comparison_enabled", False)
    )
    ocr_enabled = bool(
        config is not None
        and getattr(config, "ocr_engineering_comparison_enabled", False)
    )
    if config is None or not (native_enabled or ocr_enabled):
        return _empty_report(
            run_id, NATIVE_DIMENSION_COMPARISON_STATUS_DISABLED, started=started
        )
    if include_ocr is None:
        include_ocr = ocr_enabled

    store_index = index_store or IndexStore(db)
    meta_row = store_index.get_index_meta(run_id)
    meta = dict(meta_row) if meta_row is not None else None
    if not meta or str(meta.get("status") or "") != "completed":
        report = _empty_report(
            run_id,
            NATIVE_DIMENSION_COMPARISON_STATUS_DEFERRED_INDEX_INCOMPLETE,
            reason="index_not_completed",
            started=started,
        )
        report = replace(report, index_digest=(meta or {}).get("digest"))
        _record_event(db, run_id, report)
        return report

    index_digest = str(meta.get("digest") or "").strip()
    if not index_digest:
        report = _empty_report(
            run_id,
            NATIVE_DIMENSION_COMPARISON_STATUS_DEFERRED_INDEX_INCOMPLETE,
            reason="index_digest_missing",
            started=started,
        )
        _record_event(db, run_id, report)
        return report

    # A completed status alone does not make an index current evidence. The index
    # rule version controls the persisted derivation; an incompatible old index
    # (for example a legacy ``0.0.0`` marker) must be re-indexed before its rows
    # can qualify as current comparison evidence. A genuinely current index stays
    # reusable with no cache change.
    index_rule_version = str(meta.get("rule_version") or "").strip()
    if index_rule_version != INDEX_RULE_VERSION:
        report = _empty_report(
            run_id,
            NATIVE_DIMENSION_COMPARISON_STATUS_DEFERRED_INDEX_INCOMPATIBLE,
            reason=(
                "index_rule_version_incompatible:"
                f"{index_rule_version or 'missing'}!={INDEX_RULE_VERSION}"
            ),
            started=started,
        )
        report = replace(report, index_digest=index_digest)
        _record_event(db, run_id, report)
        return report

    vrid: str | None = None
    try:
        # A current index rule version and an unchanged source PDF hash do not
        # make derived engineering evidence current. Any chain/OCR annotation
        # produced under an older admission interpretation must be re-derived
        # (or explicitly left stale) before this run may claim a comparison.
        stale_evidence_pages = store_index.evidence_revalidation_pages(run_id)
        if stale_evidence_pages:
            report = _empty_report(
                run_id,
                NATIVE_DIMENSION_COMPARISON_STATUS_DEFERRED_EVIDENCE_INCOMPATIBLE,
                reason=(
                    "engineering_evidence_version_incompatible:"
                    f"{len(stale_evidence_pages)}_page(s)_require_revalidation"
                ),
                started=started,
            )
            report = replace(report, index_digest=index_digest)
            _record_event(db, run_id, report)
            return report
        contexts = _contexts(db, run_id)
        observations = _admitted_observations(
            db, run_id, contexts, include_ocr=bool(include_ocr)
        )
        ocr_observations = sum(
            1
            for observation in observations.values()
            if observation.basis == DIM_BASIS_OCR_CORROBORATED_CHAIN
        )
        # GENERALIZATION-4A: identify duplicate submissions from value-blind
        # native evidence. The result feeds the same comparator in a bounded
        # pass below; a failure is recorded as an engineering gap, never as a
        # completed comparison.
        try:
            duplicate_submission_result = (
                find_duplicate_submission_correspondences(db, run_id)
            )
        except Exception as exc:  # fail closed
            duplicate_submission_result = DuplicateSubmissionResult(
                status=DUPLICATE_SUBMISSION_STATUS_FAILED,
                calibration=dict(DUPLICATE_SUBMISSION_CALIBRATION),
                reason=f"{type(exc).__name__}: {exc}",
            )
        # CR13 execution-order correction: compute the admitted annotation
        # subjects (and their independently derived shared-section relationship)
        # *before* the grid pass. The grid pass consumes the same page-pair
        # relationships the type-level pass admits in this invocation. Previously
        # it read only persisted ``visual_comparisons`` rows, so on a first
        # comparison pass it saw nothing and admitted no grid comparison until a
        # second pass. The relationship is derived from the graph, not from a
        # value and not from an all-pairs scan.
        if graph is None:
            graph = build_cross_drawing_graph(db, run_id)
        subjects, edge_by_subject_pair = _edge_subjects(graph)
        (
            annotation_subjects,
            annotation_contexts,
            page_relationship_by_key,
        ) = _general_annotation_subjects(observations, graph, contexts)
        # Additive candidate subjects from the general annotation adapter. They
        # use the same comparator, relation gate and finding lifecycle; only the
        # subject gate is new.
        subjects = {**subjects, **annotation_subjects}
        edge_by_subject_pair = {
            **edge_by_subject_pair,
            **annotation_contexts,
        }
        # Project the admitted annotation relationship into the pair-keyed shape
        # the grid correspondence consumes. Only a genuine shared-section basis
        # is passed; a mere mention or a page-level relation stays non-confirming.
        annotation_shared_section: dict[frozenset[str], dict[str, Any]] = {}
        for (_subject_key, pair), evidence in annotation_contexts.items():
            if not isinstance(evidence, Mapping):
                continue
            if str(evidence.get("edge_basis") or "") != (
                "shared_section_reference_context"
            ):
                continue
            if not isinstance(pair, frozenset) or len(pair) != 2:
                continue
            record = annotation_shared_section.setdefault(
                pair,
                {
                    "edge_basis": "shared_section_reference_context",
                    "shared_target_page_uids": [],
                    "shared_target_identifiers": [],
                },
            )
            for key in ("shared_target_page_uids", "shared_target_identifiers"):
                merged = set(record.get(key) or ())
                merged.update(str(value) for value in evidence.get(key) or ())
                record[key] = sorted(value for value in merged if value)
            for key in ("project", "discipline"):
                value = str(evidence.get(key) or "").strip()
                if value:
                    record[key] = value
        # CONSTRUCTION REVIEW-1 / CR13: admit cross-page grid-axis spans only
        # inside a CORE-Q12 *confirmed* grid-system correspondence. The pass
        # below reuses the same comparator and store; this call only prepares the
        # value-independent axis-pair correspondences. A failure is an explicit
        # engineering gap, never a completed comparison.
        try:
            grid_subject_result = find_grid_subject_correspondences(
                db,
                run_id,
                independent_shared_section=annotation_shared_section,
            )
        except Exception as exc:  # fail closed
            grid_subject_result = GridSubjectResult(
                status=GRID_SUBJECT_STATUS_FAILED,
                reason=f"{type(exc).__name__}: {exc}",
            )
        # CONSTRUCTION REVIEW-3: resolve the printed project scope and compare
        # explicit printed property identities (tagged levels and concrete-cover
        # declarations) through the same comparator and finding lifecycle. A
        # failure or unresolved scope is a coverage gap, never a fabricated
        # comparison.
        try:
            project_property_result = find_project_property_correspondences(
                db, run_id
            )
        except Exception as exc:  # fail closed
            project_property_result = ProjectPropertyResult(
                status="failed",
                reason=f"{type(exc).__name__}: {exc}",
            )
        # CORE-Q5: a printed view reference joins two *different* drawings and
        # constrains which readings may be bound to the same type-level subject.
        # The gate neither creates a comparison nor replaces the comparator; it
        # only admits or refuses existing page-pair candidates.
        view_reference = _view_reference_subject_gate(
            db,
            run_id,
            contexts,
            observations,
            subjects,
            edge_by_subject_pair,
            graph,
        )
        view_reference_pairs = view_reference["pairs"]
        for key, item in view_reference_pairs.items():
            # Persist the exact binding basis on the comparison/finding record,
            # including a refusal, so the reviewer can see what was attempted.
            edge_by_subject_pair[key] = item["evidence"]
        proven_revision_pairs = _proven_revision_page_pairs(contexts)
        input_digest = stable_hash(
            "v1-native-dimension-comparison-input",
            NATIVE_DIMENSION_COMPARISON_VERSION,
            SKILL_DIMENSION_CONSISTENCY_VERSION,
            CROSS_VIEW_COMPARISON_VERSION,
            CROSS_REVISION_COMPARISON_VERSION,
            VIEW_REFERENCE_BINDING_VERSION,
            DUPLICATE_SUBMISSION_VERSION,
            index_digest,
            # Duplicate-submission correspondence and its matched geometry are
            # part of the comparison input identity. A changed correspondence
            # must create a new container and leave older, unreconfirmed
            # findings stale.
            duplicate_submission_result.digest_inputs(),
            # Cross-page grid-axis-span correspondence is part of the input
            # identity: a changed confirmed grid system or matched axis pair must
            # create a new comparison container and leave older, unreconfirmed
            # grid comparisons stale.
            grid_subject_result.digest_inputs(),
            # Project scope and explicit-property correspondence are part of the
            # input identity: a changed project identity or property reading must
            # create a new comparison container and leave older findings stale.
            project_property_result.digest_inputs(),
            # Revision/project/source comparability is part of the input
            # identity: a changed revision must create a new comparison
            # container and make older, unreconfirmed findings stale.
            tuple(
                sorted(
                    (
                        ctx.page_uid,
                        ctx.source_identifier or "",
                        ctx.normalized_identifier,
                        ctx.titleblock_identifier or "",
                        ctx.titleblock_normalized_identifier,
                        ctx.filename_identifier or "",
                        ctx.identifier_source,
                        ctx.identity_agreement,
                        ctx.identity_ambiguity or "",
                        ctx.titleblock_evidence_origin or "",
                        ctx.ocr_only_titleblock_identity,
                        ctx.revision_evidence_origins,
                        ctx.project_evidence_origins,
                        ctx.drawing_type or "",
                        ctx.drawing_category or "",
                        ctx.discipline or "",
                        ctx.scale or "",
                        ctx.revision or "",
                        ctx.revision_ambiguous,
                        ctx.revision_problem or "",
                        ctx.project or "",
                        ctx.project_ambiguous,
                        ctx.project_problem or "",
                        ctx.source_ok,
                        ctx.identity_ok,
                    )
                    for ctx in contexts.values()
                )
            ),
            tuple(
                sorted(
                    (
                        o.page_uid,
                        o.element_identifier,
                        o.property_name,
                        o.direction,
                        round(float(o.value), 6),
                        o.unit,
                        o.unit_basis,
                    )
                    for o in observations.values()
                )
            ),
            tuple(
                sorted(
                    (
                        subject,
                        tuple(sorted(tuple(sorted(p)) for p in pairs)),
                    )
                    for subject, pairs in subjects.items()
                )
            ),
            # A changed view-reference resolution changes the comparison
            # identity even when the underlying values are unchanged.
            tuple(
                sorted(
                    (
                        repr(subject),
                        tuple(sorted(pair)),
                        bool(item.get("admitted")),
                        str(item.get("reason") or ""),
                    )
                    for (subject, pair), item in view_reference_pairs.items()
                )
            ),
        )
        vrid = _ensure_visual_run(
            VisualStore(db), run_id, index_digest=index_digest, input_digest=input_digest
        )

        observation_subjects = {
            oid: dimension_subject(o) for oid, o in observations.items()
        }
        obs_by_page_subject: dict[tuple[str, tuple], DimensionObservation] = {
            (o.page_uid, observation_subjects[oid]): o
            for oid, o in observations.items()
        }
        observations_by_subject: dict[tuple, list[dict[str, Any]]] = {}
        for oid, observation in observations.items():
            observations_by_subject.setdefault(
                observation_subjects[oid], []
            ).append(
                {
                    "page_uid": observation.page_uid,
                    "source_identifier": observation.source_identifier,
                    "value": observation.value,
                    "raw_value": observation.raw_value,
                    "unit": observation.unit,
                    "unit_basis": observation.unit_basis,
                    "direction": observation.direction,
                    "element_identifier": observation.element_identifier,
                    "property_name": observation.property_name,
                    "basis": observation.basis,
                    "validation_status": observation.validation_status,
                    "pdf_x": observation.pdf_x,
                    "pdf_y": observation.pdf_y,
                }
            )
        for values in observations_by_subject.values():
            values.sort(
                key=lambda item: (
                    str(item.get("page_uid") or ""),
                    float(item.get("value") or 0.0),
                )
            )

        admitted_pairs: set[frozenset[str]] = set()
        admitted_keys: set[tuple[tuple, frozenset[str]]] = set()
        admitted_by_subject: dict[tuple, set[frozenset[str]]] = {}
        refusal_reason: dict[tuple[tuple, frozenset[str]], str] = {}
        refusal_examples: list[dict[str, Any]] = []
        refusal_counts: dict[str, int] = {}
        cross_drawing_revision_by_key: dict[
            tuple[tuple, frozenset[str]], dict[str, Any]
        ] = {}
        revision_proof_by_key: dict[
            tuple[tuple, frozenset[str]], dict[str, Any]
        ] = {}
        revision_refusal_by_key: dict[
            tuple[tuple, frozenset[str]], dict[str, Any]
        ] = {}
        cross_revision_pairs_considered = 0
        cross_revision_pairs_refused = 0
        cross_revision_refusal_counts: dict[str, int] = {}
        cross_revision_refusal_examples: list[dict[str, Any]] = []
        pairs_considered = 0
        for subject, pairs in sorted(subjects.items(), key=lambda item: repr(item[0])):
            for pair in sorted(pairs, key=lambda p: tuple(sorted(p))):
                pairs_considered += 1
                pages = tuple(sorted(pair))
                left = contexts.get(pages[0])
                right = contexts.get(pages[1])
                revision_proof: dict[str, Any] | None = None
                revision_refusal: dict[str, Any] | None = None
                cross_revision_reason: str | None = None
                cross_drawing_subject_local_unproven = False
                if left is None or right is None:
                    reason = REFUSAL_IDENTITY
                elif (
                    (left.page_uid, subject) not in obs_by_page_subject
                    or (right.page_uid, subject) not in obs_by_page_subject
                ):
                    reason = REFUSAL_OBSERVATION_MISSING
                elif (
                    (subject, pair) in view_reference_pairs
                    and not view_reference_pairs[(subject, pair)]["admitted"]
                ):
                    # The printed view reference does not support this subject
                    # binding. This is a scope refusal, not a revision claim, and
                    # it is persisted like any other performed-but-refused pair.
                    reason = str(view_reference_pairs[(subject, pair)]["reason"])
                else:
                    reason = left.refusal_for_pair(right)
                    if reason == REFUSAL_REVISION_MISMATCH:
                        # A type-level printed-mark subject on two *different*
                        # sheet numbers is not a revision of one base drawing.
                        # The reference foundation plan is split into 1/4..4/4
                        # and its parts carry independent issue letters; that
                        # is not evidence of a changed U1/U2 type. Do not turn
                        # a different-sheet issue letter into a revision claim.
                        # The shared section/detail context and the identical
                        # printed mark/property/direction/unit/scale still gate
                        # the subject. Same-sheet revision pairs keep the full
                        # CORE 3B proof requirement below.
                        shared_context = annotation_contexts.get((subject, pair))
                        if (
                            isinstance(shared_context, Mapping)
                            and shared_context.get("edge_basis")
                            == "shared_section_reference_context"
                            and left.source_identifier
                            and right.source_identifier
                            and left.source_identifier != right.source_identifier
                        ):
                            reason = None
                            shared_context["source_revision"] = left.revision
                            shared_context["target_revision"] = right.revision
                            shared_context["revision_basis"] = (
                                "different_sheet_numbers_type_level_no_revision_claim"
                            )
                    if reason == REFUSAL_REVISION_MISMATCH:
                        # CONSTRUCTION REVIEW-25: two *different* drawings with a
                        # resolved printed cross-reference have independent
                        # revision histories. Their differing revision letters are
                        # not a revision claim, but a page-level reference alone
                        # does not establish that the marked subjects correspond.
                        # Only the existing subject-local printed-callout/view
                        # binding may unlock the different-sheet path.
                        subject_local_admitted = bool(
                            (view_reference_pairs.get((subject, pair)) or {}).get(
                                "admitted"
                            )
                        )
                        cross_drawing = _cross_drawing_revision_evidence(
                            left,
                            right,
                            pair,
                            graph,
                            obs_by_page_subject,
                            subject,
                            subject_local_admitted=subject_local_admitted,
                        )
                        if cross_drawing is not None:
                            reason = None
                            cross_drawing_revision_by_key[(subject, pair)] = (
                                cross_drawing
                            )
                        elif not subject_local_admitted and (
                            _cross_drawing_revision_evidence(
                                left,
                                right,
                                pair,
                                graph,
                                obs_by_page_subject,
                                subject,
                                subject_local_admitted=True,
                            )
                            is not None
                        ):
                            # Every other gate passes and a resolved printed
                            # page reference exists, but it does not bind the two
                            # marked subjects. Record the exact missing authority
                            # instead of a generic revision mismatch.
                            cross_drawing_subject_local_unproven = True
                    if reason == REFUSAL_REVISION_MISMATCH:
                        # CORE 3B: a revision difference is normally refused.
                        # The only exception is an explicit, fully proven
                        # revision pair of the same base drawing, with the same
                        # value-independent shared-mark subject and native
                        # evidence on both sides.
                        cross_revision_pairs_considered += 1
                        if cross_drawing_subject_local_unproven:
                            revision_proof = None
                            cross_revision_reason = (
                                CROSS_DRAWING_REFUSAL_SUBJECT_LOCAL_UNPROVEN
                            )
                        else:
                            revision_proof = proven_revision_pairs.get(pair)
                            if revision_proof is None:
                                _proof, cross_revision_reason = _revision_pair_proof(
                                    left, right
                                )
                                cross_revision_reason = (
                                    cross_revision_reason
                                    or REFUSAL_REVISION_MISMATCH
                                )
                            else:
                                source_observation = obs_by_page_subject.get(
                                    (left.page_uid, subject)
                                )
                                target_observation = obs_by_page_subject.get(
                                    (right.page_uid, subject)
                                )
                                if (
                                    source_observation is None
                                    or target_observation is None
                                ):
                                    revision_proof = None
                                    cross_revision_reason = REFUSAL_OBSERVATION_MISSING
                                elif (
                                    source_observation.basis
                                    != DIM_BASIS_NATIVE_TAGGED_CHAIN
                                    or target_observation.basis
                                    != DIM_BASIS_NATIVE_TAGGED_CHAIN
                                ):
                                    # A revision-change claim must not compound an
                                    # OCR reading with the revision context. Native
                                    # chains remain the only admitted basis here.
                                    revision_proof = None
                                    cross_revision_reason = (
                                        CROSS_REVISION_REFUSAL_OCR_UNSUPPORTED
                                    )
                                else:
                                    reason = None
                        if revision_proof is None:
                            cross_revision_reason = (
                                cross_revision_reason
                                or REFUSAL_REVISION_MISMATCH
                            )
                            refusal_base_identifier = (
                                left.titleblock_identifier
                                if left
                                and right
                                and _same_printed_base_identifier(left, right)
                                else None
                            )
                            refusal_normalized_base = (
                                left.titleblock_normalized_identifier
                                if refusal_base_identifier and left
                                else None
                            )
                            revision_refusal = {
                                "kind": "drawing_revision_of",
                                "version": CROSS_REVISION_COMPARISON_VERSION,
                                "reason": cross_revision_reason,
                                # A refusal never presents a filename as a proven
                                # base drawing. The base is recorded only when the
                                # two printed title-block identifiers are equal
                                # and otherwise usable; the exact source/target
                                # identity evidence is retained separately.
                                "base_identifier": refusal_base_identifier,
                                "normalized_base_identifier": (
                                    refusal_normalized_base
                                ),
                                "source_page_uid": pages[0],
                                "target_page_uid": pages[1],
                                "source_revision": (
                                    left.revision if left else None
                                ),
                                "target_revision": (
                                    right.revision if right else None
                                ),
                                "revision_order_known": False,
                                "advisory_authority": "advisory_type_level",
                                "identity_evidence": (
                                    _identity_evidence_summary(
                                        left,
                                        right,
                                        admitted=False,
                                        admission_reason=cross_revision_reason,
                                    )
                                    if left is not None and right is not None
                                    else None
                                ),
                            }
                            cross_revision_pairs_refused += 1
                            cross_revision_refusal_counts[
                                cross_revision_reason
                            ] = (
                                cross_revision_refusal_counts.get(
                                    cross_revision_reason, 0
                                )
                                + 1
                            )
                            if len(cross_revision_refusal_examples) < 10:
                                cross_revision_refusal_examples.append(
                                    {
                                        "reason": cross_revision_reason,
                                        "subject": {
                                            "element": subject[0],
                                            "property": subject[1],
                                            "direction": subject[2],
                                        },
                                        "source_page_uid": pages[0],
                                        "target_page_uid": pages[1],
                                        "source_revision": (
                                            left.revision if left else None
                                        ),
                                        "target_revision": (
                                            right.revision if right else None
                                        ),
                                        "base_identifier": (
                                            refusal_base_identifier
                                        ),
                                        "identity_evidence": (
                                            revision_refusal.get(
                                                "identity_evidence"
                                            )
                                            if revision_refusal
                                            else None
                                        ),
                                    }
                                )
                key = (subject, pair)
                if reason is None:
                    admitted_pairs.add(pair)
                    admitted_keys.add(key)
                    admitted_by_subject.setdefault(subject, set()).add(pair)
                    if revision_proof is not None:
                        revision_proof_by_key[key] = revision_proof
                else:
                    refusal_reason[key] = reason
                    refusal_counts[reason] = refusal_counts.get(reason, 0) + 1
                    if revision_refusal is not None:
                        revision_refusal_by_key[key] = revision_refusal
                    if len(refusal_examples) < 10:
                        refusal_examples.append(
                            {
                                "reason": reason,
                                "subject": {
                                    "element": subject[0],
                                    "property": subject[1],
                                    "direction": subject[2],
                                },
                                "source_page_uid": pages[0],
                                "target_page_uid": pages[1],
                                "source_identifier": (
                                    left.source_identifier if left else None
                                ),
                                "target_identifier": (
                                    right.source_identifier if right else None
                                ),
                            }
                        )

        # Shared-mark reconciliation creates a complete pair graph per mark, so a
        # mark present on P pages yields P(P-1)/2 candidate pairs. Pairwise
        # comparison is redundant for the scalar engineering question "do all
        # pages agree?": if every page agrees with one deterministic anchor page,
        # all values agree; any page that differs from the anchor is reported.
        # The bound is therefore O(P) comparisons per subject while every distinct
        # observation remains in the finding payload. Refusals are still evaluated
        # for all candidate pairs above and are never hidden by this selection.
        bounded_pairs: set[frozenset[str]] = set()
        bounded_keys: set[tuple[tuple, frozenset[str]]] = set()
        pairs_suppressed = 0
        covered_pages: set[str] = set()
        for subject, pairs in admitted_by_subject.items():
            pages = sorted({page for pair in pairs for page in pair})
            if not pages:
                continue
            anchor = pages[0]
            covered_pages.update(pages)
            for pair in pairs:
                if anchor in pair:
                    bounded_pairs.add(pair)
                    bounded_keys.add((subject, pair))
                else:
                    pairs_suppressed += 1
        pair_selection = "subject_anchor" if pairs_suppressed else "all_pairs"
        if pairs_suppressed:
            admitted_pairs = bounded_pairs
            admitted_keys = bounded_keys
        cross_revision_pairs_admitted = sum(
            1 for key in admitted_keys if key in revision_proof_by_key
        )
        cross_revision_pairs_suppressed = max(
            0, len(revision_proof_by_key) - cross_revision_pairs_admitted
        )

        # Only subjects with an admitted shared-mark candidate can ever be
        # compared. Restricting the comparator input keeps the work bounded by
        # persisted shared subjects instead of every extracted dimension.
        related_page_pairs = (
            frozenset(graph.resolved_page_pairs()) if graph is not None else frozenset()
        )
        subject_page_pairs = (
            set().union(*(set(pairs) for pairs in subjects.values()))
            if subjects
            else set()
        )
        candidate_subjects = set(subjects)
        comparison_observations = tuple(
            observation
            for observation in observations.values()
            if dimension_subject(observation) in candidate_subjects
        )
        analysis = compare_dimension_pairs(
            comparison_observations, connected_pairs=admitted_pairs
        )

        def allowed(source: DimensionObservation, target: DimensionObservation) -> bool:
            pair = _pair_key(source.page_uid, target.page_uid)
            subject = dimension_subject(source)
            return (subject, pair) in admitted_keys

        records: list[Mapping[str, Any]] = []
        conflicts: list[tuple[Any, Mapping[str, Any]]] = []
        for conflict in analysis.conflicts:
            if not allowed(conflict.source, conflict.target):
                continue
            pair = _pair_key(conflict.source.page_uid, conflict.target.page_uid)
            subject = dimension_subject(conflict.source)
            revision_pair = revision_proof_by_key.get((subject, pair))
            cross_drawing = cross_drawing_revision_by_key.get((subject, pair))
            subject_phrase = _comparison_subject_phrase(conflict.source)
            record = _comparison_record(
                run_id=run_id,
                outcome=DCMP_DIFFERENT,
                comparison_state=CSTATE_COMPARABLE_DIFFERENT,
                reason=(
                    "deterministic cross-revision type-level comparison: the same "
                    f"{subject_phrase} resolves to "
                    "different values in two explicitly identified revisions of "
                    "the same base drawing"
                    if revision_pair
                    else "deterministic cross-drawing type-level comparison: the "
                    f"same {subject_phrase} resolves to different values in two "
                    "distinct, explicitly cross-referenced drawings whose revision "
                    "histories are independent; this is not a revision claim"
                    if cross_drawing
                    else "deterministic type-level comparison: the same "
                    f"{subject_phrase} resolves to different "
                    "values under a compatible unit basis"
                ),
                source=conflict.source,
                target=conflict.target,
                delta=conflict.delta,
                relationship=edge_by_subject_pair.get((subject, pair)),
                page_relationship=page_relationship_by_key.get((subject, pair)),
                source_context=contexts.get(conflict.source.page_uid),
                target_context=contexts.get(conflict.target.page_uid),
                subject_observations=observations_by_subject.get(subject),
                pair_selection=pair_selection,
                revision_pair=revision_pair,
                cross_drawing_revision=cross_drawing,
            )
            records.append(record)
            conflicts.append((conflict, record))

        equal_pairs: list[tuple[DimensionObservation, DimensionObservation]] = []
        for a, b in analysis.equal_pairs:
            if not allowed(a, b):
                continue
            pair = _pair_key(a.page_uid, b.page_uid)
            subject = dimension_subject(a)
            revision_pair = revision_proof_by_key.get((subject, pair))
            cross_drawing = cross_drawing_revision_by_key.get((subject, pair))
            subject_phrase = _comparison_subject_phrase(a)
            records.append(
                _comparison_record(
                    run_id=run_id,
                    outcome=DCMP_EQUAL,
                    comparison_state=CSTATE_COMPARABLE_EQUAL,
                    reason=(
                        "deterministic cross-revision type-level comparison: the "
                        f"same {subject_phrase} "
                        "resolves to equal values in two explicitly identified "
                        "revisions of the same base drawing"
                        if revision_pair
                        else "deterministic cross-drawing type-level comparison: "
                        f"the same {subject_phrase} resolves to equal values in two "
                        "distinct, explicitly cross-referenced drawings whose "
                        "revision histories are independent; this is not a revision "
                        "claim"
                        if cross_drawing
                        else "deterministic type-level comparison: the same "
                        f"{subject_phrase} resolves to equal values "
                        "under a compatible unit basis"
                    ),
                    source=a,
                    target=b,
                    relationship=edge_by_subject_pair.get((subject, pair)),
                    page_relationship=page_relationship_by_key.get((subject, pair)),
                    source_context=contexts.get(a.page_uid),
                    target_context=contexts.get(b.page_uid),
                    subject_observations=observations_by_subject.get(subject),
                    pair_selection=pair_selection,
                    revision_pair=revision_pair,
                    cross_drawing_revision=cross_drawing,
                )
            )
            equal_pairs.append((a, b))

        incompatible_pairs: list[tuple[DimensionObservation, DimensionObservation]] = []
        for a, b in analysis.incompatible_pairs:
            if not allowed(a, b):
                continue
            pair = _pair_key(a.page_uid, b.page_uid)
            subject = dimension_subject(a)
            revision_pair = revision_proof_by_key.get((subject, pair))
            records.append(
                _comparison_record(
                    run_id=run_id,
                    outcome=DCMP_NOT_COMPARABLE,
                    comparison_state=CSTATE_NOT_COMPARABLE,
                    reason=(
                        "deterministic cross-revision comparison refused: the two "
                        "revision-scoped observations are not compatible for a "
                        "supported comparison"
                        if revision_pair
                        else "deterministic comparison refused: the two observations "
                        "are not compatible for a supported comparison"
                    ),
                    source=a,
                    target=b,
                    relationship=edge_by_subject_pair.get((subject, pair)),
                    page_relationship=page_relationship_by_key.get((subject, pair)),
                    source_context=contexts.get(a.page_uid),
                    target_context=contexts.get(b.page_uid),
                    subject_observations=observations_by_subject.get(subject),
                    pair_selection=pair_selection,
                    revision_pair=revision_pair,
                )
            )
            incompatible_pairs.append((a, b))

        # Refused pairs with an actual shared-mark candidate are persisted as
        # performed-but-not-comparable. Truly unrelated pairs are only counted,
        # never presented as an examined comparison.
        for (subject, pair), reason in sorted(
            refusal_reason.items(), key=lambda item: (repr(item[0][0]), tuple(sorted(item[0][1])))
        ):
            pages = tuple(sorted(pair))
            source = obs_by_page_subject.get((pages[0], subject))
            target = obs_by_page_subject.get((pages[1], subject))
            records.append(
                _comparison_record(
                    run_id=run_id,
                    outcome=DCMP_NOT_COMPARABLE,
                    comparison_state=CSTATE_NOT_COMPARABLE,
                    reason=f"refused:{reason}",
                    source=source,
                    target=target,
                    source_page_uid=pages[0],
                    target_page_uid=pages[1],
                    relationship=edge_by_subject_pair.get((subject, pair)),
                    page_relationship=page_relationship_by_key.get((subject, pair)),
                    source_context=contexts.get(pages[0]),
                    target_context=contexts.get(pages[1]),
                    subject_observations=observations_by_subject.get(subject),
                    pair_selection=pair_selection,
                    revision_refusal=revision_refusal_by_key.get((subject, pair)),
                )
            )

        (
            cross_revision_quarantined,
            cross_revision_quarantine_examples,
        ) = _cross_revision_quarantine_analysis(
            db,
            run_id,
            contexts,
            proven_revision_pairs,
            observations,
        )

        store = VisualStore(db)
        inserted = deduplicated = 0
        for record in records:
            if _persist_record(store, vrid, run_id, record):
                inserted += 1
            else:
                deduplicated += 1

        findings_inserted = findings_refreshed = 0
        cross_revision_findings_inserted = cross_revision_findings_refreshed = 0
        for conflict, record in conflicts:
            source = conflict.source
            target = conflict.target
            candidate = build_dimension_candidate(
                conflict,
                run_id=run_id,
                source_identifier=source.source_identifier,
                rel_path=(
                    contexts.get(source.page_uid).rel_path
                    if contexts.get(source.page_uid)
                    else None
                ),
                page_index=(
                    contexts.get(source.page_uid).page_index
                    if contexts.get(source.page_uid)
                    else None
                ),
                # `build_dimension_candidate` already includes the target's own
                # identifier; passing it again would duplicate it.
                target_identifier=None,
                dedupe_index=None,
            )
            candidate = _enrich_candidate(candidate, record)
            _finding_id, is_new = store.upsert_visual_finding(
                vrid,
                run_id,
                fingerprint=candidate.fingerprint,
                category=candidate.category,
                confidence=candidate.confidence,
                severity=candidate.severity,
                title_is=candidate.title_is,
                summary_is=candidate.summary_is,
                detail_is=candidate.detail_is,
                reviewer_action_is=candidate.reviewer_action_is,
                uncertainty_is=candidate.uncertainty_is,
                source_identifier=candidate.source_identifier,
                source_page_uid=candidate.source_page_uid,
                target_identifiers=candidate.target_identifiers,
                target_page_uids=candidate.target_page_uids,
                comparison=candidate.comparison,
                observation_id=None,
                provider="deterministic",
                model=None,
                prompt_version=NATIVE_DIMENSION_COMPARISON_VERSION,
                response_schema_version=NATIVE_DIMENSION_COMPARISON_VERSION,
                duplicate_of_finding_id=None,
                duplicate_group_key=candidate.duplicate_group_key,
                skill_id=SKILL_DIMENSION_CONSISTENCY,
                skill_version=SKILL_DIMENSION_CONSISTENCY_VERSION,
            )
            if is_new:
                findings_inserted += 1
            else:
                findings_refreshed += 1
            if record.get("revision_pair"):
                if is_new:
                    cross_revision_findings_inserted += 1
                else:
                    cross_revision_findings_refreshed += 1

        cross = _run_cross_view_pass(
            db,
            run_id,
            contexts=contexts,
            include_ocr=bool(include_ocr),
            store=store,
            vrid=vrid,
        )
        inserted += int(cross.get("comparisons_inserted") or 0)
        deduplicated += int(cross.get("comparisons_deduplicated") or 0)
        findings_inserted += int(cross.get("findings_inserted") or 0)
        findings_refreshed += int(cross.get("findings_refreshed") or 0)

        duplicate_submission = _run_duplicate_submission_pass(
            db,
            run_id,
            result=duplicate_submission_result,
            contexts=contexts,
            store=store,
            vrid=vrid,
        )
        inserted += int(duplicate_submission.get("comparisons_inserted") or 0)
        deduplicated += int(
            duplicate_submission.get("comparisons_deduplicated") or 0
        )
        findings_inserted += int(duplicate_submission.get("findings_inserted") or 0)
        findings_refreshed += int(
            duplicate_submission.get("findings_refreshed") or 0
        )

        grid_correspondence = _run_grid_correspondence_pass(
            db,
            run_id,
            result=grid_subject_result,
            contexts=contexts,
            store=store,
            vrid=vrid,
        )
        inserted += int(grid_correspondence.get("comparisons_inserted") or 0)
        deduplicated += int(
            grid_correspondence.get("comparisons_deduplicated") or 0
        )
        findings_inserted += int(
            grid_correspondence.get("findings_inserted") or 0
        )
        findings_refreshed += int(
            grid_correspondence.get("findings_refreshed") or 0
        )

        project_property = _run_project_property_pass(
            db,
            run_id,
            result=project_property_result,
            contexts=contexts,
            store=store,
            vrid=vrid,
        )
        inserted += int(project_property.get("comparisons_inserted") or 0)
        deduplicated += int(
            project_property.get("comparisons_deduplicated") or 0
        )
        findings_inserted += int(
            project_property.get("findings_inserted") or 0
        )
        findings_refreshed += int(
            project_property.get("findings_refreshed") or 0
        )

        try:
            store.set_visual_run_status(vrid, VIS_STATUS_COMPLETED, completed=True)
        except Exception:
            # The comparison rows/findings remain durable; a status-write
            # failure must not be converted into a claimed completed container.
            pass

        ocr_assisted_comparisons = sum(
            1 for record in records if bool(record.get("ocr_assisted"))
        )
        ocr_assisted_findings = sum(
            1
            for _conflict, record in conflicts
            if bool(record.get("ocr_assisted"))
        )
        cross_revision_records = [
            record for record in records if record.get("revision_pair")
        ]
        cross_revision_equal = sum(
            1 for record in cross_revision_records if record.get("outcome") == DCMP_EQUAL
        )
        cross_revision_different = sum(
            1
            for record in cross_revision_records
            if record.get("outcome") == DCMP_DIFFERENT
        )
        cross_revision_incompatible = sum(
            1
            for record in cross_revision_records
            if record.get("outcome") == DCMP_NOT_COMPARABLE
        )
        if proven_revision_pairs:
            cross_revision_status = CROSS_REVISION_STATUS_COMPLETED
            if cross_revision_pairs_admitted:
                cross_revision_reason = None
            elif cross_revision_quarantined:
                cross_revision_reason = "quarantined_evidence_present"
            elif cross_revision_pairs_refused:
                cross_revision_reason = "no_admitted_revision_pair"
            else:
                cross_revision_reason = "no_shared_mark_subject"
        elif cross_revision_pairs_considered:
            cross_revision_status = CROSS_REVISION_STATUS_COMPLETED
            cross_revision_reason = "no_proven_explicit_revision_pair"
        else:
            cross_revision_status = CROSS_REVISION_STATUS_NOT_APPLICABLE
            cross_revision_reason = "no_proven_explicit_revision_pair"
        # CR31: explain the gap instead of only counting it.  This uses the
        # already-computed admitted subject pairs; it never creates a subject or
        # a comparison and never weakens an admission gate.
        pages_with_any_subject = {
            page for pair in subject_page_pairs for page in pair
        }
        subject_gap: Counter = Counter()
        for pair in related_page_pairs - subject_page_pairs:
            pages_in_pair = tuple(pair)
            with_subject = sum(
                1 for page in pages_in_pair if page in pages_with_any_subject
            )
            if with_subject == 0:
                subject_gap["both_pages_without_a_qualified_subject"] += 1
            elif with_subject == 1:
                subject_gap["one_page_without_a_qualified_subject"] += 1
            else:
                subject_gap[
                    "both_pages_have_subjects_but_no_shared_value_independent_identity"
                ] += 1
        report = NativeComparisonReport(
            status=NATIVE_DIMENSION_COMPARISON_STATUS_COMPLETED,
            run_id=run_id,
            index_digest=index_digest,
            comparison_input_digest=input_digest,
            visual_run_id=vrid,
            ocr_comparison_enabled=bool(include_ocr),
            ocr_observations=ocr_observations,
            ocr_assisted_comparisons=ocr_assisted_comparisons,
            ocr_assisted_findings=ocr_assisted_findings,
            pairs_considered=pairs_considered,
            pairs_admitted=len(admitted_keys),
            pairs_refused=len(refusal_reason),
            pairs_suppressed_by_subject_anchor=pairs_suppressed,
            subject_pages_covered=len(covered_pages),
            related_page_pairs=len(related_page_pairs),
            related_page_pairs_without_subject=len(
                related_page_pairs - subject_page_pairs
            ),
            related_page_pairs_without_subject_by_reason=dict(subject_gap),
            pair_selection=pair_selection,
            equal_comparisons=len(equal_pairs),
            different_comparisons=len(conflicts),
            incompatible_comparisons=len(incompatible_pairs),
            advisory_candidates=len(conflicts),
            comparisons_inserted=inserted,
            comparisons_deduplicated=deduplicated,
            findings_inserted=findings_inserted,
            findings_refreshed=findings_refreshed,
            duplicate_findings_avoided=findings_refreshed,
            refusal_counts=refusal_counts,
            refusal_examples=tuple(refusal_examples),
            cross_view_status=str(cross.get("status") or "not_applicable"),
            cross_view_reason=cross.get("reason"),
            cross_view_pages_considered=int(
                cross.get("pages_considered") or 0
            ),
            cross_view_pairs_considered=int(
                cross.get("pairs_considered") or 0
            ),
            cross_view_pairs_admitted=int(cross.get("pairs_admitted") or 0),
            cross_view_pairs_refused=int(cross.get("pairs_refused") or 0),
            cross_view_refusal_events=int(cross.get("refusal_events") or 0),
            cross_view_equal_comparisons=int(cross.get("equal") or 0),
            cross_view_different_comparisons=int(cross.get("different") or 0),
            cross_view_incompatible_comparisons=int(
                cross.get("incompatible") or 0
            ),
            cross_view_findings_inserted=int(
                cross.get("findings_inserted") or 0
            ),
            cross_view_findings_refreshed=int(
                cross.get("findings_refreshed") or 0
            ),
            cross_view_refusal_counts=dict(cross.get("refusal_counts") or {}),
            cross_view_refusal_examples=tuple(
                cross.get("refusal_examples") or ()
            ),
            cross_view_distinct_views=int(cross.get("distinct_views") or 0),
            cross_view_view_pairs_considered=int(
                cross.get("view_pairs_considered") or 0
            ),
            cross_view_view_pairs_admitted=int(
                cross.get("view_pairs_admitted") or 0
            ),
            cross_view_property_comparisons_considered=int(
                cross.get("pairs_considered") or 0
            ),
            cross_view_property_comparisons_admitted=int(
                cross.get("pairs_admitted") or 0
            ),
            cross_view_quarantined_candidates=int(
                cross.get("quarantined_candidates") or 0
            ),
            cross_revision_status=cross_revision_status,
            cross_revision_reason=cross_revision_reason,
            cross_revision_pairs_considered=cross_revision_pairs_considered,
            cross_revision_pairs_admitted=cross_revision_pairs_admitted,
            cross_revision_pairs_refused=cross_revision_pairs_refused,
            cross_revision_pairs_suppressed_by_subject_anchor=(
                cross_revision_pairs_suppressed
            ),
            cross_revision_equal_comparisons=cross_revision_equal,
            cross_revision_different_comparisons=cross_revision_different,
            cross_revision_incompatible_comparisons=cross_revision_incompatible,
            cross_revision_findings_inserted=cross_revision_findings_inserted,
            cross_revision_findings_refreshed=cross_revision_findings_refreshed,
            cross_revision_quarantined_candidates=cross_revision_quarantined,
            cross_revision_refusal_counts=cross_revision_refusal_counts,
            cross_revision_refusal_examples=tuple(
                cross_revision_refusal_examples
            ),
            cross_revision_quarantine_examples=(
                cross_revision_quarantine_examples
            ),
            view_reference_status=str(
                view_reference.get("status")
                or VIEW_REFERENCE_STATUS_NOT_APPLICABLE
            ),
            view_reference_reason=view_reference.get("reason"),
            view_reference_subject_pairs_considered=int(
                (view_reference.get("counts") or {}).get("considered") or 0
            ),
            view_reference_subject_pairs_admitted=int(
                (view_reference.get("counts") or {}).get("admitted") or 0
            ),
            view_reference_subject_pairs_refused=int(
                (view_reference.get("counts") or {}).get("refused") or 0
            ),
            view_reference_refusal_counts=dict(
                (view_reference.get("counts") or {}).get("refusal_counts") or {}
            ),
            view_reference_refusal_examples=tuple(
                view_reference.get("refusal_examples") or ()
            ),
            duplicate_submission_status=str(
                duplicate_submission.get("status")
                or DUPLICATE_SUBMISSION_STATUS_NOT_APPLICABLE
            ),
            duplicate_submission_reason=duplicate_submission.get("reason"),
            duplicate_submission_pairs_considered=int(
                duplicate_submission.get("pairs_considered") or 0
            ),
            duplicate_submission_pairs_admitted=int(
                duplicate_submission.get("pairs_admitted") or 0
            ),
            duplicate_submission_pairs_refused=int(
                duplicate_submission.get("pairs_refused") or 0
            ),
            duplicate_submission_pairs_screened=int(
                duplicate_submission.get("pairs_screened") or 0
            ),
            duplicate_submission_dimension_matches_considered=int(
                duplicate_submission.get("dimension_matches_considered") or 0
            ),
            duplicate_submission_dimension_matches_admitted=int(
                duplicate_submission.get("dimension_matches_admitted") or 0
            ),
            duplicate_submission_dimension_matches_ambiguous=int(
                duplicate_submission.get("dimension_matches_ambiguous") or 0
            ),
            duplicate_submission_unmatched_dimensions=int(
                duplicate_submission.get("unmatched_dimensions") or 0
            ),
            duplicate_submission_equal_comparisons=int(
                duplicate_submission.get("equal") or 0
            ),
            duplicate_submission_different_comparisons=int(
                duplicate_submission.get("different") or 0
            ),
            duplicate_submission_incompatible_comparisons=int(
                duplicate_submission.get("incompatible") or 0
            ),
            duplicate_submission_findings_inserted=int(
                duplicate_submission.get("findings_inserted") or 0
            ),
            duplicate_submission_findings_refreshed=int(
                duplicate_submission.get("findings_refreshed") or 0
            ),
            duplicate_submission_refusal_counts=dict(
                duplicate_submission.get("refusal_counts") or {}
            ),
            duplicate_submission_refusal_examples=tuple(
                duplicate_submission.get("refusal_examples") or ()
            ),
            duplicate_submission_screened_counts=dict(
                duplicate_submission.get("screened_counts") or {}
            ),
            duplicate_submission_screened_examples=tuple(
                duplicate_submission.get("screened_examples") or ()
            ),
            duplicate_submission_annotation_refusal_counts=dict(
                duplicate_submission.get("annotation_refusal_counts") or {}
            ),
            duplicate_submission_correspondence_examples=tuple(
                duplicate_submission.get("correspondence_examples") or ()
            ),
            duplicate_submission_calibration=dict(
                duplicate_submission.get("calibration") or {}
            ),
            grid_correspondence_status=str(
                grid_correspondence.get("status")
                or GRID_SUBJECT_STATUS_NOT_EVALUATED
            ),
            grid_correspondence_version=str(
                grid_correspondence.get("version")
                or GRID_SUBJECT_COMPARISON_VERSION
            ),
            grid_correspondence_reason=grid_correspondence.get("reason"),
            grid_correspondence_systems_confirmed=int(
                grid_correspondence.get("systems_confirmed") or 0
            ),
            grid_correspondence_value_agreement_systems_confirmed=int(
                grid_correspondence.get("value_agreement_systems_confirmed") or 0
            ),
            grid_correspondence_value_independent_systems_confirmed=int(
                grid_correspondence.get("value_independent_systems_confirmed") or 0
            ),
            grid_correspondence_page_pairs_confirmed=int(
                grid_correspondence.get("page_pairs_confirmed") or 0
            ),
            grid_correspondence_pairs_considered=int(
                grid_correspondence.get("pairs_considered") or 0
            ),
            grid_correspondence_pairs_admitted=int(
                grid_correspondence.get("pairs_admitted") or 0
            ),
            grid_correspondence_value_independent_pairs_admitted=int(
                grid_correspondence.get("value_independent_pairs_admitted") or 0
            ),
            grid_correspondence_pairs_with_value_difference=int(
                grid_correspondence.get("pairs_with_value_difference") or 0
            ),
            grid_correspondence_pairs_refused=int(
                grid_correspondence.get("pairs_refused") or 0
            ),
            grid_correspondence_distinct_axis_pairs=int(
                grid_correspondence.get("distinct_axis_pairs") or 0
            ),
            grid_correspondence_equal_comparisons=int(
                grid_correspondence.get("equal") or 0
            ),
            grid_correspondence_different_comparisons=int(
                grid_correspondence.get("different") or 0
            ),
            grid_correspondence_incompatible_comparisons=int(
                grid_correspondence.get("incompatible") or 0
            ),
            grid_correspondence_findings_inserted=int(
                grid_correspondence.get("findings_inserted") or 0
            ),
            grid_correspondence_findings_refreshed=int(
                grid_correspondence.get("findings_refreshed") or 0
            ),
            grid_correspondence_refusal_counts=dict(
                grid_correspondence.get("refusal_counts") or {}
            ),
            grid_correspondence_refusal_examples=tuple(
                grid_correspondence.get("refusal_examples") or ()
            ),
            grid_correspondence_correspondence_contract_version=(
                grid_correspondence.get("correspondence_contract_version")
            ),
            project_property={
                key: value
                for key, value in project_property.items()
                if key.startswith("project_property_")
            },
            duration_ms=(time.perf_counter() - started) * 1000.0,
        )
        _record_event(db, run_id, report)
        return report
    except Exception as exc:  # fail closed; never report a completed check
        if vrid:
            try:
                VisualStore(db).set_visual_run_status(vrid, VIS_STATUS_FAILED)
            except Exception:
                pass
        report = _empty_report(
            run_id,
            NATIVE_DIMENSION_COMPARISON_STATUS_FAILED,
            reason=f"{type(exc).__name__}: {exc}",
            started=started,
        )
        report = replace(report, index_digest=index_digest)
        _record_event(db, run_id, report)
        return report


__all__ = [
    "NATIVE_DIMENSION_COMPARISON_VERSION",
    "NATIVE_DIMENSION_COMPARISON_PHASE",
    "NATIVE_DIMENSION_COMPARISON_KIND",
    "NATIVE_DIMENSION_COMPARISON_EVENT_KIND",
    "NATIVE_DIMENSION_COMPARISON_STATUS_DISABLED",
    "NATIVE_DIMENSION_COMPARISON_STATUS_DEFERRED_INDEX_INCOMPLETE",
    "NATIVE_DIMENSION_COMPARISON_STATUS_DEFERRED_INDEX_INCOMPATIBLE",
    "NATIVE_DIMENSION_COMPARISON_STATUS_DEFERRED_EVIDENCE_INCOMPATIBLE",
    "NATIVE_DIMENSION_COMPARISON_STATUS_COMPLETED",
    "NATIVE_DIMENSION_COMPARISON_STATUS_FAILED",
    "CROSS_VIEW_STATUS_COMPLETED",
    "CROSS_VIEW_STATUS_NOT_APPLICABLE",
    "cross_view_engineering_gap",
    "CROSS_REVISION_COMPARISON_VERSION",
    "CROSS_REVISION_SCOPE",
    "CROSS_REVISION_CORRESPONDENCE",
    "CROSS_REVISION_STATUS_COMPLETED",
    "CROSS_REVISION_STATUS_NOT_APPLICABLE",
    "CROSS_REVISION_STATUS_NOT_EVALUATED",
    "CROSS_REVISION_STATUS_FAILED",
    "cross_revision_engineering_gap",
    "DUPLICATE_SUBMISSION_VERSION",
    "DUPLICATE_SUBMISSION_SCOPE",
    "DUPLICATE_SUBMISSION_CORRESPONDENCE",
    "DUPLICATE_SUBMISSION_STATUS_COMPLETED",
    "DUPLICATE_SUBMISSION_STATUS_NOT_APPLICABLE",
    "DUPLICATE_SUBMISSION_STATUS_FAILED",
    "duplicate_submission_engineering_gap",
    "grid_correspondence_engineering_gap",
    "shared_section_context_pairs",
    "NativeComparisonReport",
    "run_native_dimension_comparison",
    "latest_native_dimension_comparison",
]
