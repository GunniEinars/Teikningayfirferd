"""EV-11A: R-D1 foreign-typo gate, series/date references, identity coverage.

These tests exercise the production indexing and detection paths. They use
synthetic pages only; no real drawing text or installed data is touched.
"""

from __future__ import annotations

from bim_engine.detection import DetectionController
from bim_engine.findings_store import FindingsStore
from bim_engine.indexing import IndexingController
from bim_engine.profiles import norm_identifier
from bim_engine.storage import Database
from tests._seed import seed_run, span, title_block_spans
from tests.test_references import _extract, _tb

A41 = "77031-TC-902-20000-1-00-A41"
TYPO_SOURCE = "21031-TC-902-20000-1-00-A41"
TYPO_TARGET = "21013-TC-902-20000-1-00-A41"
ONE_EDIT_TARGET = "21001-TC-902-20000-1-00-A41"


def _page(rel_path, number, extra=None, category="Grunnmynd"):
    spans = title_block_spans(number, category=category)
    if extra:
        spans = spans + extra
    return {"rel_path": rel_path, "spans": spans}


def _body(text):
    return [span(text, 60, 300, 640, 312, 9.0, block_no=3, line_no=0)]


def _prepare(cfg, db, pages, run_id="run-ev11a"):
    run_id, _mapping = seed_run(db, pages, run_id=run_id, source_root="C:/ev11a")
    IndexingController(db, cfg).index_run(run_id)
    return run_id


def _evaluations(db, run_id, rule_id):
    return {
        str(row["outcome"]): (int(row["n"]), int(row["examined"]))
        for row in db.conn.execute(
            "SELECT outcome, COUNT(*) AS n, SUM(records_examined) AS examined "
            "FROM rule_evaluations WHERE run_id = ? AND rule_id = ? GROUP BY outcome",
            (run_id, rule_id),
        )
    }


def _findings(db, run_id, rule_id):
    return [f for f in FindingsStore(db).list_findings(run_id) if f["rule_id"] == rule_id]


# ---------------------------------------------------------------------------
# Requirement 1: short-prefix gate for foreign_typo
# ---------------------------------------------------------------------------


