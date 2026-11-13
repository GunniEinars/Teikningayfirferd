"""EV-6A: where do printed dimensions stop being checkable? (read-only funnel)

The dimension checks (R-J1 chain sum, R-J7 chain-member contradiction, R-I1
duplicate extent, type-level comparison) are the product's main engineering
value, but they apply to only a small share of printed dimensions. This phase
measures the funnel, read-only and counts only: every persisted dimension
annotation of the 10 native families is assigned to exactly ONE first-failing
stage in a fixed order, and the losses are sized, ranked and characterised
from persisted rows. Nothing is written to any database and no production
code, schema, rule, flag or user-visible output changes.

Stages (fixed order, each annotation exactly once):

1. ``not_a_linear_dimension``     kind is not ``linear_dimension``
2. ``unit_not_millimetre_or_unresolved``
3. ``no_resolved_view``           assignment unresolved or no view key
4. ``no_explicit_declared_scale``
5. ``no_usable_extension_line_pair``  (``ev2d.ends_extent``, value-free)
6. ``not_corroborated``           ``measurement_corroboration != corroborated``
7. ``not_in_qualified_chain``     corroborated, not in a reconstructed R-J1 chain
8. ``qualified_chain``            corroborated and in a qualified chain

The stage decisions reuse the EV-2A/EV-2D/EV-4A/EV-4B helpers and the
production chain-grouping functions (``ev2a.build_chains`` plus its own
``_cluster_by_line``/``_line_segments``/``_contiguous_runs`` decisions). The
only value comparison is the corroboration stage, which is allowed to compare
the printed value to the declared scale (the same comparison EV-4A/EV-4B used).

Data: the EV-0A disposable roots named by ``snapshots/ev0/inventory.json``;
every SQLite connection is ``mode=ro``. Privacy: stdout prints counts and class
names only. The private locator (page file names, boxes and identifiers) is
written under ``%TEMP%\\kilo\\ev6a\\`` and is not read back. The published JSON
carries family codes, counts, class names and buckets only.
"""

from __future__ import annotations

import argparse
import json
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

import ev2a_chain_contradiction as ev2a  # noqa: E402
import ev2c_recover_drift as ev2c  # noqa: E402
import ev2d_termination_extent as ev2d  # noqa: E402
import ev4a_view_scale as ev4a  # noqa: E402
import ev4b_scale_attribution as ev4b  # noqa: E402

PHASE = "EV-6A"
MM_UNIT_STATUSES = ev2a._MM_UNIT_STATUSES
UNRESOLVED_VIEW_ASSIGNMENTS = ev2a._UNRESOLVED_VIEW_ASSIGNMENTS

# Fixed stage names, published exactly.
STAGE_NOT_LINEAR = "not_a_linear_dimension"
STAGE_UNIT = "unit_not_millimetre_or_unresolved"
STAGE_NO_VIEW = "no_resolved_view"
STAGE_NO_SCALE = "no_explicit_declared_scale"
STAGE_NO_ENDS = "no_usable_extension_line_pair"
STAGE_NOT_CORROBORATED = "not_corroborated"
STAGE_NOT_IN_CHAIN = "not_in_qualified_chain"
STAGE_CHAIN = "qualified_chain"
#: Internal marker only: corroborated, to be resolved by the chain pass.
STAGE_PRE_CHAIN = "corroborated_pre_chain"
STAGES = (
    STAGE_NOT_LINEAR,
    STAGE_UNIT,
    STAGE_NO_VIEW,
    STAGE_NO_SCALE,
    STAGE_NO_ENDS,
    STAGE_NOT_CORROBORATED,
    STAGE_NOT_IN_CHAIN,
    STAGE_CHAIN,
)

# Sub-reasons (published class names).
SUB_OTHER_KIND = "other_annotation_kind"
SUB_UNCLASSIFIED = "unclassified_numeric_annotation"
SUB_UNIT_UNRESOLVED = "unit_unresolved"
SUB_UNIT_STATUS_NOT_MM = "unit_status_not_millimetre"
SUB_UNIT_PRINTED_NOT_MM = "printed_unit_not_millimetre"
SUB_VIEW_ASSIGNMENT_UNRESOLVED = "view_assignment_unresolved"
SUB_VIEW_KEY_MISSING = "view_key_missing"
SCALE_SUB_PREFIX = "scale_status_"
SUB_TERMINATIONS_MISSING = "terminations_missing"
SUB_ONE_END_ONLY = "one_end_only"
SUB_ARROW_ONLY = "arrow_only_no_extension_line"
SUB_PAIR_NOT_PARALLEL = "pair_not_parallel"
SUB_DEGENERATE_PAIR = "degenerate_pair"
SUB_ENDS_UNUSABLE_OTHER = "ends_unusable_other"
SUB_CORR_DECLARED = "agrees_at_declared_not_independently_established"
SUB_CORR_ANOTHER = "agrees_at_another_declaration"
SUB_CORR_VIEW_MIXED = "view_mixed"
SUB_CORR_NONE = "agrees_at_none"
SUB_CHAIN_NOT_SUPPORTED = "corroborated_but_not_production_supported"
SUB_CHAIN_NO_PLAUSIBLE = "no_plausible_dimension_line"
SUB_CHAIN_SINGLE_MEMBER = "single_member_run_not_a_chain"
SUB_CHAIN_NO_OVERALL = ev2a.REFUSAL_NO_OVERALL
SUB_CHAIN_OVERLAP = ev2a.REFUSAL_OVERLAP
SUB_CHAIN_AMBIGUOUS_OVERALL = ev2a.REFUSAL_AMBIGUOUS_OVERALL
SUB_CHAIN_COMPETING = ev2a.REFUSAL_COMPETING_CHAIN
SUB_CHAIN_SAME_EXTENT_CONFLICT = ev2a.REFUSAL_SAME_EXTENT_CONFLICT
SUB_CHAIN_DUPLICATE = "duplicate_extent_of_qualified_chain"
SUB_CHAIN_OTHER = "chain_membership_not_established"


