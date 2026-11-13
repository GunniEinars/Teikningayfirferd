"""Unit tests for EV-1C diagnosis helpers (synthetic data only)."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Sequence

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import ev1c_diagnose as diagnose  # noqa: E402
from bim_engine.level_consistency import (  # noqa: E402
    LevelComparison,
    LevelConsistencyResult,
    LevelMarker,
    PageLevelSet,
)


def _plan(**overrides):
    plan = {
        "mutation_id": "m1",
        "class_name": "element_mark_dimension",
        "page_uid": "p2",
        "bbox": [10.0, 10.0, 20.0, 15.0],
        "identity": "TYPELEVEL:U2",
        "detectability_reason": "same_subject_on_another_sheet",
    }
    plan.update(overrides)
    return plan


def test_strict_detectable_requires_a_counterpart_on_another_sheet() -> None:
    assert diagnose.strict_detectable(_plan())
    assert diagnose.strict_detectable(
        _plan(detectability_reason="same_chain_identity_on_another_sheet")
    )
    assert not diagnose.strict_detectable(
        _plan(detectability_reason="same_page_duplicate_extent_structure")
    )
    assert not diagnose.strict_detectable(_plan(detectability_reason="subject_only_on_this_sheet"))
    assert not diagnose.strict_detectable(_plan(detectability_reason=""))


def test_identity_matching_is_value_independent_and_never_empty() -> None:
    tokens = {"TYPELEVEL:U2", "U3", "concrete_cover"}
    assert diagnose.identity_matches_comparison("TYPELEVEL:U2", tokens)
    assert diagnose.identity_matches_comparison("U3", tokens)
    assert diagnose.identity_matches_comparison("TYPELEVEL:", tokens) is False
    assert diagnose.identity_matches_comparison("", tokens) is False
    assert diagnose.identity_matches_comparison("TYPELEVEL:U9", tokens) is False


def test_engine_confirmed_requires_one_of_the_four_completed_checks() -> None:
    annotations = [
        {
            "annotation_key": "a1",
            "page_uid": "p2",
            "text_bbox": [10.0, 10.0, 20.0, 15.0],
        }
    ]
    common = dict(
        level_ranks={},
        annotations=annotations,
    )
    confirmed, checks = diagnose.engine_confirmed(
        _plan(), tokens={"TYPELEVEL:U2"}, chain_keys=set(), duplicate_keys=set(), **common
    )
    assert confirmed and checks == ("persisted_comparison",)

    confirmed, checks = diagnose.engine_confirmed(
        _plan(), tokens=set(), chain_keys={"a1"}, duplicate_keys=set(), **common
    )
    assert confirmed and checks == ("rj1_chain",)

    confirmed, checks = diagnose.engine_confirmed(
        _plan(), tokens=set(), chain_keys=set(), duplicate_keys={"a1"}, **common
    )
    assert confirmed and checks == ("ri1_duplicate_extent",)

    confirmed, checks = diagnose.engine_confirmed(
        _plan(identity="", page_uid="p9"),
        tokens=set(),
        chain_keys=set(),
        duplicate_keys=set(),
        **common,
    )
    assert not confirmed and checks == ()


def test_level_engine_confirmed_uses_compared_rank_coverage() -> None:
    plan = _plan(
        class_name="named_level",
        identity="LEVEL_RANK:2",
        page_uid="p1",
        bbox=[10.0, 10.0, 20.0, 15.0],
    )
    confirmed, checks = diagnose.engine_confirmed(
        plan,
        tokens=set(),
        chain_keys=set(),
        duplicate_keys=set(),
        level_ranks={"p1": {0, 1, 2}},
        annotations=[],
    )
    assert confirmed and checks == ("rj6_level",)


def test_annotation_reason_category_is_bounded_and_never_copies_the_reason() -> None:
    ambiguous = {
        "status": "ambiguous",
        "reason": "sheet 4821 value 2020 conflicts with scale",
        "evidence_json": {
            "measurement_corroboration": {"status": "contradicted"},
            "candidate_selection": {"plausible_geometry_count": 1, "geometry_stable": True},
            "view": {"status": "explicit"},
        },
    }
    category = diagnose.annotation_reason_category(ambiguous)
    assert category == "ambiguous_value_contradicts_span_scale"
    assert "4821" not in category and "2020" not in category

    observed = {
        "status": "observed",
        "reason": "",
        "evidence_json": {"candidate_selection": {"plausible_geometry_count": 0}},
    }
    assert diagnose.annotation_reason_category(observed) == "observed_no_plausible_dimension_line"

    supported = {
        "status": "supported",
        "reason": "",
        "evidence_json": {
            "geometric_subject": {"admission": "refused"},
            "mark_association": {"status": "associated"},
        },
    }
    assert diagnose.annotation_reason_category(supported).startswith(
        "supported_subject_not_admitted:"
    )


def _marker(page: str, value_mm: float, text: str, rank: int) -> LevelMarker:
    return LevelMarker(
        page_uid=page,
        role="GK",
        value_mm=value_mm,
        text=text,
        block_no=0,
        line_no=rank,
        span_no=0,
        bbox=(0.0, float(rank), 10.0, float(rank) + 1.0),
        drawing_identifier=f"D-{page}",
        series_key="S",
    )


def _level_result(second: Sequence[float], *, comparison_rank: int = 1) -> LevelConsistencyResult:
    left = PageLevelSet(
        page_uid="p1",
        drawing_identifier="D-1",
        series_key="S",
        markers=(
            _marker("p1", 0.0, "GK +0.000", 0),
            _marker("p1", 3000.0, "GK +3.000", 1),
            _marker("p1", 6000.0, "GK +6.000", 2),
        ),
        project_key="P",
        project_authority="native",
    )
    right_markers = (
        _marker("p2", 0.0, "GK +0.000", 0),
        _marker("p2", second[0], f"GK +{second[0] / 1000.0:.3f}", 1),
        _marker("p2", second[1], "GK +6.000", 2),
    )
    right_markers = tuple(sorted(right_markers, key=lambda marker: marker.value_mm))
    right = PageLevelSet(
        page_uid="p2",
        drawing_identifier="D-2",
        series_key="S",
        markers=right_markers,
        project_key="P",
        project_authority="single_native_project_in_run",
    )
    comparison = LevelComparison(
        source=left,
        target=right,
        rank=comparison_rank,
        source_marker=left.markers[comparison_rank],
        target_marker=right.markers[comparison_rank],
        source_mm=left.markers[comparison_rank].value_mm,
        target_mm=right.markers[comparison_rank].value_mm,
        difference_mm=right.markers[comparison_rank].value_mm
        - left.markers[comparison_rank].value_mm,
        agreeing_ranks=(0, 2),
        level_count=3,
    )
    return LevelConsistencyResult(
        page_sets=(left, right), comparisons=(comparison,), pages_examined=2
    )


def test_level_diagnosis_covers_a_completed_check_without_a_new_finding() -> None:
    result = _level_result([3020.0, 6000.0])
    diagnosis = diagnose.level_diagnosis(
        result, page_uid="p2", original_rank=1, new_text="GK +3.020"
    )
    assert diagnosis["page_set_formed"]
    assert diagnosis["project_authority"] == "single_native_project_in_run"
    assert diagnosis["rank_covered_by_check"]
    assert diagnosis["mutated_rank"] == 1
    assert not diagnosis["rank_order_changed"]
    assert diagnosis["outcome"] == "completed_check_covers_rank_without_a_new_finding"


def test_level_diagnosis_detects_rank_order_change() -> None:
    result = _level_result([7100.0, 6000.0])
    diagnosis = diagnose.level_diagnosis(
        result, page_uid="p2", original_rank=1, new_text="GK +7.100"
    )
    assert diagnosis["rank_order_changed"]
    assert diagnosis["mutated_rank"] == 2
    assert diagnosis["outcome"] == "rank_order_changed"


def test_level_rank_parsing() -> None:
    assert diagnose.level_rank("LEVEL_RANK:2") == 2
    assert diagnose.level_rank("TYPELEVEL:U2") is None
    assert diagnose.level_rank("") is None


def test_privacy_scan_flags_a_canary_and_accepts_counts() -> None:
    clean = {
        "totals": {"signature": 3, "family": "set-a"},
        "note": "Counts only.",
    }
    assert diagnose.privacy_scan(clean, ["4821"])["suspicious"] == 0
    dirty = {"reason": "sheet 4821", "totals": {"n": 1}}
    assert diagnose.privacy_scan(dirty, ["4821"])["suspicious"] == 1


def _chain_plan(**overrides):
    plan = {
        "mutation_id": "rj1:1",
        "class_name": "chain_member",
        "old_text": "300",
        "new_text": "301",
        "delta": 1.0,
        "relative_delta": round(1.0 / 300.0, 6),
    }
    plan.update(overrides)
    return plan


def test_realised_delta_guard_accepts_a_real_plan_and_rejects_the_ev1c_leak() -> None:
    assert diagnose.plan_realised_delta_ok(_chain_plan())
    # The EV-1C defect: the planted text came from another segment's value.
    leaked = _chain_plan(new_text="576", delta=1.0, relative_delta=round(1.0 / 300.0, 6))
    assert not diagnose.plan_realised_delta_ok(leaked)
    the_other_leak = _chain_plan(old_text="1010", new_text="586", delta=18.0,
                                relative_delta=round(18.0 / 1010.0, 6))
    assert not diagnose.plan_realised_delta_ok(the_other_leak)


def test_realised_delta_guard_checks_levels_in_millimetres() -> None:
    good = {
        "class_name": "named_level",
        "old_text": "GK +41.000",
        "new_text": "GK +41.020",
        "delta": 20.0,
        "relative_delta": None,
    }
    assert diagnose.plan_realised_delta_ok(good)
    wrong = dict(good, new_text="GK +41.050")
    assert not diagnose.plan_realised_delta_ok(wrong)


def test_guard_splits_plans_and_counts_rejections() -> None:
    good = _chain_plan(mutation_id="good")
    bad = _chain_plan(mutation_id="bad", new_text="576")
    accepted, rejected = diagnose.apply_realised_delta_guard([good, bad])
    assert [plan["mutation_id"] for plan in accepted] == ["good"]
    assert [plan["mutation_id"] for plan in rejected] == ["bad"]


def test_rj1_window_is_empty_or_non_empty_from_the_engine_constants() -> None:
    assert diagnose._DIMENSION_TOLERANCE == 0.02
    assert diagnose.rj1_admissible_window(10.0, 1.0) is None
    assert diagnose.rj1_admissible_window(1000.0, 2.0) == (2.0, 20.0)
    assert diagnose.rj1_window(10.0, 1.0) is None
    window = diagnose.rj1_window(1000.0, 2.0)
    assert window is not None
    low, high = window
    assert low > 2.0 and high < 20.0

    magnitudes = dict(diagnose.rj1_magnitudes(1000.0, 2.0, 1.0))
    assert set(magnitudes) == {"within_allowance", "admissible_window", "above_admission"}
    assert magnitudes["within_allowance"] <= 2.0
    assert low < magnitudes["admissible_window"] < high
    assert 0.03 * 1000.0 <= magnitudes["above_admission"] <= 0.05 * 1000.0

    empty = dict(diagnose.rj1_magnitudes(10.0, 1.0, 1.0))
    assert set(empty) == {"within_allowance", "above_admission"}
    # A 2-segment chain has allowance 1.5 mm: one printed step is the only
    # safe within-allowance change (a 1.5 mm change would round to 2 mm).
    assert diagnose.rj1_magnitudes(1000.0, 1.5, 1.0)[0][1] == 1.0


def _r6_finding(**overrides):
    finding = {
        "fingerprint": "f1",
        "source_page_uid": "p1",
        "target_page_uid": "p2",
        "rank": 2,
        "difference_mm": 20.0,
        "source_bbox": [0.0, 0.0, 10.0, 10.0],
        "target_bbox": None,
    }
    finding.update(overrides)
    return finding


def test_r_j6_strict_attribution_never_uses_the_rank_fallback() -> None:
    finding = _r6_finding()
    far_box = [400.0, 400.0, 410.0, 410.0]
    assert diagnose.r_j6_finding_at([finding], "p2", far_box, 2, allow_rank=False) is None
    fallback = diagnose.r_j6_finding_at([finding], "p2", far_box, 2, allow_rank=True)
    assert fallback is not None
    near = diagnose.r_j6_finding_at([finding], "p2", [1.0, 1.0, 5.0, 5.0], 2, allow_rank=False)
    assert near is not None


def test_published_results_files_are_counts_only() -> None:
    base = Path(__file__).resolve().parents[1]
    numeric = re.compile(r"^[+\-]?\d{1,9}(?:[.,]\d+)?$")
    millimetres = re.compile(r"\d+(?:[.,]\d+)?\s*mm\b", re.IGNORECASE)
    for name in ("results.json", "results_1c.json"):
        payload = diagnose._load(base / name)
        assert diagnose.privacy_scan(payload)["suspicious"] == 0
        strings: list[str] = []

        def walk(value) -> None:
            if isinstance(value, str):
                strings.append(value)
            elif isinstance(value, dict):
                for item in value.values():
                    walk(item)
            elif isinstance(value, (list, tuple)):
                for item in value:
                    walk(item)

        walk(payload)
        assert not [text for text in strings if numeric.match(text)]
        assert not [text for text in strings if millimetres.search(text)]

    step3 = diagnose._load(base / "results_1c.json")["step3_new_mutation_classes"]
    assert step3["windows"]["totals"]["chains"] > 0
    assert "plan_rejected_realised_delta" in step3
