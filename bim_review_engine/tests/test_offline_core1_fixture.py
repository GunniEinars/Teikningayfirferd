"""Offline Core 1 twelve-page end-to-end fixture test.

Runs the actual indexing entry point with OCR enabled and a deterministic
per-page OCR engine. The fixture is documented in
``tests/_offline_core1_fixture.py``. Real pinned-model inference is proven by
``test_offline_core1_real.py``; this test proves routing, coverage, evidence
provenance, reference integration and cache reuse across a collection.
"""

from __future__ import annotations

import json

from bim_engine.ocr_store import OcrStore
from tests._offline_core1_fixture import (
    PageDispatchEngine,
    fixture_engines,
    ocr_annotation_rows,
    run_fixture,
)


def test_twelve_page_fixture_routing_evidence_and_coverage(tmp_path):
    fixture = run_fixture(tmp_path)
    db = fixture["db"]
    run_id = fixture["run_id"]
    puids = fixture["puids"]
    engines = fixture["engines"]
    dispatcher = fixture["dispatcher"]
    outcome = fixture["outcome"]

    try:
        coverage = outcome.analysis_coverage
        assert coverage["pages_total"] == 12
        assert coverage["pages_evaluated"] == 12
        assert coverage["task_complete"] is True

        # Every registered page has a current-pass coverage disposition.
        rows = db.conn.execute(
            "SELECT page_uid, page_status, ocr_required, ocr_complete "
            "FROM analysis_run_pass_completeness "
            "WHERE analysis_run_id = ? AND pass_id = ?",
            (run_id, coverage["pass_id"]),
        ).fetchall()
        assert len(rows) == 12
        assert {str(r["page_uid"]) for r in rows} == set(puids.values())
        statuses = {str(r["page_status"]) for r in rows}
        assert statuses <= {"fully_analyzed", "partially_analyzed", "unread"}
        assert "unread" in statuses, "unreadable pages must stay visible"

        # Native-sufficient pages must not pay for OCR inference.
        for key in ("01_native_familiar", "08_native_sufficient", "11_native_sufficient"):
            assert engines.get(puids[key]) is None or engines[puids[key]].calls == []
            assert not [
                call
                for call in dispatcher.calls
                if str(call.image.page_uid) == puids[key]
            ], f"{key} unexpectedly invoked OCR"

        # Raster/mixed pages that need OCR must invoke it.
        for key in (
            "03_raster_identity_number",
            "04_mixed_number",
            "05_raster_reference",
            "06_raster_missing_identity",
            "07_blank",
            "09_low_confidence_number",
            "10_raster_no_identity",
            "12_mixed_number",
        ):
            assert [
                call
                for call in dispatcher.calls
                if str(call.image.page_uid) == puids[key]
            ], f"{key} did not invoke local OCR"

        # OCR-derived numeric annotations are persisted with provenance; the
        # low-confidence page-9 value is refused.
        annotations = ocr_annotation_rows(db, run_id)
        by_value = {
            (evidence["ocr_provenance"]["page_uid"], row["printed_value"])
            for row, evidence in annotations
        }
        assert (puids["03_raster_identity_number"], 1500.0) in by_value
        assert (puids["04_mixed_number"], 2000.0) in by_value
        assert (puids["12_mixed_number"], 2200.0) in by_value
        assert not any(
            value == 1800.0 and page == puids["09_low_confidence_number"]
            for page, value in by_value
        )
        for row, evidence in annotations:
            assert row["comparison_eligible"] == 0
            provenance = evidence["ocr_provenance"]
            assert provenance["observation_id"]
            assert provenance["confidence"] >= 0.80
            assert provenance["page_uid"]
            assert provenance["source_file_sha256"]
            assert evidence["engineering_admission"] in (
                "advisory_ocr_text",
                "geometry_corroborated",
            )

        # Low-confidence refusal is recorded on the page's evidence bridge.
        identity = db.conn.execute(
            "SELECT evidence_json FROM drawing_identities WHERE run_id = ? AND page_uid = ?",
            (run_id, puids["09_low_confidence_number"]),
        ).fetchone()
        bridge = json.loads(identity["evidence_json"] or "{}")["ocr_engineering"]
        assert bridge["refused"]["refused_low_confidence"] >= 1

        # OCR reference reaches the existing reference path.
        reference = db.conn.execute(
            'SELECT * FROM "references" WHERE run_id = ? AND normalized_identifier = ?',
            (run_id, "F-606"),
        ).fetchone()
        assert reference is not None

        # The aggregate must not claim full engineering analysis.
        assert coverage["status"] != "fully_analyzed"
        assert coverage["overall_status"] in (
            "partially_analyzed",
            "not_analyzed",
            "not_evaluated",
        )
        limitations = " | ".join(coverage["limitations"]).lower()
        assert "unread" in limitations or "annan lestur" in limitations
        assert "staðbundnu ocr" in limitations
        assert coverage["ocr_engineering_evidence"]["annotations_total"] == len(
            annotations
        )

        # Cold/warm behaviour: re-index with a fresh engine. Completed OCR work is
        # reused from the durable cache, so no new inference is paid for.
        cold_s = fixture["cold_s"]
        fresh = PageDispatchEngine(fixture_engines(puids))
        from bim_engine.ocr_integration import OcrRuntime

        fixture["controller"]._ocr_runtime = OcrRuntime(
            db=db,
            config=fixture["cfg"],
            store=OcrStore(db),
            engine=fresh,
        )
        import time

        warm_started = time.perf_counter()
        warm = fixture["controller"].reindex(run_id)
        warm_s = time.perf_counter() - warm_started

        assert fresh.calls == [], "completed OCR evidence must be reused from cache"
        warm_annotations = ocr_annotation_rows(db, run_id)
        assert len(warm_annotations) == len(annotations)
        assert warm.analysis_coverage["pages_evaluated"] == 12

        # Record honest measurements in the test output (no performance claim is
        # asserted from a deterministic fake engine).
        print(
            f"offline-core1 fixture: cold={cold_s:.3f}s warm={warm_s:.3f}s "
            f"ocr_calls={len(dispatcher.calls)} annotations={len(annotations)}"
        )
    finally:
        db.close()


