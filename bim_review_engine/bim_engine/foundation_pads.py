"""CONSTRUCTION REVIEW-8 — foundation/footing type consistency.

This is the first construction-element capability that is not a grid, reference,
title-block, OCR-documentary or dimension-chain check. It identifies a real
engineering element class from native drawing evidence:

* a dedicated printed type view whose heading names the element class and the
  type mark (for example ``Undirstaða U7``);
* the type's plan footprint, measured from a closed native footprint whose width
  and height are independently corroborated by supported native dimensions at
  the view's explicit scale;
* standalone printed type marks on foundation-plan sheets, each adjacent to one
  unique pad-like closed native footprint.

The check is value-independent and type-level:

    every admitted plan occurrence of foundation type U7 in the same project
    must have the plan footprint defined by the U7 type drawing;

    an occurrence whose footprint differs is an advisory inquiry, not a
    confirmed design defect, and no physical-instance identity is claimed.

The module only reads persisted evidence. It never parses a PDF, calls a model,
writes an index row or creates a second comparison pipeline. It reuses the
existing :mod:`bim_engine.spatial_geometry` index, the existing view/scale and
dimension evidence, the rule/finding lifecycle, the review contract, both PDF
builders and the deterministic assistant.
"""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from .constants import (
    CAT_FOUNDATION_PAD,
    CONF_STRONG,
    EVAL_CANDIDATE,
    EVAL_CLEAN,
    EVAL_NOT_APPLICABLE,
    SEV_INQUIRY,
    TAGGED_DIMENSION_EXTRACTOR_VERSION,
)
from .findings import EvidenceRef, Rule, RuleContext, RuleResult, make_candidate
from .index_store import stable_hash
from .spatial_geometry import SpatialIndex

FOUNDATION_PAD_VERSION = "1.0.0"
FOUNDATION_PAD_RULE_ID = "R-J2"
FOUNDATION_PAD_CATEGORY = CAT_FOUNDATION_PAD

#: Authority of every emitted comparison/inquiry. It is type-level advisory
#: coordination, never an engineering sign-off and never a physical-instance
#: identity.
FOUNDATION_PAD_AUTHORITY = "advisory_type_level_foundation_drawing_coordination"

#: A printed type heading: "Undirstaða U7", "Undirstöður U1", "Foundation F3",
#: "Footing F12". The mark is the value-independent type identity.
_TYPE_HEADING_RE = re.compile(
    r"(?:undirst\w*|foundation(?:s)?|footing(?:s)?)\s+([A-Z]{1,3}\d{1,3})",
    re.IGNORECASE,
)
#: A standalone printed type mark in a plan view.
_MARK_RE = re.compile(r"^[A-Z]{1,3}\d{1,3}$")
#: A printed class note mapping a mark range to foundations. Recorded as class
#: evidence when present; the dedicated type heading is the primary evidence.
_CLASS_NOTE_RE = re.compile(
    r"undirst\w*\s+([A-Z]{1,3}\d{1,3})\s+til\s+([A-Z]{1,3}\d{1,3})",
    re.IGNORECASE,
)

#: A pad-like plan shape. Long strip footings and building-block outlines are
#: deliberately outside this first class.
PAD_MIN_MM = 300.0
PAD_MAX_MM = 15000.0
PAD_ASPECT_MIN = 0.4
PAD_ASPECT_MAX = 2.5
#: The mark must be close to the footprint, but not inside it. The label is
#: normally placed just outside the pad outline.
MARK_FOOTPRINT_MAX_GAP_PT = 45.0
#: The nearest footprint must be clearly nearer than any competitor.
FOOTPRINT_GAP_FACTOR = 1.6
#: No second printed mark may compete for the same footprint.
COMPETING_MARK_GAP_PT = 6.0
#: Type/occurrence agreement tolerance: 1 % of the larger extent or 15 mm,
#: whichever is greater. This is a drafting/rounding allowance, not a defect
#: threshold.
SIZE_TOLERANCE_FRACTION = 0.01
SIZE_TOLERANCE_MIN_MM = 15.0

_MM_UNIT_STATUSES = frozenset(
    {
        "inferred_construction_mm_convention",
        "explicit_drawing_declaration",
        "explicit_note_notation",
    }
)

REFUSAL_NO_TYPE = "no_admitted_type_definition"
REFUSAL_TYPE_AMBIGUOUS = "ambiguous_type_definition"
REFUSAL_TYPE_NOT_PAD = "type_footprint_not_pad_shaped"
REFUSAL_PROJECT_UNAVAILABLE = "project_scope_unavailable"
REFUSAL_PROJECT_MISMATCH = "project_scope_mismatch"
REFUSAL_NO_SCALE = "no_single_explicit_plan_scale"
REFUSAL_GEOMETRY = "page_geometry_not_current"
REFUSAL_NO_FOOTPRINT = "no_unique_pad_footprint"
REFUSAL_COMPETING_FOOTPRINT = "competing_pad_footprints"
REFUSAL_COMPETING_MARK = "competing_printed_mark"
REFUSAL_MARK_INSIDE = "mark_inside_footprint"
REFUSAL_NOT_PAD = "occurrence_footprint_not_pad_shaped"

OUTCOME_CONSISTENT = "consistent_with_type_drawing"
OUTCOME_DIFFERENT = "different_from_type_drawing"


def _round(value: Any, digits: int = 3) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return round(number, digits)


def _json_object(value: Any) -> Mapping[str, Any]:
    if isinstance(value, Mapping):
        return value
    if isinstance(value, str):
        import json

        try:
            parsed = json.loads(value or "{}")
        except (TypeError, ValueError):
            return {}
        return parsed if isinstance(parsed, Mapping) else {}
    return {}


def _table_exists(db: Any, name: str) -> bool:
    try:
        row = db.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)
        ).fetchone()
    except Exception:
        return False
    return row is not None


def _pad_like(width_mm: float, height_mm: float) -> bool:
    if width_mm <= 0 or height_mm <= 0:
        return False
    if not (
        PAD_MIN_MM <= width_mm <= PAD_MAX_MM
        and PAD_MIN_MM <= height_mm <= PAD_MAX_MM
    ):
        return False
    aspect = max(width_mm, height_mm) / min(width_mm, height_mm)
    return PAD_ASPECT_MIN <= aspect <= PAD_ASPECT_MAX


def _size_tolerance(*values: float) -> float:
    return max(SIZE_TOLERANCE_MIN_MM, SIZE_TOLERANCE_FRACTION * max(values, default=0.0))


