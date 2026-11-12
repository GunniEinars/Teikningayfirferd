"""CONSTRUCTION REVIEW-28: narrow raster evidence authority and R-J1.

The production OCR path is proven by the real-image benchmark recorded under
``snapshots/construction_review_28``. These tests prove the read-side rule
contract deterministically: the CR27 advisory block is not comparison-eligible
by itself, the narrow qualification rejects every missing fact, and the existing
R-J1 rule completes a raster chain without mixing it with native evidence.
"""

from __future__ import annotations

import json

import pytest

from bim_engine.dimension_annotations import DimensionAnnotation
from bim_engine.raster_dimensions import (
    RASTER_QUALIFIED_AUTHORITY,
    attach_raster_apparatus,
    qualify_raster_reading,
)

SCALE = 10
SPAN_PT = 300.0 / (25.4 / 72.0 * SCALE)
TEXT_BBOX = (200.0, 280.0, 240.0, 300.0)


def block(**overrides):
    data = {
        "version": "1.1.0",
        "method": "segment_ticks_v1",
        "status": "corroborated_advisory",
        "authority": "raster_evidence_not_native_geometry",
        "admission": "advisory_candidate",
        "comparison_eligible": False,
        "creates_subject": False,
        "creates_comparison": False,
        "creates_finding": False,
        "value_independence": "printed_value_not_used_to_select_segment",
        "orientation": "H",
        "line": [100.0, 300.0, 100.0 + SPAN_PT, 300.0],
        "boundaries": [100.0, 100.0 + SPAN_PT],
        "span_pt": SPAN_PT,
        "gap_pt": 0.2,
        "tick_count": 2,
        "competing": 0,
        "seed_text": "300",
        "seed_bbox": list(TEXT_BBOX),
        "declared_scales": [SCALE],
        "scale_denominator": SCALE,
        "scale_error": 0.001,
        "scale_checks": [{"denominator": SCALE, "relative_error": 0.001}],
        "clip": [0.0, 200.0, 500.0, 400.0],
        "dpi": 200.0,
        "render_sha256": "a" * 64,
    }
    data.update(overrides)
    return data


def annotation(**overrides):
    data = dict(
        annotation_key="a1",
        page_uid="page-1",
        stage="A",
        status="observed",
        printed_text="300",
        printed_value=300.0,
        orientation="H",
        text_bbox=TEXT_BBOX,
        dimension_line=None,
        boundaries=None,
        span_pt=None,
        implied_mm_per_pt=None,
        declared_scale_denominator=None,
        scale_error=None,
        scale_agreement=False,
        termination={},
        alternatives=(),
        association=None,
        note_binding=None,
        linkage=None,
        property_name=None,
        element_type=None,
        identity_scope=None,
        comparison_eligible=False,
        reason="observed",
        evidence={"evidence_origin": "ocr"},
        view_key="view-1",
        view_assignment="page_scope",
        view_scale_status="explicit",
        applicable_scales=(SCALE,),
        scale_authority="page_declaration",
        printed_unit="mm",
        unit_status="explicit_drawing_declaration",
    )
    data.update(overrides)
    return DimensionAnnotation(**data)


