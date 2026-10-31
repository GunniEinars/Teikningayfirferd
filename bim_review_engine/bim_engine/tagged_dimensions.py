"""Deterministic binding of printed dimension segments to explicit element marks.

This module recognises one evidence pattern that the real SLN21 structural set
actually contains, while generalising the geometry underneath it:

* an explicit element mark in the drawing body (for example ``S2`` for a column
  type), connected by a **separate** leader stroke to exactly one closed solid or
  dashed footprint;
* a printed dimension segment on each axis whose extension ticks (or
  perpendicular extension-line endpoints) bracket that footprint; any number of
  consecutive printed values is supported, not only ``750 / 500 / 750``;
* the printed value matching the drawn footprint size at the sheet's declared
  scale, in millimetres, with a printed column-class note establishing the
  element class.

Only when *every* link is supported does it emit a chain. A footprint edge is
never a leader. Nested or multiple candidate footprints are refused as
ambiguous, and one printed segment cannot dimension two footprints. It never
turns a nearby number into a measurement, never treats a sheet-frame ruler as an
axis, and never reads a model's output: the result is ordinary native evidence.

A chain is type-level evidence. ``S2`` on two plans identifies the same marked
column type, so the type's cross-section must agree; it does not assert that two
physical column instances are the same object.
"""

from __future__ import annotations

import json
import math
import re
import sqlite3
from dataclasses import dataclass, replace
from typing import Any, Iterable, Mapping, Sequence

from .constants import (
    EDGE_ELEMENT_MARK,
    EDGE_SHARED_ELEMENT_MARK,
    LEGACY_TAGGED_GEOMETRY_VERSIONS,
    TAGGED_DIMENSION_EXTRACTOR_VERSION,
    VALID_OK,
    VALID_QUARANTINED,
)
from .extraction import (
    COORD_FRAME_CROPBOX_UNROTATED,
    PageCoordinateFrame,
    try_page_frame,
)
from .spatial_geometry import (
    Rectangle,
    Segment,
    SpatialEngineUnavailable,
    SpatialIndex,
)

__all__ = [
    "CHAIN_EVIDENCE_ADMISSION_VERSION",
    "TAGGED_DIMENSION_EXTRACTOR_VERSION",
    "DimensionCandidate",
    "SpatialDetection",
    "TaggedDimensionChain",
    "detect_tagged_dimension_chains",
    "detect_tagged_dimension_evidence",
    "store_tagged_dimension_chains",
    "store_dimension_candidates",
    "add_shared_element_edges",
    "chain_component_provenance",
    "chain_context_is_native",
    "chain_evidence_compatibility",
    "is_supported_dimension_number_text",
    "normalize_element_mark",
    "tagged_chain_identity_key",
]

_TAG_RE = re.compile(r"^S\d{1,2}(?:[.-]\d)?$", re.IGNORECASE)
_NUMBER_RE = re.compile(r"^\d{2,5}$")
_MM_DECLARATION_RE = re.compile(r"^\d{3,5}\s?mm$", re.IGNORECASE)
_SCALE_RE = re.compile(r"1\s*:\s*(\d+)")
_MIN_DIMENSION_MM = 50.0
_MAX_DIMENSION_MM = 20000.0
_COLUMN_NOTE_RE = re.compile(
    r"STEYPTAR\s+S[ÚU]LUR\s+S(\d{1,2})\s*(?:TIL|T[IÍ]L|[-–])\s*S(\d{1,2})",
    re.IGNORECASE,
)

PROPERTY_WIDTH = "cross_section_width"
PROPERTY_DEPTH = "cross_section_depth"
ELEMENT_TYPE_COLUMN = "column"
UNIT_MM = "mm"
UNIT_BASIS_PRINTED_MM = "printed_mm_declaration"

#: Origins that may establish engineering *context*. A fused span is a native
#: reading whose duplicate OCR observation was suppressed, so the native text
#: remains authoritative. An OCR-only span is never context authority here.
_NATIVE_CONTEXT_ORIGINS = frozenset({"native", "fused"})
_CONTEXT_NATIVE = "native"
_CONTEXT_OCR = "ocr"
_CONTEXT_MISSING = "missing"

#: Semantic version of the *persisted evidence-admission interpretation* of a
#: tagged dimension chain. It is deliberately separate from
#: :data:`TAGGED_DIMENSION_EXTRACTOR_VERSION`: the extractor's geometry parsing is
#: unchanged, while the rules that decide which component may establish element
#: identity and comparison context changed in Offline Core 1R-C.
#:
#: 1.0.0: every current chain persists an explicit ``component_provenance``
#:        record for the dimension value, element mark, class note, unit, scale,
#:        geometry, leader, terminations and comparison context. An OCR-involved
#:        chain must record an explicitly native-only comparison context. A chain
#:        produced before this version (including the unsafe pre-1R-C rows) is
#:        not current evidence and must be re-derived, never reinterpreted.
CHAIN_EVIDENCE_ADMISSION_VERSION = "1.0.0"

#: Every component key a current chain must record. Missing provenance is never
#: inferred as native.
_CHAIN_COMPONENT_KEYS = (
    "dimension_value",
    "element_mark",
    "element_class_note",
    "unit_declaration",
    "scale",
    "footprint_geometry",
    "leader",
    "dimension_terminations",
    "comparison_context",
)
_CHAIN_COMPONENT_ORIGINS = frozenset(
    {"native", "fused", "ocr", "missing", "unverified"}
)
_COMPARISON_CONTEXT_KEYS = (
    "element_mark",
    "element_class_note",
    "unit_declaration",
    "scale",
    "footprint_geometry",
    "leader",
    "dimension_terminations",
    "comparison_context",
)


def chain_component_provenance(
    chain_payload: Mapping[str, Any] | None,
) -> dict[str, str] | None:
    """Return a complete component-provenance record, or ``None``.

    A missing or partial record fails closed: it is never treated as "all
    native". Values outside the known origin vocabulary also fail closed.
    """

    if not isinstance(chain_payload, Mapping):
        return None
    raw = chain_payload.get("component_provenance")
    if not isinstance(raw, Mapping) or not raw:
        return None
    out: dict[str, str] = {}
    for key in _CHAIN_COMPONENT_KEYS:
        value = str(raw.get(key) or "").strip().lower()
        if value not in _CHAIN_COMPONENT_ORIGINS:
            return None
        out[key] = value
    return out


def chain_evidence_compatibility(
    chain_payload: Mapping[str, Any] | None,
) -> tuple[bool, str]:
    """Whether a persisted chain was produced by the current admission rules.

    Returns ``(compatible, reason)``. A chain without the current
    ``evidence_admission_version`` or without complete per-component provenance
    is legacy/incompatible, even when its ``validation_status`` says
    ``validated``. A self-contradictory row (native overall origin but an OCR
    component) is also refused.
    """

    if not isinstance(chain_payload, Mapping):
        return False, "missing_chain_payload"
    version = str(chain_payload.get("evidence_admission_version") or "")
    if version != CHAIN_EVIDENCE_ADMISSION_VERSION:
        return False, (
            "evidence_admission_version_incompatible:"
            f"{version or 'missing'}!={CHAIN_EVIDENCE_ADMISSION_VERSION}"
        )
    provenance = chain_component_provenance(chain_payload)
    if provenance is None:
        return False, "missing_or_incomplete_component_provenance"
    origin = str(chain_payload.get("evidence_origin") or "").strip().lower()
    if origin not in ("native", "ocr"):
        return False, f"unknown_evidence_origin:{origin or 'missing'}"
    context = str(chain_payload.get("comparison_context_origin") or "").strip().lower()
    if context not in ("native", "ocr", "unverified"):
        return False, f"unknown_comparison_context_origin:{context or 'missing'}"
    if origin == "native" and any(
        value == "ocr" for value in provenance.values()
    ):
        return False, "native_chain_declares_an_ocr_component"
    return True, "current"