@dataclass(frozen=True)
class FoundationType:
    """One admitted foundation type definition from a dedicated type view."""

    mark: str
    view_key: str
    page_uid: str
    scale_denominator: int
    heading: str
    footprint: tuple[float, float, float, float]
    width_mm: float
    height_mm: float
    project_number: str
    class_note: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "mark": self.mark,
            "view_key": self.view_key,
            "page_uid": self.page_uid,
            "scale_denominator": self.scale_denominator,
            "heading": self.heading,
            "footprint": [round(value, 3) for value in self.footprint],
            "width_mm": round(self.width_mm, 3),
            "height_mm": round(self.height_mm, 3),
            "project_number": self.project_number,
            "class_note": self.class_note,
            "authority": FOUNDATION_PAD_AUTHORITY,
            "physical_instance_identity": False,
        }


@dataclass(frozen=True)
class FoundationOccurrence:
    """One printed type mark next to one pad-like plan footprint."""

    mark: str
    page_uid: str
    view_key: str | None
    scale_denominator: int
    mark_bbox: tuple[float, float, float, float]
    footprint: tuple[float, float, float, float]
    width_mm: float
    height_mm: float
    gap_pt: float
    project_number: str
    geometry_version: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "mark": self.mark,
            "page_uid": self.page_uid,
            "view_key": self.view_key,
            "scale_denominator": self.scale_denominator,
            "mark_bbox": [round(value, 3) for value in self.mark_bbox],
            "footprint": [round(value, 3) for value in self.footprint],
            "width_mm": round(self.width_mm, 3),
            "height_mm": round(self.height_mm, 3),
            "gap_pt": round(self.gap_pt, 3),
            "project_number": self.project_number,
            "geometry_version": self.geometry_version,
            "authority": FOUNDATION_PAD_AUTHORITY,
            "physical_instance_identity": False,
        }


@dataclass(frozen=True)
class FoundationComparison:
    """A completed type-vs-plan comparison for one occurrence."""

    type_definition: FoundationType
    occurrence: FoundationOccurrence
    outcome: str
    difference_width_mm: float
    difference_height_mm: float
    tolerance_mm: float

    @property
    def different(self) -> bool:
        return self.outcome == OUTCOME_DIFFERENT

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.type_definition.to_dict(),
            "occurrence": self.occurrence.to_dict(),
            "outcome": self.outcome,
            "difference_width_mm": round(self.difference_width_mm, 3),
            "difference_height_mm": round(self.difference_height_mm, 3),
            "tolerance_mm": round(self.tolerance_mm, 3),
            "authority": FOUNDATION_PAD_AUTHORITY,
            "physical_instance_identity": False,
            "printed_value_used_for_identity": False,
        }


@dataclass(frozen=True)
class FoundationPadResult:
    version: str
    types: tuple[FoundationType, ...]
    occurrences: tuple[FoundationOccurrence, ...]
    comparisons: tuple[FoundationComparison, ...]
    pages_examined: int
    pages_applicable: int
    refused: Mapping[str, int] = field(default_factory=dict)
    refused_by_page: Mapping[str, Mapping[str, int]] = field(default_factory=dict)

    @property
    def completed_checks(self) -> int:
        return len(self.comparisons)

    @property
    def consistent(self) -> int:
        return sum(1 for item in self.comparisons if not item.different)

    @property
    def inconsistent(self) -> int:
        return sum(1 for item in self.comparisons if item.different)

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "authority": FOUNDATION_PAD_AUTHORITY,
            "pages_examined": self.pages_examined,
            "pages_applicable": self.pages_applicable,
            "type_definitions": len(self.types),
            "occurrences": len(self.occurrences),
            "completed_checks": self.completed_checks,
            "consistent": self.consistent,
            "inconsistent": self.inconsistent,
            "distinct_types": len({item.mark for item in self.types}),
            "refused": dict(sorted(self.refused.items())),
            "types": [item.to_dict() for item in self.types],
            "comparisons": [item.to_dict() for item in self.comparisons],
        }


# ---------------------------------------------------------------------------
# Read-only evidence queries
# ---------------------------------------------------------------------------


def _native_project_numbers(db: Any, run_id: str) -> dict[str, str]:
    """One native printed project number per page, or no entry."""

    if not _table_exists(db, "titleblock_fields"):
        return {}
    by_page: dict[str, set[str]] = defaultdict(set)
    for row in db.conn.execute(
        "SELECT page_uid, field_value, method FROM titleblock_fields "
        "WHERE run_id = ? AND field_key = 'project_number'",
        (run_id,),
    ):
        method = str(row["method"] or "").casefold()
        if "ocr" in method or "fused" in method or "filename" in method:
            continue
        value = str(row["field_value"] or "").strip()
        if value:
            by_page[str(row["page_uid"])].add(value)
    return {
        page: next(iter(values))
        for page, values in by_page.items()
        if len(values) == 1
    }


def _class_notes(db: Any, run_id: str) -> list[dict[str, Any]]:
    if not _table_exists(db, "text_spans") or not _table_exists(db, "run_pages"):
        return []
    notes: list[dict[str, Any]] = []
    for row in db.conn.execute(
        "SELECT ts.page_uid, ts.text, ts.x0, ts.y0, ts.x1, ts.y1 "
        "FROM text_spans ts "
        "JOIN run_pages rp ON rp.page_uid = ts.page_uid "
        "WHERE rp.run_id = ? AND ts.text LIKE '%ndirst%'",
        (run_id,),
    ):
        match = _CLASS_NOTE_RE.search(str(row["text"] or ""))
        if not match:
            continue
        notes.append(
            {
                "page_uid": str(row["page_uid"]),
                "text": str(row["text"]),
                "from_mark": match.group(1).upper(),
                "to_mark": match.group(2).upper(),
                "bbox": (
                    float(row["x0"]),
                    float(row["y0"]),
                    float(row["x1"]),
                    float(row["y1"]),
                ),
            }
        )
    return notes


def _note_covers(note: Mapping[str, Any], mark: str) -> bool:
    prefix = "".join(ch for ch in mark if ch.isalpha())
    number_text = mark[len(prefix) :]
    from_mark = str(note.get("from_mark") or "")
    to_mark = str(note.get("to_mark") or "")
    if not prefix or not number_text.isdigit():
        return False
    if not from_mark.startswith(prefix) or not to_mark.startswith(prefix):
        return False
    try:
        number = int(number_text)
        low = int(from_mark[len(prefix) :])
        high = int(to_mark[len(prefix) :])
    except ValueError:
        return False
    return min(low, high) <= number <= max(low, high)


