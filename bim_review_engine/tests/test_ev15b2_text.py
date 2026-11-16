"""EV-15B-2: coverage sentences, contract notes and evidence labels in English.

The golden was captured from the un-converted producers in
``tests/_ev15b2_cases.py``; every Icelandic string must stay byte-identical while
``locale="en"`` renders the same claims in English. Synthetic data only.
"""
from __future__ import annotations

import pytest

from bim_engine import messages as m
from bim_engine.analysis_coverage import build_coverage_summary
from bim_engine.drawing_evidence import _resolve_entry
from bim_engine.messages import cat_coverage
from bim_engine.visual_reporting import _ASSESSMENT_EN, _ASSESSMENT_IS
from tests._ev15b2_cases import (
    NAMES,
    _coverage_db,
    _coverage_payloads,
    _drawing,
    _make_sheet,
    _seeded_identity_db,
    run_case,
)
from tests._msg_golden import ICELANDIC_ONLY, assert_matches_golden

GOLDEN = "ev15b2_text_is.json"


@pytest.mark.parametrize("name", NAMES)
def test_icelandic_matches_the_pre_conversion_golden(name):
    assert_matches_golden(GOLDEN, name, run_case(name))


def test_unknown_locale_is_icelandic():
    db, _cfg, _prefix = _coverage_db("ev15b2-xx")
    with _coverage_payloads():
        tampered = build_coverage_summary(
            db, "ev15b2-xx", task_complete=True, locale="xx"
        )
    with _coverage_payloads():
        icelandic = build_coverage_summary(
            db, "ev15b2-xx", task_complete=True, locale="is"
        )
    assert tampered.limitations == icelandic.limitations


def test_catalogue_templates_render_english_without_icelandic_letters():
    for key in m.registry_keys():
        if not key.startswith(("cov.", "ct.", "ev.", "pm.", "dsr.category.")):
            continue
        pair = m.template_pair(key)
        assert pair is not None
        rendered = m.Msg(key, _dummy_params(pair[1])).render("en")
        assert rendered.strip() and not ICELANDIC_ONLY.search(rendered), key


def _dummy_params(template: str) -> dict:
    import string

    return {
        field: "X"
        for _lit, field, _spec, _conv in string.Formatter().parse(template)
        if field
    }


def test_coverage_english_keeps_every_limitation_cautious():
    db, _cfg, _prefix = _coverage_db("ev15b2-en-coverage")
    with _coverage_payloads():
        summary = build_coverage_summary(db, "ev15b2-en-coverage", task_complete=True, locale="en")
    joined = "\n".join(summary.limitations)
    assert not ICELANDIC_ONLY.search(joined), joined
    assert "not a confirmed design defect" in joined
    assert "does not confirm the design" in joined
    assert "not an assertion about a single physical opening" in joined
    assert "zero indications therefore do not mean a clean result" in joined


def test_coverage_identity_low_english_says_what_could_not_be_assessed():
    db, run_id = _seeded_identity_db(
        "ev15b2-en-low", [_drawing("a.pdf")] + [
            {"rel_path": f"{c}.pdf", "spans": []} for c in "bcdef"
        ]
    )
    summary = build_coverage_summary(db, run_id, task_complete=True, locale="en")
    limitation = summary.identity_coverage["limitation"]
    assert "no drawing number was found" in limitation
    assert "cross-sheet references could not be assessed" in limitation
    assert not ICELANDIC_ONLY.search(limitation)


def test_contract_notes_render_english_and_keep_the_warnings():
    from tests._ev15b2_cases import _contract_case

    english = _contract_case("unavailable", "en")
    notes = english["notes"]
    assert "WARNING: It could not be verified that the source drawings are unchanged" in notes
    assert "is not an assertion that the files have changed" in notes
    assert not ICELANDIC_ONLY.search(notes), notes
    assert "The source drawings cannot be verified" in english["analysis_limitations"]


