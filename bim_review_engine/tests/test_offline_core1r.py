"""Offline Core 1R: OCR-assisted engineering consumption and truthful limits.

The primary tests use real synthetic PDFs, the production extract/index/detect
controllers and a deterministic local OCR fixture engine. The OCR number is the
only input that is not native; every geometric corroboration gate is native and
independent. A high OCR confidence alone is never accepted.

Real pinned-model inference over the same geometry is exercised separately in
``test_offline_core1r_real.py`` (isolated OCR environment).
"""

from __future__ import annotations

import json
from pathlib import Path

import fitz
import pytest

from bim_engine.analysis_coverage import build_coverage_summary
from bim_engine.constants import CSTATE_COMPARABLE_DIFFERENT, CSTATE_COMPARABLE_EQUAL
from bim_engine.ocr_engineering_evidence import (
    COMPARISON_ADMITTED,
    ENGINEERING_LEVEL_A,
    ENGINEERING_LEVEL_B,
    ENGINEERING_LEVEL_C,
    admitted_dimension_spans,
    comparison_candidate_spans,
    enrich_annotation_provenance,
)
from bim_engine.ocr_evidence import OcrObservation
from bim_engine.ocr_fusion import CONFLICT, OCR_ONLY, FusionLink, FusionResult
from bim_engine.report_pdf import (
    ReportOptions,
    build_review_report_pdf,
    collect_report_data,
)
from bim_engine.review_contract import build_review_contract
from bim_engine.skill_dimension import native_tagged_dimension_observations
from bim_engine.tagged_dimensions import (
    detect_tagged_dimension_evidence,
    is_supported_dimension_number_text,
)
from tests._offline_core1r_fixture import (
    FakeOcrEngine,
    annotation_rows,
    build_tagged_column_pdf,
    chain_rows,
    raster_mark_bbox,
    raster_number_bbox,
    run_ocr_pdf_run,
)
from bim_engine.extraction import extract_page


def _engine_for(number: str, size: int, *, confidence: float = 0.95):
    bbox = raster_number_bbox(size)
    return FakeOcrEngine(
        number=number,
        absolute_lines=((str(int(size)), bbox, confidence),),
    )


def _pair(
    tmp_path,
    *,
    a_size: int,
    b_size: int,
    b_raster: bool = True,
    b_geometry: bool = True,
    confidence: float = 0.95,
):
    pdfs = {
        "a.pdf": lambda p: build_tagged_column_pdf(
            p, number="21031-TC-902-20000-1-00-A41", size=a_size
        ),
        "b.pdf": lambda p: build_tagged_column_pdf(
            p,
            number="21031-TC-902-20000-1-00-A42",
            size=b_size,
            raster_width=b_raster,
            include_geometry=b_geometry,
        ),
    }

    def engine_for(rel_path, _builder):
        if rel_path == "a.pdf":
            # Native-sufficient page: configured but must never be called.
            return _engine_for("21031-TC-902-20000-1-00-A41", a_size)
        return _engine_for("21031-TC-902-20000-1-00-A42", b_size, confidence=confidence)

    return run_ocr_pdf_run(tmp_path, pdfs, engine_for=engine_for)


def _comparison_rows(db, run_id: str):
    rows = []
    for row in db.conn.execute(
        "SELECT * FROM visual_comparisons WHERE run_id = ? ORDER BY comparison_id",
        (run_id,),
    ):
        rows.append({**dict(row), "deterministic": json.loads(row["deterministic_json"] or "{}")})
    return rows


def _finding_rows(db, run_id: str):
    rows = []
    for row in db.conn.execute(
        "SELECT * FROM visual_findings WHERE run_id = ? ORDER BY visual_finding_id",
        (run_id,),
    ):
        rows.append({**dict(row), "comparison": json.loads(row["comparison_json"] or "{}")})
    return rows


