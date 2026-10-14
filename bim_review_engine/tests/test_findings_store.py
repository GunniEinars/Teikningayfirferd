"""Tests for the Phase 3 findings persistence layer (schema v3)."""

from __future__ import annotations

import sqlite3

from bim_engine.constants import SCHEMA_VERSION
from bim_engine.findings import FindingCandidate
from bim_engine.findings_store import FindingsStore
from bim_engine.storage import Database, _SCHEMA_V1_SQL, _SCHEMA_V2_SQL

V3_TABLES = [
    "rule_definitions", "detection_runs", "detection_states", "rule_evaluations",
    "findings", "finding_groups", "finding_drawings", "finding_evidence",
]


def _cand(fingerprint_seed=("k",)):
    return FindingCandidate(
        rule_id="R-T",
        rule_version="3.0.0",
        category="conflicting_marker_target",
        confidence="possible_inconsistency",
        severity="inquiry",
        title_is="T",
        summary_is="S",
        detail_is="D",
        fingerprint_seed=fingerprint_seed,
        group_key="g1",
        drawings=[],
        evidence=[],
    )


def _make_v2_db(path):
    conn = sqlite3.connect(str(path))
    conn.executescript(_SCHEMA_V1_SQL)
    conn.executescript(_SCHEMA_V2_SQL)
    conn.execute("INSERT INTO runs(run_id, created_at, source_root, status, engine_version, "
                 "schema_version, min_native_text_chars) VALUES('r1','2026','C:/x','completed','0.2',2,20)")
    conn.execute("INSERT INTO meta(key, value) VALUES('schema_version', '2')")
    conn.execute(
        "INSERT INTO \"references\" (run_id, page_uid, reference_key, reference_type, "
        "raw_identifier, normalized_identifier, method, confidence, rule_version, created_at) "
        "VALUES('r1','p1','rk','callout_target','X','X','m',1.0,'2.0.1','2026')"
    )
    conn.commit()
    conn.close()


def test_v2_to_v3_migration_is_additive(make_config):
    cfg = make_config()
    _make_v2_db(cfg.db_path)
    db = Database(cfg.db_path)
    db.init_schema()
    try:
        assert db.get_meta("schema_version") == str(SCHEMA_VERSION)
        assert db.integrity_check() == "ok"
        tables = {r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert set(V3_TABLES).issubset(tables)
        # Phase 2 rows survive verbatim
        n = db.conn.execute('SELECT COUNT(*) FROM "references"').fetchone()[0]
        assert n == 1
    finally:
        db.close()


def test_fresh_database_has_v3_tables(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        tables = {r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert set(V3_TABLES).issubset(tables)


def test_upsert_is_idempotent_and_stable(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        db.create_run("r1", "C:/x", "t", 20)
        store = FindingsStore(db)
        store.create_detection("d1", "r1", "3.0.0", "t", 3, "mf", "dg")
        id1, created1 = store.upsert_finding("r1", "d1", "3.0.0", _cand())
        id2, created2 = store.upsert_finding("r1", "d1", "3.0.0", _cand())
        assert created1 is True and created2 is False
        assert id1 == id2
        assert len(store.list_findings("r1")) == 1


def test_review_status_preserved_across_reruns(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        db.create_run("r1", "C:/x", "t", 20)
        store = FindingsStore(db)
        store.create_detection("d1", "r1", "3.0.0", "t", 3, "mf", "dg")
        fid, _ = store.upsert_finding("r1", "d1", "3.0.0", _cand())
        store.set_review_status(fid, "accepted", note="confirmed by engineer", reviewed_by="AB")
        # A new detection pass re-detects the same issue
        store.create_detection("d2", "r1", "3.0.0", "t", 3, "mf", "dg")
        fid2, created = store.upsert_finding("r1", "d2", "3.0.0", _cand())
        assert fid2 == fid and created is False
        row = store.get_finding(fid)
        assert row["review_status"] == "accepted"
        assert row["review_note"] == "confirmed by engineer"
        assert row["last_seen_detection_id"] == "d2"
        assert row["first_seen_detection_id"] == "d1"


def test_findings_are_run_scoped(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        db.create_run("r1", "C:/x", "t", 20)
        db.create_run("r2", "C:/y", "t", 20)
        store = FindingsStore(db)
        store.create_detection("d1", "r1", "3.0.0", "t", 3, "mf", "dg")
        store.create_detection("d2", "r2", "3.0.0", "t", 3, "mf", "dg")
        f1, _ = store.upsert_finding("r1", "d1", "3.0.0", _cand())
        f2, _ = store.upsert_finding("r2", "d2", "3.0.0", _cand())
        assert f1 != f2
        assert len(store.list_findings("r1")) == 1
        assert len(store.list_findings("r2")) == 1


def test_evidence_and_drawings_persisted(make_config):
    from bim_engine.findings import DrawingRef, EvidenceRef

    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        db.create_run("r1", "C:/x", "t", 20)
        store = FindingsStore(db)
        store.create_detection("d1", "r1", "3.0.0", "t", 3, "mf", "dg")
        cand = _cand()
        cand.drawings = [DrawingRef("source", "p1", "X", "x.pdf", 0)]
        cand.evidence = [EvidenceRef("source", "target", "X", page_uid="p1", rel_path="x.pdf",
                                     x0=1.0, y0=2.0, x1=3.0, y1=4.0, block_no=0, line_no=0, span_no=0)]
        fid, _ = store.upsert_finding("r1", "d1", "3.0.0", cand)
        ev = store.get_evidence(fid)
        assert len(ev) == 1 and ev[0]["anchor_text"] == "X"
        assert (ev[0]["x0"], ev[0]["y1"]) == (1.0, 4.0)
        dr = store.get_finding_drawings(fid)
        assert dr[0]["drawing_identifier"] == "X"


def test_rule_version_change_supersedes_states(make_config):
    from bim_engine.rules import RULES_BY_ID

    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        db.create_run("r1", "C:/x", "t", 20)
        store = FindingsStore(db)
        store.create_detection("d1", "r1", "3.0.0", "t", 3, "mf", "dg")
        rule = RULES_BY_ID["R-A1"]
        store.ensure_states("d1", [rule])
        # Inject a stale state for the same rule at an older version
        with db.transaction() as cur:
            cur.execute(
                "INSERT INTO detection_states (detection_id, rule_id, rule_version, status) "
                "VALUES ('d1', 'R-A1', '0.0.1', 'completed')"
            )
        store.ensure_states("d1", [rule])
        versions = {
            r["rule_version"]
            for r in db.conn.execute(
                "SELECT rule_version FROM detection_states WHERE detection_id='d1' AND rule_id='R-A1'"
            )
        }
        assert versions == {rule.rule_version}
