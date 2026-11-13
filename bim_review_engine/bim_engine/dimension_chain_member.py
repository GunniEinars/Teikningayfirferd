"""EV-3A/EV-3C — chain-member contradiction detection and rule R-J7.

EV-3A implemented, in production code, the chain-localised contradiction
signature that EV-2A..EV-2D-F measured on a read-only replay. EV-3C exposes that
same frozen definition through the ordinary rule/finding lifecycle as ``R-J7``:
one advisory inquiry per gated signature, with locatable bounding-box evidence
and truthful coverage of what the check could not examine. The rule never writes
an index row, never calls a model and never creates a second comparison pipeline.

The signature (frozen in the EV-3A phase file; do not tune it):

1. one reconstructed chain (the production R-J1 grouping rules)
2. exactly one member whose own persisted corroboration is ``contradicted``
3. every other member and the overall are ``corroborated``
4. the overall's drawn geometry equals the geometric sum of the members
5. the contradicted member's own geometric length restores the printed sum
6. the contradicted member passes the recorded selection gate
   (``candidate_selection.plausible_geometry_count == 1`` and
   ``candidate_selection.geometry_stable is True``)

A signature that fails only gate 6 is reported as ``gated_out``; it is never a
candidate.

Reading extent
--------------

Every reading's extent is taken from its persisted ``termination_json.ends``
(two ``extension_line`` entries, perpendicular within the production 0.6 pt
tolerance, tested in the stored frame recorded by
``termination_json.coordinate_orientation``; the row orientation is used only
when no stored frame was recorded). The selected ``boundary0/boundary1`` are the
fallback. The printed value never influences which extent is used.

The production reading gate (``dimension_chain._eligible_reading``) is reused
directly. Two of its value-coupled conditions are released because a
contradicted reading is exactly what the shadow must see: the SQL does not
restrict ``status`` to ``supported``, and the persisted ``scale_agreement`` flag
is not required (it is derived from the printed value's scale error). Every other
condition is the production one, plus the structural conditions the replay
already applied (two real terminations, one plausible dimension line, a positive
span).
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from typing import Any, Mapping, Sequence

from .constants import (
    CAT_DIMENSION_CHAIN_MEMBER,
    CONF_STRONG,
    EVAL_CANDIDATE,
    EVAL_CLEAN,
    EVAL_NOT_APPLICABLE,
    SEV_INQUIRY,
)
from .dimension_annotations import SCALE_AGREEMENT_TOLERANCE
from .findings import (
    EvidenceRef,
    Rule,
    RuleContext,
    RuleResult,
    make_candidate,
)
from .index_store import stable_hash
from .dimension_chain import (
    MIN_CHAIN_SEGMENTS,
    REFUSAL_AMBIGUOUS_OVERALL,
    REFUSAL_COMPETING_CHAIN,
    REFUSAL_NO_OVERALL,
    ChainReading,
    _as_float,
    _cluster_by_line,
    _contiguous_runs,
    _eligible_reading,
    _json_object,
    _line_segments,
    _overall_candidates,
    _printed_precision_mm,
    _rounding_allowance_mm,
)

#: EV-3C: 1.1.0 adds locatable evidence geometry (text boxes and the persisted
#: extension-line boxes), the extra coverage counters and the R-J7 rule. The
#: frozen detection definition itself is unchanged from EV-3A 1.0.0.
DIMENSION_CHAIN_MEMBER_VERSION = "1.1.1"

CHAIN_MEMBER_RULE_ID = "R-J7"
CHAIN_MEMBER_CATEGORY = CAT_DIMENSION_CHAIN_MEMBER
CHAIN_MEMBER_AUTHORITY = (
    "advisory_chain_member_contradiction_not_engineering_signoff"
)

#: The production extension-line perpendicularity tolerance
#: (``dimension_annotations._termination_anchor``).
ENDS_PERPENDICULAR_TOLERANCE_PT = 0.6


def format_mm(value: float) -> str:
    """Presentation-only millimetre text (EV-3D wording fix).

    Printed drawing values are whole millimetres. A geometric length that is
    within 0.5 mm of a whole millimetre is therefore shown as that whole
    number; anything else keeps one decimal. This changes message text only,
    never a stored number or a detection decision.
    """

    nearest = int(math.floor(float(value) + 0.5))
    if abs(float(value) - nearest) <= 0.5:
        return str(nearest)
    return f"{float(value):.1f}"

ANCHOR_ENDS = "ends"
ANCHOR_SELECTED = "selected_boundaries"

CHAIN_SIGNATURE = "signature"
CHAIN_TWO_OR_MORE_CONTRADICTED = "two_or_more_contradicted"
CHAIN_ONE_CONTRADICTED_OTHER_UNCORROBORATED = "one_contradicted_other_uncorroborated"
CHAIN_ONE_CONTRADICTED_OVERALL_MISMATCH = "one_contradicted_overall_mismatch"
CHAIN_ALL_MEMBERS_AGREE = "all_members_agree"
CHAIN_NO_CONTRADICTION_OTHER_UNCORROBORATED = "no_contradiction_other_uncorroborated"

CHAIN_CLASSES = (
    CHAIN_SIGNATURE,
    CHAIN_TWO_OR_MORE_CONTRADICTED,
    CHAIN_ONE_CONTRADICTED_OTHER_UNCORROBORATED,
    CHAIN_ONE_CONTRADICTED_OVERALL_MISMATCH,
    CHAIN_ALL_MEMBERS_AGREE,
    CHAIN_NO_CONTRADICTION_OTHER_UNCORROBORATED,
)

CORROBORATED = "corroborated"
CONTRADICTED = "contradicted"

_FRAME_STORED = "coordinate_orientation"
_FRAME_ROW = "row_orientation"
_FRAME_NONE = "unavailable"


@dataclass(frozen=True)
class MemberEvidence:
    """The persisted, value-bearing evidence attached to one reading.

    Kept separate from :class:`~bim_engine.dimension_chain.ChainReading` so the
    production grouping helpers can be reused unchanged. No text is stored.
    """

    annotation_key: str
    corroboration: str
    plausible_geometry_count: int | None
    geometry_stable: bool | None
    anchor_source: str
    extension_line_boxes: tuple[tuple[float, float, float, float], ...] = ()


@dataclass(frozen=True)
class ReconstructedChain:
    """One reconstructed chain and its frozen v1 classification."""

    page_uid: str
    view_key: str
    orientation: str
    scale_denominator: int
    chain_line: float
    start: float
    end: float
    segments: tuple[ChainReading, ...]
    overall: ChainReading
    chain_class: str
    reasons: tuple[str, ...]
    contradicted_member: int | None
    overall_corroborated: bool
    geometry_sum_ok: bool
    overall_agrees: bool
    restored_sum_ok: bool
    gate_passed: bool
    member_anchor_sources: tuple[str, ...]

    @property
    def signature(self) -> bool:
        return self.chain_class == CHAIN_SIGNATURE

    @property
    def signature_with_gate(self) -> bool:
        return self.signature and self.gate_passed

    def to_counts_dict(self) -> dict[str, Any]:
        return {
            "chain_class": self.chain_class,
            "segments": len(self.segments),
            "contradicted_member": self.contradicted_member,
            "overall_corroborated": bool(self.overall_corroborated),
            "geometry_sum_ok": bool(self.geometry_sum_ok),
            "overall_agrees": bool(self.overall_agrees),
            "restored_sum_ok": bool(self.restored_sum_ok),
            "gate_passed": bool(self.gate_passed),
            "reasons": list(self.reasons),
        }


@dataclass(frozen=True)
class ChainMemberRecord:
    """One gated chain-member signature. Pure data; no drawing text."""

    page_uid: str
    view_key: str
    orientation: str
    scale_denominator: int
    member_annotation_key: str
    overall_annotation_key: str
    member_printed_mm: float
    member_geometric_mm: float
    overall_printed_mm: float
    geometric_sum_mm: float
    plausible_geometry_count: int | None
    geometry_stable: bool | None
    member_anchor_source: str
    segment_anchor_sources: tuple[str, ...]
    member_printed_text: str = ""
    overall_printed_text: str = ""
    sibling_printed_texts: tuple[str, ...] = ()
    member_text_bbox: tuple[float, float, float, float] | None = None
    overall_text_bbox: tuple[float, float, float, float] | None = None
    sibling_text_bboxes: tuple[tuple[float, float, float, float] | None, ...] = ()
    member_boundary_low: float | None = None
    member_boundary_high: float | None = None
    member_dimension_line: float | None = None
    overall_boundary_low: float | None = None
    overall_boundary_high: float | None = None
    overall_dimension_line: float | None = None
    chain_start: float | None = None
    chain_end: float | None = None
    member_extension_line_boxes: tuple[
        tuple[float, float, float, float], ...
    ] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "page_uid": self.page_uid,
            "view_key": self.view_key,
            "orientation": self.orientation,
            "scale_denominator": int(self.scale_denominator),
            "member_annotation_key": self.member_annotation_key,
            "overall_annotation_key": self.overall_annotation_key,
            "member_printed_mm": round(float(self.member_printed_mm), 3),
            "member_geometric_mm": round(float(self.member_geometric_mm), 3),
            "overall_printed_mm": round(float(self.overall_printed_mm), 3),
            "geometric_sum_mm": round(float(self.geometric_sum_mm), 3),
            "plausible_geometry_count": self.plausible_geometry_count,
            "geometry_stable": self.geometry_stable,
            "member_anchor_source": self.member_anchor_source,
            "segment_anchor_sources": list(self.segment_anchor_sources),
            "member_printed_text": self.member_printed_text,
            "overall_printed_text": self.overall_printed_text,
            "sibling_printed_texts": list(self.sibling_printed_texts),
            "member_text_bbox": (
                list(self.member_text_bbox) if self.member_text_bbox else None
            ),
            "overall_text_bbox": (
                list(self.overall_text_bbox) if self.overall_text_bbox else None
            ),
            "sibling_text_bboxes": [
                list(box) if box else None for box in self.sibling_text_bboxes
            ],
            "member_boundaries": (
                [round(self.member_boundary_low, 3), round(self.member_boundary_high, 3)]
                if self.member_boundary_low is not None
                and self.member_boundary_high is not None
                else None
            ),
            "member_dimension_line": (
                round(self.member_dimension_line, 3)
                if self.member_dimension_line is not None
                else None
            ),
            "overall_boundaries": (
                [round(self.overall_boundary_low, 3), round(self.overall_boundary_high, 3)]
                if self.overall_boundary_low is not None
                and self.overall_boundary_high is not None
                else None
            ),
            "overall_dimension_line": (
                round(self.overall_dimension_line, 3)
                if self.overall_dimension_line is not None
                else None
            ),
            "chain_extent_pt": (
                [round(self.chain_start, 3), round(self.chain_end, 3)]
                if self.chain_start is not None and self.chain_end is not None
                else None
            ),
            "member_extension_line_boxes": [
                list(box) for box in self.member_extension_line_boxes
            ],
        }


@dataclass(frozen=True)
class ChainMemberShadowResult:
    """The complete read-only result of the shadow pass."""

    version: str
    records: tuple[ChainMemberRecord, ...]
    chains: tuple[ReconstructedChain, ...]
    counts: Mapping[str, int]
    refused: Mapping[str, int] = field(default_factory=dict)
    excluded_readings: Mapping[str, int] = field(default_factory=dict)

    def to_counts_dict(self) -> dict[str, Any]:
        """Counts-only payload suitable for publication (no identifiers)."""

        return {
            "version": self.version,
            "counts": {key: int(value) for key, value in sorted(self.counts.items())},
            "refused": {key: int(value) for key, value in sorted(self.refused.items())},
            "excluded_readings": {
                key: int(value) for key, value in sorted(self.excluded_readings.items())
            },
            "chain_classes": {
                name: sum(1 for chain in self.chains if chain.chain_class == name)
                for name in CHAIN_CLASSES
            },
        }


# ---------------------------------------------------------------------------
# Persisted termination geometry (value-free extent)
# ---------------------------------------------------------------------------


def _termination_anchor(
    segment: Mapping[str, Any], orientation: str
) -> float | None:
    """Mirror ``dimension_annotations._termination_anchor`` for JSON segments.

    An extension line crosses the dimension line at its own constant
    coordinate; it must be perpendicular to the dimension axis within the
    production 0.6 pt tolerance.
    """

    x0 = _as_float(segment.get("x0"))
    y0 = _as_float(segment.get("y0"))
    x1 = _as_float(segment.get("x1"))
    y1 = _as_float(segment.get("y1"))
    if x0 is None or y0 is None or x1 is None or y1 is None:
        return None
    if orientation == "H":
        if abs(x1 - x0) > ENDS_PERPENDICULAR_TOLERANCE_PT:
            return None
        return x0
    if abs(y1 - y0) > ENDS_PERPENDICULAR_TOLERANCE_PT:
        return None
    return y0


def _segment_box(
    segment: Mapping[str, Any],
) -> tuple[float, float, float, float] | None:
    """The persisted segment's own axis-aligned bounding box, or ``None``."""

    x0 = _as_float(segment.get("x0"))
    y0 = _as_float(segment.get("y0"))
    x1 = _as_float(segment.get("x1"))
    y1 = _as_float(segment.get("y1"))
    if x0 is None or y0 is None or x1 is None or y1 is None:
        return None
    return (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))


