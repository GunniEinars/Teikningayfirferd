"""Offline Core 1R-D: semantic invalidation of legacy engineering evidence.

The tests start from a persisted legacy record rather than an empty database: a
chain whose comparison-relevant element identity came from OCR but which the
pre-1R-C implementation labelled native, plus a derived visual finding and an
accepted human review. The current engine must refuse to reuse that chain, defer
the comparison, preserve the review as stale history, and re-derive the evidence
under the current admission rules without repeating cached OCR inference.
"""

from __future__ import annotations

import json
from dataclasses import replace

from bim_engine.constants import (
    CONF_POSSIBLE,
    DIM_DIRECTION_HORIZONTAL,
    REVIEW_KIND_VISUAL,
    SEV_INQUIRY,
    SKILL_DIMENSION_CONSISTENCY,
    SKILL_DIMENSION_CONSISTENCY_VERSION,
    VCAT_DIMENSION_CONFLICT,
)
from bim_engine.detection import DetectionController
from bim_engine.index_store import IndexStore
from bim_engine.indexing import IndexingController
from bim_engine.native_dimension_comparison import (
    NATIVE_DIMENSION_COMPARISON_EVENT_KIND,
    NATIVE_DIMENSION_COMPARISON_VERSION,
    _ensure_visual_run,
    run_native_dimension_comparison,
)
from bim_engine.ocr_integration import OcrRuntime
from bim_engine.ocr_store import OcrStore
from bim_engine.report_pdf import ReportOptions, build_review_report_pdf, collect_report_data
from bim_engine.review_contract import build_review_contract
from bim_engine.review_mutation import apply_review
from bim_engine.skill_dimension import native_tagged_dimension_observations
from bim_engine.storage import Database, utcnow
from bim_engine.tagged_dimensions import (
    CHAIN_EVIDENCE_ADMISSION_VERSION,
    chain_evidence_compatibility,
)
from bim_engine.visual_store import VisualStore
from tests._offline_core1r_fixture import (
    FakeOcrEngine,
    annotation_rows,
    build_tagged_column_pdf,
    chain_rows,
    raster_mark_bbox,
    raster_number_bbox,
    run_ocr_pdf_run,
)


IDENTIFIER_A = "21031-TC-902-20000-1-00-A41"
IDENTIFIER_B = "21031-TC-902-20000-1-00-A42"


def _raster_mark_pair(tmp_path, *, b_size: int = 550):
    """A native A sheet and a B sheet whose explicit S2 exists only as pixels."""

    pdfs = {
        "a.pdf": lambda p: build_tagged_column_pdf(
            p, number=IDENTIFIER_A, size=500
        ),
        "b.pdf": lambda p: build_tagged_column_pdf(
            p,
            number=IDENTIFIER_B,
            size=b_size,
            raster_mark=True,
            include_mark=False,
        ),
    }

    def engine_for(rel_path, _builder):
        if rel_path == "a.pdf":
            return FakeOcrEngine(number=IDENTIFIER_A)
        return FakeOcrEngine(
            number=IDENTIFIER_B,
            absolute_lines=(("S2", raster_mark_bbox(), 0.95),),
        )

    return run_ocr_pdf_run(tmp_path, pdfs, engine_for=engine_for)


def _ocr_native_pair(tmp_path, *, a_size: int, b_size: int):
    """A native mark on both sheets with the B width number in raster text."""

    pdfs = {
        "a.pdf": lambda p: build_tagged_column_pdf(
            p, number=IDENTIFIER_A, size=a_size
        ),
        "b.pdf": lambda p: build_tagged_column_pdf(
            p,
            number=IDENTIFIER_B,
            size=b_size,
            raster_width=True,
        ),
    }

    def engine_for(rel_path, _builder):
        if rel_path == "a.pdf":
            return FakeOcrEngine(number=IDENTIFIER_A)
        return FakeOcrEngine(
            number=IDENTIFIER_B,
            absolute_lines=((str(int(b_size)), raster_number_bbox(b_size), 0.95),),
        )

    return run_ocr_pdf_run(tmp_path, pdfs, engine_for=engine_for)


