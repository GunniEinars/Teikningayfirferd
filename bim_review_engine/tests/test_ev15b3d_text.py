"""EV-15B-3d — AI section, input accountability, management report and footer.

The golden was captured from the un-converted producers; ``locale="is"`` must
reproduce every branch byte for byte. English must render the same claims without
Icelandic letters outside declared data text. No database, drawing or network.
"""
from __future__ import annotations

import pytest

from bim_engine import presentation_is
from bim_engine import report_pdf as rp
from bim_engine.messages import cat_report_ai as RAI
from bim_engine.messages import cat_report_management as RPM
from tests._ev15b3d_cases import DATA_TEXT, NAMES, run_case
from tests._msg_golden import ICELANDIC_ONLY, assert_matches_golden

GOLDEN = "ev15b3d_text_is.json"


def _labels_icelandic(mapping: dict, expected: dict) -> None:
    assert set(mapping) == set(expected)
    for code, factory in mapping.items():
        assert factory().render("is") == expected[code], code


def _english_clean(text: str) -> str:
    for data in DATA_TEXT:
        text = text.replace(data, "")
    return text


def test_report_titles_are_the_catalogue_source():
    _labels_icelandic(rp._REPORT_TITLES_EN, rp.REPORT_KIND_TITLES_IS)
    _labels_icelandic(rp._REPORT_SUBTITLES_EN, rp.REPORT_KIND_SUBTITLES_IS)
    assert RPM.DEFAULT_TITLE().render("is") == "Yfirferðarskýrsla"


def test_human_review_statement_mirrors_the_presentation_contract():
    assert (
        RPM.HUMAN_REVIEW_STATEMENT().render("is")
        == presentation_is.human_review_statement()
    )


def test_v2_state_labels_keep_the_form_document_words():
    assert RPM.V2_STATE_COMPLETED().render("is") == "lokið"
    assert RPM.V2_STATE_PAUSED().render("is") == "í bið"
    assert (
        RPM.V2_STATE_COMPLETED_UNRESOLVED().render("is")
        == "tölvuvinnslu lokið með óleystum atriðum"
    )


def test_footer_and_page_marker_keep_the_icelandic_source():
    assert RPM.PAGE_MARKER(page=1, total=3).render("is") == "Bls. 1 af 3"
    assert RPM.PAGE_MARKER(page=1, total=3).render("en") == "Page 1 of 3"
    assert (
        RPM.FOOTER_LEFT(run="r1", revision="02").render("is")
        == "Greining: r1 · Útgáfa 02"
    )
    assert (
        RPM.VERKIS_FOOTER_RIGHT(number="1", revision="02", date="d").render("is")
        == "1 · Útgáfa 02 · d"
    )


def test_drawing_set_failure_reason_is_localised(monkeypatch):
    import bim_engine.drawing_set_review as dsr

    def boom(db, run_id):
        raise RuntimeError("broken")

    monkeypatch.setattr(dsr, "load_drawing_set_review", boom)
    icelandic = rp._drawing_set_review(None, "run-1", "is")["reason"]
    english = rp._drawing_set_review(None, "run-1", "en")["reason"]
    assert icelandic.startswith("Teikningasafnsyfirferð tókst ekki")
    assert english.startswith("The drawing-set review could not be completed")
    assert "RuntimeError: broken" in icelandic
    assert "RuntimeError: broken" in english


@pytest.mark.parametrize("name", NAMES)
def test_icelandic_text_is_byte_identical(name):
    assert_matches_golden(GOLDEN, name, run_case(name))


@pytest.mark.parametrize("name", NAMES)
def test_english_text_has_no_icelandic_letters(name):
    produced = run_case(name, "en")
    assert produced
    for key, text in produced.items():
        if not text:
            continue
        assert not ICELANDIC_ONLY.search(_english_clean(text)), f"{name}.{key}: {text!r}"


def test_finding_count_singular_and_plural_forms():
    # The exact literals of the former f-string chain (pre-conversion source).
    assert RPM.FINDINGS_HEAD_SINGLE(n=1).render("is") == "1 niðurstaða er"
    assert RPM.FINDINGS_HEAD_PLURAL(n=2).render("is") == "2 niðurstöður eru"
    assert RPM.FINDINGS_MIDDLE().render("is") == " í þessari skýrslu: "
    assert (
        RPM.FINDINGS_OPEN_SINGLE(n=1).render("is")
        == "1 bíður mannlegrar yfirferðar, "
    )
    assert (
        RPM.FINDINGS_OPEN_PLURAL(n=2).render("is")
        == "2 bíða mannlegrar yfirferðar, "
    )
    assert (
        RPM.FINDINGS_CONFIRMED_SINGLE(n=1).render("is")
        == "1 er staðfest af manni, "
    )
    assert (
        RPM.FINDINGS_CONFIRMED_PLURAL(n=2).render("is")
        == "2 eru staðfestar af manni, "
    )
    assert (
        RPM.FINDINGS_REJECTED_SINGLE(n=1).render("is")
        == "1 hafnað eða leyst og "
    )
    assert (
        RPM.FINDINGS_REJECTED_PLURAL(n=2).render("is")
        == "2 hafnað eða leystar og "
    )
    assert RPM.FINDINGS_STALE_SINGLE(n=1).render("is") == "1 úreltur."
    assert RPM.FINDINGS_STALE_PLURAL(n=2).render("is") == "2 úreltar."