def chain_context_is_native(chain_payload: Mapping[str, Any] | None) -> bool:
    """Whether every comparison-context component is explicitly native.

    The dimension value itself is not part of this check: an OCR-assisted chain
    may carry an OCR number while every context field remains native. A missing
    or unverified context field is not native and therefore fails closed.
    """

    if not isinstance(chain_payload, Mapping):
        return False
    if (
        str(chain_payload.get("comparison_context_origin") or "").strip().lower()
        not in _NATIVE_CONTEXT_ORIGINS
    ):
        return False
    provenance = chain_component_provenance(chain_payload)
    if provenance is None:
        return False
    return all(
        provenance.get(key) in _NATIVE_CONTEXT_ORIGINS
        for key in _COMPARISON_CONTEXT_KEYS
    )


def normalize_element_mark(text: str) -> str:
    """Canonicalise an explicit mark without inventing one.

    ``S1-2`` and ``S1.2`` are the same printed mark; only the separator of a
    recognised S-mark is normalised. Arbitrary text is returned unchanged (apart
    from outer whitespace/case), never reshaped into a mark.
    """
    mark = (text or "").strip().upper()
    if re.fullmatch(r"S\d{1,2}[.-]\d", mark):
        return mark.replace("-", ".")
    return mark


def is_supported_dimension_number_text(text: str) -> bool:
    """Whether ``text`` is a dimension value the chain detector can parse.

    This is the single supported numeric format: a bare 2–5 digit millimetre
    value in the accepted engineering range. It deliberately rejects element
    marks (``S2``), unit declarations (``5000 mm``), class notes and arbitrary
    digit-containing strings. Callers that propose OCR candidates must use this
    parser instead of a surface "contains a digit" test.
    """

    candidate = str(text or "").strip()
    if not _NUMBER_RE.fullmatch(candidate):
        return False
    try:
        value = float(candidate)
    except ValueError:
        return False
    return _MIN_DIMENSION_MM <= value <= _MAX_DIMENSION_MM


@dataclass(frozen=True)
class _Span:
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
    ocr_provenance: Mapping[str, Any] | None = None

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2.0

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2.0


