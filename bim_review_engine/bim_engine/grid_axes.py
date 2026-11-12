"""Read-only canonical grid-axis geometry and grid-span classification (CORE-Q10).

This module answers one narrow question for an already-persisted native run:

    Does a supported printed dimension measure the distance between two
    identified structural grid axes, or is it an inset/face/non-grid reading,
    or is the relationship not established?

It is deliberately **not** a comparison or subject-admission path. It never
writes a database row, never creates a ``visual_comparison`` or a
``visual_finding``, and never assigns a native comparison subject. Every result
carries :data:`GRID_AXIS_AUTHORITY`, an explicit non-admitting authority.

Why native grid-line geometry is required
-----------------------------------------
CORE-Q9 demonstrated that endpoint proximity to a printed axis bubble is not
enough: at ``A9``-``A10`` three scale-agreeing dimensions terminate within six
points of the same two axes (``5820`` grid-to-grid, ``5670``/``5520`` inset),
and at ``A14``-``A15`` both ``8549`` and ``8520`` do. The producer runs its
dimension-line stroke past the extension line, so the *stroke endpoints* are not
the measured boundaries either. The only affirmative authority is the native
grid line itself:

* the printed axis bubble is associated with one long native axis-aligned line;
* the line coordinate (not the text-bbox centre) is the grid axis;
* the distance between the two grid lines, converted at the declared scale, must
  agree with the printed value under a tight tolerance; and
* the dimension line must cross both grid lines.

A dimension that maps to the same two axes but does not reproduce the grid-line
separation is an inset/face reading (shorter) or an unresolved scale reading
(longer). A nearer same-pair reading that fails the grid-line test makes the
pair unresolved rather than promoting a farther reading: the nearest dimension
line outside the axis band is the drafting chain level that carries the grid
span, but it is used only as a *disambiguator*, never as proof.

Scope and limitations
---------------------
* The grid system is page-scoped. Cross-page/cross-system axis identity is
  deliberately not established in this increment (``cross_page_identity =
  not_established``); duplicate axis labels on one border are refused.
* A page with a construction such as two differently-labelled grid systems whose
  labels do not repeat cannot be distinguished from one system; the native
  crossing rule still refuses a span whose dimension line does not cross both
  lines, and the duplicate-label rule refuses the explicit fixture case.
* OCR text never participates as an axis label: labels are read from the native
  ``text_spans`` table only. A value whose exact text/bbox is not present in the
  native spans is refused.
* Rotation is handled through the existing :class:`PageCoordinateFrame`; all
  stored coordinates and line geometry stay in the unrotated CropBox frame.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from .constants import INDEX_RULE_VERSION, SCHEMA_VERSION
from .dimension_annotations import DIMENSION_ANNOTATION_VERSION
from .extraction import PageCoordinateFrame, page_frame_size, try_page_frame
from .index_store import stable_hash
from .spatial_geometry import SPATIAL_GEOMETRY_VERSION, SpatialIndex
from .v2_element_binding import (
    AXIS_LABEL_SHAPE_DIGIT,
    AXIS_LABEL_SHAPE_LETTER,
    AXIS_LABEL_SHAPE_LETTER_DIGITS,
    AxisLabel,
    NUMERIC_AXIS_FAMILY,
    canonical_axis_label,
)

#: Version of the classification rule set. A behavioural change is a new version
#: recorded in every projection so a classification is never mistaken for one
#: made under different rules.
GRID_AXIS_CLASSIFICATION_VERSION = "1.0.0"

#: Explicit non-admitting authority carried by every result.
GRID_AXIS_AUTHORITY = "read_only_classification_not_admitted"

#: Page-scoped grid system. A later slice may establish a cross-page identity
#: only after a project/drawing/building scope is independently proven.
GRID_SYSTEM_SCOPE = "page"
CROSS_PAGE_IDENTITY = "not_established"

# --- classification statuses -------------------------------------------------

STATUS_GRID_AXIS_SPAN_CONFIRMED = "grid_axis_span_confirmed"
STATUS_INSET_OR_FACE = "inset_or_face_dimension"
STATUS_NON_GRID = "non_grid_dimension"
STATUS_AMBIGUOUS_AXIS_IDENTITY = "ambiguous_axis_identity"
STATUS_AMBIGUOUS_GEOMETRY = "ambiguous_geometry"
STATUS_INSUFFICIENT_SCALE = "insufficient_scale_evidence"
STATUS_INSUFFICIENT_SCOPE = "insufficient_grid_system_scope"
STATUS_NON_NATIVE_VALUE = "non_native_value"

# --- axis observation statuses ----------------------------------------------

AXIS_CONFIRMED = "confirmed"
AXIS_LABEL_WITHOUT_LINE = "label_without_grid_line"
AXIS_AMBIGUOUS_GEOMETRY = "ambiguous_geometry"
AXIS_AMBIGUOUS_IDENTITY = "ambiguous_axis_identity"

# --- evidence-derived tolerances --------------------------------------------
#
# Every bound below is tied to an observed property of the reference collection
# or to an existing extractor rule. None is an arbitrary universal constant.

#: The CORE-Q9 verified border band (outer 4 %-12 % / 88 %-96 %). It is outside
#: the ISO sheet-zone ruler and contains the real ``A<n>`` bubbles.
AXIS_BORDER_NEAR = 0.04
AXIS_BORDER_FAR = 0.12
AXIS_BORDER_OPPOSITE_NEAR = 0.88
AXIS_BORDER_OPPOSITE_FAR = 0.96

#: Axis-bubble text size band. The real labels are 18 pt; the CORE-Q9 analysis
#: bound (10-26 pt) admits ordinary drafting sizes while excluding body text.
AXIS_LABEL_MIN_SIZE_PT = 10.0
AXIS_LABEL_MAX_SIZE_PT = 26.0

#: Maximum label-centre-to-line offset. CORE-Q9 observed a maximum of 3.2 pt;
#: 6 pt is the same analysis tolerance it used and is far below the smallest
#: verified axis spacing (>40 pt), so it cannot bridge two different axes.
AXIS_LABEL_LINE_TOL_PT = 6.0

#: Collinear stroke grouping tolerance (same value the producer's
#: ``_candidate_lines`` already uses for one line group).
AXIS_LINE_GROUP_TOL_PT = 0.75

#: A structural grid line must span a substantial part of the sheet. The real
#: dash-dot lines cover ~80 %; short extension lines and hatch strokes are far
#: below 35 %.
AXIS_LINE_MIN_EXTENT_RATIO = 0.35

#: A grid line must begin near the bubble it labels. The real gap is 6.8 pt at an
#: 18 pt label; the fixture layout gap is 19-21 pt. This bound stops a long wall
#: line 100+ pt inside the drawing from being associated with a border bubble.
AXIS_LINE_REACH_PT = 22.0
AXIS_LINE_REACH_SIZE_FACTOR = 1.5

#: The grid-line separation must reproduce the printed value much more tightly
#: than the general 2 % scale-agreement rule. On the four independently verified
#: repeats the grid-line-derived value agrees to 0.011 %; the smallest excluded
#: inset difference is 0.35 %, and the larger ones are 2.7 %-5.4 %. A 0.1 %
#: bound therefore separates every verified positive from every different-value
#: negative while staying well above the observed coordinate precision.
GRID_SPAN_VALUE_TOLERANCE = 0.001

#: A dimension line is the nearest chain level outside the axis band only when
#: it is actually nearer. Ties within this distance are unresolved, not ordered.
GRID_SPAN_LEVEL_TIE_PT = 0.5

#: A family must have at least two distinct labels on one border before it is a
#: grid system (CORE-Q9 family-consistency rule); a lone printed ``A8`` is not a
#: grid.
MIN_AXIS_FAMILY_LABELS = 2


def _float(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


@dataclass(frozen=True)
class NativeTextSpan:
    """One persisted native text span (stored CropBox frame)."""

    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    size: float

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2.0

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2.0

    @property
    def bbox(self) -> tuple[float, float, float, float]:
        return (self.x0, self.y0, self.x1, self.y1)


@dataclass(frozen=True)
class GridLine:
    """One long native axis-aligned line (stored CropBox frame)."""

    orientation: str  # "vertical" | "horizontal"
    coordinate: float
    lo: float
    hi: float
    extent_pt: float
    segment_count: int
    segment_kinds: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "orientation": self.orientation,
            "coordinate": round(self.coordinate, 3),
            "extent_pt": [round(self.lo, 3), round(self.hi, 3)],
            "coverage_pt": round(self.extent_pt, 3),
            "segment_count": self.segment_count,
            "segment_kinds": list(self.segment_kinds),
        }


@dataclass
class AxisObservation:
    """One printed axis label and the native line it is associated with."""

    axis: AxisLabel
    edge: str  # displayed top | bottom | left | right
    stored_bbox: tuple[float, float, float, float]
    stored_center: tuple[float, float]
    display_center: tuple[float, float]
    line_orientation: str  # stored "vertical" | "horizontal"
    normal_coordinate: float
    status: str
    line: GridLine | None = None
    reasons: tuple[str, ...] = ()
    competing_labels: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "label": self.axis.label,
            "family": self.axis.family,
            "ordinal": self.axis.ordinal,
            "printed": self.axis.printed,
            "shape": self.axis.shape,
            "edge": self.edge,
            "line_orientation": self.line_orientation,
            "stored_bbox": [round(value, 3) for value in self.stored_bbox],
            "stored_center": [round(value, 3) for value in self.stored_center],
            "display_center": [round(value, 3) for value in self.display_center],
            "status": self.status,
            "reason": "; ".join(self.reasons) if self.reasons else None,
            "competing_labels": list(self.competing_labels),
            "grid_line": self.line.to_dict() if self.line is not None else None,
            "authority": GRID_AXIS_AUTHORITY,
        }
        return payload


@dataclass
class GridAnnotation:
    """One supported dimension annotation considered by the classifier."""

    annotation_key: str
    printed_text: str
    printed_value: float
    display_orientation: str
    stored_orientation: str
    dimension_line: float
    boundary0: float
    boundary1: float
    view_key: str | None
    scale_denominator: int | None
    scale_agreement: bool
    unit: str
    native_value: bool
    text_bbox: tuple[float, float, float, float] | None

    axis_a: AxisObservation | None = None
    axis_b: AxisObservation | None = None
    grid_line_span_pt: float | None = None
    grid_line_span_mm: float | None = None
    grid_relative_error: float | None = None
    endpoint_offsets_pt: tuple[float, float] | None = None
    band_distance_pt: float | None = None
    status: str = STATUS_NON_GRID
    role: str | None = None
    reasons: tuple[str, ...] = ()

    def pair(self) -> tuple[str, str] | None:
        if self.axis_a is None or self.axis_b is None:
            return None
        return tuple(sorted((self.axis_a.axis.label, self.axis_b.axis.label)))

    def pair_identity(self, grid_system_id: str) -> str | None:
        pair = self.pair()
        if pair is None:
            return None
        return stable_hash(
            "grid-axis-pair-v1",
            grid_system_id,
            self.display_orientation,
            pair[0],
            pair[1],
        )

    def to_dict(self, grid_system_id: str) -> dict[str, Any]:
        pair = self.pair()
        payload: dict[str, Any] = {
            "annotation_key": self.annotation_key,
            "printed_text": self.printed_text,
            "printed_value": self.printed_value,
            "orientation": self.display_orientation,
            "stored_orientation": self.stored_orientation,
            "dimension_line": round(self.dimension_line, 3),
            "boundaries": [round(self.boundary0, 3), round(self.boundary1, 3)],
            "view_key": self.view_key,
            "status": self.status,
            "role": self.role,
            "reason": "; ".join(self.reasons) if self.reasons else None,
            "axis_pair": list(pair) if pair else None,
            "axis_pair_identity": self.pair_identity(grid_system_id),
            "grid_system_id": grid_system_id,
            "grid_system_scope": GRID_SYSTEM_SCOPE,
            "cross_page_identity": CROSS_PAGE_IDENTITY,
            "grid_line_span_pt": (
                round(self.grid_line_span_pt, 3)
                if self.grid_line_span_pt is not None
                else None
            ),
            "grid_line_span_mm": (
                round(self.grid_line_span_mm, 3)
                if self.grid_line_span_mm is not None
                else None
            ),
            "grid_relative_error": (
                round(self.grid_relative_error, 8)
                if self.grid_relative_error is not None
                else None
            ),
            "endpoint_offsets_pt": (
                [round(value, 3) for value in self.endpoint_offsets_pt]
                if self.endpoint_offsets_pt is not None
                else None
            ),
            "band_distance_pt": (
                round(self.band_distance_pt, 3)
                if self.band_distance_pt is not None
                else None
            ),
            "scale_denominator": self.scale_denominator,
            "scale_agreement": self.scale_agreement,
            "unit": self.unit,
            "native_value": self.native_value,
            "text_bbox": (
                [round(value, 3) for value in self.text_bbox]
                if self.text_bbox is not None
                else None
            ),
            "axis_a": self.axis_a.to_dict() if self.axis_a is not None else None,
            "axis_b": self.axis_b.to_dict() if self.axis_b is not None else None,
            "authority": GRID_AXIS_AUTHORITY,
        }
        return payload


@dataclass(frozen=True)
class PageClassification:
    """The complete read-only classification projection for one page."""

    page_uid: str
    status: str
    frame: PageCoordinateFrame | None
    grid_system_id: str
    axes: tuple[AxisObservation, ...]
    annotations: tuple[GridAnnotation, ...]
    reasons: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        counts: dict[str, int] = {}
        for annotation in self.annotations:
            counts[annotation.status] = counts.get(annotation.status, 0) + 1
        unique_pairs = {
            (annotation.display_orientation, annotation.axis_a.edge if annotation.axis_a else None, annotation.pair())
            for annotation in self.annotations
            if annotation.status == STATUS_GRID_AXIS_SPAN_CONFIRMED
            and annotation.role == "primary"
        }
        return {
            "page_uid": self.page_uid,
            "status": self.status,
            "grid_system_id": self.grid_system_id,
            "grid_system_scope": GRID_SYSTEM_SCOPE,
            "cross_page_identity": CROSS_PAGE_IDENTITY,
            "reason": "; ".join(self.reasons) if self.reasons else None,
            "coordinate_frame": {
                "name": "cropbox_unrotated",
                "width_pt": round(self.frame.width, 3) if self.frame else None,
                "height_pt": round(self.frame.height, 3) if self.frame else None,
                "rotation": self.frame.rotation if self.frame else None,
            },
            "axes": [axis.to_dict() for axis in self.axes],
            "classifications": [
                annotation.to_dict(self.grid_system_id)
                for annotation in self.annotations
            ],
            "summary": {
                "axis_observations": len(self.axes),
                "confirmed_axes": sum(1 for axis in self.axes if axis.status == AXIS_CONFIRMED),
                "labels_without_grid_line": sum(
                    1 for axis in self.axes if axis.status == AXIS_LABEL_WITHOUT_LINE
                ),
                "ambiguous_axes": sum(
                    1
                    for axis in self.axes
                    if axis.status in (AXIS_AMBIGUOUS_GEOMETRY, AXIS_AMBIGUOUS_IDENTITY)
                ),
                "annotations_considered": len(self.annotations),
                "by_status": dict(sorted(counts.items())),
                "unique_confirmed_axis_pairs": len(unique_pairs),
            },
        }


def _family_key(axis: AxisLabel) -> str:
    """Family grouping key used only for consistency and duplicate detection.

    All single letters form one family (the existing ``A``..``H`` convention)
    and all single digits form another (``1``..``9``); a multi-character family
    groups by its printed letters (``A8``/``A9`` -> ``L:A``).
    """
    if axis.shape == AXIS_LABEL_SHAPE_LETTER_DIGITS:
        return f"L:{axis.family}"
    if axis.shape == AXIS_LABEL_SHAPE_LETTER:
        return "L:"
    if axis.shape == AXIS_LABEL_SHAPE_DIGIT:
        return "N:"
    return f"?:{axis.family}"


def _text_spans(db: Any, page_uid: str) -> list[NativeTextSpan]:
    out: list[NativeTextSpan] = []
    for row in db.conn.execute(
        "SELECT text, x0, y0, x1, y1, size FROM text_spans WHERE page_uid=?",
        (page_uid,),
    ):
        x0, y0, x1, y1, size = (
            _float(row["x0"]),
            _float(row["y0"]),
            _float(row["x1"]),
            _float(row["y1"]),
            _float(row["size"]),
        )
        if None in (x0, y0, x1, y1, size):
            continue
        out.append(
            NativeTextSpan(
                text=str(row["text"] or ""),
                x0=float(x0),
                y0=float(y0),
                x1=float(x1),
                y1=float(y1),
                size=float(size),
            )
        )
    out.sort(key=lambda s: (round(s.y0, 6), round(s.x0, 6), s.text))
    return out


def _build_grid_lines(
    index: SpatialIndex, orientation: str, page_extent: float
) -> tuple[GridLine, ...]:
    """Merge collinear axis-aligned strokes into long structural grid lines."""
    raw: list[tuple[float, float, float, str]] = []
    for segment in index.segments:
        if segment.kind not in {"s", "d"}:
            continue
        if orientation == "vertical":
            if not segment.vertical:
                continue
            coordinate = (segment.x0 + segment.x1) / 2.0
            lo, hi = sorted((segment.y0, segment.y1))
        else:
            if not segment.horizontal:
                continue
            coordinate = (segment.y0 + segment.y1) / 2.0
            lo, hi = sorted((segment.x0, segment.x1))
        if hi - lo < 2.0:
            continue
        raw.append((round(coordinate, 6), lo, hi, segment.kind))

    # Deterministic order first: storage/order variation must not change groups.
    raw.sort(key=lambda item: (item[0], item[1], item[2], item[3]))

    clusters: list[dict[str, Any]] = []
    for coordinate, lo, hi, kind in raw:
        if clusters and abs(coordinate - clusters[-1]["coordinate"]) <= AXIS_LINE_GROUP_TOL_PT:
            clusters[-1]["items"].append((coordinate, lo, hi))
            clusters[-1]["kinds"].add(kind)
        else:
            clusters.append(
                {
                    "coordinate": coordinate,
                    "items": [(coordinate, lo, hi)],
                    "kinds": {kind},
                }
            )

    out: list[GridLine] = []
    for cluster in clusters:
        # The cluster may contain a short extension tick drawn a fraction of a
        # point beside the real grid line. The authority is the longest stroke
        # in the cluster, never the first-sorted (short) artefact.
        longest = max(
            cluster["items"], key=lambda item: (item[2] - item[1], -item[0])
        )
        coordinate = float(longest[0])
        intervals = sorted((item[1], item[2]) for item in cluster["items"])
        merged: list[tuple[float, float]] = []
        for lo, hi in intervals:
            if merged and lo <= merged[-1][1] + 0.5:
                merged[-1] = (merged[-1][0], max(merged[-1][1], hi))
            else:
                merged.append((lo, hi))
        lo = min(item[0] for item in merged)
        hi = max(item[1] for item in merged)
        extent = hi - lo
        if extent < AXIS_LINE_MIN_EXTENT_RATIO * page_extent:
            continue
        out.append(
            GridLine(
                orientation=orientation,
                coordinate=coordinate,
                lo=float(lo),
                hi=float(hi),
                extent_pt=float(extent),
                segment_count=len(cluster["items"]),
                segment_kinds=tuple(sorted(cluster["kinds"])),
            )
        )
    out.sort(key=lambda line: (line.coordinate, line.lo, line.hi))
    return tuple(out)


def _label_candidates(
    span: NativeTextSpan,
    axis: AxisLabel,
    edge: str,
    frame: PageCoordinateFrame,
    lines_by_orientation: Mapping[str, Sequence[GridLine]],
) -> tuple[str, float, list[GridLine]]:
    """Return ``(stored line orientation, label normal coordinate, candidates)``."""
    display_line_orientation = "V" if edge in ("top", "bottom") else "H"
    stored_display_orientation = frame.stored_orientation(display_line_orientation)
    line_orientation = (
        "vertical" if stored_display_orientation == "V" else "horizontal"
    )
    normal = span.cx if line_orientation == "vertical" else span.cy
    reach = max(AXIS_LINE_REACH_PT, AXIS_LINE_REACH_SIZE_FACTOR * span.size)
    candidates: list[GridLine] = []
    for line in lines_by_orientation.get(line_orientation, ()):
        if abs(line.coordinate - normal) > AXIS_LABEL_LINE_TOL_PT:
            continue
        if line_orientation == "vertical":
            near = line.lo <= span.y1 + reach and line.hi >= span.y0 - reach
        else:
            near = line.lo <= span.x1 + reach and line.hi >= span.x0 - reach
        if near:
            candidates.append(line)
    return line_orientation, normal, candidates


def _axis_observations(
    spans: Sequence[NativeTextSpan],
    frame: PageCoordinateFrame,
    lines_by_orientation: Mapping[str, Sequence[GridLine]],
) -> tuple[AxisObservation, ...]:
    display_width = frame.display_width
    display_height = frame.display_height
    raw: list[AxisObservation] = []
    for span in spans:
        axis = canonical_axis_label(span.text)
        if axis is None:
            continue
        if not (
            AXIS_LABEL_MIN_SIZE_PT
            <= span.size
            <= AXIS_LABEL_MAX_SIZE_PT
        ):
            continue
        display_x, display_y = frame.to_display_point(span.cx, span.cy)
        edges: list[str] = []
        if AXIS_BORDER_NEAR * display_height <= display_y <= AXIS_BORDER_FAR * display_height:
            edges.append("top")
        if (
            AXIS_BORDER_OPPOSITE_NEAR * display_height
            <= display_y
            <= AXIS_BORDER_OPPOSITE_FAR * display_height
        ):
            edges.append("bottom")
        if AXIS_BORDER_NEAR * display_width <= display_x <= AXIS_BORDER_FAR * display_width:
            edges.append("left")
        if (
            AXIS_BORDER_OPPOSITE_NEAR * display_width
            <= display_x
            <= AXIS_BORDER_OPPOSITE_FAR * display_width
        ):
            edges.append("right")
        if not edges:
            # A label outside every border band is not a grid-axis label.
            continue
        # A bubble near a sheet corner can fall inside two border bands. The
        # affirmative evidence is which border yields exactly one long native
        # line for that label; a corner that yields a unique line on more than
        # one border is genuinely ambiguous.
        evaluations: list[tuple[str, str, float, list[GridLine]]] = []
        for edge in edges:
            line_orientation, normal, candidates = _label_candidates(
                span, axis, edge, frame, lines_by_orientation
            )
            evaluations.append((edge, line_orientation, normal, candidates))
        unique_edges = [item for item in evaluations if len(item[3]) == 1]
        if len(unique_edges) == 1:
            edge, line_orientation, normal, candidates = unique_edges[0]
            status = AXIS_CONFIRMED
            line = candidates[0]
            reasons: tuple[str, ...] = ()
        else:
            # Prefer a border with no line (a truthful label_without_grid_line)
            # over one with several; otherwise the label is geometrically
            # ambiguous.
            priority = {"top": 0, "bottom": 1, "left": 2, "right": 3}
            evaluations.sort(key=lambda item: (len(item[3]), priority[item[0]]))
            edge, line_orientation, normal, candidates = evaluations[0]
            line = None
            if len(unique_edges) > 1:
                status = AXIS_AMBIGUOUS_GEOMETRY
                reasons = (
                    "the label lies in more than one border band and more than "
                    "one border carries a unique long line; the axis orientation "
                    "is ambiguous",
                )
            elif not candidates:
                status = AXIS_LABEL_WITHOUT_LINE
                reasons = (
                    "no long native axis-aligned line is associated with this "
                    "label",
                )
            else:
                status = AXIS_AMBIGUOUS_GEOMETRY
                reasons = (
                    "more than one long native line is compatible with this "
                    "label; the grid line is ambiguous",
                )
        raw.append(
            AxisObservation(
                axis=axis,
                edge=edge,
                stored_bbox=span.bbox,
                stored_center=(span.cx, span.cy),
                display_center=(display_x, display_y),
                line_orientation=line_orientation,
                normal_coordinate=normal,
                status=status,
                line=line,
                reasons=reasons,
                competing_labels=(),
            )
        )

    # Family consistency: at least two distinct labels on the same border.
    families: dict[tuple[str, str], list[AxisObservation]] = {}
    for observation in raw:
        families.setdefault(
            (observation.edge, _family_key(observation.axis)), []
        ).append(observation)
    kept: list[AxisObservation] = []
    for (_edge, _family), observations in families.items():
        if len({item.axis.label for item in observations}) < MIN_AXIS_FAMILY_LABELS:
            continue
        kept.extend(observations)

    # Deterministic order.
    kept.sort(
        key=lambda item: (
            item.edge,
            _family_key(item.axis),
            item.axis.label,
            round(item.stored_center[0], 6),
            round(item.stored_center[1], 6),
            item.axis.printed,
        )
    )

    # Competing/duplicate printed labels on one border are an unresolved
    # identity: two grid systems, a repeated bubble or an overlapping label.
    duplicate_labels: dict[tuple[str, str, str], int] = {}
    for observation in kept:
        key = (observation.edge, _family_key(observation.axis), observation.axis.label)
        duplicate_labels[key] = duplicate_labels.get(key, 0) + 1
    for observation in kept:
        key = (observation.edge, _family_key(observation.axis), observation.axis.label)
        if duplicate_labels[key] > 1:
            observation.status = AXIS_AMBIGUOUS_IDENTITY
            observation.reasons = (
                "the printed axis label appears more than once on this border; "
                "the grid-system identity is unresolved",
            )
        elif observation.status == AXIS_CONFIRMED:
            observation.reasons = ()
        elif observation.status == AXIS_AMBIGUOUS_GEOMETRY:
            observation.reasons = (
                "more than one long native line is compatible with this label; "
                "the grid line is ambiguous",
            )
        else:
            observation.reasons = (
                "no long native axis-aligned line is associated with this label",
            )

    # Two different labels resolving to the same native line are not a unique
    # axis pair (for example overlapping bubbles or two systems).
    by_line: dict[tuple[str, float], list[AxisObservation]] = {}
    for observation in kept:
        if observation.status != AXIS_CONFIRMED or observation.line is None:
            continue
        key = (
            observation.line.orientation,
            round(observation.line.coordinate, 3),
        )
        by_line.setdefault(key, []).append(observation)
    for observations in by_line.values():
        distinct = {item.axis.label for item in observations}
        if len(distinct) > 1:
            for item in observations:
                item.status = AXIS_AMBIGUOUS_IDENTITY
                item.reasons = (
                    "several different printed labels resolve to one native grid "
                    "line; the axis identity is ambiguous",
                )
                item.competing_labels = tuple(sorted(distinct - {item.axis.label}))
    return tuple(kept)


def _annotation_rows(db: Any, run_id: str, page_uid: str) -> list[Mapping[str, Any]]:
    rows = list(
        db.conn.execute(
            "SELECT annotation_key, printed_text, printed_value, orientation, "
            "text_bbox_json, dimension_line, boundary0, boundary1, "
            "declared_scale_denominator, scale_agreement, view_key, evidence_json "
            "FROM dimension_annotations "
            "WHERE run_id=? AND page_uid=? AND status='supported' "
            "ORDER BY annotation_key",
            (run_id, page_uid),
        )
    )
    return rows


def _native_value_present(
    printed_text: str,
    text_bbox: tuple[float, float, float, float] | None,
    spans: Sequence[NativeTextSpan],
) -> bool:
    if text_bbox is None:
        return False
    text = printed_text.strip()
    if not text:
        return False
    for span in spans:
        if span.text.strip() != text:
            continue
        if all(abs(a - b) <= 1.0 for a, b in zip(span.bbox, text_bbox)):
            return True
    return False


def _parse_bbox(value: Any) -> tuple[float, float, float, float] | None:
    try:
        parsed = json.loads(value) if isinstance(value, str) else value
    except (TypeError, ValueError, json.JSONDecodeError):
        return None
    if not isinstance(parsed, (list, tuple)) or len(parsed) != 4:
        return None
    numbers = [_float(item) for item in parsed]
    if any(item is None for item in numbers):
        return None
    return tuple(float(item) for item in numbers)  # type: ignore[arg-type]


def _axis_match_coordinate(axis: AxisObservation) -> float:
    """The authoritative coordinate for endpoint matching.

    A confirmed native grid line is the authority. The label centre is only a
    fallback for a label whose line is missing or ambiguous (which is then
    refused anyway).
    """
    return axis.line.coordinate if axis.line is not None else axis.normal_coordinate


def _axes_for_boundary(
    boundary: float,
    axes: Sequence[AxisObservation],
    *,
    span_display_orientation: str,
) -> list[AxisObservation]:
    if span_display_orientation == "H":
        pool = [axis for axis in axes if axis.edge in ("top", "bottom")]
    else:
        pool = [axis for axis in axes if axis.edge in ("left", "right")]
    return [
        axis
        for axis in pool
        if abs(_axis_match_coordinate(axis) - boundary)
        <= AXIS_LABEL_LINE_TOL_PT
    ]


def _resolve_axes(
    boundary: float,
    axes: Sequence[AxisObservation],
    *,
    span_display_orientation: str,
) -> tuple[AxisObservation | None, list[AxisObservation]]:
    matches = _axes_for_boundary(
        boundary, axes, span_display_orientation=span_display_orientation
    )
    return (matches[0] if len(matches) == 1 else None), matches


def _band_coordinate(
    axis_a: AxisObservation, axis_b: AxisObservation, stored_orientation: str
) -> float:
    if stored_orientation == "H":
        return (axis_a.stored_center[1] + axis_b.stored_center[1]) / 2.0
    return (axis_a.stored_center[0] + axis_b.stored_center[0]) / 2.0


def _crosses(
    axis: AxisObservation, dimension_line: float
) -> bool:
    line = axis.line
    if line is None:
        return False
    return line.lo - 0.5 <= dimension_line <= line.hi + 0.5


def classify_page_grid_axes(
    db: Any,
    run_id: str,
    page_uid: str,
    *,
    page_row: Mapping[str, Any] | None = None,
    geometry_items: Sequence[Mapping[str, Any]] | None = None,
    spatial_index: SpatialIndex | None = None,
) -> PageClassification:
    """Classify one page's supported dimensions against native grid axes.

    The function is read-only: it issues ``SELECT`` statements only. A caller that
    already decoded the page geometry may pass it as ``geometry_items`` so the
    indexing path still decodes geometry only once per page. A caller that also
    built a ``SpatialIndex`` (for another per-page subject pass) may pass it as
    ``spatial_index`` so the page's geometry is indexed only once.
    """
    if page_row is None:
        page_row = db.conn.execute(
            "SELECT * FROM pages WHERE page_uid=?", (page_uid,)
        ).fetchone()
    grid_system_id = stable_hash("grid-system-page-v1", run_id, page_uid)
    if page_row is None:
        return PageClassification(
            page_uid=page_uid,
            status="page_not_found",
            frame=None,
            grid_system_id=grid_system_id,
            axes=(),
            annotations=(),
            reasons=("the page row does not exist",),
        )

    rotation = int(page_row["rotation"] or 0)
    # ``page_frame_size`` returns (width, height) in the stored CropBox frame;
    # do not use the displayed width/height columns.
    width, height = page_frame_size(page_row)
    frame = try_page_frame(width, height, rotation)
    if frame is None:
        return PageClassification(
            page_uid=page_uid,
            status="unsupported_rotation",
            frame=None,
            grid_system_id=grid_system_id,
            axes=(),
            annotations=(),
            reasons=(
                f"page rotation {rotation!r} is not a supported coordinate frame",
            ),
        )
    if width <= 0 or height <= 0:
        return PageClassification(
            page_uid=page_uid,
            status="invalid_page_frame",
            frame=frame,
            grid_system_id=grid_system_id,
            axes=(),
            annotations=(),
            reasons=("the page has no positive stored frame",),
        )

    if geometry_items is not None:
        geometry = geometry_items
    else:
        geometry = (
            db.get_page_geometry(page_uid)
            if hasattr(db, "get_page_geometry")
            else ()
        )
    if not geometry:
        return PageClassification(
            page_uid=page_uid,
            status="no_native_geometry",
            frame=frame,
            grid_system_id=grid_system_id,
            axes=(),
            annotations=(),
            reasons=("no native vector geometry is preserved for this page",),
        )

    index = spatial_index if spatial_index is not None else SpatialIndex(geometry)
    lines_by_orientation = {
        "vertical": _build_grid_lines(index, "vertical", height),
        "horizontal": _build_grid_lines(index, "horizontal", width),
    }
    spans = _text_spans(db, page_uid)
    axes = _axis_observations(spans, frame, lines_by_orientation)

    annotations: list[GridAnnotation] = []
    for row in _annotation_rows(db, run_id, page_uid):
        try:
            printed_value = float(row["printed_value"])
            dimension_line = float(row["dimension_line"])
            boundary0 = float(row["boundary0"])
            boundary1 = float(row["boundary1"])
        except (TypeError, ValueError):
            continue
        display_orientation = str(row["orientation"] or "").upper()
        if display_orientation not in {"H", "V"}:
            continue
        stored_orientation = frame.stored_orientation(display_orientation)
        evidence: Mapping[str, Any] = {}
        try:
            parsed = json.loads(row["evidence_json"] or "{}")
            if isinstance(parsed, Mapping):
                evidence = parsed
        except (TypeError, ValueError, json.JSONDecodeError):
            evidence = {}
        text_bbox = _parse_bbox(row["text_bbox_json"])
        printed_text = str(row["printed_text"] or "").strip()
        native_value = _native_value_present(printed_text, text_bbox, spans)
        unit = str(evidence.get("unit") or "")
        scale_agreement = bool(row["scale_agreement"])
        denominator_raw = row["declared_scale_denominator"]
        try:
            scale_denominator = (
                int(denominator_raw) if denominator_raw is not None else None
            )
        except (TypeError, ValueError):
            scale_denominator = None
        annotation = GridAnnotation(
            annotation_key=str(row["annotation_key"]),
            printed_text=printed_text,
            printed_value=printed_value,
            display_orientation=display_orientation,
            stored_orientation=stored_orientation,
            dimension_line=dimension_line,
            boundary0=boundary0,
            boundary1=boundary1,
            view_key=str(row["view_key"]) if row["view_key"] else None,
            scale_denominator=scale_denominator,
            scale_agreement=scale_agreement,
            unit=unit,
            native_value=native_value,
            text_bbox=text_bbox,
        )

        if not native_value:
            annotation.status = STATUS_NON_NATIVE_VALUE
            annotation.reasons = (
                "the printed value is not an exact native text span at the "
                "recorded bounding box; an OCR/fused value has no native authority "
                "for a grid classification",
            )
            annotations.append(annotation)
            continue

        # Map the two measured boundaries to axes. The boundaries are stored
        # frame; the display orientation only selects which border bands apply.
        axis_a, matches_a = _resolve_axes(
            boundary0, axes, span_display_orientation=display_orientation
        )
        axis_b, matches_b = _resolve_axes(
            boundary1, axes, span_display_orientation=display_orientation
        )
        if len(matches_a) > 1 or len(matches_b) > 1:
            annotation.status = STATUS_AMBIGUOUS_AXIS_IDENTITY
            annotation.reasons = (
                "more than one printed axis is compatible with a measured "
                "endpoint; the axis identity is ambiguous",
            )
            annotations.append(annotation)
            continue
        if axis_a is None or axis_b is None:
            annotation.status = STATUS_NON_GRID
            annotation.reasons = (
                "at least one measured endpoint is not adjacent to a printed "
                "grid-axis label; this is not a grid-axis span",
            )
            annotations.append(annotation)
            continue
        annotation.axis_a = axis_a
        annotation.axis_b = axis_b
        if (
            axis_a.axis.label == axis_b.axis.label
            or axis_a.edge != axis_b.edge
            or _family_key(axis_a.axis) != _family_key(axis_b.axis)
        ):
            annotation.status = STATUS_AMBIGUOUS_AXIS_IDENTITY
            annotation.reasons = (
                "the two endpoints do not resolve to two distinct labels of one "
                "axis family on one border",
            )
            annotations.append(annotation)
            continue
        if axis_a.status != AXIS_CONFIRMED or axis_b.status != AXIS_CONFIRMED:
            statuses = {axis_a.status, axis_b.status}
            if AXIS_AMBIGUOUS_IDENTITY in statuses:
                annotation.status = STATUS_AMBIGUOUS_AXIS_IDENTITY
                annotation.reasons = (
                    "an associated axis label has no unique grid-axis identity",
                )
            elif AXIS_AMBIGUOUS_GEOMETRY in statuses:
                annotation.status = STATUS_AMBIGUOUS_GEOMETRY
                annotation.reasons = (
                    "an associated axis label has no unique native grid line",
                )
            else:
                annotation.status = STATUS_INSUFFICIENT_SCOPE
                annotation.reasons = (
                    "an associated axis label has no native grid line; the grid "
                    "system scope is not established",
                )
            annotations.append(annotation)
            continue
        if not _crosses(axis_a, dimension_line) or not _crosses(
            axis_b, dimension_line
        ):
            annotation.status = STATUS_AMBIGUOUS_GEOMETRY
            annotation.reasons = (
                "the dimension line does not cross both native grid lines; the "
                "measured relationship is not established",
            )
            annotations.append(annotation)
            continue
        if (
            scale_denominator is None
            or not (5 <= scale_denominator <= 500)
            or not scale_agreement
            or unit != "mm"
        ):
            annotation.status = STATUS_INSUFFICIENT_SCALE
            annotation.reasons = (
                "a declared millimetre scale that agrees with the drawn span is "
                "required before a grid separation can be measured",
            )
            annotations.append(annotation)
            continue

        line_a = axis_a.line
        line_b = axis_b.line
        if line_a is None or line_b is None:
            annotation.status = STATUS_AMBIGUOUS_GEOMETRY
            annotation.reasons = (
                "a confirmed axis has no native grid-line coordinate",
            )
            annotations.append(annotation)
            continue
        grid_span_pt = abs(line_b.coordinate - line_a.coordinate)
        grid_span_mm = grid_span_pt * (25.4 / 72.0) * scale_denominator
        relative_error = abs(grid_span_mm - printed_value) / max(printed_value, 1.0)
        annotation.grid_line_span_pt = grid_span_pt
        annotation.grid_line_span_mm = grid_span_mm
        annotation.grid_relative_error = relative_error
        annotation.endpoint_offsets_pt = (
            abs(line_a.coordinate - boundary0),
            abs(line_b.coordinate - boundary1),
        )
        annotation.band_distance_pt = abs(
            dimension_line - _band_coordinate(axis_a, axis_b, stored_orientation)
        )
        # The final status is assigned per axis pair below; start unresolved.
        annotation.status = STATUS_NON_GRID
        annotations.append(annotation)

    # Group pair candidates and apply the chain-level disambiguation. The
    # nearest dimension line outside the axis band is the drafting level that
    # carries a grid span; it is used only after the independent grid-line
    # separation has been measured, never as a substitute for it.
    groups: dict[tuple, list[GridAnnotation]] = {}
    for annotation in annotations:
        pair = annotation.pair()
        if pair is None:
            continue
        if annotation.grid_line_span_mm is None or annotation.axis_a is None:
            continue
        key = (
            annotation.display_orientation,
            annotation.axis_a.edge,
            _family_key(annotation.axis_a.axis),
            pair,
        )
        groups.setdefault(key, []).append(annotation)

    for items in groups.values():
        items.sort(
            key=lambda item: (
                item.band_distance_pt if item.band_distance_pt is not None else math.inf,
                item.dimension_line,
                item.printed_value,
                item.annotation_key,
            )
        )
        nearest = items[0]
        nearest_distance = (
            nearest.band_distance_pt
            if nearest.band_distance_pt is not None
            else math.inf
        )
        tied = [
            item
            for item in items
            if item.band_distance_pt is not None
            and abs(item.band_distance_pt - nearest_distance)
            <= GRID_SPAN_LEVEL_TIE_PT
        ]
        tied_values = {round(item.printed_value, 3) for item in tied}

        if len(tied_values) > 1:
            # Two different readings claim the same drafting level. Do not let
            # the tie promote either one.
            for item in items:
                relative_error = item.grid_relative_error
                grid_mm = item.grid_line_span_mm
                if relative_error is None or grid_mm is None:
                    continue
                if relative_error <= GRID_SPAN_VALUE_TOLERANCE:
                    item.status = STATUS_AMBIGUOUS_GEOMETRY
                    item.role = "ambiguous_level"
                    item.reasons = (
                        "two different printed values occupy the same nearest "
                        "dimension level for this axis pair",
                    )
                elif item.printed_value < grid_mm:
                    item.status = STATUS_INSET_OR_FACE
                    item.role = "shorter_than_grid"
                    item.reasons = (
                        "the printed value is shorter than the native grid-line "
                        "separation; this is an inset/face reading",
                    )
                else:
                    item.status = STATUS_INSUFFICIENT_SCALE
                    item.role = "longer_than_grid"
                    item.reasons = (
                        "the printed value is longer than the native grid-line "
                        "separation; the scale relationship is unresolved",
                    )
            continue

        if nearest.grid_relative_error is not None and (
            nearest.grid_relative_error <= GRID_SPAN_VALUE_TOLERANCE
        ):
            for index, item in enumerate(items):
                relative_error = item.grid_relative_error
                grid_mm = item.grid_line_span_mm
                if relative_error is None or grid_mm is None:
                    continue
                if relative_error <= GRID_SPAN_VALUE_TOLERANCE:
                    item.status = STATUS_GRID_AXIS_SPAN_CONFIRMED
                    item.role = "primary" if index == 0 else "duplicate"
                    if index == 0:
                        item.reasons = (
                            "both measured boundaries map to two distinct native "
                            "grid lines, the dimension line crosses both, and the "
                            "grid-line separation reproduces the printed value at "
                            "the declared scale",
                        )
                    else:
                        item.reasons = (
                            "the same axis pair and printed value also occurs at a "
                            "farther chain level; this is the same grid span, not a "
                            "second identity",
                        )
                elif item.printed_value < item.grid_line_span_mm:
                    item.status = STATUS_INSET_OR_FACE
                    item.role = "shorter_than_grid"
                    item.reasons = (
                        "the printed value is shorter than the native grid-line "
                        "separation; this is an inset/face reading",
                    )
                else:
                    item.status = STATUS_INSUFFICIENT_SCALE
                    item.role = "longer_than_grid"
                    item.reasons = (
                        "the printed value is longer than the native grid-line "
                        "separation; the scale relationship is unresolved",
                    )
        else:
            # The nearest same-pair reading does not reproduce the grid
            # separation. A farther matching reading cannot be promoted while a
            # nearer reading contradicts it; the pair stays unresolved.
            for item in items:
                relative_error = item.grid_relative_error
                grid_mm = item.grid_line_span_mm
                if relative_error is None or grid_mm is None:
                    continue
                if relative_error <= GRID_SPAN_VALUE_TOLERANCE:
                    item.status = STATUS_AMBIGUOUS_GEOMETRY
                    item.role = "not_nearest"
                    item.reasons = (
                        "this reading reproduces the native grid-line separation, "
                        "but a nearer same-pair reading does not; the grid span is "
                        "not resolved",
                    )
                elif item.printed_value < item.grid_line_span_mm:
                    item.status = STATUS_INSET_OR_FACE
                    item.role = "shorter_than_grid"
                    item.reasons = (
                        "the printed value is shorter than the native grid-line "
                        "separation; this is an inset/face reading",
                    )
                else:
                    item.status = STATUS_INSUFFICIENT_SCALE
                    item.role = "longer_than_grid"
                    item.reasons = (
                        "the nearest same-pair reading is longer than the native "
                        "grid-line separation; the scale relationship is unresolved",
                    )

    annotations.sort(
        key=lambda item: (
            item.display_orientation,
            item.axis_a.edge if item.axis_a is not None else "",
            item.pair() or ("", ""),
            item.role or "",
            item.dimension_line,
            item.annotation_key,
        )
    )
    return PageClassification(
        page_uid=page_uid,
        status="classified" if axes else "no_grid_axes",
        frame=frame,
        grid_system_id=grid_system_id,
        axes=axes,
        annotations=tuple(annotations),
        reasons=() if axes else ("no printed axis-label family was established",),
    )


def classify_run_grid_axes(db: Any, run_id: str) -> dict[str, Any]:
    """Classify every page of one run (read-only) into a JSON-ready projection."""
    pages = list(
        db.conn.execute(
            "SELECT rp.page_uid, rp.page_index, rf.run_file_id "
            "FROM run_pages rp JOIN run_files rf ON rf.run_file_id=rp.run_file_id "
            "WHERE rp.run_id=? ORDER BY rf.run_file_id, rp.page_index",
            (run_id,),
        )
    )
    projections: list[dict[str, Any]] = []
    totals: dict[str, int] = {}
    pages_with_axes = 0
    pages_with_confirmed_pairs = 0
    unique_pairs: set[tuple] = set()
    for page in pages:
        page_uid = str(page["page_uid"])
        projection = classify_page_grid_axes(db, run_id, page_uid).to_dict()
        projections.append(projection)
        if projection["summary"]["axis_observations"]:
            pages_with_axes += 1
        if projection["summary"]["unique_confirmed_axis_pairs"]:
            pages_with_confirmed_pairs += 1
        for annotation in projection["classifications"]:
            status = str(annotation["status"])
            totals[status] = totals.get(status, 0) + 1
            pair = annotation.get("axis_pair")
            if status == STATUS_GRID_AXIS_SPAN_CONFIRMED and pair:
                unique_pairs.add(
                    (
                        page_uid,
                        annotation.get("orientation"),
                        tuple(pair),
                    )
                )
    confirmed_observations = sum(
        1
        for projection in projections
        for annotation in projection["classifications"]
        if annotation["status"] == STATUS_GRID_AXIS_SPAN_CONFIRMED
    )
    return {
        "version": GRID_AXIS_CLASSIFICATION_VERSION,
        "authority": GRID_AXIS_AUTHORITY,
        "read_only": True,
        "run_id": run_id,
        "grid_system_scope": GRID_SYSTEM_SCOPE,
        "cross_page_identity": CROSS_PAGE_IDENTITY,
        "engine_versions": {
            "grid_axis_classification": GRID_AXIS_CLASSIFICATION_VERSION,
            "dimension_annotation": DIMENSION_ANNOTATION_VERSION,
            "spatial_geometry": SPATIAL_GEOMETRY_VERSION,
            "index_rule": INDEX_RULE_VERSION,
            "schema": SCHEMA_VERSION,
        },
        "summary": {
            "pages": len(projections),
            "pages_with_axes": pages_with_axes,
            "pages_with_confirmed_axis_pairs": pages_with_confirmed_pairs,
            "annotations_by_status": dict(sorted(totals.items())),
            "grid_axis_span_confirmed_observations": confirmed_observations,
            "unique_confirmed_axis_pairs": len(unique_pairs),
            "visual_comparisons_created": 0,
            "visual_findings_created": 0,
        },
        "pages": projections,
        "note": (
            "Read-only diagnostic projection. A grid_axis_span_confirmed result "
            "is a classification, not an admitted engineering subject, and is "
            "never written to visual_comparisons or visual_findings."
        ),
    }


__all__ = [
    "GRID_AXIS_CLASSIFICATION_VERSION",
    "GRID_AXIS_AUTHORITY",
    "GRID_SYSTEM_SCOPE",
    "CROSS_PAGE_IDENTITY",
    "GRID_SPAN_VALUE_TOLERANCE",
    "STATUS_GRID_AXIS_SPAN_CONFIRMED",
    "STATUS_INSET_OR_FACE",
    "STATUS_NON_GRID",
    "STATUS_AMBIGUOUS_AXIS_IDENTITY",
    "STATUS_AMBIGUOUS_GEOMETRY",
    "STATUS_INSUFFICIENT_SCALE",
    "STATUS_INSUFFICIENT_SCOPE",
    "STATUS_NON_NATIVE_VALUE",
    "AXIS_CONFIRMED",
    "AXIS_LABEL_WITHOUT_LINE",
    "AXIS_AMBIGUOUS_GEOMETRY",
    "AXIS_AMBIGUOUS_IDENTITY",
    "NativeTextSpan",
    "GridLine",
    "AxisObservation",
    "GridAnnotation",
    "PageClassification",
    "classify_page_grid_axes",
    "classify_run_grid_axes",
    "canonical_axis_label",
]
