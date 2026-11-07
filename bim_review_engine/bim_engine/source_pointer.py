"""GENERALIZATION-4F — source-pointer localization for printed callouts.

An admitted printed detail/section callout relates a *source view* to a *target
view*. The view relationship alone never proves that a source component is the
same component shown in the target detail. This module localizes the callout's
native pointer to source-side **drawing geometry** and classifies what the
pointer actually reaches:

* ``localized_component`` — exactly one closed native footprint at the pointer;
* ``localized_region`` — native geometry is reached, but no single closed
  component boundary (region/assembly context);
* ``ambiguous_source_components`` — more than one competing closed footprint;
* ``pointer_not_on_native_geometry`` — the pointer tip does not reach drawing
  geometry within drafting tolerance;
* ``pointer_missing`` — the callout has no pointer endpoint.

The result is *geometric localization*, never an engineering subject identity.
It never uses a printed dimension value, never chooses the nearest element by
proximity alone, and never writes a comparison.

The pointer tip is the endpoint the existing callout detector already derived
from real native balloon/leader strokes. Those same callout strokes are excluded
from the drawing geometry so the balloon cannot localize itself. Contact is a
touching/terminating relationship (a small drafting gap is allowed); when the
tip reaches empty space the result is an explicit refusal, not the nearest line.
"""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

SOURCE_POINTER_VERSION = "1.0.0"

#: Behavioural vocabulary (evidence states, never engineering authority).
STATUS_COMPONENT = "localized_component"
STATUS_REGION = "localized_region"
STATUS_AMBIGUOUS = "ambiguous_source_components"
STATUS_NO_CONTACT = "pointer_not_on_native_geometry"
STATUS_NO_POINTER = "pointer_missing"

#: A leader tip separated from a drawn line by less than this is a drafting gap,
#: not a different element. Larger gaps are not treated as contact.
POINTER_CONTACT_TOL_PT = 6.0
#: How far around the pointer the contact strokes are searched for.
CONTACT_SEARCH_RADIUS_PT = 24.0
#: How far the nearest non-contact geometry is reported as refusal evidence.
NEAREST_EVIDENCE_RADIUS_PT = 120.0
#: Bounded local context window used to grow the source drawing region.
REGION_WINDOW_PT = 240.0
#: Two native strokes belong to the same drawing group when they share an
#: endpoint or an endpoint terminates on the other within this drafting gap.
CLUSTER_GAP_PT = 8.0
#: Closed-footprint size bounds for a component candidate.
COMPONENT_MIN_SIZE_PT = 4.0
#: A pointer must lie inside the footprint or within this distance of its edge.
COMPONENT_POINTER_TOL_PT = 12.0
#: Nested double-line drafting is one physical component. A larger nested
#: footprint is a distinct component (for example a plate inside a pad).
DOUBLE_LINE_TOL_PT = 4.0
#: Deterministic bounds that keep localization cheap on dense sheets.
MAX_WINDOW_SEGMENTS = 900
MAX_GROUP_SEGMENTS = 700
MAX_COMPONENT_CANDIDATES = 24

AUTHORITY = "geometric_localization_not_engineering_subject"


def _finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def _point(pointer_tip: Sequence[float] | None) -> tuple[float, float] | None:
    if pointer_tip is None:
        return None
    try:
        x = _finite(pointer_tip[0])
        y = _finite(pointer_tip[1])
    except (TypeError, ValueError, IndexError):
        return None
    if x is None or y is None:
        return None
    return (x, y)


def _coords(segment: Any) -> tuple[float, float, float, float] | None:
    try:
        x0 = _finite(getattr(segment, "x0"))
        y0 = _finite(getattr(segment, "y0"))
        x1 = _finite(getattr(segment, "x1"))
        y1 = _finite(getattr(segment, "y1"))
    except (TypeError, ValueError):
        return None
    if None in (x0, y0, x1, y1):
        return None
    return (x0, y0, x1, y1)  # type: ignore[return-value]


