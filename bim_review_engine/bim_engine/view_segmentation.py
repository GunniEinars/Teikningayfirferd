"""General, deterministic drawing-view segmentation.

The persisted view layer historically derived views only from printed scale
declarations and closed drawing frames.  That is safe for a sheet with one
view, but it merges several independently drawn sections that share a printed
scale: the declarations agree, so the whole page becomes one "page scope" view
and every dimension on the sheet is attributed to it.

This module adds a bounded, source-backed segmentation layer that is used only
when a page carries **two or more spatially distinct printed view headings**
that share the same scale denominator.  It clusters native vector geometry into
connected drawing groups, maps those groups to the printed declaration anchors,
and returns explicit view regions with provenance.

It deliberately does not:

* invent a view from an isolated geometry cluster with no printed anchor;
* split a page with a single declaration (one large drawing with disconnected
  line work is not automatically several views);
* claim a comparison, subject identity or engineering authority.  The output is
  layout evidence only; the existing comparison admission remains authoritative.

All persisted regions are returned in the stored (unrotated CropBox) frame,
matching every other view and annotation coordinate in the database.
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from .extraction import PageCoordinateFrame

VIEW_SEGMENTATION_VERSION = "1.0.0"

#: Native strokes closer than this at either endpoint are one drawing group.
CLUSTER_GAP_PT = 8.0
#: A component needs at least this many primitives to seed a view region.
MAJOR_COMPONENT_MIN_SEGMENTS = 24
#: A declaration anchor may seed a region from this far away (display points).
ANCHOR_SEED_DISTANCE_PT = 250.0
#: A minor component may join a neighbouring anchor at this distance.
MINOR_ASSIGN_DISTANCE_PT = 120.0
#: A component lying wholly *above* a heading is normally a different view that
#: has already been passed in reading order.  Penalise that direction so a lower
#: heading cannot absorb the large drawing above it merely because it is closer.
ANCHOR_ABOVE_PENALTY_PT = 400.0
#: Two anchors whose distances to one component differ by less than this are
#: treated as competing, not resolved by a near-tie.
ANCHOR_TIE_PT = 24.0
#: A cluster must retain at least this much native geometry.
MIN_CLUSTER_SEGMENTS = 4
#: A region smaller than this is an anchor label, not a drawing view.
MIN_REGION_EXTENT_PT = 20.0
#: Approximate displayed-sheet border / title-block exclusions.
_BORDER_FRACTION = 0.018
_TITLEBLOCK_X_FRACTION = 0.88
_TITLEBLOCK_Y_FRACTION = 0.70

STATUS_SUPPORTED = "supported"
STATUS_INSUFFICIENT = "insufficient_evidence"
STATUS_AMBIGUOUS = "ambiguous"


@dataclass(frozen=True)
class SegmentedView:
    """One source-backed view region produced by the segmentation layer."""

    cluster_id: str
    region: tuple[float, float, float, float]
    anchor_bbox: tuple[float, float, float, float]
    heading: str | None
    heading_bbox: tuple[float, float, float, float] | None
    declaration_indices: tuple[int, ...]
    denominators: tuple[int, ...]
    segment_count: int
    major_segment_count: int
    confidence: str
    evidence: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class SegmentationResult:
    status: str
    views: tuple[SegmentedView, ...]
    reason: str
    version: str = VIEW_SEGMENTATION_VERSION
    parameters: Mapping[str, Any] = field(default_factory=dict)
    rejected_components: int = 0

    @property
    def supported(self) -> bool:
        return self.status == STATUS_SUPPORTED and len(self.views) >= 2


def _text(value: Any) -> str:
    return " ".join(str(value or "").split())


def _box(value: Any) -> tuple[float, float, float, float] | None:
    try:
        x0, y0, x1, y1 = (float(v) for v in value)
    except (TypeError, ValueError):
        return None
    return (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))


def _union(boxes: Sequence[tuple[float, float, float, float]]) -> tuple[float, float, float, float] | None:
    if not boxes:
        return None
    return (
        min(box[0] for box in boxes),
        min(box[1] for box in boxes),
        max(box[2] for box in boxes),
        max(box[3] for box in boxes),
    )


def _center(box: Sequence[float]) -> tuple[float, float]:
    return ((float(box[0]) + float(box[2])) / 2.0, (float(box[1]) + float(box[3])) / 2.0)


def _distance(a: Sequence[float], b: Sequence[float]) -> float:
    dx = max(float(a[0]) - float(b[2]), 0.0, float(b[0]) - float(a[2]))
    dy = max(float(a[1]) - float(b[3]), 0.0, float(b[1]) - float(a[3]))
    return math.hypot(dx, dy)


def _anchor_score(
    component_box: Sequence[float],
    anchor_box: Sequence[float],
) -> float:
    """Distance plus a reading-order penalty for a drawing above a heading.

    A printed view heading sits above its own drawing.  Without this penalty a
    heading for the next view down can be closer to a large drawing than the
    drawing's own (farther) heading, and would absorb it.
    """

    score = _distance(component_box, anchor_box)
    if float(component_box[3]) <= float(anchor_box[1]) - 2.0:
        score += ANCHOR_ABOVE_PENALTY_PT
    return score


def _contains(outer: Sequence[float], inner: Sequence[float], tolerance: float = 0.5) -> bool:
    return (
        float(outer[0]) - tolerance <= float(inner[0])
        and float(outer[1]) - tolerance <= float(inner[1])
        and float(outer[2]) + tolerance >= float(inner[2])
        and float(outer[3]) + tolerance >= float(inner[3])
    )


def _overlap_ratio(a: Sequence[float], b: Sequence[float]) -> float:
    width = min(float(a[2]), float(b[2])) - max(float(a[0]), float(b[0]))
    height = min(float(a[3]), float(b[3])) - max(float(a[1]), float(b[1]))
    if width <= 0 or height <= 0:
        return 0.0
    intersection = width * height
    smaller = min(
        max(1.0, (float(a[2]) - float(a[0])) * (float(a[3]) - float(a[1]))),
        max(1.0, (float(b[2]) - float(b[0])) * (float(b[3]) - float(b[1]))),
    )
    return intersection / smaller


def _stable_id(*parts: Any) -> str:
    payload = "\x1f".join(str(part) for part in parts)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


def _is_sheet_annotation_ink(
    box: tuple[float, float, float, float],
    display_width: float,
    display_height: float,
) -> bool:
    """Exclude the sheet frame, title block, notes column and page border.

    This is a conservative mask used only while *grouping ink into drawing
    clusters*.  A view that genuinely occupies the outer margin is not promoted
    by this layer; it remains visible to the existing page-scope path.
    """

    if (
        box[0] < display_width * _BORDER_FRACTION
        or box[2] > display_width * (1.0 - _BORDER_FRACTION)
        or box[1] < display_height * _BORDER_FRACTION
        or box[3] > display_height * (1.0 - _BORDER_FRACTION)
    ):
        return True
    cx, cy = _center(box)
    if cx > display_width * _TITLEBLOCK_X_FRACTION:
        return True
    if cx > display_width * 0.82 and cy > display_height * _TITLEBLOCK_Y_FRACTION:
        return True
    return False


@dataclass
class _Component:
    indices: list[int]
    display_bbox: tuple[float, float, float, float]
    segment_count: int


def _components(
    segments: Sequence[Mapping[str, Any]],
    *,
    gap: float,
) -> list[_Component]:
    """Connected drawing groups from native segments, deterministic order."""

    count = len(segments)
    parent = list(range(count))

    def find(a: int) -> int:
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            # Keep the lower index as the root for deterministic grouping.
            if ra < rb:
                parent[rb] = ra
            else:
                parent[ra] = rb

    cell = max(gap * 2.0, 1.0)
    buckets: dict[tuple[int, int], list[tuple[float, float, int]]] = {}
    for index, segment in enumerate(segments):
        for x, y in (
            (float(segment["x0"]), float(segment["y0"])),
            (float(segment["x1"]), float(segment["y1"])),
        ):
            buckets.setdefault((int(x // cell), int(y // cell)), []).append((x, y, index))

    for index, segment in enumerate(segments):
        for x, y in (
            (float(segment["x0"]), float(segment["y0"])),
            (float(segment["x1"]), float(segment["y1"])),
        ):
            gx, gy = int(x // cell), int(y // cell)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for ox, oy, other in buckets.get((gx + dx, gy + dy), ()):
                        if other == index:
                            continue
                        if math.hypot(x - ox, y - oy) <= gap:
                            union(index, other)

    grouped: dict[int, list[int]] = {}
    for index in range(count):
        grouped.setdefault(find(index), []).append(index)

    components: list[_Component] = []
    for indices in grouped.values():
        boxes = [
            _box(
                (
                    min(
                        float(segments[i]["x0"]),
                        float(segments[i]["x1"]),
                    ),
                    min(
                        float(segments[i]["y0"]),
                        float(segments[i]["y1"]),
                    ),
                    max(
                        float(segments[i]["x0"]),
                        float(segments[i]["x1"]),
                    ),
                    max(
                        float(segments[i]["y0"]),
                        float(segments[i]["y1"]),
                    ),
                )
            )
            for i in indices
        ]
        bbox = _union([box for box in boxes if box is not None])
        if bbox is None:
            continue
        components.append(
            _Component(
                indices=sorted(indices),
                display_bbox=bbox,
                segment_count=len(indices),
            )
        )
    components.sort(key=lambda item: (item.display_bbox[1], item.display_bbox[0], item.segment_count))
    return components


def _anchor_group(
    group: Sequence[Any],
    frame: PageCoordinateFrame,
) -> dict[str, Any] | None:
    boxes: list[tuple[float, float, float, float]] = []
    heading_boxes: list[tuple[float, float, float, float]] = []
    heading: str | None = None
    denominators: set[int] = set()
    for item in group:
        bbox = _box(getattr(item, "bbox", None))
        if bbox is not None:
            boxes.append(frame.to_display_box(bbox))
        heading_bbox = _box(getattr(item, "heading_bbox", None))
        if heading_bbox is not None:
            heading_boxes.append(frame.to_display_box(heading_bbox))
        candidate_heading = _text(getattr(item, "heading", None))
        if candidate_heading and heading is None:
            heading = candidate_heading
        try:
            denominators.add(int(getattr(item, "denominator")))
        except (TypeError, ValueError):
            continue
    if not boxes:
        return None
    anchor = _union(boxes + heading_boxes)
    if anchor is None:
        return None
    return {
        "anchor_bbox": anchor,
        "heading": heading,
        "heading_bbox": _union(heading_boxes),
        "denominators": tuple(sorted(denominators)),
    }


def segment_view_regions(
    *,
    page_uid: str,
    geometry: Sequence[Mapping[str, Any]],
    groups: Sequence[Sequence[Any]],
    frame: PageCoordinateFrame,
    page_width: float,
    page_height: float,
) -> SegmentationResult:
    """Return explicit view regions for a multi-headed, same-scale sheet.

    ``groups`` are the already-grouped printed scale declarations.  Only groups
    with a printed heading and exactly one denominator are eligible; the caller
    is expected to call this only for the same-denominator, multi-heading case.
    """

    parameters = {
        "cluster_gap_pt": CLUSTER_GAP_PT,
        "major_component_min_segments": MAJOR_COMPONENT_MIN_SEGMENTS,
        "anchor_seed_distance_pt": ANCHOR_SEED_DISTANCE_PT,
        "minor_assign_distance_pt": MINOR_ASSIGN_DISTANCE_PT,
        "anchor_tie_pt": ANCHOR_TIE_PT,
        "min_cluster_segments": MIN_CLUSTER_SEGMENTS,
    }
    display_width = frame.display_width
    display_height = frame.display_height

    anchors: list[dict[str, Any]] = []
    for index, group in enumerate(groups):
        anchor = _anchor_group(group, frame)
        if anchor is None:
            continue
        anchor["group_index"] = index
        anchor["group"] = list(group)
        anchors.append(anchor)
    if len(anchors) < 2:
        return SegmentationResult(
            status=STATUS_INSUFFICIENT,
            views=(),
            reason="fewer than two printed view headings are eligible",
            parameters=parameters,
        )
    if any(anchor["heading"] is None for anchor in anchors):
        return SegmentationResult(
            status=STATUS_INSUFFICIENT,
            views=(),
            reason="a scale declaration group has no printed view heading",
            parameters=parameters,
        )
    denominator_sets = {anchor["denominators"] for anchor in anchors}
    if len(denominator_sets) != 1:
        return SegmentationResult(
            status=STATUS_INSUFFICIENT,
            views=(),
            reason="the segmentation layer requires one shared scale denominator",
            parameters=parameters,
        )

    segments: list[dict[str, Any]] = []
    for raw in geometry:
        try:
            x0, y0 = float(raw["x0"]), float(raw["y0"])
            x1, y1 = float(raw["x1"]), float(raw["y1"])
        except (KeyError, TypeError, ValueError):
            continue
        stored_box = (
            min(x0, x1),
            min(y0, y1),
            max(x0, x1),
            max(y0, y1),
        )
        display_box = frame.to_display_box(stored_box)
        if _is_sheet_annotation_ink(display_box, display_width, display_height):
            continue
        p0 = frame.to_display_point(x0, y0)
        p1 = frame.to_display_point(x1, y1)
        segments.append(
            {
                "x0": p0[0],
                "y0": p0[1],
                "x1": p1[0],
                "y1": p1[1],
                "stored_index": len(segments),
            }
        )

    components = _components(segments, gap=CLUSTER_GAP_PT)
    if not components:
        return SegmentationResult(
            status=STATUS_INSUFFICIENT,
            views=(),
            reason="no native drawing geometry remains after title-block exclusion",
            parameters=parameters,
        )

    major = [item for item in components if item.segment_count >= MAJOR_COMPONENT_MIN_SEGMENTS]
    minor = [item for item in components if item.segment_count < MAJOR_COMPONENT_MIN_SEGMENTS]

    # Map each major component to the closest eligible declaration anchor.  A
    # disconnected sub-cluster that lies wholly inside a larger drawing group is
    # part of that group, not an independent view: otherwise a dense patch of
    # line work inside a wide section could be awarded to a small neighbouring
    # detail's heading.
    assignments: dict[int, list[_Component]] = {id(anchor): [] for anchor in anchors}
    major_anchor: dict[int, int] = {}
    ambiguous_anchors: set[int] = set()
    major_ranked = sorted(
        major,
        key=lambda item: (
            -(
                (item.display_bbox[2] - item.display_bbox[0])
                * (item.display_bbox[3] - item.display_bbox[1])
            ),
            -item.segment_count,
            item.display_bbox[1],
            item.display_bbox[0],
        ),
    )
    for component in major_ranked:
        container_index: int | None = None
        for other in major_ranked:
            if other is component:
                continue
            other_area = (other.display_bbox[2] - other.display_bbox[0]) * (
                other.display_bbox[3] - other.display_bbox[1]
            )
            component_area = (
                component.display_bbox[2] - component.display_bbox[0]
            ) * (component.display_bbox[3] - component.display_bbox[1])
            if other_area <= component_area:
                continue
            if not _contains(other.display_bbox, component.display_bbox):
                continue
            owner_index = major_anchor.get(id(other))
            if owner_index is None:
                continue
            container_index = owner_index
            break
        if container_index is not None:
            major_anchor[id(component)] = container_index
            assignments[id(anchors[container_index])].append(component)
            continue
        ranked = sorted(
            (
                (_anchor_score(component.display_bbox, anchor["anchor_bbox"]), i)
                for i, anchor in enumerate(anchors)
            )
        )
        best_distance, best_index = ranked[0]
        if best_distance > ANCHOR_SEED_DISTANCE_PT:
            continue
        if len(ranked) > 1 and ranked[1][0] - best_distance < ANCHOR_TIE_PT:
            ambiguous_anchors.add(best_index)
            ambiguous_anchors.add(ranked[1][1])
            continue
        major_anchor[id(component)] = best_index
        assignments[id(anchors[best_index])].append(component)

    # Assign minor components: contained in a major component's bbox first,
    # then a conservative anchor neighbourhood.  Never pick between competitors.
    rejected = 0
    for component in minor:
        owner: _Component | None = None
        candidates = [
            item
            for item in major
            if _contains(item.display_bbox, component.display_bbox)
        ]
        if candidates:
            candidates.sort(
                key=lambda item: (
                    (item.display_bbox[2] - item.display_bbox[0])
                    * (item.display_bbox[3] - item.display_bbox[1]),
                    -item.segment_count,
                )
            )
            owner = candidates[0]
        if owner is not None and id(owner) in major_anchor:
            assignments[id(anchors[major_anchor[id(owner)]])].append(component)
            continue
        ranked = sorted(
            (
                (_anchor_score(component.display_bbox, anchor["anchor_bbox"]), i)
                for i, anchor in enumerate(anchors)
            )
        )
        best_distance, best_index = ranked[0]
        if best_distance > MINOR_ASSIGN_DISTANCE_PT:
            rejected += 1
            continue
        if len(ranked) > 1 and ranked[1][0] - best_distance < ANCHOR_TIE_PT:
            rejected += 1
            continue
        assignments[id(anchors[best_index])].append(component)

    views: list[SegmentedView] = []
    for index, anchor in enumerate(anchors):
        owned = assignments[id(anchor)]
        if not owned:
            views.append(
                SegmentedView(
                    cluster_id=_stable_id(page_uid, VIEW_SEGMENTATION_VERSION, index, anchor["anchor_bbox"]),
                    region=frame.to_stored_box(anchor["anchor_bbox"]),
                    anchor_bbox=frame.to_stored_box(anchor["anchor_bbox"]),
                    heading=anchor["heading"],
                    heading_bbox=(
                        frame.to_stored_box(anchor["heading_bbox"])
                        if anchor["heading_bbox"]
                        else None
                    ),
                    declaration_indices=(int(anchor["group_index"]),),
                    denominators=tuple(anchor["denominators"]),
                    segment_count=0,
                    major_segment_count=0,
                    confidence="insufficient",
                    evidence={"reason": "no native drawing geometry is attributable to this heading"},
                )
            )
            continue
        region = _union([item.display_bbox for item in owned] + [anchor["anchor_bbox"]])
        assert region is not None
        if (region[2] - region[0] < MIN_REGION_EXTENT_PT) or (
            region[3] - region[1] < MIN_REGION_EXTENT_PT
        ):
            confidence = "insufficient"
        elif index in ambiguous_anchors:
            confidence = "ambiguous"
        elif sum(item.segment_count for item in owned) < MIN_CLUSTER_SEGMENTS:
            confidence = "insufficient"
        else:
            confidence = STATUS_SUPPORTED
        views.append(
            SegmentedView(
                cluster_id=_stable_id(
                    page_uid,
                    VIEW_SEGMENTATION_VERSION,
                    index,
                    anchor["anchor_bbox"],
                    region,
                ),
                region=frame.to_stored_box(region),
                anchor_bbox=frame.to_stored_box(anchor["anchor_bbox"]),
                heading=anchor["heading"],
                heading_bbox=(
                    frame.to_stored_box(anchor["heading_bbox"])
                    if anchor["heading_bbox"]
                    else None
                ),
                declaration_indices=(int(anchor["group_index"]),),
                denominators=tuple(anchor["denominators"]),
                segment_count=sum(item.segment_count for item in owned),
                major_segment_count=sum(
                    1 for item in owned if item.segment_count >= MAJOR_COMPONENT_MIN_SEGMENTS
                ),
                confidence=confidence,
                evidence={
                    "region_basis": "native_geometry_cluster",
                    "cluster_gap_pt": CLUSTER_GAP_PT,
                    "component_count": len(owned),
                    "segment_count": sum(item.segment_count for item in owned),
                    "anchor_distance_pt": round(
                        _distance(anchor["anchor_bbox"], region), 3
                    ),
                    "denominators": list(anchor["denominators"]),
                },
            )
        )

    if len(views) < 2:
        return SegmentationResult(
            status=STATUS_INSUFFICIENT,
            views=tuple(views),
            reason="fewer than two distinct drawing groups could be established",
            parameters=parameters,
            rejected_components=rejected,
        )
    if any(view.confidence != STATUS_SUPPORTED for view in views):
        return SegmentationResult(
            status=STATUS_AMBIGUOUS,
            views=tuple(views),
            reason=(
                "at least one printed view heading could not be matched to a "
                "confident native drawing group; the page is kept as one scope"
            ),
            parameters=parameters,
            rejected_components=rejected,
        )

    # A near-total overlap between two independent regions is a competing
    # hypothesis, not two views.  Nested detail regions are allowed only when the
    # inner region's anchor lies inside the outer region and the inner view is
    # materially smaller.
    for i, left in enumerate(views):
        for right in views[i + 1 :]:
            overlap = _overlap_ratio(left.region, right.region)
            if overlap < 0.6:
                continue
            left_smaller = (
                (left.region[2] - left.region[0]) * (left.region[3] - left.region[1])
                < (right.region[2] - right.region[0]) * (right.region[3] - right.region[1])
            )
            inner, outer = (left, right) if left_smaller else (right, left)
            if _contains(outer.region, inner.anchor_bbox) and _contains(outer.region, inner.region):
                continue
            return SegmentationResult(
                status=STATUS_AMBIGUOUS,
                views=tuple(views),
                reason=(
                    "two printed headings map to substantially overlapping native "
                    "drawing regions; a single authoritative split is not safe"
                ),
                parameters=parameters,
                rejected_components=rejected,
            )

    return SegmentationResult(
        status=STATUS_SUPPORTED,
        views=tuple(views),
        reason=(
            "each printed view heading is matched to its own native geometry "
            "cluster; the shared printed denominator is applied per view"
        ),
        parameters=parameters,
        rejected_components=rejected,
    )
