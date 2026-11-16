"""EV-15B-4d — assistant intent x language matrix and the four golden entries.

The matrix runs every published intent (18) in Icelandic and English on the two standard
contracts (with and without findings) and asserts:

* the Icelandic ``answer_is``/``warnings_is``/item ``*_is`` fields equal the EV-15B-4a golden
  (captured before any assistant conversion);
* the English payload is complete (non-empty ``answer``/``warnings``, every answer differs
  from its Icelandic source, no Icelandic-only letter outside declared data/gaps).

It also re-checks the Icelandic goldens of all four assistant entries (4a-4d) so a later
wiring change cannot silently alter an earlier slice's text.
"""
from __future__ import annotations

import pytest

from bim_engine import review_assistant as ra
from tests import _ev15b4a_cases as a
from tests import _ev15b4b_cases as b
from tests import _ev15b4c_cases as c
from tests import _ev15b4d_cases as d
from tests._msg_golden import ICELANDIC_ONLY, load_golden

DATA_TEXT = (
    "C50.137",
    "C50.131",
    "C50.132",
    "page-C50.137",
    "page-C50.131",
    "marked_element_extent",
    "phase3_finding",
    "possible_inconsistency",
    "conflicting_marker_target",
    "R-T",
    "U2",
    "exact",
    "approximate",
)


def _item_texts(items) -> list[dict]:
    out: list[dict] = []
    for item in items or ():
        entry = {
            key: item.get(key)
            for key in ("kind", "finding_id", "comparison_id", "drawing_identifier")
            if item.get(key) is not None
        }
        for key, value in item.items():
            if key.endswith("_is"):
                entry[key] = value
        out.append(entry)
    return out


def _contract_gaps(contract: dict) -> list[str]:
    gaps: list[str] = []
    for finding in contract.get("findings") or ():
        for base in ("title", "summary", "uncertainty", "detail"):
            is_text = finding.get(f"{base}_is")
            if is_text and not finding.get(f"{base}_en"):
                gaps.append(is_text)
    return [gap for gap in gaps if gap]


def _ask(contract: dict, intent_id: str, locale: str) -> dict:
    question = next(
        item["question" if locale == "is" else "question_en"]
        for item in ra.SUPPORTED_INTENTS
        if item["id"] == intent_id
    )
    return ra.answer_question(
        contract, question, project_id="prj-test", locale=locale
    )


@pytest.mark.parametrize("with_findings", [True, False], ids=["full", "empty"])
@pytest.mark.parametrize("item", ra.SUPPORTED_INTENTS, ids=lambda item: item["id"])
def test_icelandic_payload_matches_the_4a_golden(item, with_findings):
    intent_id = item["id"]
    golden = load_golden("ev15b4a_assistant_is.json")[
        f"intent.{intent_id}" + ("" if with_findings else ".empty")
    ]
    answer = _ask(a.contract(with_findings=with_findings), intent_id, "is")
    assert answer["status"] == golden["status"]
    assert answer["intent"] == intent_id
    assert answer["answer_is"] == golden["answer_is"]
    assert list(answer["warnings_is"]) == golden["warnings_is"]
    assert _item_texts(answer["items"]) == golden["item_is"]


@pytest.mark.parametrize("with_findings", [True, False], ids=["full", "empty"])
@pytest.mark.parametrize("item", ra.SUPPORTED_INTENTS, ids=lambda item: item["id"])
def test_english_payload_is_complete_for_every_intent(item, with_findings):
    intent_id = item["id"]
    contract = a.contract(with_findings=with_findings)
    icelandic = _ask(contract, intent_id, "is")
    english = _ask(contract, intent_id, "en")
    assert english["locale"] == "en"
    assert english["status"] == icelandic["status"]
    assert english["intent"] == intent_id
    assert english["answer_is"] == icelandic["answer_is"]
    assert english["warnings_is"] == icelandic["warnings_is"]
    assert english["answer"].strip()
    assert english["answer"] != english["answer_is"]
    assert len(english["warnings"]) == len(english["warnings_is"])
    assert len(english["items"]) == len(icelandic["items"])

    stripped = english["answer"]
    for gap in [*_contract_gaps(contract), *DATA_TEXT]:
        stripped = stripped.replace(gap, "")
    assert not ICELANDIC_ONLY.search(stripped), english["answer"][:200]
    for warning in english["warnings"]:
        assert not ICELANDIC_ONLY.search(warning), warning[:200]


def test_every_published_intent_has_a_4a_golden_entry():
    golden = load_golden("ev15b4a_assistant_is.json")
    for item in ra.SUPPORTED_INTENTS:
        for suffix in ("", ".empty"):
            assert f"intent.{item['id']}{suffix}" in golden


def _strip_additive(value):
    """Drop fact/item keys added after a golden was captured (4c: drawing_identifier_en)."""

    if isinstance(value, dict):
        return {
            key: _strip_additive(item)
            for key, item in value.items()
            if key != "drawing_identifier_en"
        }
    if isinstance(value, (list, tuple)):
        return [_strip_additive(item) for item in value]
    return value


def test_all_four_golden_entries_still_reproduce():
    """The Icelandic payloads of 4a, 4b, 4c and 4d are unchanged end to end."""

    checks = (
        ("ev15b4a_assistant_is.json", a),
        ("ev15b4b_assistant_is.json", b),
        ("ev15b4c_assistant_is.json", c),
        ("ev15b4d_assistant_is.json", d),
    )
    failures: list[str] = []
    for golden_name, module in checks:
        golden = load_golden(golden_name)
        assert set(module.NAMES) == set(golden), golden_name
        for name in module.NAMES:
            if _strip_additive(dict(module.run_case(name))) != golden[name]:
                failures.append(f"{golden_name}:{name}")
    assert not failures, failures


def test_assistant_info_states_the_answer_language():
    assert ra.assistant_info("en")["answer_language"] == "en"
    assert ra.assistant_info("is")["answer_language"] == "is"
