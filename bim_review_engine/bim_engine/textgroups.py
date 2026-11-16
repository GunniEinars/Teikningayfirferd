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

import math
import unicodedata
from dataclasses import dataclass
from typing import Iterable, Sequence

from .profiles import ExtractionProfile, get_profile


_NON_LATIN_SCRIPT_PREFIXES = (
    "CYRILLIC",
    "GREEK",
    "HEBREW",
    "ARABIC",
    "CJK",
    "HIRAGANA",
    "KATAKANA",
    "HANGUL",
    "THAI",
)
_LEXICAL_PUNCTUATION = ".,-/:()#+&=_%°±øØ"


def text_reliability(text: str | None) -> dict[str, object]:
    """Classify whether a native text string is lexically trustworthy.

    A successfully decoded string is not automatically correct. Broken
    producer/font encodings commonly appear as replacement characters, control
    code points, private-use glyphs, unexpected non-Latin scripts or a very high
    symbol ratio. A single such character is enough to mark a small
    identifier-bearing region unreliable; this only triggers local OCR, it never
    deletes the native observation.
    """

    value = str(text or "")
    total = bad = non_latin = lexical = 0
    for character in value:
        if character.isspace():
            continue
        total += 1
        category = unicodedata.category(character)
        if character == "\ufffd" or category in ("Cc", "Co", "Cs", "Cn"):
            bad += 1
            continue
        if category.startswith("L"):
            name = unicodedata.name(character, "")
            if name.startswith(_NON_LATIN_SCRIPT_PREFIXES):
                non_latin += 1
            else:
                lexical += 1
            continue
        if character.isdigit() or character in _LEXICAL_PUNCTUATION:
            lexical += 1
    if total == 0:
        return {
            "char_count": 0,
            "bad_chars": 0,
            "non_latin_letters": 0,
            "bad_ratio": 0.0,
            "non_latin_ratio": 0.0,
            "lexical_ratio": 0.0,
            "reliable": False,
            "reason": "empty",
        }
    bad_ratio = bad / total
    non_latin_ratio = non_latin / total
    lexical_ratio = lexical / total
    if bad:
        reliable = False
        reason = "replacement_or_control_characters"
    elif non_latin_ratio >= 0.02:
        reliable = False
        reason = "unexpected_non_latin_script"
    elif lexical_ratio < 0.60:
        reliable = False
        reason = "low_lexical_ratio"
    else:
        reliable = True
        reason = "lexically_plausible"
    return {
        "char_count": total,
        "bad_chars": bad,
        "non_latin_letters": non_latin,
        "bad_ratio": round(bad_ratio, 4),
        "non_latin_ratio": round(non_latin_ratio, 4),
        "lexical_ratio": round(lexical_ratio, 4),
        "reliable": reliable,
        "reason": reason,
    }


def native_text_reliability(runs: Iterable["TextRun"]) -> dict[str, object]:
    """Same classification over the native members of one run collection."""

    text = " ".join(
        run.text
        for run in runs
        if str(getattr(run, "evidence_origin", "native") or "native") != "ocr"
    )
    return text_reliability(text)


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
    # Additive Stage 3 provenance. Native spans keep the defaults, so every
    # existing caller and persisted native row behaves exactly as before.
    evidence_origin: str = "native"  # native | ocr | fused
    confidence: float | None = None
    observation_id: str | None = None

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
    # Additive Stage 3 provenance. A run is native unless at least one member
    # came from OCR; a native run whose OCR duplicate was suppressed is fused.
    evidence_origin: str = "native"  # native | ocr | fused
    ocr_confidence: float | None = None
    provenance: tuple[str, ...] = ()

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


def orientation_key(direction_x: float | None, direction_y: float | None) -> int:
    """Nearest 90-degree reading direction (0/90/180/270).

    PyMuPDF reports ``line.dir`` in page coordinates: ``(1,0)`` horizontal,
    ``(0,-1)`` reading upward (90-degree rotation), ``(-1,0)`` inverted and
    ``(0,1)`` reading downward. Rounding to the nearest quarter turn keeps the
    rule deterministic for near-axis text while still separating all four
    directions.
    """
    dx = 1.0 if direction_x is None else float(direction_x)
    dy = 0.0 if direction_y is None else float(direction_y)
    if abs(dx) < 1e-9 and abs(dy) < 1e-9:
        return 0
    angle = math.degrees(math.atan2(-dy, dx))
    return int(round(angle / 90.0) * 90) % 360


def reading_direction(orientation: int) -> tuple[float, float]:
    radians = math.radians(orientation)
    return (math.cos(radians), -math.sin(radians))


def row_direction(orientation: int) -> tuple[float, float]:
    """Direction of the next title-block row in the text's own frame."""
    ux, uy = reading_direction(orientation)
    return (-uy, ux)


