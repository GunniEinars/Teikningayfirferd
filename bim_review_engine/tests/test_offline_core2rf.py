"""Offline Core 2R-F: fresh-run transition, honest status, materialization lifecycle.

All scenarios are synthetic and disposable. No provider, network, installed data
or real drawing content is used.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import fitz
import pytest

from bim_engine.config import Config
from bim_engine.controller import (
    ManifestChangedError,
    ProcessingController,
)
from bim_engine.report_pdf import ReportOptions, build_review_report_pdf
from bim_engine.review_contract import build_review_contract
from bim_engine.storage import Database
from bim_engine.v2_finding_materialization import (
    materialize_candidate_findings,
)
from bim_engine.v2_evidence_materialization import materialized_visual_run_id
from bim_engine.visual_store import VisualStore
from tests._offline_core1r_fixture import (
    FakeOcrEngine,
    build_tagged_column_pdf,
    run_ocr_pdf_run,
)


def _pdf_text(path: Path) -> str:
    doc = fitz.open(str(path))
    try:
        return "\n".join(doc[i].get_text() for i in range(doc.page_count))
    finally:
        doc.close()


def _tagged_pair(tmp_path: Path):
    pdfs = {
        "a.pdf": lambda p: build_tagged_column_pdf(
            p, number="21031-TC-902-20000-1-00-A41", size=500
        ),
        "b.pdf": lambda p: build_tagged_column_pdf(
            p, number="21031-TC-902-20000-1-00-A42", size=550
        ),
    }

    def engine_for(_rel, _builder):
        return FakeOcrEngine(number="", absolute_lines=())

    return run_ocr_pdf_run(tmp_path, pdfs, engine_for=engine_for)


def _tagged_six(tmp_path: Path):
    pdfs = {}
    for index in range(6):
        number = f"21031-TC-902-20000-1-00-A{40 + index}"
        size = 500 + index * 5
        pdfs[f"sheet-{index:02d}.pdf"] = (
            lambda p, number=number, size=size: build_tagged_column_pdf(
                p, number=number, size=size
            )
        )

    def engine_for(_rel, _builder):
        return FakeOcrEngine(number="", absolute_lines=())

    return run_ocr_pdf_run(tmp_path, pdfs, engine_for=engine_for)


def _first_finding(db: Database, run_id: str) -> int:
    row = db.conn.execute(
        "SELECT visual_finding_id FROM visual_findings WHERE run_id = ? "
        "ORDER BY visual_finding_id LIMIT 1",
        (run_id,),
    ).fetchone()
    assert row is not None, "fixture must produce a finding"
    return int(row["visual_finding_id"])


# ---------------------------------------------------------------------------
# B1 - manifest reconciliation and the fresh-run transition
# ---------------------------------------------------------------------------


def test_manifest_state_distinguishes_current_changed_missing_and_unavailable(
    tmp_path: Path,
):
    source = tmp_path / "src"
    source.mkdir()
    build_tagged_column_pdf(
        source / "a.pdf", number="21031-TC-902-20000-1-00-A41", size=500
    )
    build_tagged_column_pdf(
        source / "b.pdf", number="21031-TC-902-20000-1-00-A42", size=550
    )
    cfg = Config(data_dir=tmp_path / "data", source_root=source)
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    try:
        controller = ProcessingController(db, cfg)
        run_id = controller.create_run(source)
        status = controller.status(run_id)
        assert status["total_files"] == 2
        assert int(status["total_bytes"]) > 0
        current = controller.manifest_state(run_id)
        assert current.status == "current"
        assert current.current is True
        assert current.refresh_required is False
        assert current.can_start_fresh is True

        # Same-path content replacement: a deliberate fresh review is allowed,
        # but resume must still refuse the changed manifest.
        build_tagged_column_pdf(
            source / "a.pdf", number="21031-TC-902-20000-1-00-A41", size=560
        )
        changed = controller.manifest_state(run_id)
        assert changed.status == "changed"
        assert changed.current is False
        assert changed.refresh_required is True
        assert changed.can_start_fresh is True
        assert "a.pdf" in changed.changed_files
        with pytest.raises(ManifestChangedError):
            controller.resume(run_id)

        old_manifest = db.manifest(run_id)
        fresh_run_id = controller.create_run(source)
        assert fresh_run_id != run_id
        assert db.get_run(run_id) is not None, "the historical run is preserved"
        assert db.manifest(run_id) == old_manifest, "old provenance is immutable"
        assert db.manifest(fresh_run_id) != old_manifest
        assert controller.manifest_state(fresh_run_id).status == "current"

        outcome = controller.resume(fresh_run_id)
        assert outcome.run_id == fresh_run_id
        assert outcome.complete is True

        # A removed source is a truthful failure, not a silent new collection.
        (source / "b.pdf").rename(source / "b.pdf.gone")
        assert controller.manifest_state(fresh_run_id).status == "missing"

        # An inaccessible root is unavailability, never proof of change.
        moved = tmp_path / "src-moved"
        source.rename(moved)
        unavailable = controller.manifest_state(fresh_run_id)
        assert unavailable.status == "unavailable"
        assert unavailable.current is False
        assert unavailable.refresh_required is False
        assert unavailable.can_start_fresh is False
    finally:
        db.close()


def test_bridge_run_source_status_is_read_only_and_reports_change(tmp_path: Path):
    source = tmp_path / "src"
    source.mkdir()
    build_tagged_column_pdf(
        source / "a.pdf", number="21031-TC-902-20000-1-00-A41", size=500
    )
    cfg = Config(data_dir=tmp_path / "data", source_root=source)
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    try:
        run_id = ProcessingController(db, cfg).create_run(source)
    finally:
        db.close()
    bridge = Path(__file__).resolve().parents[2] / "desktop" / "bridge" / "bim_bridge.py"
    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2] / "bim_review_engine")
    proc = subprocess.run(
        [
            sys.executable,
            str(bridge),
            "run-source-status",
            "--data-dir",
            str(cfg.data_dir),
            "--run-id",
            run_id,
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    lines = (proc.stdout or "").strip().splitlines()
    assert lines, proc.stderr
    payload = json.loads(lines[-1])
    assert payload["ok"] is True, payload
    assert payload["data"]["status"] == "current"
    assert payload["data"]["can_start_fresh"] is True

    build_tagged_column_pdf(
        source / "a.pdf", number="21031-TC-902-20000-1-00-A41", size=560
    )
    proc = subprocess.run(
        [
            sys.executable,
            str(bridge),
            "run-source-status",
            "--data-dir",
            str(cfg.data_dir),
            "--run-id",
            run_id,
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    lines = (proc.stdout or "").strip().splitlines()
    payload = json.loads(lines[-1])
    assert payload["ok"] is True, payload
    assert payload["data"]["status"] == "changed"
    assert payload["data"]["refresh_required"] is True
    assert "a.pdf" in payload["data"]["changed_files"]


# ---------------------------------------------------------------------------
# B2 - V2 execution failure across PDF surfaces
# ---------------------------------------------------------------------------


def test_failed_v2_is_not_reported_as_completed_in_detailed_or_management_pdf(
    tmp_path: Path, monkeypatch
):
    db, cfg, run_id, _mapping, _dispatcher, _outcome, _detection = _tagged_pair(
        tmp_path
    )
    db.close()
    monkeypatch.setenv("BIM_V2_DEV", "1")
    monkeypatch.setenv("BIM_V2_SYNTHETIC_ROOTS", str(tmp_path))
    from bim_engine import orchestrator
    from bim_engine.v2_dev_runtime import run_v2_dev_analysis

    def _boom(*_a, **_k):
        raise RuntimeError("induced 2R-F V2 failure")

    db = Database(cfg.db_path)
    try:
        monkeypatch.setattr(orchestrator, "execute_specialists", _boom)
        with pytest.raises(RuntimeError, match="induced"):
            run_v2_dev_analysis(
                db, cfg, run_id, provider=None, render=False, max_workers=8,
                localized_escalation=False, persist_findings=True,
            )
    finally:
        db.close()

    db = Database(cfg.db_path)
    try:
        contract = build_review_contract(db, run_id)
        v2 = contract["analysis_mode"]["v2"]
        assert v2["execution_status"] == "failed"
        assert v2["engineering_complete"] is False
        assert "induced" in str(v2.get("failure_reason") or "")

        detailed = tmp_path / "failed-detailed.pdf"
        management = tmp_path / "failed-management.pdf"
        build_review_report_pdf(
            db, run_id,
            options=ReportOptions(
                scope="all", report_kind="detailed", include_evidence=False
            ),
            output_path=detailed,
        )
        build_review_report_pdf(
            db, run_id,
            options=ReportOptions(
                scope="all", report_kind="management", include_evidence=False
            ),
            output_path=management,
        )
        detail_text = _pdf_text(detailed)
        management_text = _pdf_text(management)
        assert "V2 VERKFRÆÐILEG KEYRSLA MISTÓKST" in detail_text
        assert "induced 2R-F V2 failure" in detail_text
        # The extraction stage may legitimately be complete; the detailed
        # status rows must not present that as the final full-review outcome.
        assert "Greiningarstaða\nLokið" not in detail_text
        assert "Tölvuvinnsla\nLokið" not in detail_text
        assert "Framkvæmdarstaða\nLokið" not in management_text
        assert "Mistókst" in detail_text
        assert "Mistókst" in management_text
    finally:
        db.close()


@pytest.mark.parametrize(
    ("v2", "engineering_complete", "expected"),
    [
        (
            {"execution_status": "completed", "durable_status": "completed"},
            True,
            "completed",
        ),
        (
            {"execution_status": "completed", "durable_status": "insufficient"},
            False,
            "completed_with_limits",
        ),
        (
            {"execution_status": "failed", "durable_status": "error"},
            False,
            "failed",
        ),
        (
            {"execution_status": "stopped", "durable_status": "stopped"},
            False,
            "stopped",
        ),
        (
            {"execution_status": "running", "durable_status": "interrupted"},
            False,
            "interrupted",
        ),
        (
            {"execution_status": "paused", "durable_status": "paused"},
            False,
            "paused",
        ),
        (
            {"execution_status": "running", "durable_status": "running"},
            False,
            "running",
        ),
    ],
)
def test_shared_execution_status_precedence(v2, engineering_complete, expected):
    from bim_engine.report_pdf import _execution_status_projection

    projection = _execution_status_projection(
        {
            "analysis_mode": {"mode": "v2_engineering", "v2": v2},
            "inventory": {"reconciliation": {"engineering_complete": engineering_complete}},
            "analysis_coverage": {"overall_status": "fully_analyzed"},
        },
        {"status": "completed"},
        {"status": "completed"},
    )
    # The extraction run is always `completed` here: a failure must still win.
    assert projection["execution_status"] == expected


@pytest.mark.parametrize(
    ("raw_status", "expected"),
    [
        ("completed", "completed"),
        ("failed", "failed"),
        ("stopped", "stopped"),
        ("interrupted", "interrupted"),
        ("paused", "paused"),
        ("running", "running"),
        ("pending", "incomplete"),
    ],
)
def test_shared_execution_status_distinguishes_plain_run_states(
    raw_status, expected
):
    from bim_engine.report_pdf import _execution_status_projection

    projection = _execution_status_projection(
        {"analysis_mode": {}, "analysis_coverage": {}},
        {"status": raw_status},
        {"status": raw_status},
    )
    assert projection["execution_status"] == expected


# ---------------------------------------------------------------------------
# B3 - canonical materialization lifecycle
# ---------------------------------------------------------------------------


def test_finding_materialization_finalizes_its_visual_run_and_is_idempotent(
    tmp_path: Path, monkeypatch
):
    from tests.test_v2_comparison_pipeline import _execute, _level, _seed_pair

    db, run_id, _mapping, graph = _seed_pair(
        tmp_path,
        a_levels=[
            _level("+59.75_TS50"),
            _level("+60.00_TS60", 300.0, 360.0),
        ],
        b_levels=[
            _level("+59.75_TS50", 900.0, 800.0),
            _level("+60.10_TS60", 900.0, 860.0),
        ],
    )
    execution = _execute(db, run_id, graph)[2]
    candidates = execution.synthesis.candidates
    assert candidates, "the deterministic fixture must produce a candidate"
    vrid = materialized_visual_run_id(run_id)
    try:
        report = materialize_candidate_findings(
            db, run_id, candidates, provider="deterministic", model=None,
            prompt_version="test", response_schema_version="test",
        )
        row = db.conn.execute(
            "SELECT * FROM visual_runs WHERE visual_run_id = ?", (vrid,)
        ).fetchone()
        assert row is not None
        assert row["phase"] == "v2_canonical_materialization"
        assert row["status"] == "completed"
        assert row["completed_at"] is not None
        assert report.inserted == 1
        finding_count = db.conn.execute(
            "SELECT COUNT(*) FROM visual_findings WHERE run_id = ?", (run_id,)
        ).fetchone()[0]
        assert finding_count == 1

        # Replay: same owned run, same finding, terminal state preserved.
        replay = materialize_candidate_findings(
            db, run_id, candidates, provider="deterministic", model=None,
            prompt_version="test", response_schema_version="test",
        )
        assert replay.visual_run_id == vrid
        assert replay.inserted == 0
        assert replay.updated == 1
        assert db.conn.execute(
            "SELECT COUNT(*) FROM visual_findings WHERE run_id = ?", (run_id,)
        ).fetchone()[0] == finding_count
        assert db.conn.execute(
            "SELECT COUNT(*) FROM visual_runs WHERE run_id = ?", (run_id,)
        ).fetchone()[0] == 1

        # A forced failure must mark the owned run failed, not completed.
        real_upsert = VisualStore.upsert_visual_finding

        def _fail(*_a, **_k):
            raise RuntimeError("induced materialization failure")

        monkeypatch.setattr(VisualStore, "upsert_visual_finding", _fail)
        with pytest.raises(RuntimeError, match="induced materialization failure"):
            materialize_candidate_findings(
                db, run_id, candidates, provider="deterministic", model=None,
                prompt_version="test", response_schema_version="test",
            )
        monkeypatch.setattr(VisualStore, "upsert_visual_finding", real_upsert)
        failed = db.conn.execute(
            "SELECT * FROM visual_runs WHERE visual_run_id = ?", (vrid,)
        ).fetchone()
        assert failed["status"] == "failed"
        assert failed["completed_at"] is None

        # Recovery from a hard-kill marker (`running`) and from `failed` reuses
        # the same run id and never duplicates the finding.
        for marker in ("running", "failed"):
            db.conn.execute(
                "UPDATE visual_runs SET status = ?, completed_at = NULL "
                "WHERE visual_run_id = ?",
                (marker, vrid),
            )
            db.conn.commit()
            recovered = materialize_candidate_findings(
                db, run_id, candidates, provider="deterministic", model=None,
                prompt_version="test", response_schema_version="test",
            )
            assert recovered.visual_run_id == vrid
            row = db.conn.execute(
                "SELECT * FROM visual_runs WHERE visual_run_id = ?", (vrid,)
            ).fetchone()
            assert row["status"] == "completed"
            assert row["completed_at"] is not None
            assert db.conn.execute(
                "SELECT COUNT(*) FROM visual_findings WHERE run_id = ?", (run_id,)
            ).fetchone()[0] == finding_count
    finally:
        db.close()


def test_real_v2_pass_leaves_no_running_materialization_row(
    tmp_path: Path, monkeypatch
):
    db, cfg, run_id, _mapping, _dispatcher, _outcome, _detection = _tagged_six(
        tmp_path
    )
    db.close()
    monkeypatch.setenv("BIM_V2_DEV", "1")
    monkeypatch.setenv("BIM_V2_SYNTHETIC_ROOTS", str(tmp_path))
    from bim_engine.v2_dev_runtime import run_v2_dev_analysis

    db = Database(cfg.db_path)
    try:
        run_v2_dev_analysis(
            db, cfg, run_id, provider=None, render=False, max_workers=8,
            localized_escalation=False, persist_findings=True,
        )
        rows = db.conn.execute(
            "SELECT * FROM visual_runs WHERE run_id = ? "
            "AND phase = 'v2_canonical_materialization'",
            (run_id,),
        ).fetchall()
        assert len(rows) == 1, "one canonical materialization run per V2 pass"
        assert rows[0]["status"] == "completed"
        assert rows[0]["completed_at"] is not None
        running = db.conn.execute(
            "SELECT COUNT(*) FROM visual_runs WHERE run_id = ? "
            "AND phase = 'v2_canonical_materialization' AND status = 'running'",
            (run_id,),
        ).fetchone()[0]
        assert running == 0
        findings = db.conn.execute(
            "SELECT COUNT(*) FROM visual_findings WHERE run_id = ?", (run_id,)
        ).fetchone()[0]
        assert findings > 0, "the real V2 fixture must materialize findings"
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Unavailable source verification
# ---------------------------------------------------------------------------


def test_unavailable_source_withholds_current_confirmation_and_warns(
    tmp_path: Path
):
    db, cfg, run_id, _mapping, _dispatcher, _outcome, _detection = _tagged_pair(
        tmp_path
    )
    try:
        finding_id = _first_finding(db, run_id)
        VisualStore(db).set_visual_finding_review(
            finding_id, "accepted", note="2R-F review before unavailability",
            reviewed_by="QA",
        )
        before = build_review_contract(db, run_id)
        assert before["source_freshness"]["current"] is True
        assert before["counts"]["confirmed_current"] >= 1
        accepted_before = next(
            f for f in before["findings"]
            if int(f.get("visual_finding_id") or f.get("finding_id") or -1)
            == finding_id
            or int(f.get("finding_id") or -1) == finding_id
        )
        assert accepted_before["review_status"] == "accepted"

        source = tmp_path / "src"
        moved = tmp_path / "src-moved"
        source.rename(moved)

        unavailable = build_review_contract(db, run_id)
        freshness = unavailable["source_freshness"]
        assert freshness["status"] == "unavailable"
        assert freshness["current"] is False
        assert freshness["stale"] is False
        assert freshness["verification_limited"] is True
        assert unavailable["counts"]["confirmed_current"] == 0
        assert unavailable["counts"]["verification_limited"] >= 1
        affected = next(
            f for f in unavailable["findings"]
            if int(f.get("visual_finding_id") or f.get("finding_id") or -1)
            == finding_id
        )
        assert affected["review_status"] == "accepted"
        assert affected["review_note"] == "2R-F review before unavailability"
        assert affected["machine_stale"] is False, "unavailability is not a change"
        assert affected["current_confirmation"] is False

        for kind in ("detailed", "management"):
            out = tmp_path / f"unavailable-{kind}.pdf"
            report = build_review_report_pdf(
                db, run_id,
                options=ReportOptions(
                    scope="all", report_kind=kind, include_evidence=False
                ),
                output_path=out,
            )
            assert report.warnings, "the PDF result must expose the limitation"
            assert any(
                "sannreyna" in warning or "sannreyning" in warning
                for warning in report.warnings
            )
            text = _pdf_text(out)
            assert "UPPRUNAGÖGN EKKI STAÐFEST" in text
            assert (
                "ekki aðgengileg" in text
                or "sannreyna" in text
                or "sannreyning" in text
            )
            if kind == "detailed":
                assert "2R-F review before unavailability" in text

        moved.rename(source)
        restored = build_review_contract(db, run_id)
        assert restored["source_freshness"]["current"] is True
        assert restored["counts"]["confirmed_current"] >= 1
        restored_finding = next(
            f for f in restored["findings"]
            if int(f.get("visual_finding_id") or f.get("finding_id") or -1)
            == finding_id
        )
        assert restored_finding["review_status"] == "accepted"
        assert restored_finding["review_note"] == "2R-F review before unavailability"
        assert restored_finding.get("current_confirmation") is not False

        # Genuine content change remains stale until a proper fresh analysis.
        build_tagged_column_pdf(
            source / "a.pdf", number="21031-TC-902-20000-1-00-A41", size=560
        )
        changed = build_review_contract(db, run_id)
        assert changed["source_freshness"]["stale"] is True
        assert changed["counts"]["confirmed_current"] == 0
        changed_finding = next(
            f for f in changed["findings"]
            if int(f.get("visual_finding_id") or f.get("finding_id") or -1)
            == finding_id
        )
        assert changed_finding["machine_stale"] is True
        assert changed_finding["review_status"] == "accepted"
        assert changed_finding["review_note"] == "2R-F review before unavailability"
    finally:
        db.close()