def _ending_line_boxes(
    row: Mapping[str, Any],
) -> tuple[tuple[float, float, float, float], ...]:
    """The two persisted extension-line boxes used by a usable ends extent."""

    term = _json_object(row.get("termination_json"))
    ends = term.get("ends")
    if not isinstance(ends, list) or len(ends) != 2:
        return ()
    boxes: list[tuple[float, float, float, float]] = []
    for item in ends:
        if not isinstance(item, Mapping):
            return ()
        segment = item.get("segment")
        if not isinstance(segment, Mapping):
            return ()
        box = _segment_box(segment)
        if box is None:
            return ()
        boxes.append(box)
    return tuple(boxes)


def frame_orientation(row: Mapping[str, Any]) -> tuple[str | None, str]:
    """The orientation of the frame the persisted segment coordinates live in."""

    term = _json_object(row.get("termination_json"))
    stored = str(term.get("coordinate_orientation") or "")
    if stored in ("H", "V"):
        return stored, _FRAME_STORED
    row_orientation = str(row.get("orientation") or "")
    if row_orientation in ("H", "V"):
        return row_orientation, _FRAME_ROW
    return None, _FRAME_NONE


def ends_extent(
    row: Mapping[str, Any],
) -> tuple[tuple[float, float] | None, str]:
    """``(extent, reason)`` copied from ``termination_json.ends``.

    Value-free by construction: only the two persisted extension-line segment
    coordinates and their stored frame are read. Refuses unless exactly two
    entries exist and both are perpendicular ``extension_line`` terminations.
    """

    term = _json_object(row.get("termination_json"))
    ends = term.get("ends")
    if not isinstance(ends, list) or len(ends) != 2:
        return None, "ends_missing"
    if not all(
        isinstance(item, Mapping) and str(item.get("kind") or "") == "extension_line"
        for item in ends
    ):
        return None, "not_two_extension_lines"
    orientation, _source = frame_orientation(row)
    if orientation not in ("H", "V"):
        return None, "frame_unavailable"
    anchors: list[float] = []
    for item in ends:
        segment = item.get("segment")
        if not isinstance(segment, Mapping):
            return None, "ends_missing"
        anchor = _termination_anchor(segment, orientation)
        if anchor is None:
            return None, "not_perpendicular"
        anchors.append(anchor)
    low, high = sorted(anchors)
    if high - low <= 0.0:
        return None, "zero_span"
    return (low, high), "available"


