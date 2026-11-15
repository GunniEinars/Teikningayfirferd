"""EV-15B-0: message catalogue, schema v19 index and the native comparison pattern.

* Icelandic parity: the converted ``_enrich_candidate`` renders exactly the strings
  recorded from the f-string implementation (golden captured before conversion).
* English: every branch renders, carries no Icelandic-only letters from the catalogue,
  and the only Icelandic fragments are the declared base-candidate gaps.
* Persistence: v18 -> v19 migration is additive; the index is keyed by the exact
  Icelandic text, so English can never attach to different Icelandic text.
"""
from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

import pytest

from bim_engine import messages as m
from bim_engine.constants import SCHEMA_VERSION
from bim_engine.messages import cat_native_comparison as NC
from bim_engine.messages import glossary as GL
from bim_engine.messages.core import MessageError, template_pair
from bim_engine.native_dimension_comparison import _enrich_candidate
from bim_engine.storage import Database
from tests._ev15b0_enrich_cases import Cand, cases

GOLDEN = Path(__file__).parent / "golden" / "ev15b0_native_comparison_is.json"
FIELDS = ("title_is", "summary_is", "detail_is", "reviewer_action_is", "uncertainty_is")
# Drawing text carried through as data (view headings of the fixture), not catalogue wording.
DATA_TEXT = ["Snið A-A", "Snið B-B"]
ICELANDIC_ONLY = re.compile("[þðÞÐæÆöÖáéíóúýÁÉÍÓÚÝ]")


def test_schema_version_is_19():
    assert SCHEMA_VERSION == 19


@pytest.mark.parametrize("name", sorted(cases()))
def test_icelandic_output_is_byte_identical_to_the_fstring_golden(name):
    golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
    candidate = _enrich_candidate(Cand(), cases()[name])
    for field in FIELDS:
        assert getattr(candidate, field) == golden[name][field], (name, field)


@pytest.mark.parametrize("name", sorted(cases()))
def test_every_enriched_text_has_a_stored_message_that_renders_english(name):
    candidate = _enrich_candidate(Cand(), cases()[name])
    texts = {getattr(candidate, f) for f in FIELDS if getattr(candidate, f)}
    base = {Cand().title_is, Cand().summary_is, Cand().detail_is,
            Cand().reviewer_action_is, Cand().uncertainty_is}
    pending = dict(m.core.take_pending())
    for text in texts - base:
        doc = pending.get(m.text_sha256(text))
        assert doc is not None, (name, text[:60])
        msg = m.from_json(json.loads(doc))
        assert msg.render("is") == text
        english = msg.render("en")
        assert english.strip() and english != text
        # The only Icelandic allowed in English output is a declared base-candidate gap.
        stripped = english
        for gap in msg.untranslated_texts() + DATA_TEXT:
            stripped = stripped.replace(gap, "")
        assert not ICELANDIC_ONLY.search(stripped), (name, english[:200])


def test_english_never_claims_more_than_icelandic_for_confirmation_words():
    """Spot guard: sentences that deny confirmation in Icelandic must deny it in English."""
    for key in m.registry_keys():
        if not key.startswith("nc."):
            continue
        is_text, en_text = template_pair(key)
        if "ekki staðfest" in is_text or "staðfestir ekki" in is_text:
            assert re.search(r"\bnot\b|\bdoes not\b|\bno\b", en_text), key


def test_template_placeholders_match_and_english_is_never_empty():
    for key in m.registry_keys():
        is_text, en_text = template_pair(key)
        assert en_text.strip(), key
        assert sorted(set(re.findall(r"\{(\w+)", is_text))) == sorted(set(re.findall(r"\{(\w+)", en_text))), key


def test_define_rejects_mismatched_placeholders_and_redefinition():
    with pytest.raises(MessageError):
        m.define("t.bad", is_="a {x}", en="a {y}")
    m.define("t.once", is_="a", en="b")
    with pytest.raises(MessageError):
        m.define("t.once", is_="a", en="c")


def test_join_rejects_literal_letters_and_factory_rejects_unknown_params():
    with pytest.raises(MessageError):
        m.join("text", GL.DIMENSION_NOM())
    with pytest.raises(MessageError):
        GL.PAGE_N(n=1, extra=2)
    with pytest.raises(MessageError):
        GL.PAGE_N(n=[1])