def test_matching_ocr_assisted_value_is_an_equal_comparison_with_no_finding(tmp_path):
    db, cfg, run_id, mapping, dispatcher, outcome, detection = _pair(
        tmp_path, a_size=500, b_size=500
    )
    try:
        b_page = mapping["b.pdf"]
        # Native-sufficient page A must not receive OCR.
        assert not any(
            str(call.image.page_uid) == mapping["a.pdf"] for call in dispatcher.calls
        ), "the native sheet must not be OCRed"

        # The OCR-only number formed a real tagged chain only because the native
        # footprint, leader, extension ticks, scale and unit/class note agree.
        rows = chain_rows(db, run_id, b_page)
        width = next(r for r in rows if r["property_name"] == "cross_section_width")
        assert width["value"] == 500.0
        assert width["chain"]["evidence_origin"] == "ocr"
        provenance = width["chain"]["ocr_provenance"]
        assert provenance["observation_id"]
        assert provenance["ocr_confidence"] == pytest.approx(0.95)
        assert provenance["ocr_source_file_sha256"]
        assert provenance["ocr_render_id"]
        # The depth reading remains fully native.
        depth = next(r for r in rows if r["property_name"] == "cross_section_depth")
        assert depth["chain"]["evidence_origin"] == "native"

        # The annotation reports Level C and actual comparison admission.
        annotations = annotation_rows(db, run_id, b_page)
        width_ann = next(
            a for a in annotations if a["printed_value"] == 500.0 and a["orientation"] == "H"
        )
        assert width_ann["evidence"]["engineering_level"] == ENGINEERING_LEVEL_C
        assert width_ann["evidence"]["comparison_admission"] == COMPARISON_ADMITTED
        assert width_ann["comparison_eligible"] == 1
        assert width_ann["evidence"]["ocr_comparison_eligible"] is True
        assert width_ann["evidence"]["comparison_subject"]["element_mark"] == "S2"
        # Exact PDF coordinates survive the OCR bridge and the chain evidence.
        assert json.loads(width_ann["text_bbox_json"]) == pytest.approx(
            list(raster_number_bbox(500))
        )

        report = detection.native_dimension_comparison
        assert report["status"] == "completed"
        assert report["ocr_comparison_enabled"] is True
        assert report["ocr_observations"] >= 1
        assert report["ocr_assisted_comparisons"] >= 1
        assert report["different_comparisons"] == 0
        assert report["findings_inserted"] == 0
        assert report["ocr_assisted_findings"] == 0
        assert _finding_rows(db, run_id) == []

        comparisons = _comparison_rows(db, run_id)
        assert {row["comparison_state"] for row in comparisons} == {
            CSTATE_COMPARABLE_EQUAL
        }
        ocr_rows = [r for r in comparisons if r["deterministic"].get("ocr_assisted")]
        assert len(ocr_rows) == 1
        assert ocr_rows[0]["deterministic"]["pipeline"] == "v1_ocr_assisted"
        assert ocr_rows[0]["deterministic"]["evidence_authority"] == (
            "ocr_corroborated_candidate"
        )
        assert ocr_rows[0]["deterministic"]["ocr_corroborated_sides"] in (
            ["source"],
            ["target"],
        )
        width_comparison = next(
            r
            for r in comparisons
            if r["deterministic"].get("property_name") == "cross_section_width"
        )
        assert width_comparison["deterministic"]["ocr_assisted"] is True
    finally:
        db.close()


def test_contradictory_ocr_assisted_value_is_one_traceable_advisory_finding(tmp_path):
    db, cfg, run_id, mapping, _dispatcher, _outcome, detection = _pair(
        tmp_path, a_size=500, b_size=550
    )
    try:
        report = detection.native_dimension_comparison
        assert report["status"] == "completed"
        assert report["ocr_assisted_findings"] == 1
        assert report["findings_inserted"] >= 1
        assert report["advisory_candidates"] >= 1

        findings = _finding_rows(db, run_id)
        ocr_findings = [
            f for f in findings if f["comparison"].get("ocr_assisted") is True
        ]
        assert len(ocr_findings) == 1, "exactly one OCR-assisted finding"
        finding = ocr_findings[0]
        assert finding["comparison"]["property_name"] == "cross_section_width"
        assert finding["comparison"]["evidence_authority"] == (
            "ocr_corroborated_candidate"
        )
        assert finding["comparison"]["evidence_class"] == "ocr_geometry_corroborated"
        assert finding["comparison"]["ocr_corroborated_sides"] in (
            ["source"],
            ["target"],
        )
        assert finding["severity"] == "inquiry"
        assert finding["confidence"] == "possible_inconsistency"
        # The reviewer-facing text must not claim a confirmed defect and must
        # name the OCR origin.
        text = " ".join(
            str(finding.get(key) or "")
            for key in ("summary_is", "detail_is", "uncertainty_is")
        ).lower()
        assert "ocr" in text
        assert "staðfest" in text

        comparisons = _comparison_rows(db, run_id)
        different = [
            r
            for r in comparisons
            if r["comparison_state"] == CSTATE_COMPARABLE_DIFFERENT
        ]
        assert len(different) >= 1
        assert any(r["deterministic"].get("ocr_assisted") for r in different)

        # No duplicate finding stream: one finding per (subject, direction).
        keys = [
            (
                f["comparison"].get("element_identifier"),
                f["comparison"].get("property_name"),
                f["comparison"].get("direction"),
            )
            for f in findings
        ]
        assert len(keys) == len(set(keys))
    finally:
        db.close()


