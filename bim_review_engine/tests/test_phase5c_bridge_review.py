"""Phase 5C — bridge command tests for the validated human-review write path.

These run the real bridge as a subprocess (the same way the Rust shell calls it)
against an engine database seeded through the production persistence API, so the
JSON envelope, the engine-side validation and the append-only audit are all
exercised end to end without a GUI.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from bim_engine.findings import FindingCandidate
from bim_engine.findings_store import FindingsStore
from bim_engine.storage import Database
from bim_engine.visual_store import VisualStore

BRIDGE = Path(__file__).resolve().parents[2] / "desktop" / "bridge" / "bim_bridge.py"


def _run_bridge(*args: str) -> dict:
    proc = subprocess.run(
        [sys.executable, str(BRIDGE), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    lines = (proc.stdout or "").strip().splitlines()
    assert lines, f"no output; stderr={proc.stderr!r}"
    return json.loads(lines[-1])


def _seed(run_id: str = "run-bridge"):
    return FindingCandidate(
        rule_id="R-T", rule_version="3.0.0", category="conflicting_marker_target",
        confidence="possible_inconsistency", severity="inquiry", title_is="T",
        summary_is="S", detail_is="D", fingerprint_seed=("k",), group_key=None,
        drawings=[], evidence=[],
    )


def _make_db(data_dir: Path, run_id: str = "run-bridge") -> tuple[int, int]:
    data_dir.mkdir(parents=True, exist_ok=True)
    db = Database(data_dir / "bim_review.sqlite3")
    db.init_schema()
    db.create_run(run_id, "C:/src", "test", 20)
    store = FindingsStore(db)
    store.create_detection("d1", run_id, "3.0.0", "test", 3, "mf", "dg")
    fid, _ = store.upsert_finding(run_id, "d1", "3.0.0", _seed(run_id))
    vstore = VisualStore(db)
    vstore.create_visual_run(
        "vis-1", run_id, "discovery", provider="scripted_fixture", model="m",
        model_version="v1", prompt_version="4.0.0", response_schema_version="4.0.0",
        visual_rule_version="4.0.0", engine_version="test", schema_version=4,
        visual_config={}, manifest_fingerprint="fp", index_digest="dg", detection_id=None,
        authorized=True, is_live=False, budget={}, status="planned",
    )
    vid, _ = vstore.upsert_visual_finding(
        "vis-1", run_id, fingerprint="fpA", category="missing_or_unresolved_target",
        confidence="possible_inconsistency", severity="inquiry", title_is="t",
        summary_is="s", detail_is="d", reviewer_action_is="a", uncertainty_is="u",
        source_identifier="A41", source_page_uid="p1", target_identifiers=["X"],
        target_page_uids=[], comparison={}, observation_id=None, provider="m",
        model="m", prompt_version="4.0.0", response_schema_version="4.0.0",
        duplicate_of_finding_id=None, duplicate_group_key=None,
    )
    db.close()
    return fid, vid


def test_bridge_confirm_and_history(tmp_path):
    data_dir = tmp_path / "data"
    fid, _ = _make_db(data_dir)
    out = _run_bridge(
        "review-finding", "--data-dir", str(data_dir), "--run-id", "run-bridge",
        "--finding-id", str(fid), "--status", "accepted",
        "--note", "Staðfest af verkfræðingi", "--expected-revision", "0",
    )
    assert out["ok"] is True, out
    data = out["data"]
    assert data["new_status"] == "accepted"
    assert data["review_revision"] == 1
    assert data["event_count"] == 1
    assert data["reviewed_by"], "a local reviewer identity must be recorded"
    assert data["history"][0]["previous_status"] == "unreviewed"

    hist = _run_bridge(
        "review-history", "--data-dir", str(data_dir), "--run-id", "run-bridge",
        "--kind", "phase3", "--finding-id", str(fid),
    )
    assert hist["ok"] is True
    assert hist["data"]["event_count"] == 1
    assert hist["data"]["events"][0]["new_status"] == "accepted"


def test_bridge_edit_appends_history(tmp_path):
    data_dir = tmp_path / "data"
    fid, _ = _make_db(data_dir)
    _run_bridge("review-finding", "--data-dir", str(data_dir), "--run-id", "run-bridge",
                "--finding-id", str(fid), "--status", "accepted", "--note", "fyrst")
    out = _run_bridge("review-finding", "--data-dir", str(data_dir), "--run-id", "run-bridge",
                      "--finding-id", str(fid), "--status", "rejected",
                      "--note", "endurskoðað", "--expected-revision", "1")
    assert out["ok"] is True, out
    assert out["data"]["review_revision"] == 2
    assert [e["new_status"] for e in out["data"]["history"]] == ["accepted", "rejected"]


def test_bridge_rejects_stale_revision(tmp_path):
    data_dir = tmp_path / "data"
    fid, _ = _make_db(data_dir)
    _run_bridge("review-finding", "--data-dir", str(data_dir), "--run-id", "run-bridge",
                "--finding-id", str(fid), "--status", "accepted", "--note", "fyrst")
    out = _run_bridge("review-finding", "--data-dir", str(data_dir), "--run-id", "run-bridge",
                      "--finding-id", str(fid), "--status", "rejected",
                      "--note", "stale", "--expected-revision", "0")
    assert out["ok"] is False
    assert out["error_kind"] == "review_conflict"
    assert "hefur breyst" in out["error"]
    # The rejected write must not have changed anything.
    hist = _run_bridge("review-history", "--data-dir", str(data_dir), "--run-id", "run-bridge",
                       "--kind", "phase3", "--finding-id", str(fid))
    assert hist["data"]["event_count"] == 1


def test_bridge_rejects_cross_run_and_bad_ids(tmp_path):
    data_dir = tmp_path / "data"
    fid, _ = _make_db(data_dir)
    cross = _run_bridge("review-finding", "--data-dir", str(data_dir), "--run-id", "other-run",
                        "--finding-id", str(fid), "--status", "accepted", "--note", "x")
    assert cross["ok"] is False
    assert cross["error_kind"] == "review_not_found"

    bogus = _run_bridge("review-finding", "--data-dir", str(data_dir), "--run-id", "run-bridge",
                        "--finding-id", "999999", "--status", "accepted", "--note", "x")
    assert bogus["ok"] is False
    assert bogus["error_kind"] == "review_not_found"


def test_bridge_rejects_unknown_status(tmp_path):
    data_dir = tmp_path / "data"
    fid, _ = _make_db(data_dir)
    out = _run_bridge("review-finding", "--data-dir", str(data_dir), "--run-id", "run-bridge",
                      "--finding-id", str(fid), "--status", "godkend", "--note", "x")
    assert out["ok"] is False
    assert out["error_kind"] == "review_validation"


def test_bridge_visual_finding_review(tmp_path):
    data_dir = tmp_path / "data"
    _, vid = _make_db(data_dir)
    out = _run_bridge(
        "review-visual-finding", "--data-dir", str(data_dir), "--run-id", "run-bridge",
        "--visual-finding-id", str(vid), "--status", "deferred",
        "--note", "þarf frekari skoðun",
    )
    assert out["ok"] is True, out
    assert out["data"]["finding_kind"] == "visual_finding"
    assert out["data"]["new_status"] == "deferred"


def test_bridge_never_accepts_a_caller_identity_flag(tmp_path):
    # There is deliberately no --reviewed-by option: the identity is derived
    # server-side from the local OS account.
    data_dir = tmp_path / "data"
    fid, _ = _make_db(data_dir)
    proc = subprocess.run(
        [sys.executable, str(BRIDGE), "review-finding", "--data-dir", str(data_dir),
         "--run-id", "run-bridge", "--finding-id", str(fid), "--status", "accepted",
         "--reviewed-by", "somebody-else"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    assert proc.returncode != 0, "an unknown identity flag must be rejected"


def _make_v7_bridge_db(data_dir: Path) -> Path:
    """Create an isolated, genuine v7-schema project database (no v8 tables)."""
    import sqlite3

    from bim_engine.storage import (
        _SCHEMA_V1_SQL, _SCHEMA_V2_SQL, _SCHEMA_V3_SQL, _SCHEMA_V4_SQL,
        _SCHEMA_V5_SQL, _SCHEMA_V6_SQL, _SCHEMA_V7_SQL,
    )

    data_dir.mkdir(parents=True, exist_ok=True)
    db_path = data_dir / "bim_review.sqlite3"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(
        _SCHEMA_V1_SQL + _SCHEMA_V2_SQL + _SCHEMA_V3_SQL + _SCHEMA_V4_SQL
        + _SCHEMA_V5_SQL + _SCHEMA_V6_SQL + _SCHEMA_V7_SQL
    )
    conn.execute(
        "INSERT INTO runs(run_id, created_at, source_root, status, engine_version, "
        "schema_version, min_native_text_chars) VALUES"
        "('legacy','2026','C:/x','completed','0.4',7,20)"
    )
    conn.execute("INSERT INTO meta(key, value) VALUES('schema_version','7')")
    conn.commit()
    conn.close()
    return db_path


def _db_schema_version(db_path: Path) -> str:
    import sqlite3

    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        return conn.execute(
            "SELECT value FROM meta WHERE key='schema_version'"
        ).fetchone()[0]
    finally:
        conn.close()


def _db_has_table(db_path: Path, table: str) -> bool:
    import sqlite3

    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        return conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
        ).fetchone() is not None
    finally:
        conn.close()


def test_bridge_read_does_not_migrate_an_older_schema(tmp_path):
    """A read on a pre-v8 database must NOT migrate or mutate it."""
    import hashlib

    data_dir = tmp_path / "data"
    db_path = _make_v7_bridge_db(data_dir)
    before_sha = hashlib.sha256(db_path.read_bytes()).hexdigest()

    out = _run_bridge("runs", "--data-dir", str(data_dir))
    assert out["ok"] is True, out
    assert [r["run_id"] for r in out["data"]["runs"]] == ["legacy"]

    # The read left the historical database byte-for-byte as it was.
    assert hashlib.sha256(db_path.read_bytes()).hexdigest() == before_sha
    assert _db_schema_version(db_path) == "7"
    assert not _db_has_table(db_path, "review_events")


def test_bridge_review_history_reports_legacy_without_migrating(tmp_path):
    data_dir = tmp_path / "data"
    db_path = _make_v7_bridge_db(data_dir)
    out = _run_bridge(
        "review-history", "--data-dir", str(data_dir), "--run-id", "legacy",
        "--kind", "phase3", "--finding-id", "1",
    )
    assert out["ok"] is True, out
    data = out["data"]
    assert data["audit_history_available"] is False
    assert data["events"] == [] and data["event_count"] == 0
    assert data["legacy_pre_audit"] is True
    assert "review_events" in data["note_is"]
    assert _db_schema_version(db_path) == "7"


def test_bridge_review_contract_on_legacy_reports_audit_unavailable(tmp_path):
    data_dir = tmp_path / "data"
    db_path = _make_v7_bridge_db(data_dir)
    out = _run_bridge(
        "review-contract", "--data-dir", str(data_dir), "--run-id", "legacy"
    )
    assert out["ok"] is True, out
    data = out["data"]
    assert data["review_history"]["audit_events_available"] is False
    assert data["review_history"]["schema_version"] == 7
    assert _db_schema_version(db_path) == "7"
    assert not _db_has_table(db_path, "review_events")


def test_bridge_upgrade_database_migrates_explicitly(tmp_path):
    from bim_engine.constants import SCHEMA_VERSION

    data_dir = tmp_path / "data"
    db_path = _make_v7_bridge_db(data_dir)
    out = _run_bridge("upgrade-database", "--data-dir", str(data_dir))
    assert out["ok"] is True, out
    assert out["data"]["schema_version"] == str(SCHEMA_VERSION)
    assert out["data"]["integrity"] == "ok"
    # A verified pre-migration backup is reported by file name only.
    assert out["data"]["migration_backup"].startswith(db_path.name + ".pre-v7-")
    assert (data_dir / out["data"]["migration_backup"]).exists()
    # The explicit upgrade ran the additive migration.
    assert _db_schema_version(db_path) == str(SCHEMA_VERSION)
    assert _db_has_table(db_path, "review_events")