def test_known_embeds_registered_text_and_flags_unknown_text():
    msg = GL.PAGE_N(n=4)
    text = msg.icelandic()
    assert m.known(text).render("en") == "page 4"
    gap = m.known("óþekktur texti")
    assert gap.untranslated_texts() == ["óþekktur texti"]
    assert gap.render("en") == "óþekktur texti"


def test_message_json_round_trip_is_stable():
    msg = NC.REV_WHERE(
        source_revision="A", source_location=GL.PAGE_N(n=3),
        target_revision="B", target_location=m.join(GL.PAGE_UNKNOWN(), NC.REV_LOC_CHAIN(chain="abc")),
    )
    again = m.from_json(json.loads(json.dumps(msg.to_json())))
    assert again.render("is") == msg.render("is")
    assert again.render("en") == msg.render("en")


# --- persistence ----------------------------------------------------------------

def _open(tmp_path: Path, name="a.db") -> Database:
    db = Database(tmp_path / name)
    db.init_schema()
    return db


def test_fresh_database_has_message_index_and_v19(tmp_path):
    db = _open(tmp_path)
    try:
        assert db.get_meta("schema_version") == "19"
        cols = [r[1] for r in db.conn.execute("PRAGMA table_info(message_index)")]
        assert cols == ["text_sha256", "msg_json", "catalog_version", "created_at"]
    finally:
        db.close()


def test_v18_database_migrates_additively_and_keeps_every_row(tmp_path):
    db = _open(tmp_path)
    db.conn.execute("DROP TABLE message_index")
    db.conn.execute("UPDATE meta SET value='18' WHERE key='schema_version'")
    db.conn.execute("PRAGMA user_version = 18")
    db.conn.commit()
    before = {
        r[0]: db.conn.execute(f'SELECT COUNT(*) FROM "{r[0]}"').fetchone()[0]
        for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
    }
    db.close()
    db = Database(tmp_path / "a.db")
    db.init_schema()
    try:
        assert db.get_meta("schema_version") == "19"
        after = {
            r[0]: db.conn.execute(f'SELECT COUNT(*) FROM "{r[0]}"').fetchone()[0]
            for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
        }
        assert set(after) - set(before) == {"message_index"}
        assert all(after[t] == before[t] for t in before)
    finally:
        db.close()
    backups = [p for p in tmp_path.iterdir() if p.name.startswith("a.db.pre-v18-") and p.name.endswith(".bak")]
    assert backups, "a verified pre-migration backup must exist"


def test_flush_and_lookup_are_keyed_by_the_exact_icelandic_text(tmp_path):
    db = _open(tmp_path)
    try:
        msg = NC.REV_TITLE_PROP(label=GL.PROP_WIDTH())
        text = msg.icelandic()
        other = NC.REV_TITLE().icelandic()
        with db.transaction() as cur:
            assert m.flush_pending(cur) >= 2
        found = m.lookup(db.conn, [text, other, "ótengdur texti"])
        assert set(found) == {text, other}
        assert found[text].render("en") == msg.render("en")
        assert "ótengdur texti" not in found
        # append-only: flushing the same text again writes nothing new
        NC.REV_TITLE().icelandic()
        before = db.conn.execute("SELECT COUNT(*) FROM message_index").fetchone()[0]
        with db.transaction() as cur:
            m.flush_pending(cur)
        assert db.conn.execute("SELECT COUNT(*) FROM message_index").fetchone()[0] == before
    finally:
        db.close()


def test_resolver_returns_none_for_text_without_a_message_and_for_stale_keys(tmp_path):
    db = _open(tmp_path)
    try:
        with db.transaction() as cur:
            cur.execute(
                "INSERT INTO message_index(text_sha256, msg_json, catalog_version, created_at) VALUES (?,?,?,?)",
                (m.text_sha256("gamall texti"), json.dumps({"k": "no.such.key", "p": {}}), "0", "x"),
            )
        resolver = m.EnglishResolver(db.conn)
        assert resolver.english("gamall texti") is None
        assert resolver.english("aldrei skráð") is None
        assert resolver.english("") is None
    finally:
        db.close()
