"""EV-15B-1b: dimension-conflict, project-property and opening-property text.

* Icelandic parity: every branch renders exactly the string the f-string produced
  (golden captured before conversion, ``tests/golden/ev15b1b_finding_text_is.json``).
* English: every produced text has a stored message that renders English with no
  Icelandic left, and a denial or an unconfirmed claim stays one in English.
* No gap: the enriched dimension findings of the three standard fixtures embed no
  ``untranslated`` fragment after this conversion.
* Persistence: the message behind each persisted text is written next to the
  unchanged Icelandic column.
"""
from __future__ import annotations

import re

import pytest

from bim_engine import messages as m
from bim_engine.opening_property_consistency import OpeningPropertyConsistency
from bim_engine.storage import Database
from tests._ev15b1b_cases import CASES, run_case
from tests._msg_golden import assert_matches_golden

GOLDEN = "ev15b1b_finding_text_is.json"
FIELDS = ("title_is", "summary_is", "detail_is", "reviewer_action_is", "uncertainty_is")
ICELANDIC_ONLY = re.compile("[þðÞÐæÆöÖáéíóúýÁÉÍÓÚÝ]")
DENIAL = re.compile(r"\b(not|no|neither|nor|never|cannot)\b", re.IGNORECASE)
NEW_PREFIXES = ("sk.", "pp.", "op.")


def _texts(name: str) -> set[str]:
    return {value for value in run_case(name).values() if value}


@pytest.mark.parametrize("name", sorted(CASES))
def test_icelandic_output_is_byte_identical_to_the_fstring_golden(name):
    assert_matches_golden(GOLDEN, name, run_case(name))


@pytest.mark.parametrize("name", sorted(CASES))
def test_every_produced_text_has_a_stored_message_that_renders_english(name):
    # ``run_case`` calls the real builder, which records the exact message that
    # rendered each text (``Msg.icelandic``), so ``known`` resolves it here.
    for text in _texts(name):
        assert not m.known(text).untranslated_texts(), f"untranslated text: {text[:70]!r}"
        msg = m.known(text)
        assert msg.render("is") == text
        english = msg.render("en")
        assert english.strip() and english != text, f"English missing: {text[:70]!r}"
        assert not ICELANDIC_ONLY.search(english), f"Icelandic left in English: {english[:160]!r}"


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


def test_every_unconfirmed_or_error_word_has_an_english_counterpart():
    for key in m.registry_keys():
        if not key.startswith(NEW_PREFIXES):
            continue
        is_text, en_text = m.template_pair(key)
        if "staðfest" in is_text:
            assert "confirm" in en_text.lower(), key
        if "villa" in is_text:
            # The product vocabulary says "defect" for the Icelandic "villa"
            # ("possible inconsistency", never "error"); accept either word.
            assert "error" in en_text.lower() or "defect" in en_text.lower(), key


def test_the_unmapped_empty_property_label_keeps_its_icelandic_fallback():
    """The f-string fallback was the literal ``eiginleiki``; the generic glossary
    term renders the same word. No fixture reaches this branch (a named property
    always has a label), so the literal is pinned here."""
    from bim_engine.messages import cat_project_property as PP
    from bim_engine.messages import glossary as GL

    assert GL.PROPERTY_GENERIC().render("is") == "eiginleiki"
    assert GL.PROPERTY_GENERIC().render("en") == "property"
    summary = PP.PP_SUMMARY(
        property=GL.PROPERTY_GENERIC(),
        element="E1",
        source_value="1",
        source_drawing="A",
        target_value="2",
        target_drawing="B",
    )
    assert summary.render("is") == (
        "Mögulegt ósamræmi í skýrðum eiginleika (eiginleiki): „E1“ er 1 á A en 2 á B."
    )
    assert "(property)" in summary.render("en")


def test_opening_rule_definition_title_is_the_catalogue_title():
    """The rule definition stays a literal for the rule registry; this guard stops
    the two copies of the sentence drifting apart."""
    from bim_engine.messages import cat_opening_property as OP

    assert OpeningPropertyConsistency.title_is == OP.OP_TITLE().render("is")


def test_a_persisted_candidate_writes_message_rows_for_all_five_texts(tmp_path):
    from tests._ev15b1b_cases import case_sk_native

    db = Database(tmp_path / "m.db")
    db.init_schema()
    try:
        candidate = case_sk_native()
        with db.transaction() as cur:
            m.flush_pending(cur, db)
        stored = {getattr(candidate, name) for name in FIELDS if getattr(candidate, name)}
        found = m.lookup(db.conn, sorted(stored))
        assert set(found) == stored
        for text, msg in found.items():
            assert msg.render("is") == text
            assert msg.render("en") != text
            assert not msg.untranslated_texts()
    finally:
        db.close()


# ---------------------------------------------------------------------------
# The named standard fixtures must leave no untranslated fragment behind
# ---------------------------------------------------------------------------


def _assert_no_untranslated(db, run_id: str) -> int:
    texts: set[str] = set()
    for table in ("findings", "visual_findings"):
        for row in db.conn.execute(f"SELECT * FROM {table} WHERE run_id = ?", (run_id,)):
            for name in FIELDS:
                value = row[name] if name in row.keys() else None
                if value:
                    texts.add(value)
    found = m.lookup(db.conn, sorted(texts))
    missing = texts - set(found)
    assert not missing, f"{len(missing)} persisted text(s) without a stored message"
    for text, msg in found.items():
        assert not msg.untranslated_texts(), f"untranslated fragment in {text[:60]!r}"
    return len(texts)


def test_core3b_cross_revision_enriched_findings_have_no_untranslated_fragment(tmp_path):
    from tests.test_core3b_cross_revision import _detect, _run

    db, cfg, run_id, _ = _run(tmp_path, a={"size": 500}, b={"issue": "B", "size": 550})
    try:
        _detect(db, cfg, run_id)
        assert _assert_no_untranslated(db, run_id) > 0
    finally:
        db.close()


def test_core3a_cross_view_enriched_findings_have_no_untranslated_fragment(tmp_path):
    from tests.test_core3a_cross_view import _run

    db, _cfg, run_id, *_rest = _run(tmp_path)
    try:
        assert _assert_no_untranslated(db, run_id) > 0
    finally:
        db.close()


def test_generalization_4a_duplicate_submission_has_no_untranslated_fragment(tmp_path):
    from tests.test_generalization_4a_duplicate_submission import _run_fixture

    _detection, db, _cfg, run_id, _mapping = _run_fixture(
        tmp_path, value=(1445.0, 1500.0)
    )
    try:
        assert _assert_no_untranslated(db, run_id) > 0
    finally:
        db.close()