# ---------------------------------------------------------------------------
# Pure classification helpers (unit-tested)
# ---------------------------------------------------------------------------


def unit_sub_reason(row: Mapping[str, Any]) -> str:
    """The production unit gate, split into published classes."""

    status = str(row.get("unit_status") or "")
    if status == "unresolved":
        return SUB_UNIT_UNRESOLVED
    if status not in MM_UNIT_STATUSES:
        return SUB_UNIT_STATUS_NOT_MM
    if str(row.get("printed_unit") or "") not in ("", "mm"):
        return SUB_UNIT_PRINTED_NOT_MM
    return ""


def view_sub_reason(row: Mapping[str, Any]) -> str:
    if str(row.get("view_assignment") or "") in UNRESOLVED_VIEW_ASSIGNMENTS:
        return SUB_VIEW_ASSIGNMENT_UNRESOLVED
    if not str(row.get("view_key") or ""):
        return SUB_VIEW_KEY_MISSING
    return ""


def ends_sub_reason(row: Mapping[str, Any]) -> tuple[bool, str]:
    """``(usable, sub_reason)`` for the persisted extension-line pair.

    The decision is ``ev2d.ends_extent_with_reason``; only the published
    sub-class is derived here (missing pair / one end / ticks / skew / zero).
    """

    extent, reason = ev2d.ends_extent_with_reason(row)
    if extent is not None:
        return True, ""
    term = ev2a._object(row.get("termination_json"))
    ends = term.get("ends")
    if reason == ev2d.ENDS_MISSING:
        if not term:
            return False, SUB_TERMINATIONS_MISSING
        if not isinstance(ends, list):
            return False, SUB_TERMINATIONS_MISSING
        if len(ends) == 1:
            return False, SUB_ONE_END_ONLY
        return False, SUB_TERMINATIONS_MISSING
    if reason == ev2d.ENDS_NOT_TWO_EXTENSION_LINES:
        return False, SUB_ARROW_ONLY
    if reason == ev2d.ENDS_NOT_PERPENDICULAR:
        return False, SUB_PAIR_NOT_PARALLEL
    if reason == ev2d.ENDS_ZERO_SPAN:
        return False, SUB_DEGENERATE_PAIR
    return False, SUB_ENDS_UNUSABLE_OTHER


def corroboration_sub_reason(
    row: Mapping[str, Any],
    extent: tuple[float, float],
    declarations: Sequence[ev4b.Declaration],
    view_has_declared_agreement: bool,
) -> str:
    """Why a reading is not corroborated (EV-4B's buckets).

    ``declarations`` are the persisted declarations of the same page, as
    EV-4B read them (view declarations plus explicitly excluded title-block and
    scale-bar tokens). The printed value is compared to a scale only here.
    """

    try:
        scale = int(row.get("declared_scale_denominator"))
    except (TypeError, ValueError):
        scale = 0
    span_pt = float(extent[1]) - float(extent[0])
    implied = ev4b.implied_reading_denominator(
        float(row.get("printed_value") or 0.0), span_pt
    )
    declared_ok = bool(scale > 0 and ev4b.agrees_at_denominator(implied, scale))
    alternative_ok = any(
        item.denominator != scale
        and ev4b.agrees_at_denominator(implied, item.denominator)
        for item in declarations
    )
    if declared_ok:
        # The number agrees with the declared scale; the reading fails the
        # independent-extent gate, not the arithmetic. EV-4B's declared-only.
        return SUB_CORR_DECLARED
    if alternative_ok:
        return SUB_CORR_ANOTHER
    if view_has_declared_agreement:
        return SUB_CORR_VIEW_MIXED
    return SUB_CORR_NONE


def classify_annotation(
    row: Mapping[str, Any],
    declarations: Sequence[ev4b.Declaration] = (),
    view_has_declared_agreement: bool = False,
) -> tuple[str, str]:
    """Assign one annotation to its first-failing stage, in the fixed order."""

    kind = str(row.get("annotation_kind") or "")
    if kind != "linear_dimension":
        if kind == "unclassified_numeric_annotation":
            return STAGE_NOT_LINEAR, SUB_UNCLASSIFIED
        return STAGE_NOT_LINEAR, SUB_OTHER_KIND
    sub = unit_sub_reason(row)
    if sub:
        return STAGE_UNIT, sub
    sub = view_sub_reason(row)
    if sub:
        return STAGE_NO_VIEW, sub
    scale_status = str(row.get("view_scale_status") or "")
    if scale_status != "explicit":
        return STAGE_NO_SCALE, SCALE_SUB_PREFIX + (scale_status or "unresolved")
    usable, sub = ends_sub_reason(row)
    if not usable:
        return STAGE_NO_ENDS, sub
    corroboration = str(
        ev2a._object(
            ev2a._object(row.get("evidence_json")).get("measurement_corroboration")
        ).get("status")
        or "absent"
    )
    if corroboration != "corroborated":
        extent = ev2d.ends_extent(row)
        assert extent is not None
        return STAGE_NOT_CORROBORATED, corroboration_sub_reason(
            row, extent, declarations, view_has_declared_agreement
        )
    return STAGE_PRE_CHAIN, ""