# ---------------------------------------------------------------------------
# Reading load (production gate, widened only where the replay widens it)
# ---------------------------------------------------------------------------


def _selection(row: Mapping[str, Any]) -> Mapping[str, Any]:
    return _json_object(_json_object(row.get("evidence_json")).get("candidate_selection"))


def _corroboration(row: Mapping[str, Any]) -> str:
    block = _json_object(
        _json_object(row.get("evidence_json")).get("measurement_corroboration")
    )
    return str(block.get("status") or "absent")


def _structural_reading(
    row: Mapping[str, Any],
    excluded: Counter,
) -> tuple[ChainReading | None, MemberEvidence | None]:
    """One persisted row reduced to the frozen reading conditions.

    The production ``_eligible_reading`` is called unchanged. Only the
    value-derived ``scale_agreement`` flag is supplied as true; the SQL caller
    already removed the ``status`` restriction.
    """

    evidence = _json_object(row.get("evidence_json"))
    if evidence.get("raster_apparatus"):
        excluded["raster_authority"] += 1
        return None, None
    if str(evidence.get("evidence_origin") or "native") != "native":
        excluded["origin_not_native"] += 1
        return None, None
    payload = {
        "annotation_key": row.get("annotation_key"),
        "page_uid": row.get("page_uid"),
        "view_key": row.get("view_key"),
        "orientation": row.get("orientation"),
        "declared_scale_denominator": row.get("declared_scale_denominator"),
        "printed_text": row.get("printed_text"),
        "printed_value": row.get("printed_value"),
        "boundary0": row.get("boundary0"),
        "boundary1": row.get("boundary1"),
        "dimension_line": row.get("dimension_line"),
        "span_pt": row.get("span_pt"),
        "text_bbox_json": row.get("text_bbox_json"),
        "view_scale_status": row.get("view_scale_status"),
        "view_assignment": row.get("view_assignment"),
        "unit_status": row.get("unit_status"),
        "printed_unit": row.get("printed_unit"),
        "scale_agreement": 1,
        "evidence_json": row.get("evidence_json"),
    }
    local: Counter = Counter()
    reading = _eligible_reading(payload, excluded=local)
    if reading is None:
        for reason, count in local.items():
            excluded[reason] += count
        return None, None
    if reading.span_pt is None or reading.span_pt <= 0:
        excluded["span_missing"] += 1
        return None, None
    term = _json_object(row.get("termination_json"))
    ends = term.get("ends") or []
    boundaries = term.get("boundaries") or []
    real_ends = sum(1 for item in ends if isinstance(item, Mapping))
    if real_ends != 2 or len(boundaries) != 2:
        excluded["two_real_terminations_missing"] += 1
        return None, None
    selection = _selection(row)
    plausible = selection.get("plausible_geometry_count")
    if not isinstance(plausible, int) or plausible < 1:
        excluded["no_plausible_dimension_line"] += 1
        return None, None
    status = _corroboration(row)
    extent, _reason = ends_extent(row)
    if extent is None:
        anchor_source = ANCHOR_SELECTED
        extension_boxes: tuple[tuple[float, float, float, float], ...] = ()
    else:
        anchor_source = ANCHOR_ENDS
        extension_boxes = _ending_line_boxes(row)
        reading = replace(
            reading,
            boundary_low=float(extent[0]),
            boundary_high=float(extent[1]),
            span_pt=float(extent[1] - extent[0]),
        )
    return reading, MemberEvidence(
        annotation_key=reading.annotation_key,
        corroboration=status,
        plausible_geometry_count=int(plausible),
        geometry_stable=(
            selection.get("geometry_stable")
            if isinstance(selection.get("geometry_stable"), bool)
            else None
        ),
        anchor_source=anchor_source,
        extension_line_boxes=extension_boxes,
    )


def _load_readings(
    conn: Any, run_id: str
) -> tuple[list[ChainReading], dict[str, MemberEvidence], Counter]:
    excluded: Counter = Counter()
    table = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        ("dimension_annotations",),
    ).fetchone()
    if table is None:
        return [], {}, excluded
    rows = conn.execute(
        """
        SELECT annotation_key, page_uid, view_key, orientation,
               declared_scale_denominator, printed_text, printed_value,
               boundary0, boundary1, dimension_line, span_pt, text_bbox_json,
               view_scale_status, view_assignment, unit_status, printed_unit,
               status, termination_json, evidence_json, annotation_kind,
               scale_agreement
        FROM dimension_annotations
        WHERE run_id = ?
          AND annotation_kind = 'linear_dimension'
        ORDER BY page_uid, annotation_key
        """,
        (run_id,),
    ).fetchall()
    readings: list[ChainReading] = []
    evidence_by_key: dict[str, MemberEvidence] = {}
    for raw in rows:
        row = dict(raw)
        reading, evidence = _structural_reading(row, excluded)
        if reading is None or evidence is None:
            continue
        readings.append(reading)
        evidence_by_key[reading.annotation_key] = evidence
    return readings, evidence_by_key, excluded


# ---------------------------------------------------------------------------
# Reconstruction (production grouping helpers, widened reading set)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _Candidate:
    group_key: tuple[Any, ...]
    chain_line: float
    start: float
    end: float
    segments: tuple[ChainReading, ...]
    overall: ChainReading

    @property
    def signature(self) -> tuple[Any, ...]:
        return (
            round(self.start, 2),
            round(self.end, 2),
            tuple(
                sorted(
                    (
                        round(segment.printed_value, 3),
                        round(segment.boundary_low, 2),
                        round(segment.boundary_high, 2),
                    )
                    for segment in self.segments
                )
            ),
            round(self.overall.printed_value, 3),
        )


