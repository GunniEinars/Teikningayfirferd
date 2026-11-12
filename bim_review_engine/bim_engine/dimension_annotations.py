"""General printed-dimension annotation reconstruction (beyond S-mark columns).

The previous milestone bound one narrow evidence family: an explicit ``S`` mark,
a separate leader, a closed footprint, a printed value on both axes, a printed mm
declaration and a printed column-class note. That family is preserved unchanged
in :mod:`bim_engine.tagged_dimensions`.

This module answers a different, weaker question:

    Which printed numeric values on this page are *dimension annotations*,
    supported by real native line/termination geometry, independent of any
    element mark, closed footprint, leader, second axis or second drawing?

It deliberately separates the evidence stages:

``A`` located printed value
    A native text span that is a standalone dimension-like integer.

``B`` located annotation geometry
    A real dimension line (possibly broken around the text), real extension
    lines or termination ticks at both boundaries, and a drawn span that agrees
    with the printed value at a scale declared on the same sheet. The printed
    value is always the source of the value; PDF-point length is never converted
    into a new value.

``C`` local geometric association
    A closed footprint whose opposite edges coincide with the annotation's two
    measured boundaries. This is a *geometric* association, not a structural
    property claim.

``D`` note-bound local detail
    A printed size note such as ``Steypt sýla 500x500mm`` plus supported
    horizontal/vertical annotations and a matching closed footprint in the same
    detail view. That is a type-level local detail observation, not a physical
    instance identity and not a cross-drawing comparison.

``E/F`` are intentionally out of scope here. This module never admits a
comparison and never writes to the comparison tables. A link to an already
admitted S2 chain is recorded as provenance only.

No model output, no pixel length, no nearest-neighbour admission, and no
"probably a width" guess is used. Every stage records the exact source text and
vector provenance, all plausible alternatives, and the specific reason a
candidate stopped.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, replace
from typing import Any, Iterable, Mapping, Sequence

from .constants import VALID_OK
from .extraction import (
    COORD_FRAME_CROPBOX_UNROTATED,
    PageCoordinateFrame,
    try_page_frame,
)
from .dimension_subject_binding import (
    MEASUREMENT_SUBJECT_CATEGORIES,
    STAGE_E,
    STAGE_F,
    STAGE_NAMES,
    build_subject_evidence,
    cross_view_correspondence_payload,
)
from .engineering_quantity import parse_linear_quantity
from .printed_callouts import detect_printed_callouts
from .scale_convention import (
    is_scale_notation,
    parse_scale_denominator,
    scale_denominator_in_text,
)
from .source_pointer import (
    STATUS_COMPONENT as SOURCE_POINTER_COMPONENT,
    STATUS_REGION as SOURCE_POINTER_REGION,
    localize_source_pointer,
)
from .drawing_views import (
    DrawingView,
    DrawingViewDetection,
    UnitAuthority,
    ViewAssignment,
    classify_printed_notation,
    detect_drawing_views,
    store_drawing_views,
    unit_status_for,
)
from .spatial_geometry import Rectangle, Segment, SpatialIndex
from .structural_notes import parse_size_note
from .view_segmentation import VIEW_SEGMENTATION_VERSION

__all__ = [
    "DIMENSION_ANNOTATION_VERSION",
    "DimensionAnnotation",
    "DimensionAnnotationDetection",
    "classify_candidate_text",
    "detect_dimension_annotations",
    "attach_measurement_subjects",
    "store_dimension_annotations",
    "store_drawing_views",
]

#: Bump when the reconstruction rules materially change. A row produced under
#: an older version must not be treated as equivalent to a current one.
#: 2.1.0 (Phase 21): printed-text placement tie-break between identical parallel
#: candidates; competing page declarations preserved as evidence.
#: 2.2.0: native font band corrected for producers that emit 10.0/12.0 pt
#: dimension text, schedule/notes page role recorded, and a conservative printed
#: element-mark association recorded as additive evidence (no schema change).
#: 2.3.0: printed marks are classified (element label / view title / callout)
#: and a section/detail title can own the single overall dimension in its own
#: printed column. Profile sizes and callout labels never become subjects.
#: 2.4.0: /Rotate 90/180/270 pages are annotated from their preserved native
#: geometry. Engineering orientation is classified on the displayed sheet and
#: recorded separately from the stored-frame coordinate orientation.
#: 2.5.0: a printed structural-profile designation printed alongside the long
#: side of an already admitted elongated member footprint may become a
#: type-level subject for the transverse extent that the dimension measures.
#: The rule is deliberately narrower than "a profile near a line": the label
#: must be parallel to the member, touching its long side, bounded inside its
#: long extent, and the dimension must measure the short (transverse) side.
#: 2.6.0 (WP4B): the element-mark cross-axis bound is footprint-relative. A mark
#: printed inside the closed footprint on the side facing the dimension line is
#: accepted when it lies within the near-edge band of that footprint, even when
#: the drafting places the dimension line farther away. The former fixed 30 pt
#: distance-to-line bound silently discarded real type marks on small pads.
#: 2.7.0 (CORE-Q1): the measured span is taken between the real termination
#: geometry (extension line / termination tick) when the dimension-line stroke
#: itself disagrees with the printed value at the declared scale. Reference
#: producers run the dimension-line stroke on past both extension lines, so the
#: stroke endpoints are not the measured boundaries; the termination geometry the
#: producer already locates is. The stroke span still stands whenever it agrees,
#: and a correction is accepted only when the terminations themselves reproduce
#: the printed value at the assigned declared scale.
#: 2.8.0 (CORE-Q2): a measured closed footprint that admits more than one
#: *different* printed element mark no longer promotes the label nearest the
#: dimension line to a subject. Both labels pass the same containment and
#: near-edge/line bounds, so choosing one would fabricate the engineering object;
#: the annotation stays unassociated with an explicit refusal, exactly as the
#: member-profile rule already refuses two different designations. A duplicated
#: copy of one mark still names one subject.
#: 2.9.0 (CORE-Q3): a printed V-family identifier that is structurally part of a
#: recognised view heading is a view label, not an element mark. The role is
#: decided from the printed title cluster (view-kind word plus a local scale
#: declaration), never from the letter alone; a V identifier elsewhere on the
#: sheet, or near but not part of a title, keeps its existing element-mark
#: eligibility. An unresolved heading attachment is refused rather than promoted.
#: 2.10.0 (CORE-Q4): the closed-footprint candidate selection no longer keeps only
#: the first 12 perpendicular strokes in storage order. Hatched strokes at a
#: measured boundary could displace the real side before any four-side validation
#: ran. Candidate selection is now geometric (a side must reach a real closing
#: stroke spanning the measured width), so storage order cannot remove a valid
#: footprint. The rectangle validator, containment, scale and ambiguous-geometry
#: rules are unchanged, and a recovered footprint is still not a subject.
#: 2.11.0 (GENERALIZATION-4C): each annotation now carries explicit A–G evidence
#: stages and a value-independent geometric-subject identity in ``evidence_json``.
#: A label in a printed gutter is attributed to one view only when the measured
#: dimension line / both terminations / extension-line far endpoints belong
#: unambiguously to that view; the previous proximity refusal is retained when
#: the geometry competes between views. Generic geometry stays a
#: ``generic_geometric_span`` and never becomes a wall/beam/column/opening label.
#: 2.14.0 adds GENERALIZATION-4F source-pointer localization and the explicit
#: region/assembly stage-F outcome. The evidence is additive; it never admits a
#: comparison.
#: 2.15.0 (ADAPTIVE ENGINE-2A): an admitted native grid-axis span may additionally
#: carry a value-independent measurement subject. The subject is added after the
#: annotation row and the read-only grid classification settle, so it never
#: changes a status, association, comparison or finding.
#: 2.16.0 (CONSTRUCTION REVIEW-15): scale reads accept imperial architectural
#: scales through the shared ``scale_convention`` parser; the metric path is
#: unchanged. This lets scale-dependent validation run on imperial sheet sets.
#: 2.17.0 (CONSTRUCTION REVIEW-16): the candidate gate admits any printed text
#: that the unified ``engineering_quantity`` parser classifies as a linear
#: length, not only bare 2-5 digit integers. Metric values carrying their own
#: unit (``2400 mm``, ``240 cm``, ``2,40 m``) and imperial feet-and-inches
#: notation (``9' - 0"``, ``3 1/2"``) are normalised to exact millimetres before
#: the unchanged scale/termination validation. Non-length quantities (nominal
#: designations, diameters, slopes, scales, angles, areas, datums) are refused,
#: and the bare-integer path is byte-identical to 2.16.0.
#: 2.20.0 (CONSTRUCTION REVIEW-19): geometry-first correspondence. When the
#: printed value can select between competing plausible parallel lines, the
#: source text layout is now used as an independent cue: the dimension text is
#: normally centred on the extent midpoint of its own line and sits on the
#: reading/baseline side of that line. A unique, decisive cue fixes the selected
#: line and the termination-anchored measured extent without consulting the
#: value; the value is then only used for corroboration. A value that contradicts
#: the independently established span is recorded as a contradiction and never
#: silently switches the subject.
#: 2.21.0 (CONSTRUCTION REVIEW-21): the shared scale parser now recognises a
#: complete label preceded by an explicit printed cue (``SCALE: 1/4" = 1'-0"``),
#: so scale-dependent annotations on such sheets can be supported. The
#: annotation geometry, admission and comparison rules are unchanged.
DIMENSION_ANNOTATION_VERSION = "2.21.0"

#: CONSTRUCTION REVIEW-19 geometry-first correspondence contract. The cue is
#: purely layout/vector evidence: the text centre along the measurement axis,
#: the extent midpoint, the reading-side placement and the termination anchors.
#: It never uses the printed value to choose a line or an extent.
GEOMETRY_CORRESPONDENCE_VERSION = "1.0.0"
#: Maximum distance (pt) between the printed text centre and the measured
#: extent midpoint for the alignment cue to be usable. Larger offsets mean the
#: text is not centred on that line (for example a label placed at the end of a
#: long chain) and the cue is not decisive.
GEOMETRY_FIRST_MAX_ALIGNMENT_PT = 2.5
#: Minimum alignment advantage (pt) over the best competing extent. A smaller
#: margin is not decisive and the annotation keeps its value-validated
#: association with a withheld value-independent subject.
GEOMETRY_FIRST_MIN_MARGIN_PT = 3.5

#: Relative tolerance for "the drawn span agrees with the printed value at the
#: declared scale". Used for the historical stroke-span measurement and for the
#: termination-corroborated measurement; the correction never widens it.
SCALE_AGREEMENT_TOLERANCE = 0.02

#: CONSTRUCTION REVIEW-18: a parallel candidate line is *plausible* when it
#: carries real termination geometry at both boundaries. The printed value can
#: choose between plausible lines under a different value, so a subject built
#: from such an annotation is not described as value-independent.
#:
#: The stability criteria themselves live in ``_selection_geometry_stable`` so
#: the recorded evidence and the subject guard use one definition.

# The native printed-text band. Real producers emit dimension text above the
# former 10 pt ceiling; the reference production set uses exactly 10.0 pt for
# upright sheets and ~9.9 pt for rotated sheets. The lower bound still excludes
# small title/table text, and geometry (line, terminations, declared scale) is
# still required before an annotation becomes anything more than Stage A.
NATIVE_ANNOTATION_MIN_SIZE_PT = 4.0
NATIVE_ANNOTATION_MAX_SIZE_PT = 14.0

#: Element/view-title marks are printed one step larger than dimension values on
#: the reference production set (exactly 14.002 pt). They are never value text;
#: this separate band keeps the value band conservative.
NATIVE_MARK_MAX_SIZE_PT = 14.5

# A scanned drawing renders the same printed value at a different physical text
# size, and the pinned local OCR detector is reliable only above roughly that
# band. OCR spans are therefore admitted up to this conservative upper bound; the
# extra width applies *only* to explicitly OCR-originated spans, never to native
# text. Such annotations still require independent geometry/scale corroboration to
# leave the advisory class, and they are never made comparison-eligible here.
OCR_ANNOTATION_MAX_SIZE_PT = 20.0

#: A printed element/type mark: 1-3 letters followed by a 1-3 digit suffix
#: (for example ``U1``, ``K12``, ``S2``). A drawing number such as ``C50.131``
#: never matches because of the decimal separator. Whether a matching token is a
#: *type* label, a rebar designation or an unrelated note is decided from the
#: page text below; the token itself is never assumed to be an element.
_ELEMENT_MARK_RE = re.compile(r"^[A-Z]{1,3}[- ]?\d{1,3}$")
_REBAR_COMPOSITE_RE = re.compile(
    r"(?:\d+\s*[A-Z]{1,3}\d{1,3}\b)|(?:\b[A-Z]{1,3}\d{1,3}\s*c\s*\d{1,3})",
    re.IGNORECASE,
)
#: A printed drawing number (``C50.141``). A mark followed by one of these is a
#: section/detail *callout*, not an element type label on the plan.
_DRAWING_NUMBER_RE = re.compile(r"^[A-Z]{1,3}\d{1,3}\.\d{2,4}$", re.IGNORECASE)
#: Subject-heading vocabulary. Only these words let a printed title own the
#: single overall dimension in its own printed column (``PROPERTY_VIEW_OVERALL_
#: EXTENT``), so this set is deliberately unchanged.
_VIEW_WORD_RE = re.compile(
    r"(?:SNI[DÐ]|DEILI|HLI[DÐ]|SECTION|DETAIL|ELEVATION|SM[ÁA]ATR)",
    re.IGNORECASE,
)
#: Label-role vocabulary: words that identify a printed view heading. It is the
#: same subject-heading vocabulary plus the common Icelandic elevation/view
#: words. These additional words do *not* create a view-overall-extent property
#: (that would be a new comparison surface); they only let a printed view
#: identifier (``V1``) be classified by its evidenced role instead of its
#: spelling. The two expressions are one classifier with two purposes, not two
#: competing dictionaries.
_VIEW_LABEL_WORD_RE = re.compile(
    _VIEW_WORD_RE.pattern
    + r"|[ÁA]S[ÝY]ND(?:IR)?|[ÚU]TS[ÝY]N(?:IR)?|GRUNNMYND(?:IR)?",
    re.IGNORECASE,
)
#: A conventional single-letter view identifier (``V1``, ``V-2``). The shape
#: alone is never a decision: the role is decided from the printed heading.
_V_FAMILY_RE = re.compile(r"^V[- ]?\d{1,3}$")
#: Structural profile and reinforcement designations. ``HEB260`` and ``UPN220``
#: are member sizes, not type marks whose plan extent may be compared.
_PROFILE_MARK_PREFIXES = (
    "HEB",
    "HEA",
    "HEM",
    "IPE",
    "IPN",
    "UPN",
    "UNP",
    "SHS",
    "RHS",
    "CHS",
)
_SCHEDULE_ROLE_WORDS = (
    "jarnaskra",
    "skyring",
    "tafla",
    "schedule",
    "notes",
    "table",
    "bill of materials",
)
_ACCENT_FOLD = str.maketrans(
    {
        "á": "a",
        "í": "i",
        "ý": "y",
        "ó": "o",
        "ú": "u",
        "é": "e",
        "ö": "o",
        "æ": "ae",
        "ð": "d",
        "þ": "th",
    }
)

_NUMBER_RE = re.compile(r"^\d{2,5}$")
_SCALE_RE = re.compile(r"1\s*:\s*(\d+)")
UNIT_MM = "mm"
VALUE_SOURCE_PRINTED_TEXT = "printed_text"
PROPERTY_EXTENT = "measured_extent_along_annotation_axis"
PROPERTY_WIDTH = "cross_section_width"
PROPERTY_DEPTH = "cross_section_depth"
#: The drawn transverse extent of a member that prints a structural-profile
#: designation alongside its long side. It is intentionally a distinct property
#: from ``marked_element_extent`` so a profile-labelled beam width can never be
#: compared with a printed type-mark's pad/footing extent.
PROPERTY_MEMBER_TRANSVERSE_EXTENT = "member_transverse_extent"
#: The overall printed extent of a bounded section/detail view, bound to the
#: element mark that heads that view. It is a distinct property from
#: ``marked_element_extent`` because it measures the *view* of an element, not a
#: closed footprint of the element itself; a section view's overall height and a
#: pad's plan extent must never be compared as one property.
PROPERTY_VIEW_OVERALL_EXTENT = "view_overall_extent"
#: GENERALIZATION-4D — the face/extent extent of a component named by an
#: explicit printed designation whose own native leader reaches the closed
#: footprint this dimension measures. It is deliberately a distinct property
#: from ``marked_element_extent`` (a type mark inside a pad) and from
#: ``member_transverse_extent`` (a profile printed alongside an elongated
#: member), so these three subject surfaces can never be compared as one.
PROPERTY_COMPONENT_EXTENT = "component_extent_along_annotation_axis"
ASSOCIATION_KIND_LEADER_COMPONENT = "leader_bound_component_designation"

#: A printed component designation is one of:
#:
#: * an explicit structural profile size (``RHS 70x70x4``, ``UNP 160``);
#: * an explicit material/thickness declaration (``Flatstál t=6mm``).
#:
#: The spelling of the material word is not interpreted. What is required is the
#: explicit dimension-bearing designation; arbitrary alphanumeric text, a
#: dimension value, a view heading and a free-prose note never match.
_LEADER_PROFILE_SIZE_RE = re.compile(
    r"^(?:HEB|HEA|HEM|IPE|IPN|UPN|UNP|SHS|RHS|CHS)\s*\d+(?:[.,]\d+)?"
    r"(?:\s*[x\u00d7]\s*\d+(?:[.,]\d+)?){0,3}$",
    re.IGNORECASE,
)
_LEADER_MATERIAL_THICKNESS_RE = re.compile(
    r"^[A-Za-z\u00c0-\u024f]{3,}\s+t\s*=\s*\d+(?:[.,]\d+)?\s*(?:mm)?$",
    re.IGNORECASE,
)
#: The leader endpoint must reach the measured component boundary. This is a
#: drafting tolerance, not a proximity admission: the label must already be
#: connected by a native stroke to this exact footprint.
_LEADER_COMPONENT_MIN_TOL_PT = 4.0
_LEADER_COMPONENT_TOL_FACTOR = 0.8
#: The leader stroke must start at the printed label.
_LEADER_LABEL_MIN_GAP_PT = 6.0
_LEADER_LABEL_GAP_FACTOR = 1.2
_LEADER_MAX_SEGMENTS = 4
_LEADER_MAX_PATH_PT = 400.0
#: A leader-connected label is local to the detail it annotates. This bound is a
#: performance guard on the spatial query, not a semantic admission: a label
#: farther than this from the measured footprint is not a plausible leader
#: target for this dimension and is skipped before any stroke search.
_LEADER_MAX_LABEL_DISTANCE_PT = 160.0
#: A leader is a thin annotation stroke, never a thick object outline.
_LEADER_MAX_WIDTH_PT = 1.2
ASSOCIATION_KIND_MEMBER_PROFILE = "member_profile_designation"

STATUS_SUPPORTED = "supported"
STATUS_PARTIAL = "partial"
STATUS_AMBIGUOUS = "ambiguous"
STATUS_REFUSED = "refused"
STATUS_OBSERVED = "observed"

STAGE_ANNOTATION = "dimension_annotation"
STAGE_ASSOCIATION = "geometric_association"
STAGE_NOTE_BOUND = "note_bound_local_detail"

#: The two admissible ways a measured span can be bounded. The names are stored
#: in the persisted evidence so a reviewer can tell which one produced a value.
BOUNDARY_BASIS_STROKE = "dimension_line_stroke"
BOUNDARY_BASIS_TERMINATION = "dimension_line_termination"


@dataclass(frozen=True)
class _TextSpan:
    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    size: float
    direction_x: float
    direction_y: float
    evidence_origin: str = "native"
    confidence: float | None = None

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2.0

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2.0

    @property
    def bbox(self) -> tuple[float, float, float, float]:
        return (self.x0, self.y0, self.x1, self.y1)

    @property
    def orientation(self) -> str | None:
        if abs(abs(self.direction_x) - 1.0) < 0.2 and abs(self.direction_y) < 0.2:
            return "H"
        if abs(self.direction_x) < 0.2 and abs(abs(self.direction_y) - 1.0) < 0.2:
            return "V"
        return None


def _value(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    try:
        return obj[name]
    except (KeyError, IndexError, TypeError):
        return getattr(obj, name, default)


def _text_span(obj: Any) -> _TextSpan | None:
    text = _value(obj, "text")
    if text is None:
        return None
    try:
        confidence = _value(obj, "confidence")
        return _TextSpan(
            text=str(text).strip(),
            x0=float(_value(obj, "x0")),
            y0=float(_value(obj, "y0")),
            x1=float(_value(obj, "x1")),
            y1=float(_value(obj, "y1")),
            size=float(_value(obj, "size") or 0.0),
            direction_x=float(_value(obj, "direction_x") or 0.0),
            direction_y=float(_value(obj, "direction_y") or 0.0),
            evidence_origin=str(_value(obj, "evidence_origin") or "native"),
            confidence=float(confidence) if confidence is not None else None,
        )
    except (TypeError, ValueError):
        return None


@dataclass(frozen=True)
class _Termination:
    kind: str
    segment: Segment

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "segment": self.segment.to_dict()}


@dataclass(frozen=True)
class _LineCandidate:
    orientation: str
    line: float
    boundary0: float
    boundary1: float
    reconstruction: str
    score: float
    span_pt: float
    scale_error: float
    scale_denominator: int | None
    terminators: tuple[_Termination | None, _Termination | None]
    line_segments: tuple[Segment, ...]
    termination_radius: float
    #: How ``boundary0``/``boundary1`` were measured. ``dimension_line_stroke``
    #: is the historical behaviour (the drawn stroke's own endpoints);
    #: ``dimension_line_termination`` is the termination-corroborated correction.
    boundary_basis: str = BOUNDARY_BASIS_STROKE
    #: The stroke-endpoint span, kept as source evidence whenever a correction
    #: replaced it. ``None`` when the boundaries were never corrected.
    stroke_span_pt: float | None = None
    #: CONSTRUCTION REVIEW-18: whether the measured boundaries were fixed by
    #: source geometry alone. ``False`` means the same line group offered two
    #: viable reconstructions with different boundaries, so the printed value
    #: influenced which extent was measured. Such a candidate is never claimed as
    #: a value-independent subject.
    geometry_selection_stable: bool = True

    @property
    def terminations(self) -> int:
        return sum(1 for item in self.terminators if item is not None)

    @property
    def scale_agrees(self) -> bool:
        return (
            self.scale_denominator is not None
            and self.scale_error <= SCALE_AGREEMENT_TOLERANCE
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "orientation": self.orientation,
            "dimension_line": round(self.line, 3),
            "boundaries": [round(self.boundary0, 3), round(self.boundary1, 3)],
            "boundary_basis": self.boundary_basis,
            "stroke_span_pt": (
                round(self.stroke_span_pt, 3)
                if self.stroke_span_pt is not None
                else None
            ),
            "geometry_selection_stable": self.geometry_selection_stable,
            "reconstruction": self.reconstruction,
            "span_pt": round(self.span_pt, 3),
            "declared_scale": self.scale_denominator,
            "scale_error": round(self.scale_error, 6),
            "scale_agrees": self.scale_agrees,
            "terminations": [
                item.to_dict() if item is not None else None
                for item in self.terminators
            ],
            "line_segments": [segment.to_dict() for segment in self.line_segments],
        }


@dataclass(frozen=True)
class DimensionAnnotation:
    """One printed value and every stage of native evidence behind it."""

    annotation_key: str
    page_uid: str
    stage: str
    status: str
    printed_text: str
    printed_value: float
    orientation: str
    text_bbox: tuple[float, float, float, float]
    dimension_line: float | None
    boundaries: tuple[float, float] | None
    span_pt: float | None
    implied_mm_per_pt: float | None
    declared_scale_denominator: int | None
    scale_error: float | None
    scale_agreement: bool
    termination: Mapping[str, Any]
    alternatives: tuple[Mapping[str, Any], ...]
    association: Mapping[str, Any] | None
    note_binding: Mapping[str, Any] | None
    linkage: Mapping[str, Any] | None
    property_name: str | None
    element_type: str | None
    identity_scope: str | None
    comparison_eligible: bool
    reason: str
    evidence: Mapping[str, Any]
    view_key: str | None = None
    view_assignment: str = "unknown"
    view_scale_status: str = "unresolved"
    applicable_scales: tuple[int, ...] = ()
    scale_authority: str = "unresolved"
    printed_unit: str | None = None
    unit_status: str = "unresolved"
    annotation_kind: str = "linear_dimension"
    property_status: str = "geometric_extent_only"
    extractor_version: str = DIMENSION_ANNOTATION_VERSION

    def to_row(self, run_id: str) -> dict[str, Any]:
        return {
            "annotation_key": self.annotation_key,
            "run_id": run_id,
            "page_uid": self.page_uid,
            "stage": self.stage,
            "status": self.status,
            "printed_text": self.printed_text,
            "printed_value": self.printed_value,
            "orientation": self.orientation,
            "text_bbox_json": json.dumps(self.text_bbox),
            "dimension_line": self.dimension_line,
            "boundary0": self.boundaries[0] if self.boundaries else None,
            "boundary1": self.boundaries[1] if self.boundaries else None,
            "span_pt": self.span_pt,
            "implied_mm_per_pt": self.implied_mm_per_pt,
            "declared_scale_denominator": self.declared_scale_denominator,
            "scale_error": self.scale_error,
            "scale_agreement": 1 if self.scale_agreement else 0,
            "termination_json": json.dumps(dict(self.termination), sort_keys=True, default=str),
            "alternatives_json": json.dumps(
                [dict(item) for item in self.alternatives],
                sort_keys=True,
                default=str,
            ),
            "association_json": json.dumps(
                dict(self.association) if self.association else None,
                sort_keys=True,
                default=str,
            ),
            "note_binding_json": json.dumps(
                dict(self.note_binding) if self.note_binding else None,
                sort_keys=True,
                default=str,
            ),
            "linkage_json": json.dumps(
                dict(self.linkage) if self.linkage else None,
                sort_keys=True,
                default=str,
            ),
            "property_name": self.property_name,
            "element_type": self.element_type,
            "identity_scope": self.identity_scope,
            "comparison_eligible": 1 if self.comparison_eligible else 0,
            "reason": self.reason,
            "evidence_json": json.dumps(dict(self.evidence), sort_keys=True, default=str),
            "view_key": self.view_key,
            "view_assignment": self.view_assignment,
            "view_scale_status": self.view_scale_status,
            "applicable_scales_json": json.dumps(list(self.applicable_scales)),
            "scale_authority": self.scale_authority,
            "printed_unit": self.printed_unit,
            "unit_status": self.unit_status,
            "annotation_kind": self.annotation_kind,
            "property_status": self.property_status,
            "extractor_version": self.extractor_version,
        }


@dataclass(frozen=True)
class DimensionAnnotationDetection:
    annotations: tuple[DimensionAnnotation, ...]
    printed_values: int
    values_with_plausible_line: int
    values_without_line: int
    views: tuple[DrawingView, ...] = ()
    unit_authority: UnitAuthority | None = None
    #: GENERALIZATION-4E: admitted printed callout -> view relationships on this
    #: page, with their stage-F subject evidence. This is read-only evidence; it
    #: never writes a comparison.
    cross_view_relationships: tuple[dict[str, Any], ...] = ()
    #: Raw admitted/refused printed callouts on this page (evidence, not a
    #: comparison). The indexer persists the admitted ones as explicit
    #: self-resolved references so the existing view-reference projection can
    #: display them.
    printed_callouts: tuple[Any, ...] = ()


@dataclass(frozen=True)
class _SizeNote:
    text: str
    bbox: tuple[float, float, float, float]
    width_mm: int
    height_mm: int
    element_type: str
    discipline: str = "structural"
    specialization: str = "cast_element_size_note"

    @property
    def cx(self) -> float:
        return (self.bbox[0] + self.bbox[2]) / 2.0


def _in_titleblock(
    span: _TextSpan,
    page_width: float,
    page_height: float,
    frame: PageCoordinateFrame | None = None,
) -> bool:
    """Reject the title block without hiding legitimate lower-row details.

    An older blanket ``bottom 10%`` rule removed every detail in the lower
    drawing row. The rule is now limited to the right-hand title block, the
    narrow bottom-right title strip, and the page-border margins.

    The title block is a *displayed-sheet* concept. On a rotated page it can be
    at the stored left/top edge, so the rule is evaluated in the display frame
    while the persisted annotation boxes stay in the stored frame.
    """
    box = (span.x0, span.y0, span.x1, span.y1)
    if frame is not None:
        box = frame.to_display_box(box)
        page_width = frame.display_width
        page_height = frame.display_height
    x0, y0, x1, y1 = box
    if x0 > page_width * 0.84 and y0 > page_height * 0.72:
        return True
    if x0 > page_width * 0.72 and y0 > page_height * 0.86:
        return True
    if y1 < page_height * 0.035 or x1 < page_width * 0.035:
        return True
    return False


def classify_page_role(drawing_title: str | None) -> str:
    """Classify a sheet as an ordinary drawing or a schedule/notes sheet.

    Schedules and general-note sheets print real numbers, but those numbers are
    table values or note references, not plan/section dimensions attached to a
    building element. They remain visible as located values; the role only
    prevents them from being promoted into a comparison subject.
    """
    folded = (drawing_title or "").lower().translate(_ACCENT_FOLD)
    if any(word in folded for word in _SCHEDULE_ROLE_WORDS):
        return "schedule_or_notes"
    return "drawing"


def _mark_is_profile(text: str) -> bool:
    """True for a steel-profile or reinforcement designation, not a type mark."""
    compact = re.sub(r"\s+", "", text.upper())
    if not re.fullmatch(r"[A-Z]{1,3}\d{1,3}", compact):
        return False
    return compact.startswith(_PROFILE_MARK_PREFIXES)


def classify_candidate_text(text: str | None) -> str | None:
    """Classify one printed token as a possible engineering subject identifier.

    WP4A reuses this narrow, deterministic vocabulary to build the *candidate
    allowlist* for a local visual model. It deliberately recognises only:

    * a structural profile designation (``HEB160``, ``UPN200``);
    * a plain element/type mark (``U1``, ``K2``).

    Drawing numbers, view words, scale ratios, numeric values, sheet/date text
    and free prose are not candidate identifiers. A model can therefore never
    "choose" an arbitrary string: the allowlist is computed by the engine.
    """
    compact = re.sub(r"\s+", "", (text or "").strip().upper())
    if not compact or len(compact) > 12:
        return None
    if _mark_is_profile(compact):
        return "structural_profile"
    if _DRAWING_NUMBER_RE.fullmatch(compact):
        return None
    if _VIEW_WORD_RE.fullmatch(compact):
        return None
    if _REBAR_COMPOSITE_RE.fullmatch(compact):
        return None
    if _SCALE_RE.fullmatch(compact) or is_scale_notation(text):
        return None
    if _ELEMENT_MARK_RE.fullmatch(compact):
        return "element_mark"
    return None


def _span_gap(a: _TextSpan, b: _TextSpan) -> float:
    dx = max(0.0, max(a.x0, b.x0) - min(a.x1, b.x1))
    dy = max(0.0, max(a.y0, b.y0) - min(a.y1, b.y1))
    return math.hypot(dx, dy)


def _mark_context(
    span: _TextSpan,
    spans: Sequence[_TextSpan],
    *,
    tolerance: float = 30.0,
) -> str:
    """Classify a standalone mark by the text printed around it.

    ``view_heading`` marks are part of a section/detail title (``U1 SNIÐ``) and
    are consumed from the detected view declaration, not treated as a plan
    label. ``reference_callout`` marks sit next to a target drawing number
    (``U1`` over ``C50.141``); they locate a section, not a plan element.
    """
    has_view_word = False
    has_drawing_number = False
    for other in spans:
        if other is span:
            continue
        if _span_gap(span, other) > tolerance:
            continue
        text = (other.text or "").strip()
        if _VIEW_WORD_RE.search(text):
            has_view_word = True
        if _DRAWING_NUMBER_RE.fullmatch(text):
            has_drawing_number = True
        if has_view_word and has_drawing_number:
            break
    if has_view_word:
        return "view_heading"
    if has_drawing_number:
        return "reference_callout"
    return "element"


def _title_relative(span: _TextSpan, other: _TextSpan) -> str | None:
    """Geometric relation of two printed labels inside one title cluster.

    ``same_line`` and ``stacked`` are title structure, not mere proximity: the
    labels must share a printed line or a printed column and be separated by no
    more than a few text heights. ``near`` is only used to *refuse* an
    unresolved view-identifier role; it is never used to prove heading
    membership or to admit an element mark.
    """
    size = max(span.size, other.size, 1.0)
    gap = _span_gap(span, other)
    if gap > max(60.0, 6.0 * size):
        return None
    orientation = span.orientation
    if orientation is not None and orientation == other.orientation:
        if orientation == "H":
            along_gap = max(0.0, max(span.x0, other.x0) - min(span.x1, other.x1))
            cross_gap = max(0.0, max(span.y0, other.y0) - min(span.y1, other.y1))
            center_cross = abs(span.cy - other.cy)
            center_along = abs(span.cx - other.cx)
            span_length = span.x1 - span.x0
            other_length = other.x1 - other.x0
            overlap_along = min(span.x1, other.x1) - max(span.x0, other.x0)
        else:
            along_gap = max(0.0, max(span.y0, other.y0) - min(span.y1, other.y1))
            cross_gap = max(0.0, max(span.x0, other.x0) - min(span.x1, other.x1))
            center_cross = abs(span.cx - other.cx)
            center_along = abs(span.cy - other.cy)
            span_length = span.y1 - span.y0
            other_length = other.y1 - other.y0
            overlap_along = min(span.y1, other.y1) - max(span.y0, other.y0)
        if along_gap <= max(32.0, 3.0 * size) and (
            cross_gap == 0.0 or center_cross <= max(6.0, 0.5 * size)
        ):
            return "same_line"
        if cross_gap <= max(28.0, 3.0 * size) and (
            overlap_along >= 0.5 * max(1.0, min(span_length, other_length))
            or center_along <= max(12.0, 1.5 * size)
        ):
            return "stacked"
    if gap <= max(30.0, 3.0 * size):
        return "near"
    return None


def _title_has_scale(word: _TextSpan, spans: Sequence[_TextSpan]) -> str | None:
    """The local scale declaration of a printed title cluster, if present.

    A scale printed inside the heading span itself (``ÁSYND 1:50``) or on the
    same title line/column is the independent evidence that the word is a view
    title rather than an unrelated note. A page-level scale elsewhere on the
    sheet is not part of this cluster.
    """
    if scale_denominator_in_text(word.text or "") is not None:
        return "inline"
    for other in spans:
        if other is word:
            continue
        if not (
            NATIVE_ANNOTATION_MIN_SIZE_PT
            <= other.size
            <= NATIVE_ANNOTATION_MAX_SIZE_PT
        ):
            continue
        if not is_scale_notation((other.text or "").strip()):
            continue
        if _title_relative(word, other) in ("same_line", "stacked"):
            return "adjacent"
    return None


def _classify_view_label_roles(
    labels: Sequence[_TextSpan],
    spans: Sequence[_TextSpan],
) -> dict[_TextSpan, dict[str, Any]]:
    """Classify a V-family printed label by its *evidenced role*.

    A single-letter V identifier is the conventional drawing view label. The
    spelling alone is never a rejection rule: the label is a view heading only
    when it is structurally part of a printed title cluster that also contains
    a recognised view-kind word. The cluster must additionally carry a local
    scale declaration for the role to be *proven*; without one the role stays
    unresolved and the association is refused (never promoted to an element
    identity).

    A V identifier elsewhere on the sheet, or one near but not structurally
    attached to a view word, is not affected.
    """
    roles: dict[_TextSpan, dict[str, Any]] = {}
    for label in labels:
        mark = re.sub(r"\s+", "", (label.text or "").strip().upper())
        if not _V_FAMILY_RE.fullmatch(mark):
            continue
        attached: list[tuple[_TextSpan, str]] = []
        near: list[tuple[float, _TextSpan]] = []
        for other in spans:
            if other is label:
                continue
            if not other.text or not _VIEW_LABEL_WORD_RE.search(other.text):
                continue
            relation = _title_relative(label, other)
            if relation in ("same_line", "stacked"):
                attached.append((other, relation))
            elif relation == "near":
                near.append((_span_gap(label, other), other))
        if not attached and not near:
            continue
        scale_basis: str | None = None
        heading: _TextSpan | None = None
        basis: str | None = None
        for other, relation in attached:
            scale = _title_has_scale(other, spans)
            if scale is not None:
                heading, basis, scale_basis = other, relation, scale
                break
        if heading is None and attached:
            heading, basis = attached[0]
        if heading is None and near:
            near.sort(key=lambda item: (item[0], item[1].text or ""))
            heading, basis = near[0][1], "near"
        assert heading is not None
        role = "view_heading" if scale_basis is not None else "possible_view_heading"
        roles[label] = {
            "role": role,
            "mark": mark,
            "basis": basis,
            "heading_text": " ".join((heading.text or "").split()),
            "heading_bbox": [round(value, 3) for value in heading.bbox],
            "heading_origin": heading.evidence_origin,
            "scale_evidence": scale_basis,
            "reason": (
                "the printed V identifier is structurally part of a view "
                "heading that carries a local scale declaration; it names the "
                "view, not an engineering element"
                if role == "view_heading"
                else (
                    "the printed V identifier is attached to a view-kind word, "
                    "but the local title cluster carries no scale declaration; "
                    "the heading role is unresolved, so the identifier is not "
                    "promoted to an element identity"
                )
            ),
        }
    return roles


def _mark_labels(
    spans: Sequence[_TextSpan],
    *,
    page_width: float,
    page_height: float,
    frame: PageCoordinateFrame | None = None,
) -> list[_TextSpan]:
    """Standalone printed mark labels eligible for a geometric association.

    A token that is one part of a rebar designation anywhere on the page
    (``2K12``, ``K12c150``) is excluded: in that convention it names a
    reinforcement bar, not a type-level element whose printed extent may be
    compared across drawings. Steel-profile sizes (``HEB260``, ``UPN220``),
    section/detail title marks and callout labels are likewise never treated as
    plan element labels here. A profile designation may still become a
    type-level *member* subject through the separate
    :func:`_member_profile_association` rule when it is printed alongside an
    admitted elongated member footprint.
    """
    composite_tokens: set[str] = set()
    for span in spans:
        for token in _REBAR_COMPOSITE_RE.findall(span.text or ""):
            inner = re.search(r"[A-Za-z]{1,3}\s*[- ]?\s*\d{1,3}", token)
            if inner:
                composite_tokens.add(
                    re.sub(r"[^A-Za-z0-9]", "", inner.group(0)).upper()
                )
    labels: list[_TextSpan] = []
    for span in spans:
        text = (span.text or "").strip().upper()
        if not _ELEMENT_MARK_RE.fullmatch(text):
            continue
        if not (
            NATIVE_ANNOTATION_MIN_SIZE_PT
            <= span.size
            <= NATIVE_MARK_MAX_SIZE_PT
        ):
            continue
        if span.orientation is None or _in_titleblock(
            span, page_width, page_height, frame
        ):
            continue
        if _mark_is_profile(text):
            continue
        compact = re.sub(r"[^A-Za-z0-9]", "", text)
        if compact in composite_tokens:
            continue
        # A longer note such as ``2K12`` is a different span; its token is
        # already in ``composite_tokens``. This guard catches a mark that is
        # followed by a spacing suffix in the same span.
        if _REBAR_COMPOSITE_RE.search(text):
            continue
        if _mark_context(span, spans) != "element":
            continue
        labels.append(span)
    return labels


def _inside_footprint(
    cx: float,
    cy: float,
    footprint: Sequence[float],
    *,
    tolerance: float = 2.0,
) -> bool:
    x0, y0, x1, y1 = (float(value) for value in footprint)
    return (
        x0 - tolerance <= cx <= x1 + tolerance
        and y0 - tolerance <= cy <= y1 + tolerance
    )


#: A printed mark inside the measured footprint must also sit near the side of
#: the element. Two independent bounds are accepted. The original rule measured
#: only the distance to the dimension line, which is a drafting variable: on some
#: small pads the line is drawn 24-25 pt away and the label was discarded even
#: though it was the only mark inside the element (the reference 17184 set has
#: such pads). The second bound uses the footprint itself: the label must lie in
#: the near-edge band of the footprint on the side facing the line. Neither bound
#: is a proximity-to-line admission: the label must already be inside the closed
#: footprint and inside the measured span.
_MARK_EDGE_MIN_PT = 12.0
_MARK_EDGE_MAX_FRACTION = 0.25


def _footprint_near_edge(
    value: float,
    low: float,
    high: float,
    line: float,
) -> float:
    """Distance from a cross-axis label position to the footprint side by the line.

    When the dimension line runs outside the footprint, the side facing it is the
    near side; a label near the far side is far from that side and is rejected by
    the caller's bound. When the line crosses the footprint (an internal feature),
    the nearer of the two sides is used.
    """
    if line < low:
        return float(value) - float(low)
    if line > high:
        return float(high) - float(value)
    return min(float(value) - float(low), float(high) - float(value))


def _mark_association(
    candidate: _LineCandidate,
    span: _TextSpan,
    labels: Sequence[_TextSpan],
    *,
    footprint: Sequence[float] | None,
    view_label_roles: Mapping[_TextSpan, Mapping[str, Any]] | None = None,
) -> dict[str, Any] | None:
    """Printed mark inside the closed footprint this dimension measures.

    A plan is crossed by long grid dimensions, and many marks sit somewhere
    along those lines. Proximity to the line alone therefore says nothing. The
    dimension must already be geometrically bound to a closed footprint (a real
    measured element), and the mark must be printed *inside that same footprint*.
    That is the difference between "the pad marked U2 is 1500 wide" and "a grid
    bay near U2 happens to be 6980 long".

    Within the footprint the label must also be near the element's own boundary,
    either near the dimension line or within the near-edge band of the footprint
    on the line side. This admits a type mark printed in the corner of a small
    pad whose dimension line is drafted farther away, and still rejects a label
    floating in the middle or at the far side of a larger bay.

    If more than one *different* printed mark is admissible under those bounds the
    footprint does not name one element type, and the nearest label is not
    promoted: an explicit ``status="ambiguous"`` refusal is returned instead (see
    ``DIMENSION_ANNOTATION_VERSION`` 2.8.0). A duplicated copy of the same mark
    still names one subject.

    A V-family label classified by :func:`_classify_view_label_roles` as part of
    a printed view heading is never an element-mark candidate. When it is the
    only admissible label the annotation carries an explicit refusal; when a real
    element mark is also present, that mark is associated and the excluded view
    label is preserved in the association evidence.

    This remains an explicit advisory type-level association, not proof of a
    physical-instance identity.
    """
    if not footprint:
        return None
    role_map = view_label_roles or {}
    tolerance = max(12.0, 2.0 * max(span.size, 1.0))
    boundary0, boundary1 = sorted((candidate.boundary0, candidate.boundary1))
    fx0, fy0, fx1, fy1 = (float(value) for value in footprint)
    if candidate.orientation == "H":
        footprint_cross_low, footprint_cross_high = fy0, fy1
    else:
        footprint_cross_low, footprint_cross_high = fx0, fx1
    short_extent = abs(footprint_cross_high - footprint_cross_low)
    near_edge_limit = max(
        _MARK_EDGE_MIN_PT, _MARK_EDGE_MAX_FRACTION * short_extent
    )
    line_limit = max(30.0, 3.0 * max(span.size, 1.0))
    ranked: list[tuple[float, _TextSpan]] = []
    view_labels: list[tuple[float, _TextSpan, Mapping[str, Any]]] = []
    for label in labels:
        if not _inside_footprint(label.cx, label.cy, footprint):
            continue
        if candidate.orientation == "H":
            across = abs(label.cy - candidate.line)
            along = label.cx
            along_low = boundary0 - tolerance
            along_high = boundary1 + tolerance
            near_edge = _footprint_near_edge(
                label.cy, footprint_cross_low, footprint_cross_high, candidate.line
            )
        else:
            across = abs(label.cx - candidate.line)
            along = label.cy
            along_low = boundary0 - tolerance
            along_high = boundary1 + tolerance
            near_edge = _footprint_near_edge(
                label.cx, footprint_cross_low, footprint_cross_high, candidate.line
            )
        if across > line_limit and not (0.0 <= near_edge <= near_edge_limit):
            continue
        if not (along_low <= along <= along_high):
            continue
        role = role_map.get(label)
        if role is not None:
            view_labels.append((across, label, role))
            continue
        ranked.append((across, label))
    if not ranked:
        if view_labels:
            view_labels.sort(key=lambda item: (item[0], item[1].text))
            return {
                "status": "refused",
                "kind": "printed_view_label",
                "marks": sorted(
                    {
                        re.sub(r"\s+", "", (item[1].text or "").strip().upper())
                        for item in view_labels
                    }
                ),
                "mark_bboxes": [
                    [round(value, 3) for value in item[1].bbox]
                    for item in view_labels
                ],
                "view_labels": [dict(item[2]) for item in view_labels],
                "footprint": [round(float(value), 3) for value in footprint],
                "candidate_count": len(view_labels),
                "reason": (
                    "the only admissible printed label-shaped text inside this "
                    "measured closed footprint is a V-family view identifier "
                    "belonging to a printed view heading; it names a view, not an "
                    "engineering element, so no subject is claimed"
                ),
            }
        return None
    ranked.sort(key=lambda item: (item[0], item[1].text))
    distance, label = ranked[0]
    # One closed footprint cannot name two different element types. The band
    # checks already decide which labels are admissible; the remaining choice
    # between two *different* admissible marks must not be made by distance,
    # because the nearest label is a drafting accident, not engineering identity.
    # This mirrors the member-profile rule, which already refuses two different
    # designations along one member instead of choosing the nearest.
    distinct_marks = sorted(
        {
            re.sub(r"\s+", "", (item[1].text or "").strip().upper())
            for item in ranked
        }
    )
    if len(distinct_marks) > 1:
        return {
            "status": "ambiguous",
            "kind": "printed_element_mark",
            "marks": distinct_marks,
            "mark_bboxes": [
                [round(value, 3) for value in item[1].bbox] for item in ranked
            ],
            "footprint": [round(float(value), 3) for value in footprint],
            "candidate_count": len(ranked),
            "reason": (
                "more than one different printed element mark is admissible "
                "inside this measured closed footprint; the label nearest the "
                "dimension line is not promoted to engineering identity"
            ),
        }
    if len(ranked) > 1 and ranked[1][0] - distance < 2.0:
        # Two printed labels are equally close to this line. Choosing one would
        # fabricate a subject; leave the annotation unassociated.
        return None
    mark = re.sub(r"\s+", "", (label.text or "").strip().upper())
    if candidate.orientation == "H":
        near_edge = _footprint_near_edge(
            label.cy, footprint_cross_low, footprint_cross_high, candidate.line
        )
    else:
        near_edge = _footprint_near_edge(
            label.cx, footprint_cross_low, footprint_cross_high, candidate.line
        )
    payload: dict[str, Any] = {
        "status": "associated",
        "kind": "printed_element_mark",
        "mark": mark,
        "mark_bbox": [round(value, 3) for value in label.bbox],
        "footprint": [round(float(value), 3) for value in footprint],
        "distance_pt": round(distance, 3),
        "tolerance_pt": round(tolerance, 3),
        "near_edge_pt": round(float(near_edge), 3),
        "near_edge_limit_pt": round(float(near_edge_limit), 3),
        "subject_identifier": f"TYPELEVEL:{mark}",
        "identity_scope": "type_level_printed_mark",
        "property_name": "marked_element_extent",
        "comparison_eligible": False,
        "reason": (
            "a standalone printed mark lies inside the closed footprint whose "
            "extent this admitted dimension measures, within the measured span "
            "and near the element boundary; this is a type-level advisory "
            "association, not proof that the dimension is a property of a "
            "physical instance"
        ),
    }
    if view_labels:
        # Evidence, not identity: a real element mark was found, so the view
        # label inside the same footprint is recorded but never ranked.
        view_labels.sort(key=lambda item: (item[0], item[1].text))
        payload["excluded_view_labels"] = [
            {**dict(item[2]), "mark_bbox": [round(value, 3) for value in item[1].bbox]}
            for item in view_labels
        ]
    return payload


#: A member footprint is "elongated" only when its long side is at least this
#: many times its short side. Every real production example is > 10x (a 190 mm
#: beam drawn 2.2 m long at 1:50). The threshold rejects bays, openings and
#: pads, where a profile printed inside or beside the rectangle names a
#: different object than the measured area.
_MEMBER_PROFILE_MIN_ASPECT = 3.0
#: The designation must touch the member's long side, not merely be nearby.
_MEMBER_PROFILE_MIN_GAP_PT = 4.0
_MEMBER_PROFILE_MAX_GAP_FACTOR = 0.5
#: Bounded sideways offset from the nearest long side, again scaled by the
#: printed text size rather than a universal pixel constant.
_MEMBER_PROFILE_MIN_OFFSET_PT = 12.0
_MEMBER_PROFILE_MAX_OFFSET_FACTOR = 1.5
#: The whole printed label must lie within the member's long extent.
_MEMBER_PROFILE_LONG_TOLERANCE_PT = 2.0


def _member_profile_association(
    candidate: _LineCandidate,
    span: _TextSpan,
    spans: Sequence[_TextSpan],
    *,
    footprint: Sequence[float] | None,
) -> dict[str, Any] | None:
    """A printed profile designation alongside an admitted elongated member.

    This is the second, deliberately narrow subject rule. It covers the case
    where a framing plan prints the member size (``HEB160``) along the member
    instead of a type mark inside it, and the admitted dimension measures the
    member's drawn transverse width.

    Proximity alone is never accepted. All of the following must hold:

    * the dimension is already bound to a closed footprint whose long side is
      at least ``_MEMBER_PROFILE_MIN_ASPECT`` times its short side;
    * the dimension measures the *short* side (a transverse extent), not the
      member's length;
    * the printed label is a structural profile designation (``HEB160``,
      ``UPN220``, ...), is native text, is parallel to the member's long side,
      is printed outside the footprint but touching that long side, and lies
      wholly inside the member's long extent;
    * exactly one profile designation is found in that band. Two different
      designations are an explicit ambiguity, never a nearest-wins choice.

    A profile printed *inside* a rectangle is not accepted: on this producer a
    bay between beams contains the neighbouring beam's profile, so an inside
    label describes the boundary member rather than the measured area.
    """
    if not footprint or span.evidence_origin != "native":
        return None
    x0, y0, x1, y1 = (float(value) for value in footprint)
    width, height = x1 - x0, y1 - y0
    if width <= 0.0 or height <= 0.0:
        return None
    long_extent = max(width, height)
    short_extent = min(width, height)
    if long_extent / short_extent < _MEMBER_PROFILE_MIN_ASPECT:
        return None
    long_axis = "V" if height >= width else "H"
    # The measured axis must be the short side; a length dimension alongside a
    # member is a span, not a transverse member property.
    if candidate.orientation == long_axis:
        return None
    tolerance = _MEMBER_PROFILE_LONG_TOLERANCE_PT
    candidates: list[tuple[float, float, str, _TextSpan]] = []
    for label in spans:
        if label.evidence_origin != "native":
            continue
        if not (
            NATIVE_ANNOTATION_MIN_SIZE_PT
            <= label.size
            <= NATIVE_ANNOTATION_MAX_SIZE_PT
        ):
            continue
        text = re.sub(r"\s+", "", (label.text or "").strip().upper())
        if not _mark_is_profile(text):
            continue
        if _inside_footprint(
            label.cx,
            label.cy,
            footprint,
            tolerance=tolerance,
        ):
            continue
        bbox_gap = _bbox_gap(label.bbox, footprint)
        if bbox_gap > max(
            _MEMBER_PROFILE_MIN_GAP_PT,
            _MEMBER_PROFILE_MAX_GAP_FACTOR * max(label.size, 1.0),
        ):
            continue
        if long_axis == "V":
            if label.orientation != "V":
                continue
            if label.y0 < y0 - tolerance or label.y1 > y1 + tolerance:
                continue
            offset = max(0.0, max(x0, label.cx) - min(x1, label.cx))
        else:
            if label.orientation != "H":
                continue
            if label.x0 < x0 - tolerance or label.x1 > x1 + tolerance:
                continue
            offset = max(0.0, max(y0, label.cy) - min(y1, label.cy))
        if offset > max(
            _MEMBER_PROFILE_MIN_OFFSET_PT,
            _MEMBER_PROFILE_MAX_OFFSET_FACTOR * max(label.size, 1.0),
        ):
            continue
        # A profile that is part of a view title is a heading, not a member
        # label. A nearby drawing-number callout does not disqualify it: the
        # designation itself still names this member.
        if _mark_context(label, spans) not in ("element", "reference_callout"):
            continue
        candidates.append((round(bbox_gap, 3), round(offset, 3), text, label))
    if not candidates:
        return None
    designations = {item[2] for item in candidates}
    if len(designations) > 1:
        return {
            "status": "ambiguous",
            "kind": ASSOCIATION_KIND_MEMBER_PROFILE,
            "marks": sorted(designations),
            "footprint": [round(value, 3) for value in footprint],
            "reason": (
                "more than one structural-profile designation lies along this "
                "member's long side; no single member type is claimed"
            ),
        }
    candidates.sort(key=lambda item: (item[0], item[1], item[3].text))
    bbox_gap, offset, mark, label = candidates[0]
    return {
        "status": "associated",
        "kind": ASSOCIATION_KIND_MEMBER_PROFILE,
        "mark": mark,
        "mark_bbox": [round(value, 3) for value in label.bbox],
        "footprint": [round(value, 3) for value in footprint],
        "distance_pt": round(bbox_gap, 3),
        "tolerance_pt": round(
            max(
                _MEMBER_PROFILE_MIN_GAP_PT,
                _MEMBER_PROFILE_MAX_GAP_FACTOR * max(label.size, 1.0),
            ),
            3,
        ),
        "perpendicular_offset_pt": round(offset, 3),
        "long_axis": long_axis,
        "footprint_aspect": round(long_extent / short_extent, 3),
        "subject_identifier": f"TYPELEVEL:{mark}",
        "identity_scope": "type_level_member_profile",
        "property_name": PROPERTY_MEMBER_TRANSVERSE_EXTENT,
        "comparison_eligible": False,
        "reason": (
            "a printed structural-profile designation runs parallel to the "
            "long side of one admitted elongated member footprint, touching "
            "that side and lying inside its long extent, while the admitted "
            "dimension measures the member's transverse side; this is a "
            "type-level advisory association, not proof of a physical instance"
        ),
    }


def _bbox_gap(
    bbox: Sequence[float],
    rect: Sequence[float],
) -> float:
    """Euclidean distance between two axis-aligned boxes (0 when they touch)."""
    bx0, by0, bx1, by1 = (float(value) for value in bbox)
    rx0, ry0, rx1, ry1 = (float(value) for value in rect)
    dx = max(0.0, max(bx0, rx0) - min(bx1, rx1))
    dy = max(0.0, max(by0, ry0) - min(by1, ry1))
    return math.hypot(dx, dy)


#: A section/detail title is printed below its own view. The overall dimension
#: normally sits immediately above the title; this bound stops a title from
#: borrowing a dimension from a neighbouring view.
_VIEW_HEADING_MAX_GAP_PT = 260.0


def _component_designation_kind(text: str | None) -> str | None:
    """Classify an explicit dimension-bearing component designation.

    This is a *grammar* check, not a project vocabulary. It accepts a standard
    structural profile size and an explicit material-thickness declaration. The
    raw printed label is always preserved separately; the interpretation never
    invents a wall/beam/column category from the spelling.
    """
    value = " ".join((text or "").split())
    if not value or len(value) > 48:
        return None
    if _LEADER_PROFILE_SIZE_RE.fullmatch(value):
        return "structural_profile_size"
    if _LEADER_MATERIAL_THICKNESS_RE.fullmatch(value):
        return "material_thickness_designation"
    return None


def _component_label_candidates(
    spans: Sequence["_TextSpan"],
    *,
    page_width: float,
    page_height: float,
    frame: PageCoordinateFrame | None = None,
) -> list["_TextSpan"]:
    """Standalone printed component designations eligible for a leader binding."""
    labels: list["_TextSpan"] = []
    for span in spans:
        if span.evidence_origin != "native":
            continue
        if not (
            NATIVE_ANNOTATION_MIN_SIZE_PT
            <= span.size
            <= NATIVE_ANNOTATION_MAX_SIZE_PT
        ):
            continue
        if span.orientation is None or _in_titleblock(
            span, page_width, page_height, frame
        ):
            continue
        if _component_designation_kind(span.text) is None:
            continue
        compact = re.sub(r"\s+", "", (span.text or "").strip().upper())
        if _VIEW_LABEL_WORD_RE.fullmatch(compact) or _VIEW_WORD_RE.fullmatch(compact):
            continue
        labels.append(span)
    return labels


def _point_rect_gap(x: float, y: float, rect: Sequence[float]) -> float:
    x0, y0, x1, y1 = (float(value) for value in rect)
    dx = max(0.0, max(x0, x) - min(x1, x))
    dy = max(0.0, max(y0, y) - min(y1, y))
    return math.hypot(dx, dy)


def _segment_on_rect_edge(
    segment: Segment, rect: Sequence[float], *, tolerance: float = 0.6
) -> bool:
    """True when a stroke is one of the four sides of the measured footprint."""
    x0, y0, x1, y1 = (float(value) for value in rect)
    if segment.horizontal:
        if abs(segment.y0 - y0) > tolerance and abs(segment.y0 - y1) > tolerance:
            return False
        return (
            min(segment.x0, segment.x1) >= x0 - tolerance
            and max(segment.x0, segment.x1) <= x1 + tolerance
        )
    if segment.vertical:
        if abs(segment.x0 - x0) > tolerance and abs(segment.x0 - x1) > tolerance:
            return False
        return (
            min(segment.y0, segment.y1) >= y0 - tolerance
            and max(segment.y0, segment.y1) <= y1 + tolerance
        )
    return False


def _segment_enters_open_rect(
    segment: Segment, rect: Sequence[float], *, shrink: float = 0.8
) -> bool:
    """True when any part of the stroke lies strictly inside the footprint.

    A leader that merely reaches the boundary is not a crossing. A leader that
    continues through the footprint to a component behind it is a crossing and
    must never designate the footprint it crossed.
    """
    x0, y0, x1, y1 = (float(value) for value in rect)
    left, top, right, bottom = x0 + shrink, y0 + shrink, x1 - shrink, y1 - shrink
    if left >= right or top >= bottom:
        return False
    dx = segment.x1 - segment.x0
    dy = segment.y1 - segment.y0
    t0, t1 = 0.0, 1.0
    for p, q in (
        (-dx, segment.x0 - left),
        (dx, right - segment.x0),
        (-dy, segment.y0 - top),
        (dy, bottom - segment.y0),
    ):
        if abs(p) < 1e-12:
            if q < 0.0:
                return False
            continue
        r = q / p
        if p < 0.0:
            if r > t1:
                return False
            if r > t0:
                t0 = r
        else:
            if r < t0:
                return False
            if r < t1:
                t1 = r
    return t0 < t1 - 1e-9


def _leader_path_to_footprint(
    index: SpatialIndex,
    label: "_TextSpan",
    footprint: Sequence[float],
    *,
    label_gap: float,
    component_tol: float,
    dimension_line: float | None,
    orientation: str,
) -> dict[str, Any] | None:
    """Find a native stroke path from the printed label to the footprint boundary.

    The path must begin at the label, must not run along the measured footprint's
    own sides, must not be the dimension line, and must not cross through the
    footprint to another component. Only a stroke that reaches this exact
    footprint boundary is admitted.
    """
    from collections import deque

    x0, y0, x1, y1 = (float(value) for value in footprint)
    search = (
        min(label.bbox[0], x0) - 80.0,
        min(label.bbox[1], y0) - 80.0,
        max(label.bbox[2], x1) + 80.0,
        max(label.bbox[3], y1) + 80.0,
    )
    plausible: list[Segment] = []
    for segment in index.near_box(search, radius=0.0):
        if segment.kind not in {"s", "d"} or segment.style != "solid":
            continue
        if segment.width > _LEADER_MAX_WIDTH_PT:
            continue
        if not (2.0 <= segment.length <= _LEADER_MAX_PATH_PT):
            continue
        if _segment_on_rect_edge(segment, footprint):
            continue
        if dimension_line is not None:
            if orientation == "H" and segment.horizontal:
                if abs(segment.y0 - dimension_line) <= 0.5:
                    continue
            if orientation == "V" and segment.vertical:
                if abs(segment.x0 - dimension_line) <= 0.5:
                    continue
        plausible.append(segment)
    if not plausible:
        return None

    def _key(point: tuple[float, float]) -> tuple[float, float]:
        return (round(point[0] * 2.0) / 2.0, round(point[1] * 2.0) / 2.0)

    endpoint_map: dict[tuple[float, float], list[tuple[Segment, tuple[float, float]]]] = {}
    for segment in plausible:
        for a, b in (
            ((segment.x0, segment.y0), (segment.x1, segment.y1)),
            ((segment.x1, segment.y1), (segment.x0, segment.y0)),
        ):
            endpoint_map.setdefault(_key(a), []).append((segment, b))

    queue: "deque[tuple[list[Segment], tuple[float, float], tuple[float, float], float]]" = deque()
    for segment in plausible:
        for start, end in (
            ((segment.x0, segment.y0), (segment.x1, segment.y1)),
            ((segment.x1, segment.y1), (segment.x0, segment.y0)),
        ):
            if _point_rect_gap(start[0], start[1], label.bbox) <= label_gap:
                queue.append(([segment], start, end, segment.length))

    seen: set[tuple[int, tuple[float, float]]] = set()
    while queue:
        path, start, end, length = queue.popleft()
        if len(path) > _LEADER_MAX_SEGMENTS or length > _LEADER_MAX_PATH_PT:
            continue
        state = (id(path[-1]), _key(end))
        if state in seen:
            continue
        seen.add(state)
        end_gap = _point_rect_gap(end[0], end[1], footprint)
        on_boundary = not (
            x0 + 0.5 < end[0] < x1 - 0.5 and y0 + 0.5 < end[1] < y1 - 0.5
        )
        crosses = any(
            _segment_enters_open_rect(segment, footprint) for segment in path
        )
        if end_gap <= component_tol and on_boundary and not crosses:
            return {
                "segments": [segment.to_dict() for segment in path],
                "start": [round(start[0], 3), round(start[1], 3)],
                "end": [round(end[0], 3), round(end[1], 3)],
                "length_pt": round(length, 3),
                "end_gap_pt": round(end_gap, 3),
                "component_tolerance_pt": round(component_tol, 3),
                "label_gap_pt": round(label_gap, 3),
            }
        for next_segment, other in endpoint_map.get(_key(end), ()):
            if any(next_segment is used for used in path):
                continue
            queue.append((path + [next_segment], start, other, length + next_segment.length))
    return None


def _leader_component_association(
    candidate: "_LineCandidate",
    span: "_TextSpan",
    labels: Sequence["_TextSpan"],
    *,
    footprint: Sequence[float] | None,
    index: SpatialIndex,
    view_detection: DrawingViewDetection | None,
    view_key: str | None,
    page_area: float,
    display_orientation: str | None = None,
) -> dict[str, Any] | None:
    """Bind a dimension to the component named by a leader-connected designation.

    The printed value is not an argument to this function. The subject is chosen
    only from: an explicit printed designation grammar, a real native leader
    stroke from that label, the exact closed footprint already associated with
    the dimension, and the requirement that the dimension measures one of that
    footprint's own principal extents.

    A leader that crosses the footprint to a component behind it is refused, and
    two different designations that both reach the footprint are an explicit
    ambiguity rather than a nearest-wins choice.
    """
    if not footprint or span.evidence_origin != "native":
        return None
    if candidate.orientation not in {"H", "V"}:
        return None
    x0, y0, x1, y1 = (float(value) for value in footprint)
    width, height = x1 - x0, y1 - y0
    if width <= 0.0 or height <= 0.0:
        return None
    if width * height > 0.25 * max(page_area, 1.0):
        return None
    low, high = sorted((candidate.boundary0, candidate.boundary1))
    if candidate.orientation == "H":
        if abs(low - x0) > 1.0 or abs(high - x1) > 1.0:
            return None
    else:
        if abs(low - y0) > 1.0 or abs(high - y1) > 1.0:
            return None

    candidates: list[tuple[dict[str, Any], "_TextSpan", str | None]] = []
    for label in labels:
        if label.evidence_origin != "native" or label.orientation is None:
            continue
        if _inside_footprint(label.cx, label.cy, footprint, tolerance=2.0):
            continue
        if _bbox_gap(label.bbox, footprint) > _LEADER_MAX_LABEL_DISTANCE_PT:
            continue
        label_view = (
            view_detection.assignment_for(label.bbox).view_key
            if view_detection is not None
            else None
        )
        if view_key and label_view and label_view != view_key:
            continue
        label_gap = max(
            _LEADER_LABEL_MIN_GAP_PT,
            _LEADER_LABEL_GAP_FACTOR * max(label.size, 1.0),
        )
        component_tol = max(
            _LEADER_COMPONENT_MIN_TOL_PT,
            _LEADER_COMPONENT_TOL_FACTOR * max(label.size, 1.0),
        )
        path = _leader_path_to_footprint(
            index,
            label,
            footprint,
            label_gap=label_gap,
            component_tol=component_tol,
            dimension_line=candidate.line,
            orientation=candidate.orientation,
        )
        if path is None:
            continue
        candidates.append((path, label, label_view))
    if not candidates:
        return None

    normalized = {
        re.sub(r"\s+", " ", (label.text or "").strip().upper())
        for _path, label, _view in candidates
    }
    if len(normalized) > 1:
        return {
            "status": "ambiguous",
            "kind": ASSOCIATION_KIND_LEADER_COMPONENT,
            "marks": sorted(normalized),
            "mark_bboxes": [
                [round(value, 3) for value in label.bbox]
                for _path, label, _view in candidates
            ],
            "footprint": [round(value, 3) for value in footprint],
            "candidates": [
                {
                    "raw_label": label.text,
                    "mark_bbox": [round(value, 3) for value in label.bbox],
                    "leader_end": path["end"],
                    "leader_end_gap_pt": path["end_gap_pt"],
                }
                for path, label, _view in candidates
            ],
            "candidate_count": len(candidates),
            "reason": (
                "more than one different printed component designation is "
                "connected by a native leader to this measured footprint; the "
                "nearest label is not promoted to engineering identity"
            ),
        }

    candidates.sort(key=lambda item: (item[0]["length_pt"], item[1].text or ""))
    path, label, label_view = candidates[0]
    compact = re.sub(r"\s+", "", (label.text or "").strip().upper())
    scope_key = view_key or "page"
    kind = _component_designation_kind(label.text) or "component_designation"
    return {
        "status": "associated",
        "kind": ASSOCIATION_KIND_LEADER_COMPONENT,
        "mark": re.sub(r"\s+", " ", (label.text or "").strip().upper()),
        "raw_label": label.text,
        "designation_kind": kind,
        "mark_bbox": [round(value, 3) for value in label.bbox],
        "footprint": [round(value, 3) for value in footprint],
        "leader": path,
        "label_view_key": label_view,
        "distance_pt": path["end_gap_pt"],
        "tolerance_pt": path["component_tolerance_pt"],
        "direction": display_orientation or candidate.orientation,
        "subject_identifier": f"COMPONENT:{scope_key}:{compact}",
        "identity_scope": "view_component_designation",
        "property_name": PROPERTY_COMPONENT_EXTENT,
        "comparison_eligible": False,
        "reason": (
            "an explicit printed component designation is connected by a real "
            "native leader to the closed footprint whose own extent this "
            "admitted dimension measures; the printed value did not select or "
            "rank the label, the leader or the footprint. This is a type-level "
            "advisory identity within one view, not proof of a physical instance"
        ),
    }


#: A section/detail title is printed below its own view. The overall dimension
#: normally sits immediately above the title; this bound stops a title from
#: borrowing a dimension from a neighbouring view.
_VIEW_HEADING_MAX_GAP_PT = 260.0


def _view_heading_mark(heading: str | None) -> str | None:
    """The element mark at the start of a printed view title, if present.

    ``U1 SNIÐ`` and ``SNIÐ U1`` name the same view type. A bare ordinal title
    (``1 SNIÐ``), a drawing number (``C50.101``), a generic view label (``V1``)
    or a profile size is never a subject.
    """
    if not heading:
        return None
    for token in heading.split():
        mark = token.strip().upper()
        if not _ELEMENT_MARK_RE.fullmatch(mark):
            continue
        if _mark_is_profile(mark):
            continue
        # A single-letter V family is the conventional view label (V1, V2, ...),
        # not an element type. A drawing number contains a dot and never reaches
        # this exact-token test.
        if len(mark) > 1 and mark[0] == "V" and mark[1:].isdigit():
            continue
        return mark
    return None


def _view_heading_contexts(views: Sequence[Any]) -> dict[str, dict[str, Any]]:
    """View-declaration key -> printed element mark and its title geometry.

    Only a heading that prints a real view word (``SNIÐ``/``DEILI``/section/
    detail) is a title subject. A bare drawing number or generic view label is
    not enough, even if the view detector classified the anchor as a detail or
    section: that classification concerns the view, not the element identity.
    """
    out: dict[str, dict[str, Any]] = {}
    for view in views:
        heading = str(getattr(view, "heading", None) or "")
        if not _VIEW_WORD_RE.search(heading):
            continue
        mark = _view_heading_mark(heading)
        if not mark:
            continue
        heading_bbox = getattr(view, "heading_bbox", None)
        if not heading_bbox:
            continue
        view_key = str(getattr(view, "view_key", "") or "")
        out[view_key] = {
            "mark": mark,
            "view_key": view_key,
            "heading": heading,
            "heading_bbox": tuple(float(value) for value in heading_bbox),
            "applicable_scales": tuple(getattr(view, "applicable_scales", ()) or ()),
            "references": tuple(getattr(view, "references", ()) or ()),
        }
    return out


def _view_heading_gap(
    candidate: _LineCandidate,
    span: _TextSpan,
    context: Mapping[str, Any],
) -> float | None:
    """Distance from a dimension to its view title, or ``None`` when unrelated.

    A title owns only dimensions in its own printed column. The horizontal
    overlap/column test is what keeps one section from borrowing a neighbouring
    section's reading; plain text proximity is not enough.
    """
    x0, y0, x1, y1 = context["heading_bbox"]
    if candidate.orientation == "H":
        if span.x1 < x0 - 60.0 or span.x0 > x1 + 60.0:
            return None
        point = candidate.line
    else:
        if candidate.line < x0 - 60.0 or candidate.line > x1 + 60.0:
            return None
        point = span.cy
    if point < y0:
        gap = y0 - point
    elif point > y1:
        gap = point - y1
    else:
        gap = 0.0
    return gap if gap <= _VIEW_HEADING_MAX_GAP_PT else None


def _view_heading_association(
    mark: str,
    context: Mapping[str, Any],
    *,
    gap: float,
) -> dict[str, Any]:
    return {
        "status": "associated",
        "kind": "view_heading_mark",
        "mark": mark,
        "mark_bbox": [round(value, 3) for value in context["heading_bbox"]],
        "view_heading": str(context.get("heading") or ""),
        "view_key": str(context.get("view_key") or ""),
        "gap_pt": round(float(gap), 3),
        "subject_identifier": f"TYPELEVEL:{mark}",
        "identity_scope": "type_level_view_heading",
        "property_name": PROPERTY_VIEW_OVERALL_EXTENT,
        "comparison_eligible": False,
        "reason": (
            "the printed element mark heads a bounded section/detail view on "
            "this sheet and an admitted dimension in the same printed column is "
            "taken as that view's overall extent; the association is affine to "
            "the view, not proof of physical-instance identity, and the measured "
            "property is the view extent rather than the element's own footprint"
        ),
    }


def _read_scales(spans: Sequence[_TextSpan], fallback: str | None) -> list[int]:
    """Read only standalone scale labels.

    A ratio such as ``1:52`` embedded in a load note (``1:52 kN``) is not a
    declared drawing scale. Requiring the whole native span to be the label
    prevents a nearby line from being validated against a scale that was never
    declared. The identity fallback is also required to be a standalone label.
    """
    found: set[int] = set()
    for span in spans:
        denominator = parse_scale_denominator(span.text)
        if denominator is not None and 5 <= denominator <= 500:
            found.add(denominator)
    if fallback:
        denominator = parse_scale_denominator(fallback.strip())
        if denominator is not None and 5 <= denominator <= 500:
            found.add(denominator)
    return sorted(found)


def _scale_error(span_pt: float, printed_value: float, scales: Sequence[int]) -> tuple[float, int | None]:
    if not scales or span_pt <= 0:
        return (999.0, None)
    best: tuple[float, int | None] = (999.0, None)
    for denominator in scales:
        mm_per_pt = 25.4 / 72.0 * denominator
        error = abs(span_pt * mm_per_pt - printed_value) / max(printed_value, 1.0)
        if error < best[0]:
            best = (error, denominator)
    return best


def _termination(
    index: SpatialIndex,
    *,
    orientation: str,
    boundary: float,
    line: float,
    size: float,
) -> _Termination | None:
    """A real perpendicular extension line or short termination tick.

    A long grid line crossing the dimension line is a valid extension line. The
    screen-space radius is derived from the printed text size, not a universal
    pixel constant.
    """
    axis_tolerance = max(1.0, 0.6 * size)
    perpendicular_tolerance = max(2.0, 1.0 * size)
    if orientation == "H":
        px, py = boundary, line
    else:
        px, py = line, boundary
    candidates: list[_Termination] = []
    for segment in index.near_point(
        px, py, max(axis_tolerance, perpendicular_tolerance) + 2.0
    ):
        if segment.tick_like:
            if orientation == "H":
                if (
                    abs(segment.cx - boundary) <= axis_tolerance * 1.6
                    and abs(segment.cy - line) <= perpendicular_tolerance
                ):
                    candidates.append(_Termination("tick", segment))
            else:
                if (
                    abs(segment.cy - boundary) <= axis_tolerance * 1.6
                    and abs(segment.cx - line) <= perpendicular_tolerance
                ):
                    candidates.append(_Termination("tick", segment))
        if segment.kind not in {"s", "d"} or not (2.0 <= segment.length <= 2000.0):
            continue
        if orientation == "H" and segment.vertical:
            if (
                abs(segment.x0 - boundary) <= axis_tolerance
                and min(segment.y0, segment.y1) - 0.5 <= line <= max(segment.y0, segment.y1) + 0.5
            ):
                candidates.append(_Termination("extension_line", segment))
        elif orientation == "V" and segment.horizontal:
            if (
                abs(segment.y0 - boundary) <= axis_tolerance
                and min(segment.x0, segment.x1) - 0.5 <= line <= max(segment.x0, segment.x1) + 0.5
            ):
                candidates.append(_Termination("extension_line", segment))
    if not candidates:
        return None

    def _rank(item: _Termination) -> tuple[int, float, float, float]:
        # GENERALIZATION-4D: an extension line is an extension line because its
        # own constant coordinate is the boundary. Ranking by the distance from
        # the segment's *centre* to the boundary let a long grid/extension line
        # that crosses the dimension line 3 pt away win over the short witness
        # line drawn at the recorded boundary. That made the persisted
        # termination evidence disagree with the measured span on six real
        # plumbing rows while the span itself was correct. Rank the anchor
        # coordinate first; the old centre/length ranking stays as a
        # deterministic tie-break.
        anchor = _termination_anchor(item, orientation)
        anchor_distance = (
            abs(anchor - boundary) if anchor is not None else float("inf")
        )
        return (
            0 if item.kind == "extension_line" else 1,
            round(anchor_distance, 3),
            abs(item.segment.cx - px) + abs(item.segment.cy - py),
            round(item.segment.length, 3),
        )

    candidates.sort(key=_rank)
    return candidates[0]


def _termination_anchor(termination: _Termination, orientation: str) -> float | None:
    """The coordinate this termination marks along the dimension line.

    An extension line crosses the dimension line at its own constant coordinate.
    A termination tick is a short stroke centred on the boundary. Both are real
    native geometry the producer already located; neither is inferred from the
    printed value.
    """

    segment = termination.segment
    if termination.kind == "extension_line":
        if orientation == "H":
            if abs(segment.x1 - segment.x0) > 0.6:
                return None
            return float(segment.x0)
        if abs(segment.y1 - segment.y0) > 0.6:
            return None
        return float(segment.y0)
    return float(segment.cx) if orientation == "H" else float(segment.cy)


def _termination_corroborated_boundaries(
    *,
    orientation: str,
    boundary0: float,
    boundary1: float,
    span_pt: float,
    scale_error: float,
    terminators: tuple[_Termination | None, _Termination | None],
    printed_value: float,
    scales: Sequence[int],
) -> tuple[float, float, float, float, int] | None:
    """Re-measure between the real terminations when the stroke span fails scale.

    Reference producers run the dimension-line stroke on past both extension
    lines, so ``abs(boundary1 - boundary0)`` overstates the measured extent by a
    fixed drafting overshoot. The same function already locates the two real
    terminations of the dimension, so the measured extent is available without
    any new detector.

    The correction is deliberately narrow:

    * it only applies when the stroke span does **not** already agree with the
      declared scale (a currently agreeing annotation is never re-measured);
    * both ends must carry a real termination whose own coordinate is read,
      never a value inferred from the printed text;
    * the corrected span must itself agree with the printed value at one of the
      assigned declared scales, under the same tolerance;
    * the corrected span may never exceed the stroke span, so the correction
      cannot widen a measurement to reach a nearby scale.

    Returns ``(boundary0, boundary1, span_pt, scale_error, scale_denominator)``
    or ``None`` when the stroke measurement stands.
    """

    if scale_error <= SCALE_AGREEMENT_TOLERANCE:
        return None
    if not scales or span_pt <= 0:
        return None
    first, second = terminators
    if first is None or second is None:
        return None
    anchor0 = _termination_anchor(first, orientation)
    anchor1 = _termination_anchor(second, orientation)
    if anchor0 is None or anchor1 is None:
        return None
    low, high = sorted((anchor0, anchor1))
    corrected_span = high - low
    if corrected_span <= 0.0 or corrected_span > span_pt + 1e-6:
        return None
    error, denominator = _scale_error(corrected_span, printed_value, scales)
    if denominator is None or error > SCALE_AGREEMENT_TOLERANCE:
        return None
    # Keep the original side order so downstream orientation logic is unchanged.
    if boundary0 <= boundary1:
        return low, high, corrected_span, error, denominator
    return high, low, corrected_span, error, denominator


def _candidate_is_footprint_edge(
    candidate: _LineCandidate, index: SpatialIndex
) -> bool:
    """True when the candidate stroke is itself one side of a closed footprint.

    A dimension line is a separate graphical claim outside the measured object.
    A footprint edge also has perpendicular termination geometry at both ends,
    but its two perpendicular sides continue on the *same* side of the line and
    are closed by an opposite parallel stroke. That closure is the cheat-sheet:
    it distinguishes a rectangle side from a dimension line without relying on
    a nearest-neighbour distance.
    """
    if candidate.terminations != 2:
        return False
    first, second = candidate.terminators
    if first is None or second is None:
        return False
    if first.kind != "extension_line" or second.kind != "extension_line":
        return False
    a, b = first.segment, second.segment
    if candidate.orientation == "V":
        if not (a.horizontal and b.horizontal):
            return False
        cross_a = (
            min(a.x0, a.x1) < candidate.line - 0.5
            and max(a.x0, a.x1) > candidate.line + 0.5
        )
        cross_b = (
            min(b.x0, b.x1) < candidate.line - 0.5
            and max(b.x0, b.x1) > candidate.line + 0.5
        )
        if cross_a or cross_b:
            # Extension lines that pass through the candidate are the normal
            # dimension layout, not a footprint side. A footprint side whose
            # construction lines cross it is a known rare ambiguity; it is not
            # admitted as a dimension line without other evidence.
            return False
        far_a = a.x0 if abs(a.x0 - candidate.line) > abs(a.x1 - candidate.line) else a.x1
        far_b = b.x0 if abs(b.x0 - candidate.line) > abs(b.x1 - candidate.line) else b.x1
        if abs(far_a - far_b) > 1.0 or abs(far_a - candidate.line) < 1.0:
            return False
        # An opposite parallel stroke must close the two far endpoints.
        for segment in index.near_point(far_a, (candidate.boundary0 + candidate.boundary1) / 2.0, 8.0):
            if segment.vertical and abs(segment.x0 - far_a) <= 1.0 and segment.length >= candidate.span_pt - 1.0:
                return True
        return False
    if not (a.vertical and b.vertical):
        return False
    cross_a = (
        min(a.y0, a.y1) < candidate.line - 0.5
        and max(a.y0, a.y1) > candidate.line + 0.5
    )
    cross_b = (
        min(b.y0, b.y1) < candidate.line - 0.5
        and max(b.y0, b.y1) > candidate.line + 0.5
    )
    if cross_a or cross_b:
        return False
    far_a = a.y0 if abs(a.y0 - candidate.line) > abs(a.y1 - candidate.line) else a.y1
    far_b = b.y0 if abs(b.y0 - candidate.line) > abs(b.y1 - candidate.line) else b.y1
    if abs(far_a - far_b) > 1.0 or abs(far_a - candidate.line) < 1.0:
        return False
    for segment in index.near_point((candidate.boundary0 + candidate.boundary1) / 2.0, far_a, 8.0):
        if segment.horizontal and abs(segment.y0 - far_a) <= 1.0 and segment.length >= candidate.span_pt - 1.0:
            return True
    return False


def _candidate_lines(
    span: _TextSpan,
    index: SpatialIndex,
    scales: Sequence[int],
) -> list[_LineCandidate]:
    orientation = span.orientation
    if orientation not in {"H", "V"}:
        return []
    size = span.size
    if size <= 0:
        return []
    text_extent = (span.x1 - span.x0) if orientation == "H" else (span.y1 - span.y0)
    text_mid = span.cx if orientation == "H" else span.cy
    line_coord = span.cy if orientation == "H" else span.cx
    max_gap = max(5.0, 2.4 * size)

    if orientation == "H":
        window = (
            text_mid - text_extent / 2.0 - 4.0 * size,
            span.cy - max_gap,
            text_mid + text_extent / 2.0 + 4.0 * size,
            span.cy + max_gap,
        )
    else:
        window = (
            span.cx - max_gap,
            text_mid - text_extent / 2.0 - 4.0 * size,
            span.cx + max_gap,
            text_mid + text_extent / 2.0 + 4.0 * size,
        )

    groups: list[dict[str, Any]] = []
    for segment in index.near_box(window, 0.5):
        if segment.kind not in {"s", "d"} or segment.style not in {"solid", "dashed"}:
            continue
        if orientation == "H" and not segment.horizontal:
            continue
        if orientation == "V" and not segment.vertical:
            continue
        coord = segment.cy if orientation == "H" else segment.cx
        if abs(coord - line_coord) > max_gap:
            continue
        for group in groups:
            if abs(float(group["coord"]) - coord) <= 0.75:
                group["segments"].append(segment)
                break
        else:
            groups.append({"coord": coord, "segments": [segment]})

    quantity = parse_linear_quantity(span.text)
    if quantity is None:
        return []
    printed_value = quantity.normalized_mm
    candidates: list[_LineCandidate] = []
    for group in groups:
        coord = float(group["coord"])
        if orientation == "H" and span.y0 + 0.5 < coord < span.y1 - 0.5:
            continue
        if orientation == "V" and span.x0 + 0.5 < coord < span.x1 - 0.5:
            continue
        intervals: list[tuple[float, float, Segment]] = []
        for segment in sorted(
            group["segments"],
            key=lambda item: min(item.x0, item.x1) if orientation == "H" else min(item.y0, item.y1),
        ):
            if orientation == "H":
                a, b = min(segment.x0, segment.x1), max(segment.x0, segment.x1)
            else:
                a, b = min(segment.y0, segment.y1), max(segment.y0, segment.y1)
            intervals.append((a, b, segment))

        best: tuple[float, float, float, str, tuple[Segment, ...]] | None = None
        #: Every reconstruction that the source geometry supports for this line
        #: group. If two different extents are viable, the printed value decides
        #: which one is measured, so the boundaries are not geometrically fixed.
        viable_extents: list[tuple[float, float]] = []
        for a, b, segment in intervals:
            if not (a - 0.75 <= text_mid <= b + 0.75):
                continue
            midpoint = (a + b) / 2.0
            alignment = abs(midpoint - text_mid)
            length = b - a
            if (
                alignment <= max(1.5 * size, text_extent / 2.0 + 1.5 * size)
                and length >= max(0.8 * size, text_extent * 0.3)
            ):
                viable_extents.append((a, b))
                error, _ = _scale_error(length, printed_value, scales)
                score = (0.0 if error <= 0.02 else 1000.0) + alignment + abs(coord - line_coord)
                if best is None or score < best[0]:
                    best = (score, a, b, "line_segment", (segment,))

        lefts = [item for item in intervals if item[1] <= text_mid + 1.0]
        rights = [item for item in intervals if item[0] >= text_mid - 1.0]
        if lefts and rights:
            left = max(lefts, key=lambda item: item[1])
            right = min(rights, key=lambda item: item[0])
            gap = right[0] - left[1]
            if (
                left[2] is not right[2]
                and -0.5 <= gap <= text_extent + 2.0 * size
            ):
                midpoint = (left[0] + right[1]) / 2.0
                alignment = abs(midpoint - text_mid)
                if alignment <= max(1.5 * size, text_extent / 2.0 + 1.5 * size):
                    length = right[1] - left[0]
                    viable_extents.append((left[0], right[1]))
                    error, _ = _scale_error(length, printed_value, scales)
                    score = (
                        (0.0 if error <= 0.02 else 1000.0)
                        + alignment
                        + abs(coord - line_coord)
                        + 2.0
                    )
                    if best is None or score < best[0]:
                        best = (score, left[0], right[1], "broken_line", (left[2], right[2]))

        if best is None:
            continue
        score, boundary0, boundary1, reconstruction, used = best
        geometry_selection_stable = len(
            {(round(a, 2), round(b, 2)) for a, b in viable_extents}
        ) <= 1
        span_pt = abs(boundary1 - boundary0)
        error, denominator = _scale_error(span_pt, printed_value, scales)
        terminators = (
            _termination(
                index,
                orientation=orientation,
                boundary=boundary0,
                line=coord,
                size=size,
            ),
            _termination(
                index,
                orientation=orientation,
                boundary=boundary1,
                line=coord,
                size=size,
            ),
        )
        boundary_basis = BOUNDARY_BASIS_STROKE
        stroke_span_pt: float | None = None
        stroke_span = span_pt
        corrected = _termination_corroborated_boundaries(
            orientation=orientation,
            boundary0=boundary0,
            boundary1=boundary1,
            span_pt=span_pt,
            scale_error=error,
            terminators=terminators,
            printed_value=printed_value,
            scales=scales,
        )
        if corrected is not None:
            # Placement evidence is unchanged: the printed value still sits on
            # this line. Only the measured extent is re-bounded.
            alignment = abs((boundary0 + boundary1) / 2.0 - text_mid)
            boundary0, boundary1, span_pt, error, denominator = corrected
            boundary_basis = BOUNDARY_BASIS_TERMINATION
            stroke_span_pt = stroke_span
            score = (
                (
                    0.0
                    if error <= SCALE_AGREEMENT_TOLERANCE
                    else 1000.0
                )
                + alignment
                + abs(coord - line_coord)
                + (2.0 if reconstruction == "broken_line" else 0.0)
            )
        candidates.append(
            _LineCandidate(
                orientation=orientation,
                line=coord,
                boundary0=boundary0,
                boundary1=boundary1,
                reconstruction=reconstruction,
                score=score,
                span_pt=span_pt,
                scale_error=error,
                scale_denominator=denominator,
                terminators=terminators,
                line_segments=used,
                termination_radius=max(2.0, 1.0 * size),
                boundary_basis=boundary_basis,
                stroke_span_pt=stroke_span_pt,
                geometry_selection_stable=geometry_selection_stable,
            )
        )
    return candidates


def _text_line_gap(
    candidate: _LineCandidate,
    text_bbox: tuple[float, float, float, float],
) -> float:
    """Distance from the printed value to a parallel dimension line.

    This is a *text-placement* tie-breaker only. It does not establish scale
    authority and it is used only when two candidates describe the same
    dimension chain (identical boundaries) and both already agree with the
    assigned scale.
    """

    x0, y0, x1, y1 = text_bbox
    if candidate.orientation == "H":
        if candidate.line < y0:
            return y0 - candidate.line
        if candidate.line > y1:
            return candidate.line - y1
        return 0.0
    if candidate.line < x0:
        return x0 - candidate.line
    if candidate.line > x1:
        return candidate.line - x1
    return 0.0


def _selection_geometry_stable(
    candidates: Sequence[_LineCandidate],
) -> tuple[bool, list[_LineCandidate]]:
    """Whether every value-plausible line measures the same extent.

    CONSTRUCTION REVIEW-18. A parallel line is a *plausible alternative* when it
    carries real termination geometry at both boundaries: for some printed value
    and one of the view's declared scales it could become the supported line.
    If two plausible lines measure different extents, the printed value is what
    chooses between them, so the selected extent is not geometrically fixed. The
    annotation remains a valid value-validated dimension, but no engineering
    subject built from it may be described as value-independent.

    Returns ``(stable, plausible_candidates)``.
    """

    plausible = [item for item in candidates if item.terminations == 2]
    extents = {(round(item.boundary0, 2), round(item.boundary1, 2)) for item in plausible}
    stable = (
        len(extents) <= 1
        and all(item.geometry_selection_stable for item in plausible)
    )
    return stable, plausible


def _reading_side_vector(span: _TextSpan) -> tuple[float, float] | None:
    """The direction from the printed text baseline towards its dimension line.

    A producer writes dimension text with its baseline offset from its own
    dimension line. The offset direction is a rotation of the text reading
    direction, not a page-global direction: upright horizontal text is above its
    line (downwards towards the line), text reading bottom-to-top has its line to
    the right, top-to-bottom to the left, and upside-down text above/below
    accordingly. This is text-layout evidence and does not use the number.
    """

    dx = float(span.direction_x or 0.0)
    dy = float(span.direction_y or 0.0)
    magnitude = math.hypot(dx, dy)
    if magnitude <= 0.0:
        return None
    dx /= magnitude
    dy /= magnitude
    if span.orientation == "H":
        # Screen coordinates have +y downwards. For left-to-right text the
        # baseline sits below the glyphs, so the line is below the bbox; for
        # right-to-left text it is above.
        return (0.0, 1.0 if dx >= 0.0 else -1.0)
    # Vertical text: rotate the reading direction by +90 degrees in the stored
    # (y-down) frame. (0,-1) reads bottom-to-top and gives (1,0) (line right);
    # (0,1) reads top-to-bottom and gives (-1,0) (line left).
    return (-dy, dx)


def _reading_side_gap(span: _TextSpan, candidate: _LineCandidate) -> float | None:
    """Signed distance from the text bbox to the line on its reading side.

    ``None`` means the text line direction and the candidate orientation are not
    compatible, so placement cannot be used as evidence. A small positive value
    means the line is immediately on the expected side; a small negative value
    means the text slightly overlaps its line, which producers also draw.
    """

    side = _reading_side_vector(span)
    if side is None:
        return None
    if candidate.orientation == "H":
        if abs(side[1]) < 0.5:
            return None
        return (
            candidate.line - span.y1
            if side[1] > 0.0
            else span.y0 - candidate.line
        )
    if abs(side[0]) < 0.5:
        return None
    return (
        candidate.line - span.x1
        if side[0] > 0.0
        else span.x0 - candidate.line
    )


def _candidate_alignment(span: _TextSpan, candidate: _LineCandidate) -> float:
    """Distance between the printed text centre and the measured extent midpoint."""

    text_center = span.cx if candidate.orientation == "H" else span.cy
    midpoint = (candidate.boundary0 + candidate.boundary1) / 2.0
    return abs(midpoint - text_center)


def _geometry_first_correspondence(
    span: _TextSpan,
    candidates: Sequence[_LineCandidate],
    *,
    max_gap: float,
) -> tuple[dict[str, Any], _LineCandidate | None]:
    """Fix a dimension line and extent from text/vector layout, without the value.

    CONSTRUCTION REVIEW-19. The cue is deliberately conservative and has two
    independent components that must agree:

    1. the printed text is centred on the candidate's measured extent, and
    2. the candidate line lies on the text's reading/baseline side at close
       placement distance.

    The winning candidate must be stable (one extent for its line group) and must
    beat every competing *different* extent by a clear alignment margin. If that
    is not true the cue is not decisive and the caller keeps the established
    value-validated association; the subject layer then withholds. No printed
    value participates in this decision.
    """

    size = float(span.size or 0.0)
    text_extent = (
        (span.x1 - span.x0) if span.orientation == "H" else (span.y1 - span.y0)
    )
    # A producer may left/right-align the number inside its own text box. The
    # robust centring test is therefore "does the extent midpoint fall under the
    # printed text box?", with the alignment distance used as the ranking margin.
    alignment_limit = max(
        GEOMETRY_FIRST_MAX_ALIGNMENT_PT, 0.5 * text_extent + 1.0
    )
    margin_limit = max(GEOMETRY_FIRST_MIN_MARGIN_PT, 0.35 * size)
    containment_tolerance = max(1.0, 0.5 * size)
    text_low = span.x0 if span.orientation == "H" else span.y0
    text_high = span.x1 if span.orientation == "H" else span.y1
    plausible = [
        item
        for item in candidates
        if item.terminations == 2 and item.geometry_selection_stable
    ]
    payload: dict[str, Any] = {
        "correspondence_version": GEOMETRY_CORRESPONDENCE_VERSION,
        "status": "not_qualified",
        "basis": "text_centre_extent_midpoint_and_reading_side",
        "value_used": False,
        "printed_value_used_for_selection": False,
        "thresholds": {
            "maximum_alignment_pt": round(alignment_limit, 3),
            "minimum_alignment_margin_pt": round(margin_limit, 3),
            "containment_tolerance_pt": round(containment_tolerance, 3),
            "maximum_reading_side_gap_pt": round(max_gap, 3),
        },
        "plausible_stable_count": len(plausible),
        "reason": None,
        "winner": None,
        "runner_up": None,
    }
    if not plausible:
        payload["reason"] = "no_stable_plausible_geometric_candidate"
        return payload, None

    text_center = span.cx if span.orientation == "H" else span.cy
    scored: list[tuple[tuple[float, int, float, float], _LineCandidate, float, float | None, bool, bool]] = []
    for item in plausible:
        alignment = _candidate_alignment(span, item)
        gap = _reading_side_gap(span, item)
        on_side = (
            gap is not None
            and -1.0 <= gap <= max_gap
        )
        containment = (
            min(item.boundary0, item.boundary1) - containment_tolerance
            <= text_center
            <= max(item.boundary0, item.boundary1) + containment_tolerance
        )
        extent_midpoint = (item.boundary0 + item.boundary1) / 2.0
        centred = (
            text_low - containment_tolerance
            <= extent_midpoint
            <= text_high + containment_tolerance
        )
        key = (
            round(alignment, 6),
            0 if on_side else 1,
            round(abs(gap), 6) if gap is not None else 999.0,
            round(item.line, 6),
        )
        scored.append((key, item, alignment, gap, containment, centred))
    scored.sort(key=lambda entry: entry[0])
    (
        winner_key,
        winner,
        winner_alignment,
        winner_gap,
        winner_contained,
        winner_centred,
    ) = scored[0]
    winner_extent = (round(winner.boundary0, 2), round(winner.boundary1, 2))
    competitors = [
        entry
        for entry in scored[1:]
        if (round(entry[1].boundary0, 2), round(entry[1].boundary1, 2))
        != winner_extent
    ]
    runner_up = competitors[0] if competitors else None
    margin = (
        runner_up[2] - winner_alignment
        if runner_up is not None
        else float("inf")
    )
    payload.update(
        {
            "text_centre_along_axis": round(text_center, 3),
            "reading_side_vector": (
                [round(value, 4) for value in _reading_side_vector(span) or ()]
                or None
            ),
            "winner": {
                "dimension_line": round(winner.line, 3),
                "boundaries": [
                    round(winner.boundary0, 3),
                    round(winner.boundary1, 3),
                ],
                "reconstruction": winner.reconstruction,
                "alignment_pt": round(winner_alignment, 3),
                "reading_side_gap_pt": (
                    round(winner_gap, 3) if winner_gap is not None else None
                ),
                "contained": winner_contained,
                "centred_under_text": winner_centred,
            },
            "runner_up": (
                {
                    "dimension_line": round(runner_up[1].line, 3),
                    "boundaries": [
                        round(runner_up[1].boundary0, 3),
                        round(runner_up[1].boundary1, 3),
                    ],
                    "alignment_pt": round(runner_up[2], 3),
                }
                if runner_up is not None
                else None
            ),
            "alignment_error_pt": round(winner_alignment, 3),
            "alignment_margin_pt": (
                round(margin, 3) if math.isfinite(margin) else None
            ),
            "identical_competing_extents": runner_up is None,
            "reading_side_gap_pt": (
                round(winner_gap, 3) if winner_gap is not None else None
            ),
        }
    )
    if not winner_contained:
        payload["reason"] = "text_centre_outside_measured_extent"
        return payload, None
    if not winner_centred:
        payload["reason"] = "extent_midpoint_not_under_printed_text"
        return payload, None
    if winner_gap is None or not (-1.0 <= winner_gap <= max_gap):
        payload["reason"] = "text_not_on_reading_side_of_line"
        return payload, None
    if winner_alignment > alignment_limit:
        payload["reason"] = "text_not_centred_on_measured_extent"
        return payload, None
    if runner_up is not None and margin < margin_limit:
        payload["reason"] = "competing_extent_alignment_margin_too_small"
        return payload, None
    payload["status"] = "qualified"
    payload["reason"] = "text_centre_and_reading_side_fix_the_extent"
    return payload, winner


def _value_independent_boundaries(
    candidate: _LineCandidate,
) -> tuple[float, float, str]:
    """Measured extent from termination anchors, never from the printed value.

    The producer's extension lines/termination ticks mark the measured points;
    the dimension-line stroke may run past them. When both ends carry a real
    anchor the anchored span is the independent measurement. The anchored span
    may never exceed the drawn stroke span (the same conservative rule as the
    value-validated correction), so this cannot widen a measurement.
    """

    if candidate.terminations == 2:
        first, second = candidate.terminators
        if first is not None and second is not None:
            anchor0 = _termination_anchor(first, candidate.orientation)
            anchor1 = _termination_anchor(second, candidate.orientation)
            if anchor0 is not None and anchor1 is not None:
                low, high = sorted((anchor0, anchor1))
                span = high - low
                if 0.0 < span <= candidate.span_pt + 1e-6:
                    return low, high, BOUNDARY_BASIS_TERMINATION
    return (
        candidate.boundary0,
        candidate.boundary1,
        candidate.boundary_basis,
    )


def _geometry_first_candidate(
    candidate: _LineCandidate,
    *,
    printed_value: float,
    scales: Sequence[int],
) -> _LineCandidate:
    """Return the same line with value-independent termination-bounded extents."""

    low, high, basis = _value_independent_boundaries(candidate)
    span_pt = abs(high - low)
    error, denominator = _scale_error(span_pt, printed_value, scales)
    if (
        abs(low - candidate.boundary0) <= 1e-9
        and abs(high - candidate.boundary1) <= 1e-9
        and abs(span_pt - candidate.span_pt) <= 1e-9
    ):
        return candidate
    stroke_span = (
        candidate.stroke_span_pt
        if candidate.stroke_span_pt is not None
        else candidate.span_pt
    )
    return replace(
        candidate,
        boundary0=low if candidate.boundary0 <= candidate.boundary1 else high,
        boundary1=high if candidate.boundary0 <= candidate.boundary1 else low,
        span_pt=span_pt,
        scale_error=error,
        scale_denominator=denominator,
        boundary_basis=basis,
        stroke_span_pt=(
            stroke_span if abs(stroke_span - span_pt) > 1e-9 else None
        ),
    )


def _status_for(candidate: _LineCandidate) -> str:
    if candidate.scale_agrees and candidate.terminations == 2:
        return STATUS_SUPPORTED
    if candidate.scale_agrees and candidate.terminations == 1:
        return STATUS_PARTIAL
    if candidate.terminations == 2:
        return STATUS_AMBIGUOUS
    return STATUS_REFUSED


def _reason_for(candidate: _LineCandidate, status: str) -> str:
    if status == STATUS_SUPPORTED:
        return (
            "printed value is centred on a real dimension line with termination "
            "geometry at both boundaries and the drawn span agrees with a scale "
            "declared on the same sheet; the printed value is the value source"
        )
    if status == STATUS_PARTIAL:
        return (
            "printed value and drawn span agree at a declared scale, but only one "
            "boundary has a real termination; retained as partial evidence"
        )
    if status == STATUS_AMBIGUOUS:
        if candidate.scale_agrees:
            return (
                "two plausible dimension lines remain for this printed value; "
                "the alternatives are recorded rather than choosing the nearest"
            )
        if candidate.scale_denominator is not None:
            return (
                "termination geometry exists at both boundaries, but the drawn "
                f"span does not agree with the nearest local view scale candidate "
                f"1:{candidate.scale_denominator}. This may be rebar spacing, a "
                "callout or another graphic measurement"
            )
        return (
            "termination geometry exists at both boundaries, but no admitted "
            "local view declaration supports the drawn span. This may be rebar "
            "spacing, a callout or another graphic measurement"
        )
    return (
        "no scale-consistent dimension line with termination geometry was "
        "established; the printed value is preserved but not admitted as an "
        "annotation"
    )


def _bbox_distance(
    a: tuple[float, float, float, float], b: tuple[float, float, float, float]
) -> float:
    dx = max(0.0, max(a[0], b[0]) - min(a[2], b[2]))
    dy = max(0.0, max(a[1], b[1]) - min(a[3], b[3]))
    return math.hypot(dx, dy)


def _local_rectangles(
    index: SpatialIndex,
    *,
    orientation: str,
    line: float,
    boundary0: float,
    boundary1: float,
    page_width: float,
    page_height: float,
) -> list[Rectangle]:
    """Closed footprints near an annotation, bounded to the drawing body."""
    rectangles = index.rectangles_with_axis_bounds(
        orientation=orientation,
        boundary0=boundary0,
        boundary1=boundary1,
        line=line,
        half_span=320.0,
        tolerance=1.0,
        styles=("solid", "dashed"),
        limit=1200,
    )
    result: list[Rectangle] = []
    for rectangle in rectangles:
        if rectangle.width > page_width * 0.8 or rectangle.height > page_height * 0.8:
            continue
        if orientation == "H":
            if abs(rectangle.x0 - boundary0) > 1.0 or abs(rectangle.x1 - boundary1) > 1.0:
                continue
            distance = min(abs(line - rectangle.y0), abs(line - rectangle.y1))
            limit = max(80.0, 4.0 * rectangle.height + 20.0)
        else:
            if abs(rectangle.y0 - boundary0) > 1.0 or abs(rectangle.y1 - boundary1) > 1.0:
                continue
            distance = min(abs(line - rectangle.x0), abs(line - rectangle.x1))
            limit = max(80.0, 4.0 * rectangle.width + 20.0)
        if distance <= 0.5 or distance > limit:
            continue
        result.append(rectangle)
    result.sort(
        key=lambda rectangle: (
            min(
                abs(line - rectangle.y0),
                abs(line - rectangle.y1),
            )
            if orientation == "H"
            else min(
                abs(line - rectangle.x0),
                abs(line - rectangle.x1),
            ),
            rectangle.width * rectangle.height,
            rectangle.key,
        )
    )
    return result


def _associate_geometry(
    candidate: _LineCandidate,
    index: SpatialIndex,
    *,
    page_width: float,
    page_height: float,
) -> dict[str, Any] | None:
    rectangles = _local_rectangles(
        index,
        orientation=candidate.orientation,
        line=candidate.line,
        boundary0=candidate.boundary0,
        boundary1=candidate.boundary1,
        page_width=page_width,
        page_height=page_height,
    )
    if not rectangles:
        return None
    best = rectangles[0]
    distance = (
        min(abs(candidate.line - best.y0), abs(candidate.line - best.y1))
        if candidate.orientation == "H"
        else min(abs(candidate.line - best.x0), abs(candidate.line - best.x1))
    )
    alternatives = [
        {
            "footprint": [round(value, 3) for value in rectangle.bbox],
            "style": rectangle.style,
            "distance_pt": round(
                min(
                    abs(candidate.line - rectangle.y0),
                    abs(candidate.line - rectangle.y1),
                )
                if candidate.orientation == "H"
                else min(
                    abs(candidate.line - rectangle.x0),
                    abs(candidate.line - rectangle.x1),
                ),
                3,
            ),
        }
        for rectangle in rectangles[1:5]
    ]
    status = "associated"
    reason = (
        "the annotation boundaries coincide with the two opposite edges of one "
        "closed native footprint; this is a geometric association only"
    )
    if alternatives:
        second_distance = alternatives[0]["distance_pt"]
        if abs(second_distance - round(distance, 3)) <= 2.0:
            status = "ambiguous_geometry"
            reason = (
                "more than one closed footprint shares the annotation boundaries "
                "within the drawing tolerance; the nearest footprint is not "
                "promoted to structural identity"
            )
    return {
        "status": status,
        "footprint": [round(value, 3) for value in best.bbox],
        "footprint_style": best.style,
        "distance_pt": round(distance, 3),
        "property_candidate": PROPERTY_EXTENT,
        "property_basis": "opposite_edges_aligned_with_annotation_boundaries",
        "alternatives": alternatives,
        "reason": reason,
    }


def _size_notes(spans: Sequence[_TextSpan]) -> list[_SizeNote]:
    notes: list[_SizeNote] = []
    for span in spans:
        text = " ".join((span.text or "").split())
        parsed = parse_size_note(text)
        if parsed is None:
            continue
        notes.append(
            _SizeNote(
                text=text,
                bbox=span.bbox,
                width_mm=parsed.width_mm,
                height_mm=parsed.height_mm,
                element_type=parsed.element_type,
                discipline=parsed.discipline,
                specialization=parsed.specialization,
            )
        )
    return notes


def _note_binding_for_pair(
    note: _SizeNote,
    horizontal: _LineCandidate,
    vertical: _LineCandidate,
    index: SpatialIndex,
    *,
    page_width: float,
    page_height: float,
) -> dict[str, Any] | None:
    if not (horizontal.scale_agrees and vertical.scale_agrees):
        return None
    footprint = index.rectangle_at(
        horizontal.boundary0,
        vertical.boundary0,
        horizontal.boundary1,
        vertical.boundary1,
        tolerance=1.0,
        styles=("solid", "dashed"),
    )
    if footprint is None:
        return None
    if footprint.width > page_width * 0.8 or footprint.height > page_height * 0.8:
        return None
    horizontal_distance = min(abs(horizontal.line - footprint.y0), abs(horizontal.line - footprint.y1))
    vertical_distance = min(abs(vertical.line - footprint.x0), abs(vertical.line - footprint.x1))
    # A dimension for a different view must not bind merely because it is near
    # the far edge of this footprint. The tolerance is tied to the footprint
    # size, not a page-wide constant.
    if horizontal_distance > max(40.0, 0.5 * footprint.height):
        return None
    if vertical_distance > max(40.0, 0.5 * footprint.width):
        return None
    if note.bbox[3] > footprint.y0 + 30.0:
        return None
    if abs(note.cx - ((footprint.x0 + footprint.x1) / 2.0)) > max(250.0, footprint.width * 2.0):
        return None
    note_distance = _bbox_distance(note.bbox, footprint.bbox)
    if note_distance > 350.0:
        return None
    return {
        "note_text": note.text,
        "note_bbox": [round(value, 3) for value in note.bbox],
        "declared_width_mm": note.width_mm,
        "declared_height_mm": note.height_mm,
        "element_type": note.element_type,
        "identity_scope": "type_level_local_detail",
        "comparison_eligible": False,
        "footprint": [round(value, 3) for value in footprint.bbox],
        "footprint_style": footprint.style,
        "horizontal_boundaries": [
            round(horizontal.boundary0, 3),
            round(horizontal.boundary1, 3),
        ],
        "vertical_boundaries": [
            round(vertical.boundary0, 3),
            round(vertical.boundary1, 3),
        ],
        "note_distance_pt": round(note_distance, 3),
        "horizontal_distance_pt": round(horizontal_distance, 3),
        "vertical_distance_pt": round(vertical_distance, 3),
        "reason": (
            "a printed size note names a local cast element and both printed "
            "dimensions independently agree with a closed footprint in the same "
            "detail view; this is type-level local evidence, not a physical "
            "instance identity or a cross-drawing comparison"
        ),
    }


def _link_existing_chain(
    footprint: Sequence[float],
    orientation: str,
    printed_value: float,
    admitted_chains: Sequence[Any],
) -> dict[str, Any] | None:
    for chain in admitted_chains or ():
        if getattr(chain, "validation_status", None) != VALID_OK:
            continue
        chain_footprint = tuple(float(v) for v in (getattr(chain, "footprint", ()) or ()))
        if len(chain_footprint) != 4:
            continue
        if any(abs(a - b) > 1.0 for a, b in zip(chain_footprint, footprint)):
            continue
        property_name = str(getattr(chain, "property_name", "") or "")
        direction = str(getattr(chain, "direction", "") or "")
        expected = "horizontal" if orientation == "H" else "vertical"
        if direction != expected:
            continue
        chain_value = getattr(chain, "value", None)
        chain_unit = getattr(chain, "unit", None)
        if chain_value is None or abs(float(chain_value) - float(printed_value)) > 0.5:
            continue
        if chain_unit is not None and str(chain_unit) != UNIT_MM:
            continue
        return {
            "linkage": "existing_admitted_chain",
            "chain_key": getattr(chain, "chain_key", None),
            "element_mark": getattr(chain, "element_mark", None),
            "element_type": getattr(chain, "element_type", None),
            "property_name": property_name,
            "validation_status": getattr(chain, "validation_status", None),
            "new_comparison": False,
            "reason": (
                "the geometric annotation independently reconstructs the same "
                "footprint extent as an existing admitted chain; no new "
                "comparison is emitted"
            ),
        }
    return None


#: A measured dimension line / termination point must be inside a segmented view
#: region within this tolerance to count as membership evidence.
_GEOMETRY_MEMBERSHIP_TOLERANCE_PT = 1.5


def _point_in_region(
    point: tuple[float, float],
    region: Sequence[float] | None,
    *,
    tolerance: float = _GEOMETRY_MEMBERSHIP_TOLERANCE_PT,
) -> bool:
    if region is None or len(region) != 4:
        return False
    x, y = point
    return (
        float(region[0]) - tolerance <= x <= float(region[2]) + tolerance
        and float(region[1]) - tolerance <= y <= float(region[3]) + tolerance
    )


def _views_containing_all(
    views: Sequence[DrawingView],
    points: Sequence[tuple[float, float]],
) -> list[DrawingView]:
    if not points:
        return []
    return [
        view
        for view in views
        if all(_point_in_region(point, view.region) for point in points)
    ]


def _termination_crosses_dimension(
    candidate: _LineCandidate,
    termination: _Termination,
) -> bool:
    """True when an extension-line stroke passes through the dimension line.

    A long grid line crossing the dimension line is accepted by
    ``_termination`` as an extension line, but it does not identify *which* of
    its two far endpoints is the measured boundary. Using either one as view
    membership evidence would be arbitrary, so a crossing termination makes the
    geometry ambiguous rather than one-sided.
    """

    if termination.kind != "extension_line":
        return False
    segment = termination.segment
    if candidate.orientation == "H":
        low, high = min(segment.x0, segment.x1), max(segment.x0, segment.x1)
    else:
        low, high = min(segment.y0, segment.y1), max(segment.y0, segment.y1)
    return low < candidate.line - 0.5 and high > candidate.line + 0.5


def _dimension_geometry_points(
    candidate: _LineCandidate,
) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    """Termination anchors on the line, and extension-line far endpoints.

    The far endpoint is where an extension line reaches the element boundary.
    Both point sets are native geometry; the printed value is not consulted.
    """

    low, high = sorted((candidate.boundary0, candidate.boundary1))
    line = candidate.line
    if candidate.orientation == "H":
        anchors = [(low, line), (high, line)]
    else:
        anchors = [(line, low), (line, high)]
    far_points: list[tuple[float, float]] = []
    for termination in candidate.terminators:
        if termination is None:
            continue
        if _termination_crosses_dimension(candidate, termination):
            continue
        segment = termination.segment
        if termination.kind == "extension_line":
            if candidate.orientation == "H":
                far = (
                    (segment.x0, segment.y0)
                    if abs(segment.y0 - line) >= abs(segment.y1 - line)
                    else (segment.x1, segment.y1)
                )
            else:
                far = (
                    (segment.x0, segment.y0)
                    if abs(segment.x0 - line) >= abs(segment.x1 - line)
                    else (segment.x1, segment.y1)
                )
        else:
            far = (segment.cx, segment.cy)
        far_points.append(far)
    return anchors, far_points


def _resolve_view_from_dimension_geometry(
    candidates: Sequence[_LineCandidate],
    detection: DrawingViewDetection,
) -> DrawingView | None:
    """Attribute a gutter label from its measured geometry, not its text box.

    GENERALIZATION-4B refused a label between views because its *text* location
    was ambiguous. The dimension itself, however, has real terminations and real
    extension lines. When every plausible candidate is bounded by geometry that
    belongs to exactly one segmented view, that view is authoritative. If any
    candidate is bounded by two views, or different candidates point at
    different views, the refusal is retained.

    Only independently segmented (``geometry_cluster``) views are considered;
    a page-scope or declaration-anchor relationship is never overridden.
    """

    views = [
        view
        for view in detection.views
        if getattr(view, "region_basis", "") == "geometry_cluster"
        and getattr(view, "region", None) is not None
    ]
    if len(views) < 2:
        return None
    strong = [item for item in candidates if item.terminations == 2]
    pool = strong or [item for item in candidates if item.terminations >= 1]
    if not pool:
        return None
    resolved: DrawingView | None = None
    for candidate in pool:
        if any(
            termination is not None
            and _termination_crosses_dimension(candidate, termination)
            for termination in candidate.terminators
        ):
            # A crossing grid line means the measured boundary is not one-sided.
            return None
        anchors, far_points = _dimension_geometry_points(candidate)
        far_available = len(far_points) == 2
        anchor_views = _views_containing_all(views, anchors)
        far_views = (
            _views_containing_all(views, far_points) if far_available else []
        )
        # A dimension whose two element-boundary endpoints are not both inside
        # one view crosses or ambiguously connects views. Do not accept it just
        # because the dimension line itself happens to lie on one view's edge.
        if far_available and len(far_views) != 1:
            return None
        view: DrawingView | None = None
        if len(anchor_views) == 1:
            only = anchor_views[0]
            if far_available and far_views[0].view_key != only.view_key:
                return None
            view = only
        elif not anchor_views and far_available and len(far_views) == 1:
            view = far_views[0]
        if view is None:
            return None
        if resolved is None:
            resolved = view
        elif resolved.view_key != view.view_key:
            return None
    return resolved


def _geometry_membership_assignment(
    detection: DrawingViewDetection,
    view: DrawingView,
    text_bbox: Sequence[float],
) -> ViewAssignment:
    from .drawing_views import _other_page_declarations

    return ViewAssignment(
        view_key=view.view_key,
        assignment="dimension_line_geometry",
        status="explicit",
        applicable_scales=tuple(view.applicable_scales),
        scale_authority="view_declaration",
        nearest_distance_pt=None,
        evidence={
            "view_heading": view.heading,
            "scope_kind": view.scope_kind,
            "region_basis": view.region_basis,
            "view_membership": "dimension_line_geometry",
            "membership_basis": (
                "both termination anchors, or both extension-line far endpoints, "
                "lie inside exactly one segmented view"
            ),
            "segmentation_version": VIEW_SEGMENTATION_VERSION,
            "other_page_declarations": _other_page_declarations(
                detection, view, text_bbox
            ),
        },
    )


def _subject_evidence_for(annotation: DimensionAnnotation) -> dict[str, Any]:
    """Build the additive value-independent subject evidence for one annotation.

    It is computed from the final persisted annotation fields, after every
    post-processing rule (note binding, view-heading pruning, mark ambiguity) has
    settled, so the recorded stage always matches the row it describes.
    """

    evidence = (
        annotation.evidence
        if isinstance(annotation.evidence, Mapping)
        else {}
    )
    return build_subject_evidence(
        annotation_key=annotation.annotation_key,
        page_uid=annotation.page_uid,
        printed_text=annotation.printed_text,
        printed_value=annotation.printed_value,
        orientation=annotation.orientation,
        coordinate_orientation=str(
            evidence.get("coordinate_orientation") or annotation.orientation
        ),
        dimension_line=annotation.dimension_line,
        boundaries=annotation.boundaries,
        span_pt=annotation.span_pt,
        termination=annotation.termination,
        declared_scale_denominator=annotation.declared_scale_denominator,
        scale_error=annotation.scale_error,
        scale_agreement=annotation.scale_agreement,
        view_key=annotation.view_key,
        view_assignment=annotation.view_assignment,
        view_scale_status=annotation.view_scale_status,
        applicable_scales=annotation.applicable_scales,
        scale_authority=annotation.scale_authority,
        association=annotation.association,
        mark_association=evidence.get("mark_association"),
        mark_refusal=evidence.get("mark_refusal"),
        member_profile_refusal=evidence.get("member_profile_refusal"),
        leader_component_refusal=evidence.get("leader_component_refusal"),
        note_binding=annotation.note_binding,
        property_name=annotation.property_name,
        element_type=annotation.element_type,
        identity_scope=annotation.identity_scope,
        alternatives=annotation.alternatives,
        status=annotation.status,
        unit_status=annotation.unit_status,
        coordinate_frame=str(
            evidence.get("coordinate_frame") or COORD_FRAME_CROPBOX_UNROTATED
        ),
        page_rotation=evidence.get("page_rotation"),
        evidence_origin=evidence.get("evidence_origin") or "native",
        measurement_subject=evidence.get("measurement_subject_candidate"),
        geometry_first_qualified=bool(
            (
                (evidence.get("candidate_selection") or {}).get("geometry_first")
                or {}
            ).get("status")
            == "qualified"
            and (evidence.get("candidate_selection") or {}).get(
                "geometry_first_applied"
            )
            is True
            and (evidence.get("candidate_selection") or {}).get(
                "subject_geometry_qualified"
            )
            is True
        ),
    )


def attach_measurement_subjects(
    annotations: Sequence[DimensionAnnotation],
    candidates: Mapping[str, Mapping[str, Any]] | None,
) -> list[DimensionAnnotation]:
    """Attach one page's measurement-subject candidates to its annotations.

    ADAPTIVE ENGINE-2A. The grid-axis classifier runs over already persisted
    annotation geometry and views, so this step is deliberately separate from
    annotation reconstruction. A candidate never changes the annotation status,
    its dimension geometry or its existing element subject. When the candidate
    is admitted at stage E it supplies the annotation's engineering property;
    otherwise it stays explicit withheld evidence.
    """

    if not candidates:
        return list(annotations)
    out: list[DimensionAnnotation] = []
    for annotation in annotations:
        candidate = candidates.get(annotation.annotation_key)
        if not isinstance(candidate, Mapping):
            out.append(annotation)
            continue
        evidence = dict(annotation.evidence)
        evidence["measurement_subject_candidate"] = dict(candidate)
        provisional = replace(annotation, evidence=evidence)
        subject = _subject_evidence_for(provisional)
        evidence.pop("measurement_subject_candidate", None)
        evidence["geometric_subject"] = subject
        semantic = subject.get("semantic_subject") or {}
        if (
            str(subject.get("highest_stage") or "") == STAGE_E
            and str(semantic.get("category") or "")
            in MEASUREMENT_SUBJECT_CATEGORIES
        ):
            updated = replace(
                provisional,
                evidence=evidence,
                property_name=semantic.get("property"),
                identity_scope=semantic.get("identity_scope"),
                element_type=None,
            )
        else:
            updated = replace(provisional, evidence=evidence)
        out.append(updated)
    return out


def _stage_subject_record(
    annotation: DimensionAnnotation, view_key: str
) -> dict[str, Any] | None:
    """Extract the admitted stage-E subject record used for correspondence."""

    evidence = annotation.evidence if isinstance(annotation.evidence, Mapping) else {}
    subject = evidence.get("geometric_subject") or {}
    if str(subject.get("highest_stage") or "") not in {STAGE_E, STAGE_F}:
        return None
    semantic = subject.get("semantic_subject")
    if not isinstance(semantic, Mapping) or not semantic.get("value_independent"):
        return None
    return {
        "annotation_key": annotation.annotation_key,
        "page_uid": annotation.page_uid,
        "view_key": view_key,
        "category": semantic.get("category"),
        "identifier": semantic.get("identifier"),
        "type_label": semantic.get("type_label") or semantic.get("identifier"),
        "property": semantic.get("property"),
        "direction": semantic.get("direction"),
        "value": annotation.printed_value,
        "unit": (
            annotation.printed_unit
            or (
                "mm"
                if str(annotation.unit_status or "")
                == "inferred_construction_mm_convention"
                else None
            )
        ),
        "identity_key": semantic.get("identity_key"),
        "component_instance_key": semantic.get("component_instance_key"),
        "evidence_bbox": list(annotation.text_bbox) if annotation.text_bbox else None,
        "footprint": (subject.get("geometric_subject") or {}).get("association", {}).get("footprint")
        if isinstance(subject.get("geometric_subject"), Mapping)
        else None,
    }


def _record_near_callout_pointer(
    record: Mapping[str, Any], pointer_tip: Sequence[float] | None
) -> bool:
    if not pointer_tip:
        return False
    try:
        x, y = float(pointer_tip[0]), float(pointer_tip[1])
    except (TypeError, ValueError, IndexError):
        return False
    for box in (record.get("evidence_bbox"), record.get("footprint")):
        if not box or len(box) != 4:
            continue
        try:
            x0, y0, x1, y1 = (float(value) for value in box)
        except (TypeError, ValueError):
            continue
        if x0 - 90.0 <= x <= x1 + 90.0 and y0 - 90.0 <= y <= y1 + 90.0:
            return True
    return False


def _box_area(box: Sequence[float]) -> float:
    x0, y0, x1, y1 = (float(value) for value in box)
    return max(0.0, x1 - x0) * max(0.0, y1 - y0)


def _footprint_matches_component(
    record: Mapping[str, Any], component: Sequence[float]
) -> bool:
    """True when a stage-E footprint is the pointer-localized component.

    Only a persisted *footprint* is compared. A text bbox is not a component
    boundary and is deliberately never used here, so a dimension label printed
    near the pointer cannot be mistaken for the component the pointer reaches.
    """

    footprint = record.get("footprint")
    if not footprint or len(footprint) != 4:
        return False
    try:
        fx0, fy0, fx1, fy1 = (float(value) for value in footprint)
        cx0, cy0, cx1, cy1 = (float(value) for value in component)
    except (TypeError, ValueError):
        return False
    inter_x0 = max(fx0, cx0)
    inter_y0 = max(fy0, cy0)
    inter_x1 = min(fx1, cx1)
    inter_y1 = min(fy1, cy1)
    inter = max(0.0, inter_x1 - inter_x0) * max(0.0, inter_y1 - inter_y0)
    if inter <= 0.0:
        return False
    union = (
        _box_area((fx0, fy0, fx1, fy1))
        + _box_area((cx0, cy0, cx1, cy1))
        - inter
    )
    if union <= 0.0:
        return False
    iou = inter / union
    footprint_area = _box_area((fx0, fy0, fx1, fy1))
    coverage = inter / footprint_area if footprint_area > 0.0 else 0.0
    return iou >= 0.5 or coverage >= 0.7


def _source_subjects_for_localization(
    records: Sequence[Mapping[str, Any]],
    localization: Mapping[str, Any] | None,
) -> list[dict[str, Any]]:
    """Source stage-E records bound to the pointer-localized component.

    A region/assembly localization selects no component subject. A component
    localization accepts only a stage-E record whose persisted footprint is the
    same closed component. This prevents an unrelated nearby subject from being
    promoted merely because it is close to the pointer.
    """

    if not isinstance(localization, Mapping):
        return []
    status = str(localization.get("status") or "")
    if status != SOURCE_POINTER_COMPONENT:
        return []
    components = localization.get("components") or []
    if len(components) != 1:
        return []
    component = components[0].get("bbox") if isinstance(components[0], Mapping) else None
    if not component or len(component) != 4:
        return []
    return [
        dict(record)
        for record in records
        if _footprint_matches_component(record, component)
    ]


def _bind_cross_view_relationships(
    annotations: Sequence[DimensionAnnotation],
    callouts: Sequence[Any],
    *,
    page_identity: Mapping[str, Any] | None = None,
    geometry: Sequence[Any] | None = None,
    spatial_index: Any = None,
    views: Sequence[Any] = (),
    page_width: float | None = None,
    page_height: float | None = None,
) -> tuple[list[DimensionAnnotation], list[dict[str, Any]]]:
    """Attach admitted printed-callout evidence to stage-E annotations.

    GENERALIZATION-4F first localizes the callout's native pointer to source
    drawing geometry. The result separates four facts that must never be
    conflated:

    * the printed view relationship (source view -> target view);
    * what the source pointer actually reaches (component or region);
    * the single target component instance localized by the target view;
    * a same-instance property correspondence across the two views.

    A view reference alone never proves that every object in the referenced
    detail is the object at the pointer. A region/assembly relationship is
    recorded truthfully; it never admits a subject property pair.

    A same-subject correspondence additionally requires native printed sheet
    identity. A filename-only, OCR-only, conflicting or missing page identity
    can admit the printed view relationship but never a subject property pair.
    """

    if not callouts:
        return list(annotations), []
    views_by_key = {
        str(getattr(view, "view_key", "") or ""): view for view in (views or ())
    }
    by_view: dict[str, list[dict[str, Any]]] = {}
    for annotation in annotations:
        if not annotation.view_key:
            continue
        record = _stage_subject_record(annotation, str(annotation.view_key))
        if record is not None:
            by_view.setdefault(str(annotation.view_key), []).append(record)

    updates: dict[str, dict[str, Any]] = {}
    relationships: list[dict[str, Any]] = []
    for callout in callouts:
        if not getattr(callout, "admitted", False):
            continue
        target_key = str(getattr(callout, "target_view_key", "") or "")
        source_key = str(getattr(callout, "source_view_key", "") or "")
        # GENERALIZATION-4F: localize the pointer to real source drawing
        # geometry before any subject claim. The callout's own balloon strokes
        # are excluded inside the localizer.
        localization: dict[str, Any] | None = None
        if spatial_index is not None or geometry:
            source_view = views_by_key.get(source_key)
            localization = localize_source_pointer(
                pointer_tip=getattr(callout, "pointer_tip", None),
                pointer_segments=getattr(callout, "pointer_segments", ()) or (),
                label_bbox=getattr(callout, "label_bbox", None),
                source_view_key=source_key or None,
                source_view_basis=getattr(callout, "source_view_basis", None),
                source_view_region=(
                    getattr(source_view, "region", None)
                    if source_view is not None
                    else None
                ),
                geometry=geometry,
                index=spatial_index,
                page_width=page_width,
                page_height=page_height,
            )
        target_subjects = by_view.get(target_key, [])
        source_pool = by_view.get(source_key, [])
        if localization is not None:
            source_subjects = _source_subjects_for_localization(
                source_pool, localization
            )
        else:
            source_subjects = [
                record
                for record in source_pool
                if _record_near_callout_pointer(
                    record, getattr(callout, "pointer_tip", None)
                )
            ]
        if not target_subjects:
            relationships.append(
                {
                    "callout": callout.to_dict(),
                    "stage_f": {
                        "stage": STAGE_F,
                        "qualified": False,
                        "status": "withheld_target_has_no_admitted_component_instance",
                        "reason": (
                            "the printed callout admits the view relationship, but "
                            "the target view has no admitted stage-E subject"
                        ),
                        "source_pointer_localization": localization,
                        "comparison_admitted": False,
                    },
                    "target_annotation_keys": [],
                }
            )
            continue
        payload = cross_view_correspondence_payload(
            callout={
                **callout.to_dict(),
                "basis": "printed_native_callout_balloon_and_unique_view_label",
                "page_identity": dict(page_identity or {}),
            },
            target_subjects=target_subjects,
            source_subjects=source_subjects,
            source_pointer=localization,
        )
        identity_authority = str(
            (page_identity or {}).get("authority") or ""
        )
        if identity_authority != "native_printed" and payload.get("qualified"):
            # A printed view relationship does not require the sheet number, but
            # a *same-subject* property correspondence does. A filename-only,
            # OCR-supported, ambiguous or missing sheet identity is recorded as
            # an explicit blocker instead of being silently promoted. A
            # region/assembly relationship does not claim a subject and is not
            # downgraded by this gate.
            payload["qualified"] = False
            payload["correspondence_admitted"] = False
            payload["status"] = "withheld_page_identity_authority_unproven"
            payload["reason"] = (
                "the printed callout admits the view relationship, but the page "
                "has no native printed title-block sheet identity; a subject "
                "property correspondence requires native identity authority"
            )
            payload["subject_correspondence"]["admitted"] = False
            payload["required_evidence"] = [
                "native printed title-block sheet identity",
                *list(payload.get("required_evidence") or []),
            ]
        payload["view_relationship"]["page_identity"] = {
            "drawing_identifier": (page_identity or {}).get("drawing_identifier"),
            "identifier_source": (page_identity or {}).get("identifier_source"),
            "agreement": (page_identity or {}).get("agreement"),
            "authority": identity_authority or "unresolved",
        }
        target_instance_keys = {
            str(record.get("component_instance_key") or record.get("identity_key") or "")
            for record in target_subjects
        }
        target_annotation_keys: list[str] = []
        if len(target_instance_keys) == 1:
            instance_key = next(iter(target_instance_keys))
            for record in target_subjects:
                if (
                    str(record.get("component_instance_key") or record.get("identity_key") or "")
                    != instance_key
                ):
                    continue
                annotation_key = str(record.get("annotation_key") or "")
                if annotation_key:
                    updates[annotation_key] = payload
                    target_annotation_keys.append(annotation_key)
        relationships.append(
            {
                "callout": callout.to_dict(),
                "stage_f": payload,
                "target_annotation_keys": sorted(target_annotation_keys),
            }
        )

    if not updates:
        return list(annotations), relationships
    out: list[DimensionAnnotation] = []
    for annotation in annotations:
        payload = updates.get(annotation.annotation_key)
        if payload is None:
            out.append(annotation)
            continue
        evidence = dict(annotation.evidence or {})
        subject = dict(evidence.get("geometric_subject") or {})
        stages = dict(subject.get("stages") or {})
        stages["F_cross_view_subject_correspondence_qualified"] = {
            "stage": STAGE_F,
            "qualified": bool(payload.get("qualified")),
            "status": payload.get("status"),
            "reason": payload.get("reason"),
            "view_relationship_admitted": bool(
                (payload.get("view_relationship") or {}).get("admitted")
            ),
            "subject_correspondence_admitted": bool(
                (payload.get("subject_correspondence") or {}).get("admitted")
            ),
            "region_correspondence_admitted": bool(
                payload.get("region_correspondence_admitted")
            ),
            "correspondence_scope": payload.get("correspondence_scope"),
            "source_pointer_status": (
                (payload.get("source_pointer_localization") or {}).get("status")
            ),
            "comparison_admitted": False,
        }
        subject["cross_view_correspondence"] = payload
        subject["stages"] = stages
        if payload.get("qualified"):
            subject["highest_stage"] = STAGE_F
            subject["stage"] = STAGE_F
            subject["stage_name"] = STAGE_NAMES.get(STAGE_F)
        # Stage G remains false: a callout is not a comparison.
        evidence["geometric_subject"] = subject
        out.append(replace(annotation, evidence=evidence))
    return out, relationships


def detect_dimension_annotations(
    *,
    page_uid: str,
    spans: Iterable[Any],
    geometry: Iterable[Any],
    page_width: float,
    page_height: float,
    scale: str | None = None,
    geometry_version: str | None = None,
    admitted_chains: Sequence[Any] = (),
    drawing_title: str | None = None,
    drawing_identifier: str | None = None,
    drawing_identity_authority: str | None = None,
    drawing_identity_source: str | None = None,
    drawing_identity_agreement: str | None = None,
    rotation: int = 0,
) -> DimensionAnnotationDetection:
    """Reconstruct general printed-dimension annotations on one page.

    ``admitted_chains`` is provenance only: a geometric annotation that matches
    an existing admitted S2 footprint is linked to that chain, never converted
    into a second comparison.

    ``drawing_title`` classifies schedule/notes sheets. Such a sheet still
    records its located values (so the reviewer can see them), but no value on it
    is promoted into an element-mark association.
    """
    frame = try_page_frame(page_width, page_height, rotation)
    if frame is None:
        # An unknown rotation must never be silently treated as upright.
        return DimensionAnnotationDetection((), 0, 0, 0)
    normalised = [span for span in (_text_span(item) for item in spans) if span is not None]
    page_role = classify_page_role(drawing_title)
    geometry_items = tuple(geometry)
    index = SpatialIndex(geometry_items)
    view_detection = detect_drawing_views(
        page_uid=page_uid,
        spans=normalised,
        geometry=geometry_items,
        page_width=page_width,
        page_height=page_height,
        fallback_scale=scale,
        rotation=frame.rotation,
    )
    notes = _size_notes(normalised)
    mark_labels = (
        _mark_labels(
            normalised,
            page_width=page_width,
            page_height=page_height,
            frame=frame,
        )
        if page_role == "drawing"
        else []
    )
    view_heading_contexts = (
        _view_heading_contexts(view_detection.views)
        if page_role == "drawing"
        else {}
    )
    view_label_roles = (
        _classify_view_label_roles(mark_labels, normalised)
        if page_role == "drawing"
        else {}
    )
    component_labels = (
        _component_label_candidates(
            normalised,
            page_width=page_width,
            page_height=page_height,
            frame=frame,
        )
        if page_role == "drawing"
        else []
    )

    printed_values = 0
    with_line = 0
    without_line = 0
    annotations: list[DimensionAnnotation] = []

    for span in normalised:
        # CONSTRUCTION REVIEW-16: admit any printed text the shared unified
        # quantity model classifies as a linear length. This widens the historical
        # bare-integer gate to metric values carrying their own unit and to
        # imperial feet-and-inches notation, while refusing non-length
        # quantities. The bare-integer path is unchanged.
        quantity = parse_linear_quantity(span.text)
        if quantity is None:
            continue
        size_ok = (
            NATIVE_ANNOTATION_MIN_SIZE_PT
            <= span.size
            <= NATIVE_ANNOTATION_MAX_SIZE_PT
        )
        if not size_ok and span.evidence_origin == "ocr":
            # Scanned/dimension text can be physically larger on the page. This
            # wider band is limited to OCR-originated spans and never relaxes the
            # native vector-text band.
            size_ok = 4.0 <= span.size <= OCR_ANNOTATION_MAX_SIZE_PT
        if not size_ok:
            continue
        if span.orientation is None or _in_titleblock(
            span, page_width, page_height, frame
        ):
            continue
        display_orientation = frame.display_orientation(span.orientation)
        display_direction = frame.to_display_direction(
            span.direction_x, span.direction_y
        )
        printed_value = quantity.normalized_mm
        if not (20.0 <= printed_value <= 20000.0):
            continue
        assignment = view_detection.assignment_for(span.bbox)
        local_scales = tuple(
            dict.fromkeys(
                (*assignment.applicable_scales, *assignment.candidate_scales)
            )
        )
        printed_values += 1
        explicit_quantity_unit = quantity.unit is not None
        candidates = _candidate_lines(span, index, local_scales)
        if not candidates:
            # Stage A is a valid observation even when no line geometry was
            # found. Persist it as `observed` so the reviewer can see the exact
            # missing evidence instead of the value disappearing from the audit.
            without_line += 1
            if explicit_quantity_unit:
                unit, unit_status = "mm", quantity.unit_status
            else:
                unit, unit_status = unit_status_for(
                    annotation_kind="unclassified_numeric_annotation",
                    scale_authority=assignment.scale_authority,
                    unit_authority=view_detection.unit_authority,
                )
            annotations.append(
                DimensionAnnotation(
                    annotation_key=_stable_annotation_key(
                        page_uid,
                        display_orientation,
                        span.text,
                        round(span.cx, 1),
                        round(span.cy, 1),
                        None,
                        None,
                        None,
                    ),
                    page_uid=page_uid,
                    stage=STAGE_ANNOTATION,
                    status=STATUS_OBSERVED,
                    printed_text=span.text,
                    printed_value=printed_value,
                    # Engineering orientation is seen on the displayed sheet.
                    # Coordinates below remain stored-frame evidence anchors.
                    orientation=display_orientation,
                    text_bbox=span.bbox,
                    dimension_line=None,
                    boundaries=None,
                    span_pt=None,
                    implied_mm_per_pt=None,
                    declared_scale_denominator=None,
                    scale_error=None,
                    scale_agreement=False,
                    termination={},
                    alternatives=(),
                    association=None,
                    note_binding=None,
                    linkage=None,
                    property_name=None,
                    element_type=None,
                    identity_scope=None,
                    comparison_eligible=False,
                    reason=(
                        "printed value is dimension-like, but no plausible "
                        "dimension line with termination geometry was found; "
                        "retained as a located printed value only (stage A)"
                    ),
                    evidence={
                        "value_source": VALUE_SOURCE_PRINTED_TEXT,
                        "evidence_origin": span.evidence_origin,
                        "unit": unit,
                        "unit_status": unit_status,
                        "quantity": quantity.to_evidence(),
                        "notation_kind": classify_printed_notation(span.text),
                        "declared_scales": list(local_scales),
                        "view": assignment.to_evidence(),
                        "page_role": page_role,
                        "geometry_version": geometry_version,
                        "line_segments": [],
                        "text_bbox": [round(value, 3) for value in span.bbox],
                        "text_direction": [
                            round(span.direction_x, 4),
                            round(span.direction_y, 4),
                        ],
                        "text_direction_display": [
                            round(display_direction[0], 4),
                            round(display_direction[1], 4),
                        ],
                        "coordinate_frame": COORD_FRAME_CROPBOX_UNROTATED,
                        "coordinate_orientation": span.orientation,
                        "engineering_orientation": display_orientation,
                        "page_rotation": frame.rotation,
                        "page_size_pt": [round(page_width, 3), round(page_height, 3)],
                    },
                    view_key=assignment.view_key,
                    view_assignment=assignment.assignment,
                    view_scale_status=assignment.status,
                    applicable_scales=assignment.applicable_scales,
                    scale_authority=assignment.scale_authority,
                    printed_unit=("mm" if explicit_quantity_unit else unit),
                    unit_status=unit_status,
                    annotation_kind=(
                        "linear_dimension"
                        if explicit_quantity_unit
                        else "unclassified_numeric_annotation"
                    ),
                    property_status="none",
                )
            )
            continue
        with_line += 1
        # GENERALIZATION-4C: when the printed label itself could not be assigned
        # (typically a lane/gutter between two segmented views), try the measured
        # dimension geometry instead of the text position. A valid explicit view
        # relationship is never overridden; only an unresolved label is retried,
        # and the retry must re-verify that the recomputed scale-qualified
        # candidate still belongs to exactly one view.
        if assignment.view_key is None and view_detection.views:
            geometry_view = _resolve_view_from_dimension_geometry(
                candidates, view_detection
            )
            if geometry_view is not None:
                recandidates = _candidate_lines(
                    span,
                    index,
                    tuple(geometry_view.applicable_scales),
                )
                verified = (
                    _resolve_view_from_dimension_geometry(
                        recandidates, view_detection
                    )
                    if recandidates
                    else None
                )
                if (
                    verified is not None
                    and verified.view_key == geometry_view.view_key
                ):
                    candidates = recandidates
                    local_scales = tuple(geometry_view.applicable_scales)
                    assignment = _geometry_membership_assignment(
                        view_detection, geometry_view, span.bbox
                    )
        candidates.sort(key=lambda item: (item.score, item.line, item.boundary0))
        score_preferred = candidates[0]
        force_ambiguous_scale = False
        resolved_best = None
        if assignment.assignment == "ambiguous_local":
            agreeing = [
                item
                for item in candidates
                if item.scale_agrees
                and item.scale_denominator in assignment.candidate_scales
            ]
            denominators = {
                item.scale_denominator
                for item in agreeing
                if item.scale_denominator is not None
            }
            if len(denominators) == 1:
                denominator = next(iter(denominators))
                view_key = assignment.candidate_views.get(denominator)
                if view_key:
                    resolved_best = agreeing[0]
                    assignment = replace(
                        assignment,
                        view_key=view_key,
                        assignment="local_scale_agreement",
                        status="explicit",
                        applicable_scales=(denominator,),
                        scale_authority=(
                            "view_declaration_scale_agreement"
                        ),
                        evidence={
                            **dict(assignment.evidence),
                            "resolved_by": (
                                "the printed value and the measured span agree "
                                "with exactly one local declaration"
                            ),
                            "resolved_denominator": denominator,
                            "resolved_view_key": view_key,
                        },
                    )
            elif len(denominators) > 1:
                # Different declarations agree with different candidate lines.
                # That is not a unique scale, so validation must stay refused.
                force_ambiguous_scale = True
        best = resolved_best or score_preferred
        geometry_selection_stable, plausible_candidates = (
            _selection_geometry_stable(candidates)
        )
        value_validated_basis = (
            "single_plausible_line"
            if len(plausible_candidates) <= 1
            else "identical_plausible_extent"
            if geometry_selection_stable
            else "value_validated_competing_extent"
        )
        selection_basis = value_validated_basis
        # CONSTRUCTION REVIEW-19: Operation A. The layout/vector cue fixes the
        # line and the measured extent without the printed value. It is applied
        # only where CR18 established that the value could have selected a
        # different extent, so already-stable annotations are unchanged.
        geometry_first_payload, geometry_first_candidate = (
            _geometry_first_correspondence(
                span,
                candidates,
                max_gap=max(5.0, 2.4 * span.size),
            )
        )
        geometry_first_applied = False
        if (
            geometry_first_payload.get("status") == "qualified"
            and geometry_first_candidate is not None
            and not geometry_selection_stable
            and not force_ambiguous_scale
            and assignment.status == "explicit"
            and str(getattr(span, "evidence_origin", "native") or "native") == "native"
        ):
            best = _geometry_first_candidate(
                geometry_first_candidate,
                printed_value=printed_value,
                scales=local_scales,
            )
            selection_basis = "geometry_first_correspondence"
            geometry_first_applied = True
        subject_geometry_qualified = bool(
            geometry_selection_stable or geometry_first_applied
        )
        status = _status_for(best)
        if force_ambiguous_scale:
            status = STATUS_AMBIGUOUS
        # CONSTRUCTION REVIEW-19: Operation B. The printed value is now only a
        # corroboration of the independently established extent.
        measured_mm: float | None = None
        relative_error: float | None = None
        corroboration_denominator = (
            best.scale_denominator if assignment.status == "explicit" else None
        )
        if corroboration_denominator is not None and best.span_pt:
            measured_mm = (
                float(best.span_pt) * 25.4 / 72.0 * float(corroboration_denominator)
            )
            relative_error = abs(measured_mm - printed_value) / max(
                printed_value, 1.0
            )
        if not subject_geometry_qualified:
            corroboration_status = "not_independently_established"
        elif corroboration_denominator is None or measured_mm is None:
            corroboration_status = "no_declared_scale"
        elif (
            relative_error is not None
            and relative_error <= SCALE_AGREEMENT_TOLERANCE
        ):
            corroboration_status = "corroborated"
        else:
            corroboration_status = "contradicted"
        measurement_corroboration = {
            "status": corroboration_status,
            "measured_span_mm": (
                round(measured_mm, 3) if measured_mm is not None else None
            ),
            "printed_value_mm": round(printed_value, 3),
            "relative_error_ratio": (
                round(relative_error, 6) if relative_error is not None else None
            ),
            "tolerance_ratio": SCALE_AGREEMENT_TOLERANCE,
            "declared_scale_denominator": corroboration_denominator,
            "printed_value_used_for_measurement": False,
            "independent_extent_source": (
                "termination_anchor_geometry"
                if best.boundary_basis == BOUNDARY_BASIS_TERMINATION
                else "dimension_line_stroke"
            ),
        }
        edge_candidate = _candidate_is_footprint_edge(best, index)
        anchor_reason = None
        if status == STATUS_SUPPORTED and not geometry_first_applied:
            close = [
                item
                for item in candidates[1:]
                if item.scale_agrees
                and abs(item.line - best.line) > 1.0
                and abs(item.score - best.score) <= 5.0
            ]
            if close:
                # A footprint edge is not a dimension line. If exactly one of
                # the close candidates is a separate line, prefer it; otherwise
                # the ambiguity is real and must remain visible.
                pool = [best, *close]
                same_chain = all(
                    abs(item.boundary0 - best.boundary0) <= 0.5
                    and abs(item.boundary1 - best.boundary1) <= 0.5
                    and item.terminations == 2
                    for item in pool
                )
                anchored: list[_LineCandidate] = []
                if same_chain:
                    # Parallel lines with the same boundaries describe the same
                    # dimension chain. The printed value is normally placed
                    # immediately beside its own line. Choose only when that
                    # placement is unambiguous by a real margin; otherwise keep
                    # the ambiguity.
                    ranked = sorted(
                        pool,
                        key=lambda item: (
                            _text_line_gap(item, span.bbox),
                            item.line,
                        ),
                    )
                    if (
                        len(ranked) >= 2
                        and _text_line_gap(ranked[0], span.bbox) + 2.0
                        < _text_line_gap(ranked[1], span.bbox)
                    ):
                        anchored = [ranked[0]]
                separate = [
                    item
                    for item in (anchored or pool)
                    if not _candidate_is_footprint_edge(item, index)
                ]
                if len(separate) == 1:
                    best = separate[0]
                    status = _status_for(best)
                    edge_candidate = False
                    if anchored and best is anchored[0]:
                        # Applied after the common reason composition below.
                        anchor_reason = (
                            "the printed value is placed immediately beside one "
                            "of two otherwise identical dimension lines"
                        )
                    else:
                        anchor_reason = None
                else:
                    status = STATUS_AMBIGUOUS
                    anchor_reason = None
            elif edge_candidate:
                status = STATUS_AMBIGUOUS
        reason = _reason_for(best, status)
        if geometry_first_applied:
            reason = (
                "the printed value could select among competing parallel lines, "
                "but the printed text centre and its reading-side placement "
                "independently fix this line and its termination-anchored extent; "
                "the measured geometry does not use the number. "
                + reason
            )
            if corroboration_status == "contradicted":
                reason = (
                    "the printed value disagrees with the independently measured "
                    "extent at the declared local scale; the disagreement is "
                    "recorded and is not converted into a confirmed defect. "
                    + reason
                )
        elif not geometry_selection_stable:
            reason = (
                "the printed value selects this line among competing parallel "
                "lines with different measured extents; the annotation stays a "
                "value-validated dimension, but its measured geometry is not "
                "value-independent and is never promoted to a value-independent "
                "engineering subject. "
                + reason
            )
        if assignment.status == "ambiguous":
            reason = (
                "the local view has conflicting or co-equal scale declarations; "
                "scale-dependent validation is refused rather than choosing a "
                "nearby declaration. "
                + reason
            )
        elif assignment.status in {"unknown", "unresolved"}:
            reason = (
                "no view-local scale declaration could be grounded for this "
                "annotation; the former page-global scale was not substituted. "
                + reason
            )
        elif assignment.status == "explicit" and best.scale_denominator is not None:
            others = tuple(
                item
                for item in (assignment.evidence.get("other_page_declarations") or ())
                if int(item.get("denominator") or 0) != int(best.scale_denominator)
            )
            other_note = ""
            if others:
                shown = ", ".join(
                    f"1:{item['denominator']} at {item.get('heading') or 'unlabelled view'!r}"
                    for item in others[:3]
                )
                other_note = (
                    f" other printed declarations on this sheet ({shown}) were "
                    "not substituted without independent view membership;"
                )
            reason = (
                f"the assigned {('page' if assignment.assignment == 'page_scope' else 'local view')} "
                f"declaration 1:{best.scale_denominator} is used for this "
                f"annotation;{other_note} "
                + reason
            )
        if anchor_reason:
            reason = f"{anchor_reason}; " + reason
        if edge_candidate:
            reason = (
                "the closest candidate is a closed-footprint side: its "
                "perpendicular strokes stop at the candidate and are closed by "
                "an opposite side, so it is not a separate dimension line; "
                + reason
            )
        association = (
            _associate_geometry(best, index, page_width=page_width, page_height=page_height)
            if status == STATUS_SUPPORTED
            else None
        )
        linkage = None
        if association and association.get("status") == "associated":
            linkage = _link_existing_chain(
                association["footprint"],
                best.orientation,
                printed_value,
                admitted_chains,
            )
        stage = STAGE_ASSOCIATION if association and association.get("status") == "associated" else STAGE_ANNOTATION
        property_name = PROPERTY_EXTENT if association else None
        element_type = None
        identity_scope = None
        comparison_eligible = False
        if association and association.get("status") == "ambiguous_geometry":
            stage = STAGE_ANNOTATION
            property_name = None
        alternatives = tuple(
            item.to_dict()
            for item in candidates[1:6]
            if item is not best
        )
        annotation_kind = "linear_dimension"
        if explicit_quantity_unit:
            # The printed text carried its own unit; printed_value is exact mm.
            unit, unit_status = "mm", quantity.unit_status
        else:
            unit, unit_status = unit_status_for(
                annotation_kind=annotation_kind,
                scale_authority=assignment.scale_authority,
                unit_authority=view_detection.unit_authority,
            )
        printed_unit = (
            unit
            if explicit_quantity_unit
            or unit_status
            in (
                "explicit_drawing_declaration",
                "explicit_note_notation",
            )
            else None
        )
        scale_agreement_value = bool(
            best.scale_agrees
            and assignment.status == "explicit"
            and not force_ambiguous_scale
        )
        mark_association = None
        mark_refusal = None
        member_profile_refusal = None
        leader_component_refusal = None
        view_heading_candidate = None
        if (
            status == STATUS_SUPPORTED
            and scale_agreement_value
            and page_role == "drawing"
        ):
            footprint = (
                association.get("footprint")
                if isinstance(association, Mapping)
                and association.get("status") == "associated"
                else None
            )
            mark_association = _mark_association(
                best,
                span,
                mark_labels,
                footprint=footprint,
                view_label_roles=view_label_roles,
            )
            if (
                isinstance(mark_association, Mapping)
                and mark_association.get("status") != "associated"
            ):
                # An explicit printed-mark ambiguity is preserved as evidence and
                # terminates subject association for this annotation. A second
                # subject rule (member profile or view title) must not override a
                # footprint that already contains two different element marks.
                mark_refusal = dict(mark_association)
                mark_association = None
            member_profile_refusal = None
            if mark_association is None and mark_refusal is None:
                profile_association = _member_profile_association(
                    best, span, normalised, footprint=footprint
                )
                if (
                    isinstance(profile_association, Mapping)
                    and profile_association.get("status") == "ambiguous"
                ):
                    # An explicit ambiguity is preserved as evidence but never
                    # acts as a subject.
                    member_profile_refusal = dict(profile_association)
                else:
                    mark_association = profile_association
            if mark_association is None and mark_refusal is None:
                # GENERALIZATION-4D: the third explicit subject rule. A printed
                # component designation (profile size or material/thickness
                # declaration) connected by a real native leader to this exact
                # closed footprint names the component whose extent the
                # dimension measures. The printed value is not consulted.
                leader_association = _leader_component_association(
                    best,
                    span,
                    component_labels,
                    footprint=footprint,
                    index=index,
                    view_detection=view_detection,
                    view_key=assignment.view_key,
                    page_area=page_width * page_height,
                    display_orientation=display_orientation,
                )
                if (
                    isinstance(leader_association, Mapping)
                    and leader_association.get("status") == "ambiguous"
                ):
                    leader_component_refusal = dict(leader_association)
                else:
                    mark_association = leader_association
            if mark_association is None and mark_refusal is None:
                context = view_heading_contexts.get(
                    str(assignment.view_key or "")
                )
                if context is not None:
                    gap = _view_heading_gap(best, span, context)
                    if gap is not None:
                        mark_association = _view_heading_association(
                            str(context["mark"]),
                            context,
                            gap=gap,
                        )
                        view_heading_candidate = {
                            **mark_association,
                            "status": "candidate",
                        }
        if mark_association is not None:
            property_name = mark_association["property_name"]
            identity_scope = mark_association["identity_scope"]
        leader_component_association = (
            dict(mark_association)
            if isinstance(mark_association, Mapping)
            and mark_association.get("kind") == ASSOCIATION_KIND_LEADER_COMPONENT
            else None
        )
        association_status = (
            str(association.get("status"))
            if isinstance(association, Mapping)
            else None
        )
        property_status = (
            "geometric_extent_only"
            if association_status == "associated"
            else (
                "ambiguous_geometry"
                if association_status
                else "none"
            )
        )
        printed_units_per_pt = (
            printed_value / best.span_pt if best.span_pt > 0 else None
        )
        implied_mm_per_pt = (
            printed_units_per_pt
            if printed_units_per_pt is not None and unit is not None
            else None
        )
        annotation = DimensionAnnotation(
            annotation_key=_stable_annotation_key(
                page_uid,
                display_orientation,
                span.text,
                round(span.cx, 1),
                round(span.cy, 1),
                round(best.line, 1),
                round(best.boundary0, 1),
                round(best.boundary1, 1),
            ),
            page_uid=page_uid,
            stage=stage,
            status=status,
            printed_text=span.text,
            printed_value=printed_value,
            # Engineering orientation is seen on the displayed sheet; the
            # line/boundary coordinates remain stored-frame evidence anchors.
            orientation=display_orientation,
            text_bbox=span.bbox,
            dimension_line=best.line,
            boundaries=(best.boundary0, best.boundary1),
            span_pt=best.span_pt,
            implied_mm_per_pt=implied_mm_per_pt,
            declared_scale_denominator=(
                best.scale_denominator if assignment.status == "explicit" else None
            ),
            scale_error=(
                best.scale_error
                if assignment.status == "explicit"
                and best.scale_denominator is not None
                else None
            ),
            scale_agreement=scale_agreement_value,
            termination={
                "orientation": best.orientation,
                "coordinate_orientation": best.orientation,
                "engineering_orientation": display_orientation,
                "dimension_line": round(best.line, 3),
                "boundaries": [round(best.boundary0, 3), round(best.boundary1, 3)],
                "ends": [
                    item.to_dict() if item is not None else None
                    for item in best.terminators
                ],
                "reconstruction": best.reconstruction,
                # Which evidence bounded the measured span (stroke endpoints or
                # the real termination geometry), plus the stroke span when a
                # correction replaced it.
                "boundary_basis": best.boundary_basis,
                "stroke_span_pt": (
                    round(best.stroke_span_pt, 3)
                    if best.stroke_span_pt is not None
                    else None
                ),
            },
            alternatives=alternatives,
            association=association,
            note_binding=None,
            linkage=linkage,
            property_name=property_name,
            element_type=element_type,
            identity_scope=identity_scope,
            comparison_eligible=comparison_eligible,
            reason=reason,
            evidence={
                "value_source": VALUE_SOURCE_PRINTED_TEXT,
                "evidence_origin": span.evidence_origin,
                "unit": unit,
                "unit_status": unit_status,
                "quantity": quantity.to_evidence(),
                "printed_unit": None,
                "printed_units_per_pt": (
                    round(printed_units_per_pt, 6)
                    if printed_units_per_pt is not None
                    else None
                ),
                "notation_kind": "linear_dimension",
                "declared_scales": list(local_scales),
                "view": assignment.to_evidence(),
                "page_role": page_role,
                "mark_association": mark_association,
                "mark_refusal": mark_refusal,
                "view_heading_association": view_heading_candidate,
                "member_profile_refusal": member_profile_refusal,
                "leader_component_association": leader_component_association,
                "leader_component_refusal": leader_component_refusal,
                "geometry_version": geometry_version,
                # CONSTRUCTION REVIEW-18: which independent cue fixed the
                # measured geometry, and whether the printed value could have
                # selected a different extent. A value-independent subject claim
                # is allowed only when this says the geometry was stable.
                "candidate_selection": {
                    "basis": selection_basis,
                    "value_validated_basis": value_validated_basis,
                    "geometry_stable": geometry_selection_stable,
                    "geometry_first_applied": geometry_first_applied,
                    "subject_geometry_qualified": subject_geometry_qualified,
                    "geometry_first": geometry_first_payload,
                    "plausible_geometry_count": len(plausible_candidates),
                    "plausible_extents": [
                        {
                            "dimension_line": round(item.line, 3),
                            "boundaries": [
                                round(item.boundary0, 3),
                                round(item.boundary1, 3),
                            ],
                            "reconstruction": item.reconstruction,
                            "reconstruction_stable": item.geometry_selection_stable,
                        }
                        for item in plausible_candidates[:8]
                    ],
                    "value_preferred_line": round(score_preferred.line, 3),
                    "value_preferred_boundaries": [
                        round(score_preferred.boundary0, 3),
                        round(score_preferred.boundary1, 3),
                    ],
                    "selected_line": round(best.line, 3),
                    "selected_boundaries": [
                        round(best.boundary0, 3),
                        round(best.boundary1, 3),
                    ],
                    "candidate_count": len(candidates),
                },
                # CONSTRUCTION REVIEW-19: Operation B evidence. The printed
                # value is corroboration only; a disagreement is recorded and
                # never changes the independently established geometry.
                "measurement_corroboration": measurement_corroboration,
                "line_segments": [segment.to_dict() for segment in best.line_segments],
                "text_bbox": [round(value, 3) for value in span.bbox],
                "text_direction": [round(span.direction_x, 4), round(span.direction_y, 4)],
                "text_direction_display": [
                    round(display_direction[0], 4),
                    round(display_direction[1], 4),
                ],
                "coordinate_frame": COORD_FRAME_CROPBOX_UNROTATED,
                "coordinate_orientation": span.orientation,
                "engineering_orientation": display_orientation,
                "page_rotation": frame.rotation,
                "page_size_pt": [round(page_width, 3), round(page_height, 3)],
            },
            view_key=assignment.view_key,
            view_assignment=assignment.assignment,
            view_scale_status=assignment.status,
            applicable_scales=assignment.applicable_scales,
            scale_authority=assignment.scale_authority,
            printed_unit=printed_unit,
            unit_status=unit_status,
            annotation_kind=annotation_kind,
            property_status=property_status,
        )
        annotations.append(annotation)

    # Bind printed size notes to supported H/V pairs and a matching closed
    # footprint. This is a separate stage; it never changes a Stage-B result.
    if notes and annotations:
        by_value: dict[float, list[DimensionAnnotation]] = {}
        for annotation in annotations:
            if annotation.status == STATUS_SUPPORTED and annotation.boundaries:
                by_value.setdefault(annotation.printed_value, []).append(annotation)
        for note in notes:
            note_assignment = view_detection.assignment_for(note.bbox)
            if note_assignment.view_key is None:
                # A note that cannot be grounded in a view must not bind a
                # dimension from an unknown view.
                continue
            matches: list[tuple[DimensionAnnotation, DimensionAnnotation, dict[str, Any]]] = []
            for width_value, height_value in ((note.width_mm, note.height_mm), (note.height_mm, note.width_mm)):
                for horizontal in by_value.get(float(width_value), ()):
                    for vertical in by_value.get(float(height_value), ()):
                        if horizontal.orientation != "H" or vertical.orientation != "V":
                            continue
                        # The note and both measured axes must be grounded in
                        # compatible scale evidence. The strongest case is the
                        # same view. A note above a detail can, however, be
                        # assigned to the adjacent declaration anchor; in that
                        # case the binding is still local only when both axes
                        # and the note share one explicit denominator and the
                        # geometric footprint/note checks below pass.
                        if horizontal.view_key is None or vertical.view_key is None:
                            continue
                        shared_scales = set(horizontal.applicable_scales) & set(
                            vertical.applicable_scales
                        )
                        note_scales = set(note_assignment.applicable_scales)
                        if note_scales and not (note_scales & shared_scales):
                            continue
                        same_view = (
                            horizontal.view_key == vertical.view_key
                            and horizontal.view_key == note_assignment.view_key
                        )
                        same_scale_geometric = (
                            not same_view
                            and horizontal.view_scale_status == "explicit"
                            and vertical.view_scale_status == "explicit"
                            and note_assignment.status == "explicit"
                            and len(shared_scales) == 1
                            and bool(note_scales)
                        )
                        if not (same_view or same_scale_geometric):
                            continue
                        binding = _note_binding_for_pair(
                            note,
                            _LineCandidate(
                                orientation="H",
                                line=float(horizontal.dimension_line or 0.0),
                                boundary0=float(horizontal.boundaries[0]),
                                boundary1=float(horizontal.boundaries[1]),
                                reconstruction="admitted",
                                score=0.0,
                                span_pt=float(horizontal.span_pt or 0.0),
                                scale_error=float(horizontal.scale_error or 0.0),
                                scale_denominator=horizontal.declared_scale_denominator,
                                terminators=(None, None),
                                line_segments=(),
                                termination_radius=0.0,
                            ),
                            _LineCandidate(
                                orientation="V",
                                line=float(vertical.dimension_line or 0.0),
                                boundary0=float(vertical.boundaries[0]),
                                boundary1=float(vertical.boundaries[1]),
                                reconstruction="admitted",
                                score=0.0,
                                span_pt=float(vertical.span_pt or 0.0),
                                scale_error=float(vertical.scale_error or 0.0),
                                scale_denominator=vertical.declared_scale_denominator,
                                terminators=(None, None),
                                line_segments=(),
                                termination_radius=0.0,
                            ),
                            index,
                            page_width=page_width,
                            page_height=page_height,
                        )
                        if binding is not None:
                            binding["view_basis"] = (
                                "same_view" if same_view else "same_scale_geometric"
                            )
                            binding["note_view_key"] = note_assignment.view_key
                            binding["horizontal_view_key"] = horizontal.view_key
                            binding["vertical_view_key"] = vertical.view_key
                            matches.append((horizontal, vertical, binding))
            if not matches:
                continue
            # One note can label a plan and a section of the same detail type.
            # Keep every genuinely matching view; do not choose one instance.
            unique: dict[tuple, tuple[DimensionAnnotation, DimensionAnnotation, dict[str, Any]]] = {}
            for item in matches:
                key = tuple(round(v, 2) for v in item[2]["footprint"])
                previous = unique.get(key)
                if previous is None:
                    unique[key] = item
                    continue
                previous_distance = max(
                    float(previous[2].get("horizontal_distance_pt") or 0.0),
                    float(previous[2].get("vertical_distance_pt") or 0.0),
                )
                item_distance = max(
                    float(item[2].get("horizontal_distance_pt") or 0.0),
                    float(item[2].get("vertical_distance_pt") or 0.0),
                )
                if item_distance < previous_distance:
                    unique[key] = item
            views = list(unique.values())
            # If another printed note with the same declared dimensions is
            # nearer to a view, this note is not the one that labels that view.
            competing = [
                other
                for other in notes
                if other is not note
                and {other.width_mm, other.height_mm} == {note.width_mm, note.height_mm}
            ]
            kept_views = []
            for horizontal, vertical, binding in views:
                view_distance = _bbox_distance(note.bbox, tuple(binding["footprint"]))
                if any(
                    _bbox_distance(other.bbox, tuple(binding["footprint"])) < view_distance - 10.0
                    for other in competing
                ):
                    continue
                kept_views.append((horizontal, vertical, binding))
            if not kept_views:
                continue
            binding_payload = {
                "status": "bound_local_type",
                "note_text": note.text,
                "note_bbox": [round(value, 3) for value in note.bbox],
                "declared_width_mm": note.width_mm,
                "declared_height_mm": note.height_mm,
                "element_type": note.element_type,
                "identity_scope": "type_level_local_detail",
                "comparison_eligible": False,
                "discipline": note.discipline,
                "specialization": note.specialization,
                "property_status": "type_level_note_binding",
                "unit_status": "explicit_note_notation",
                "view_basis": kept_views[0][2].get("view_basis"),
                "views": [
                    {
                        "footprint": item[2]["footprint"],
                        "footprint_style": item[2]["footprint_style"],
                        "horizontal_boundaries": item[2]["horizontal_boundaries"],
                        "vertical_boundaries": item[2]["vertical_boundaries"],
                        "note_distance_pt": item[2]["note_distance_pt"],
                        "view_basis": item[2].get("view_basis"),
                        "note_view_key": item[2].get("note_view_key"),
                        "horizontal_view_key": item[2].get("horizontal_view_key"),
                        "vertical_view_key": item[2].get("vertical_view_key"),
                    }
                    for item in kept_views
                ],
                "reason": (
                    "printed size note plus supported native dimensions and a "
                    "matching closed footprint in the same detail view; this is "
                    "type-level local evidence, not a cross-drawing comparison"
                ),
            }
            for horizontal, vertical, binding in kept_views:
                for annotation in (horizontal, vertical):
                    # The objects in ``by_value`` predate earlier note updates;
                    # resolve the current row so a second note can never
                    # silently overwrite an existing binding.
                    current = next(
                        (
                            existing
                            for existing in annotations
                            if existing.annotation_key == annotation.annotation_key
                        ),
                        annotation,
                    )
                    if current.note_binding is not None:
                        continue
                    if note.width_mm == note.height_mm:
                        # A square note cannot distinguish the two equal values
                        # by printed order; use the two local axes only.
                        width_property = (
                            PROPERTY_WIDTH
                            if current.orientation == "H"
                            else PROPERTY_DEPTH
                        )
                    else:
                        width_property = (
                            PROPERTY_WIDTH
                            if current.printed_value == float(note.width_mm)
                            else PROPERTY_DEPTH
                        )
                    updated = DimensionAnnotation(
                        **{
                            **current.__dict__,
                            "stage": STAGE_NOTE_BOUND,
                            "note_binding": binding_payload,
                            "property_name": width_property,
                            "element_type": note.element_type,
                            "identity_scope": "type_level_local_detail",
                            "comparison_eligible": False,
                            "printed_unit": "mm",
                            "unit_status": "explicit_note_notation",
                            "property_status": "type_level_note_binding",
                            "evidence": {
                                **dict(current.evidence),
                                "unit": "mm",
                                "unit_status": "explicit_note_notation",
                                "note_unit_status": "explicit_note_notation",
                                "discipline": note.discipline,
                                "specialization": note.specialization,
                            },
                            "reason": (
                                f"{current.reason}; the printed note "
                                f"'{note.text}' independently names this local "
                                "detail type and its two printed dimensions; the "
                                "unit is explicit in the note, not inferred from "
                                "the drawing convention"
                            ),
                        }
                    )
                    annotations = [
                        updated if existing.annotation_key == current.annotation_key else existing
                        for existing in annotations
                    ]

    # A section/detail title owns only its single overall dimension. Other
    # dimensions in the same view (component widths, offsets) are real evidence
    # but not the title subject; they must never create a second reading.
    view_groups: dict[tuple[str, str, str], list[DimensionAnnotation]] = {}
    for annotation in annotations:
        payload = (
            annotation.evidence.get("mark_association")
            if isinstance(annotation.evidence, Mapping)
            else None
        )
        if (
            annotation.status != STATUS_SUPPORTED
            or not isinstance(payload, Mapping)
            or payload.get("status") != "associated"
            or payload.get("kind") != "view_heading_mark"
        ):
            continue
        view_groups.setdefault(
            (
                annotation.page_uid,
                str(payload.get("mark") or ""),
                str(payload.get("view_key") or ""),
            ),
            [],
        ).append(annotation)
    # The title subject is the view's *overall* extent, not a component offset
    # printed near the title. If the widest printed dimension in the view is not
    # itself admitted (for example its drawn span misses the declared scale),
    # the title must not borrow a smaller component dimension.
    view_max_span: dict[tuple[str, str], float] = {}
    for annotation in annotations:
        if annotation.view_key:
            key = (annotation.page_uid, str(annotation.view_key))
            view_max_span[key] = max(
                view_max_span.get(key, 0.0), float(annotation.span_pt or 0.0)
            )
    for (_page, mark, view), group in list(view_groups.items()):
        overall = view_max_span.get((_page, view), 0.0)
        if overall <= 0.0:
            continue
        retained = [
            item
            for item in group
            if float(item.span_pt or 0.0) >= overall * 0.9
        ]
        for annotation in group:
            if annotation in retained:
                continue
            evidence = dict(annotation.evidence)
            payload = dict(evidence.get("mark_association") or {})
            payload["status"] = "not_overall"
            payload["reason"] = (
                "the view prints a wider overall dimension; this component "
                "dimension is not the title subject"
            )
            evidence["mark_association"] = payload
            updated = replace(
                annotation,
                evidence=evidence,
                identity_scope=None,
                property_name=None,
                reason=(
                    f"{annotation.reason}; this is a component dimension, not "
                    f"the overall extent of view {mark}"
                ),
            )
            annotations = [
                updated if existing.annotation_key == annotation.annotation_key else existing
                for existing in annotations
            ]
        view_groups[(_page, mark, view)] = retained

    for (_page, mark, _view), group in view_groups.items():
        if len(group) <= 1:
            continue
        ranked = sorted(
            group,
            key=lambda item: (
                0 if item.orientation == "H" else 1,
                float(
                    (item.evidence.get("mark_association") or {}).get("gap_pt")
                    or 0.0
                ),
                -(item.span_pt or 0.0),
                item.annotation_key,
            ),
        )
        primary = ranked[0]
        for annotation in group:
            if annotation.annotation_key == primary.annotation_key:
                continue
            evidence = dict(annotation.evidence)
            payload = dict(evidence.get("mark_association") or {})
            payload["status"] = "not_primary"
            payload["reason"] = (
                f"view {mark} prints more than one dimension; only the overall "
                "dimension printed against the view title is used"
            )
            evidence["mark_association"] = payload
            updated = replace(
                annotation,
                evidence=evidence,
                identity_scope=None,
                property_name=None,
                reason=(
                    f"{annotation.reason}; this dimension is not the overall "
                    f"extent immediately above the {mark} view title"
                ),
            )
            annotations = [
                updated if existing.annotation_key == annotation.annotation_key else existing
                for existing in annotations
            ]

    # A single printed mark must identify at most one admitted extent on this
    # page. Two admitted lines with the *same* value (for example the width and
    # depth of a square pad) are consistent readings of one extent and remain
    # separate same-direction observations. Different values mean the mark does
    # not name one extent; no comparison subject may be claimed.
    mark_groups: dict[tuple[Any, ...], list[DimensionAnnotation]] = {}
    for annotation in annotations:
        payload = (
            annotation.evidence.get("mark_association")
            if isinstance(annotation.evidence, Mapping)
            else None
        )
        if (
            annotation.status == STATUS_SUPPORTED
            and isinstance(payload, Mapping)
            and payload.get("status") == "associated"
        ):
            mark = str(payload.get("mark") or "")
            key: tuple[Any, ...] = (annotation.page_uid, mark)
            if str(payload.get("kind") or "") == ASSOCIATION_KIND_LEADER_COMPONENT:
                # A leader-bound component designation names one component; its
                # width and length are different extents, not conflicting
                # readings of one extent. The same designation with two
                # different values *in the same direction* is still ambiguous.
                key = (annotation.page_uid, mark, str(payload.get("direction") or ""))
            mark_groups.setdefault(key, []).append(annotation)
    for key, group in mark_groups.items():
        mark = str(key[1])
        if len(group) <= 1:
            continue
        values = {round(float(item.printed_value), 6) for item in group}
        if len(values) == 1:
            continue
        for annotation in group:
            evidence = dict(annotation.evidence)
            payload = dict(evidence.get("mark_association") or {})
            payload["status"] = "ambiguous"
            payload["reason"] = (
                f"printed mark {mark} lies against admitted dimensions with "
                "different values on this page; no single extent subject is "
                "claimed"
            )
            evidence["mark_association"] = payload
            updated = replace(
                annotation,
                evidence=evidence,
                identity_scope=None,
                property_name=None,
                reason=(
                    f"{annotation.reason}; printed mark {mark} is ambiguous "
                    "because more than one admitted dimension with a different "
                    "value lies against it"
                ),
            )
            annotations = [
                updated if existing.annotation_key == annotation.annotation_key else existing
                for existing in annotations
            ]

    # Value-independent geometric-subject evidence is additive and is computed
    # last, from the settled row. It never changes a status, association,
    # comparison admission or finding; it only records how far the evidence
    # actually reaches (A–D qualified; E only for an explicit existing subject).
    annotations = [
        replace(
            annotation,
            evidence={
                **dict(annotation.evidence),
                "geometric_subject": _subject_evidence_for(annotation),
            },
        )
        for annotation in annotations
    ]

    # GENERALIZATION-4E: an explicit printed detail/section callout is a
    # view-to-view relationship. It is value-blind and is attached only to an
    # already admitted stage-E subject in the target view. A callout with no
    # single target component instance or no source-side property records the
    # exact blocker instead of inventing a correspondence.
    callout_detection = detect_printed_callouts(
        page_uid=page_uid,
        spans=normalised,
        geometry=geometry_items,
        views=view_detection.views,
    )
    annotations, cross_view_relationships = _bind_cross_view_relationships(
        annotations,
        callout_detection.callouts,
        page_identity={
            "drawing_identifier": drawing_identifier,
            "authority": drawing_identity_authority or "unresolved",
            "identifier_source": drawing_identity_source,
            "agreement": drawing_identity_agreement,
        },
        geometry=geometry_items,
        spatial_index=index,
        views=view_detection.views,
        page_width=page_width,
        page_height=page_height,
    )

    unique_annotations = {item.annotation_key: item for item in annotations}
    return DimensionAnnotationDetection(
        annotations=tuple(
            sorted(
                unique_annotations.values(),
                key=lambda item: (
                    item.page_uid,
                    item.orientation,
                    item.text_bbox,
                    item.boundaries or (),
                ),
            )
        ),
        printed_values=printed_values,
        values_with_plausible_line=with_line,
        values_without_line=without_line,
        views=view_detection.views,
        unit_authority=view_detection.unit_authority,
        cross_view_relationships=tuple(cross_view_relationships),
        printed_callouts=tuple(callout_detection.callouts),
    )


def _stable_annotation_key(*parts: Any) -> str:
    from .index_store import stable_hash

    return stable_hash("dimension-annotation", *parts)


def store_dimension_annotations(
    db: Any, run_id: str, page_uid: str, annotations: Sequence[DimensionAnnotation]
) -> int:
    """Replace one page's annotation evidence atomically (idempotent)."""
    from .storage import utcnow

    now = utcnow()
    with db.transaction() as cur:
        cur.execute(
            "DELETE FROM dimension_annotations WHERE run_id = ? AND page_uid = ?",
            (run_id, page_uid),
        )
        for annotation in annotations:
            row = annotation.to_row(run_id)
            row["created_at"] = now
            columns = ", ".join(row)
            placeholders = ", ".join("?" for _ in row)
            cur.execute(
                f"INSERT INTO dimension_annotations ({columns}) VALUES ({placeholders})",
                tuple(row.values()),
            )
    return len(annotations)