def test_high_confidence_without_geometry_stays_advisory(tmp_path):
    db, cfg, run_id, mapping, _dispatcher, _outcome, detection = _pair(
        tmp_path,
        a_size=500,
        b_size=500,
        b_geometry=False,
        confidence=0.99,
    )
    try:
        b_page = mapping["b.pdf"]
        assert chain_rows(db, run_id, b_page) == []
        annotations = annotation_rows(db, run_id, b_page)
        assert annotations, "the confidence-admitted OCR number is still evidence"
        ann = annotations[0]
        assert ann["evidence"]["engineering_level"] in {"A", "B"}
        assert ann["comparison_eligible"] == 0
        assert ann["evidence"]["ocr_comparison_eligible"] is False
        assert ann["evidence"]["comparison_admission"] != COMPARISON_ADMITTED

        report = detection.native_dimension_comparison
        assert report["status"] == "completed"
        assert report["ocr_observations"] == 0
        assert report["ocr_assisted_comparisons"] == 0
        assert report["different_comparisons"] == 0
        assert _finding_rows(db, run_id) == []
        # The truthful coverage projection still reports the advisory value.
        coverage = build_coverage_summary(
            db,
            run_id,
            task_complete=True,
            engineering_rules="partial",
            feature_enabled=True,
        )
        assert coverage.ocr_engineering_evidence["comparison_admitted"] == 0
        assert coverage.ocr_engineering_evidence["annotations_total"] >= 1
    finally:
        db.close()


def _observation(text: str, *, confidence: float, box) -> OcrObservation:
    return OcrObservation(
        observation_id=f"ocr-core1r-{text}-{confidence}",
        source_file_sha256="c" * 64,
        page_uid="page-1",
        page_index=0,
        region_id="region-1",
        region_key="region-1",
        role="body",
        raw_text=text,
        normalized_text=text,
        polygon=(
            (box[0], box[1]),
            (box[2], box[1]),
            (box[2], box[3]),
            (box[0], box[3]),
        ),
        bbox=box,
        pixel_polygon=(),
        confidence=confidence,
        engine="fake",
        engine_version="1.0",
        model_id="fake",
        model_sha256="0" * 64,
        manifest_id="fake",
        preprocessing="none",
        preprocessing_version="1",
        render_id="render-1",
        line_index=0,
        orientation=0,
    )


def test_conflict_alternative_is_not_promoted_to_a_chain_candidate():
    observation = _observation("500", confidence=0.99, box=raster_number_bbox(500))
    fusion = FusionResult(
        runs=(),
        links=(
            FusionLink(
                run_id=0,
                status=CONFLICT,
                text="500",
                ocr_observation_ids=(observation.observation_id,),
            ),
        ),
    )
    spans, summary = admitted_dimension_spans(
        (observation,),
        fusion=fusion,
        page_uid=observation.page_uid,
        min_confidence=0.80,
    )
    assert summary["admitted_conflict_alternative"] == 1
    assert spans and spans[0]["ocr_fusion_status"] == CONFLICT
    assert comparison_candidate_spans(spans) == []
    ocr_only = dict(spans[0], ocr_fusion_status=OCR_ONLY)
    assert comparison_candidate_spans([ocr_only]) == [ocr_only]


def test_ocr_span_without_native_geometry_is_refused_by_the_chain_detector():
    pdf = build_tagged_column_pdf(
        Path(__file__).parent / "_tmp_core1r_nogeom.pdf",
        number="21031-TC-902-20000-1-00-A41",
        size=500,
        raster_width=True,
        include_geometry=False,
    )
    try:
        doc = fitz.open(str(pdf))
        page = extract_page(doc, 0)
        doc.close()
        bbox = raster_number_bbox(500)
        ocr_span = {
            "text": "500",
            "x0": bbox[0],
            "y0": bbox[1],
            "x1": bbox[2],
            "y1": bbox[3],
            "size": 16.0,
            "direction_x": 1.0,
            "direction_y": 0.0,
            "evidence_origin": "ocr",
            "confidence": 0.99,
        }
        detection = detect_tagged_dimension_evidence(
            page_uid="p",
            spans=[*page.spans, ocr_span],
            geometry=page.vector_geometry,
            page_width=page.width_pt,
            page_height=page.height_pt,
            scale="1:50",
        )
        assert detection.chains == ()
    finally:
        pdf.unlink(missing_ok=True)
        pdf.with_suffix(".png").unlink(missing_ok=True)


def test_rotated_or_skewed_ocr_span_cannot_form_an_orthogonal_chain():
    pdf = build_tagged_column_pdf(
        Path(__file__).parent / "_tmp_core1r_rotate.pdf",
        number="21031-TC-902-20000-1-00-A41",
        size=500,
        raster_width=True,
    )
    try:
        doc = fitz.open(str(pdf))
        page = extract_page(doc, 0)
        doc.close()
        bbox = raster_number_bbox(500)
        base = {
            "text": "500",
            "x0": bbox[0],
            "y0": bbox[1],
            "x1": bbox[2],
            "y1": bbox[3],
            "size": 16.0,
            "evidence_origin": "ocr",
            "confidence": 0.99,
        }
        for direction in ((0.0, 1.0), (0.7071, 0.7071)):
            detection = detect_tagged_dimension_evidence(
                page_uid="p",
                spans=[*page.spans, dict(base, direction_x=direction[0], direction_y=direction[1])],
                geometry=page.vector_geometry,
                page_width=page.width_pt,
                page_height=page.height_pt,
                scale="1:50",
            )
            assert not [
                c
                for c in detection.chains
                if c.property_name == "cross_section_width"
                and c.chain.get("evidence_origin") == "ocr"
            ]
    finally:
        pdf.unlink(missing_ok=True)
        pdf.with_suffix(".png").unlink(missing_ok=True)


