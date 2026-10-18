"""Normalized native vector geometry and Shapely/GEOS spatial operations.

This module is deliberately a *spatial operations layer*, not an engineering
decision layer. It exposes deterministic queries over the exact vector
primitives preserved from a PDF page:

* which segments are near a point/box;
* which axis-aligned segments close a rectangle;
* whether an extension tick or extension-line endpoint exists at a boundary;
* whether a mark's leader endpoint falls inside zero, one, or several
  candidate footprints.

It never decides that the nearest stroke is the correct dimension line. Callers
must still require compatible graphical and engineering evidence before an
association is admitted.

The package is a hard runtime dependency (Shapely 2.2 / GEOS 3.14). A missing
dependency is a deployment defect and raises :class:`SpatialEngineUnavailable`
rather than silently degrading to proximity guesses.
"""

from __future__ import annotations

import bisect
import math
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence

try:  # pragma: no cover - exercised by the packaging/qualification probe
    import shapely
    from shapely import LineString, Point, box
    from shapely.strtree import STRtree
except Exception as exc:  # pragma: no cover - deployment defect path
    shapely = None  # type: ignore[assignment]
    LineString = Point = box = None  # type: ignore[assignment]
    STRtree = None  # type: ignore[assignment]
    _IMPORT_ERROR: Exception | None = exc
else:
    _IMPORT_ERROR = None

SPATIAL_GEOMETRY_VERSION = "2.0.0"

__all__ = [
    "SPATIAL_GEOMETRY_VERSION",
    "SpatialEngineUnavailable",
    "Segment",
    "Rectangle",
    "SpatialIndex",
    "shapely_version",
]


class SpatialEngineUnavailable(RuntimeError):
    """Raised when Shapely/GEOS is not importable in the installed engine."""


def _require_shapely() -> None:
    if shapely is None:  # pragma: no cover - deployment defect path
        raise SpatialEngineUnavailable(
            "Shapely 2.x is required for deterministic spatial dimension "
            f"association but could not be imported: {_IMPORT_ERROR}"
        ) from _IMPORT_ERROR


def shapely_version() -> str:
    """Return ``shapely/GEOS`` provenance, or ``"unavailable"``."""
    if shapely is None:  # pragma: no cover - deployment defect path
        return "unavailable"
    return f"{shapely.__version__}/GEOS-{shapely.geos_version_string}"