def _stroke_key(coords: Sequence[float]) -> tuple[float, float, float, float]:
    """Order-independent identity of a stroke's endpoints."""

    x0, y0, x1, y1 = (round(float(value), 2) for value in coords)
    if (x1, y1) < (x0, y0):
        x0, y0, x1, y1 = x1, y1, x0, y0
    return (x0, y0, x1, y1)


def _primitive_coords(item: Mapping[str, Any]) -> tuple[float, float, float, float] | None:
    try:
        return (
            float(item.get("x0")),
            float(item.get("y0")),
            float(item.get("x1")),
            float(item.get("y1")),
        )
    except (TypeError, ValueError):
        return None


def _point_segment_distance(
    px: float, py: float, coords: Sequence[float]
) -> float:
    x0, y0, x1, y1 = coords
    dx = x1 - x0
    dy = y1 - y0
    if dx == 0.0 and dy == 0.0:
        return math.hypot(px - x0, py - y0)
    t = ((px - x0) * dx + (py - y0) * dy) / (dx * dx + dy * dy)
    if t < 0.0:
        t = 0.0
    elif t > 1.0:
        t = 1.0
    return math.hypot(px - (x0 + t * dx), py - (y0 + t * dy))


def _point_rect_distance(
    px: float, py: float, rect: Sequence[float]
) -> float:
    x0, y0, x1, y1 = rect
    dx = max(x0 - px, 0.0, px - x1)
    dy = max(y0 - py, 0.0, py - y1)
    return math.hypot(dx, dy)


def _rect_contains_point(
    px: float, py: float, rect: Sequence[float], tolerance: float = 0.5
) -> bool:
    x0, y0, x1, y1 = rect
    return (
        x0 - tolerance <= px <= x1 + tolerance
        and y0 - tolerance <= py <= y1 + tolerance
    )


def _seg_bbox_distance(px: float, py: float, coords: Sequence[float]) -> float:
    x0, y0, x1, y1 = coords
    dx = max(min(x0, x1) - px, 0.0, px - max(x0, x1))
    dy = max(min(y0, y1) - py, 0.0, py - max(y0, y1))
    return math.hypot(dx, dy)


def _endpoints(coords: Sequence[float]) -> tuple[tuple[float, float], tuple[float, float]]:
    return ((coords[0], coords[1]), (coords[2], coords[3]))


def _parallel_contiguous(
    first: Sequence[float],
    second: Sequence[float],
    *,
    axis_tolerance: float = 1.0,
    gap_tolerance: float = 2.0,
) -> bool:
    """True when two axis-aligned strokes form one collinear drafted line.

    Callout leaders are often emitted as two contiguous native strokes. The
    second stroke is still callout ink, not a drawing element the pointer
    reaches, so it must not become the localization target.
    """

    first_vertical = abs(first[0] - first[2]) < 0.6
    second_vertical = abs(second[0] - second[2]) < 0.6
    if first_vertical and second_vertical:
        if abs(first[0] - second[0]) > axis_tolerance:
            return False
        a_lo, a_hi = sorted((first[1], first[3]))
        b_lo, b_hi = sorted((second[1], second[3]))
        return max(a_lo, b_lo) - min(a_hi, b_hi) <= gap_tolerance
    first_horizontal = abs(first[1] - first[3]) < 0.6
    second_horizontal = abs(second[1] - second[3]) < 0.6
    if first_horizontal and second_horizontal:
        if abs(first[1] - second[1]) > axis_tolerance:
            return False
        a_lo, a_hi = sorted((first[0], first[2]))
        b_lo, b_hi = sorted((second[0], second[2]))
        return max(a_lo, b_lo) - min(a_hi, b_hi) <= gap_tolerance
    return False


def _segments_connected(
    first: Sequence[float], second: Sequence[float], gap: float
) -> bool:
    """Drafting connectivity: shared endpoint, T-junction or small gap."""

    for x, y in _endpoints(first):
        if _point_segment_distance(x, y, second) <= gap:
            return True
    for x, y in _endpoints(second):
        if _point_segment_distance(x, y, first) <= gap:
            return True
    return False


def _union_box(boxes: Sequence[Sequence[float]]) -> list[float] | None:
    if not boxes:
        return None
    return [
        round(min(float(box[0]) for box in boxes), 3),
        round(min(float(box[1]) for box in boxes), 3),
        round(max(float(box[2]) for box in boxes), 3),
        round(max(float(box[3]) for box in boxes), 3),
    ]