def _build_candidates(
    readings: Sequence[ChainReading],
) -> tuple[list[_Candidate], Counter]:
    groups: dict[tuple[Any, ...], list[ChainReading]] = defaultdict(list)
    for reading in readings:
        groups[
            (
                reading.page_uid,
                reading.view_key,
                reading.orientation,
                reading.scale_denominator,
            )
        ].append(reading)

    refused: Counter = Counter()
    candidates: list[_Candidate] = []
    for group_key, items in sorted(groups.items(), key=lambda pair: repr(pair[0])):
        for cluster in _cluster_by_line(items):
            segments, refusal = _line_segments(cluster)
            if refusal is not None:
                refused[refusal] += 1
                continue
            assert segments is not None
            runs, refusal = _contiguous_runs(segments)
            if refusal is not None:
                refused[refusal] += 1
                continue
            assert runs is not None
            chain_line = cluster[0].dimension_line
            for run in runs:
                if len(run.segments) < MIN_CHAIN_SEGMENTS:
                    refused["single_member_run_not_a_chain"] += 1
                    continue
                overalls = _overall_candidates(run, items, chain_line)
                if not overalls:
                    refused[REFUSAL_NO_OVERALL] += 1
                    continue
                if len({round(item.printed_value, 3) for item in overalls}) > 1:
                    refused[REFUSAL_AMBIGUOUS_OVERALL] += 1
                    continue
                overall = sorted(
                    overalls, key=lambda item: (item.dimension_line, item.annotation_key)
                )[0]
                candidates.append(
                    _Candidate(
                        group_key=group_key,
                        chain_line=chain_line,
                        start=run.start,
                        end=run.end,
                        segments=tuple(run.segments),
                        overall=overall,
                    )
                )

    by_extent: dict[tuple[Any, ...], list[_Candidate]] = defaultdict(list)
    for candidate in candidates:
        by_extent[
            (
                candidate.group_key,
                round(candidate.start, 2),
                round(candidate.end, 2),
            )
        ].append(candidate)
    unique: list[_Candidate] = []
    for _extent_key, extent_candidates in sorted(
        by_extent.items(), key=lambda pair: repr(pair[0])
    ):
        if len({candidate.signature for candidate in extent_candidates}) > 1:
            refused[REFUSAL_COMPETING_CHAIN] += 1
            continue
        unique.append(
            sorted(
                extent_candidates,
                key=lambda candidate: (
                    candidate.chain_line,
                    candidate.overall.dimension_line,
                    candidate.overall.annotation_key,
                ),
            )[0]
        )
    return unique, refused


def _classify(
    candidate: _Candidate,
    evidence_by_key: Mapping[str, MemberEvidence],
) -> ReconstructedChain:
    scale = int(candidate.group_key[3])
    mm_per_pt = 25.4 / 72.0 * scale
    segments = candidate.segments
    overall = candidate.overall
    precision = _printed_precision_mm(
        [segment.printed_text for segment in segments] + [overall.printed_text]
    )
    allowance = _rounding_allowance_mm(len(segments), precision)
    geometric = [segment.span_pt * mm_per_pt for segment in segments]
    total_geometric = sum(geometric)
    overall_geometric = (overall.span_pt or 0.0) * mm_per_pt
    band = max(allowance, SCALE_AGREEMENT_TOLERANCE * overall.printed_value)

    contradicted = [
        index
        for index, segment in enumerate(segments)
        if evidence_by_key.get(segment.annotation_key) is not None
        and evidence_by_key[segment.annotation_key].corroboration == CONTRADICTED
    ]
    uncorroborated = [
        index
        for index, segment in enumerate(segments)
        if evidence_by_key.get(segment.annotation_key) is not None
        and evidence_by_key[segment.annotation_key].corroboration
        not in (CORROBORATED, CONTRADICTED)
    ]
    overall_corroborated = (
        evidence_by_key.get(overall.annotation_key) is not None
        and evidence_by_key[overall.annotation_key].corroboration == CORROBORATED
    )
    geometry_sum_ok = abs(overall_geometric - total_geometric) <= max(
        0.5 * mm_per_pt, 1e-9
    )
    overall_agrees = abs(overall.printed_value - total_geometric) <= band

    restored_ok = False
    gate_passed = False
    if len(contradicted) == 1:
        index = contradicted[0]
        restored = (
            sum(
                segment.printed_value
                for other, segment in enumerate(segments)
                if other != index
            )
            + segments[index].span_pt * mm_per_pt
        )
        restored_ok = abs(restored - overall.printed_value) <= band
        member = evidence_by_key.get(segments[index].annotation_key)
        gate_passed = bool(
            member is not None
            and member.plausible_geometry_count == 1
            and member.geometry_stable is True
        )

    reasons: list[str] = []
    if len(contradicted) > 1:
        chain_class = CHAIN_TWO_OR_MORE_CONTRADICTED
        reasons.append("multiple_contradicted_members")
    elif len(contradicted) == 1 and uncorroborated:
        chain_class = CHAIN_ONE_CONTRADICTED_OTHER_UNCORROBORATED
        reasons.append("other_member_not_corroborated")
    elif len(contradicted) == 1:
        if not overall_corroborated:
            reasons.append("overall_not_corroborated")
        if not geometry_sum_ok:
            reasons.append("overall_geometry_does_not_match_member_sum")
        if not overall_agrees:
            reasons.append("overall_value_does_not_match_geometric_sum")
        if not restored_ok:
            reasons.append("geometric_member_length_does_not_restore_the_sum")
        if not reasons:
            chain_class = CHAIN_SIGNATURE
        else:
            chain_class = CHAIN_ONE_CONTRADICTED_OVERALL_MISMATCH
    elif not uncorroborated and overall_corroborated:
        chain_class = CHAIN_ALL_MEMBERS_AGREE
    else:
        chain_class = CHAIN_NO_CONTRADICTION_OTHER_UNCORROBORATED
        if uncorroborated:
            reasons.append("member_not_corroborated")
        if not overall_corroborated:
            reasons.append("overall_not_corroborated")

    return ReconstructedChain(
        page_uid=str(candidate.group_key[0]),
        view_key=str(candidate.group_key[1]),
        orientation=str(candidate.group_key[2]),
        scale_denominator=scale,
        chain_line=float(candidate.chain_line),
        start=float(candidate.start),
        end=float(candidate.end),
        segments=segments,
        overall=overall,
        chain_class=chain_class,
        reasons=tuple(reasons),
        contradicted_member=contradicted[0] if len(contradicted) == 1 else None,
        overall_corroborated=bool(overall_corroborated),
        geometry_sum_ok=bool(geometry_sum_ok),
        overall_agrees=bool(overall_agrees),
        restored_sum_ok=bool(restored_ok),
        gate_passed=bool(gate_passed),
        member_anchor_sources=tuple(
            evidence_by_key[segment.annotation_key].anchor_source
            for segment in segments
            if segment.annotation_key in evidence_by_key
        ),
    )