def _install_legacy_ocr_identity_fixture(
    db: Database,
    run_id: str,
    *,
    source_page_uid: str,
    target_page_uid: str,
    value: float = 550.0,
) -> tuple[str, int]:
    """Persist the exact unsafe pre-1R-C evidence shape plus an accepted review.

    This is a faithful legacy record: the element identity ``S2`` exists only as
    OCR text, but the persisted chain claims a native dimension reading and has
    no per-component provenance or evidence-admission version. The visual
    finding is labelled as a native V1 comparison, exactly as the old
    implementation would have produced it.
    """

    now = utcnow()
    payload = {
        "boundaries": [357.48, 400.0, 428.35, 470.87],
        "dimension_line": 360.0,
        "orientation": "H",
        "values": [value],
        "texts": [str(int(value))],
        "extension_ticks": [],
        # Deliberately no evidence_admission_version / component_provenance:
        # that is the legacy row shape that must never be inferred as native.
        "evidence_origin": "native",
    }
    for property_name, direction in (
        ("cross_section_width", "horizontal"),
        ("cross_section_depth", "vertical"),
    ):
        db.conn.execute(
            """
            INSERT INTO dimension_chains
                (chain_key, run_id, page_uid, element_mark, element_type,
                 property_name, direction, value, unit, unit_basis, scale,
                 footprint_json, chain_json, leader_json, tag_bbox_json,
                 evidence_text, validation_status, validation_note,
                 extractor_version, created_at)
            VALUES (?, ?, ?, 'S2', 'column', ?, ?, ?, 'mm',
                    'printed_mm_declaration', '1:50', ?, ?, '[]', '[]',
                    'legacy OCR-supplied S2 chain', 'validated', '', '2.0.0', ?)
            """,
            (
                f"legacy-1rd-{property_name}",
                run_id,
                target_page_uid,
                property_name,
                direction,
                value,
                json.dumps([400.0, 300.0, 428.35, 328.35]),
                json.dumps(payload, sort_keys=True),
                now,
            ),
        )
    db.conn.commit()

    store = VisualStore(db)
    meta = IndexStore(db).get_index_meta(run_id)
    vrid = _ensure_visual_run(
        store,
        run_id,
        index_digest=str((meta["digest"] if meta else "") or ""),
        input_digest="offline-core1rd-legacy-fixture",
    )
    store.set_visual_run_status(vrid, "completed", completed=True)
    comparison = {
        "pipeline": "v1_native",
        "scope": "type_level",
        "element_type": "column",
        "element_identifier": "COLUMN TYPE S2",
        "property_name": "cross_section_width",
        "direction": "horizontal",
        "comparison_method": "skill_dimension.compare_dimension_pairs",
        "comparison_engine_version": "1.2.0",
        "evidence_class": "verified",
        "provenance_class": "deterministic_native",
        "ocr_assisted": False,
        "source_value": 500.0,
        "target_value": value,
        "source_unit": "mm",
        "target_unit": "mm",
        "source_raw_value": "500",
        "target_raw_value": str(int(value)),
    }
    finding_id, _created = store.upsert_visual_finding(
        vrid,
        run_id,
        fingerprint="offline-core1rd-legacy-ocr-s2",
        category=VCAT_DIMENSION_CONFLICT,
        confidence=CONF_POSSIBLE,
        severity=SEV_INQUIRY,
        title_is="Mögulegt ósamræmi í málsetningu (breidd)",
        summary_is="S2 breidd 500 mm á móti 550 mm.",
        detail_is=(
            "Legacy record: the element identity came from OCR text but the "
            "persisted chain was labelled native."
        ),
        reviewer_action_is="Yfirfara málsetningu.",
        uncertainty_is="Vísbending sem krefst verkfræðilegrar yfirferðar.",
        source_identifier=IDENTIFIER_A,
        source_page_uid=source_page_uid,
        target_identifiers=[IDENTIFIER_B],
        target_page_uids=[target_page_uid],
        comparison=comparison,
        observation_id=None,
        provider="deterministic",
        model=None,
        prompt_version=NATIVE_DIMENSION_COMPARISON_VERSION,
        response_schema_version=NATIVE_DIMENSION_COMPARISON_VERSION,
        duplicate_of_finding_id=None,
        duplicate_group_key=None,
        skill_id=SKILL_DIMENSION_CONSISTENCY,
        skill_version=SKILL_DIMENSION_CONSISTENCY_VERSION,
    )
    apply_review(
        db,
        run_id=run_id,
        finding_kind=REVIEW_KIND_VISUAL,
        finding_id=finding_id,
        new_status="accepted",
        note="historical operator acceptance",
        reviewed_by="operator",
    )
    # The old application recorded its completed comparison pass. Keeping that
    # event is what makes the stale-version gate meaningful on a real legacy DB.
    db.add_event(
        run_id,
        NATIVE_DIMENSION_COMPARISON_EVENT_KIND,
        json.dumps(
            {
                "status": "completed",
                "run_id": run_id,
                "version": "1.2.0",
                "index_digest": str((meta["digest"] if meta else "") or ""),
                "visual_run_id": vrid,
                "pairs_considered": 1,
                "pairs_admitted": 1,
                "findings_inserted": 1,
                "advisory_candidates": 1,
            },
            sort_keys=True,
        ),
    )
    return vrid, finding_id