def _segment_evidence(coords: Sequence[float], *, distance: float | None = None) -> dict[str, Any]:
    x0, y0, x1, y1 = coords
    return {
        "bbox": [
            round(min(x0, x1), 3),
            round(min(y0, y1), 3),
            round(max(x0, x1), 3),
            round(max(y0, y1), 3),
        ],
        "length_pt": round(math.hypot(x1 - x0, y1 - y0), 3),
        "distance_pt": None if distance is None else round(distance, 3),
    }


def _collapse_double_line(
    rectangles: Sequence[Any], tolerance: float
) -> list[Any]:
    """Collapse nested double-line drafting of one physical component.

    A larger nested footprint (a plate inside a pad) is a distinct component and
    is deliberately kept, so it can be reported as competing evidence.
    """

    ordered = sorted(
        rectangles,
        key=lambda rect: (
            -(round(rect.width, 3) * round(rect.height, 3)),
            round(rect.x0, 3),
            round(rect.y0, 3),
            round(rect.x1, 3),
            round(rect.y1, 3),
        ),
    )
    kept: list[Any] = []
    for rect in ordered:
        duplicate = False
        for existing in kept:
            if (
                existing.x0 - tolerance <= rect.x0
                and existing.y0 - tolerance <= rect.y0
                and existing.x1 + tolerance >= rect.x1
                and existing.y1 + tolerance >= rect.y1
                and abs(existing.x0 - rect.x0) <= tolerance
                and abs(existing.y0 - rect.y0) <= tolerance
                and abs(existing.x1 - rect.x1) <= tolerance
                and abs(existing.y1 - rect.y1) <= tolerance
            ):
                duplicate = True
                break
        if not duplicate:
            kept.append(rect)
    return kept


def _window_segments(
    index: Any,
    px: float,
    py: float,
    *,
    window: float,
    is_excluded: Any = None,
) -> list[Any]:
    """Bounded deterministic local geometry around the pointer."""

    try:
        segments = list(index.segments)
    except Exception:  # noqa: BLE001 - absent geometry is a truthful refusal
        return []
    scored: list[tuple[float, float, float, float, float, int, Any]] = []
    for order, segment in enumerate(segments):
        coords = _coords(segment)
        if coords is None:
            continue
        if is_excluded is not None and is_excluded(coords):
            continue
        distance = _seg_bbox_distance(px, py, coords)
        if distance > window:
            continue
        scored.append(
            (
                round(distance, 6),
                round(coords[0], 3),
                round(coords[1], 3),
                round(coords[2], 3),
                round(coords[3], 3),
                order,
                segment,
            )
        )
    scored.sort(key=lambda item: item[:6])
    return [item[6] for item in scored[:MAX_WINDOW_SEGMENTS]]


def _connected_group(
    segments: Sequence[Any],
    seeds: Sequence[Any],
    *,
    gap: float,
) -> list[Any]:
    """Grow the drawing group that the pointer-contact strokes belong to."""

    if not seeds:
        return []
    by_key = {id(segment): segment for segment in segments}
    group = [segment for segment in seeds if id(segment) in by_key]
    included = {id(segment) for segment in group}
    changed = True
    while changed and len(group) < MAX_GROUP_SEGMENTS:
        changed = False
        for candidate in segments:
            if id(candidate) in included:
                continue
            candidate_coords = _coords(candidate)
            if candidate_coords is None:
                continue
            for member in group:
                member_coords = _coords(member)
                if member_coords is None:
                    continue
                if _segments_connected(candidate_coords, member_coords, gap):
                    included.add(id(candidate))
                    group.append(candidate)
                    changed = True
                    break
            if len(group) >= MAX_GROUP_SEGMENTS:
                break
    return group