def reconstruct_chain_member_chains(
    conn: Any, run_id: str
) -> tuple[list[ReconstructedChain], Mapping[str, MemberEvidence], Counter]:
    """Reconstruct and classify every chain from the persisted run (read-only)."""

    readings, evidence_by_key, _excluded = _load_readings(conn, run_id)
    candidates, refused = _build_candidates(readings)
    chains = [_classify(candidate, evidence_by_key) for candidate in candidates]
    chains.sort(
        key=lambda chain: (
            chain.page_uid,
            chain.view_key,
            chain.orientation,
            chain.scale_denominator,
            round(chain.start, 2),
            round(chain.end, 2),
            chain.overall.annotation_key,
        )
    )
    return chains, evidence_by_key, refused


def shadow_chain_member_contradictions(
    conn: Any, run_id: str
) -> ChainMemberShadowResult:
    """The frozen EV-3A shadow over one persisted run.

    Read-only. The caller must pass an open SQLite connection; this function
    issues no INSERT/UPDATE/DELETE and closes nothing.
    """

    readings, evidence_by_key, excluded = _load_readings(conn, run_id)
    candidates, refused = _build_candidates(readings)
    chains = [_classify(candidate, evidence_by_key) for candidate in candidates]
    chains.sort(
        key=lambda chain: (
            chain.page_uid,
            chain.view_key,
            chain.orientation,
            chain.scale_denominator,
            round(chain.start, 2),
            round(chain.end, 2),
            chain.overall.annotation_key,
        )
    )

    member_keys = {
        segment.annotation_key for chain in chains for segment in chain.segments
    }
    contradicted = [
        evidence
        for evidence in evidence_by_key.values()
        if evidence.corroboration == CONTRADICTED
    ]
    gate_passing = [
        evidence
        for evidence in contradicted
        if evidence.plausible_geometry_count == 1
        and evidence.geometry_stable is True
    ]
    with_ends = [
        evidence for evidence in gate_passing if evidence.anchor_source == ANCHOR_ENDS
    ]

    records: list[ChainMemberRecord] = []
    raw_signature = 0
    gated_out = 0
    for chain in chains:
        if not chain.signature:
            continue
        raw_signature += 1
        if not chain.gate_passed or chain.contradicted_member is None:
            gated_out += 1
            continue
        index = chain.contradicted_member
        member = chain.segments[index]
        member_evidence = evidence_by_key.get(member.annotation_key)
        mm_per_pt = 25.4 / 72.0 * chain.scale_denominator
        records.append(
            ChainMemberRecord(
                page_uid=chain.page_uid,
                view_key=chain.view_key,
                orientation=chain.orientation,
                scale_denominator=chain.scale_denominator,
                member_annotation_key=member.annotation_key,
                overall_annotation_key=chain.overall.annotation_key,
                member_printed_mm=float(member.printed_value),
                member_geometric_mm=float((member.span_pt or 0.0) * mm_per_pt),
                overall_printed_mm=float(chain.overall.printed_value),
                geometric_sum_mm=float(
                    sum((segment.span_pt or 0.0) * mm_per_pt for segment in chain.segments)
                ),
                plausible_geometry_count=(
                    member_evidence.plausible_geometry_count
                    if member_evidence is not None
                    else None
                ),
                geometry_stable=(
                    member_evidence.geometry_stable
                    if member_evidence is not None
                    else None
                ),
                member_anchor_source=(
                    member_evidence.anchor_source
                    if member_evidence is not None
                    else ANCHOR_SELECTED
                ),
                segment_anchor_sources=chain.member_anchor_sources,
                member_printed_text=str(member.printed_text),
                overall_printed_text=str(chain.overall.printed_text),
                sibling_printed_texts=tuple(
                    str(segment.printed_text)
                    for other, segment in enumerate(chain.segments)
                    if other != index
                ),
                member_text_bbox=member.text_bbox,
                overall_text_bbox=chain.overall.text_bbox,
                sibling_text_bboxes=tuple(
                    segment.text_bbox
                    for other, segment in enumerate(chain.segments)
                    if other != index
                ),
                member_boundary_low=float(member.boundary_low),
                member_boundary_high=float(member.boundary_high),
                member_dimension_line=float(member.dimension_line),
                overall_boundary_low=float(chain.overall.boundary_low),
                overall_boundary_high=float(chain.overall.boundary_high),
                overall_dimension_line=float(chain.overall.dimension_line),
                chain_start=float(chain.start),
                chain_end=float(chain.end),
                member_extension_line_boxes=(
                    member_evidence.extension_line_boxes
                    if member_evidence is not None
                    else ()
                ),
            )
        )

    counts = {
        "readings_included": len(readings),
        "chains_examined": len(chains),
        "signature": len(records),
        "signature_without_gate": raw_signature,
        "gated_out": gated_out,
        "contradicted_readings": len(contradicted),
        "gate_passing_contradicted": len(gate_passing),
        "members_skipped_by_gate": max(0, len(contradicted) - len(gate_passing)),
        "members_without_usable_ends": sum(
            1
            for evidence in evidence_by_key.values()
            if evidence.anchor_source != ANCHOR_ENDS
        ),
        "members_lost_millimetre_qualification": int(
            excluded.get("unit_not_millimetre", 0)
        ),
        "chains_overall_not_corroborated": sum(
            1 for chain in chains if not chain.overall_corroborated
        ),
        "with_usable_ends": len(with_ends),
        "in_reconstructed_chain": sum(
            1 for evidence in gate_passing if evidence.annotation_key in member_keys
        ),
        "in_reconstructed_chain_with_usable_ends": sum(
            1 for evidence in with_ends if evidence.annotation_key in member_keys
        ),
        "all_members_agree_chains": sum(
            1 for chain in chains if chain.chain_class == CHAIN_ALL_MEMBERS_AGREE
        ),
    }
    return ChainMemberShadowResult(
        version=DIMENSION_CHAIN_MEMBER_VERSION,
        records=tuple(records),
        chains=tuple(chains),
        counts=counts,
        refused=dict(sorted(refused.items())),
        excluded_readings=dict(sorted(excluded.items())),
    )


# ---------------------------------------------------------------------------
# Adaptive-plan selection
# ---------------------------------------------------------------------------


def candidate_pages(db: Any, run_id: str) -> tuple[str, ...]:
    """Pages that carry a reconstructed chain (advisory plan selection).

    The plan is never evidence by itself; R-J7 re-reads and re-qualifies every
    chain. This predicate exists so the ordinary plan can select the check on
    exactly the pages whose evidence shape can contain the signature.
    """

    try:
        table = db.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
            ("dimension_annotations",),
        ).fetchone()
    except Exception:
        return ()
    if table is None:
        return ()
    try:
        chains, _evidence, _refused = reconstruct_chain_member_chains(
            db.conn, run_id
        )
    except Exception:
        return ()
    return tuple(sorted({chain.page_uid for chain in chains}))


