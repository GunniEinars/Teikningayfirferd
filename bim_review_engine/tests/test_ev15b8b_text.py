"""EV-15B-8B: English-literal coverage limitations are bilingual messages.

The golden was captured from the un-converted producer in
``tests/_ev15b8b_cases.py``. The English bytes must not change; the Icelandic
text is new (it was English before this slice) and must contain no English
sentence. Synthetic data only.
"""

from __future__ import annotations

import string

import pytest

from bim_engine import messages as m
from bim_engine.messages import cat_coverage as CVM
from tests._ev15b8b_cases import NAMES, run_case
from tests._msg_golden import ICELANDIC_ONLY, load_golden

GOLDEN = "ev15b8b_text_en.json"

#: Every sentence this slice converts. The golden must exercise all of them.
EN_SENTENCES = (
    "page(s) failed native extraction",
    "page(s) required an alternative read",
    "page(s) were not indexed",
    "page(s) failed indexing",
    "the current coverage pass is",
    "have no resolved or explicitly ambiguous drawing identity",
    "retain an explicitly ambiguous drawing identity",
    "have competing title-block identifiers",
    "retain a historical identity that the current coverage pass",
    "insufficient evidence to classify as drawing-like",
    "reference(s) are unresolved or ambiguous",
    "reference(s) point to drawings that are not present",
    "were qualified as value-independent subject evidence",
    "measurement-subject candidate(s) were withheld",
    "used a geometry-first correspondence",
    "disagree with an independently measured extent",
    "printed dimension annotation(s) were recovered by local OCR",
    "OCR-derived annotation(s) have independent native geometry",
    "were also corroborated by an existing admitted element-bound chain",
    "carry an older engineering-admission contract",
    "were historically comparison-eligible but are NOT currently",
    "contained visible content but OCR recognized no text",
    "were confidently blank and inspected without inference",
    "required a raster/OCR read but",
    "have no completed read-coverage result",
    "were not evaluated in the current coverage pass",
    "no page has a recorded read-coverage result",
    "overall analysis coverage is incomplete",
    "task completion does not establish",
    "native grid-axis span subject(s)",
    "native feature-line span subject(s)",
    "native measurement subject(s)",
)

#: The keys added by this slice. Their Icelandic text must not carry English
#: "page(s)"-style plurals or the old English words.
NEW_KEYS = (
    "cov.extraction.failed_native",
    "cov.extraction.alternative_read",
    "cov.index.not_indexed",
    "cov.index.failed",
    "cov.pass.not_final",
    "cov.identity.unresolved",
    "cov.identity.ambiguous",
    "cov.identity.competing_titleblock",
    "cov.identity.stale",
    "cov.identity.insufficient",
    "cov.reference.unresolved",
    "cov.reference.document_completeness",
    "cov.measurement.grid_subjects",
    "cov.measurement.feature_subjects",
    "cov.measurement.subjects",
    "cov.measurement.subjects_qualified",
    "cov.measurement.withheld",
    "cov.geometry_first.used",
    "cov.scale.contradicted",
    "cov.ocr.recovered",
    "cov.ocr.geometry_corroborated",
    "cov.ocr.comparison_admitted",
    "cov.ocr.stale",
    "cov.ocr.comparison_admitted_stale",
    "cov.ocr.regions_no_text",
    "cov.ocr.regions_inspected_no_text",
    "cov.raster.partial",
    "cov.pages.merged_missing",
    "cov.pages.missing",
    "cov.pages.none_recorded",
    "cov.overall.incomplete",
    "cov.overall.not_evaluated",
)


def _dummy_params(template: str) -> dict:
    return {
        field: "X"
        for _lit, field, _spec, _conv in string.Formatter().parse(template)
        if field
    }


@pytest.mark.parametrize("name", NAMES)
def test_english_matches_the_pre_conversion_golden(name):
    assert dict(run_case(name)) == load_golden(GOLDEN)[name]


def test_golden_exercises_every_converted_sentence():
    golden = load_golden(GOLDEN)
    joined = "\n".join(item.get("limitations", "") for item in golden.values())
    missing = [sentence for sentence in EN_SENTENCES if sentence not in joined]
    assert missing == []
    assert all("error" not in item for item in golden.values())


@pytest.mark.parametrize("name", NAMES)
def test_icelandic_output_contains_no_english_sentence(name, monkeypatch):
    import bim_engine.analysis_coverage as analysis_coverage

    original = analysis_coverage.build_coverage_summary

    def forced_icelandic(db, run_id, **kwargs):
        kwargs["locale"] = "is"
        return original(db, run_id, **kwargs)

    monkeypatch.setattr(analysis_coverage, "build_coverage_summary", forced_icelandic)
    produced = run_case(name)
    joined = produced.get("limitations", "")
    left = [sentence for sentence in EN_SENTENCES if sentence in joined]
    assert left == [], f"{name}: English sentence left in Icelandic output"


