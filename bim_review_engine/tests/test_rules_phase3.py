"""Tests for the deterministic Phase 3 detection rules.

Every rule is exercised with a positive case, a negative (clean) case and, where
relevant, an applicability/exclusion case. All tests use the production seeding
and detection paths (no copied logic).
"""

from __future__ import annotations

from bim_engine.constants import (
    CONF_POSSIBLE,
    CONF_STRONG,
    CONF_VERIFIED,
    EVAL_DEFERRED_VISUAL,
    SEV_INQUIRY,
    SEV_WARNING,
)
from bim_engine.detection import DetectionController
from bim_engine.findings import RuleEvaluation
from bim_engine.findings_store import FindingsStore
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database
from tests._seed import callout_spans, seed_run, span, title_block_spans

A41 = "77031-TC-902-20000-1-00-A41"
A42 = "77031-TC-902-20000-1-00-A42"
B53 = "77031-TC-902-20000-1-00-B53"
ZZ1 = "77031-TC-902-20000-3-ZZ-001"
ZZ2 = "77031-TC-902-20000-3-ZZ-002"
D1 = "77031-TC-902-20100-3-00-001"
D2 = "77031-TC-902-20100-3-00-002"


def _page(rel_path, number, extra=None, category="Grunnmynd"):
    spans = title_block_spans(number, category=category)
    if extra:
        spans = spans + extra
    return {"rel_path": rel_path, "spans": spans}


def _prepare(cfg, db, pages, run_id="run-rules"):
    run_id, mapping = seed_run(db, pages, run_id=run_id, source_root="C:/rules")
    IndexingController(db, cfg).index_run(run_id)
    return run_id, mapping


def _detect(cfg, db, run_id, rules):
    return DetectionController(db, cfg).detect(run_id, rule_ids=rules)


def _findings(db, run_id, rule_id):
    return [f for f in FindingsStore(db).list_findings(run_id) if f["rule_id"] == rule_id]


# ---------------------------------------------------------------------------
# R-A1 conflicting drawing identity
# ---------------------------------------------------------------------------


