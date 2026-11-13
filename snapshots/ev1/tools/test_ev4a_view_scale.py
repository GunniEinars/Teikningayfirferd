"""EV-4A unit tests: the view-scale signature and its value-free extent (synthetic)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import ev2c_recover_drift as ev2c  # noqa: E402
import ev2d_termination_extent as ev2d  # noqa: E402
import ev4a_view_scale as ev4a  # noqa: E402

MM_PER_PT = ev4a.MM_PER_PT


def extension_line(boundary: float, line: float, orientation: str) -> dict:
    if orientation == "H":
        x0, y0, x1, y1 = boundary, line - 6.0, boundary, line + 6.0
    else:
        x0, y0, x1, y1 = line - 6.0, boundary, line + 6.0, boundary
    return {
        "kind": "extension_line",
        "segment": {"x0": x0, "y0": y0, "x1": x1, "y1": y1},
    }


def make_row(
    key: str,
    *,
    printed_value: float,
    scale: int = 100,
    span_pt: float | None = None,
    orientation: str = "H",
) -> dict:
    if span_pt is None:
        span_pt = printed_value / (MM_PER_PT * scale)
    ends = [
        extension_line(10.0, 100.0, orientation),
        extension_line(10.0 + span_pt, 100.0, orientation),
    ]
    term = {
        "orientation": orientation,
        "coordinate_orientation": orientation,
        "engineering_orientation": orientation,
        "dimension_line": 100.0,
        "boundaries": [10.0, 10.0 + span_pt],
        "ends": ends,
        "reconstruction": "line_terminations",
        "boundary_basis": "dimension_line_stroke",
        "stroke_span_pt": None,
    }
    evidence = {
        "evidence_origin": "native",
        "measurement_corroboration": {
            "status": "corroborated",
            "relative_error_ratio": 0.0,
        },
        "candidate_selection": {
            "plausible_geometry_count": 1,
            "geometry_stable": True,
            "subject_geometry_qualified": True,
            "geometry_first_applied": False,
        },
    }
    return {
        "annotation_key": key,
        "page_uid": "page-1",
        "view_key": "view-1",
        "orientation": orientation,
        "declared_scale_denominator": scale,
        "printed_text": "value",
        "printed_value": printed_value,
        "boundary0": 10.0,
        "boundary1": 10.0 + span_pt,
        "dimension_line": 100.0,
        "span_pt": span_pt,
        "text_bbox_json": json.dumps([0.0, 0.0, 1.0, 1.0]),
        "view_scale_status": "explicit",
        "view_assignment": "local_declaration",
        "unit_status": "explicit_drawing_declaration",
        "printed_unit": "",
        "status": "supported",
        "termination_json": json.dumps(term),
        "evidence_json": json.dumps(evidence),
        "annotation_kind": "linear_dimension",
        "scale_authority": "view_declaration",
    }


# ---------------------------------------------------------------------------
# Candidate definition
# ---------------------------------------------------------------------------


def test_all_agree_view_is_not_a_candidate():
    result = ev4a.classify_ratios([1.0, 1.005, 0.995], 50)
    assert result["category"] == ev4a.VIEW_ALL_AGREE
    assert result["standard_match"] is False


def test_consistent_wrong_ratio_is_a_candidate_with_standard_implied_scale():
    result = ev4a.classify_ratios([0.5, 0.501, 0.499, 0.5], 100)
    assert result["category"] == ev4a.VIEW_CANDIDATE
    assert result["best_ratio"] == pytest.approx(0.5, rel=0.01)
    assert result["implied_denominator"] == pytest.approx(50.0, rel=0.01)
    assert result["standard_denominator"] == 50
    assert result["standard_match"] is True


def test_two_agreeing_readings_are_not_enough_even_above_sixty_percent():
    result = ev4a.classify_ratios([0.5, 0.5, 1.0], 100)
    assert result["category"] == ev4a.VIEW_MIXED


def test_mixed_view_is_not_a_candidate():
    result = ev4a.classify_ratios([1.0, 0.7, 0.5], 100)
    assert result["category"] == ev4a.VIEW_MIXED
    assert result["best_ratio"] is None


def test_fewer_than_three_readings_is_not_a_candidate():
    result = ev4a.classify_ratios([0.5, 0.5], 100)
    assert result["category"] == ev4a.VIEW_FEWER_THAN_THREE


def test_sixty_percent_low_ratio_is_a_candidate_but_sixty_percent_at_one_is_not():
    low = ev4a.classify_ratios([0.5, 0.5, 0.5, 1.0, 1.0], 100)
    assert low["category"] == ev4a.VIEW_CANDIDATE
    near = ev4a.classify_ratios([1.0, 1.0, 1.0, 0.5, 0.5], 100)
    assert near["category"] == ev4a.VIEW_MOSTLY_AGREE


def test_standard_scale_tolerance():
    assert ev4a.standard_scale_match(49.0) == pytest.approx((50, 0.02))
    assert ev4a.standard_scale_match(52.0) == (None, None)
    assert ev4a.standard_scale_match(0.0) == (None, None)


def test_ratio_buckets_are_class_names_only():
    assert ev4a.ratio_bucket(0.5) in ev4a.RATIO_BUCKETS
    assert ev4a.ratio_bucket(1.0) == ev4a.RATIO_0_95_TO_1_05
    assert ev4a.ratio_bucket(None) == ev4a.RATIO_0_95_TO_1_05


# ---------------------------------------------------------------------------
# The extent never follows the printed value
# ---------------------------------------------------------------------------


def test_reading_extent_is_independent_of_the_printed_value():
    span = 1000.0 / (MM_PER_PT * 100)
    identity = make_row("a", printed_value=1000.0, span_pt=span)
    mutated = make_row("b", printed_value=500.0, span_pt=span)
    first = ev4a.reading_from_row(identity)
    second = ev4a.reading_from_row(mutated)
    assert first is not None and second is not None
    assert first.extent == second.extent
    assert first.ratio == pytest.approx(2.0 * second.ratio)


def test_ratio_for_extent_refuses_zero_span():
    assert ev4a.ratio_for_extent(1000.0, (10.0, 10.0), 100) is None
    assert ev4a.ratio_for_extent(1000.0, (0.0, 1.0), 0) is None


def test_ends_extent_from_persisted_terminations_matches_ev2d():
    row = make_row("a", printed_value=1000.0)
    reading = ev4a.reading_from_row(row)
    assert reading is not None
    assert reading.extent == ev2d.ends_extent(row)


# ---------------------------------------------------------------------------
# Privacy
# ---------------------------------------------------------------------------


def test_privacy_scan_of_a_results_shaped_payload():
    payload = {
        "phase": "EV-4A",
        "census": {
            "families": {"set-a": {"pages": 116, "candidates": 6}},
            "totals": {"candidates": 6},
        },
        "plants": {"totals": {"selected": 6, "candidate_after": 6}},
        "separation": {"pages": 497, "candidates": 6},
    }
    assert ev2c.published_privacy_scan(payload)["suspicious"] == 0
    flagged = dict(payload)
    flagged["census"] = {"file": "drawing.pdf", "value": "1000 mm"}
    assert ev2c.published_privacy_scan(flagged)["suspicious"] > 0


def test_published_results_file_is_clean_when_it_exists():
    path = TOOL_DIR.parent / "results_4a.json"
    if not path.exists():
        pytest.skip("results_4a.json has not been generated in this checkout")
    payload = json.loads(path.read_text(encoding="utf-8"))
    scan = ev2c.published_privacy_scan(payload)
    assert scan["suspicious"] == 0
    assert scan["percent_figures"] == 0
    assert scan["file_like"] == 0