def _scale_from_view(row: Mapping[str, Any]) -> int | None:
    import json

    try:
        scales = [int(value) for value in json.loads(row["applicable_scales_json"] or "[]")]
    except (TypeError, ValueError):
        return None
    if len(scales) != 1:
        return None
    scale = scales[0]
    return scale if 5 <= scale <= 500 else None


def _footprint_from_association(raw: Any) -> tuple[tuple[float, float, float, float], str] | None:
    association = _json_object(raw)
    if not isinstance(association, Mapping):
        return None
    footprint = association.get("footprint")
    if not isinstance(footprint, (list, tuple)) or len(footprint) != 4:
        return None
    try:
        values = tuple(float(value) for value in footprint)
    except (TypeError, ValueError):
        return None
    if values[2] - values[0] <= 0 or values[3] - values[1] <= 0:
        return None
    style = str(association.get("footprint_style") or "")
    return values, style


def _view_dimension_footprints(
    db: Any, run_id: str, page_uid: str, view_key: str
) -> list[dict[str, Any]]:
    """Supported native mm dimensions in one view with an associated footprint."""

    if not _table_exists(db, "dimension_annotations"):
        return []
    rows = db.conn.execute(
        "SELECT annotation_key, printed_value, orientation, association_json, "
        "scale_agreement, view_scale_status, view_assignment, unit_status, "
        "printed_unit, evidence_json, status "
        "FROM dimension_annotations WHERE run_id = ? AND page_uid = ? "
        "AND view_key = ? AND status = 'supported' AND annotation_kind = 'linear_dimension'",
        (run_id, page_uid, view_key),
    )
    out: list[dict[str, Any]] = []
    for row in rows:
        if str(row["view_scale_status"] or "") != "explicit":
            continue
        if str(row["view_assignment"] or "") in ("unknown", "ambiguous"):
            continue
        if str(row["unit_status"] or "") not in _MM_UNIT_STATUSES:
            continue
        if str(row["printed_unit"] or "") not in ("", "mm"):
            continue
        if not int(row["scale_agreement"] or 0):
            continue
        association = _json_object(row["evidence_json"]).get("evidence_origin")
        if str(association or "native") != "native":
            continue
        parsed = _footprint_from_association(row["association_json"])
        if parsed is None:
            continue
        footprint, style = parsed
        out.append(
            {
                "printed_value": float(row["printed_value"]),
                "orientation": str(row["orientation"] or ""),
                "footprint": footprint,
                "footprint_style": style,
                "scale_agreement": True,
            }
        )
    return out


def _discover_types(
    db: Any,
    run_id: str,
    project_by_page: Mapping[str, str],
    class_notes: Sequence[Mapping[str, Any]],
) -> tuple[list[FoundationType], Counter, dict[str, list[str]]]:
    if not _table_exists(db, "drawing_views"):
        return [], Counter(), {}
    refused: Counter = Counter()
    refused_by_page: dict[str, list[str]] = defaultdict(list)
    by_mark: dict[tuple[str, str], list[FoundationType]] = defaultdict(list)
    for row in db.conn.execute(
        "SELECT view_key, page_uid, heading, scope_kind, applicable_scales_json, "
        "scale_status FROM drawing_views WHERE run_id = ?",
        (run_id,),
    ):
        heading = str(row["heading"] or "")
        match = _TYPE_HEADING_RE.search(heading)
        if not match:
            continue
        page_uid = str(row["page_uid"])
        mark = match.group(1).upper()
        if str(row["scope_kind"] or "").lower() != "plan":
            refused["type_view_not_plan"] += 1
            refused_by_page[page_uid].append("type_view_not_plan")
            continue
        if str(row["scale_status"] or "") != "explicit":
            refused["type_scale_not_explicit"] += 1
            refused_by_page[page_uid].append("type_scale_not_explicit")
            continue
        scale = _scale_from_view(row)
        if scale is None:
            refused["type_scale_ambiguous"] += 1
            refused_by_page[page_uid].append("type_scale_ambiguous")
            continue
        project = project_by_page.get(page_uid)
        if not project:
            refused[REFUSAL_PROJECT_UNAVAILABLE] += 1
            refused_by_page[page_uid].append(REFUSAL_PROJECT_UNAVAILABLE)
            continue
        if db.get_page_geometry_version(page_uid) != TAGGED_DIMENSION_EXTRACTOR_VERSION:
            refused[REFUSAL_GEOMETRY] += 1
            refused_by_page[page_uid].append(REFUSAL_GEOMETRY)
            continue
        mm_per_pt = 25.4 / 72.0 * scale
        dims = _view_dimension_footprints(db, run_id, page_uid, str(row["view_key"]))
        candidates: dict[tuple[float, ...], dict[str, Any]] = {}
        for dim in dims:
            if dim["footprint_style"] != "solid":
                continue
            footprint = dim["footprint"]
            width_pt = footprint[2] - footprint[0]
            height_pt = footprint[3] - footprint[1]
            width_mm = width_pt * mm_per_pt
            height_mm = height_pt * mm_per_pt
            if not _pad_like(width_mm, height_mm):
                continue
            key = tuple(round(value, 2) for value in footprint)
            entry = candidates.setdefault(
                key,
                {
                    "footprint": footprint,
                    "width_mm": width_mm,
                    "height_mm": height_mm,
                    "h": False,
                    "v": False,
                },
            )
            tolerance = _size_tolerance(width_mm, height_mm)
            if (
                dim["orientation"] == "H"
                and abs(dim["printed_value"] - width_mm) <= tolerance
            ):
                entry["h"] = True
            if (
                dim["orientation"] == "V"
                and abs(dim["printed_value"] - height_mm) <= tolerance
            ):
                entry["v"] = True
        usable = [
            entry
            for entry in candidates.values()
            if entry["h"] or entry["v"]
        ]
        both = [entry for entry in usable if entry["h"] and entry["v"]]
        if not candidates:
            refused[REFUSAL_TYPE_NOT_PAD] += 1
            refused_by_page[page_uid].append(REFUSAL_TYPE_NOT_PAD)
            continue
        if len(both) == 1:
            chosen = both[0]
        elif len(usable) == 1 and not both:
            chosen = usable[0]
        else:
            refused[REFUSAL_TYPE_AMBIGUOUS] += 1
            refused_by_page[page_uid].append(REFUSAL_TYPE_AMBIGUOUS)
            continue
        note_text = next(
            (str(note["text"]) for note in class_notes if _note_covers(note, mark)),
            None,
        )
        by_mark[(project, mark)].append(
            FoundationType(
                mark=mark,
                view_key=str(row["view_key"]),
                page_uid=page_uid,
                scale_denominator=scale,
                heading=heading,
                footprint=tuple(chosen["footprint"]),
                width_mm=float(chosen["width_mm"]),
                height_mm=float(chosen["height_mm"]),
                project_number=project,
                class_note=note_text,
            )
        )
    types: list[FoundationType] = []
    for _key in sorted(by_mark):
        definitions = by_mark[_key]
        # The same mark may have one definition sheet only. Several definitions
        # are accepted only when they agree exactly; otherwise the type is
        # ambiguous and no occurrence is compared against it.
        first = definitions[0]
        tolerance = _size_tolerance(first.width_mm, first.height_mm)
        agree = all(
            (
                abs(item.width_mm - first.width_mm) <= tolerance
                and abs(item.height_mm - first.height_mm) <= tolerance
            )
            or (
                abs(item.width_mm - first.height_mm) <= tolerance
                and abs(item.height_mm - first.width_mm) <= tolerance
            )
            for item in definitions[1:]
        )
        if not agree:
            refused[REFUSAL_TYPE_AMBIGUOUS] += 1
            for item in definitions:
                refused_by_page[item.page_uid].append(REFUSAL_TYPE_AMBIGUOUS)
            continue
        types.append(first)
    return types, refused, refused_by_page


