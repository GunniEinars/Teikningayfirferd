"""CONSTRUCTION REVIEW-31 — finding-precision classification.

These are production-path tests: real PDFs are extracted and indexed, then the
normal detection controller evaluates the rules.  They prove two CR31 product
behaviours:

* a target drawing that is simply absent from the supplied subset is
  *document-completeness information*, not an actionable reference defect;
* repeated identifiers in an overlapping submission (a compiled document plus
  individual sheets) are one document/issue context, while two independent
  single-sheet documents with one number remain a genuine conflict.
"""

from __future__ import annotations

import json

import fitz

from bim_engine.detection import DetectionController
from tests._pdf_fixture import drawing_pdf, run_pdf_run

W, H = 1191.0, 842.0


def _title(page, number: str, *, title: str = "Grunnteikning", scale: str = "1:50") -> None:
    tx, ty = 900.0, 600.0
    page.insert_text((tx, ty), "Nr. teikningar:", fontsize=8.0)
    page.insert_text((tx, ty + 14.0), number, fontsize=12.0)
    page.insert_text((tx, ty + 34.0), "Tegund teikningar:", fontsize=8.0)
    page.insert_text((tx, ty + 48.0), title, fontsize=12.0)
    page.insert_text((tx + 200.0, ty + 34.0), "Mailikvardi@A1:", fontsize=8.0)
    page.insert_text((tx + 200.0, ty + 48.0), scale, fontsize=12.0)
    page.insert_text((tx, ty + 62.0), "Grunnmynd", fontsize=11.0)


def _multi_page_compiled(path) -> None:
    doc = fitz.open()
    for number in (
        "21031-TC-902-20200-1-00-A41",
        "21031-TC-902-20200-1-00-A42",
    ):
        page = doc.new_page(width=W, height=H)
        page.insert_text((60.0, 90.0), "SAMANTEKT", fontsize=11.0)
        _title(page, number)
    doc.save(str(path))
    doc.close()


def _findings(db, run_id, rule_id):
    return [
        dict(row)
        for row in db.conn.execute(
            "SELECT * FROM findings WHERE run_id = ? AND rule_id = ? ORDER BY finding_id",
            (run_id, rule_id),
        )
    ]


def _detect(db, cfg, run_id, rule_ids):
    return DetectionController(db, cfg).detect(run_id, rule_ids=rule_ids)


def test_absent_target_is_document_completeness_not_a_defect(tmp_path):
    db, cfg, run_id, _ = run_pdf_run(
        tmp_path,
        {
            "a41.pdf": lambda path: drawing_pdf(
                path,
                number="21031-TC-902-20200-1-00-A41",
                callouts=(
                    {
                        "target": "21031-TC-902-20200-3-10-999",
                        "marker_label": "1",
                        "glyph": "SECT",
                    },
                ),
            ),
        },
    )
    _detect(db, cfg, run_id, ["R-D1"])
    rows = _findings(db, run_id, "R-D1")
    assert len(rows) == 1
    payload = json.loads(rows[0]["comparison_json"])
    assert payload["class"] == "missing"
    assert payload["disposition"] == "document_completeness"
    assert payload["document_completeness"] is True
    assert rows[0]["severity"] == "inquiry"
    assert "afhenta" in rows[0]["summary_is"].casefold()


def test_malformed_identifier_keeps_reference_quality_disposition(tmp_path):
    db, cfg, run_id, _ = run_pdf_run(
        tmp_path,
        {
            "a41.pdf": lambda path: drawing_pdf(
                path,
                number="21031-TC-902-20200-1-00-A41",
                callouts=(
                    {
                        "target": "21031-TC-902-20200-3-999",
                        "marker_label": "1",
                        "glyph": "SECT",
                    },
                ),
            ),
        },
    )
    _detect(db, cfg, run_id, ["R-D1"])
    rows = _findings(db, run_id, "R-D1")
    assert len(rows) == 1
    payload = json.loads(rows[0]["comparison_json"])
    assert payload["class"] == "malformed"
    assert payload["disposition"] == "reference_quality"
    assert payload["document_completeness"] is False


def test_overlapping_submission_is_one_document_context(tmp_path):
    db, cfg, run_id, _ = run_pdf_run(
        tmp_path,
        {
            "compiled.pdf": _multi_page_compiled,
            "a41.pdf": lambda path: drawing_pdf(
                path, number="21031-TC-902-20200-1-00-A41"
            ),
        },
    )
    _detect(db, cfg, run_id, ["R-E1"])
    rows = _findings(db, run_id, "R-E1")
    assert len(rows) == 1  # only A41 is repeated across the two documents
    payloads = [json.loads(row["comparison_json"]) for row in rows]
    assert all(p["disposition"] == "duplicate_submission_context" for p in payloads)
    assert all(row["severity"] == "inquiry" for row in rows)
    assert all(p["duplicate_submission_context"] is True for p in payloads)
    assert all(p.get("compiled_source_present") is True for p in payloads)


def test_two_independent_sheets_keep_the_identifier_conflict(tmp_path):
    db, cfg, run_id, _ = run_pdf_run(
        tmp_path,
        {
            "a41.pdf": lambda path: drawing_pdf(
                path, number="21031-TC-902-20200-1-00-A41"
            ),
            "a41b.pdf": lambda path: drawing_pdf(
                path, number="21031-TC-902-20200-1-00-A41"
            ),
        },
    )
    _detect(db, cfg, run_id, ["R-E1"])
    rows = _findings(db, run_id, "R-E1")
    assert len(rows) == 1
    payload = json.loads(rows[0]["comparison_json"])
    assert payload["disposition"] == "identifier_conflict"
    assert rows[0]["severity"] == "warning"