def test_every_new_key_has_clean_english_and_no_english_plural_in_icelandic():
    cov_keys = [key for key in m.registry_keys() if key.startswith("cov.")]
    # +6: the stored-reason translations added by EV-15B-9 (`cov.stored.*`).
    assert len(cov_keys) == 21 + len(NEW_KEYS) + 6
    for key in NEW_KEYS:
        pair = m.template_pair(key)
        assert pair is not None, key
        is_text, en_text = pair
        assert en_text.strip() and not ICELANDIC_ONLY.search(en_text), key
        assert "(s)" not in is_text, key
        assert "page(s)" not in is_text, key
        rendered_en = m.Msg(key, _dummy_params(en_text)).render("en")
        assert rendered_en.strip() and not ICELANDIC_ONLY.search(rendered_en), key
        rendered_is = m.Msg(key, _dummy_params(is_text)).render("is")
        assert rendered_is.strip(), key


def test_page_count_sentences_use_the_count_neutral_label_form():
    for key in (
        "cov.extraction.failed_native",
        "cov.extraction.alternative_read",
        "cov.index.not_indexed",
        "cov.index.failed",
        "cov.identity.unresolved",
        "cov.identity.ambiguous",
        "cov.identity.competing_titleblock",
        "cov.identity.stale",
        "cov.identity.insufficient",
        "cov.pages.merged_missing",
        "cov.pages.missing",
        "cov.raster.partial",
    ):
        is_text = m.template_pair(key)[0]
        assert is_text.startswith("Fjöldi blaðsíðna"), key


def test_measurement_description_keeps_the_english_and_form():
    described = CVM.measurement_subjects_description(grid=2, feature=3, total=5)
    assert described.render("en") == (
        "2 native grid-axis span subject(s) and 3 native feature-line span subject(s)"
    )
    assert described.render("is") == (
        "Fjöldi innbyggðra grid-ásviðfanga: 2 og "
        "Fjöldi innbyggðra eiginleikaviðfanga: 3"
    )
    assert CVM.measurement_subjects_description(0, 3, 3).render("en") == (
        "3 native feature-line span subject(s)"
    )
    assert CVM.measurement_subjects_description(2, 0, 2).render("en") == (
        "2 native grid-axis span subject(s)"
    )
    assert CVM.measurement_subjects_description(0, 0, 4).render("en") == (
        "4 native measurement subject(s)"
    )


def test_unknown_locale_still_falls_back_to_icelandic():
    import bim_engine.analysis_coverage as analysis_coverage

    db, _cfg = _coverage_for_locale()
    try:
        summary = analysis_coverage.build_coverage_summary(
            db, "ev15b8b-locale", task_complete=True, locale="xx"
        )
        assert any(
            line.startswith("Lok vinnslu") for line in summary.limitations
        )
    finally:
        db.close()


def _coverage_for_locale():
    from tests._ev15b8b_cases import _coverage_db, _seed_pages

    db, _cfg = _coverage_db("ev15b8b-locale")
    _seed_pages(db, ["a.pdf"], "ev15b8b-locale")
    return db, _cfg


def test_assistant_never_says_no_page_was_ocr_processed_when_regions_were_read():
    """EV-15B-9 (walkthrough finding): OCR ran and read regions, so it is partial, not 'none'."""
    from bim_engine import review_assistant as ra

    facts = {
        "coverage": {
            "status": "partial",
            "ocr": {
                "required_pages": 1,
                "completed_pages": 0,
                "regions_total": 6,
                "regions_completed": 4,
                "annotations_total": 0,
            },
        }
    }
    for locale, must, mustnot in (("is", "að hluta", "engin síða var OCR-uð"), ("en", "partial", "no page was OCR-processed")):
        answer, _ = ra._coverage_answer(facts, "ocr")
        text = answer.render(locale) if hasattr(answer, "render") else str(answer)
        assert must in text and mustnot not in text, (locale, text)


# -- EV-15B-9: stored per-page reasons are shown in Icelandic, never with internal ids ----------
def test_stored_reasons_are_localised_for_icelandic_only():
    from bim_engine.analysis_coverage import _localize_stored_reason as loc

    cases = [
        "native evidence is complete; OCR not required",
        "page has no readable native text",
        "native extraction is incomplete",
        "region ocrr-ABC123: inspected with visible content but OCR recognized no text",
        "region ocrr-ABC123: OCR completed with no text",
        "region ocrr-ABC123: OCR failed: timeout",
    ]
    for text in cases:
        assert loc(text, "en") == text
        shown = loc(text, "is")
        assert shown != text
        assert "ocrr-" not in shown
        assert "region" not in shown.lower()
    assert loc("region ocrr-ABC123: OCR failed: timeout", "is").endswith(": timeout")
    assert loc("an unknown stored sentence", "is") == "an unknown stored sentence"
