"""EV-6A unit tests on synthetic persisted rows (no database, no network).

These exercise the production/EV functions the funnel uses (``ev2d.ends_extent``,
``ev2a.reading_from_row``, ``ev2a.build_chains`` and its grouping helpers) via
the tool's own pure classifier, and check the phase's proof obligations:

* each stage gets one annotation and lands in the right bucket;
* every annotation is counted exactly once (sum invariant);
* the fixed stage order wins when two reasons apply;
* the funnel is value-free except in the corroboration stage;
* ``results_6a.json`` passes the privacy scan and reconciles to 9,683.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import pytest

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import ev6a_checkability_funnel as funnel  # noqa: E402
import ev2c_recover_drift as ev2c  # noqa: E402
import ev4b_scale_attribution as ev4b  # noqa: E402

MM = 25.4 / 72.0
SCALE = 50


def _value_at(denominator: int, span_pt: float = 100.0) -> float:
    return float(span_pt) * MM * float(denominator)


def _extension(x: float, *, skew: float = 0.0) -> dict:
    return {
        "kind": "extension_line",
        "segment": {"x0": x, "y0": 0.0, "x1": x + skew, "y1": 10.0},
    }


def _tick(x: float) -> dict:
    return {
        "kind": "tick",
        "segment": {"x0": x - 2.0, "y0": 0.0, "x1": x + 2.0, "y1": 6.0},
    }


def _termination(low: float, high: float, *, kind: str = "extension_line") -> dict:
    ends = (
        [_extension(low), _extension(high)]
        if kind == "extension_line"
        else [_extension(low), _tick(high)]
    )
    return {
        "coordinate_orientation": "H",
        "boundaries": [low, high],
        "ends": ends,
    }


def _row(
    key: str,
    *,
    low: float = 0.0,
    high: float = 100.0,
    line: float = 10.0,
    printed: float | None = None,
    scale: int = SCALE,
    termination: dict | None = None,
    corroboration: str = "corroborated",
    **overrides,
) -> dict:
    span = high - low
    row = {
        "annotation_key": key,
        "page_uid": "p1",
        "annotation_kind": "linear_dimension",
        "unit_status": "inferred_construction_mm_convention",
        "printed_unit": "",
        "view_assignment": "page_scope",
        "view_key": "v1",
        "view_scale_status": "explicit",
        "orientation": "H",
        "declared_scale_denominator": scale,
        "printed_value": _value_at(scale, span) if printed is None else printed,
        "boundary0": low,
        "boundary1": high,
        "dimension_line": line,
        "span_pt": span,
        "status": "supported",
        "scale_agreement": 1,
        "text_bbox_json": [0.0, 0.0, 10.0, 5.0],
        "association_json": None,
        "termination_json": (
            _termination(low, high) if termination is None else termination
        ),
        "evidence_json": {
            "evidence_origin": "native",
            "page_role": "drawing",
            "view": {"scope_kind": "plan"},
            "candidate_selection": {"plausible_geometry_count": 1},
            "measurement_corroboration": {"status": corroboration},
        },
    }
    row.update(overrides)
    return row


def _declaration(denominator: int) -> ev4b.Declaration:
    return ev4b.Declaration(
        denominator=denominator,
        kind="view_declaration",
        owner_view_key="",
        owner_scope="page",
        cluster_id=None,
        bbox=None,
    )


# ---------------------------------------------------------------------------
# Stage classifier
# ---------------------------------------------------------------------------


def test_not_linear_classified_by_kind() -> None:
    row = _row("nl", annotation_kind="unclassified_numeric_annotation")
    assert funnel.classify_annotation(row) == (
        funnel.STAGE_NOT_LINEAR,
        funnel.SUB_UNCLASSIFIED,
    )
    angle = _row("angle", annotation_kind="angle_dimension")
    assert funnel.classify_annotation(angle) == (
        funnel.STAGE_NOT_LINEAR,
        funnel.SUB_OTHER_KIND,
    )


def test_unit_stage_is_resolved_view_agnostic() -> None:
    row = _row("u", unit_status="unresolved")
    assert funnel.classify_annotation(row) == (
        funnel.STAGE_UNIT,
        funnel.SUB_UNIT_UNRESOLVED,
    )
    imperial = _row("i", unit_status="explicit_metric_value_unit")
    # The production set does not accept this status; the class is published.
    assert funnel.classify_annotation(imperial) == (
        funnel.STAGE_UNIT,
        funnel.SUB_UNIT_STATUS_NOT_MM,
    )
    printed = _row("p", printed_unit="cm")
    assert funnel.classify_annotation(printed) == (
        funnel.STAGE_UNIT,
        funnel.SUB_UNIT_PRINTED_NOT_MM,
    )


def test_view_and_scale_stages() -> None:
    unknown = _row("v", view_assignment="unknown")
    assert funnel.classify_annotation(unknown) == (
        funnel.STAGE_NO_VIEW,
        funnel.SUB_VIEW_ASSIGNMENT_UNRESOLVED,
    )
    missing = _row("m", view_key="")
    assert funnel.classify_annotation(missing) == (
        funnel.STAGE_NO_VIEW,
        funnel.SUB_VIEW_KEY_MISSING,
    )
    no_scale = _row("s", view_scale_status="ambiguous")
    assert funnel.classify_annotation(no_scale) == (
        funnel.STAGE_NO_SCALE,
        "scale_status_ambiguous",
    )


def test_stage_order_when_two_reasons_apply() -> None:
    # Unit outranks view and scale.
    both = _row(
        "b",
        unit_status="unresolved",
        view_assignment="unknown",
        view_scale_status="unresolved",
    )
    assert funnel.classify_annotation(both)[0] == funnel.STAGE_UNIT
    # A resolved unit but an unresolved view outranks a missing scale.
    view_first = _row(
        "v2", view_assignment="unknown", view_scale_status="unresolved"
    )
    assert funnel.classify_annotation(view_first)[0] == funnel.STAGE_NO_VIEW
    # Scale outranks an unusable termination pair.
    scale_first = _row(
        "s2",
        view_scale_status="unresolved",
        termination={"coordinate_orientation": "H", "ends": []},
    )
    assert funnel.classify_annotation(scale_first)[0] == funnel.STAGE_NO_SCALE


@pytest.mark.parametrize(
    ("termination", "expected"),
    [
        ({}, funnel.SUB_TERMINATIONS_MISSING),
        (
            {"coordinate_orientation": "H", "ends": [_extension(0.0)]},
            funnel.SUB_ONE_END_ONLY,
        ),
        (
            {"coordinate_orientation": "H", "ends": [_extension(0.0), _tick(100.0)]},
            funnel.SUB_ARROW_ONLY,
        ),
        (
            {
                "coordinate_orientation": "H",
                "ends": [
                    {
                        "kind": "extension_line",
                        "segment": {"x0": 0.0, "y0": 0.0, "x1": 5.0, "y1": 10.0},
                    },
                    _extension(100.0),
                ],
            },
            funnel.SUB_PAIR_NOT_PARALLEL,
        ),
        (
            {
                "coordinate_orientation": "H",
                "ends": [_extension(50.0), _extension(50.0)],
            },
            funnel.SUB_DEGENERATE_PAIR,
        ),
    ],
)
def test_ends_sub_reasons(termination: dict, expected: str) -> None:
    row = _row("e", termination=termination)
    assert funnel.classify_annotation(row) == (funnel.STAGE_NO_ENDS, expected)


def test_corroboration_buckets() -> None:
    declared = _row("c1", corroboration="contradicted")
    assert funnel.classify_annotation(declared) == (
        funnel.STAGE_NOT_CORROBORATED,
        funnel.SUB_CORR_DECLARED,
    )
    elsewhere = _row(
        "c2", corroboration="contradicted", printed=_value_at(100, 100.0)
    )
    assert funnel.classify_annotation(
        elsewhere, [_declaration(100)]
    ) == (funnel.STAGE_NOT_CORROBORATED, funnel.SUB_CORR_ANOTHER)
    no_match = _row(
        "c3", corroboration="contradicted", printed=_value_at(33, 100.0)
    )
    assert funnel.classify_annotation(no_match, [], True) == (
        funnel.STAGE_NOT_CORROBORATED,
        funnel.SUB_CORR_VIEW_MIXED,
    )
    assert funnel.classify_annotation(no_match, [], False) == (
        funnel.STAGE_NOT_CORROBORATED,
        funnel.SUB_CORR_NONE,
    )


# ---------------------------------------------------------------------------
# Chain stage
# ---------------------------------------------------------------------------


def _chain_rows() -> list[dict]:
    return [
        _row("overall", low=0.0, high=100.0, line=0.0, printed=_value_at(50, 100.0)),
        _row("seg1", low=0.0, high=50.0, line=10.0, printed=_value_at(50, 50.0)),
        _row("seg2", low=50.0, high=100.0, line=10.0, printed=_value_at(50, 50.0)),
    ]


def test_corroborated_chain_members_are_final() -> None:
    resolved = funnel.resolve_funnel(_chain_rows(), {}, {})
    assert len(resolved.attribution.chains) == 1
    assert resolved.attribution.members == {"overall", "seg1", "seg2"}
    assert all(
        result == (funnel.STAGE_CHAIN, "") for result in resolved.results.values()
    )


def test_single_member_run_refused() -> None:
    resolved = funnel.resolve_funnel([_row("solo")], {}, {})
    assert resolved.results["solo"] == (
        funnel.STAGE_NOT_IN_CHAIN,
        funnel.SUB_CHAIN_SINGLE_MEMBER,
    )


def test_no_parallel_overall_refused() -> None:
    rows = [
        _row("a", low=0.0, high=50.0, line=10.0, printed=_value_at(50, 50.0)),
        _row("b", low=50.0, high=100.0, line=10.0, printed=_value_at(50, 50.0)),
    ]
    resolved = funnel.resolve_funnel(rows, {}, {})
    assert resolved.attribution.members == set()
    assert set(resolved.results.values()) == {
        (funnel.STAGE_NOT_IN_CHAIN, funnel.SUB_CHAIN_NO_OVERALL)
    }


def test_duplicate_extent_attributed() -> None:
    rows = _chain_rows() + [
        _row("zd", low=0.0, high=50.0, line=10.1, printed=_value_at(50, 50.0))
    ]
    resolved = funnel.resolve_funnel(rows, {}, {})
    assert resolved.results["zd"] == (
        funnel.STAGE_NOT_IN_CHAIN,
        funnel.SUB_CHAIN_DUPLICATE,
    )
    assert len(resolved.attribution.members) == 3


def test_same_extent_conflicting_values_refused() -> None:
    rows = _chain_rows() + [
        _row("conflict", low=0.0, high=50.0, line=10.2, printed=_value_at(50, 50.0) + 7.0)
    ]
    resolved = funnel.resolve_funnel(rows, {}, {})
    assert resolved.results["conflict"] == (
        funnel.STAGE_NOT_IN_CHAIN,
        funnel.SUB_CHAIN_SAME_EXTENT_CONFLICT,
    )


# ---------------------------------------------------------------------------
# Sum invariant and value-freedom
# ---------------------------------------------------------------------------


def _all_stage_rows() -> list[dict]:
    rows = [
        _row("s1", annotation_kind="unclassified_numeric_annotation"),
        _row("s2", unit_status="unresolved"),
        _row("s3", view_assignment="unknown"),
        _row("s4", view_scale_status="ambiguous"),
        _row("s5", termination={}),
        _row("s5b", termination={"coordinate_orientation": "H", "ends": [_extension(0.0)]}),
        _row("s5c", termination={"coordinate_orientation": "H", "ends": [_extension(0.0), _tick(100.0)]}),
        _row("s6", corroboration="contradicted"),
    ]
    rows.extend(_chain_rows())
    return rows


def test_every_annotation_counted_exactly_once() -> None:
    rows = _all_stage_rows()
    resolved = funnel.resolve_funnel(rows, {}, {})
    assert len(resolved.results) == len(rows)
    counts = Counter(stage for stage, _sub in resolved.results.values())
    assert sum(counts.values()) == len(rows)
    assert funnel.STAGE_PRE_CHAIN not in counts
    assert counts[funnel.STAGE_CHAIN] == 3
    assert counts[funnel.STAGE_NOT_LINEAR] == 1
    assert counts[funnel.STAGE_UNIT] == 1
    assert counts[funnel.STAGE_NO_VIEW] == 1
    assert counts[funnel.STAGE_NO_SCALE] == 1
    assert counts[funnel.STAGE_NO_ENDS] == 3
    assert counts[funnel.STAGE_NOT_CORROBORATED] == 1


def test_value_free_except_corroboration() -> None:
    rows = [
        _row("f1", annotation_kind="unclassified_numeric_annotation"),
        _row("f2", unit_status="unresolved"),
        _row("f3", view_assignment="unknown"),
        _row("f4", view_scale_status="ambiguous"),
        _row("f5", termination={"coordinate_orientation": "H", "ends": []}),
    ]
    for row in rows:
        before = funnel.classify_annotation(row)
        changed = dict(row, printed_value=float(row["printed_value"]) * 3.7 + 11.0)
        assert funnel.classify_annotation(changed) == before
    # The corroboration stage is the only one allowed to read the value.
    row = _row("f6", corroboration="contradicted")
    before = funnel.classify_annotation(row, [_declaration(100)])
    changed = dict(row, printed_value=_value_at(100, 100.0))
    after = funnel.classify_annotation(changed, [_declaration(100)])
    assert before[1] == funnel.SUB_CORR_DECLARED
    assert after[1] == funnel.SUB_CORR_ANOTHER
    assert before != after


def test_counterfactual_reading_requires_geometry() -> None:
    assert funnel.build_counterfactual_reading(_row("g", boundary0=None)) is None
    assert funnel.build_counterfactual_reading(_row("g2")) is not None


# ---------------------------------------------------------------------------
# Published result: privacy and reconciliation
# ---------------------------------------------------------------------------


def _results_path() -> Path:
    return TOOL_DIR.parent / "results_6a.json"


def test_published_results_reconcile_and_are_private() -> None:
    path = _results_path()
    if not path.exists():
        pytest.skip("results_6a.json not generated in this checkout")
    payload = json.loads(path.read_text(encoding="utf-8"))
    totals = payload["totals"]
    assert totals["annotations"] == 9683
    assert sum(item["count"] for item in totals["stages"].values()) == 9683
    assert set(totals["stages"]) == set(funnel.STAGES)
    for stage, values in totals["stages"].items():
        family_sum = sum(
            family["stages"][stage] for family in payload["families"].values()
        )
        assert family_sum == values["count"]
    scan = ev2c.published_privacy_scan(payload)
    assert scan["suspicious"] == 0
    assert scan["percent_figures"] == 0
    assert scan["file_like"] == 0
    assert scan["dimension_like"] == 0
    assert scan["numeric_only"] == 0


def test_privacy_scan_of_results_shaped_payload() -> None:
    payload = {
        "phase": funnel.PHASE,
        "totals": {"annotations": 1},
        "families": {"family": {"stages": {stage: 0 for stage in funnel.STAGES}}},
        "method": {"stage_order": list(funnel.STAGES)},
    }
    scan = ev2c.published_privacy_scan(payload)
    assert scan["suspicious"] == 0
