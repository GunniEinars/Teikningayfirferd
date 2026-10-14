"""Tests for coverage reporting (JSON + human) and reconciliation."""

from __future__ import annotations

import json

from bim_engine.reporting import build_coverage, export_reports, render_human
from tests._pdfgen import make_pdf, marker_text


def _run(controller_factory, tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    make_pdf(src / "a.pdf", [{"text": marker_text(1)}, {"text": marker_text(2)}])
    make_pdf(src / "b.pdf", [{}])
    controller, db, _ = controller_factory()
    outcome = controller.start_run(src)
    return controller, db, outcome


def test_coverage_counts_reconcile(controller_factory, tmp_path):
    _, db, outcome = _run(controller_factory, tmp_path)
    cov = build_coverage(db, outcome.run_id)
    p = cov["pages"]
    assert p["total"] == 3
    assert p["extracted"] + p["alternative_required"] + p["failed"] + p["incomplete"] == p["total"]
    assert cov["counts_reconcile"] is True
    assert cov["text_spans_total"] > 0
    assert cov["files"]["discovered_pdf"] == 2
    assert cov["run"]["source_root_hash"]


def test_human_report_contains_required_fields_and_disclaimer(controller_factory, tmp_path):
    _, db, outcome = _run(controller_factory, tmp_path)
    text = render_human(build_coverage(db, outcome.run_id))
    assert outcome.run_id in text
    assert "Total pages" in text
    assert "Successfully extracted" in text
    assert "TOTAL TEXT SPANS" in text
    assert "Database location" in text
    assert "does not" in text.lower() and "discrepan" in text.lower()


def test_export_reports_writes_files(controller_factory, tmp_path):
    _, db, outcome = _run(controller_factory, tmp_path)
    reports_dir = tmp_path / "reports"
    json_path, txt_path = export_reports(db, outcome.run_id, reports_dir)
    assert json_path.exists() and txt_path.exists()
    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert data["run"]["run_id"] == outcome.run_id
    assert data["report_type"] == "bim_review_engine.extraction_coverage"
