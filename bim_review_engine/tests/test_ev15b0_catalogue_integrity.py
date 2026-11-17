"""EV-15B-0 integrity: the read side must work in a FRESH process, catalogue keys are frozen,
rolled-back transactions lose no message, and nothing review carry compares has changed."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from bim_engine import messages as m
from bim_engine.messages import cat_native_comparison as NC
from bim_engine.messages import glossary as GL
from bim_engine.storage import Database
from tests._ev15b0_enrich_cases import Cand, cases
from bim_engine.native_dimension_comparison import _enrich_candidate

ROOT = Path(__file__).resolve().parents[1]
MESSAGES_DIR = ROOT / "bim_engine" / "messages"


def test_every_catalogue_module_is_imported_statically_by_the_package():
    files = {p.stem for p in MESSAGES_DIR.glob("*.py") if p.stem.startswith("cat_") or p.stem == "glossary"}
    assert files == set(m.CATALOGUE_MODULES)
    source = (MESSAGES_DIR / "__init__.py").read_text(encoding="utf-8")
    for name in files:
        assert f"from . import {name}" in source, name


def test_frozen_catalogue_keys_have_not_changed():
    sys.path.insert(0, str(ROOT / "tools"))
    try:
        import ev15b_catalogue_snapshot as snapshot
    finally:
        sys.path.pop(0)
    assert snapshot.main(["x", "--check"]) == 0


def test_contract_english_resolves_in_a_fresh_process_against_a_database_written_elsewhere(tmp_path):
    from tests.test_core3b_cross_revision import _detect, _run

    db, cfg, run_id, _ = _run(tmp_path, a={"size": 500}, b={"issue": "B", "size": 550})
    _detect(db, cfg, run_id)
    db_path = str(db.db_path)
    db.close()
    script = (
        "import sys, json; sys.path.insert(0, sys.argv[1]);"
        "from bim_engine.storage import Database;"
        "from bim_engine.review_contract import build_review_contract;"
        "db = Database(sys.argv[2]); db.init_schema();"
        "c = build_review_contract(db, sys.argv[3]);"
        "print(json.dumps(c['english_text']))"
    )
    done = subprocess.run(
        [sys.executable, "-c", script, str(ROOT), db_path, run_id],
        capture_output=True, text=True, encoding="utf-8", timeout=300,
    )
    assert done.returncode == 0, done.stderr[-800:]
    coverage = json.loads(done.stdout.strip().splitlines()[-1])
    # EV-15B-1a: the run's R-E1 finding is converted too, so all three findings resolve.
    assert coverage["english_complete"] == 3, coverage


def test_rolled_back_transaction_requeues_its_messages(tmp_path):
    db = Database(tmp_path / "r.db")
    db.init_schema()
    try:
        text = NC.REV_TITLE().icelandic()
        with pytest.raises(RuntimeError):
            with db.transaction() as cur:
                assert m.flush_pending(cur, db) >= 1
                raise RuntimeError("boom")
        assert db.conn.execute("SELECT COUNT(*) FROM message_index").fetchone()[0] == 0
        with db.transaction() as cur:
            assert m.flush_pending(cur, db) >= 1
        assert m.text_sha256(text) in {r[0] for r in db.conn.execute("SELECT text_sha256 FROM message_index")}
    finally:
        db.close()


def test_gap_free_message_replaces_a_row_that_embeds_an_untranslated_fragment(tmp_path):
    db = Database(tmp_path / "g.db")
    db.init_schema()
    try:
        text = "Grunnsamantekt."
        gap = m.join(m.untranslated(text))
        m.remember(text, gap)
        with db.transaction() as cur:
            m.flush_pending(cur, db)
        row = db.conn.execute("SELECT msg_json FROM message_index").fetchone()[0]
        assert "_untranslated" in row
        # a producer is converted later: same Icelandic text, now a real message
        real = m.define("t.gapfree", is_="Grunnsamantekt.", en="Base summary.")()
        m.remember(text, real)
        with db.transaction() as cur:
            m.flush_pending(cur, db)
        row = db.conn.execute("SELECT msg_json FROM message_index").fetchone()[0]
        assert "_untranslated" not in row and "t.gapfree" in row
        # and a later gap-carrying document never replaces a gap-free one
        m.remember(text, gap)
        with db.transaction() as cur:
            m.flush_pending(cur, db)
        assert "t.gapfree" in db.conn.execute("SELECT msg_json FROM message_index").fetchone()[0]
    finally:
        db.close()


def test_resolver_refuses_english_when_the_stored_message_no_longer_renders_the_stored_text(tmp_path):
    db = Database(tmp_path / "x.db")
    db.init_schema()
    try:
        m.define("t.drift", is_="Gamall texti.", en="Old text.")
        with db.transaction() as cur:
            cur.execute(
                "INSERT INTO message_index(text_sha256, msg_json, catalog_version, created_at) VALUES (?,?,?,?)",
                (m.text_sha256("Annar texti."), json.dumps({"k": "t.drift", "p": {}}), "0", "x"),
            )
        assert m.EnglishResolver(db.conn).english("Annar texti.") is None
    finally:
        db.close()


def test_review_carry_inputs_are_unchanged_by_this_slice():
    """Carry candidates need equal rule / rule-set / index / engine / skill versions; none moved."""
    from bim_engine.constants import (
        ENGINE_VERSION, INDEX_RULE_VERSION, RULE_SET_VERSION,
    )
    from bim_engine.native_dimension_comparison import NATIVE_DIMENSION_COMPARISON_VERSION
    from bim_engine.skill_dimension import SKILL_DIMENSION_CONSISTENCY_VERSION

    assert ENGINE_VERSION == "0.4.0"
    assert RULE_SET_VERSION == "3.19.3"
    assert INDEX_RULE_VERSION == "2.9.23"
    assert NATIVE_DIMENSION_COMPARISON_VERSION
    assert SKILL_DIMENSION_CONSISTENCY_VERSION


def test_missing_uncertainty_no_longer_prints_the_word_none():
    """The f-string implementation rendered 'None ...' for a missing uncertainty (a latent defect);
    a real candidate always carries a string, so this only documents the one intentional difference."""
    candidate = _enrich_candidate(Cand(uncertainty_is=None), cases()["default"])
    assert not candidate.uncertainty_is.startswith("None")
    assert candidate.uncertainty_is.startswith("Samanburðurinn")


def test_define_keeps_glossary_terms_letter_only_in_catalogue():
    assert GL.PAGE_N(n=3).render("en") == "page 3"