def _float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _int_or_none(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


@dataclass(frozen=True)
class Segment:
    """One normalized axis-aligned or short diagonal primitive."""

    x0: float
    y0: float
    x1: float
    y1: float
    kind: str
    style: str
    width: float
    path_index: int | None = None
    item_index: int | None = None
    seqno: int | None = None
    layer: str = ""

    @classmethod
    def from_primitive(cls, item: Mapping[str, Any]) -> "Segment":
        return cls(
            x0=_float(item.get("x0")),
            y0=_float(item.get("y0")),
            x1=_float(item.get("x1")),
            y1=_float(item.get("y1")),
            kind=str(item.get("k") or "s"),
            style=str(item.get("style") or ("dashed" if item.get("k") == "d" else "solid")),
            width=_float(item.get("w")),
            path_index=_int_or_none(item.get("path")),
            item_index=_int_or_none(item.get("item")),
            seqno=_int_or_none(item.get("seqno")),
            layer=str(item.get("layer") or ""),
        )

    @property
    def length(self) -> float:
        return math.hypot(self.x1 - self.x0, self.y1 - self.y0)

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2.0

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2.0

    @property
    def bbox(self) -> tuple[float, float, float, float]:
        return (
            min(self.x0, self.x1),
            min(self.y0, self.y1),
            max(self.x0, self.x1),
            max(self.y0, self.y1),
        )

    @property
    def horizontal(self) -> bool:
        return abs(self.y0 - self.y1) < 0.6

    @property
    def vertical(self) -> bool:
        return abs(self.x0 - self.x1) < 0.6

    @property
    def tick_like(self) -> bool:
        return (
            self.kind in {"s", "d", "t"}
            and 2.0 <= self.length <= 14.0
            and abs(abs(self.x1 - self.x0) - abs(self.y1 - self.y0)) <= 1.2
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "k": self.kind,
            "x0": round(self.x0, 4),
            "y0": round(self.y0, 4),
            "x1": round(self.x1, 4),
            "y1": round(self.y1, 4),
            "style": self.style,
            "w": round(self.width, 4),
            "path": self.path_index,
            "item": self.item_index,
            "seqno": self.seqno,
            "layer": self.layer,
        }


@dataclass(frozen=True)
class Rectangle:
    """A closed axis-aligned footprint found from actual stroke segments."""

    x0: float
    y0: float
    x1: float
    y1: float
    style: str
    edges: tuple[Segment, ...]

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    @property
    def height(self) -> float:
        return self.y1 - self.y0

    @property
    def bbox(self) -> tuple[float, float, float, float]:
        return (self.x0, self.y0, self.x1, self.y1)

    @property
    def key(self) -> tuple[float, float, float, float, str]:
        return (
            round(self.x0, 2),
            round(self.y0, 2),
            round(self.x1, 2),
            round(self.y1, 2),
            self.style,
        )

    def contains_point(self, x: float, y: float, tolerance: float = 0.0) -> bool:
        return (
            self.x0 - tolerance <= x <= self.x1 + tolerance
            and self.y0 - tolerance <= y <= self.y1 + tolerance
        )

    def strictly_contains(self, x: float, y: float, tolerance: float = 0.5) -> bool:
        return (
            self.x0 + tolerance < x < self.x1 - tolerance
            and self.y0 + tolerance < y < self.y1 - tolerance
        )

    def edge_identities(self) -> set[tuple[int | None, int | None, str, float, float, float, float]]:
        return {
            (
                edge.path_index,
                edge.item_index,
                edge.kind,
                round(edge.x0, 2),
                round(edge.y0, 2),
                round(edge.x1, 2),
                round(edge.y1, 2),
            )
            for edge in self.edges
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "rect": [round(v, 3) for v in self.bbox],
            "style": self.style,
            "width_pt": round(self.width, 3),
            "height_pt": round(self.height, 3),
            "edges": [edge.to_dict() for edge in self.edges],
        }


class SpatialIndex:
    """STRtree-backed spatial index over one page's normalized primitives."""

    def __init__(self, primitives: Iterable[Mapping[str, Any]]):
        _require_shapely()
        self.segments: list[Segment] = []
        seen: set[tuple] = set()
        for item in primitives or ():
            segment = Segment.from_primitive(item)
            if segment.length <= 0.0:
                continue
            key = (
                segment.kind,
                segment.style,
                round(segment.width, 3),
                round(segment.x0, 2),
                round(segment.y0, 2),
                round(segment.x1, 2),
                round(segment.y1, 2),
            )
            if key in seen:
                continue
            seen.add(key)
            self.segments.append(segment)

        self.lines = [
            LineString([(segment.x0, segment.y0), (segment.x1, segment.y1)])
            for segment in self.segments
        ]
        self.tree = STRtree(self.lines) if self.lines else None

        self._h_indices = [i for i, s in enumerate(self.segments) if s.horizontal]
        self._v_indices = [i for i, s in enumerate(self.segments) if s.vertical]
        self._tick_indices = [i for i, s in enumerate(self.segments) if s.tick_like]

        self._h_by_y: list[tuple[float, int]] = sorted(
            (self.segments[i].y0, i) for i in self._h_indices
        )
        self._v_by_x: list[tuple[float, int]] = sorted(
            (self.segments[i].x0, i) for i in self._v_indices
        )
        self._h_ys = [y for y, _ in self._h_by_y]
        self._v_xs = [x for x, _ in self._v_by_x]
        self._h_tree = (
            STRtree([self.lines[i] for i in self._h_indices]) if self._h_indices else None
        )
        self._v_tree = (
            STRtree([self.lines[i] for i in self._v_indices]) if self._v_indices else None
        )
        self.truncated = False

    def near_box(
        self, bbox: tuple[float, float, float, float], radius: float = 0.0
    ) -> list[Segment]:
        if self.tree is None:
            return []
        x0, y0, x1, y1 = bbox
        query = box(x0 - radius, y0 - radius, x1 + radius, y1 + radius)
        found = [self.segments[int(i)] for i in self.tree.query(query)]
        # STRtree query order is not documented as stable across GEOS builds.
        # Sort so tick/leader selection and persisted evidence are deterministic.
        found.sort(
            key=lambda s: (
                s.kind,
                s.path_index if s.path_index is not None else -1,
                s.item_index if s.item_index is not None else -1,
                s.seqno if s.seqno is not None else -1,
                round(s.x0, 3),
                round(s.y0, 3),
                round(s.x1, 3),
                round(s.y1, 3),
            )
        )
        return found

    def near_point(self, x: float, y: float, radius: float) -> list[Segment]:
        return self.near_box((x, y, x, y), radius)

    def _by_y(self, y: float, tol: float) -> list[Segment]:
        left = bisect.bisect_left(self._h_ys, y - tol)
        right = bisect.bisect_right(self._h_ys, y + tol)
        return [self.segments[self._h_by_y[i][1]] for i in range(left, right)]

    def _by_x(self, x: float, tol: float) -> list[Segment]:
        left = bisect.bisect_left(self._v_xs, x - tol)
        right = bisect.bisect_right(self._v_xs, x + tol)
        return [self.segments[self._v_by_x[i][1]] for i in range(left, right)]

    def closed_rectangles(
        self,
        *,
        min_size_pt: float,
        max_size_pt: float,
        styles: Sequence[str] = ("dashed", "solid"),
        tolerance: float = 1.0,
        dedupe_tolerance: float = 1.5,
        limit: int = 4000,
    ) -> list[Rectangle]:
        """Find closed axis-aligned rectangles from real stroke segments.

        A rectangle is four actual segments of one stroke style. Zero-width
        ``hair`` strokes (which include text-bounding-box artifacts) are never
        admitted as footprint edges.
        """
        style_set = {s for s in styles if s != "hair"}
        horizontals = [
            self.segments[i]
            for i in self._h_indices
            if self.segments[i].kind in {"s", "d"}
            and self.segments[i].style in style_set
            and min_size_pt <= self.segments[i].length <= max_size_pt
        ]
        if not horizontals or not self._v_indices:
            return []

        found: dict[tuple[float, float, float, float, str], Rectangle] = {}
        for h in horizontals:
            hx0, hx1 = min(h.x0, h.x1), max(h.x0, h.x1)
            if hx1 - hx0 < min_size_pt:
                continue
            left = [
                v
                for v in self._by_x(hx0, tolerance)
                if v.style == h.style
                and v.kind in {"s", "d"}
                and min(v.y0, v.y1) - tolerance <= h.cy <= max(v.y0, v.y1) + tolerance
            ]
            if not left:
                continue
            right = [
                v
                for v in self._by_x(hx1, tolerance)
                if v.style == h.style
                and v.kind in {"s", "d"}
                and min(v.y0, v.y1) - tolerance <= h.cy <= max(v.y0, v.y1) + tolerance
            ]
            for lv in left:
                ly0, ly1 = min(lv.y0, lv.y1), max(lv.y0, lv.y1)
                if ly1 - ly0 < min_size_pt or ly1 - ly0 > max_size_pt:
                    continue
                bottom_y = ly1 if ly1 > h.cy + tolerance else ly0
                if bottom_y <= h.cy + tolerance:
                    continue
                for rv in right:
                    ry0, ry1 = min(rv.y0, rv.y1), max(rv.y0, rv.y1)
                    if abs(ly0 - ry0) > tolerance or abs(ly1 - ry1) > tolerance:
                        continue
                    if abs(bottom_y - ry1) > tolerance:
                        continue
                    bottoms = [
                        b
                        for b in self._by_y(bottom_y, tolerance)
                        if b.style == h.style
                        and b.kind in {"s", "d"}
                        and abs(min(b.x0, b.x1) - hx0) <= tolerance
                        and abs(max(b.x0, b.x1) - hx1) <= tolerance
                    ]
                    if not bottoms:
                        continue
                    bottom = bottoms[0]
                    rect = Rectangle(
                        x0=hx0,
                        y0=min(h.cy, bottom_y),
                        x1=hx1,
                        y1=max(h.cy, bottom_y),
                        style=h.style,
                        edges=(h, lv, rv, bottom),
                    )
                    found.setdefault(rect.key, rect)
                    if len(found) >= limit:
                        self.truncated = True
                        return self._dedupe_rectangles(
                            sorted(found.values(), key=lambda r: r.key),
                            dedupe_tolerance,
                        )
        return self._dedupe_rectangles(
            sorted(found.values(), key=lambda r: r.key), dedupe_tolerance
        )

    @staticmethod
    def _dedupe_rectangles(
        rectangles: Sequence[Rectangle], tolerance: float
    ) -> list[Rectangle]:
        """Collapse sub-stroke-pixel variants of the same physical footprint.

        A dashed edge is often emitted as several collinear strokes. Pairing
        different strokes produces rectangles whose coordinates differ by less
        than a stroke width. They describe one footprint, not several; keeping
        every variant would inflate candidate counts without adding evidence.
        """
        kept: list[Rectangle] = []
        for rect in rectangles:
            duplicate = False
            for existing in kept:
                if existing.style != rect.style:
                    continue
                if (
                    abs(existing.x0 - rect.x0) <= tolerance
                    and abs(existing.y0 - rect.y0) <= tolerance
                    and abs(existing.x1 - rect.x1) <= tolerance
                    and abs(existing.y1 - rect.y1) <= tolerance
                ):
                    duplicate = True
                    break
            if not duplicate:
                kept.append(rect)
        return kept

    def find_extension_tick(
        self,
        *,
        x: float,
        y: float,
        orientation: str,
        line: float,
        axis_tolerance: float = 3.0,
        perpendicular_tolerance: float = 12.0,
    ) -> Segment | None:
        """Return a real tick or perpendicular extension-line endpoint.

        ``orientation`` is ``"H"`` for a horizontal dimension line (the tick is
        a short diagonal stroke) or ``"V"`` for a vertical one. Solid
        perpendicular extension lines are accepted when their endpoint reaches
        the dimension line at the boundary.
        """
        radius = max(axis_tolerance, perpendicular_tolerance)
        for segment in self.near_point(x, y, radius):
            if segment.tick_like:
                if orientation == "H":
                    if (
                        abs(segment.cy - line) <= perpendicular_tolerance
                        and abs(segment.cx - x) <= axis_tolerance
                    ):
                        return segment
                else:
                    if (
                        abs(segment.cx - line) <= perpendicular_tolerance
                        and abs(segment.cy - y) <= axis_tolerance
                    ):
                        return segment
            if 4.0 <= segment.length <= 90.0 and segment.kind in {"s", "d"} and segment.style == "solid":
                if orientation == "H" and segment.vertical:
                    for ex, ey in ((segment.x0, segment.y0), (segment.x1, segment.y1)):
                        if abs(ex - x) <= axis_tolerance and abs(ey - line) <= perpendicular_tolerance:
                            return segment
                elif orientation == "V" and segment.horizontal:
                    for ex, ey in ((segment.x0, segment.y0), (segment.x1, segment.y1)):
                        if abs(ey - y) <= axis_tolerance and abs(ex - line) <= perpendicular_tolerance:
                            return segment
        return None

    def segment_is_rectangle_edge(self, segment: Segment, rectangle: Rectangle) -> bool:
        edge_key = (
            segment.path_index,
            segment.item_index,
            segment.kind,
            round(segment.x0, 2),
            round(segment.y0, 2),
            round(segment.x1, 2),
            round(segment.y1, 2),
        )
        return edge_key in rectangle.edge_identities()

    def segment_is_collinear_with_edge(
        self, segment: Segment, rectangle: Rectangle, tolerance: float = 1.0
    ) -> bool:
        for edge in rectangle.edges:
            if edge.horizontal and segment.horizontal:
                if abs(edge.cy - segment.cy) <= tolerance:
                    lo = max(min(edge.x0, edge.x1), min(segment.x0, segment.x1))
                    hi = min(max(edge.x0, edge.x1), max(segment.x0, segment.x1))
                    if hi - lo >= -tolerance:
                        return True
            elif edge.vertical and segment.vertical:
                if abs(edge.cx - segment.cx) <= tolerance:
                    lo = max(min(edge.y0, edge.y1), min(segment.y0, segment.y1))
                    hi = min(max(edge.y0, edge.y1), max(segment.y0, segment.y1))
                    if hi - lo >= -tolerance:
                        return True
        return False
