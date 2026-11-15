"""EV-13B — synthetic tests for the read-only prior-attribution tool.

No OCR engine, no network and no real drawing is used. The tests pin the case
list, exercise the geometry/overlap/cause helpers, prove the counterfactual
copy edits only the disposable copy, and prove that no text can reach the
committed snapshot and that the engine never imports the DEV tool.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ENGINE_ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = ENGINE_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import ocr_identity_probe as probe  # noqa: E402
import ocr_prior_attribution as attribution  # noqa: E402


def test_case_list_matches_the_ev13a_records():
    assert len(attribution.cases()) == 11
    assert [c["case_id"] for c in attribution.cases()] == [
        c["case_id"] for c in probe.CASES
    ]
    stage3 = {
        test_id
        for case in attribution.cases()
        for test_id in case["test_ids"]
        if not test_id.startswith("test_merged")
    }
    assert len(stage3) == 12


def test_raster_fixture_block_rectangle_fractions():
    case = next(c for c in attribution.cases() if c["case_id"] == "stage3_raster_a3")
    rect = attribution.block_rect(case)
    assert rect[0] < rect[2] and rect[1] < rect[3]
    frame = (float(case["page_w"]), float(case["page_h"]))
    fraction = attribution._fraction_rect(rect, frame)
    assert 0.615 <= fraction[0] <= 0.625
    assert 0.695 <= fraction[1] <= 0.705
    assert 0.65 < fraction[2] < 0.80
    assert fraction[3] < 0.90


def test_rotated_fixture_block_sits_mostly_outside_the_right_edge_priors():
    frame_270 = (842.0, 1191.0)
    case_270 = next(c for c in attribution.cases() if c["case_id"] == "stage3_rotated_270")
    rect_270 = attribution.block_rect(case_270)
    fraction_270 = attribution._fraction_rect(rect_270, frame_270)
    assert fraction_270[2] < attribution.PRIOR_LEFT_CURRENT
    prior = (
        frame_270[0] * attribution.PRIOR_LEFT_CURRENT,
        frame_270[1] * attribution.PRIOR_TOP_FRACTION,
        frame_270[0],
        frame_270[1],
    )
    _width, area = attribution.overlap_fractions(rect_270, prior)
    assert area == 0.0

    case_90 = next(c for c in attribution.cases() if c["case_id"] == "stage3_rotated_90")
    rect_90 = attribution.block_rect(case_90)
    _width_90, area_90 = attribution.overlap_fractions(rect_90, prior)
    assert 0.0 < area_90 < 0.25


def test_overlap_fractions_and_layout():
    block = (60.0, 60.0, 70.0, 80.0)
    half = (65.0, 0.0, 100.0, 100.0)
    width, area = attribution.overlap_fractions(block, half)
    assert width == 0.5
    assert area == 0.5
    assert attribution.layout_for(area) == "partly_inside"
    assert attribution.layout_for(0.0) == "outside"
    assert attribution.layout_for(0.99) == "mostly_inside"
    _w, outside = attribution.overlap_fractions(block, (0.0, 0.0, 10.0, 10.0))
    assert outside == 0.0


def test_classify_zero_cause_uses_the_closed_list():
    rows_outside = [
        {"status": "inspected_no_text", "inspection_class": "blank", "area_fraction": 0.0}
    ]
    outside = attribution.classify_zero_cause(
        prior_rows=rows_outside,
        best_area_fraction=0.0,
        any_text_produced=False,
        rotations_attempted=0,
        planned_rotations=4,
    )
    assert outside["cause_class"] == "block_outside_prior"

    clipped = attribution.classify_zero_cause(
        prior_rows=[
            {"status": "completed", "inspection_class": "content", "area_fraction": 0.66}
        ],
        best_area_fraction=0.66,
        any_text_produced=False,
        rotations_attempted=4,
        planned_rotations=4,
    )
    assert clipped["cause_class"] == "block_clipped_partially"

    inspected = attribution.classify_zero_cause(
        prior_rows=[
            {"status": "inspected_no_text", "inspection_class": "blank", "area_fraction": 1.0}
        ],
        best_area_fraction=1.0,
        any_text_produced=False,
        rotations_attempted=0,
        planned_rotations=4,
    )
    assert inspected["cause_class"] == "crop_inspected_as_no_text"

    empty = attribution.classify_zero_cause(
        prior_rows=[
            {"status": "no_text", "inspection_class": "content", "area_fraction": 1.0}
        ],
        best_area_fraction=1.0,
        any_text_produced=False,
        rotations_attempted=4,
        planned_rotations=4,
    )
    assert empty["cause_class"] == "rotation_attempts_exhausted"

    produced = attribution.classify_zero_cause(
        prior_rows=[
            {"status": "completed", "inspection_class": "content", "area_fraction": 1.0}
        ],
        best_area_fraction=1.0,
        any_text_produced=True,
        rotations_attempted=4,
        planned_rotations=4,
    )
    assert produced["cause_class"] == "other"
    assert produced["cause_detail"] == "prior_produced_text"

    clipped_with_text = attribution.classify_zero_cause(
        prior_rows=[
            {"status": "completed", "inspection_class": "content", "area_fraction": 0.7}
        ],
        best_area_fraction=0.7,
        any_text_produced=True,
        rotations_attempted=4,
        planned_rotations=4,
    )
    assert clipped_with_text["cause_class"] == "block_clipped_partially"

    for result in (outside, clipped, inspected, empty, produced, clipped_with_text):
        assert result["cause_class"] in attribution.CAUSE_CLASSES


def test_retarget_prior_text_only_replaces_the_prior_literal():
    text = (
        "a = (x0 + width * 0.65, y0 + height * 0.48, x1, y1)\n"
        "b = (x0 + width * 0.65, y0, x1, y0 + height * 0.52)\n"
    )
    updated, count = attribution.retarget_prior_text(text, 0.52)
    assert count == 2
    assert updated.count("width * 0.52") == 2
    assert "width * 0.65" not in updated
    assert "height * 0.48" in updated and "height * 0.52" in updated
    assert text.count("width * 0.65") == 2
    try:
        attribution.retarget_prior_text("width * 0.65", 0.52)
    except ValueError:
        pass
    else:  # pragma: no cover - the literal count guard must fail closed
        raise AssertionError("a wrong literal count must raise")


def test_prepare_copy_edits_only_the_disposable_copy(tmp_path):
    source = tmp_path / "source" / "bim_engine"
    source.mkdir(parents=True)
    original = (
        "a = (x0 + width * 0.65, y0 + height * 0.48, x1, y1)\n"
        "b = (x0 + width * 0.65, y0, x1, y0 + height * 0.52)\n"
    )
    (source / "ocr_integration.py").write_text(original, encoding="utf-8")
    destination = attribution.prepare_copy(
        source_engine=source,
        copy_root=tmp_path / "copy",
        tag="cf052",
        prior_left=0.52,
    )
    copy_text = (destination / "bim_engine" / "ocr_integration.py").read_text(
        encoding="utf-8"
    )
    assert copy_text.count("width * 0.52") == 2
    assert (source / "ocr_integration.py").read_text(encoding="utf-8") == original
    marker = json.loads((destination / "counterfactual.json").read_text(encoding="utf-8"))
    assert marker["literals_replaced"] == 2
    assert marker["prior_left"] == 0.52


def test_public_record_is_an_allowlist():
    private = {
        "case_id": "example",
        "raw_text": "A-101",
        "printed_identifier": "A-101",
        "drawing_title": "secret",
        "file_name": "x.pdf",
    }
    assert attribution.public_record(
        private, attribution.BASELINE_PUBLIC_FIELDS
    ) == {"case_id": "example"}


def test_verkis_record_is_deterministic_and_text_free(tmp_path):
    case = next(c for c in attribution.cases() if c["case_id"] == "verkis_merged_label")
    first = attribution._run_verkis_case(case, prior_left_expected=0.65)
    second = attribution._run_verkis_case(case, prior_left_expected=0.65)
    assert json.dumps(
        attribution.public_record(first, attribution.BASELINE_PUBLIC_FIELDS),
        sort_keys=True,
    ) == json.dumps(
        attribution.public_record(second, attribution.BASELINE_PUBLIC_FIELDS),
        sort_keys=True,
    )
    out = tmp_path / "baseline"
    path = attribution.write_baseline([first, second], out)
    text = path.read_text(encoding="utf-8")
    assert "C50.030" not in text
    assert "raw_text" not in text
    assert '"identity_present": false' in text
    again = attribution.write_baseline([first, second], tmp_path / "baseline2")
    assert path.read_bytes() == again.read_bytes()


def test_engine_does_not_import_the_tool():
    engine_dir = ENGINE_ROOT / "bim_engine"
    offenders = []
    for path in engine_dir.glob("*.py"):
        if "ocr_prior_attribution" in path.read_text(encoding="utf-8", errors="ignore"):
            offenders.append(path.name)
    assert offenders == []
