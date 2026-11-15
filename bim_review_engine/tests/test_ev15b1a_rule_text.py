"""EV-15B-1a: core rule text converted to catalogue messages.

* Icelandic parity: every branch renders exactly the string the f-string produced
  (golden captured before conversion, ``tests/golden/ev15b1a_rule_text_is.json``).
* English: every produced text has a stored message that renders English with no
  Icelandic left, and a denial in Icelandic stays a denial in English.
* Persistence: a rule's persisted finding writes its message rows next to the
  unchanged Icelandic columns.
"""
from __future__ import annotations

import re

import pytest

from bim_engine import messages as m
from bim_engine.config import Config
from bim_engine.detection import DetectionController
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database
from tests._ev15b1a_cases import CASES, EXTRA_CASES, run_case
from tests._msg_golden import assert_matches_golden
from tests._seed import seed_run, title_block_spans

GOLDEN = "ev15b1a_rule_text_is.json"
ICELANDIC_ONLY = re.compile("[þðÞÐæÆöÖáéíóúýÁÉÍÓÚÝ]")
DENIAL = re.compile(r"\b(not|no|neither|nor|never|cannot)\b", re.IGNORECASE)


@pytest.mark.parametrize("name", sorted(CASES))
def test_icelandic_output_is_byte_identical_to_the_fstring_golden(name):
    assert_matches_golden(GOLDEN, name, run_case(name))


@pytest.mark.parametrize("name", sorted({**CASES, **EXTRA_CASES}))
def test_every_produced_text_has_a_stored_message_that_renders_english(name):
    # ``run_case`` drives the real finding store, which flushes the pending buffer to its
    # temporary database; the process-local ``known()`` lookup still holds the exact message
    # that rendered each text (the same guarantee ``_msg_golden.english_checks`` uses).
    texts = {value for value in run_case(name).values() if value}
    for text in texts:
        assert not m.known(text).untranslated_texts(), f"untranslated text: {text[:70]!r}"
        msg = m.known(text)
        assert msg.render("is") == text
        english = msg.render("en")
        assert english.strip() and english != text, f"English missing: {text[:70]!r}"
        assert not ICELANDIC_ONLY.search(english), f"Icelandic left in English: {english[:160]!r}"


def test_english_templates_carry_no_icelandic_letters():
    for key in m.registry_keys():
        if not key.startswith(("r.", "lc.", "dd.")):
            continue
        _is_text, en_text = m.template_pair(key)
        assert not ICELANDIC_ONLY.search(en_text), key


def test_every_icelandic_denial_stays_a_denial_in_english():
    for key in m.registry_keys():
        if not key.startswith(("r.", "lc.", "dd.")):
            continue
        is_text, en_text = m.template_pair(key)
        if "ekki" in is_text:
            assert DENIAL.search(en_text), key


def test_converted_catalogue_keeps_the_shared_glossary_terms():
    from bim_engine.messages import glossary as GL

    assert GL.UNKNOWN().render("is") == "óþekkt"
    assert GL.list_and(["a", "b", "c"]).render("is") == "a, b og c"
    assert GL.list_and(["a", "b", "c"]).render("en") == "a, b and c"
    assert GL.list_and([]) == ""


def test_branch_templates_without_a_fixture_keep_their_icelandic_and_render_english():
    # dd.none_consistent needs a duplicate extent where no reading agrees with the scale;
    # r.e1.detail.submission_revision needs an overlapping submission with one printed
    # revision. Neither is constructible from the existing fixtures, so their Icelandic
    # literal is pinned here and their English is checked.
    from bim_engine.messages import cat_duplicate_dimension as DD
    from bim_engine.messages import cat_rules as RL

    assert (
        DD.DD_NONE_CONSISTENT().render("is")
        == "Ekkert þeirra stenst skráðan mælikvarða sjálfstætt."
    )
    assert "independently" in DD.DD_NONE_CONSISTENT().render("en")
    revision = RL.E1_DETAIL_SUBMISSION_REVISION(revision="T02")
    assert revision.render("is") == "og sömu útgáfu (T02)"
    assert "(T02)" in revision.render("en")


def test_a_persisted_rule_finding_writes_its_message_rows(tmp_path):
    src = tmp_path / "src"
    cfg = Config(data_dir=tmp_path / "data", source_root=src, min_native_text_chars=20)
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    try:
        seed_run(
            db,
            [
                {
                    "rel_path": "77031-TC-902-20000-1-00-A99.pdf",
                    "spans": title_block_spans("77031-TC-902-20000-1-00-A41"),
                }
            ],
            run_id="run-ev15b1a-persist",
            source_root="C:/ev15b1a",
        )
        IndexingController(db, cfg).index_run("run-ev15b1a-persist")
        DetectionController(db, cfg).detect("run-ev15b1a-persist", rule_ids=["R-A1"])
        row = db.conn.execute(
            "SELECT title_is, summary_is, detail_is, reviewer_action_is, uncertainty_is "
            "FROM findings WHERE rule_id = 'R-A1'"
        ).fetchone()
        assert row is not None
        stored = {row[name] for name in row.keys() if row[name]}
        found = m.lookup(db.conn, sorted(stored))
        assert set(found) == stored
        for text, msg in found.items():
            assert msg.render("is") == text
            assert msg.render("en") != text
    finally:
        db.close()
