"""EV-15B-4d — English selected-record context answers and the final wiring.

Part 4 converts the context answers (finding/comparison explain, status, evidence, drawings,
admission, open), ``findings.by_id`` and the remaining selected-record clarifications.
``answer_is``/``warnings_is`` stay Icelandic and byte for byte; ``answer``/``warnings`` carry
the same content in the requested language. The golden was captured before the conversion
(``_ev15b4d_capture.py``).
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from bim_engine import review_assistant as ra
from bim_engine.messages import cat_assistant_context as AIX
from tests._ev15b4a_cases import contract
from tests._ev15b4d_cases import (
    NAMES,
    UNTRANSLATED_SUMMARY,
    UNTRANSLATED_TITLE,
    UNTRANSLATED_UNCERTAINTY,
    _comparison_context,
    _finding_context,
    _multi_kind_contract,
    english_gaps,
    run_case,
    run_case_english,
)
from tests._msg_golden import (
    ICELANDIC_ONLY,
    assert_matches_golden,
    english_checks,
)

GOLDEN = "ev15b4d_assistant_is.json"
ROOT = Path(__file__).resolve().parents[2]

#: Drawing identifiers, codes and fixture values that are data, not translated text.
DATA_TEXT = (
    "C50.137",
    "C50.131",
    "C50.132",
    "C50.138",
    "C50.200",
    "page-C50.137",
    "page-C50.131",
    "p-source",
    "p-target",
    "p-1",
    "p-2",
    "p-anon",
    "marked_element_extent",
    "phase3_finding",
    "other_finding_kind",
    "possible_inconsistency",
    "conflicting_marker_target",
    "odd_severity",
    "odd_state",
    "exact",
    "approximate",
    "sheet_only",
    "same_mark",
    "same_geometry",
    "unit_mismatch",
    "stale_record",
    "values_differ",
    "no_authority",
    "verified_native",
    "R-T",
    "U2",
)

MISSING_NOTE = "Finding texts without an English rendering are shown in Icelandic"


def _answer_texts(value) -> list[str]:
    """The published answer text fields (never the always-Icelandic ``*_is`` fields)."""

    if isinstance(value, dict):
        out: list[str] = []
        for key, item in value.items():
            if key in {"answer_is", "warnings_is", "clarification_questions", "text"}:
                out.extend(_answer_texts(item))
        return out
    if isinstance(value, (list, tuple)):
        out = []
        for item in value:
            out.extend(_answer_texts(item))
        return out
    return [value] if isinstance(value, str) and value else []


@pytest.mark.parametrize("name", NAMES)
def test_icelandic_payload_is_byte_identical_to_the_pre_conversion_golden(name):
    assert_matches_golden(GOLDEN, name, run_case(name))


@pytest.mark.parametrize("name", NAMES)
def test_every_answer_renders_english_without_leaking_icelandic(name):
    icelandic = _answer_texts(run_case(name))
    if not icelandic:
        pytest.skip("case produces no answer text")
    gaps = [*english_gaps(name), *DATA_TEXT]
    english_checks(icelandic, data_text=gaps, base_texts=gaps)
    english = _answer_texts(run_case_english(name))
    assert len(english) == len(icelandic)
    for en, is_ in zip(english, icelandic):
        stripped = en
        for gap in gaps:
            stripped = stripped.replace(gap, "")
        assert not ICELANDIC_ONLY.search(stripped), (name, en[:200])


def test_english_context_uses_the_english_title_and_summary():
    english = run_case_english("finding_explain")["answer_is"]
    assert "Finding 1" in english and "Summary 1" in english
    assert "Athugasemd 1" not in english and "Samantekt 1" not in english
    icelandic = run_case("finding_explain")["answer_is"]
    assert "Athugasemd 1" in icelandic and "Samantekt 1" in icelandic


def test_missing_english_is_stated_once_and_never_in_icelandic():
    english = run_case_english("finding_explain_untranslated")["answer_is"]
    assert english.count(MISSING_NOTE) == 1
    assert "the count is 2." in english
    for text in (UNTRANSLATED_TITLE, UNTRANSLATED_SUMMARY):
        assert text in english
    assert UNTRANSLATED_UNCERTAINTY not in english
    icelandic = run_case("finding_explain_untranslated")["answer_is"]
    assert "enska útgáfu" not in icelandic
    assert MISSING_NOTE not in icelandic

    by_id_english = run_case_english("by_id_untranslated")["answer_is"]
    assert by_id_english.count(MISSING_NOTE) == 1
    assert "the count is 3." in by_id_english
    for text in (
        UNTRANSLATED_TITLE,
        UNTRANSLATED_SUMMARY,
        UNTRANSLATED_UNCERTAINTY,
    ):
        assert text in by_id_english


def test_missing_english_note_is_absent_when_every_text_has_english():
    assert MISSING_NOTE not in run_case_english("finding_explain")["answer_is"]
    assert MISSING_NOTE not in run_case_english("finding_status_inquiry")["text"]


def test_comparison_state_and_group_vocabulary_mirrors_the_interface():
    is_contract = json.loads(
        (ROOT / "desktop" / "src" / "presentation_is.json").read_text(encoding="utf-8")
    )
    en_contract = json.loads(
        (ROOT / "desktop" / "src" / "presentation_en.json").read_text(encoding="utf-8")
    )
    for state, factory in AIX.COMPARISON_STATES.items():
        assert factory().render("is") == is_contract["comparison_states"][state]
        assert factory().render("en") == en_contract["comparison_states"][state]
    for group, factory in AIX.COMPARISON_GROUP_LABELS.items():
        assert factory().render("is") == is_contract["comparison_group_labels"][group]
        assert factory().render("en") == en_contract["comparison_group_labels"][group]
    for group, factory in AIX.COMPARISON_GROUP_NOTES.items():
        assert factory().render("is") == is_contract["comparison_group_notes"][group]
        assert factory().render("en") == en_contract["comparison_group_notes"][group]


def test_unknown_comparison_state_and_missing_subject_fall_back_in_both_languages():
    icelandic = run_case("comparison_explain_unknown_state")["answer_is"]
    english = run_case_english("comparison_explain_unknown_state")["answer_is"]
    assert "Óskilgreint: odd_state (Niðurstaða óskilgreind)" in icelandic
    assert "Undefined: odd_state (Result undefined)" in english
    # The case has no element identifier but a source identifier: that is the subject.
    no_subject = run_case_english("comparison_explain_no_subject")["answer_is"]
    assert "C50.131 / property" in no_subject
    # A record with neither falls back to the interface's unknown-identifier term.
    item = {
        "kind": "comparison",
        "comparison_id": 7,
        "comparison_state": "comparable_equal",
        "element_identifier": None,
        "source_identifier": None,
        "property_name": None,
        "direction": None,
        "unit": None,
        "source_drawing": None,
        "target_drawing": None,
        "source_value": None,
        "target_value": None,
    }
    raw = {"source_side": {}, "target_side": {}}
    text, _items, _links = ra._comparison_context_answer(raw, item, "explain")
    assert "óþekkt auðkenni" in text.render("is")
    assert "unknown identifier" in text.render("en")
    assert "eiginleiki" in text.render("is") and "property" in text.render("en")


def test_comparison_state_aliases_and_unknown_group_fallbacks():
    is_contract = json.loads(
        (ROOT / "desktop" / "src" / "presentation_is.json").read_text(encoding="utf-8")
    )
    en_contract = json.loads(
        (ROOT / "desktop" / "src" / "presentation_en.json").read_text(encoding="utf-8")
    )
    for alias, canonical in (
        ("source_conflict", "conflicting_source_observations"),
        ("evaluation_error", "incomplete_or_failed"),
    ):
        assert ra._comparison_state_msg(alias).render("is") == (
            is_contract["comparison_states"][canonical]
        )
        assert ra._comparison_state_msg(alias).render("en") == (
            en_contract["comparison_states"][canonical]
        )
        assert ra._comparison_group_key_local(alias) == (
            is_contract["comparison_groups"][canonical]
        )
    assert ra._comparison_group_label_msg("no_such_group").render("is") == (
        is_contract["comparison_group_labels"]["unknown"]
    )
    assert ra._comparison_group_note_msg("no_such_group").render("en") == (
        en_contract["comparison_group_notes"]["unknown"]
    )


def test_status_and_evidence_sentences_keep_their_hedges_in_english():
    rejected = run_case_english("finding_status_rejected")["text"]
    assert "not a valid confirmed result" in rejected
    pending = run_case_english("finding_status_pending")["text"]
    assert "not a confirmed result" in pending
    inquiry = run_case_english("finding_status_inquiry")["text"]
    assert "not a confirmed design error" in inquiry
    evidence = run_case_english("finding_evidence_full")["text"]
    assert "Source: C50.137" in evidence and "Comparison side: C50.131" in evidence
    assert "recorded references" in evidence
    admission = run_case_english("comparison_admission_different")["answer_is"]
    assert "mechanical advisory note requiring review" in admission
    assert "not a confirmed design error" in admission


def test_by_id_multi_clarification_carries_english_questions():
    icelandic = ra.answer_question(
        _multi_kind_contract(), "Hvað segir athugasemd 1?", project_id="prj-test"
    )
    english = ra.answer_question(
        _multi_kind_contract(),
        "Hvað segir athugasemd 1?",
        project_id="prj-test",
        locale="en",
    )
    assert english["answer_is"] == icelandic["answer_is"]
    assert english["clarification"]["candidates"] == icelandic["clarification"][
        "candidates"
    ]
    assert english["clarification"]["questions"] == icelandic["clarification"][
        "questions"
    ]
    assert english["clarification"]["questions_en"]
    for question in english["clarification"]["questions_en"]:
        assert "What does finding" in question
        assert not ICELANDIC_ONLY.search(question)
    assert english["answer"] != english["answer_is"]


def test_context_answers_render_english_for_both_record_kinds():
    for question, context in (
        ("Af hverju?", _finding_context()),
        ("Hvaða gögn?", _finding_context()),
        ("Hvaða teikningar varða þessa athugasemd?", _finding_context()),
        ("Opnaðu þessa athugasemd.", _finding_context()),
        ("Af hverju?", _comparison_context()),
        ("Hvaða gögn?", _comparison_context()),
        ("Hvaða teikningar varða þennan samanburð?", _comparison_context()),
        ("Af hverju var þessi samanburður hafnaður?", _comparison_context()),
        ("Opnaðu þennan samanburð.", _comparison_context()),
    ):
        icelandic = ra.answer_question(
            contract(), question, project_id="prj-test", context=context
        )
        english = ra.answer_question(
            contract(), question, project_id="prj-test", context=context, locale="en"
        )
        assert english["answer_is"] == icelandic["answer_is"]
        assert english["answer"] and english["answer"] != english["answer_is"]
        assert not ICELANDIC_ONLY.search(english["answer"]), english["answer"][:200]


def test_answer_language_states_the_requested_language():
    assert ra.assistant_info()["answer_language"] == "is"
    assert ra.assistant_info("en")["answer_language"] == "en"
    assert ra.assistant_info("de")["answer_language"] == "is"


def test_version_is_not_bumped_again_in_part_four():
    assert ra.ASSISTANT_VERSION == "1.4.0"