class TestQualification:
    def test_positive_reading_is_qualified_and_read_only(self):
        result = qualify_raster_reading(annotation(), block())
        assert result["qualified"] is True
        assert result["authority"] == RASTER_QUALIFIED_AUTHORITY
        assert result["scale_denominator"] == SCALE
        assert result["boundaries"] == (100.0, 100.0 + SPAN_PT)
        assert result["raster_provenance"]["render_sha256"] == "a" * 64
        # The annotation is not mutated and is never comparison-eligible.
        assert annotation().status == "observed"
        assert annotation().comparison_eligible is False

    @pytest.mark.parametrize(
        "overrides, reason",
        [
            ({"status": "withheld"}, "raster_status_withheld"),
            ({"status": "ambiguous"}, "raster_status_ambiguous"),
            ({"authority": "something_else"}, "raster_authority_unproven"),
            ({"value_independence": "unknown"}, "value_independence_unproven"),
            ({"competing": 1}, "competing_raster_segments"),
            ({"scale_error": 0.5}, "scale_not_corroborated"),
            ({"scale_denominator": None}, "scale_not_corroborated"),
            ({"boundaries": None}, "raster_boundaries_missing"),
            ({"span_pt": 0.0}, "raster_span_too_short"),
        ],
    )
    def test_block_gates(self, overrides, reason):
        result = qualify_raster_reading(annotation(), block(**overrides))
        assert result["qualified"] is False
        assert result["reason"] == reason

    @pytest.mark.parametrize(
        "overrides, reason",
        [
            ({"evidence_origin": "native"}, "not_ocr_evidence"),
            ({"status": "supported"}, "annotation_status_not_raster"),
            ({"view_scale_status": "ambiguous"}, "view_scale_not_explicit"),
            ({"view_assignment": "unknown"}, "view_membership_unresolved"),
            ({"view_key": ""}, "view_key_missing"),
            ({"unit_status": "unresolved"}, "unit_not_established_mm"),
            ({"printed_unit": "ft"}, "unit_not_established_mm"),
            ({"printed_value": 0.0}, "printed_value_invalid"),
            ({"declared_scale_denominator": 20}, "declared_scale_conflict"),
        ],
    )
    def test_annotation_gates(self, overrides, reason):
        evidence = {"evidence_origin": overrides.pop("evidence_origin", "ocr")}
        ann = annotation(evidence=evidence, **overrides)
        result = qualify_raster_reading(ann, block())
        assert result["qualified"] is False
        assert result["reason"] == reason

    def test_changed_printed_value_never_redirects_geometry(self):
        # Same real block; only the printed value differs. The recorded line and
        # boundaries are unchanged; the corroboration gate is what changes.
        result = qualify_raster_reading(annotation(printed_value=999.0), block(scale_error=0.001))
        assert result["qualified"] is True  # the block itself is still corroborated
        assert result["boundaries"] == (100.0, 100.0 + SPAN_PT)
        refused = qualify_raster_reading(
            annotation(printed_value=999.0),
            block(scale_error=0.5),
        )
        assert refused["qualified"] is False
        assert refused["reason"] == "scale_not_corroborated"


class TestTolerantAssociation:
    def test_fused_bbox_drift_still_associates(self):
        ann = annotation(text_bbox=(200.4, 280.3, 240.2, 300.1))
        candidate = {
            "seed_text": "300",
            "seed_bbox": [200.0, 280.0, 240.0, 300.0],
            "orientation": "H",
            "method": "segment_ticks_v1",
            "version": "1.1.0",
            "status": "apparatus",
            "competing": 0,
            "span_pt": SPAN_PT,
            "line": [100.0, 300.0, 100.0 + SPAN_PT, 300.0],
            "boundaries": [100.0, 100.0 + SPAN_PT],
            "gap_pt": 0.2,
            "tick_count": 2,
            "clip": [0.0, 200.0, 500.0, 400.0],
            "dpi": 200.0,
            "render_sha256": "b" * 64,
        }
        out, summary = attach_raster_apparatus([ann], [candidate])
        assert summary["matched"] == 1
        assert out[0].evidence["raster_apparatus"]["status"] == "corroborated_advisory"


# ---------------------------------------------------------------------------
# Production-shaped DB integration (native rows converted to the OCR shape)
# ---------------------------------------------------------------------------