def _plan_pages(db: Any, run_id: str) -> dict[str, tuple[str, int]]:
    """Pages with exactly one page-scope plan view and one explicit scale."""

    if not _table_exists(db, "drawing_views"):
        return {}
    pages: dict[str, tuple[str, int]] = {}
    for row in db.conn.execute(
        "SELECT page_uid, view_key, scope, scope_kind, applicable_scales_json, "
        "scale_status FROM drawing_views WHERE run_id = ? AND scope = 'page' "
        "AND scope_kind = 'plan' AND page_uid IN ("
        "SELECT page_uid FROM drawing_views WHERE run_id = ? "
        "GROUP BY page_uid HAVING COUNT(*) = 1)",
        (run_id, run_id),
    ):
        page_uid = str(row["page_uid"])
        if page_uid in pages:
            # More than one page-scope plan view is ambiguous for this slice.
            pages[page_uid] = (str(row["view_key"]), 0)
            continue
        if str(row["scale_status"] or "") != "explicit":
            pages[page_uid] = (str(row["view_key"]), 0)
            continue
        scale = _scale_from_view(row)
        pages[page_uid] = (str(row["view_key"]), scale or 0)
    return {page: value for page, value in pages.items() if value[1]}


def _page_marks(
    db: Any, run_id: str, page_uid: str, marks: Sequence[str]
) -> list[dict[str, Any]]:
    if not _table_exists(db, "text_spans") or not marks:
        return []
    placeholders = ",".join("?" for _ in marks)
    rows = db.conn.execute(
        f"SELECT text, x0, y0, x1, y1 FROM text_spans WHERE page_uid = ? "
        f"AND text IN ({placeholders})",
        (page_uid, *marks),
    )
    out: list[dict[str, Any]] = []
    for row in rows:
        text = str(row["text"] or "").strip()
        if not _MARK_RE.match(text):
            continue
        out.append(
            {
                "text": text,
                "bbox": (
                    float(row["x0"]),
                    float(row["y0"]),
                    float(row["x1"]),
                    float(row["y1"]),
                ),
            }
        )
    return out


def _gap(mark_bbox: Sequence[float], rect: Any) -> tuple[float, bool]:
    mx0, my0, mx1, my1 = mark_bbox
    dx = max(0.0, max(rect.x0 - mx1, mx0 - rect.x1))
    dy = max(0.0, max(rect.y0 - my1, my0 - rect.y1))
    inside = (
        rect.x0 <= (mx0 + mx1) / 2 <= rect.x1
        and rect.y0 <= (my0 + my1) / 2 <= rect.y1
    )
    return math.hypot(dx, dy), inside


