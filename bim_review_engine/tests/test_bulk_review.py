"""Bulk reviewer actions over the existing Phase 5C review service.

These tests exercise the production batch service and the native bridge command
against a real SQLite database seeded through the same persistence API the
engine uses. The batch is expected to be atomic, per-finding audited and
note-preserving when the reviewer supplies no shared explanation.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from bim_engine.constants import (
    REVIEW_KIND_PHASE3,
    REVIEW_KIND_VISUAL,
)
from bim_engine.findings import FindingCandidate
from bim_engine.findings_store import FindingsStore
from bim_engine.review_mutation import (
    ReviewConflictError,
    ReviewNotFoundError,
    ReviewValidationError,
    apply_review,
    apply_review_batch,
    list_review_events,
)
from bim_engine.storage import Database
from bim_engine.visual_store import VisualStore

BRIDGE = Path(__file__).resolve().parents[2] / "desktop" / "bridge" / "bim_bridge.py"
RUN_ID = "run-bulk"


def _candidate(seed: tuple[str, ...]) -> FindingCandidate:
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


def _seed_db(data_dir: Path):
    data_dir.mkdir(parents=True, exist_ok=True)
    db = Database(data_dir / "bim_review.sqlite3")
    db.init_schema()
    db.create_run(RUN_ID, "C:/src", "test", 20)
    store = FindingsStore(db)
    store.create_detection("d1", RUN_ID, "3.0.0", "test", 3, "mf", "dg")
    p1, _ = store.upsert_finding(RUN_ID, "d1", "3.0.0", _candidate(("p1",)))
    p2, _ = store.upsert_finding(RUN_ID, "d1", "3.0.0", _candidate(("p2",)))
    vstore = VisualStore(db)
    vstore.create_visual_run(
        "vis-1", RUN_ID, "discovery", provider="scripted_fixture", model="m",
        model_version="v1", prompt_version="4.0.0", response_schema_version="4.0.0",
        visual_rule_version="4.0.0", engine_version="test", schema_version=4,
        visual_config={}, manifest_fingerprint="fp", index_digest="dg",
        detection_id=None, authorized=True, is_live=False, budget={}, status="planned",
    )
    v1, _ = vstore.upsert_visual_finding(
        "vis-1", RUN_ID, fingerprint="fpA",
        category="missing_or_unresolved_target",
        confidence="possible_inconsistency", severity="inquiry", title_is="t",
        summary_is="s", detail_is="d", reviewer_action_is="a",
        uncertainty_is="u", source_identifier="A41", source_page_uid="p1",
        target_identifiers=["X"], target_page_uids=[], comparison={},
        observation_id=None, provider="m", model="m", prompt_version="4.0.0",
        response_schema_version="4.0.0", duplicate_of_finding_id=None,
        duplicate_group_key=None,
    )
    return db, p1, p2, v1


def _items(*rows):
    return [
        {"finding_kind": kind, "finding_id": finding_id, "expected_revision": revision}
        for kind, finding_id, revision in rows
    ]


def _row(db, table: str, id_col: str, finding_id: int):
    return db.conn.execute(
        f"SELECT * FROM {table} WHERE {id_col} = ?", (finding_id,)
    ).fetchone()


def test_batch_applies_mixed_kinds_with_independent_history(tmp_path):
    db, p1, p2, v1 = _seed_db(tmp_path / "data")
    try:
        result = apply_review_batch(
            db,
            run_id=RUN_ID,
            new_status="rejected",
            items=_items(
                (REVIEW_KIND_PHASE3, p1, 0),
                (REVIEW_KIND_PHASE3, p2, 0),
                (REVIEW_KIND_VISUAL, v1, 0),
            ),
            note="Sameiginleg skýring",
            reviewed_by="Tester",
        )
        assert result["requested"] == 3
        assert result["changed"] == 3
        assert result["unchanged"] == 0
        for kind, finding_id, table, id_col in (
            (REVIEW_KIND_PHASE3, p1, "findings", "finding_id"),
            (REVIEW_KIND_PHASE3, p2, "findings", "finding_id"),
            (REVIEW_KIND_VISUAL, v1, "visual_findings", "visual_finding_id"),
        ):
            row = _row(db, table, id_col, finding_id)
            assert row["review_status"] == "rejected"
            assert row["review_note"] == "Sameiginleg skýring"
            assert int(row["review_revision"]) == 1
            events = list_review_events(db, RUN_ID, kind, finding_id)
            assert len(events) == 1
            assert events[0]["previous_status"] == "unreviewed"
            assert events[0]["new_status"] == "rejected"
            assert events[0]["note"] == "Sameiginleg skýring"
            assert events[0]["resulting_revision"] == 1
        assert result["outcomes"][0]["changed"] is True
    finally:
        db.close()


def test_batch_preserves_each_note_when_no_shared_note_is_given(tmp_path):
    db, p1, p2, _ = _seed_db(tmp_path / "data")
    try:
        apply_review(
            db, run_id=RUN_ID, finding_kind=REVIEW_KIND_PHASE3, finding_id=p1,
            new_status="accepted", note="fyrri skýring A", reviewed_by="Tester",
        )
        apply_review(
            db, run_id=RUN_ID, finding_kind=REVIEW_KIND_PHASE3, finding_id=p2,
            new_status="deferred", note="fyrri skýring B", reviewed_by="Tester",
        )
        result = apply_review_batch(
            db,
            run_id=RUN_ID,
            new_status="resolved",
            items=_items(
                (REVIEW_KIND_PHASE3, p1, 1),
                (REVIEW_KIND_PHASE3, p2, 1),
            ),
            note=None,
            reviewed_by="Tester",
        )
        assert result["changed"] == 2
        assert _row(db, "findings", "finding_id", p1)["review_note"] == "fyrri skýring A"
        assert _row(db, "findings", "finding_id", p2)["review_note"] == "fyrri skýring B"
        assert _row(db, "findings", "finding_id", p1)["review_status"] == "resolved"
        assert _row(db, "findings", "finding_id", p2)["review_status"] == "resolved"
    finally:
        db.close()


def test_batch_is_atomic_when_one_revision_is_stale(tmp_path):
    db, p1, p2, _ = _seed_db(tmp_path / "data")
    try:
        apply_review(
            db, run_id=RUN_ID, finding_kind=REVIEW_KIND_PHASE3, finding_id=p1,
            new_status="accepted", note="fyrst", reviewed_by="Tester",
        )
        with pytest.raises(ReviewConflictError):
            apply_review_batch(
                db,
                run_id=RUN_ID,
                new_status="rejected",
                items=_items(
                    (REVIEW_KIND_PHASE3, p1, 1),
                    (REVIEW_KIND_PHASE3, p2, 5),
                ),
                note="lotan",
                reviewed_by="Tester",
            )
        # The first item must have been rolled back with the rest.
        first = _row(db, "findings", "finding_id", p1)
        second = _row(db, "findings", "finding_id", p2)
        assert first["review_status"] == "accepted"
        assert first["review_note"] == "fyrst"
        assert int(first["review_revision"]) == 1
        assert second["review_status"] == "unreviewed"
        assert int(second["review_revision"]) == 0
        assert len(list_review_events(db, RUN_ID, REVIEW_KIND_PHASE3, p1)) == 1
        assert len(list_review_events(db, RUN_ID, REVIEW_KIND_PHASE3, p2)) == 0
    finally:
        db.close()


def test_batch_noop_and_retry_do_not_duplicate_writes(tmp_path):
    db, p1, p2, _ = _seed_db(tmp_path / "data")
    try:
        first = apply_review_batch(
            db, run_id=RUN_ID, new_status="rejected",
            items=_items((REVIEW_KIND_PHASE3, p1, 0), (REVIEW_KIND_PHASE3, p2, 0)),
            note="lotan", reviewed_by="Tester",
        )
        assert first["changed"] == 2
        second = apply_review_batch(
            db, run_id=RUN_ID, new_status="rejected",
            items=_items((REVIEW_KIND_PHASE3, p1, 1), (REVIEW_KIND_PHASE3, p2, 1)),
            note="lotan", reviewed_by="Tester",
        )
        assert second["changed"] == 0
        assert second["unchanged"] == 2
        assert [o["changed"] for o in second["outcomes"]] == [False, False]
        assert int(_row(db, "findings", "finding_id", p1)["review_revision"]) == 1
        assert len(list_review_events(db, RUN_ID, REVIEW_KIND_PHASE3, p1)) == 1
    finally:
        db.close()


def test_batch_rejects_empty_duplicate_cross_run_and_bad_status(tmp_path):
    db, p1, _, _ = _seed_db(tmp_path / "data")
    try:
        with pytest.raises(ReviewValidationError):
            apply_review_batch(
                db, run_id=RUN_ID, new_status="rejected", items=[],
                note=None, reviewed_by="Tester",
            )
        with pytest.raises(ReviewValidationError):
            apply_review_batch(
                db, run_id=RUN_ID, new_status="rejected",
                items=_items(
                    (REVIEW_KIND_PHASE3, p1, 0),
                    (REVIEW_KIND_PHASE3, p1, 0),
                ),
                note=None, reviewed_by="Tester",
            )
        with pytest.raises(ReviewValidationError):
            apply_review_batch(
                db, run_id=RUN_ID, new_status="bogus",
                items=_items((REVIEW_KIND_PHASE3, p1, 0)),
                note=None, reviewed_by="Tester",
            )
        with pytest.raises(ReviewNotFoundError):
            apply_review_batch(
                db, run_id="other-run", new_status="rejected",
                items=_items((REVIEW_KIND_PHASE3, p1, 0)),
                note=None, reviewed_by="Tester",
            )
        assert int(_row(db, "findings", "finding_id", p1)["review_revision"]) == 0
    finally:
        db.close()


@pytest.mark.parametrize("count", [10, 100, 250])
def test_batch_large_selections_are_bounded_and_write_once(tmp_path, count):
    db, p1, p2, v1 = _seed_db(tmp_path / "data")
    try:
        store = FindingsStore(db)
        ids = [p1, p2]
        for index in range(count - 2):
            finding_id, _ = store.upsert_finding(
                RUN_ID, "d1", "3.0.0", _candidate(("large", str(index)))
            )
            ids.append(finding_id)
        items = _items(*[(REVIEW_KIND_PHASE3, finding_id, 0) for finding_id in ids])
        result = apply_review_batch(
            db,
            run_id=RUN_ID,
            new_status="accepted",
            items=items,
            note="lotuprófun",
            reviewed_by="Tester",
        )
        assert result["requested"] == count
        assert result["changed"] == count
        assert len(list_review_events(db, RUN_ID, REVIEW_KIND_PHASE3, ids[0])) == 1
        assert len(list_review_events(db, RUN_ID, REVIEW_KIND_PHASE3, ids[-1])) == 1
        retry = apply_review_batch(
            db,
            run_id=RUN_ID,
            new_status="accepted",
            items=_items(*[(REVIEW_KIND_PHASE3, finding_id, 1) for finding_id in ids]),
            note="lotuprófun",
            reviewed_by="Tester",
        )
        assert retry["changed"] == 0
        assert retry["unchanged"] == count
        assert int(_row(db, "findings", "finding_id", ids[-1])["review_revision"]) == 1
    finally:
        db.close()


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


def test_bridge_bulk_command_applies_and_audits(tmp_path):
    data_dir = tmp_path / "data"
    db, p1, p2, v1 = _seed_db(data_dir)
    db.close()
    request = tmp_path / "request.json"
    request.write_text(
        json.dumps(
            {
                "items": [
                    {"kind": REVIEW_KIND_PHASE3, "finding_id": p1, "expected_revision": 0},
                    {"kind": REVIEW_KIND_PHASE3, "finding_id": p2, "expected_revision": 0},
                    {"kind": REVIEW_KIND_VISUAL, "finding_id": v1, "expected_revision": 0},
                ]
            }
        ),
        encoding="utf-8",
    )
    out = _run_bridge(
        "review-findings-bulk", "--data-dir", str(data_dir), "--run-id", RUN_ID,
        "--status", "rejected", "--note", "lotuskýring",
        "--request-file", str(request),
    )
    assert out["ok"] is True, out
    data = out["data"]
    assert data["requested"] == 3
    assert data["changed"] == 3
    assert data["unchanged"] == 0
    assert data["reviewed_by"]

    hist = _run_bridge(
        "review-history", "--data-dir", str(data_dir), "--run-id", RUN_ID,
        "--kind", "visual", "--finding-id", str(v1),
    )
    assert hist["ok"] is True
    assert hist["data"]["event_count"] == 1
    assert hist["data"]["events"][0]["new_status"] == "rejected"
    assert hist["data"]["events"][0]["note"] == "lotuskýring"


def test_bridge_bulk_refuses_stale_and_missing_request(tmp_path):
    data_dir = tmp_path / "data"
    db, p1, _, _ = _seed_db(data_dir)
    db.close()
    request = tmp_path / "request.json"
    request.write_text(
        json.dumps({"items": [{"kind": REVIEW_KIND_PHASE3, "finding_id": p1, "expected_revision": 9}]}),
        encoding="utf-8",
    )
    out = _run_bridge(
        "review-findings-bulk", "--data-dir", str(data_dir), "--run-id", RUN_ID,
        "--status", "rejected", "--request-file", str(request),
    )
    assert out["ok"] is False
    assert out["error_kind"] == "review_conflict"

    missing = _run_bridge(
        "review-findings-bulk", "--data-dir", str(data_dir), "--run-id", RUN_ID,
        "--status", "rejected", "--request-file", str(tmp_path / "missing.json"),
    )
    assert missing["ok"] is False
    assert "beiðniskrá" in missing["error"]
