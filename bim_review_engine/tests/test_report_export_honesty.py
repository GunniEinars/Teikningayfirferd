"""Report export honesty — regression tests for the second real-run feedback defects.

Two user-visible defects were observed on the DEV run
``run-20261016-230504-e2e84f59`` (project ``SLN21``):

1. The GUI reported *no report was created* although a valid PDF was written.
   Root cause: the ``review-report`` bridge result carries no ``saved`` field, so
   the frontend's ``res.saved`` is ``undefined`` and it treats a successful export
   as a cancelled one. The command contract (``ReportResult.saved``) requires a
   truthful boolean.

2. The report cover/body stated ``Umfang: staðfestar niðurstöður`` while the
   export actually included unreviewed findings (the preset was refined by an
   explicit include toggle). The stated scope must reflect the groups actually
   included.

Additionally, a deterministic rule finding must never be described as an
AI-generated proposal: its classification labels must name the deterministic
machine origin.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import fitz

from bim_engine import report_pdf
from tests.test_phase5d_report import RUN, _populated_db

BRIDGE = Path(__file__).resolve().parents[2] / "desktop" / "bridge" / "bim_bridge.py"


def _run_bridge(*args: str) -> dict:
    proc = subprocess.run(
        [sys.executable, str(BRIDGE), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    lines = (proc.stdout or "").strip().splitlines()
    assert lines, f"no bridge output; stderr={proc.stderr!r}"
    return json.loads(lines[-1])


def _pdf_text(path: Path) -> str:
    doc = fitz.open(str(path))
    try:
        return "\n".join(doc[i].get_text() for i in range(doc.page_count))
    finally:
        doc.close()


def test_bridge_success_reports_saved_true(tmp_path):
    """A successful export must return ``saved: true`` (not an absent field)."""
    db, cfg, src, sheet, puid, ids = _populated_db(tmp_path)
    db.close()
    out = tmp_path / "bridge-saved.pdf"
    res = _run_bridge("review-report", "--data-dir", str(cfg.data_dir),
                      "--run-id", RUN, "--out", str(out), "--scope", "all")
    assert res["ok"] is True, res
    assert out.is_file()
    # The frontend keys on this boolean; a missing field is read as a cancel.
    assert res["data"].get("saved") is True, res["data"]


def test_scope_label_reflects_included_groups(tmp_path):
    """Stated scope must match what is actually included when toggles refine a preset."""
    db, cfg, src, sheet, puid, ids = _populated_db(tmp_path)
    out = tmp_path / "scope.pdf"
    options = report_pdf.ReportOptions(scope="confirmed", include_unreviewed=True)
    try:
        data = report_pdf.collect_report_data(db, RUN, options)
        # The explicit include toggle legitimately adds the unreviewed candidate …
        assert any(g["group"] == "unreviewed" for g in data["included"])
        # … so the stated scope may no longer be a bare "confirmed results" claim.
        label = report_pdf._scope_label(options)
        assert label != "staðfestar niðurstöður", label
        assert "óyfirfarnar" in label, label
        report_pdf.build_review_report_pdf(db, RUN, options=options, output_path=out)
    finally:
        db.close()
    text = _pdf_text(out)
    assert "Umfang: " + label in text, text


def test_preset_scope_labels_are_preserved(tmp_path):
    """An unrefined preset keeps its established label."""
    assert report_pdf._scope_label(report_pdf.ReportOptions(scope="confirmed")) == \
        "staðfestar niðurstöður"
    assert report_pdf._scope_label(report_pdf.ReportOptions(scope="all")) == \
        "allar niðurstöður"
    assert report_pdf._scope_label(report_pdf.ReportOptions(scope="reviewed")) == \
        "yfirfarnar niðurstöður"
    assert report_pdf._scope_label(
        report_pdf.ReportOptions(scope="reviewed_incl_stale")
    ) == "yfirfarnar niðurstöður, þ.m.t. úreltar"


def test_deterministic_finding_not_labelled_ai(tmp_path):
    """A deterministic rule finding must not be classified as an AI proposal."""
    db, cfg, src, sheet, puid, ids = _populated_db(tmp_path)
    out = tmp_path / "det.pdf"
    try:
        report_pdf.build_review_report_pdf(
            db, RUN, options=report_pdf.ReportOptions(scope="all"), output_path=out
        )
    finally:
        db.close()
    text = _pdf_text(out)
    # The fixture findings are all deterministic (Phase 3 phase3_finding).
    assert "Flokkur - vélræn" in text
    assert "Flokkur - gervigreind" not in text
    assert "Óyfirfarnar niðurstöður greiningarvélarinnar" in text
    assert "Óyfirfarnar tillögur gervigreindar" not in text