# ---------------------------------------------------------------------------
# EV-3C: rule R-J7 through the ordinary rule/finding lifecycle
# ---------------------------------------------------------------------------


class ChainMemberContradiction(Rule):
    """R-J7 — one chain member's printed value contradicts its own geometry.

    The chain, its view, orientation and scale are established without using any
    printed value; the check compares one contradicted member's printed value
    with the value-free extension-line extent, while every other member and the
    overall agree with the drawn geometry. The output is an advisory inquiry; it
    never states which value is correct and never claims a design defect.
    """

    rule_id = CHAIN_MEMBER_RULE_ID
    rule_version = DIMENSION_CHAIN_MEMBER_VERSION
    category = CHAIN_MEMBER_CATEGORY
    title_is = "Hlutmál í víddarkeðju stemmir ekki við teiknaða lengd sína"
    description_is = (
        "Ber saman hvert hlutmál í samfelldri, rúmfræðilega skilgreindri "
        "víddarkeðju við teiknaða lengd þess úr endamörkum víddarlínunnar. "
        "Keðjan, sýnin, stefnan og mælikvarðinn eru skilgreind án þess að nota "
        "prentuðu gildin. Ef nákvæmlega eitt hlutmál víkur frá eigin rúmfræði á "
        "meðan önnur hlutmál og heildarmálið stemma er búin til vélræn ábending "
        "fyrir yfirferðarmann; ekki er fullyrt hvor talan er rétt og ekki er um "
        "staðfesta hönnunarvillu að ræða."
    )
    default_severity = SEV_INQUIRY
    requires = ("dimension_annotations",)

    def evaluate(self, ctx: RuleContext) -> RuleResult:
        result = RuleResult(self.rule_id, self.rule_version)
        selected_pages: set[str] | None = None
        plan = getattr(ctx, "adaptive_plan", None)
        if isinstance(plan, Mapping):
            selected_pages = set()
            for page in plan.get("pages") or ():
                if not isinstance(page, Mapping):
                    continue
                checks = (
                    page.get("checks") if isinstance(page.get("checks"), Mapping) else {}
                )
                if checks.get(CHAIN_MEMBER_RULE_ID) == "selected":
                    page_uid = page.get("page_uid")
                    if page_uid:
                        selected_pages.add(str(page_uid))
        try:
            shadow = shadow_chain_member_contradictions(ctx.db.conn, ctx.run_id)
        except Exception as exc:  # fail closed; never a fabricated difference
            result.add_eval(
                "run",
                ctx.run_id,
                EVAL_NOT_APPLICABLE,
                examined=0,
                applicable=0,
                reason=(
                    "chain-member evidence could not be read: "
                    f"{type(exc).__name__}"
                ),
            )
            return result

        if selected_pages is not None:
            expected = {chain.page_uid for chain in shadow.chains}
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

        chains_by_page: dict[str, list[ReconstructedChain]] = defaultdict(list)
        for chain in shadow.chains:
            chains_by_page[chain.page_uid].append(chain)
        records_by_page: dict[str, list[ChainMemberRecord]] = defaultdict(list)
        for record in shadow.records:
            records_by_page[record.page_uid].append(record)

        # A signature on a page the plan did not select is impossible after the
        # re-add above; the full shadow set is therefore the honest scope.
        for page_uid in sorted(ctx.page_index_by_page):
            chains = chains_by_page.get(page_uid, [])
            records = records_by_page.get(page_uid, [])
            if not chains:
                result.add_eval(
                    "drawing",
                    page_uid,
                    EVAL_NOT_APPLICABLE,
                    examined=0,
                    applicable=0,
                    reason=(
                        "no reconstructed consecutive dimension chain with a "
                        "parallel overall dimension was qualified on this page"
                    ),
                )
                continue
            raw_signature = sum(1 for chain in chains if chain.signature)
            gated_out = sum(
                1 for chain in chains if chain.signature and not chain.gate_passed
            )
            contradicted_members = sum(
                1 for chain in chains if chain.contradicted_member is not None
            )
            details = {
                "qualified_chains": len(chains),
                "signature_chains": raw_signature,
                "advisory_inquiries": len(records),
                "gated_out": gated_out,
                "contradicted_members": contradicted_members,
                "overall_not_corroborated_chains": sum(
                    1 for chain in chains if not chain.overall_corroborated
                ),
                "chain_member_version": shadow.version,
            }
            result.add_eval(
                "drawing",
                page_uid,
                EVAL_CANDIDATE if records else EVAL_CLEAN,
                examined=sum(len(chain.segments) for chain in chains),
                applicable=1,
                reason=(
                    f"{len(chains)} reconstructed chain(s); {raw_signature} "
                    f"signature(s), {len(records)} gated advisory inquiry(ies), "
                    f"{gated_out} gated out"
                ),
                details=details,
            )

        for record in shadow.records:
            result.candidates.append(self._candidate(ctx, record))

        counts = dict(shadow.counts)
        result.add_eval(
            "run",
            ctx.run_id,
            EVAL_CANDIDATE
            if shadow.records
            else (EVAL_CLEAN if shadow.chains else EVAL_NOT_APPLICABLE),
            examined=int(counts.get("readings_included") or 0),
            applicable=int(shadow.counts.get("chains_examined") or 0),
            reason=(
                f"{counts.get('chains_examined', 0)} reconstructed chain(s) "
                f"were checked; {counts.get('signature', 0)} gated inquiry(ies), "
                f"{counts.get('gated_out', 0)} gated out, "
                f"{counts.get('members_skipped_by_gate', 0)} contradicted "
                "member(s) skipped by the selection gate"
            ),
            details={
                **{key: int(value) for key, value in counts.items()},
                "refused_candidates": dict(shadow.refused),
                "excluded_readings": dict(shadow.excluded_readings),
                "authority": CHAIN_MEMBER_AUTHORITY,
                "chain_member_version": shadow.version,
                "scope": (
                    "geometry-qualified consecutive dimension chain; one "
                    "contradicted member; advisory only"
                ),
            },
        )
        return result

    def _candidate(self, ctx: RuleContext, record: ChainMemberRecord) -> Any:
        page_uid = record.page_uid
        rel_path = ctx.rel_path(page_uid)
        drawing_identifier = ctx.drawing_id(page_uid)
        label = drawing_identifier or rel_path or page_uid
        evidence: list[EvidenceRef] = [
            EvidenceRef(
                side="source",
                role="chain_member_text",
                anchor_text=record.member_printed_text,
                page_uid=page_uid,
                rel_path=rel_path,
                target_identifier=record.member_printed_text,
                x0=record.member_text_bbox[0] if record.member_text_bbox else None,
                y0=record.member_text_bbox[1] if record.member_text_bbox else None,
                x1=record.member_text_bbox[2] if record.member_text_bbox else None,
                y1=record.member_text_bbox[3] if record.member_text_bbox else None,
                note=(
                    "contradicted chain member: printed "
                    f"{record.member_printed_text or f'{record.member_printed_mm:g}'} "
                    f"vs drawn {format_mm(record.member_geometric_mm)} mm"
                ),
                ordinal=0,
            ),
            EvidenceRef(
                side="source",
                role="chain_overall_text",
                anchor_text=record.overall_printed_text,
                page_uid=page_uid,
                rel_path=rel_path,
                target_identifier=record.overall_printed_text,
                x0=record.overall_text_bbox[0] if record.overall_text_bbox else None,
                y0=record.overall_text_bbox[1] if record.overall_text_bbox else None,
                x1=record.overall_text_bbox[2] if record.overall_text_bbox else None,
                y1=record.overall_text_bbox[3] if record.overall_text_bbox else None,
                note=(
                    "parallel overall dimension: printed "
                    f"{record.overall_printed_text or f'{record.overall_printed_mm:g}'} "
                    f"vs geometric sum {format_mm(record.geometric_sum_mm)} mm"
                ),
                ordinal=1,
            ),
        ]
        for ordinal, (text, bbox) in enumerate(
            zip(record.sibling_printed_texts, record.sibling_text_bboxes), start=2
        ):
            evidence.append(
                EvidenceRef(
                    side="source",
                    role="chain_member_sibling",
                    anchor_text=text,
                    page_uid=page_uid,
                    rel_path=rel_path,
                    target_identifier=text,
                    x0=bbox[0] if bbox else None,
                    y0=bbox[1] if bbox else None,
                    x1=bbox[2] if bbox else None,
                    y1=bbox[3] if bbox else None,
                    note="other chain member, agrees with its drawn geometry",
                    ordinal=ordinal,
                )
            )

        member_printed = record.member_printed_text or f"{record.member_printed_mm:g}"
        overall_printed = record.overall_printed_text or f"{record.overall_printed_mm:g}"
        anchor_phrase = (
            "endamörk víddarlínunnar"
            if record.member_anchor_source == ANCHOR_ENDS
            else "valin mörk (endamörk ekki tiltæk)"
        )
        summary = (
            f"Á teikningunni {label} stemmir hlutmálið {member_printed} mm ekki "
            f"við teiknaða lengd sína ({format_mm(record.member_geometric_mm)} mm), en "
            "önnur hlutmál keðjunnar og heildarmálið "
            f"{overall_printed} mm stemma við teiknaða rúmfræði. Vinsamlegast "
            "staðfestið hvort hlutmálið eða teiknuð lengd er rétt."
        )
        detail = (
            f"Blað {rel_path or page_uid} (auðkenni "
            f"{drawing_identifier or 'óþekkt'}) ber samfellda víddarkeðju í sömu "
            f"sýn, sömu stefnu ({record.orientation}) og sama skráða mælikvarða "
            f"(1:{record.scale_denominator}). Keðjan er skilgreind af "
            "raunverulegum víddarlínum og endamörkum; hlutmálið sem víkur er "
            f"prentað {member_printed} mm en teiknuð lengd þess er "
            f"{format_mm(record.member_geometric_mm)} mm. Önnur hlutmál og heildarmálið "
            f"({overall_printed} mm) stemma við teiknaða rúmfræði; samtala "
            f"teiknaðra hlutmála er {format_mm(record.geometric_sum_mm)} mm. Rúmfræði "
            f"hlutmálsins er tekin úr {anchor_phrase}, og skilyrðin um eitt "
            "líklegt rúmfræðilegt val og stöðuga rúmfræði eru uppfyllt. Þetta er "
            "vélræn ábending um innra ósamræmi í víddarmerkingum; ekki er "
            "fullyrt hvor talan er rétt og ekki er tekið afstöðu til þess hvort "
            "hlutmálið eða heildarmálið á að breytast."
        )
        return make_candidate(
            self,
            confidence=CONF_STRONG,
            severity=SEV_INQUIRY,
            title_is=self.title_is,
            summary_is=summary,
            detail_is=detail,
            reviewer_action_is=(
                "Berðu saman hlutmálið og teiknaða lengd þess á blaðinu og "
                "staðfestu hvort hlutmálið, teiknuð lengd eða merking er rétt."
            ),
            uncertainty_is=(
                "Rúmfræðin kemur úr endamörkum víddarlínunnar, ekki úr prentuðu "
                "gildi; ef endamörk vantar er valin mörk notuð og þá getur "
                "lengdin verið ónákvæm. Ábendingin segir ekki til um hvor talan "
                "er rétt og er ekki staðfest hönnunarvilla."
            ),
            source_identifier=drawing_identifier,
            target_identifiers=[member_printed, overall_printed],
            comparison={
                "basis": (
                    "same_page_same_view_same_orientation_same_scale_"
                    "consecutive_termination_bounded_chain_one_contradicted_member"
                ),
                "authority": CHAIN_MEMBER_AUTHORITY,
                "chain_member_version": DIMENSION_CHAIN_MEMBER_VERSION,
                "page_uid": page_uid,
                "view_key": record.view_key,
                "orientation": record.orientation,
                "declared_scale_denominator": record.scale_denominator,
                "chain_extent_pt": (
                    [round(record.chain_start, 3), round(record.chain_end, 3)]
                    if record.chain_start is not None
                    and record.chain_end is not None
                    else None
                ),
                "member": {
                    "annotation_key": record.member_annotation_key,
                    "printed_text": record.member_printed_text,
                    "printed_mm": round(record.member_printed_mm, 3),
                    "geometric_mm": round(record.member_geometric_mm, 3),
                    "boundaries": [
                        round(record.member_boundary_low, 3),
                        round(record.member_boundary_high, 3),
                    ]
                    if record.member_boundary_low is not None
                    and record.member_boundary_high is not None
                    else None,
                    "dimension_line": (
                        round(record.member_dimension_line, 3)
                        if record.member_dimension_line is not None
                        else None
                    ),
                    "text_bbox": (
                        [round(value, 3) for value in record.member_text_bbox]
                        if record.member_text_bbox
                        else None
                    ),
                    "extension_line_boxes": [
                        [round(value, 3) for value in box]
                        for box in record.member_extension_line_boxes
                    ],
                    "anchor_source": record.member_anchor_source,
                    "plausible_geometry_count": record.plausible_geometry_count,
                    "geometry_stable": record.geometry_stable,
                },
                "overall": {
                    "annotation_key": record.overall_annotation_key,
                    "printed_text": record.overall_printed_text,
                    "printed_mm": round(record.overall_printed_mm, 3),
                    "boundaries": [
                        round(record.overall_boundary_low, 3),
                        round(record.overall_boundary_high, 3),
                    ]
                    if record.overall_boundary_low is not None
                    and record.overall_boundary_high is not None
                    else None,
                    "dimension_line": (
                        round(record.overall_dimension_line, 3)
                        if record.overall_dimension_line is not None
                        else None
                    ),
                    "text_bbox": (
                        [round(value, 3) for value in record.overall_text_bbox]
                        if record.overall_text_bbox
                        else None
                    ),
                },
                "segment_count": len(record.sibling_printed_texts) + 1,
                "member_printed_mm": round(record.member_printed_mm, 3),
                "member_geometric_mm": round(record.member_geometric_mm, 3),
                "overall_printed_mm": round(record.overall_printed_mm, 3),
                "geometric_sum_mm": round(record.geometric_sum_mm, 3),
                "printed_value_used_for_chain_identity": False,
                "geometry_established_independently_of_values": True,
                "physical_instance_identity": False,
                "confirmed_defect": False,
                "states_which_value_is_correct": False,
            },
            fingerprint_seed=(
                "chain_member_contradiction",
                page_uid,
                record.view_key,
                record.orientation,
                record.scale_denominator,
                round(record.member_boundary_low or 0.0, 2),
                round(record.member_boundary_high or 0.0, 2),
                round(record.member_printed_mm, 3),
                round(record.member_geometric_mm, 2),
                round(record.overall_printed_mm, 3),
                round(record.chain_start or 0.0, 2),
                round(record.chain_end or 0.0, 2),
            ),
            group_key=stable_hash(
                "group",
                self.rule_id,
                page_uid,
                record.orientation,
            ),
            drawings=[ctx.drawing_ref("source", page_uid, 0)],
            evidence=evidence,
        )


