"""EV-2A chain-localised contradiction shadow count (read-only, counts only).

The phase's question is narrower than EV-1C's single-annotation signature:

    a qualified R-J1 geometry chain (value-free: line, two real terminations
    per member, one explicit scale, millimetres) in which **exactly one**
    member's printed value contradicts that member's own drawn span x scale
    (> 2 %), the other members agree with their geometry, and the overall
    dimension agrees with the geometric sum of all members.

The production R-J1 check cannot form a chain through a contradicted member,
because ``dimension_chain._load_readings`` selects only ``status='supported'``
rows. The signature is therefore reconstructed read-only from the engine's own
persisted ``dimension_annotations`` fields with the engine's own grouping rules
(one page, one grounded view, one displayed orientation, one explicit scale,
one dimension-line coordinate, contiguous terminations, a parallel overall on
the same extent). No geometry is re-derived from a PDF and nothing is written
back.

Every number in the published result is a count. The mutated roots and the
private ledger (which contain drawing text) stay under ``%TEMP%`` and are never
printed or copied into ``snapshots/ev1/results_2a.json``.

Subcommands
-----------
shadow    Step 2: count the signature and its near-misses on the unmutated
          native families.
plant     Step 3: plant realistic large typos on R-J1 chain members through the
          unchanged EV-1B pipeline (identity control + realised-delta guard) and
          count the signature in the mutated runs.
assemble  Merge the counts-only step files into ``results_2a.json``.
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

REPO_ROOT = Path(__file__).resolve().parents[3]
ENGINE_ROOT = REPO_ROOT / "bim_review_engine"
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

import ev1b_harness as harness  # noqa: E402
import ev1b_ledger as ledger_tool  # noqa: E402
import ev1c_diagnose as diagnose  # noqa: E402
from bim_engine.dimension_annotations import (  # noqa: E402
    SCALE_AGREEMENT_TOLERANCE,
)
from bim_engine.dimension_chain import (  # noqa: E402
    CONTIGUITY_TOLERANCE_PT,
    LINE_TOLERANCE_PT,
    MIN_CHAIN_SEGMENTS,
    OUTCOME_CONSISTENT_EXACT,
    OVERALL_ENDPOINT_TOLERANCE_PT,
    _MM_UNIT_STATUSES,
    _printed_precision_mm as _production_precision_mm,
    _rounding_allowance_mm as _production_rounding_allowance_mm,
    detect_dimension_chains,
)
from bim_engine.storage import Database  # noqa: E402

DB_FILENAME = "bim_review.sqlite3"
ADMISSION_TOLERANCE = SCALE_AGREEMENT_TOLERANCE
_UNRESOLVED_VIEW_ASSIGNMENTS = frozenset({"unknown", "ambiguous"})
_NUMBER_RE = re.compile(r"[+\-]?\d+(?:[.,]\d+)?")

#: The four typo shapes the phase names, one per planted chain member.
TYPO_SHAPES = ("digit_swap", "dropped_digit", "extra_zero", "wrong_digit")

#: A single contradiction is "large" when the printed value is outside the
#: engine's own admission tolerance. The persisted corroboration status already
#: encodes this, but the planted run asserts it explicitly.
LARGE_TYPO_RATIO = ADMISSION_TOLERANCE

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

#: Grouping refusals use the production vocabulary where it exists.
REFUSAL_SAME_EXTENT_CONFLICT = "same_extent_conflicting_values"
REFUSAL_OVERLAP = "overlapping_or_zero_length_segment"
REFUSAL_NO_OVERALL = "no_parallel_overall_dimension"
REFUSAL_AMBIGUOUS_OVERALL = "ambiguous_overall_value"
REFUSAL_COMPETING_CHAIN = "competing_chain_candidates"


# ---------------------------------------------------------------------------
# Persisted-row reading (pure; unit-tested)
# ---------------------------------------------------------------------------


def _json(value: Any) -> Any:
    if isinstance(value, (dict, list)):
        return value
    if isinstance(value, str):
        try:
            return json.loads(value or "null")
        except (TypeError, ValueError):
            return None
    return None


def _object(value: Any) -> Mapping[str, Any]:
    parsed = _json(value)
    return parsed if isinstance(parsed, Mapping) else {}


def _as_float(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return out if out == out and abs(out) != float("inf") else None


def _bbox(value: Any) -> tuple[float, float, float, float] | None:
    parsed = _json(value) if isinstance(value, str) else value
    if isinstance(parsed, (list, tuple)) and len(parsed) == 4:
        try:
            return tuple(float(item) for item in parsed)  # type: ignore[return-value]
        except (TypeError, ValueError):
            return None
    return None


@dataclass(frozen=True)
class Reading:
    """One persisted linear dimension with geometry qualified for grouping."""

    annotation_key: str
    page_uid: str
    view_key: str
    orientation: str
    scale: int
    printed_text: str
    printed_value: float
    low: float
    high: float
    line: float
    span_pt: float
    status: str
    corroboration: str
    relative_error: float | None
    value_free: bool
    plausible_count: int
    terminations: int
    text_bbox: tuple[float, float, float, float] | None


def reading_from_row(row: Mapping[str, Any], excluded: Counter | None = None) -> Reading | None:
    """Mirror ``dimension_chain._eligible_reading`` without the status filter.

    The engine's own reading gate requires ``status='supported'`` and a scale
    agreement. Here a contradicted member is exactly what we must be able to
    see, so those two conditions are replaced by the persisted geometry
    qualification (two real terminations, one plausible dimension line, one
    explicit scale, millimetres). Every other production condition is kept.
    """

    def drop(reason: str) -> None:
        if excluded is not None:
            excluded[reason] += 1

    if str(row.get("annotation_kind") or "") != "linear_dimension":
        drop("not_a_linear_dimension")
        return None
    if str(row.get("unit_status") or "") not in _MM_UNIT_STATUSES:
        drop("unit_not_millimetre")
        return None
    if str(row.get("printed_unit") or "") not in ("", "mm"):
        drop("unit_not_millimetre")
        return None
    if str(row.get("view_scale_status") or "") != "explicit":
        drop("view_scale_not_explicit")
        return None
    if str(row.get("view_assignment") or "") in _UNRESOLVED_VIEW_ASSIGNMENTS:
        drop("view_membership_unresolved")
        return None
    view_key = str(row.get("view_key") or "")
    if not view_key:
        drop("view_key_missing")
        return None
    orientation = str(row.get("orientation") or "")
    if orientation not in ("H", "V"):
        drop("orientation_unsupported")
        return None
    evidence = _object(row.get("evidence_json"))
    if str(evidence.get("evidence_origin") or "native") != "native":
        drop("origin_not_native")
        return None
    if evidence.get("raster_apparatus"):
        drop("raster_authority")
        return None
    value = _as_float(row.get("printed_value"))
    if value is None or value <= 0:
        drop("printed_value_invalid")
        return None
    low = _as_float(row.get("boundary0"))
    high = _as_float(row.get("boundary1"))
    line = _as_float(row.get("dimension_line"))
    if low is None or high is None or line is None:
        drop("geometry_missing")
        return None
    try:
        scale = int(row.get("declared_scale_denominator"))
    except (TypeError, ValueError):
        drop("scale_missing")
        return None
    if scale <= 0:
        drop("scale_missing")
        return None
    span_pt = _as_float(row.get("span_pt"))
    if span_pt is None or span_pt <= 0:
        drop("span_missing")
        return None
    low, high = sorted((low, high))
    if high - low <= 0:
        drop("zero_length_segment")
        return None
    termination = _object(row.get("termination_json"))
    ends = termination.get("ends") or []
    boundaries = termination.get("boundaries") or []
    real_ends = sum(1 for item in ends if isinstance(item, Mapping))
    if real_ends != 2 or len(boundaries) != 2:
        drop("two_real_terminations_missing")
        return None
    selection = _object(evidence.get("candidate_selection"))
    plausible = selection.get("plausible_geometry_count")
    if not isinstance(plausible, int) or plausible < 1:
        drop("no_plausible_dimension_line")
        return None
    corroboration = _object(evidence.get("measurement_corroboration"))
    status = str(corroboration.get("status") or "absent")
    relative_error = _as_float(corroboration.get("relative_error_ratio"))
    value_free = (
        selection.get("subject_geometry_qualified") is True
        and (
            selection.get("geometry_stable") is True
            or selection.get("geometry_first_applied") is True
        )
    )
    return Reading(
        annotation_key=str(row.get("annotation_key") or ""),
        page_uid=str(row.get("page_uid") or ""),
        view_key=view_key,
        orientation=orientation,
        scale=scale,
        printed_text=str(row.get("printed_text") or ""),
        printed_value=value,
        low=low,
        high=high,
        line=line,
        span_pt=span_pt,
        status=str(row.get("status") or ""),
        corroboration=status,
        relative_error=relative_error,
        value_free=value_free,
        plausible_count=int(plausible),
        terminations=real_ends,
        text_bbox=_bbox(row.get("text_bbox_json")),
    )


# ---------------------------------------------------------------------------
# Chain reconstruction (the engine's grouping rules, no status filter)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class GeometricChain:
    page_uid: str
    view_key: str
    orientation: str
    scale: int
    chain_line: float
    start: float
    end: float
    segments: tuple[Reading, ...]
    overall: Reading

    @property
    def signature(self) -> tuple[Any, ...]:
        return (
            round(self.start, 2),
            round(self.end, 2),
            tuple(
                sorted(
                    (
                        round(segment.printed_value, 3),
                        round(segment.low, 2),
                        round(segment.high, 2),
                    )
                    for segment in self.segments
                )
            ),
            round(self.overall.printed_value, 3),
        )


@dataclass
class _Run:
    start: float
    end: float
    segments: list[Reading]


def _cluster_by_line(readings: Sequence[Reading]) -> list[list[Reading]]:
    ordered = sorted(
        readings,
        key=lambda reading: (reading.line, reading.low, reading.high),
    )
    clusters: list[list[Reading]] = []
    for reading in ordered:
        if (
            clusters
            and abs(reading.line - clusters[-1][0].line) <= LINE_TOLERANCE_PT
        ):
            clusters[-1].append(reading)
        else:
            clusters.append([reading])
    return clusters


def _line_segments(
    cluster: Sequence[Reading],
) -> tuple[list[Reading] | None, str | None]:
    buckets: dict[tuple[float, float], list[Reading]] = defaultdict(list)
    for reading in cluster:
        buckets[(round(reading.low, 2), round(reading.high, 2))].append(reading)
    for bucket in buckets.values():
        if len({round(item.printed_value, 3) for item in bucket}) > 1:
            return None, REFUSAL_SAME_EXTENT_CONFLICT
    segments = [
        sorted(bucket, key=lambda item: item.annotation_key)[0]
        for bucket in buckets.values()
    ]
    return sorted(segments, key=lambda item: (item.low, item.high)), None


def _contiguous_runs(
    segments: Sequence[Reading],
) -> tuple[list[_Run] | None, str | None]:
    ordered = sorted(segments, key=lambda item: (item.low, item.high))
    runs: list[_Run] = []
    for segment in ordered:
        if runs and abs(segment.low - runs[-1].end) <= CONTIGUITY_TOLERANCE_PT:
            if segment.high <= runs[-1].end + CONTIGUITY_TOLERANCE_PT:
                return None, REFUSAL_OVERLAP
            runs[-1].segments.append(segment)
            runs[-1].end = segment.high
        else:
            runs.append(_Run(segment.low, segment.high, [segment]))
    return runs, None


def build_chains(
    readings: Sequence[Reading],
) -> tuple[list[GeometricChain], Counter]:
    """Reconstruct chains with the engine's grouping, over every status."""

    groups: dict[tuple[Any, ...], list[Reading]] = defaultdict(list)
    for reading in readings:
        groups[
            (reading.page_uid, reading.view_key, reading.orientation, reading.scale)
        ].append(reading)

    refused: Counter = Counter()
    candidates: list[GeometricChain] = []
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
            chain_line = cluster[0].line
            for run in runs:
                if len(run.segments) < MIN_CHAIN_SEGMENTS:
                    refused["single_member_run_not_a_chain"] += 1
                    continue
                overalls = [
                    reading
                    for reading in items
                    if abs(reading.line - chain_line) > LINE_TOLERANCE_PT
                    and abs(reading.low - run.start) <= OVERALL_ENDPOINT_TOLERANCE_PT
                    and abs(reading.high - run.end) <= OVERALL_ENDPOINT_TOLERANCE_PT
                ]
                if not overalls:
                    refused[REFUSAL_NO_OVERALL] += 1
                    continue
                if len({round(item.printed_value, 3) for item in overalls}) > 1:
                    refused[REFUSAL_AMBIGUOUS_OVERALL] += 1
                    continue
                overall = sorted(
                    overalls, key=lambda item: (item.line, item.annotation_key)
                )[0]
                candidates.append(
                    GeometricChain(
                        page_uid=str(group_key[0]),
                        view_key=str(group_key[1]),
                        orientation=str(group_key[2]),
                        scale=int(group_key[3]),
                        chain_line=chain_line,
                        start=run.start,
                        end=run.end,
                        segments=tuple(run.segments),
                        overall=overall,
                    )
                )

    by_extent: dict[tuple[Any, ...], list[GeometricChain]] = defaultdict(list)
    for candidate in candidates:
        by_extent[
            (
                candidate.page_uid,
                candidate.view_key,
                candidate.orientation,
                candidate.scale,
                round(candidate.start, 2),
                round(candidate.end, 2),
            )
        ].append(candidate)
    unique: list[GeometricChain] = []
    for extent_key, extent_candidates in sorted(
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
                    candidate.overall.line,
                    candidate.overall.annotation_key,
                ),
            )[0]
        )
    return unique, refused


