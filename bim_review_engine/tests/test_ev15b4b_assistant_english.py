"""EV-15B-4b — English overview and coverage answers.

Part 2 converts the two longest, most claim-bearing answers: the review overview and the
coverage/limitation families. ``answer_is``/``warnings_is`` stay Icelandic and byte for
byte; ``answer``/``warnings`` carry the same content in the requested language. The golden
was captured before the conversion (``_ev15b4b_capture.py``).
"""
from __future__ import annotations

import pytest

from bim_engine import review_assistant as ra
from tests._ev15b4b_cases import (
    NAMES,
    english_gaps,
    run_case,
    run_case_english,
)
from tests._ev15b4a_cases import contract
from tests._msg_golden import (
    ICELANDIC_ONLY,
    assert_matches_golden,
    english_checks,
)

GOLDEN = "ev15b4b_assistant_is.json"

#: Cases whose Icelandic text is a language-neutral state code (no message exists).
CODE_ONLY = {"label_unknown", "gap_unknown_generic"}
#: Cases whose produced text is an untranslated contract string (declared gap).
UNTRANSLATED_ONLY = {"vlm_unavailable_note"}

#: The five intents wired in this slice.
WIRED = (
    "overview.summary",
    "coverage.ocr",
    "coverage.vlm",
    "coverage.why_not_compared",
    "coverage.limitations",
)


def _strings(value) -> list[str]:
    if isinstance(value, dict):
        out: list[str] = []
        for item in value.values():
            out.extend(_strings(item))
        return out
    if isinstance(value, (list, tuple)):
        out = []
        for item in value:
            out.extend(_strings(item))
        return out
    return [value] if isinstance(value, str) else []


@pytest.mark.parametrize("name", NAMES)
def test_icelandic_payload_is_byte_identical_to_the_pre_conversion_golden(name):
    assert_matches_golden(GOLDEN, name, run_case(name))


@pytest.mark.parametrize("name", NAMES)
def test_every_text_renders_english_without_leaking_icelandic(name):
    icelandic = [text for text in _strings(run_case(name)) if text]
    if not icelandic:
        pytest.skip("case produces no text")
    if name in UNTRANSLATED_ONLY:
        english = [text for text in _strings(run_case_english(name)) if text]
        assert english == icelandic
        assert english_gaps(name)
        return
    if name in CODE_ONLY:
        # A raw state code has no message; both languages show the same code.
        assert run_case_english(name) == run_case(name)
        return
    english_checks(
        icelandic,
        base_texts=[*english_gaps(name), "weird_state"],
    )
    english = [text for text in _strings(run_case_english(name)) if text]
    assert len(english) == len(icelandic)
    for en, is_ in zip(english, icelandic):
        stripped = en
        for gap in english_gaps(name):
            stripped = stripped.replace(gap, "")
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


def test_contract_carries_both_vlm_note_sides():
    """A stored ``note_is``/``note_en`` pair is not a gap when both sides exist."""

    answer = _answer("coverage.vlm")
    assert answer["answer_is"] == "Staðbundin myndgervigreind var ekki keyrð."
    assert answer["answer"] == (
        "Local visual language model (VLM) analysis was not run."
    )


def test_version_is_not_bumped_again_in_part_two():
    assert ra.ASSISTANT_VERSION == "1.4.0"


def test_answers_are_not_the_icelandic_text_any_more():
    """The 4a declared gap for these intents is closed: they are English now."""

    for intent_id in ("overview.summary", "coverage.ocr", "coverage.limitations"):
        answer = _answer(intent_id)
        assert answer["answer"] != answer["answer_is"]
        assert not ICELANDIC_ONLY.search(answer["answer"])
