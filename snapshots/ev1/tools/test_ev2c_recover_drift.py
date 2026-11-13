"""EV-2C unit tests (synthetic data only; no drawing content, no PDF)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import ev2a_chain_contradiction as ev2a
import ev2c_recover_drift as ev2c

SCALE = 1
MM_PER_PT = 25.4 / 72.0 * SCALE


def span_for_mm(value: float) -> float:
    return value / MM_PER_PT


def reading(
    key: str,
    low: float,
    high: float,
    *,
    value: float = 100.0,
    text: str = "100",
    corroboration: str = "corroborated",
    line: float = 10.0,
    status: str = "supported",
    value_free: bool = True,
    plausible: int = 1,
    view: str = "v1",
    page: str = "p1",
    orientation: str = "H",
) -> ev2a.Reading:
    return ev2a.Reading(
        annotation_key=key,
        page_uid=page,
        view_key=view,
        orientation=orientation,
        scale=SCALE,
        printed_text=text,
        printed_value=value,
        low=low,
        high=high,
        line=line,
        span_pt=high - low,
        status=status,
        corroboration=corroboration,
        relative_error=None,
        value_free=value_free,
        plausible_count=plausible,
        terminations=2,
        text_bbox=(0.0, 0.0, 10.0, 10.0),
    )


def row(
    *,
    low: float,
    high: float,
    line: float = 10.0,
    status: str = "ambiguous",
    plausible: list[dict] | None = None,
    alternatives: list[dict] | None = None,
    plausible_count: int | None = None,
    geometry_stable: bool | None = None,
) -> dict:
    selection = {
        "plausible_extents": plausible if plausible is not None else [],
        "plausible_geometry_count": (
            plausible_count
            if plausible_count is not None
            else len(plausible or [])
        ),
        "geometry_stable": geometry_stable,
        "selected_boundaries": [low, high],
        "selected_line": line,
    }
    return {
        "annotation_key": "k",
        "boundary0": low,
        "boundary1": high,
        "dimension_line": line,
        "span_pt": high - low,
        "status": status,
        "terminals": 2,
        "termination_json": json.dumps({"ends": [{}, {}], "boundaries": [low, high]}),
        "alternatives_json": json.dumps(alternatives or []),
        "evidence_json": json.dumps({"candidate_selection": selection}),
    }


def extent(low: float, high: float, line: float = 10.0, stable: bool = True) -> dict:
    return {
        "dimension_line": line,
        "boundaries": [low, high],
        "reconstruction": "admitted",
        "reconstruction_stable": stable,
    }


def anchor(annotation_key: str, low: float, high: float) -> dict[str, float]:
    return {"annotation_key": annotation_key, "low": low, "high": high}


def scenario(
    *,
    drifted_low: float,
    drifted_high: float,
    alternatives: list[dict],
    plausible_count: int | None = None,
    value: float = 130.0,
) -> tuple[list[ev2a.Reading], dict[str, dict], str]:
    """A three-member chain whose middle member has drifted out of contiguity."""

    first = span_for_mm(100.0)
    second = span_for_mm(100.0)
    total = first + second + span_for_mm(100.0)
    readings = [
        reading("a", 0.0, first),
        reading(
            "b",
            drifted_low,
            drifted_high,
            value=value,
            text=str(int(value)),
            corroboration="contradicted",
            status="ambiguous",
        ),
        reading("c", first + second, total),
        reading("overall", 0.0, total, value=300.0, text="300", line=20.0),
    ]
    middle = row(
        low=drifted_low,
        high=drifted_high,
        plausible=alternatives,
        plausible_count=plausible_count,
    )
    return readings, {"b": middle}


# ---------------------------------------------------------------------------
# Placement
# ---------------------------------------------------------------------------


def test_placement_chooses_the_unique_contiguous_alternative():
    original_low = span_for_mm(100.0)
    original_high = 2 * span_for_mm(100.0)
    readings, rows = scenario(
        drifted_low=original_low - 8.0,
        drifted_high=original_high + 8.0,
        alternatives=[extent(original_low, original_high)],
    )
    base_chains, _ = ev2a.build_chains(readings)
    assert base_chains == []

    reconstruction = ev2c.reconstruct(readings, rows)
    assert "b" in reconstruction.placements
    placed = reconstruction.placements["b"]
    assert placed.low == pytest.approx(original_low, abs=1e-6)
    assert placed.high == pytest.approx(original_high, abs=1e-6)
    block = ev2a.classify_chain(
        ev2c._chain_containing(reconstruction.placed_chains, "b")
    )
    assert block["signature"] is True


def test_placement_refuses_two_qualifying_alternatives():
    original_low = span_for_mm(100.0)
    original_high = 2 * span_for_mm(100.0)
    readings, rows = scenario(
        drifted_low=original_low - 8.0,
        drifted_high=original_high + 8.0,
        alternatives=[
            extent(original_low, original_high),
            extent(original_low - 0.05, original_high + 0.05),
        ],
    )
    reconstruction = ev2c.reconstruct(readings, rows)
    assert "b" not in reconstruction.placements
    assert reconstruction.placement_stats[ev2c.AMBIGUOUS_ALTERNATIVE] == 1


def test_placement_refuses_when_no_alternative_is_contiguous():
    original_low = span_for_mm(100.0)
    original_high = 2 * span_for_mm(100.0)
    readings, rows = scenario(
        drifted_low=original_low - 8.0,
        drifted_high=original_high + 8.0,
        alternatives=[extent(original_low, original_high - 10.0)],
    )
    reconstruction = ev2c.reconstruct(readings, rows)
    assert "b" not in reconstruction.placements
    assert reconstruction.placement_stats[ev2c.NO_QUALIFYING_ALTERNATIVE] == 1


def test_placement_never_reads_the_printed_value():
    original_low = span_for_mm(100.0)
    original_high = 2 * span_for_mm(100.0)
    outcomes = []
    for printed in (130.0, 999999.0):
        readings, rows = scenario(
            drifted_low=original_low - 8.0,
            drifted_high=original_high + 8.0,
            alternatives=[extent(original_low, original_high)],
            value=printed,
        )
        group = next(iter(ev2c._group_readings(readings).values()))
        target = next(item for item in group if item.annotation_key == "b")
        outcome, placed = ev2c.placement_outcome(group, set(), rows, target)
        outcomes.append((outcome, placed.low, placed.high))
    assert outcomes[0] == outcomes[1]
    assert outcomes[0][0] == ev2c.PLACED


def test_placement_on_another_line_is_reported_not_used():
    original_low = span_for_mm(100.0)
    original_high = 2 * span_for_mm(100.0)
    readings, rows = scenario(
        drifted_low=original_low - 8.0,
        drifted_high=original_high + 8.0,
        alternatives=[extent(original_low, original_high, line=60.0)],
    )
    reconstruction = ev2c.reconstruct(readings, rows)
    assert "b" not in reconstruction.placements
    assert reconstruction.placement_stats[ev2c.ALTERNATIVE_ON_OTHER_LINE] == 1


def test_placement_skips_a_member_already_in_a_chain():
    first = span_for_mm(100.0)
    second = span_for_mm(100.0)
    readings = [
        reading("a", 0.0, first),
        reading("b", first, first + second, corroboration="contradicted"),
        reading("overall", 0.0, first + second, value=200.0, text="200", line=20.0),
    ]
    base, _ = ev2a.build_chains(readings)
    assert base
    reconstruction = ev2c.reconstruct(readings, {})
    assert "b" not in reconstruction.placements
    assert reconstruction.placement_stats["in_base_chain"] == 1


# ---------------------------------------------------------------------------
# Persisted extents
# ---------------------------------------------------------------------------


def test_persisted_extent_profile_detects_multiple_extents_and_anchors():
    row_value = row(
        low=10.0,
        high=110.0,
        plausible=[extent(10.0, 110.0), extent(12.0, 112.0, line=10.0)],
        alternatives=[{"dimension_line": 40.0, "boundaries": [10.0, 110.0]}],
    )
    profile = ev2c.extent_profile(row_value)
    assert profile["distinct_extents"] == 2
    assert profile["multiple_extents"] is True
    assert profile["distinct_anchor_sets"] >= 2
    assert profile["multiple_anchor_sets"] is True
    assert profile["plausible_extents"] == 2
    assert profile["alternatives"] == 1


def test_placement_candidates_exclude_selected_and_other_line():
    row_value = row(
        low=10.0,
        high=110.0,
        plausible=[
            extent(10.0, 110.0),          # selected extent: excluded
            extent(20.0, 115.0),          # same line: candidate
            extent(20.0, 115.0, line=80.0),  # other line: reported separately
        ],
    )
    candidates, other_line = ev2c.placement_candidates(row_value)
    assert [c.low for c in candidates] == [20.0]
    assert other_line is True


def test_persisted_extent_sorting_is_direction_independent():
    row_value = row(low=110.0, high=10.0, plausible=[extent(115.0, 20.0)])
    profile = ev2c.extent_profile(row_value)
    extents = {(item.low, item.high) for item in ev2c.persisted_extents(row_value)}
    assert (10.0, 110.0) in extents
    assert (20.0, 115.0) in extents
    assert profile["distinct_extents"] == 2


# ---------------------------------------------------------------------------
# Gates
# ---------------------------------------------------------------------------


def test_gate_requires_plausible_one_and_stability():
    passing = row(low=10.0, high=110.0, plausible=[], plausible_count=1, geometry_stable=True)
    two_plausible = row(
        low=10.0, high=110.0, plausible=[extent(10.0, 110.0), extent(12.0, 112.0)],
        plausible_count=2, geometry_stable=False,
    )
    unstable = row(low=10.0, high=110.0, plausible=[], plausible_count=1, geometry_stable=False)
    assert ev2c.gate_passes(
        passing, require_plausible_one=True, require_stable=True
    )
    assert not ev2c.gate_passes(
        two_plausible, require_plausible_one=True, require_stable=True
    )
    assert not ev2c.gate_passes(
        unstable, require_plausible_one=True, require_stable=True
    )
    assert ev2c.gate_passes(
        two_plausible, require_plausible_one=False, require_stable=False
    )


def test_gate_summary_counts_removals_on_a_synthetic_signature():
    original_low = span_for_mm(100.0)
    original_high = 2 * span_for_mm(100.0)
    readings, rows = scenario(
        drifted_low=original_low - 8.0,
        drifted_high=original_high + 8.0,
        alternatives=[extent(original_low, original_high)],
        plausible_count=2,
    )
    rows["b"]["evidence_json"] = json.dumps(
        {
            "candidate_selection": {
                "plausible_extents": [extent(original_low, original_high)],
                "plausible_geometry_count": 2,
                "geometry_stable": False,
            }
        }
    )
    reconstruction = ev2c.reconstruct(readings, rows)
    base = ev2c.gate_summary(
        reconstruction.placed_chains,
        rows,
        require_plausible_one=True,
        require_stable=True,
    )
    assert base["signature"] == 1
    assert base["surviving"] == 0
    assert base["removed"] == 1


def test_shift_buckets_and_direction():
    assert ev2c.shift_bucket(0.4) == ev2c.SHIFT_UNDER_1
    assert ev2c.shift_bucket(3.0) == ev2c.SHIFT_1_5
    assert ev2c.shift_bucket(9.0) == ev2c.SHIFT_OVER_5
    assert ev2c.shift_direction(-3.0, 3.0) == ev2c.DIRECTION_OUTWARD_BOTH
    assert ev2c.shift_direction(3.0, -3.0) == ev2c.DIRECTION_INWARD_BOTH
    assert ev2c.shift_direction(3.0, 0.2) == ev2c.DIRECTION_MIXED


def test_identity_extent_membership_uses_both_boundaries():
    identity = row(low=10.0, high=110.0)
    mutated = row(
        low=8.0,
        high=112.0,
        plausible=[extent(10.0, 110.0), extent(20.0, 115.0)],
    )
    result = ev2c.identity_extent_in_mutated_alternatives(identity, mutated)
    assert result["available"] is True
    assert result["present"] is True
    assert result["matches"] >= 1
    missing = row(low=8.0, high=112.0, plausible=[extent(20.0, 115.0)])
    assert ev2c.identity_extent_in_mutated_alternatives(identity, missing)["present"] is False


# ---------------------------------------------------------------------------
# Privacy
# ---------------------------------------------------------------------------


def test_privacy_scan_accepts_a_clean_counts_only_payload():
    payload = {
        "phase": "EV-2C",
        "counts": {"pages": 497, "signature": 2},
        "classes": ["signature", "two_or_more_contradicted"],
        "buckets": ["under_1_pt", "1_5_pt"],
        "booleans": {"present": False},
    }
    assert ev2c.published_privacy_scan(payload)["suspicious"] == 0


def test_privacy_scan_flags_drawing_text_and_percentages():
    payload = {
        "note": "1234 mm",
        "change": "17.5 %",
        "path": "drawing.pdf",
        "long": "x" * 301,
    }
    scan = ev2c.published_privacy_scan(payload)
    assert scan["dimension_like"] == 1
    assert scan["percent_figures"] == 1
    assert scan["file_like"] == 1
    assert scan["too_long"] == 1
    assert scan["suspicious"] == 4


def test_published_results_file_has_no_private_material():
    path = Path(__file__).resolve().parents[1] / "results_2c.json"
    if not path.exists():
        pytest.skip("results_2c.json has not been assembled in this checkout")
    payload = json.loads(path.read_text(encoding="utf-8"))
    scan = ev2c.published_privacy_scan(payload)
    assert scan["suspicious"] == 0
    assert scan["dimension_like"] == 0
    assert scan["file_like"] == 0
    assert scan["percent_figures"] == 0
    assert payload["phase"] == "EV-2C"



