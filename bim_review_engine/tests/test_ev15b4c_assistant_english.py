"""EV-15B-4c — English findings, drawings, comparison and chain-member answers.

Part 3 converts the remaining factual answer families. ``answer_is``/``warnings_is``
stay Icelandic and byte for byte; ``answer``/``warnings`` carry the same content in the
requested language. The golden was captured before the conversion
(``_ev15b4c_capture.py``).
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from bim_engine import review_assistant as ra
from tests._ev15b4a_cases import contract
from tests._ev15b4c_cases import (
    NAMES,
    english_gaps,
    run_case,
    run_case_english,
)
from tests._msg_golden import (
    ICELANDIC_ONLY,
    assert_matches_golden,
    english_checks,
)

GOLDEN = "ev15b4c_assistant_is.json"
ROOT = Path(__file__).resolve().parents[2]

#: The published answers wired in this slice.
WIRED = (
    "findings.count",
    "findings.list",
    "findings.pending",
    "findings.rejected",
    "findings.accepted",
    "findings.for_drawing",
    "drawings.unresolved",
    "comparisons.count",
    "comparisons.equal",
    "comparisons.different",
    "comparisons.list",
    "findings.chain_member",
)

#: Drawing identifiers and fixture titles that are data, not translated text.
DATA_TEXT = (
    "C50.137",
    "C50.131",
    "C50.132",
    "weird_state",
    "marked_element_extent",
    "S1",
)


def _strip_additive(value):
    if isinstance(value, dict):
        return {
            key: _strip_additive(item)
            for key, item in value.items()
            if key != "drawing_identifier_en"
        }
    if isinstance(value, list):
        return [_strip_additive(item) for item in value]
    return value


def _answer_texts(value) -> list[str]:
    if isinstance(value, dict):
        out: list[str] = []
        for key, item in value.items():
            if key in {"answer_is", "warnings_is"}:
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
    assert_matches_golden(GOLDEN, name, _strip_additive(run_case(name)))


@pytest.mark.parametrize("name", NAMES)
def test_every_answer_renders_english_without_leaking_icelandic(name):
    icelandic = _answer_texts(run_case(name))
    if not icelandic:
        pytest.skip("case produces no answer text")
    english_checks(
        icelandic,
        data_text=[*DATA_TEXT, *english_gaps(name)],
        base_texts=[*english_gaps(name), *DATA_TEXT],
    )
    english = _answer_texts(run_case_english(name))
    assert len(english) == len(icelandic)
    for en, is_ in zip(english, icelandic):
        stripped = en
        for gap in english_gaps(name):
            stripped = stripped.replace(gap, "")
        for data in DATA_TEXT:
            stripped = stripped.replace(data, "")
        assert not ICELANDIC_ONLY.search(stripped), (name, en[:160])


def _answer(intent_id: str, *, locale: str = "en") -> dict:
    question = next(
        item["question"] for item in ra.SUPPORTED_INTENTS if item["id"] == intent_id
    )
    return ra.answer_question(
        contract(), question, project_id="prj-test", locale=locale
    )


@pytest.mark.parametrize("intent_id", WIRED)
def test_wired_intents_carry_english_next_to_unchanged_icelandic(intent_id):
    icelandic = _answer(intent_id, locale="is")
    english = _answer(intent_id, locale="en")
    assert english["answer_is"] == icelandic["answer_is"]
    assert english["warnings_is"] == icelandic["warnings_is"]
    assert english["answer"]
    assert english["answer"] != english["answer_is"]
    assert not ICELANDIC_ONLY.search(english["answer"]), english["answer"][:160]
    assert len(english["items"]) == len(icelandic["items"])


def test_answer_and_items_are_english_for_contract_english_text():
    answer = _answer("findings.list")
    first, second = answer["items"][0], answer["items"][1]
    assert first["title"] == "Finding 1"
    assert first["summary"] == "Summary 1"
    assert first["uncertainty"] == "This is a mechanical check."
    # The second fixture finding has no English message: the Icelandic text is
    # carried and the answer says so once (declared gap, never fabricated).
    assert second["title"] == second["title_is"] == "Athugasemd 2"


def test_chain_answer_counts_finding_text_without_english_once():
    icelandic = run_case("chain_current_no_english")["answer_is"]
    english = run_case_english("chain_current_no_english")["answer_is"]
    note_english = (
        "Finding texts without an English rendering are shown in Icelandic; "
        "the count is 1."
    )
    assert note_english in english
    assert "enska útgáfu" not in icelandic
    assert "Hlutmál án ensks texta." in english
    assert "Hlutmál án ensks texta." in icelandic


def test_chain_answer_uses_the_english_summary_when_it_exists():
    english = run_case_english("chain_current_summary")["answer_is"]
    assert "Segment dimension 1300 mm deviates." in english
    assert "Hlutmál 1300 mm víkur." not in english


def test_unknown_drawing_item_text_is_localised_without_touching_an_identifier():
    facts = {
        "data": {"current_findings": [{"finding_id": 1}], "findings": []},
        "coverage": {"questions_open": 0},
    }
    items, _links = ra._items_for_intent("drawings.unresolved", facts)
    assert items[0]["drawing_identifier"] == "óþekkt teikning"
    ra._localise_item_texts(items[0], "en")
    assert items[0]["drawing_identifier"] == "unknown drawing"
    real = {"data": {"current_findings": [{"finding_id": 1, "drawings": ["C50.137"]}],
                      "findings": []},
            "coverage": {"questions_open": 0}}
    real_items, _links = ra._items_for_intent("drawings.unresolved", real)
    ra._localise_item_texts(real_items[0], "en")
    assert real_items[0]["drawing_identifier"] == "C50.137"


def test_review_status_words_use_the_interface_vocabulary():
    from bim_engine.messages import cat_assistant_findings as AIF

    presentation = json.loads(
        (ROOT / "desktop" / "src" / "presentation_en.json").read_text(encoding="utf-8")
    )["drawing_set_review_statuses"]
    for status in AIF.STATUS_LABELS:
        assert ra._review_status_msg(status).render("en").lower() == (
            presentation[status].lower()
        )
    assert ra._review_status_is("weird_state") == "weird_state"


def test_comparison_line_uses_versus_in_english():
    item = {
        "element_identifier": "U2",
        "property_name": "marked_element_extent",
        "unit": "mm",
        "source_value": "1500",
        "target_value": "1505",
        "source_drawing": "C50.131",
        "target_drawing": "C50.132",
    }
    english = ra._comparison_line_msg(item).render("en")
    assert "versus" in english and " á móti " not in english
    assert "1500 mm" in english and "1505 mm" in english


def test_comparison_group_labels_have_english_siblings():
    presentation = json.loads(
        (ROOT / "desktop" / "src" / "presentation_en.json").read_text(encoding="utf-8")
    )["comparison_group_labels"]
    from bim_engine.messages import cat_assistant_comparisons as ACP

    for key, label in presentation.items():
        assert ACP.GROUP_LABELS_EN[key]().render("en") == label


def test_issue_group_facts_carry_english_siblings():
    group_contract = contract()
    group_contract["finding_issue_groups"] = [
        {
            "issue_key": "phase3_finding:1",
            "rule_id": "R-T",
            "category": "conflicting_marker_target",
            "issue_class": "document_completeness",
            "title_is": "Titill hóps",
            "title_en": "Group title",
            "summary_is": "Samantekt hóps",
            "summary_en": "Group summary",
            "subject_is": "U2",
            "subject_en": "U2",
            "occurrence_count": 1,
            "affected_drawing_count": 1,
            "review_state": "unreviewed",
            "severity": "inquiry",
            "package_context": "samhengi",
            "package_context_en": "context",
            "member_keys": ["phase3_finding:1"],
            "related_issue_keys": [],
        }
    ]
    facts = ra._issue_groups_facts(group_contract, group_contract["findings"])
    assert facts["distinct"] == 1
    entry = facts["groups"][0]
    assert entry["title_en"] == "Group title"
    assert entry["summary_en"] == "Group summary"
    assert entry["subject_en"] == "U2"
    assert entry["package_context_en"] == "context"


def test_version_is_not_bumped_again_in_part_three():
    assert ra.ASSISTANT_VERSION == "1.4.0"