def oriented_bounds(
    box: tuple[float, float, float, float], orientation: int
) -> tuple[float, float, float, float]:
    """Project a page bbox into ``(u0, u1, d0, d1)``.

    ``u`` runs along the text's reading direction and ``d`` is the rotated
    "next row" direction. The transform is an exact rotation of the four bbox
    corners; no page coordinate is invented or discarded.
    """
    x0, y0, x1, y1 = box
    ux, uy = reading_direction(orientation)
    dx, dy = row_direction(orientation)
    corners = ((x0, y0), (x1, y0), (x0, y1), (x1, y1))
    us = [x * ux + y * uy for x, y in corners]
    ds = [x * dx + y * dy for x, y in corners]
    return (min(us), max(us), min(ds), max(ds))


def run_bounds(run: TextRun) -> tuple[float, float, float, float]:
    return oriented_bounds(
        (run.x0, run.y0, run.x1, run.y1),
        orientation_key(run.direction_x, run.direction_y),
    )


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


def _ordered_members(
    members: Sequence[SpanRef], orientation: int
) -> list[SpanRef]:
    """Order members along their own reading direction.

    For horizontal LTR text this is exactly the previous left-to-right order.
    For 180-degree and vertical text it still yields logical character order,
    which is what PyMuPDF returns per span.
    """
    def key(span: SpanRef):
        u0, u1, d0, d1 = oriented_bounds(
            (span.x0, span.y0, span.x1, span.y1), orientation
        )
        return (u0, u1, d0, d1, span.address)

    return sorted(members, key=key)


def _compatible(a: SpanRef, b: SpanRef, profile: ExtractionProfile) -> bool:
    """Whether two spans may belong to the same visual run.

    Compatibility is evaluated in the text's own reading frame, not in page
    x/y. Horizontal, 90-degree, 180-degree and 270-degree text therefore each
    group correctly and never merge across orientations.
    """
    if (a.size is None) != (b.size is None):
        return False
    if a.size is not None and b.size is not None and abs(a.size - b.size) > 0.5:
        return False
    oa = orientation_key(a.direction_x, a.direction_y)
    ob = orientation_key(b.direction_x, b.direction_y)
    if oa != ob:
        return False
    au0, au1, ad0, ad1 = oriented_bounds(
        (a.x0, a.y0, a.x1, a.y1), oa
    )
    bu0, bu1, bd0, bd1 = oriented_bounds(
        (b.x0, b.y0, b.x1, b.y1), ob
    )
    # Perpendicular (cross-line) overlap, analogous to the old baseline check.
    overlap = min(ad1, bd1) - max(ad0, bd0)
    height = min(ad1 - ad0, bd1 - bd0)
    if height <= 0 or overlap < 0.5 * height:
        return False
    # Gap along the reading direction only.
    gap = bu0 - au1
    if gap > profile.line_merge_gap_pt or gap < -profile.line_merge_gap_pt * 4:
        return False
    return True


def _make_run(run_id: int, members: Sequence[SpanRef]) -> TextRun:
    if not members:
        raise ValueError("a text run needs at least one span")
    orientation = orientation_key(members[0].direction_x, members[0].direction_y)
    members = _ordered_members(members, orientation)
    text_parts: list[str] = []
    char_map: list[tuple[int, int, SpanRef]] = []
    pos = 0
    previous: SpanRef | None = None
    for m in members:
        t = m.text
        if t == "":
            continue
        # EV-15B-8A F3: two different OCR lines that abut within the merge gap are two
        # words, not one: a separator keeps a cue ("SEE DWG") and its target apart.
        if (
            previous is not None
            and previous.evidence_origin == "ocr"
            and m.evidence_origin == "ocr"
            and previous.observation_id
            and m.observation_id
            and previous.observation_id != m.observation_id
            and not text_parts[-1][-1:].isspace()
            and not t[:1].isspace()
        ):
            t = " " + t
        previous = m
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
    origins = {m.evidence_origin for m in members}
    if origins == {"ocr"}:
        evidence_origin = "ocr"
    elif "ocr" in origins:
        evidence_origin = "fused"
    else:
        evidence_origin = "native"
    confidences = [m.confidence for m in members if m.confidence is not None]
    ocr_confidence = (
        sum(confidences) / len(confidences) if confidences else None
    )
    provenance = tuple(
        dict.fromkeys(
            (
                f"span:{m.address[0]}:{m.address[1]}:{m.address[2]}"
                if m.evidence_origin == "native"
                else f"ocr:{m.observation_id or m.address[0]}:{m.address[1]}:{m.address[2]}"
            )
            for m in members
        )
    )
    return TextRun(
        run_id=run_id,
        text=text,
        x0=x0,
        y0=y0,
        x1=x1,
        y1=y1,
        size=first.size,
        font=first.font,
        # ``0.0`` is a valid direction component (vertical text); only a
        # missing value may fall back to the horizontal default.
        direction_x=first.direction_x if first.direction_x is not None else 1.0,
        direction_y=first.direction_y if first.direction_y is not None else 0.0,
        members=list(members),
        char_map=char_map,
        evidence_origin=evidence_origin,
        ocr_confidence=ocr_confidence,
        provenance=provenance,
    )