def _discover_occurrences(
    db: Any,
    run_id: str,
    types: Sequence[FoundationType],
    project_by_page: Mapping[str, str],
) -> tuple[list[FoundationOccurrence], Counter, dict[str, list[str]]]:
    refused: Counter = Counter()
    refused_by_page: dict[str, list[str]] = defaultdict(list)
    if not types:
        return [], refused, refused_by_page
    # Type identity is project-scoped: the same printed mark in two projects is
    # not the same foundation type.
    type_by_key = {(item.project_number, item.mark): item for item in types}
    marks = sorted({item.mark for item in types})
    # A page that carries an admitted type definition is a definition sheet; its
    # heading mark must never be re-used as a plan occurrence of the same type.
    type_pages = {item.page_uid for item in types}
    pages = {
        page: value
        for page, value in _plan_pages(db, run_id).items()
        if page not in type_pages
    }
    occurrences: list[FoundationOccurrence] = []
    for page_uid in sorted(pages):
        view_key, scale = pages[page_uid]
        page_marks = _page_marks(db, run_id, page_uid, marks)
        if not page_marks:
            continue
        project = project_by_page.get(page_uid)
        if not project:
            refused[REFUSAL_PROJECT_UNAVAILABLE] += len(page_marks)
            refused_by_page[page_uid].append(REFUSAL_PROJECT_UNAVAILABLE)
            continue
        geometry_version = db.get_page_geometry_version(page_uid)
        if geometry_version != TAGGED_DIMENSION_EXTRACTOR_VERSION:
            refused[REFUSAL_GEOMETRY] += len(page_marks)
            refused_by_page[page_uid].append(REFUSAL_GEOMETRY)
            continue
        geometry = db.get_page_geometry(page_uid)
        if not geometry:
            refused[REFUSAL_GEOMETRY] += len(page_marks)
            refused_by_page[page_uid].append(REFUSAL_GEOMETRY)
            continue
        try:
            index = SpatialIndex(geometry)
            rectangles = index.closed_rectangles(
                min_size_pt=5.0, max_size_pt=900.0, styles=("solid",), limit=4000
            )
        except Exception:
            refused[REFUSAL_GEOMETRY] += len(page_marks)
            refused_by_page[page_uid].append(REFUSAL_GEOMETRY)
            continue
        mm_per_pt = 25.4 / 72.0 * scale
        pad_rectangles = []
        for rect in rectangles:
            width_mm = rect.width * mm_per_pt
            height_mm = rect.height * mm_per_pt
            if _pad_like(width_mm, height_mm):
                pad_rectangles.append((rect, width_mm, height_mm))
        for mark in page_marks:
            type_definition = type_by_key.get((project, mark["text"]))
            if type_definition is None:
                refused[REFUSAL_NO_TYPE] += 1
                refused_by_page[page_uid].append(REFUSAL_NO_TYPE)
                continue
            if project != type_definition.project_number:
                refused[REFUSAL_PROJECT_MISMATCH] += 1
                refused_by_page[page_uid].append(REFUSAL_PROJECT_MISMATCH)
                continue
            scored: list[tuple[float, Any, float, float, bool]] = []
            for rect, width_mm, height_mm in pad_rectangles:
                gap, inside = _gap(mark["bbox"], rect)
                if gap <= MARK_FOOTPRINT_MAX_GAP_PT:
                    scored.append((gap, rect, width_mm, height_mm, inside))
            scored.sort(key=lambda item: item[0])
            if not scored:
                refused[REFUSAL_NO_FOOTPRINT] += 1
                refused_by_page[page_uid].append(REFUSAL_NO_FOOTPRINT)
                continue
            if scored[0][4]:
                refused[REFUSAL_MARK_INSIDE] += 1
                refused_by_page[page_uid].append(REFUSAL_MARK_INSIDE)
                continue
            if len(scored) > 1 and scored[1][0] < scored[0][0] * FOOTPRINT_GAP_FACTOR:
                refused[REFUSAL_COMPETING_FOOTPRINT] += 1
                refused_by_page[page_uid].append(REFUSAL_COMPETING_FOOTPRINT)
                continue
            gap, rect, width_mm, height_mm, _inside = scored[0]
            competing = False
            for other in page_marks:
                if other is mark:
                    continue
                other_gap, other_inside = _gap(other["bbox"], rect)
                if (
                    not other_inside
                    and other_gap <= gap + COMPETING_MARK_GAP_PT
                ):
                    competing = True
                    break
            if competing:
                refused[REFUSAL_COMPETING_MARK] += 1
                refused_by_page[page_uid].append(REFUSAL_COMPETING_MARK)
                continue
            occurrences.append(
                FoundationOccurrence(
                    mark=mark["text"],
                    page_uid=page_uid,
                    view_key=view_key or None,
                    scale_denominator=scale,
                    mark_bbox=tuple(mark["bbox"]),
                    footprint=(
                        float(rect.x0),
                        float(rect.y0),
                        float(rect.x1),
                        float(rect.y1),
                    ),
                    width_mm=width_mm,
                    height_mm=height_mm,
                    gap_pt=float(gap),
                    project_number=project,
                    geometry_version=str(
                        db.get_page_geometry_version(page_uid)
                        or TAGGED_DIMENSION_EXTRACTOR_VERSION
                    ),
                )
            )
    return occurrences, refused, refused_by_page


def _compare(
    types: Sequence[FoundationType], occurrences: Sequence[FoundationOccurrence]
) -> list[FoundationComparison]:
    type_by_key = {
        (item.project_number, item.mark): item for item in types
    }
    comparisons: list[FoundationComparison] = []
    for occurrence in occurrences:
        type_definition = type_by_key.get(
            (occurrence.project_number, occurrence.mark)
        )
        if type_definition is None:
            continue
        tolerance = _size_tolerance(
            type_definition.width_mm,
            type_definition.height_mm,
            occurrence.width_mm,
            occurrence.height_mm,
        )
        direct = (
            abs(occurrence.width_mm - type_definition.width_mm) <= tolerance
            and abs(occurrence.height_mm - type_definition.height_mm) <= tolerance
        )
        rotated = (
            abs(occurrence.width_mm - type_definition.height_mm) <= tolerance
            and abs(occurrence.height_mm - type_definition.width_mm) <= tolerance
        )
        if direct:
            diff_w = occurrence.width_mm - type_definition.width_mm
            diff_h = occurrence.height_mm - type_definition.height_mm
        elif rotated:
            diff_w = occurrence.width_mm - type_definition.height_mm
            diff_h = occurrence.height_mm - type_definition.width_mm
        else:
            diff_w = occurrence.width_mm - type_definition.width_mm
            diff_h = occurrence.height_mm - type_definition.height_mm
        comparisons.append(
            FoundationComparison(
                type_definition=type_definition,
                occurrence=occurrence,
                outcome=OUTCOME_CONSISTENT if (direct or rotated) else OUTCOME_DIFFERENT,
                difference_width_mm=diff_w,
                difference_height_mm=diff_h,
                tolerance_mm=tolerance,
            )
        )
    return comparisons


def detect_foundation_pads(db: Any, run_id: str) -> FoundationPadResult:
    """Run the read-only foundation type/occurrence check for one run."""

    if not (
        _table_exists(db, "drawing_views")
        and _table_exists(db, "dimension_annotations")
        and _table_exists(db, "text_spans")
    ):
        return FoundationPadResult(
            version=FOUNDATION_PAD_VERSION,
            types=(),
            occurrences=(),
            comparisons=(),
            pages_examined=0,
            pages_applicable=0,
        )
    project_by_page = _native_project_numbers(db, run_id)
    class_notes = _class_notes(db, run_id)
    types, type_refused, type_refused_by_page = _discover_types(
        db, run_id, project_by_page, class_notes
    )
    occurrences, occ_refused, occ_refused_by_page = _discover_occurrences(
        db, run_id, types, project_by_page
    )
    comparisons = _compare(types, occurrences)
    refused = Counter()
    refused.update(type_refused)
    refused.update(occ_refused)
    refused_by_page: dict[str, list[str]] = defaultdict(list)
    for page, reasons in type_refused_by_page.items():
        refused_by_page[page].extend(reasons)
    for page, reasons in occ_refused_by_page.items():
        refused_by_page[page].extend(reasons)
    pages = {
        str(row["page_uid"])
        for row in db.conn.execute(
            "SELECT page_uid FROM run_pages WHERE run_id = ?", (run_id,)
        )
    }
    applicable_pages = {item.page_uid for item in types} | {
        item.page_uid for item in occurrences
    }
    return FoundationPadResult(
        version=FOUNDATION_PAD_VERSION,
        types=tuple(types),
        occurrences=tuple(occurrences),
        comparisons=tuple(comparisons),
        pages_examined=len(pages),
        pages_applicable=len(applicable_pages),
        refused=refused,
        refused_by_page={
            page: dict(Counter(reasons)) for page, reasons in refused_by_page.items()
        },
    )


