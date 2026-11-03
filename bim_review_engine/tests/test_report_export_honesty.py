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


def test_refined_scope_label_stays_inside_the_cover_margin(tmp_path):
    """A long, honest fallback scope must not overflow the cover's right margin.

    The fallback scope names every included group and can be much longer than a
    preset name; the cover draws it inside the accent band, so it must be wrapped
    and bounded (regression found in the ac4cbb0 review).
    """
    db, cfg, src, sheet, puid, ids = _populated_db(tmp_path)
    out = tmp_path / "wide-scope.pdf"
    options = report_pdf.ReportOptions(scope="all", include_stale=False)
    label = report_pdf._scope_label(options)
    try:
        report_pdf.build_review_report_pdf(db, RUN, options=options, output_path=out)
    finally:
        db.close()
    right_edge = report_pdf.PAGE_W - report_pdf.MARGIN_R
    doc = fitz.open(str(out))
    try:
        spans = [
            span
            for block in doc[0].get_text("dict")["blocks"]
            for line in block.get("lines", [])
            for span in line.get("spans", [])
            if "Umfang:" in span["text"]
        ]
        assert spans, "the cover must state the scope"
        for span in spans:
            assert span["bbox"][2] <= right_edge + 0.5, (span["text"], span["bbox"])
    finally:
        doc.close()
    # The label itself is still stated (the authoritative copy is in the body).
    assert "óyfirfarnar" in label


def test_gui_unreviewed_scope_wording_is_provenance_neutral():
    """The GUI checkbox/scope wording must not call the unreviewed bucket AI-only.

    The unreviewed bucket contains deterministic Phase 3 findings as well as
    AI-supported candidates, so the same honesty rule that the PDF wording follows
    must hold on the GUI surface.
    """
    source = (BRIDGE.parent.parent / "src" / "i18n.ts").read_text(encoding="utf-8")
    assert "tillögur gervigreindar" not in source
    assert "tillögu/-ur gervigreindar" not in source
    # A deterministic-only run must not label the unreviewed bucket as AI work.
    # Per-finding provenance is disclosed in Results and in the report origin
    # section, so the scope control itself can stay neutral.
    assert '"report.include.unreviewed": "Óyfirfarnar niðurstöður"' in source
    assert 'Óyfirfarnar niðurstöður (gervigreind' not in source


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


def test_report_states_alternative_required_coverage(tmp_path):
    """A no-native-text page is terminal but not fully examined.

    The UI already distinguishes ``needs_alternative``; the exported artifact
    must carry the same fact instead of calling the file fully extracted with no
    caveat.
    """
    db, cfg, src, sheet, puid, ids = _populated_db(tmp_path)
    out = tmp_path / "alternative.pdf"
    try:
        db.conn.execute(
            "UPDATE run_pages SET status = 'alternative_required' "
            "WHERE run_id = ? AND page_index = 0",
            (RUN,),
        )
        data = report_pdf.collect_report_data(
            db, RUN, report_pdf.ReportOptions(scope="all")
        )
        inventory = data["inventory"]
        assert inventory["alternative_required_pages"] >= 1
        limitations = "\n".join(data["limitations"])
        assert "sjónræns lestrar" in limitations, limitations
        assert any(f.get("needs_alternative") for f in data["drawing_set"]["files"])
        report_pdf.build_review_report_pdf(
            db, RUN,
            options=report_pdf.ReportOptions(scope="all", report_kind="detailed"),
            output_path=out,
        )
    finally:
        db.close()
    text = _pdf_text(out)
    # The status cell wraps in a narrow table column; compare normalized text.
    assert "Krefst sjónræns lestrar" in " ".join(text.split()), text[:2000]


def test_report_states_quantified_extraction_coverage(tmp_path):
    """The exported artifact must state extraction coverage, not only a caveat.

    A "referenced drawing not in the package" group reads differently when the
    extraction was 100% complete than when sheets failed. The counts already
    exist in the review contract; the report must carry them.
    """
    db, cfg, src, sheet, puid, ids = _populated_db(tmp_path)
    try:
        # Make one page explicitly failed, so coverage is not trivially full.
        db.conn.execute(
            "UPDATE run_pages SET status = 'failed' "
            "WHERE run_id = ? AND page_index = 0",
            (RUN,),
        )
        data = report_pdf.collect_report_data(
            db, RUN, report_pdf.ReportOptions(scope="all")
        )
        inventory = data["inventory"]
        assert inventory["failed_pages"] >= 1
        limitations = "\n".join(data["limitations"])
        assert "Útdráttur:" in limitations, limitations
        assert "mistókust" in limitations, limitations
        # The drawing-set table carries a per-file status for the same reason.
        assert data["drawing_set"]["files"]
        assert all("status" in f for f in data["drawing_set"]["files"])
    finally:
        db.close()


def test_ui_and_pdf_use_one_drawing_set_projection(tmp_path):
    """The inspector payload and the report payload must be the same object."""
    from bim_engine.drawing_set_review import load_drawing_set_review

    db, cfg, src, sheet, puid, ids = _populated_db(tmp_path)
    try:
        ui = load_drawing_set_review(db, RUN)
        pdf = report_pdf._drawing_set_review(db, RUN)
        assert ui == pdf
    finally:
        db.close()
