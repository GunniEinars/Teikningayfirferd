"""Phase 5C — validated, auditable human review workflow (schema v8).

These tests exercise the production review path: the schema migration, the
single validated mutation service, transition/identity/stale validation, the
append-only audit trail, and preservation of human decisions across reanalysis.
"""

from __future__ import annotations

import sqlite3

import pytest

from bim_engine.constants import (
    REVIEW_KIND_PHASE3,
    REVIEW_KIND_VISUAL,
    SCHEMA_VERSION,
)
from bim_engine.findings import FindingCandidate
from bim_engine.findings_store import FindingsStore
from bim_engine.review_mutation import (
    ReviewConflictError,
    ReviewNotFoundError,
    ReviewValidationError,
    apply_review,
    list_review_events,
    review_event_count,
)
from bim_engine.storage import (
    Database,
    _SCHEMA_V1_SQL,
    _SCHEMA_V2_SQL,
    _SCHEMA_V3_SQL,
    _SCHEMA_V4_SQL,
    _SCHEMA_V5_SQL,
    _SCHEMA_V6_SQL,
    _SCHEMA_V7_SQL,
)
from bim_engine.visual_store import VisualStore


def _cand(seed=("k",)):
    return FindingCandidate(
        rule_id="R-T",
        rule_version="3.0.0",
        category="conflicting_marker_target",
        confidence="possible_inconsistency",
        severity="inquiry",
        title_is="T",
        summary_is="S",
        detail_is="D",
        fingerprint_seed=seed,
        group_key=None,
        drawings=[],
        evidence=[],
    )


def _seed_phase3(db, run_id="r1", seed=("k",)):
    store = FindingsStore(db)
    store.create_detection("d1", run_id, "3.0.0", "t", 3, "mf", "dg")
    fid, _ = store.upsert_finding(run_id, "d1", "3.0.0", _cand(seed))
    return store, fid


def _seed_visual(db, run_id="r1", fingerprint="fpA"):
    store = VisualStore(db)
    store.create_visual_run(
        "vis-1", run_id, "discovery", provider="scripted_fixture", model="m",
        model_version="v1", prompt_version="4.0.0", response_schema_version="4.0.0",
        visual_rule_version="4.0.0", engine_version="test", schema_version=4,
        visual_config={}, manifest_fingerprint="fp", index_digest="dg",
        detection_id=None, authorized=True, is_live=False, budget={}, status="planned",
    )
    vid, _ = store.upsert_visual_finding(
        "vis-1", run_id, fingerprint=fingerprint, category="missing_or_unresolved_target",
        confidence="possible_inconsistency", severity="inquiry", title_is="t",
        summary_is="s", detail_is="d", reviewer_action_is="a", uncertainty_is="u",
        source_identifier="A41", source_page_uid="p1", target_identifiers=["X"],
        target_page_uids=[], comparison={}, observation_id=None, provider="m",
        model="m", prompt_version="4.0.0", response_schema_version="4.0.0",
        duplicate_of_finding_id=None, duplicate_group_key=None,
    )
    return store, vid


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------