def candidate_pages(db: Any, run_id: str) -> tuple[str, ...]:
    """Cheap page selection for the adaptive planner.

    A page can contribute when it carries a foundation type heading or a
    standalone printed mark from an admitted-looking type family. The rule
    re-validates all evidence; this is never evidence by itself.
    """

    if not _table_exists(db, "text_spans") or not _table_exists(db, "run_pages"):
        return ()
    pages: set[str] = set()
    # A foundation type heading or class note, or a standalone type-family mark
    # on a page-scope plan view. A mark on an unrelated sheet is not selected.
    for row in db.conn.execute(
        "SELECT DISTINCT ts.page_uid FROM text_spans ts "
        "JOIN run_pages rp ON rp.page_uid = ts.page_uid "
        "WHERE rp.run_id = ? AND (ts.text LIKE '%ndirst%' "
        "OR ts.text LIKE 'Foundation%' OR ts.text LIKE 'Footing%')",
        (run_id,),
    ):
        pages.add(str(row["page_uid"]))
    if _table_exists(db, "drawing_views"):
        for row in db.conn.execute(
            "SELECT DISTINCT ts.page_uid FROM text_spans ts "
            "JOIN run_pages rp ON rp.page_uid = ts.page_uid "
            "JOIN drawing_views v ON v.page_uid = ts.page_uid "
            "WHERE rp.run_id = ? AND v.scope = 'page' AND v.scope_kind = 'plan' "
            "AND v.scale_status = 'explicit' AND (v.heading LIKE '%Grunnmynd%' "
            "OR v.heading LIKE '%Undirst%' OR v.heading LIKE '%Foundation%' "
            "OR v.heading LIKE '%Footing%') AND ts.text GLOB 'U[0-9]*'",
            (run_id,),
        ):
            pages.add(str(row["page_uid"]))
    return tuple(sorted(pages))


# ---------------------------------------------------------------------------
# Rule
# ---------------------------------------------------------------------------


def summarise_for_coverage(db: Any, run_id: str) -> dict[str, Any]:
    """Project the latest persisted R-J2 evaluation for the review contract."""

    if not _table_exists(db, "detection_runs") or not _table_exists(
        db, "rule_evaluations"
    ):
        return {}
    detection = db.conn.execute(
        """
        SELECT re.detection_id
        FROM rule_evaluations re
        JOIN detection_runs dr ON dr.detection_id = re.detection_id
        WHERE dr.run_id = ? AND re.rule_id = ?
        ORDER BY re.rowid DESC
        LIMIT 1
        """,
        (run_id, FOUNDATION_PAD_RULE_ID),
    ).fetchone()
    if detection is None:
        return {}
    rows = db.conn.execute(
        "SELECT scope_kind, scope_key, outcome, records_examined, "
        "records_applicable, details_json FROM rule_evaluations "
        "WHERE detection_id = ? AND rule_id = ?",
        (str(detection["detection_id"]), FOUNDATION_PAD_RULE_ID),
    ).fetchall()
    if not rows:
        return {}
    pages_evaluated = 0
    pages_applicable = 0
    type_definitions = 0
    occurrences = 0
    completed = 0
    consistent = 0
    inconsistent = 0
    refused: Counter = Counter()
    for row in rows:
        if str(row["scope_kind"]) != "drawing":
            continue
        pages_evaluated += 1
        if int(row["records_applicable"] or 0):
            pages_applicable += 1
        details = _json_object(row["details_json"])
        type_definitions += int(details.get("type_definitions") or 0)
        occurrences += int(details.get("occurrences") or 0)
        completed += int(details.get("completed_checks") or 0)
        consistent += int(details.get("consistent") or 0)
        inconsistent += int(details.get("inconsistent") or 0)
        for reason, count in (details.get("refused_counts") or {}).items():
            refused[str(reason)] += int(count or 0)
    status = "completed"
    if not completed:
        status = "partial" if (type_definitions or occurrences or refused) else "not_applicable"
    return {
        "version": FOUNDATION_PAD_VERSION,
        "authority": FOUNDATION_PAD_AUTHORITY,
        "status": status,
        "pages_evaluated": pages_evaluated,
        "pages_applicable": pages_applicable,
        "type_definitions": type_definitions,
        "occurrences": occurrences,
        "completed_checks": completed,
        "consistent": consistent,
        "inconsistent": inconsistent,
        "refused_candidates": dict(sorted(refused.items())),
        "explanation_is": (
            "Undirstöðugerð er skilgreind úr sérstakri gerðarsýn á teikningu: "
            "prentuð gerðarheiti, skýr mælikvarði og lokuð þversniðsgeometría sem "
            "studd er af víddum á báðum ásum. Hver staðsetning sama merkis á "
            "grunnmynd er borin saman við þá gerð eftir rúmfræði, ekki eftir því "
            "hvort prentuðu gildin séu jöfn. Samanburðurinn er vélræn ábending um "
            "ósamræmi í stærð, ekki staðfest hönnunarvilla og ekki fullyrðing um "
            "að um sama líkamlega undirstöðu sé að ræða."
        ),
    }


