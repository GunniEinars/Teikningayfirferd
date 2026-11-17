"""CR11 — door/window opening property consistency (R-J4).

This module implements exactly one bounded engineering-property check for
printed door/window opening types:

* the schedule page states that all of its dimensions are *fabrication*
  dimensions (``ÖLL MÁL ERU SMÍÐAMÁL``);
* a separate elevation page is explicitly titled ``GATMÁL`` (hole dimensions);
* a type mark (``H`` = door, ``G`` = window) is associated with one closed
  opening rectangle and its two orthogonal dimension texts by **native
  geometry and the page's declared scale**, never by equal values;
* only readings with the *same* measurement basis are compared. A schedule
  fabrication reading and a ``GATMÁL`` hole reading are different engineering
  quantities. They are refused with an explicit ``incompatible_measurement_basis``
  reason; the observed numeric difference is not treated as a discrepancy.

Why the source PDF is read
--------------------------
The normal index deliberately persists only non-zero solid/dashed strokes and
short extension ticks. Architectural schedule/elevation outlines in the real
corpus are zero-width ``hair`` strokes, so the persisted geometry cannot
reconstruct the opening rectangle. This module reads the *already registered*
source PDF for the few pages that carry an explicit door/window schedule or
``GATMÁL`` title, verifies the registered SHA-256 first, and does not write any
geometry or index row. It is a bounded source-evidence reader for this one
check, not a second indexing or comparison pipeline.

Authority
---------
Every comparison is type-level, deterministic and advisory
(``advisory_type_level_opening_property``). It is never a confirmed design
defect, never a physical-instance identity, and never a claim that a printed
value establishes which opening corresponds to which drawing.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping, Sequence

from .constants import (
    CAT_OPENING_PROPERTY,
    CONF_STRONG,
    EVAL_CANDIDATE,
    EVAL_CLEAN,
    EVAL_NOT_APPLICABLE,
    SEV_INQUIRY,
)
from .findings import EvidenceRef, Rule, RuleContext, RuleResult, make_candidate
from .index_store import stable_hash
from .messages import cat_opening_property as OP
from .messages import glossary as GL
from .profiles import norm_identifier
from .skill_dimension import (
    DIM_BASIS_NATIVE_GENERAL_ANNOTATION,
    DimensionConflict,
    DimensionObservation,
    VALID_OK,
    VALID_QUARANTINED,
    compare_dimension_pairs,
)

#: 1.1.0 (EV-15B-8J): the page identity is read through the identity guard's
#: effective view, so a rejected sheet number never forms a series or a label.
OPENING_PROPERTY_VERSION = "1.1.0"
OPENING_PROPERTY_RULE_ID = "R-J4"
OPENING_PROPERTY_AUTHORITY = "advisory_type_level_opening_property"

#: The schedule's own printed basis statement. The rule does not infer a
#: fabrication basis from a title alone.
FABRICATION_BASIS = "fabrication_dimension"
HOLE_BASIS = "hole_dimension"

OUTCOME_CONSISTENT = "consistent_opening_property"
OUTCOME_DIFFERENT = "different_opening_property"

PROPERTY_WIDTH = "opening_width"
PROPERTY_HEIGHT = "opening_height"

#: A printed millimetre dimension of a building opening. The lower bound
#: excludes levels, counts and sheet-zone numbers; the upper bound excludes
#: drawing numbers and project totals.
MIN_MM = 200.0
MAX_MM = 12000.0
#: A printed opening dimension above these bounds is a wall/view overall
#: dimension or another annotation, not a door/window property.
MAX_OPENING_WIDTH_MM = 8000.0
MAX_OPENING_HEIGHT_MM = 4000.0
#: The drawn extent and the printed value must agree with a scale declared on
#: the same page. The real corpus drawings are not always exactly to scale, so
#: this is deliberately looser than the 2 % dimension-annotation tolerance; it
#: only qualifies the *unit/scale cohort*, never the value comparison.
MAX_SCALE_ERROR = 0.12
#: A value must lie near its rectangle edge, not inside the opening.
MIN_TEXT_EDGE_GAP_PT = 4.0
MAX_TEXT_EDGE_GAP_PT = 180.0
#: Two dimension texts at nearly the same distance are not a nearest-wins
#: choice; the property is refused as ambiguous.
AMBIGUITY_GAP_PT = 3.0
#: The schedule rectangle must cover the local drawing extent. A panel of a
#: multi-panel window is to scale as well, but it is not the overall opening;
#: without this guard a panel width could be mistaken for the type width.
LOCAL_EXTENT_FRACTION = 0.72

MARK_RE = re.compile(r"^([HG])([1-9][0-9]?)$", re.IGNORECASE)
BARE_MM_RE = re.compile(r"^\d{3,5}$")
SCALE_RE = re.compile(r"1\s*[:.]\s*(\d+)")
_FABRICATION_NOTE_RE = re.compile(
    r"SM[IÍ][DÐ]AM[AÁ]L|FABRICATION\s+DIMENSION", re.IGNORECASE
)
_HOLE_TITLE_RE = re.compile(r"GATM[AÁ]L|HOLE\s+DIMENSION|OPENING\s+DIMENSION", re.IGNORECASE)
_SCHEDULE_TITLE_WORDS = ("HUR", "GLUGG", "DOOR", "WINDOW")
_SCHEDULE_CUE_WORDS = ("TEIKNING", "SKR", "SCHEDULE", "YFIRLIT")

REFUSAL_SOURCE_MISSING = "source_file_missing"
REFUSAL_SOURCE_CHANGED = "source_content_mismatch"
#: A legacy/malformed run_files row without a registered SHA-256 cannot be
#: verified. The bounded source read fails closed instead of opening unverified
#: bytes.
REFUSAL_SOURCE_UNVERIFIED = "source_hash_unavailable"
REFUSAL_SOURCE_UNREADABLE = "source_unreadable"
REFUSAL_NO_BASIS = "measurement_basis_unproven"
REFUSAL_NO_GEOMETRY = "no_closed_opening_rectangle"
REFUSAL_AMBIGUOUS_GEOMETRY = "ambiguous_opening_rectangle"
REFUSAL_NOT_OVERALL = "rectangle_is_not_the_overall_opening"
REFUSAL_NO_WIDTH = "width_dimension_not_associated"
REFUSAL_NO_HEIGHT = "height_dimension_not_associated"
REFUSAL_AMBIGUOUS_DIMENSION = "ambiguous_dimension_text"
REFUSAL_UNIT = "millimetre_unit_not_declared"
REFUSAL_NO_SCALE = "no_declared_scale"
REFUSAL_INCOMPATIBLE_BASIS = "incompatible_measurement_basis"
REFUSAL_GROUP_CAPPED = "observation_group_capped"
REFUSAL_COMPARISON_INCOMPATIBLE = "comparison_incompatible"
REFUSAL_IMPLAUSIBLE = "implausible_opening_dimension"
REFUSAL_SAME_VIEW_DISAGREEMENT = "same_view_disagreement"
#: Two printed readings of the same type and property on one page are not two
#: independent views. If they disagree, the page cannot corroborate either
#: reading and the claim is refused for this pass.
REFUSAL_SAME_PAGE_DISAGREEMENT = "same_page_disagreement"


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class OpeningPropertyObservation:
    mark: str
    element_class: str
    project_number: str | None
    series: str
    property_kind: str
    basis: str
    value_mm: float
    raw_value: str
    unit: str
    page_uid: str
    view_key: str
    scale_denominator: int
    drawing_identifier: str | None
    heading: str
    source_rel_path: str | None
    page_index: int
    mark_bbox: tuple[float, float, float, float]
    rectangle: tuple[float, float, float, float]
    text_bbox: tuple[float, float, float, float]
    scale_error: float
    evidence_origin: str = "native_text+native_vector+declared_scale"

    def to_dimension(self) -> DimensionObservation:
        x = (self.text_bbox[0] + self.text_bbox[2]) / 2.0
        y = (self.text_bbox[1] + self.text_bbox[3]) / 2.0
        direction = "H" if self.property_kind == PROPERTY_WIDTH else "V"
        return DimensionObservation(
            page_uid=self.page_uid,
            source_identifier=self.drawing_identifier,
            raw_value=self.raw_value,
            value=float(self.value_mm),
            unit="mm",
            family="length",
            direction=direction,
            element_identifier=self.mark,
            property_name=self.property_kind,
            pdf_x=x,
            pdf_y=y,
            evidence_text=(
                f"{self.raw_value} mm, {self.basis}, "
                f"1:{self.scale_denominator}, {self.heading}"
            ),
            basis=DIM_BASIS_NATIVE_GENERAL_ANNOTATION,
            validation_status=VALID_OK,
            unit_basis="declared_scale_geometry_corroborated_mm",
            element_type=self.element_class,
            matching_basis="value_independent_opening_type_mark+declared_scale",
            view_key=self.view_key,
            evidence_geometry={
                "opening_property_version": OPENING_PROPERTY_VERSION,
                "mark": self.mark,
                "property_kind": self.property_kind,
                "basis": self.basis,
                "value_mm": round(self.value_mm, 3),
                "raw_value": self.raw_value,
                "scale_denominator": self.scale_denominator,
                "scale_error": round(self.scale_error, 6),
                "rectangle": [round(v, 3) for v in self.rectangle],
                "mark_bbox": [round(v, 3) for v in self.mark_bbox],
                "text_bbox": [round(v, 3) for v in self.text_bbox],
                "drawing_identifier": self.drawing_identifier,
                "heading": self.heading,
                "source_rel_path": self.source_rel_path,
                "page_index": self.page_index,
                "project_number": self.project_number,
                "series": self.series,
                "evidence_origin": self.evidence_origin,
            },
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "mark": self.mark,
            "element_class": self.element_class,
            "project_number": self.project_number,
            "series": self.series,
            "property_kind": self.property_kind,
            "basis": self.basis,
            "value_mm": round(self.value_mm, 3),
            "raw_value": self.raw_value,
            "unit": self.unit,
            "page_uid": self.page_uid,
            "view_key": self.view_key,
            "scale_denominator": self.scale_denominator,
            "drawing_identifier": self.drawing_identifier,
            "heading": self.heading,
            "source_rel_path": self.source_rel_path,
            "page_index": self.page_index,
            "mark_bbox": [round(v, 3) for v in self.mark_bbox],
            "rectangle": [round(v, 3) for v in self.rectangle],
            "text_bbox": [round(v, 3) for v in self.text_bbox],
            "scale_error": round(self.scale_error, 6),
            "evidence_origin": self.evidence_origin,
        }


@dataclass(frozen=True)
class OpeningPropertyComparison:
    source: OpeningPropertyObservation
    target: OpeningPropertyObservation
    outcome: str
    delta: float

    @property
    def different(self) -> bool:
        return self.outcome == OUTCOME_DIFFERENT

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source.to_dict(),
            "target": self.target.to_dict(),
            "outcome": self.outcome,
            "delta_mm": round(self.delta, 3),
        }


@dataclass(frozen=True)
class BasisRefusal:
    source: OpeningPropertyObservation
    target: OpeningPropertyObservation
    reason: str
    delta_mm: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source.to_dict(),
            "target": self.target.to_dict(),
            "reason": self.reason,
            "delta_mm": round(self.delta_mm, 3),
        }


@dataclass
class OpeningPropertyResult:
    version: str = OPENING_PROPERTY_VERSION
    authority: str = OPENING_PROPERTY_AUTHORITY
    observations: list[OpeningPropertyObservation] = field(default_factory=list)
    comparisons: list[OpeningPropertyComparison] = field(default_factory=list)
    basis_refusals: list[BasisRefusal] = field(default_factory=list)
    refused: Counter = field(default_factory=Counter)
    refused_by_page: dict[str, dict[str, int]] = field(default_factory=dict)
    pages_examined: int = 0
    pages_applicable: int = 0
    schedule_pages: list[str] = field(default_factory=list)
    hole_pages: list[str] = field(default_factory=list)
    transformations: list[dict[str, Any]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    #: Same-page readings of one type/property collapsed into one view. They are
    #: not independent corroboration even when they print different scale
    #: denominators.
    collapsed_duplicates: int = 0

    @property
    def completed_checks(self) -> int:
        return len(self.comparisons)

    @property
    def consistent(self) -> int:
        return sum(1 for item in self.comparisons if not item.different)

    @property
    def inconsistent(self) -> int:
        return sum(1 for item in self.comparisons if item.different)

    @property
    def distinct_claims(self) -> int:
        """Independent type/property claims, not raw page-pair observations."""

        return len(
            {
                (
                    item.source.project_number or "",
                    item.source.series,
                    item.source.mark,
                    item.source.property_kind,
                    item.source.basis,
                )
                for item in self.comparisons
            }
        )

    @property
    def incompatible_basis_claims(self) -> int:
        """Distinct type/property claims refused for a different basis."""

        return len(
            {
                (item.source.mark, item.source.property_kind)
                for item in self.basis_refusals
            }
        )

    @property
    def status(self) -> str:
        if self.completed_checks or self.basis_refusals:
            return "completed"
        if self.observations or self.refused:
            return "partial"
        return "not_applicable"

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "authority": self.authority,
            "status": self.status,
            "schedule_pages": list(self.schedule_pages),
            "hole_pages": list(self.hole_pages),
            "observations": [item.to_dict() for item in self.observations],
            "completed_checks": self.completed_checks,
            "consistent": self.consistent,
            "inconsistent": self.inconsistent,
            "distinct_claims": self.distinct_claims,
            "collapsed_duplicates": self.collapsed_duplicates,
            "comparisons": [item.to_dict() for item in self.comparisons],
            "basis_refusals": [item.to_dict() for item in self.basis_refusals],
            "incompatible_basis_pairs": len(self.basis_refusals),
            "incompatible_basis_claims": self.incompatible_basis_claims,
            "refused_counts": dict(sorted(self.refused.items())),
            "pages_examined": self.pages_examined,
            "pages_applicable": self.pages_applicable,
            "transformations": list(self.transformations),
            "notes": list(self.notes),
        }


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def _table_exists(db: Any, name: str) -> bool:
    try:
        row = db.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)
        ).fetchone()
    except Exception:
        return False
    return row is not None


def _fold(value: str) -> str:
    text = str(value or "").upper()
    for source, target in (
        ("Á", "A"),
        ("Ð", "D"),
        ("É", "E"),
        ("Í", "I"),
        ("Ó", "O"),
        ("Ú", "U"),
        ("Ý", "Y"),
        ("Þ", "TH"),
        ("Æ", "AE"),
        ("Ö", "O"),
    ):
        text = text.replace(source, target)
    return text


def _series(identifier: str | None) -> str:
    """The drawing-number series prefix (``13`` for ``13-16``), as CR10 uses.

    A schedule and an elevation in the same series must be allowed to
    correspond even though their sheet numbers differ. The series is only a
    scope bound; the type mark and the property remain the identity.
    """

    value = norm_identifier(identifier or "")
    match = re.match(r"^([A-Za-z0-9]+)-\d+$", value)
    return match.group(1) if match else value


def _native_project_numbers(db: Any, run_id: str) -> dict[str, str]:
    """Printed project numbers with proven native title-block authority.

    ``titleblock_fields.method`` describes the extraction slot (for example
    ``titleblock_label_slot_above_top``), not the evidence origin, so it cannot
    distinguish a native reading from an OCR or fused one. The per-field origin
    is persisted in the identity evidence. A missing or non-native origin is
    never treated as project authority.
    """

    if not _table_exists(db, "titleblock_fields") or not _table_exists(
        db, "drawing_identities"
    ):
        return {}
    origins_by_page: dict[str, dict[str, str]] = {}
    for row in db.conn.execute(
        "SELECT page_uid, evidence_json FROM drawing_identities WHERE run_id = ?",
        (run_id,),
    ):
        try:
            evidence = json.loads(row["evidence_json"] or "{}")
        except (TypeError, ValueError):
            continue
        raw = evidence.get("titleblock_field_origins") if isinstance(evidence, Mapping) else None
        if not isinstance(raw, Mapping):
            continue
        origins_by_page[str(row["page_uid"])] = {
            str(key): str(value).strip().lower() for key, value in raw.items()
        }
    values_by_page: dict[str, dict[str, str]] = {}
    for row in db.conn.execute(
        "SELECT page_uid, field_key, field_value FROM titleblock_fields "
        "WHERE run_id = ? AND field_key IN ('project_number', 'project_no', 'project')",
        (run_id,),
    ):
        value = str(row["field_value"] or "").strip()
        if not value:
            continue
        values_by_page.setdefault(str(row["page_uid"]), {})[
            str(row["field_key"])
        ] = value
    out: dict[str, str] = {}
    for page_uid, values in values_by_page.items():
        origins = origins_by_page.get(page_uid) or {}
        for key in ("project_number", "project_no", "project"):
            if key in values and origins.get(key) == "native":
                out[page_uid] = values[key]
                break
    return out


def _page_rows(db: Any, run_id: str) -> list[dict[str, Any]]:
    rows = db.conn.execute(
        """
        SELECT rp.page_uid, rp.page_index, rf.run_file_id, rf.rel_path,
               rf.sha256, rf.page_count
        FROM run_pages rp
        JOIN run_files rf ON rf.run_file_id = rp.run_file_id
        WHERE rp.run_id = ?
        ORDER BY rp.page_index, rp.page_uid
        """,
        (run_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def _identity_by_page(db: Any, run_id: str) -> dict[str, dict[str, Any]]:
    if not _table_exists(db, "drawing_identities"):
        return {}
    from .identity_guard import effective_identity_rows

    out: dict[str, dict[str, Any]] = {}
    for row in effective_identity_rows(db.conn, run_id):
        # EV-15B-8J: the guard's effective view; a rejected sheet number is
        # shown exactly like a page with no number.
        out[str(row["page_uid"])] = {
            "page_uid": row["page_uid"],
            "full_identifier": row["full_identifier"],
            "normalized_identifier": row["normalized_identifier"],
            "drawing_title": row["drawing_title"],
            "drawing_type": row["drawing_type"],
            "titleblock_identifier": row["titleblock_identifier"],
            "scale": row["scale"],
        }
    return out


def _spans_by_page(db: Any, run_id: str) -> dict[str, list[dict[str, Any]]]:
    if not _table_exists(db, "text_spans"):
        return {}
    out: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in db.conn.execute(
        "SELECT page_uid, text, x0, y0, x1, y1, direction_x, direction_y, size "
        "FROM text_spans WHERE page_uid IN ("
        "SELECT page_uid FROM run_pages WHERE run_id = ?) ",
        (run_id,),
    ):
        item = dict(row)
        item["text"] = str(item.get("text") or "")
        out[str(item["page_uid"])].append(item)
    return dict(out)


def _source_root(db: Any, run_id: str) -> Path | None:
    row = db.conn.execute("SELECT source_root FROM runs WHERE run_id = ?", (run_id,)).fetchone()
    if not row:
        return None
    value = str(row["source_root"] or "").strip()
    return Path(value) if value else None


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


# ---------------------------------------------------------------------------
# Raw page geometry (bounded source-evidence read)
# ---------------------------------------------------------------------------


def _display_point(rotation: int, width: float, height: float, x: float, y: float):
    if rotation == 90:
        return (height - y, x)
    if rotation == 180:
        return (width - x, height - y)
    if rotation == 270:
        return (y, width - x)
    return (x, y)


def _display_box(rotation: int, width: float, height: float, box):
    ax, ay = _display_point(rotation, width, height, box[0], box[1])
    bx, by = _display_point(rotation, width, height, box[2], box[3])
    return (min(ax, bx), min(ay, by), max(ax, bx), max(ay, by))


def _display_direction(rotation: int, dx: float, dy: float):
    if rotation == 90:
        return (-dy, dx)
    if rotation == 180:
        return (-dx, -dy)
    if rotation == 270:
        return (dy, -dx)
    return (dx, dy)


def _read_axis_lines(page: Any) -> tuple[list[tuple[float, float, float]], list[tuple[float, float, float]]]:
    """Return (horizontal, vertical) axis-aligned strokes in the stored frame.

    Every path item is read, including zero-width hair strokes. Text bounding
    boxes are removed later by comparing candidate rectangles with the indexed
    native text spans.
    """

    horizontal: list[tuple[float, float, float]] = []
    vertical: list[tuple[float, float, float]] = []
    for path in page.get_drawings():
        for item in path.get("items", ()):
            if item[0] == "l":
                p1, p2 = item[1], item[2]
                dx = float(p2.x) - float(p1.x)
                dy = float(p2.y) - float(p1.y)
                if abs(dy) < 0.6 and abs(dx) >= 4.0:
                    horizontal.append((min(p1.x, p2.x), max(p1.x, p2.x), float(p1.y)))
                elif abs(dx) < 0.6 and abs(dy) >= 4.0:
                    vertical.append((min(p1.y, p2.y), max(p1.y, p2.y), float(p1.x)))
            elif item[0] == "re":
                rect = item[1]
                x0, y0, x1, y1 = float(rect.x0), float(rect.y0), float(rect.x1), float(rect.y1)
                horizontal.extend([(x0, x1, y0), (x0, x1, y1)])
                vertical.extend([(y0, y1, x0), (y0, y1, x1)])
    return horizontal, vertical


def _rectangles_near(
    horizontal: Sequence[tuple[float, float, float]],
    vertical: Sequence[tuple[float, float, float]],
    *,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    tolerance: float = 1.2,
) -> list[tuple[float, float, float, float]]:
    """Reconstruct closed axis-aligned rectangles in one local window."""

    hs = [
        (max(a, x0), min(b, x1), y)
        for a, b, y in horizontal
        if y0 - tolerance <= y <= y1 + tolerance and min(b, x1) - max(a, x0) >= 18.0
    ]
    vs = [
        (max(a, y0), min(b, y1), x)
        for a, b, x in vertical
        if x0 - tolerance <= x <= x1 + tolerance and min(b, y1) - max(a, y0) >= 18.0
    ]
    if len(hs) < 2 or len(vs) < 2:
        return []
    ys = sorted({round(y, 1) for _, _, y in hs})
    found: set[tuple[float, float, float, float]] = set()
    for index, ya in enumerate(ys):
        left = [(a, b) for a, b, y in hs if abs(y - ya) <= tolerance]
        for yb in ys[index + 1 :]:
            if yb - ya < 18.0:
                continue
            right = [(a, b) for a, b, y in hs if abs(y - yb) <= tolerance]
            intervals: list[tuple[float, float]] = []
            for a1, b1 in left:
                for a2, b2 in right:
                    a, b = max(a1, a2), min(b1, b2)
                    if b - a >= 18.0:
                        intervals.append((a, b))
            intervals.sort()
            merged: list[list[float]] = []
            for a, b in intervals:
                if merged and a <= merged[-1][1] + 0.5:
                    merged[-1][1] = max(merged[-1][1], b)
                else:
                    merged.append([a, b])
            for a, b in merged:
                if any(
                    abs(x - a) <= tolerance
                    and start <= ya + tolerance
                    and end >= yb - tolerance
                    for start, end, x in vs
                ) and any(
                    abs(x - b) <= tolerance
                    and start <= ya + tolerance
                    and end >= yb - tolerance
                    for start, end, x in vs
                ):
                    found.add((round(a, 3), round(ya, 3), round(b, 3), round(yb, 3)))
    return sorted(found, key=lambda r: -((r[2] - r[0]) * (r[3] - r[1])))


def _rectangle_matches_text(
    rect: tuple[float, float, float, float],
    text_boxes: Sequence[tuple[float, float, float, float]],
    tolerance: float = 2.0,
) -> bool:
    for box in text_boxes:
        if (
            abs(rect[0] - box[0]) <= tolerance
            and abs(rect[1] - box[1]) <= tolerance
            and abs(rect[2] - box[2]) <= tolerance
            and abs(rect[3] - box[3]) <= tolerance
        ):
            return True
    return False


# ---------------------------------------------------------------------------
# Detection
# ---------------------------------------------------------------------------


def _classify_pages(
    db: Any, run_id: str
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (schedule candidates, hole candidates, all pages)."""

    pages = _page_rows(db, run_id)
    identities = _identity_by_page(db, run_id)
    spans = _spans_by_page(db, run_id)
    schedules: list[dict[str, Any]] = []
    holes: list[dict[str, Any]] = []
    for page in pages:
        page_uid = str(page["page_uid"])
        identity = identities.get(page_uid) or {}
        title = _fold(
            str(identity.get("drawing_title") or identity.get("drawing_type") or "")
        )
        filename = _fold(str(page.get("rel_path") or ""))
        text = _fold(" ".join(str(span["text"]) for span in spans.get(page_uid, [])))
        haystack = f"{title} {filename}"
        has_door = any(word in haystack for word in ("HUR", "DOOR"))
        has_window = any(word in haystack for word in ("GLUGG", "WINDOW"))
        has_schedule_cue = any(cue in haystack for cue in _SCHEDULE_CUE_WORDS)
        if has_door and has_window and has_schedule_cue:
            if _FABRICATION_NOTE_RE.search(text):
                page["_basis"] = FABRICATION_BASIS
                schedules.append(page)
            else:
                page["_basis_refusal"] = REFUSAL_NO_BASIS
                schedules.append(page)
            continue
        if _HOLE_TITLE_RE.search(title) or _HOLE_TITLE_RE.search(filename):
            page["_basis"] = HOLE_BASIS
            holes.append(page)
    return schedules, holes, pages


