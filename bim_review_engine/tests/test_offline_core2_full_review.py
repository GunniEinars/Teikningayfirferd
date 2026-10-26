"""Offline Core 2 — canonical full offline review through the bridge (isolated).

These tests exercise the same bridge child process the Rust shell starts:

``pipeline --offline-full-review --offline-ocr`` for extract/index/detect and the
V2 visual pass, with a disposable synthetic data root. They assert that explicit
typed configuration enables V1 native/OCR-assisted evidence and the existing V2
engineering layer, that a resume reuses completed work, and that the contract and
PDF report agree on partial coverage. No provider is configured or required.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import fitz
import pytest

from bim_engine.review_contract import build_review_contract
from bim_engine.storage import Database
from bim_engine.v2_analysis_mode import recorded_analysis_mode
from tests._offline_core1r_fixture import (
    FakeOcrEngine,
    build_tagged_column_pdf,
    run_ocr_pdf_run,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
BRIDGE = REPO_ROOT / "desktop" / "bridge" / "bim_bridge.py"


def _bridge(data_dir: Path, *args: str, dev: bool = True) -> dict:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT / "bim_review_engine")
    if dev:
        env["BIM_V2_DEV"] = "1"
        env["BIM_V2_SYNTHETIC_ROOTS"] = str(data_dir.parent)
    else:
        env.pop("BIM_V2_DEV", None)
        env.pop("BIM_V2_SYNTHETIC_ROOTS", None)
    proc = subprocess.run(
        [sys.executable, str(BRIDGE), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
    )
    lines = (proc.stdout or "").strip().splitlines()
    assert lines, f"no bridge output; rc={proc.returncode}; stderr={proc.stderr!r}"
    return json.loads(lines[-1])


def _pipeline(data_dir: Path, run_id: str, step: str, *extra: str) -> dict:
    out = _bridge(
        data_dir,
        "pipeline", "--data-dir", str(data_dir), "--run-id", run_id,
        "--step", step, "--offline-full-review", "--offline-ocr", *extra,
    )
    assert out["ok"] is True, out
    return out["data"]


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


def test_full_review_runs_v1_and_v2_and_reports_partial_truthfully(tmp_path):
    db, cfg, run_id, mapping, _dispatcher, _outcome, detection = _tagged_pair(tmp_path)
    try:
        assert detection.native_dimension_comparison["status"] == "completed"
        assert detection.native_dimension_comparison["different_comparisons"] == 2
        db.close()

        # A resume detect reuses the completed pass when the index digest and
        # rule-set version match; it must not re-evaluate every V1 rule.
        detect = _pipeline(cfg.data_dir, run_id, "detect", "--resume")
        assert detect["reused"] is True, detect

        visual = _pipeline(
            cfg.data_dir, run_id, "visual", "--analysis-mode", "v2_engineering",
            "--phase", "full", "--v2-localized-escalation",
        )
        assert visual["provider_requests"] == 0
        assert visual["provider_live"] is False

        db = Database(cfg.db_path)
        try:
            record = recorded_analysis_mode(db, run_id)
            assert record is not None, "the V2 mode must be durably recorded"
            assert record["mode"] == "v2_engineering"

            contract = build_review_contract(db, run_id)
            assert contract["analysis_mode"]["mode"] == "v2_engineering"
            assert contract["analysis_mode"]["v2"]["provider_live"] is False
            findings = contract["findings"]
            assert len(findings) == 2, findings
            assert all(f["producer"] == "v1_native" for f in findings)
            assert all(f["machine_stale"] is False for f in findings)
            # Both selected occurrences are traceable to the finding evidence.
            for finding in findings:
                assert len(finding["input_occurrences"]) == 2
            # V2 runs and is durable, but its unresolved mandatory questions mean
            # the review is partial — never a clean completed engineering result.
            assert contract["analysis_mode"]["v2"]["unresolved_mandatory"] >= 1
            reconciliation = contract["inventory"]["reconciliation"]
            assert reconciliation["selected_occurrences"] == 2
            assert reconciliation["v1_complete"] is True
            assert reconciliation["v2_complete"] is False
            assert reconciliation["engineering_complete"] is False
            assert reconciliation["complete"] is False
            assert reconciliation["processing_complete"] is True
            assert reconciliation["outstanding_work"] >= 1

            # The report is built from the same contract; it states the same
            # current/partial coverage and does not claim a complete review.
            from bim_engine.report_pdf import ReportOptions, build_review_report_pdf

            out = tmp_path / "full-review.pdf"
            build_review_report_pdf(
                db, run_id, options=ReportOptions(scope="all"), output_path=out
            )
            text = _pdf_text(out)
            assert "Þekja" in text or "þekja" in text
        finally:
            db.close()
    finally:
        try:
            db.close()
        except Exception:
            pass


def test_v2_default_concurrency_8_has_no_sqlite_thread_violation(tmp_path):
    """Core 2R D-1: the real bridge V2 path at the desktop default concurrency.

    The worker threads must never touch the main thread's SQLite connection. The
    regression is reproduced only when more than one requirement is pending, so
    this fixture has two drawing pages and asserts more than one completed task.
    """
    db, cfg, run_id, _mapping, _dispatcher, _outcome, _detection = _tagged_pair(tmp_path)
    db.close()

    visual = _pipeline(
        cfg.data_dir, run_id, "visual", "--analysis-mode", "v2_engineering",
        "--v2-localized-escalation", "--phase", "full", "--max-concurrency", "8",
    )
    assert visual["provider_requests"] == 0
    assert visual["execution_status"] in ("completed", "insufficient")
    counts = visual["durable_counts"]
    assert counts["completed"] >= 2, counts
    assert counts["running"] == 0 and counts["pending"] == 0, counts
    assert counts["failed"] == 0, counts

    db = Database(cfg.db_path)
    try:
        # Persisted results are terminal and unique (no retry duplication).
        assert db.conn.execute(
            "SELECT COUNT(*) FROM v2_requirement_results "
            "WHERE run_id = ? AND status = 'running'",
            (run_id,),
        ).fetchone()[0] == 0
        dup = db.conn.execute(
            "SELECT COUNT(*) FROM ("
            "SELECT requirement_id FROM v2_requirement_results "
            "WHERE run_id = ? GROUP BY requirement_id HAVING COUNT(*) > 1)",
            (run_id,),
        ).fetchone()[0]
        assert dup == 0
        dup_findings = db.conn.execute(
            "SELECT COUNT(*) FROM ("
            "SELECT fingerprint FROM visual_findings WHERE run_id = ? "
            "GROUP BY fingerprint HAVING COUNT(*) > 1)",
            (run_id,),
        ).fetchone()[0]
        assert dup_findings == 0
    finally:
        db.close()


def test_failed_v2_pass_is_durably_failed_with_its_open_questions(
    tmp_path, monkeypatch
):
    """Core 2R D-2/D-5: a failed V2 pass survives reload as failed, not "not started"."""
    db, cfg, run_id, _mapping, _dispatcher, _outcome, _detection = _tagged_pair(tmp_path)
    db.close()
    monkeypatch.setenv("BIM_V2_DEV", "1")
    monkeypatch.setenv("BIM_V2_SYNTHETIC_ROOTS", str(tmp_path))
    from bim_engine import orchestrator
    from bim_engine.v2_dev_runtime import run_v2_dev_analysis

    def _boom(*_a, **_k):
        raise RuntimeError("induced V2 orchestration failure")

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
        record = recorded_analysis_mode(db, run_id)
        assert record is not None
        assert record["execution_status"] == "failed"
        assert "induced" in str(record.get("failure_reason") or "")
        contract = build_review_contract(db, run_id)
        v2 = contract["analysis_mode"]["v2"]
        assert v2["execution_status"] == "failed"
        assert v2["engineering_complete"] is False
        assert v2["partial_coverage"] is True
        assert v2["durable_status"] == "error"
        assert "induced" in str(v2.get("failure_reason") or "")
        # The UI/PDF projection must not silently show a clean completed run.
        assert contract["inventory"]["reconciliation"]["engineering_complete"] is False
        assert contract["inventory"]["reconciliation"]["work_disposition"] is not None
    finally:
        db.close()


def test_changed_source_invalidates_current_confirmation_and_preserves_review(tmp_path):
    """Core 2R D-3: a changed source PDF cannot leave an old finding current."""
    db, cfg, run_id, mapping, _dispatcher, _outcome, _detection = _tagged_pair(tmp_path)
    db.close()
    _pipeline(
        cfg.data_dir, run_id, "visual", "--analysis-mode", "v2_engineering",
        "--phase", "full",
    )
    db = Database(cfg.db_path)
    try:
        from bim_engine.visual_store import VisualStore

        rows = db.conn.execute(
            "SELECT visual_finding_id FROM visual_findings WHERE run_id = ? "
            "ORDER BY visual_finding_id LIMIT 1",
            (run_id,),
        ).fetchall()
        assert rows, "the fixture must produce at least one finding"
        finding_id = int(rows[0]["visual_finding_id"])
        VisualStore(db).set_visual_finding_review(
            finding_id, "accepted", note="mannleg yfirferð fyrir breytingu",
            reviewed_by="QA",
        )
        before = build_review_contract(db, run_id)
        assert before["source_freshness"]["current"] is True
        assert before["counts"]["confirmed_current"] >= 1
    finally:
        db.close()

    # Replace the source content at the same path (500 -> 560). The file name,
    # size-class and timestamp are not the authority; the SHA-256 is.
    build_tagged_column_pdf(
        Path(cfg.source_root) / "a.pdf",
        number="21031-TC-902-20000-1-00-A41",
        size=560,
    )

    db = Database(cfg.db_path)
    try:
        after = build_review_contract(db, run_id)
        fresh = after["source_freshness"]
        assert fresh["current"] is False, fresh
        assert "a.pdf" in fresh["changed_files"], fresh
        assert after["counts"]["confirmed_current"] == 0
        stale = [
            f for f in after["findings"]
            if int(f["finding_id"]) == finding_id
            or f.get("visual_finding_id") == finding_id
        ]
        assert stale, "the accepted finding must remain in history"
        accepted = [f for f in after["findings"] if f.get("review_note") == "mannleg yfirferð fyrir breytingu"]
        assert accepted, "human review history must be preserved"
        assert all(f["machine_stale"] is True for f in accepted)
        assert all(f["review_status"] == "accepted" for f in accepted)
        assert after["analysis_mode"]["v2"]["engineering_complete"] is False

        from bim_engine.report_pdf import ReportOptions, build_review_report_pdf

        out = tmp_path / "changed-source.pdf"
        build_review_report_pdf(
            db, run_id, options=ReportOptions(scope="rejected"), output_path=out
        )
        text = _pdf_text(out)
        assert "UPPRUNAGÖGN BREYTT" in text or "VIÐVÖRUN" in text
    finally:
        db.close()


def test_resume_reuses_ocr_and_does_not_duplicate_work(tmp_path):
    db, cfg, run_id, mapping, dispatcher, _outcome, _detection = _tagged_pair(tmp_path)
    old_ocr_runs = len(db.conn.execute("SELECT 1 FROM ocr_runs WHERE analysis_run_id = ?", (run_id,)).fetchall())
    db.close()

    # Re-running index against unchanged evidence must reuse the persisted OCR
    # result (no new inference); the explicit full-review flags are still sent.
    _pipeline(cfg.data_dir, run_id, "index")
    db = Database(cfg.db_path)
    try:
        new_ocr_runs = len(db.conn.execute(
            "SELECT 1 FROM ocr_runs WHERE analysis_run_id = ?", (run_id,)
        ).fetchall())
        assert new_ocr_runs == old_ocr_runs
    finally:
        db.close()

    # Create the V2 run once, then resume it. The durable ledger must not add
    # duplicate comparisons/findings or occurrence/page rows.
    _pipeline(
        cfg.data_dir, run_id, "visual", "--analysis-mode", "v2_engineering",
        "--phase", "full",
    )
    db = Database(cfg.db_path)
    try:
        before = {
            "findings": db.conn.execute(
                "SELECT COUNT(*) FROM visual_findings WHERE run_id = ?", (run_id,)
            ).fetchone()[0],
            "comparisons": db.conn.execute(
                "SELECT COUNT(*) FROM visual_comparisons WHERE run_id = ?", (run_id,)
            ).fetchone()[0],
            "inputs": len(db.get_run_inputs(run_id)),
            "pages": len(db.get_run_input_pages_for_run(run_id)),
        }
    finally:
        db.close()

    _pipeline(
        cfg.data_dir, run_id, "visual", "--analysis-mode", "v2_engineering",
        "--phase", "full", "--resume",
    )
    db = Database(cfg.db_path)
    try:
        after = {
            "findings": db.conn.execute(
                "SELECT COUNT(*) FROM visual_findings WHERE run_id = ?", (run_id,)
            ).fetchone()[0],
            "comparisons": db.conn.execute(
                "SELECT COUNT(*) FROM visual_comparisons WHERE run_id = ?", (run_id,)
            ).fetchone()[0],
            "inputs": len(db.get_run_inputs(run_id)),
            "pages": len(db.get_run_input_pages_for_run(run_id)),
        }
        assert after == before
    finally:
        db.close()


def test_pause_then_resume_at_a_safe_boundary(tmp_path):
    db, cfg, run_id, _mapping, _dispatcher, _outcome, _detection = _tagged_pair(tmp_path)
    db.close()

    control = _bridge(
        cfg.data_dir, "visual-control", "--data-dir", str(cfg.data_dir),
        "--run-id", run_id, "--action", "pause",
    )
    assert control["ok"] is True, control

    paused = _pipeline(
        cfg.data_dir, run_id, "visual", "--analysis-mode", "v2_engineering",
        "--phase", "full",
    )
    assert paused["paused"] is True, paused
    assert paused["run_status"] == "paused"

    status = _bridge(
        cfg.data_dir, "visual-status", "--data-dir", str(cfg.data_dir),
        "--run-id", run_id,
    )["data"]
    assert status["status"] == "paused"
    assert status["progress"]["overall"]["percent"] < 100

    resumed = _pipeline(
        cfg.data_dir, run_id, "visual", "--analysis-mode", "v2_engineering",
        "--phase", "full", "--resume",
    )
    assert resumed["paused"] is False
    assert resumed["run_status"] in ("completed", "insufficient")


def test_ocr_status_is_local_and_never_requires_a_provider(tmp_path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    out = _bridge(
        data_dir,
        "ocr-status", "--data-dir", str(data_dir), "--offline-full-review",
    )
    assert out["ok"] is True, out
    status = out["data"]
    assert status["provider_required"] is False
    assert status["ocr_requested"] is True
    assert status["state"] in {"available", "unavailable", "disabled"}
    if status["available"]:
        assert status["models_verified"] is True
        assert status["backend_available"] is True
        assert status["frozen_build"] is False
