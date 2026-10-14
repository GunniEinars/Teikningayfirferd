"""Deterministic spatial reconstruction of text runs from PDF spans.

PyMuPDF's reading order is not visual order, and a single engineering label can
be split across several spans. Phase 2 therefore rebuilds *text runs* purely
from geometry (baseline, size, font, horizontal gap) and keeps an explicit
character->span map so every reconstructed string still points at its exact
original spans and bounding boxes.

The grouping is fully deterministic: results depend only on the input spans,
never on iteration order.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

from .profiles import ExtractionProfile, get_profile


@dataclass(frozen=True)
class SpanRef:
    """A single preserved PDF text span (the atomic unit of evidence)."""

    block_no: int
    line_no: int
    span_no: int
    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    font: str | None = None
    size: float | None = None
    direction_x: float | None = None
    direction_y: float | None = None

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2.0

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2.0

    @property
    def address(self) -> tuple[int, int, int]:
        return (self.block_no, self.line_no, self.span_no)


@dataclass
class TextRun:
    """A reconstructed run of horizontally/vertically adjacent spans."""

    run_id: int
    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    size: float | None
    font: str | None
    direction_x: float
    direction_y: float
    members: list[SpanRef]
    # (start, end, member) character ranges inside ``text``.
    char_map: list[tuple[int, int, SpanRef]]

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2.0

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2.0

    def spans_for_range(self, start: int, end: int) -> list[SpanRef]:
        """Return the distinct member spans overlapping ``[start, end)``."""
        seen: list[SpanRef] = []
        for s, e, member in self.char_map:
            if s < end and e > start and member not in seen:
                seen.append(member)
        return seen


def _span_from_row(row) -> SpanRef:
    def g(key):
        try:
            return row[key]
        except Exception:
            return None

    return SpanRef(
        block_no=int(row["block_no"]),
        line_no=int(row["line_no"]),
        span_no=int(row["span_no"]),
        text=row["text"] or "",
        x0=float(row["x0"] or 0.0),
        y0=float(row["y0"] or 0.0),
        x1=float(row["x1"] or 0.0),
        y1=float(row["y1"] or 0.0),
        font=g("font"),
        size=float(row["size"]) if row["size"] is not None else None,
        direction_x=float(row["direction_x"]) if g("direction_x") is not None else 1.0,
        direction_y=float(row["direction_y"]) if g("direction_y") is not None else 0.0,
    )


def spans_from_rows(rows: Iterable) -> list[SpanRef]:
    """Convert stored ``text_spans`` rows into :class:`SpanRef` objects."""
    return [_span_from_row(r) for r in rows]


def _compatible(a: SpanRef, b: SpanRef, profile: ExtractionProfile) -> bool:
    """Whether two spans may belong to the same visual run."""
    if (a.size is None) != (b.size is None):
        return False
    if a.size is not None and b.size is not None and abs(a.size - b.size) > 0.5:
        return False
    # Vertical overlap / baseline proximity.
    ya0, ya1 = a.y0, a.y1
    yb0, yb1 = b.y0, b.y1
    overlap = min(ya1, yb1) - max(ya0, yb0)
    height = min(ya1 - ya0, yb1 - yb0)
    if height <= 0 or overlap < 0.5 * height:
        return False
    # Horizontal gap along reading direction (assume LTR text for grouping).
    gap = b.x0 - a.x1
    if gap > profile.line_merge_gap_pt or gap < -profile.line_merge_gap_pt * 4:
        return False
    return True


def _make_run(run_id: int, members: Sequence[SpanRef]) -> TextRun:
    text_parts: list[str] = []
    char_map: list[tuple[int, int, SpanRef]] = []
    pos = 0
    for m in members:
        t = m.text
        if t == "":
            continue
        start = pos
        text_parts.append(t)
        pos += len(t)
        char_map.append((start, pos, m))
    text = "".join(text_parts)
    x0 = min(m.x0 for m in members)
    y0 = min(m.y0 for m in members)
    x1 = max(m.x1 for m in members)
    y1 = max(m.y1 for m in members)
    first = members[0]
    return TextRun(
        run_id=run_id,
        text=text,
        x0=x0,
        y0=y0,
        x1=x1,
        y1=y1,
        size=first.size,
        font=first.font,
        direction_x=first.direction_x or 1.0,
        direction_y=first.direction_y or 0.0,
        members=list(members),
        char_map=char_map,
    )


def group_text_runs(
    spans: Sequence[SpanRef], profile: ExtractionProfile | str | None = None
) -> list[TextRun]:
    """Group spans into visual text runs, deterministically.

    Two passes are used: (1) merge spans that share a PDF line and are
    horizontally adjacent; (2) merge resulting runs that share a baseline across
    PDF blocks — needed for identifiers split across blocks by the producer.
    """
    if isinstance(profile, (str, type(None))):
        profile = get_profile(profile)

    ordered = sorted(spans, key=lambda s: (s.block_no, s.line_no, s.span_no, s.x0))
    runs: list[TextRun] = []
    # Pass 1: within-line merging.
    by_line: dict[tuple[int, int], list[SpanRef]] = {}
    for s in ordered:
        by_line.setdefault((s.block_no, s.line_no), []).append(s)
    raw_members: list[list[SpanRef]] = []
    for key in sorted(by_line):
        line_spans = sorted(by_line[key], key=lambda s: s.x0)
        current: list[SpanRef] = []
        for s in line_spans:
            if not current:
                current = [s]
                continue
            if _compatible(current[-1], s, profile):
                current.append(s)
            else:
                raw_members.append(current)
                current = [s]
        if current:
            raw_members.append(current)

    # Pass 2: cross-block baseline merging.
    groups: list[list[SpanRef]] = []
    for members in sorted(raw_members, key=lambda ms: (ms[0].y0, ms[0].x0, ms[0].address)):
        placed = False
        for g in groups:
            if _compatible(g[-1], members[0], profile):
                g.extend(members)
                placed = True
                break
        if not placed:
            groups.append(list(members))

    for i, members in enumerate(
        sorted(groups, key=lambda ms: (min(m.y0 for m in ms), min(m.x0 for m in ms), ms[0].address))
    ):
        runs.append(_make_run(i, members))
    return runs


def titleblock_region(
    label_boxes: Sequence[tuple[float, float, float, float]],
    page_width: float,
    page_height: float,
    profile: ExtractionProfile,
    margin: float = 12.0,
) -> tuple[float, float, float, float]:
    """Derive the title-block region from the label anchors that were found."""
    if label_boxes:
        x0 = min(b[0] for b in label_boxes) - margin
        y0 = min(b[1] for b in label_boxes) - margin
        x1 = max(b[2] for b in label_boxes) + margin
        y1 = max(b[3] for b in label_boxes) + margin
        return (x0, y0, x1, y1)
    return (
        page_width * profile.titleblock_fallback_x_frac,
        page_height * profile.titleblock_fallback_y_frac,
        page_width,
        page_height,
    )


def in_bbox(x: float, y: float, box: tuple[float, float, float, float]) -> bool:
    return box[0] <= x <= box[2] and box[1] <= y <= box[3]
