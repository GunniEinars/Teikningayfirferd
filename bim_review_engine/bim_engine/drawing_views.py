"""Conservative, source-grounded drawing-view and scale evidence.

The general dimension-annotation extractor previously treated every standalone
``1:N`` token on a page as equally applicable to every printed value on that
page. That is unsafe on construction sheets containing several views at
different scales: a value in a 1:5 detail can be "validated" against a 1:50
plan declaration elsewhere on the same sheet.

This module does not invent view boundaries. A view is a declaration anchor
built from:

* a standalone printed scale token outside the title block;
* the nearest printed view heading/title, when one is present;
* a real closed drawing frame only when the PDF actually contains one;
* its grounded member bboxes.

Annotations are only assigned to a declaration when the assignment is
unambiguous. When conflicting declarations are close to an annotation, the
annotation keeps every alternative and scale-dependent validation is refused.
A page-global declaration is used only when the page has a single distinct
declaration (or a drawing-identity fallback).
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass, field, replace
from typing import Any, Iterable, Mapping, Sequence

from .extraction import PageCoordinateFrame, try_page_frame
from .scale_convention import is_scale_notation, parse_scale_denominator
from .spatial_geometry import SpatialIndex
from .view_segmentation import (
    STATUS_SUPPORTED as SEGMENTATION_SUPPORTED,
    VIEW_SEGMENTATION_VERSION,
    segment_view_regions,
)

# 1.1.0 (Phase 21): a distant dimension label is not joined into the heading.
# 1.2.0: title-block/scale-bar/heading layout is evaluated on the displayed
#        sheet for /Rotate pages, while declarations keep stored coordinates.
# 1.3.0 (GENERALIZATION-4B): multiple same-scale printed headings on one page
#        are separated into source-backed native-geometry view regions instead
#        of collapsing the whole sheet into one page-scope view.
# 1.4.0 (CORE-Q3): view-label classification is unchanged.
# 1.5.0 (CONSTRUCTION REVIEW-15): scale recognition now also accepts imperial
#       architectural scales (``1/8" = 1'-0"``) through the shared
#       ``scale_convention`` parser; the metric ratio path is unchanged.
# 1.6.0 (CONSTRUCTION REVIEW-21): a complete scale label preceded by an explicit
#       printed cue (``SCALE: 1/4" = 1'-0"``, ``MÁLSTIKA: 1:50``) is recognised.
#       This is a shared-parser change; the declaration/title-block rules and the
#       metric path are unchanged.
VIEW_DETECTION_VERSION = "1.6.0"

_NUMERIC_RE = re.compile(r"^\d+$")
_VIEW_KEYWORD_RE = re.compile(
    r"(sni[\u00f0d\ufffd]|deili|detail|section|grunnmynd|plan|undirsta[\u00f0d\ufffd]a|"
    r"sv\u00e6[\u00f0d\ufffd]i|elevation|sk[e\u00e6]ma)",
    re.IGNORECASE,
)
_DETAIL_KEYWORD_RE = re.compile(
    r"(sni[\u00f0d\ufffd]|deili|detail|section)", re.IGNORECASE
)
_PLAN_KEYWORD_RE = re.compile(
    r"(grunnmynd|plan|undirsta[\u00f0d\ufffd]a|sv\u00e6[\u00f0d\ufffd]i|elevation)",
    re.IGNORECASE,
)

_REFERENCE_PATTERNS = (
    re.compile(
        r"(sni[\u00f0d\ufffd]|deili|detail|section)\s*([A-Z0-9]{1,3})\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b([A-Z0-9]{1,3})\s*(sni[\u00f0d\ufffd]|deili|detail|section)\b",
        re.IGNORECASE,
    ),
)

_UNIT_DECLARATION_PATTERNS = (
    re.compile(r"\ballar\s+m[aá]l\b.{0,40}\bmm\b", re.IGNORECASE),
    re.compile(r"\ball\s+dimensions?\b.{0,40}\b(mm|millimet)", re.IGNORECASE),
    re.compile(r"\bdimensions?\b.{0,40}\bin\s+(mm|millimet)", re.IGNORECASE),
)


def _value(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    try:
        return obj[name]
    except (KeyError, IndexError, TypeError):
        return getattr(obj, name, default)


def _bbox(obj: Any) -> tuple[float, float, float, float] | None:
    raw = _value(obj, "bbox")
    if raw is None:
        try:
            raw = (
                _value(obj, "x0"),
                _value(obj, "y0"),
                _value(obj, "x1"),
                _value(obj, "y1"),
            )
        except TypeError:
            return None
    try:
        x0, y0, x1, y1 = (float(v) for v in raw)
    except (TypeError, ValueError):
        return None
    return (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))


def _center(box: Sequence[float]) -> tuple[float, float]:
    return ((float(box[0]) + float(box[2])) / 2.0, (float(box[1]) + float(box[3])) / 2.0)


def _bbox_distance(
    a: Sequence[float], b: Sequence[float]
) -> float:
    dx = max(0.0, max(float(a[0]), float(b[0])) - min(float(a[2]), float(b[2])))
    dy = max(0.0, max(float(a[1]), float(b[1])) - min(float(a[3]), float(b[3])))
    return math.hypot(dx, dy)


def _union(boxes: Iterable[Sequence[float]]) -> tuple[float, float, float, float] | None:
    items = [tuple(float(v) for v in box) for box in boxes if box is not None]
    if not items:
        return None
    return (
        min(box[0] for box in items),
        min(box[1] for box in items),
        max(box[2] for box in items),
        max(box[3] for box in items),
    )


def _in_titleblock(
    box: Sequence[float],
    page_width: float,
    page_height: float,
    frame: PageCoordinateFrame | None = None,
) -> bool:
    """Only the actual title-block strips, not the whole bottom of the sheet.

    The earlier blanket ``bottom 10%`` rule also hid legitimate details in the
    lower drawing row. This rule keeps the right-hand title block and the
    narrow bottom-right title strip while leaving the drawing body visible.

    The rule is a displayed-sheet convention, so it is evaluated in the display
    frame on rotated pages. Callers keep persisted boxes in the stored frame.
    """
    display_box = tuple(float(v) for v in box)
    if frame is not None:
        display_box = frame.to_display_box(display_box)
        page_width = frame.display_width
        page_height = frame.display_height
    x0, y0, x1, y1 = display_box
    if x0 > page_width * 0.84 and y0 > page_height * 0.72:
        return True
    if x0 > page_width * 0.72 and y0 > page_height * 0.86:
        return True
    if y1 < page_height * 0.035 or x1 < page_width * 0.035:
        return True
    return False


def _stable_key(*parts: Any) -> str:
    payload = "\x1f".join(str(part) for part in parts)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


@dataclass(frozen=True)
class ScaleDeclaration:
    denominator: int
    bbox: tuple[float, float, float, float]
    text: str
    kind: str
    heading: str | None = None
    heading_bbox: tuple[float, float, float, float] | None = None
    scope_kind: str = "general"
    references: tuple[str, ...] = ()
    evidence: Mapping[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "denominator": self.denominator,
            "bbox": [round(v, 3) for v in self.bbox],
            "text": self.text,
            "kind": self.kind,
            "heading": self.heading,
            "heading_bbox": (
                [round(v, 3) for v in self.heading_bbox]
                if self.heading_bbox
                else None
            ),
            "scope_kind": self.scope_kind,
            "references": list(self.references),
            "evidence": dict(self.evidence),
        }


@dataclass(frozen=True)
class DrawingView:
    view_key: str
    page_uid: str
    index: int
    heading: str | None
    heading_bbox: tuple[float, float, float, float] | None
    anchor_bbox: tuple[float, float, float, float]
    region: tuple[float, float, float, float] | None
    region_basis: str
    scope: str
    scope_kind: str
    scale_declarations: tuple[ScaleDeclaration, ...]
    applicable_scales: tuple[int, ...]
    scale_status: str
    confidence: str
    references: tuple[str, ...]
    detection_version: str = VIEW_DETECTION_VERSION
    evidence: Mapping[str, Any] = field(default_factory=dict)

    def to_row(self, run_id: str) -> dict[str, Any]:
        return {
            "view_key": self.view_key,
            "run_id": run_id,
            "page_uid": self.page_uid,
            "view_index": self.index,
            "heading": self.heading,
            "heading_bbox_json": (
                json.dumps([round(v, 3) for v in self.heading_bbox])
                if self.heading_bbox
                else None
            ),
            "region_json": (
                json.dumps([round(v, 3) for v in self.region])
                if self.region
                else None
            ),
            "region_basis": self.region_basis,
            "scope": self.scope,
            "scope_kind": self.scope_kind,
            "scale_declarations_json": json.dumps(
                [declaration.to_dict() for declaration in self.scale_declarations],
                sort_keys=True,
            ),
            "applicable_scales_json": json.dumps(list(self.applicable_scales)),
            "scale_status": self.scale_status,
            "confidence": self.confidence,
            "references_json": json.dumps(list(self.references)),
            "evidence_json": json.dumps(dict(self.evidence), sort_keys=True, default=str),
            "detection_version": self.detection_version,
        }


@dataclass(frozen=True)
class UnitAuthority:
    unit: str | None
    status: str
    evidence: Mapping[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "unit": self.unit,
            "status": self.status,
            "evidence": dict(self.evidence),
        }


@dataclass(frozen=True)
class ViewAssignment:
    view_key: str | None
    assignment: str
    status: str
    applicable_scales: tuple[int, ...]
    scale_authority: str
    nearest_distance_pt: float | None = None
    alternatives: tuple[Mapping[str, Any], ...] = ()
    candidate_scales: tuple[int, ...] = ()
    candidate_views: Mapping[int, str] = field(default_factory=dict)
    evidence: Mapping[str, Any] = field(default_factory=dict)

    def to_evidence(self) -> dict[str, Any]:
        return {
            "view_key": self.view_key,
            "assignment": self.assignment,
            "status": self.status,
            "applicable_scales": list(self.applicable_scales),
            "candidate_scales": list(self.candidate_scales),
            "candidate_views": {
                str(key): value for key, value in self.candidate_views.items()
            },
            "scale_authority": self.scale_authority,
            "nearest_distance_pt": (
                round(self.nearest_distance_pt, 3)
                if self.nearest_distance_pt is not None
                else None
            ),
            "alternatives": [dict(item) for item in self.alternatives],
            **dict(self.evidence),
        }


@dataclass(frozen=True)
class DrawingViewDetection:
    page_uid: str
    views: tuple[DrawingView, ...]
    declarations: tuple[ScaleDeclaration, ...]
    unit_authority: UnitAuthority
    page_width: float
    page_height: float
    excluded_declarations: tuple[ScaleDeclaration, ...] = ()
    detection_version: str = VIEW_DETECTION_VERSION

    def assignment_for(self, box: Sequence[float]) -> ViewAssignment:
        return _assign(self, box)


def _with_excluded(
    views: Sequence[DrawingView], excluded: Sequence[ScaleDeclaration]
) -> tuple[DrawingView, ...]:
    payload = [item.to_dict() for item in excluded]
    return tuple(
        replace(
            view,
            evidence={**dict(view.evidence), "excluded_declarations": payload},
        )
        for view in views
    )


def is_page_unit_declaration(text: str) -> bool:
    """Return whether ``text`` is a printed page-level millimetre declaration.

    This is the shared predicate used both for native spans and for OCR text
    recovered from a scanned sheet. It does not promote a component note.
    """

    cleaned = " ".join(str(text or "").split())
    if not cleaned:
        return False
    lowered = cleaned.casefold()
    if "mm" not in lowered and "millimet" not in lowered:
        return False
    return any(pattern.search(cleaned) for pattern in _UNIT_DECLARATION_PATTERNS)


def detect_unit_authority(spans: Sequence[Any]) -> UnitAuthority:
    """Find an explicit, page-level printed unit declaration.

    A bare component note such as ``1000x300mm`` is not a page declaration. If
    no page-level declaration exists, the unit stays unresolved; callers may
    still record the documented drawing convention separately.
    """
    matches: list[tuple[tuple[float, float, float, float], str]] = []
    for span in spans:
        text = " ".join(str(_value(span, "text", "") or "").split())
        if not text:
            continue
        lowered = text.casefold()
        if "mm" not in lowered and "millimet" not in lowered:
            continue
        if is_page_unit_declaration(text):
            box = _bbox(span)
            if box is not None:
                matches.append((box, text))
    if not matches:
        return UnitAuthority(
            unit=None,
            status="unresolved",
            evidence={"reason": "no explicit page-level unit declaration was found"},
        )
    box = _union(box for box, _text in matches)
    return UnitAuthority(
        unit="mm",
        status="explicit_drawing_declaration",
        evidence={
            "declaration_text": [text for _box, text in matches[:4]],
            "declaration_bbox": [round(v, 3) for v in box] if box else None,
            "reason": (
                "a printed page-level declaration states that dimensions are in "
                "millimetres; component notes are not promoted to a page rule"
            ),
        },
    )


def unit_status_for(
    *,
    annotation_kind: str,
    scale_authority: str,
    unit_authority: UnitAuthority,
    note_unit_explicit: bool = False,
) -> tuple[str | None, str]:
    """Return ``(unit, status)`` without conflating inferred and explicit units."""
    if note_unit_explicit:
        return ("mm", "explicit_note_notation")
    if unit_authority.unit is not None and unit_authority.status == "explicit_drawing_declaration":
        return (unit_authority.unit, "explicit_drawing_declaration")
    if annotation_kind == "linear_dimension" and scale_authority in {
        "page_declaration",
        "drawing_identity",
        "view_declaration",
        "view_declaration_scale_agreement",
        "view_declaration_clear_margin",
    }:
        # A bare printed linear dimension in a scaled construction drawing is
        # conventionally millimetres. This is an inference, not an explicit
        # unit declaration, and must never be reported as the latter.
        return ("mm", "inferred_construction_mm_convention")
    return (None, "unresolved")


def classify_printed_notation(text: str) -> str:
    """Classify notation without asserting an engineering property.

    The result describes the *form* of the printed annotation. It deliberately
    does not turn a linear value into a wall, slab, duct or pipe property.
    """
    cleaned = " ".join((text or "").split())
    lowered = cleaned.casefold()
    if re.match(r"^[\u00d8\u2300\u2205]\s*\d", cleaned) or "dia" in lowered:
        return "diameter_notation"
    if re.match(r"^r\s*\d", cleaned, re.IGNORECASE):
        return "radius_notation"
    if re.match(r"^[+\-\u2212]\s*\d", cleaned):
        return "level_or_elevation"
    if "%" in cleaned:
        return "slope_or_gradient"
    if re.fullmatch(r"1\s*:\s*\d+", cleaned):
        # A ratio is a drawing scale in one context and a slope in another.
        # Preserve the ambiguity rather than asserting one meaning.
        return "scale_or_slope_notation"
    if "\u00b0" in cleaned:
        return "angular_measurement"
    if re.search(r"\bc\s*/\s*c\b|c\s*/\s*c(?=\s|\d|$)|@", cleaned, re.IGNORECASE):
        return "spacing_notation"
    if re.search(r"\b\d+\s*[x\u00d7]\s*\d+\s*mm\b", cleaned, re.IGNORECASE):
        return "equipment_or_component_size"
    if _NUMERIC_RE.fullmatch(cleaned):
        return "unclassified_numeric_annotation"
    return "unclassified_annotation"


def _span_size(span: Any) -> float:
    try:
        return float(_value(span, "size", 0.0) or 0.0)
    except (TypeError, ValueError):
        return 0.0


def _scale_tokens(
    spans: Sequence[Any],
    page_width: float,
    page_height: float,
    frame: PageCoordinateFrame | None = None,
) -> tuple[list[dict[str, Any]], list[ScaleDeclaration]]:
    tokens: list[dict[str, Any]] = []
    excluded: list[ScaleDeclaration] = []
    for span in spans:
        text = str(_value(span, "text", "") or "").strip()
        # Metric ratio (``1:50``) or imperial architectural scale
        # (``1/8" = 1'-0"``); the shared parser keeps both dimensionless.
        denominator = parse_scale_denominator(text)
        if denominator is None:
            continue
        if not (5 <= denominator <= 500):
            continue
        box = _bbox(span)
        if box is None:
            continue
        token = {
            "denominator": denominator,
            "bbox": box,
            "text": text,
            "span": span,
            "kind": "candidate",
        }
        if _in_titleblock(box, page_width, page_height, frame):
            token["kind"] = "title_block"
            excluded.append(
                ScaleDeclaration(
                    denominator=denominator,
                    bbox=box,
                    text=text,
                    kind="title_block",
                    evidence={
                        "reason": "token lies in the title-block strips and is not a view declaration"
                    },
                )
            )
        tokens.append(token)
    return tokens, excluded


def _near_scale_bar_labels(
    token: Mapping[str, Any],
    spans: Sequence[Any],
    frame: PageCoordinateFrame | None = None,
) -> bool:
    token_box = token["bbox"]
    if frame is not None:
        token_box = frame.to_display_box(token_box)
    cx, cy = _center(token_box)
    labels = 0
    for span in spans:
        text = str(_value(span, "text", "") or "").strip()
        match = re.fullmatch(r"(0|[1-9]\d{0,4})(\s*mm)?", text, re.IGNORECASE)
        if not match:
            continue
        if not (3.0 <= _span_size(span) <= 9.5):
            continue
        box = _bbox(span)
        if box is None:
            continue
        if frame is not None:
            box = frame.to_display_box(box)
        bx, by = _center(box)
        if abs(bx - cx) <= 320.0 and abs(by - cy) <= 22.0:
            labels += 1
            if labels >= 2:
                return True
    return False


def _mark_scale_bars(
    tokens: list[dict[str, Any]],
    spans: Sequence[Any],
    page_height: float,
    frame: PageCoordinateFrame | None = None,
) -> None:
    """Mark scale-bar legends without assuming a border.

    A scale bar is a tight stack/row of two or more *different* printed scale
    tokens beside numeric bar labels (``0 500 1000 ...``), or a single bottom
    scale token immediately beside at least two bar labels. It is a legend, not
    a view declaration. Three or more tightly stacked different scales are
    also enough evidence even if the labels were not extracted as text.
    """
    active = [token for token in tokens if token["kind"] == "candidate"]
    for token in active:
        if token["kind"] != "candidate":
            continue
        cx, cy = _center(token["bbox"])
        vertical = [
            other
            for other in active
            if other["kind"] == "candidate"
            and abs(_center(other["bbox"])[0] - cx) <= 18.0
            and abs(_center(other["bbox"])[1] - cy) <= 90.0
        ]
        horizontal = [
            other
            for other in active
            if other["kind"] == "candidate"
            and abs(_center(other["bbox"])[1] - cy) <= 18.0
            and abs(_center(other["bbox"])[0] - cx) <= 120.0
        ]
        for group in (vertical, horizontal):
            denominators = {int(item["denominator"]) for item in group}
            if len(denominators) < 2:
                continue
            # Three different scales stacked at one anchor is a legend,
            # irrespective of which nearby heading text was picked up.
            if len(group) >= 3:
                for item in group:
                    item["kind"] = "scale_bar"
                break
            heading, _heading_bbox = _heading_for(token, spans, frame)
            if heading and _VIEW_KEYWORD_RE.search(heading):
                continue
            if _near_scale_bar_labels(token, spans, frame):
                for item in group:
                    item["kind"] = "scale_bar"
                break
        if token["kind"] != "candidate":
            continue
        # A single bottom-row scale token beside at least two bar labels is a
        # legend, unless it has its own printed view heading.
        heading, _heading_bbox = _heading_for(token, spans, frame)
        if heading and _VIEW_KEYWORD_RE.search(heading):
            continue
        bottom_box = (
            frame.to_display_box(token["bbox"]) if frame is not None else token["bbox"]
        )
        bottom_height = frame.display_height if frame is not None else page_height
        if (
            bottom_box[1] > bottom_height * 0.90
            and _near_scale_bar_labels(token, spans, frame)
        ):
            token["kind"] = "scale_bar"


def _heading_for(
    token: Mapping[str, Any],
    spans: Sequence[Any],
    frame: PageCoordinateFrame | None = None,
) -> tuple[str | None, tuple[float, float, float, float] | None]:
    def _display_box(item: Any) -> tuple[float, float, float, float] | None:
        if isinstance(item, (list, tuple)) and len(item) == 4:
            try:
                raw = tuple(float(v) for v in item)
            except (TypeError, ValueError):
                return None
        else:
            raw = _bbox(item)
        if raw is None:
            return None
        return frame.to_display_box(raw) if frame is not None else raw

    box = _display_box(token["bbox"])
    if box is None:
        return (None, None)
    cx, cy = _center(box)
    token_size = max(1.0, _span_size(token["span"]))
    same_line: list[tuple[float, Any]] = []
    above: list[tuple[float, float, Any]] = []
    for span in spans:
        if span is token["span"]:
            continue
        other = _display_box(span)
        if other is None:
            continue
        text = " ".join(str(_value(span, "text", "") or "").split())
        if not text or is_scale_notation(text):
            continue
        ox, oy = _center(other)
        # Same printed line, immediately to the left of the scale token.
        if (
            abs(oy - cy) <= max(6.0, 0.5 * token_size)
            and other[2] <= box[0] + 4.0
            and 0.0 <= box[0] - other[2] <= 110.0
        ):
            same_line.append((box[0] - other[2], span))
        # A title above the scale token. A tall heading can overlap the token's
        # top by a few points, so a small negative gap is still an above-title.
        gap = box[1] - other[3]
        if (
            -12.0 <= gap <= 55.0
            and other[2] >= box[0] - 90.0
            and other[0] <= box[2] + 90.0
            and 3.5 <= _span_size(span) <= 22.0
        ):
            above.append((max(0.0, gap), abs(ox - cx), span))

    same_line.sort(key=lambda item: item[0])
    above.sort(
        key=lambda item: (
            0 if _VIEW_KEYWORD_RE.search(
                " ".join(str(_value(item[2], "text", "") or "").split())
            ) else 1,
            item[0],
            item[1],
        )
    )
    phrase_spans: list[Any] = []
    words: list[str] = []
    if above:
        chosen = above[0][2]
        chosen_box = _display_box(chosen)
        # Join a same-line marker number ("4", "3", "A") with its keyword.
        # The sibling must be a short label token printed immediately beside the
        # keyword. A distant numeric dimension label (for example "550" before
        # "Undirstaða U5") is a separate printed annotation and must not become
        # part of the view heading.
        def _is_short_marker_label(span: Any) -> bool:
            text = " ".join(str(_value(span, "text", "") or "").split())
            return bool(
                text
                and len(text) <= 8
                and not any(ch.isspace() for ch in text)
                and all(ch.isalnum() or ch in "._-" for ch in text)
            )

        siblings = []
        for _gap, _dx, span in above:
            sibling_box = _display_box(span)
            if sibling_box is None or chosen_box is None:
                continue
            # GENERALIZATION-4E: a short marker label may sit immediately on
            # either side of the view-kind word. On a rotated sheet the label
            # that precedes the heading in reading order appears to the right
            # of the keyword in the display frame, so a left-only rule silently
            # dropped printed view labels such as ``E``, ``F``, ``G`` and the
            # detail bubble labels ``F.1``/``F.2``/``F.3``. The bound is the
            # same 32 pt adjacency window and the same short-label grammar.
            left_side = (
                sibling_box[2] <= chosen_box[0] + 2.0
                and 0.0 <= chosen_box[0] - sibling_box[2] <= 32.0
            )
            right_side = (
                sibling_box[0] >= chosen_box[2] - 2.0
                and 0.0 <= sibling_box[0] - chosen_box[2] <= 32.0
            )
            if (
                abs(sibling_box[1] - chosen_box[1]) <= 4.0
                and (left_side or right_side)
                and _is_short_marker_label(span)
            ):
                siblings.append(span)
        group = [chosen, *siblings]
        group.sort(key=lambda span: (_display_box(span) or (0.0, 0.0, 0.0, 0.0))[0])
        phrase_spans = group
        words = [
            " ".join(str(_value(span, "text", "") or "").split())
            for span in group
        ]
    if not words and same_line:
        chosen = [span for _distance, span in same_line[:3]]
        chosen.sort(key=lambda span: (_display_box(span) or (0.0, 0.0, 0.0, 0.0))[0])
        phrase_spans = chosen
        words = [
            " ".join(str(_value(span, "text", "") or "").split())
            for span in chosen
        ]
    if not words:
        return (None, None)
    phrase = " ".join(word for word in words if word)
    # Persist the union in the stored frame, never the display frame.
    return (phrase or None, _union(_bbox(span) for span in phrase_spans))


def _scope_kind(heading: str | None) -> str:
    if not heading:
        return "general"
    if _DETAIL_KEYWORD_RE.search(heading):
        return "detail"
    if _PLAN_KEYWORD_RE.search(heading):
        return "plan"
    return "general"


def _references(heading: str | None) -> tuple[str, ...]:
    if not heading:
        return ()
    found: list[str] = []
    for pattern in _REFERENCE_PATTERNS:
        for match in pattern.finditer(heading):
            if pattern is _REFERENCE_PATTERNS[0]:
                keyword, marker = match.group(1), match.group(2)
            else:
                marker, keyword = match.group(1), match.group(2)
            value = f"{keyword.upper()} {marker.upper()}"
            if value not in found:
                found.append(value)
    return tuple(found)


def _closed_view_frames(
    index: SpatialIndex, page_width: float, page_height: float
) -> list[tuple[tuple[float, float, float, float], str]]:
    frames: list[tuple[tuple[float, float, float, float], str]] = []
    try:
        rectangles = index.closed_rectangles(
            min_size_pt=180.0, max_size_pt=5000.0, limit=200
        )
    except (AttributeError, TypeError):
        return frames
    page_area = max(1.0, page_width * page_height)
    for rectangle in rectangles:
        area = max(1.0, rectangle.width * rectangle.height)
        if area > page_area * 0.62:
            continue
        if rectangle.width > page_width * 0.92 or rectangle.height > page_height * 0.92:
            continue
        frames.append((rectangle.bbox, rectangle.style))
    return frames


def _group_declarations(
    declarations: Sequence[ScaleDeclaration],
    spans: Sequence[Any],
    page_width: float,
    page_height: float,
    frame: PageCoordinateFrame | None = None,
) -> list[list[ScaleDeclaration]]:
    def _display_box(
        box: Sequence[float] | None,
    ) -> tuple[float, float, float, float] | None:
        if box is None:
            return None
        raw = tuple(float(v) for v in box)
        return frame.to_display_box(raw) if frame is not None else raw

    groups: list[list[ScaleDeclaration]] = []
    for declaration in declarations:
        placed = False
        for group in groups:
            other = group[0]
            declaration_heading = _display_box(declaration.heading_bbox)
            other_heading = _display_box(other.heading_bbox)
            same_heading = (
                declaration.heading is not None
                and other.heading is not None
                and declaration.heading.casefold() == other.heading.casefold()
                and declaration_heading is not None
                and other_heading is not None
                and abs(declaration_heading[1] - other_heading[1]) <= 14.0
                and abs(
                    _center(declaration_heading)[0]
                    - _center(other_heading)[0]
                )
                <= 80.0
            )
            declaration_box = _display_box(declaration.bbox)
            other_box = _display_box(other.bbox)
            close = (
                declaration_box is not None
                and other_box is not None
                and _bbox_distance(declaration_box, other_box) <= 60.0
                and declaration.heading is None
                and other.heading is None
            )
            if same_heading or close:
                group.append(declaration)
                placed = True
                break
        if not placed:
            groups.append([declaration])
    groups.sort(
        key=lambda group: (
            min(
                (
                    _display_box(item.heading_bbox)
                    or _display_box(item.bbox)
                    or (0.0, 0.0, 0.0, 0.0)
                )[1]
                for item in group
            ),
            min(
                (
                    _display_box(item.bbox) or (0.0, 0.0, 0.0, 0.0)
                )[0]
                for item in group
            ),
        )
    )
    return groups


def _declaration_from_token(
    token: Mapping[str, Any], heading: str | None, heading_bbox: tuple[float, float, float, float] | None
) -> ScaleDeclaration:
    return ScaleDeclaration(
        denominator=int(token["denominator"]),
        bbox=tuple(float(v) for v in token["bbox"]),
        text=str(token["text"]),
        kind="view_declaration",
        heading=heading,
        heading_bbox=heading_bbox,
        scope_kind=_scope_kind(heading),
        references=_references(heading),
        evidence={
            "heading_source": "nearest printed heading" if heading else "none",
            "token_bbox": [round(v, 3) for v in token["bbox"]],
        },
    )


def _segmented_detection(
    *,
    page_uid: str,
    groups: Sequence[Sequence[ScaleDeclaration]],
    segmentation: Any,
    declarations: Sequence[ScaleDeclaration],
    excluded: Sequence[ScaleDeclaration],
    unit_authority: UnitAuthority,
    page_width: float,
    page_height: float,
    geometry: Sequence[Any],
) -> DrawingViewDetection:
    """Build persisted views from a supported same-scale segmentation.

    A real closed drawing frame remains the strongest region evidence.  When a
    segmented heading is contained in a closed frame, that frame is reused and
    the view keeps ``region_basis=closed_frame`` so the established cross-view
    comparison path remains authoritative.  Only headings without a closed
    frame use the native geometry cluster region.
    """

    frames = _closed_view_frames(SpatialIndex(geometry), page_width, page_height)
    views: list[DrawingView] = []
    for view_index, cluster in enumerate(segmentation.views):
        group = list(groups[cluster.declaration_indices[0]])
        heading = cluster.heading
        denominators = tuple(cluster.denominators)
        region = cluster.region
        region_basis = "geometry_cluster"
        containing = [
            frame
            for frame in frames
            if frame[0][0] - 1.0 <= cluster.anchor_bbox[0]
            and frame[0][1] - 1.0 <= cluster.anchor_bbox[1]
            and frame[0][2] + 1.0 >= cluster.anchor_bbox[2]
            and frame[0][3] + 1.0 >= cluster.anchor_bbox[3]
        ]
        if containing:
            containing.sort(
                key=lambda item: (item[0][2] - item[0][0]) * (item[0][3] - item[0][1])
            )
            region = containing[0][0]
            region_basis = "closed_frame"
        views.append(
            DrawingView(
                view_key=_stable_key(
                    "drawing-view",
                    page_uid,
                    view_index,
                    region_basis,
                    cluster.cluster_id,
                    region,
                    denominators,
                ),
                page_uid=page_uid,
                index=view_index,
                heading=heading,
                heading_bbox=cluster.heading_bbox,
                anchor_bbox=cluster.anchor_bbox,
                region=region,
                region_basis=region_basis,
                scope="view",
                scope_kind=_scope_kind(heading),
                scale_declarations=tuple(group),
                applicable_scales=denominators,
                scale_status="explicit",
                confidence="supported",
                references=tuple(
                    reference for item in group for reference in item.references
                ),
                evidence={
                    "declaration_count": len(group),
                    "distinct_denominators": list(denominators),
                    "segmentation_version": VIEW_SEGMENTATION_VERSION,
                    "segmentation_status": segmentation.status,
                    "segmentation_reason": segmentation.reason,
                    "segmentation_parameters": dict(segmentation.parameters),
                    "cluster_id": cluster.cluster_id,
                    "cluster_segment_count": cluster.segment_count,
                    "cluster_major_segment_count": cluster.major_segment_count,
                    "cluster_evidence": dict(cluster.evidence),
                    "region_basis": region_basis,
                    "reason": (
                        "the page prints several spatially distinct view headings "
                        "at one shared scale; each heading is matched to its own "
                        "native vector geometry cluster. The printed scale remains "
                        "view-local, not an invention of the geometry layer."
                    ),
                },
            )
        )
    return DrawingViewDetection(
        page_uid=page_uid,
        views=_with_excluded(views, excluded),
        declarations=tuple(declarations),
        unit_authority=unit_authority,
        page_width=page_width,
        page_height=page_height,
        excluded_declarations=tuple(excluded),
    )


def detect_drawing_views(
    *,
    page_uid: str,
    spans: Sequence[Any],
    geometry: Iterable[Any],
    page_width: float,
    page_height: float,
    fallback_scale: str | None = None,
    rotation: int = 0,
) -> DrawingViewDetection:
    normalized = list(spans)
    geometry = list(geometry)
    frame = try_page_frame(page_width, page_height, rotation)
    if frame is None:
        return DrawingViewDetection(
            page_uid=page_uid,
            views=(),
            declarations=(),
            unit_authority=UnitAuthority(None, "unresolved"),
            page_width=page_width,
            page_height=page_height,
        )
    tokens, excluded = _scale_tokens(normalized, page_width, page_height, frame)
    _mark_scale_bars(tokens, normalized, page_height, frame)

    for token in tokens:
        if token["kind"] == "scale_bar":
            heading, heading_bbox = _heading_for(token, normalized, frame)
            excluded.append(
                ScaleDeclaration(
                    denominator=int(token["denominator"]),
                    bbox=tuple(float(v) for v in token["bbox"]),
                    text=str(token["text"]),
                    kind="scale_bar",
                    heading=heading,
                    heading_bbox=heading_bbox,
                    evidence={
                        "reason": "tight multi-scale legend/scale bar; not a view declaration"
                    },
                )
            )

    declarations: list[ScaleDeclaration] = []
    for token in tokens:
        if token["kind"] != "candidate":
            continue
        heading, heading_bbox = _heading_for(token, normalized, frame)
        declarations.append(_declaration_from_token(token, heading, heading_bbox))

    fallback_declaration: ScaleDeclaration | None = None
    if fallback_scale:
        denominator = parse_scale_denominator(fallback_scale.strip())
        if denominator is not None and 5 <= denominator <= 500:
            fallback_declaration = ScaleDeclaration(
                denominator=denominator,
                bbox=(page_width / 2.0, page_height / 2.0, page_width / 2.0, page_height / 2.0),
                text=fallback_scale.strip(),
                kind="identity_fallback",
                heading="drawing identity scale",
                evidence={
                    "reason": "standalone drawing-identity scale; used only when the page has no view declaration"
                },
            )

    unit_authority = detect_unit_authority(normalized)

    if not declarations:
        if fallback_declaration is not None:
            view = DrawingView(
                view_key=_stable_key("drawing-view", page_uid, 0, fallback_declaration.bbox),
                page_uid=page_uid,
                index=0,
                heading=fallback_declaration.heading,
                heading_bbox=None,
                anchor_bbox=fallback_declaration.bbox,
                region=(0.0, 0.0, float(page_width), float(page_height)),
                region_basis="identity_scale_page_scope",
                scope="page",
                scope_kind="general",
                scale_declarations=(fallback_declaration,),
                applicable_scales=(fallback_declaration.denominator,),
                scale_status="explicit",
                confidence="supported",
                references=(),
                evidence={
                    "declaration_count": 1,
                    "reason": "no page token; the drawing identity supplies the only standalone scale",
                },
            )
            return DrawingViewDetection(
                page_uid=page_uid,
                views=_with_excluded((view,), excluded),
                declarations=(fallback_declaration,),
                unit_authority=unit_authority,
                page_width=page_width,
                page_height=page_height,
                excluded_declarations=tuple(excluded),
            )
        view = DrawingView(
            view_key=_stable_key("drawing-view", page_uid, 0, "unresolved"),
            page_uid=page_uid,
            index=0,
            heading=None,
            heading_bbox=None,
            anchor_bbox=(0.0, 0.0, float(page_width), float(page_height)),
            region=(0.0, 0.0, float(page_width), float(page_height)),
            region_basis="page_scope_no_declaration",
            scope="page",
            scope_kind="general",
            scale_declarations=(),
            applicable_scales=(),
            scale_status="unresolved",
            confidence="unresolved",
            references=(),
            evidence={
                "declaration_count": 0,
                "reason": "no standalone scale declaration on this page",
            },
        )
        return DrawingViewDetection(
            page_uid=page_uid,
            views=_with_excluded((view,), excluded),
            declarations=(),
            unit_authority=unit_authority,
            page_width=page_width,
            page_height=page_height,
            excluded_declarations=tuple(excluded),
        )

    distinct = {declaration.denominator for declaration in declarations}
    groups = _group_declarations(
        declarations, normalized, page_width, page_height, frame
    )
    titled_groups = [
        group
        for group in groups
        if any(str(item.heading or "").strip() for item in group)
    ]
    segmentation_evidence: dict[str, Any] | None = None
    if (
        len(declarations) > 1
        and len(distinct) == 1
        and len(titled_groups) >= 2
    ):
        segmentation = segment_view_regions(
            page_uid=page_uid,
            geometry=geometry,
            groups=groups,
            frame=frame,
            page_width=page_width,
            page_height=page_height,
        )
        if segmentation.status == SEGMENTATION_SUPPORTED:
            return _segmented_detection(
                page_uid=page_uid,
                groups=groups,
                segmentation=segmentation,
                declarations=declarations,
                excluded=excluded,
                unit_authority=unit_authority,
                page_width=page_width,
                page_height=page_height,
                geometry=geometry,
            )
        segmentation_evidence = {
            "segmentation_version": VIEW_SEGMENTATION_VERSION,
            "segmentation_status": segmentation.status,
            "segmentation_reason": segmentation.reason,
            "segmentation_rejected_components": segmentation.rejected_components,
            "segmentation_parameters": dict(segmentation.parameters),
        }

    if len(declarations) == 1 or (
        len(distinct) == 1
        and len({(item.heading or "").casefold() for item in declarations}) <= 1
    ):
        denominator = next(iter(distinct))
        heading = next((item.heading for item in declarations if item.heading), None)
        anchor = _union(item.bbox for item in declarations) or (
            0.0,
            0.0,
            float(page_width),
            float(page_height),
        )
        view = DrawingView(
            view_key=_stable_key("drawing-view", page_uid, 0, "page", denominator, anchor),
            page_uid=page_uid,
            index=0,
            heading=heading,
            heading_bbox=_union(
                item.heading_bbox for item in declarations if item.heading_bbox
            ),
            anchor_bbox=anchor,
            region=(0.0, 0.0, float(page_width), float(page_height)),
            region_basis="page_scope_single_declaration",
            scope="page",
            scope_kind=_scope_kind(heading),
            scale_declarations=tuple(declarations),
            applicable_scales=(denominator,),
            scale_status="explicit",
            confidence="supported",
            references=_references(heading),
            evidence={
                "declaration_count": len(declarations),
                "distinct_denominators": sorted(distinct),
                "reason": (
                    "all standalone declarations on the page agree on one scale; "
                    "the declaration applies to the page"
                ),
                **dict(segmentation_evidence or {}),
            },
        )
        return DrawingViewDetection(
            page_uid=page_uid,
            views=_with_excluded((view,), excluded),
            declarations=tuple(declarations),
            unit_authority=unit_authority,
            page_width=page_width,
            page_height=page_height,
            excluded_declarations=tuple(excluded),
        )

    index = SpatialIndex(geometry)
    frames = _closed_view_frames(index, page_width, page_height)

    views: list[DrawingView] = []
    for view_index, group in enumerate(groups):
        heading = next((item.heading for item in group if item.heading), None)
        heading_bbox = _union(
            item.heading_bbox for item in group if item.heading_bbox
        )
        anchor = _union(
            [item.bbox for item in group]
            + ([heading_bbox] if heading_bbox is not None else [])
        )
        assert anchor is not None
        denominators = sorted({item.denominator for item in group})
        region: tuple[float, float, float, float] | None = None
        region_basis = "declaration_anchor"
        containing = [
            (box, style)
            for box, style in frames
            if box[0] - 1.0 <= anchor[0]
            and box[1] - 1.0 <= anchor[1]
            and box[2] + 1.0 >= anchor[2]
            and box[3] + 1.0 >= anchor[3]
        ]
        if containing:
            containing.sort(key=lambda item: (item[0][2] - item[0][0]) * (item[0][3] - item[0][1]))
            region = containing[0][0]
            region_basis = "closed_frame"
        else:
            # No drawing border was found. The stored region is the grounded
            # declaration anchor (heading + printed scale), explicitly labelled
            # so it is never mistaken for an invented view boundary.
            region = anchor
            region_basis = "declaration_anchor"
        scale_status = "explicit" if len(denominators) == 1 else "ambiguous"
        views.append(
            DrawingView(
                view_key=_stable_key("drawing-view", page_uid, view_index, anchor, denominators),
                page_uid=page_uid,
                index=view_index,
                heading=heading,
                heading_bbox=heading_bbox,
                anchor_bbox=anchor,
                region=region,
                region_basis=region_basis,
                scope="view",
                scope_kind=_scope_kind(heading),
                scale_declarations=tuple(group),
                applicable_scales=tuple(denominators) if scale_status == "explicit" else (),
                scale_status=scale_status,
                confidence=(
                    "supported"
                    if scale_status == "explicit" and heading is not None
                    else "ambiguous"
                ),
                references=tuple(
                    reference
                    for item in group
                    for reference in item.references
                ),
                evidence={
                    "declaration_count": len(group),
                    "distinct_denominators": denominators,
                    "region_basis": region_basis,
                    "reason": (
                        "multiple distinct scale declarations exist on this page; "
                        "this view is bounded only by a real closed frame or by its "
                        "printed declaration anchor, never by an invented border"
                    ),
                },
            )
        )
    return DrawingViewDetection(
        page_uid=page_uid,
        views=_with_excluded(views, excluded),
        declarations=tuple(declarations),
        unit_authority=unit_authority,
        page_width=page_width,
        page_height=page_height,
        excluded_declarations=tuple(excluded),
    )


def _other_page_declarations(
    detection: DrawingViewDetection,
    selected: DrawingView | None,
    box: Sequence[float],
) -> tuple[dict[str, Any], ...]:
    """Preserve nearby *other* printed declarations as audit evidence.

    This does not change the assignment and does not make another scale
    authoritative. It records that the sheet contains competing declarations so
    a refusal can state what was and was not substituted.
    """

    others: list[dict[str, Any]] = []
    for view in detection.views:
        if selected is not None and view.view_key == selected.view_key:
            continue
        if not view.scale_declarations:
            continue
        distance = _bbox_distance(box, view.anchor_bbox)
        for declaration in view.scale_declarations:
            if declaration.kind != "view_declaration":
                continue
            others.append(
                {
                    "view_key": view.view_key,
                    "heading": view.heading,
                    "scope_kind": view.scope_kind,
                    "denominator": int(declaration.denominator),
                    "anchor_bbox": [round(v, 3) for v in view.anchor_bbox],
                    "distance_pt": round(distance, 3),
                    "region_basis": view.region_basis,
                }
            )
    others.sort(key=lambda item: (item["distance_pt"], item["denominator"], item["view_key"]))
    return tuple(others[:6])


#: A dimension label touching a segmented view region is still that view's
#: annotation; a gap larger than this is not resolved by proximity alone.
SEGMENTED_REGION_PROXIMITY_PT = 30.0
#: If the nearest and second-nearest segmented regions are within this distance
#: of one another the label is between views and is not assigned to either.
SEGMENTED_REGION_SEPARATION_PT = 60.0


def _region_area(region: Sequence[float]) -> float:
    return max(0.0, float(region[2]) - float(region[0])) * max(
        0.0, float(region[3]) - float(region[1])
    )


def _assign_segmented(
    detection: DrawingViewDetection,
    views: Sequence[DrawingView],
    box: Sequence[float],
) -> ViewAssignment:
    """Assign an annotation inside a source-backed segmented view region.

    Unlike the legacy declaration-anchor path, a label that lies in the gutter
    between two independently segmented views is *not* awarded to the nearest
    heading.  It stays unresolved; that is the truthful result when the
    dimension's own termination geometry is not used as evidence.
    """

    cx, cy = _center(box)
    containing: list[DrawingView] = []
    for view in views:
        region = view.region
        if region is None:
            continue
        if (
            float(region[0]) - 0.5 <= cx <= float(region[2]) + 0.5
            and float(region[1]) - 0.5 <= cy <= float(region[3]) + 0.5
        ):
            containing.append(view)
    if containing:
        containing.sort(key=lambda view: (_region_area(view.region or ()), view.view_key))
        selected = containing[0]
        if len(containing) > 1:
            first_area = _region_area(containing[0].region or ())
            second_area = _region_area(containing[1].region or ())
            if second_area <= 0 or first_area > second_area * 0.75:
                return ViewAssignment(
                    view_key=None,
                    assignment="ambiguous_view_region",
                    status="ambiguous",
                    applicable_scales=(),
                    scale_authority="ambiguous",
                    alternatives=tuple(
                        {
                            "view_key": view.view_key,
                            "heading": view.heading,
                            "region": [round(v, 3) for v in (view.region or ())],
                            "reason": "the annotation lies in overlapping segmented view regions",
                        }
                        for view in containing
                    ),
                    evidence={
                        "segmentation_version": VIEW_SEGMENTATION_VERSION,
                        "reason": "overlapping view regions do not provide one authoritative view",
                    },
                )
        if selected.scale_status == "explicit" and selected.applicable_scales:
            return ViewAssignment(
                view_key=selected.view_key,
                assignment="geometry_cluster_containment",
                status="explicit",
                applicable_scales=selected.applicable_scales,
                scale_authority="view_declaration",
                nearest_distance_pt=0.0,
                evidence={
                    "view_heading": selected.heading,
                    "scope_kind": selected.scope_kind,
                    "region_basis": selected.region_basis,
                    "view_membership": "native_geometry_cluster_containment",
                    "segmentation_version": VIEW_SEGMENTATION_VERSION,
                    "other_page_declarations": _other_page_declarations(
                        detection, selected, box
                    ),
                },
            )
        return ViewAssignment(
            view_key=selected.view_key,
            assignment="geometry_cluster_containment",
            status="ambiguous",
            applicable_scales=(),
            scale_authority="ambiguous",
            nearest_distance_pt=0.0,
            evidence={
                "view_heading": selected.heading,
                "segmentation_version": VIEW_SEGMENTATION_VERSION,
                "reason": "the containing view has conflicting scale declarations",
            },
        )

    ranked = sorted(
        ((_bbox_distance(box, view.region), view) for view in views if view.region),
        key=lambda item: (item[0], item[1].view_key),
    )
    if not ranked:
        return ViewAssignment(
            view_key=None,
            assignment="unknown",
            status="unknown",
            applicable_scales=(),
            scale_authority="unresolved",
            evidence={
                "segmentation_version": VIEW_SEGMENTATION_VERSION,
                "reason": "no segmented view region is available",
            },
        )
    best_distance, best = ranked[0]
    second_distance = ranked[1][0] if len(ranked) > 1 else math.inf
    if (
        best_distance <= SEGMENTED_REGION_PROXIMITY_PT
        and (
            second_distance == math.inf
            or second_distance - best_distance >= SEGMENTED_REGION_SEPARATION_PT
        )
    ):
        if best.scale_status == "explicit" and best.applicable_scales:
            return ViewAssignment(
                view_key=best.view_key,
                assignment="geometry_cluster_proximity",
                status="explicit",
                applicable_scales=best.applicable_scales,
                scale_authority="view_declaration",
                nearest_distance_pt=best_distance,
                alternatives=tuple(
                    {
                        "view_key": view.view_key,
                        "heading": view.heading,
                        "distance_pt": round(distance, 3),
                        "region": [round(v, 3) for v in (view.region or ())],
                    }
                    for distance, view in ranked[1:4]
                ),
                evidence={
                    "view_heading": best.heading,
                    "scope_kind": best.scope_kind,
                    "region_basis": best.region_basis,
                    "view_membership": "native_geometry_cluster_proximity",
                    "segmentation_version": VIEW_SEGMENTATION_VERSION,
                    "other_page_declarations": _other_page_declarations(
                        detection, best, box
                    ),
                },
            )
    if best_distance <= SEGMENTED_REGION_PROXIMITY_PT:
        return ViewAssignment(
            view_key=None,
            assignment="ambiguous_view_boundary",
            status="ambiguous",
            applicable_scales=(),
            scale_authority="ambiguous",
            nearest_distance_pt=best_distance,
            alternatives=tuple(
                {
                    "view_key": view.view_key,
                    "heading": view.heading,
                    "distance_pt": round(distance, 3),
                    "region": [round(v, 3) for v in (view.region or ())],
                    "reason": "the annotation is between adjacent segmented views",
                }
                for distance, view in ranked[:4]
            ),
            evidence={
                "segmentation_version": VIEW_SEGMENTATION_VERSION,
                "reason": (
                    "the annotation lies between independently segmented views and "
                    "is not awarded to the nearest one"
                ),
            },
        )
    return ViewAssignment(
        view_key=None,
        assignment="unknown",
        status="unknown",
        applicable_scales=(),
        scale_authority="unresolved",
        nearest_distance_pt=best_distance,
        evidence={
            "segmentation_version": VIEW_SEGMENTATION_VERSION,
            "reason": (
                "the annotation is outside every segmented view region; a page "
                "scale is not substituted for an unresolved view"
            ),
        },
    )


def _assign(detection: DrawingViewDetection, box: Sequence[float]) -> ViewAssignment:
    page_scope = (
        detection.views[0]
        if len(detection.views) == 1 and detection.views[0].scope == "page"
        else None
    )
    if page_scope is not None:
        if page_scope.scale_status == "explicit" and page_scope.applicable_scales:
            return ViewAssignment(
                view_key=page_scope.view_key,
                assignment="page_scope",
                status="explicit",
                applicable_scales=page_scope.applicable_scales,
                scale_authority=(
                    "drawing_identity"
                    if page_scope.region_basis == "identity_scale_page_scope"
                    else "page_declaration"
                ),
                evidence={"view_heading": page_scope.heading},
            )
        return ViewAssignment(
            view_key=page_scope.view_key,
            assignment="unknown",
            status="unresolved",
            applicable_scales=(),
            scale_authority="unresolved",
            evidence={"view_heading": page_scope.heading},
        )

    region_views = [
        view
        for view in detection.views
        if view.region is not None
        and view.region_basis in {"geometry_cluster", "closed_frame"}
    ]
    if (
        len(region_views) >= 2
        and any(
            view.region_basis == "geometry_cluster" for view in region_views
        )
    ):
        return _assign_segmented(detection, region_views, box)

    cx, cy = _center(box)
    framed: list[DrawingView] = []
    for view in detection.views:
        if view.region is None or view.region_basis != "closed_frame":
            continue
        region = view.region
        if (
            region[0] - 0.5 <= cx <= region[2] + 0.5
            and region[1] - 0.5 <= cy <= region[3] + 0.5
        ):
            framed.append(view)
    if framed:
        framed.sort(
            key=lambda view: (view.region[2] - view.region[0])
            * (view.region[3] - view.region[1])
        )
        selected = framed[0]
        if len(framed) > 1:
            first_area = (
                (framed[0].region[2] - framed[0].region[0])
                * (framed[0].region[3] - framed[0].region[1])
            )
            second_area = (
                (framed[1].region[2] - framed[1].region[0])
                * (framed[1].region[3] - framed[1].region[1])
            )
            if abs(first_area - second_area) <= 1.0:
                return ViewAssignment(
                    view_key=None,
                    assignment="ambiguous_frame",
                    status="ambiguous",
                    applicable_scales=(),
                    scale_authority="ambiguous",
                    alternatives=tuple(
                        {
                            "view_key": view.view_key,
                            "denominator": (
                                view.applicable_scales[0]
                                if view.applicable_scales
                                else None
                            ),
                            "anchor_bbox": [round(v, 3) for v in view.anchor_bbox],
                            "reason": "co-equal closed frames contain the annotation",
                        }
                        for view in framed
                    ),
                    evidence={
                        "containing_frames": len(framed),
                        "other_page_declarations": _other_page_declarations(
                            detection, None, box
                        ),
                    },
                )
        if selected.scale_status == "explicit" and selected.applicable_scales:
            return ViewAssignment(
                view_key=selected.view_key,
                assignment="frame_containment",
                status="explicit",
                applicable_scales=selected.applicable_scales,
                scale_authority="view_declaration",
                nearest_distance_pt=0.0,
                evidence={
                    "view_heading": selected.heading,
                    "region_basis": selected.region_basis,
                    "view_membership": "closed_frame_containment",
                    "other_page_declarations": _other_page_declarations(
                        detection, selected, box
                    ),
                },
            )
        return ViewAssignment(
            view_key=selected.view_key,
            assignment="frame_containment",
            status="ambiguous",
            applicable_scales=(),
            scale_authority="ambiguous",
            nearest_distance_pt=0.0,
            alternatives=tuple(
                {
                    "view_key": selected.view_key,
                    "denominator": declaration.denominator,
                    "anchor_bbox": [round(v, 3) for v in selected.anchor_bbox],
                    "reason": "the containing view has conflicting scale declarations",
                }
                for declaration in selected.scale_declarations
            ),
            evidence={
                "view_heading": selected.heading,
                "other_page_declarations": _other_page_declarations(
                    detection, selected, box
                ),
            },
        )

    candidates: list[tuple[float, DrawingView]] = []
    for view in detection.views:
        # A conservative local evidence neighborhood, not a view boundary.
        # Detail/section labels are localized; plan/general declarations can be
        # far from a dimension chain on a large sheet. Conflicting declarations
        # still require the strict 2x/120 pt margin below.
        radius = 640.0 if view.scope_kind == "detail" else 900.0
        distance = _bbox_distance(box, view.anchor_bbox)
        if distance <= radius:
            candidates.append((distance, view))
    if not candidates:
        return ViewAssignment(
            view_key=None,
            assignment="unknown",
            status="unknown",
            applicable_scales=(),
            scale_authority="unresolved",
            evidence={
                "reason": (
                    "no view declaration is close enough to support a local "
                    "scale association; page-global scale is not substituted"
                )
            },
        )

    candidates.sort(key=lambda item: (item[0], item[1].view_key))
    by_denominator: dict[int, list[tuple[float, DrawingView]]] = {}
    for distance, view in candidates:
        for denominator in view.applicable_scales:
            by_denominator.setdefault(int(denominator), []).append((distance, view))
        if view.scale_status != "explicit":
            for declaration in view.scale_declarations:
                by_denominator.setdefault(int(declaration.denominator), []).append(
                    (distance, view)
                )
    if len(by_denominator) == 1:
        denominator = next(iter(by_denominator))
        distance, selected = min(
            by_denominator[denominator], key=lambda item: (item[0], item[1].view_key)
        )
        if selected.scale_status == "explicit" and selected.applicable_scales:
            return ViewAssignment(
                view_key=selected.view_key,
                assignment="local_declaration",
                status="explicit",
                applicable_scales=(denominator,),
                scale_authority="view_declaration",
                nearest_distance_pt=distance,
                alternatives=tuple(
                    {
                        "view_key": view.view_key,
                        "denominator": denominator,
                        "distance_pt": round(other_distance, 3),
                        "anchor_bbox": [round(v, 3) for v in view.anchor_bbox],
                        "reason": "another declaration with the same denominator",
                    }
                    for other_distance, view in candidates
                    if view.view_key != selected.view_key
                ),
                evidence={
                    "view_heading": selected.heading,
                    "scope_kind": selected.scope_kind,
                    "view_membership": "nearest_local_declaration",
                    "other_page_declarations": _other_page_declarations(
                        detection, selected, box
                    ),
                },
            )
        return ViewAssignment(
            view_key=selected.view_key,
            assignment="local_declaration",
            status="ambiguous",
            applicable_scales=(),
            scale_authority="ambiguous",
            nearest_distance_pt=distance,
            alternatives=tuple(
                {
                    "view_key": selected.view_key,
                    "denominator": declaration.denominator,
                    "anchor_bbox": [round(v, 3) for v in selected.anchor_bbox],
                    "reason": "the local view has conflicting declarations",
                }
                for declaration in selected.scale_declarations
            ),
            evidence={
                "view_heading": selected.heading,
                "other_page_declarations": _other_page_declarations(
                    detection, selected, box
                ),
            },
        )

    # Several local declarations are candidates. Distance alone is not
    # authority: the printed value and the measured span must agree with one of
    # these declarations. The caller passes every candidate denominator to the
    # line reconstruction and resolves the view only when exactly one agrees.
    per_denominator = {
        denominator: min(
            items, key=lambda item: (item[0], item[1].view_key)
        )
        for denominator, items in by_denominator.items()
    }
    ranked = sorted(
        (
            (distance, denominator, view)
            for denominator, (distance, view) in per_denominator.items()
        ),
        key=lambda item: (item[0], item[1]),
    )
    alternatives = tuple(
        {
            "view_key": view.view_key,
            "denominator": denominator,
            "distance_pt": round(distance, 3),
            "view_heading": view.heading,
            "anchor_bbox": [round(v, 3) for v in view.anchor_bbox],
        }
        for distance, denominator, view in ranked
    )
    return ViewAssignment(
        view_key=None,
        assignment="ambiguous_local",
        status="ambiguous",
        applicable_scales=(),
        scale_authority="ambiguous",
        nearest_distance_pt=candidates[0][0],
        alternatives=alternatives,
        candidate_scales=tuple(sorted(per_denominator)),
        candidate_views={
            denominator: view.view_key
            for denominator, (_distance, view) in per_denominator.items()
        },
        evidence={
            "reason": (
                "several scale declarations are local to this annotation; the "
                "view is resolved only if the printed value and measured span "
                "agree with exactly one of them. The alternatives are preserved."
            ),
            "other_page_declarations": _other_page_declarations(
                detection, None, box
            ),
        },
    )


def store_drawing_views(db: Any, run_id: str, page_uid: str, views: Sequence[DrawingView]) -> int:
    """Replace one page's view evidence atomically (idempotent)."""
    from .storage import utcnow

    now = utcnow()
    with db.transaction() as cur:
        cur.execute(
            "DELETE FROM drawing_views WHERE run_id = ? AND page_uid = ?",
            (run_id, page_uid),
        )
        for view in views:
            row = view.to_row(run_id)
            row["created_at"] = now
            columns = ", ".join(row)
            placeholders = ", ".join("?" for _ in row)
            cur.execute(
                f"INSERT INTO drawing_views ({columns}) VALUES ({placeholders})",
                tuple(row.values()),
            )
    return len(views)