def _clean_sheet(path):
    import fitz

    from tests._pdf_fixture import DEFAULT_UNIT_TEXT

    W, H = 1191.0, 842.0
    MM_PER_PT_1_10 = 25.4 / 72.0 * 10.0

    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    page.insert_text((60.0, 120.0), DEFAULT_UNIT_TEXT, fontsize=9.0)
    page.insert_text((60.0, 160.0), "1:10", fontsize=10.0)
    values = (300, 200, 300)
    x = 200.0
    xs = [x]
    for value in values:
        x += value / MM_PER_PT_1_10
        xs.append(x)

    def dimension(x0, x1, y, text):
        page.draw_line((x0, y), (x1, y), width=0.6)
        for boundary in (x0, x1):
            page.draw_line((boundary, y - 7.0), (boundary, y + 7.0), width=0.6)
        page.insert_text(((x0 + x1) / 2.0 - 14.0, y - 4.0), text, fontsize=10.0)

    for index, value in enumerate(values):
        dimension(xs[index], xs[index + 1], 300.0, str(value))
    dimension(xs[0], xs[-1], 330.0, "800")
    tx, ty = 900.0, 600.0
    page.insert_text((tx, ty), "Nr. teikningar:", fontsize=8.0)
    page.insert_text((tx, ty + 14.0), "CR28-DB-01", fontsize=12.0)
    page.insert_text((tx + 200.0, ty + 34.0), "Mailikvardi@A1:", fontsize=8.0)
    page.insert_text((tx + 200.0, ty + 48.0), "1:10", fontsize=12.0)
    doc.save(str(path))
    doc.close()


def _to_raster_rows(db, run_id):
    rows = db.conn.execute(
        "SELECT * FROM dimension_annotations WHERE run_id = ? ORDER BY printed_value",
        (run_id,),
    ).fetchall()
    assert len(rows) == 4
    templates = []
    for row in rows:
        data = dict(row)
        b0, b1 = float(data["boundary0"]), float(data["boundary1"])
        line = float(data["dimension_line"])
        scale = int(data["declared_scale_denominator"])
        text_bbox = json.loads(data["text_bbox_json"])
        raster_block = block(
            orientation=str(data["orientation"]),
            line=[b0, line, b1, line],
            boundaries=[b0, b1],
            span_pt=abs(b1 - b0),
            seed_text=str(data["printed_text"]),
            seed_bbox=text_bbox,
            declared_scales=[scale],
            scale_denominator=scale,
            scale_error=0.0,
            scale_checks=[{"denominator": scale, "relative_error": 0.0}],
        )
        evidence = {
            "evidence_origin": "ocr",
            "unit": "mm",
            "unit_status": "explicit_drawing_declaration",
            "raster_apparatus": raster_block,
        }
        data.update(
            status="observed",
            annotation_kind="unclassified_numeric_annotation",
            dimension_line=None,
            boundary0=None,
            boundary1=None,
            span_pt=None,
            declared_scale_denominator=None,
            scale_error=None,
            scale_agreement=0,
            view_scale_status="explicit",
            view_assignment="page_scope",
            printed_unit="mm",
            unit_status="explicit_drawing_declaration",
            comparison_eligible=0,
            evidence_json=json.dumps(evidence, sort_keys=True, default=str),
        )
        templates.append(data)
    with db.transaction() as cur:
        cur.execute("DELETE FROM dimension_annotations WHERE run_id = ?", (run_id,))
        for data in templates:
            columns = list(data)
            cur.execute(
                f"INSERT INTO dimension_annotations ({','.join(columns)}) "
                f"VALUES ({','.join('?' for _ in columns)})",
                tuple(data[column] for column in columns),
            )
    return templates


def _run(tmp_path, *, overall_value=800.0):
    from bim_engine.detection import DetectionController
    from tests._pdf_fixture import run_pdf_run

    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path, {"chain.pdf": _clean_sheet}
    )
    templates = _to_raster_rows(db, run_id)
    if overall_value != 800.0:
        with db.transaction() as cur:
            cur.execute(
                "UPDATE dimension_annotations SET printed_value = ?, printed_text = ? "
                "WHERE run_id = ? AND printed_value = 800",
                (overall_value, "810", run_id),
            )
    return db, cfg, run_id, templates


