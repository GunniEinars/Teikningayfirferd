"""EV-13A — synthetic tests for the read-only OCR identity probe.

No OCR engine, no network and no real drawing is used. The tests pin the case list,
exercise the closed-list reason classification and the label/value structural facts,
and prove the engine never imports the DEV tool and that no text can reach its output.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

ENGINE_ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = ENGINE_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import ocr_identity_probe as probe  # noqa: E402

STAGE3_FAILING_TEST_IDS = {
    "test_real_raster_a3_titleblock_is_read",
    "test_real_large_raster_page_is_read[2384.0-1684.0-150-A1]",
    "test_real_large_raster_page_is_read[3370.0-2384.0-120-A0]",
    "test_real_long_identifier_is_read",
    "test_real_icelandic_titleblock_label_is_read",
    "test_real_rotated_raster_titleblock_recovers_identity[90]",
    "test_real_rotated_raster_titleblock_recovers_identity[270]",
    "test_real_skewed_raster_titleblock_recovers_identity",
    "test_real_mixed_native_and_rotated_scanned_titleblock",
    "test_real_rotated_region_and_line_provenance",
    "test_real_degraded_fixture_records_deskew_provenance_or_the_limitation",
    "test_real_deskew_disabled_still_reads_the_degraded_fixture",
}


def _run(text: str, x0: float, y0: float, x1: float, y1: float):
    return SimpleNamespace(
        text=text,
        x0=x0,
        y0=y0,
        x1=x1,
        y1=y1,
        evidence_origin="ocr",
    )


def _obs(text: str, bbox: tuple[float, float, float, float], role: str):
    return SimpleNamespace(raw_text=text, bbox=bbox, role=role)


def test_case_list_covers_exactly_the_measured_failures():
    stage3 = {
        test_id
        for case in probe.CASES
        for test_id in case["test_ids"]
        if not test_id.startswith("test_merged")
    }
    assert stage3 == STAGE3_FAILING_TEST_IDS
    verkis = [
        case for case in probe.CASES if case["case_id"] == "verkis_merged_label"
    ]
    assert len(verkis) == 1
    assert "test_merged_ocr_verkis_label_recovers_project_metadata" in (
        verkis[0]["test_ids"][0]
    )
    for case in probe.CASES:
        assert case["printed_identifier"]
        assert case["page_w"] > 0 and case["page_h"] > 0
        assert case["builder"] in {
            "raster_text",
            "rotated",
            "skewed",
            "mixed_rotated",
            "deskew",
            "verkis",
        }


def test_binding_facts_detects_left_clipped_identity_reading():
    runs = [_run("WING NO.", 547.3, 831.6, 619.7, 851.0)]
    observations = [
        _obs("DRAWING NO.", (519.1, 831.3, 620.3, 851.1), "body"),
        _obs("A-101", (517.0, 849.3, 582.5, 874.9), "body"),
    ]
    facts = probe.binding_facts(
        runs, observations, profile_name="default", printed_identifier="A-101"
    )
    assert facts["drawing_label_runs"] == 0
    assert facts["label_token_in_identity_runs"] is False
    assert facts["label_token_in_observations"] is True
    assert facts["printed_value_in_identity_runs"] is False
    assert facts["printed_value_in_observations"] is True
    assert facts["identity_text_fragment_rows"] >= 1
    assert facts["complete_reading_in_other_role"] >= 1


def test_binding_facts_detects_merged_label_run():
    runs = [
        _run("VERKFANG 17184TEIKNING", 2050.0, 1606.0, 2190.0, 1621.0),
        _run("C50.030", 2245.0, 1606.0, 2303.0, 1621.0),
    ]
    facts = probe.binding_facts(
        runs, [], profile_name="verkis_is", printed_identifier="C50.030"
    )
    assert facts["drawing_label_runs"] == 0
    assert facts["merged_label_run"] is True
    assert facts["label_token_in_identity_runs"] is True
    assert facts["printed_value_in_identity_runs"] is True


def test_classify_reason_lists_identity_evidence_loss():
    facts = {
        "drawing_label_runs": 0,
        "printed_value_in_identity_runs": False,
        "complete_reading_in_other_role": 3,
        "merged_label_run": False,
    }
    result = probe.classify_reason(
        facts, qualification=None, failed_checks=[]
    )
    assert result == {
        "reason_class": "other",
        "detail": "identity_evidence_lacks_printed_pair",
    }
    assert result["reason_class"] in probe.REASON_CLASSES


def test_classify_reason_merged_label():
    facts = {
        "drawing_label_runs": 0,
        "printed_value_in_identity_runs": True,
        "complete_reading_in_other_role": 0,
        "merged_label_run": True,
    }
    qualification = {
        "checks": {
            "labelled_field": False,
            "single_admitted_candidate": False,
            "field_context": False,
        }
    }
    result = probe.classify_reason(
        facts,
        qualification=qualification,
        failed_checks=["labelled_field", "single_admitted_candidate", "field_context"],
    )
    assert result["reason_class"] == "label_not_detected"
    assert result["detail"] == "label_text_merged_into_adjacent_run"
    assert result["reason_class"] in probe.REASON_CLASSES


def test_classify_reason_other_checks_stay_in_closed_list():
    facts = {"drawing_label_runs": 1, "printed_value_in_identity_runs": True}
    base = {
        "labelled_field": True,
        "single_admitted_candidate": True,
        "field_context": True,
        "ocr_confidence_ok": True,
    }
    multiple = probe.classify_reason(
        facts,
        qualification={"checks": {**base, "single_admitted_candidate": False}},
        failed_checks=["single_admitted_candidate"],
    )
    confidence = probe.classify_reason(
        facts,
        qualification={"checks": {**base, "ocr_confidence_ok": False}},
        failed_checks=["ocr_confidence_ok"],
    )
    assert multiple["reason_class"] == "multiple_admitted_candidates"
    assert confidence["reason_class"] == "confidence_below_bar"
    for result in (multiple, confidence):
        assert result["reason_class"] in probe.REASON_CLASSES


def test_public_record_is_an_allowlist():
    private = {
        "case_id": "example",
        "raw_text": "A-101",
        "printed_identifier": "A-101",
        "drawing_title": "secret",
        "file_name": "x.pdf",
    }
    assert probe._public_record(private) == {"case_id": "example"}


def test_verkis_record_is_deterministic_and_text_free(tmp_path):
    case = next(c for c in probe.CASES if c["case_id"] == "verkis_merged_label")
    first = probe._run_verkis_case(case)
    second = probe._run_verkis_case(case)
    assert json.dumps(probe._public_record(first), sort_keys=True) == json.dumps(
        probe._public_record(second), sort_keys=True
    )
    out = tmp_path / "probe"
    json_path, tsv_path = probe.write_outputs([first, second], out)
    text = json_path.read_text(encoding="utf-8")
    assert "C50.030" not in text
    assert "raw_text" not in text
    assert '"identity_present": false' in text
    assert tsv_path.is_file()
    json2_path, _ = probe.write_outputs([first, second], tmp_path / "probe2")
    assert json_path.read_bytes() == json2_path.read_bytes()


def test_engine_does_not_import_the_probe():
    engine_dir = ENGINE_ROOT / "bim_engine"
    offenders = []
    for path in engine_dir.glob("*.py"):
        if "ocr_identity_probe" in path.read_text(encoding="utf-8", errors="ignore"):
            offenders.append(path.name)
    assert offenders == []


def test_reason_classes_are_the_phase_closed_list():
    assert probe.REASON_CLASSES == (
        "label_not_detected",
        "label_detected_not_adjacent",
        "value_split_across_observations",
        "multiple_admitted_candidates",
        "field_context_missing",
        "confidence_below_bar",
        "other",
    )