def test_contract_adds_additive_english_siblings(analysed_contract):
    contract, _db, _run_id = analysed_contract
    assert contract["local_vlm"]["note_en"] == "Local image AI was not run in this review."
    reasons = [item.get("reason_en") for item in contract["comparisons"]["items"]]
    # The comparison explanation of this fixture is a producer diagnostic that is
    # already English and has no message; the sibling is present and honest (None).
    assert reasons and all(value is None for value in reasons)
    groups = contract["finding_issue_groups"]
    assert groups, "the fixture must produce at least one distinct issue group"
    for group in groups:
        assert "title_en" in group and "summary_en" in group
        if group.get("title_en"):
            assert not ICELANDIC_ONLY.search(group["title_en"])
        if group.get("summary_en"):
            assert not ICELANDIC_ONLY.search(group["summary_en"])


@pytest.fixture()
def analysed_contract(tmp_path):
    from tests._core3b_revision_fixture import build_revision_column_pdf
    from tests._pdf_fixture import run_pdf_run
    from tests.test_core3b_cross_revision import NUMBER, _detect
    from bim_engine.review_contract import build_review_contract

    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="A", size=500
            ),
            "b.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="B", size=550
            ),
        },
    )
    _detect(db, cfg, run_id)
    return build_review_contract(db, run_id, locale="en"), db, run_id


@pytest.fixture()
def analysed_contract_is(tmp_path):
    from tests._core3b_revision_fixture import build_revision_column_pdf
    from tests._pdf_fixture import run_pdf_run
    from tests.test_core3b_cross_revision import NUMBER, _detect
    from bim_engine.review_contract import build_review_contract

    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="A", size=500
            ),
            "b.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="B", size=550
            ),
        },
    )
    _detect(db, cfg, run_id)
    return build_review_contract(db, run_id), db, run_id


def test_contract_english_notes_are_clean_and_counts_unchanged(
    analysed_contract, analysed_contract_is
):
    english, _db, _run_id = analysed_contract
    icelandic, _db2, _run_id2 = analysed_contract_is
    english_notes = "\n".join(english["notes"])
    assert "VIÐVÖRUN" not in english_notes
    assert not ICELANDIC_ONLY.search(english_notes), english_notes
    # Counts and stored finding text are identical; only computed text differs.
    assert english["counts"] == icelandic["counts"]
    assert english["english_text"]["findings"] == icelandic["english_text"]["findings"]


def test_evidence_labels_have_english_siblings():
    entry = _resolve_entry(
        reference_identifier="77031-TC-902-20000-1-00-A41",
        page_uid="p1",
        rel_path="target.pdf",
        resolution_status="ambiguous",
        finding_class="foreign_typo",
        index={},
        identities=None,
    )
    assert entry["resolution_label_is"] == "Verkefnanúmer passar ekki (hugsanleg prentvilla)"
    assert entry["resolution_label_en"] == (
        "Project number does not match (possible printing error)"
    )
    assert not ICELANDIC_ONLY.search(entry["evidence_note_en"])


def test_visual_assessment_labels_have_english_siblings():
    assert set(_ASSESSMENT_IS) == set(_ASSESSMENT_EN)
    for value in _ASSESSMENT_EN.values():
        assert value and not ICELANDIC_ONLY.search(value)
    assert _ASSESSMENT_EN["plausible_discrepancy_needs_review"] == (
        "Possible inconsistency that requires engineering review."
    )


def test_metadata_draft_exposes_english_labels_and_warnings(tmp_path):
    from bim_engine.project_metadata import build_project_draft

    src = tmp_path / "src"
    src.mkdir()
    _make_sheet(
        src / "a.pdf",
        project="PROJECT_A",
        number="77031",
        discipline="Burddarvirki",
        drawing_number="77031-TC-902-20000-1-10-A41",
    )
    draft = build_project_draft(src, limit=4, locale="en")
    payload = draft.to_dict()
    assert payload["locale"] == "en"
    labels = {field["key"]: field["label_en"] for field in payload["fields"]}
    assert labels["project"] == "Project name"
    assert labels["discipline"] == "Discipline / AD"
    assert payload["ocr"]["note_en"] == "Local OCR was not requested."
    assert payload["warnings_en"] and not ICELANDIC_ONLY.search(
        "\n".join(payload["warnings_en"])
    )
    assert any(
        "was not found in the sample" in warning for warning in payload["warnings_en"]
    )
    # The Icelandic values are unchanged regardless of the requested locale.
    assert payload["ocr"]["note_is"] == "Staðbundið OCR var ekki beðið um."


