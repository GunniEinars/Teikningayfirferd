"""EV-15B-3c — cover, summaries, issue groups, package review and finding blocks.

The golden was captured from the un-converted producers; ``locale="is"`` must
reproduce every branch byte for byte. English must render the same labels and
claims without Icelandic letters. No database, drawing or network is used.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from bim_engine import presentation_is
from bim_engine import report_pdf as rp
from bim_engine.messages import cat_report_cover as RCV
from bim_engine.messages import cat_report_presentation as RPC
from tests._ev15b3c_cases import NAMES, run_case
from tests._msg_golden import ICELANDIC_ONLY, assert_matches_golden

GOLDEN = "ev15b3c_text_is.json"
DESKTOP = Path(__file__).resolve().parents[2] / "desktop" / "src"


def _labels_icelandic(mapping: dict, expected: dict) -> None:
    assert set(mapping) == set(expected)
    for code, factory in mapping.items():
        assert factory().render("is") == expected[code], code


def _i18n_values(path: Path, prefix: str) -> dict[str, str]:
    pattern = re.compile(r'^\s*"(' + re.escape(prefix) + r'[^"]+)":\s*"((?:[^"\\]|\\.)*)"')
    values = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        match = pattern.match(line)
        if match:
            values[match.group(1)[len(prefix):]] = match.group(2)
    return values


def test_catalogue_icelandic_is_the_report_source():
    _labels_icelandic(RPC.SEVERITY, rp.SEVERITY_IS)
    _labels_icelandic(RPC.CONFIDENCE, rp.CONFIDENCE_IS)
    _labels_icelandic(RPC.REVIEW_STATUS, rp.REVIEW_STATUS_IS)
    _labels_icelandic(RPC.CATEGORY, rp.CATEGORY_IS)
    _labels_icelandic(RPC.FINDING_CATEGORY, rp._FINDING_CATEGORY_LABELS_IS)
    _labels_icelandic(RPC.ISSUE_CATEGORY_SHORT, rp._ISSUE_CATEGORY_SHORT_IS)
    _labels_icelandic(RPC.ISSUE_CLASS, rp._ISSUE_CLASS_IS)
    _labels_icelandic(RPC.EVIDENCE_STATUS, rp.EVIDENCE_STATUS_IS)
    _labels_icelandic(RPC.EVIDENCE_KIND, rp._EVIDENCE_KIND_IS)
    assert RPC.SEVERITY_UNKNOWN().render("is") == "Óþekkt alvarleiki"
    assert RPC.CONFIDENCE_UNKNOWN().render("is") == "Óþekkt gæðastig"
    assert RPC.REVIEW_STATUS_UNKNOWN().render("is") == "Óþekkt yfirferðarstaða"
    assert RPC.CATEGORY_OTHER().render("is") == "Annar flokkur"
    assert RPC.TECHNICAL_LABEL().render("is") == presentation_is.technical_label()


def test_catalogue_english_is_the_interface_vocabulary():
    english = _i18n_values(DESKTOP / "i18n_en.ts", "severity.")
    assert {code: f().render("en") for code, f in RPC.SEVERITY.items()} == english
    english = _i18n_values(DESKTOP / "i18n_en.ts", "confidence.")
    assert {code: f().render("en") for code, f in RPC.CONFIDENCE.items()} == english
    english = _i18n_values(DESKTOP / "i18n_en.ts", "reviewStatus.")
    assert {code: f().render("en") for code, f in RPC.REVIEW_STATUS.items()} == english
    english = _i18n_values(DESKTOP / "i18n_en.ts", "category.")
    rendered = {code: f().render("en") for code, f in RPC.CATEGORY.items()}
    assert rendered == {code: english[code] for code in rendered}
    english = _i18n_values(DESKTOP / "i18n_en.ts", "results.issues.class.")
    assert {code: f().render("en") for code, f in RPC.ISSUE_CLASS.items()} == english


def test_catalogue_drawing_set_labels_mirror_presentation_contract():
    icelandic = presentation_is._data()
    english = json.loads(
        (DESKTOP / "presentation_en.json").read_text(encoding="utf-8")
    )
    for prefix, section, mapping in (
        ("availability", "drawing_set_availability", RPC.DRAWING_SET_AVAILABILITY),
        ("evidence", "drawing_set_evidence_states", RPC.DRAWING_SET_EVIDENCE),
        ("review", "drawing_set_review_statuses", RPC.DRAWING_SET_REVIEW),
    ):
        assert set(mapping) == set(icelandic[section]), prefix
        for code, factory in mapping.items():
            assert factory().render("is") == icelandic[section][code], (prefix, code)
            assert factory().render("en") == english[section][code], (prefix, code)


def test_cover_messages_keep_the_icelandic_source():
    assert RCV.SCOPE_LINE(scope="x").render("is") == "Umfang: x"
    assert RCV.PROJECT_NUMBER(number="1").render("is") == "Verknúmer: 1"
    assert RCV.ROW_RUN().render("is") == "Greiningarauðkenni (keyrsla)"
    assert RCV.ROW_FILES().render("is") == "Fjöldi teikniskráa"


@pytest.mark.parametrize("name", NAMES)
def test_icelandic_text_is_byte_identical(name):
    assert_matches_golden(GOLDEN, name, run_case(name))


@pytest.mark.parametrize("name", NAMES)
def test_english_text_has_no_icelandic_letters(name):
    produced = run_case(name, "en")
    assert produced
    for key, text in produced.items():
        if not text:
            continue  # an empty optional line
        assert not ICELANDIC_ONLY.search(text), f"{name}.{key}: {text!r}"


def test_english_count_grouping():
    assert run_case("count_values", "is")["grouped"] == "1.234"
    assert run_case("count_values", "en")["grouped"] == "1,234"
    assert run_case("count_values", "en")["invalid"] == "0"


def test_english_category_rows_use_stored_english_titles():
    rows = json.loads(run_case("category_rows", "en")["rows"])
    labels = {row["category"]: row["label"] for row in rows}
    assert labels["conflicting_marker_target"] == "Title"
    assert "Dimension chain member does not match the drawn length" in labels.values()
    assert labels["future_category"] == "Other category"
    assert rows[0]["example"] in ("Summary", None)


def test_cover_english_titles_when_not_supplied():
    from tests import _ev15b3c_cases

    _ev15b3c_cases._RECORD.clear()
    writer = _ev15b3c_cases._RecordingWriter()
    options = rp.ReportOptions(
        scope="all", locale="en", report_kind=rp.REPORT_KIND_MANAGEMENT
    )
    rp._cover(writer, _ev15b3c_cases._cover_data(), options, "01.01.2026 00:00", "01")
    text = "\n".join(_ev15b3c_cases._RECORD)
    assert "TEIKNINGAYFIRFERÐ — ANALYSIS OVERVIEW" in text
    assert "Management overview of a local drawing-set analysis" in text
    assert "Ítarleg greinargerð" not in text


def test_english_package_and_issue_claims_are_preserved():
    package = run_case("package_detailed", "en")["out"]
    assert "asserts neither that a reference is a mandatory delivery" in package
    assert "not a confirmed mandatory document" in package
    assert "No target is chosen without evidence" in package
    issue = run_case("issue_group_detailed", "en")["out"]
    assert "not each an independent design defect" in issue
    assert "are not excluded automatically" in issue
    assert "preserved as history" in issue
    evidence = run_case("evidence_context", "en")["out"]
    assert "no coordinates are invented" in evidence
    assert "not confirmed evidence on the target drawing" in evidence
    chain = run_case("finding_block_chain", "en")["out"]
    assert "does not state whether the member dimension or the drawn length is correct" in chain
    assert "not a confirmed design defect" in chain
    revision = run_case("finding_block_revision_pair", "en")["out"]
    assert "not a confirmed design defect" in revision
    assert "requires human engineering review" in revision
    assert "not asserted" in revision
    cross = run_case("finding_block_cross_view", "en")["out"]
    assert "WARNING" in cross
    assert "does not confirm a design defect" in cross
