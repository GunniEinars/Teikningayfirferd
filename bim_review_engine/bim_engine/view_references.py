"""Discipline-neutral printed drawing-reference evidence (Phase 20).

This module extends the existing source-evidence graph with *view-level* links:

    source drawing view -- printed callout --> target drawing view

It deliberately keeps three admission gates separate:

1. the printed drawing identifier resolves to exactly one target page;
2. the printed callout label resolves to exactly one printed target view label;
3. an engineering subject/property may be associated with the target view, and
   an engineering *comparison* may be admitted only under a much stricter gate.

A valid view reference is never treated as proof that two views depict the same
physical component. Matching numeric values are never used as identity evidence.
All identities are namespaced by run, drawing identifier, revision, page and
view, so equal labels in unrelated drawings/revisions cannot collide.

The common model contains no structural, architectural, plumbing, HVAC or
electrical assumptions. Domain specializations may supply explicit printed
subject observations (see :mod:`bim_engine.structural_notes`) but the common
gate only consumes their normalized output.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field, replace
from typing import Any, Callable, Iterable, Mapping, Sequence

from .drawing_identity import IDENTITY_AUTHORITY_NATIVE
from .constants import (
    AMBIGUOUS,
    INDEX_RULE_VERSION,
    REF_CALLOUT,
    RESOLVED_SELF,
    RESOLVED_UNIQUE,
    TARGET_ABSENT,
)
from .dimension_annotations import DIMENSION_ANNOTATION_VERSION
from .drawing_views import VIEW_DETECTION_VERSION
from .printed_callouts import LOCAL_CALLOUT_METHOD
from .profiles import norm_identifier
from .source_pointer import SOURCE_POINTER_VERSION

VIEW_REFERENCE_VERSION = "view-reference/1.5.0"
#: Behavioural version of the additive, read-only native-subject evidence layer
#: (CORE-Q6). The relationship admission vocabulary is intentionally unchanged,
#: so this version stays local to the projection and is not embedded in
#: ``link_key``; changing relationship admission would be a different slice.
NATIVE_SUBJECT_EVIDENCE_VERSION = "1.0.0"
#: The value-independent identity contract: ``(element_identifier, property,
#: direction)`` normalised exactly like
#: :func:`bim_engine.skill_dimension.dimension_subject`.
VALUE_INDEPENDENT_SUBJECT_IDENTITY_VERSION = "1.0.0"
#: The production adapter writes explicit type-level printed marks with this
#: prefix; the projection reuses the same convention and never invents it.
TYPE_LEVEL_SUBJECT_PREFIX = "TYPELEVEL:"
# Kept local to the Phase 20 module so the frozen Phase 5H constants hash and the
# existing page-level comparison edge vocabulary remain unchanged.
EDGE_VIEW_REFERENCES_VIEW = "view_references_view"
NODE_DRAWING_VIEW = "drawing_view"

VIEW_LINK_ADMITTED = "admitted"
VIEW_LINK_AMBIGUOUS = "ambiguous"
VIEW_LINK_UNRESOLVED = "unresolved"
VIEW_LINK_SELF = "self_reference"
VIEW_LINK_REFUSED = "refused"

SOURCE_VIEW_PAGE_SCOPE = "page_scope"
SOURCE_VIEW_DECLARATION_ANCHOR = "declaration_anchor_clear_margin"
SOURCE_VIEW_UNRESOLVED = "unresolved"

TARGET_VIEW_EXPLICIT_LABEL = "explicit_printed_view_label"
TARGET_VIEW_AMBIGUOUS = "ambiguous_printed_view_label"
TARGET_VIEW_MISSING = "no_printed_view_label_match"
TARGET_VIEW_NOT_APPLICABLE = "not_applicable"
TARGET_VIEW_UNRESOLVED = "unresolved"

SUBJECT_CONTEXT_AVAILABLE = "target_type_level_context_available"
SUBJECT_NONE = "no_source_grounded_subject"

# GENERALIZATION-4G: the title-block revision guard is a *same-drawing* guard.
# Two independent printed drawings have independent revision histories; a printed
# detail callout between them is an explicit navigation reference, not a claim
# that either drawing is the other's revision. The distinction is persisted so a
# reviewer can always see why a cross-drawing revision difference was accepted.
REVISION_RELATION_DIFFERENT_DRAWINGS = "different_drawings"
REVISION_RELATION_SAME_DRAWING = "same_drawing"
REVISION_RELATION_UNKNOWN = "unknown"

COMPARISON_NOT_ATTEMPTED = "not_attempted"
COMPARISON_REFUSED = "refused"
COMPARISON_ADMISSIBLE_TYPE_LEVEL = "admissible_type_level"
COMPARISON_NOT_WRITTEN = "projection_only_not_written"

# CORE-Q6 read-time vocabulary for the native-subject evidence layer. These
# states describe *evidence*, never engineering authority. ``subject_binding_
# admitted`` and ``comparison_admitted`` are reserved for the native comparison
# report, which owns admission; this projection never emits them.
REFERENCE_RESOLVED = "reference_resolved"
SUBJECT_CANDIDATE = "subject_candidate"
SUBJECT_CANDIDATE_MATCH = "subject_candidate_match"
SUBJECT_BINDING_ADMITTED = "subject_binding_admitted"
COMPARISON_ADMITTED = "comparison_admitted"
INSUFFICIENT_EVIDENCE = "insufficient_evidence"
NATIVE_SUBJECT_AUTHORITY = "projection_candidate_not_admitted"
SUBJECT_EVIDENCE_UNAVAILABLE = "native_subject_evidence_unavailable"

IDENTITY_VIEW = "view"
IDENTITY_TYPE = "type_level_local_detail"
IDENTITY_INSTANCE = "instance"
IDENTITY_UNRESOLVED = "unresolved"

_EXPLICIT_UNIT_STATUSES = frozenset(
    {
        "explicit",
        "explicit_note_notation",
        "explicit_drawing_declaration",
        "explicit_value_notation",
        "printed_explicit",
    }
)

_MAX_SOURCE_ANCHOR_DISTANCE_PT = 900.0
_SOURCE_ANCHOR_MARGIN_PT = 120.0

# Printed view-kind words are format vocabulary, not engineering semantics. They
# are stripped only from the *end* of a heading so ``7 SNIÐ`` and ``S4`` can be
# compared with a printed callout label without treating a generic word as an
# identity. A callout whose whole label is one of these words is not specific
# enough to resolve a view.
_GENERIC_VIEW_WORDS = frozenset(
    {
        "SNI",
        "SNI\ufffd",
        "SNID",
        "SNIÐ",
        "SNIT",
        "SECTION",
        "SECTIONS",
        "DETAIL",
        "DETAILS",
        "VIEW",
        "VIEWS",
        "PLAN",
        "PLANS",
        "ELEVATION",
        "ELEVATIONS",
        "GRUNNMYND",
        "GRUNNMYNDIR",
        "UTSYN",
        "UTSYNIR",
    }
)
_SCALE_TOKEN_RE = re.compile(r"(?<![\w.])1\s*:\s*\d+(?:[.,]\d+)?(?![\w.])", re.IGNORECASE)
# Dotted labels such as ``1.2`` stay one token; a callout ``1`` must not match
# the first component of ``1.2``.
_TOKEN_RE = re.compile(r"[\w]+(?:[.\-][\w]+)*", re.UNICODE)


def stable_key(*parts: Any) -> str:
    h = hashlib.sha256()
    for part in parts:
        h.update(repr(part).encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()


def _value(row: Any, key: str, default: Any = None) -> Any:
    if row is None:
        return default
    try:
        value = row[key]
    except (KeyError, IndexError, TypeError):
        return default
    return default if value is None else value


def _json_value(row: Any, key: str, default: Any = None) -> Any:
    if isinstance(row, Mapping):
        value = row.get(key, default)
        if value is None:
            alias = key[:-5] if key.endswith("_json") else None
            if alias:
                value = row.get(alias, default)
    else:
        value = _value(row, key, default)
    if value is None:
        return default
    if isinstance(value, (list, dict)):
        return value
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (TypeError, ValueError, json.JSONDecodeError):
            return default
    return default


def _printed_identity_base(identity: Any) -> tuple[str, bool]:
    """Return the printed drawing base and whether its authority is proven.

    GENERALIZATION-4H: the G4G cross-drawing distinction is a claim about two
    *printed* drawings. A filename-suggestion or OCR-only identity is not proof
    of the printed base, and a legacy identity without recorded authority is
    unproven rather than assumed native. An unproven base keeps the revision
    guard fail-closed; it never broadens navigation authority.
    """

    base = norm_identifier(
        _value(identity, "normalized_identifier")
        or _value(identity, "full_identifier")
        or ""
    )
    evidence = _json_value(identity, "evidence_json", {})
    if not isinstance(evidence, Mapping):
        evidence = {}
    authority = str(evidence.get("identifier_authority") or "").strip().lower()
    return base, bool(base) and authority == IDENTITY_AUTHORITY_NATIVE


def normalize_label(text: Any) -> str:
    value = " ".join(str(text or "").replace("\u2013", "-").replace("\u2014", "-").split())
    return value.upper()


def label_tokens(text: Any) -> tuple[str, ...]:
    """Tokens that can be compared as printed labels.

    Hyphenated labels such as ``S1-2`` stay one token: a callout ``2`` must not
    match the second half of an unrelated combined label.
    """

    return tuple(match.group(0).upper() for match in _TOKEN_RE.finditer(normalize_label(text)))


def _box_center(box: Sequence[float]) -> tuple[float, float]:
    return ((float(box[0]) + float(box[2])) / 2.0, (float(box[1]) + float(box[3])) / 2.0)


def _point_in_box(point: tuple[float, float], box: Sequence[float]) -> bool:
    return float(box[0]) <= point[0] <= float(box[2]) and float(box[1]) <= point[1] <= float(box[3])


def _distance(point: tuple[float, float], box: Sequence[float]) -> float:
    cx, cy = _box_center(box)
    return ((point[0] - cx) ** 2 + (point[1] - cy) ** 2) ** 0.5


@dataclass(frozen=True)
class ViewIdentity:
    run_id: str
    page_uid: str
    view_key: str
    view_index: int | None
    heading: str
    scope_kind: str
    scale_status: str
    applicable_scales: tuple[int, ...]
    region_basis: str
    region: tuple[float, float, float, float] | None
    heading_bbox: tuple[float, float, float, float] | None
    drawing_identifier: str | None
    normalized_identifier: str | None
    revision: str | None
    discipline: str | None
    drawing_type: str | None
    drawing_category: str | None
    references: tuple[str, ...] = ()

    @property
    def namespaced_key(self) -> str:
        drawing = self.normalized_identifier or self.page_uid
        return (
            f"run:{self.run_id}/drawing:{drawing}/rev:{self.revision or 'unknown'}"
            f"/page:{self.page_uid}/view:{self.view_key}"
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "namespaced_key": self.namespaced_key,
            "run_id": self.run_id,
            "page_uid": self.page_uid,
            "view_key": self.view_key,
            "view_index": self.view_index,
            "heading": self.heading,
            "scope_kind": self.scope_kind,
            "scale_status": self.scale_status,
            "applicable_scales": list(self.applicable_scales),
            "region_basis": self.region_basis,
            "region": list(self.region) if self.region else None,
            "heading_bbox": list(self.heading_bbox) if self.heading_bbox else None,
            "drawing_identifier": self.drawing_identifier,
            "normalized_identifier": self.normalized_identifier,
            "revision": self.revision,
            "discipline": self.discipline,
            "drawing_type": self.drawing_type,
            "drawing_category": self.drawing_category,
            "printed_reference_labels": list(self.references),
        }


@dataclass(frozen=True)
class SubjectProperty:
    name: str
    value: float
    unit: str | None
    unit_status: str
    value_source: str
    identity_scope: str
    evidence_bbox: tuple[float, float, float, float] | None = None
    annotation_key: str | None = None
    note_binding_supported: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "value": self.value,
            "unit": self.unit,
            "unit_status": self.unit_status,
            "value_source": self.value_source,
            "identity_scope": self.identity_scope,
            "evidence_bbox": list(self.evidence_bbox) if self.evidence_bbox else None,
            "annotation_key": self.annotation_key,
            "note_binding_supported": self.note_binding_supported,
        }


@dataclass(frozen=True)
class SubjectObservation:
    subject_key: str
    page_uid: str
    view_key: str
    view_namespaced_key: str
    element_type: str
    note_text: str
    discipline: str | None
    specialization: str | None
    identity_scope: str
    properties: tuple[SubjectProperty, ...]
    basis: tuple[str, ...]
    bbox: tuple[float, float, float, float] | None
    uncertainty: tuple[str, ...] = ()
    # CORE-Q6 additive, read-time subject semantics. A printed-note subject is
    # identified by its printed note text; a native general-annotation subject
    # additionally carries the engine's value-independent
    # ``(element_identifier, property, direction)`` identity. Neither replaces
    # the other, and neither contains the compared numeric value.
    identity_basis: str = "printed_note_binding"
    subject_identifier: str | None = None
    direction: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "subject_key": self.subject_key,
            "page_uid": self.page_uid,
            "view_key": self.view_key,
            "view_namespaced_key": self.view_namespaced_key,
            "element_type": self.element_type,
            "note_text": self.note_text,
            "discipline": self.discipline,
            "specialization": self.specialization,
            "identity_scope": self.identity_scope,
            "identity_basis": self.identity_basis,
            "subject_identifier": self.subject_identifier,
            "direction": self.direction,
            "properties": [p.to_dict() for p in self.properties],
            "basis": list(self.basis),
            "bbox": list(self.bbox) if self.bbox else None,
            "uncertainty": list(self.uncertainty),
        }


@dataclass(frozen=True)
class TargetViewCandidate:
    view: ViewIdentity
    match_basis: str
    printed_label: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "view": self.view.to_dict(),
            "match_basis": self.match_basis,
            "printed_label": self.printed_label,
        }


@dataclass(frozen=True)
class TargetViewResolution:
    status: str
    basis: str
    reason: str
    target_view: ViewIdentity | None
    candidates: tuple[TargetViewCandidate, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "basis": self.basis,
            "reason": self.reason,
            "target_view": self.target_view.to_dict() if self.target_view else None,
            "candidates": [c.to_dict() for c in self.candidates],
        }


@dataclass(frozen=True)
class ViewReferenceLink:
    link_key: str
    reference_id: int
    reference_type: str
    raw_identifier: str
    normalized_identifier: str
    printed_marker_label: str | None
    marker_kind: str | None
    source_page_uid: str
    source_drawing_identifier: str | None
    source_revision: str | None
    source_view: ViewIdentity | None
    source_view_basis: str
    source_view_alternatives: tuple[ViewIdentity, ...]
    target_page_uid: str | None
    target_drawing_identifier: str | None
    target_revision: str | None
    page_resolution_status: str
    target_candidates: tuple[dict[str, Any], ...]
    target_view_resolution: TargetViewResolution
    relationship_status: str
    relationship_basis: str
    relationship_refusal_reason: str | None
    identity_scope: str
    subject_link_status: str
    target_subjects: tuple[SubjectObservation, ...]
    source_subjects: tuple[SubjectObservation, ...]
    comparison_status: str
    comparison_refusal_reason: str | None
    missing_evidence: tuple[str, ...]
    evidence_bbox: tuple[float, float, float, float] | None
    reciprocal_view_link: bool = False
    reciprocal_page_reference: bool = False
    # Exact printed-callout evidence. ``evidence_bbox`` is the printed
    # reference text (for example the target drawing number); the marker bbox is
    # the printed balloon/bubble label itself. Both are required to highlight
    # the real callout rather than only its text.
    marker_bbox: tuple[float, float, float, float] | None = None
    marker_method: str | None = None
    marker_confidence: float | None = None
    # How the matched target heading is printed. A pure section-marker bubble
    # can legitimately act as the detail label when a title/note and scale are
    # printed in the same band; that is recorded explicitly instead of being
    # silently treated as a formal view title.
    target_heading_kind: str = "unknown"
    target_heading_marker_bbox: tuple[float, float, float, float] | None = None
    # CORE-Q6 additive read-only native-subject evidence. These are *candidate*
    # facts about the resolved source/target views; they are never an admitted
    # binding and never a comparison result. ``native_subject_status`` uses the
    # projection vocabulary above and can never be ``subject_binding_admitted``
    # or ``comparison_admitted``.
    native_source_subjects: tuple[dict[str, Any], ...] = ()
    native_target_subjects: tuple[dict[str, Any], ...] = ()
    native_subject_matches: tuple[dict[str, Any], ...] = ()
    native_subject_status: str = INSUFFICIENT_EVIDENCE
    native_subject_reason: str | None = None
    native_subject_authority: str = NATIVE_SUBJECT_AUTHORITY
    # GENERALIZATION-4F additive read-only source-pointer / stage-F evidence.
    # These describe what the callout's native pointer reaches in the source
    # view and whether the stage-F correspondence is region-level or a full
    # same-instance property correspondence. They are never a comparison.
    stage_f_status: str | None = None
    stage_f_qualified: bool = False
    stage_f_scope: str | None = None
    stage_f_region_admitted: bool = False
    stage_f_correspondence_admitted: bool = False
    stage_f_reason: str | None = None
    source_pointer_status: str | None = None
    source_pointer_region_bbox: tuple[float, float, float, float] | None = None
    source_pointer_component_count: int | None = None
    source_pointer_reason: str | None = None
    # GENERALIZATION-4G: whether the source and target printed identifiers are
    # the same drawing (a revision relationship) or two independent drawings.
    # A revision difference is only a refusal for a same-drawing pair.
    revision_relationship: str = REVISION_RELATION_UNKNOWN
    revision_difference_accepted: bool = False

    @property
    def admitted(self) -> bool:
        return self.relationship_status == VIEW_LINK_ADMITTED

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": VIEW_REFERENCE_VERSION,
            "link_key": self.link_key,
            "reference_id": self.reference_id,
            "reference_type": self.reference_type,
            "raw_identifier": self.raw_identifier,
            "normalized_identifier": self.normalized_identifier,
            "printed_marker_label": self.printed_marker_label,
            "marker_kind": self.marker_kind,
            "source_page_uid": self.source_page_uid,
            "source_drawing_identifier": self.source_drawing_identifier,
            "source_revision": self.source_revision,
            "source_view": self.source_view.to_dict() if self.source_view else None,
            "source_view_basis": self.source_view_basis,
            "source_view_alternatives": [v.to_dict() for v in self.source_view_alternatives],
            "target_page_uid": self.target_page_uid,
            "target_drawing_identifier": self.target_drawing_identifier,
            "target_revision": self.target_revision,
            "page_resolution_status": self.page_resolution_status,
            "target_candidates": list(self.target_candidates),
            "target_view_resolution": self.target_view_resolution.to_dict(),
            "relationship_status": self.relationship_status,
            "relationship_basis": self.relationship_basis,
            "relationship_refusal_reason": self.relationship_refusal_reason,
            "revision_relationship": self.revision_relationship,
            "revision_difference_accepted": self.revision_difference_accepted,
            "identity_scope": self.identity_scope,
            "subject_link_status": self.subject_link_status,
            "target_subjects": [s.to_dict() for s in self.target_subjects],
            "source_subjects": [s.to_dict() for s in self.source_subjects],
            "comparison_status": self.comparison_status,
            "comparison_eligible": self.comparison_status
            == COMPARISON_ADMISSIBLE_TYPE_LEVEL,
            "comparison_admitted": False,
            "comparison_record_written": False,
            "comparison_refusal_reason": self.comparison_refusal_reason,
            "missing_evidence": list(self.missing_evidence),
            "evidence_bbox": list(self.evidence_bbox) if self.evidence_bbox else None,
            "marker_bbox": list(self.marker_bbox) if self.marker_bbox else None,
            "marker_method": self.marker_method,
            "marker_confidence": self.marker_confidence,
            "target_heading_kind": self.target_heading_kind,
            "target_heading_marker_bbox": (
                list(self.target_heading_marker_bbox)
                if self.target_heading_marker_bbox
                else None
            ),
            "reciprocal_view_link": self.reciprocal_view_link,
            "reciprocal_page_reference": self.reciprocal_page_reference,
            # CORE-Q6: a candidate match is not proof that the native comparator
            # admitted anything. ``comparison_admitted`` above stays False.
            "native_subject_evidence_version": NATIVE_SUBJECT_EVIDENCE_VERSION,
            "native_subject_identity_version": (
                VALUE_INDEPENDENT_SUBJECT_IDENTITY_VERSION
            ),
            "native_subject_status": self.native_subject_status,
            "native_subject_reason": self.native_subject_reason,
            "native_subject_authority": self.native_subject_authority,
            "native_source_subjects": list(self.native_source_subjects),
            "native_target_subjects": list(self.native_target_subjects),
            "native_subject_matches": list(self.native_subject_matches),
            # GENERALIZATION-4F: source-pointer localization and stage-F scope.
            # A region/assembly relationship is not a same-instance subject.
            "stage_f": (
                {
                    "status": self.stage_f_status,
                    "qualified": self.stage_f_qualified,
                    "correspondence_scope": self.stage_f_scope,
                    "region_correspondence_admitted": self.stage_f_region_admitted,
                    "correspondence_admitted": self.stage_f_correspondence_admitted,
                    "reason": self.stage_f_reason,
                    "source_pointer": (
                        {
                            "status": self.source_pointer_status,
                            "region_bbox": (
                                list(self.source_pointer_region_bbox)
                                if self.source_pointer_region_bbox
                                else None
                            ),
                            "component_count": self.source_pointer_component_count,
                            "reason": self.source_pointer_reason,
                        }
                        if self.source_pointer_status
                        else None
                    ),
                }
                if self.stage_f_status
                else None
            ),
        }


@dataclass
class ViewReferenceProjection:
    run_id: str
    links: list[ViewReferenceLink] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)
    by_status: dict[str, int] = field(default_factory=dict)
    by_target_view_basis: dict[str, int] = field(default_factory=dict)
    by_marker_kind: dict[str, int] = field(default_factory=dict)
    refusal_reasons: dict[str, int] = field(default_factory=dict)
    evidence_versions: dict[str, Any] = field(default_factory=dict)
    stale_evidence: bool = False
    stale_reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": VIEW_REFERENCE_VERSION,
            "run_id": self.run_id,
            "counts": dict(self.counts),
            "by_status": dict(self.by_status),
            "by_target_view_basis": dict(self.by_target_view_basis),
            "by_marker_kind": dict(self.by_marker_kind),
            "refusal_reasons": dict(self.refusal_reasons),
            "evidence_versions": dict(self.evidence_versions),
            "stale_evidence": self.stale_evidence,
            "stale_reasons": list(self.stale_reasons),
            "links": [link.to_dict() for link in self.links],
        }


def _identity_map(identities: Sequence[Any]) -> dict[str, Any]:
    return {str(_value(row, "page_uid")): row for row in identities}


def view_identities(
    *, run_id: str, views: Sequence[Any], identities: Sequence[Any]
) -> dict[str, list[ViewIdentity]]:
    identity_by_page = _identity_map(identities)
    out: dict[str, list[ViewIdentity]] = {}
    for row in views:
        page_uid = str(_value(row, "page_uid"))
        identity = identity_by_page.get(page_uid)
        heading_bbox = _json_value(row, "heading_bbox_json")
        region = _json_value(row, "region_json")
        references = _json_value(row, "references_json") or []
        out.setdefault(page_uid, []).append(
            ViewIdentity(
                run_id=run_id,
                page_uid=page_uid,
                view_key=str(_value(row, "view_key")),
                view_index=_value(row, "view_index"),
                heading=str(_value(row, "heading") or ""),
                scope_kind=str(_value(row, "scope_kind") or ""),
                scale_status=str(_value(row, "scale_status") or ""),
                applicable_scales=tuple(
                    int(v) for v in (_json_value(row, "applicable_scales_json") or [])
                ),
                region_basis=str(_value(row, "region_basis") or ""),
                region=tuple(float(v) for v in region) if region else None,
                heading_bbox=tuple(float(v) for v in heading_bbox) if heading_bbox else None,
                drawing_identifier=_value(identity, "full_identifier") if identity else None,
                normalized_identifier=(
                    _value(identity, "normalized_identifier") if identity else None
                ),
                revision=_value(identity, "revision_issue") if identity else None,
                discipline=_value(identity, "discipline") if identity else None,
                drawing_type=_value(identity, "drawing_type") if identity else None,
                drawing_category=_value(identity, "drawing_category") if identity else None,
                references=tuple(str(v) for v in references if v),
            )
        )
    for values in out.values():
        values.sort(key=lambda v: (v.view_index if v.view_index is not None else 0, v.view_key))
    return out


def _local_callout_source_view(
    views: Sequence[ViewIdentity],
    marker_label: Any,
    target_view: ViewIdentity | None,
) -> tuple[ViewIdentity | None, str]:
    """Resolve a local detail callout's source view from printed labels.

    A detail label ``F.3`` names a detail inside the ``F`` view. The parent
    label is printed evidence, not layout proximity. If the parent label is not
    uniquely printed, the source view stays unresolved; the caller then falls
    back to the existing region/declaration-anchor rule.
    """

    parent = re.split(r"[.\-]", normalize_label(marker_label).strip())[0]
    if not parent or not parent.isalnum():
        return None, "printed_callout_parent_view_label_unavailable"
    matches = [
        view
        for view in views
        if parent in _heading_label_tokens(view)
        and (target_view is None or view.namespaced_key != target_view.namespaced_key)
    ]
    if len(matches) == 1:
        return matches[0], "printed_callout_parent_view_label"
    if len(matches) > 1:
        return None, "printed_callout_parent_view_label_ambiguous"
    return None, "printed_callout_parent_view_label_absent"


def assign_source_view(
    views: Sequence[ViewIdentity], box: Sequence[float] | None
) -> tuple[ViewIdentity | None, str, tuple[ViewIdentity, ...]]:
    """Assign a printed source callout to a view without distance-only guessing.

    A page-scope view is authoritative. A closed view region containing the
    callout is authoritative. A declaration anchor is used only when it is
    uniquely nearer than every other view's anchor by a clear margin.
    """

    if not box:
        return None, SOURCE_VIEW_UNRESOLVED, ()
    ordered = list(views)
    if not ordered:
        return None, SOURCE_VIEW_UNRESOLVED, ()
    page_scope = [
        v
        for v in ordered
        if v.region_basis == "identity_scale_page_scope"
        or v.region_basis.startswith("page_scope")
    ]
    if len(page_scope) == 1:
        return page_scope[0], SOURCE_VIEW_PAGE_SCOPE, ()
    if len(page_scope) > 1:
        return None, SOURCE_VIEW_UNRESOLVED, tuple(page_scope)

    center = _box_center(box)
    containing = [
        v
        for v in ordered
        if v.region
        and v.region_basis == "closed_frame"
        and _point_in_box(center, v.region)
    ]
    if containing:
        containing.sort(key=lambda v: (v.region[2] - v.region[0]) * (v.region[3] - v.region[1]))
        if len(containing) > 1:
            first = (containing[0].region[2] - containing[0].region[0]) * (
                containing[0].region[3] - containing[0].region[1]
            )
            second = (containing[1].region[2] - containing[1].region[0]) * (
                containing[1].region[3] - containing[1].region[1]
            )
            if second <= first * 1.05 + 1.0:
                return None, SOURCE_VIEW_UNRESOLVED, tuple(containing)
        return containing[0], "closed_frame_contains_callout", tuple(containing[1:])

    # Only a printed declaration anchor is a legitimate fallback. A closed
    # frame that does not contain the callout is not "near enough" evidence,
    # and no view region is invented from proximity.
    anchors = [v for v in ordered if v.region_basis == "declaration_anchor" and v.region]
    if not anchors:
        return None, SOURCE_VIEW_UNRESOLVED, ()
    distances = sorted((_distance(center, v.region), v) for v in anchors)
    nearest_distance, nearest = distances[0]
    if nearest_distance > _MAX_SOURCE_ANCHOR_DISTANCE_PT:
        return None, SOURCE_VIEW_UNRESOLVED, tuple(v for _, v in distances[:3])
    if len(distances) > 1:
        second_distance = distances[1][0]
        if second_distance <= max(nearest_distance * 2.0, nearest_distance + _SOURCE_ANCHOR_MARGIN_PT):
            return None, SOURCE_VIEW_UNRESOLVED, tuple(v for _, v in distances[:3])
    return nearest, SOURCE_VIEW_DECLARATION_ANCHOR, ()


def _heading_label_tokens(view: ViewIdentity) -> tuple[str, ...]:
    """Tokens of the printed heading after removing scale and view-kind words.

    Only the heading is used for admission. A view's cross-reference list may
    mention a label, but a mention is not proof that the view *is* the printed
    target of the callout.
    """

    cleaned = _SCALE_TOKEN_RE.sub(" ", normalize_label(view.heading))
    tokens = label_tokens(cleaned)
    out: list[str] = []
    for token in tokens:
        parts = token.split("-")
        while len(parts) > 1 and parts[-1] in _GENERIC_VIEW_WORDS:
            parts.pop()
        value = "-".join(parts)
        if value and value not in _GENERIC_VIEW_WORDS:
            out.append(value)
    return tuple(out)


def _is_generic_label(label: Any) -> bool:
    tokens = label_tokens(label)
    return not tokens or all(token in _GENERIC_VIEW_WORDS for token in tokens)


def resolve_target_view(
    views: Sequence[ViewIdentity], marker_label: Any
) -> TargetViewResolution:
    """Resolve a printed callout label to exactly one printed target view.

    The target page's own printed heading is the only evidence used. A label
    must equal the complete heading label (apart from an optional generic
    view-kind word such as ``SNIÐ``). Scale, dimension values, proximity,
    cross-reference-list mentions or "the only view on the page" are never
    fallbacks.
    """

    tokens = label_tokens(marker_label)
    if _is_generic_label(marker_label):
        return TargetViewResolution(
            TARGET_VIEW_NOT_APPLICABLE,
            "no_specific_printed_callout_label",
            "the printed callout label is absent or is only a generic view-kind word",
            None,
        )
    wanted = tuple(tokens)
    candidates: list[TargetViewCandidate] = []
    for view in views:
        heading_tokens = _heading_label_tokens(view)
        if heading_tokens == wanted:
            candidates.append(
                TargetViewCandidate(
                    view=view,
                    match_basis="printed_heading_label_exact",
                    printed_label=view.heading,
                )
            )
    if len(candidates) == 1:
        return TargetViewResolution(
            RESOLVED_UNIQUE,
            TARGET_VIEW_EXPLICIT_LABEL,
            f"printed callout label {normalize_label(marker_label)!r} equals exactly one printed target view heading",
            candidates[0].view,
            tuple(candidates),
        )
    if len(candidates) > 1:
        return TargetViewResolution(
            AMBIGUOUS,
            TARGET_VIEW_AMBIGUOUS,
            f"printed callout label {normalize_label(marker_label)!r} equals {len(candidates)} printed target view headings",
            None,
            tuple(candidates),
        )
    return TargetViewResolution(
        TARGET_VIEW_UNRESOLVED,
        TARGET_VIEW_MISSING,
        f"no printed target view heading equals callout label {normalize_label(marker_label)!r}",
        None,
    )


def _annotation_bbox(row: Any) -> tuple[float, float, float, float] | None:
    box = _value(row, "text_bbox")
    if not box:
        box = _json_value(row, "text_bbox_json")
    if not box:
        return None
    try:
        return tuple(float(v) for v in box)  # type: ignore[return-value]
    except (TypeError, ValueError):
        return None


def subject_observations_from_annotations(
    views_by_page: Mapping[str, Sequence[ViewIdentity]],
    annotations: Sequence[Any],
) -> list[SubjectObservation]:
    """Build type-level subjects only from supported printed-note bindings."""

    grouped: dict[tuple[str, str, str, str], list[Any]] = {}
    for row in annotations:
        if str(_value(row, "property_status") or "") != "type_level_note_binding":
            continue
        view_key = _value(row, "view_key")
        if not view_key:
            continue
        note = _json_value(row, "note_binding_json") or {}
        note_text = str(note.get("note_text") or "")
        element_type = str(_value(row, "element_type") or note.get("element_type") or "unresolved")
        page_uid = str(_value(row, "page_uid"))
        grouped.setdefault((page_uid, str(view_key), note_text, element_type), []).append(row)

    view_lookup = {
        (view.page_uid, view.view_key): view
        for values in views_by_page.values()
        for view in values
    }
    out: list[SubjectObservation] = []
    for (page_uid, view_key, note_text, element_type), rows in grouped.items():
        view = view_lookup.get((page_uid, view_key))
        if view is None:
            continue
        properties: list[SubjectProperty] = []
        for row in rows:
            name = str(_value(row, "property_name") or "")
            if not name:
                continue
            unit = _value(row, "printed_unit")
            properties.append(
                SubjectProperty(
                    name=name,
                    value=float(_value(row, "printed_value") or 0.0),
                    unit=str(unit) if unit else None,
                    unit_status=str(_value(row, "unit_status") or "unresolved"),
                    value_source="printed_dimension_with_note_binding",
                    identity_scope=str(_value(row, "identity_scope") or IDENTITY_TYPE),
                    evidence_bbox=_annotation_bbox(row),
                    annotation_key=_value(row, "annotation_key"),
                    note_binding_supported=True,
                )
            )
        if not properties:
            continue
        note = _json_value(rows[0], "note_binding_json") or {}
        bbox = note.get("note_bbox")
        subject_key = stable_key(
            "subject",
            view.namespaced_key,
            element_type,
            normalize_label(note_text),
            sorted((p.name, p.value, p.unit) for p in properties),
        )
        out.append(
            SubjectObservation(
                subject_key=subject_key,
                page_uid=page_uid,
                view_key=view_key,
                view_namespaced_key=view.namespaced_key,
                element_type=element_type,
                note_text=note_text,
                discipline=str(note.get("discipline") or "") or None,
                specialization=str(note.get("specialization") or "") or None,
                identity_scope=str(_value(rows[0], "identity_scope") or IDENTITY_TYPE),
                properties=tuple(properties),
                basis=("supported_printed_note_binding",),
                bbox=tuple(float(v) for v in bbox) if bbox else None,
                uncertainty=(),
            )
        )
    return out


def subject_observations_from_stage_e(
    views_by_page: Mapping[str, Sequence[ViewIdentity]],
    annotations: Sequence[Any],
) -> list[SubjectObservation]:
    """Read-only projection of admitted stage-E component instances.

    This is the same evidence the stage-F binder consumes. It is grouped by the
    view-scoped component-instance key, so two unrelated components that share a
    material designation such as ``Flatstál t=6mm`` never collapse into one
    subject. It never admits a comparison by itself.
    """

    view_lookup = {
        (view.page_uid, view.view_key): view
        for values in views_by_page.values()
        for view in values
    }
    grouped: dict[tuple[str, str, str], list[Any]] = {}
    for row in annotations:
        view_key = _value(row, "view_key")
        if not view_key:
            continue
        raw_evidence = _value(row, "evidence")
        if isinstance(raw_evidence, str):
            try:
                evidence = json.loads(raw_evidence or "{}")
            except (TypeError, ValueError, json.JSONDecodeError):
                continue
        elif isinstance(raw_evidence, Mapping):
            evidence = dict(raw_evidence)
        else:
            raw_json = _value(row, "evidence_json")
            try:
                evidence = json.loads(raw_json or "{}")
            except (TypeError, ValueError, json.JSONDecodeError):
                continue
        if not isinstance(evidence, dict):
            continue
        subject = evidence.get("geometric_subject") or {}
        if str(subject.get("highest_stage") or "") not in {"E", "F"}:
            continue
        semantic = subject.get("semantic_subject") or {}
        if not isinstance(semantic, dict) or not semantic.get("value_independent"):
            continue
        if str(semantic.get("category") or "") != "leader_bound_component_extent":
            continue
        instance_key = str(
            semantic.get("component_instance_key")
            or semantic.get("identity_key")
            or _value(row, "annotation_key")
            or ""
        )
        if not instance_key:
            continue
        page_uid = str(_value(row, "page_uid"))
        grouped.setdefault((page_uid, str(view_key), instance_key), []).append(row)

    out: list[SubjectObservation] = []
    for (page_uid, view_key, instance_key), rows in sorted(grouped.items()):
        view = view_lookup.get((page_uid, view_key))
        if view is None:
            continue
        first_evidence = _value(rows[0], "evidence")
        if isinstance(first_evidence, str):
            evidence = json.loads(first_evidence or "{}")
        elif isinstance(first_evidence, Mapping):
            evidence = dict(first_evidence)
        else:
            evidence = json.loads(_value(rows[0], "evidence_json") or "{}")
        subject = evidence.get("geometric_subject") or {}
        semantic = subject.get("semantic_subject") or {}
        association = (
            (subject.get("geometric_subject") or {}).get("association") or {}
            if isinstance(subject.get("geometric_subject"), dict)
            else {}
        )
        properties: list[SubjectProperty] = []
        boxes: list[Sequence[float]] = []
        for row in rows:
            name = str(_value(row, "property_name") or "")
            if not name:
                continue
            box = _annotation_bbox(row)
            if box:
                boxes.append(box)
            printed_unit = _value(row, "printed_unit")
            unit_status = str(_value(row, "unit_status") or "unresolved")
            unit = (
                str(printed_unit).strip()
                if printed_unit
                else (
                    "mm"
                    if unit_status == "inferred_construction_mm_convention"
                    else None
                )
            )
            properties.append(
                SubjectProperty(
                    name=name,
                    value=float(_value(row, "printed_value") or 0.0),
                    unit=unit,
                    unit_status=unit_status,
                    value_source="stage_e_leader_component_extent",
                    identity_scope="view_component_instance",
                    evidence_bbox=box,
                    annotation_key=_value(row, "annotation_key"),
                    note_binding_supported=False,
                )
            )
        if not properties:
            continue
        footprint = association.get("footprint")
        bbox = (
            tuple(float(value) for value in footprint)
            if isinstance(footprint, Sequence) and len(footprint) == 4
            else (
                (
                    min(box[0] for box in boxes),
                    min(box[1] for box in boxes),
                    max(box[2] for box in boxes),
                    max(box[3] for box in boxes),
                )
                if boxes
                else None
            )
        )
        out.append(
            SubjectObservation(
                subject_key=stable_key(
                    "stage-e-subject", view.namespaced_key, instance_key
                ),
                page_uid=page_uid,
                view_key=view_key,
                view_namespaced_key=view.namespaced_key,
                element_type="component_designation",
                note_text=str(semantic.get("type_label") or semantic.get("identifier") or ""),
                discipline=None,
                specialization="leader_connected_component",
                identity_scope="view_component_instance",
                properties=tuple(properties),
                basis=(
                    "printed_leader_connected_component_designation",
                    "closed_footprint",
                    "stage_e",
                ),
                bbox=bbox,
                uncertainty=(
                    "local type-level component designation; not a physical-instance claim",
                ),
                identity_basis="leader_bound_component_designation+footprint",
                subject_identifier=str(semantic.get("identifier") or "") or None,
                direction=str(semantic.get("direction") or "") or None,
            )
        )
    out.sort(key=lambda item: (item.page_uid, item.view_key, item.subject_key))
    return out


def subject_observations_from_notes(
    views_by_page: Mapping[str, Sequence[ViewIdentity]],
    notes: Sequence[Mapping[str, Any]],
) -> list[SubjectObservation]:
    """Normalize explicit domain-specialized printed notes into common subjects."""

    view_lookup = {
        (view.page_uid, view.view_key): view
        for values in views_by_page.values()
        for view in values
    }
    out: list[SubjectObservation] = []
    for note in notes:
        page_uid = str(note.get("page_uid") or "")
        view_key = note.get("view_key")
        if not page_uid or not view_key:
            continue
        view = view_lookup.get((page_uid, str(view_key)))
        if view is None:
            continue
        properties: list[SubjectProperty] = []
        width = note.get("width_mm")
        height = note.get("height_mm")
        unit = str(note.get("unit") or "mm")
        if width is not None:
            properties.append(
                SubjectProperty(
                    name="cross_section_width",
                    value=float(width),
                    unit=unit,
                    unit_status=str(note.get("unit_status") or "explicit_note_notation"),
                    value_source="printed_size_note",
                    identity_scope=IDENTITY_TYPE,
                    evidence_bbox=tuple(note.get("bbox") or ()) or None,
                    note_binding_supported=False,
                )
            )
        if height is not None:
            properties.append(
                SubjectProperty(
                    name="cross_section_depth",
                    value=float(height),
                    unit=unit,
                    unit_status=str(note.get("unit_status") or "explicit_note_notation"),
                    value_source="printed_size_note",
                    identity_scope=IDENTITY_TYPE,
                    evidence_bbox=tuple(note.get("bbox") or ()) or None,
                    note_binding_supported=False,
                )
            )
        if not properties:
            continue
        text = str(note.get("text") or "")
        element_type = str(note.get("element_type") or "unresolved")
        subject_key = stable_key(
            "subject",
            view.namespaced_key,
            element_type,
            normalize_label(text),
            sorted((p.name, p.value, p.unit) for p in properties),
        )
        out.append(
            SubjectObservation(
                subject_key=subject_key,
                page_uid=page_uid,
                view_key=str(view_key),
                view_namespaced_key=view.namespaced_key,
                element_type=element_type,
                note_text=text,
                discipline=note.get("discipline"),
                specialization=note.get("specialization"),
                identity_scope=str(note.get("identity_scope") or IDENTITY_TYPE),
                properties=tuple(properties),
                basis=(str(note.get("basis") or "printed_size_note"),),
                bbox=tuple(note.get("bbox") or ()) or None,
                uncertainty=tuple(note.get("uncertainty") or ()),
            )
        )
    return out


def _subject_signature(subject: SubjectObservation) -> tuple:
    """Value-independent printed-subject identity used by the note gate.

    CORE-Q6: the compared numeric value is deliberately excluded. The production
    comparator identifies a subject by ``(explicit printed mark, property,
    direction)`` and never by the measured value; a projection that changed its
    subject signature when only the value changed could not describe the same
    engineering evidence. The printed note text remains part of a *note-bound*
    subject's identity because it is the printed subject label, not the compared
    value.
    """

    return (
        subject.identity_basis,
        subject.element_type,
        normalize_label(subject.note_text),
        tuple(sorted((p.name, p.unit) for p in subject.properties)),
    )


def _observation_field(observation: Any, name: str, default: Any = None) -> Any:
    if isinstance(observation, Mapping):
        value = observation.get(name, default)
    else:
        value = getattr(observation, name, default)
    return default if value is None else value


def _native_subject_identity(subject: SubjectObservation) -> tuple[str, str, str]:
    """Value-independent identity, normalised like ``dimension_subject``.

    ``skill_dimension.dimension_subject`` returns
    ``(norm_identifier(element_identifier), norm_identifier(property_name),
    direction)``. Reusing it (and the same ``norm_identifier``) is required so
    the projection and the comparator cannot disagree about subject identity.
    """

    property_name = subject.properties[0].name if subject.properties else ""
    return (
        norm_identifier(str(subject.subject_identifier or "")),
        norm_identifier(property_name),
        str(subject.direction or ""),
    )


def subject_observations_from_native(
    views_by_page: Mapping[str, Sequence[ViewIdentity]],
    observations: Sequence[Any],
) -> list[SubjectObservation]:
    """Project admitted native geometry subjects into read-time evidence.

    Only the *already admitted* production adapter output
    (:func:`bim_engine.skill_dimension.general_annotation_dimensions`) is
    accepted: an explicit ``TYPELEVEL:`` printed-mark subject with a persisted
    ``view_key``, a property and a direction. The numeric value is carried as
    evidence, never as identity. A subject whose persisted view is not a real
    detected view is dropped (fail closed); no view is inferred from proximity.
    """

    from .skill_dimension import DIM_BASIS_NATIVE_GENERAL_ANNOTATION

    view_lookup = {
        (view.page_uid, view.view_key): view
        for values in views_by_page.values()
        for view in values
    }
    out: list[SubjectObservation] = []
    for observation in observations:
        page_uid = str(_observation_field(observation, "page_uid") or "")
        view_key = str(_observation_field(observation, "view_key") or "")
        if not page_uid or not view_key:
            continue
        view = view_lookup.get((page_uid, view_key))
        if view is None:
            continue
        if str(_observation_field(observation, "basis") or "") != (
            DIM_BASIS_NATIVE_GENERAL_ANNOTATION
        ):
            continue
        element_identifier = str(
            _observation_field(observation, "element_identifier") or ""
        )
        property_name = str(_observation_field(observation, "property_name") or "")
        direction = str(_observation_field(observation, "direction") or "")
        if not element_identifier.startswith(TYPE_LEVEL_SUBJECT_PREFIX):
            # The view-reference projection is type-level by contract. An
            # instance-scoped identifier is not projected as a type subject.
            continue
        if not property_name or not direction:
            continue
        try:
            value = float(_observation_field(observation, "value"))
        except (TypeError, ValueError):
            continue
        geometry = _observation_field(observation, "evidence_geometry") or {}
        if not isinstance(geometry, Mapping):
            geometry = {}
        text_bbox = geometry.get("text_bbox")
        try:
            evidence_bbox = (
                tuple(float(v) for v in text_bbox) if text_bbox else None
            )
        except (TypeError, ValueError):
            evidence_bbox = None
        unit = _observation_field(observation, "unit")
        out.append(
            SubjectObservation(
                subject_key=stable_key(
                    "native-subject",
                    NATIVE_SUBJECT_EVIDENCE_VERSION,
                    view.namespaced_key,
                    element_identifier,
                    property_name,
                    direction,
                ),
                page_uid=page_uid,
                view_key=view_key,
                view_namespaced_key=view.namespaced_key,
                element_type=str(
                    _observation_field(observation, "element_type") or "marked_element"
                ),
                note_text="",
                discipline=None,
                specialization=None,
                identity_scope=IDENTITY_TYPE,
                properties=(
                    SubjectProperty(
                        name=property_name,
                        value=value,
                        unit=str(unit) if unit else None,
                        unit_status=str(
                            _observation_field(observation, "unit_basis") or ""
                        ),
                        value_source="native_general_annotation",
                        identity_scope=IDENTITY_TYPE,
                        evidence_bbox=evidence_bbox,
                        annotation_key=geometry.get("annotation_key"),
                        note_binding_supported=False,
                    ),
                ),
                basis=(str(_observation_field(observation, "basis") or ""),),
                bbox=evidence_bbox,
                uncertainty=(),
                identity_basis="native_general_annotation",
                subject_identifier=element_identifier,
                direction=direction,
            )
        )
    return out


def _native_subject_evidence(
    subject: SubjectObservation,
) -> dict[str, Any]:
    identity = _native_subject_identity(subject)
    prop = subject.properties[0] if subject.properties else None
    return {
        "identity_version": VALUE_INDEPENDENT_SUBJECT_IDENTITY_VERSION,
        "subject_identity": list(identity),
        "element_identifier": subject.subject_identifier,
        "property_name": prop.name if prop else None,
        "direction": subject.direction,
        "value": prop.value if prop else None,
        "unit": prop.unit if prop else None,
        "unit_basis": prop.unit_status if prop else None,
        "identity_scope": subject.identity_scope,
        "identity_basis": subject.identity_basis,
        "basis": list(subject.basis),
        "page_uid": subject.page_uid,
        "view_key": subject.view_key,
        "view_namespaced_key": subject.view_namespaced_key,
        "annotation_key": prop.annotation_key if prop else None,
        "evidence_bbox": list(prop.evidence_bbox) if prop and prop.evidence_bbox else None,
    }


def _native_subject_match(
    source: SubjectObservation, target: SubjectObservation
) -> dict[str, Any]:
    source_prop = source.properties[0] if source.properties else None
    target_prop = target.properties[0] if target.properties else None
    same_unit = bool(
        source_prop is not None
        and target_prop is not None
        and source_prop.unit
        and source_prop.unit == target_prop.unit
    )
    values_equal = (
        abs(float(source_prop.value) - float(target_prop.value)) <= 1e-9
        if same_unit
        else None
    )
    return {
        "identity_version": VALUE_INDEPENDENT_SUBJECT_IDENTITY_VERSION,
        "subject_identity": list(_native_subject_identity(source)),
        "source": _native_subject_evidence(source),
        "target": _native_subject_evidence(target),
        # A plain diagnostic projection of the two printed values. It is not a
        # comparison result, not an admission and never a finding. Across
        # different or missing units the projection does not claim equality.
        "values_equal": values_equal,
        "value_relation_basis": (
            "same_explicit_unit" if same_unit else "unit_not_comparable"
        ),
        "authority": NATIVE_SUBJECT_AUTHORITY,
        "is_engineering_finding": False,
    }


def _property_gate(
    *,
    source_view: ViewIdentity | None,
    target_view: ViewIdentity | None,
    source_subjects: Sequence[SubjectObservation],
    target_subjects: Sequence[SubjectObservation],
) -> tuple[str, str | None, tuple[str, ...]]:
    if target_view is None:
        return COMPARISON_NOT_ATTEMPTED, None, ("target view is not resolved",)
    if not target_subjects:
        return (
            COMPARISON_NOT_ATTEMPTED,
            None,
            ("target view has no source-grounded engineering subject/property",),
        )
    if source_view is None:
        return (
            COMPARISON_REFUSED,
            "source view is not resolved; no source engineering subject can be associated with the callout",
            ("source view identity",),
        )
    if not source_subjects:
        return (
            COMPARISON_REFUSED,
            "the callout is only a view reference; the source view does not independently identify an engineering subject/property, so no property comparison is admitted",
            (
                "source engineering subject identity",
                "independent source property observation",
            ),
        )
    matched: list[tuple[SubjectObservation, SubjectObservation]] = []
    for source_subject in source_subjects:
        source_sig = _subject_signature(source_subject)
        for target_subject in target_subjects:
            if _subject_signature(target_subject) == source_sig:
                matched.append((source_subject, target_subject))
    if not matched:
        return (
            COMPARISON_REFUSED,
            "source and target views do not carry the same explicit engineering subject/property signature",
            ("matching explicit type-level subject signature",),
        )
    matched_subjects = [subject for pair in matched for subject in pair]
    if any(subject.identity_scope != IDENTITY_TYPE for subject in matched_subjects):
        return (
            COMPARISON_REFUSED,
            "the matched subject is not explicitly type-level; instance identity is not established",
            ("type-level identity scope on both sides",),
        )
    matched_properties = [prop for subject in matched_subjects for prop in subject.properties]
    source_supported = all(
        any(prop.note_binding_supported for prop in source_subject.properties)
        for source_subject, _ in matched
    )
    any_supported = any(prop.note_binding_supported for prop in matched_properties)
    if not any_supported:
        return (
            COMPARISON_REFUSED,
            "the matching subject appears only as a printed note; at least one side lacks an independently supported property observation",
            ("independently supported property observation on at least one side",),
        )
    if not source_supported:
        return (
            COMPARISON_REFUSED,
            "the source property is not independently supported; a matching target note is not source identity evidence",
            ("independent source property observation",),
        )
    if any(
        prop.unit is None or prop.unit_status not in _EXPLICIT_UNIT_STATUSES
        for prop in matched_properties
    ):
        return (
            COMPARISON_REFUSED,
            "the matched properties do not all have an explicit printed unit basis",
            ("explicit unit basis on every matched property",),
        )
    if source_view.revision and target_view.revision:
        if source_view.revision.strip().upper() != target_view.revision.strip().upper():
            return (
                COMPARISON_REFUSED,
                "source and target revisions differ; revision compatibility is not established",
                ("revision compatibility",),
            )
    else:
        return (
            COMPARISON_REFUSED,
            "revision identity is not explicit on both sides",
            ("explicit revision on both sides",),
        )
    units = {prop.unit for prop in matched_properties if prop.unit}
    if len(units) != 1:
        return (
            COMPARISON_REFUSED,
            "property units are not identical and explicit on both sides",
            ("consistent explicit unit",),
        )
    return COMPARISON_ADMISSIBLE_TYPE_LEVEL, None, ()


def _marker_at_heading(
    markers_by_page: Mapping[str, Sequence[Any]],
    page_uid: str | None,
    heading_bbox: tuple[float, float, float, float] | None,
) -> Any | None:
    if not page_uid or not heading_bbox:
        return None
    for marker in markers_by_page.get(str(page_uid), ()):
        coords = (marker["x0"], marker["y0"], marker["x1"], marker["y1"])
        if any(value is None for value in coords):
            continue
        box = tuple(float(value) for value in coords)
        # A pure marker heading is the *whole* printed heading, not a small
        # marker inside a wider "3 SNIÐ" label. Compare all four edges with a
        # small tolerance so a 3 pt extraction offset is not mistaken for a
        # different heading kind.
        if all(abs(box[i] - heading_bbox[i]) <= 5.0 for i in range(4)):
            return marker
    return None


def _subject_near_heading(
    subject: Any,
    heading_bbox: tuple[float, float, float, float] | None,
    *,
    max_right_gap_pt: float = 260.0,
    max_vertical_gap_pt: float = 24.0,
) -> bool:
    """True when a printed subject note is in the heading's own printed band.

    This is an adjacency test, not a view-membership test. A far note that the
    note provider attached to the same view must not turn a bare callout
    balloon into a local detail heading.
    """

    bbox = getattr(subject, "bbox", None)
    if not heading_bbox or not bbox:
        return False
    if any(value is None for value in bbox):
        return False
    horizontal = max(
        float(bbox[0]) - float(heading_bbox[2]),
        float(heading_bbox[0]) - float(bbox[2]),
        0.0,
    )
    vertical = max(
        float(bbox[1]) - float(heading_bbox[3]),
        float(heading_bbox[1]) - float(bbox[3]),
        0.0,
    )
    # The note must begin to the right of (or overlap) the heading and sit on
    # the same printed band. A note far to the left is not the label band.
    return (
        horizontal <= max_right_gap_pt
        and vertical <= max_vertical_gap_pt
        and float(bbox[2]) >= float(heading_bbox[0]) - 2.0
    )


def _target_candidates_for(
    reference_id: int,
    candidates_by_reference: Mapping[int, Sequence[Any]],
    identity_by_page: Mapping[str, Any],
) -> tuple[dict[str, Any], ...]:
    out: list[dict[str, Any]] = []
    for row in candidates_by_reference.get(reference_id, ()):
        page_uid = str(_value(row, "target_page_uid") or "")
        identity = identity_by_page.get(page_uid)
        out.append(
            {
                "target_page_uid": page_uid or None,
                "target_drawing_identifier": _value(identity, "full_identifier") if identity else None,
                "match_kind": _value(row, "match_kind"),
                "match_score": _value(row, "match_score"),
                "evidence": _value(row, "evidence"),
            }
        )
    return tuple(out)


def _stage_f_index(
    annotations: Sequence[Any],
) -> dict[tuple[str, str, str, str], dict[str, Any]]:
    """Index persisted stage-F callout evidence by page/source/target/label.

    The stage-F payload is persisted inside each target annotation's
    ``geometric_subject`` evidence by the annotation detector. This read-only
    index lets the view-reference projection surface what the callout pointer
    actually localized without re-running detection or guessing.
    """

    index: dict[tuple[str, str, str, str], dict[str, Any]] = {}
    for annotation in annotations or ():
        # ``Database.get_dimension_annotations`` returns the decoded ``evidence``
        # object; a raw SQL row exposes ``evidence_json`` instead. Accept both.
        evidence = _value(annotation, "evidence")
        if evidence is None:
            evidence = _json_value(annotation, "evidence_json")
        if not isinstance(evidence, Mapping):
            continue
        subject = evidence.get("geometric_subject")
        if not isinstance(subject, Mapping):
            continue
        payload = subject.get("cross_view_correspondence")
        if not isinstance(payload, Mapping):
            continue
        relationship = payload.get("view_relationship")
        if not isinstance(relationship, Mapping):
            continue
        source = str(relationship.get("source_view_key") or "")
        target = str(relationship.get("target_view_key") or "")
        label = normalize_label(relationship.get("label") or "")
        page_uid = str(_value(annotation, "page_uid") or "")
        if source and target and label:
            index[(page_uid, source, target, label)] = dict(payload)
    return index


def build_view_reference_projection(
    *,
    run_id: str,
    references: Sequence[Any],
    views: Sequence[Any],
    identities: Sequence[Any],
    annotations: Sequence[Any] = (),
    note_observations: Sequence[Mapping[str, Any]] = (),
    native_observations: Sequence[Any] = (),
    target_candidates: Mapping[int, Sequence[Any]] | None = None,
    markers: Sequence[Any] = (),
    index_rule_version: str | None = None,
    require_current_versions: bool = False,
) -> ViewReferenceProjection:
    views_by_page = view_identities(run_id=run_id, views=views, identities=identities)
    stage_f_index = _stage_f_index(annotations)
    markers_by_page: dict[str, list[Any]] = {}
    for marker in markers:
        markers_by_page.setdefault(str(marker["page_uid"]), []).append(marker)
    view_version_values = [str(_value(view, "detection_version") or "") for view in views]
    annotation_version_values = [
        str(_value(annotation, "extractor_version") or "") for annotation in annotations
    ]
    reference_versions = sorted(
        {str(_value(reference, "rule_version") or "") for reference in references}
    )
    marker_versions = sorted(
        {str(_value(marker, "rule_version") or "") for marker in markers}
    )
    view_versions = sorted({value for value in view_version_values if value})
    annotation_versions = sorted(
        {value for value in annotation_version_values if value}
    )
    stale_reasons: list[str] = []
    if index_rule_version and index_rule_version != INDEX_RULE_VERSION:
        stale_reasons.append(
            f"index rule {index_rule_version} != current {INDEX_RULE_VERSION}"
        )
    if require_current_versions and not index_rule_version:
        stale_reasons.append("index rule version missing")
    if require_current_versions and views:
        if not view_versions or any(
            value != VIEW_DETECTION_VERSION for value in view_version_values
        ):
            stale_reasons.append(
                "view detection "
                + (", ".join(view_versions) or "missing")
                + f" != current {VIEW_DETECTION_VERSION}"
            )
    elif any(version != VIEW_DETECTION_VERSION for version in view_versions):
        stale_reasons.append(
            "view detection "
            + ", ".join(view_versions)
            + f" != current {VIEW_DETECTION_VERSION}"
        )
    if require_current_versions and annotations:
        if not annotation_versions or any(
            value != DIMENSION_ANNOTATION_VERSION
            for value in annotation_version_values
        ):
            stale_reasons.append(
                "dimension annotations "
                + (", ".join(annotation_versions) or "missing")
                + f" != current {DIMENSION_ANNOTATION_VERSION}"
            )
    elif any(version != DIMENSION_ANNOTATION_VERSION for version in annotation_versions):
        stale_reasons.append(
            "dimension annotations "
            + ", ".join(annotation_versions)
            + f" != current {DIMENSION_ANNOTATION_VERSION}"
        )
    if require_current_versions and references:
        if not reference_versions or any(
            version != INDEX_RULE_VERSION for version in reference_versions
        ):
            stale_reasons.append(
                "reference rule "
                + (", ".join(reference_versions) or "missing")
                + f" != current {INDEX_RULE_VERSION}"
            )
    if require_current_versions and markers:
        if not marker_versions or any(
            version != INDEX_RULE_VERSION for version in marker_versions
        ):
            stale_reasons.append(
                "marker rule "
                + (", ".join(marker_versions) or "missing")
                + f" != current {INDEX_RULE_VERSION}"
            )
    evidence_versions = {
        "index_rule": index_rule_version,
        "view_detection": view_versions,
        "dimension_annotation": annotation_versions,
        "reference_rule": reference_versions,
        "marker_rule": marker_versions,
        "current_index_rule": INDEX_RULE_VERSION,
        "current_view_detection": VIEW_DETECTION_VERSION,
        "current_dimension_annotation": DIMENSION_ANNOTATION_VERSION,
        "native_subject_evidence": NATIVE_SUBJECT_EVIDENCE_VERSION,
        "value_independent_subject_identity": (
            VALUE_INDEPENDENT_SUBJECT_IDENTITY_VERSION
        ),
        "source_pointer": SOURCE_POINTER_VERSION,
        "stage_f_annotations_indexed": len(stage_f_index),
    }
    identity_by_page = _identity_map(identities)
    annotation_subjects = subject_observations_from_annotations(views_by_page, annotations)
    note_subjects = subject_observations_from_notes(views_by_page, note_observations)
    stage_e_subjects = subject_observations_from_stage_e(views_by_page, annotations)
    evidence_versions["stage_e_component_subjects_projected"] = len(stage_e_subjects)
    native_subject_pool = subject_observations_from_native(
        views_by_page, native_observations
    )
    evidence_versions["native_subject_observations_supplied"] = len(
        native_observations
    )
    evidence_versions["native_subject_observations_projected"] = len(
        native_subject_pool
    )

    subjects_by_view: dict[tuple[str, str], list[SubjectObservation]] = {}
    for subject in list(annotation_subjects) + list(note_subjects) + list(stage_e_subjects):
        subjects_by_view.setdefault((subject.page_uid, subject.view_key), []).append(subject)

    # A note-only observation is retained when it adds evidence not already
    # covered by an independently supported note binding.
    deduped: dict[tuple[str, str], list[SubjectObservation]] = {}
    for key, values in subjects_by_view.items():
        seen: dict[tuple, SubjectObservation] = {}
        for subject in values:
            sig = _subject_signature(subject)
            existing = seen.get(sig)
            if existing is None:
                seen[sig] = subject
                continue
            if any(p.note_binding_supported for p in subject.properties) and not any(
                p.note_binding_supported for p in existing.properties
            ):
                seen[sig] = subject
        deduped[key] = list(seen.values())
    subjects_by_view = deduped

    # Native geometry subjects stay a separate pool: merging them into the
    # note-binding subjects would change the legacy `comparison_status` gate and
    # could also change target-heading classification. They are exposed as
    # value-independent candidates only.
    native_by_view: dict[tuple[str, str], list[SubjectObservation]] = {}
    for subject in native_subject_pool:
        native_by_view.setdefault((subject.page_uid, subject.view_key), []).append(
            subject
        )
    for values in native_by_view.values():
        values.sort(
            key=lambda s: (
                _native_subject_identity(s),
                s.subject_key,
            )
        )

    candidates = target_candidates or {}
    links: list[ViewReferenceLink] = []
    for row in references:
        reference_id = int(_value(row, "reference_id") or 0)
        reference_type = str(_value(row, "reference_type") or "")
        marker_label = _value(row, "marker_label")
        marker_kind = _value(row, "marker_kind")
        source_page_uid = str(_value(row, "page_uid") or "")
        source_identity = identity_by_page.get(source_page_uid)
        target_page_uid = _value(row, "resolved_target_page_uid")
        page_status = str(_value(row, "resolution_status") or "pending")
        target_identity = identity_by_page.get(str(target_page_uid)) if target_page_uid else None
        source_views = views_by_page.get(source_page_uid, ())
        target_views = views_by_page.get(str(target_page_uid), ()) if target_page_uid else ()
        box = _json_value(row, "text_bbox_json")
        if not box:
            box = [
                _value(row, "x0"),
                _value(row, "y0"),
                _value(row, "x1"),
                _value(row, "y1"),
            ]
        box = [float(v) for v in box] if all(v is not None for v in box) else None

        is_local_callout = str(_value(row, "method") or "") == LOCAL_CALLOUT_METHOD
        if is_local_callout:
            # GENERALIZATION-4E: a local printed detail callout resolves its
            # target view on the same page. The parent printed view label (``F``
            # for ``F.3``) identifies the source view; proximity is not used to
            # choose it. If the parent label is not uniquely printed, the
            # existing anchor rule is attempted and then refused.
            target_page_uid = source_page_uid
            page_status = RESOLVED_SELF
            target_views = source_views
            target_resolution = resolve_target_view(source_views, marker_label)
            parent_source, parent_basis = _local_callout_source_view(
                source_views,
                marker_label,
                target_resolution.target_view,
            )
            if parent_source is not None:
                source_view = parent_source
                source_basis = parent_basis
                source_alternatives = ()
            else:
                source_view, source_basis, source_alternatives = assign_source_view(
                    source_views, box
                )
        else:
            source_view, source_basis, source_alternatives = assign_source_view(
                source_views, box
            )
        if reference_type != REF_CALLOUT:
            target_resolution = TargetViewResolution(
                TARGET_VIEW_NOT_APPLICABLE,
                "not_a_callout",
                "only printed callouts carry a callout label for view-level resolution",
                None,
            )
        elif is_local_callout:
            # ``target_resolution`` was resolved on the same page above.
            pass
        elif page_status == AMBIGUOUS:
            target_resolution = TargetViewResolution(
                AMBIGUOUS,
                "target_drawing_ambiguous",
                "the printed drawing identifier matches multiple target drawings",
                None,
            )
        elif page_status == TARGET_ABSENT:
            target_resolution = TargetViewResolution(
                "unresolved",
                "target_drawing_absent",
                "the printed target drawing is not present in this collection",
                None,
            )
        elif page_status not in (RESOLVED_UNIQUE, RESOLVED_SELF) or not target_page_uid:
            target_resolution = TargetViewResolution(
                "unresolved",
                "target_drawing_unresolved",
                f"target drawing resolution status is {page_status!r}",
                None,
            )
        else:
            target_resolution = resolve_target_view(target_views, marker_label)

        target_view = target_resolution.target_view
        source_subjects = tuple(subjects_by_view.get((source_page_uid, source_view.view_key), ())) if source_view else ()
        target_subjects = tuple(subjects_by_view.get((str(target_page_uid), target_view.view_key), ())) if target_view else ()
        source_revision = str(_value(source_identity, "revision_issue") or "").strip().upper()
        target_revision = str(_value(target_identity, "revision_issue") or "").strip().upper()
        revision_mismatch = bool(
            source_revision and target_revision and source_revision != target_revision
        )
        # GENERALIZATION-4G: two different printed drawings have independent
        # revision histories. A printed detail callout between them is explicit
        # cross-drawing navigation evidence; it is not a revision relationship.
        # Only a same-printed-base pair keeps the Phase 21 revision refusal (the
        # CORE 3B revision proof owns that case). The base is only treated as
        # printed when both identities carry proven native/fused printed
        # authority (GENERALIZATION-4H); an unknown, filename-only or OCR-only
        # base fails closed exactly as before.
        source_printed_base, source_printed_proven = _printed_identity_base(
            source_identity
        )
        target_printed_base, target_printed_proven = _printed_identity_base(
            target_identity
        )
        if (
            source_printed_base
            and target_printed_base
            and source_printed_proven
            and target_printed_proven
        ):
            revision_relationship = (
                REVISION_RELATION_SAME_DRAWING
                if source_printed_base == target_printed_base
                else REVISION_RELATION_DIFFERENT_DRAWINGS
            )
        else:
            revision_relationship = REVISION_RELATION_UNKNOWN
        cross_drawing_revision_difference = bool(
            revision_mismatch
            and revision_relationship == REVISION_RELATION_DIFFERENT_DRAWINGS
        )

        # A pure printed marker bubble can be the label of a local detail (as in
        # ZZ-020 S4/S5/S1-2) or a cross-drawing callout balloon that happens to
        # sit above a scale token. Only admit the former when the same view also
        # carries a printed title/size-note observation. A bare bubble is kept
        # as ambiguous navigation evidence; it is never promoted to a view or
        # subject match by bbox alone.
        target_heading_marker = _marker_at_heading(
            markers_by_page,
            str(target_page_uid) if target_page_uid else None,
            target_view.heading_bbox if target_view else None,
        )
        target_heading_kind = "unresolved"
        if target_heading_marker is not None:
            # Only a same-band printed title/size note makes a marker bubble a
            # local detail label. A far note from the same view is not enough.
            target_subjects = tuple(
                subject
                for subject in target_subjects
                if _subject_near_heading(subject, target_view.heading_bbox)
            )
            target_heading_kind = (
                "bare_marker_bubble" if not target_subjects else "section_marker_bubble"
            )
        elif target_view is not None:
            target_heading_kind = (
                "printed_detail_label"
                if re.search(r"(sni|deili|detail|section)", target_view.heading or "", re.I)
                else "printed_view_label"
            )

        refusal_reason = None
        if reference_type != REF_CALLOUT:
            relationship_status = VIEW_LINK_UNRESOLVED
            relationship_basis = "not_a_printed_callout"
            refusal_reason = "only a printed callout can establish a view-to-view reference"
        elif source_view is None:
            relationship_status = VIEW_LINK_REFUSED
            relationship_basis = "source_view_unresolved"
            refusal_reason = "the source callout could not be assigned to a grounded source view without guessing"
        elif page_status not in (RESOLVED_UNIQUE, RESOLVED_SELF):
            relationship_status = (
                VIEW_LINK_AMBIGUOUS if page_status == AMBIGUOUS else VIEW_LINK_UNRESOLVED
            )
            relationship_basis = f"target_drawing_{page_status}"
            refusal_reason = target_resolution.reason
        elif target_resolution.status != RESOLVED_UNIQUE or target_view is None:
            relationship_status = (
                VIEW_LINK_AMBIGUOUS
                if target_resolution.status == AMBIGUOUS
                else VIEW_LINK_UNRESOLVED
            )
            relationship_basis = target_resolution.basis
            refusal_reason = target_resolution.reason
        elif source_view.namespaced_key == target_view.namespaced_key:
            relationship_status = VIEW_LINK_SELF
            relationship_basis = "same_view"
            refusal_reason = "the callout resolves to its own source view; no cross-view relationship exists"
        elif target_view is not None and not target_view.heading_bbox:
            relationship_status = VIEW_LINK_AMBIGUOUS
            relationship_basis = "target_heading_bbox_missing"
            refusal_reason = (
                "the target view has no printed heading bbox; "
                "the navigation evidence is incomplete"
            )
        elif revision_mismatch and not cross_drawing_revision_difference:
            relationship_status = VIEW_LINK_REFUSED
            relationship_basis = "source_target_revision_mismatch"
            refusal_reason = (
                f"source revision {source_revision} and target revision "
                f"{target_revision} differ; the printed view reference is not "
                "applied across revisions"
            )
        elif target_heading_kind == "bare_marker_bubble":
            relationship_status = VIEW_LINK_AMBIGUOUS
            relationship_basis = "bare_target_marker_bubble"
            refusal_reason = (
                "the target heading is a printed marker bubble without an "
                "adjacent printed title/size note; it may be a callout rather "
                "than the detail heading"
            )
        else:
            relationship_status = VIEW_LINK_ADMITTED
            relationship_basis = (
                "printed_callout_and_unique_target_view_label_cross_drawing_revision_difference"
                if cross_drawing_revision_difference
                else "printed_callout_and_unique_target_view_label"
            )
            refusal_reason = None

        # GENERALIZATION-4F: surface the persisted stage-F evidence for a local
        # callout. The payload already separates the printed view relationship,
        # the source-pointer localization and any subject correspondence; the
        # projection only reads it and never upgrades it.
        stage_f_payload: dict[str, Any] | None = None
        if is_local_callout and source_view is not None and target_view is not None:
            stage_f_payload = stage_f_index.get(
                (
                    str(source_page_uid or ""),
                    str(source_view.view_key or ""),
                    str(target_view.view_key or ""),
                    normalize_label(marker_label or ""),
                )
            )
        source_pointer_payload = (
            stage_f_payload.get("source_pointer_localization")
            if isinstance(stage_f_payload, Mapping)
            and isinstance(stage_f_payload.get("source_pointer_localization"), Mapping)
            else {}
        )
        source_pointer_region = source_pointer_payload.get("region_bbox")
        source_pointer_region_bbox = (
            tuple(float(value) for value in source_pointer_region)
            if isinstance(source_pointer_region, Sequence)
            and not isinstance(source_pointer_region, (str, bytes))
            and len(source_pointer_region) == 4
            else None
        )

        native_source_pool = (
            tuple(native_by_view.get((source_page_uid, source_view.view_key), ()))
            if source_view
            else ()
        )
        native_target_pool = (
            tuple(native_by_view.get((str(target_page_uid), target_view.view_key), ()))
            if target_view
            else ()
        )
        native_source_subjects = tuple(
            _native_subject_evidence(subject) for subject in native_source_pool
        )
        native_target_subjects = tuple(
            _native_subject_evidence(subject) for subject in native_target_pool
        )
        native_matches: list[dict[str, Any]] = []
        native_subject_reason: str | None = None
        if relationship_status != VIEW_LINK_ADMITTED:
            native_subject_status = INSUFFICIENT_EVIDENCE
            native_subject_reason = (
                "the printed view relationship itself is not admitted"
            )
        elif not native_source_pool:
            native_subject_status = INSUFFICIENT_EVIDENCE
            native_subject_reason = (
                "no admitted native type-level subject in the resolved source view"
            )
        elif not native_target_pool:
            native_subject_status = INSUFFICIENT_EVIDENCE
            native_subject_reason = (
                "no admitted native type-level subject in the resolved target view"
            )
        else:
            target_by_identity: dict[tuple[str, str, str], list[SubjectObservation]] = {}
            for subject in native_target_pool:
                target_by_identity.setdefault(
                    _native_subject_identity(subject), []
                ).append(subject)
            for source_subject in native_source_pool:
                for target_subject in target_by_identity.get(
                    _native_subject_identity(source_subject), ()
                ):
                    native_matches.append(
                        _native_subject_match(source_subject, target_subject)
                    )
            if native_matches:
                native_subject_status = SUBJECT_CANDIDATE_MATCH
                native_subject_reason = (
                    "the resolved source and target views carry the same "
                    "value-independent type-level subject identity; this is a "
                    "projection candidate, not an admitted comparison"
                )
            else:
                native_subject_status = SUBJECT_CANDIDATE
                native_subject_reason = (
                    "both resolved views carry native type-level subjects, but "
                    "no value-independent subject identity is shared"
                )

        subject_link_status = (
            SUBJECT_CONTEXT_AVAILABLE
            if any(
                subject.identity_scope == IDENTITY_TYPE for subject in target_subjects
            )
            or native_target_subjects
            else SUBJECT_NONE
        )
        comparison_status, comparison_reason, missing = _property_gate(
            source_view=source_view,
            target_view=target_view,
            source_subjects=source_subjects,
            target_subjects=target_subjects,
        )
        if relationship_status != VIEW_LINK_ADMITTED and comparison_status == COMPARISON_ADMISSIBLE_TYPE_LEVEL:
            comparison_status = COMPARISON_REFUSED
            comparison_reason = "the view relationship itself is not admitted"
            missing = tuple(dict.fromkeys((*missing, "admitted view relationship")))

        marker_bbox = _value(row, "marker_bbox")
        links.append(
            ViewReferenceLink(
                link_key=stable_key(
                    "view-reference",
                    VIEW_REFERENCE_VERSION,
                    run_id,
                    reference_id,
                    source_view.namespaced_key if source_view else "",
                    target_view.namespaced_key if target_view else "",
                ),
                reference_id=reference_id,
                reference_type=reference_type,
                raw_identifier=str(_value(row, "raw_identifier") or ""),
                normalized_identifier=str(_value(row, "normalized_identifier") or ""),
                printed_marker_label=str(marker_label) if marker_label is not None else None,
                marker_kind=str(marker_kind) if marker_kind else None,
                source_page_uid=source_page_uid,
                source_drawing_identifier=_value(source_identity, "full_identifier") if source_identity else None,
                source_revision=_value(source_identity, "revision_issue") if source_identity else None,
                source_view=source_view,
                source_view_basis=source_basis,
                source_view_alternatives=source_alternatives,
                target_page_uid=str(target_page_uid) if target_page_uid else None,
                target_drawing_identifier=_value(target_identity, "full_identifier") if target_identity else None,
                target_revision=_value(target_identity, "revision_issue") if target_identity else None,
                page_resolution_status=page_status,
                target_candidates=_target_candidates_for(reference_id, candidates, identity_by_page),
                target_view_resolution=target_resolution,
                relationship_status=relationship_status,
                relationship_basis=relationship_basis,
                relationship_refusal_reason=refusal_reason,
                revision_relationship=revision_relationship,
                revision_difference_accepted=bool(
                    cross_drawing_revision_difference
                    and relationship_status == VIEW_LINK_ADMITTED
                ),
                identity_scope=IDENTITY_VIEW,
                subject_link_status=subject_link_status,
                target_subjects=target_subjects,
                source_subjects=source_subjects,
                comparison_status=comparison_status,
                comparison_refusal_reason=comparison_reason,
                missing_evidence=missing,
                evidence_bbox=tuple(box) if box else None,
                marker_bbox=tuple(marker_bbox) if marker_bbox else None,
                marker_method=str(_value(row, "marker_method"))
                if _value(row, "marker_method")
                else None,
                marker_confidence=(
                    float(_value(row, "marker_confidence"))
                    if _value(row, "marker_confidence") is not None
                    else None
                ),
                target_heading_kind=target_heading_kind,
                target_heading_marker_bbox=(
                    (
                        float(target_heading_marker["x0"]),
                        float(target_heading_marker["y0"]),
                        float(target_heading_marker["x1"]),
                        float(target_heading_marker["y1"]),
                    )
                    if target_heading_marker is not None
                    and all(
                        target_heading_marker[key] is not None
                        for key in ("x0", "y0", "x1", "y1")
                    )
                    else None
                ),
                native_source_subjects=native_source_subjects,
                native_target_subjects=native_target_subjects,
                native_subject_matches=tuple(native_matches),
                native_subject_status=native_subject_status,
                native_subject_reason=native_subject_reason,
                stage_f_status=(
                    str(stage_f_payload.get("status"))
                    if isinstance(stage_f_payload, Mapping)
                    and stage_f_payload.get("status")
                    else None
                ),
                stage_f_qualified=(
                    bool(stage_f_payload.get("qualified"))
                    if isinstance(stage_f_payload, Mapping)
                    else False
                ),
                stage_f_scope=(
                    str(stage_f_payload.get("correspondence_scope"))
                    if isinstance(stage_f_payload, Mapping)
                    and stage_f_payload.get("correspondence_scope")
                    else None
                ),
                stage_f_region_admitted=(
                    bool(stage_f_payload.get("region_correspondence_admitted"))
                    if isinstance(stage_f_payload, Mapping)
                    else False
                ),
                stage_f_correspondence_admitted=(
                    bool(stage_f_payload.get("correspondence_admitted"))
                    if isinstance(stage_f_payload, Mapping)
                    else False
                ),
                stage_f_reason=(
                    str(stage_f_payload.get("reason"))
                    if isinstance(stage_f_payload, Mapping)
                    and stage_f_payload.get("reason")
                    else None
                ),
                source_pointer_status=(
                    str(source_pointer_payload.get("status"))
                    if isinstance(source_pointer_payload, Mapping)
                    and source_pointer_payload.get("status")
                    else None
                ),
                source_pointer_region_bbox=source_pointer_region_bbox,
                source_pointer_component_count=(
                    int(source_pointer_payload.get("component_count"))
                    if isinstance(source_pointer_payload, Mapping)
                    and source_pointer_payload.get("component_count") is not None
                    else None
                ),
                source_pointer_reason=(
                    str(source_pointer_payload.get("reason"))
                    if isinstance(source_pointer_payload, Mapping)
                    and source_pointer_payload.get("reason")
                    else None
                ),
            )
        )

    admitted_view_pairs = {
        (
            link.source_view.namespaced_key if link.source_view else "",
            link.target_view_resolution.target_view.namespaced_key
            if link.target_view_resolution.target_view
            else "",
        ): link.link_key
        for link in links
        if link.relationship_status == VIEW_LINK_ADMITTED
    }
    resolved_page_pairs = {
        (str(_value(row, "page_uid") or ""), str(_value(row, "resolved_target_page_uid") or ""))
        for row in references
        if str(_value(row, "resolution_status") or "") in (RESOLVED_UNIQUE, RESOLVED_SELF)
        and _value(row, "resolved_target_page_uid")
    }
    annotated: list[ViewReferenceLink] = []
    for link in links:
        reciprocal_view = False
        reciprocal_page = False
        if link.admitted and link.source_view and link.target_view_resolution.target_view:
            target_key = link.target_view_resolution.target_view.namespaced_key
            reverse_key = admitted_view_pairs.get((target_key, link.source_view.namespaced_key))
            reciprocal_view = bool(reverse_key and reverse_key != link.link_key)
            reciprocal_page = (
                link.target_page_uid or "",
                link.source_page_uid,
            ) in resolved_page_pairs
        annotated.append(
            replace(
                link,
                reciprocal_view_link=reciprocal_view,
                reciprocal_page_reference=reciprocal_page,
            )
        )
    links = annotated
    links.sort(key=lambda link: (link.source_page_uid, link.reference_id, link.link_key))
    projection = ViewReferenceProjection(run_id=run_id, links=links)
    projection.evidence_versions = evidence_versions
    projection.stale_evidence = bool(stale_reasons)
    projection.stale_reasons = stale_reasons
    projection.counts = _counts(links, references)
    projection.by_status = _tally(link.relationship_status for link in links)
    projection.by_target_view_basis = _tally(link.target_view_resolution.basis for link in links)
    projection.by_marker_kind = _tally(link.marker_kind or "none" for link in links)
    projection.refusal_reasons = _tally(
        link.relationship_refusal_reason or link.comparison_refusal_reason
        for link in links
        if link.relationship_refusal_reason or link.comparison_refusal_reason
    )
    return projection


def _tally(values: Iterable[str]) -> dict[str, int]:
    out: dict[str, int] = {}
    for value in values:
        key = str(value or "unknown")
        out[key] = out.get(key, 0) + 1
    return dict(sorted(out.items()))


def _counts(links: Sequence[ViewReferenceLink], references: Sequence[Any]) -> dict[str, int]:
    admitted = [link for link in links if link.relationship_status == VIEW_LINK_ADMITTED]
    target_views = [link.target_view_resolution.target_view for link in admitted]
    target_drawings = {v.normalized_identifier or v.page_uid for v in target_views if v}
    source_views = {link.source_view.namespaced_key for link in admitted if link.source_view}
    subjects = {
        subject.subject_key
        for link in admitted
        for subject in link.target_subjects
    }
    properties = {
        (subject.subject_key, prop.name)
        for link in admitted
        for subject in link.target_subjects
        for prop in subject.properties
    }
    target_view_pairs = {
        (
            link.source_view.namespaced_key if link.source_view else "",
            link.target_view_resolution.target_view.namespaced_key
            if link.target_view_resolution.target_view
            else "",
        )
        for link in admitted
    }
    return {
        "references_total": len(references),
        "reference_links_evaluated": len(links),
        "callout_references": sum(1 for link in links if link.reference_type == REF_CALLOUT),
        "target_page_resolved": sum(
            1 for link in links if link.page_resolution_status in (RESOLVED_UNIQUE, RESOLVED_SELF)
        ),
        "source_view_grounded": sum(1 for link in links if link.source_view is not None),
        "view_links_admitted": len(admitted),
        "view_links_ambiguous": sum(
            1 for link in links if link.relationship_status == VIEW_LINK_AMBIGUOUS
        ),
        "view_links_unresolved": sum(
            1 for link in links if link.relationship_status == VIEW_LINK_UNRESOLVED
        ),
        "view_links_self": sum(
            1 for link in links if link.relationship_status == VIEW_LINK_SELF
        ),
        "view_links_refused": sum(
            1 for link in links if link.relationship_status == VIEW_LINK_REFUSED
        ),
        "distinct_source_views": len(source_views),
        "distinct_target_views": len({v.namespaced_key for v in target_views if v}),
        "distinct_target_drawings": len(target_drawings),
        "distinct_view_pairs": len(target_view_pairs),
        "view_links_with_reciprocal_view": sum(
            1 for link in admitted if link.reciprocal_view_link
        ),
        "view_links_with_reciprocal_page_reference": sum(
            1 for link in admitted if link.reciprocal_page_reference
        ),
        "target_view_links_with_type_level_context": sum(
            1 for link in admitted if link.target_subjects
        ),
        "distinct_target_engineering_subjects": len(subjects),
        "distinct_target_engineering_properties": len(properties),
        "property_comparisons_admissible": sum(
            1 for link in links if link.comparison_status == COMPARISON_ADMISSIBLE_TYPE_LEVEL
        ),
        "property_comparisons_written": 0,
        "ambiguous_target_view_candidates": sum(
            len(link.target_view_resolution.candidates)
            for link in links
            if link.target_view_resolution.status == AMBIGUOUS
        ),
        # CORE-Q6 native-subject evidence. These remain separate from the
        # note-binding counts above so a projection improvement can never be
        # read as a change in the native engineering result.
        "source_views_with_native_subject_candidate": sum(
            1 for link in admitted if link.native_source_subjects
        ),
        "target_views_with_native_subject_candidate": sum(
            1 for link in admitted if link.native_target_subjects
        ),
        "native_source_subject_candidates": sum(
            len(link.native_source_subjects) for link in admitted
        ),
        "native_target_subject_candidates": sum(
            len(link.native_target_subjects) for link in admitted
        ),
        "distinct_native_source_subject_identities": len(
            {
                (
                    link.source_view.namespaced_key if link.source_view else "",
                    tuple(subject["subject_identity"]),
                )
                for link in admitted
                for subject in link.native_source_subjects
            }
        ),
        "distinct_native_target_subject_identities": len(
            {
                (
                    link.target_view_resolution.target_view.namespaced_key
                    if link.target_view_resolution.target_view
                    else "",
                    tuple(subject["subject_identity"]),
                )
                for link in admitted
                for subject in link.native_target_subjects
            }
        ),
        "native_subject_candidate_matches": sum(
            len(link.native_subject_matches) for link in admitted
        ),
        "view_links_with_native_subject_candidate_match": sum(
            1 for link in admitted if link.native_subject_matches
        ),
        "native_subject_bindings_admitted": 0,
        "native_comparisons_admitted": 0,
    }


def build_view_reference_graph(
    db: Any,
    store: Any,
    run_id: str,
    *,
    note_provider: Callable[..., Sequence[Mapping[str, Any]]] | None = None,
    include_native_subjects: bool = True,
) -> ViewReferenceProjection:
    """Load persisted evidence and build the Phase 20 projection (read-only)."""

    references = store.iter_references(run_id)
    markers = {int(row["marker_id"]): row for row in store.iter_markers(run_id)}
    joined: list[dict[str, Any]] = []
    for row in references:
        item = dict(row)
        marker = markers.get(int(item["marker_id"])) if item.get("marker_id") else None
        item["marker_label"] = marker["marker_label"] if marker else None
        item["marker_kind"] = marker["marker_kind"] if marker else None
        coords = (
            (marker["x0"], marker["y0"], marker["x1"], marker["y1"])
            if marker
            else ()
        )
        item["marker_bbox"] = (
            tuple(float(value) for value in coords)
            if coords and all(value is not None for value in coords)
            else None
        )
        item["marker_method"] = _value(marker, "method") if marker else None
        item["marker_confidence"] = _value(marker, "confidence") if marker else None
        joined.append(item)

    views = db.get_drawing_views(run_id)
    # EV-9F: a guard-rejected number is not a printed drawing identity, so it
    # must not name a view or establish navigation/revision authority.
    identities = store.iter_effective_identities(run_id)
    annotations = db.get_dimension_annotations(run_id)
    views_by_page = view_identities(run_id=run_id, views=views, identities=identities)
    identity_by_page = _identity_map(identities)

    notes: list[Mapping[str, Any]] = []
    if note_provider is not None:
        for page_uid, page_views in sorted(views_by_page.items()):
            identity = identity_by_page.get(page_uid)
            spans = db.get_spans(page_uid)
            if not spans:
                continue
            notes.extend(
                note_provider(
                    page_uid=page_uid,
                    identity=identity,
                    spans=spans,
                    views=page_views,
                )
            )

    # CORE-Q6: consume exactly the adapter the native comparator consumes, so
    # the projection can never invent an admitted subject. This is read-only and
    # fail-closed: an adapter failure leaves the projection without native
    # subjects (reported below) instead of guessing them.
    native_observations: list[Any] = []
    native_subject_evidence_status = "available"
    native_subject_evidence_error = None
    if not include_native_subjects:
        native_subject_evidence_status = "disabled"
    else:
        try:
            from .skill_dimension import general_annotation_dimensions

            for page_uid in sorted(views_by_page):
                identity = identity_by_page.get(page_uid)
                native_observations.extend(
                    general_annotation_dimensions(
                        db,
                        run_id,
                        page_uid,
                        str(_value(identity, "full_identifier")) if identity else None,
                    )
                )
        except Exception as exc:  # noqa: BLE001 - report, never guess a subject
            native_subject_evidence_status = SUBJECT_EVIDENCE_UNAVAILABLE
            native_observations = []
            native_subject_evidence_error = type(exc).__name__

    candidates: dict[int, list[Any]] = {}
    for row in store.iter_candidates(run_id):
        candidates.setdefault(int(row["reference_id"]), []).append(row)

    try:
        meta = db.conn.execute(
            "SELECT rule_version FROM index_run_meta WHERE run_id = ?", (run_id,)
        ).fetchone()
        index_rule_version = str(meta["rule_version"]) if meta else None
    except Exception:
        index_rule_version = None

    projection = build_view_reference_projection(
        run_id=run_id,
        references=joined,
        views=views,
        identities=identities,
        annotations=annotations,
        note_observations=notes,
        native_observations=native_observations,
        target_candidates=candidates,
        markers=list(markers.values()),
        index_rule_version=index_rule_version,
        require_current_versions=True,
    )
    projection.evidence_versions["native_subject_evidence_status"] = (
        native_subject_evidence_status
    )
    if native_subject_evidence_error:
        projection.evidence_versions["native_subject_evidence_error"] = (
            native_subject_evidence_error
        )
    return projection


def store_view_reference_edges(
    store: Any, run_id: str, projection: ViewReferenceProjection
) -> dict[str, int]:
    """Persist admitted view links into the existing relationship graph.

    Only admitted links receive edges. Ambiguous/refused links stay in the
    read-time projection with their refusal reasons; they are not silently
    converted into graph relationships.
    """

    nodes: dict[str, dict[str, Any]] = {}
    edges: list[dict[str, Any]] = []
    for link in projection.links:
        if not link.admitted or link.source_view is None:
            continue
        target = link.target_view_resolution.target_view
        if target is None:
            continue
        for view in (link.source_view, target):
            nodes[view.namespaced_key] = {
                "node_type": NODE_DRAWING_VIEW,
                "node_key": view.namespaced_key,
                "page_uid": view.page_uid,
                "label": view.heading or f"view {view.view_index}",
                "attrs": {
                    "view_key": view.view_key,
                    "view_index": view.view_index,
                    "scope_kind": view.scope_kind,
                    "scale_status": view.scale_status,
                    "applicable_scales": list(view.applicable_scales),
                    "drawing_identifier": view.drawing_identifier,
                    "revision": view.revision,
                },
            }
        edges.append(
            {
                "edge_type": EDGE_VIEW_REFERENCES_VIEW,
                "src_key": link.source_view.namespaced_key,
                "dst_key": target.namespaced_key,
                "basis": link.relationship_basis,
                "confidence": 0.9,
                "reference_id": link.reference_id,
                "evidence": link.to_dict(),
            }
        )
    written = 0
    if edges:
        written = store.write_view_reference_edges(run_id, list(nodes.values()), edges)
    return {
        "view_nodes": len(nodes),
        "view_edges": written,
        "view_edges_attempted": len(edges),
        "admitted_links": sum(1 for link in projection.links if link.admitted),
    }