def test_metadata_unknown_locale_is_icelandic(tmp_path):
    from bim_engine.project_metadata import build_project_draft

    src = tmp_path / "src"
    src.mkdir()
    _make_sheet(
        src / "a.pdf",
        project="PROJECT_A",
        number="77031",
        discipline="Burddarvirki",
        drawing_number="77031-TC-902-20000-1-10-A41",
    )
    draft = build_project_draft(src, limit=4, locale="de")
    assert draft.locale == "is"


def test_drawing_set_group_text_has_english_siblings():
    from bim_engine.drawing_set_review import (
        CATEGORY_NOT_SUPPLIED,
        DrawingSetReviewGroup,
        _english,
    )
    from bim_engine.messages import cat_drawing_set_review as DSRM

    title = DSRM.DSR_TITLE_INCOMPLETE(target="77031-TC-902").icelandic()
    group = DrawingSetReviewGroup(
        issue_key="k",
        category=CATEGORY_NOT_SUPPLIED,
        title_is=title,
        summary_is=DSRM.DSR_SUMMARY_NOT_SUPPLIED(
            target="77031-TC-902", occurrences=1, sources=1
        ).icelandic(),
        evidence_state="confirmed_package_observation",
        review_status="unreviewed",
        priority=1,
        target_drawing_identifier=None,
        target_drawing_identifiers=(),
        normalized_target_identifier=None,
        target_availability="absent",
        target_variant_identifiers=(),
        source_drawing_identifiers=(),
        discipline=None,
        occurrence_count=0,
        source_drawing_count=0,
        distinct_marker_labels=(),
        checked_is=DSRM.DSR_CHECKED_IDENTIFIERS(target="77031-TC-902").icelandic(),
        why_is=DSRM.DSR_REASON_EMPTY().icelandic(),
        resolve_with_is=DSRM.DSR_RESOLVE_NOT_SUPPLIED(target="77031-TC-902").icelandic(),
        technical_reason=None,
    )
    payload = group.to_dict()
    assert payload["title_en"] == "Incomplete identifier: 77031-TC-902"
    for name in ("title_en", "summary_en", "checked_en", "why_en", "resolve_with_en"):
        assert payload[name], name
        assert not ICELANDIC_ONLY.search(payload[name]), name
    assert _english(title) == "Incomplete identifier: 77031-TC-902"


def test_drawing_set_limitations_have_an_english_sibling():
    from bim_engine.drawing_set_review import DrawingSetReview

    review = DrawingSetReview(
        run_id="r",
        counts={},
        categories=(),
        groups=(),
        limitations=("í",),
        limitations_en=("en",),
    )
    assert review.to_dict()["limitations_en"] == ["en"]

    from bim_engine.messages import cat_drawing_set_review as DSRM

    english = DSRM.DSR_LIMIT_SCOPE(supplied=3).render("en")
    assert "3 registered drawings" in english
    assert "other disciplines are not confirmed" in english
    assert not ICELANDIC_ONLY.search(english)


def test_drawing_set_category_text_is_complete_in_both_languages():
    from bim_engine.drawing_set_review import (
        CATEGORY_DESCRIPTIONS_EN,
        CATEGORY_DESCRIPTIONS_IS,
        CATEGORY_ORDER,
        CATEGORY_TITLES_EN,
        CATEGORY_TITLES_IS,
    )

    assert set(CATEGORY_TITLES_IS) == set(CATEGORY_ORDER) == set(CATEGORY_TITLES_EN)
    assert set(CATEGORY_DESCRIPTIONS_IS) == set(CATEGORY_ORDER)
    assert set(CATEGORY_DESCRIPTIONS_EN) == set(CATEGORY_ORDER)
    for value in list(CATEGORY_TITLES_EN.values()) + list(CATEGORY_DESCRIPTIONS_EN.values()):
        assert value and not ICELANDIC_ONLY.search(value)