def test_raster_chain_completes_through_existing_rule(tmp_path):
    from bim_engine.dimension_chain import (
        AUTHORITY_RASTER,
        DIMENSION_CHAIN_RULE_ID,
        detect_dimension_chains,
    )

    db, cfg, run_id, _templates = _run(tmp_path)
    try:
        result = detect_dimension_chains(db, run_id)
        assert result.qualified_chains == 1
        assert result.raster_qualified_chains == 1
        assert result.raster_qualified_segments == 3
        chain = result.chains[0]
        assert chain.evidence_authority == AUTHORITY_RASTER
        assert chain.outcome == "consistent_exact"
        assert chain.total_value == 800.0
        assert chain.overall_value == 800.0
        from bim_engine.detection import DetectionController

        DetectionController(db, cfg).detect(run_id, rule_ids=[DIMENSION_CHAIN_RULE_ID])
        findings = db.conn.execute(
            "SELECT * FROM findings WHERE run_id = ? AND category = 'dimension_chain_integrity'",
            (run_id,),
        ).fetchall()
        assert findings == []
    finally:
        db.close()


def test_raster_changed_value_is_one_advisory_inquiry(tmp_path):
    from bim_engine.dimension_chain import (
        DIMENSION_CHAIN_RULE_ID,
        detect_dimension_chains,
    )

    db, cfg, run_id, _templates = _run(tmp_path, overall_value=810.0)
    try:
        result = detect_dimension_chains(db, run_id)
        assert result.qualified_chains == 1
        assert result.arithmetic_disagreements == 1
        assert result.chains[0].difference_mm == -10.0
        from bim_engine.detection import DetectionController

        DetectionController(db, cfg).detect(run_id, rule_ids=[DIMENSION_CHAIN_RULE_ID])
        rows = db.conn.execute(
            "SELECT severity, review_status, comparison_json FROM findings "
            "WHERE run_id = ? AND category = 'dimension_chain_integrity'",
            (run_id,),
        ).fetchall()
        assert len(rows) == 1
        assert rows[0]["severity"] == "inquiry"
        assert rows[0]["review_status"] == "unreviewed"
        payload = json.loads(rows[0]["comparison_json"])
        assert payload["raster_qualified"] is True
        assert payload["native_pdf_vector_authority"] is False
        assert payload["evidence_authority"] == "raster_qualified"
        assert payload["sum_mm"] == 800.0
        assert payload["overall_mm"] == 810.0
        assert payload["difference_mm"] == -10.0
        assert len(payload["raster_provenance"]) == 4
    finally:
        db.close()


def test_native_authority_and_raster_authority_never_mix(tmp_path):
    from bim_engine.dimension_chain import (
        AUTHORITY_NATIVE,
        detect_dimension_chains,
    )

    db, _cfg, run_id, _templates = _run(tmp_path)
    try:
        # Restore one native-style row by making only that row supported with
        # its native geometry. It must not join the raster chain.
        row = db.conn.execute(
            "SELECT * FROM dimension_annotations WHERE run_id = ? AND printed_value = 200",
            (run_id,),
        ).fetchone()
        data = dict(row)
        block_data = json.loads(data["evidence_json"])["raster_apparatus"]
        data.update(
            status="supported",
            annotation_kind="linear_dimension",
            dimension_line=block_data["line"][1],
            boundary0=block_data["boundaries"][0],
            boundary1=block_data["boundaries"][1],
            span_pt=block_data["span_pt"],
            declared_scale_denominator=10,
            scale_error=0.0,
            scale_agreement=1,
            evidence_json=json.dumps({"evidence_origin": "native"}, sort_keys=True),
        )
        with db.transaction() as cur:
            cur.execute(
                "DELETE FROM dimension_annotations WHERE run_id = ? AND printed_value = 200",
                (run_id,),
            )
            columns = list(data)
            cur.execute(
                f"INSERT INTO dimension_annotations ({','.join(columns)}) "
                f"VALUES ({','.join('?' for _ in columns)})",
                tuple(data[column] for column in columns),
            )
        result = detect_dimension_chains(db, run_id)
        # One native reading and three raster readings now exist. If the rule
        # mixed authorities, the native 200 could complete the raster chain.
        # It must not: the raster group has two disconnected 300 segments and an
        # overall, and the native group has one reading. No chain is qualified.
        assert result.qualified_chains == 0
        assert result.raster_qualified_chains == 0
        assert all(
            chain.evidence_authority == AUTHORITY_NATIVE for chain in result.chains
        )
    finally:
        db.close()