# ---------------------------------------------------------------------------
# Chain attribution (production grouping decisions, per-reading reasons)
# ---------------------------------------------------------------------------


@dataclass
class ChainAttribution:
    chains: list[ev2a.GeometricChain]
    members: set[str]
    reasons: dict[str, str]
    duplicate_keys: set[str]


def attribute_chains(readings: Sequence[ev2a.Reading]) -> ChainAttribution:
    """Replay the production grouping and give every non-member one reason.

    ``ev2a.build_chains`` is the authoritative chain set. The replay below uses
    the same private helpers (``_cluster_by_line``, ``_line_segments``,
    ``_contiguous_runs``) to attribute a reason to every reading that is not a
    member, including readings collapsed as duplicate extents.
    """

    groups: dict[tuple[Any, ...], list[ev2a.Reading]] = defaultdict(list)
    for reading in readings:
        groups[
            (reading.page_uid, reading.view_key, reading.orientation, reading.scale)
        ].append(reading)

    reasons: dict[str, str] = {}
    candidates: list[
        tuple[
            tuple[Any, ...],
            ev2a.GeometricChain,
            dict[str, list[ev2a.Reading]],
        ]
    ] = []
    for group_key, items in sorted(groups.items(), key=lambda pair: repr(pair[0])):
        for cluster in ev2a._cluster_by_line(items):
            buckets: dict[tuple[float, float], list[ev2a.Reading]] = defaultdict(list)
            for reading in cluster:
                buckets[(round(reading.low, 2), round(reading.high, 2))].append(reading)
            segments, refusal = ev2a._line_segments(cluster)
            if refusal is not None:
                for reading in cluster:
                    reasons[reading.annotation_key] = refusal
                continue
            assert segments is not None
            members_of: dict[str, list[ev2a.Reading]] = {}
            for segment in segments:
                members_of[segment.annotation_key] = buckets[
                    (round(segment.low, 2), round(segment.high, 2))
                ]

            def stamp(segs: Iterable[ev2a.Reading], reason: str) -> None:
                for segment in segs:
                    for member in members_of[segment.annotation_key]:
                        reasons[member.annotation_key] = reason

            runs, refusal = ev2a._contiguous_runs(segments)
            if refusal is not None:
                stamp(segments, refusal)
                continue
            assert runs is not None
            chain_line = cluster[0].line
            for run in runs:
                if len(run.segments) < ev2a.MIN_CHAIN_SEGMENTS:
                    stamp(run.segments, SUB_CHAIN_SINGLE_MEMBER)
                    continue
                overalls = [
                    reading
                    for reading in items
                    if abs(reading.line - chain_line) > ev2a.LINE_TOLERANCE_PT
                    and abs(reading.low - run.start)
                    <= ev2a.OVERALL_ENDPOINT_TOLERANCE_PT
                    and abs(reading.high - run.end)
                    <= ev2a.OVERALL_ENDPOINT_TOLERANCE_PT
                ]
                if not overalls:
                    stamp(run.segments, SUB_CHAIN_NO_OVERALL)
                    continue
                if len({round(item.printed_value, 3) for item in overalls}) > 1:
                    stamp(run.segments, SUB_CHAIN_AMBIGUOUS_OVERALL)
                    continue
                overall = sorted(
                    overalls, key=lambda item: (item.line, item.annotation_key)
                )[0]
                chain = ev2a.GeometricChain(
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
                extent_key = (
                    chain.page_uid,
                    chain.view_key,
                    chain.orientation,
                    chain.scale,
                    round(chain.start, 2),
                    round(chain.end, 2),
                )
                candidates.append((extent_key, chain, members_of))

    by_extent: dict[
        tuple[Any, ...],
        list[tuple[ev2a.GeometricChain, dict[str, list[ev2a.Reading]]]],
    ] = defaultdict(list)
    for extent_key, chain, members_of in candidates:
        by_extent[extent_key].append((chain, members_of))

    authoritative, _refusals = ev2a.build_chains(list(readings))
    members: set[str] = set()
    for chain in authoritative:
        for reading in list(chain.segments) + [chain.overall]:
            members.add(reading.annotation_key)

    duplicate_keys: set[str] = set()
    for _extent_key, group in sorted(by_extent.items(), key=lambda pair: repr(pair[0])):
        signatures = {chain.signature for chain, _ in group}
        if len(signatures) > 1:
            for chain, members_of in group:
                for reading in list(chain.segments) + [chain.overall]:
                    for member in members_of.get(reading.annotation_key, [reading]):
                        if member.annotation_key not in members:
                            reasons[member.annotation_key] = SUB_CHAIN_COMPETING
            continue
        chosen, _ = sorted(
            group,
            key=lambda pair: (
                pair[0].chain_line,
                pair[0].overall.line,
                pair[0].overall.annotation_key,
            ),
        )[0]
        for chain, members_of in group:
            if chain is not chosen:
                for reading in list(chain.segments) + [chain.overall]:
                    for member in members_of.get(reading.annotation_key, [reading]):
                        if member.annotation_key not in members:
                            duplicate_keys.add(member.annotation_key)
                            reasons[member.annotation_key] = SUB_CHAIN_DUPLICATE
                continue
            # Duplicate annotations collapsed into a chosen member's extent.
            for reading in list(chain.segments) + [chain.overall]:
                for member in members_of.get(reading.annotation_key, [reading]):
                    if member.annotation_key not in members:
                        duplicate_keys.add(member.annotation_key)
                        reasons[member.annotation_key] = SUB_CHAIN_DUPLICATE

    # Every non-member must carry exactly one reason.
    for reading in readings:
        if reading.annotation_key in members:
            reasons.pop(reading.annotation_key, None)
            continue
        reasons.setdefault(reading.annotation_key, SUB_CHAIN_OTHER)

    return ChainAttribution(
        chains=authoritative,
        members=members,
        reasons=reasons,
        duplicate_keys=duplicate_keys,
    )


def build_counterfactual_reading(row: Mapping[str, Any]) -> ev2a.Reading | None:
    """A chain-eligible reading from persisted geometry, value-free fields only.

    Used only for the phase's upper bound: the annotation is assumed to become
    corroborated and chain-eligible; the persisted selected boundaries,
    dimension line and span are used unchanged.
    """

    low = ev2a._as_float(row.get("boundary0"))
    high = ev2a._as_float(row.get("boundary1"))
    line = ev2a._as_float(row.get("dimension_line"))
    span = ev2a._as_float(row.get("span_pt"))
    try:
        scale = int(row.get("declared_scale_denominator"))
    except (TypeError, ValueError):
        scale = 0
    if low is None or high is None or line is None or span is None:
        return None
    if scale <= 0 or high <= low or span <= 0:
        return None
    return ev2a.Reading(
        annotation_key=str(row.get("annotation_key") or ""),
        page_uid=str(row.get("page_uid") or ""),
        view_key=str(row.get("view_key") or ""),
        orientation=str(row.get("orientation") or ""),
        scale=scale,
        printed_text=str(row.get("printed_text") or ""),
        printed_value=float(ev2a._as_float(row.get("printed_value")) or 0.0),
        low=low,
        high=high,
        line=line,
        span_pt=span,
        status=str(row.get("status") or ""),
        corroboration="corroborated",
        relative_error=None,
        value_free=True,
        plausible_count=1,
        terminations=2,
        text_bbox=ev2a._bbox(row.get("text_bbox_json")),
    )


# ---------------------------------------------------------------------------
# Persisted-row reading (read-only)
# ---------------------------------------------------------------------------


@dataclass
class FamilyData:
    family: str
    available: bool
    annotations: int = 0
    pages: int = 0
    rows: list[dict[str, Any]] | None = None
    declarations: dict[str, list[ev4b.Declaration]] | None = None
    page_locations: dict[str, tuple[str, int]] | None = None
    view_totals: dict[tuple[str, str], int] | None = None
    page_has_corroborated: dict[str, bool] | None = None


def load_family(family: str, entry: Mapping[str, Any]) -> FamilyData:
    root = ev4b.load_family(Path(str(entry["data_root"])))
    if not root.available or root.rows is None:
        return FamilyData(family=family, available=False)
    view_totals: Counter = Counter()
    page_has_corroborated: dict[str, bool] = defaultdict(bool)
    for row in root.rows:
        page = str(row.get("page_uid") or "")
        view_key = str(row.get("view_key") or "")
        if view_key:
            view_totals[(page, view_key)] += 1
        evidence = ev2a._object(row.get("evidence_json"))
        if (
            str(
                ev2a._object(evidence.get("measurement_corroboration")).get("status")
                or ""
            )
            == "corroborated"
        ):
            page_has_corroborated[page] = True
    return FamilyData(
        family=family,
        available=True,
        annotations=len(root.rows),
        pages=root.pages,
        rows=root.rows,
        declarations=root.declarations or {},
        page_locations=root.page_locations or {},
        view_totals=dict(view_totals),
        page_has_corroborated=dict(page_has_corroborated),
    )


# ---------------------------------------------------------------------------
# Funnel
# ---------------------------------------------------------------------------


def _ppm(count: int, total: int) -> int:
    if total <= 0:
        return 0
    return int(round(1000000.0 * float(count) / float(total)))


@dataclass
class FamilyFunnel:
    family: str
    available: bool
    annotations: int
    stages: Counter
    sub_reasons: Counter
    inputs: Counter
    characteristics: dict[tuple[str, str], Counter]
    chains: int
    eligible_readings: list[ev2a.Reading]
    all_rows: list[dict[str, Any]]
    counterfactual_rows: list[dict[str, Any]]
    locator_candidates: list[dict[str, Any]]


def _view_agreement(rows: Sequence[Mapping[str, Any]]) -> Counter:
    """Rows with a usable pair whose number agrees with the declared scale."""

    agreement: Counter = Counter()
    for row in rows:
        if str(row.get("annotation_kind") or "") != "linear_dimension":
            continue
        if unit_sub_reason(row) or view_sub_reason(row):
            continue
        if str(row.get("view_scale_status") or "") != "explicit":
            continue
        extent = ev2d.ends_extent(row)
        if extent is None:
            continue
        try:
            scale = int(row.get("declared_scale_denominator"))
        except (TypeError, ValueError):
            scale = 0
        implied = ev4b.implied_reading_denominator(
            float(row.get("printed_value") or 0.0), extent[1] - extent[0]
        )
        if scale > 0 and ev4b.agrees_at_denominator(implied, scale):
            agreement[
                (
                    str(row.get("page_uid") or ""),
                    str(row.get("view_key") or ""),
                    scale,
                )
            ] += 1
    return agreement


@dataclass
class ResolvedFunnel:
    results: dict[str, tuple[str, str]]
    attribution: ChainAttribution
    eligible: list[ev2a.Reading]


def resolve_funnel(
    rows: Sequence[Mapping[str, Any]],
    declarations: Mapping[str, Sequence[ev4b.Declaration]],
    view_agreement: Mapping[tuple[str, str, int], int],
) -> ResolvedFunnel:
    """Classify every row and resolve corroborated rows into the chain stage.

    Shared by the census and the unit tests; the only row reads are the
    persisted fields the production gates use.
    """

    results: dict[str, tuple[str, str]] = {}
    row_by_key: dict[str, Mapping[str, Any]] = {}
    for row in rows:
        key = str(row.get("annotation_key") or "")
        page = str(row.get("page_uid") or "")
        view_key = str(row.get("view_key") or "")
        try:
            scale = int(row.get("declared_scale_denominator"))
        except (TypeError, ValueError):
            scale = 0
        results[key] = classify_annotation(
            row,
            declarations.get(page, ()),
            view_agreement.get((page, view_key, scale), 0) > 0,
        )
        row_by_key[key] = row

    corroborated_keys = [
        key for key, (stage, _sub) in results.items() if stage == STAGE_PRE_CHAIN
    ]
    eligible: list[ev2a.Reading] = []
    not_supported: list[str] = []
    no_plausible: list[str] = []
    for key in corroborated_keys:
        row = row_by_key[key]
        if str(row.get("status") or "") != "supported" or not int(
            row.get("scale_agreement") or 0
        ):
            not_supported.append(key)
            continue
        reading = ev2a.reading_from_row(row)
        if reading is None:
            no_plausible.append(key)
            continue
        eligible.append(reading)

    attribution = attribute_chains(eligible)
    for key in not_supported:
        results[key] = (STAGE_NOT_IN_CHAIN, SUB_CHAIN_NOT_SUPPORTED)
    for key in no_plausible:
        results[key] = (STAGE_NOT_IN_CHAIN, SUB_CHAIN_NO_PLAUSIBLE)
    for reading in eligible:
        if reading.annotation_key in attribution.members:
            results[reading.annotation_key] = (STAGE_CHAIN, "")
        else:
            results[reading.annotation_key] = (
                STAGE_NOT_IN_CHAIN,
                attribution.reasons.get(reading.annotation_key, SUB_CHAIN_OTHER),
            )
    return ResolvedFunnel(results=results, attribution=attribution, eligible=eligible)


def funnel_family(
    data: FamilyData,
    counterfactual_sub_reason: str,
) -> FamilyFunnel:
    stages: Counter = Counter()
    sub_reasons: Counter = Counter()
    inputs: Counter = Counter()
    characteristics: dict[tuple[str, str], Counter] = defaultdict(Counter)
    rows = data.rows or []
    declarations = data.declarations or {}
    view_agreement = _view_agreement(rows)
    resolved = resolve_funnel(rows, declarations, view_agreement)
    results = resolved.results
    row_by_key = {str(row.get("annotation_key") or ""): row for row in rows}

    stage_counts: Counter = Counter()
    for stage, _sub in results.values():
        stage_counts[stage] += 1

    # Inputs: the population that enters each stage.
    running = len(rows)
    for stage in STAGES:
        inputs[stage] = running
        if stage in (STAGE_NOT_IN_CHAIN, STAGE_CHAIN):
            continue
        running -= stage_counts.get(stage, 0)
    inputs[STAGE_CHAIN] = int(stage_counts.get(STAGE_NOT_IN_CHAIN, 0)) + int(
        stage_counts.get(STAGE_CHAIN, 0)
    )

    counterfactual_rows: list[dict[str, Any]] = []
    locator_candidates: list[dict[str, Any]] = []
    for key, (stage, sub) in results.items():
        row = row_by_key[key]
        if stage == STAGE_PRE_CHAIN:  # defensive; unreachable
            stage, sub = STAGE_NOT_IN_CHAIN, SUB_CHAIN_OTHER
        stages[stage] += 1
        if stage != STAGE_CHAIN:
            sub_reasons[f"{stage}.{sub}"] += 1
        if sub == counterfactual_sub_reason and stage != STAGE_CHAIN:
            counterfactual_rows.append(dict(row))
        if stage == STAGE_NO_ENDS:
            location = (data.page_locations or {}).get(str(row.get("page_uid") or ""))
            locator_candidates.append(
                {
                    "annotation_key": key,
                    "sub_reason": sub,
                    "family": data.family,
                    "rel_path": location[0] if location else None,
                    "page_index": location[1] if location else None,
                    "page_uid": str(row.get("page_uid") or ""),
                    "view_key": str(row.get("view_key") or ""),
                    "text_bbox": ev2a._bbox(row.get("text_bbox_json")),
                }
            )

        # Step-3 characteristics (persisted, value-free fields only).
        evidence = ev2a._object(row.get("evidence_json"))
        view = ev2a._object(evidence.get("view"))
        page = str(row.get("page_uid") or "")
        view_key = str(row.get("view_key") or "")
        bucket = characteristics[(stage, sub)]
        bucket["orientation." + str(row.get("orientation") or "unknown")] += 1
        bucket[
            "page_role." + (str(evidence.get("page_role") or "") or "not_persisted")
        ] += 1
        bucket[
            "scope_kind." + (str(view.get("scope_kind") or "") or "not_persisted")
        ] += 1
        if view_key:
            total = (data.view_totals or {}).get((page, view_key), 0)
            bucket["sole_in_view.sole" if total == 1 else "sole_in_view.shared"] += 1
            bucket["view_dimension_count." + ev4a.reading_count_bucket(total)] += 1
        else:
            bucket["sole_in_view.not_applicable"] += 1
            bucket["view_dimension_count.not_applicable"] += 1
        bucket[
            "page_has_corroborated.yes"
            if (data.page_has_corroborated or {}).get(page)
            else "page_has_corroborated.no"
        ] += 1
        geometry_present = (
            ev2a._as_float(row.get("boundary0")) is not None
            and ev2a._as_float(row.get("boundary1")) is not None
            and ev2a._as_float(row.get("dimension_line")) is not None
        )
        bucket["row_geometry.present" if geometry_present else "row_geometry.missing"] += 1

    return FamilyFunnel(
        family=data.family,
        available=True,
        annotations=data.annotations,
        stages=stages,
        sub_reasons=sub_reasons,
        inputs=inputs,
        characteristics=dict(characteristics),
        chains=len(resolved.attribution.chains),
        eligible_readings=resolved.eligible,
        all_rows=rows,
        counterfactual_rows=counterfactual_rows,
        locator_candidates=locator_candidates,
    )


def counterfactual(funnels: Sequence[FamilyFunnel], sub_reason: str) -> dict[str, Any]:
    """Upper bound: the chosen sub-reason becomes corroborated and eligible."""

    rescued_total = 0
    geometry_available = 0
    base_chains = 0
    augmented_chains = 0
    chains_with_rescued = 0
    rescued_members = 0
    for funnel in funnels:
        rows = funnel.counterfactual_rows
        if not rows:
            continue
        base_chains += funnel.chains
        rescued = [
            reading
            for reading in (build_counterfactual_reading(row) for row in rows)
            if reading is not None
        ]
        rescued_total += len(rows)
        geometry_available += len(rescued)
        augmented, _ = ev2a.build_chains(list(funnel.eligible_readings) + rescued)
        augmented_chains += len(augmented)
        rescued_keys = {reading.annotation_key for reading in rescued}
        for chain in augmented:
            keys = {
                reading.annotation_key
                for reading in list(chain.segments) + [chain.overall]
            }
            if keys & rescued_keys:
                chains_with_rescued += 1
                rescued_members += len(keys & rescued_keys)
    return {
        "sub_reason": sub_reason,
        "annotations": rescued_total,
        "geometry_available": geometry_available,
        "base_chains": base_chains,
        "augmented_chains": augmented_chains,
        "additional_chains": augmented_chains - base_chains,
        "chains_with_rescued_members": chains_with_rescued,
        "rescued_members_in_chains": rescued_members,
        "upper_bound": True,
    }


def r_i1_counterfactual(
    funnels: Sequence[FamilyFunnel],
) -> dict[str, int]:
    """R-I1 duplicate-extent joinability for the counterfactual rows (upper bound).

    Peers are every persisted annotation of the same page, view and
    orientation, exactly EV-4B's extent-peer definition.
    """

    counts: Counter = Counter()
    for funnel in funnels:
        if not funnel.counterfactual_rows:
            continue
        peers_by_group: dict[tuple[str, str, str], list[ev4b.ExtentPeer]] = defaultdict(list)
        for row in funnel.all_rows:
            try:
                low = float(row.get("boundary0"))
                high = float(row.get("boundary1"))
            except (TypeError, ValueError):
                continue
            if high <= low:
                continue
            orientation = str(row.get("orientation") or "")
            if orientation not in ("H", "V"):
                continue
            key = (
                str(row.get("page_uid") or ""),
                str(row.get("view_key") or ""),
                orientation,
            )
            peers_by_group[key].append(
                ev4b.ExtentPeer(
                    annotation_key=str(row.get("annotation_key") or ""),
                    boundaries=(low, high),
                    has_footprint=ev4b._association_footprint(
                        row.get("association_json")
                    )
                    is not None,
                    status=str(row.get("status") or ""),
                )
            )
        for row in funnel.counterfactual_rows:
            try:
                low = float(row.get("boundary0"))
                high = float(row.get("boundary1"))
            except (TypeError, ValueError):
                counts["no_extent"] += 1
                continue
            if high <= low:
                counts["no_extent"] += 1
                continue
            peers = peers_by_group[
                (
                    str(row.get("page_uid") or ""),
                    str(row.get("view_key") or ""),
                    str(row.get("orientation") or ""),
                )
            ]
            counts[
                ev4b.r_i1_join_class(
                    str(row.get("annotation_key") or ""),
                    (low, high),
                    peers,
                )
            ] += 1
    return dict(counts)


# ---------------------------------------------------------------------------
# Census and output
# ---------------------------------------------------------------------------


def _merge_characteristics(
    funnels: Sequence[FamilyFunnel],
) -> dict[str, dict[str, int]]:
    merged: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for funnel in funnels:
        for key, counter in funnel.characteristics.items():
            for field, count in counter.items():
                merged[key][field] += int(count)
    return {
        f"{stage}.{sub}": {field: int(value) for field, value in sorted(counter.items())}
        for (stage, sub), counter in sorted(merged.items())
    }


def _top_sub_reasons(
    sub_reasons: Mapping[str, int], limit: int = 3
) -> list[dict[str, Any]]:
    entries = [
        (name, count)
        for name, count in sub_reasons.items()
        if count > 0 and not name.startswith(STAGE_CHAIN + ".")
    ]
    entries.sort(key=lambda pair: (-pair[1], pair[0]))
    return [
        {"sub_reason": name, "count": int(count)} for name, count in entries[:limit]
    ]


def _choose_counterfactual(
    sub_reasons: Mapping[str, int],
    characteristics: Mapping[str, Mapping[str, int]],
) -> str:
    """Largest sub-reason whose rows prove geometry is present.

    A loss with no row geometry at all cannot be an extractor/selector
    accident; a loss whose page also carries corroborated readings is a better
    accident candidate. The returned value is the full ``stage.sub`` name.
    """

    candidates: list[tuple[int, str]] = []
    for name, count in sub_reasons.items():
        if count <= 0 or name.startswith(STAGE_CHAIN + "."):
            continue
        evidence = characteristics.get(name) or {}
        geometry = int(evidence.get("row_geometry.present", 0))
        with_corroborated = int(evidence.get("page_has_corroborated.yes", 0))
        if geometry > 0 and with_corroborated * 2 > int(count):
            candidates.append((int(count), name))
    candidates.sort(key=lambda pair: (-pair[0], pair[1]))
    return candidates[0][1] if candidates else ""


def _select_locator(
    candidates: Sequence[Mapping[str, Any]], limit: int
) -> list[dict[str, Any]]:
    """Deterministic spread over families: one candidate per family in turn."""

    by_family: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in sorted(
        candidates, key=lambda value: (str(value["family"]), str(value["annotation_key"]))
    ):
        by_family[str(item["family"])].append(dict(item))
    selected: list[dict[str, Any]] = []
    families = sorted(by_family)
    while len(selected) < limit:
        progressed = False
        for family in families:
            if not by_family[family]:
                continue
            record = by_family[family].pop(0)
            record["text_bbox"] = (
                [round(float(value), 3) for value in record["text_bbox"]]
                if record["text_bbox"]
                else None
            )
            selected.append(record)
            progressed = True
            if len(selected) >= limit:
                break
        if not progressed:
            break
    return selected


def census(inventory_path: Path, locator_path: Path, out_path: Path) -> dict[str, Any]:
    inventory = ev2d.inventory_entries(Path(inventory_path))
    entries = ev2d.native_entries(inventory)

    families_data: list[FamilyData] = []
    first_funnels: list[FamilyFunnel] = []
    total_annotations = 0
    total_stages: Counter = Counter()
    total_sub_reasons: Counter = Counter()
    total_inputs: Counter = Counter()
    for family, entry in entries:
        data = load_family(family, entry)
        families_data.append(data)
        if not data.available:
            continue
        funnel = funnel_family(data, counterfactual_sub_reason="")
        first_funnels.append(funnel)
        total_annotations += funnel.annotations
        total_stages.update(funnel.stages)
        total_sub_reasons.update(funnel.sub_reasons)
        total_inputs.update(funnel.inputs)

    characteristics_all = _merge_characteristics(first_funnels)
    chosen_full = _choose_counterfactual(total_sub_reasons, characteristics_all)
    chosen_sub = chosen_full.split(".", 1)[1] if chosen_full else SUB_ARROW_ONLY

    # Second pass: collect the counterfactual rows and locator candidates.
    funnels: list[FamilyFunnel] = []
    locator_candidates: list[dict[str, Any]] = []
    for data in families_data:
        if not data.available:
            continue
        funnel = funnel_family(data, counterfactual_sub_reason=chosen_sub)
        funnels.append(funnel)
        locator_candidates.extend(funnel.locator_candidates)
    locator = _select_locator(locator_candidates, 20)

    ceiling = counterfactual(funnels, chosen_sub)
    i1 = r_i1_counterfactual(funnels)
    ceiling["r_i1_upper_bound"] = {
        "joinable": int(i1.get(ev4b.RI1_JOINABLE, 0)),
        "duplicate_extent_without_footprint": int(i1.get(ev4b.RI1_NO_FOOTPRINT, 0)),
        "extent_not_duplicated": int(i1.get(ev4b.RI1_NOT_DUPLICATED, 0)),
        "no_extent": int(i1.get("no_extent", 0)),
    }

    families: dict[str, Any] = {}
    for funnel in funnels:
        families[funnel.family] = {
            "available": funnel.available,
            "annotations": int(funnel.annotations),
            "stages": {stage: int(funnel.stages.get(stage, 0)) for stage in STAGES},
            "sub_reasons": {
                name: int(count) for name, count in sorted(funnel.sub_reasons.items())
            },
            "inputs": {stage: int(funnel.inputs.get(stage, 0)) for stage in STAGES},
            "chains": int(funnel.chains),
        }

    total_annotations = 0
    total_stages = Counter()
    total_sub_reasons = Counter()
    total_inputs = Counter()
    for funnel in funnels:
        total_annotations += funnel.annotations
        total_stages.update(funnel.stages)
        total_sub_reasons.update(funnel.sub_reasons)
        total_inputs.update(funnel.inputs)

    stage_table = {
        stage: {
            "count": int(total_stages.get(stage, 0)),
            "share_of_all_ppm": _ppm(int(total_stages.get(stage, 0)), total_annotations),
            "share_of_input_ppm": _ppm(
                int(total_stages.get(stage, 0)), int(total_inputs.get(stage, 0))
            ),
        }
        for stage in STAGES
    }
    sub_table = {
        name: {
            "count": int(count),
            "share_of_all_ppm": _ppm(int(count), total_annotations),
            "share_of_stage_input_ppm": _ppm(
                int(count),
                int(total_inputs.get(name.split(".", 1)[0], 0)),
            ),
        }
        for name, count in sorted(total_sub_reasons.items())
    }

    top_two = _top_sub_reasons(total_sub_reasons, limit=2)
    top_characteristics = {
        item["sub_reason"]: characteristics_all.get(item["sub_reason"], {})
        for item in top_two
    }

    payload = {
        "phase": PHASE,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "note": (
            "Counts, family codes, class names and buckets only. The private "
            "locator (page file names, identifiers and boxes) stays under the "
            "temporary root and was not copied here."
        ),
        "method": {
            "stage_order": list(STAGES),
            "reading_population": (
                "every persisted dimension annotation of the 10 native families "
                "named by the EV-0A inventory; each assigned to exactly one "
                "first-failing stage in the fixed order"
            ),
            "not_a_linear_dimension": (
                "annotation_kind is not linear_dimension (classes published by "
                "persisted kind; no printed value read)"
            ),
            "unit": (
                "production millimetre unit status set and printed unit, split "
                "into unresolved status and explicit non-millimetre unit"
            ),
            "no_resolved_view": (
                "view_assignment in the production unresolved set or an empty "
                "view key"
            ),
            "no_explicit_declared_scale": "view_scale_status is not explicit",
            "no_usable_extension_line_pair": (
                "ev2d.ends_extent_with_reason over termination_json.ends in the "
                "stored frame; sub-reasons are missing pair, one end only, "
                "arrow/tick termination instead of two extension lines, not "
                "perpendicular, degenerate zero span"
            ),
            "not_corroborated": (
                "measurement_corroboration.status is not corroborated; buckets "
                "compare the printed value to the declared scale and to the "
                "other persisted declarations of the page (EV-4B's reader). "
                "The declared-agreement bucket is data-forced: readings can "
                "agree numerically and still fail the independent-extent gate"
            ),
            "not_in_qualified_chain": (
                "ev2a.build_chains over corroborated production-supported "
                "readings; per-reading reasons replay the same grouping "
                "helpers (single-member run, no parallel overall, overlap, "
                "ambiguous overall, competing candidates, duplicate extent)"
            ),
            "qualified_chain": "corroborated reading is a member of a qualified chain",
            "counterfactual": (
                "the chosen sub-reason is assumed corroborated and chain-"
                "eligible with its persisted selected boundaries; chains are "
                "rebuilt and only chains containing a rescued member are "
                "counted. An upper bound, not an estimate."
            ),
        },
        "not_established": [
            "structural versus accidental share of the losses: the "
            "characteristics are correlates, not a human adjudication",
            "whether a rescued reading would be correct if its terminators were accepted",
            "the counterfactual is a geometry replay, not a re-run of the production pipeline",
            "no annotation has been opened or adjudicated by a human in this session",
            "the largest accidental sub-reason is chosen by a persisted-evidence rule, not by review",
        ],
        "families": families,
        "totals": {
            "annotations": int(total_annotations),
            "stages": stage_table,
            "sub_reasons": sub_table,
            "inputs": {stage: int(total_inputs.get(stage, 0)) for stage in STAGES},
            "ranked_losses": _top_sub_reasons(total_sub_reasons, limit=6),
            "top_two_characteristics": top_characteristics,
            "chains": int(sum(funnel.chains for funnel in funnels)),
        },
        "recall_ceiling": ceiling,
        "locator": {
            "records": len(locator),
            "note": "private locator written under the temporary root only",
        },
        "privacy": {},
    }
    payload["privacy"] = ev2c.published_privacy_scan(payload)
    _write(out_path, payload)
    locator_path.parent.mkdir(parents=True, exist_ok=True)
    locator_path.write_text(
        json.dumps(
            {
                "phase": PHASE,
                "generated_at": payload["generated_at"],
                "annotations": locator,
            },
            indent=1,
            ensure_ascii=False,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    return payload


def _write(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=1, ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    census_parser = sub.add_parser("census")
    census_parser.add_argument("--inventory", required=True)
    census_parser.add_argument("--locator", required=True)
    census_parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    if args.command == "census":
        payload = census(Path(args.inventory), Path(args.locator), Path(args.out))
        print(
            json.dumps(
                {
                    "annotations": payload["totals"]["annotations"],
                    "stages": {
                        stage: values["count"]
                        for stage, values in payload["totals"]["stages"].items()
                    },
                    "ranked_losses": payload["totals"]["ranked_losses"],
                    "chains": payload["totals"]["chains"],
                    "recall_ceiling": payload["recall_ceiling"],
                    "privacy": payload["privacy"],
                },
                sort_keys=True,
            )
        )
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
