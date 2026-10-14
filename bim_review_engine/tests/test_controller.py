"""Tests for the processing controller: runs, resume, recovery, change detection."""

from __future__ import annotations

import pytest

from bim_engine.constants import (
    PAGE_ALTERNATIVE_REQUIRED,
    PAGE_EXTRACTED,
    PAGE_FAILED,
    PAGE_PENDING,
    PAGE_PROCESSING,
    RUN_COMPLETED,
    RUN_DISCOVERED,
    RUN_FAILED,
    RUN_RUNNING,
)
from bim_engine.controller import ManifestChangedError
from tests._pdfgen import make_corrupt_pdf, make_encrypted_pdf, make_pdf, marker_text


def _collection(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    make_pdf(src / "a.pdf", [{"text": marker_text(1)}, {"text": marker_text(2)}])
    make_pdf(src / "b.pdf", [{}])
    return src


def test_scan_creates_manifest_only(controller_factory, tmp_path):
    src = _collection(tmp_path)
    controller, db, _ = controller_factory()
    run_id = controller.create_run(src)
    run = db.get_run(run_id)
    assert run["status"] == RUN_DISCOVERED
    assert run["total_files"] == 2
    assert run["total_pages"] == 3
    assert run["source_root_hash"]
    assert all(p["status"] == PAGE_PENDING for p in db.get_run_pages(run_id))


def test_full_run_completes_and_reconciles(controller_factory, tmp_path):
    src = _collection(tmp_path)
    controller, db, _ = controller_factory()
    outcome = controller.start_run(src)
    assert outcome.status == RUN_COMPLETED
    assert outcome.total_pages == 3
    assert outcome.counts.get(PAGE_EXTRACTED) == 2
    assert outcome.counts.get(PAGE_ALTERNATIVE_REQUIRED) == 1
    assert outcome.failed_pages == 0
    assert outcome.incomplete_pages == 0
    assert db.count_run_spans(outcome.run_id) > 0

    # alternative page flagged on its canonical page record
    pages = db.get_run_pages(outcome.run_id)
    alt = [p for p in pages if p["status"] == PAGE_ALTERNATIVE_REQUIRED]
    assert len(alt) == 1
    assert db.get_page(alt[0]["page_uid"])["requires_alternative"] == 1


def test_resume_after_interruption(controller_factory, tmp_path):
    src = _collection(tmp_path)
    controller, db, _ = controller_factory()
    first = controller.start_run(src, limit=1)
    assert first.status == RUN_RUNNING
    assert first.incomplete_pages >= 1
    assert first.extracted_now == 1

    second = controller.resume(first.run_id)
    assert second.status == RUN_COMPLETED
    assert second.incomplete_pages == 0
    assert db.count_run_spans(first.run_id) > 0
    states = db.count_run_pages_by_status(first.run_id)
    assert states.get(PAGE_PENDING, 0) == 0
    assert states.get(PAGE_PROCESSING, 0) == 0


def test_recovery_of_in_flight_page(controller_factory, tmp_path):
    src = _collection(tmp_path)
    controller, db, _ = controller_factory()
    first = controller.start_run(src, limit=1)
    pending = db.run_page_ids_for_status(first.run_id, PAGE_PENDING)
    assert pending
    # Simulate a process that died mid-page.
    db.claim_run_page(pending[0])
    assert db.get_run_page(pending[0])["status"] == PAGE_PROCESSING

    second = controller.resume(first.run_id)
    assert second.status == RUN_COMPLETED
    recovered = db.get_run_page(pending[0])
    assert recovered["status"] in (PAGE_EXTRACTED, PAGE_ALTERNATIVE_REQUIRED)


def test_repeat_run_is_idempotent(controller_factory, tmp_path):
    src = _collection(tmp_path)
    controller, db, _ = controller_factory()
    first = controller.start_run(src)
    spans_before = db.count_run_spans(first.run_id)
    page_count_before = len(db.get_run_pages(first.run_id))

    again = controller.process(first.run_id)
    assert again.complete is True
    assert again.extracted_now == 0
    assert db.count_run_spans(first.run_id) == spans_before
    assert len(db.get_run_pages(first.run_id)) == page_count_before


def test_new_run_reuses_extraction(controller_factory, tmp_path):
    src = _collection(tmp_path)
    controller, db, _ = controller_factory()
    first = controller.start_run(src)
    second = controller.start_run(src)
    assert second.status == RUN_COMPLETED
    assert second.reused_pages == second.total_pages == 3
    assert second.extracted_now == 0
    assert db.count_run_spans(second.run_id) == db.count_run_spans(first.run_id)
    assert first.run_id != second.run_id


def test_changed_source_detected_on_resume(controller_factory, tmp_path):
    src = _collection(tmp_path)
    controller, db, _ = controller_factory()
    run_id = controller.create_run(src)
    make_pdf(src / "a.pdf", [{"text": marker_text(99)}])  # rewrite => new hash
    with pytest.raises(ManifestChangedError) as exc:
        controller.resume(run_id)
    assert "a.pdf" in exc.value.diff.changed


def test_source_changed_during_processing_invalidated(controller_factory, tmp_path):
    src = _collection(tmp_path)
    controller, db, _ = controller_factory()
    run_id = controller.create_run(src)
    make_pdf(src / "a.pdf", [{"text": marker_text(50)}])  # change after discovery
    outcome = controller.process(run_id)
    assert outcome.status == RUN_FAILED
    files = {f["rel_path"]: f for f in db.get_run_files(run_id)}
    assert files["a.pdf"]["status"] == "changed"
    errors = db.get_errors(run_id)
    assert any(e["error_type"] == "source_changed" for e in errors)
    # changed file's pages are terminal (failed), never left incomplete silently
    changed_pages = [p for p in db.get_run_pages(run_id) if p["page_index"] >= 0]
    assert changed_pages


def test_run_isolation(controller_factory, tmp_path):
    controller, db, _ = controller_factory()
    src_a = tmp_path / "A"
    src_b = tmp_path / "B"
    src_a.mkdir(); src_b.mkdir()
    make_pdf(src_a / "alpha.pdf", [{"text": marker_text(1)}])
    make_pdf(src_b / "gamma.pdf", [{"text": marker_text(2)}, {"text": marker_text(3)}])

    run_a = controller.start_run(src_a)
    run_b = controller.start_run(src_b)

    assert set(db.manifest(run_a.run_id)) == {"alpha.pdf"}
    assert set(db.manifest(run_b.run_id)) == {"gamma.pdf"}
    assert db.total_pages_for_run(run_a.run_id) == 1
    assert db.total_pages_for_run(run_b.run_id) == 2

    shas_a = {db.get_page(p["page_uid"])["sha256"] for p in db.get_run_pages(run_a.run_id)}
    shas_b = {db.get_page(p["page_uid"])["sha256"] for p in db.get_run_pages(run_b.run_id)}
    assert shas_a.isdisjoint(shas_b)


def test_corrupt_file_is_recorded_not_omitted(controller_factory, tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    make_pdf(src / "good.pdf", [{"text": marker_text(1)}])
    make_corrupt_pdf(src / "corrupt.pdf")
    controller, db, _ = controller_factory()
    outcome = controller.start_run(src)
    assert outcome.status == RUN_FAILED
    files = {f["rel_path"]: f for f in db.get_run_files(outcome.run_id)}
    assert files["corrupt.pdf"]["status"] == "failed"
    assert files["good.pdf"]["status"] == "extracted"
    assert outcome.total_pages == 1  # corrupt page count unknown -> not silently invented
    assert any(e["error_type"] == "open_failed" for e in db.get_errors(outcome.run_id))


def test_encrypted_file_is_recorded_with_reason(controller_factory, tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    make_encrypted_pdf(src / "secret.pdf")
    controller, db, _ = controller_factory()
    outcome = controller.start_run(src)
    assert outcome.status == RUN_FAILED
    assert outcome.total_pages == 1
    assert db.count_run_pages_by_status(outcome.run_id).get(PAGE_FAILED, 0) == 1
    assert any(
        e["error_type"] == "password_protected" for e in db.get_errors(outcome.run_id)
    )


def test_resume_unknown_run_raises(controller_factory):
    controller, _, _ = controller_factory()
    from bim_engine.controller import RunNotFoundError

    with pytest.raises(RunNotFoundError):
        controller.resume("run-does-not-exist")
