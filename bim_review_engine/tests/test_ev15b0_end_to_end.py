"""EV-15B-0: a real extraction -> index -> detect -> contract run stores messages and
projects English next to the unchanged Icelandic text (production path, synthetic PDFs)."""
from __future__ import annotations

from pathlib import Path

from bim_engine import messages as m
from bim_engine.review_contract import CONTRACT_VERSION, build_review_contract
from tests.test_core3b_cross_revision import _detect, _run


def _revision_run(tmp_path: Path):
    db, cfg, run_id, _mapping = _run(
        tmp_path, a={"size": 500}, b={"issue": "B", "size": 550}
    )
    _detect(db, cfg, run_id)
    return db, run_id


def test_contract_carries_english_next_to_unchanged_icelandic(tmp_path):
    db, run_id = _revision_run(tmp_path)
    contract = build_review_contract(db, run_id)
    assert CONTRACT_VERSION == contract["contract_version"] == "1.69.2"
    findings = [f for f in contract["findings"] if f.get("category") == "revision_dimension_change"]
    assert len(findings) == 2
    for finding in findings:
        # Icelandic remains the authority and is unchanged.
        assert "Breyting á málsetningu milli teikningaútgáfa" in finding["title_is"]
        assert "ekki staðfest hönnunarvilla" in finding["summary_is"]
        assert "Munur að stærð: 50 mm" in finding["detail_is"]
        # English is present for every stored text and says the same thing.
        assert "Change in dimensioning between drawing revisions" in finding["title_en"]
        assert "not a confirmed design error" in finding["summary_en"]
        assert "Difference in size: 50 mm" in finding["detail_en"]
        assert "does not confirm a design error" in finding["uncertainty_en"]
        assert not any(ch in finding["detail_en"] for ch in "þðæ")
    coverage = contract["english_text"]
    assert coverage["findings"] == len(contract["findings"])
    # Two revision findings (EV-15B-0) and the synthetic run's R-E1 finding (converted in
    # EV-15B-1a) all carry English; nothing is left Icelandic-only in this run.
    assert coverage["english_complete"] == 3
    assert coverage["icelandic_only"] == coverage["findings"] - 3


def test_message_index_rows_exist_only_for_texts_actually_persisted(tmp_path):
    db, run_id = _revision_run(tmp_path)
    rows = db.conn.execute("SELECT text_sha256, msg_json FROM message_index").fetchall()
    assert rows, "detection must have persisted the messages behind its texts"
    stored = {row["title_is"] for row in db.conn.execute("SELECT title_is FROM visual_findings")}
    assert all(m.lookup(db.conn, [t]) for t in stored if "milli teikningaútgáfa" in t)


def test_a_finding_without_a_message_falls_back_to_icelandic_and_is_counted(tmp_path):
    db, run_id = _revision_run(tmp_path)
    db.conn.execute("DELETE FROM message_index")
    db.conn.commit()
    contract = build_review_contract(db, run_id)
    for finding in contract["findings"]:
        assert finding["title_en"] is None and finding["summary_en"] is None
        assert finding["title_is"]
    assert contract["english_text"]["english_complete"] == 0
    assert contract["english_text"]["icelandic_only"] == len(contract["findings"])
