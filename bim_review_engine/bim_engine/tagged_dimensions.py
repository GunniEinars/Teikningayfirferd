"""Deterministic binding of printed dimension chains to explicit element marks.

This module is deliberately narrow. It recognises one evidence pattern that the
real SLN21 structural set actually contains:

* an explicit element mark in the drawing body (for example ``S2`` for a column
  type), connected by a **dashed leader** to a closed dashed footprint;
* a symmetric three-value dimension chain (for example ``750 / 500 / 750``)
  whose four extension ticks bracket that footprint on both axes;
* the printed middle value matching the drawn footprint size at the sheet's
  declared scale, in millimetres.

Only when *every* link is supported does it emit a chain. It never turns a
nearby number into a measurement, never treats a sheet-frame ruler as an axis,
and never reads a model's output: the result is ordinary native evidence.

A chain is type-level evidence. ``S2`` on two plans identifies the same marked
column type, so the type's cross-section must agree; it does not assert that two
physical column instances are the same object.
"""

from __future__ import annotations

import math
import re
import sqlite3
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence

from .constants import (
    EDGE_ELEMENT_MARK,
    EDGE_SHARED_ELEMENT_MARK,
    TAGGED_DIMENSION_EXTRACTOR_VERSION,
    VALID_OK,
    VALID_QUARANTINED,
)

__all__ = [
    "TAGGED_DIMENSION_EXTRACTOR_VERSION",
    "TaggedDimensionChain",
    "detect_tagged_dimension_chains",
    "store_tagged_dimension_chains",
    "add_shared_element_edges",
    "normalize_element_mark",
]

_TAG_RE = re.compile(r"^S\d{1,2}(?:[.-]\d)?$", re.IGNORECASE)
_NUMBER_RE = re.compile(r"^\d{3,4}$")
_MM_DECLARATION_RE = re.compile(r"^\d{3,5}\s?mm$", re.IGNORECASE)
_SCALE_RE = re.compile(r"1\s*:\s*(\d+)")

PROPERTY_WIDTH = "cross_section_width"
PROPERTY_DEPTH = "cross_section_depth"
ELEMENT_TYPE_COLUMN = "column"
UNIT_MM = "mm"
UNIT_BASIS_PRINTED_MM = "printed_mm_declaration"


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


