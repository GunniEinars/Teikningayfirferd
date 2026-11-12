"""CONSTRUCTION REVIEW-7 — consecutive dimension-chain arithmetic integrity.

This is a general, geometry-grounded engineering check. It is **not** a grid
check, a projected-property check, a documentary-reference rule or a cross-drawing
subject comparison. It reuses the dimension evidence the engine already persists
(printed value, real dimension line, two real terminations, view-local explicit
scale, millimetre unit) and asks one narrow question:

    A run of consecutive dimension segments and a parallel overall dimension
    bound the same extent. Does the sum of the printed segment values equal the
    printed overall value?

The chain relationship is established **without using any printed value**:

* the segments share one page, one grounded view, one displayed orientation, one
  explicit scale and one dimension-line coordinate;
* every consecutive pair shares a termination coordinate (no gap, no overlap);
* the overall dimension lies on a different, parallel dimension line and its two
  endpoints coincide with the chain's first and last boundary.

Only after that structure is qualified are the printed values summed and compared
with the printed overall value. A different overall value can therefore never be
discarded by the equality test it is meant to expose.

Outcomes:

* ``consistent_exact`` — the sum equals the overall value (a completed check);
* ``consistent_within_rounding`` — the difference is inside the documented
  integer-millimetre rounding allowance (a completed check, no finding);
* ``arithmetic_disagreement`` — the difference exceeds the allowance. One advisory
  inquiry is produced. It is not a confirmed design defect and never asserts
  which printed value is correct.

The check deliberately refuses (never guesses) when:

* a dimension is not a supported native linear dimension;
* the printed unit is not established as millimetres;
* the view has no explicit local scale or its membership is unresolved;
* a line carries two different printed values over the same extent;
* segments overlap or have a gap;
* no parallel overall dimension covers the chain exactly;
* more than one overall value, or more than one distinct chain partition, shares
  the same extent;
* a printed value has an invalid geometry/scale qualification.

This module only reads persisted evidence. It never parses a PDF, calls a model,
writes an index row or creates a second comparison pipeline.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Sequence

from .constants import (
    CAT_DIMENSION_CHAIN,
    CONF_STRONG,
    EVAL_CANDIDATE,
    EVAL_CLEAN,
    EVAL_NOT_APPLICABLE,
    SEV_INQUIRY,
)
from .findings import EvidenceRef, Rule, RuleContext, RuleResult, join_is, make_candidate
from .index_store import stable_hash

DIMENSION_CHAIN_VERSION = "1.1.0"
DIMENSION_CHAIN_RULE_ID = "R-J1"
DIMENSION_CHAIN_CATEGORY = CAT_DIMENSION_CHAIN

#: CONSTRUCTION REVIEW-28: the two reading authorities are kept distinct. A
#: chain never mixes native PDF-vector readings with raster-qualified OCR
#: readings; each is qualified and reported on its own.
AUTHORITY_NATIVE = "native"
AUTHORITY_RASTER = "raster_qualified"

#: Two annotations are on the same dimension line only when their cross-axis
#: coordinates coincide within this drafting tolerance (PDF points).
LINE_TOLERANCE_PT = 0.5
#: Consecutive segments must share a termination exactly. Recorded native
#: termination boundaries are normally identical to the stored precision; this
#: tolerance only absorbs sub-point storage rounding.
CONTIGUITY_TOLERANCE_PT = 0.15
#: The overall dimension's endpoints must coincide with the chain union. This is
#: deliberately tighter than the general boundary tolerance: a real 0.85 pt
#: mismatch at 1:10 is a 3 mm geometric gap, not a rounding difference, and must
#: be refused rather than reported as an arithmetic disagreement.
OVERALL_ENDPOINT_TOLERANCE_PT = 0.25
MIN_CHAIN_SEGMENTS = 2

#: Only a dimension whose printed value is established as an exact millimetre
#: length can enter this arithmetic check. CR16 normalises explicit imperial
#: feet-and-inches notation to an exact millimetre value; the arithmetic is
#: therefore unit-agnostic once normalised. The inferred construction convention
#: is explicit, and an imperial value keeps its raw printed text as provenance.
_MM_UNIT_STATUSES = frozenset(
    {
        "inferred_construction_mm_convention",
        "explicit_drawing_declaration",
        "explicit_note_notation",
        "explicit_imperial_value_notation",
    }
)
_UNRESOLVED_VIEW_ASSIGNMENTS = frozenset({"unknown", "ambiguous"})

OUTCOME_CONSISTENT_EXACT = "consistent_exact"
OUTCOME_CONSISTENT_ROUNDING = "consistent_within_rounding"
OUTCOME_DISAGREEMENT = "arithmetic_disagreement"

REFUSAL_SAME_EXTENT_CONFLICT = "same_extent_conflicting_values"
REFUSAL_OVERLAP = "overlapping_or_zero_length_segment"
REFUSAL_NO_OVERALL = "no_parallel_overall_dimension"
REFUSAL_AMBIGUOUS_OVERALL = "ambiguous_overall_value"
REFUSAL_COMPETING_CHAIN = "competing_chain_candidates"


@dataclass(frozen=True)
class ChainReading:
    """One supported printed dimension in a chain or an overall."""

    annotation_key: str
    page_uid: str
    view_key: str
    orientation: str
    scale_denominator: int
    printed_text: str
    printed_value: float
    boundary_low: float
    boundary_high: float
    dimension_line: float
    span_pt: float | None
    text_bbox: tuple[float, float, float, float] | None
    scale_agreement: bool
    evidence_authority: str = AUTHORITY_NATIVE
    raster_provenance: Mapping[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        payload = {
            "annotation_key": self.annotation_key,
            "printed_text": self.printed_text,
            "printed_value": round(float(self.printed_value), 6),
            "boundaries": [round(self.boundary_low, 3), round(self.boundary_high, 3)],
            "dimension_line": round(self.dimension_line, 3),
            "span_pt": round(self.span_pt, 3) if self.span_pt is not None else None,
            "scale_denominator": self.scale_denominator,
            "scale_agreement": bool(self.scale_agreement),
            "text_bbox": list(self.text_bbox) if self.text_bbox else None,
            "evidence_authority": self.evidence_authority,
        }
        if self.raster_provenance:
            payload["raster_provenance"] = dict(self.raster_provenance)
        return payload


@dataclass(frozen=True)
class DimensionChain:
    """One qualified consecutive chain and its parallel overall dimension."""

    page_uid: str
    view_key: str
    orientation: str
    scale_denominator: int
    chain_line: float
    chain_low: float
    chain_high: float
    segments: tuple[ChainReading, ...]
    overall: ChainReading
    total_value: float
    overall_value: float
    difference_mm: float
    rounding_allowance_mm: float
    outcome: str
    evidence_authority: str = AUTHORITY_NATIVE

    @property
    def disagreement(self) -> bool:
        return self.outcome == OUTCOME_DISAGREEMENT

    def to_dict(self) -> dict[str, Any]:
        return {
            "page_uid": self.page_uid,
            "view_key": self.view_key,
            "orientation": self.orientation,
            "scale_denominator": self.scale_denominator,
            "evidence_authority": self.evidence_authority,
            "chain_line": round(self.chain_line, 3),
            "chain_boundaries": [round(self.chain_low, 3), round(self.chain_high, 3)],
            "segments": [segment.to_dict() for segment in self.segments],
            "overall": self.overall.to_dict(),
            "segment_count": len(self.segments),
            "sum_mm": round(self.total_value, 6),
            "overall_mm": round(self.overall_value, 6),
            "difference_mm": round(self.difference_mm, 6),
            "rounding_allowance_mm": round(self.rounding_allowance_mm, 6),
            "outcome": self.outcome,
        }


@dataclass(frozen=True)
class DimensionChainResult:
    """The complete read-only result of the check for one run or page set."""

    version: str
    chains: tuple[DimensionChain, ...]
    pages_examined: int
    pages_applicable: int
    candidates_examined: int
    eligible_readings: int
    consistent_exact: int
    consistent_within_rounding: int
    disagreements: int
    raster_qualified_chains: int = 0
    raster_qualified_segments: int = 0
    refused: Mapping[str, int] = field(default_factory=dict)
    refused_by_page: Mapping[str, Mapping[str, int]] = field(default_factory=dict)
    excluded_readings: Mapping[str, int] = field(default_factory=dict)

    @property
    def qualified_chains(self) -> int:
        return len(self.chains)

    @property
    def arithmetic_disagreements(self) -> int:
        return self.disagreements

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "pages_examined": self.pages_examined,
            "pages_applicable": self.pages_applicable,
            "candidates_examined": self.candidates_examined,
            "eligible_readings": self.eligible_readings,
            "qualified_chains": len(self.chains),
            "consistent_exact": self.consistent_exact,
            "consistent_within_rounding": self.consistent_within_rounding,
            "arithmetic_disagreements": self.disagreements,
            "raster_qualified_chains": self.raster_qualified_chains,
            "raster_qualified_segments": self.raster_qualified_segments,
            "refused": dict(self.refused),
            "excluded_readings": dict(self.excluded_readings),
            "chains": [chain.to_dict() for chain in self.chains],
        }


def _table_exists(db: Any, name: str) -> bool:
    row = db.conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)
    ).fetchone()
    return row is not None


def _as_float(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return out if out == out and abs(out) != float("inf") else None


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


def _json_object(value: Any) -> Mapping[str, Any]:
    if isinstance(value, Mapping):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value or "{}")
        except (TypeError, ValueError):
            return {}
        return parsed if isinstance(parsed, Mapping) else {}
    return {}


def _line_cross_coordinate(line: Sequence[float], orientation: str) -> float:
    if orientation == "H":
        return (float(line[1]) + float(line[3])) / 2.0
    return (float(line[0]) + float(line[2])) / 2.0


def _raster_rows(db: Any, run_id: str) -> list[Any]:
    """Load OCR annotations that carry bounded raster-apparatus evidence.

    The substring pre-filter keeps this bounded to rows the OCR pass already
    annotated. A row is never admitted by the filter alone; the narrow
    qualification below re-checks every fact.
    """

    if not _table_exists(db, "dimension_annotations"):
        return []
    try:
        return list(
            db.conn.execute(
                """
                SELECT annotation_key, page_uid, view_key, orientation,
                       declared_scale_denominator, printed_text, printed_value,
                       status, text_bbox_json, view_scale_status,
                       view_assignment, unit_status, printed_unit, evidence_json
                FROM dimension_annotations
                WHERE run_id = ?
                  AND status IN ('observed', 'ambiguous')
                  AND evidence_json LIKE '%"raster_apparatus"%'
                ORDER BY page_uid, annotation_key
                """,
                (run_id,),
            ).fetchall()
        )
    except Exception:
        return []


def _raster_reading_from_row(row: Any, *, excluded: Counter | None = None):
    """Return a narrow raster-qualified reading, or ``None`` with a reason.

    The persisted annotation is read-only here. The CR27 advisory block is the
    upstream evidence; this function is the rule's own independent gate.
    """

    from .raster_dimensions import qualify_raster_reading

    evidence = _json_object(row["evidence_json"])
    block = evidence.get("raster_apparatus")
    annotation = {
        "evidence_origin": str(evidence.get("evidence_origin") or "native"),
        "status": str(row["status"] or ""),
        "orientation": str(row["orientation"] or ""),
        "view_scale_status": str(row["view_scale_status"] or ""),
        "view_assignment": str(row["view_assignment"] or ""),
        "view_key": str(row["view_key"] or ""),
        "declared_scale_denominator": row["declared_scale_denominator"],
        "unit_status": str(row["unit_status"] or ""),
        "printed_unit": str(row["printed_unit"] or ""),
        "printed_value": row["printed_value"],
        "printed_text": str(row["printed_text"] or ""),
        "text_bbox": _bbox(row["text_bbox_json"]),
    }
    qualification = qualify_raster_reading(annotation, block)
    if not qualification.get("qualified"):
        if excluded is not None:
            reason = (
                qualification.get("block_reason")
                or qualification.get("reason")
                or "unqualified"
            )
            excluded[f"raster_{reason}"] += 1
        return None
    boundaries = qualification["boundaries"]
    provenance = dict(qualification.get("raster_provenance") or {})
    provenance["text_bbox"] = list(annotation["text_bbox"])
    provenance["declared_scale_denominator"] = int(qualification["scale_denominator"])
    provenance["scale_error"] = float(qualification["scale_error"])
    return ChainReading(
        annotation_key=str(row["annotation_key"]),
        page_uid=str(row["page_uid"]),
        view_key=str(qualification["view_key"]),
        orientation=str(qualification["orientation"]),
        scale_denominator=int(qualification["scale_denominator"]),
        printed_text=str(qualification["printed_text"]),
        printed_value=float(qualification["printed_value"]),
        boundary_low=float(boundaries[0]),
        boundary_high=float(boundaries[1]),
        dimension_line=_line_cross_coordinate(
            qualification["line"], str(qualification["orientation"])
        ),
        span_pt=float(qualification["span_pt"]),
        text_bbox=tuple(annotation["text_bbox"]),  # type: ignore[arg-type]
        scale_agreement=True,
        evidence_authority=AUTHORITY_RASTER,
        raster_provenance=provenance,
    )


def _candidate_pages(db: Any, run_id: str) -> tuple[str, ...]:
    """Pages that carry at least two supported dimensions on one line.

    This is the shared cheap selection predicate for the adaptive planner and
    for the rule. It deliberately does **not** require the segment values to
    agree; the rule re-reads and re-qualifies the real geometry.
    """

    if not _table_exists(db, "dimension_annotations"):
        return ()
    try:
        rows = db.conn.execute(
            """
            SELECT page_uid, view_key, orientation, declared_scale_denominator,
                   dimension_line, boundary0, boundary1
            FROM dimension_annotations
            WHERE run_id = ?
              AND status = 'supported'
              AND annotation_kind = 'linear_dimension'
              AND boundary0 IS NOT NULL
              AND boundary1 IS NOT NULL
              AND dimension_line IS NOT NULL
              AND view_key IS NOT NULL
              AND declared_scale_denominator IS NOT NULL
              AND view_scale_status = 'explicit'
            """,
            (run_id,),
        ).fetchall()
    except Exception:
        # A legacy database without the view/scale columns cannot supply this
        # evidence. The check is then simply not selected; it never guesses.
        return ()
    counts: dict[tuple[Any, ...], int] = Counter()
    pages: dict[str, None] = {}
    for row in rows:
        page_uid = str(row["page_uid"])
        try:
            key = (
                page_uid,
                str(row["view_key"]),
                str(row["orientation"]),
                int(row["declared_scale_denominator"]),
                round(float(row["dimension_line"]), 1),
            )
        except (TypeError, ValueError):
            continue
        counts[key] += 1
        pages.setdefault(page_uid, None)
    # CONSTRUCTION REVIEW-28: a page whose only line evidence is a narrow
    # raster-qualified OCR chain must still be selected for the existing rule.
    for row in _raster_rows(db, run_id):
        reading = _raster_reading_from_row(row)
        if reading is None:
            continue
        key = (
            reading.page_uid,
            reading.view_key,
            reading.orientation,
            reading.scale_denominator,
            round(reading.dimension_line, 1),
        )
        counts[key] += 1
        pages.setdefault(reading.page_uid, None)
    selected = {key[0] for key, count in counts.items() if count >= MIN_CHAIN_SEGMENTS}
    return tuple(sorted(selected))


def candidate_pages(db: Any, run_id: str) -> tuple[str, ...]:
    """Public alias used by the adaptive planner."""

    return _candidate_pages(db, run_id)


def _eligible_reading(
    row: Any, *, excluded: Counter
) -> ChainReading | None:
    page_uid = str(row["page_uid"])
    if str(row["unit_status"] or "") not in _MM_UNIT_STATUSES:
        excluded["unit_not_millimetre"] += 1
        return None
    if str(row["printed_unit"] or "") not in ("", "mm"):
        excluded["unit_not_millimetre"] += 1
        return None
    if str(row["view_scale_status"] or "") != "explicit":
        excluded["view_scale_not_explicit"] += 1
        return None
    if str(row["view_assignment"] or "") in _UNRESOLVED_VIEW_ASSIGNMENTS:
        excluded["view_membership_unresolved"] += 1
        return None
    if not str(row["view_key"] or ""):
        excluded["view_key_missing"] += 1
        return None
    orientation = str(row["orientation"] or "")
    if orientation not in ("H", "V"):
        excluded["orientation_unsupported"] += 1
        return None
    if not int(row["scale_agreement"] or 0):
        excluded["scale_agreement_missing"] += 1
        return None
    evidence = _json_object(row["evidence_json"])
    origin = str(evidence.get("evidence_origin") or "native")
    if origin != "native":
        excluded[f"origin_{origin}"] += 1
        return None
    value = _as_float(row["printed_value"])
    if value is None or value <= 0:
        excluded["printed_value_invalid"] += 1
        return None
    boundary0 = _as_float(row["boundary0"])
    boundary1 = _as_float(row["boundary1"])
    dimension_line = _as_float(row["dimension_line"])
    if boundary0 is None or boundary1 is None or dimension_line is None:
        excluded["geometry_missing"] += 1
        return None
    try:
        scale = int(row["declared_scale_denominator"])
    except (TypeError, ValueError):
        excluded["scale_missing"] += 1
        return None
    if scale <= 0:
        excluded["scale_missing"] += 1
        return None
    low, high = sorted((boundary0, boundary1))
    if high - low <= 0:
        excluded["zero_length_segment"] += 1
        return None
    return ChainReading(
        annotation_key=str(row["annotation_key"]),
        page_uid=page_uid,
        view_key=str(row["view_key"]),
        orientation=orientation,
        scale_denominator=scale,
        printed_text=str(row["printed_text"] or ""),
        printed_value=value,
        boundary_low=low,
        boundary_high=high,
        dimension_line=dimension_line,
        span_pt=_as_float(row["span_pt"]),
        text_bbox=_bbox(row["text_bbox_json"]),
        scale_agreement=True,
    )


def _load_readings(
    db: Any, run_id: str, page_uids: Iterable[str] | None
) -> tuple[list[ChainReading], set[str], Counter]:
    excluded: Counter = Counter()
    if not _table_exists(db, "dimension_annotations"):
        return [], set(), excluded
    selected = set(str(p) for p in page_uids) if page_uids is not None else None
    try:
        rows = db.conn.execute(
            """
            SELECT annotation_key, page_uid, view_key, orientation,
                   declared_scale_denominator, printed_text, printed_value,
                   boundary0, boundary1, dimension_line, span_pt, text_bbox_json,
                   view_scale_status, view_assignment, unit_status, printed_unit,
                   scale_agreement, evidence_json
            FROM dimension_annotations
            WHERE run_id = ?
              AND status = 'supported'
              AND annotation_kind = 'linear_dimension'
            ORDER BY page_uid, annotation_key
            """,
            (run_id,),
        ).fetchall()
    except Exception:
        excluded["legacy_schema_missing_columns"] += 1
        return [], set(), excluded
    readings: list[ChainReading] = []
    pages: set[str] = set()
    for row in rows:
        page_uid = str(row["page_uid"])
        pages.add(page_uid)
        if selected is not None and page_uid not in selected:
            continue
        reading = _eligible_reading(row, excluded=excluded)
        if reading is not None:
            readings.append(reading)
    # CONSTRUCTION REVIEW-28: raster-qualified OCR readings are appended as a
    # separate authority. The native reading above is unchanged and no chain
    # ever mixes the two.
    for row in _raster_rows(db, run_id):
        page_uid = str(row["page_uid"])
        pages.add(page_uid)
        if selected is not None and page_uid not in selected:
            continue
        reading = _raster_reading_from_row(row, excluded=excluded)
        if reading is not None:
            readings.append(reading)
    return readings, pages, excluded


@dataclass
class _Run:
    start: float
    end: float
    segments: list[ChainReading]


@dataclass(frozen=True)
class _ChainCandidate:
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


def _cluster_by_line(readings: Sequence[ChainReading]) -> list[list[ChainReading]]:
    ordered = sorted(
        readings,
        key=lambda reading: (
            reading.dimension_line,
            reading.boundary_low,
            reading.boundary_high,
        ),
    )
    clusters: list[list[ChainReading]] = []
    for reading in ordered:
        if (
            clusters
            and abs(reading.dimension_line - clusters[-1][0].dimension_line)
            <= LINE_TOLERANCE_PT
        ):
            clusters[-1].append(reading)
        else:
            clusters.append([reading])
    return clusters


def _line_segments(
    cluster: Sequence[ChainReading],
) -> tuple[list[ChainReading] | None, str | None]:
    """Deduplicate identical extents and refuse conflicting duplicate values."""

    buckets: dict[tuple[float, float], list[ChainReading]] = defaultdict(list)
    for reading in cluster:
        buckets[(round(reading.boundary_low, 2), round(reading.boundary_high, 2))].append(
            reading
        )
    for bucket in buckets.values():
        if len({round(item.printed_value, 3) for item in bucket}) > 1:
            return None, REFUSAL_SAME_EXTENT_CONFLICT
    segments = [
        sorted(bucket, key=lambda item: item.annotation_key)[0]
        for bucket in buckets.values()
    ]
    return sorted(segments, key=lambda item: (item.boundary_low, item.boundary_high)), None


def _contiguous_runs(
    segments: Sequence[ChainReading],
) -> tuple[list[_Run] | None, str | None]:
    ordered = sorted(segments, key=lambda item: (item.boundary_low, item.boundary_high))
    runs: list[_Run] = []
    for segment in ordered:
        if runs and abs(segment.boundary_low - runs[-1].end) <= CONTIGUITY_TOLERANCE_PT:
            if segment.boundary_high <= runs[-1].end + CONTIGUITY_TOLERANCE_PT:
                return None, REFUSAL_OVERLAP
            runs[-1].segments.append(segment)
            runs[-1].end = segment.boundary_high
        else:
            runs.append(_Run(segment.boundary_low, segment.boundary_high, [segment]))
    return runs, None


def _overall_candidates(
    run: _Run, readings: Sequence[ChainReading], chain_line: float
) -> list[ChainReading]:
    return [
        reading
        for reading in readings
        if abs(reading.dimension_line - chain_line) > LINE_TOLERANCE_PT
        and abs(reading.boundary_low - run.start) <= OVERALL_ENDPOINT_TOLERANCE_PT
        and abs(reading.boundary_high - run.end) <= OVERALL_ENDPOINT_TOLERANCE_PT
    ]


def _printed_precision_mm(values: Sequence[str]) -> float:
    """Infer the printed precision from the text form.

    Construction dimensions are normally integer millimetres; a decimal text is
    honoured explicitly rather than silently rounded into the same bucket.
    """

    decimals = 0
    for text in values:
        text = str(text or "").strip()
        if "." in text:
            fraction = text.split(".", 1)[1].rstrip("0")
            decimals = max(decimals, len(fraction) or 1)
    return 10.0 ** (-decimals) if decimals else 1.0


def _rounding_allowance_mm(segment_count: int, precision_mm: float) -> float:
    """Rounding allowance for integer-millimetre printed values.

    Each of the ``n`` segments and the overall value can be rounded by up to
    half of the printed precision. The sum can therefore differ from the overall
    by up to ``(n + 1) * precision / 2`` without any drafting error. A minimum of
    one printed unit keeps a very short chain from being called a disagreement
    on a single rounding step.
    """

    return max(precision_mm, 0.5 * (segment_count + 1) * precision_mm)


def _chain_outcome(
    segments: Sequence[ChainReading], overall: ChainReading
) -> tuple[float, float, float, str]:
    total = sum(segment.printed_value for segment in segments)
    difference = total - overall.printed_value
    precision = _printed_precision_mm(
        [segment.printed_text for segment in segments] + [overall.printed_text]
    )
    allowance = _rounding_allowance_mm(len(segments), precision)
    if abs(difference) <= 1e-9:
        outcome = OUTCOME_CONSISTENT_EXACT
    elif abs(difference) <= allowance + 1e-9:
        outcome = OUTCOME_CONSISTENT_ROUNDING
    else:
        outcome = OUTCOME_DISAGREEMENT
    return total, difference, allowance, outcome


def detect_dimension_chains(
    db: Any,
    run_id: str,
    *,
    page_uids: Iterable[str] | None = None,
) -> DimensionChainResult:
    """Run the consecutive dimension-chain check over persisted evidence.

    The check is read-only. The caller decides how a disagreement becomes a
    finding. ``getattr``/table checks keep the module safe against a legacy
    database without the dimension-annotation table.
    """

    readings, all_pages, excluded = _load_readings(db, run_id, page_uids)
    groups: dict[tuple[Any, ...], list[ChainReading]] = defaultdict(list)
    for reading in readings:
        groups[
            (
                reading.page_uid,
                reading.view_key,
                reading.orientation,
                reading.scale_denominator,
                reading.evidence_authority,
            )
        ].append(reading)

    refused: Counter = Counter()
    refused_by_page: dict[str, Counter] = defaultdict(Counter)
    candidates: list[_ChainCandidate] = []

    for group_key, items in sorted(groups.items(), key=lambda pair: repr(pair[0])):
        page_uid = str(group_key[0])
        for cluster in _cluster_by_line(items):
            segments, refusal = _line_segments(cluster)
            if refusal is not None:
                refused[refusal] += 1
                refused_by_page[page_uid][refusal] += 1
                continue
            assert segments is not None
            runs, refusal = _contiguous_runs(segments)
            if refusal is not None:
                refused[refusal] += 1
                refused_by_page[page_uid][refusal] += 1
                continue
            assert runs is not None
            chain_line = cluster[0].dimension_line
            for run in runs:
                if len(run.segments) < MIN_CHAIN_SEGMENTS:
                    continue
                overalls = _overall_candidates(run, items, chain_line)
                if not overalls:
                    refused[REFUSAL_NO_OVERALL] += 1
                    refused_by_page[page_uid][REFUSAL_NO_OVERALL] += 1
                    continue
                distinct_overall_values = sorted(
                    {round(item.printed_value, 3) for item in overalls}
                )
                if len(distinct_overall_values) > 1:
                    refused[REFUSAL_AMBIGUOUS_OVERALL] += 1
                    refused_by_page[page_uid][REFUSAL_AMBIGUOUS_OVERALL] += 1
                    continue
                overall = sorted(
                    overalls,
                    key=lambda item: (
                        item.dimension_line,
                        item.annotation_key,
                    ),
                )[0]
                candidates.append(
                    _ChainCandidate(
                        group_key=group_key,
                        chain_line=chain_line,
                        start=run.start,
                        end=run.end,
                        segments=tuple(run.segments),
                        overall=overall,
                    )
                )

    # A second, independent chain partition over exactly the same extent makes
    # the intended subdivision ambiguous. Identical duplicate chains are merged.
    by_extent: dict[tuple[Any, ...], list[_ChainCandidate]] = defaultdict(list)
    for candidate in candidates:
        by_extent[
            (
                candidate.group_key,
                round(candidate.start, 2),
                round(candidate.end, 2),
            )
        ].append(candidate)
    unique: list[_ChainCandidate] = []
    for extent_key, extent_candidates in sorted(
        by_extent.items(), key=lambda pair: repr(pair[0])
    ):
        signatures = {candidate.signature for candidate in extent_candidates}
        if len(signatures) > 1:
            refused[REFUSAL_COMPETING_CHAIN] += 1
            page_uid = str(extent_key[0][0])
            refused_by_page[page_uid][REFUSAL_COMPETING_CHAIN] += 1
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

    chains: list[DimensionChain] = []
    exact = 0
    rounding = 0
    disagreements = 0
    for candidate in unique:
        total, difference, allowance, outcome = _chain_outcome(
            candidate.segments, candidate.overall
        )
        if outcome == OUTCOME_CONSISTENT_EXACT:
            exact += 1
        elif outcome == OUTCOME_CONSISTENT_ROUNDING:
            rounding += 1
        else:
            disagreements += 1
        chains.append(
            DimensionChain(
                page_uid=str(candidate.group_key[0]),
                view_key=str(candidate.group_key[1]),
                orientation=str(candidate.group_key[2]),
                scale_denominator=int(candidate.group_key[3]),
                chain_line=candidate.chain_line,
                chain_low=candidate.start,
                chain_high=candidate.end,
                segments=candidate.segments,
                overall=candidate.overall,
                total_value=total,
                overall_value=candidate.overall.printed_value,
                difference_mm=difference,
                rounding_allowance_mm=allowance,
                outcome=outcome,
                evidence_authority=str(candidate.group_key[4]),
            )
        )

    chains.sort(
        key=lambda chain: (
            chain.page_uid,
            chain.view_key,
            chain.orientation,
            chain.scale_denominator,
            chain.evidence_authority,
            round(chain.chain_low, 2),
            round(chain.chain_high, 2),
            chain.overall.annotation_key,
        )
    )
    pages_examined = len(
        {
            reading.page_uid
            for reading in readings
        }
    )
    return DimensionChainResult(
        version=DIMENSION_CHAIN_VERSION,
        chains=tuple(chains),
        pages_examined=pages_examined,
        pages_applicable=len({chain.page_uid for chain in chains}),
        candidates_examined=len(candidates),
        eligible_readings=len(readings),
        consistent_exact=exact,
        consistent_within_rounding=rounding,
        disagreements=disagreements,
        raster_qualified_chains=sum(
            1 for chain in chains if chain.evidence_authority == AUTHORITY_RASTER
        ),
        raster_qualified_segments=sum(
            len(chain.segments)
            for chain in chains
            if chain.evidence_authority == AUTHORITY_RASTER
        ),
        refused=dict(sorted(refused.items())),
        refused_by_page={
            page: dict(sorted(counts.items()))
            for page, counts in sorted(refused_by_page.items())
        },
        excluded_readings=dict(sorted(excluded.items())),
    )


def _refusal_phrase(counts: Mapping[str, int]) -> str:
    labels = {
        REFUSAL_SAME_EXTENT_CONFLICT: "two different values over one extent",
        REFUSAL_OVERLAP: "an overlapping or zero-length segment",
        REFUSAL_NO_OVERALL: "no parallel overall dimension",
        REFUSAL_AMBIGUOUS_OVERALL: "more than one overall value",
        REFUSAL_COMPETING_CHAIN: "more than one distinct chain partition",
    }
    parts = [f"{count} x {labels.get(reason, reason)}" for reason, count in sorted(counts.items())]
    return "; ".join(parts)


class DimensionChainClosure(Rule):
    """R-J1 — a consecutive dimension chain does not sum to its overall value."""

    rule_id = DIMENSION_CHAIN_RULE_ID
    rule_version = DIMENSION_CHAIN_VERSION
    category = DIMENSION_CHAIN_CATEGORY
    title_is = "Samfelld víddarkeðja stenst ekki samlagningu"
    description_is = (
        "Ber saman samfellda víddarkeðju og samsíða heildarmál sem tengjast sömu "
        "rúmfræðilegu bilinu. Keðjan er skilgreind út frá víddarlínum, "
        "endamörkum, sýn og mælikvarða án þess að nota prentuðu gildin; aðeins "
        "eftir það er samtala hlutmála borin saman við heildarmálið. Mismunur er "
        "vélræn ábending, ekki staðfest hönnunarvilla."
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
                checks = page.get("checks") if isinstance(page.get("checks"), Mapping) else {}
                if checks.get(DIMENSION_CHAIN_RULE_ID) == "selected":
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
            detection = detect_dimension_chains(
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
                    "dimension-chain evidence could not be read: "
                    f"{type(exc).__name__}"
                ),
            )
            return result

        by_page: dict[str, list[DimensionChain]] = defaultdict(list)
        for chain in detection.chains:
            by_page[chain.page_uid].append(chain)

        total_exact = detection.consistent_exact
        total_rounding = detection.consistent_within_rounding
        total_disagreements = detection.disagreements
        for page_uid in sorted(ctx.page_index_by_page):
            chains = by_page.get(page_uid, [])
            refused = detection.refused_by_page.get(page_uid, {})
            if not chains:
                reason = (
                    "no supported native or narrow raster-qualified consecutive "
                    "dimension chain with a parallel overall dimension was "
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
            exact = sum(
                1 for chain in chains if chain.outcome == OUTCOME_CONSISTENT_EXACT
            )
            rounding = sum(
                1
                for chain in chains
                if chain.outcome == OUTCOME_CONSISTENT_ROUNDING
            )
            disagreements = [chain for chain in chains if chain.disagreement]
            raster_chains = [
                chain
                for chain in chains
                if chain.evidence_authority == AUTHORITY_RASTER
            ]
            details = {
                "qualified_chains": len(chains),
                "consistent_exact": exact,
                "consistent_within_rounding": rounding,
                "arithmetic_disagreements": len(disagreements),
                "raster_qualified_chains": len(raster_chains),
                "raster_qualified_segments": sum(
                    len(chain.segments) for chain in raster_chains
                ),
                "refused_counts": dict(refused),
                "segments_examined": sum(len(chain.segments) for chain in chains),
                "dimension_chain_version": detection.version,
            }
            if not disagreements:
                result.add_eval(
                    "drawing",
                    page_uid,
                    EVAL_CLEAN,
                    examined=sum(len(chain.segments) for chain in chains),
                    applicable=1,
                    reason=(
                        f"{len(chains)} consecutive dimension chain(s) are "
                        "arithmetically consistent with their overall dimension"
                    ),
                    details=details,
                )
                continue
            result.add_eval(
                "drawing",
                page_uid,
                EVAL_CANDIDATE,
                examined=sum(len(chain.segments) for chain in chains),
                applicable=1,
                reason=(
                    f"{len(disagreements)} consecutive dimension chain(s) do not "
                    "sum to their overall dimension"
                ),
                details=details,
            )
            for chain in disagreements:
                result.candidates.append(self._candidate(ctx, chain))

        result.add_eval(
            "run",
            ctx.run_id,
            EVAL_CANDIDATE if total_disagreements else (
                EVAL_CLEAN if detection.chains else EVAL_NOT_APPLICABLE
            ),
            examined=detection.eligible_readings,
            applicable=detection.pages_applicable,
            reason=(
                f"{len(detection.chains)} qualified consecutive dimension chain(s) "
                f"were checked; {total_exact} exact, {total_rounding} within "
                f"rounding, {total_disagreements} disagreement(s)"
            ),
            details={
                "qualified_chains": len(detection.chains),
                "consistent_exact": total_exact,
                "consistent_within_rounding": total_rounding,
                "arithmetic_disagreements": total_disagreements,
                "raster_qualified_chains": detection.raster_qualified_chains,
                "raster_qualified_segments": detection.raster_qualified_segments,
                "candidates_examined": detection.candidates_examined,
                "eligible_readings": detection.eligible_readings,
                "pages_examined": detection.pages_examined,
                "pages_applicable": detection.pages_applicable,
                "refused_counts": dict(detection.refused),
                "excluded_readings": dict(detection.excluded_readings),
                "dimension_chain_version": detection.version,
            },
        )
        return result

    def _candidate(self, ctx: RuleContext, chain: DimensionChain) -> Any:
        page_uid = chain.page_uid
        rel_path = ctx.rel_path(page_uid)
        drawing_identifier = ctx.drawing_id(page_uid)
        segment_values = [segment.printed_value for segment in chain.segments]
        evidence: list[EvidenceRef] = []
        for ordinal, segment in enumerate(chain.segments):
            bbox = segment.text_bbox
            evidence.append(
                EvidenceRef(
                    side="source",
                    role="chain_segment",
                    anchor_text=segment.printed_text,
                    page_uid=page_uid,
                    rel_path=rel_path,
                    target_identifier=segment.printed_text,
                    x0=bbox[0] if bbox else None,
                    y0=bbox[1] if bbox else None,
                    x1=bbox[2] if bbox else None,
                    y1=bbox[3] if bbox else None,
                    note=(
                        "consecutive printed dimension segment "
                        f"[{segment.boundary_low:.3f}, {segment.boundary_high:.3f}] "
                        f"on dimension line {segment.dimension_line:.3f}"
                    ),
                    ordinal=ordinal,
                )
            )
        overall_bbox = chain.overall.text_bbox
        evidence.append(
            EvidenceRef(
                side="source",
                role="chain_overall",
                anchor_text=chain.overall.printed_text,
                page_uid=page_uid,
                rel_path=rel_path,
                target_identifier=chain.overall.printed_text,
                x0=overall_bbox[0] if overall_bbox else None,
                y0=overall_bbox[1] if overall_bbox else None,
                x1=overall_bbox[2] if overall_bbox else None,
                y1=overall_bbox[3] if overall_bbox else None,
                note=(
                    "parallel overall dimension "
                    f"[{chain.overall.boundary_low:.3f}, {chain.overall.boundary_high:.3f}] "
                    f"on dimension line {chain.overall.dimension_line:.3f}"
                ),
                ordinal=len(chain.segments),
            )
        )
        segment_phrase = join_is([f"{value:g} mm" for value in segment_values])
        raster = chain.evidence_authority == AUTHORITY_RASTER
        authority_phrase = (
            "Greiningin byggir á skönnuðu rastamynd og OCR-texta sem var "
            "sérstaklega hæfður af víddarlínum, endamörkum, skráðum mælikvarða "
            "og einingu; hún er ekki upprunaleg PDF-vektorleg heimild. "
            if raster
            else ""
        )
        summary = (
            f"Á teikningunni {drawing_identifier or rel_path or page_uid} er "
            f"samfelld víddarkeðja með {len(segment_values)} hlutmálum "
            f"({segment_phrase}) samtals {chain.total_value:g} mm, en samsíða "
            f"heildarmál er {chain.overall_value:g} mm; munur "
            f"{chain.difference_mm:+g} mm. {authority_phrase}"
        )
        detail = (
            f"Blað {rel_path or page_uid} (auðkenni {drawing_identifier or 'óþekkt'}) "
            f"ber {len(chain.segments)} studdar, samfelldar víddarmerkingar í sömu "
            f"sýn, sömu stefnu ({chain.orientation}) og sama skráða mælikvarða "
            f"(1:{chain.scale_denominator}). Keðjan er skilgreind af raunverulegum "
            f"víddarlínum og endamörkum á bilinu "
            f"[{chain.chain_low:.3f}, {chain.chain_high:.3f}] (PDF-punktar); "
            f"heildarmálið liggur á samsíða víddarlínu "
            f"[{chain.overall.boundary_low:.3f}, {chain.overall.boundary_high:.3f}]. "
            f"Prentuð hlutmál: {segment_phrase}. Samtala: "
            f"{chain.total_value:g} mm. Prentað heildarmál: "
            f"{chain.overall_value:g} mm. Munur: {chain.difference_mm:+g} mm. "
            f"Leyfður námundunarmunur vegna heiltölumillimetra: "
            f"{chain.rounding_allowance_mm:g} mm. "
            "Keðjutengslin voru staðfest án þess að nota prentuðu gildin; aðeins "
            "eftir það var summuyfirferðin gerð. "
            + (
                "Rastarheimildin er aðskilin frá native PDF-vektorheimild: hún "
                "krefst staðfestrar víddarlínu, tveggja raunverulegra endamarka, "
                "eins skráðs mælikvarða, skýrrar einingar og að textinn hafi verið "
                "tengdur bilinu án þess að prentað gildi stýri valinu. "
                if raster
                else ""
            )
            + "Þetta er vélræn ábending um "
            "innra ósamræmi í víddarmerkingum; ekki er fullyrt að um hönnunarvillu "
            "sé að ræða og ekki er tekið afstöðu til þess hvort hlutmál eða "
            "heildarmál er rétt."
        )
        return make_candidate(
            self,
            confidence=CONF_STRONG,
            severity=SEV_INQUIRY,
            title_is=self.title_is,
            summary_is=summary,
            detail_is=detail,
            reviewer_action_is=(
                "Berðu saman hlutmálin og heildarmálið á blaðinu og staðfestu hvort "
                "eitt þeirra er rangt prentað eða hvort um námundun/dráttarvenju er "
                "að ræða."
            ),
            uncertainty_is=(
                "Lítill munur getur stafað af námundun prentaðra millimetratölna; "
                "því er niðurstaðan ábending, ekki staðfest villa."
            ),
            source_identifier=drawing_identifier,
            target_identifiers=[f"{value:g}" for value in segment_values]
            + [f"{chain.overall_value:g}"],
            comparison={
                "basis": (
                    "same_page_same_view_same_orientation_same_scale_"
                    "consecutive_termination_bounded_chain"
                ),
                "version": DIMENSION_CHAIN_VERSION,
                "page_uid": page_uid,
                "view_key": chain.view_key,
                "orientation": chain.orientation,
                "declared_scale_denominator": chain.scale_denominator,
                "chain_line": round(chain.chain_line, 3),
                "chain_boundaries": [
                    round(chain.chain_low, 3),
                    round(chain.chain_high, 3),
                ],
                "overall_line": round(chain.overall.dimension_line, 3),
                "overall_boundaries": [
                    round(chain.overall.boundary_low, 3),
                    round(chain.overall.boundary_high, 3),
                ],
                "segments": [segment.to_dict() for segment in chain.segments],
                "overall": chain.overall.to_dict(),
                "segment_count": len(chain.segments),
                "sum_mm": round(chain.total_value, 6),
                "overall_mm": round(chain.overall_value, 6),
                "difference_mm": round(chain.difference_mm, 6),
                "rounding_allowance_mm": round(chain.rounding_allowance_mm, 6),
                "outcome": chain.outcome,
                "evidence_authority": chain.evidence_authority,
                "raster_qualified": raster,
                "native_pdf_vector_authority": not raster,
                "raster_provenance": (
                    [
                        segment.raster_provenance
                        for segment in chain.segments
                        if segment.raster_provenance
                    ]
                    + ([chain.overall.raster_provenance] if chain.overall.raster_provenance else [])
                    if raster
                    else []
                ),
                "printed_value_used_for_chain_identity": False,
                "geometry_established_independently_of_values": True,
            },
            fingerprint_seed=(
                "dimension_chain",
                page_uid,
                chain.view_key,
                chain.orientation,
                chain.scale_denominator,
                chain.evidence_authority,
                round(chain.chain_low, 2),
                round(chain.chain_high, 2),
                tuple(round(value, 3) for value in segment_values),
                round(chain.overall_value, 3),
            ),
            group_key=stable_hash(
                "group",
                self.rule_id,
                page_uid,
                chain.orientation,
                chain.evidence_authority,
            ),
            drawings=[ctx.drawing_ref("source", page_uid, 0)],
            evidence=evidence,
        )


def summarise_for_coverage(db: Any, run_id: str) -> dict[str, Any]:
    """Project the persisted R-J1 evaluations for the review contract.

    This reads the latest detection pass for the run; it never re-runs the check
    and never writes a row. A run without an R-J1 evaluation is explicitly
    ``unavailable`` rather than being presented as a clean result.
    """

    if not _table_exists(db, "detection_runs") or not _table_exists(
        db, "rule_evaluations"
    ):
        return {}
    # Choose the latest detection pass in this run that actually evaluated R-J1.
    # A later partial/subset detection must not erase a completed R-J1 result
    # from coverage.
    detection = db.conn.execute(
        """
        SELECT re.detection_id
        FROM rule_evaluations re
        JOIN detection_runs dr ON dr.detection_id = re.detection_id
        WHERE dr.run_id = ? AND re.rule_id = ?
        ORDER BY re.rowid DESC
        LIMIT 1
        """,
        (run_id, DIMENSION_CHAIN_RULE_ID),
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
        (str(detection["detection_id"]), DIMENSION_CHAIN_RULE_ID),
    ).fetchall()
    if not rows:
        return {}
    pages_evaluated = 0
    pages_applicable = 0
    qualified = 0
    exact = 0
    rounding = 0
    disagreements = 0
    refused: Counter = Counter()
    excluded: Counter = Counter()
    segments = 0
    raster_chains = 0
    raster_segments = 0
    for row in rows:
        if str(row["scope_kind"]) != "drawing":
            continue
        pages_evaluated += 1
        if int(row["records_applicable"] or 0):
            pages_applicable += 1
        details = _json_object(row["details_json"])
        qualified += int(details.get("qualified_chains") or 0)
        exact += int(details.get("consistent_exact") or 0)
        rounding += int(details.get("consistent_within_rounding") or 0)
        disagreements += int(details.get("arithmetic_disagreements") or 0)
        segments += int(details.get("segments_examined") or 0)
        raster_chains += int(details.get("raster_qualified_chains") or 0)
        raster_segments += int(details.get("raster_qualified_segments") or 0)
        for reason, count in (details.get("refused_counts") or {}).items():
            refused[str(reason)] += int(count or 0)
    # The run-scope evaluation carries the excluded-reading reasons.
    run_rows = [row for row in rows if str(row["scope_kind"]) == "run"]
    for row in run_rows:
        details = _json_object(row["details_json"])
        for reason, count in (details.get("excluded_readings") or {}).items():
            excluded[str(reason)] += int(count or 0)
    status = "completed"
    if not qualified and disagreements == 0:
        status = "not_applicable"
    return {
        "version": DIMENSION_CHAIN_VERSION,
        "authority": "advisory_arithmetic_consistency_not_engineering_signoff",
        "status": status,
        "pages_evaluated": pages_evaluated,
        "pages_applicable": pages_applicable,
        "qualified_chains": qualified,
        "consistent_exact": exact,
        "consistent_within_rounding": rounding,
        "arithmetic_disagreements": disagreements,
        "checked_segment_readings": segments,
        "raster_qualified_chains": raster_chains,
        "raster_qualified_segments": raster_segments,
        "refused_candidates": dict(sorted(refused.items())),
        "excluded_readings": dict(sorted(excluded.items())),
        "explanation_is": (
            "Samfelldar víddarkeðjur eru skilgreindar af víddarlínum, endamörkum, "
            "sýn og mælikvarða án þess að nota prentuðu gildin; aðeins er borin "
            "saman samtala hlutmála og samsíða heildarmál. Niðurstaðan er "
            "vélræn ábending, ekki staðfest hönnunarvilla. Rastarhæfðar keðjur "
            "úr skönnuðum teikningum eru aðskildar frá native PDF-vektorheimild og "
            "eru ábendingar, ekki staðfesting."
        ),
    }


__all__ = [
    "AUTHORITY_NATIVE",
    "AUTHORITY_RASTER",
    "CONTIGUITY_TOLERANCE_PT",
    "DIMENSION_CHAIN_CATEGORY",
    "DIMENSION_CHAIN_RULE_ID",
    "DIMENSION_CHAIN_VERSION",
    "LINE_TOLERANCE_PT",
    "OUTCOME_CONSISTENT_EXACT",
    "OUTCOME_CONSISTENT_ROUNDING",
    "OUTCOME_DISAGREEMENT",
    "OVERALL_ENDPOINT_TOLERANCE_PT",
    "ChainReading",
    "DimensionChain",
    "DimensionChainClosure",
    "DimensionChainResult",
    "candidate_pages",
    "detect_dimension_chains",
    "summarise_for_coverage",
]