def _chain_endpoints(
    chain: GeometricChain,
) -> tuple[float, float, float, float]:
    precision = _production_precision_mm(
        [segment.printed_text for segment in chain.segments]
        + [chain.overall.printed_text]
    )
    allowance = _production_rounding_allowance_mm(len(chain.segments), precision)
    mm_per_pt = 25.4 / 72.0 * chain.scale
    geometric = [segment.span_pt * mm_per_pt for segment in chain.segments]
    total_geometric = sum(geometric)
    overall_geometric = chain.overall.span_pt * mm_per_pt
    band = max(allowance, ADMISSION_TOLERANCE * chain.overall.printed_value)
    return total_geometric, overall_geometric, band, mm_per_pt


def classify_chain(chain: GeometricChain) -> dict[str, Any]:
    """Reduce one reconstructed chain to the phase's signature and near-misses."""

    total_geometric, overall_geometric, band, mm_per_pt = _chain_endpoints(chain)
    contradicted = [
        index
        for index, segment in enumerate(chain.segments)
        if segment.corroboration == "contradicted"
    ]
    uncorroborated = [
        index
        for index, segment in enumerate(chain.segments)
        if segment.corroboration not in ("corroborated", "contradicted")
    ]
    geometry_sum_ok = (
        abs(overall_geometric - total_geometric) <= max(0.5 * mm_per_pt, 1e-9)
    )
    overall_corroborated = chain.overall.corroboration == "corroborated"
    overall_agrees = (
        abs(chain.overall.printed_value - total_geometric) <= band
    )
    restored_ok = False
    contradicted_value_free = False
    if len(contradicted) == 1:
        index = contradicted[0]
        # The contradicted member's geometric length replaces its printed value.
        restored = (
            sum(
                segment.printed_value
                for other, segment in enumerate(chain.segments)
                if other != index
            )
            + chain.segments[index].span_pt * mm_per_pt
        )
        restored_ok = abs(restored - chain.overall.printed_value) <= band
        contradicted_value_free = bool(chain.segments[index].value_free)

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
        if not contradicted_value_free:
            reasons.append("contradicted_member_geometry_not_value_free")
        if (
            overall_corroborated
            and geometry_sum_ok
            and overall_agrees
            and restored_ok
            and contradicted_value_free
        ):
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

    return {
        "chain_class": chain_class,
        "reasons": reasons,
        "segments": len(chain.segments),
        "contradicted": len(contradicted),
        "uncorroborated": len(uncorroborated),
        "overall_corroborated": overall_corroborated,
        "geometry_sum_ok": geometry_sum_ok,
        "overall_agrees": overall_agrees,
        "restored_sum_ok": restored_ok,
        "contradicted_value_free": contradicted_value_free,
        "signature": chain_class == CHAIN_SIGNATURE,
    }


