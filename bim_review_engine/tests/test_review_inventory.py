"""The run inventory projection of the review contract (116-document readiness).

A reviewer of a large project must be able to see *which* drawings were
registered and, per document, whether it was examined. ``build_review_contract``
now carries that inventory as a pure, read-only projection over ``run_files`` /
``run_pages`` / ``drawing_identities``.
"""

from __future__ import annotations

from bim_engine.review_contract import build_review_contract
from tests._pdf_fixture import blank_pdf, drawing_pdf, run_pdf_run


def _collection(tmp_path):
    pdfs = {
        "plan-a.pdf": lambda p: drawing_pdf(
            p, number="77031-AR-902-50000-1-00-A41",
            dimensions=((297.0, "7200"),)),
        "plan-b.pdf": lambda p: drawing_pdf(
            p, number="77031-ST-902-50100-1-00-A41",
            dimensions=((297.0, "7500"),)),
        "scan.pdf": lambda p: blank_pdf(p),
    }
    return run_pdf_run(tmp_path, pdfs, edges=(("plan-a.pdf", "plan-b.pdf"),))


def test_inventory_lists_every_registered_document(tmp_path):
    db, cfg, run_id, _mapping = _collection(tmp_path)
    try:
        contract = build_review_contract(db, run_id)
        inv = contract["inventory"]
        assert inv["total_files"] == 3
        assert inv["total_pages"] == 3
        paths = {f["rel_path"] for f in inv["files"]}
        assert paths == {"plan-a.pdf", "plan-b.pdf", "scan.pdf"}
    finally:
        db.close()


def test_inventory_reports_per_document_identity_and_page_state(tmp_path):
    db, cfg, run_id, _mapping = _collection(tmp_path)
    try:
        inv = build_review_contract(db, run_id)["inventory"]
        by_path = {f["rel_path"]: f for f in inv["files"]}
        plan_a = by_path["plan-a.pdf"]
        assert plan_a["status"] == "extracted"
        assert plan_a["drawing_identifier"] == "77031-AR-902-50000-1-00-A41"
        assert plan_a["page_count"] == 1
        assert plan_a["pages"][0]["status"] in ("extracted", "alternative_required")
        # A blank scan has no native text: no native drawing identifier, and it is
        # still listed (never silently dropped) so a reviewer can see it.
        scan = by_path["scan.pdf"]
        assert scan["drawing_identifier"] in (None, "")
        assert scan["status"] == "extracted"
    finally:
        db.close()


def test_inventory_separates_processed_from_incomplete_pages(tmp_path):
    db, cfg, run_id, _mapping = _collection(tmp_path)
    try:
        inv = build_review_contract(db, run_id)["inventory"]
        # All three pages reached a terminal extraction state, so nothing is left
        # dangling as incomplete.
        assert inv["processed_pages"] == 3
        assert inv["incomplete_pages"] == 0
        assert sum(inv["page_states"].values()) == 3
    finally:
        db.close()