def _finding_projection(contract: dict, finding_id: int) -> dict:
    return next(
        item
        for item in contract["findings"]
        if item.get("kind") == "visual_finding"
        and int(item["finding_id"]) == int(finding_id)
    )


def test_legacy_ocr_identity_chain_is_revalidated_not_reused(tmp_path):
    db, cfg, run_id, mapping, dispatcher, _outcome, _detection = _raster_mark_pair(
        tmp_path, b_size=550
    )
    a_page = mapping["a.pdf"]
    b_page = mapping["b.pdf"]
    try:
        # The corrected engine already refuses the OCR-only S2 identity.
        assert chain_rows(db, run_id, b_page) == []
        assert dispatcher.calls, "the raster S2 sheet must have used local OCR"

        legacy_vrid, finding_id = _install_legacy_ocr_identity_fixture(
            db,
            run_id,
            source_page_uid=a_page,
            target_page_uid=b_page,
        )
        assert legacy_vrid
    finally:
        db.close()

    # Re-open as a fresh process would: the persisted legacy evidence is the
    # starting state, not an empty fixture.
    db = Database(cfg.db_path)
    try:
        store = IndexStore(db)
        assert store.evidence_revalidation_pages(run_id) == [b_page]

        # V1 (native-only) and V2 (include_ocr=False) must both exclude the row.
        assert native_tagged_dimension_observations(
            db, run_id, b_page, source_identifier=IDENTIFIER_B
        ) == ()
        assert native_tagged_dimension_observations(
            db,
            run_id,
            b_page,
            source_identifier=IDENTIFIER_B,
            include_ocr=True,
        ) == ()

        report = run_native_dimension_comparison(
            db, run_id, config=cfg, index_store=store
        )
        assert report.status == "deferred_evidence_incompatible"
        assert "engineering_evidence_version_incompatible" in (report.reason or "")
        assert report.pairs_considered == 0
        assert report.findings_inserted == 0

        contract = build_review_contract(db, run_id)
        item = _finding_projection(contract, finding_id)
        assert item["machine_stale"] is True
        assert item["review_status"] == "accepted"
        assert item["review_note"] == "historical operator acceptance"
        native = contract["coverage"]["native_dimension_comparison"]
        assert native["stale_evidence"] is True
        assert native["engineering_complete"] is False
        assert contract["analysis_coverage"]["overall_status"] == "partially_analyzed"
        assert contract["counts"]["confirmed_current"] == 0
        assert contract["counts"]["stale"] >= 1

        data = collect_report_data(db, run_id, ReportOptions(scope="all"))
        assert not data["groups"]["confirmed"]
        stale_titles = {row["title_is"] for row in data["groups"]["stale"]}
        assert "Mögulegt ósamræmi í málsetningu (breidd)" in stale_titles
        pdf_path = tmp_path / "legacy-report.pdf"
        build_review_report_pdf(
            db, run_id, options=ReportOptions(scope="all"), output_path=pdf_path
        )
        assert pdf_path.exists() and pdf_path.stat().st_size > 1000

        # Interrupt after invalidation but before any page work completes: the
        # old chain must not be treated as current and the page stays pending.
        controller = IndexingController(db, cfg)
        interrupted = controller.index_run(run_id, limit=0)
        assert interrupted.status == "running"
        assert interrupted.pending >= 1
        assert store.evidence_revalidation_pages(run_id) == [b_page]
        assert _finding_projection(
            build_review_contract(db, run_id), finding_id
        )["machine_stale"] is True

        # Resume with the same verified OCR cache. No new inference may occur.
        calls_before = len(dispatcher.calls)
        controller = IndexingController(db, cfg)
        controller._ocr_runtime = OcrRuntime(
            db=db, config=cfg, store=OcrStore(db), engine=dispatcher
        )
        resumed = controller.index_run(run_id)
        assert resumed.complete and resumed.failed == 0
        assert len(dispatcher.calls) == calls_before, (
            "revalidating derived engineering evidence must reuse the OCR cache"
        )
        assert store.evidence_revalidation_pages(run_id) == []
        assert chain_rows(db, run_id, b_page) == []

        # Re-run detection. The unsupported OCR-identity finding is not
        # re-created; the historic row and its accepted review survive as stale.
        detection = DetectionController(db, cfg).detect(run_id)
        report_after = detection.native_dimension_comparison
        assert report_after["status"] == "completed"
        assert report_after["ocr_assisted_findings"] == 0
        assert report_after["findings_inserted"] == 0
        rows = db.conn.execute(
            "SELECT * FROM visual_findings WHERE run_id = ?", (run_id,)
        ).fetchall()
        assert len(rows) == 1
        assert int(rows[0]["visual_finding_id"]) == finding_id
        assert rows[0]["review_status"] == "accepted"
        contract_after = build_review_contract(db, run_id)
        item_after = _finding_projection(contract_after, finding_id)
        assert item_after["machine_stale"] is True
        assert item_after["review_status"] == "accepted"
        assert contract_after["coverage"]["native_dimension_comparison"][
            "stale_evidence"
        ] is False
        assert contract_after["counts"]["confirmed_current"] == 0
        assert contract_after["counts"]["stale"] == 1

        # Idempotent repetition: no duplicate finding and no extra OCR inference.
        calls_before_repeat = len(dispatcher.calls)
        repeated = controller.index_run(run_id)
        assert repeated.complete
        assert len(dispatcher.calls) == calls_before_repeat
        assert db.conn.execute(
            "SELECT COUNT(*) FROM visual_findings WHERE run_id = ?", (run_id,)
        ).fetchone()[0] == 1
    finally:
        db.close()