def test_fresh_database_has_review_events_and_revision(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        assert db.get_meta("schema_version") == str(SCHEMA_VERSION)
        tables = {
            r[0]
            for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        assert "review_events" in tables
        for table in ("findings", "visual_findings"):
            cols = {r["name"] for r in db.conn.execute(f"PRAGMA table_info({table})")}
            assert "review_revision" in cols


def _make_v7_db(path):
    conn = sqlite3.connect(str(path))
    conn.executescript(
        _SCHEMA_V1_SQL + _SCHEMA_V2_SQL + _SCHEMA_V3_SQL + _SCHEMA_V4_SQL
        + _SCHEMA_V5_SQL + _SCHEMA_V6_SQL + _SCHEMA_V7_SQL
    )
    conn.execute(
        "INSERT INTO runs(run_id, created_at, source_root, status, engine_version, "
        "schema_version, min_native_text_chars) VALUES"
        "('r1','2026','C:/x','completed','0.4',7,20)"
    )
    conn.execute(
        "INSERT INTO findings (run_id, detection_id, first_seen_detection_id, "
        "last_seen_detection_id, finding_fingerprint, rule_id, rule_version, "
        "rule_set_version, category, confidence, severity, review_status, "
        "review_note, reviewed_by, reviewed_at, title_is, summary_is, detail_is, "
        "created_at, updated_at) VALUES"
        "('r1','d1','d1','d1','fp1','R','1','1','c','possible_inconsistency',"
        "'warning','accepted','ok','AB','2026','t','s','d','2026','2026')"
    )
    conn.execute("INSERT INTO meta(key, value) VALUES('schema_version','7')")
    conn.commit()
    conn.close()


def test_v7_to_v8_migration_preserves_review_history(make_config):
    cfg = make_config()
    _make_v7_db(cfg.db_path)
    db = Database(cfg.db_path)
    db.init_schema()
    try:
        assert db.get_meta("schema_version") == str(SCHEMA_VERSION)
        assert db.integrity_check() == "ok"
        row = db.conn.execute("SELECT * FROM findings WHERE finding_fingerprint='fp1'").fetchone()
        # Historical review values survive verbatim; only the counter is added.
        assert row["review_status"] == "accepted"
        assert row["review_note"] == "ok"
        assert row["reviewed_by"] == "AB"
        assert int(row["review_revision"]) == 0
        tables = {
            r[0]
            for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        assert "review_events" in tables
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Migration integrity (Checkpoint B)
# ---------------------------------------------------------------------------


def test_v7_to_v8_migration_preserves_fingerprint_and_fabricates_no_history(make_config):
    cfg = make_config()
    _make_v7_db(cfg.db_path)
    db = Database(cfg.db_path)
    db.init_schema()
    try:
        row = db.conn.execute(
            "SELECT finding_id, finding_fingerprint, review_status, review_note, "
            "review_revision FROM findings WHERE finding_fingerprint='fp1'"
        ).fetchone()
        # Original finding identity and human decision survive verbatim.
        assert row["finding_fingerprint"] == "fp1"
        assert row["review_status"] == "accepted"
        assert row["review_note"] == "ok"
        assert int(row["review_revision"]) == 0
        # A pre-migration decision gets NO invented audit event.
        assert review_event_count(db, "r1", REVIEW_KIND_PHASE3, int(row["finding_id"])) == 0
        triggers = {
            r[0]
            for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='trigger'")
        }
        assert "review_events_append_only_update" in triggers
        assert "review_events_append_only_delete" in triggers
    finally:
        db.close()


def test_interrupted_migration_rolls_back_and_is_retryable(make_config, monkeypatch):
    import bim_engine.storage as storage

    cfg = make_config()
    _make_v7_db(cfg.db_path)
    original = storage._SCHEMA_V8_SQL
    broken = (
        "ALTER TABLE findings ADD COLUMN review_revision INTEGER NOT NULL DEFAULT 0;\n"
        "THIS IS NOT VALID SQL;\n"
    )
    monkeypatch.setattr(storage, "_SCHEMA_V8_SQL", broken)
    db = Database(cfg.db_path)
    try:
        with pytest.raises(sqlite3.OperationalError):
            db.init_schema()
        # The failed migration committed nothing: still v7, no half-added column.
        assert db.get_meta("schema_version") == "7"
        cols = {r[1] for r in db.conn.execute("PRAGMA table_info(findings)")}
        assert "review_revision" not in cols
        # Retrying with the correct migration succeeds and is complete.
        monkeypatch.setattr(storage, "_SCHEMA_V8_SQL", original)
        db.init_schema()
        assert db.get_meta("schema_version") == str(SCHEMA_VERSION)
        cols = {r[1] for r in db.conn.execute("PRAGMA table_info(findings)")}
        assert "review_revision" in cols
        tables = {r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert "review_events" in tables
    finally:
        db.close()


def test_partially_applied_legacy_migration_is_repaired(make_config):
    cfg = make_config()
    _make_v7_db(cfg.db_path)
    # Simulate a crash from the older, non-atomic build: the first v8 ALTER
    # committed but the schema version was never bumped.
    conn = sqlite3.connect(str(cfg.db_path))
    conn.execute(
        "ALTER TABLE findings ADD COLUMN review_revision INTEGER NOT NULL DEFAULT 0"
    )
    conn.commit()
    conn.close()
    db = Database(cfg.db_path)
    db.init_schema()  # must repair, not fail on "duplicate column name"
    try:
        assert db.get_meta("schema_version") == str(SCHEMA_VERSION)
        assert db.integrity_check() == "ok"
        rev = db.conn.execute(
            "SELECT review_revision FROM findings WHERE finding_fingerprint='fp1'"
        ).fetchone()[0]
        assert int(rev) == 0
        tables = {r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert "review_events" in tables
        vf_cols = {r[1] for r in db.conn.execute("PRAGMA table_info(visual_findings)")}
        assert "review_revision" in vf_cols
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Mutation + audit
# ---------------------------------------------------------------------------


def test_confirm_writes_status_revision_and_audit_event(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        db.create_run("r1", "C:/x", "t", 20)
        _, fid = _seed_phase3(db)
        outcome = apply_review(
            db, run_id="r1", finding_kind=REVIEW_KIND_PHASE3, finding_id=fid,
            new_status="accepted", note="Staðfest sem raunveruleg athugasemd",
            reviewed_by="AB", expected_revision=0,
        )
        assert outcome.previous_status == "unreviewed"
        assert outcome.new_status == "accepted"
        assert outcome.review_revision == 1
        assert outcome.event_id > 0
        row = db.conn.execute("SELECT * FROM findings WHERE finding_id=?", (fid,)).fetchone()
        assert row["review_status"] == "accepted"
        assert int(row["review_revision"]) == 1
        events = list_review_events(db, "r1", REVIEW_KIND_PHASE3, fid)
        assert len(events) == 1
        assert events[0]["previous_status"] == "unreviewed"
        assert events[0]["new_status"] == "accepted"
        assert events[0]["reviewed_by"] == "AB"
        assert events[0]["note"] == "Staðfest sem raunveruleg athugasemd"


def test_edit_appends_history_without_erasing_previous(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        db.create_run("r1", "C:/x", "t", 20)
        _, fid = _seed_phase3(db)
        apply_review(db, run_id="r1", finding_kind=REVIEW_KIND_PHASE3, finding_id=fid,
                     new_status="accepted", note="fyrst", reviewed_by="AB")
        out2 = apply_review(db, run_id="r1", finding_kind=REVIEW_KIND_PHASE3, finding_id=fid,
                            new_status="rejected", note="endurskoðað", reviewed_by="AB",
                            expected_revision=1)
        assert out2.review_revision == 2
        events = list_review_events(db, "r1", REVIEW_KIND_PHASE3, fid)
        assert [e["new_status"] for e in events] == ["accepted", "rejected"]
        assert events[0]["note"] == "fyrst"  # previous decision preserved verbatim
        assert events[1]["previous_status"] == "accepted"


def test_same_status_edit_requires_a_note_change(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        db.create_run("r1", "C:/x", "t", 20)
        _, fid = _seed_phase3(db)
        apply_review(db, run_id="r1", finding_kind=REVIEW_KIND_PHASE3, finding_id=fid,
                     new_status="deferred", note="athuga", reviewed_by="AB")
        # Same status, same note => a genuine no-op is refused.
        with pytest.raises(ReviewConflictError):
            apply_review(db, run_id="r1", finding_kind=REVIEW_KIND_PHASE3, finding_id=fid,
                         new_status="deferred", note="athuga", reviewed_by="AB")
        # Same status with a changed explanation is an accepted edit.
        out = apply_review(db, run_id="r1", finding_kind=REVIEW_KIND_PHASE3, finding_id=fid,
                           new_status="deferred", note="athuga betur", reviewed_by="AB")
        assert out.review_revision == 2


def test_unknown_status_and_unknown_kind_are_rejected(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        db.create_run("r1", "C:/x", "t", 20)
        _, fid = _seed_phase3(db)
        with pytest.raises(ReviewValidationError):
            apply_review(db, run_id="r1", finding_kind=REVIEW_KIND_PHASE3, finding_id=fid,
                         new_status="godkend", note="x", reviewed_by="AB")
        with pytest.raises(ReviewValidationError):
            apply_review(db, run_id="r1", finding_kind="bogus", finding_id=fid,
                         new_status="accepted", note="x", reviewed_by="AB")
        assert review_event_count(db, "r1", REVIEW_KIND_PHASE3, fid) == 0


def test_stale_expected_revision_is_rejected_and_nothing_written(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        db.create_run("r1", "C:/x", "t", 20)
        _, fid = _seed_phase3(db)
        apply_review(db, run_id="r1", finding_kind=REVIEW_KIND_PHASE3, finding_id=fid,
                     new_status="accepted", note="fyrst", reviewed_by="AB")
        with pytest.raises(ReviewConflictError):
            apply_review(db, run_id="r1", finding_kind=REVIEW_KIND_PHASE3, finding_id=fid,
                         new_status="rejected", note="stale", reviewed_by="AB",
                         expected_revision=0)
        row = db.conn.execute("SELECT * FROM findings WHERE finding_id=?", (fid,)).fetchone()
        assert row["review_status"] == "accepted"
        assert int(row["review_revision"]) == 1
        assert review_event_count(db, "r1", REVIEW_KIND_PHASE3, fid) == 1


def test_cross_run_mutation_is_rejected(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        db.create_run("r1", "C:/x", "t", 20)
        db.create_run("r2", "C:/y", "t", 20)
        _, fid = _seed_phase3(db, run_id="r1")
        with pytest.raises(ReviewNotFoundError):
            apply_review(db, run_id="r2", finding_kind=REVIEW_KIND_PHASE3, finding_id=fid,
                         new_status="accepted", note="x", reviewed_by="AB")
        row = db.conn.execute("SELECT * FROM findings WHERE finding_id=?", (fid,)).fetchone()
        assert row["review_status"] == "unreviewed"


def test_cross_run_mutation_writes_no_event(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        db.create_run("r1", "C:/x", "t", 20)
        db.create_run("r2", "C:/y", "t", 20)
        _, fid = _seed_phase3(db, run_id="r1")
        with pytest.raises(ReviewNotFoundError):
            apply_review(db, run_id="r2", finding_kind=REVIEW_KIND_PHASE3, finding_id=fid,
                         new_status="accepted", note="x", reviewed_by="AB")
        assert review_event_count(db, "r1", REVIEW_KIND_PHASE3, fid) == 0
        assert review_event_count(db, "r2", REVIEW_KIND_PHASE3, fid) == 0


def test_history_read_is_non_mutating(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        db.create_run("r1", "C:/x", "t", 20)
        _, fid = _seed_phase3(db)
        apply_review(db, run_id="r1", finding_kind=REVIEW_KIND_PHASE3, finding_id=fid,
                     new_status="accepted", note="fyrst", reviewed_by="AB")
        before = db.conn.execute(
            "SELECT review_status, review_note, review_revision FROM findings "
            "WHERE finding_id=?", (fid,)
        ).fetchone()
        count_before = review_event_count(db, "r1", REVIEW_KIND_PHASE3, fid)
        e1 = list_review_events(db, "r1", REVIEW_KIND_PHASE3, fid)
        e2 = list_review_events(db, "r1", REVIEW_KIND_PHASE3, fid)
        after = db.conn.execute(
            "SELECT review_status, review_note, review_revision FROM findings "
            "WHERE finding_id=?", (fid,)
        ).fetchone()
        assert e1 == e2
        assert len(e1) == count_before == review_event_count(db, "r1", REVIEW_KIND_PHASE3, fid)
        assert tuple(after) == tuple(before)


def test_missing_run_or_finding_is_rejected(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        db.create_run("r1", "C:/x", "t", 20)
        with pytest.raises(ReviewNotFoundError):
            apply_review(db, run_id="nope", finding_kind=REVIEW_KIND_PHASE3, finding_id=1,
                         new_status="accepted", note="x", reviewed_by="AB")
        with pytest.raises(ReviewNotFoundError):
            apply_review(db, run_id="r1", finding_kind=REVIEW_KIND_PHASE3, finding_id=999,
                         new_status="accepted", note="x", reviewed_by="AB")


def test_invalid_reviewer_and_note_are_rejected(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        db.create_run("r1", "C:/x", "t", 20)
        _, fid = _seed_phase3(db)
        with pytest.raises(ReviewValidationError):
            apply_review(db, run_id="r1", finding_kind=REVIEW_KIND_PHASE3, finding_id=fid,
                         new_status="accepted", note="x", reviewed_by="   ")
        with pytest.raises(ReviewValidationError):
            apply_review(db, run_id="r1", finding_kind=REVIEW_KIND_PHASE3, finding_id=fid,
                         new_status="accepted", note="x" * 5000, reviewed_by="AB")
        with pytest.raises(ReviewValidationError):
            apply_review(db, run_id="r1", finding_kind=REVIEW_KIND_PHASE3, finding_id=0,
                         new_status="accepted", note="x", reviewed_by="AB")


def test_review_events_table_is_append_only(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        db.create_run("r1", "C:/x", "t", 20)
        _, fid = _seed_phase3(db)
        apply_review(db, run_id="r1", finding_kind=REVIEW_KIND_PHASE3, finding_id=fid,
                     new_status="accepted", note="x", reviewed_by="AB")
        with pytest.raises(sqlite3.IntegrityError):
            with db.transaction() as cur:
                cur.execute("UPDATE review_events SET new_status='rejected'")
        with pytest.raises(sqlite3.IntegrityError):
            with db.transaction() as cur:
                cur.execute("DELETE FROM review_events")
        assert review_event_count(db, "r1", REVIEW_KIND_PHASE3, fid) == 1


def test_visual_finding_review_and_history(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        db.create_run("r1", "C:/x", "t", 20)
        _, vid = _seed_visual(db)
        out = apply_review(db, run_id="r1", finding_kind=REVIEW_KIND_VISUAL,
                           finding_id=vid, new_status="deferred",
                           note="þarf frekari skoðun", reviewed_by="AB")
        assert out.finding_kind == REVIEW_KIND_VISUAL
        events = list_review_events(db, "r1", REVIEW_KIND_VISUAL, vid)
        assert len(events) == 1 and events[0]["new_status"] == "deferred"
        # A phase3 event is a different namespace and must not appear here.
        assert list_review_events(db, "r1", REVIEW_KIND_PHASE3, vid) == []


# ---------------------------------------------------------------------------
# Reanalysis preservation
# ---------------------------------------------------------------------------


def test_review_survives_reanalysis_with_unchanged_fingerprint(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        db.create_run("r1", "C:/x", "t", 20)
        store, fid = _seed_phase3(db)
        apply_review(db, run_id="r1", finding_kind=REVIEW_KIND_PHASE3, finding_id=fid,
                     new_status="accepted", note="staðfest", reviewed_by="AB")
        # A later detection pass re-detects the identical issue.
        store.create_detection("d2", "r1", "3.0.0", "t", 3, "mf", "dg")
        fid2, created = store.upsert_finding("r1", "d2", "3.0.0", _cand())
        assert fid2 == fid and created is False
        row = store.get_finding(fid)
        assert row["review_status"] == "accepted"
        assert row["review_note"] == "staðfest"
        assert int(row["review_revision"]) == 1  # unchanged by the machine pass
        assert review_event_count(db, "r1", REVIEW_KIND_PHASE3, fid) == 1


def test_empty_note_rejection_reactivation_survives_restart_and_reanalysis(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        db.create_run("r1", "C:/x", "t", 20)
        _, fid = _seed_phase3(db)
        rejected = apply_review(
            db, run_id="r1", finding_kind=REVIEW_KIND_PHASE3, finding_id=fid,
            new_status="rejected", note="", reviewed_by="AB", expected_revision=0,
        )
        assert rejected.previous_status == "unreviewed"
        assert rejected.new_status == "rejected"
        assert rejected.note is None
        assert rejected.review_revision == 1
        events = list_review_events(db, "r1", REVIEW_KIND_PHASE3, fid)
        assert len(events) == 1
        assert events[0]["note"] is None
        assert events[0]["previous_note"] is None

    # A fresh process must read the saved decision, not reset it to unreviewed.
    with Database(cfg.db_path) as db:
        db.init_schema()
        row = FindingsStore(db).get_finding(fid)
        assert row["review_status"] == "rejected"
        assert row["review_note"] is None
        assert int(row["review_revision"]) == 1

        # The reviewer can change the decision later with no explanation, and
        # the previous decision is preserved as append-only history.
        accepted = apply_review(
            db, run_id="r1", finding_kind=REVIEW_KIND_PHASE3, finding_id=fid,
            new_status="accepted", note="", reviewed_by="AB", expected_revision=1,
        )
        assert accepted.previous_status == "rejected"
        assert accepted.new_status == "accepted"
        assert accepted.note is None
        assert accepted.review_revision == 2
        events = list_review_events(db, "r1", REVIEW_KIND_PHASE3, fid)
        assert [e["new_status"] for e in events] == ["rejected", "accepted"]
        assert events[0]["note"] is None
        assert events[1]["previous_note"] is None
        assert events[1]["note"] is None

        # A repeated Full Review with the same evidence preserves the decision,
        # revision and empty-note history.
        store = FindingsStore(db)
        store.create_detection("d2", "r1", "3.0.0", "t", 3, "mf", "dg")
        fid2, created = store.upsert_finding("r1", "d2", "3.0.0", _cand())
        assert fid2 == fid and created is False
        row = store.get_finding(fid)
        assert row["review_status"] == "accepted"
        assert row["review_note"] is None
        assert int(row["review_revision"]) == 2
        assert review_event_count(db, "r1", REVIEW_KIND_PHASE3, fid) == 2


def test_materially_changed_evidence_is_a_new_unreviewed_finding(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        db.create_run("r1", "C:/x", "t", 20)
        store, fid = _seed_phase3(db, seed=("original",))
        apply_review(db, run_id="r1", finding_kind=REVIEW_KIND_PHASE3, finding_id=fid,
                     new_status="accepted", note="staðfest", reviewed_by="AB")
        # A changed fingerprint means materially different evidence: the machine
        # must NOT carry the human confirmation onto it. It becomes a new,
        # unreviewed finding; the old one keeps its decision and history.
        store.create_detection("d2", "r1", "3.0.0", "t", 3, "mf", "dg")
        fid2, created = store.upsert_finding("r1", "d2", "3.0.0", _cand(("changed",)))
        assert created is True and fid2 != fid
        new_row = store.get_finding(fid2)
        assert new_row["review_status"] == "unreviewed"
        assert int(new_row["review_revision"]) == 0
        old_row = store.get_finding(fid)
        assert old_row["review_status"] == "accepted"
        assert review_event_count(db, "r1", REVIEW_KIND_PHASE3, fid) == 1
        assert review_event_count(db, "r1", REVIEW_KIND_PHASE3, fid2) == 0


def test_review_contract_exposes_revision(make_config):
    from bim_engine.review_contract import build_review_contract
    from tests._seed import seed_run

    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        seed_run(db, [{"rel_path": "a.pdf", "spans": []}], run_id="r1", source_root="C:/x")
        store, fid = _seed_phase3(db, run_id="r1")
        apply_review(db, run_id="r1", finding_kind=REVIEW_KIND_PHASE3, finding_id=fid,
                     new_status="accepted", note="x", reviewed_by="AB")
        contract = build_review_contract(db, "r1")
        finding = next(f for f in contract["findings"] if f["finding_id"] == fid)
        assert finding["review_status"] == "accepted"
        assert finding["review_revision"] == 1


def test_review_contract_marks_superseded_reviews(make_config):
    from bim_engine.review_contract import build_review_contract
    from tests._seed import seed_run

    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        seed_run(db, [{"rel_path": "a.pdf", "spans": []}], run_id="r1", source_root="C:/x")
        store, fid = _seed_phase3(db, run_id="r1")
        apply_review(db, run_id="r1", finding_kind=REVIEW_KIND_PHASE3, finding_id=fid,
                     new_status="accepted", note="x", reviewed_by="AB")
        # A newer pass that re-detects the finding: not stale.
        store.create_detection("d2", "r1", "3.0.0", "t", 3, "mf", "dg")
        store.upsert_finding("r1", "d2", "3.0.0", _cand())
        c1 = build_review_contract(db, "r1")
        f1 = next(f for f in c1["findings"] if f["finding_id"] == fid)
        assert f1["machine_stale"] is False
        # A still newer pass that does NOT re-detect it: the review is superseded.
        store.create_detection("d3", "r1", "3.0.0", "t", 3, "mf", "dg")
        c2 = build_review_contract(db, "r1")
        f2 = next(f for f in c2["findings"] if f["finding_id"] == fid)
        assert f2["machine_stale"] is True
        # The review itself is preserved, only flagged stale.
        assert f2["review_status"] == "accepted"
        assert f2["review_revision"] == 1
