"""EV-4B unit tests: scale-attribution yield helpers (synthetic, tmp_path)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import ev2a_chain_contradiction as ev2a  # noqa: E402
import ev2c_recover_drift as ev2c  # noqa: E402
import ev4a_view_scale as ev4a  # noqa: E402
import ev4b_scale_attribution as ev4b  # noqa: E402

MM_PER_PT = ev4b.MM_PER_PT


def declaration(
    denominator: int,
    *,
    view_key: str = "view-1",
    kind: str = "view_declaration",
    scope: str = "view",
    cluster: str | None = None,
    bbox: tuple[float, float, float, float] | None = (0.0, 0.0, 10.0, 10.0),
) -> ev4b.Declaration:
    return ev4b.Declaration(
        denominator=denominator,
        kind=kind,
        owner_view_key=view_key,
        owner_scope=scope,
        cluster_id=cluster,
        bbox=bbox,
    )


# ---------------------------------------------------------------------------
# Step 1: elsewhere-consistent and its negatives
# ---------------------------------------------------------------------------


def test_elsewhere_consistent_positive():
    result = ev4a.classify_ratios([0.4, 0.4, 0.401], 50)
    assert result["category"] == ev4a.VIEW_CANDIDATE
    cls, matches = ev4b.class_of_candidate(
        result, [declaration(50), declaration(20, view_key="view-2")], 50
    )
    assert cls == ev4b.ELSEWHERE_CONSISTENT
    assert [item.denominator for item in matches] == [20]


def test_no_alternative_negative_when_implied_scale_is_not_standard():
    result = ev4a.classify_ratios([0.37, 0.37, 0.37], 50)
    assert result["category"] == ev4a.VIEW_CANDIDATE
    cls, matches = ev4b.class_of_candidate(
        result, [declaration(50), declaration(100)], 50
    )
    assert cls == ev4b.NO_ALTERNATIVE
    assert matches == []


def test_elsewhere_standard_only_negative():
    result = ev4a.classify_ratios([0.5, 0.5, 0.5], 50)
    assert result["category"] == ev4a.VIEW_CANDIDATE
    cls, matches = ev4b.class_of_candidate(result, [declaration(50)], 50)
    assert cls == ev4b.ELSEWHERE_STANDARD_ONLY
    assert matches == []


def test_non_candidate_view_has_no_alternative_class():
    result = ev4a.classify_ratios([1.0, 1.0, 1.0], 50)
    assert result["category"] == ev4a.VIEW_ALL_AGREE
    cls, _matches = ev4b.class_of_candidate(result, [declaration(50)], 50)
    assert cls == ""


def test_one_integer_step_is_not_a_material_different_declaration():
    assert ev4b.declaration_is_material(49, 50) is False
    assert ev4b.declaration_is_material(40, 50) is True


# ---------------------------------------------------------------------------
# Step 2: reading-level agreement and mixed views
# ---------------------------------------------------------------------------


def test_reading_buckets_are_disjoint():
    declarations = [declaration(50), declaration(40)]
    assert ev4b.reading_bucket(50.0, 50, declarations) == ev4b.READING_DECLARED_ONLY
    assert ev4b.reading_bucket(40.0, 50, declarations) == ev4b.READING_ALTERNATIVE_ONLY
    assert ev4b.reading_bucket(33.0, 50, declarations) == ev4b.READING_NEITHER


def test_reading_agreeing_at_two_declarations_is_both():
    declarations = [declaration(50), declaration(49)]
    assert ev4b.reading_bucket(49.5, 50, declarations) == ev4b.READING_BOTH


def test_mixed_view_reading_counts():
    declarations = [declaration(50), declaration(20)]
    implied = [50.0, 50.5, 20.0, 33.0]
    counts = {bucket: 0 for bucket in ev4b.READING_BUCKETS}
    for value in implied:
        counts[ev4b.reading_bucket(value, 50, declarations)] += 1
    assert counts[ev4b.READING_DECLARED_ONLY] == 2
    assert counts[ev4b.READING_ALTERNATIVE_ONLY] == 1
    assert counts[ev4b.READING_NEITHER] == 1
    assert counts[ev4b.READING_BOTH] == 0


def test_implied_reading_denominator_is_geometry_and_value_only():
    span = 1000.0 / (MM_PER_PT * 50)
    assert ev4b.implied_reading_denominator(1000.0, span) == pytest.approx(50.0)
    assert ev4b.implied_reading_denominator(1000.0, 0.0) is None
    assert ev4b.agrees_at_denominator(50.0, 50) is True
    assert ev4b.agrees_at_denominator(50.0, 40) is False


# ---------------------------------------------------------------------------
# Step 3: spatial discriminant and segment membership
# ---------------------------------------------------------------------------


def test_nearest_matching_declaration_is_chosen():
    near = declaration(20, view_key="view-2", bbox=(0.0, 0.0, 12.0, 12.0))
    far = declaration(21, view_key="view-3", bbox=(500.0, 500.0, 510.0, 510.0))
    chosen = ev4b.chosen_alternative([far, near], (10.0, 10.0, 12.0, 12.0))
    assert chosen is near


def test_nearer_class_alternative_assigned_tie_and_unknown():
    cluster = (100.0, 100.0, 110.0, 110.0)
    assigned = declaration(50, bbox=(400.0, 400.0, 410.0, 410.0))
    alternative = declaration(20, view_key="view-2", bbox=(95.0, 95.0, 115.0, 115.0))
    assert (
        ev4b.nearer_class(assigned, alternative, cluster)
        == ev4b.NEARER_ALTERNATIVE
    )
    assert (
        ev4b.nearer_class(alternative, assigned, cluster) == ev4b.NEARER_ASSIGNED
    )
    twin = declaration(20, view_key="view-2", bbox=(300.0, 400.0, 310.0, 410.0))
    twin_other = declaration(20, view_key="view-3", bbox=(400.0, 300.0, 410.0, 310.0))
    assert ev4b.nearer_class(twin, twin_other, cluster) == ev4b.NEARER_TIE
    assert ev4b.nearer_class(None, alternative, cluster) == ev4b.NEARER_UNKNOWN


def test_distance_ratio_buckets_are_classes_only():
    assert (
        ev4b.distance_ratio_bucket(10.0, 5.0)
        == ev4b.DISTANCE_ALTERNATIVE_NOT_FARTHER
    )
    assert ev4b.distance_ratio_bucket(10.0, 15.0) == ev4b.DISTANCE_1_TO_2
    assert ev4b.distance_ratio_bucket(10.0, 40.0) == ev4b.DISTANCE_2_TO_5
    assert ev4b.distance_ratio_bucket(10.0, 90.0) == ev4b.DISTANCE_OVER_5
    assert ev4b.distance_ratio_bucket(0.0, 90.0) == ev4b.DISTANCE_ASSIGNED_CONTAINS
    assert ev4b.distance_ratio_bucket(None, 90.0) == ev4b.DISTANCE_UNKNOWN


def test_segment_classification_uses_persisted_cluster_ids():
    same_view = declaration(50, view_key="view-1", cluster="c1")
    same_cluster = declaration(20, view_key="view-2", cluster="c1")
    other_cluster = declaration(20, view_key="view-3", cluster="c2")
    no_cluster = declaration(20, view_key="view-4")
    assert ev4b.segment_class(same_view, same_view) == ev4b.SEGMENT_SAME_VIEW
    assert ev4b.segment_class(same_view, same_cluster) == ev4b.SEGMENT_SAME_CLUSTER
    assert ev4b.segment_class(same_view, other_cluster) == ev4b.SEGMENT_DIFFERENT
    assert ev4b.segment_class(same_view, no_cluster) == ev4b.SEGMENT_UNKNOWN


# ---------------------------------------------------------------------------
# Step 4: duplicate-extent yield
# ---------------------------------------------------------------------------


def peer(key: str, low: float, high: float, *, footprint: bool) -> ev4b.ExtentPeer:
    return ev4b.ExtentPeer(
        annotation_key=key,
        boundaries=(low, high),
        has_footprint=footprint,
        status="supported",
    )


def test_r_i1_joinable_when_a_peer_shares_the_extent_and_a_footprint():
    peers = [
        peer("target", 10.0, 20.0, footprint=False),
        peer("other", 10.0, 20.0, footprint=True),
    ]
    assert (
        ev4b.r_i1_join_class("target", (10.0, 20.0), peers) == ev4b.RI1_JOINABLE
    )


def test_r_i1_without_a_footprint_is_not_a_group():
    peers = [
        peer("target", 10.0, 20.0, footprint=False),
        peer("other", 10.0, 20.0, footprint=False),
    ]
    assert (
        ev4b.r_i1_join_class("target", (10.0, 20.0), peers)
        == ev4b.RI1_NO_FOOTPRINT
    )


def test_r_i1_needs_a_second_annotation_on_exactly_the_same_extent():
    peers = [
        peer("target", 10.0, 20.0, footprint=True),
        peer("other", 10.6, 20.0, footprint=True),
    ]
    assert (
        ev4b.r_i1_join_class("target", (10.0, 20.0), peers)
        == ev4b.RI1_NOT_DUPLICATED
    )


# ---------------------------------------------------------------------------
# Step 4/5: counterfactual corroboration
# ---------------------------------------------------------------------------


def make_reading(
    key: str,
    *,
    printed: float,
    span: float,
    page: str = "page-1",
    view: str = "view-1",
    corroboration: str = "ambiguous",
) -> ev2a.Reading:
    return ev2a.Reading(
        annotation_key=key,
        page_uid=page,
        view_key=view,
        orientation="H",
        scale=50,
        printed_text="value",
        printed_value=printed,
        low=0.0,
        high=span,
        line=100.0,
        span_pt=span,
        status="supported",
        corroboration=corroboration,
        relative_error=None,
        value_free=True,
        plausible_count=1,
        terminations=2,
        text_bbox=None,
    )


def test_after_correction_uses_the_alternative_declaration_for_the_whole_view():
    span = 1000.0 / (MM_PER_PT * 20)
    reading = make_reading("a", printed=1000.0, span=span)
    assert ev4b.after_correction_corroborated(
        reading, {("page-1", "view-1"): 20}, False
    ) is True
    assert ev4b.after_correction_corroborated(
        reading, {("page-1", "view-1"): 50}, False
    ) is False
    assert ev4b.after_correction_corroborated(reading, {}, True) is True


class ChainStub:
    def __init__(self, segments, overall):
        self.segments = tuple(segments)
        self.overall = overall


def test_chain_is_complete_only_when_every_member_and_overall_are_corroborated():
    first = make_reading("a", printed=1000.0, span=10.0)
    second = make_reading("b", printed=1000.0, span=10.0)
    overall = make_reading("c", printed=2000.0, span=20.0)
    chain = ChainStub([first, second], overall)
    assert ev4b.chain_complete_after_correction(
        chain, {"a": True, "b": True, "c": True}
    )
    assert not ev4b.chain_complete_after_correction(
        chain, {"a": True, "b": False, "c": True}
    )
    assert not ev4b.chain_complete_after_correction(
        chain, {"a": True, "b": True, "c": False}
    )


# ---------------------------------------------------------------------------
# Privacy
# ---------------------------------------------------------------------------


def test_privacy_scan_of_a_results_shaped_payload():
    payload = {
        "phase": "EV-4B",
        "families": {"set-a": {"alternative_classes": {"elsewhere_consistent": 6}}},
        "totals": {"yield": {"rescued_readings": 12, "r_i1.joinable": 3}},
    }
    assert ev2c.published_privacy_scan(payload)["suspicious"] == 0
    flagged = dict(payload)
    flagged["file"] = "drawing.pdf"
    assert ev2c.published_privacy_scan(flagged)["suspicious"] > 0


def test_synthetic_results_written_to_tmp_path_are_clean(tmp_path: Path):
    payload = {
        "phase": "EV-4B",
        "generated_at": "2026-01-01T00:00:00Z",
        "method": {"yield_r_i1": "closed-footprint extent group"},
        "totals": {
            "alternative_classes": {
                "elsewhere_consistent": 7,
                "elsewhere_standard_only": 0,
                "no_alternative": 1,
            },
            "yield": {"rescued_readings": 0},
        },
        "privacy": {},
    }
    payload["privacy"] = ev2c.published_privacy_scan(payload)
    target = tmp_path / "results_4b.json"
    target.write_text(json.dumps(payload), encoding="utf-8")
    loaded = json.loads(target.read_text(encoding="utf-8"))
    assert ev2c.published_privacy_scan(loaded)["suspicious"] == 0


def test_published_results_file_is_clean_when_it_exists():
    path = TOOL_DIR.parent / "results_4b.json"
    if not path.exists():
        pytest.skip("results_4b.json has not been generated in this checkout")
    payload = json.loads(path.read_text(encoding="utf-8"))
    scan = ev2c.published_privacy_scan(payload)
    assert scan["suspicious"] == 0
    assert scan["percent_figures"] == 0
    assert scan["file_like"] == 0