def test_native_only_output_is_unchanged_and_v2_stays_native(tmp_path):
    db, cfg, run_id, mapping, _dispatcher, _outcome, _detection = _pair(
        tmp_path, a_size=500, b_size=500
    )
    try:
        b_page = mapping["b.pdf"]
        # The V2/native drawing adapter must not inherit the OCR chain.
        native = native_tagged_dimension_observations(
            db, run_id, b_page, source_identifier=None
        )
        assert all(o.basis != "ocr_corroborated_tagged_dimension_chain" for o in native)
        # Only the native depth chain is visible to V2 on this page; the width
        # value exists only through the OCR-assisted chain and is deliberately
        # excluded unless the caller explicitly opts in.
        assert {o.property_name for o in native} == {"cross_section_depth"}
        with_ocr = native_tagged_dimension_observations(
            db, run_id, b_page, source_identifier=None, include_ocr=True
        )
        ocr_obs = [
            o
            for o in with_ocr
            if o.basis == "ocr_corroborated_tagged_dimension_chain"
        ]
        assert len(ocr_obs) == 1
        assert ocr_obs[0].property_name == "cross_section_width"
        assert ocr_obs[0].evidence_geometry["ocr_provenance"]["ocr_confidence"] == pytest.approx(
            0.95
        )
    finally:
        db.close()


def test_detection_rerun_is_idempotent_and_review_state_survives(tmp_path):
    from bim_engine.detection import DetectionController

    db, cfg, run_id, _mapping, _dispatcher, _outcome, detection = _pair(
        tmp_path, a_size=500, b_size=550
    )
    try:
        findings = _finding_rows(db, run_id)
        assert findings
        target = findings[0]
        # Record a human review decision through the existing audited path.
        from bim_engine.constants import REVIEW_KIND_VISUAL
        from bim_engine.review_mutation import apply_review

        apply_review(
            db,
            run_id=run_id,
            finding_kind=REVIEW_KIND_VISUAL,
            finding_id=target["visual_finding_id"],
            new_status="accepted",
            note="reviewed by operator",
            reviewed_by="operator",
        )
        second = DetectionController(db, cfg).detect(run_id)
        assert second.native_dimension_comparison["status"] == "completed"
        again = {f["visual_finding_id"]: f for f in _finding_rows(db, run_id)}
        assert set(again) == set(f["visual_finding_id"] for f in findings)
        assert again[target["visual_finding_id"]]["review_status"] == "accepted"
    finally:
        db.close()


def test_review_contract_and_pdf_report_state_ocr_provenance(tmp_path):
    db, cfg, run_id, _mapping, _dispatcher, _outcome, _detection = _pair(
        tmp_path, a_size=500, b_size=550
    )
    try:
        contract = build_review_contract(db, run_id)
        ocr_items = [
            item
            for item in contract["comparisons"]["items"]
            if item.get("evidence_authority") == "ocr_corroborated_candidate"
        ]
        assert ocr_items
        item = ocr_items[0]
        assert item["evidence_class"] == "ocr_geometry_corroborated"
        assert item["provenance_class"] == "deterministic_ocr_corroborated"
        assert item["comparison_pipeline"] == "v1_ocr_assisted"
        assert item["ocr_assisted"] is True
        assert (
            item["basis"]["source"] == "ocr_corroborated_tagged_dimension_chain"
            or item["basis"]["target"] == "ocr_corroborated_tagged_dimension_chain"
        )

        data = collect_report_data(db, run_id, ReportOptions())
        pdf_path = tmp_path / "report.pdf"
        build_review_report_pdf(db, run_id, options=ReportOptions(), output_path=pdf_path)
        assert pdf_path.exists() and pdf_path.stat().st_size > 1000
    finally:
        db.close()



def test_comparison_candidates_require_a_supported_dimension_value():
    """Only a bare supported dimension number may enter the chain detector."""

    def span(text: str, role: str = "body") -> dict:
        return {
            "text": text,
            "evidence_origin": "ocr",
            "ocr_fusion_status": OCR_ONLY,
            "ocr_role": role,
        }

    candidates = comparison_candidate_spans(
        [
            span("550"),
            span("S2"),
            span("5000 mm"),
            span("STEYPTAR SÚLUR S1 TIL S11"),
            span("1:50"),
            span("550", role="title_block"),
            span("550", role="notes"),
        ]
    )
    assert [item["text"] for item in candidates] == ["550"]
    assert is_supported_dimension_number_text("550")
    assert not is_supported_dimension_number_text("S2")
    assert not is_supported_dimension_number_text("5000 mm")
    assert not is_supported_dimension_number_text("STEYPTAR SÚLUR S1 TIL S11")