def test_ra1_identity_disagreement_is_verified_candidate(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        # file name says A99, title block says A41
        run_id, _ = _prepare(cfg, db, [_page("77031-TC-902-20000-1-00-A99.pdf", A41)])
        _detect(cfg, db, run_id, ["R-A1"])
        fs = _findings(db, run_id, "R-A1")
        assert len(fs) == 1
        assert fs[0]["confidence"] == CONF_VERIFIED
        assert fs[0]["severity"] == SEV_WARNING
        assert "A99" in fs[0]["summary_is"] and "A41" in fs[0]["summary_is"]


def test_ra1_agree_is_clean(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = _prepare(cfg, db, [_page("77031-TC-902-20000-1-00-A41.pdf", A41)])
        out = _detect(cfg, db, run_id, ["R-A1"])
        assert _findings(db, run_id, "R-A1") == []
        evals = FindingsStore(db).evaluation_counts(out.detection_id, "R-A1")
        assert evals.get("evaluated_clean", 0) == 1


def test_ra1_not_applicable_when_only_one_source(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        # rel_path carries no drawing identifier -> titleblock only
        run_id, _ = _prepare(cfg, db, [_page("plain.pdf", A41)])
        out = _detect(cfg, db, run_id, ["R-A1"])
        assert _findings(db, run_id, "R-A1") == []
        evals = FindingsStore(db).evaluation_counts(out.detection_id, "R-A1")
        assert evals.get("not_applicable", 0) == 1


# ---------------------------------------------------------------------------
# R-B1 conflicting marker-to-target
# ---------------------------------------------------------------------------


def test_rb1_same_marker_two_targets_unknown_kind_is_possible(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = _prepare(cfg, db, [
            _page("src.pdf", A41,
                  callout_spans(ZZ1, "1") + callout_spans(ZZ2, "1", marker_x=300, marker_y=800, block_no=3)),
            _page("z1.pdf", ZZ1),
            _page("z2.pdf", ZZ2),
        ])
        _detect(cfg, db, run_id, ["R-B1"])
        fs = _findings(db, run_id, "R-B1")
        assert len(fs) == 1
        # unknown marker kind -> conservative confidence, never "strong"/"verified"
        assert fs[0]["confidence"] == CONF_POSSIBLE
        assert fs[0]["severity"] == SEV_INQUIRY
        assert fs[0]["uncertainty_is"]


def test_rb1_same_marker_known_kind_is_strong(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        glyphs = [
            span("SNIÐ", 1010, 540, 1040, 555, 13.2, block_no=4, line_no=0),
            span("SNIÐ", 330, 800, 360, 815, 13.2, block_no=4, line_no=1),
        ]
        run_id, _ = _prepare(cfg, db, [
            _page("src.pdf", A41,
                  callout_spans(ZZ1, "1") + callout_spans(ZZ2, "1", marker_x=300, marker_y=800, block_no=3) + glyphs),
            _page("z1.pdf", ZZ1),
            _page("z2.pdf", ZZ2),
        ])
        _detect(cfg, db, run_id, ["R-B1"])
        fs = _findings(db, run_id, "R-B1")
        assert len(fs) == 1
        assert fs[0]["confidence"] == CONF_STRONG
        assert fs[0]["severity"] == SEV_WARNING


def test_rb1_duplicate_marker_same_target_is_clean(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        # legitimate repetition: same number, same target
        run_id, _ = _prepare(cfg, db, [
            _page("src.pdf", A41,
                  callout_spans(ZZ1, "1") + callout_spans(ZZ1, "1", marker_x=300, marker_y=800, block_no=3)),
            _page("z1.pdf", ZZ1),
        ])
        _detect(cfg, db, run_id, ["R-B1"])
        assert _findings(db, run_id, "R-B1") == []


def test_rb1_mixed_series_unknown_kind_not_applicable(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = _prepare(cfg, db, [
            _page("src.pdf", A41,
                  callout_spans(ZZ1, "1") + callout_spans(D1, "1", marker_x=300, marker_y=800, block_no=3)),
            _page("z1.pdf", ZZ1),
            _page("d1.pdf", D1),
        ])
        out = _detect(cfg, db, run_id, ["R-B1"])
        assert _findings(db, run_id, "R-B1") == []
        evals = FindingsStore(db).evaluation_counts(out.detection_id, "R-B1")
        assert evals.get("not_applicable", 0) == 1


# ---------------------------------------------------------------------------
# R-D1 unresolved references
# ---------------------------------------------------------------------------


def test_rd1_missing_same_project_is_inquiry(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = _prepare(cfg, db, [
            _page("src.pdf", A41, callout_spans("77031-TC-902-20200-3-10-001", "1")),
        ])
        _detect(cfg, db, run_id, ["R-D1"])
        fs = _findings(db, run_id, "R-D1")
        assert len(fs) == 1
        assert fs[0]["confidence"] == CONF_POSSIBLE
        assert fs[0]["severity"] == SEV_INQUIRY


def test_rd1_external_project_is_not_a_finding(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = _prepare(cfg, db, [
            _page("src.pdf", A41, callout_spans("55555-TC-902-20200-3-10-001", "1")),
        ])
        out = _detect(cfg, db, run_id, ["R-D1"])
        assert _findings(db, run_id, "R-D1") == []
        evals = FindingsStore(db).evaluation_counts(out.detection_id, "R-D1")
        assert evals.get("evaluated_clean", 0) == 1


def test_rd1_truncated_identifier_is_flagged(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = _prepare(cfg, db, [
            _page("src.pdf", A41, callout_spans("77031-TC-902-20100-3-001", "1")),
        ])
        _detect(cfg, db, run_id, ["R-D1"])
        fs = _findings(db, run_id, "R-D1")
        assert len(fs) == 1
        assert "style" in fs[0]["title_is"].lower() or "ógilt" in fs[0]["title_is"].lower()


# ---------------------------------------------------------------------------
# R-E1 / R-E2 duplicate identifiers
# ---------------------------------------------------------------------------


def test_re1_two_sheets_same_number_is_verified(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = _prepare(cfg, db, [
            _page("a.pdf", D1),
            _page("b.pdf", D1),
        ])
        _detect(cfg, db, run_id, ["R-E1"])
        fs = _findings(db, run_id, "R-E1")
        assert len(fs) == 1
        assert fs[0]["confidence"] == CONF_VERIFIED
        assert fs[0]["severity"] == SEV_WARNING


def test_re2_ambiguous_exact_candidates(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = _prepare(cfg, db, [
            _page("src.pdf", A41, callout_spans(D1, "1")),
            _page("d1a.pdf", D1),
            _page("d1b.pdf", D1),
        ])
        _detect(cfg, db, run_id, ["R-E2"])
        fs = _findings(db, run_id, "R-E2")
        assert len(fs) == 1
        assert fs[0]["confidence"] == CONF_STRONG


# ---------------------------------------------------------------------------
# R-F1 reciprocity (narrow)
# ---------------------------------------------------------------------------


def test_rf1_known_section_marker_conflict(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        glyph_a = [span("SNIÐ", 1010, 540, 1040, 555, 13.2, block_no=4, line_no=0)]
        glyph_e = [span("SNIÐ", 1010, 900, 1040, 915, 13.2, block_no=4, line_no=0)]
        run_id, _ = _prepare(cfg, db, [
            _page("plan_a.pdf", A41, callout_spans(ZZ1, "5") + glyph_a, category="Grunnmynd"),
            _page("elev_e.pdf", ZZ1, callout_spans(B53, "5", marker_x=980, marker_y=880) + glyph_e,
                  category="Ásýnd veggja"),
            _page("plan_x.pdf", B53, category="Grunnmynd"),
        ])
        _detect(cfg, db, run_id, ["R-F1"])
        fs = _findings(db, run_id, "R-F1")
        assert len(fs) == 1
        assert fs[0]["confidence"] == CONF_POSSIBLE


def test_rf1_no_finding_when_reciprocal(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        glyph_a = [span("SNIÐ", 990, 540, 1020, 555, 13.2, block_no=4, line_no=0)]
        glyph_e = [span("SNIÐ", 990, 900, 1020, 915, 13.2, block_no=4, line_no=0)]
        run_id, _ = _prepare(cfg, db, [
            _page("plan_a.pdf", A41, callout_spans(ZZ1, "5") + glyph_a, category="Grunnmynd"),
            # elevation points back to the SAME plan A41 -> reciprocal, clean
            _page("elev_e.pdf", ZZ1, callout_spans(A41, "5", marker_x=980, marker_y=880) + glyph_e,
                  category="Ásýnd veggja"),
        ])
        _detect(cfg, db, run_id, ["R-F1"])
        assert _findings(db, run_id, "R-F1") == []


def test_rf1_unknown_kind_not_applicable(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = _prepare(cfg, db, [
            _page("plan_a.pdf", A41, callout_spans(ZZ1, "5"), category="Grunnmynd"),
            _page("elev_e.pdf", ZZ1, callout_spans(B53, "5", marker_x=980, marker_y=880),
                  category="Ásýnd veggja"),
            _page("plan_x.pdf", B53, category="Grunnmynd"),
        ])
        _detect(cfg, db, run_id, ["R-F1"])
        assert _findings(db, run_id, "R-F1") == []


# ---------------------------------------------------------------------------
# R-H1 drawing-set convention
# ---------------------------------------------------------------------------


def test_rh1_minority_project_prefix_flagged(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = _prepare(cfg, db, [
            _page("a.pdf", A41),
            _page("b.pdf", A42),
            _page("c.pdf", B53),
            _page("x.pdf", "99999-TC-902-20000-1-00-A41"),
        ])
        _detect(cfg, db, run_id, ["R-H1"])
        fs = _findings(db, run_id, "R-H1")
        assert len(fs) == 1
        assert "99999" in fs[0]["summary_is"]


def test_rh1_uniform_collection_is_clean(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = _prepare(cfg, db, [_page("a.pdf", A41), _page("b.pdf", A42)])
        out = _detect(cfg, db, run_id, ["R-H1"])
        assert _findings(db, run_id, "R-H1") == []
        evals = FindingsStore(db).evaluation_counts(out.detection_id, "R-H1")
        assert evals.get("evaluated_clean", 0) == 2


def test_rh1_multiple_series_with_same_structure_is_clean(make_config):
    """A real set may contain R1/P1/P2 series; only structure is a convention."""
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = _prepare(cfg, db, [
            _page("a.pdf", "P1-11"),
            _page("b.pdf", "R1-06"),
            _page("c.pdf", "R7-02"),
            _page("d.pdf", "P2-04"),
        ])
        _detect(cfg, db, run_id, ["R-H1"])
        assert _findings(db, run_id, "R-H1") == []


def test_re1_set_wide_number_with_distinct_sheet_codes_is_clean(make_config):
    """101481 + 02_2_23_01 / 01_2_33_01 is a set identity, not a duplicate."""
    import json

    from bim_engine.index_store import IndexStore

    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, mapping = _prepare(cfg, db, [
            _page("a.pdf", D1),
            _page("b.pdf", D1),
        ])
        store = IndexStore(db)
        for rel_path, code in (("a.pdf", "02_2_23_01"), ("b.pdf", "01_2_33_01")):
            page = mapping[rel_path]
            row = db.conn.execute(
                "SELECT evidence_json FROM drawing_identities "
                "WHERE run_id = ? AND page_uid = ?",
                (run_id, page),
            ).fetchone()
            evidence = json.loads(row["evidence_json"] or "{}")
            evidence["sheet_codes"] = [
                {
                    "value": code,
                    "normalized": code,
                    "source": "drawing_number_field",
                    "authority": "secondary_unlabelled_not_identity",
                }
            ]
            db.conn.execute(
                "UPDATE drawing_identities SET evidence_json = ? "
                "WHERE run_id = ? AND page_uid = ?",
                (json.dumps(evidence), run_id, page),
            )
        db.conn.commit()
        assert store.annotate_set_identity_scope(run_id) == 2
        _detect(cfg, db, run_id, ["R-E1"])
        assert _findings(db, run_id, "R-E1") == []


# ---------------------------------------------------------------------------
# Deferred rules
# ---------------------------------------------------------------------------


def test_rc1_and_rg1_are_deferred_without_findings(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = _prepare(cfg, db, [
            _page("src.pdf", A41, callout_spans(ZZ1, "1")),
            _page("z1.pdf", ZZ1),
        ])
        out = _detect(cfg, db, run_id, ["R-C1", "R-G1"])
        assert _findings(db, run_id, "R-C1") == []
        assert _findings(db, run_id, "R-G1") == []
        ev = FindingsStore(db).evaluation_counts(out.detection_id)
        assert ev["R-C1"].get(EVAL_DEFERRED_VISUAL, 0) >= 1
        assert ev["R-G1"].get(EVAL_DEFERRED_VISUAL, 0) >= 1


def test_rc1_deferral_reason_names_the_real_missing_contract(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = _prepare(cfg, db, [
            _page("src.pdf", A41, callout_spans(ZZ1, "1")),
            _page("z1.pdf", ZZ1),
        ])
        out = _detect(cfg, db, run_id, ["R-C1"])
        rows = db.conn.execute(
            "SELECT outcome, reason FROM rule_evaluations "
            "WHERE detection_id = ? AND rule_id = 'R-C1'",
            (out.detection_id,),
        ).fetchall()
        assert rows
        assert {r["outcome"] for r in rows} == {EVAL_DEFERRED_VISUAL}
        reason = " ".join((r["reason"] or "") for r in rows)
        # The deferral now states what is actually missing: an independently
        # grounded correspondence that permits comparing different labels.
        assert "Prentuð auðkenni" in reason
        assert "þegar þau sömu" in reason
        assert "sjálfstæð samsvörun" in reason
        assert "andstæðuskilgreining" in reason
        # It must not repeat the obsolete claim that views/sections are unrecorded.
        assert "skráir" not in reason
        assert "Phase 2" not in reason
        assert "Vísast til sjónrænnar" not in reason
        assert _findings(db, run_id, "R-C1") == []


def test_rc1_wording_change_does_not_rewrite_historical_evaluations(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _ = _prepare(cfg, db, [
            _page("src.pdf", A41, callout_spans(ZZ1, "1")),
            _page("z1.pdf", ZZ1),
        ])
        store = FindingsStore(db)
        store.create_detection("hist-rc1", run_id, "3.0.0", "test", 3, None, None)
        store.record_evaluations(
            "hist-rc1", run_id, "R-C1", "3.0.0",
            [RuleEvaluation(
                "run", run_id, EVAL_DEFERRED_VISUAL,
                records_examined=1, records_applicable=0,
                reason="historical reason (preserved)",
            )],
        )
        _detect(cfg, db, run_id, ["R-C1"])
        row = db.conn.execute(
            "SELECT reason FROM rule_evaluations "
            "WHERE detection_id = 'hist-rc1' AND rule_id = 'R-C1'",
        ).fetchone()
        assert row is not None
        assert row["reason"] == "historical reason (preserved)"