def group_text_runs(
    spans: Sequence[SpanRef], profile: ExtractionProfile | str | None = None
) -> list[TextRun]:
    """Group spans into visual text runs, deterministically.

    Two passes are used: (1) merge spans that share a PDF line and are adjacent
    in their own reading direction; (2) merge resulting runs that share a
    cross-line position across PDF blocks — needed for identifiers split across
    blocks by the producer. Orientations are never mixed.
    """
    if isinstance(profile, (str, type(None))):
        profile = get_profile(profile)

    ordered = sorted(
        spans,
        key=lambda s: (
            s.block_no,
            s.line_no,
            s.span_no,
            orientation_key(s.direction_x, s.direction_y),
            s.x0,
            s.y0,
        ),
    )
    runs: list[TextRun] = []
    # Pass 1: within-line merging.
    by_line: dict[tuple[int, int], list[SpanRef]] = {}
    for s in ordered:
        by_line.setdefault((s.block_no, s.line_no), []).append(s)
    raw_members: list[list[SpanRef]] = []
    for key in sorted(by_line):
        line_spans = by_line[key]
        orientation = orientation_key(
            line_spans[0].direction_x, line_spans[0].direction_y
        )
        line_spans = sorted(
            line_spans,
            key=lambda s: (
                orientation_key(s.direction_x, s.direction_y),
                oriented_bounds((s.x0, s.y0, s.x1, s.y1), orientation),
            ),
        )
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

    # Pass 2: cross-block merging in the same reading frame.
    def group_key(members: Sequence[SpanRef]):
        orientation = orientation_key(
            members[0].direction_x, members[0].direction_y
        )
        u0, _u1, d0, _d1 = oriented_bounds(
            (members[0].x0, members[0].y0, members[0].x1, members[0].y1),
            orientation,
        )
        return (orientation, d0, u0, members[0].address)

    groups: list[list[SpanRef]] = []
    # Pass 2 is cross-line merging: only groups whose last member overlaps the
    # candidate's perpendicular band and sits within a bounded reading gap can
    # merge. Index by orientation and the last member's perpendicular band so a
    # dense page does not compare every group with every other group. Candidate
    # indices are visited in creation order, preserving the original first-match
    # semantics.
    group_cell = max(8.0, float(profile.line_merge_gap_pt) * 2.0)
    group_buckets: dict[tuple[int, int], list[int]] = {}
    group_oversized: list[int] = []

    def _perpendicular_cells(span: SpanRef) -> tuple[int, int, int]:
        orientation = orientation_key(span.direction_x, span.direction_y)
        _u0, _u1, d0, d1 = oriented_bounds(
            (span.x0, span.y0, span.x1, span.y1), orientation
        )
        margin = group_cell
        return (
            orientation,
            int(math.floor((d0 - margin) / group_cell)),
            int(math.floor((d1 + margin) / group_cell)),
        )

    def _index_group(index: int, members: Sequence[SpanRef]) -> None:
        orientation, c0, c1 = _perpendicular_cells(members[-1])
        if (c1 - c0 + 1) > 64:
            group_oversized.append(index)
            return
        for cell in range(c0, c1 + 1):
            group_buckets.setdefault((orientation, cell), []).append(index)

    for members in sorted(raw_members, key=group_key):
        orientation, c0, c1 = _perpendicular_cells(members[0])
        candidates: set[int] = set(group_oversized)
        for cell in range(c0, c1 + 1):
            candidates.update(group_buckets.get((orientation, cell), ()))
        placed = False
        for index in sorted(candidates):
            g = groups[index]
            if _compatible(g[-1], members[0], profile):
                g.extend(members)
                _index_group(index, g)
                placed = True
                break
        if not placed:
            index = len(groups)
            groups.append(list(members))
            _index_group(index, members)

    def run_key(members: Sequence[SpanRef]):
        orientation = orientation_key(
            members[0].direction_x, members[0].direction_y
        )
        u0, _u1, d0, _d1 = oriented_bounds(
            (members[0].x0, members[0].y0, members[0].x1, members[0].y1),
            orientation,
        )
        return (orientation, d0, u0, members[0].address)

    for i, members in enumerate(sorted(groups, key=run_key)):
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