def _page_with_options(tmp_path, name: str, **options):
    pdf = build_tagged_column_pdf(
        Path(__file__).parent / name,
        number="21031-TC-902-20000-1-00-A41",
        size=500,
        **options,
    )
    doc = fitz.open(str(pdf))
    page = extract_page(doc, 0)
    doc.close()
    pdf.unlink(missing_ok=True)
    pdf.with_suffix(".png").unlink(missing_ok=True)
    pdf.with_suffix(".mark.png").unlink(missing_ok=True)
    return page


def test_ocr_element_mark_cannot_establish_a_native_chain(tmp_path):
    """D-1: an OCR-only S2 must not become the comparison subject."""

    page = _page_with_options(
        tmp_path, "_tmp_core1rc_mark.pdf", include_mark=False
    )
    ocr_mark = {
        "text": "S2",
        "x0": raster_mark_bbox()[0],
        "y0": raster_mark_bbox()[1],
        "x1": raster_mark_bbox()[2],
        "y1": raster_mark_bbox()[3],
        "size": 8.0,
        "direction_x": 1.0,
        "direction_y": 0.0,
        "evidence_origin": "ocr",
        "confidence": 0.99,
    }
    detection = detect_tagged_dimension_evidence(
        page_uid="p",
        spans=[*page.spans, ocr_mark],
        geometry=page.vector_geometry,
        page_width=page.width_pt,
        page_height=page.height_pt,
        scale="1:50",
    )
    assert detection.chains == ()
    # The same geometry with the native mark still admits the chain: the refusal
    # is about OCR context authority, not a broken fixture.
    native_page = _page_with_options(tmp_path, "_tmp_core1rc_native.pdf")
    native_detection = detect_tagged_dimension_evidence(
        page_uid="p",
        spans=native_page.spans,
        geometry=native_page.vector_geometry,
        page_width=native_page.width_pt,
        page_height=native_page.height_pt,
        scale="1:50",
    )
    assert {chain.property_name for chain in native_detection.chains} == {
        "cross_section_width",
        "cross_section_depth",
    }
    assert all(chain.evidence_origin == "native" for chain in native_detection.chains)


def test_ocr_unit_class_and_scale_do_not_admit_comparison(tmp_path):
    """D-1: OCR context fields cannot promote a chain into comparison."""

    context_page = _page_with_options(
        tmp_path,
        "_tmp_core1rc_context.pdf",
        include_mm=False,
        include_note=False,
    )

    def ocr_span(text: str, bbox, origin="ocr") -> dict:
        return {
            "text": text,
            "x0": bbox[0],
            "y0": bbox[1],
            "x1": bbox[2],
            "y1": bbox[3],
            "size": 8.0,
            "direction_x": 1.0,
            "direction_y": 0.0,
            "evidence_origin": origin,
            "confidence": 0.99,
        }

    # OCR-only unit declaration and class note: the native chain still exists
    # geometrically, but it must be quarantined because native context is absent.
    detection = detect_tagged_dimension_evidence(
        page_uid="p",
        spans=[
            *context_page.spans,
            ocr_span("5000 mm", (950.0, 780.0, 990.0, 790.0)),
            ocr_span(
                "Steyptar súlur S1 til S11 eru sýndar á teikningum.",
                (60.0, 194.0, 300.0, 202.0),
            ),
        ],
        geometry=context_page.vector_geometry,
        page_width=context_page.width_pt,
        page_height=context_page.height_pt,
        scale="1:50",
    )
    assert detection.chains
    assert all(chain.validation_status != "validated" for chain in detection.chains)
    # The native class note/unit were removed, so no chain is comparison-ready.
    assert all(
        chain.element_class_basis in (None, "unverified_s_mark_convention")
        for chain in detection.chains
    )

    # An OCR-only declared scale quarantines an otherwise native chain too.
    native_page = _page_with_options(tmp_path, "_tmp_core1rc_scale.pdf")
    scale_detection = detect_tagged_dimension_evidence(
        page_uid="p",
        spans=native_page.spans,
        geometry=native_page.vector_geometry,
        page_width=native_page.width_pt,
        page_height=native_page.height_pt,
        scale="1:50",
        scale_evidence_origin="ocr",
    )
    assert scale_detection.chains
    assert all(chain.validation_status != "validated" for chain in scale_detection.chains)
    assert all(chain.comparison_context_origin == "ocr" for chain in scale_detection.chains)
    assert all(
        chain.component_provenance["scale"] == "ocr"
        for chain in scale_detection.chains
    )
    # The OCR scale is retained as provenance, but the chain is labelled OCR and
    # excluded from the native-only adapter.
    assert all(chain.evidence_origin == "ocr" for chain in scale_detection.chains)