def test_legacy_ocr_annotation_requires_revalidation(tmp_path):
    db, cfg, run_id, mapping, dispatcher, _outcome, _detection = _ocr_native_pair(
        tmp_path, a_size=500, b_size=550
    )
    b_page = mapping["b.pdf"]
    try:
        annotations = annotation_rows(db, run_id, b_page)
        ocr_rows = [
            row for row in annotations if row["evidence"].get("evidence_origin") == "ocr"
        ]
        assert ocr_rows
        assert all(
            row["evidence"].get("ocr_engineering_version") == "1.2.0"
            for row in ocr_rows
        )
        assert IndexStore(db).evidence_revalidation_pages(run_id) == []

        # Remove the semantic marker as the pre-1R-C persisted row would lack it.
        for row in ocr_rows:
            evidence = dict(row["evidence"])
            evidence.pop("ocr_engineering_version", None)
            db.conn.execute(
                "UPDATE dimension_annotations SET evidence_json = ? "
                "WHERE annotation_key = ?",
                (json.dumps(evidence, sort_keys=True), row["annotation_key"]),
            )
        db.conn.commit()
        store = IndexStore(db)
        assert store.evidence_revalidation_pages(run_id) == [b_page]
        report = run_native_dimension_comparison(
            db, run_id, config=cfg, index_store=store
        )
        assert report.status == "deferred_evidence_incompatible"

        calls_before = len(dispatcher.calls)
        controller = IndexingController(db, cfg)
        controller._ocr_runtime = OcrRuntime(
            db=db, config=cfg, store=OcrStore(db), engine=dispatcher
        )
        outcome = controller.index_run(run_id)
        assert outcome.complete
        assert len(dispatcher.calls) == calls_before
        assert store.evidence_revalidation_pages(run_id) == []
        refreshed = [
            row
            for row in annotation_rows(db, run_id, b_page)
            if row["evidence"].get("evidence_origin") == "ocr"
        ]
        assert refreshed
        assert all(
            row["evidence"].get("ocr_engineering_version") == "1.2.0"
            for row in refreshed
        )
    finally:
        db.close()


def test_admission_version_and_provenance_fail_closed():
    provenance = {
        "dimension_value": "native",
        "element_mark": "native",
        "element_class_note": "native",
        "unit_declaration": "native",
        "scale": "native",
        "footprint_geometry": "native",
        "leader": "native",
        "dimension_terminations": "native",
        "comparison_context": "native",
    }
    current = {
        "evidence_origin": "native",
        "evidence_admission_version": CHAIN_EVIDENCE_ADMISSION_VERSION,
        "comparison_context_origin": "native",
        "component_provenance": provenance,
    }
    assert chain_evidence_compatibility(current) == (True, "current")
    assert chain_evidence_compatibility(
        {**current, "evidence_admission_version": "0.9.0"}
    )[0] is False
    assert chain_evidence_compatibility(
        {**current, "evidence_admission_version": None}
    )[0] is False
    assert chain_evidence_compatibility(
        {key: value for key, value in current.items() if key != "component_provenance"}
    )[0] is False
    assert chain_evidence_compatibility(
        {**current, "component_provenance": {"dimension_value": "native"}}
    )[0] is False
    assert chain_evidence_compatibility(
        {
            **current,
            "component_provenance": {
                **provenance,
                "element_mark": "ocr",
            },
        }
    )[0] is False