def _scales_for_page(spans: Sequence[Mapping[str, Any]], identity: Mapping[str, Any]) -> list[int]:
    out: set[int] = set()
    for span in spans:
        for match in SCALE_RE.finditer(str(span.get("text") or "")):
            try:
                value = int(match.group(1))
            except ValueError:
                continue
            if 5 <= value <= 500:
                out.add(value)
    scale_text = str(identity.get("scale") or "")
    for match in SCALE_RE.finditer(scale_text):
        try:
            value = int(match.group(1))
        except ValueError:
            continue
        if 5 <= value <= 500:
            out.add(value)
    return sorted(out)


def _display_spans(
    spans: Sequence[Mapping[str, Any]],
    rotation: int,
    width: float,
    height: float,
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for span in spans:
        box = (
            float(span["x0"]),
            float(span["y0"]),
            float(span["x1"]),
            float(span["y1"]),
        )
        display = _display_box(rotation, width, height, box)
        dx, dy = _display_direction(
            rotation,
            float(span.get("direction_x") or 0.0),
            float(span.get("direction_y") or 0.0),
        )
        out.append(
            {
                **dict(span),
                "display": display,
                "display_dx": dx,
                "display_dy": dy,
                "orientation": "H" if abs(dx) >= abs(dy) else "V",
            }
        )
    return out


def _associate_dimension(
    rect: tuple[float, float, float, float],
    spans: Sequence[Mapping[str, Any]],
    *,
    orientation: str,
    scales: Sequence[int],
) -> tuple[Mapping[str, Any], int, float] | tuple[None, None, None]:
    """Find the dimension text whose value agrees with one rectangle edge."""

    if orientation == "H":
        edge = rect[2] - rect[0]
        if edge <= 0:
            return None, None, None
        candidates: list[tuple[float, Mapping[str, Any], int, float]] = []
        for span in spans:
            if span["orientation"] != "H":
                continue
            text = str(span.get("text") or "").strip()
            if not BARE_MM_RE.match(text):
                continue
            value = float(text)
            if not (MIN_MM <= value <= MAX_MM):
                continue
            cx = (span["display"][0] + span["display"][2]) / 2.0
            cy = (span["display"][1] + span["display"][3]) / 2.0
            if not (rect[0] - 15.0 <= cx <= rect[2] + 15.0):
                continue
            # Dimension text commonly sits just inside the opening edge on an
            # elevation and just outside it on a schedule. Distance to the edge
            # is the meaningful bound; being inside is not itself disqualifying.
            gap = min(abs(cy - rect[1]), abs(cy - rect[3]))
            if not (MIN_TEXT_EDGE_GAP_PT <= gap <= MAX_TEXT_EDGE_GAP_PT):
                continue
            match = _scale_match(value / edge, scales)
            if match is None:
                continue
            candidates.append((gap, span, match[0], match[1]))
    else:
        edge = rect[3] - rect[1]
        if edge <= 0:
            return None, None, None
        candidates = []
        for span in spans:
            if span["orientation"] != "V":
                continue
            text = str(span.get("text") or "").strip()
            if not BARE_MM_RE.match(text):
                continue
            value = float(text)
            if not (MIN_MM <= value <= MAX_MM):
                continue
            cx = (span["display"][0] + span["display"][2]) / 2.0
            cy = (span["display"][1] + span["display"][3]) / 2.0
            if not (rect[1] - 15.0 <= cy <= rect[3] + 15.0):
                continue
            gap = min(abs(cx - rect[0]), abs(cx - rect[2]))
            if not (MIN_TEXT_EDGE_GAP_PT <= gap <= MAX_TEXT_EDGE_GAP_PT):
                continue
            match = _scale_match(value / edge, scales)
            if match is None:
                continue
            candidates.append((gap, span, match[0], match[1]))
    if not candidates:
        return None, None, None
    candidates.sort(key=lambda item: (item[0], str(item[1].get("text") or "")))
    best = candidates[0]
    close = [
        item
        for item in candidates[1:]
        if abs(item[0] - best[0]) <= AMBIGUITY_GAP_PT
        and str(item[1].get("text") or "") != str(best[1].get("text") or "")
    ]
    if close:
        return None, None, None
    return best[1], best[2], best[3]


def _scale_match(implied_mm_per_pt: float, scales: Sequence[int]) -> tuple[int, float] | None:
    best: tuple[int, float] | None = None
    for denominator in scales:
        expected = 25.4 / 72.0 * denominator
        if expected <= 0:
            continue
        error = abs(implied_mm_per_pt - expected) / expected
        if error <= MAX_SCALE_ERROR and (best is None or error < best[1]):
            best = (denominator, error)
    return best


def _display_band_extent(
    horizontal: Sequence[tuple[float, float, float]],
    vertical: Sequence[tuple[float, float, float]],
    *,
    rotation: int,
    width: float,
    height: float,
    rect: tuple[float, float, float, float],
    cell: tuple[float, float],
) -> tuple[float, float] | None:
    """Width/height of drawing strokes inside the candidate's own band.

    Dimension lines lie outside the opening band, so they cannot inflate this
    extent. Multi-panel drawings still contribute all panels, which is exactly
    the evidence that a single panel is not the overall opening.
    """

    xs: list[float] = []
    ys: list[float] = []
    chosen_w = rect[2] - rect[0]
    chosen_h = rect[3] - rect[1]
    window = (rect[0] - 60.0, rect[1] - 60.0, rect[2] + 60.0, rect[3] + 60.0)
    for a, b, y in horizontal:
        d0 = _display_point(rotation, width, height, a, y)
        d1 = _display_point(rotation, width, height, b, y)
        seg = (min(d0[0], d1[0]), min(d0[1], d1[1]), max(d0[0], d1[0]), max(d0[1], d1[1]))
        if seg[3] < rect[1] - 2.0 or seg[1] > rect[3] + 2.0:
            continue
        if seg[2] - seg[0] > 1.6 * chosen_w:
            # A sheet-wide table/grid line is not part of the drawing cell.
            continue
        if not (cell[0] <= (seg[0] + seg[2]) / 2.0 <= cell[1]):
            # A stroke belonging to the neighbouring table cell must not
            # inflate this type's drawing extent.
            continue
        left = max(seg[0], window[0])
        right = min(seg[2], window[2])
        if right <= left:
            continue
        xs.extend([left, right])
    for a, b, x in vertical:
        d0 = _display_point(rotation, width, height, x, a)
        d1 = _display_point(rotation, width, height, x, b)
        seg = (min(d0[0], d1[0]), min(d0[1], d1[1]), max(d0[0], d1[0]), max(d0[1], d1[1]))
        if seg[2] < rect[0] - 2.0 or seg[0] > rect[2] + 2.0:
            continue
        if seg[3] - seg[1] > 1.6 * chosen_h:
            continue
        top = max(seg[1], window[1])
        bottom = min(seg[3], window[3])
        if bottom <= top:
            continue
        ys.extend([top, bottom])
    if not xs or not ys:
        return None
    return (max(xs) - min(xs), max(ys) - min(ys))


def _choose_rectangle(
    rects: Sequence[tuple[float, float, float, float]],
    *,
    mark_box: tuple[float, float, float, float],
    basis: str,
    text_boxes: Sequence[tuple[float, float, float, float]],
) -> tuple[tuple[float, float, float, float] | None, str | None]:
    mx = (mark_box[0] + mark_box[2]) / 2.0
    my = (mark_box[1] + mark_box[3]) / 2.0
    candidates: list[tuple[float, tuple[float, float, float, float]]] = []
    for rect in rects:
        width = rect[2] - rect[0]
        height = rect[3] - rect[1]
        if width < 22.0 or height < 22.0 or width > 420.0 or height > 420.0:
            continue
        if _rectangle_matches_text(rect, text_boxes):
            continue
        cx = (rect[0] + rect[2]) / 2.0
        cy = (rect[1] + rect[3]) / 2.0
        if basis == FABRICATION_BASIS:
            if not (rect[0] - 20.0 <= mx <= rect[2] + 20.0):
                continue
            gap = rect[1] - mark_box[3]
            if not (-5.0 <= gap <= 120.0):
                continue
        else:
            if not (
                rect[0] - 2.0 <= mx <= rect[2] + 2.0
                and rect[1] - 2.0 <= my <= rect[3] + 2.0
            ):
                continue
            if abs(mx - cx) > 0.35 * width or abs(my - cy) > 0.40 * height:
                continue
        candidates.append((width * height, rect))
    if not candidates:
        return None, REFUSAL_NO_GEOMETRY
    candidates.sort(key=lambda item: -item[0])
    best = candidates[0]
    if len(candidates) > 1:
        second = candidates[1]
        if abs(second[0] - best[0]) <= 0.05 * best[0]:
            b1 = best[1]
            b2 = second[1]
            if (
                abs(b1[0] - b2[0]) > 2.0
                or abs(b1[1] - b2[1]) > 2.0
                or abs(b1[2] - b2[2]) > 2.0
                or abs(b1[3] - b2[3]) > 2.0
            ):
                # Nested outer/inner frames describe one opening; only two
                # offset rectangles of similar area are a real ambiguity.
                nested = (
                    b1[0] - 3.0 <= b2[0]
                    and b1[1] - 3.0 <= b2[1]
                    and b1[2] + 3.0 >= b2[2]
                    and b1[3] + 3.0 >= b2[3]
                ) or (
                    b2[0] - 3.0 <= b1[0]
                    and b2[1] - 3.0 <= b1[1]
                    and b2[2] + 3.0 >= b1[2]
                    and b2[3] + 3.0 >= b1[3]
                )
                if not nested:
                    return None, REFUSAL_AMBIGUOUS_GEOMETRY
    return best[1], None


def _observations_for_page(
    *,
    page: Mapping[str, Any],
    identity: Mapping[str, Any],
    spans: Sequence[Mapping[str, Any]],
    horizontal: Sequence[tuple[float, float, float]],
    vertical: Sequence[tuple[float, float, float]],
    rotation: int,
    width: float,
    height: float,
    project_number: str | None,
    basis: str,
) -> tuple[list[OpeningPropertyObservation], Counter, list[dict[str, Any]]]:
    refused: Counter = Counter()
    notes: list[dict[str, Any]] = []
    scales = _scales_for_page(spans, identity)
    if not scales:
        refused[REFUSAL_NO_SCALE] += 1
        return [], refused, notes
    display_spans = _display_spans(spans, rotation, width, height)
    text_boxes = [tuple(item["display"]) for item in display_spans]
    marks = [
        item
        for item in display_spans
        if MARK_RE.match(str(item.get("text") or "").strip())
    ]
    series = _series(identity.get("full_identifier") or identity.get("normalized_identifier"))
    identifier = identity.get("full_identifier") or identity.get("normalized_identifier")
    heading = str(
        identity.get("drawing_title") or identity.get("drawing_type") or ""
    )
    observations: list[OpeningPropertyObservation] = []
    raw_centres = [
        (
            item,
            (item["display"][0] + item["display"][2]) / 2.0,
            (item["display"][1] + item["display"][3]) / 2.0,
        )
        for item in marks
    ]
    # The same printed mark can be emitted more than once by overlapping text
    # runs. Deduplicate the *same mark at the same position* only; several real
    # occurrences of one type on a plan/elevation stay distinct.
    mark_centres: list[tuple[Mapping[str, Any], float, float]] = []
    seen_marks: set[tuple[str, int, int]] = set()
    for item, mx, my in raw_centres:
        key = (
            str(item.get("text") or "").strip().upper(),
            int(round(mx / 2.0)),
            int(round(my / 2.0)),
        )
        if key in seen_marks:
            continue
        seen_marks.add(key)
        mark_centres.append((item, mx, my))
    for mark_index, (mark_span, mx, my) in enumerate(mark_centres):
        mark = str(mark_span.get("text") or "").strip().upper()
        match = MARK_RE.match(mark)
        if not match:
            continue
        element_class = "door" if match.group(1).upper() == "H" else "window"
        mark_box = tuple(mark_span["display"])
        # The schedule is a table: the nearest other type mark bounds this
        # type's drawing cell. Without it a neighbouring door drawing would
        # inflate the local extent and a panel/detail could be mistaken for the
        # overall opening.
        neighbour_distance = min(
            (
                abs(mx - other_mx)
                for other_index, (_other, other_mx, other_my) in enumerate(mark_centres)
                if other_index != mark_index
                and abs(other_my - my) <= 30.0
            ),
            default=300.0,
        )
        # Local window in the *stored* frame around the mark. The inverse of the
        # display transform is only needed to bound the search; the rectangles
        # themselves are reconstructed in the stored frame and converted back.
        if rotation == 270:
            sx, sy = width - my, mx
        elif rotation == 90:
            sx, sy = my, height - mx
        elif rotation == 180:
            sx, sy = width - mx, height - my
        else:
            sx, sy = mx, my
        if basis == FABRICATION_BASIS:
            half_x = min(160.0, max(85.0, 0.55 * neighbour_distance))
            half_y = 280.0
        else:
            half_x = 220.0
            half_y = 220.0
        local = (sx - half_x, sy - half_y, sx + half_x, sy + half_y)
        rects = _rectangles_near(
            horizontal,
            vertical,
            x0=local[0],
            y0=local[1],
            x1=local[2],
            y1=local[3],
        )
        display_rects = [
            _display_box(rotation, width, height, rect) for rect in rects
        ]
        chosen, refusal = _choose_rectangle(
            display_rects,
            mark_box=mark_box,
            basis=basis,
            text_boxes=text_boxes,
        )
        if chosen is None:
            refused[refusal or REFUSAL_NO_GEOMETRY] += 1
            continue
        if basis == FABRICATION_BASIS:
            # A multi-panel window can expose a perfectly scaled *panel* as a
            # closed rectangle. It is not the overall opening. Require the
            # candidate to cover the local drawing band on both axes.
            extent = _display_band_extent(
                horizontal,
                vertical,
                rotation=rotation,
                width=width,
                height=height,
                rect=chosen,
                cell=(mx - half_x, mx + half_x),
            )
            if extent is not None:
                extent_w, extent_h = extent
                if extent_w > 0 and extent_h > 0:
                    if (
                        (chosen[2] - chosen[0]) / extent_w < LOCAL_EXTENT_FRACTION
                        or (chosen[3] - chosen[1]) / extent_h < LOCAL_EXTENT_FRACTION
                    ):
                        refused[REFUSAL_NOT_OVERALL] += 1
                        continue
        base = mark_span.get("text") or ""
        produced = 0
        for property_kind, orientation in (
            (PROPERTY_WIDTH, "H"),
            (PROPERTY_HEIGHT, "V"),
        ):
            span, denominator, error = _associate_dimension(
                chosen, display_spans, orientation=orientation, scales=scales
            )
            if span is None:
                refused[
                    REFUSAL_NO_WIDTH if property_kind == PROPERTY_WIDTH else REFUSAL_NO_HEIGHT
                ] += 1
                continue
            raw_value = str(span.get("text") or "").strip()
            try:
                value_mm = float(raw_value)
            except ValueError:
                refused[REFUSAL_AMBIGUOUS_DIMENSION] += 1
                continue
            if not (
                MIN_MM <= value_mm
                and (
                    value_mm <= MAX_OPENING_HEIGHT_MM
                    if property_kind == PROPERTY_HEIGHT
                    else value_mm <= MAX_OPENING_WIDTH_MM
                )
            ):
                refused[REFUSAL_IMPLAUSIBLE] += 1
                continue
            view_key = stable_hash(
                "opening-property-view",
                str(page["page_uid"]),
                basis,
                int(denominator),
            )
            observations.append(
                OpeningPropertyObservation(
                    mark=mark,
                    element_class=element_class,
                    project_number=project_number,
                    series=series,
                    property_kind=property_kind,
                    basis=basis,
                    value_mm=value_mm,
                    raw_value=raw_value,
                    unit="mm",
                    page_uid=str(page["page_uid"]),
                    view_key=view_key,
                    scale_denominator=int(denominator),
                    drawing_identifier=identifier,
                    heading=heading,
                    source_rel_path=str(page.get("rel_path") or "") or None,
                    page_index=int(page.get("page_index") or 0),
                    mark_bbox=tuple(float(v) for v in mark_box),
                    rectangle=tuple(float(v) for v in chosen),
                    text_bbox=tuple(float(v) for v in span["display"]),
                    scale_error=float(error),
                )
            )
            produced += 1
        if not produced:
            notes.append(
                {
                    "kind": "unassociated_mark",
                    "mark": mark,
                    "page_uid": str(page["page_uid"]),
                    "reason": "no scale-consistent width/height pair was associated",
                }
            )
    return observations, refused, notes


def detect_opening_properties(db: Any, run_id: str) -> OpeningPropertyResult:
    """Run the read-only R-J4 opening-property check for one run."""

    result = OpeningPropertyResult()
    if not (
        _table_exists(db, "run_pages")
        and _table_exists(db, "run_files")
        and _table_exists(db, "text_spans")
        and _table_exists(db, "drawing_identities")
    ):
        return result
    # The printed scale and the measured opening edge independently corroborate
    # millimetres: a centimetre or metre reading would miss the declared scale
    # by one or three orders of magnitude. A project-wide mm declaration, when
    # present, is additional corroboration but is not required for this bounded
    # check.
    schedules, holes, pages = _classify_pages(db, run_id)
    result.pages_examined = len(pages)
    if not schedules and not holes:
        return result
    result.schedule_pages = [str(page["page_uid"]) for page in schedules]
    result.hole_pages = [str(page["page_uid"]) for page in holes]
    relevant = [page for page in [*schedules, *holes] if page.get("_basis")]
    relevant_uids = {str(page["page_uid"]) for page in relevant}
    result.pages_applicable = len(relevant_uids)
    identities = _identity_by_page(db, run_id)
    spans_by_page = _spans_by_page(db, run_id)
    project_by_page = _native_project_numbers(db, run_id)
    root = _source_root(db, run_id)
    if root is None:
        for page in relevant:
            result.refused[REFUSAL_SOURCE_MISSING] += 1
            result.refused_by_page.setdefault(str(page["page_uid"]), {})[
                REFUSAL_SOURCE_MISSING
            ] = 1
        return result
    # Only schedule candidates that actually carry the printed fabrication note.
    for page in schedules:
        if page.get("_basis_refusal"):
            result.refused[REFUSAL_NO_BASIS] += 1
            result.refused_by_page.setdefault(str(page["page_uid"]), {})[
                REFUSAL_NO_BASIS
            ] = 1
    relevant = [page for page in relevant if page.get("_basis")]
    # Group by source file so one PDF is opened and hash-verified once.
    by_file: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for page in relevant:
        by_file[str(page["rel_path"])].append(page)
    for rel_path in sorted(by_file):
        pages_in_file = by_file[rel_path]
        path = root / rel_path
        if not path.exists():
            for page in pages_in_file:
                result.refused[REFUSAL_SOURCE_MISSING] += 1
                result.refused_by_page.setdefault(str(page["page_uid"]), {})[
                    REFUSAL_SOURCE_MISSING
                ] = 1
            continue
        expected_hash = str(pages_in_file[0].get("sha256") or "").strip().lower()
        if not expected_hash:
            for page in pages_in_file:
                result.refused[REFUSAL_SOURCE_UNVERIFIED] += 1
                result.refused_by_page.setdefault(str(page["page_uid"]), {})[
                    REFUSAL_SOURCE_UNVERIFIED
                ] = 1
            continue
        try:
            actual_hash = _sha256_file(path)
        except OSError:
            actual_hash = ""
        if actual_hash != expected_hash:
            for page in pages_in_file:
                result.refused[REFUSAL_SOURCE_CHANGED] += 1
                result.refused_by_page.setdefault(str(page["page_uid"]), {})[
                    REFUSAL_SOURCE_CHANGED
                ] = 1
            continue
        try:
            import fitz

            document = fitz.open(path)
        except Exception:
            for page in pages_in_file:
                result.refused[REFUSAL_SOURCE_UNREADABLE] += 1
                result.refused_by_page.setdefault(str(page["page_uid"]), {})[
                    REFUSAL_SOURCE_UNREADABLE
                ] = 1
            continue
        try:
            for page in pages_in_file:
                page_index = int(page.get("page_index") or 0)
                if page_index >= document.page_count:
                    result.refused[REFUSAL_SOURCE_UNREADABLE] += 1
                    continue
                pdf_page = document[page_index]
                rotation = int(pdf_page.rotation or 0)
                width = float(pdf_page.rect.width)
                height = float(pdf_page.rect.height)
                # Raw coordinates are in the unrotated stored frame; page.rect
                # is display-oriented. Recover the stored dimensions.
                stored_width, stored_height = (
                    (height, width) if rotation in (90, 270) else (width, height)
                )
                horizontal, vertical = _read_axis_lines(pdf_page)
                identity = identities.get(str(page["page_uid"])) or {}
                spans = spans_by_page.get(str(page["page_uid"])) or []
                observations, refused, notes = _observations_for_page(
                    page=page,
                    identity=identity,
                    spans=spans,
                    horizontal=horizontal,
                    vertical=vertical,
                    rotation=rotation,
                    width=stored_width,
                    height=stored_height,
                    project_number=project_by_page.get(str(page["page_uid"])),
                    basis=str(page["_basis"]),
                )
                result.observations.extend(observations)
                result.refused.update(refused)
                if refused:
                    bucket = result.refused_by_page.setdefault(
                        str(page["page_uid"]), {}
                    )
                    for key, value in refused.items():
                        bucket[key] = bucket.get(key, 0) + int(value)
                for note in notes:
                    result.notes.append(
                        f"{note['mark']} on {note['page_uid'][:12]}: {note['reason']}"
                    )
        finally:
            document.close()
    if not observations_ready(result.observations):
        result.notes.append(
            "No opening property was admitted; the check is partial, not a clean pass."
        )
    _compare_observations(result)
    return result


def observations_ready(observations: Sequence[OpeningPropertyObservation]) -> bool:
    return any(item.value_mm > 0 for item in observations)


def _compare_observations(result: OpeningPropertyResult) -> None:
    groups: dict[tuple[str, str, str, str], list[OpeningPropertyObservation]] = defaultdict(list)
    for observation in result.observations:
        groups[
            (
                observation.project_number or "",
                observation.series,
                observation.mark,
                observation.property_kind,
            )
        ].append(observation)
    for key in sorted(groups):
        observations = sorted(
            groups[key],
            key=lambda item: (item.page_uid, item.scale_denominator, item.view_key),
        )
        if len(observations) > 8:
            result.refused[REFUSAL_GROUP_CAPPED] += len(observations) - 8
            observations = observations[:8]
        # Several printed occurrences of one type can share one page. A second
        # scale denominator on the same sheet is not a second independent view:
        # the real GATMÁL sheets print the same elevation at 1:50 and 1:100.
        # Readings on one page are collapsed to one representative. If they
        # disagree, that page cannot corroborate either reading and the claim is
        # refused for this pass instead of being compared with another page.
        collapsed: list[OpeningPropertyObservation] = []
        by_page: dict[str, OpeningPropertyObservation] = {}
        disagreed_pages: set[str] = set()
        for observation in observations:
            previous = by_page.get(observation.page_uid)
            if previous is None:
                by_page[observation.page_uid] = observation
                collapsed.append(observation)
                continue
            result.collapsed_duplicates += 1
            if abs(previous.value_mm - observation.value_mm) > 0.5:
                result.refused[REFUSAL_SAME_PAGE_DISAGREEMENT] += 1
                disagreed_pages.add(observation.page_uid)
        observations = [
            item for item in collapsed if item.page_uid not in disagreed_pages
        ]
        by_basis: dict[str, list[OpeningPropertyObservation]] = defaultdict(list)
        for observation in observations:
            by_basis[observation.basis].append(observation)
        # A fabrication reading and a hole reading are different engineering
        # quantities. They are refused explicitly; the numeric difference is
        # preserved as evidence, never converted into a comparison or finding.
        bases = sorted(by_basis)
        for i, basis_a in enumerate(bases):
            for basis_b in bases[i + 1 :]:
                for source in by_basis[basis_a]:
                    for target in by_basis[basis_b]:
                        result.basis_refusals.append(
                            BasisRefusal(
                                source=source,
                                target=target,
                                reason=REFUSAL_INCOMPATIBLE_BASIS,
                                delta_mm=abs(source.value_mm - target.value_mm),
                            )
                        )
        for basis, items in sorted(by_basis.items()):
            if len(items) < 2:
                continue
            dimension_observations = [item.to_dimension() for item in items]
            connected_pairs: set[frozenset[str]] = set()
            for i, left in enumerate(items):
                for right in items[i + 1 :]:
                    if (
                        left.page_uid != right.page_uid
                        and left.scale_denominator == right.scale_denominator
                    ):
                        connected_pairs.add(frozenset({left.page_uid, right.page_uid}))
            if not connected_pairs:
                continue
            # Same-page readings are never independent corroboration. R-J4 has
            # no admitted distinct-view identity on these pages, so it does not
            # pass the same-page exception.
            analysis = compare_dimension_pairs(
                dimension_observations,
                connected_pairs=frozenset(connected_pairs),
            )
            by_page = {
                (item.page_uid, item.property_kind, item.view_key): item
                for item in items
            }
            for conflict in analysis.conflicts:
                source = by_page.get(
                    (
                        conflict.source.page_uid,
                        conflict.source.property_name,
                        conflict.source.view_key or "",
                    )
                )
                target = by_page.get(
                    (
                        conflict.target.page_uid,
                        conflict.target.property_name,
                        conflict.target.view_key or "",
                    )
                )
                if source is None or target is None:
                    continue
                result.comparisons.append(
                    OpeningPropertyComparison(
                        source=source,
                        target=target,
                        outcome=OUTCOME_DIFFERENT,
                        delta=float(conflict.delta),
                    )
                )
            for a, b in analysis.equal_pairs:
                source = by_page.get((a.page_uid, a.property_name, a.view_key or ""))
                target = by_page.get((b.page_uid, b.property_name, b.view_key or ""))
                if source is None or target is None:
                    continue
                result.comparisons.append(
                    OpeningPropertyComparison(
                        source=source,
                        target=target,
                        outcome=OUTCOME_CONSISTENT,
                        delta=abs(source.value_mm - target.value_mm),
                    )
                )
            if analysis.incompatible_pairs:
                result.refused[REFUSAL_COMPARISON_INCOMPATIBLE] += len(
                    analysis.incompatible_pairs
                )
    result.comparisons.sort(
        key=lambda item: (
            item.source.mark,
            item.source.property_kind,
            item.source.page_uid,
            item.target.page_uid,
            item.source.view_key,
            item.target.view_key,
        )
    )


# ---------------------------------------------------------------------------
# Coverage and rule
# ---------------------------------------------------------------------------


def candidate_pages(db: Any, run_id: str) -> tuple[str, ...]:
    """Cheap selection: schedule or explicit GATMÁL / hole-dimension pages."""

    schedules, holes, _pages = _classify_pages(db, run_id)
    return tuple(sorted({str(page["page_uid"]) for page in [*schedules, *holes]}))


def summarise_for_coverage(db: Any, run_id: str) -> dict[str, Any]:
    """Project the latest persisted R-J4 evaluation for the review contract."""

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
        (run_id, OPENING_PROPERTY_RULE_ID),
    ).fetchone()
    if detection is None:
        return {}
    rows = db.conn.execute(
        "SELECT scope_kind, scope_key, outcome, records_examined, "
        "records_applicable, details_json FROM rule_evaluations "
        "WHERE detection_id = ? AND rule_id = ?",
        (str(detection["detection_id"]), OPENING_PROPERTY_RULE_ID),
    ).fetchall()
    if not rows:
        return {}
    pages_evaluated = 0
    pages_applicable = 0
    observations = 0
    schedule_pages = 0
    hole_pages = 0
    completed = 0
    consistent = 0
    inconsistent = 0
    incompatible = 0
    incompatible_claims = 0
    distinct_claims = 0
    collapsed_duplicates = 0
    refused: Counter = Counter()
    run_details: Mapping[str, Any] | None = None
    for row in rows:
        details_raw = row["details_json"]
        details: Mapping[str, Any] = {}
        if details_raw:
            try:
                import json

                parsed = json.loads(details_raw)
                if isinstance(parsed, Mapping):
                    details = parsed
            except (TypeError, ValueError):
                details = {}
        if str(row["scope_kind"]) == "run":
            run_details = details
            continue
        if str(row["scope_kind"]) != "drawing":
            continue
        pages_evaluated += 1
        if int(row["records_applicable"] or 0):
            pages_applicable += 1
        observations += int(details.get("observations") or 0)
        schedule_pages += int(details.get("schedule_pages") or 0)
        hole_pages += int(details.get("hole_pages") or 0)
        completed += int(details.get("completed_checks") or 0)
        consistent += int(details.get("consistent") or 0)
        inconsistent += int(details.get("inconsistent") or 0)
        incompatible += int(details.get("incompatible_basis_pairs") or 0)
        incompatible_claims += int(details.get("incompatible_basis_claims") or 0)
        distinct_claims += int(details.get("distinct_claims") or 0)
        collapsed_duplicates += int(details.get("collapsed_duplicates") or 0)
        for reason, count in (details.get("refused_counts") or {}).items():
            refused[str(reason)] += int(count or 0)
    if run_details:
        observations = max(observations, int(run_details.get("observations") or 0))
        compatible_total = int(run_details.get("incompatible_basis_pairs") or 0)
        incompatible = max(incompatible, compatible_total)
        completed = max(completed, int(run_details.get("completed_checks") or 0))
        consistent = max(consistent, int(run_details.get("consistent") or 0))
        inconsistent = max(inconsistent, int(run_details.get("inconsistent") or 0))
        distinct_claims = max(
            distinct_claims, int(run_details.get("distinct_claims") or 0)
        )
        collapsed_duplicates = max(
            collapsed_duplicates, int(run_details.get("collapsed_duplicates") or 0)
        )
        incompatible_claims = max(
            incompatible_claims, int(run_details.get("incompatible_basis_claims") or 0)
        )
        # The run-scope refusal counter also carries comparison-phase refusals
        # (for example a same-page disagreement) that are not tied to one
        # page's geometry evaluation. It is authoritative for the aggregate.
        for reason, count in (run_details.get("refused_counts") or {}).items():
            refused[str(reason)] = max(
                int(refused.get(str(reason), 0)), int(count or 0)
            )
    status = "completed"
    if not completed and not incompatible:
        status = "partial" if (observations or refused) else "not_applicable"
    return {
        "version": OPENING_PROPERTY_VERSION,
        "authority": OPENING_PROPERTY_AUTHORITY,
        "status": status,
        "pages_evaluated": pages_evaluated,
        "pages_applicable": pages_applicable,
        "schedule_pages": schedule_pages,
        "hole_pages": hole_pages,
        "observations": observations,
        "completed_checks": completed,
        "consistent": consistent,
        "inconsistent": inconsistent,
        "distinct_claims": distinct_claims,
        "collapsed_duplicates": collapsed_duplicates,
        "incompatible_basis_pairs": incompatible,
        "incompatible_basis_claims": incompatible_claims,
        "refused_counts": dict(sorted(refused.items())),
        "transformation_authority": "none_admitted",
        "explanation_is": (
            "Hurða- og gluggaopnanir eru bornar saman á sama mæli grunni: "
            "smíðamál við smíðamál eða gatmál við gatmál. Skráin segir að "
            "allar málsetningar sínar séu smíðamál, en útlitsblaðið er "
            "sérstaklega merkt GATMÁL. Þegar smíðamál og gatmál eru borin saman "
            "er það hafnað sem ósamrýmanlegur mæligrunnur; engin heimild fannst "
            "fyrir tiltekinni umreikningstölu og 20 mm munurinn er ekki "
            "sjálfkrafa túlkaður sem leyfilegur munur. Samanburðurinn er "
            "gerðarstigs-rúmfræði og vélræn ábending, ekki staðfest "
            "hönnunarvilla og ekki fullyrðing um eina líkamlega opnun."
        ),
    }