def test_ocr_unit_alone_cannot_replace_a_missing_native_declaration(tmp_path):
    """D-1: native class/mark/scale + OCR-only unit is still not admitted."""

    page = _page_with_options(
        tmp_path, "_tmp_core1rc_unit.pdf", include_mm=False
    )
    ocr_mm = {
        "text": "5000 mm",
        "x0": 950.0,
        "y0": 780.0,
        "x1": 990.0,
        "y1": 790.0,
        "size": 8.0,
        "direction_x": 1.0,
        "direction_y": 0.0,
        "evidence_origin": "ocr",
        "confidence": 0.99,
    }
    detection = detect_tagged_dimension_evidence(
        page_uid="p",
        spans=[*page.spans, ocr_mm],
        geometry=page.vector_geometry,
        page_width=page.width_pt,
        page_height=page.height_pt,
        scale="1:50",
    )
    assert detection.chains
    assert all(chain.unit_basis == "unverified_unit" for chain in detection.chains)
    assert all(chain.validation_status != "validated" for chain in detection.chains)
    assert all(
        chain.component_provenance["unit_declaration"] == "ocr"
        for chain in detection.chains
    )


def test_ocr_class_note_alone_cannot_replace_a_missing_native_note(tmp_path):
    """D-1: native mark/unit/scale + OCR-only class note is not admitted."""

    page = _page_with_options(
        tmp_path, "_tmp_core1rc_class.pdf", include_note=False
    )
    ocr_note = {
        "text": "Steyptar súlur S1 til S11 eru sýndar á teikningum.",
        "x0": 60.0,
        "y0": 194.0,
        "x1": 300.0,
        "y1": 202.0,
        "size": 8.0,
        "direction_x": 1.0,
        "direction_y": 0.0,
        "evidence_origin": "ocr",
        "confidence": 0.99,
    }
    detection = detect_tagged_dimension_evidence(
        page_uid="p",
        spans=[*page.spans, ocr_note],
        geometry=page.vector_geometry,
        page_width=page.width_pt,
        page_height=page.height_pt,
        scale="1:50",
    )
    assert detection.chains
    assert all(
        chain.element_class_basis == "unverified_s_mark_convention"
        for chain in detection.chains
    )
    assert all(chain.validation_status != "validated" for chain in detection.chains)
    assert all(
        chain.component_provenance["element_class_note"] == "ocr"
        for chain in detection.chains
    )


def test_missing_or_contradictory_scale_does_not_admit_a_chain(tmp_path):
    """D-1: scale must exist, be native-verified and agree with the geometry."""

    page = _page_with_options(tmp_path, "_tmp_core1rc_scale_missing.pdf")
    missing = detect_tagged_dimension_evidence(
        page_uid="p",
        spans=page.spans,
        geometry=page.vector_geometry,
        page_width=page.width_pt,
        page_height=page.height_pt,
        scale=None,
        scale_evidence_origin="missing",
    )
    assert missing.chains == ()
    contradictory = detect_tagged_dimension_evidence(
        page_uid="p",
        spans=page.spans,
        geometry=page.vector_geometry,
        page_width=page.width_pt,
        page_height=page.height_pt,
        scale="1:100",
        scale_evidence_origin="native",
    )
    assert contradictory.chains == ()


def test_corroborated_annotation_without_a_chain_is_level_b():
    """D-3: Level C is reserved for an actually admitted comparison."""

    from types import SimpleNamespace

    from bim_engine.ocr_engineering_evidence import _admission_for

    annotation = SimpleNamespace(
        dimension_line=1.0,
        boundaries=(0.0, 1.0),
        termination={"kind": "tick"},
        scale_agreement=True,
        status="supported",
        linkage={},
        printed_unit="mm",
        unit_status="explicit_drawing_declaration",
        view_key=None,
        note_binding=None,
        association=None,
        printed_value=500.0,
        orientation="H",
    )
    admission, reason, level, admitted = _admission_for(
        annotation, fusion_status=OCR_ONLY
    )
    assert admission == "geometry_corroborated"
    assert level == ENGINEERING_LEVEL_B
    assert admitted is False
    assert "Level C is reserved" in reason

    linkage = {
        "linkage": "existing_admitted_chain",
        "validation_status": "validated",
        "element_mark": "S2",
        "property_name": "cross_section_width",
        "unit_basis": "printed_mm_declaration",
    }
    admission, _reason, level, admitted = _admission_for(
        annotation, fusion_status=OCR_ONLY, linkage=linkage
    )
    assert admission == "geometry_corroborated"
    assert level == ENGINEERING_LEVEL_C
    assert admitted is True