def summarise_for_coverage(db: Any, run_id: str) -> dict[str, Any]:
    """Project the persisted R-J7 evaluations for the review contract.

    This reads the latest detection pass that evaluated R-J7; it never re-runs
    the check and never writes a row. A run without an R-J7 evaluation is
    explicitly ``unavailable`` rather than being presented as a clean result.
    """

    def _table(name: str) -> bool:
        try:
            row = db.conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
                (name,),
            ).fetchone()
        except Exception:
            return False
        return row is not None

    if not _table("detection_runs") or not _table("rule_evaluations"):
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
        (run_id, CHAIN_MEMBER_RULE_ID),
    ).fetchone()
    if detection is None:
        return {}
    rows = db.conn.execute(
        """
        SELECT scope_kind, scope_key, outcome, records_examined,
               records_applicable, details_json
        FROM rule_evaluations
        WHERE detection_id = ? AND rule_id = ?
        """,
        (str(detection["detection_id"]), CHAIN_MEMBER_RULE_ID),
    ).fetchall()
    if not rows:
        return {}
    pages_evaluated = 0
    pages_applicable = 0
    qualified_chains = 0
    signature_chains = 0
    advisory_inquiries = 0
    gated_out = 0
    contradicted_members = 0
    overall_not_corroborated = 0
    run_counts: dict[str, int] = {}
    refused: Counter = Counter()
    excluded: Counter = Counter()
    for row in rows:
        details = _json_object(row["details_json"])
        if str(row["scope_kind"]) == "drawing":
            pages_evaluated += 1
            if int(row["records_applicable"] or 0):
                pages_applicable += 1
            qualified_chains += int(details.get("qualified_chains") or 0)
            signature_chains += int(details.get("signature_chains") or 0)
            advisory_inquiries += int(details.get("advisory_inquiries") or 0)
            gated_out += int(details.get("gated_out") or 0)
            contradicted_members += int(details.get("contradicted_members") or 0)
            overall_not_corroborated += int(
                details.get("overall_not_corroborated_chains") or 0
            )
            continue
        for key in (
            "readings_included",
            "contradicted_readings",
            "gate_passing_contradicted",
            "members_skipped_by_gate",
            "members_without_usable_ends",
            "members_lost_millimetre_qualification",
            "chains_overall_not_corroborated",
        ):
            if key in details:
                run_counts[key] = int(details.get(key) or 0)
        for reason, count in (details.get("refused_candidates") or {}).items():
            refused[str(reason)] += int(count or 0)
        for reason, count in (details.get("excluded_readings") or {}).items():
            excluded[str(reason)] += int(count or 0)
    status = "completed" if qualified_chains else "not_applicable"
    return {
        "version": DIMENSION_CHAIN_MEMBER_VERSION,
        "authority": CHAIN_MEMBER_AUTHORITY,
        "status": status,
        "pages_evaluated": pages_evaluated,
        "pages_applicable": pages_applicable,
        "qualified_chains": qualified_chains,
        "signature_chains": signature_chains,
        "advisory_inquiries": advisory_inquiries,
        "gated_out": gated_out,
        "contradicted_members": contradicted_members,
        "overall_not_corroborated_chains": overall_not_corroborated,
        "readings_included": int(run_counts.get("readings_included") or 0),
        "contradicted_readings": int(run_counts.get("contradicted_readings") or 0),
        "gate_passing_contradicted": int(
            run_counts.get("gate_passing_contradicted") or 0
        ),
        "members_skipped_by_gate": int(
            run_counts.get("members_skipped_by_gate") or 0
        ),
        "members_without_usable_ends": int(
            run_counts.get("members_without_usable_ends") or 0
        ),
        "members_lost_millimetre_qualification": int(
            run_counts.get("members_lost_millimetre_qualification") or 0
        ),
        "chains_overall_not_corroborated": int(
            run_counts.get("chains_overall_not_corroborated")
            or overall_not_corroborated
        ),
        "refused_candidates": dict(sorted(refused.items())),
        "excluded_readings": dict(sorted(excluded.items())),
        "explanation_is": (
            "Hvert hlutmál í samfelldri víddarkeðju er borið saman við teiknaða "
            "lengd sína úr endamörkum víddarlínunnar; keðjan, sýnin, stefnan og "
            "mælikvarðinn eru skilgreind án þess að nota prentuðu gildin. Ef "
            "nákvæmlega eitt hlutmál víkur og önnur hlutmál og heildarmálið "
            "stemma er það vélræn ábending fyrir yfirferðarmann, ekki staðfest "
            "hönnunarvilla og ekki fullyrðing um hvort gildið er rétt. Fjöldi "
            "hlutmála sem ekki var hægt að meta er skráður hér til þekju; núll "
            "ábendingar með ómetnum hlutmálum þýða ekki hreina niðurstöðu."
        ),
    }


__all__ = [
    "ANCHOR_ENDS",
    "ANCHOR_SELECTED",
    "CHAIN_ALL_MEMBERS_AGREE",
    "CHAIN_CLASSES",
    "CHAIN_MEMBER_AUTHORITY",
    "CHAIN_MEMBER_CATEGORY",
    "CHAIN_MEMBER_RULE_ID",
    "CHAIN_NO_CONTRADICTION_OTHER_UNCORROBORATED",
    "CHAIN_ONE_CONTRADICTED_OTHER_UNCORROBORATED",
    "CHAIN_ONE_CONTRADICTED_OVERALL_MISMATCH",
    "CHAIN_SIGNATURE",
    "CHAIN_TWO_OR_MORE_CONTRADICTED",
    "ChainMemberContradiction",
    "ChainMemberRecord",
    "ChainMemberShadowResult",
    "DIMENSION_CHAIN_MEMBER_VERSION",
    "MemberEvidence",
    "ReconstructedChain",
    "candidate_pages",
    "ends_extent",
    "format_mm",
    "frame_orientation",
    "reconstruct_chain_member_chains",
    "shadow_chain_member_contradictions",
    "summarise_for_coverage",
]