def test_current_ocr_assisted_evidence_is_not_invalidated(tmp_path):
    db, cfg, run_id, mapping, _dispatcher, outcome, detection = _ocr_native_pair(
        tmp_path, a_size=500, b_size=550
    )
    try:
        assert IndexStore(db).evidence_revalidation_pages(run_id) == []
        assert outcome.complete
        assert detection.native_dimension_comparison["status"] == "completed"
        assert detection.native_dimension_comparison["ocr_assisted_findings"] == 1
        contract = build_review_contract(db, run_id)
        items = [
            item
            for item in contract["findings"]
            if item.get("producer") == "v1_ocr_assisted"
        ]
        assert items
        assert all(item["machine_stale"] is False for item in items)
        width = next(
            row
            for row in chain_rows(db, run_id, mapping["b.pdf"])
            if row["property_name"] == "cross_section_width"
        )
        assert width["chain"]["evidence_admission_version"] == (
            CHAIN_EVIDENCE_ADMISSION_VERSION
        )
        assert width["chain"]["evidence_origin"] == "ocr"
        assert width["chain"]["comparison_context_origin"] == "native"
        compatible, reason = chain_evidence_compatibility(width["chain"])
        assert compatible and reason == "current"
    finally:
        db.close()


def test_native_only_pages_are_not_reprocessed(tmp_path):
    pdfs = {
        "a.pdf": lambda p: build_tagged_column_pdf(
            p, number=IDENTIFIER_A, size=500
        ),
        "b.pdf": lambda p: build_tagged_column_pdf(
            p, number=IDENTIFIER_B, size=500
        ),
    }

    def engine_for(rel_path, _builder):
        return FakeOcrEngine(number=IDENTIFIER_A if rel_path == "a.pdf" else IDENTIFIER_B)

    db, cfg, run_id, mapping, dispatcher, outcome, _detection = run_ocr_pdf_run(
        tmp_path, pdfs, engine_for=engine_for
    )
    try:
        assert outcome.complete
        assert chain_rows(db, run_id, mapping["a.pdf"])
        assert IndexStore(db).evidence_revalidation_pages(run_id) == []
        calls_before = len(dispatcher.calls)
        second = IndexingController(db, cfg).index_run(run_id)
        assert second.complete and second.indexed_now == 0
        assert len(dispatcher.calls) == calls_before
        native = native_tagged_dimension_observations(
            db, run_id, mapping["a.pdf"], source_identifier=IDENTIFIER_A
        )
        assert {o.property_name for o in native} == {
            "cross_section_width",
            "cross_section_depth",
        }
    finally:
        db.close()


def test_ocr_disabled_cannot_promote_a_legacy_ocr_chain_to_native(tmp_path):
    db, cfg, run_id, mapping, _dispatcher, _outcome, _detection = _raster_mark_pair(
        tmp_path, b_size=550
    )
    a_page = mapping["a.pdf"]
    b_page = mapping["b.pdf"]
    try:
        _legacy_vrid, finding_id = _install_legacy_ocr_identity_fixture(
            db, run_id, source_page_uid=a_page, target_page_uid=b_page
        )
    finally:
        db.close()

    native_cfg = replace(
        cfg,
        ocr_experimental_enabled=False,
        ocr_fusion_enabled=False,
        ocr_engineering_comparison_enabled=False,
    )
    db = Database(native_cfg.db_path)
    try:
        assert IndexStore(db).evidence_revalidation_pages(run_id) == [b_page]
        outcome = IndexingController(db, native_cfg).index_run(run_id)
        assert outcome.complete and outcome.failed == 0
        assert IndexStore(db).evidence_revalidation_pages(run_id) == []
        assert chain_rows(db, run_id, b_page) == []
        assert native_tagged_dimension_observations(
            db,
            run_id,
            b_page,
            source_identifier=IDENTIFIER_B,
            include_ocr=True,
        ) == ()
        detection = DetectionController(db, native_cfg).detect(run_id)
        assert detection.native_dimension_comparison is None
        contract = build_review_contract(db, run_id)
        item = _finding_projection(contract, finding_id)
        assert item["machine_stale"] is True
        assert item["review_status"] == "accepted"
        assert contract["coverage"]["native_dimension_comparison"][
            "stale_evidence"
        ] is False
    finally:
        db.close()