def test_region_disposition_is_reconciled_without_claiming_unread_work(tmp_path):
    """33 required regions = 9 text reads + 24 content-bearing no-text regions.

    The 12-page fixture's deterministic OCR engine only emits the lines a page
    is configured to contain. GENERALIZATION-3F added one top title-block prior
    to each of the five OCR-required pages (28 -> 33 regions); its text remains
    body-independent. The 24 ``no_text`` regions have inspection status
    ``content_no_text``: the region was inspected and visibly contains content,
    but OCR recognized no text. They are not ``inspected_no_text`` (a confidently
    blank region), not a successful text read, and not silently dropped/pending.
    No region is left pending or running, and no blank-inspection outcome is
    invented for this fixture.
    """

    fixture = run_fixture(tmp_path)
    db = fixture["db"]
    run_id = fixture["run_id"]
    try:
        rows = db.conn.execute(
            "SELECT r.status, COUNT(*) AS n FROM ocr_regions r "
            "JOIN ocr_runs u ON u.run_id = r.run_id "
            "WHERE u.analysis_run_id = ? GROUP BY r.status",
            (run_id,),
        ).fetchall()
        counts = {str(r["status"]): int(r["n"]) for r in rows}
        assert counts.get("completed", 0) == 9
        assert counts.get("no_text", 0) == 24
        assert counts.get("pending", 0) == 0
        assert counts.get("running", 0) == 0
        assert sum(counts.values()) == 33

        inspection_rows = db.conn.execute(
            "SELECT r.inspection_status, COUNT(*) AS n FROM ocr_regions r "
            "JOIN ocr_runs u ON u.run_id = r.run_id "
            "WHERE u.analysis_run_id = ? GROUP BY r.inspection_status",
            (run_id,),
        ).fetchall()
        inspection = {
            str(row["inspection_status"]): int(row["n"]) for row in inspection_rows
        }
        assert inspection.get("text_present", 0) == 9
        assert inspection.get("content_no_text", 0) == 24
        assert inspection.get("inspected_no_text", 0) == 0
        assert inspection.get("not_inspected", 0) == 0
        assert inspection.get("ocr_failed", 0) == 0

        coverage = fixture["outcome"].analysis_coverage
        assert coverage["ocr_regions_total"] == 33
        assert coverage["ocr_regions_completed"] == 9
        assert coverage["ocr_regions_no_text"] == 24
        assert coverage["ocr_regions_inspected_no_text"] == 0
        # The existing truth label counts no-text inspection as not-read; it is
        # not reclassified as a successful text read.
        assert coverage["ocr_regions_unread"] == 24
        assert coverage["ocr_completed_pages"] == 3
    finally:
        db.close()


def test_fixture_native_findings_are_not_duplicated_by_ocr(tmp_path):
    fixture = run_fixture(tmp_path)
    db = fixture["db"]
    run_id = fixture["run_id"]
    puids = fixture["puids"]
    try:
        # Native identity for page 1 remains a single row and is not replaced by
        # an OCR alternative.
        identity = db.conn.execute(
            "SELECT full_identifier, titleblock_identifier, identifier_source "
            "FROM drawing_identities WHERE run_id = ? AND page_uid = ?",
            (run_id, puids["01_native_familiar"]),
        ).fetchone()
        assert identity is not None
        assert identity["full_identifier"] == "A-101"
        assert identity["titleblock_identifier"] == "A-101"

        # One canonical identity row per page; no OCR-only duplicate stream.
        count = db.conn.execute(
            "SELECT COUNT(*) AS n FROM drawing_identities WHERE run_id = ? AND page_uid = ?",
            (run_id, puids["01_native_familiar"]),
        ).fetchone()["n"]
        assert count == 1
    finally:
        db.close()
