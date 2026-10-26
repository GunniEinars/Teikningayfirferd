"""Offline Core 2 — universal input accountability (synthetic, isolated).

Every selected occurrence must receive a durable disposition, including files
that are not PDFs, corrupt/encrypted/zero-page PDFs and identical content at two
paths. The tests use only disposable temporary directories and synthetic PDFs.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import fitz
import pytest

from bim_engine.config import Config
from bim_engine.controller import ProcessingController
from bim_engine.input_accountability import (
    INPUT_STATUS_ENCRYPTED,
    INPUT_STATUS_INVALID,
    INPUT_STATUS_PROCESSED,
    INPUT_STATUS_UNSUPPORTED,
    INPUT_STATUS_ZERO_PAGES,
    reconcile_inputs,
)
from bim_engine.review_contract import build_review_contract
from bim_engine.storage import Database


def _pdf(path: Path, *, pages: int = 1, text: str = "hello") -> None:
    doc = fitz.open()
    for index in range(pages):
        page = doc.new_page()
        page.insert_text((72, 72), f"{text} page {index + 1}")
    doc.save(str(path))
    doc.close()


def _collection(tmp_path: Path):
    src = tmp_path / "src"
    src.mkdir()
    _pdf(src / "a.pdf")
    (src / "sub").mkdir()
    # Identical bytes at a different path: a distinct selected occurrence.
    shutil.copyfile(src / "a.pdf", src / "sub" / "a-copy.pdf")
    _pdf(src / "multi.pdf", pages=3, text="multi")
    (src / "corrupt.pdf").write_bytes(b"not a pdf at all")
    doc = fitz.open()
    doc.new_page().insert_text((72, 72), "secret")
    doc.save(
        str(src / "encrypted.pdf"),
        encryption=fitz.PDF_ENCRYPT_AES_256,
        owner_pw="owner",
        user_pw="user",
    )
    doc.close()
    # A structurally readable PDF with zero pages.
    (src / "zero.pdf").write_bytes(
        b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
        b"2 0 obj<</Type/Pages/Count 0/Kids[]>>endobj\n"
        b"trailer<</Root 1 0 R>>\n%%EOF\n"
    )
    (src / "notes.txt").write_text("unsupported", encoding="utf-8")

    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    controller = ProcessingController(db, cfg)
    run_id = controller.create_run(src)
    return db, cfg, controller, run_id


def test_every_selected_occurrence_has_a_durable_disposition(tmp_path):
    db, _cfg, controller, run_id = _collection(tmp_path)
    try:
        rec = reconcile_inputs(db, run_id)
        assert rec["authoritative"] is True
        assert rec["selected_occurrences"] == 7
        assert rec["pdf_occurrences"] == 6
        assert rec["unsupported_inputs"] == 1
        assert rec["accepted_supported_pdfs"] == 3
        assert rec["corrupted_unreadable_inputs"] == 3
        assert rec["duplicate_content_inputs"] == 1
        assert rec["discovered_pdf_pages"] == 6
        assert rec["unique_evidence_pages"] == 5
        assert rec["shared_evidence_page_reuses"] >= 1
        assert rec["processing_complete"] is False

        by_path = {item["rel_path"]: item for item in rec["inputs"]}
        assert by_path["notes.txt"]["status"] == INPUT_STATUS_UNSUPPORTED
        assert by_path["notes.txt"]["disposition"] == "unsupported"
        assert by_path["corrupt.pdf"]["status"] == INPUT_STATUS_INVALID
        assert by_path["encrypted.pdf"]["status"] == INPUT_STATUS_ENCRYPTED
        assert by_path["zero.pdf"]["status"] == INPUT_STATUS_ZERO_PAGES
        duplicate = by_path["sub/a-copy.pdf"]
        assert duplicate["content_duplicate_of_input_id"] == by_path["a.pdf"]["input_id"]
        # Every occurrence is present exactly once; the shared evidence never
        # replaces the duplicate's own identity.
        assert len({item["input_id"] for item in rec["inputs"]}) == 7

        outcome = controller.process(run_id)
        assert outcome.status == "failed", "a corrupt/unsupported input is not success"
        rec = reconcile_inputs(db, run_id)
        by_path = {item["rel_path"]: item for item in rec["inputs"]}
        assert by_path["a.pdf"]["status"] == INPUT_STATUS_PROCESSED
        assert by_path["multi.pdf"]["pages_processed"] == 3
        assert by_path["sub/a-copy.pdf"]["status"] == INPUT_STATUS_PROCESSED
        assert by_path["sub/a-copy.pdf"]["pages_processed"] == 1
        assert rec["accountability_complete"] is True
        assert rec["processing_complete"] is False
        assert rec["outstanding_work"] >= 4
        # A page may carry more than one limitation. The page-labelled metric is
        # unique pages, never the sum of individual limitation events.
        assert rec["pages_limited_or_unreadable"] <= rec["unique_evidence_pages"]
        assert rec["individual_limitation_events"] >= rec["pages_limited_or_unreadable"]
        assert isinstance(rec["limited_page_uids"], list)
        disposition = rec["work_disposition"]
        assert disposition["runnable_pending_tasks"] == rec["pending_work"]
        assert disposition["unsupported_inputs"] == rec["unsupported_inputs"]
        assert disposition["failed_input_occurrences"] == rec["failed_inputs"]
    finally:
        db.close()


def test_inventory_and_contract_expose_occurrence_identity_and_page_mapping(tmp_path):
    db, _cfg, controller, run_id = _collection(tmp_path)
    try:
        controller.process(run_id)
        contract = build_review_contract(db, run_id)
        inventory = contract["inventory"]
        assert inventory["occurrence_authoritative"] is True
        assert inventory["total_files"] == 7
        assert inventory["total_pages"] == 6
        assert inventory["unique_evidence_pages"] == 5
        files = {item["rel_path"]: item for item in inventory["files"]}
        assert files["notes.txt"]["kind"] == "unsupported"
        assert files["zero.pdf"]["disposition"] == "failed"
        duplicate = files["sub/a-copy.pdf"]
        assert duplicate["content_duplicate_of_input_id"] == files["a.pdf"]["input_id"]
        assert duplicate["pages"][0]["reused"] is True
        assert duplicate["pages"][0]["page_uid"] == files["a.pdf"]["pages"][0]["page_uid"]
        reconciliation = inventory["reconciliation"]
        assert reconciliation["selected_occurrences"] == 7
        assert reconciliation["unsupported_inputs"] == 1
        assert reconciliation["corrupted_unreadable_inputs"] == 3
        assert reconciliation["processing_complete"] is False
        # The PDF is built from this same contract, not a second projection.
        from bim_engine.report_pdf import ReportOptions, build_review_report_pdf

        out = tmp_path / "accountability.pdf"
        build_review_report_pdf(
            db, run_id, options=ReportOptions(scope="all"), output_path=out
        )
        doc = fitz.open(str(out))
        try:
            text = "\n".join(doc[i].get_text() for i in range(doc.page_count))
        finally:
            doc.close()
        assert "valin inntök" in text
        # D-4: the PDF must carry the structured occurrence accounting, not just
        # three drawing files and five pages.
        assert "Inntök og ábyrgð" in text
        assert "Einstakar sönnunarsíður" in text
        assert "Takmörkunartilvik" in text
        assert "notes.txt" in text
        assert "corrupt.pdf" in text
        assert "zero.pdf" in text
    finally:
        db.close()


def test_resume_is_idempotent_for_occurrence_and_page_rows(tmp_path):
    db, _cfg, controller, run_id = _collection(tmp_path)
    try:
        controller.process(run_id)
        before = {
            "inputs": len(db.get_run_inputs(run_id)),
            "pages": len(db.get_run_input_pages_for_run(run_id)),
        }
        controller.resume(run_id)
        controller.resume(run_id)
        after = {
            "inputs": len(db.get_run_inputs(run_id)),
            "pages": len(db.get_run_input_pages_for_run(run_id)),
        }
        assert after == before
    finally:
        db.close()


def test_pre_v18_run_uses_explicit_legacy_projection(tmp_path):
    db, _cfg, controller, run_id = _collection(tmp_path)
    try:
        controller.process(run_id)
        # Simulate a historical v17 database: the occurrence tables do not
        # exist. The projection must say so and use run_files/run_pages instead
        # of inventing duplicate/unsupported dispositions.
        db.conn.execute("DROP TABLE run_input_pages")
        db.conn.execute("DROP TABLE run_inputs")
        db.conn.execute("UPDATE meta SET value = '17' WHERE key = 'schema_version'")
        db.conn.commit()
        rec = reconcile_inputs(db, run_id)
        assert rec["authoritative"] is False
        assert rec["selected_occurrences"] == len(db.get_run_files(run_id))
        assert rec["unsupported_inputs"] == 0
        assert any("historical" in item.lower() for item in rec["limitations"])
        contract = build_review_contract(db, run_id)
        assert contract["inventory"]["occurrence_authoritative"] is False
        assert contract["inventory"]["files"]
    finally:
        db.close()


def test_case_c_thirteen_unresolved_items_are_explicit_and_not_pending(tmp_path):
    """D-2: the Case C reconciliation is 7/6/1/6/5/1, 0 runnable, 13 unresolved."""
    from bim_engine.input_accountability import merge_visual_completeness

    db, _cfg, controller, run_id = _collection(tmp_path)
    try:
        controller.process(run_id)
        rec = reconcile_inputs(db, run_id)
        merged = merge_visual_completeness(
            rec,
            {
                "available": True,
                "visual_run_id": "v2:synthetic",
                "status": "completed",
                "engineering_complete": False,
                "partial_coverage": True,
                "task_states": {
                    "pending": 0, "running": 0, "failed": 0, "blocked": 0,
                    "deferred": 0, "uncertain": 0, "completed": 5,
                },
                "unresolved_mandatory": 4,
                "unresolved_advisory": 0,
            },
        )
        assert merged["selected_occurrences"] == 7
        assert merged["pdf_occurrences"] == 6
        assert merged["unsupported_inputs"] == 1
        assert merged["registered_pages"] == 6
        assert merged["unique_evidence_pages"] == 5
        assert merged["shared_evidence_page_reuses"] == 1
        disposition = merged["work_disposition"]
        assert disposition["runnable_pending_tasks"] == 0
        assert disposition["active_tasks"] == 0
        assert disposition["terminal_task_failures"] == 0
        assert disposition["unsupported_inputs"] == 1
        assert disposition["failed_input_occurrences"] == 3
        assert disposition["limited_or_unreadable_pages"] == 5
        assert disposition["mandatory_open_questions"] == 4
        # The 13 unresolved items are visible in their actual categories; none is
        # mislabelled as a runnable pending task.
        assert merged["outstanding_work"] == 13
        assert (
            disposition["unsupported_inputs"]
            + disposition["failed_input_occurrences"]
            + disposition["limited_or_unreadable_pages"]
            + disposition["mandatory_open_questions"]
        ) == 13
        # No page is counted twice in the page-labelled metric.
        assert merged["pages_limited_or_unreadable"] <= merged["unique_evidence_pages"]
    finally:
        db.close()


def test_removed_source_is_marked_not_dropped(tmp_path):
    db, _cfg, controller, run_id = _collection(tmp_path)
    try:
        src = Path(db.get_run(run_id)["source_root"])
        (src / "multi.pdf").unlink()
        (src / "sub" / "a-copy.pdf").unlink()
        controller.resume(run_id)
        rec = reconcile_inputs(db, run_id)
        by_path = {item["rel_path"]: item for item in rec["inputs"]}
        assert rec["selected_occurrences"] == 7
        assert by_path["multi.pdf"]["status"] == "disappeared"
        assert by_path["sub/a-copy.pdf"]["status"] == "disappeared"
        assert rec["processing_complete"] is False
    finally:
        db.close()
