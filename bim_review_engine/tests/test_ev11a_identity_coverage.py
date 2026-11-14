"""EV-11A: identity-coverage honesty (drawing pages, state, limitation).

The tests drive the production coverage/contract projection and the production
PDF limitation renderer. They use synthetic pages only.
"""

from __future__ import annotations

from bim_engine.analysis_coverage import build_coverage_summary
from bim_engine.indexing import IndexingController
from bim_engine.report_pdf import _limitations
from bim_engine.review_contract import build_review_contract
from bim_engine.storage import Database
from tests._seed import seed_run, title_block_spans

NUMBER = "77031-TC-902-20000-1-00-A41"


def _drawing(rel_path, number=None):
    return {
        "rel_path": rel_path,
        "spans": title_block_spans(number or NUMBER),
    }


def _plain(rel_path):
    return {"rel_path": rel_path, "spans": []}


def _seed(cfg, db, pages, run_id):
    run_id, _mapping = seed_run(db, pages, run_id=run_id, source_root="C:/ev11a")
    IndexingController(db, cfg).index_run(run_id)
    return run_id


def test_identity_low_state_and_limitation_when_half_or_more_have_no_number(
    make_config,
):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id = _seed(
            cfg,
            db,
            [_drawing("a.pdf"), _plain("b.pdf"), _plain("c.pdf"), _plain("d.pdf"),
             _plain("e.pdf"), _plain("f.pdf")],
            "run-ev11a-low",
        )
        summary = build_coverage_summary(db, run_id, task_complete=True)
        assert summary.identity_coverage["drawing_pages"] == 6
        assert summary.identity_coverage["drawing_pages_with_identifier"] == 1
        assert summary.identity_coverage["state"] == "identity_low"
        limitation = summary.identity_coverage["limitation"]
        assert "5 af 6 blöðum" in limitation
        assert limitation in summary.limitations

        contract = build_review_contract(db, run_id)
        block = contract["analysis_coverage"]["identity_coverage"]
        assert block["state"] == "identity_low"
        assert block["limitation"] == limitation
        assert limitation in contract["analysis_coverage"]["limitations"]


def test_identity_state_is_ok_at_exactly_half(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id = _seed(
            cfg,
            db,
            [_drawing("a.pdf"), _drawing("b.pdf"), _drawing("c.pdf"),
             _plain("d.pdf"), _plain("e.pdf"), _plain("f.pdf")],
            "run-ev11a-half",
        )
        summary = build_coverage_summary(db, run_id, task_complete=True)
        assert summary.identity_coverage["state"] == "ok"
        assert summary.identity_coverage["limitation"] is None


def test_identity_state_is_not_applicable_below_five_drawing_pages(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id = _seed(
            cfg,
            db,
            [_plain("a.pdf"), _plain("b.pdf"), _plain("c.pdf"), _plain("d.pdf")],
            "run-ev11a-small",
        )
        summary = build_coverage_summary(db, run_id, task_complete=True)
        assert summary.identity_coverage["drawing_pages"] == 4
        assert summary.identity_coverage["state"] == "not_applicable"
        assert summary.identity_coverage["limitation"] is None


def test_pdf_limitations_carry_the_identity_low_statement():
    text = "Á 5 af 6 blöðum fannst ekkert teikninganúmer, því var ekki hægt að meta afrit."
    data = {
        "analysis_coverage": {
            "identity_coverage": {"state": "identity_low", "limitation": text}
        },
        "review_history": {"audit_events_available": True},
    }
    assert text in _limitations(data)

    data_ok = {
        "analysis_coverage": {
            "identity_coverage": {"state": "ok", "limitation": None}
        },
        "review_history": {"audit_events_available": True},
    }
    assert text not in _limitations(data_ok)
