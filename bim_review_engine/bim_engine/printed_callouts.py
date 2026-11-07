"""GENERALIZATION-4E — explicit printed detail/section callout detection.

A detail bubble is a printed engineering reference: a short label such as
``F.3`` (often with the drawing number beneath it) is enclosed in a small native
vector balloon and points at the location that the detail describes. The same
label is printed again in the detail's own title band.

This module recognises only that evidence. It never uses a dimension value, a
layout similarity or the engine's own inferred view assignment as the
correspondence. A label without a real native balloon/pointer is refused.

The module is deliberately a *detector*, not a comparison store. Its output is
consumed by the existing drawing-view, reference and subject-binding layers.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Sequence

#: Behavioural version. Any change to admission, label matching or pointer
#: evidence requires a new version.
PRINTED_CALLOUT_VERSION = "1.0.0"

#: Method value persisted on a local callout reference. It lets reconciliation
#: re-verify the local view label instead of treating the short label as a
#: cross-sheet drawing number.
LOCAL_CALLOUT_METHOD = "local_callout_bubble"

CALL_OUT_ADMITTED = "admitted"
CALL_OUT_REFUSED = "refused"

_VALID_LABEL_RE = re.compile(r"^[A-Z]{1,3}[.\-]\d{1,3}$", re.IGNORECASE)
_DRAWING_NUMBER_RE = re.compile(
    r"^[A-Z]{1,3}\s*\d{1,3}\s*(?:[.\-]\s*\d{1,3}|\s+\d{2,4})$",
    re.IGNORECASE,
)
_SCALE_RE = re.compile(r"1\s*:\s*\d+(?:[.,]\d+)?", re.IGNORECASE)
_TOKEN_RE = re.compile(r"[\w]+(?:[.\-][\w]+)*", re.UNICODE)

_GENERIC_VIEW_WORDS = frozenset(
    {
        "SNI",
        "SNID",
        "SNIÐ",
        "SNI\ufffd",
        "SNIT",
        "SECTION",
        "SECTIONS",
        "DEILI",
        "DEIL",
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

#: A balloon label is small printed text, never a large title or a dimension.
_MIN_LABEL_SIZE_PT = 5.0
_MAX_LABEL_SIZE_PT = 20.0
#: Native balloon/pointer strokes are thin annotation ink.
_MAX_STROKE_WIDTH_PT = 1.2
_MIN_STROKE_LENGTH_PT = 7.0
_MAX_STROKE_LENGTH_PT = 90.0
#: An endpoint of a balloon/pointer stroke must be this close to the label bbox.
_LABEL_STROKE_GAP_PT = 25.0
#: A balloon must have at least this many connected short strokes.
_MIN_CONNECTED_STROKES = 2
#: The pointer tip is the farthest connected endpoint within this bound.
_MAX_POINTER_TIP_PT = 150.0
#: A label inside a printed view heading bbox is the target label, not a callout.
_HEADING_BBOX_TOLERANCE_PT = 2.0


def _value(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    try:
        return obj[name]
    except (KeyError, IndexError, TypeError):
        return getattr(obj, name, default)


def _box(value: Any) -> tuple[float, float, float, float] | None:
    if not value:
        return None
    try:
        box = tuple(float(v) for v in value)
    except (TypeError, ValueError):
        return None
    return box if len(box) == 4 else None


def _union(
    boxes: Iterable[Sequence[float] | None],
) -> tuple[float, float, float, float] | None:
    values = [tuple(float(v) for v in box) for box in boxes if box]
    if not values:
        return None
    return (
        min(box[0] for box in values),
        min(box[1] for box in values),
        max(box[2] for box in values),
        max(box[3] for box in values),
    )


def _point_box_gap(x: float, y: float, box: Sequence[float]) -> float:
    if float(box[0]) <= x <= float(box[2]):
        dx = 0.0
    else:
        dx = min(abs(x - float(box[0])), abs(x - float(box[2])))
    if float(box[1]) <= y <= float(box[3]):
        dy = 0.0
    else:
        dy = min(abs(y - float(box[1])), abs(y - float(box[3])))
    return math.hypot(dx, dy)


def _inside(point: tuple[float, float], box: Sequence[float], tolerance: float = 0.0) -> bool:
    return (
        float(box[0]) - tolerance <= point[0] <= float(box[2]) + tolerance
        and float(box[1]) - tolerance <= point[1] <= float(box[3]) + tolerance
    )


def _normalise_label(value: Any) -> str:
    return "".join(str(value or "").split()).upper()


def is_callout_label(value: Any) -> bool:
    """True for a short dotted/hyphenated detail label such as ``F.3``.

    Dotted labels are deliberately *not* element marks (``U1``); the existing
    element-mark grammar does not admit a dot, so a callout label cannot become
    a plan element subject by accident.
    """

    return bool(_VALID_LABEL_RE.fullmatch(_normalise_label(value)))


def view_printed_labels(heading: str | None) -> tuple[str, ...]:
    """Printed identifiers in a view heading, excluding scale and view words."""

    if not heading:
        return ()
    cleaned = _SCALE_RE.sub(" ", str(heading))
    labels: list[str] = []
    for token in _TOKEN_RE.findall(cleaned.upper()):
        compact = _normalise_label(token)
        if not compact or compact in _GENERIC_VIEW_WORDS:
            continue
        if compact.isdigit():
            continue
        if _DRAWING_NUMBER_RE.fullmatch(compact):
            continue
        if compact not in labels:
            labels.append(compact)
    return tuple(labels)


def _parent_label(label: str) -> str | None:
    parts = [part for part in re.split(r"[.\-]", label) if part]
    if len(parts) < 2:
        return None
    return parts[0]


@dataclass(frozen=True)
class PrintedCallout:
    page_uid: str
    label: str
    normalized_label: str
    drawing_number: str | None
    label_bbox: tuple[float, float, float, float]
    callout_bbox: tuple[float, float, float, float]
    pointer_tip: tuple[float, float] | None
    pointer_segments: tuple[dict[str, Any], ...]
    source_view_key: str | None
    source_view_heading: str | None
    source_view_basis: str
    target_view_key: str | None
    target_view_heading: str | None
    status: str
    reason: str | None
    evidence_origin: str = "native"
    confidence: float = 0.0
    evidence: Mapping[str, Any] = field(default_factory=dict)

    @property
    def admitted(self) -> bool:
        return self.status == CALL_OUT_ADMITTED

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": PRINTED_CALLOUT_VERSION,
            "page_uid": self.page_uid,
            "label": self.label,
            "normalized_label": self.normalized_label,
            "drawing_number": self.drawing_number,
            "label_bbox": list(self.label_bbox),
            "callout_bbox": list(self.callout_bbox),
            "pointer_tip": list(self.pointer_tip) if self.pointer_tip else None,
            "pointer_segments": [dict(item) for item in self.pointer_segments],
            "source_view_key": self.source_view_key,
            "source_view_heading": self.source_view_heading,
            "source_view_basis": self.source_view_basis,
            "target_view_key": self.target_view_key,
            "target_view_heading": self.target_view_heading,
            "status": self.status,
            "reason": self.reason,
            "evidence_origin": self.evidence_origin,
            "confidence": self.confidence,
            "evidence": dict(self.evidence),
        }


@dataclass(frozen=True)
class CalloutDetection:
    page_uid: str
    callouts: tuple[PrintedCallout, ...]
    refusals: tuple[dict[str, Any], ...]
    counts: Mapping[str, int]

    @property
    def admitted(self) -> tuple[PrintedCallout, ...]:
        return tuple(item for item in self.callouts if item.admitted)


@dataclass(frozen=True)
class _ViewInfo:
    view_key: str
    heading: str | None
    heading_bbox: tuple[float, float, float, float] | None
    region: tuple[float, float, float, float] | None
    region_basis: str
    labels: tuple[str, ...]


def _view_info(view: Any) -> _ViewInfo:
    heading = _value(view, "heading")
    return _ViewInfo(
        view_key=str(_value(view, "view_key") or ""),
        heading=str(heading) if heading else None,
        heading_bbox=_box(_value(view, "heading_bbox")),
        region=_box(_value(view, "region")),
        region_basis=str(_value(view, "region_basis") or ""),
        labels=view_printed_labels(str(heading) if heading else None),
    )


def _target_view(views: Sequence[_ViewInfo], label: str) -> tuple[_ViewInfo | None, tuple[_ViewInfo, ...]]:
    matches = tuple(view for view in views if label in view.labels)
    if len(matches) == 1:
        return matches[0], matches
    return None, matches


def _source_view(
    views: Sequence[_ViewInfo],
    *,
    target: _ViewInfo,
    label: str,
    center: tuple[float, float],
) -> tuple[_ViewInfo | None, str, tuple[_ViewInfo, ...]]:
    """Resolve the view that contains the printed callout.

    A real view region is authoritative. Otherwise a detail label's parent view
    label (``F`` for ``F.3``) is printed evidence, not a layout guess. A bare
    nearest-heading choice is never used.
    """

    containing = tuple(
        view
        for view in views
        if view.view_key != target.view_key
        and view.region is not None
        and view.region_basis in {"closed_frame", "geometry_cluster"}
        and _inside(center, view.region)
    )
    if len(containing) == 1:
        return containing[0], "callout_inside_view_region", containing
    if len(containing) > 1:
        return None, "callout_inside_competing_view_regions", containing

    parent = _parent_label(label)
    if parent:
        parents = tuple(
            view
            for view in views
            if view.view_key != target.view_key and parent in view.labels
        )
        if len(parents) == 1:
            return parents[0], "printed_callout_parent_view_label", parents
        if len(parents) > 1:
            return None, "printed_callout_parent_label_ambiguous", parents
    return None, "source_view_unresolved", ()


def _pointer_evidence(
    index: Any,
    label_bbox: Sequence[float],
) -> tuple[tuple[float, float] | None, tuple[dict[str, Any], ...], dict[str, Any]]:
    """Find the native balloon/pointer strokes around a printed label."""

    search = (
        float(label_bbox[0]) - 40.0,
        float(label_bbox[1]) - 40.0,
        float(label_bbox[2]) + 40.0,
        float(label_bbox[3]) + 40.0,
    )
    connected: list[Any] = []
    try:
        candidates = index.near_box(search, radius=0.0)
    except Exception:  # noqa: BLE001 - no geometry is a truthful refusal
        return None, (), {"reason": "native_geometry_unavailable"}
    for segment in candidates:
        if str(getattr(segment, "kind", "")) not in {"s", "d"}:
            continue
        if str(getattr(segment, "style", "")) != "solid":
            continue
        if float(getattr(segment, "width", 0.0) or 0.0) > _MAX_STROKE_WIDTH_PT:
            continue
        length = float(getattr(segment, "length", 0.0) or 0.0)
        if not (_MIN_STROKE_LENGTH_PT <= length <= _MAX_STROKE_LENGTH_PT):
            continue
        endpoint_gaps = (
            _point_box_gap(float(segment.x0), float(segment.y0), label_bbox),
            _point_box_gap(float(segment.x1), float(segment.y1), label_bbox),
        )
        if min(endpoint_gaps) > _LABEL_STROKE_GAP_PT:
            continue
        connected.append(segment)
    if len(connected) < _MIN_CONNECTED_STROKES:
        return None, (), {
            "reason": "no_native_callout_balloon_or_pointer",
            "connected_strokes": len(connected),
        }

    cx = (float(label_bbox[0]) + float(label_bbox[2])) / 2.0
    cy = (float(label_bbox[1]) + float(label_bbox[3])) / 2.0
    best: tuple[float, tuple[float, float]] | None = None
    for segment in connected:
        for x, y in ((float(segment.x0), float(segment.y0)), (float(segment.x1), float(segment.y1))):
            gap = _point_box_gap(x, y, label_bbox)
            if gap < 3.0:
                continue
            distance = math.hypot(x - cx, y - cy)
            if distance > _MAX_POINTER_TIP_PT:
                continue
            if best is None or distance > best[0]:
                best = (distance, (x, y))
    pointer_tip = best[1] if best else (cx, cy)
    callout_bbox = _union(
        [label_bbox, *(tuple(getattr(segment, "bbox", ())) for segment in connected)]
    ) or tuple(float(v) for v in label_bbox)
    return pointer_tip, tuple(segment.to_dict() for segment in connected), {
        "connector_count": len(connected),
        "connector_span_pt": round(
            math.hypot(
                float(callout_bbox[2]) - float(callout_bbox[0]),
                float(callout_bbox[3]) - float(callout_bbox[1]),
            ),
            3,
        ),
    }


def _drawing_number_near(
    spans: Sequence[Any],
    label_bbox: Sequence[float],
) -> str | None:
    best: tuple[float, str] | None = None
    cx = (float(label_bbox[0]) + float(label_bbox[2])) / 2.0
    cy = (float(label_bbox[1]) + float(label_bbox[3])) / 2.0
    for span in spans:
        text = str(_value(span, "text") or "").strip()
        if not _DRAWING_NUMBER_RE.fullmatch(text):
            continue
        box = _box((_value(span, "x0"), _value(span, "y0"), _value(span, "x1"), _value(span, "y1")))
        if box is None:
            continue
        distance = math.hypot(
            (box[0] + box[2]) / 2.0 - cx,
            (box[1] + box[3]) / 2.0 - cy,
        )
        if distance > 90.0:
            continue
        if best is None or distance < best[0]:
            best = (distance, text)
    return best[1] if best else None


def detect_printed_callouts(
    *,
    page_uid: str,
    spans: Sequence[Any],
    geometry: Sequence[Any],
    views: Sequence[Any],
    titleblock_bbox: Sequence[float] | None = None,
) -> CalloutDetection:
    """Detect printed local detail callouts on one page.

    Every callout must be native, must sit inside a real native balloon/pointer
    and must match exactly one printed view label on the same page. Unknown or
    competing labels are refusals, never guessed matches.
    """

    from .spatial_geometry import SpatialIndex

    infos = tuple(_view_info(view) for view in views if _value(view, "view_key"))
    labels: list[PrintedCallout] = []
    refusals: list[dict[str, Any]] = []
    counts = {
        "label_candidates": 0,
        "admitted": 0,
        "refused": 0,
        "no_native_pointer": 0,
        "target_view_unresolved": 0,
        "source_view_unresolved": 0,
        "self_reference": 0,
    }
    index: SpatialIndex | None = None
    try:
        index = SpatialIndex(geometry)
    except Exception:  # noqa: BLE001 - no geometry is a truthful refusal
        index = None

    heading_boxes = tuple(
        info.heading_bbox for info in infos if info.heading_bbox is not None
    )

    for span in spans:
        text = str(_value(span, "text") or "").strip()
        if not is_callout_label(text):
            continue
        if str(_value(span, "evidence_origin") or "native") != "native":
            refusals.append(
                {
                    "label": text,
                    "reason": "callout_label_is_not_native",
                    "evidence_origin": _value(span, "evidence_origin"),
                }
            )
            counts["refused"] += 1
            continue
        try:
            span_box = (
                float(_value(span, "x0")),
                float(_value(span, "y0")),
                float(_value(span, "x1")),
                float(_value(span, "y1")),
            )
            span_size = float(_value(span, "size") or 0.0)
        except (TypeError, ValueError):
            continue
        if not (_MIN_LABEL_SIZE_PT <= span_size <= _MAX_LABEL_SIZE_PT):
            continue
        if titleblock_bbox is not None and _inside(
            ((span_box[0] + span_box[2]) / 2.0, (span_box[1] + span_box[3]) / 2.0),
            titleblock_bbox,
        ):
            continue
        # The same label printed in a view title band is the *target* label.
        if any(_inside(((span_box[0] + span_box[2]) / 2.0, (span_box[1] + span_box[3]) / 2.0), box, _HEADING_BBOX_TOLERANCE_PT) for box in heading_boxes):
            continue
        counts["label_candidates"] += 1
        label = _normalise_label(text)
        target, target_matches = _target_view(infos, label)
        if target is None:
            reason = (
                "callout_label_matches_competing_view_headings"
                if len(target_matches) > 1
                else "callout_label_has_no_printed_view_heading"
            )
            refusals.append(
                {"label": label, "reason": reason, "matches": len(target_matches)}
            )
            counts["target_view_unresolved"] += 1
            counts["refused"] += 1
            continue
        center = ((span_box[0] + span_box[2]) / 2.0, (span_box[1] + span_box[3]) / 2.0)
        source, source_basis, source_matches = _source_view(
            infos, target=target, label=label, center=center
        )
        if source is None:
            refusals.append(
                {
                    "label": label,
                    "reason": source_basis,
                    "matches": [view.view_key for view in source_matches],
                }
            )
            counts["source_view_unresolved"] += 1
            counts["refused"] += 1
            continue
        if source.view_key == target.view_key:
            refusals.append({"label": label, "reason": "callout_resolves_to_its_own_view"})
            counts["self_reference"] += 1
            counts["refused"] += 1
            continue
        if index is None:
            refusals.append({"label": label, "reason": "native_geometry_unavailable"})
            counts["no_native_pointer"] += 1
            counts["refused"] += 1
            continue
        pointer_tip, pointer_segments, pointer_evidence = _pointer_evidence(index, span_box)
        if pointer_tip is None:
            refusals.append({"label": label, **pointer_evidence})
            counts["no_native_pointer"] += 1
            counts["refused"] += 1
            continue
        drawing_number = _drawing_number_near(spans, span_box)
        callout_bbox = _union(
            [
                span_box,
                *[
                    (
                        float(item.get("x0", 0.0)),
                        float(item.get("y0", 0.0)),
                        float(item.get("x1", 0.0)),
                        float(item.get("y1", 0.0)),
                    )
                    for item in pointer_segments
                ],
            ]
        ) or span_box
        record = PrintedCallout(
            page_uid=page_uid,
            label=str(_value(span, "text") or "").strip(),
            normalized_label=label,
            drawing_number=drawing_number,
            label_bbox=span_box,
            callout_bbox=callout_bbox,
            pointer_tip=pointer_tip,
            pointer_segments=pointer_segments,
            source_view_key=source.view_key,
            source_view_heading=source.heading,
            source_view_basis=source_basis,
            target_view_key=target.view_key,
            target_view_heading=target.heading,
            status=CALL_OUT_ADMITTED,
            reason=None,
            confidence=0.85,
            evidence={
                "version": PRINTED_CALLOUT_VERSION,
                "basis": "printed_native_callout_balloon_and_unique_view_label",
                "source_view_labels": list(source.labels),
                "target_view_labels": list(target.labels),
                **pointer_evidence,
            },
        )
        labels.append(record)
        counts["admitted"] += 1

    return CalloutDetection(
        page_uid=page_uid,
        callouts=tuple(labels),
        refusals=tuple(refusals),
        counts=dict(sorted(counts.items())),
    )


__all__ = [
    "PRINTED_CALLOUT_VERSION",
    "LOCAL_CALLOUT_METHOD",
    "CALL_OUT_ADMITTED",
    "CALL_OUT_REFUSED",
    "PrintedCallout",
    "CalloutDetection",
    "is_callout_label",
    "view_printed_labels",
    "detect_printed_callouts",
]