def test_management_singular_finding_line_renders_in_both_languages():
    from bim_engine import report_pdf as rp
    from tests import _ev15b3d_cases as cases

    data = cases._management_data()
    data["included"] = [
        {
            "finding_id": 1,
            "kind": "phase3_finding",
            "group": "unreviewed",
            "machine_stale": False,
            "summary_is": "Samantekt 1",
            "summary_en": "Summary 1",
        }
    ]
    for locale, expected in (
        (
            "is",
            "1 niðurstaða er í þessari skýrslu: 1 bíður mannlegrar yfirferðar, "
            "0 eru staðfestar af manni, 0 hafnað eða leystar og 0 úreltar.",
        ),
        (
            "en",
            "1 finding is in this report: 1 awaits human review, "
            "0 are confirmed by a person, 0 rejected or resolved and 0 stale.",
        ),
    ):
        data["scope"] = {"locale": locale}
        cases._RECORD.clear()
        rp._management_body(
            cases._RecordingWriter(),
            data,
            cases._options(locale, scope="all"),
            None,
            cases._Fonts(),
        )
        produced = "\n".join(cases._RECORD)
        assert expected in produced, locale


def test_english_ai_conclusions_keep_their_negations():
    external = run_case("ai_external_full", "en")["out"]
    assert "does not confirm that each response produced a usable" in external
    assert "says nothing about which material was sent" in external
    assert "no real transmission took place" in external
    refused = run_case("ai_refused", "en")["out"]
    assert "the attempt was refused before any transmission took place" in refused
    scripted = run_case("ai_scripted", "en")["out"]
    assert "test responses are not a live model" in scripted
    configured = run_case("ai_configured", "en")["out"]
    assert "does not assert that the analysis was wholly local" in configured
    no_visual = run_case("ai_no_visual", "en")["out"]
    assert "neither use nor exclusion of an external service" in no_visual
    unknown = run_case("ai_unknown", "en")["out"]
    assert "does not assert that the analysis is local" in unknown
    offline = run_case("ai_offline_fixture", "en")["out"]
    assert "requires no external service" in offline


def test_english_accountability_keeps_the_count_statement():
    text = run_case("input_accountability", "en")["out"]
    assert "that is not an error in the count" in text
    assert "Deviations and explanations (3)" in text
    overflow = run_case("input_accountability_overflow", "en")["out"]
    assert "5 further deviations are not listed here" in overflow
    assert "the total is in the table above" in overflow


def test_english_management_keeps_every_claim():
    text = run_case("management_full", "en")["out"]
    assert "Zero suggestions is not a clean engineering review" in text
    assert "requires engineering review" in text
    assert "the number of comparisons is not the number of confirmed defects" in text
    assert "not a confirmed physical grid line and not an engineering approval" in text
    assert "not a confirmed physical element" in text
    assert "that is a package check, not a confirmation that a document is missing" in text
    assert "not a confirmed design defect" in text
    assert "type-level indications, not a confirmation about an individual concrete element or column" in text
    assert (
        "The result confirms agreement of the specified recorded values between "
        "sources, but not the validity of the design as a whole."
    ) in text
    assert "An engineer must review every finding" in text
    assert "not an approval, certification or design declaration" in text


def test_english_management_warnings_and_v2_line():
    stale = run_case("management_full", "en")["out"]
    assert "SOURCE DATA CHANGED" in stale
    failed = run_case("management_v2_failed", "en")["out"]
    assert "V2 engineering run: failed. Reason: provider timeout" in failed
    assert "Computer processing is not the same as confirmed engineering coverage" in failed
    paused = run_case("management_v2_paused", "en")["out"]
    assert "V2 engineering run: paused" in paused


def test_english_management_none_comparison_branches():
    assert (
        "No current comparison resulted in corresponding recorded values"
        in run_case("management_unclassified_subjects", "en")["out"]
    )
    assert (
        "No current comparison exists; 3 older comparison is only preserved history"
        in run_case("management_stale_only", "en")["out"]
    )
    assert (
        "No comparison was performed"
        in run_case("management_no_comparisons", "en")["out"]
    )


def test_english_footer_and_titles():
    detailed = run_case("finish_detailed", "en")["out"]
    assert "Teikningayfirferð — Detailed report" in detailed
    assert "Project no. 10001" in detailed
    assert "Analysis: run-1 · Revision 02" in detailed
    verkis = run_case("finish_verkis", "en")["out"]
    assert "meta=Report no.=02" in verkis
    assert "meta=Project no.=10001" in verkis
    assert "meta=Date=01.01.2026 00:00" in verkis
    assert "header_subtitle=Engineering report with evidence from PDF drawings" in verkis
    assert "footer_right=10001 · Revision 02 · 01.01.2026 00:00" in verkis