def test_hybrid_ocr_identity_keeps_observations_but_no_native_chain(tmp_path):
    """D-1 integration: native width removed, OCR supplies S2 and width 550."""

    pdfs = {
        "a.pdf": lambda p: build_tagged_column_pdf(
            p, number="21031-TC-902-20000-1-00-A41", size=500
        ),
        "b.pdf": lambda p: build_tagged_column_pdf(
            p,
            number="21031-TC-902-20000-1-00-A42",
            size=550,
            raster_width=True,
            raster_mark=True,
            include_mark=False,
        ),
    }

    def engine_for(rel_path, _builder):
        if rel_path == "a.pdf":
            return _engine_for("21031-TC-902-20000-1-00-A41", 500)
        return FakeOcrEngine(
            number="21031-TC-902-20000-1-00-A42",
            absolute_lines=(
                ("S2", raster_mark_bbox(), 0.95),
                ("550", raster_number_bbox(550), 0.95),
            ),
        )

    db, _cfg, run_id, mapping, _dispatcher, _outcome, detection = run_ocr_pdf_run(
        tmp_path, pdfs, engine_for=engine_for
    )
    try:
        b_page = mapping["b.pdf"]
        # No tag survives into the chain detector, so no chain/subject can be
        # fabricated from the OCR-supplied S2.
        assert chain_rows(db, run_id, b_page) == []
        # The OCR observations themselves remain inspectable.
        texts = {
            str(row["raw_text"])
            for row in db.conn.execute(
                "SELECT raw_text FROM ocr_lines WHERE page_uid = ?", (b_page,)
            )
        }
        assert "S2" in texts
        assert any(text.strip() == "550" for text in texts)
        # The OCR width is still advisory evidence, never comparison-eligible.
        annotations = annotation_rows(db, run_id, b_page)
        width = next(
            (a for a in annotations if a["printed_value"] == 550.0), None
        )
        assert width is not None
        assert width["comparison_eligible"] == 0
        assert width["evidence"]["engineering_level"] in {"A", "B"}
        # Neither V1 nor V2 may consume the unresolved identity as a subject.
        report = detection.native_dimension_comparison
        assert report["status"] == "completed"
        assert report["ocr_observations"] == 0
        assert report["ocr_assisted_comparisons"] == 0
        assert report["ocr_assisted_findings"] == 0
        assert _finding_rows(db, run_id) == []
        native = native_tagged_dimension_observations(
            db, run_id, b_page, source_identifier=None
        )
        assert native == ()
    finally:
        db.close()


def test_forced_ocr_engine_failure_is_explicit_and_not_false_success(tmp_path):
    """D-4: a cache miss + engine error must not look like OCR success."""

    from bim_engine.constants import REVIEW_KIND_VISUAL
    from bim_engine.detection import DetectionController
    from bim_engine.indexing import IndexingController
    from bim_engine.ocr_integration import OcrRuntime
    from bim_engine.ocr_store import OcrStore
    from bim_engine.review_mutation import apply_review

    db, cfg, run_id, mapping, _dispatcher, _outcome, _detection = _pair(
        tmp_path, a_size=500, b_size=550
    )
    try:
        b_page = mapping["b.pdf"]
        first_finding = next(
            f for f in _finding_rows(db, run_id) if f["comparison"].get("ocr_assisted")
        )
        apply_review(
            db,
            run_id=run_id,
            finding_kind=REVIEW_KIND_VISUAL,
            finding_id=first_finding["visual_finding_id"],
            new_status="accepted",
            note="accepted before forced OCR failure",
            reviewed_by="operator",
        )
        # Force a cache miss so the refusing engine is actually invoked.
        db.conn.execute("DELETE FROM ocr_cache")
        db.conn.commit()

        class _FailingSameIdentityEngine:
            engine_id = "fake-dispatch"
            engine_version = "1.0"

            def __init__(self) -> None:
                self.calls = 0

            def recognize(self, request):
                self.calls += 1
                from bim_engine.ocr_engine import OcrEngineError

                raise OcrEngineError("inference_failed", "synthetic warm failure")

            def close(self) -> None:
                pass

        failing = _FailingSameIdentityEngine()
        controller = IndexingController(db, cfg)
        controller._ocr_runtime = OcrRuntime(
            db=db, config=cfg, store=OcrStore(db), engine=failing
        )
        warm = controller.reindex(run_id)
        assert failing.calls > 0, "the forced cache miss must reach inference"

        failed_regions = db.conn.execute(
            "SELECT inspection_status, status, COUNT(*) AS n FROM ocr_regions "
            "WHERE page_uid = ? GROUP BY inspection_status, status",
            (b_page,),
        ).fetchall()
        statuses = {
            (str(row["inspection_status"]), str(row["status"])): int(row["n"])
            for row in failed_regions
        }
        assert any(
            inspection == "ocr_failed" and status == "failed"
            for inspection, status in statuses
        ), statuses
        identity = db.conn.execute(
            "SELECT evidence_json FROM drawing_identities WHERE run_id = ? "
            "AND page_uid = ?",
            (run_id, b_page),
        ).fetchone()
        evidence = json.loads(identity["evidence_json"] or "{}")
        assert evidence["ocr_execution_status"] == "limited"
        assert evidence["ocr_failure"]["stage"] == "region_inference"
        assert any(
            "synthetic warm failure" in str(item)
            for item in evidence["ocr_failure"]["errors"]
        )

        # The failed pass must not claim OCR-assisted completeness.
        coverage_rows = db.conn.execute(
            "SELECT page_status, reasons_json FROM analysis_run_pass_completeness "
            "WHERE analysis_run_id = ? AND page_uid = ? ORDER BY updated_at DESC",
            (run_id, b_page),
        ).fetchall()
        assert coverage_rows
        assert coverage_rows[0]["page_status"] != "fully_analyzed"
        assert "OCR failed" in coverage_rows[0]["reasons_json"]

        # The OCR width chain is gone; a native depth chain may remain.
        chains = chain_rows(db, run_id, b_page)
        assert all(row["property_name"] != "cross_section_width" for row in chains)

        # A new detection pass must not report the old OCR finding as a current
        # successful comparison. The human decision is preserved but stale.
        detection = DetectionController(db, cfg).detect(run_id)
        assert detection.native_dimension_comparison["ocr_assisted_findings"] == 0
        assert detection.native_dimension_comparison["ocr_assisted_comparisons"] == 0
        contract = build_review_contract(db, run_id)
        reviewed = next(
            f
            for f in contract["findings"]
            if f["finding_id"] == first_finding["visual_finding_id"]
        )
        assert reviewed["review_status"] == "accepted"
        assert reviewed["machine_stale"] is True
        assert reviewed["producer"] == "v1_ocr_assisted"
    finally:
        db.close()