class FoundationPadTypeConsistency(Rule):
    """R-J2 — a foundation-plan occurrence differs from its type drawing."""

    rule_id = FOUNDATION_PAD_RULE_ID
    rule_version = FOUNDATION_PAD_VERSION
    category = FOUNDATION_PAD_CATEGORY
    title_is = "Undirstaða á grunnmynd passar ekki við gerðarteikningu"
    description_is = (
        "Ber saman stærð undirstöðu á grunnmynd við þá undirstöðugerð sem "
        "sérstök gerðarsýn skilgreinir. Gerðin og staðsetningin eru auðkennd "
        "með prentuðu merki og lokuðu rúmfræðilegu þversniði; prentuðu "
        "mæligildin eru ekki notuð til að velja eða para saman. Mismunur er "
        "vélræn ábending um stærðarósamræmi, ekki staðfest hönnunarvilla og "
        "ekki fullyrðing um sama líkamlega undirstöðu."
    )
    default_severity = SEV_INQUIRY
    requires = ("drawing_views", "dimension_annotations", "text_spans")

    def evaluate(self, ctx: RuleContext) -> RuleResult:
        result = RuleResult(self.rule_id, self.rule_version)
        try:
            detection = detect_foundation_pads(ctx.db, ctx.run_id)
        except Exception as exc:  # fail closed; never a fabricated difference
            result.add_eval(
                "run",
                ctx.run_id,
                EVAL_NOT_APPLICABLE,
                examined=0,
                applicable=0,
                reason=(
                    "foundation type evidence could not be read: "
                    f"{type(exc).__name__}"
                ),
            )
            return result

        types_by_page: dict[str, list[FoundationType]] = defaultdict(list)
        for item in detection.types:
            types_by_page[item.page_uid].append(item)
        occurrences_by_page: dict[str, list[FoundationComparison]] = defaultdict(list)
        for item in detection.comparisons:
            occurrences_by_page[item.occurrence.page_uid].append(item)

        for page_uid in sorted(ctx.page_index_by_page):
            type_items = types_by_page.get(page_uid, [])
            comparisons = occurrences_by_page.get(page_uid, [])
            refused = detection.refused_by_page.get(page_uid, {})
            if not type_items and not comparisons:
                reason = (
                    "no admitted foundation type view or plan occurrence was "
                    "qualified on this page"
                )
                if refused:
                    reason += f"; refused evidence: {_refusal_phrase(refused)}"
                result.add_eval(
                    "drawing",
                    page_uid,
                    EVAL_NOT_APPLICABLE,
                    examined=0,
                    applicable=0,
                    reason=reason,
                    details={"refused_counts": dict(refused)},
                )
                continue
            inconsistent = [item for item in comparisons if item.different]
            details = {
                "type_definitions": len(type_items),
                "occurrences": len(comparisons),
                "completed_checks": len(comparisons),
                "consistent": len(comparisons) - len(inconsistent),
                "inconsistent": len(inconsistent),
                "refused_counts": dict(refused),
                "foundation_pad_version": detection.version,
            }
            if inconsistent:
                result.add_eval(
                    "drawing",
                    page_uid,
                    EVAL_CANDIDATE,
                    examined=len(comparisons),
                    applicable=1,
                    reason=(
                        f"{len(inconsistent)} foundation plan occurrence(s) "
                        "differ from their type drawing"
                    ),
                    details=details,
                )
                for item in inconsistent:
                    result.candidates.append(self._candidate(ctx, item))
            elif comparisons:
                result.add_eval(
                    "drawing",
                    page_uid,
                    EVAL_CLEAN,
                    examined=len(comparisons),
                    applicable=1,
                    reason=(
                        f"{len(comparisons)} foundation plan occurrence(s) match "
                        "their type drawing within the documented tolerance"
                    ),
                    details=details,
                )
            else:
                result.add_eval(
                    "drawing",
                    page_uid,
                    EVAL_CLEAN,
                    examined=0,
                    applicable=1,
                    reason=(
                        "a foundation type definition was admitted on this page; "
                        "its plan occurrences were compared on their own pages"
                    ),
                    details=details,
                )

        result.add_eval(
            "run",
            ctx.run_id,
            EVAL_CANDIDATE
            if detection.inconsistent
            else (EVAL_CLEAN if detection.completed_checks else EVAL_NOT_APPLICABLE),
            examined=len(detection.occurrences),
            applicable=detection.pages_applicable,
            reason=(
                f"{len(detection.types)} foundation type definition(s) and "
                f"{len(detection.occurrences)} plan occurrence(s) were qualified; "
                f"{detection.completed_checks} completed comparison(s), "
                f"{detection.consistent} consistent, "
                f"{detection.inconsistent} different"
            ),
            details={
                "type_definitions": len(detection.types),
                "occurrences": len(detection.occurrences),
                "completed_checks": detection.completed_checks,
                "consistent": detection.consistent,
                "inconsistent": detection.inconsistent,
                "pages_examined": detection.pages_examined,
                "pages_applicable": detection.pages_applicable,
                "refused_counts": dict(detection.refused),
                "foundation_pad_version": detection.version,
            },
        )
        return result

    def _candidate(self, ctx: RuleContext, item: FoundationComparison) -> Any:
        type_definition = item.type_definition
        occurrence = item.occurrence
        type_page = type_definition.page_uid
        occurrence_page = occurrence.page_uid
        type_rel = ctx.rel_path(type_page)
        occurrence_rel = ctx.rel_path(occurrence_page)
        type_id = ctx.drawing_id(type_page)
        occurrence_id = ctx.drawing_id(occurrence_page)
        evidence: list[EvidenceRef] = [
            EvidenceRef(
                side="source",
                role="foundation_type_view_heading",
                anchor_text=type_definition.heading,
                page_uid=type_page,
                rel_path=type_rel,
                target_identifier=type_definition.mark,
                note=(
                    "dedicated foundation type view at "
                    f"1:{type_definition.scale_denominator}; footprint "
                    f"{type_definition.width_mm:.0f} x "
                    f"{type_definition.height_mm:.0f} mm"
                ),
                ordinal=0,
            ),
            EvidenceRef(
                side="source",
                role="foundation_type_footprint",
                anchor_text=type_definition.heading,
                page_uid=type_page,
                rel_path=type_rel,
                target_identifier=type_definition.mark,
                x0=type_definition.footprint[0],
                y0=type_definition.footprint[1],
                x1=type_definition.footprint[2],
                y1=type_definition.footprint[3],
                note=(
                    "closed native type footprint at "
                    f"1:{type_definition.scale_denominator}; measured "
                    f"{type_definition.width_mm:.0f} x "
                    f"{type_definition.height_mm:.0f} mm"
                ),
                ordinal=1,
            ),
            EvidenceRef(
                side="target",
                role="foundation_plan_mark",
                anchor_text=occurrence.mark,
                page_uid=occurrence_page,
                rel_path=occurrence_rel,
                target_identifier=occurrence.mark,
                x0=occurrence.mark_bbox[0],
                y0=occurrence.mark_bbox[1],
                x1=occurrence.mark_bbox[2],
                y1=occurrence.mark_bbox[3],
                note=(
                    "printed foundation type mark next to the plan footprint"
                ),
                ordinal=2,
            ),
            EvidenceRef(
                side="target",
                role="foundation_plan_footprint",
                anchor_text=occurrence.mark,
                page_uid=occurrence_page,
                rel_path=occurrence_rel,
                target_identifier=occurrence.mark,
                x0=occurrence.footprint[0],
                y0=occurrence.footprint[1],
                x1=occurrence.footprint[2],
                y1=occurrence.footprint[3],
                note=(
                    "closed native plan footprint at "
                    f"1:{occurrence.scale_denominator}; measured "
                    f"{occurrence.width_mm:.0f} x {occurrence.height_mm:.0f} mm"
                ),
                ordinal=3,
            ),
        ]
        summary = (
            f"Á blaðinu {occurrence_id or occurrence_rel or occurrence_page} er "
            f"undirstaða {occurrence.mark} teiknuð "
            f"{occurrence.width_mm:.0f} × {occurrence.height_mm:.0f} mm, en "
            f"gerðarteikningin {type_id or type_rel or type_page} skilgreinir "
            f"{type_definition.width_mm:.0f} × "
            f"{type_definition.height_mm:.0f} mm."
        )
        detail = (
            f"Gerð {type_definition.mark} er skilgreind í sérstakri gerðarsýn "
            f"„{type_definition.heading}“ á blaðinu {type_rel or type_page} "
            f"(auðkenni {type_id or 'óþekkt'}) á mælikvarða "
            f"1:{type_definition.scale_denominator}. Lokað þversnið "
            f"{type_definition.width_mm:.0f} × {type_definition.height_mm:.0f} mm "
            "er stutt af skráðum víddum á báðum ásum. Á blaðinu "
            f"{occurrence_rel or occurrence_page} (auðkenni "
            f"{occurrence_id or 'óþekkt'}) er sama merki "
            f"({occurrence.mark}) næst lokuðu þversniði sem mælist "
            f"{occurrence.width_mm:.0f} × {occurrence.height_mm:.0f} mm á "
            f"mælikvarða 1:{occurrence.scale_denominator}. Munur: "
            f"{item.difference_width_mm:+.0f} × "
            f"{item.difference_height_mm:+.0f} mm; leyfður "
            f"námunarmunur {item.tolerance_mm:.0f} mm. Pörunin byggir á "
            "prentuðu gerðarmerki og rúmfræði, ekki á því að prentuðu "
            "mæligildin séu jöfn. Þetta er vélræn ábending um stærðarósamræmi "
            "milli gerðar og grunnmyndar; ekki er fullyrt að um hönnunarvillu "
            "sé að ræða, hvor stærðin er rétt, eða að um sama líkamlega "
            "undirstöðu sé að ræða."
        )
        return make_candidate(
            self,
            confidence=CONF_STRONG,
            severity=SEV_INQUIRY,
            title_is=self.title_is,
            summary_is=summary,
            detail_is=detail,
            reviewer_action_is=(
                "Berðu saman stærð undirstöðunnar á grunnmyndinni og "
                "gerðarteikninguna og staðfestu hvort merkið, stærðin eða "
                "gerðin er rétt."
            ),
            uncertainty_is=(
                "Sama gerð getur verið notuð við ólíkar aðstæður; stærðarósamræmi "
                "er rannsóknaratriði, ekki staðfest villa."
            ),
            source_identifier=occurrence_id,
            target_identifiers=[occurrence.mark, type_id or type_definition.heading],
            comparison={
                "mark": occurrence.mark,
                "project_number": occurrence.project_number,
                "type_page_uid": type_page,
                "occurrence_page_uid": occurrence_page,
                "type_view_key": type_definition.view_key,
                "type_scale": type_definition.scale_denominator,
                "occurrence_scale": occurrence.scale_denominator,
                "type_footprint": [round(value, 3) for value in type_definition.footprint],
                "occurrence_footprint": [
                    round(value, 3) for value in occurrence.footprint
                ],
                "type_mm": [
                    round(type_definition.width_mm, 3),
                    round(type_definition.height_mm, 3),
                ],
                "occurrence_mm": [
                    round(occurrence.width_mm, 3),
                    round(occurrence.height_mm, 3),
                ],
                "difference_mm": [
                    round(item.difference_width_mm, 3),
                    round(item.difference_height_mm, 3),
                ],
                "tolerance_mm": round(item.tolerance_mm, 3),
                "authority": FOUNDATION_PAD_AUTHORITY,
                "physical_instance_identity": False,
                "printed_value_used_for_identity": False,
                "foundation_pad_version": FOUNDATION_PAD_VERSION,
            },
            fingerprint_seed=(
                "foundation_pad",
                occurrence.project_number,
                occurrence.mark,
                occurrence_page,
                round(occurrence.footprint[0], 2),
                round(occurrence.footprint[1], 2),
                round(occurrence.footprint[2], 2),
                round(occurrence.footprint[3], 2),
            ),
            group_key=stable_hash(
                "group", self.rule_id, occurrence.project_number, occurrence.mark
            ),
            drawings=[
                ctx.drawing_ref("source", type_page, 0),
                ctx.drawing_ref("target", occurrence_page, 1),
            ],
            evidence=evidence,
        )


