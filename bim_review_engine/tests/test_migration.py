"""Tests for schema v1 -> v2 migration from an existing database."""

from __future__ import annotations

import sqlite3

from bim_engine.constants import SCHEMA_VERSION
from bim_engine.storage import (
    Database,
    _SCHEMA_V1_SQL,
    _SCHEMA_V2_SQL,
    _SCHEMA_V3_SQL,
    _SCHEMA_V4_SQL,
    _SCHEMA_V5_SQL,
    _SCHEMA_V6_SQL,
    _SCHEMA_V7_SQL,
    _SCHEMA_V8_SQL,
    _SCHEMA_V9_SQL,
    _SCHEMA_V10_SQL,
    _SCHEMA_V11_SQL,
    _SCHEMA_V12_SQL,
    _SCHEMA_V13_SQL,
    _SCHEMA_V14_SQL,
)

V2_TABLES = [
    "index_states", "index_run_meta", "drawing_identities", "titleblock_fields",
    "text_groups", "evidence_anchors", "markers", "references",
    "reference_candidates", "relationship_nodes", "relationship_edges",
]

V4_TABLES = [
    "visual_runs", "visual_model_configs", "visual_tasks", "visual_renders",
    "visual_observations", "visual_symbols", "visual_evidence_anchors",
    "visual_model_responses", "visual_comparisons", "visual_assessments",
    "visual_findings", "visual_usage", "visual_task_errors", "visual_coverage",
    "visual_links",
]

V5_TABLES = ["visual_regions"]

V14_TABLES = [
    "ocr_runs", "ocr_regions", "ocr_lines", "ocr_hypotheses",
    "ocr_cache", "analysis_completeness",
]


def _make_v1_db(path):
    conn = sqlite3.connect(str(path))
    conn.executescript(_SCHEMA_V1_SQL)
    conn.execute("INSERT INTO meta(key, value) VALUES('schema_version', '1')")
    conn.execute("PRAGMA user_version = 1")
    conn.execute(
        "INSERT INTO source_files(sha256, size_bytes, first_seen_at, validation_status) "
        "VALUES('a'||substr(hex(randomblob(31)),1,63), 10, '2026-01-01', 'valid')"
    )
    sha = conn.execute("SELECT sha256 FROM source_files").fetchone()[0]
    conn.execute(
        "INSERT INTO pages(page_uid, sha256, page_index, extraction_status) VALUES('p'||substr(hex(randomblob(31)),1,63), ?, 0, 'extracted')",
        (sha,),
    )
    puid = conn.execute("SELECT page_uid FROM pages").fetchone()[0]
    conn.execute(
        "INSERT INTO text_spans(page_uid, block_no, line_no, span_no, text, x0, y0, x1, y1) "
        "VALUES(?, 0, 0, 0, 'GRUNNMYND', 1.0, 2.0, 100.0, 20.0)",
        (puid,),
    )
    conn.commit()
    conn.close()
    return puid


