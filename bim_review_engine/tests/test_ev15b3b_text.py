"""EV-15B-3b — PDF comparison text and technical body in English.

The golden was captured from the un-converted comparison helpers; ``locale="is"``
must reproduce every branch byte for byte. English must render the same claims
without Icelandic letters. No database, drawing or network is used.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from bim_engine import presentation_is
from bim_engine.messages import cat_report_comparison as RCM
from tests._ev15b3b_cases import NAMES, run_case
from tests._msg_golden import ICELANDIC_ONLY, assert_matches_golden

GOLDEN = "ev15b3b_text_is.json"
PRESENTATION_EN = (
    Path(__file__).resolve().parents[2] / "desktop" / "src" / "presentation_en.json"
)
_SECTIONS = {
    "state": "comparison_states",
    "outcome": "comparison_outcomes",
    "authority": "comparison_authorities",
    "value": "comparison_values",
    "ctype": "comparison_types",
    "direction": "directions",
    "property": "properties",
    "note": "comparison_notes",
    "groupnote": "comparison_group_notes",
    "human": "human_review",
    "fallback": "fallbacks",
}


def test_catalogue_labels_mirror_the_shared_presentation_contract():
    """The English vocabulary is the interface's own; the Icelandic side is exact."""
    english = json.loads(PRESENTATION_EN.read_text(encoding="utf-8"))
    icelandic = presentation_is._data()
    for prefix, section in _SECTIONS.items():
        labels = RCM.LABELS[prefix]
        assert set(labels) == set(icelandic[section]), prefix
        for code, factory in labels.items():
            message = factory()
            assert message.render("is") == icelandic[section][code], (prefix, code)
            assert message.render("en") == english[section][code], (prefix, code)


@pytest.mark.parametrize("name", NAMES)
def test_icelandic_text_is_byte_identical(name):
    assert_matches_golden(GOLDEN, name, run_case(name))


@pytest.mark.parametrize("name", NAMES)
def test_english_text_has_no_icelandic_letters(name):
    produced = run_case(name, "en")
    assert produced
    # ``detail_icelandic_reason`` keeps the stored Icelandic reason verbatim in
    # the technical record (declared data; the friendly row uses the fallback).
    allowed = (
        produced.get("Technical record", "")
        if name == "detail_icelandic_reason"
        else ""
    )
    for key, text in produced.items():
        if not text:
            continue  # an empty optional line
        if allowed and text == allowed:
            continue
        assert not ICELANDIC_ONLY.search(text), f"{name}.{key}: {text!r}"


def test_english_comparison_keeps_the_advisory_claim():
    rows = run_case("detail_different_measurement", "en")
    assert rows["Result and authority"].startswith("Possible difference")
    assert " · authority: " in rows["Result and authority"]
    mechanical = rows["Mechanical explanation"]
    assert "not the same" in mechanical
    assert "possible inconsistency" in mechanical
    assert "error" not in mechanical.lower()
    assert "confirmed" not in mechanical.lower()
    # Duplicate and grid text are explicit that this is not a confirmed defect.
    duplicate = run_case("detail_duplicate_authoritative", "en")["Duplicate submission"]
    assert "This is not a confirmed design defect." in duplicate
    assert "already confirmed native on both documents" in duplicate
    grid = run_case("detail_grid", "en")["Grid correspondence"]
    assert "type-level agreement" in grid
    assert "not a confirmed physical grid line" in grid
    assert "not engineering approval" in grid


def test_english_equal_comparison_is_not_design_approval():
    rows = run_case("detail_equal_measurement", "en")
    assert rows["Result and authority"].startswith("Comparison complete — values correspond")
    caveat = rows["Limitations and engineering review"]
    assert "but not the validity of the design as a whole" in caveat
    assert "Limitations and engineering review" in rows


def test_english_stale_comparison_is_marked():
    rows = run_case("detail_stale", "en")
    assert rows["Data status"].startswith("STALE — not confirmed in the current analysis")
    assert "source_content_changed" in rows["Data status"]


def test_english_reason_is_mapped_and_unmapped_stays_technical():
    mapped = run_case("detail_equal_measurement", "en")["Recorded explanation"]
    assert "mechanical comparison confirmed" in mapped.lower()
    unmapped = run_case("detail_unmapped_reason", "en")["Recorded explanation"]
    assert "technical record" in unmapped
    assert "reason=a future engine explanation" in run_case(
        "detail_unmapped_reason", "en"
    )["Technical record"]


def test_english_side_and_location_text():
    side = run_case("side_duplicate", "en")["label"]
    assert "submitted 2026-01-01" in side
    assert "unknown" not in side
    assert run_case("side_unknown", "en")["label"] == "unknown drawing"
    location = run_case("location_point", "en")["text"]
    assert "location: exact" in location
    assert run_case("location_none", "en")["text"].endswith("no coordinates recorded · location: sheet only")


def test_english_coverage_page_and_scope_labels():
    assert run_case("coverage_normal", "en")["text"] == "10 of 12 pages evaluated"
    assert run_case("coverage_not_evaluated", "en")["text"] == (
        "12 pages recorded; reading coverage of this run is not assessed"
    )
    assert run_case("scope_confirmed", "en")["label"] == "confirmed findings"
    assert run_case("scope_all", "en")["label"] == "all findings"
    assert run_case("scope_refined", "en")["label"] == (
        "confirmed findings, findings requiring further investigation"
    )
    assert run_case("incl_yes", "en")["value"] == "Yes"
    assert run_case("incl_no", "en")["value"] == "No"
