"""EV-15B-4a — English assistant questions, catalogue and refusals.

Part 1 converts question understanding, the published question catalogue and the
refusal/clarification sentences. Answers to the factual questions are parts 2-4 and stay
Icelandic here; the ``answer_is``/``warnings_is`` payload is byte-identical to the golden
captured before the conversion.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from bim_engine import review_assistant as ra
from bim_engine.messages import cat_assistant_core as AS
from tests._ev15b4a_cases import NAMES, contract, run_case
from tests._msg_golden import ICELANDIC_ONLY, assert_matches_golden, load_golden

BRIDGE = Path(__file__).resolve().parents[2] / "desktop" / "bridge" / "bim_bridge.py"
GOLDEN = "ev15b4a_assistant_is.json"

#: The published Icelandic question catalogue, frozen (the English pair is additive).
ICELANDIC_CATALOGUE = {
    "overview.summary": ("Hvað fannst í yfirferðinni?", "Yfirlit yfir athugasemdir, samanburði og þekju."),
    "findings.count": ("Hversu margar athugasemdir fundust?", "Fjöldi skráðra athugasemda og stöðu þeirra."),
    "comparisons.count": ("Hversu margir samanburðir voru gerðir?", "Fjöldi samanburða eftir niðurstöðu."),
    "findings.pending": ("Hvað er eftir að yfirfara?", "Athugasemdir sem bíða yfirferðar."),
    "findings.rejected": ("Hversu mörgum athugasemdum hefur verið hafnað?", "Hafnaðar athugasemdir og varðveitt yfirferðarsaga."),
    "findings.accepted": ("Hvaða athugasemdir hafa verið samþykktar?", "Samþykktar athugasemdir."),
    "findings.for_drawing": ("Hvaða athugasemdir tengjast teikningu C50.137?", "Athugasemdir fyrir tiltekna teikningu."),
    "drawings.unresolved": ("Hvaða teikningar eru með óleyst atriði?", "Teikningar með athugasemdir sem ekki er lokið."),
    "comparisons.list": ("Hvaða málsetningar voru bornar saman?", "Skráðir samanburðir með mæligildum."),
    "comparisons.different": ("Fundust mismunandi málsetningar fyrir sama byggingarhluta?", "Samanburðir þar sem gildi víkja frá."),
    "comparisons.equal": ("Hvaða samanburðir voru jafnir?", "Samanburðir þar sem gildi samsvara."),
    "coverage.limitations": ("Hvað gat kerfið ekki yfirfarið?", "Þekja, takmarkanir og hvað var ekki staðfest."),
    "coverage.why_not_compared": ("Af hverju var ekki hægt að bera saman ákveðnar teikningar?", "Ástæður fyrir því að samanburður var ekki gerður."),
    "coverage.ocr": ("Var OCR notað?", "Staðbundið OCR og hvort það gaf verkfræðilega sönnun."),
    "coverage.vlm": ("Var staðbundið VLM notað og bætti það einhverju við?", "Staðbundin myndgervigreind og áhrif hennar."),
    "findings.chain_member": ("Hvað er R-J7 og hvaða hlutmál stangast á við heildarmálið?", "Hlutmál í víddarkeðju sem stemmir ekki við teiknaða lengd."),
    "findings.by_id": ("Hvað segir athugasemd 1?", "Ein tiltekin athugasemd eftir númeri."),
    "findings.list": ("Hvaða athugasemdir eru skráðar?", "Allar skráðar athugasemdir með stöðu."),
}

#: Three natural English phrasings per intent (the shortest ones the phase names are here:
#: "how many findings?", "what is left to review?", "which drawings are missing?").
ENGLISH_PHRASINGS = {
    "overview.summary": [
        "What did the review find?",
        "What was found?",
        "Give me an overview",
    ],
    "findings.count": [
        "How many findings were found?",
        "how many findings?",
        "How many findings are there?",
    ],
    "comparisons.count": [
        "How many comparisons were made?",
        "how many comparisons?",
        "number of comparisons",
    ],
    "findings.pending": [
        "what is left to review?",
        "What remains to be reviewed?",
        "Which findings are still pending?",
    ],
    "findings.rejected": [
        "How many findings were rejected?",
        "which findings were rejected?",
        "Were any findings declined?",
    ],
    "findings.accepted": [
        "Which findings were accepted?",
        "what findings are accepted?",
        "Which findings have been approved?",
    ],
    "findings.for_drawing": [
        "Which findings relate to drawing C50.137?",
        "what findings belong to drawing C50.137?",
        "findings on drawing C50.137?",
    ],
    "drawings.unresolved": [
        "Which drawings have unresolved items?",
        "which drawings are missing?",
        "Which drawings have open questions?",
    ],
    "comparisons.list": [
        "Which dimensions were compared?",
        "what was compared?",
        "list the comparisons",
    ],
    "comparisons.different": [
        "Were different dimensions found for the same element?",
        "Which comparisons differ?",
        "Are there any mismatches?",
    ],
    "comparisons.equal": [
        "Which comparisons were equal?",
        "which comparisons match?",
        "Were any comparisons identical?",
    ],
    "coverage.limitations": [
        "What could the system not review?",
        "what are the limitations?",
        "Which parts were not checked?",
    ],
    "coverage.why_not_compared": [
        "Why could the drawings not be compared?",
        "why were some drawings not compared?",
        "For what reason were certain drawings not compared?",
    ],
    "coverage.ocr": ["Was OCR used?", "did ocr run?", "Was OCR applied?"],
    "coverage.vlm": [
        "Was the local VLM used and did it add anything?",
        "was the vision model used?",
        "did the local vlm add anything?",
    ],
    "findings.chain_member": [
        "What is R-J7 and which chain member contradicts its overall dimension?",
        "what is R-J7?",
        "which member dimension contradicts the overall?",
    ],
    "findings.by_id": [
        "What does finding 1 say?",
        "what does finding 2 say?",
        "tell me about finding 3",
    ],
    "findings.list": [
        "Which findings are recorded?",
        "list the findings",
        "show me the findings",
    ],
}

CONTEXT_REASONS = [
    "context_invalid",
    "context_project_mismatch",
    "context_project_unproven",
    "context_run_mismatch",
    "context_run_unproven",
    "context_kind_invalid",
    "context_id_invalid",
    "context_record_not_found",
    "context_record_stale",
    "context_record_ambiguous",
]


def _answer(question: str, *, locale: str = "is", context: dict | None = None) -> dict:
    return ra.answer_question(
        contract(), question, project_id="prj-test", context=context, locale=locale
    )


def _finding_context() -> dict:
    return {
        "kind": "finding",
        "project_id": "prj-test",
        "run_id": "run-test",
        "finding_kind": "phase3_finding",
        "finding_id": 1,
    }


# ---------------------------------------------------------------------------
# Icelandic invariance
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("name", NAMES)
def test_icelandic_payload_is_byte_identical_to_the_pre_conversion_golden(name):
    assert_matches_golden(GOLDEN, name, run_case(name))


def test_published_icelandic_question_catalogue_is_unchanged():
    published = {item["id"]: (item["question"], item["description"]) for item in ra.SUPPORTED_INTENTS}
    assert published == ICELANDIC_CATALOGUE
    # Every public entry carries its English pair and the derived map agrees.
    for item in ra.SUPPORTED_INTENTS:
        assert item["question_en"] and item["description_en"]
        assert ra._ENGLISH_QUESTIONS[item["id"]] == item["question_en"]


# ---------------------------------------------------------------------------
# Collision matrix: every intent is reached in both languages
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("intent", sorted(ENGLISH_PHRASINGS))
def test_three_english_phrasings_reach_their_intent(intent):
    for question in ENGLISH_PHRASINGS[intent]:
        interpretation = ra.interpret_question(question, contract())
        assert interpretation["intent"] == intent, (question, interpretation)


@pytest.mark.parametrize("item", ra.SUPPORTED_INTENTS, ids=lambda item: item["id"])
def test_icelandic_and_english_published_question_reach_the_same_intent(item):
    reference = contract()
    icelandic = ra.interpret_question(item["question"], reference)
    english = ra.interpret_question(item["question_en"], reference)
    assert icelandic["intent"] == english["intent"] == item["id"]


def test_why_is_only_answerable_with_a_selected_record():
    without = _answer("Why?")
    assert without["status"] == "unsupported"
    assert without["items"] == []
    with_context = _answer("Why?", context=_finding_context())
    assert with_context["intent"] == "context.record"
    assert with_context["context"]["mode"] == "explain"


def test_existential_there_is_not_record_relative():
    """"How many findings are there?" must not be read as a selected-record question."""
    interpretation = ra.interpret_question("How many findings are there?", contract())
    assert interpretation["intent"] == "findings.count"


def test_an_unsupported_english_question_is_refused_exactly_like_icelandic():
    icelandic = _answer("Er hægt að mála húsið?")
    english = _answer("Can you paint the house?", locale="en")
    assert icelandic["status"] == english["status"] == "unsupported"
    assert english["supported"] is False
    assert english["items"] == []
    assert english["answer_is"].startswith("Ég get ekki svarað")
    assert english["answer"] != english["answer_is"]
    assert "Supported questions include" in english["answer"]
    assert not ICELANDIC_ONLY.search(english["answer"])


# ---------------------------------------------------------------------------
# Refusals, clarifications and context rejection render in both languages
# ---------------------------------------------------------------------------


def test_drawing_clarification_renders_english():
    ambiguous = _answer("Which findings relate to drawing C99.999?", locale="en")
    assert ambiguous["status"] == "not_found"
    assert ambiguous["intent"] == "findings.for_drawing"
    assert "C99.999" in ambiguous["answer"]
    assert not ICELANDIC_ONLY.search(ambiguous["answer"])
    assert ambiguous["answer_is"] == run_case("clarify_drawing_not_found")["answer_is"]

    absent = _answer("Which findings relate to this drawing?", locale="en")
    assert absent["status"] == "clarification_required"
    assert "Which drawing did you mean?" in absent["answer"]
    assert not ICELANDIC_ONLY.search(absent["answer"])


def test_mark_clarification_renders_english():
    text, candidates = ra._clarification_answer(
        {"parameters": {"mark_status": "ambiguous", "mark_candidates": ["U1", "U2"]}}
    )
    assert candidates == ["U1", "U2"]
    assert text.render("is") == run_case("clarify_mark_ambiguous")["answer_is"]
    assert "U1, U2" in text.render("en")
    assert not ICELANDIC_ONLY.search(text.render("en"))

    missing, _ = ra._clarification_answer(
        {"parameters": {"mark_status": "not_found", "mark_token": "Q9"}}
    )
    assert missing.render("is") == run_case("clarify_mark_not_found")["answer_is"]
    assert "Q9" in missing.render("en")
    assert not ICELANDIC_ONLY.search(missing.render("en"))


@pytest.mark.parametrize("reason", CONTEXT_REASONS)
def test_every_context_rejection_reason_renders_english(reason):
    message = AS.CONTEXT_REASONS[reason]()
    closing = AS.CONTEXT_CLOSING()
    assert run_case(f"rejection.{reason}")["answer_is"] == (
        f'{message.render("is")} {closing.render("is")}'
    )
    english = message.render("en")
    assert english.strip() and not ICELANDIC_ONLY.search(english)
    assert "choose a current record and ask again" in closing.render("en")


def test_a_foreign_project_context_is_rejected_in_the_requested_language():
    context = dict(_finding_context(), project_id="prj-other")
    english = _answer("What does this finding say?", locale="en", context=context)
    assert english["status"] == "not_found"
    assert "different project" in english["answer"]
    assert not ICELANDIC_ONLY.search(english["answer"])
    icelandic = _answer("Hvað segir þessi athugasemd?", context=context)
    assert english["answer_is"] == icelandic["answer_is"]


# ---------------------------------------------------------------------------
# assistant_info(locale) and the payload sibling fields
# ---------------------------------------------------------------------------


def test_assistant_info_defaults_to_icelandic_with_english_siblings():
    info = ra.assistant_info()
    assert info["version"] == "1.4.0"
    assert info["language"] == "is"
    assert info["question_languages"] == ["is", "en"]
    assert info["context"]["note"] == (
        "Samhengi er valfrjálst og er aðeins notað eftir að það hefur verið "
        "sannreynt gegn gildandi verkefni, keyrslu og samningi."
    )
    for item in info["intents"]:
        assert item["question"] == ICELANDIC_CATALOGUE[item["id"]][0]
        assert item["description"] == ICELANDIC_CATALOGUE[item["id"]][1]
        assert item["question_en"] and item["description_en"]
    assert all(item.get("question_en") for item in info["examples"])


def test_assistant_info_returns_english_for_locale_en():
    info = ra.assistant_info("en")
    assert info["language"] == "en"
    for item in info["intents"]:
        assert item["question"] == item["question_en"]
        assert item["description"] == item["description_en"]
        assert not ICELANDIC_ONLY.search(item["question"])
        assert not ICELANDIC_ONLY.search(item["description"])
    assert not ICELANDIC_ONLY.search(info["context"]["note"])
    assert not ICELANDIC_ONLY.search(info["grounding"])
    assert info["intents"][0]["question"] == "What did the review find?"
    # An unknown locale falls back to Icelandic.
    assert ra.assistant_info("de") == ra.assistant_info("is")


def test_payload_carries_the_requested_language_siblings():
    full = contract()
    for question in ("Hvað fannst í yfirferðinni?", "Hversu margar athugasemdir fundust?"):
        answer = ra.answer_question(full, question, project_id="prj-test")
        assert answer["answer"] == answer["answer_is"]
        assert answer["warnings"] == answer["warnings_is"]
        for item in answer["items"]:
            if "title_is" in item:
                assert item["title"] == item["title_is"]
            if "summary_is" in item:
                assert item["summary"] == item["summary_is"]
            if "uncertainty_is" in item:
                assert item["uncertainty"] == item["uncertainty_is"]

    english = ra.answer_question(
        full, "Which findings are recorded?", project_id="prj-test", locale="en"
    )
    by_id = {item["finding_id"]: item for item in english["items"] if item.get("finding_id")}
    assert by_id[1]["title"] == "Finding 1"  # English message present
    assert by_id[1]["summary"] == "Summary 1"
    assert by_id[2]["title"] == "Athugasemd 2"  # no English message: Icelandic is carried
    assert by_id[1]["title_is"] == "Athugasemd 1"
    assert english["warnings"] == english["warnings_is"]


def test_every_returned_payload_has_both_language_fields():
    cases = [
        _answer("Can you paint the house?", locale="en"),
        _answer("Which findings relate to drawing C99.999?", locale="en"),
        _answer("Hvað fannst í yfirferðinni?"),
        _answer("Af hverju?", context=_finding_context()),
    ]
    for payload in cases:
        assert isinstance(payload["answer"], str)
        assert payload["answer"]
        assert isinstance(payload["answer_is"], str)
        assert isinstance(payload["warnings"], list)
        assert isinstance(payload["warnings_is"], list)


def test_golden_has_no_unconverted_errors():
    golden = load_golden(GOLDEN)
    assert set(golden) == set(NAMES)
    assert not [name for name, value in golden.items() if "error" in value]


# ---------------------------------------------------------------------------
# Bridge: review-assistant-info --locale
# ---------------------------------------------------------------------------


def _bridge(*args: str) -> dict:
    proc = subprocess.run(
        [sys.executable, str(BRIDGE), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )
    lines = (proc.stdout or "").strip().splitlines()
    assert lines, proc.stderr[-600:]
    return json.loads(lines[-1])


def test_bridge_review_assistant_info_carries_the_locale():
    default = _bridge("review-assistant-info")["data"]
    assert default["language"] == "is"
    assert default["intents"][0]["question"] == ICELANDIC_CATALOGUE["overview.summary"][0]
    english = _bridge("review-assistant-info", "--locale", "en")["data"]
    assert english["language"] == "en"
    assert english["intents"][0]["question"] == "What did the review find?"

    proc = subprocess.run(
        [sys.executable, str(BRIDGE), "review-assistant-info", "--locale", "de"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    assert proc.returncode != 0