def test_real_project_number_typo_still_raises_foreign_typo(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id = _prepare(cfg, db, [
            _page("a.pdf", TYPO_SOURCE),
            _page("src.pdf", TYPO_SOURCE, _body(f"sjá teikningu {TYPO_TARGET}")),
        ])
        DetectionController(db, cfg).detect(run_id, rule_ids=["R-D1"])
        findings = _findings(db, run_id, "R-D1")
        assert len(findings) == 1
        assert "verkefnanúmer" in findings[0]["title_is"]


def test_single_edit_project_number_typo_still_raises_foreign_typo(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id = _prepare(cfg, db, [
            _page("a.pdf", TYPO_SOURCE),
            _page("src.pdf", TYPO_SOURCE, _body(f"sjá teikningu {ONE_EDIT_TARGET}")),
        ])
        DetectionController(db, cfg).detect(run_id, rule_ids=["R-D1"])
        assert len(_findings(db, run_id, "R-D1")) == 1


def test_short_prefix_near_match_is_external_not_a_finding(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id = _prepare(cfg, db, [
            _page("a.pdf", "A-101"),
            _page("e.pdf", "E-201"),
            _page("r.pdf", "R1 -11"),
            _page("src.pdf", "A-101", _body("sjá teikningu B-101")),
        ])
        DetectionController(db, cfg).detect(run_id, rule_ids=["R-D1"])
        assert _findings(db, run_id, "R-D1") == []
        evals = _evaluations(db, run_id, "R-D1")
        assert evals.get("evaluated_clean", (0, 0))[0] == 1


def test_short_product_code_is_not_a_foreign_typo(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id = _prepare(cfg, db, [
            _page("a.pdf", "A-101"),
            _page("e.pdf", "E-201"),
            _page("r.pdf", "R1 -11"),
            _page("src.pdf", "A-101", _body("sjá teikningu BP-24-LS/8CS-100")),
        ])
        DetectionController(db, cfg).detect(run_id, rule_ids=["R-D1"])
        assert _findings(db, run_id, "R-D1") == []


# ---------------------------------------------------------------------------
# Requirement 2: a series is not a single-sheet reference
# ---------------------------------------------------------------------------


def test_series_following_token_is_not_extracted():
    spans = _tb() + _body("refer to A500 SERIES sheets")
    _ident, (refs, _m) = _extract(spans)
    assert not any(r.normalized_identifier == norm_identifier("A500") for r in refs)


def test_series_introducing_token_is_not_extracted():
    spans = _tb() + _body("SERIES A500 sheets apply")
    _ident, (refs, _m) = _extract(spans)
    assert not any(r.normalized_identifier == norm_identifier("A500") for r in refs)


def test_four_character_near_match_is_external_not_a_typo(make_config):
    # Measured false class: a 4-character type/series code (A500) near a
    # 4-character collection prefix (A501) is not a meaningful typo.
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id = _prepare(cfg, db, [
            _page("a.pdf", "A501"),
            _page("src.pdf", "A501", _body("sjá teikningu A500")),
        ])
        DetectionController(db, cfg).detect(run_id, rule_ids=["R-D1"])
        assert _findings(db, run_id, "R-D1") == []
        evals = _evaluations(db, run_id, "R-D1")
        assert evals.get("evaluated_clean", (0, 0))[0] == 1


def test_a_real_sheet_code_near_a_series_word_is_kept():
    spans = _tb() + _body("see drawing 85.01-101")
    _ident, (refs, _m) = _extract(spans)
    assert any(
        r.normalized_identifier == norm_identifier("85.01-101") for r in refs
    )


# ---------------------------------------------------------------------------
# Requirement 3: date/time stamps are not identifiers
# ---------------------------------------------------------------------------


def test_print_stamp_fused_date_and_time_is_not_extracted():
    spans = _tb() + _body("see 11.06.2025 17:18")
    _ident, (refs, _m) = _extract(spans)
    assert not any("2025" in r.raw_identifier for r in refs)


def test_fused_date_token_is_not_extracted():
    spans = _tb() + _body("see 11.06.202517")
    _ident, (refs, _m) = _extract(spans)
    assert not any("2025" in r.raw_identifier for r in refs)


def test_iso_date_is_not_extracted():
    spans = _tb() + _body("see 2025-06-11 17:18")
    _ident, (refs, _m) = _extract(spans)
    assert not any("2025" in r.raw_identifier for r in refs)


def test_real_identifier_with_digits_and_dots_is_kept():
    # ``85.01-101`` is a numeric composite identifier, not a date.
    spans = _tb() + _body("see drawing 85.01-101")
    _ident, (refs, _m) = _extract(spans)
    assert any(
        r.normalized_identifier == norm_identifier("85.01-101") for r in refs
    )


# ---------------------------------------------------------------------------
# Requirement 6: R-D1 cannot be clean when there is no collection identity
# ---------------------------------------------------------------------------


def test_rd1_is_insufficient_when_no_sheet_number_was_extracted(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _mapping = seed_run(
            db,
            [
                {
                    "rel_path": "plain.pdf",
                    "spans": _body(f"sjá teikningu {A41}"),
                }
            ],
            run_id="run-ev11a-empty",
            source_root="C:/ev11a",
        )
        IndexingController(db, cfg).index_run(run_id)
        DetectionController(db, cfg).detect(run_id, rule_ids=["R-D1"])
        assert _findings(db, run_id, "R-D1") == []
        evals = _evaluations(db, run_id, "R-D1")
        assert evals.get("insufficient_evidence", (0, 0))[0] >= 1
        assert "evaluated_clean" not in evals