def _component_candidates(
    group: Sequence[Any], px: float, py: float
) -> list[dict[str, Any]]:
    """Closed native footprints that the pointer lies in or reaches."""

    if not group:
        return []
    primitives = [segment.to_dict() for segment in group]
    try:
        from .spatial_geometry import SpatialIndex

        local = SpatialIndex(primitives)
        rectangles = local.closed_rectangles(
            min_size_pt=COMPONENT_MIN_SIZE_PT,
            max_size_pt=max(REGION_WINDOW_PT * 1.5, COMPONENT_MIN_SIZE_PT + 1.0),
            limit=MAX_COMPONENT_CANDIDATES * 4,
        )
    except Exception:  # noqa: BLE001 - shapely absent or degenerate geometry
        return []
    hits = []
    for rect in rectangles:
        distance = _point_rect_distance(px, py, rect.bbox)
        if distance > COMPONENT_POINTER_TOL_PT:
            continue
        hits.append(rect)
    collapsed = _collapse_double_line(hits, DOUBLE_LINE_TOL_PT)
    collapsed.sort(key=lambda rect: (round(rect.x0, 3), round(rect.y0, 3), round(rect.x1, 3), round(rect.y1, 3)))
    return [
        {
            "bbox": [round(rect.x0, 3), round(rect.y0, 3), round(rect.x1, 3), round(rect.y1, 3)],
            "width_pt": round(rect.width, 3),
            "height_pt": round(rect.height, 3),
            "style": rect.style,
            "pointer_distance_pt": round(_point_rect_distance(px, py, rect.bbox), 3),
            "pointer_inside": _rect_contains_point(px, py, rect.bbox),
        }
        for rect in collapsed[:MAX_COMPONENT_CANDIDATES]
    ]