def _span(obj: Any) -> _Span | None:
    text = _value(obj, "text")
    if text is None:
        return None
    try:
        return _Span(
            text=str(text).strip(),
            x0=float(_value(obj, "x0")),
            y0=float(_value(obj, "y0")),
            x1=float(_value(obj, "x1")),
            y1=float(_value(obj, "y1")),
            size=float(_value(obj, "size") or 0.0),
            direction_x=float(_value(obj, "direction_x") or 0.0),
            direction_y=float(_value(obj, "direction_y") or 0.0),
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


def _rectangles(
    dashed: Sequence[tuple[float, float, float, float]], mm_per_pt: float
) -> list[tuple[float, float, float, float]]:
    horizontal: list[tuple[float, float, float]] = []
    vertical: list[tuple[float, float, float]] = []
    for x0, y0, x1, y1 in dashed:
        if abs(y0 - y1) < 0.6:
            horizontal.append((min(x0, x1), max(x0, x1), y0))
        elif abs(x0 - x1) < 0.6:
            vertical.append((min(y0, y1), max(y0, y1), x0))
    out: set[tuple[float, float, float, float]] = set()
    for hx0, hx1, hy in horizontal:
        for hx0b, hx1b, hyb in horizontal:
            if hyb <= hy + 3.0:
                continue
            if abs(hx0 - hx0b) > 1.5 or abs(hx1 - hx1b) > 1.5:
                continue
            width_mm = (hx1 - hx0) * mm_per_pt
            height_mm = (hyb - hy) * mm_per_pt
            if not (100.0 <= width_mm <= 2000.0 and 100.0 <= height_mm <= 2000.0):
                continue
            left = [v for v in vertical if abs(v[2] - hx0) <= 1.5]
            right = [v for v in vertical if abs(v[2] - hx1) <= 1.5]
            for vx0, vx1, vx in left:
                if not (abs(vx0 - hy) <= 1.5 and abs(vx1 - hyb) <= 1.5):
                    continue
                for wx0, wx1, wx in right:
                    if not (abs(wx0 - hy) <= 1.5 and abs(wx1 - hyb) <= 1.5):
                        continue
                    out.add((round(hx0, 2), round(hy, 2), round(hx1, 2), round(hyb, 2)))
    return sorted(out)


@dataclass(frozen=True)
class _Chain:
    orientation: str
    values: tuple[float, float, float]
    texts: tuple[str, str, str]
    boundaries: tuple[float, float, float, float]
    line: float
    ticks: tuple[tuple[float, float], ...]
    bbox: tuple[float, float, float, float]

    def to_dict(self) -> dict[str, Any]:
        return {
            "orientation": self.orientation,
            "values": list(self.values),
            "texts": list(self.texts),
            "boundaries": [round(v, 3) for v in self.boundaries],
            "dimension_line": round(self.line, 3),
            "extension_ticks": [
                [round(x, 3), round(y, 3)] for x, y in self.ticks
            ],
        }


def _chains(
    spans: Sequence[_Span],
    ticks: Sequence[tuple[float, float, float]],
    mm_per_pt: float,
) -> list[_Chain]:
    numbers = [s for s in spans if _NUMBER_RE.fullmatch(s.text) and s.size < 10.0]
    out: list[_Chain] = []
    for orientation in ("H", "V"):
        groups: list[list[tuple[float, _Span]]] = []
        for span in sorted(numbers, key=lambda s: (s.cy if orientation == "H" else s.cx, s.cx if orientation == "H" else s.cy)):
            if orientation == "H":
                if not (abs(abs(span.direction_x) - 1.0) < 0.2 and abs(span.direction_y) < 0.2):
                    continue
            else:
                if not (abs(span.direction_x) < 0.2 and abs(abs(span.direction_y) - 1.0) < 0.2):
                    continue
            coord = span.cy if orientation == "H" else span.cx
            for group in groups:
                if abs(group[-1][0] - coord) < 1.2:
                    group.append((coord, span))
                    break
            else:
                groups.append([(coord, span)])
        for group in groups:
            items = [s for _, s in sorted(group, key=lambda x: (x[1].cx if orientation == "H" else x[1].cy))]
            if len(items) < 3:
                continue
            for i in range(len(items) - 2):
                a, b, c = items[i], items[i + 1], items[i + 2]
                va, vb, vc = float(a.text), float(b.text), float(c.text)
                if abs(va - vc) > 0.5 or not (100.0 <= vb <= 2000.0):
                    continue
                axis = (lambda s: s.cx) if orientation == "H" else (lambda s: s.cy)
                c0, c1, c2 = axis(a), axis(b), axis(c)
                expected01 = (va + vb) / 2.0 / mm_per_pt
                expected12 = (vb + vc) / 2.0 / mm_per_pt
                if abs((c1 - c0) - expected01) > 1.5 or abs((c2 - c1) - expected12) > 1.5:
                    continue
                b1 = c0 + va / 2.0 / mm_per_pt
                b2 = c1 + vb / 2.0 / mm_per_pt
                b0 = b1 - va / mm_per_pt
                b3 = b2 + vc / mm_per_pt
                line = a.cy if orientation == "H" else a.cx
                tick_points: list[tuple[float, float]] = []
                for boundary in (b0, b1, b2, b3):
                    near = [
                        t
                        for t in ticks
                        if abs((t[1] if orientation == "H" else t[0]) - line) < 9.0
                        and abs((t[0] if orientation == "H" else t[1]) - boundary) < 2.5
                    ]
                    if not near:
                        break
                    tick_points.append((round(near[0][0], 3), round(near[0][1], 3)))
                if len(tick_points) != 4:
                    continue
                out.append(
                    _Chain(
                        orientation=orientation,
                        values=(va, vb, vc),
                        texts=(a.text, b.text, c.text),
                        boundaries=(b0, b1, b2, b3),
                        line=line,
                        ticks=tuple(tick_points),
                        bbox=(
                            min(a.x0, b.x0, c.x0),
                            min(a.y0, b.y0, c.y0),
                            max(a.x1, b.x1, c.x1),
                            max(a.y1, b.y1, c.y1),
                        ),
                    )
                )
    return out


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

    def to_row(self, run_id: str) -> dict[str, Any]:
        import json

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
            "chain_json": json.dumps(dict(self.chain), sort_keys=True),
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


def detect_tagged_dimension_chains(
    *,
    page_uid: str,
    spans: Iterable[Any],
    geometry: Iterable[Any],
    page_width: float,
    page_height: float,
    scale: str | None,
) -> tuple[TaggedDimensionChain, ...]:
    """Detect and fully validate tagged element dimension chains on one page.

    Returns an empty tuple when any required link is absent. Nothing is guessed.
    """
    scale_match = _SCALE_RE.search(scale or "")
    if not scale_match:
        return ()
    denominator = int(scale_match.group(1))
    if denominator <= 0:
        return ()
    mm_per_pt = 25.4 / 72.0 * denominator

    normalised = [s for s in (_span(x) for x in spans) if s is not None]
    tags = [
        s
        for s in normalised
        if _TAG_RE.fullmatch(s.text)
        and s.size < 10.0
        and s.x1 < page_width * 0.80
        and s.y1 < page_height * 0.87
    ]
    if not tags:
        return ()

    # A printed millimetre declaration in the scale area is the unit basis. Without it the chain is
    # preserved but quarantined; we do not silently assume a unit.
    mm_declaration = any(
        _MM_DECLARATION_RE.fullmatch(s.text)
        for s in normalised
        if s.x0 > page_width * 0.75 and s.y0 > page_height * 0.82
    )
    unit_basis = UNIT_BASIS_PRINTED_MM if mm_declaration else "unverified_unit"

    dashed = _segments(geometry, "d")
    rectangles = _rectangles(dashed, mm_per_pt)
    ticks_segments = _segments(geometry, "t")
    ticks = [
        ((x0 + x1) / 2.0, (y0 + y1) / 2.0, math.hypot(x1 - x0, y1 - y0))
        for x0, y0, x1, y1 in ticks_segments
        if 2.0 <= math.hypot(x1 - x0, y1 - y0) <= 12.0
    ]
    chains = _chains(normalised, ticks, mm_per_pt)

    results: list[TaggedDimensionChain] = []
    for x0, y0, x1, y1 in rectangles:
        width_mm = (x1 - x0) * mm_per_pt
        height_mm = (y1 - y0) * mm_per_pt
        horizontal = [
            c
            for c in chains
            if c.orientation == "H"
            and abs(c.boundaries[1] - x0) <= 2.0
            and abs(c.boundaries[2] - x1) <= 2.0
            and abs(c.values[1] - width_mm) <= 1.0
        ]
        vertical = [
            c
            for c in chains
            if c.orientation == "V"
            and abs(c.boundaries[1] - y0) <= 2.0
            and abs(c.boundaries[2] - y1) <= 2.0
            and abs(c.values[1] - height_mm) <= 1.0
        ]
        if not horizontal or not vertical:
            continue
        # Pair each axis with the chain nearest the footprint; the same 750/500/750
        # pattern can occur at several columns on one sheet.
        h_chain = min(horizontal, key=lambda c: abs(c.line - (y1 + 40.0)))
        v_chain = min(vertical, key=lambda c: abs(c.line - (x1 + 40.0)))

        bound: list[tuple[_Span, tuple[float, float, float, float]]] = []
        for tag in tags:
            leaders = []
            for dx0, dy0, dx1, dy1 in dashed:
                for (ex, ey), (ox, oy) in (
                    ((dx0, dy0), (dx1, dy1)),
                    ((dx1, dy1), (dx0, dy0)),
                ):
                    if math.hypot(ex - tag.cx, ey - tag.cy) >= 28.0:
                        continue
                    if (
                        (x0 - 4.0) <= ox <= (x1 + 4.0)
                        and (y0 - 4.0) <= oy <= (y1 + 4.0)
                    ):
                        leaders.append((dx0, dy0, dx1, dy1))
            if leaders:
                bound.append((tag, leaders[0]))
        if len(bound) != 1:
            continue
        tag, leader = bound[0]
        mark = normalize_element_mark(tag.text)
        if not mark:
            continue

        status = VALID_OK if mm_declaration else VALID_QUARANTINED
        note = (
            "explicit element mark + closed dashed footprint + symmetric "
            "dimension chain whose extension ticks and drawn size agree at the "
            "sheet scale; element class 'column' is an assumption from the S-mark "
            "convention, not a printed class"
            if mm_declaration
            else "printed chain is geometrically valid but no printed mm "
            "declaration establishes the unit basis"
        )
        footprint = (x0, y0, x1, y1)
        common = dict(
            page_uid=page_uid,
            element_mark=mark,
            element_type=ELEMENT_TYPE_COLUMN,
            unit=UNIT_MM,
            unit_basis=unit_basis,
            scale=str(scale),
            footprint=footprint,
            tag_bbox=(tag.x0, tag.y0, tag.x1, tag.y1),
            leader=leader,
            validation_status=status,
            validation_note=note,
        )
        for property_name, direction, chain in (
            (PROPERTY_WIDTH, "horizontal", h_chain),
            (PROPERTY_DEPTH, "vertical", v_chain),
        ):
            value = float(chain.values[1])
            evidence_text = (
                f"{tag.text} {property_name.replace('_', ' ')} {value:g} {UNIT_MM} "
                f"from printed chain {'/'.join(chain.texts)} "
                f"(dimension line {'y' if direction == 'horizontal' else 'x'}="
                f"{chain.line:.1f} pt, extension ticks "
                f"{[(round(x, 1), round(y, 1)) for x, y in chain.ticks]}) and "
                f"closed dashed footprint ({x0:.1f}, {y0:.1f})-({x1:.1f}, {y1:.1f}) "
                f"at scale {scale}; leader ({leader[0]:.1f}, {leader[1]:.1f})-"
                f"({leader[2]:.1f}, {leader[3]:.1f}) connects the mark to the "
                f"footprint."
            )
            key = _stable_chain_key(
                page_uid,
                mark,
                property_name,
                direction,
                round(value, 3),
                tuple(round(v, 2) for v in footprint),
            )
            results.append(
                TaggedDimensionChain(
                    chain_key=key,
                    chain=chain.to_dict(),
                    evidence_text=evidence_text,
                    **common,
                    property_name=property_name,
                    direction=direction,
                    value=value,
                )
            )
    results.sort(key=lambda c: (c.element_mark, c.property_name, c.footprint))
    return tuple(results)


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
            SELECT page_uid, element_mark, property_name
            FROM dimension_chains
            WHERE run_id = ? AND validation_status = ? AND extractor_version = ?
            ORDER BY element_mark, page_uid, property_name
            """,
            (run_id, VALID_OK, TAGGED_DIMENSION_EXTRACTOR_VERSION),
        ).fetchall()
    except sqlite3.OperationalError:  # pre-v10 database
        return 0
    by_mark: dict[str, dict[str, set[str]]] = {}
    for row in rows:
        by_mark.setdefault(str(row["element_mark"]), {}).setdefault(
            str(row["page_uid"]), set()
        ).add(str(row["property_name"]))
    added = 0
    for mark in sorted(by_mark):
        pages = sorted(p for p in by_mark[mark] if p in page_node)
        for i in range(len(pages)):
            for j in range(i + 1, len(pages)):
                a, b = pages[i], pages[j]
                properties = sorted(by_mark[mark][a] & by_mark[mark][b])
                if not properties:
                    continue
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
