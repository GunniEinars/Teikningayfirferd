"""Adaptive Engine-1 — duplicate / conflicting dimension consistency check.

This is a *general, geometry-grounded* engineering check. It does not depend on
an element mark, a drawing relationship, a discipline, a producer convention or
a specific sheet family. It reuses the dimension-annotation evidence the engine
already persists (printed value, dimension line, real terminations, view-local
scale, closed-footprint association) and asks one narrow question:

    Is exactly the same measured extent dimensioned more than once on this
    sheet, and do the printed values agree?

The measured extent is identified without the printed value: the same page, the
same grounded view, the same orientation, the same closed native footprint and
the same explicit scale declaration. The printed values are then compared.

Outcomes:

* one distinct value -> ``corroborated`` (a completed check, no finding);
* more than one distinct value -> ``conflicting`` (one advisory inquiry). The
  finding is a documentary/geometric inconsistency, not a confirmed design
  error and not a claim about which printed value is correct;
* a member and its parallel overall (nested intervals) -> ``nested``: the
  persisted plausible alternative extents show that one reading's value is the
  drawn length of a strict sub-interval of the group extent, so this is not a
  duplicate extent and no finding is produced (EV-9A).

This check deliberately does **not** run when:

* the annotation is not a supported linear dimension;
* the dimension has no closed-footprint association;
* there is no explicit local/page scale declaration;
* the printed unit is not established as millimetres;
* the two readings belong to different views, orientations or scales.

Two dimensions that merely share one coordinate, belong to different views, or
measure different extents are never grouped. A same-footprint duplicate that
agrees is corroboration; it is never promoted to a finding.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence

from .constants import (
    CONF_STRONG,
    EVAL_CANDIDATE,
    EVAL_CLEAN,
    EVAL_NOT_APPLICABLE,
    SEV_INQUIRY,
)
from .findings import EvidenceRef, Rule, RuleContext, RuleResult, join_is, make_candidate
from .index_store import stable_hash

DUPLICATE_DIMENSION_VERSION = "1.2.0"
DUPLICATE_DIMENSION_RULE_ID = "R-I1"
DUPLICATE_DIMENSION_CATEGORY = "conflicting_duplicate_dimension"

#: PDF points to millimetres (1 pt = 1/72 inch).
PT_TO_MM = 25.4 / 72.0

#: Boundaries are stored in PDF points. Two readings are the same measured
#: extent only when both boundaries coincide within this drafting tolerance.
BOUNDARY_TOLERANCE_PT = 0.5
#: Printed construction values are normally integer millimetres. A relative
#: tolerance protects a legitimate decimal reading without merging genuinely
#: different values.
VALUE_TOLERANCE_MM = 0.5
VALUE_RELATIVE_TOLERANCE = 0.001
#: A printed value that does not agree with the declared scale is only allowed to
#: turn a corroborated duplicate into a conflict when its dimension line lies
#: close to the anchored footprint. Far-away annotations can share one
#: coordinate by coincidence while measuring a different object; they must not
#: produce a conflict.
CONFLICT_PROXIMITY_PT = 60.0
#: EV-9A-F: a nested overall/member relation is only credible when the member is
#: a substantial, clearly shorter sub-interval. A one-point trim (or a 0.5 %
#: duplicate-value edit) is boundary/selection noise, not a member, and must stay
#: a duplicate-extent conflict. The floor is deliberately conservative: it can
#: only keep more groups as conflicts, never hide one.
_NESTED_MAX_LENGTH_RATIO = 0.97

#: Only a dimension whose printed value is established as an exact millimetre
#: length can enter this comparison. CR16 normalises explicit imperial
#: feet-and-inches notation to an exact millimetre value, so the extent comparison
#: is unit-agnostic once normalised; the raw printed text is always retained. The
#: inferred construction convention is explicitly marked as inferred, and is never
#: presented as an explicit declaration.
_MM_UNIT_STATUSES = frozenset(
    {
        "inferred_construction_mm_convention",
        "explicit_drawing_declaration",
        "explicit_note_notation",
        "explicit_imperial_value_notation",
    }
)

OUTCOME_CORROBORATED = "corroborated"
OUTCOME_CONFLICTING = "conflicting"
#: EV-9A: two readings that appear to share one extent but are a nested
#: overall/member relation. They are not a duplicate-extent conflict.
OUTCOME_NESTED = "nested_extent_relation"


@dataclass(frozen=True)
class DimensionReading:
    """One printed dimension over a measured extent."""

    annotation_key: str
    printed_text: str
    printed_value: float
    text_bbox: tuple[float, float, float, float] | None
    scale_agreement: bool
    declared_scale: int | None
    span_pt: float | None
    status: str = "supported"
    dimension_line: float | None = None
    #: EV-9A: other persisted plausible extents for this annotation (stored
    #: frame), used only to recognise an overall/member relation. Empty when
    #: no alternatives were persisted.
    alternative_extents: tuple[tuple[float, float], ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "annotation_key": self.annotation_key,
            "printed_text": self.printed_text,
            "printed_value": round(float(self.printed_value), 6),
            "text_bbox": list(self.text_bbox) if self.text_bbox else None,
            "scale_agreement": bool(self.scale_agreement),
            "declared_scale": self.declared_scale,
            "span_pt": round(float(self.span_pt), 3)
            if self.span_pt is not None
            else None,
            "status": self.status,
            "dimension_line": round(float(self.dimension_line), 3)
            if self.dimension_line is not None
            else None,
            "alternative_extents": [
                [round(float(low), 3), round(float(high), 3)]
                for low, high in self.alternative_extents
            ],
        }


@dataclass(frozen=True)
class DuplicateDimensionGroup:
    """One measured extent and every supported printed dimension over it."""

    page_uid: str
    view_key: str | None
    orientation: str
    footprint: tuple[float, float, float, float]
    scale_denominator: int | None
    readings: tuple[DimensionReading, ...]
    outcome: str

    @property
    def values(self) -> tuple[float, ...]:
        return tuple(sorted({round(r.printed_value, 3) for r in self.readings}))

    @property
    def distinct_value_count(self) -> int:
        return len(self.values)

    def to_dict(self) -> dict[str, Any]:
        return {
            "page_uid": self.page_uid,
            "view_key": self.view_key,
            "orientation": self.orientation,
            "footprint": [round(float(v), 3) for v in self.footprint],
            "scale_denominator": self.scale_denominator,
            "outcome": self.outcome,
            "values": list(self.values),
            "readings": [r.to_dict() for r in self.readings],
        }


@dataclass(frozen=True)
class DuplicateDimensionResult:
    """The complete evidence-driven result of the check for one run."""

    version: str
    groups: tuple[DuplicateDimensionGroup, ...]
    pages_examined: int
    pages_applicable: int
    corroborated_groups: int
    conflicting_groups: int
    nested_groups: int
    readings_examined: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "pages_examined": self.pages_examined,
            "pages_applicable": self.pages_applicable,
            "readings_examined": self.readings_examined,
            "corroborated_groups": self.corroborated_groups,
            "conflicting_groups": self.conflicting_groups,
            "nested_groups": self.nested_groups,
            "groups": [g.to_dict() for g in self.groups],
        }


def _as_float(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return out if out == out and abs(out) != float("inf") else None  # finite


def _bbox(value: Any) -> tuple[float, float, float, float] | None:
    if isinstance(value, str):
        try:
            value = json.loads(value or "null")
        except (TypeError, ValueError):
            return None
    if isinstance(value, (list, tuple)) and len(value) == 4:
        try:
            return tuple(float(v) for v in value)  # type: ignore[return-value]
        except (TypeError, ValueError):
            return None
    return None


def _association_footprint(raw: Any) -> tuple[float, float, float, float] | None:
    try:
        payload = json.loads(raw) if isinstance(raw, str) else raw
    except (TypeError, ValueError):
        return None
    if not isinstance(payload, Mapping):
        return None
    if str(payload.get("status") or "") != "associated":
        return None
    footprint = payload.get("footprint")
    if not isinstance(footprint, (list, tuple)) or len(footprint) != 4:
        return None
    try:
        x0, y0, x1, y1 = (float(v) for v in footprint)
    except (TypeError, ValueError):
        return None
    if x1 <= x0 or y1 <= y0:
        return None
    return (x0, y0, x1, y1)


def _alternative_extents(
    raw: Any, orientation: str
) -> tuple[tuple[float, float], ...]:
    """Persisted alternative extents for one annotation, same stored frame.

    ``alternatives_json`` records the plausible boundary pairs the extractor
    considered for the same printed value. An alternative is used here only as
    value-free geometry: it lets a nested overall/member relation be recognised
    even when the member's selected boundaries collapsed onto the overall
    extent. Malformed or differently-oriented entries are ignored.
    """

    try:
        payload = json.loads(raw) if isinstance(raw, str) else raw
    except (TypeError, ValueError):
        return ()
    if not isinstance(payload, (list, tuple)):
        return ()
    out: list[tuple[float, float]] = []
    for item in payload:
        if not isinstance(item, Mapping):
            continue
        item_orientation = str(item.get("orientation") or "")
        if item_orientation and item_orientation != orientation:
            continue
        boundaries = item.get("boundaries")
        if not isinstance(boundaries, (list, tuple)) or len(boundaries) != 2:
            continue
        try:
            low, high = sorted((float(boundaries[0]), float(boundaries[1])))
        except (TypeError, ValueError):
            continue
        if high - low <= 0.0:
            continue
        out.append((low, high))
    return tuple(out)


def _nested_overall_relation(
    readings: Sequence[DimensionReading],
    group_extent: tuple[float, float],
    scale: int | None,
) -> bool:
    """True when the readings are a nested overall/member relation.

    R-I1's premise is that two printed values claim *one* measured extent. A
    chain member and its parallel overall instead measure nested intervals. The
    persisted selected boundaries can collapse onto the overall (the extent
    selection is value-dependent), so the nested relation is read from the
    persisted plausible alternative extents: a strict sub-interval of the group
    extent whose drawn length at the declared scale equals the other reading's
    printed value. That is positive evidence of an overall/member relation and
    removes the group from the duplicate-extent conflict, without saying which
    value is correct.
    """

    if scale is None or scale <= 0 or len(readings) < 2:
        return False
    low, high = group_extent
    group_length_mm = (high - low) * PT_TO_MM * float(scale)
    # (b) The selected group extent must agree with exactly one printed value.
    # When it agrees with none (or with more than one) the group is not a
    # well-founded overall extent and the nested relation is not proven.
    agreeing = [
        reading
        for reading in readings
        if _same_value(group_length_mm, reading.printed_value)
    ]
    if len(agreeing) != 1:
        return False
    for reading in readings:
        for alt_low, alt_high in reading.alternative_extents:
            if alt_low < low - BOUNDARY_TOLERANCE_PT:
                continue
            if alt_high > high + BOUNDARY_TOLERANCE_PT:
                continue
            if (
                abs(alt_low - low) <= BOUNDARY_TOLERANCE_PT
                and abs(alt_high - high) <= BOUNDARY_TOLERANCE_PT
            ):
                # The alternative is the same extent, not a nested one.
                continue
            length_mm = (alt_high - alt_low) * PT_TO_MM * float(scale)
            # (a) The alternative's drawn length must differ from the group
            # extent by more than the value tolerance (in millimetres at the
            # declared scale), not merely by the 0.5 pt boundary tolerance. A
            # one-point trim at a detail scale is boundary noise, not an
            # overall/member relation, and must stay a conflict.
            if _same_value(length_mm, group_length_mm):
                continue
            # A strict sub-interval must be meaningfully shorter than the group
            # extent. This is the floor that keeps a 1 pt trim or a 0.5 %
            # duplicate-value edit a conflict instead of an overall/member
            # relation.
            if length_mm > group_length_mm * _NESTED_MAX_LENGTH_RATIO:
                continue
            # (c) It must equal the *other* printed value.
            for other in readings:
                if other.annotation_key == reading.annotation_key:
                    continue
                if _same_value(length_mm, other.printed_value):
                    return True
    return False


def _same_value(a: float, b: float) -> bool:
    scale = max(abs(a), abs(b), 1.0)
    return abs(a - b) <= max(VALUE_TOLERANCE_MM, VALUE_RELATIVE_TOLERANCE * scale)


def _near_footprint(
    dimension_line: float | None,
    footprint: tuple[float, float, float, float],
    axis: str,
) -> bool:
    """True when a non-scale-consistent reading is plausibly on this object."""

    if dimension_line is None:
        return False
    if axis == "x":
        lo, hi = footprint[1], footprint[3]
    else:
        lo, hi = footprint[0], footprint[2]
    return (lo - CONFLICT_PROXIMITY_PT) <= dimension_line <= (
        hi + CONFLICT_PROXIMITY_PT
    )


def _measured_axis(
    boundaries: tuple[float, float],
    footprint: tuple[float, float, float, float],
    orientation: str,
) -> str | None:
    """Which footprint axis do the measured boundaries bound?

    The persisted orientation is the *displayed* orientation, while the
    boundaries and the footprint are in the stored page frame. On a rotated
    sheet the two can disagree. The closed-footprint association proves which
    opposite edges the boundaries bound, so that geometric match is
    authoritative; the displayed orientation is only a tie-break for a square
    footprint (where both axes are the same length).
    """

    low, high = boundaries
    x_low, x_high = sorted((footprint[0], footprint[2]))
    y_low, y_high = sorted((footprint[1], footprint[3]))
    x_match = (
        abs(x_low - low) <= BOUNDARY_TOLERANCE_PT
        and abs(x_high - high) <= BOUNDARY_TOLERANCE_PT
    )
    y_match = (
        abs(y_low - low) <= BOUNDARY_TOLERANCE_PT
        and abs(y_high - high) <= BOUNDARY_TOLERANCE_PT
    )
    if x_match and not y_match:
        return "x"
    if y_match and not x_match:
        return "y"
    if x_match and y_match:
        return "x" if orientation == "H" else "y"
    return None


def _table_exists(db: Any, name: str) -> bool:
    row = db.conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)
    ).fetchone()
    return row is not None


def candidate_pages(db: Any, run_id: str) -> tuple[str, ...]:
    """Pages that carry at least one supported, scale-qualified footprint.

    This is the shared selection predicate used by the adaptive planner and by
    the check itself. A page with only observed/ambiguous/refused values, no
    closed footprint, no explicit scale or no millimetre unit is not selected;
    the check would have nothing to compare and must not pretend otherwise.
    """

    if not _table_exists(db, "dimension_annotations"):
        return ()
    rows = db.conn.execute(
        """
        SELECT DISTINCT page_uid
        FROM dimension_annotations
        WHERE run_id = ?
          AND status = 'supported'
          AND annotation_kind = 'linear_dimension'
          AND boundary0 IS NOT NULL
          AND boundary1 IS NOT NULL
          AND declared_scale_denominator IS NOT NULL
          AND view_key IS NOT NULL
          AND association_json IS NOT NULL
          AND association_json != 'null'
        ORDER BY page_uid
        """,
        (run_id,),
    ).fetchall()
    out: list[str] = []
    for row in rows:
        page_uid = str(row["page_uid"])
        # The SQL is deliberately a cheap pre-filter; the same JSON predicate is
        # re-applied in Python so a malformed association can never be selected.
        if _page_has_candidate(db, run_id, page_uid):
            out.append(page_uid)
    return tuple(out)


def _page_has_candidate(db: Any, run_id: str, page_uid: str) -> bool:
    row = db.conn.execute(
        """
        SELECT association_json, unit_status
        FROM dimension_annotations
        WHERE run_id = ? AND page_uid = ? AND status = 'supported'
          AND annotation_kind = 'linear_dimension'
          AND declared_scale_denominator IS NOT NULL
          AND view_key IS NOT NULL
        LIMIT 200
        """,
        (run_id, page_uid),
    ).fetchall()
    for item in row:
        if str(item["unit_status"] or "") not in _MM_UNIT_STATUSES:
            continue
        if _association_footprint(item["association_json"]) is not None:
            return True
    return False


def _group_key(
    page_uid: str,
    view_key: str | None,
    axis: str,
    footprint: tuple[float, float, float, float],
    scale: int | None,
) -> tuple[Any, ...]:
    return (
        page_uid,
        view_key or "",
        axis,
        tuple(round(float(v), 1) for v in footprint),
        scale,
    )


def detect_duplicate_dimensions(
    db: Any,
    run_id: str,
    *,
    page_uids: Iterable[str] | None = None,
) -> DuplicateDimensionResult:
    """Run the duplicate/conflicting-dimension check over persisted evidence.

    The check is read-only. It never parses a PDF, never calls a model and never
    writes a row; the caller decides how a conflicting group becomes a finding.
    """

    if not _table_exists(db, "dimension_annotations"):
        return DuplicateDimensionResult(
            version=DUPLICATE_DIMENSION_VERSION,
            groups=(),
            pages_examined=0,
            pages_applicable=0,
            corroborated_groups=0,
            conflicting_groups=0,
            nested_groups=0,
            readings_examined=0,
        )

    selected = set(str(p) for p in page_uids) if page_uids is not None else None
    page_rows = db.conn.execute(
        """
        SELECT page_uid, annotation_key, printed_text, printed_value, orientation,
               boundary0, boundary1, dimension_line, text_bbox_json,
               alternatives_json,
               association_json, view_key,
               declared_scale_denominator, scale_agreement, span_pt, status,
               printed_unit, unit_status
        FROM dimension_annotations
        WHERE run_id = ?
          AND status IN ('supported', 'ambiguous', 'refused')
          AND annotation_kind = 'linear_dimension'
          AND boundary0 IS NOT NULL
          AND boundary1 IS NOT NULL
          AND declared_scale_denominator IS NOT NULL
          AND view_key IS NOT NULL
        ORDER BY page_uid, annotation_key
        """,
        (run_id,),
    ).fetchall()

    pages_examined: set[str] = set()
    rows: list[dict[str, Any]] = []
    for row in page_rows:
        page_uid = str(row["page_uid"])
        pages_examined.add(page_uid)
        if selected is not None and page_uid not in selected:
            continue
        if str(row["unit_status"] or "") not in _MM_UNIT_STATUSES:
            continue
        if str(row["printed_unit"] or "") not in ("", "mm"):
            continue
        value = _as_float(row["printed_value"])
        if value is None:
            continue
        orientation = str(row["orientation"] or "")
        if orientation not in ("H", "V"):
            continue
        scale_value = row["declared_scale_denominator"]
        try:
            scale = int(scale_value) if scale_value is not None else None
        except (TypeError, ValueError):
            scale = None
        if scale is None:
            continue
        b0 = _as_float(row["boundary0"])
        b1 = _as_float(row["boundary1"])
        if b0 is None or b1 is None:
            continue
        low, high = sorted((b0, b1))
        rows.append(
            {
                "page_uid": page_uid,
                "view_key": str(row["view_key"] or ""),
                "orientation": orientation,
                "scale": scale,
                "boundaries": (low, high),
                "footprint": _association_footprint(row["association_json"]),
                "status": str(row["status"] or ""),
                "reading": DimensionReading(
                    annotation_key=str(row["annotation_key"]),
                    printed_text=str(row["printed_text"] or ""),
                    printed_value=value,
                    text_bbox=_bbox(row["text_bbox_json"]),
                    scale_agreement=bool(int(row["scale_agreement"] or 0)),
                    declared_scale=scale,
                    span_pt=_as_float(row["span_pt"]),
                    status=str(row["status"] or ""),
                    dimension_line=_as_float(row["dimension_line"]),
                    alternative_extents=_alternative_extents(
                        row["alternatives_json"], orientation
                    ),
                ),
            }
        )

    # A closed-footprint extent is the anchor. The footprint itself proves that
    # the measured boundaries bound one real drawn object. A second annotation
    # (including one whose printed value does not agree with the declared scale)
    # is only attached when it lies on exactly that same extent in the same view,
    # orientation and scale. An annotation that matches more than one competing
    # footprint is ambiguous and is not attached to either.
    anchors: dict[tuple[Any, ...], tuple[float, float]] = {}
    for item in rows:
        if item["status"] != "supported" or item["footprint"] is None:
            continue
        footprint = item["footprint"]
        axis = _measured_axis(
            item["boundaries"], footprint, item["orientation"]
        )
        if axis is None:
            continue
        key = _group_key(
            item["page_uid"],
            item["view_key"],
            axis,
            footprint,
            item["scale"],
        )
        anchors[key] = item["boundaries"]

    readings_by_group: dict[tuple[Any, ...], list[DimensionReading]] = {
        key: [] for key in anchors
    }
    for item in rows:
        matches: list[tuple[Any, ...]] = []
        low, high = item["boundaries"]
        for key, (anchor_low, anchor_high) in anchors.items():
            if (
                item["page_uid"] != key[0]
                or item["view_key"] != key[1]
                or item["scale"] != key[4]
            ):
                continue
            if (
                abs(low - anchor_low) <= BOUNDARY_TOLERANCE_PT
                and abs(high - anchor_high) <= BOUNDARY_TOLERANCE_PT
            ):
                matches.append(key)
        if len(matches) == 1:
            readings_by_group[matches[0]].append(item["reading"])

    groups: list[DuplicateDimensionGroup] = []
    applicable_pages: set[str] = set()
    for key, readings in sorted(readings_by_group.items(), key=lambda item: repr(item[0])):
        # A scale-agreeing reading is always part of the extent. A reading whose
        # printed value does not agree with the declared scale is only retained
        # when its dimension line is close to the anchored footprint; otherwise
        # it is a coincidental same-coordinate annotation, not a conflict.
        footprint = tuple(float(v) for v in key[3])
        kept = [
            r
            for r in readings
            if r.scale_agreement
            or _near_footprint(r.dimension_line, footprint, str(key[2]))
        ]
        # The same extent must be measured by at least two distinct
        # annotations. Identical annotation keys are one reading.
        unique = {r.annotation_key: r for r in kept}
        if len(unique) < 2:
            continue
        ordered = tuple(
            sorted(
                unique.values(),
                key=lambda r: (r.printed_value, r.annotation_key),
            )
        )
        applicable_pages.add(str(key[0]))
        distinct: list[float] = []
        for reading in ordered:
            if not any(_same_value(reading.printed_value, seen) for seen in distinct):
                distinct.append(reading.printed_value)
        if len(distinct) > 1 and _nested_overall_relation(
            ordered, anchors[key], int(key[4]) if key[4] is not None else None
        ):
            # EV-9A: a member and its overall measure nested intervals, not one
            # extent. The group is recorded but is not a duplicate-extent
            # conflict and produces no finding.
            outcome = OUTCOME_NESTED
        elif len(distinct) > 1:
            outcome = OUTCOME_CONFLICTING
        else:
            outcome = OUTCOME_CORROBORATED
        groups.append(
            DuplicateDimensionGroup(
                page_uid=str(key[0]),
                view_key=str(key[1]) or None,
                orientation=("H" if str(key[2]) == "x" else "V"),
                footprint=tuple(float(v) for v in key[3]),  # type: ignore[arg-type]
                scale_denominator=int(key[4]) if key[4] is not None else None,
                readings=ordered,
                outcome=outcome,
            )
        )
    # Groups are only meaningful when they cover a measured extent; a single
    # duplicate equal reading is a corroboration, never a finding.
    corroborated = sum(1 for g in groups if g.outcome == OUTCOME_CORROBORATED)
    conflicting = sum(1 for g in groups if g.outcome == OUTCOME_CONFLICTING)
    nested = sum(1 for g in groups if g.outcome == OUTCOME_NESTED)
    return DuplicateDimensionResult(
        version=DUPLICATE_DIMENSION_VERSION,
        groups=tuple(groups),
        pages_examined=len(pages_examined),
        pages_applicable=len(applicable_pages),
        corroborated_groups=corroborated,
        conflicting_groups=conflicting,
        nested_groups=nested,
        readings_examined=sum(len(g.readings) for g in groups),
    )


def _value_phrase(values: Sequence[float]) -> str:
    return join_is([f"{v:g} mm" for v in sorted(values)])


class DuplicateDimensionConsistency(Rule):
    """R-I1 — the same measured extent carries different printed values."""

    rule_id = DUPLICATE_DIMENSION_RULE_ID
    rule_version = "1.0.0"
    category = DUPLICATE_DIMENSION_CATEGORY
    title_is = "Sama mælda bil er víddarmerkt með ólíkum gildum"
    description_is = (
        "Ber saman endurteknar víddarmerkingar sem tengjast sama lokuðu "
        "rúmfræðilegu viðfangi, sömu sýn, sömu stefnu og sama skráða mælikvarða. "
        "Ef öll gildi eru eins er það staðfesting; ef þau eru ólík er um "
        "vélræna ábendingu að ræða sem krefst yfirferðar."
    )
    default_severity = SEV_INQUIRY
    requires = ("dimension_annotations",)

    def evaluate(self, ctx: RuleContext) -> RuleResult:
        result = RuleResult(self.rule_id, self.rule_version)
        # Adaptive Engine-1: the planner selects the pages whose persisted
        # evidence can support this check. The rule still re-reads and
        # re-validates the evidence; a page the plan missed but that has a
        # qualifying anchor is added rather than silently dropped.
        selected_pages: set[str] | None = None
        plan = getattr(ctx, "adaptive_plan", None)
        if isinstance(plan, Mapping):
            selected_pages = set()
            for page in plan.get("pages") or ():
                if not isinstance(page, Mapping):
                    continue
                checks = page.get("checks") if isinstance(page.get("checks"), Mapping) else {}
                if checks.get(DUPLICATE_DIMENSION_RULE_ID) == "selected":
                    page_uid = page.get("page_uid")
                    if page_uid:
                        selected_pages.add(str(page_uid))
            expected = set(candidate_pages(ctx.db, ctx.run_id))
            missing = expected - selected_pages
            if missing:
                selected_pages |= missing
                result.add_eval(
                    "run",
                    ctx.run_id,
                    EVAL_CLEAN,
                    examined=0,
                    applicable=0,
                    reason=(
                        "the adaptive plan under-selected this check; "
                        f"{len(missing)} qualifying page(s) were re-added from evidence"
                    ),
                    details={"plan_under_selection": sorted(missing)},
                )
        try:
            detection = detect_duplicate_dimensions(
                ctx.db, ctx.run_id, page_uids=selected_pages
            )
        except Exception as exc:  # fail closed, never a fabricated difference
            result.add_eval(
                "run",
                ctx.run_id,
                EVAL_NOT_APPLICABLE,
                examined=0,
                applicable=0,
                reason=(
                    "duplicate-dimension evidence could not be read: "
                    f"{type(exc).__name__}"
                ),
            )
            return result

        by_page: dict[str, list[DuplicateDimensionGroup]] = {}
        for group in detection.groups:
            by_page.setdefault(group.page_uid, []).append(group)
        # Every page that carries supported annotation evidence is accounted
        # for, so a page without a duplicate is an explicit clean evaluation,
        # not a silently skipped one.
        for page_uid in sorted(ctx.page_index_by_page):
            groups = by_page.get(page_uid, [])
            if not groups:
                result.add_eval(
                    "drawing",
                    page_uid,
                    EVAL_NOT_APPLICABLE,
                    examined=0,
                    applicable=0,
                    reason=(
                        "no supported closed-footprint dimension with an explicit "
                        "scale is available for a duplicate-extent check"
                    ),
                )
                continue
            conflicting = [g for g in groups if g.outcome == OUTCOME_CONFLICTING]
            corroborated = [g for g in groups if g.outcome == OUTCOME_CORROBORATED]
            nested = [g for g in groups if g.outcome == OUTCOME_NESTED]
            details = {
                "corroborated_groups": len(corroborated),
                "conflicting_groups": len(conflicting),
                "nested_groups": len(nested),
                "readings_examined": sum(len(g.readings) for g in groups),
            }
            if not conflicting:
                if nested and not corroborated:
                    reason = (
                        f"{len(nested)} measured extent(s) are a nested "
                        "overall/member relation, not one duplicate extent"
                    )
                elif nested:
                    reason = (
                        f"{len(corroborated)} repeated measured extent(s) agree "
                        "with one printed value; "
                        f"{len(nested)} nested overall/member relation(s) were "
                        "not treated as a duplicate extent"
                    )
                else:
                    reason = (
                        f"{len(corroborated)} repeated measured extent(s) agree "
                        "with one printed value"
                    )
                result.add_eval(
                    "drawing",
                    page_uid,
                    EVAL_CLEAN,
                    examined=details["readings_examined"],
                    applicable=1,
                    reason=reason,
                    details=details,
                )
                continue
            result.add_eval(
                "drawing",
                page_uid,
                EVAL_CANDIDATE,
                examined=details["readings_examined"],
                applicable=1,
                reason=(
                    f"{len(conflicting)} measured extent(s) carry more than one "
                    "printed value"
                ),
                details=details,
            )
            for group in conflicting:
                result.candidates.append(
                    self._candidate(ctx, group)
                )
        return result

    def _candidate(
        self, ctx: RuleContext, group: DuplicateDimensionGroup
    ) -> Any:
        page_uid = group.page_uid
        rel_path = ctx.rel_path(page_uid)
        drawing_identifier = ctx.drawing_id(page_uid)
        values = group.values
        evidence: list[EvidenceRef] = []
        for ordinal, reading in enumerate(group.readings):
            bbox = reading.text_bbox
            evidence.append(
                EvidenceRef(
                    side="source",
                    role="dimension_value",
                    anchor_text=reading.printed_text,
                    page_uid=page_uid,
                    rel_path=rel_path,
                    target_identifier=reading.printed_text,
                    x0=bbox[0] if bbox else None,
                    y0=bbox[1] if bbox else None,
                    x1=bbox[2] if bbox else None,
                    y1=bbox[3] if bbox else None,
                    note=(
                        "supported printed dimension over the same measured "
                        f"extent ({reading.scale_agreement and 'scale-consistent' or 'not scale-consistent'})"
                    ),
                    ordinal=ordinal,
                )
            )
        footprint_text = ", ".join(f"{v:.1f}" for v in group.footprint)
        consistent = [r for r in group.readings if r.scale_agreement]
        consistent_values = sorted({f"{r.printed_value:g} mm" for r in consistent})
        consistency_text = (
            f"Gildið/gildin sem stenst skráðan mælikvarða: {join_is(consistent_values)}. "
            if consistent_values
            else "Ekkert þeirra stenst skráðan mælikvarða sjálfstætt. "
        )
        title = self.title_is
        summary = (
            f"Á teikningunni {drawing_identifier or rel_path or page_uid} er sama "
            f"mælda bilið ({group.orientation}) víddarmerkt með {len(values)} "
            f"ólíkum gildum: {_value_phrase(values)}."
        )
        detail = (
            f"Blað {rel_path or page_uid} (auðkenni {drawing_identifier or 'óþekkt'}) "
            f"ber {len(group.readings)} studdar víddarmerkingar yfir sama lokaða "
            f"rúmfræðilega viðfang í sömu sýn, sömu stefnu og sama skráða "
            f"mælikvarða (1:{group.scale_denominator}). Viðfang: [{footprint_text}] "
            f"(PDF-punktar). Prentuð gildi: {_value_phrase(values)}. "
            f"{consistency_text}"
            "Þetta er vélræn ábending um innra ósamræmi í víddarmerkingum; hvort "
            "gildið er rétt eða hvort merkingarnar eiga við ólíka eiginleika "
            "krefst yfirferðar verkfræðings. Ekki er fullyrt að um hönnunarvillu "
            "sé að ræða."
        )
        return make_candidate(
            self,
            confidence=CONF_STRONG,
            severity=SEV_INQUIRY,
            title_is=title,
            summary_is=summary,
            detail_is=detail,
            reviewer_action_is=(
                "Berðu saman víddarmerkingarnar á blaðinu og staðfestu hvort sama "
                "lengd er málsett tvisvar með misvísandi gildi og hvor merkingin "
                "eigi við."
            ),
            uncertainty_is=(
                "Sama rúmfræðilega bil getur í undantekningartilvikum tengjast "
                "tveimur ólíkum eiginleikum; því er niðurstaðan ábending, ekki "
                "staðfest villa."
            ),
            source_identifier=drawing_identifier,
            target_identifiers=[f"{v:g}" for v in values],
            comparison={
                "basis": "same_page_same_view_same_footprint_same_scale",
                "version": DUPLICATE_DIMENSION_VERSION,
                "page_uid": page_uid,
                "view_key": group.view_key,
                "orientation": group.orientation,
                "footprint": [round(float(v), 3) for v in group.footprint],
                "declared_scale_denominator": group.scale_denominator,
                "values": list(values),
                "readings": [r.to_dict() for r in group.readings],
            },
            fingerprint_seed=(
                "duplicate_dimension",
                page_uid,
                group.view_key or "",
                group.orientation,
                tuple(round(float(v), 1) for v in group.footprint),
                tuple(sorted(round(float(v), 3) for v in values)),
            ),
            group_key=stable_hash("group", self.rule_id, page_uid, group.orientation),
            drawings=[ctx.drawing_ref("source", page_uid, 0)],
            evidence=evidence,
        )


__all__ = [
    "BOUNDARY_TOLERANCE_PT",
    "DUPLICATE_DIMENSION_CATEGORY",
    "DUPLICATE_DIMENSION_RULE_ID",
    "DUPLICATE_DIMENSION_VERSION",
    "OUTCOME_CONFLICTING",
    "OUTCOME_CORROBORATED",
    "OUTCOME_NESTED",
    "DimensionReading",
    "DuplicateDimensionGroup",
    "DuplicateDimensionResult",
    "DuplicateDimensionConsistency",
    "candidate_pages",
    "detect_duplicate_dimensions",
]