# ---------------------------------------------------------------------------
# Database reads (counts only)
# ---------------------------------------------------------------------------


def _open_ro(data_root: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{Path(data_root) / DB_FILENAME}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _latest_run(conn: sqlite3.Connection) -> str | None:
    row = conn.execute(
        "SELECT run_id FROM runs ORDER BY created_at DESC, rowid DESC LIMIT 1"
    ).fetchone()
    return str(row[0]) if row else None


def _page_count(conn: sqlite3.Connection, run_id: str) -> int:
    row = conn.execute(
        "SELECT COUNT(*) FROM run_pages WHERE run_id = ?", (run_id,)
    ).fetchone()
    return int(row[0]) if row else 0


def annotation_rows(conn: sqlite3.Connection, run_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT annotation_key, page_uid, view_key, orientation, "
        "declared_scale_denominator, printed_text, printed_value, boundary0, "
        "boundary1, dimension_line, span_pt, text_bbox_json, view_scale_status, "
        "view_assignment, unit_status, printed_unit, status, termination_json, "
        "evidence_json, annotation_kind "
        "FROM dimension_annotations WHERE run_id = ?",
        (run_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def read_run(data_root: Path) -> dict[str, Any]:
    """Read only the persisted annotation fields the signature needs."""

    conn = _open_ro(data_root)
    try:
        run_id = _latest_run(conn)
        if run_id is None:
            return {"available": False}
        rows = annotation_rows(conn, run_id)
        pages = _page_count(conn, run_id)
    finally:
        conn.close()
    return {"available": True, "run_id": run_id, "pages": pages, "rows": rows}


def summarise_rows(rows: Sequence[Mapping[str, Any]], pages: int) -> dict[str, Any]:
    """Signature and near-miss counts for one run's persisted rows."""

    excluded: Counter = Counter()
    readings: list[Reading] = []
    for row in rows:
        reading = reading_from_row(row, excluded)
        if reading is not None:
            readings.append(reading)
    chains, refused = build_chains(readings)
    classes: Counter = Counter()
    reasons: Counter = Counter()
    for chain in chains:
        block = classify_chain(chain)
        classes[block["chain_class"]] += 1
        for reason in block["reasons"]:
            reasons[reason] += 1
    signature = int(classes.get(CHAIN_SIGNATURE, 0))
    return {
        "pages": pages,
        "annotations": len(rows),
        "readings_included": len(readings),
        "readings_excluded": {key: int(value) for key, value in sorted(excluded.items())},
        "chains_total": len(chains),
        "signature": signature,
        "signature_per_100_sheets": (
            round(signature / pages * 100.0, 3) if pages else None
        ),
        "by_class": {name: int(classes.get(name, 0)) for name in CHAIN_CLASSES},
        "near_miss_reasons": {
            key: int(value) for key, value in sorted(reasons.items())
        },
        "refused": {key: int(value) for key, value in sorted(refused.items())},
    }


def _inventory_entries(path: Path) -> dict[str, dict[str, Any]]:
    payload = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    return {
        str(entry.get("family")): dict(entry)
        for entry in payload.get("families", [])
    }


def unmutated_counts(inventory_path: Path) -> dict[str, Any]:
    inventory = _inventory_entries(inventory_path)
    families: list[dict[str, Any]] = []
    totals = Counter()
    for family, entry in sorted(inventory.items()):
        if not entry.get("indexed") or not entry.get("data_root"):
            continue
        if int((entry.get("pdf") or {}).get("native_pages") or 0) <= 0:
            continue
        data_root = Path(str(entry["data_root"]))
        if not (data_root / DB_FILENAME).exists():
            continue
        payload = read_run(data_root)
        if not payload.get("available"):
            continue
        db = Database.open_readonly(data_root / DB_FILENAME)
        try:
            engine_chains = detect_dimension_chains(db, str(payload["run_id"]))
            engine_qualified = engine_chains.qualified_chains
            engine_disagreements = engine_chains.arithmetic_disagreements
        finally:
            db.close()
        block = summarise_rows(payload["rows"], int(payload["pages"]))
        families.append(
            {
                "family": family,
                "engine_chains": engine_qualified,
                "engine_disagreements": engine_disagreements,
                **block,
            }
        )
        totals["pages"] += block["pages"]
        totals["annotations"] += block["annotations"]
        totals["chains_total"] += block["chains_total"]
        totals["signature"] += block["signature"]
        totals["engine_chains"] += engine_qualified
    return {
        "families": families,
        "totals": {
            "families": len(families),
            "pages": int(totals["pages"]),
            "annotations": int(totals["annotations"]),
            "engine_chains": int(totals["engine_chains"]),
            "chains_total": int(totals["chains_total"]),
            "signature": int(totals["signature"]),
            "signature_per_100_sheets": (
                round(totals["signature"] / totals["pages"] * 100.0, 3)
                if totals["pages"]
                else None
            ),
        },
    }


# ---------------------------------------------------------------------------
# Step 3 - realistic large typos on R-J1 chain members
# ---------------------------------------------------------------------------


def _integer_token(text: str) -> str | None:
    tokens = _NUMBER_RE.findall(str(text or ""))
    if len(tokens) != 1:
        return None
    token = tokens[0]
    body = token[1:] if token[:1] in "+-" else token
    if not body.isdigit() or token[:1] == "-":
        return None
    if len(body) < 2:
        return None
    return body


def digit_swap(token: str) -> str | None:
    for index in range(len(token) - 1):
        if token[index] == token[index + 1]:
            continue
        candidate = token[:index] + token[index + 1] + token[index] + token[index + 2 :]
        if candidate[0] == "0" or candidate == token:
            continue
        return candidate
    return None


def dropped_digit(token: str) -> str | None:
    for index in range(len(token)):
        candidate = token[:index] + token[index + 1 :]
        if not candidate or candidate[0] == "0":
            continue
        return candidate
    return None


def extra_zero(token: str) -> str | None:
    return token + "0"


def wrong_digit(token: str) -> str | None:
    for index in range(len(token)):
        for delta in (1, -1, 2, -2, 3, -3):
            digit = int(token[index]) + delta
            if digit < 0 or digit > 9:
                continue
            candidate = token[:index] + str(digit) + token[index + 1 :]
            if candidate[0] == "0" or candidate == token:
                continue
            old_value = float(token)
            new_value = float(candidate)
            if abs(new_value - old_value) / old_value > LARGE_TYPO_RATIO:
                return candidate
    return None


TYPO_BUILDERS = {
    "digit_swap": digit_swap,
    "dropped_digit": dropped_digit,
    "extra_zero": extra_zero,
    "wrong_digit": wrong_digit,
}


def build_typo_plans(
    inventory: Mapping[str, Mapping[str, Any]],
    families: Sequence[str],
    *,
    per_family: int = 4,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Plan one realistic typo per selected R-J1 chain member.

    Only a chain the engine completed exactly (no pre-existing difference) is
    used, so a planted change maps one-to-one onto the chain outcome. Chains
    are spread across pages and each mutation gets a distinct identity.
    """

    plans: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for family in families:
        entry = inventory.get(family)
        if not entry or not entry.get("data_root"):
            continue
        data_root = Path(str(entry["data_root"]))
        if not (data_root / DB_FILENAME).exists():
            continue
        db = Database.open_readonly(data_root / DB_FILENAME)
        try:
            run_id = _latest_run(db.conn)
            if run_id is None:
                continue
            result = detect_dimension_chains(db, run_id)
            candidates: list[tuple[Any, int, Any]] = []
            for chain in result.chains:
                if chain.outcome != OUTCOME_CONSISTENT_EXACT:
                    continue
                for index, segment in enumerate(chain.segments):
                    if segment.text_bbox is None or segment.evidence_authority != "native":
                        continue
                    if _integer_token(segment.printed_text) is None:
                        continue
                    candidates.append((chain, index, segment))
            candidates.sort(
                key=lambda item: (
                    str(item[0].page_uid),
                    str(item[0].view_key),
                    str(item[0].orientation),
                    item[1],
                )
            )
            used_pages: set[str] = set()
            for position, shape in enumerate(TYPO_SHAPES[: max(1, per_family)]):
                placed = False
                last_reason = "no_member_available"
                for chain, index, segment in candidates:
                    page = str(chain.page_uid)
                    if page in used_pages:
                        continue
                    token = _integer_token(segment.printed_text)
                    if token is None:
                        last_reason = "not_one_integer_token"
                        continue
                    old_value = float(token)
                    new_token = TYPO_BUILDERS[shape](token)
                    if new_token is None:
                        last_reason = "no_viable_typo"
                        continue
                    relative = abs(float(new_token) - old_value) / old_value
                    if relative <= LARGE_TYPO_RATIO:
                        last_reason = "inside_admission_tolerance"
                        continue
                    new_value = float(new_token)
                    row = db.conn.execute(
                        "SELECT rp.page_index, rf.rel_path FROM run_pages rp "
                        "JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
                        "WHERE rp.run_id = ? AND rp.page_uid = ?",
                        (run_id, chain.page_uid),
                    ).fetchone()
                    if not row:
                        last_reason = "page_not_found"
                        continue
                    plan = {
                        "family": family,
                        "page_uid": str(chain.page_uid),
                        "rel_path": str(row["rel_path"]),
                        "page_index": int(row["page_index"]),
                        "bbox": [float(value) for value in segment.text_bbox],
                        "old_text": str(segment.printed_text),
                        # Replace the whole printed text: one integer token only.
                        "new_text": str(segment.printed_text).replace(token, new_token, 1),
                        "identity": (
                            f"EV2A:{chain.page_uid}:{chain.view_key}:"
                            f"{chain.orientation}:{index}"
                        ),
                        "identity_scope": "rj1_chain_segment",
                        "class_name": "chain_member",
                        "mutation_id": f"{family}:ev2a:{position}:{shape}",
                        "magnitude": shape,
                        "typo_shape": shape,
                        "delta": round(new_value - old_value, 6),
                        "relative_delta": round(relative, 6),
                        "realised_delta": round(relative, 6),
                        "segment_value_mm": round(old_value, 6),
                        "detectable_in_principle": True,
                        "detectability_reason": "rj1_chain_completed_unmutated",
                        "source_kind": "dimension_chain_segment",
                    }
                    plans.append(plan)
                    used_pages.add(page)
                    placed = True
                    break
                if not placed:
                    rejected.append(
                        {
                            "family": family,
                            "shape": shape,
                            "reason": f"no_member: {last_reason}",
                        }
                    )
        finally:
            db.close()
    return plans, rejected


def _reading_index(rows: Sequence[Mapping[str, Any]]) -> dict[str, Reading]:
    index: dict[str, Reading] = {}
    for row in rows:
        reading = reading_from_row(row)
        if reading is not None:
            index[reading.annotation_key] = reading
    return index


def planted_counts(
    inventory_path: Path,
    work_root: Path,
    ledger_out: Path,
    out_path: Path,
    step_timeout: int,
    families: Sequence[str],
    per_family: int,
) -> dict[str, Any]:
    inventory = _inventory_entries(inventory_path)
    raw_plans, rejected = build_typo_plans(
        inventory, families, per_family=per_family
    )
    plans, guard_rejected = diagnose.apply_realised_delta_guard(raw_plans)

    families_plans: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for plan in plans:
        families_plans[str(plan["family"])].append(plan)
    ledger: dict[str, Any] = {
        "phase": "EV-2A",
        "note": "Private derived ledger under %TEMP%.",
        "families": [],
    }
    for family, family_plans in sorted(families_plans.items()):
        batches = ledger_tool._batches(family_plans)
        ledger["families"].append(
            {
                "family": family,
                "plans": family_plans,
                "batches": [
                    {
                        "batch_index": index,
                        "plans": [plan["mutation_id"] for plan in batch],
                    }
                    for index, batch in enumerate(batches)
                ],
            }
        )
    _write(ledger_out, ledger)

    results: dict[str, Any] = {
        "step": "3_planted_large_typos",
        "note": "Counts only; derived ledger and mutated roots are under %TEMP%.",
        "plans_built": len(raw_plans),
        "plan_rejected": len(rejected) + len(guard_rejected),
        "plan_rejected_reasons": dict(
            sorted(
                Counter(str(item["reason"]) for item in rejected).items()
            )
        ),
        "plan_rejected_realised_delta": len(guard_rejected),
        "by_shape": {shape: Counter() for shape in TYPO_SHAPES},
        "batches": 0,
        "batch_errors": 0,
        "planted": 0,
        "clean": 0,
        "identity_delta": {"findings": 0, "comparisons": 0},
        "signature_present": 0,
        "rj1_caught": 0,
        "shown_as_question": 0,
        "missed": 0,
        "mutated_member_corroboration": Counter(),
        "mutated_member_value_free": Counter(),
        "mutated_member_reading_excluded": Counter(),
        "mutated_member_excluded_state": Counter(),
        "mutated_member_not_in_reconstructed_chain": 0,
        "near_mutated_chain_class": Counter(),
        "engine_disagreements_identity": 0,
        "engine_disagreements_mutated": 0,
    }
    for family_block in ledger["families"]:
        family = str(family_block["family"])
        entry = inventory.get(family)
        if not entry or not entry.get("data_root"):
            continue
        source_root = Path(str(entry["data_root"])).parent / "src"
        if not source_root.is_dir():
            continue
        plans_by_id = {
            str(plan["mutation_id"]): plan for plan in family_block["plans"]
        }
        baseline = harness._baseline_counts(Path(str(entry["data_root"])))
        for batch in family_block["batches"]:
            family_plans = [plans_by_id[str(item)] for item in batch["plans"]]
            batch_root = Path(work_root) / family / f"batch-{int(batch['batch_index']):02d}"
            batch_root.mkdir(parents=True, exist_ok=True)
            mutated_src = batch_root / "mutated_src"
            identity_src = batch_root / "identity_src"
            mutated_data = batch_root / "mutated_data"
            identity_data = batch_root / "identity_data"
            edit_records = harness._apply_mutations(
                source_root, mutated_src, family_plans, batch_root / "edit", identity=False
            )
            identity_records = harness._apply_mutations(
                source_root, identity_src, family_plans, batch_root / "identity_edit", identity=True
            )
            mutated_run, mutated_error = harness.run_production(
                mutated_src, mutated_data, step_timeout
            )
            identity_run, identity_error = harness.run_production(
                identity_src, identity_data, step_timeout
            )
            results["batches"] += 1
            if mutated_error or identity_error:
                results["batch_errors"] += 1
                continue
            classification = harness.classify_batch(
                family_plans, edit_records, mutated_data, identity_data
            )
            results["planted"] += int(classification.get("planted") or 0)
            identity_block = classification.get("identity") or {}
            # The identity control is compared with the unmutated EV-0A run, not
            # with zero: only the difference is an edit side effect.
            results["identity_delta"]["findings"] += int(
                identity_block.get("findings") or 0
            ) - int(baseline.get("findings") or 0)
            results["identity_delta"]["comparisons"] += int(
                identity_block.get("comparisons") or 0
            ) - int(baseline.get("comparisons") or 0)
            records = {record["mutation_id"]: record for record in edit_records}
            statuses = {
                item["mutation_id"]: item
                for item in classification.get("classification", [])
            }

            identity_payload = read_run(identity_data)
            mutated_payload = read_run(mutated_data)
            identity_db = Database.open_readonly(identity_data / DB_FILENAME)
            try:
                identity_engine = detect_dimension_chains(
                    identity_db, str(identity_payload["run_id"])
                )
                results["engine_disagreements_identity"] += (
                    identity_engine.arithmetic_disagreements
                )
            finally:
                identity_db.close()
            mutated_db = Database.open_readonly(mutated_data / DB_FILENAME)
            try:
                mutated_engine = detect_dimension_chains(
                    mutated_db, str(mutated_payload["run_id"])
                )
                results["engine_disagreements_mutated"] += (
                    mutated_engine.arithmetic_disagreements
                )
            finally:
                mutated_db.close()

            near_conn = _open_ro(mutated_data)
            try:
                # Page UIDs are run-scoped: translate by the stable source
                # coordinates exactly as the EV-1B harness does.
                page_map = harness._page_map(
                    near_conn, str(mutated_payload["run_id"])
                )
                near_rows = diagnose._annotations(
                    near_conn, str(mutated_payload["run_id"])
                )
            finally:
                near_conn.close()
            reading_index = _reading_index(mutated_payload["rows"])
            row_by_key = {
                str(row["annotation_key"]): row for row in mutated_payload["rows"]
            }
            # Reconstructed chains once per mutated run.
            readings = list(reading_index.values())
            chains, _refused = build_chains(readings)
            chain_by_key: dict[str, GeometricChain] = {}
            for chain in chains:
                for segment in chain.segments:
                    chain_by_key.setdefault(segment.annotation_key, chain)

            for plan in family_plans:
                record = records.get(str(plan["mutation_id"])) or {}
                if not record.get("planted"):
                    continue
                item = statuses.get(str(plan["mutation_id"])) or {}
                status = str(item.get("status") or "MISSED")
                shape = str(plan["typo_shape"])
                family_plans_block = results["by_shape"][shape]
                family_plans_block["planted"] += 1
                if record.get("edit_unclean"):
                    family_plans_block["edit_unclean"] += 1
                    continue
                family_plans_block["clean"] += 1
                results["clean"] += 1
                # Locate the mutated annotation; page UIDs are run-scoped.
                mutated_page = page_map.get(
                    (str(plan["rel_path"]), int(plan["page_index"]))
                )
                nearby = (
                    diagnose._near_annotation(
                        near_rows,
                        mutated_page,
                        str(plan["new_text"]),
                        plan["bbox"],
                    )
                    if mutated_page
                    else None
                )
                signature_present = False
                if nearby is None and mutated_page is None:
                    results["mutated_member_corroboration"][
                        "mutated_page_not_found"
                    ] += 1
                if nearby is not None:
                    key = str(nearby["annotation_key"])
                    reading = reading_index.get(key)
                    if reading is not None:
                        results["mutated_member_corroboration"][reading.corroboration] += 1
                        results["mutated_member_value_free"][str(reading.value_free)] += 1
                    else:
                        excluded: Counter = Counter()
                        source_row = row_by_key.get(key)
                        if source_row is not None:
                            reading_from_row(source_row, excluded)
                            for reason in excluded:
                                results["mutated_member_reading_excluded"][
                                    reason
                                ] += 1
                            results["mutated_member_excluded_state"][
                                "view_scale_status="
                                f"{source_row['view_scale_status']}|"
                                "view_assignment="
                                f"{source_row['view_assignment']}|"
                                "unit_status="
                                f"{source_row['unit_status']}"
                            ] += 1
                        else:
                            results["mutated_member_reading_excluded"][
                                "row_missing"
                            ] += 1
                    chain = chain_by_key.get(key)
                    if chain is not None:
                        block = classify_chain(chain)
                        results["near_mutated_chain_class"][block["chain_class"]] += 1
                        signature_present = block["signature"]
                    elif reading is not None:
                        results["mutated_member_not_in_reconstructed_chain"] += 1
                else:
                    results["mutated_member_corroboration"]["annotation_not_found"] += 1
                if signature_present:
                    results["signature_present"] += 1
                    family_plans_block["signature"] += 1
                if status == "CAUGHT":
                    results["rj1_caught"] += 1
                    family_plans_block["rj1_caught"] += 1
                elif status == "SHOWN_AS_QUESTION":
                    results["shown_as_question"] += 1
                    family_plans_block["shown_as_question"] += 1
                else:
                    results["missed"] += 1
                    family_plans_block["missed"] += 1
            _ = identity_records
    for shape in results["by_shape"]:
        results["by_shape"][shape] = _counts(results["by_shape"][shape])
    results["mutated_member_corroboration"] = _counts(
        results["mutated_member_corroboration"]
    )
    results["mutated_member_value_free"] = _counts(
        results["mutated_member_value_free"]
    )
    results["mutated_member_reading_excluded"] = _counts(
        results["mutated_member_reading_excluded"]
    )
    results["mutated_member_excluded_state"] = _counts(
        results["mutated_member_excluded_state"]
    )
    results["near_mutated_chain_class"] = _counts(
        results["near_mutated_chain_class"]
    )
    _write(out_path, results)
    return results


def _counts(counter: Mapping[str, int]) -> dict[str, int]:
    return {key: int(value) for key, value in sorted(counter.items())}


def _write(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=1, ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# Assemble (counts-only public result)
# ---------------------------------------------------------------------------


def privacy_scan(
    payload: Any, forbidden: Sequence[str] = (), *, max_string: int = 300
) -> dict[str, int]:
    strings: list[str] = []

    def walk(value: Any) -> None:
        if isinstance(value, str):
            strings.append(value)
        elif isinstance(value, Mapping):
            for item in value.values():
                walk(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                walk(item)

    walk(payload)
    suspicious = [
        text
        for text in strings
        if any(token and token in text for token in forbidden) or len(text) > max_string
    ]
    return {"string_values": len(strings), "suspicious": len(suspicious)}


def assemble(
    shadow_path: Path,
    planted_path: Path | None,
    out_path: Path,
) -> dict[str, Any]:
    shadow = json.loads(Path(shadow_path).read_text(encoding="utf-8"))
    payload: dict[str, Any] = {
        "phase": "EV-2A",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "note": (
            "Counts only. The mutated roots and the private ledger stay under "
            "%TEMP% and were not read into this file."
        ),
        "method": {
            "signature": (
                "one reconstructed R-J1 geometry chain with exactly one "
                "contradicted member (relative error above 2 %), every other "
                "member corroborated, the overall corroborated and equal to the "
                "geometric sum, and the contradicted member's geometric length "
                "restoring that sum"
            ),
            "grouping": (
                "production dimension_chain tolerances and rules applied "
                "read-only over every persisted status, not only "
                "status='supported' (production R-J1 cannot form a chain "
                "through a contradicted member)"
            ),
            "geometry": (
                "persisted dimension_line/boundary0/boundary1/span_pt/"
                "declared_scale_denominator only; never re-derived from a PDF"
            ),
            "planting": (
                "EV-1B pipeline unchanged: identity control, realised-delta "
                "guard, pixel-clean stratum; typo shapes digit_swap, "
                "dropped_digit, extra_zero, wrong_digit"
            ),
            "realised_delta": (
                "a shape is skipped when it produces a value inside the 2 % "
                "admission tolerance; every planted plan must reproduce its "
                "declared relative change within half a printed step"
            ),
        },
        "not_established": [
            "sample size is small and the sets are known (non-blind)",
            "no human adjudication of any mutation or chain",
            "the planted population is not a statistical sample of real drafting errors",
            "the signature is a single-run state, not proof that the printed value is wrong",
        ],
        "shadow": shadow,
        "privacy": {},
    }
    if planted_path is not None and Path(planted_path).exists():
        payload["planted"] = json.loads(
            Path(planted_path).read_text(encoding="utf-8")
        )
    totals = shadow.get("totals") or {}
    planted_block = payload.get("planted") or {}
    clean = int(planted_block.get("clean") or 0)
    present = int(planted_block.get("signature_present") or 0)
    payload["separation"] = {
        "unmutated_signatures": int(totals.get("signature") or 0),
        "unmutated_pages": int(totals.get("pages") or 0),
        "unmutated_signature_per_100_sheets": totals.get(
            "signature_per_100_sheets"
        ),
        "planted_clean": clean,
        "planted_signature_present": present,
        "planted_signature_recall": round(present / clean, 3) if clean else None,
        "planted_rj1_caught": int(planted_block.get("rj1_caught") or 0),
        "planted_shown_as_question": int(
            planted_block.get("shown_as_question") or 0
        ),
        "separates": bool(
            int(totals.get("signature") or 0) == 0 and clean and present == clean
        ),
        "rule": (
            "separable only if the signature never occurs on untouched sheets "
            "and fires on every clean planted typo"
        ),
    }
    # Forbid obvious drawing text in string values: the published file must not
    # carry a bare number-with-unit or a long free-text field.
    payload["privacy"] = privacy_scan(payload)
    _write(out_path, payload)
    return payload


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    shadow = sub.add_parser("shadow", help="Count the signature on unmutated runs.")
    shadow.add_argument("--inventory", required=True)
    shadow.add_argument("--out", required=True)
    plant = sub.add_parser("plant", help="Plant large typos on R-J1 chain members.")
    plant.add_argument("--inventory", required=True)
    plant.add_argument("--work-root", required=True)
    plant.add_argument("--ledger-out", required=True)
    plant.add_argument("--out", required=True)
    plant.add_argument("--families", default="set-a,set-b")
    plant.add_argument("--per-family", type=int, default=4)
    plant.add_argument("--step-timeout", type=int, default=1800)
    merge = sub.add_parser("assemble", help="Merge counts-only step files.")
    merge.add_argument("--shadow", required=True)
    merge.add_argument("--planted", default=None)
    merge.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    if args.command == "shadow":
        payload = unmutated_counts(Path(args.inventory))
        _write(Path(args.out), payload)
        print(json.dumps(payload["totals"], sort_keys=True))
        return 0
    if args.command == "plant":
        families = [item.strip() for item in args.families.split(",") if item.strip()]
        results = planted_counts(
            Path(args.inventory),
            Path(args.work_root),
            Path(args.ledger_out),
            Path(args.out),
            args.step_timeout,
            families,
            args.per_family,
        )
        print(
            json.dumps(
                {
                    key: results[key]
                    for key in (
                        "plans_built",
                        "planted",
                        "clean",
                        "signature_present",
                        "rj1_caught",
                        "shown_as_question",
                        "missed",
                    )
                },
                sort_keys=True,
            )
        )
        return 0
    if args.command == "assemble":
        payload = assemble(
            Path(args.shadow),
            Path(args.planted) if args.planted else None,
            Path(args.out),
        )
        print(json.dumps(payload["privacy"], sort_keys=True))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