def _refusal_phrase(counts: Mapping[str, int]) -> str:
    labels = {
        REFUSAL_NO_TYPE: "no admitted type definition",
        REFUSAL_TYPE_AMBIGUOUS: "ambiguous type definition",
        REFUSAL_TYPE_NOT_PAD: "type footprint is not pad-shaped",
        REFUSAL_PROJECT_UNAVAILABLE: "native project number unavailable",
        REFUSAL_PROJECT_MISMATCH: "project number differs from the type drawing",
        REFUSAL_NO_SCALE: "no single explicit plan scale",
        REFUSAL_GEOMETRY: "page geometry not current",
        REFUSAL_NO_FOOTPRINT: "no unique pad footprint near the mark",
        REFUSAL_COMPETING_FOOTPRINT: "competing pad footprints",
        REFUSAL_COMPETING_MARK: "competing printed mark",
        REFUSAL_MARK_INSIDE: "mark is inside the footprint",
        REFUSAL_NOT_PAD: "occurrence footprint is not pad-shaped",
    }
    return "; ".join(
        f"{count} x {labels.get(reason, reason)}"
        for reason, count in sorted(counts.items())
    )


__all__ = [
    "FOUNDATION_PAD_AUTHORITY",
    "FOUNDATION_PAD_CATEGORY",
    "FOUNDATION_PAD_RULE_ID",
    "FOUNDATION_PAD_VERSION",
    "OUTCOME_CONSISTENT",
    "OUTCOME_DIFFERENT",
    "FoundationComparison",
    "FoundationOccurrence",
    "FoundationPadResult",
    "FoundationPadTypeConsistency",
    "FoundationType",
    "candidate_pages",
    "detect_foundation_pads",
    "summarise_for_coverage",
]