def test_migration_from_v1_preserves_spans_and_adds_v2(make_config):
    cfg = make_config()
    puid = _make_v1_db(cfg.db_path)

    db = Database(cfg.db_path)
    db.init_schema()  # triggers v1 -> v2 migration
    try:
        assert db.get_meta("schema_version") == str(SCHEMA_VERSION)
        assert db.integrity_check() == "ok"
        tables = {r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert set(V2_TABLES).issubset(tables)
        # Phase 1 extraction data survives verbatim
        spans = db.get_spans(puid)
        assert len(spans) == 1
        assert spans[0]["text"] == "GRUNNMYND"
        assert (spans[0]["x0"], spans[0]["y0"]) == (1.0, 2.0)
        # v2 tables start empty
        assert db.conn.execute("SELECT COUNT(*) FROM drawing_identities").fetchone()[0] == 0
    finally:
        db.close()


def test_fresh_database_has_v2_tables(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        tables = {r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert set(V2_TABLES).issubset(tables)
        assert db.get_meta("schema_version") == str(SCHEMA_VERSION)


def test_newer_schema_version_refused(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
    # bump on-disk version past what this engine supports
    conn = sqlite3.connect(str(cfg.db_path))
    conn.execute("UPDATE meta SET value = ? WHERE key='schema_version'", (str(SCHEMA_VERSION + 5),))
    conn.commit()
    conn.close()
    db = Database(cfg.db_path)
    raised = False
    try:
        db.init_schema()
    except RuntimeError:
        raised = True
    finally:
        db.close()
    assert raised


def test_v2_sql_is_idempotent(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        with db.transaction():
            db.conn.executescript(_SCHEMA_V2_SQL)  # applying twice must not error
        assert db.integrity_check() == "ok"


def _make_v3_db(path):
    """A database at schema v3 with one finding, to prove v4 is additive."""
    conn = sqlite3.connect(str(path))
    conn.executescript(_SCHEMA_V1_SQL)
    conn.executescript(_SCHEMA_V2_SQL)
    conn.executescript(_SCHEMA_V3_SQL)
    conn.execute("INSERT INTO meta(key, value) VALUES('schema_version', '3')")
    conn.execute("PRAGMA user_version = 3")
    conn.execute(
        "INSERT INTO runs(run_id, created_at, source_root, status, engine_version, schema_version, "
        "min_native_text_chars) VALUES('run-v3', '2026-01-01', 'C:/x', 'completed', 'test', 3, 20)"
    )
    conn.execute(
        "INSERT INTO findings (run_id, detection_id, first_seen_detection_id, last_seen_detection_id, "
        "finding_fingerprint, rule_id, rule_version, rule_set_version, category, confidence, severity, "
        "title_is, summary_is, detail_is, created_at, updated_at, review_status) "
        "VALUES('run-v3','det-1','det-1','det-1','fp-1','R-D1','3.0.0','3.0.0','x','y','z',"
        "'t','s','d','now','now','accepted')"
    )
    conn.commit()
    conn.close()


def test_migration_from_v3_adds_v4_and_preserves_findings(make_config):
    cfg = make_config()
    _make_v3_db(cfg.db_path)
    db = Database(cfg.db_path)
    db.init_schema()
    try:
        assert db.get_meta("schema_version") == str(SCHEMA_VERSION)
        assert db.integrity_check() == "ok"
        tables = {r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert set(V4_TABLES).issubset(tables)
        # The Phase 3 finding and its human review status survive untouched.
        row = db.conn.execute("SELECT rule_id, review_status FROM findings").fetchone()
        assert row["rule_id"] == "R-D1"
        assert row["review_status"] == "accepted"
        # v4 tables start empty
        assert db.conn.execute("SELECT COUNT(*) c FROM visual_runs").fetchone()["c"] == 0
    finally:
        db.close()


def test_fresh_database_has_v4_tables(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        tables = {r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert set(V4_TABLES).issubset(tables)
        assert db.get_meta("schema_version") == str(SCHEMA_VERSION)


def test_v4_sql_is_idempotent(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        with db.transaction():
            db.conn.executescript(_SCHEMA_V4_SQL)  # applying twice must not error
        assert db.integrity_check() == "ok"


def _make_v4_db(path):
    """A schema-v4 database WITHOUT the v5 table, to prove v5 is additive."""
    conn = sqlite3.connect(str(path))
    conn.executescript(_SCHEMA_V1_SQL)
    conn.executescript(_SCHEMA_V2_SQL)
    conn.executescript(_SCHEMA_V3_SQL)
    conn.executescript(_SCHEMA_V4_SQL)
    conn.execute("INSERT INTO meta(key, value) VALUES('schema_version', '4')")
    conn.execute("PRAGMA user_version = 4")
    conn.execute(
        "INSERT INTO runs(run_id, created_at, source_root, status, engine_version, schema_version, "
        "min_native_text_chars) VALUES('run-v4', '2026-01-01', 'C:/x', 'completed', 'test', 4, 20)"
    )
    conn.execute(
        "INSERT INTO findings (run_id, detection_id, first_seen_detection_id, last_seen_detection_id, "
        "finding_fingerprint, rule_id, rule_version, rule_set_version, category, confidence, severity, "
        "title_is, summary_is, detail_is, created_at, updated_at, review_status) "
        "VALUES('run-v4','det-1','det-1','det-1','fp-1','R-D1','3.0.0','3.0.0','x','y','z',"
        "'t','s','d','now','now','accepted')"
    )
    conn.commit()
    conn.close()


def test_migration_from_v4_adds_v5_and_preserves_data(make_config):
    cfg = make_config()
    _make_v4_db(cfg.db_path)
    # Pre-condition: the v5 table does not exist yet.
    pre = sqlite3.connect(str(cfg.db_path))
    pre_tables = {r[0] for r in pre.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert not set(V5_TABLES).issubset(pre_tables)
    pre.close()

    db = Database(cfg.db_path)
    db.init_schema()  # triggers v4 -> v5 migration
    try:
        assert db.get_meta("schema_version") == str(SCHEMA_VERSION)
        assert db.integrity_check() == "ok"
        tables = {r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert set(V4_TABLES).issubset(tables)
        assert set(V5_TABLES).issubset(tables)
        row = db.conn.execute("SELECT rule_id, review_status FROM findings").fetchone()
        assert row["rule_id"] == "R-D1" and row["review_status"] == "accepted"
        assert db.conn.execute("SELECT COUNT(*) c FROM visual_regions").fetchone()["c"] == 0
    finally:
        db.close()


def test_v5_sql_is_idempotent(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        with db.transaction():
            db.conn.executescript(_SCHEMA_V5_SQL)  # applying twice must not error
        assert db.integrity_check() == "ok"


def test_opening_existing_db_does_not_run_ddl(make_config):
    """A read-only open of a current-version DB must not execute schema DDL."""
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
    conn = sqlite3.connect(str(cfg.db_path))
    before = conn.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()[0]
    conn.close()
    with Database(cfg.db_path) as db:
        db.init_schema()  # same version: no DDL should run
        after = db.conn.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()[0]
        assert after == before


V6_COMPARISON_COLUMNS = {
    "comparison_type", "deterministic_outcome", "disagreement_status",
    "deterministic_json", "rule_version",
}
V6_SYMBOL_COLUMNS = {"validation_status", "validation_note", "requires_further_inspection"}


def _make_v5_db(path):
    """A schema-v5 database WITHOUT the v6 comparison/symbol columns."""
    conn = sqlite3.connect(str(path))
    conn.executescript(_SCHEMA_V1_SQL)
    conn.executescript(_SCHEMA_V2_SQL)
    conn.executescript(_SCHEMA_V3_SQL)
    conn.executescript(_SCHEMA_V4_SQL)
    conn.executescript(_SCHEMA_V5_SQL)
    conn.execute("INSERT INTO meta(key, value) VALUES('schema_version', '5')")
    conn.execute("PRAGMA user_version = 5")
    conn.execute(
        "INSERT INTO runs(run_id, created_at, source_root, status, engine_version, "
        "schema_version, min_native_text_chars) VALUES('run-v5','2026-01-01','C:/x',"
        "'completed','test',5,20)"
    )
    conn.execute(
        "INSERT INTO visual_runs(visual_run_id, run_id, phase, status, prompt_version, "
        "response_schema_version, visual_rule_version, engine_version, schema_version, "
        "authorized, is_live, started_at) VALUES('vis-v5','run-v5','cross_comparison',"
        "'completed','4.0.0','4.0.0','4.0.0','test',5,1,0,'now')"
    )
    conn.execute(
        "INSERT INTO visual_comparisons(visual_run_id, run_id, outcome, created_at) "
        "VALUES('vis-v5','run-v5','consistent','now')"
    )
    conn.execute(
        "INSERT INTO visual_symbols(visual_run_id, page_uid, symbol_kind, label, created_at) "
        "VALUES('vis-v5','p','section','1','now')"
    )
    conn.commit()
    conn.close()


def test_migration_from_v5_adds_v6_columns_and_preserves_data(make_config):
    cfg = make_config()
    _make_v5_db(cfg.db_path)
    pre = sqlite3.connect(str(cfg.db_path))
    pre_cmp = {r[1] for r in pre.execute("PRAGMA table_info(visual_comparisons)")}
    assert not V6_COMPARISON_COLUMNS.issubset(pre_cmp)
    pre.close()

    db = Database(cfg.db_path)
    db.init_schema()  # triggers v5 -> v6 migration
    try:
        assert db.get_meta("schema_version") == str(SCHEMA_VERSION)
        assert db.integrity_check() == "ok"
        cmp_cols = {r[1] for r in db.conn.execute("PRAGMA table_info(visual_comparisons)")}
        sym_cols = {r[1] for r in db.conn.execute("PRAGMA table_info(visual_symbols)")}
        assert V6_COMPARISON_COLUMNS.issubset(cmp_cols)
        assert V6_SYMBOL_COLUMNS.issubset(sym_cols)
        # The pre-existing comparison and symbol rows survive untouched.
        row = db.conn.execute(
            "SELECT outcome, deterministic_outcome FROM visual_comparisons"
        ).fetchone()
        assert row["outcome"] == "consistent" and row["deterministic_outcome"] is None
        assert db.conn.execute("SELECT COUNT(*) c FROM visual_symbols").fetchone()["c"] == 1
    finally:
        db.close()


def test_fresh_database_has_v6_columns(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        cmp_cols = {r[1] for r in db.conn.execute("PRAGMA table_info(visual_comparisons)")}
        sym_cols = {r[1] for r in db.conn.execute("PRAGMA table_info(visual_symbols)")}
        assert V6_COMPARISON_COLUMNS.issubset(cmp_cols)
        assert V6_SYMBOL_COLUMNS.issubset(sym_cols)


# -- v6 -> v7 (Phase 4D.1 crop-aware comparison) ----------------------------

V7_OBSERVATION_COLUMNS = {
    "comparison_type", "element_identifier", "property_name", "unit", "datum",
    "normalized_value_json", "comparison_group", "comparison_role",
}
V7_COMPARISON_COLUMNS = {
    "comparison_state", "completeness_json", "source_observation_id",
    "target_observation_id", "followup_required", "source_region_json",
    "target_region_json",
}


def _make_v6_db(path):
    """A schema-v6 database WITHOUT the v7 structured/completeness columns."""
    conn = sqlite3.connect(str(path))
    conn.executescript(_SCHEMA_V1_SQL)
    conn.executescript(_SCHEMA_V2_SQL)
    conn.executescript(_SCHEMA_V3_SQL)
    conn.executescript(_SCHEMA_V4_SQL)
    conn.executescript(_SCHEMA_V5_SQL)
    conn.executescript(_SCHEMA_V6_SQL)
    conn.execute("INSERT INTO meta(key, value) VALUES('schema_version', '6')")
    conn.execute("PRAGMA user_version = 6")
    conn.execute(
        "INSERT INTO runs(run_id, created_at, source_root, status, engine_version, "
        "schema_version, min_native_text_chars) VALUES('run-v6','2026-01-01','C:/x',"
        "'completed','test',6,20)"
    )
    conn.execute(
        "INSERT INTO visual_runs(visual_run_id, run_id, phase, status, prompt_version, "
        "response_schema_version, visual_rule_version, engine_version, schema_version, "
        "authorized, is_live, started_at) VALUES('vis-v6','run-v6','cross_comparison',"
        "'completed','4.0.0','4.0.0','4.0.0','test',6,1,0,'now')"
    )
    conn.execute(
        "INSERT INTO visual_observations(visual_run_id, run_id, page_uid, observation_type, "
        "text_seen, prompt_version, response_schema_version, input_fingerprint, "
        "validation_status, observation_fingerprint, created_at) "
        "VALUES('vis-v6','run-v6','p','visible_text','300','4.0.0','4.0.0','f','validated',"
        "'obs-1','now')"
    )
    conn.execute(
        "INSERT INTO visual_comparisons(visual_run_id, run_id, outcome, created_at) "
        "VALUES('vis-v6','run-v6','consistent','now')"
    )
    conn.commit()
    conn.close()


def test_migration_from_v6_adds_v7_columns_and_preserves_data(make_config):
    cfg = make_config()
    _make_v6_db(cfg.db_path)
    pre = sqlite3.connect(str(cfg.db_path))
    pre_obs = {r[1] for r in pre.execute("PRAGMA table_info(visual_observations)")}
    assert not V7_OBSERVATION_COLUMNS.issubset(pre_obs)
    pre.close()

    db = Database(cfg.db_path)
    db.init_schema()  # triggers v6 -> v7 migration
    try:
        assert db.get_meta("schema_version") == str(SCHEMA_VERSION)
        assert db.integrity_check() == "ok"
        obs_cols = {r[1] for r in db.conn.execute("PRAGMA table_info(visual_observations)")}
        cmp_cols = {r[1] for r in db.conn.execute("PRAGMA table_info(visual_comparisons)")}
        assert V7_OBSERVATION_COLUMNS.issubset(obs_cols)
        assert V7_COMPARISON_COLUMNS.issubset(cmp_cols)
        # Pre-existing rows survive untouched.
        obs = db.conn.execute(
            "SELECT text_seen, comparison_type FROM visual_observations"
        ).fetchone()
        assert obs["text_seen"] == "300" and obs["comparison_type"] is None
        cmp = db.conn.execute(
            "SELECT outcome, comparison_state, followup_required FROM visual_comparisons"
        ).fetchone()
        assert cmp["outcome"] == "consistent"
        assert cmp["comparison_state"] is None
        assert cmp["followup_required"] == 0
    finally:
        db.close()


def test_fresh_database_has_v7_columns(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        obs_cols = {r[1] for r in db.conn.execute("PRAGMA table_info(visual_observations)")}
        cmp_cols = {r[1] for r in db.conn.execute("PRAGMA table_info(visual_comparisons)")}
        assert V7_OBSERVATION_COLUMNS.issubset(obs_cols)
        assert V7_COMPARISON_COLUMNS.issubset(cmp_cols)


def test_v7_migration_is_additive_only(make_config):
    # v7 must not drop or rewrite any prior row (ALTER TABLE ADD COLUMN only).
    cfg = make_config()
    _make_v6_db(cfg.db_path)
    db = Database(cfg.db_path)
    db.init_schema()
    try:
        assert db.conn.execute("SELECT COUNT(*) c FROM visual_observations").fetchone()["c"] == 1
        assert db.conn.execute("SELECT COUNT(*) c FROM visual_comparisons").fetchone()["c"] == 1
        assert db.integrity_check() == "ok"
    finally:
        db.close()


def _make_v7_db(path):
    """A genuine schema-v7 database (no v8 review_events table / revision column)."""
    conn = sqlite3.connect(str(path))
    conn.executescript(
        _SCHEMA_V1_SQL + _SCHEMA_V2_SQL + _SCHEMA_V3_SQL + _SCHEMA_V4_SQL
        + _SCHEMA_V5_SQL + _SCHEMA_V6_SQL + _SCHEMA_V7_SQL
    )
    conn.execute("INSERT INTO meta(key, value) VALUES('schema_version', '7')")
    conn.execute("PRAGMA user_version = 7")
    conn.execute(
        "INSERT INTO runs(run_id, created_at, source_root, status, engine_version, "
        "schema_version, min_native_text_chars) VALUES('run-v7','2026-01-01','C:/x',"
        "'completed','test',7,20)"
    )
    conn.commit()
    conn.close()


def test_cli_contract_read_is_readonly_and_upgrade_is_explicit(make_config, capsys):
    """The CLI contract reads must not migrate; only an explicit upgrade does."""
    import hashlib

    from bim_engine.cli import main

    cfg = make_config()
    _make_v7_db(cfg.db_path)
    before = hashlib.sha256(cfg.db_path.read_bytes()).hexdigest()

    assert main(["--data-dir", str(cfg.data_dir), "review-contract",
                 "--run-id", "run-v7"]) == 0
    capsys.readouterr()
    # A read left the historical database byte-for-byte unchanged.
    assert hashlib.sha256(cfg.db_path.read_bytes()).hexdigest() == before
    conn = sqlite3.connect(str(cfg.db_path))
    assert conn.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0] == "7"
    conn.close()

    # The explicit upgrade is the deliberate write that migrates.
    assert main(["--data-dir", str(cfg.data_dir), "upgrade-database"]) == 0
    capsys.readouterr()
    conn = sqlite3.connect(str(cfg.db_path))
    assert conn.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0] == str(SCHEMA_VERSION)
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    conn.close()
    assert "review_events" in tables

def test_migration_from_v10_adds_v11_and_v12_additive_tables(make_config):
    """v11/v12 are additive: historical chains and geometry survive verbatim."""
    cfg = make_config()
    puid = _make_v1_db(cfg.db_path)
    conn = sqlite3.connect(str(cfg.db_path))
    conn.executescript(
        _SCHEMA_V2_SQL + _SCHEMA_V3_SQL + _SCHEMA_V4_SQL + _SCHEMA_V5_SQL
        + _SCHEMA_V6_SQL + _SCHEMA_V7_SQL + _SCHEMA_V8_SQL + _SCHEMA_V9_SQL
        + _SCHEMA_V10_SQL
    )
    conn.execute(
        """
        INSERT INTO dimension_chains
            (chain_key, run_id, page_uid, element_mark, element_type,
             property_name, direction, value, unit, unit_basis, scale,
             footprint_json, chain_json, leader_json, tag_bbox_json,
             evidence_text, validation_status, validation_note,
             extractor_version, created_at)
        VALUES ('historical-chain', 'historical-run', ?, 'S2', 'column',
                'cross_section_width', 'horizontal', 500, 'mm',
                'printed_mm_declaration', '1:50', '[1,2,3,4]',
                '{"boundaries": [1,2], "dimension_line": 9}', '[]', '[]',
                'historical evidence', 'validated', '', '1.0.0', '2026-01-01')
        """,
        (puid,),
    )
    conn.execute("UPDATE meta SET value='10' WHERE key='schema_version'")
    conn.commit()
    conn.close()

    db = Database(cfg.db_path)
    db.init_schema()
    try:
        assert db.get_meta("schema_version") == str(SCHEMA_VERSION)
        tables = {
            r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        assert "dimension_candidates" in tables
        assert "dimension_annotations" in tables
        row = db.conn.execute(
            "SELECT element_mark, value, extractor_version FROM dimension_chains "
            "WHERE chain_key='historical-chain'"
        ).fetchone()
        assert tuple(row) == ("S2", 500.0, "1.0.0")
        assert db.conn.execute("SELECT COUNT(*) FROM dimension_candidates").fetchone()[0] == 0
        assert db.integrity_check() == "ok"
        # Applying the v11 DDL twice remains idempotent.
        with db.transaction():
            db.conn.executescript(_SCHEMA_V11_SQL)
    finally:
        db.close()

def test_migration_from_v11_adds_v12_and_v13_annotation_evidence(make_config):
    """v12/v13 add annotation/view evidence without touching prior rows."""
    cfg = make_config()
    puid = _make_v1_db(cfg.db_path)
    conn = sqlite3.connect(str(cfg.db_path))
    conn.executescript(
        _SCHEMA_V2_SQL + _SCHEMA_V3_SQL + _SCHEMA_V4_SQL + _SCHEMA_V5_SQL
        + _SCHEMA_V6_SQL + _SCHEMA_V7_SQL + _SCHEMA_V8_SQL + _SCHEMA_V9_SQL
        + _SCHEMA_V10_SQL + _SCHEMA_V11_SQL
    )
    conn.execute(
        """
        INSERT INTO dimension_candidates
            (candidate_key, run_id, page_uid, stage, status, element_mark,
             reason, candidate_json, extractor_version, created_at)
        VALUES ('historical-candidate', 'historical-run', ?, 'admitted',
                'validated', 'S2', 'historical', '{}', '1.0.0', '2026-01-01')
        """,
        (puid,),
    )
    conn.execute("UPDATE meta SET value='11' WHERE key='schema_version'")
    conn.commit()
    conn.close()

    db = Database(cfg.db_path)
    db.init_schema()
    try:
        assert db.get_meta("schema_version") == str(SCHEMA_VERSION)
        tables = {
            r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        assert "dimension_annotations" in tables
        assert "drawing_views" in tables
        row = db.conn.execute(
            "SELECT element_mark, status FROM dimension_candidates "
            "WHERE candidate_key='historical-candidate'"
        ).fetchone()
        assert tuple(row) == ("S2", "validated")
        assert db.conn.execute("SELECT COUNT(*) FROM dimension_annotations").fetchone()[0] == 0
        columns = {
            r[1]
            for r in db.conn.execute("PRAGMA table_info(dimension_annotations)")
        }
        assert {
            "view_key", "view_assignment", "view_scale_status",
            "applicable_scales_json", "scale_authority", "printed_unit",
            "unit_status", "annotation_kind", "property_status",
        } <= columns
        # Applying the v13 DDL again remains idempotent (_apply_ddl skips
        # already-present ADD COLUMN statements, as the migration path does).
        db._apply_ddl(_SCHEMA_V13_SQL)
        assert db.integrity_check() == "ok"
    finally:
        db.close()


def test_migration_from_v12_preserves_historical_annotation_rows(make_config):
    """v13 is additive: an existing v12 annotation keeps its evidence."""
    cfg = make_config()
    puid = _make_v1_db(cfg.db_path)
    conn = sqlite3.connect(str(cfg.db_path))
    conn.executescript(
        _SCHEMA_V2_SQL + _SCHEMA_V3_SQL + _SCHEMA_V4_SQL + _SCHEMA_V5_SQL
        + _SCHEMA_V6_SQL + _SCHEMA_V7_SQL + _SCHEMA_V8_SQL + _SCHEMA_V9_SQL
        + _SCHEMA_V10_SQL + _SCHEMA_V11_SQL + _SCHEMA_V12_SQL
    )
    conn.execute(
        """
        INSERT INTO dimension_annotations
            (annotation_key, run_id, page_uid, stage, status, printed_text,
             printed_value, orientation, text_bbox_json, termination_json,
             alternatives_json, evidence_json, reason, extractor_version,
             created_at)
        VALUES ('historical-annotation', 'historical-run', ?, 'dimension_annotation',
                'supported', '500', 500, 'H', '[1,2,3,4]', '{}', '[]',
                '{"unit":"mm"}', 'historical', '1.0.0', '2026-01-01')
        """,
        (puid,),
    )
    conn.execute("UPDATE meta SET value='12' WHERE key='schema_version'")
    conn.commit()
    conn.close()

    db = Database(cfg.db_path)
    db.init_schema()
    try:
        assert db.get_meta("schema_version") == str(SCHEMA_VERSION)
        row = db.conn.execute(
            "SELECT printed_text, printed_value, status, extractor_version, "
            "view_assignment, view_scale_status, unit_status, annotation_kind, "
            "property_status "
            "FROM dimension_annotations WHERE annotation_key='historical-annotation'"
        ).fetchone()
        assert tuple(row) == (
            "500", 500, "supported", "1.0.0", "unknown", "unresolved",
            "unresolved", "unknown", "unknown",
        )
        assert db.conn.execute("SELECT COUNT(*) FROM drawing_views").fetchone()[0] == 0
        assert db.integrity_check() == "ok"
    finally:
        db.close()


def test_migration_from_v13_adds_v14_and_preserves_historical_rows(make_config):
    """v14 is additive: OCR tables appear, historical extraction is untouched."""
    cfg = make_config()
    puid = _make_v1_db(cfg.db_path)
    conn = sqlite3.connect(str(cfg.db_path))
    conn.executescript(
        _SCHEMA_V2_SQL + _SCHEMA_V3_SQL + _SCHEMA_V4_SQL + _SCHEMA_V5_SQL
        + _SCHEMA_V6_SQL + _SCHEMA_V7_SQL + _SCHEMA_V8_SQL + _SCHEMA_V9_SQL
        + _SCHEMA_V10_SQL + _SCHEMA_V11_SQL + _SCHEMA_V12_SQL
        + _SCHEMA_V13_SQL
    )
    conn.execute("UPDATE meta SET value='13' WHERE key='schema_version'")
    conn.execute("PRAGMA user_version = 13")
    conn.commit()
    conn.close()

    db = Database(cfg.db_path)
    db.init_schema()
    try:
        assert db.get_meta("schema_version") == str(SCHEMA_VERSION) == "17"
        tables = {
            r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        assert set(V14_TABLES).issubset(tables)
        # Historical extraction survives verbatim.
        spans = db.get_spans(puid)
        assert len(spans) == 1
        assert spans[0]["text"] == "GRUNNMYND"
        # No OCR evidence is fabricated by the migration.
        assert db.conn.execute("SELECT COUNT(*) FROM ocr_runs").fetchone()[0] == 0
        assert db.conn.execute("SELECT COUNT(*) FROM ocr_lines").fetchone()[0] == 0
        assert db.conn.execute("SELECT COUNT(*) FROM analysis_completeness").fetchone()[0] == 0
        assert db.conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.integrity_check() == "ok"
        # Applying the v14 DDL again is idempotent.
        db._apply_ddl(_SCHEMA_V14_SQL)
    finally:
        db.close()

def test_migration_from_v14_adds_v15_and_preserves_legacy_coverage(make_config):
    """v15 is additive; a historical page-scoped coverage row is preserved.

    The legacy row is deliberately not attributed to any analysis run: v14 did
    not record one, so run-scoped reporting must start empty rather than guess.
    """

    cfg = make_config()
    puid = _make_v1_db(cfg.db_path)
    conn = sqlite3.connect(str(cfg.db_path))
    conn.executescript(
        _SCHEMA_V2_SQL + _SCHEMA_V3_SQL + _SCHEMA_V4_SQL + _SCHEMA_V5_SQL
        + _SCHEMA_V6_SQL + _SCHEMA_V7_SQL + _SCHEMA_V8_SQL + _SCHEMA_V9_SQL
        + _SCHEMA_V10_SQL + _SCHEMA_V11_SQL + _SCHEMA_V12_SQL
        + _SCHEMA_V13_SQL + _SCHEMA_V14_SQL
    )
    conn.execute("UPDATE meta SET value='14' WHERE key='schema_version'")
    conn.execute("PRAGMA user_version = 14")
    conn.execute(
        "INSERT INTO analysis_completeness(page_uid, source_file_sha256, "
        "native_complete, ocr_required, ocr_complete, regions_total, "
        "regions_completed, regions_unread, page_status, "
        "engineering_analysis_status, reasons_json, updated_at) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
        (puid, "a" * 64, 1, 0, 0, 0, 0, 0, "fully_analyzed", "not_evaluated",
         "[]", "2026-10-22T00:00:00Z"),
    )
    conn.commit()
    conn.close()

    db = Database(cfg.db_path)
    db.init_schema()
    try:
        assert db.get_meta("schema_version") == str(SCHEMA_VERSION) == "17"
        legacy = db.conn.execute(
            "SELECT page_status, identity_status FROM analysis_completeness "
            "WHERE page_uid = ?",
            (puid,),
        ).fetchone()
        assert legacy["page_status"] == "fully_analyzed"
        assert legacy["identity_status"] == "not_evaluated"
        assert db.conn.execute(
            "SELECT COUNT(*) FROM analysis_run_completeness"
        ).fetchone()[0] == 0
        legacy_v16 = db.conn.execute(
            "SELECT identity_applicability, regions_inspected_no_text, "
            "regions_no_text FROM analysis_completeness WHERE page_uid = ?",
            (puid,),
        ).fetchone()
        assert legacy_v16["identity_applicability"] == "not_evaluated"
        assert legacy_v16["regions_inspected_no_text"] == 0
        assert legacy_v16["regions_no_text"] == 0
        columns = {
            row["name"]
            for row in db.conn.execute("PRAGMA table_info(ocr_regions)")
        }
        assert {
            "generation_id",
            "deskew_degrees",
            "inspection_status",
            "inspection_json",
        }.issubset(columns)
        run_columns = {
            row["name"]
            for row in db.conn.execute(
                "PRAGMA table_info(analysis_run_completeness)"
            )
        }
        assert {"pass_id", "identity_applicability", "identity_snapshot_json"}.issubset(
            run_columns
        )
        pass_columns = {
            row["name"]
            for row in db.conn.execute(
                "PRAGMA table_info(analysis_run_pass_completeness)"
            )
        }
        assert {
            "page_status",
            "identity_status",
            "identity_applicability",
            "identity_snapshot_json",
        }.issubset(pass_columns)
        legacy_columns = {
            row["name"]
            for row in db.conn.execute("PRAGMA table_info(analysis_completeness)")
        }
        assert "identity_status" in legacy_columns
        assert "identity_snapshot_json" not in legacy_columns
        assert db.conn.execute(
            "SELECT COUNT(*) FROM analysis_run_pass_completeness "
            "WHERE identity_snapshot_json IS NOT NULL"
        ).fetchone()[0] == 0
        tables = {
            row["name"]
            for row in db.conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert {"analysis_run_passes", "analysis_run_pass_completeness"}.issubset(tables)
        assert db.conn.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        db.close()
