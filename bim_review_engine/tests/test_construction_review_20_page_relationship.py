"""CONSTRUCTION REVIEW-20 page-relationship provenance.

The existing general-annotation comparison joins two related pages from the
persisted cross-drawing graph. These tests prove that the printed drawing
reference which produced that graph edge is retained on the comparison record as
*page-level* provenance, while the CORE-Q7 ``relationship`` block stays empty:
a page-level mention establishes no view-to-view correspondence and no
physical-instance identity.
"""

from __future__ import annotations

import json
from dataclasses import replace

import fitz

from bim_engine.config import Config
from bim_engine.detection import DetectionController
from bim_engine.review_contract import build_review_contract
from bim_engine.storage import Database
from tests._pdf_fixture import run_pdf_run
from tests.test_general_annotation_comparison import annotation_pdf


A_NUMBER = "21031-TC-902-20000-2-01"
B_NUMBER = "21031-TC-902-20000-2-02"


def _run(tmp_path, *, reference: bool):
    a_ref = f"SJÁ TEIKNINGU {B_NUMBER}" if reference else None
    b_ref = f"SJÁ TEIKNINGU {A_NUMBER}" if reference else None
    return run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda path: annotation_pdf(
                path, number=A_NUMBER, value=2000, reference=a_ref
            ),
            "b.pdf": lambda path: annotation_pdf(
                path, number=B_NUMBER, value=2000, reference=b_ref
            ),
        },
    )


def _detect(db: Database, cfg: Config, run_id: str):
    return DetectionController(
        db, replace(cfg, native_dimension_comparison_enabled=True)
    ).detect(run_id)


def _comparisons(db: Database, run_id: str):
    out = []
    for row in db.conn.execute(
        "SELECT comparison_state, deterministic_json FROM visual_comparisons "
        "WHERE run_id = ? ORDER BY comparison_id",
        (run_id,),
    ):
        out.append((row["comparison_state"], json.loads(row["deterministic_json"])))
    return out


def test_printed_reference_is_retained_as_page_relationship_provenance(tmp_path):
    db, cfg, run_id, _mapping = _run(tmp_path, reference=True)
    _detect(db, cfg, run_id)
    comparisons = _comparisons(db, run_id)
    assert len(comparisons) == 1
    state, detail = comparisons[0]
    assert state == "comparable_equal"
    assert detail["scope"] == "type_level"
    assert detail["element_identifier"] == "TYPELEVEL:Z1"
    # CORE-Q7: a page-level mention is never promoted to a view relationship.
    assert detail["relationship"] in (None, {})
    assert detail["source_view_key"] is None
    assert detail["target_view_key"] is None
    page_relationship = detail["page_relationship"]
    assert page_relationship["kind"] == "page_relationship"
    assert page_relationship["edge_type"] == "drawing_mentions_drawing"
    assert page_relationship["resolution_status"] == "resolved_unique"
    assert page_relationship["reference_type"] == "note_reference"
    assert page_relationship["target_identifier"] in {A_NUMBER, B_NUMBER}
    assert page_relationship["view_relationship_established"] is False
    assert page_relationship["physical_instance_correspondence"] is False
    assert page_relationship["value_used_for_correspondence"] is False
    assert sorted(page_relationship["compared_page_uids"]) == sorted(
        _mapping.values()
    )

    contract = build_review_contract(db, run_id)
    item = contract["comparisons"]["items"][0]
    assert item["scope"] == "type_level"
    assert item["view_relationship_established"] is False
    assert item["page_relationship"]["edge_type"] == "drawing_mentions_drawing"
    assert item["page_relationship"]["target_identifier"] in {A_NUMBER, B_NUMBER}
    db.close()


def test_no_printed_reference_produces_no_comparison_and_no_page_relationship(
    tmp_path,
):
    db, cfg, run_id, _mapping = _run(tmp_path, reference=False)
    _detect(db, cfg, run_id)
    assert _comparisons(db, run_id) == []
    contract = build_review_contract(db, run_id)
    assert contract["comparisons"]["items"] == []
    db.close()