class OpeningPropertyConsistency(Rule):
    """R-J4 — the same opening type has different properties in two views."""

    rule_id = OPENING_PROPERTY_RULE_ID
    rule_version = OPENING_PROPERTY_VERSION
    category = CAT_OPENING_PROPERTY
    title_is = "Hurða- eða gluggategund ber ekki sama eiginleika í tveimur sýnum"
    description_is = (
        "Ber saman prentuð breiddar- og hæðarmál sama hurða-/gluggamerkis "
        "(H eða G) á sjálfstæðum, skýrt auðkenndum sýnum. Hver mæling er "
        "tengd opnunarferningi með frumtexta, raunverulegri teikningsgeometríu "
        "og skýrri mælikvarða á blaðinu; aldrei er notast við það að gildin séu "
        "jöfn til að velja sambandið. Smíðamál og gatmál eru ólíkar "
        "verkfræðilegar stærðir og eru ekki borin saman án skjalfestrar "
        "umreikningsheimildar. Mismunur í sama mæligrunni er vélræn ábending, "
        "ekki staðfest hönnunarvilla og ekki fullyrðing um eina líkamlega opnun."
    )
    default_severity = SEV_INQUIRY
    requires = ("text_spans", "drawing_identities")

    def evaluate(self, ctx: RuleContext) -> RuleResult:
        result = RuleResult(self.rule_id, self.rule_version)
        try:
            detection = detect_opening_properties(ctx.db, ctx.run_id)
        except Exception as exc:  # fail closed; never a fabricated difference
            result.add_eval(
                "run",
                ctx.run_id,
                EVAL_NOT_APPLICABLE,
                examined=0,
                applicable=0,
                reason=(
                    "opening property evidence could not be read: "
                    f"{type(exc).__name__}"
                ),
            )
            return result

        observations_by_page: dict[str, int] = defaultdict(int)
        for observation in detection.observations:
            observations_by_page[observation.page_uid] += 1
        comparisons_by_page: dict[str, list[OpeningPropertyComparison]] = defaultdict(list)
        for comparison in detection.comparisons:
            comparisons_by_page[comparison.source.page_uid].append(comparison)
        applicable_pages = set(detection.schedule_pages) | set(detection.hole_pages)
        for page_uid in sorted(ctx.page_index_by_page):
            if page_uid not in applicable_pages:
                continue
            observations = observations_by_page.get(page_uid, 0)
            comparisons = comparisons_by_page.get(page_uid, [])
            inconsistent = [item for item in comparisons if item.different]
            refused = detection.refused_by_page.get(page_uid, {})
            details = {
                "observations": observations,
                "schedule_pages": 1 if page_uid in detection.schedule_pages else 0,
                "hole_pages": 1 if page_uid in detection.hole_pages else 0,
                "completed_checks": len(comparisons),
                "consistent": len(comparisons) - len(inconsistent),
                "inconsistent": len(inconsistent),
                "incompatible_basis_pairs": sum(
                    1
                    for item in detection.basis_refusals
                    if item.source.page_uid == page_uid
                    or item.target.page_uid == page_uid
                ),
                "refused_counts": dict(refused),
                "opening_property_version": detection.version,
            }
            if inconsistent:
                result.add_eval(
                    "drawing",
                    page_uid,
                    EVAL_CANDIDATE,
                    examined=observations,
                    applicable=1,
                    reason=(
                        f"{len(inconsistent)} opening property comparison(s) "
                        "differ within one measurement basis"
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
                    examined=observations,
                    applicable=1,
                    reason=(
                        f"{len(comparisons)} opening property comparison(s) "
                        "agree within the same measurement basis"
                    ),
                    details=details,
                )
            elif observations:
                result.add_eval(
                    "drawing",
                    page_uid,
                    EVAL_CLEAN,
                    examined=observations,
                    applicable=1,
                    reason=(
                        "opening property observations were admitted on this "
                        "page; their comparisons are recorded on the paired views"
                    ),
                    details=details,
                )
            else:
                result.add_eval(
                    "drawing",
                    page_uid,
                    EVAL_NOT_APPLICABLE,
                    examined=0,
                    applicable=0,
                    reason=(
                        "no independent opening property pair was admitted on "
                        "this page"
                    ),
                    details=details,
                )
        result.add_eval(
            "run",
            ctx.run_id,
            EVAL_CANDIDATE
            if detection.inconsistent
            else (EVAL_CLEAN if detection.completed_checks else EVAL_NOT_APPLICABLE),
            examined=len(detection.observations),
            applicable=detection.pages_applicable,
            reason=(
                f"{len(detection.observations)} opening property observation(s); "
                f"{detection.completed_checks} completed comparison(s) across "
                f"{detection.distinct_claims} distinct claim(s), "
                f"{detection.consistent} consistent, "
                f"{detection.inconsistent} different, "
                f"{len(detection.basis_refusals)} refused for incompatible basis "
                f"({detection.incompatible_basis_claims} distinct claim(s))"
            ),
            details={
                "observations": len(detection.observations),
                "schedule_pages": len(detection.schedule_pages),
                "hole_pages": len(detection.hole_pages),
                "completed_checks": detection.completed_checks,
                "consistent": detection.consistent,
                "inconsistent": detection.inconsistent,
                "distinct_claims": detection.distinct_claims,
                "collapsed_duplicates": detection.collapsed_duplicates,
                "incompatible_basis_pairs": len(detection.basis_refusals),
                "incompatible_basis_claims": detection.incompatible_basis_claims,
                "pages_examined": detection.pages_examined,
                "pages_applicable": detection.pages_applicable,
                "refused_counts": dict(detection.refused),
                "transformations": list(detection.transformations),
                "opening_property_version": detection.version,
            },
        )
        return result

    def _candidate(self, ctx: RuleContext, item: OpeningPropertyComparison) -> Any:
        source = item.source
        target = item.target
        source_rel = ctx.rel_path(source.page_uid)
        target_rel = ctx.rel_path(target.page_uid)
        source_id = ctx.drawing_id(source.page_uid)
        target_id = ctx.drawing_id(target.page_uid)
        property_label = (
            GL.PROP_WIDTH()
            if source.property_kind == PROPERTY_WIDTH
            else GL.PROP_HEIGHT()
        )
        basis_label = (
            GL.BASIS_FABRICATION()
            if source.basis == FABRICATION_BASIS
            else GL.BASIS_HOLE()
        )
        # The evidence-note text is a persisted locator label (converted on read in
        # EV-15B-2), so it keeps the Icelandic word; only finding text is converted.
        note_property_label = property_label.render("is")
        note_basis_label = basis_label.render("is")
        evidence: list[EvidenceRef] = [
            EvidenceRef(
                side="source",
                role="opening_mark_and_rectangle",
                anchor_text=source.raw_value,
                page_uid=source.page_uid,
                rel_path=source_rel,
                target_identifier=source.mark,
                x0=source.rectangle[0],
                y0=source.rectangle[1],
                x1=source.rectangle[2],
                y1=source.rectangle[3],
                note=(
                    f"{source.mark} {note_property_label} {source.raw_value} mm, "
                    f"{note_basis_label}, 1:{source.scale_denominator}, "
                    f"skekkja {source.scale_error * 100:.2f}%"
                ),
                ordinal=0,
            ),
            EvidenceRef(
                side="source",
                role="opening_dimension_text",
                anchor_text=source.raw_value,
                page_uid=source.page_uid,
                rel_path=source_rel,
                target_identifier=source.mark,
                x0=source.text_bbox[0],
                y0=source.text_bbox[1],
                x1=source.text_bbox[2],
                y1=source.text_bbox[3],
                note="prentuð málsetningartala við opnunarferning",
                ordinal=1,
            ),
            EvidenceRef(
                side="target",
                role="opening_mark_and_rectangle",
                anchor_text=target.raw_value,
                page_uid=target.page_uid,
                rel_path=target_rel,
                target_identifier=target.mark,
                x0=target.rectangle[0],
                y0=target.rectangle[1],
                x1=target.rectangle[2],
                y1=target.rectangle[3],
                note=(
                    f"{target.mark} {note_property_label} {target.raw_value} mm, "
                    f"{note_basis_label}, 1:{target.scale_denominator}, "
                    f"skekkja {target.scale_error * 100:.2f}%"
                ),
                ordinal=2,
            ),
            EvidenceRef(
                side="target",
                role="opening_dimension_text",
                anchor_text=target.raw_value,
                page_uid=target.page_uid,
                rel_path=target_rel,
                target_identifier=target.mark,
                x0=target.text_bbox[0],
                y0=target.text_bbox[1],
                x1=target.text_bbox[2],
                y1=target.text_bbox[3],
                note="prentuð málsetningartala við opnunarferning",
                ordinal=3,
            ),
        ]
        summary = OP.OP_SUMMARY(
            mark=source.mark,
            property=property_label,
            source_value=source.raw_value,
            source_drawing=source_id or source_rel or source.page_uid,
            target_value=target.raw_value,
            target_drawing=target_id or target_rel or target.page_uid,
            basis=basis_label,
        )
        detail = OP.OP_DETAIL(
            mark=source.mark,
            basis=basis_label,
            source_value=source.raw_value,
            source_rel=source_rel or source.page_uid,
            source_scale=source.scale_denominator,
            source_error=source.scale_error * 100,
            target_value=target.raw_value,
            target_rel=target_rel or target.page_uid,
            target_scale=target.scale_denominator,
            target_error=target.scale_error * 100,
            delta=item.delta,
        )
        return make_candidate(
            self,
            confidence=CONF_STRONG,
            severity=SEV_INQUIRY,
            title_is=OP.OP_TITLE().icelandic(),
            summary_is=summary.icelandic(),
            detail_is=detail.icelandic(),
            reviewer_action_is=OP.OP_ACTION().icelandic(),
            uncertainty_is=OP.OP_UNCERTAINTY().icelandic(),
            source_identifier=source_id,
            target_identifiers=[source.mark, target_id or target.heading],
            comparison={
                "mark": source.mark,
                "element_class": source.element_class,
                "property_kind": source.property_kind,
                "basis": source.basis,
                "source_page_uid": source.page_uid,
                "target_page_uid": target.page_uid,
                "source_view_key": source.view_key,
                "target_view_key": target.view_key,
                "source_scale": source.scale_denominator,
                "target_scale": target.scale_denominator,
                "source_mm": round(source.value_mm, 3),
                "target_mm": round(target.value_mm, 3),
                "difference_mm": round(item.delta, 3),
                "source_rectangle": [round(v, 3) for v in source.rectangle],
                "target_rectangle": [round(v, 3) for v in target.rectangle],
                "source_scale_error": round(source.scale_error, 6),
                "target_scale_error": round(target.scale_error, 6),
                "authority": OPENING_PROPERTY_AUTHORITY,
                "physical_instance_identity": False,
                "printed_value_used_for_identity": False,
                "same_measurement_basis_only": True,
                "transformation_applied": False,
                "opening_property_version": OPENING_PROPERTY_VERSION,
            },
            fingerprint_seed=(
                "opening_property",
                source.project_number or "",
                source.series,
                source.mark,
                source.property_kind,
                source.basis,
                source.page_uid,
                target.page_uid,
                round(source.rectangle[0], 2),
                round(source.rectangle[1], 2),
                round(source.rectangle[2], 2),
                round(source.rectangle[3], 2),
                round(target.rectangle[0], 2),
                round(target.rectangle[1], 2),
                round(target.rectangle[2], 2),
                round(target.rectangle[3], 2),
            ),
            group_key=stable_hash(
                "group",
                self.rule_id,
                source.project_number or "",
                source.series,
                source.mark,
                source.property_kind,
                source.basis,
            ),
            drawings=[
                ctx.drawing_ref("source", source.page_uid, 0),
                ctx.drawing_ref("target", target.page_uid, 1),
            ],
            evidence=evidence,
        )


__all__ = [
    "FABRICATION_BASIS",
    "HOLE_BASIS",
    "OPENING_PROPERTY_AUTHORITY",
    "OPENING_PROPERTY_RULE_ID",
    "OPENING_PROPERTY_VERSION",
    "OpeningPropertyComparison",
    "OpeningPropertyConsistency",
    "OpeningPropertyObservation",
    "OpeningPropertyResult",
    "candidate_pages",
    "detect_opening_properties",
    "summarise_for_coverage",
]