def test_ocr_assisted_finding_producer_review_and_pdf_label(tmp_path):
    """D-2: OCR-assisted V1 is not V2 and is not incorrectly stale."""

    from bim_engine.constants import REVIEW_KIND_VISUAL
    from bim_engine.detection import DetectionController
    from bim_engine.review_mutation import apply_review

    db, cfg, run_id, _mapping, _dispatcher, _outcome, _detection = _pair(
        tmp_path, a_size=500, b_size=550
    )
    try:
        contract = build_review_contract(db, run_id)
        ocr_finding = next(
            f
            for f in contract["findings"]
            if (f.get("provenance") or {}).get("producer") == "v1_ocr_assisted"
        )
        assert ocr_finding["producer"] == "v1_ocr_assisted"
        assert ocr_finding["origin"] == "v1_ocr_assisted_comparison"
        assert ocr_finding["provenance"]["provenance_class"] == (
            "deterministic_ocr_corroborated"
        )
        assert ocr_finding["machine_stale"] is False
        # D-6: a local OCR-corroborated deterministic finding is never counted as
        # a provider/model-origin finding in a fully offline run.
        counts = contract["counts"]
        assert counts["provider_visual_findings"] == 0
        assert counts["ocr_assisted_findings"] >= 1
        assert counts["deterministic_dimension_findings"] >= 2

        native_finding = next(
            f
            for f in contract["findings"]
            if (f.get("provenance") or {}).get("producer") == "v1_native"
        )
        assert native_finding["origin"] == "native_dimension_comparison"
        assert native_finding["provenance"]["provenance_class"] == (
            "deterministic_native"
        )
        assert native_finding["machine_stale"] is False

        # Human acceptance survives a detection rerun with the same fingerprint.
        changed = apply_review(
            db,
            run_id=run_id,
            finding_kind=REVIEW_KIND_VISUAL,
            finding_id=ocr_finding["finding_id"],
            new_status="accepted",
            note="reviewed OCR-assisted advisory",
            reviewed_by="operator",
        )
        assert changed.new_status == "accepted"
        DetectionController(db, cfg).detect(run_id)
        contract_again = build_review_contract(db, run_id)
        reviewed = next(
            f
            for f in contract_again["findings"]
            if f["finding_id"] == ocr_finding["finding_id"]
        )
        assert reviewed["fingerprint"] == ocr_finding["fingerprint"]
        assert reviewed["review_status"] == "accepted"
        assert reviewed["machine_stale"] is False
        assert reviewed["producer"] == "v1_ocr_assisted"
        assert reviewed["origin"] == "v1_ocr_assisted_comparison"

        # The PDF report names the actual producer rather than V2/native.
        pdf_path = tmp_path / "report-ocr.pdf"
        build_review_report_pdf(
            db, run_id, options=ReportOptions(), output_path=pdf_path
        )
        doc = fitz.open(str(pdf_path))
        text = "\n".join(page.get_text() for page in doc)
        doc.close()
        assert "OCR-studningur" in text
        assert "Vélræn samanburður - V2 skilgreind gerð" not in text
        # The AI/provenance section must not imply local OCR required a remote
        # provider/model in this fully offline run.
        assert "Staðbundnar OCR-studdaðar niðurstöður" in text
        assert "Líkansniðurstöður (utanaðkomandi)" in text
    finally:
        db.close()


def test_ocr_assisted_analysis_constructs_no_model_provider(tmp_path, monkeypatch):
    """The standalone OCR-to-engineering path must never construct a provider."""

    import bim_engine.v2_live_pilot as live_pilot
    import bim_engine.visual_controller as visual_controller

    def _refuse(*_args, **_kwargs):
        raise AssertionError("a model provider was constructed")

    monkeypatch.setattr(visual_controller, "build_provider", _refuse)
    monkeypatch.setattr(live_pilot, "build_provider", _refuse)
    db, _cfg, _run_id, _mapping, _dispatcher, _outcome, detection = _pair(
        tmp_path, a_size=500, b_size=550
    )
    try:
        assert detection.native_dimension_comparison["status"] == "completed"
        assert detection.native_dimension_comparison["ocr_assisted_findings"] == 1
    finally:
        db.close()
