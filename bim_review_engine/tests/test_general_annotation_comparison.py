"""Focused proofs for the general printed-annotation comparison adapter.

These tests use the *production* extraction/index/detection path
(``run_pdf_run`` â†’ ``IndexingController`` â†’ ``DetectionController``). Two
related synthetic sheets each carry:

* exactly 10.0 pt printed dimension text (the production font size that the old
  hard-coded ``< 10.0`` gate silently discarded);
* a real dimension line with termination ticks and a declared 1:50 scale;
* a standalone printed type mark (``Z1``) against the dimension line.

The adapter must project the annotation into the existing
``skill_dimension.compare_dimension_pairs`` comparator, preserve both source
locations, and keep the claim type-level/advisory.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import fitz

from bim_engine.config import Config
from bim_engine.detection import DetectionController
from bim_engine.report_pdf import ReportOptions, build_review_report_pdf
from bim_engine.storage import Database
from tests._pdf_fixture import run_pdf_run

MM_PER_PT = 25.4 / 72.0 * 50.0
W, H = 1191.0, 842.0
SCALE = "1:50"


def _insert(page, x: float, baseline: float, text: str, size: float = 10.0) -> None:
    page.insert_text((float(x), float(baseline)), text, fontsize=float(size))


def _tick(page, x: float, y: float) -> None:
    page.draw_line((x - 4.0, y - 4.0), (x + 4.0, y + 4.0), width=0.8)


def annotation_pdf(
    path: Path,
    *,
    number: str,
    value: int = 2000,
    mark: str = "Z1",
    reference: str | None = None,
    font_size: float = 10.0,
) -> Path:
    """One sheet with a printed mark, a dimension line and a title block."""
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 60.0, 160.0, SCALE, 10.0)
    length = float(value) / MM_PER_PT
    x0, x1 = 200.0, 200.0 + length
    y = 300.0
    page.draw_line((x0, y), (x1, y), width=0.8)
    _tick(page, x0, y)
    _tick(page, x1, y)
    # A real measured element footprint. The printed type mark belongs to this
    # closed footprint; a mark merely floating near a grid dimension line is not
    # a subject (see the stricter production association rule).
    page.draw_rect(fitz.Rect(x0, y - 45.0, x1, y - 8.0), color=(0, 0, 0), width=0.8)
    mid = (x0 + x1) / 2.0
    _insert(page, mid - 12.0, y - 5.0, str(value), font_size)
    # Standalone printed type mark inside the measured footprint.
    _insert(page, mid + 22.0, y - 20.0, mark, font_size)
    # A second, clearly unrelated number in a note must not become the reading.
    _insert(page, 60.0, 520.0, "ATH. 150", 9.0)

    tx, ty = 900.0, 600.0
    _insert(page, tx, ty, "Nr. teikningar:", 8.0)
    _insert(page, tx, ty + 14.0, number, 12.0)
    _insert(page, tx, ty + 34.0, "Verknúmer:", 8.0)
    _insert(page, tx, ty + 48.0, "77031", 12.0)
    _insert(page, tx + 150.0, ty + 34.0, "Útgáfa:", 8.0)
    _insert(page, tx + 150.0, ty + 48.0, "A", 12.0)
    _insert(page, tx + 230.0, ty + 34.0, "Mælikvarði@A1:", 8.0)
    _insert(page, tx + 230.0, ty + 48.0, SCALE, 12.0)
    if reference:
        _insert(page, 700.0, 120.0, reference, 10.0)
    doc.save(str(path))
    doc.close()
    return path


def _run_pair(tmp_path, *, a_value=2000, b_value=2000, b_mark="Z1"):
    return run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda path: annotation_pdf(
                path, number="21031-TC-902-20000-1-01", value=a_value
            ),
            "b.pdf": lambda path: annotation_pdf(
                path,
                number="21031-TC-902-20000-1-02",
                value=b_value,
                mark=b_mark,
            ),
        },
        edges=(("a.pdf", "b.pdf"),),
    )


def _detect(db: Database, cfg: Config, run_id: str):
    return DetectionController(
        db, replace(cfg, native_dimension_comparison_enabled=True)
    ).detect(run_id)


def _annotations(db: Database, run_id: str):
    return [
        dict(row)
        for row in db.conn.execute(
            "SELECT * FROM dimension_annotations WHERE run_id = ? ORDER BY page_uid",
            (run_id,),
        )
    ]


def _comparisons(db: Database, run_id: str):
    import json

    out = []
    for row in db.conn.execute(
        "SELECT comparison_state, deterministic_json FROM visual_comparisons "
        "WHERE run_id = ? ORDER BY comparison_id",
        (run_id,),
    ):
        out.append(
            {
                "state": row["comparison_state"],
                "detail": json.loads(row["deterministic_json"]),
            }
        )
    return out


def _findings(db: Database, run_id: str):
    return [
        dict(row)
        for row in db.conn.execute(
            "SELECT * FROM visual_findings WHERE run_id = ? ORDER BY visual_finding_id",
            (run_id,),
        )
    ]


def test_10_pt_annotation_is_admitted_and_mark_associated(tmp_path):
    db, cfg, run_id, mapping = _run_pair(tmp_path)
    annotations = [
        item
        for item in _annotations(db, run_id)
        if item["page_uid"] == mapping["a.pdf"]
    ]
    supported = [
        item for item in annotations if item["status"] == "supported"
    ]
    assert supported, "10.0 pt printed dimension must not be filtered out"
    marked = [
        item
        for item in supported
        if '"mark": "Z1"' in (item["evidence_json"] or "")
    ]
    assert len(marked) == 1
    assert marked[0]["orientation"] == "H"
    assert marked[0]["scale_agreement"] == 1
    db.close()


def test_equal_general_annotations_produce_a_verified_type_level_equality(tmp_path):
    db, cfg, run_id, mapping = _run_pair(tmp_path)
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["status"] == "completed"
    assert report["pairs_considered"] >= 1
    assert report["pairs_admitted"] >= 1
    assert report["different_comparisons"] == 0
    assert report["engineering_complete"] is True

    comparisons = [
        item
        for item in _comparisons(db, run_id)
        if item["detail"].get("pipeline") == "v1_general_annotation"
    ]
    assert comparisons
    for item in comparisons:
        detail = item["detail"]
        assert item["state"] == "comparable_equal"
        assert detail["scope"] == "type_level"
        assert detail["element_identifier"] == "TYPELEVEL:Z1"
        assert detail["property_name"] == "marked_element_extent"
        assert detail["evidence_authority"] == "native_mark_association_candidate"
        assert detail["correspondence_basis"] == (
            "printed_element_mark+dimension_line_association"
        )
        # Both source locations must be the exact annotation anchors.
        assert detail["source"]["pdf_x"] is not None
        assert detail["source"]["pdf_y"] is not None
        assert detail["target"]["pdf_x"] is not None
        assert detail["target"]["pdf_y"] is not None
        assert detail["source"]["page_uid"] in mapping.values()
        assert detail["target"]["page_uid"] in mapping.values()
        assert {
            detail["source"]["page_uid"],
            detail["target"]["page_uid"],
        } == {mapping["a.pdf"], mapping["b.pdf"]}
    assert _findings(db, run_id) == []
    db.close()


def test_changed_general_annotation_is_an_advisory_candidate_not_a_defect(tmp_path):
    db, cfg, run_id, _mapping = _run_pair(tmp_path, a_value=2000, b_value=2100)
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["different_comparisons"] == 1
    findings = _findings(db, run_id)
    assert len(findings) == 1
    finding = findings[0]
    assert finding["severity"] == "inquiry"
    assert "prenta" in (finding["title_is"] or "").lower() or "málsetning" in (
        finding["title_is"] or ""
    ).lower()
    import json

    comparison = json.loads(finding["comparison_json"] or "{}")
    assert comparison["evidence_authority"] == "native_mark_association_candidate"
    assert comparison["annotation_association_assisted"] is True
    assert comparison["advisory_authority"] == (
        "advisory_type_level_printed_mark_association"
    )
    db.close()


def test_both_source_locations_render_in_both_pdf_reports(tmp_path):
    from bim_engine.drawing_evidence import build_visual_finding_evidence

    db, cfg, run_id, mapping = _run_pair(tmp_path, a_value=2000, b_value=2100)
    _detect(db, cfg, run_id)
    finding_id = db.conn.execute(
        "SELECT visual_finding_id FROM visual_findings WHERE run_id = ?", (run_id,)
    ).fetchone()[0]
    evidence = build_visual_finding_evidence(db, int(finding_id))
    assert evidence["source_locations"]
    assert evidence["target_locations"]
    source = evidence["source_locations"][0]
    target = evidence["target_locations"][0]
    assert source["location"]["point"] is not None
    assert target["location"]["point"] is not None
    assert target["observed_evidence"] is True
    assert source["page_uid"] != target["page_uid"]
    assert {
        source["drawing_identifier"],
        target["drawing_identifier"],
    } == {"21031-TC-902-20000-1-01", "21031-TC-902-20000-1-02"}
    texts = {}
    for kind in ("management", "detailed"):
        out = tmp_path / f"report-{kind}.pdf"
        build_review_report_pdf(
            db,
            run_id,
            options=ReportOptions(
                scope="all",
                report_kind=kind,
                include_evidence=True,
                include_investigation=True,
                include_unreviewed=True,
                generated_at="2026-01-01T00:00:00Z",
            ),
            output_path=out,
        )
        doc = fitz.open(str(out))
        try:
            texts[kind] = "\n".join(doc[i].get_text() for i in range(doc.page_count))
        finally:
            doc.close()
    for kind, text in texts.items():
        assert "TYPELEVEL" in text, kind
        assert "21031-TC-902-20000-1-01" in text, kind
        assert "21031-TC-902-20000-1-02" in text, kind
    assert "Heimild:" in texts["detailed"]
    assert "Viðmið:" in texts["detailed"]
    assert "2100" in texts["detailed"]
    assert "2000" in texts["detailed"]
    # The management comparison block renders both sides, not one side followed
    # by an unrelated package reference.
    assert "Uppruni:" in texts["management"]
    assert "Viðmið:" in texts["management"]
    db.close()


def test_no_mark_means_no_comparable_subject_and_truthful_coverage(tmp_path):
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda path: annotation_pdf(
                path, number="21031-TC-902-20000-1-01", mark=""
            ),
            "b.pdf": lambda path: annotation_pdf(
                path, number="21031-TC-902-20000-1-02", mark=""
            ),
        },
        edges=(("a.pdf", "b.pdf"),),
    )
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["pairs_considered"] == 0
    assert report["engineering_complete"] is False
    assert report["engineering_gap_reason"] == "no_comparable_subjects"
    assert report["related_page_pairs"] >= 1
    assert report["related_page_pairs_without_subject"] >= 1
    assert outcome.analysis_coverage["engineering_rules"] == "partial"
    assert any(
        "Engin sambærileg" in line
        for line in outcome.analysis_coverage["limitations"]
    )
    db.close()


def test_schedule_page_keeps_values_but_never_associates_a_mark():
    from bim_engine.dimension_annotations import (
        classify_page_role,
        detect_dimension_annotations,
    )

    assert classify_page_role("Járnaskrá") == "schedule_or_notes"
    assert classify_page_role("Almennar skýringar") == "schedule_or_notes"
    assert classify_page_role("Grunnmynd 1/4") == "drawing"

    length = 2000.0 / MM_PER_PT
    geometry = [
        {"k": "s", "x0": 200.0, "y0": 300.0, "x1": 200.0 + length, "y1": 300.0,
         "style": "solid", "w": 0.8, "path": 1, "item": 0, "seqno": 1, "layer": ""},
        {"k": "s", "x0": 196.0, "y0": 296.0, "x1": 204.0, "y1": 304.0,
         "style": "solid", "w": 0.8, "path": 1, "item": 0, "seqno": 2, "layer": ""},
        {"k": "s", "x0": 200.0 + length - 4.0, "y0": 296.0,
         "x1": 200.0 + length + 4.0, "y1": 304.0,
         "style": "solid", "w": 0.8, "path": 1, "item": 0, "seqno": 3, "layer": ""},
        # Closed element footprint above the dimension line; Z1 belongs to it.
        {"k": "s", "x0": 200.0, "y0": 255.0, "x1": 200.0 + length, "y1": 255.0,
         "style": "solid", "w": 0.8, "path": 2, "item": 0, "seqno": 4, "layer": ""},
        {"k": "s", "x0": 200.0 + length, "y0": 255.0,
         "x1": 200.0 + length, "y1": 292.0,
         "style": "solid", "w": 0.8, "path": 2, "item": 1, "seqno": 5, "layer": ""},
        {"k": "s", "x0": 200.0 + length, "y0": 292.0, "x1": 200.0, "y1": 292.0,
         "style": "solid", "w": 0.8, "path": 2, "item": 2, "seqno": 6, "layer": ""},
        {"k": "s", "x0": 200.0, "y0": 292.0, "x1": 200.0, "y1": 255.0,
         "style": "solid", "w": 0.8, "path": 2, "item": 3, "seqno": 7, "layer": ""},
    ]
    mid = 200.0 + length / 2.0
    spans = [
        {"text": "1:50", "x0": 60.0, "y0": 150.0, "x1": 80.0, "y1": 160.0,
         "size": 10.0, "direction_x": 1.0, "direction_y": 0.0},
        {"text": "2000", "x0": mid - 12.0, "y0": 290.0, "x1": mid + 2.0,
         "y1": 300.0, "size": 10.001, "direction_x": 1.0, "direction_y": 0.0},
        {"text": "Z1", "x0": mid + 22.0, "y0": 280.0, "x1": mid + 34.0,
         "y1": 290.0, "size": 10.0, "direction_x": 1.0, "direction_y": 0.0},
    ]
    schedule = detect_dimension_annotations(
        page_uid="page-schedule",
        spans=spans,
        geometry=geometry,
        page_width=W,
        page_height=H,
        scale=SCALE,
        drawing_title="Járnaskrá",
    )
    assert schedule.annotations, "schedule values stay visible as located evidence"
    for annotation in schedule.annotations:
        assert annotation.evidence.get("page_role") == "schedule_or_notes"
        assert annotation.evidence.get("mark_association") is None

    drawing = detect_dimension_annotations(
        page_uid="page-drawing",
        spans=spans,
        geometry=geometry,
        page_width=W,
        page_height=H,
        scale=SCALE,
        drawing_title="Grunnmynd 1/4",
    )
    marked = [
        item
        for item in drawing.annotations
        if item.evidence.get("mark_association")
    ]
    assert len(marked) == 1
    assert marked[0].evidence["mark_association"]["mark"] == "Z1"