def localize_source_pointer(
    *,
    pointer_tip: Sequence[float] | None,
    pointer_segments: Sequence[Mapping[str, Any]] | None = None,
    label_bbox: Sequence[float] | None = None,
    source_view_key: str | None = None,
    source_view_basis: str | None = None,
    source_view_region: Sequence[float] | None = None,
    geometry: Sequence[Mapping[str, Any]] | None = None,
    index: Any = None,
    page_width: float | None = None,
    page_height: float | None = None,
) -> dict[str, Any]:
    """Localize a printed callout's native pointer to source drawing geometry."""

    point = _point(pointer_tip)
    base: dict[str, Any] = {
        "version": SOURCE_POINTER_VERSION,
        "authority": AUTHORITY,
        "printed_value_used": False,
        "pointer_tip": list(point) if point else None,
        "source_view_key": source_view_key,
        "source_view_basis": source_view_basis,
        "source_view_region": (
            [round(float(value), 3) for value in source_view_region]
            if source_view_region is not None and len(source_view_region) == 4
            else None
        ),
        "label_bbox": (
            [round(float(value), 3) for value in label_bbox]
            if label_bbox is not None and len(label_bbox) == 4
            else None
        ),
        "contact_tolerance_pt": POINTER_CONTACT_TOL_PT,
        "region_window_pt": REGION_WINDOW_PT,
        "cluster_gap_pt": CLUSTER_GAP_PT,
    }
    if point is None:
        return {**base, "status": STATUS_NO_POINTER, "reason": "callout_has_no_native_pointer_tip"}
    px, py = point

    if index is None:
        if not geometry:
            return {
                **base,
                "status": STATUS_NO_CONTACT,
                "reason": "native_drawing_geometry_unavailable",
                "nearest_distance_pt": None,
            }
        try:
            from .spatial_geometry import SpatialIndex

            index = SpatialIndex(geometry)
        except Exception:  # noqa: BLE001 - no geometry is a truthful refusal
            return {
                **base,
                "status": STATUS_NO_CONTACT,
                "reason": "native_drawing_geometry_unavailable",
                "nearest_distance_pt": None,
            }

    own_coords: list[tuple[float, float, float, float]] = []
    for item in pointer_segments or ():
        coords = _primitive_coords(item)
        if coords is not None:
            own_coords.append(coords)
    own_keys = {_stroke_key(coords) for coords in own_coords}

    def _is_own(coords: Sequence[float]) -> bool:
        if _stroke_key(coords) in own_keys:
            return True
        return any(_parallel_contiguous(coords, own) for own in own_coords)

    # Bounded local context first. A leader tip that ends *inside* a closed
    # component is a component target even when no stroke lies within the small
    # edge-contact tolerance. Containment is a real geometric relationship, not
    # proximity: the tip is inside the drawn boundary.
    window = _window_segments(
        index, px, py, window=REGION_WINDOW_PT, is_excluded=_is_own
    )
    window_boxes = [
        _coords(segment) for segment in window if _coords(segment) is not None
    ]
    region_bbox = _union_box(
        [
            (min(c[0], c[2]), min(c[1], c[3]), max(c[0], c[2]), max(c[1], c[3]))
            for c in window_boxes
        ]
    )
    components = _component_candidates(window, px, py)

    try:
        candidates = list(index.near_point(px, py, NEAREST_EVIDENCE_RADIUS_PT))
    except Exception:  # noqa: BLE001 - no geometry is a truthful refusal
        candidates = []

    contact: list[tuple[float, Any]] = []
    nearest: tuple[float, Any] | None = None
    for segment in candidates:
        coords = _coords(segment)
        if coords is None:
            continue
        if _is_own(coords):
            continue
        distance = _point_segment_distance(px, py, coords)
        if nearest is None or distance < nearest[0]:
            nearest = (distance, segment)
        if distance <= POINTER_CONTACT_TOL_PT:
            contact.append((distance, segment))

    if len(components) > 1:
        status = STATUS_AMBIGUOUS
        reason = (
            "the pointer lies in or reaches more than one competing closed "
            "native component"
        )
        contact_segments: list[Any] = []
        contact_bbox = None
        contact_distance = 0.0
    elif len(components) == 1:
        status = STATUS_COMPONENT
        reason = (
            "the pointer lies in or reaches exactly one closed native component "
            "footprint"
        )
        contact_segments = []
        contact_bbox = components[0].get("bbox")
        contact_distance = float(components[0].get("pointer_distance_pt") or 0.0)
    elif contact:
        contact.sort(
            key=lambda item: (
                round(item[0], 6),
                round((_coords(item[1]) or (0.0, 0.0, 0.0, 0.0))[0], 3),
                round((_coords(item[1]) or (0.0, 0.0, 0.0, 0.0))[1], 3),
            )
        )
        contact_segments = [segment for _, segment in contact]
        contact_boxes = [
            _coords(segment)
            for segment in contact_segments
            if _coords(segment) is not None
        ]
        contact_bbox = _union_box(
            [
                (min(c[0], c[2]), min(c[1], c[3]), max(c[0], c[2]), max(c[1], c[3]))
                for c in contact_boxes
            ]
        )
        contact_distance = float(contact[0][0])
        status = STATUS_REGION
        reason = (
            "the pointer reaches native drawing geometry, but no single closed "
            "component footprint; the evidence is region/assembly context"
        )
    else:
        return {
            **base,
            "status": STATUS_NO_CONTACT,
            "reason": "pointer_tip_does_not_reach_native_drawing_geometry",
            "nearest_distance_pt": (
                round(nearest[0], 3) if nearest is not None else None
            ),
            "nearest_segment": (
                _segment_evidence(
                    _coords(nearest[1]) or (0.0, 0.0, 0.0, 0.0),
                    distance=nearest[0],
                )
                if nearest is not None
                else None
            ),
        }

    return {
        **base,
        "status": status,
        "reason": reason,
        "contact_distance_pt": round(contact_distance, 3),
        "contact_segment_count": len(contact_segments),
        "contact_bbox": contact_bbox,
        "contact_segments": [
            _segment_evidence(
                _coords(segment) or (0.0, 0.0, 0.0, 0.0), distance=distance
            )
            for distance, segment in contact[:6]
        ],
        "region_bbox": region_bbox,
        "region_segment_count": len(window),
        "region_truncated": len(window) >= MAX_WINDOW_SEGMENTS,
        "component_count": len(components),
        "components": components,
    }


__all__ = [
    "SOURCE_POINTER_VERSION",
    "STATUS_COMPONENT",
    "STATUS_REGION",
    "STATUS_AMBIGUOUS",
    "STATUS_NO_CONTACT",
    "STATUS_NO_POINTER",
    "AUTHORITY",
    "localize_source_pointer",
]
