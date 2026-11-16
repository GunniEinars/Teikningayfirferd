"""EV-15B-1c: remaining persisted-finding producers.

* Icelandic parity: every branch renders exactly the string the f-string produced
  (golden captured before conversion, ``tests/golden/ev15b1c_finding_text_is.json``).
* English: every produced text has a stored message that renders English with no
  Icelandic left outside declared data text or a declared unconverted base.
* Claim guards: the advisory/limitation sentences keep their denials.
* Rule definitions stay literals; a drift guard ties each to its catalogue title.
"""
from __future__ import annotations

import re

import pytest

from bim_engine import messages as m
from bim_engine.messages import cat_chain_member as CM
from bim_engine.messages import cat_dimension_chain as DC
from bim_engine.messages import cat_foundation as FP
from bim_engine.messages import cat_opening_schedule as OSCHED
from bim_engine.storage import Database
from tests._ev15b1c_cases import ALL_CASES, run_case
from tests._msg_golden import assert_matches_golden

GOLDEN = "ev15b1c_finding_text_is.json"
FIELDS = ("title_is", "summary_is", "detail_is", "reviewer_action_is", "uncertainty_is")
ICELANDIC_ONLY = re.compile("[þðÞÐæÆöÖáéíóúýÁÉÍÓÚÝ]")
DENIAL = re.compile(r"\b(not|no|neither|nor|never|cannot|unavailable|without)\b", re.IGNORECASE)
NEW_PREFIXES = ("os.", "fp.", "dc.", "cm.", "br.", "dsr.", "v2m.")
# Synthetic payload text of the V2 materialisation cases (candidate/model text, not a
# template). In production this text is provider/candidate output and is excluded.
V2_BASE = {"Samantekt.", "Upplýsingar.", "Aðgerð.", "Grunnóvissa."}
# Drawing-data text carried through (synthetic finding titles/summaries in the
# bulk and drawing-set cases); not catalogue wording.
DATA_TEXT = {"Titill", "Samantekt E."}


def _all_texts(case: str, tmp_path) -> dict[str, str]:
    return run_case(case, tmp_path / case)


def _texts(case: str, tmp_path) -> set[str]:
    produced = _all_texts(case, tmp_path)
    if case == "bulk_all":
        return {
            value
            for group in produced.values()
            for value in group.values()
            if value
        }
    return {
        value
        for key, value in produced.items()
        if key != "rule_title_is" and value
    }


@pytest.mark.parametrize("name", sorted(ALL_CASES))
def test_icelandic_output_is_byte_identical_to_the_fstring_golden(name, tmp_path):
    assert_matches_golden(GOLDEN, name, _all_texts(name, tmp_path))


@pytest.mark.parametrize("name", sorted(ALL_CASES))
def test_every_produced_text_has_a_stored_message_that_renders_english(name, tmp_path):
    for text in _texts(name, tmp_path):
        if text in DATA_TEXT:
            continue
        msg = m.known(text)
        assert not msg.untranslated_texts() or set(msg.untranslated_texts()) <= V2_BASE, (
            f"untranslated text: {text[:70]!r}"
        )
        assert msg.render("is") == text
        english = msg.render("en")
        assert english.strip()
        if text in V2_BASE:
            # Declared candidate/model text: English falls back to the original.
            continue
        if not any(ch.islower() for ch in text):
            # A bare data identifier/title renders identically in both languages.
            continue
        assert english != text, f"English missing: {text[:70]!r}"
        stripped = english
        for gap in list(msg.untranslated_texts()) + list(DATA_TEXT):
            stripped = stripped.replace(gap, "")
        assert not ICELANDIC_ONLY.search(stripped), f"Icelandic left in English: {english[:160]!r}"


def test_english_templates_carry_no_icelandic_letters():
    for key in m.registry_keys():
        if not key.startswith(NEW_PREFIXES):
            continue
        _is_text, en_text = m.template_pair(key)
        assert not ICELANDIC_ONLY.search(en_text), key


def test_every_icelandic_denial_stays_a_denial_in_english():
    for key in m.registry_keys():
        if not key.startswith(NEW_PREFIXES):
            continue
        is_text, en_text = m.template_pair(key)
        if "ekki" in is_text:
            assert DENIAL.search(en_text), key


def test_every_confirmed_or_defect_word_has_an_english_counterpart():
    for key in m.registry_keys():
        if not key.startswith(NEW_PREFIXES):
            continue
        is_text, en_text = m.template_pair(key)
        if "staðfest" in is_text:
            assert (
                "confirm" in en_text.lower() or "establish" in en_text.lower()
            ), key
        if "villa" in is_text:
            assert "error" in en_text.lower() or "defect" in en_text.lower(), key


@pytest.mark.parametrize(
    "rule, factory",
    [
        ("opening_schedule", OSCHED.OS_TITLE),
        ("foundation_pads", FP.FP_TITLE),
        ("dimension_chain", DC.DC_TITLE),
        ("dimension_chain_member", CM.CM_TITLE),
    ],
)
def test_each_rule_definition_title_matches_its_catalogue_title(rule, factory):
    from bim_engine import dimension_chain, dimension_chain_member, foundation_pads
    from bim_engine import opening_schedule

    classes = {
        "opening_schedule": opening_schedule.OpeningScheduleCoverage,
        "foundation_pads": foundation_pads.FoundationPadTypeConsistency,
        "dimension_chain": dimension_chain.DimensionChainClosure,
        "dimension_chain_member": dimension_chain_member.ChainMemberContradiction,
    }
    assert classes[rule].title_is == factory().render("is")


def test_the_contract_exposes_the_type_level_scope_note_in_english(tmp_path):
    from bim_engine.review_contract import build_review_contract
    from tests.test_core3b_cross_revision import _detect, _run

    db, cfg, run_id, _ = _run(
        tmp_path, a={"size": 500}, b={"issue": "B", "size": 550}
    )
    try:
        _detect(db, cfg, run_id)
        contract = build_review_contract(db, run_id)
        notes = [
            item.get("type_level_scope_note_en")
            for item in contract["findings"]
            if item.get("type_level_scope_note_en")
        ]
        assert notes, "no comparison exposed the stored type-level scope note"
        assert not any(ICELANDIC_ONLY.search(note) for note in notes)
    finally:
        db.close()


def test_a_persisted_candidate_writes_message_rows_for_all_five_texts(tmp_path):
    db = Database(tmp_path / "m.db")
    db.init_schema()
    try:
        produced = run_case("cm_ends")
        with db.transaction() as cur:
            m.flush_pending(cur, db)
        stored = {value for value in produced.values() if value}
        found = m.lookup(db.conn, sorted(stored))
        assert set(found) == stored
        for text, msg in found.items():
            assert msg.render("is") == text
            assert msg.render("en") != text
            assert not msg.untranslated_texts()
    finally:
        db.close()