def _value(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    try:
        return obj[name]
    except (KeyError, IndexError, TypeError):
        return getattr(obj, name, default)


_OCR_PROVENANCE_KEYS = (
    "observation_id",
    "region_id",
    "region_key",
    "ocr_engine",
    "ocr_engine_version",
    "ocr_model_id",
    "ocr_model_sha256",
    "ocr_manifest_id",
    "ocr_preprocessing",
    "ocr_preprocessing_version",
    "ocr_render_id",
    "ocr_orientation",
    "ocr_confidence",
    "ocr_raw_text",
    "ocr_normalized_text",
    "ocr_page_index",
    "ocr_page_uid",
    "ocr_source_file_sha256",
)


def _ocr_provenance(obj: Any) -> dict[str, Any] | None:
    if str(_value(obj, "evidence_origin") or "native") != "ocr":
        return None
    provenance: dict[str, Any] = {}
    for key in _OCR_PROVENANCE_KEYS:
        value = _value(obj, key)
        if value is not None:
            provenance[key] = value
    return provenance or None


def _span(obj: Any) -> _Span | None:
    text = _value(obj, "text")
    if text is None:
        return None
    try:
        confidence = _value(obj, "confidence")
        return _Span(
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
            ocr_provenance=_ocr_provenance(obj),
        )
    except (TypeError, ValueError):
        return None


def _segments(geometry: Iterable[Any], kind: str) -> list[tuple[float, float, float, float]]:
    out: list[tuple[float, float, float, float]] = []
    for item in geometry or ():
        if _value(item, "k") != kind:
            continue
        try:
            out.append(
                (
                    float(_value(item, "x0")),
                    float(_value(item, "y0")),
                    float(_value(item, "x1")),
                    float(_value(item, "y1")),
                )
            )
        except (TypeError, ValueError):
            continue
    return out


@dataclass(frozen=True)
class _ChainSegment:
    """One printed value whose drawn extent is supported at both boundaries."""

    orientation: str
    value: float
    text: str
    boundaries: tuple[float, float]
    line: float
    dimension_line: float
    bbox: tuple[float, float, float, float]
    ticks: tuple[Segment, Segment]
    #: ``orientation`` is the printed orientation on the *displayed* sheet.
    #: ``stored_orientation`` is the same segment in the stored CropBox frame
    #: (swapped for /Rotate 90 and 270). Boundary, line and tick coordinates are
    #: always stored-frame coordinates.
    stored_orientation: str = "H"
    evidence_origin: str = "native"
    confidence: float | None = None
    ocr_provenance: Mapping[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "orientation": self.orientation,
            "stored_orientation": self.stored_orientation,
            "value": self.value,
            "text": self.text,
            "boundaries": [round(v, 3) for v in self.boundaries],
            "dimension_line": round(self.dimension_line, 3),
            "text_line": round(self.line, 3),
            "ticks": [tick.to_dict() for tick in self.ticks],
            "evidence_origin": self.evidence_origin,
            "confidence": self.confidence,
            "ocr_provenance": dict(self.ocr_provenance) if self.ocr_provenance else None,
        }


def _inside_window(span: _Span, window: tuple[float, float, float, float]) -> bool:
    x0, y0, x1, y1 = window
    return span.cx >= x0 and span.cx <= x1 and span.cy >= y0 and span.cy <= y1


def _chain_segments(
    spans: Sequence[_Span],
    index: SpatialIndex,
    mm_per_pt: float,
    window: tuple[float, float, float, float],
    frame: PageCoordinateFrame,
) -> list[_ChainSegment]:
    """Find printed values whose extension ticks support both boundaries.

    Any number of consecutive values is supported. A value is accepted only when
    a real short extension tick or a perpendicular extension-line endpoint is
    present at *both* of its calculated segment boundaries. The nearest stroke is
    never used as a dimension line.

    Orientation is classified on the *displayed* sheet. The geometry itself stays
    in the stored CropBox frame; for /Rotate 90/270 a displayed horizontal chain
    therefore runs along the stored Y axis. This keeps a rotated equivalent of an
    upright drawing mapped to the same width/depth property.
    """
    def _size_ok(s: _Span) -> bool:
        # Native vector text uses the established 4-10 pt band. Local OCR of a
        # scanned dimension number can be physically larger on the page; the
        # wider band applies only to OCR-origin spans and never relaxes the
        # native band. It is a text-size gate, not a trust signal: every
        # geometric gate below still applies to an OCR-origin value.
        if s.evidence_origin == "ocr":
            return 4.0 <= s.size <= 20.0
        return s.size < 10.0

    numbers = [
        s
        for s in spans
        if is_supported_dimension_number_text(s.text)
        and _size_ok(s)
        and _inside_window(s, window)
    ]
    out: list[_ChainSegment] = []
    for orientation in ("H", "V"):
        stored_axis_x = (orientation == "H") == (frame.rotation in (0, 180))
        stored_orientation = "H" if stored_axis_x else "V"

        def _direction_ok(span: _Span) -> bool:
            dx, dy = frame.to_display_direction(span.direction_x, span.direction_y)
            if orientation == "H":
                return abs(abs(dx) - 1.0) < 0.2 and abs(dy) < 0.2
            return abs(dx) < 0.2 and abs(abs(dy) - 1.0) < 0.2

        def _center_of(span: _Span) -> float:
            return span.cx if stored_axis_x else span.cy

        def _line_of(span: _Span) -> float:
            return span.cy if stored_axis_x else span.cx

        groups: list[list[_Span]] = []
        for span in sorted(
            (s for s in numbers if _direction_ok(s)),
            key=lambda s: (_line_of(s), _center_of(s)),
        ):
            coord = _line_of(span)
            placed = False
            for group in groups:
                if abs(_line_of(group[-1]) - coord) < 1.5:
                    group.append(span)
                    placed = True
                    break
            if not placed:
                groups.append([span])
        for group in groups:
            for span in sorted(group, key=_center_of):
                value = float(span.text)
                center = _center_of(span)
                line = _line_of(span)
                half = value / 2.0 / mm_per_pt
                b1, b2 = center - half, center + half
                if stored_axis_x:
                    tick1 = index.find_extension_tick(
                        x=b1, y=line, orientation="H", line=line
                    )
                    tick2 = index.find_extension_tick(
                        x=b2, y=line, orientation="H", line=line
                    )
                else:
                    tick1 = index.find_extension_tick(
                        x=line, y=b1, orientation="V", line=line
                    )
                    tick2 = index.find_extension_tick(
                        x=line, y=b2, orientation="V", line=line
                    )
                if tick1 is None or tick2 is None:
                    continue
                dimension_line = (
                    (tick1.cy + tick2.cy) / 2.0
                    if stored_axis_x
                    else (tick1.cx + tick2.cx) / 2.0
                )
                out.append(
                    _ChainSegment(
                        orientation=orientation,
                        stored_orientation=stored_orientation,
                        value=value,
                        text=span.text,
                        boundaries=(b1, b2),
                        line=line,
                        dimension_line=dimension_line,
                        bbox=(span.x0, span.y0, span.x1, span.y1),
                        ticks=(tick1, tick2),
                        evidence_origin=span.evidence_origin,
                        confidence=span.confidence,
                        ocr_provenance=span.ocr_provenance,
                    )
                )
    deduped: dict[tuple, _ChainSegment] = {}
    for item in out:
        key = (
            item.orientation,
            round(item.value, 3),
            round(item.boundaries[0], 1),
            round(item.boundaries[1], 1),
            round(item.dimension_line, 1),
        )
        deduped.setdefault(key, item)
    return sorted(
        deduped.values(),
        key=lambda c: (c.orientation, c.boundaries[0], c.boundaries[1], c.value),
    )


def _find_chain_match(
    rect: Rectangle,
    chains: Sequence[_ChainSegment],
    orientation: str,
    mm_per_pt: float,
    rotation: int = 0,
    max_distance: float = 160.0,
) -> tuple[_ChainSegment | None, list[_ChainSegment]]:
    # ``orientation`` is displayed H/V; the rectangle is stored-frame geometry.
    stored_horizontal = (orientation == "H") == (int(rotation or 0) % 180 == 0)
    if stored_horizontal:
        lo, hi = rect.x0, rect.x1
        size_mm = rect.width * mm_per_pt
        line_distance = lambda c: min(abs(c.dimension_line - rect.y0), abs(c.dimension_line - rect.y1))
    else:
        lo, hi = rect.y0, rect.y1
        size_mm = rect.height * mm_per_pt
        line_distance = lambda c: min(abs(c.dimension_line - rect.x0), abs(c.dimension_line - rect.x1))
    stored_orientation = "H" if stored_horizontal else "V"
    candidates = [
        c
        for c in chains
        if c.orientation == orientation
        and c.stored_orientation == stored_orientation
        and abs(c.boundaries[0] - lo) <= 2.0
        and abs(c.boundaries[1] - hi) <= 2.0
        and abs(c.value - size_mm) <= 1.0
        and line_distance(c) <= max_distance
    ]
    if not candidates:
        return None, []
    candidates.sort(key=lambda c: (line_distance(c), abs(c.value - size_mm)))
    best = candidates[0]
    alternatives = [
        c
        for c in candidates[1:]
        if line_distance(c) <= line_distance(best) + 2.0
    ]
    return best, alternatives


def _leader_candidates(
    index: SpatialIndex,
    mark: _Span,
    rectangles: Sequence[Rectangle],
) -> list[dict[str, Any]]:
    """Find a separate leader stroke from the mark into a footprint.

    A footprint edge is never a leader, and a stroke collinear with an edge is
    never a leader. A solid leader must end strictly inside the footprint; a
    dashed leader may end on its boundary. This prevents a rectangle that merely
    sits beside a mark from being bound by one of its own edges.
    """
    found: list[dict[str, Any]] = []
    all_edge_keys: set[tuple] = set()
    for rect in rectangles:
        all_edge_keys |= rect.edge_identities()
    for segment in index.near_point(mark.cx, mark.cy, 42.0):
        if segment.kind == "c":
            continue
        if not (8.0 <= segment.length <= 240.0):
            continue
        segment_key = (
            segment.path_index,
            segment.item_index,
            segment.kind,
            round(segment.x0, 2),
            round(segment.y0, 2),
            round(segment.x1, 2),
            round(segment.y1, 2),
        )
        if segment_key in all_edge_keys:
            continue
        if any(index.segment_is_collinear_with_edge(segment, rect) for rect in rectangles):
            continue
        endpoints = ((segment.x0, segment.y0), (segment.x1, segment.y1))
        near, far = None, None
        for a, b in (endpoints, endpoints[::-1]):
            if math.hypot(a[0] - mark.cx, a[1] - mark.cy) <= 32.0:
                near, far = a, b
                break
        if near is None or far is None:
            continue
        for rect in rectangles:
            if segment.style == "solid":
                if not rect.strictly_contains(far[0], far[1], 1.0):
                    continue
            else:
                if not rect.contains_point(far[0], far[1], 2.0):
                    continue
            found.append(
                {
                    "segment": segment,
                    "rect": rect,
                    "near": near,
                    "far": far,
                }
            )
    return found


@dataclass(frozen=True)
class DimensionCandidate:
    """Intermediate, inspectable evidence for one mark/footprint/chain attempt."""

    page_uid: str
    stage: str
    status: str
    element_mark: str | None
    reason: str
    evidence: Mapping[str, Any]
    candidate_key: str = ""
    extractor_version: str = TAGGED_DIMENSION_EXTRACTOR_VERSION

    def to_row(self, run_id: str) -> dict[str, Any]:
        return {
            "candidate_key": self.candidate_key,
            "run_id": run_id,
            "page_uid": self.page_uid,
            "stage": self.stage,
            "status": self.status,
            "element_mark": self.element_mark,
            "reason": self.reason,
            "candidate_json": json.dumps(dict(self.evidence), sort_keys=True, default=str),
            "extractor_version": self.extractor_version,
        }


@dataclass(frozen=True)
class SpatialDetection:
    chains: tuple["TaggedDimensionChain", ...]
    candidates: tuple[DimensionCandidate, ...]


def _column_note(spans: Sequence[_Span]) -> dict[str, Any] | None:
    """The first *native-backed* printed column note, if any.

    An OCR-only class note is never context authority for a chain. It remains
    visible in the OCR observation store, but it cannot establish the element
    class that admits an engineering comparison.
    """

    for span in spans:
        if span.evidence_origin not in _NATIVE_CONTEXT_ORIGINS:
            continue
        text = " ".join((span.text or "").split())
        match = _COLUMN_NOTE_RE.search(text)
        if match:
            return {
                "text": text,
                "bbox": [span.x0, span.y0, span.x1, span.y1],
                "basis": "printed_column_note",
                "evidence_origin": span.evidence_origin,
                "mark_range": [int(match.group(1)), int(match.group(2))],
            }
    return None


def _has_ocr_column_note(spans: Sequence[_Span]) -> bool:
    """Whether an OCR-only column note exists (recorded, never admitted)."""

    for span in spans:
        if span.evidence_origin in _NATIVE_CONTEXT_ORIGINS:
            continue
        if _COLUMN_NOTE_RE.search(" ".join((span.text or "").split())):
            return True
    return False



@dataclass(frozen=True)
class TaggedDimensionChain:
    """One source-grounded element/property reading and all its geometry."""

    page_uid: str
    element_mark: str
    element_type: str
    property_name: str
    direction: str
    value: float
    unit: str
    unit_basis: str
    scale: str
    footprint: tuple[float, float, float, float]
    chain: Mapping[str, Any]
    tag_bbox: tuple[float, float, float, float]
    leader: tuple[float, float, float, float]
    evidence_text: str
    validation_status: str
    validation_note: str
    chain_key: str = ""
    extractor_version: str = TAGGED_DIMENSION_EXTRACTOR_VERSION
    element_class_evidence: str | None = None
    element_class_basis: str | None = None
    geometry_provenance: Mapping[str, Any] | None = None
    alternatives: tuple[Mapping[str, Any], ...] = ()
    candidate_stage: str = "admitted"
    # Offline Core 1R: "native" or "ocr". An OCR-origin chain means at least one
    # comparison-relevant component came from local OCR. For the admitted Level C
    # route that component is the printed number only; every geometric gate and
    # every context field (mark, class, unit, scale) is native and independent.
    # ``component_provenance`` names the true origin of *each* component so a
    # hybrid chain can never be presented as entirely native.
    evidence_origin: str = "native"
    ocr_provenance: Mapping[str, Any] | None = None
    component_provenance: Mapping[str, Any] | None = None
    comparison_context_origin: str = "native"

    def to_row(self, run_id: str) -> dict[str, Any]:
        chain_payload = dict(self.chain)
        chain_payload["geometry_provenance"] = (
            dict(self.geometry_provenance) if self.geometry_provenance else None
        )
        chain_payload["element_class_evidence"] = self.element_class_evidence
        chain_payload["element_class_basis"] = self.element_class_basis
        chain_payload["alternatives"] = [dict(item) for item in self.alternatives]
        chain_payload["candidate_stage"] = self.candidate_stage
        chain_payload["evidence_origin"] = self.evidence_origin
        chain_payload["evidence_admission_version"] = (
            CHAIN_EVIDENCE_ADMISSION_VERSION
        )
        chain_payload["comparison_context_origin"] = self.comparison_context_origin
        chain_payload["component_provenance"] = (
            dict(self.component_provenance) if self.component_provenance else None
        )
        chain_payload["ocr_provenance"] = (
            dict(self.ocr_provenance) if self.ocr_provenance else None
        )
        return {
            "chain_key": self.chain_key,
            "run_id": run_id,
            "page_uid": self.page_uid,
            "element_mark": self.element_mark,
            "element_type": self.element_type,
            "property_name": self.property_name,
            "direction": self.direction,
            "value": self.value,
            "unit": self.unit,
            "unit_basis": self.unit_basis,
            "scale": self.scale,
            "footprint_json": json.dumps(self.footprint),
            "chain_json": json.dumps(chain_payload, sort_keys=True),
            "leader_json": json.dumps(self.leader),
            "tag_bbox_json": json.dumps(self.tag_bbox),
            "evidence_text": self.evidence_text,
            "validation_status": self.validation_status,
            "validation_note": self.validation_note,
            "extractor_version": self.extractor_version,
        }


def _stable_chain_key(*parts: Any) -> str:
    from .index_store import stable_hash

    return stable_hash("tagged-dimension-chain", *parts)


def tagged_chain_identity_key(
    *,
    page_uid: str,
    element_mark: str,
    property_name: str,
    direction: str,
    value: Any,
    footprint: Sequence[Any],
    boundaries: Sequence[Any],
) -> str:
    """Canonical identity of one persisted dimension chain.

    This is the identity the extractor persists as ``chain_key``. The value
    adapter records it in ``evidence_geometry.chain_key`` so the read-side
    freshness projection can name the exact chain a comparison consumed; a
    surviving chain for another property/element (or a re-created chain at a
    different footprint) cannot stand in for it.
    """

    return _stable_chain_key(
        page_uid,
        element_mark,
        property_name,
        direction,
        round(float(value), 3),
        tuple(round(float(v), 2) for v in footprint),
        tuple(round(float(v), 2) for v in boundaries),
    )


def _stable_candidate_key(*parts: Any) -> str:
    from .index_store import stable_hash

    return stable_hash("dimension-candidate", *parts)


def _bbox_distance(
    a: tuple[float, float, float, float], b: tuple[float, float, float, float]
) -> float:
    dx = max(0.0, max(a[0], b[0]) - min(a[2], b[2]))
    dy = max(0.0, max(a[1], b[1]) - min(a[3], b[3]))
    return math.hypot(dx, dy)


def _rect_near_mark(rect: Rectangle, mark: _Span, radius: float) -> bool:
    return _bbox_distance(
        rect.bbox, (mark.x0, mark.y0, mark.x1, mark.y1)
    ) <= radius


def _rect_contains(outer: Rectangle, inner: Rectangle, tolerance: float = 0.5) -> bool:
    if outer.key == inner.key:
        return False
    if not (
        outer.contains_point(inner.x0, inner.y0, tolerance)
        and outer.contains_point(inner.x1, inner.y1, tolerance)
    ):
        return False
    return outer.width > inner.width + 1.0 or outer.height > inner.height + 1.0


def _candidate_evidence(
    *,
    mark: _Span,
    scale: str,
    unit_basis: str,
    rectangles: Sequence[Rectangle],
    leaders: Sequence[Mapping[str, Any]],
    chains: Sequence[_ChainSegment] = (),
    missing_axes: Sequence[str] = (),
    element_class: Mapping[str, Any] | None = None,
    geometry_completeness: str = "current",
) -> dict[str, Any]:
    return {
        "element_mark": normalize_element_mark(mark.text),
        "mark_bbox": [ round(mark.x0, 3), round(mark.y0, 3), round(mark.x1, 3), round(mark.y1, 3) ],
        "scale": scale,
        "unit_basis": unit_basis,
        "geometry_completeness": geometry_completeness,
        "element_class": dict(element_class) if element_class else None,
        "footprints": [rect.to_dict() for rect in rectangles],
        "leaders": [
            {
                "segment": leader["segment"].to_dict(),
                "near": [round(v, 3) for v in leader["near"]],
                "far": [round(v, 3) for v in leader["far"]],
                "footprint": [round(v, 3) for v in leader["rect"].bbox],
            }
            for leader in leaders
        ],
        "chains": [chain.to_dict() for chain in chains],
        "missing_axes": list(missing_axes),
    }


def detect_tagged_dimension_evidence(
    *,
    page_uid: str,
    spans: Iterable[Any],
    geometry: Iterable[Any],
    page_width: float,
    page_height: float,
    scale: str | None,
    geometry_version: str | None = None,
    scale_evidence_origin: str | None = None,
    rotation: int = 0,
) -> SpatialDetection:
    """Detect tagged element dimensions and preserve every refusal stage.

    The admission gates remain strict:

    1. an explicit **native-backed** body mark;
    2. a closed footprint made of real non-hairline strokes;
    3. a separate leader stroke from the mark into exactly that footprint
       (nested or multiple footprints are refused as ambiguous);
    4. a printed dimension segment on both axes whose extension ticks and drawn
       size agree at the printed sheet scale;
    5. a native printed millimetre declaration establishing the unit;
    6. a native printed note establishing the S-mark element class;
    7. a native-verified declared scale for an OCR-involved chain.

    No nearest-neighbour result is admitted on proximity alone. Element marks,
    unit declarations and class notes recovered by OCR are retained as OCR
    evidence, but they are never promoted to native context authority here.
    """
    scale_match = _SCALE_RE.search(scale or "")
    if not scale_match:
        return SpatialDetection((), ())
    denominator = int(scale_match.group(1))
    if denominator <= 0:
        return SpatialDetection((), ())
    mm_per_pt = 25.4 / 72.0 * denominator

    frame = try_page_frame(page_width, page_height, rotation)
    if frame is None:
        # An unknown rotation must never be silently treated as upright.
        return SpatialDetection((), ())

    normalised = [s for s in (_span(x) for x in spans) if s is not None]

    def _body_gate(span: _Span) -> bool:
        box = frame.to_display_box((span.x0, span.y0, span.x1, span.y1))
        return (
            box[2] < frame.display_width * 0.80
            and box[3] < frame.display_height * 0.87
        )

    def _titleblock_gate(span: _Span) -> bool:
        box = frame.to_display_box((span.x0, span.y0, span.x1, span.y1))
        return (
            box[0] > frame.display_width * 0.75
            and box[1] > frame.display_height * 0.82
        )

    tags = [
        s
        for s in normalised
        if _TAG_RE.fullmatch(s.text)
        and s.evidence_origin in _NATIVE_CONTEXT_ORIGINS
        and s.size < 10.0
        and _body_gate(s)
    ]
    if not tags:
        return SpatialDetection((), ())

    mm_spans = [
        s
        for s in normalised
        if _MM_DECLARATION_RE.fullmatch(s.text) and _titleblock_gate(s)
    ]
    native_mm = [
        s for s in mm_spans if s.evidence_origin in _NATIVE_CONTEXT_ORIGINS
    ]
    mm_declaration = bool(native_mm)
    unit_declaration_origin = (
        _CONTEXT_NATIVE
        if native_mm
        else _CONTEXT_OCR
        if mm_spans
        else _CONTEXT_MISSING
    )
    unit_basis = UNIT_BASIS_PRINTED_MM if mm_declaration else "unverified_unit"
    element_class = _column_note(normalised)
    ocr_class_note = _has_ocr_column_note(normalised)
    scale_origin = str(scale_evidence_origin or "native").strip().lower()
    if scale_origin in _NATIVE_CONTEXT_ORIGINS:
        scale_context_origin = _CONTEXT_NATIVE
    elif scale_origin == _CONTEXT_OCR:
        scale_context_origin = _CONTEXT_OCR
    else:
        scale_context_origin = "unverified"
    geometry_completeness = (
        "legacy_v1_subset"
        if geometry_version in LEGACY_TAGGED_GEOMETRY_VERSIONS
        else "current"
    )

    index = SpatialIndex(geometry)
    candidates: list[DimensionCandidate] = []
    results: list[TaggedDimensionChain] = []
    for tag in tags:
        mark = normalize_element_mark(tag.text)
        if not mark:
            continue
        class_verified = element_class is not None
        class_range_note = None
        if element_class is not None:
            mark_match = re.search(r"S(\d{1,2})", mark)
            low_mark, high_mark = element_class.get("mark_range", [0, 99])
            if not mark_match or not (low_mark <= int(mark_match.group(1)) <= high_mark):
                class_verified = False
                class_range_note = (
                    f"printed column note covers S{low_mark} til S{high_mark}; "
                    f"{mark} is outside that range"
                )
        class_evidence = (
            dict(element_class, verified=class_verified)
            if element_class is not None
            else None
        )
        window = (
            max(0.0, tag.cx - 190.0),
            max(0.0, tag.cy - 190.0),
            min(page_width, tag.cx + 190.0),
            min(page_height, tag.cy + 190.0),
        )
        local_primitives = [segment.to_dict() for segment in index.near_box(window, 2.0)]
        local = SpatialIndex(local_primitives)
        rectangles = [
            rect
            for rect in local.closed_rectangles(
                min_size_pt=100.0 / mm_per_pt,
                max_size_pt=2000.0 / mm_per_pt,
                styles=("dashed", "solid"),
                tolerance=1.0,
            )
            if _rect_near_mark(rect, tag, 190.0)
        ]
        if not rectangles:
            evidence = _candidate_evidence(
                mark=tag,
                scale=str(scale),
                unit_basis=unit_basis,
                rectangles=(),
                leaders=(),
                element_class=class_evidence,
                geometry_completeness=geometry_completeness,
            )
            candidates.append(
                DimensionCandidate(
                    candidate_key=_stable_candidate_key(page_uid, mark, "mark_without_footprint", round(tag.cx, 1), round(tag.cy, 1)),
                    page_uid=page_uid,
                    stage="mark_without_footprint",
                    status="observed",
                    element_mark=mark,
                    reason="no closed solid or dashed axis-aligned footprint within 190 pt",
                    evidence=evidence,
                )
            )
            continue

        leaders = _leader_candidates(local, tag, rectangles)
        if not leaders:
            evidence = _candidate_evidence(
                mark=tag,
                scale=str(scale),
                unit_basis=unit_basis,
                rectangles=rectangles,
                leaders=(),
                element_class=class_evidence,
                geometry_completeness=geometry_completeness,
            )
            candidates.append(
                DimensionCandidate(
                    candidate_key=_stable_candidate_key(page_uid, mark, "footprint_without_leader", tuple(r.key for r in rectangles)),
                    page_uid=page_uid,
                    stage="footprint_without_leader",
                    status="observed",
                    element_mark=mark,
                    reason="closed footprint found but no separate leader stroke connects the mark to it",
                    evidence=evidence,
                )
            )
            continue

        target_rects = {leader["rect"].key: leader["rect"] for leader in leaders}
        nested = any(
            a is not b
            and a.contains_point(b.x0, b.y0, 0.5)
            and a.contains_point(b.x1, b.y1, 0.5)
            and (a.width > b.width + 1.0 or a.height > b.height + 1.0)
            for a in target_rects.values()
            for b in target_rects.values()
        )
        if len(target_rects) > 1 or nested:
            evidence = _candidate_evidence(
                mark=tag,
                scale=str(scale),
                unit_basis=unit_basis,
                rectangles=tuple(target_rects.values()),
                leaders=leaders,
                element_class=class_evidence,
                geometry_completeness=geometry_completeness,
            )
            candidates.append(
                DimensionCandidate(
                    candidate_key=_stable_candidate_key(page_uid, mark, "ambiguous_footprint", tuple(sorted(target_rects))),
                    page_uid=page_uid,
                    stage="ambiguous_footprint",
                    status="ambiguous",
                    element_mark=mark,
                    reason=(
                        "leader endpoint falls in multiple or nested footprints; "
                        "the nearest footprint is not taken as engineering identity"
                    ),
                    evidence=evidence,
                )
            )
            continue

        rect = next(iter(target_rects.values()))
        leader = leaders[0]
        # Nested/overlapping footprints are composite geometry even when the
        # mark's leader enters only the outer one. The inner footprint is still a
        # competing identity, so the target is not taken as the element.
        composite = [
            other
            for other in rectangles
            if _rect_contains(rect, other) or _rect_contains(other, rect)
        ]
        if composite:
            evidence = _candidate_evidence(
                mark=tag,
                scale=str(scale),
                unit_basis=unit_basis,
                rectangles=(rect, *composite),
                leaders=leaders,
                element_class=class_evidence,
                geometry_completeness=geometry_completeness,
            )
            candidates.append(
                DimensionCandidate(
                    candidate_key=_stable_candidate_key(
                        page_uid,
                        mark,
                        "ambiguous_footprint",
                        rect.key,
                        tuple(sorted(other.key for other in composite)),
                    ),
                    page_uid=page_uid,
                    stage="ambiguous_footprint",
                    status="ambiguous",
                    element_mark=mark,
                    reason=(
                        "target footprint is nested with or overlaps another local "
                        "footprint; the nearest footprint is not taken as "
                        "engineering identity"
                    ),
                    evidence=evidence,
                )
            )
            continue
        chain_segments = _chain_segments(normalised, local, mm_per_pt, window, frame)
        h_chain, h_alternatives = _find_chain_match(
            rect, chain_segments, "H", mm_per_pt, rotation=frame.rotation
        )
        v_chain, v_alternatives = _find_chain_match(
            rect, chain_segments, "V", mm_per_pt, rotation=frame.rotation
        )
        missing = [
            name
            for name, value in (("horizontal", h_chain), ("vertical", v_chain))
            if value is None
        ]
        if h_chain is None or v_chain is None:
            evidence = _candidate_evidence(
                mark=tag,
                scale=str(scale),
                unit_basis=unit_basis,
                rectangles=(rect,),
                leaders=leaders,
                chains=chain_segments,
                missing_axes=missing,
                element_class=class_evidence,
                geometry_completeness=geometry_completeness,
            )
            candidates.append(
                DimensionCandidate(
                    candidate_key=_stable_candidate_key(page_uid, mark, "footprint_without_dual_axis_chain", rect.key),
                    page_uid=page_uid,
                    stage="footprint_without_dual_axis_chain",
                    status="refused",
                    element_mark=mark,
                    reason=(
                        f"footprint {rect.bbox} has no supported dimension segment on "
                        f"both axes (missing: {', '.join(missing)})"
                    ),
                    evidence=evidence,
                )
            )
            continue

        notes: list[str] = []
        status = VALID_OK
        if not mm_declaration:
            status = VALID_QUARANTINED
            notes.append(
                "printed chain is geometrically valid but no printed mm "
                "declaration establishes the unit basis"
            )
        if not class_verified:
            status = VALID_QUARANTINED
            notes.append(
                class_range_note
                or (
                    "no printed column note establishes the S-mark element class; "
                    "the column interpretation is an unverified convention"
                )
            )
        number_context_origin = (
            _CONTEXT_NATIVE
            if (
                tag.evidence_origin in _NATIVE_CONTEXT_ORIGINS
                and class_verified
                and element_class is not None
                and element_class.get("evidence_origin") in _NATIVE_CONTEXT_ORIGINS
                and unit_declaration_origin == _CONTEXT_NATIVE
                and scale_context_origin == _CONTEXT_NATIVE
            )
            else _CONTEXT_OCR
            if (
                tag.evidence_origin == _CONTEXT_OCR
                or unit_declaration_origin == _CONTEXT_OCR
                or scale_context_origin == _CONTEXT_OCR
            )
            else "unverified"
        )
        number_has_ocr = (
            h_chain.evidence_origin == "ocr" or v_chain.evidence_origin == "ocr"
        )
        if scale_context_origin == _CONTEXT_OCR:
            status = VALID_QUARANTINED
            notes.append(
                "the declared scale was recovered by local OCR and is not "
                "independently native-verified context; the chain is preserved "
                "as limited evidence and is not admitted to comparison"
            )
        elif number_has_ocr and scale_context_origin != _CONTEXT_NATIVE:
            status = VALID_QUARANTINED
            notes.append(
                "the printed number was recovered by local OCR but the declared "
                "scale is not native-verified; an OCR number may not establish a "
                "comparison subject from unverified scale context"
            )
        if status == VALID_OK:
            notes.append(
                "explicit element mark + closed "
                f"{rect.style} footprint + printed dimension segment on both axes "
                "whose extension ticks and drawn size agree at the sheet scale; "
                f"element class 'column' confirmed by printed note "
                f"'{element_class['text']}'; type-level identity only"
            )
        if geometry_completeness == "legacy_v1_subset":
            notes.append(
                "geometry is the legacy v1 dashed/extension-tick subset; the "
                "solid-footprint generalization requires re-extraction but the "
                "S2 chain remains reproducible"
            )
        note = "; ".join(notes)

        footprint = rect.bbox
        if class_verified:
            class_basis = str(element_class["basis"])
        elif element_class is not None:
            class_basis = "unverified_mark_range"
        else:
            class_basis = "unverified_s_mark_convention"
        common = dict(
            page_uid=page_uid,
            element_mark=mark,
            element_type=(ELEMENT_TYPE_COLUMN if class_verified else "unclassified"),
            unit=UNIT_MM,
            unit_basis=unit_basis,
            scale=str(scale),
            footprint=footprint,
            tag_bbox=(tag.x0, tag.y0, tag.x1, tag.y1),
            leader=(
                leader["segment"].x0,
                leader["segment"].y0,
                leader["segment"].x1,
                leader["segment"].y1,
            ),
            validation_status=status,
            validation_note=note,
            element_class_evidence=(
                str(element_class["text"]) if element_class else None
            ),
            element_class_basis=class_basis,
        )
        alternatives = [
            {"orientation": alt.orientation, "value": alt.value, "text": alt.text,
             "boundaries": [round(v, 3) for v in alt.boundaries],
             "dimension_line": round(alt.dimension_line, 3)}
            for alt in (h_alternatives + v_alternatives)
        ]
        element_class_component_origin = (
            _CONTEXT_NATIVE
            if (
                class_verified
                and element_class is not None
                and element_class.get("evidence_origin") in _NATIVE_CONTEXT_ORIGINS
            )
            else _CONTEXT_OCR
            if ocr_class_note
            else "unverified"
        )
        provenance = {
            "coordinate_frame": COORD_FRAME_CROPBOX_UNROTATED,
            "page_rotation": frame.rotation,
            "footprint_style": rect.style,
            "geometry_completeness": geometry_completeness,
            "footprint_edges": [edge.to_dict() for edge in rect.edges],
            "horizontal_chain": h_chain.to_dict(),
            "vertical_chain": v_chain.to_dict(),
            "leader": leader["segment"].to_dict(),
            "leader_near": [round(v, 3) for v in leader["near"]],
            "leader_far": [round(v, 3) for v in leader["far"]],
            "element_class_evidence": dict(element_class) if element_class else None,
            "component_provenance": {
                "element_mark": tag.evidence_origin,
                "element_class_note": element_class_component_origin,
                "unit_declaration": unit_declaration_origin,
                "scale": scale_context_origin,
                "footprint_geometry": "native",
                "leader": "native",
                "dimension_terminations": "native",
            },
        }
        for property_name, direction, chain in (
            (PROPERTY_WIDTH, "horizontal", h_chain),
            (PROPERTY_DEPTH, "vertical", v_chain),
        ):
            chain_dict = chain.to_dict()
            chain_dict["values"] = [chain.value]
            chain_dict["texts"] = [chain.text]
            chain_dict["extension_ticks"] = [
                [round(tick.cx, 3), round(tick.cy, 3)] for tick in chain.ticks
            ]
            chain_has_ocr_dimension = chain.evidence_origin == "ocr"
            overall_origin = (
                "ocr"
                if (
                    chain_has_ocr_dimension
                    or scale_context_origin == _CONTEXT_OCR
                    or element_class_component_origin == _CONTEXT_OCR
                    or unit_declaration_origin == _CONTEXT_OCR
                )
                else "native"
            )
            component_provenance = {
                "dimension_value": chain.evidence_origin,
                "element_mark": tag.evidence_origin,
                "element_class_note": element_class_component_origin,
                "unit_declaration": unit_declaration_origin,
                "scale": scale_context_origin,
                "footprint_geometry": "native",
                "leader": "native",
                "dimension_terminations": "native",
                "comparison_context": number_context_origin,
            }
            origin_note = (
                " The printed number was recovered by local OCR; the leader, "
                "footprint, extension ticks and scale agreement are independent "
                "native vector evidence, and the reading remains an advisory "
                "human-review candidate."
                if chain.evidence_origin == "ocr"
                else ""
            )
            evidence_text = (
                f"{tag.text} {property_name.replace('_', ' ')} {chain.value:g} {UNIT_MM} "
                f"from printed value {chain.text} "
                f"(dimension line "
                f"{'y' if chain.stored_orientation == 'H' else 'x'}="
                f"{chain.dimension_line:.1f} pt, supported boundaries "
                f"{[round(v, 1) for v in chain.boundaries]}) and closed "
                f"{rect.style} footprint ({footprint[0]:.1f}, {footprint[1]:.1f})-"
                f"({footprint[2]:.1f}, {footprint[3]:.1f}) at scale {scale}; "
                f"leader ({leader['segment'].x0:.1f}, {leader['segment'].y0:.1f})-"
                f"({leader['segment'].x1:.1f}, {leader['segment'].y1:.1f}) connects "
                f"the mark to the footprint; {note}.{origin_note}"
            )
            key = tagged_chain_identity_key(
                page_uid=page_uid,
                element_mark=mark,
                property_name=property_name,
                direction=direction,
                value=chain.value,
                footprint=footprint,
                boundaries=chain.boundaries,
            )
            results.append(
                TaggedDimensionChain(
                    chain_key=key,
                    chain=chain_dict,
                    evidence_text=evidence_text,
                    geometry_provenance=provenance,
                    alternatives=tuple(alternatives),
                    candidate_stage=(
                        "admitted" if status == VALID_OK else "quarantined"
                    ),
                    evidence_origin=overall_origin,
                    comparison_context_origin=number_context_origin,
                    component_provenance=component_provenance,
                    ocr_provenance=chain.ocr_provenance,
                    **common,
                    property_name=property_name,
                    direction=direction,
                    value=chain.value,
                )
            )
        evidence = _candidate_evidence(
            mark=tag,
            scale=str(scale),
            unit_basis=unit_basis,
            rectangles=(rect,),
            leaders=leaders,
            chains=(h_chain, v_chain),
            element_class=element_class,
        )
        candidates.append(
            DimensionCandidate(
                candidate_key=_stable_candidate_key(page_uid, mark, "admitted", rect.key, round(h_chain.value, 3), round(v_chain.value, 3)),
                page_uid=page_uid,
                stage="admitted" if status == VALID_OK else "quarantined",
                status=status,
                element_mark=mark,
                reason=note,
                evidence=evidence,
            )
        )

    # A printed dimension segment is a single graphical claim. If two different
    # footprints on the same sheet are matched to the same segment (for example
    # two stacked columns and one segment between them), neither association is
    # admitted. The nearest footprint is not silently preferred.
    def claim_key(chain: TaggedDimensionChain) -> tuple:
        boundaries = chain.chain.get("boundaries") or []
        return (
            chain.direction,
            chain.property_name,
            tuple(round(float(v), 1) for v in boundaries),
            round(float(chain.chain.get("dimension_line") or 0.0), 1),
            round(float(chain.value), 1),
        )

    claims: dict[tuple, list[TaggedDimensionChain]] = {}
    for chain in results:
        claims.setdefault(claim_key(chain), []).append(chain)
    shared_claims = {
        key: group
        for key, group in claims.items()
        if len({chain.footprint for chain in group}) > 1
    }
    if shared_claims:
        adjusted: list[TaggedDimensionChain] = []
        for chain in results:
            group = shared_claims.get(claim_key(chain))
            if group is None:
                adjusted.append(chain)
                continue
            footprints = sorted({item.footprint for item in group})
            note = (
                "the same printed dimension segment is claimed by multiple "
                "footprints; refused as shared evidence (the nearest footprint is "
                "not taken as identity)"
            )
            updated = replace(
                chain,
                validation_status=VALID_QUARANTINED,
                validation_note=note,
                candidate_stage="quarantined",
            )
            adjusted.append(updated)
            candidates.append(
                DimensionCandidate(
                    candidate_key=_stable_candidate_key(
                        page_uid,
                        updated.element_mark,
                        "ambiguous_shared_chain",
                        updated.chain_key,
                        tuple(
                            tuple(round(v, 2) for v in footprint)
                            for footprint in footprints
                        ),
                    ),
                    page_uid=page_uid,
                    stage="ambiguous_shared_chain",
                    status="ambiguous",
                    element_mark=updated.element_mark,
                    reason=note,
                    evidence={
                        "chain": dict(updated.chain),
                        "footprints": [
                            [round(v, 3) for v in footprint]
                            for footprint in footprints
                        ],
                        "shared_chain_key": updated.chain_key,
                    },
                )
            )
        results = adjusted

    # Every candidate coordinate is a stored CropBox coordinate. Record the
    # frame and rotation with the audit evidence so a refusal can be interpreted
    # without re-opening the PDF.
    candidates = [
        replace(
            candidate,
            evidence={
                **dict(candidate.evidence),
                "coordinate_frame": COORD_FRAME_CROPBOX_UNROTATED,
                "page_rotation": frame.rotation,
            },
        )
        for candidate in candidates
    ]
    unique_chains = {chain.chain_key: chain for chain in results}
    unique_candidates = {candidate.candidate_key: candidate for candidate in candidates}
    return SpatialDetection(
        chains=tuple(
            sorted(
                unique_chains.values(),
                key=lambda c: (c.element_mark, c.property_name, c.footprint),
            )
        ),
        candidates=tuple(
            sorted(
                unique_candidates.values(),
                key=lambda c: (c.stage, c.element_mark or "", c.candidate_key),
            )
        ),
    )


def detect_tagged_dimension_chains(
    *,
    page_uid: str,
    spans: Iterable[Any],
    geometry: Iterable[Any],
    page_width: float,
    page_height: float,
    scale: str | None,
    scale_evidence_origin: str | None = None,
    rotation: int = 0,
) -> tuple[TaggedDimensionChain, ...]:
    """Backward-compatible admission-only view of the spatial detector."""
    return detect_tagged_dimension_evidence(
        page_uid=page_uid,
        spans=spans,
        geometry=geometry,
        page_width=page_width,
        page_height=page_height,
        scale=scale,
        scale_evidence_origin=scale_evidence_origin,
        rotation=rotation,
    ).chains



def store_dimension_candidates(
    db: Any, run_id: str, page_uid: str, candidates: Sequence[DimensionCandidate]
) -> int:
    """Replace one page's candidate-audit rows atomically (idempotent)."""
    from .storage import utcnow

    now = utcnow()
    with db.transaction() as cur:
        cur.execute(
            "DELETE FROM dimension_candidates WHERE run_id = ? AND page_uid = ?",
            (run_id, page_uid),
        )
        for candidate in candidates:
            row = candidate.to_row(run_id)
            row["created_at"] = now
            columns = ", ".join(row)
            placeholders = ", ".join("?" for _ in row)
            cur.execute(
                f"INSERT INTO dimension_candidates ({columns}) VALUES ({placeholders})",
                tuple(row.values()),
            )
    return len(candidates)


def store_tagged_dimension_chains(
    db: Any, run_id: str, page_uid: str, chains: Sequence[TaggedDimensionChain]
) -> int:
    """Replace one page's chained-dimension rows atomically (idempotent)."""
    from .storage import utcnow

    now = utcnow()
    with db.transaction() as cur:
        cur.execute(
            "DELETE FROM dimension_chains WHERE run_id = ? AND page_uid = ?",
            (run_id, page_uid),
        )
        for chain in chains:
            row = chain.to_row(run_id)
            row["created_at"] = now
            columns = ", ".join(row)
            placeholders = ", ".join("?" for _ in row)
            cur.execute(
                f"INSERT INTO dimension_chains ({columns}) VALUES ({placeholders})",
                tuple(row.values()),
            )
    return len(chains)


def add_shared_element_edges(
    db: Any, store: Any, run_id: str, page_node: Mapping[str, int]
) -> int:
    """Add type-level relationship edges for identical explicit element marks.

    Only validated chains participate. An edge means "these two drawings carry
    the same marked column type with a source-bound cross-section reading"; it
    does not assert physical-instance identity.
    """
    try:
        rows = db.conn.execute(
            """
            SELECT page_uid, element_mark, property_name, chain_json
            FROM dimension_chains
            WHERE run_id = ? AND validation_status = ? AND extractor_version = ?
            ORDER BY element_mark, page_uid, property_name
            """,
            (run_id, VALID_OK, TAGGED_DIMENSION_EXTRACTOR_VERSION),
        ).fetchall()
    except sqlite3.OperationalError:  # pre-v10 database
        return 0
    by_mark: dict[str, dict[str, set[str]]] = {}
    origins_by_mark_page_property: dict[tuple[str, str, str], str] = {}
    for row in rows:
        mark = str(row["element_mark"])
        page = str(row["page_uid"])
        property_name = str(row["property_name"])
        try:
            chain_payload = json.loads(row["chain_json"] or "{}")
        except (TypeError, ValueError):
            chain_payload = None
        compatible, _reason = chain_evidence_compatibility(chain_payload)
        if not compatible:
            # Legacy/incomplete provenance is preserved in dimension_chains but
            # never becomes a current shared-mark relationship.
            continue
        origin = str(chain_payload.get("evidence_origin") or "")
        if origin == "ocr" and not chain_context_is_native(chain_payload):
            continue
        by_mark.setdefault(mark, {}).setdefault(page, set()).add(property_name)
        origins_by_mark_page_property[(mark, page, property_name)] = origin
    added = 0
    for mark in sorted(by_mark):
        pages = sorted(p for p in by_mark[mark] if p in page_node)
        for i in range(len(pages)):
            for j in range(i + 1, len(pages)):
                a, b = pages[i], pages[j]
                properties = sorted(by_mark[mark][a] & by_mark[mark][b])
                if not properties:
                    continue
                origins = sorted(
                    {
                        origins_by_mark_page_property.get((mark, page, prop), "native")
                        for page in (a, b)
                        for prop in properties
                    }
                )
                added += int(
                    store.add_edge(
                        run_id,
                        EDGE_SHARED_ELEMENT_MARK,
                        page_node[a],
                        page_node[b],
                        EDGE_ELEMENT_MARK,
                        1.0,
                        None,
                        {
                            "element_mark": mark,
                            "element_type": ELEMENT_TYPE_COLUMN,
                            "subject_identifier": f"COLUMN TYPE {mark}",
                            "properties": properties,
                            "evidence_origins": origins,
                            "basis": "explicit_mark_and_native_dimension_geometry",
                        },
                        # Salt the stable edge identity with the mark so a pair
                        # that shares several marks keeps one edge per mark.
                        src_key=f"{a}|mark={mark}",
                        dst_key=f"{b}|mark={mark}",
                    )
                    or 0
                )
    return added
