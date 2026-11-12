"""GENERALIZATION-4C: termination-grounded, value-independent subject evidence.

Two layers are proven here:

1. Pure evidence-stage behaviour (A–G) of ``build_subject_evidence``.
2. Production-path geometry membership: a label in a printed gutter is attributed
   from its measured dimension geometry, while a dimension that connects two
   views stays refused.

These are deterministic synthetic proofs; the real-corpus qualification is
recorded in ``GENERALIZATION_4C_SUBJECT_EVIDENCE.json``.
"""

from __future__ import annotations

import json

import fitz

from bim_engine.dimension_annotations import (
    DIMENSION_ANNOTATION_VERSION,
    detect_dimension_annotations,
)
from bim_engine.dimension_subject_binding import (
    ADMISSION_ADMITTED,
    ADMISSION_REFUSED,
    REASON_COMPETING_SPANS,
    STAGE_A,
    STAGE_B,
    STAGE_C,
    STAGE_D,
    STAGE_E,
    SUBJECT_CATEGORY_MARKED_ELEMENT,
    build_subject_evidence,
)
from tests._pdf_fixture import run_pdf_run
from tests._pdf_save import save_deterministic


# ---------------------------------------------------------------------------
# Pure evidence-stage tests
# ---------------------------------------------------------------------------


def _termination(kind: str, x0, y0, x1, y1) -> dict:
    return {
        "kind": kind,
        "segment": {"x0": x0, "y0": y0, "x1": x1, "y1": y1},
    }


def _evidence(**overrides) -> dict:
    base = {
        "annotation_key": "ann-1",
        "page_uid": "page-1",
        "printed_text": "1411",
        "printed_value": 1411.0,
        "orientation": "V",
        "coordinate_orientation": "V",
        "dimension_line": 470.0,
        "boundaries": [150.0, 350.0],
        "span_pt": 200.0,
        "termination": {
            "boundary_basis": "dimension_line_termination",
            "stroke_span_pt": 220.0,
            "ends": [
                _termination("extension_line", 300.0, 150.0, 470.0, 150.0),
                _termination("extension_line", 300.0, 350.0, 470.0, 350.0),
            ],
        },
        "declared_scale_denominator": 20,
        "scale_error": 0.0001,
        "scale_agreement": True,
        "view_key": "view-I",
        "view_assignment": "dimension_line_geometry",
        "view_scale_status": "explicit",
        "applicable_scales": (20,),
        "scale_authority": "view_declaration",
        "association": None,
        "mark_association": None,
        "mark_refusal": None,
        "member_profile_refusal": None,
        "note_binding": None,
        "property_name": None,
        "element_type": None,
        "identity_scope": None,
        "alternatives": (),
        "status": "supported",
        "unit_status": "inferred_construction_mm_convention",
        "coordinate_frame": "cropbox_unrotated",
        "page_rotation": 0,
    }
    base.update(overrides)
    return build_subject_evidence(**base)


def test_full_geometric_span_reaches_stage_d_and_admits_physical_measurement():
    payload = _evidence()
    assert payload["stage"] == STAGE_D
    assert payload["stages"]["A_printed_value_recognized"]["qualified"] is True
    assert payload["stages"]["B_dimension_line_and_terminations_qualified"]["qualified"] is True
    assert payload["stages"]["C_view_membership_qualified"]["qualified"] is True
    assert payload["stages"]["D_measured_geometric_span_established"]["qualified"] is True
    assert payload["stages"]["D_measured_geometric_span_established"]["span_mm"] == 1411.111
    assert payload["geometric_subject"]["physical_measurement_status"] == "scale_qualified_view_local"
    assert payload["admission"] == ADMISSION_ADMITTED
    assert payload["comparison_admitted"] is False
    assert payload["semantic_subject"] is None
    assert payload["stages"]["E_engineering_property_subject_qualified"]["qualified"] is False


def test_stage_d_does_not_imply_semantic_stage_e():
    payload = _evidence()
    assert payload["stage"] == STAGE_D
    assert payload["geometric_subject"]["subject_category"] == "generic_geometric_span"
    assert payload["geometric_subject"]["semantic_status"] == "withheld"
    # No wall/beam/column/opening vocabulary is invented from generic geometry.
    serialized = json.dumps(payload, ensure_ascii=False).lower()
    for forbidden in ("\"wall\"", "\"beam\"", "\"column\"", "\"opening\""):
        assert forbidden not in serialized


def test_identity_key_does_not_depend_on_printed_value():
    left = _evidence(printed_value=1411.0, printed_text="1411")
    right = _evidence(
        annotation_key="ann-2",
        printed_value=9999.0,
        printed_text="9999",
        scale_error=0.01,
    )
    assert left["geometric_subject"]["identity_key"] == right["geometric_subject"]["identity_key"]
    # The geometry-only identity is a deliberate absence of the printed value.
    assert "1411" not in json.dumps(left["geometric_subject"]["identity_key"])


def test_different_geometric_spans_keep_different_identity_for_the_same_value():
    first = _evidence(boundaries=[150.0, 350.0], dimension_line=470.0)
    second = _evidence(
        boundaries=[150.0, 500.0],
        dimension_line=620.0,
        span_pt=350.0,
        scale_error=0.0001,
    )
    assert first["geometric_subject"]["identity_key"] != second["geometric_subject"]["identity_key"]


def test_competing_scale_consistent_span_refuses_the_geometric_measurement():
    payload = _evidence(
        alternatives=(
            {
                "dimension_line": 500.0,
                "boundaries": [180.0, 380.0],
                "boundary_basis": "dimension_line_stroke",
                "declared_scale": 20,
                "scale_error": 0.001,
                "scale_agrees": True,
                "reconstruction": "line_segment",
            },
        )
    )
    assert payload["stage"] == STAGE_C
    assert payload["stages"]["D_measured_geometric_span_established"]["qualified"] is False
    assert payload["admission"] == ADMISSION_REFUSED
    assert payload["admission_reason"] == REASON_COMPETING_SPANS
    assert payload["geometric_subject"]["physical_measurement_status"] == "withheld_no_valid_scale"


def test_missing_termination_stops_before_any_physical_measurement():
    payload = _evidence(
        termination={
            "boundary_basis": "dimension_line_stroke",
            "ends": [
                _termination("extension_line", 300.0, 150.0, 470.0, 150.0),
                None,
            ],
        }
    )
    assert payload["stage"] == STAGE_A
    assert payload["stages"]["B_dimension_line_and_terminations_qualified"]["qualified"] is False
    assert payload["geometric_subject"]["span_mm"] is None
    assert payload["admission"] == ADMISSION_REFUSED


def test_view_scale_disagreement_retains_documentary_span_only():
    payload = _evidence(scale_agreement=False, scale_error=0.2)
    assert payload["stage"] == STAGE_C
    assert payload["stages"]["D_measured_geometric_span_established"]["qualified"] is False
    assert payload["geometric_subject"]["span_pt"] == 200.0
    assert payload["geometric_subject"]["span_mm"] is None
    assert payload["geometric_subject"]["physical_measurement_status"] == "withheld_no_valid_scale"


def test_printed_geometry_bound_mark_qualifies_stage_e_without_using_the_value():
    payload = _evidence(
        mark_association={
            "status": "associated",
            "kind": "printed_element_mark",
            "mark": "U2",
            "subject_identifier": "TYPELEVEL:U2",
            "identity_scope": "type_level_printed_mark",
            "property_name": "marked_element_extent",
        },
        property_name="marked_element_extent",
        identity_scope="type_level_printed_mark",
    )
    assert payload["stage"] == STAGE_E
    assert payload["stages"]["E_engineering_property_subject_qualified"]["qualified"] is True
    assert payload["semantic_subject"]["category"] == SUBJECT_CATEGORY_MARKED_ELEMENT
    assert payload["semantic_subject"]["identifier"] == "TYPELEVEL:U2"
    assert payload["semantic_subject"]["value_independent"] is True
    assert "1411" not in json.dumps(payload["semantic_subject"]["identity_key"])


def test_ambiguous_semantic_subject_is_withheld():
    payload = _evidence(
        mark_refusal={
            "status": "ambiguous",
            "kind": "printed_element_mark",
            "marks": ["U2", "U3"],
            "reason": "two different marks in one footprint",
        }
    )
    assert payload["stage"] == STAGE_D
    assert payload["stages"]["E_engineering_property_subject_qualified"]["qualified"] is False
    assert payload["semantic_subject"] is None
    assert payload["competing_semantic_subjects"]


def test_rotated_page_identity_uses_the_stored_coordinate_orientation():
    payload = _evidence(
        orientation="H",
        coordinate_orientation="V",
        page_rotation=90,
    )
    subject = payload["geometric_subject"]
    assert subject["orientation"] == "H"
    assert subject["coordinate_orientation"] == "V"
    assert subject["page_rotation"] == 90
    assert subject["identity_key"]


def test_unresolved_view_never_reaches_stage_c_or_d():
    payload = _evidence(
        view_key=None,
        view_assignment="ambiguous_view_boundary",
        view_scale_status="ambiguous",
        applicable_scales=(),
        scale_authority="ambiguous",
    )
    assert payload["stage"] == STAGE_B
    assert payload["stages"]["C_view_membership_qualified"]["qualified"] is False
    assert payload["admission"] == ADMISSION_REFUSED
    assert payload["geometric_subject"]["span_mm"] is None


def test_ocr_origin_is_advisory_and_never_a_physical_measurement():
    payload = _evidence(evidence_origin="ocr")
    assert payload["stage"] == STAGE_C
    assert payload["geometric_subject"]["evidence_origin"] == "ocr"
    assert payload["stages"]["D_measured_geometric_span_established"]["qualified"] is False
    assert payload["geometric_subject"]["span_mm"] is None
    assert payload["admission"] == ADMISSION_REFUSED
    assert payload["admission_reason"] == "ocr_or_non_native_evidence_not_eligible_for_physical_measurement"


# ---------------------------------------------------------------------------
# Production-path geometry membership
# ---------------------------------------------------------------------------


def _seg(x0, y0, x1, y1, style="solid"):
    return {
        "k": "s",
        "x0": x0,
        "y0": y0,
        "x1": x1,
        "y1": y1,
        "style": style,
        "w": 1.0,
        "path": 1,
        "item": 0,
        "seqno": 1,
        "layer": "",
    }


def _span(text, x0, y0, x1, y1, size=8.0, dx=1.0, dy=0.0):
    return {
        "text": text,
        "x0": x0,
        "y0": y0,
        "x1": x1,
        "y1": y1,
        "size": size,
        "direction_x": dx,
        "direction_y": dy,
    }


def _block(x0, y0, x1, y1):
    segments = []
    count = 28
    for i in range(count):
        xa = x0 + (x1 - x0) * i / count
        xb = x0 + (x1 - x0) * (i + 1) / count
        ya = y0 if i % 2 == 0 else y1
        yb = y1 if i % 2 == 0 else y0
        segments.append(_seg(xa, ya, xb, yb))
    return segments


def _titled_view(heading, scale, x, y, width=220.0, height=240.0):
    spans = [
        _span(heading, x, y, x + 90.0, y + 12.0, size=10.0),
        _span(scale, x, y + 14.0, x + 30.0, y + 30.0, size=8.0),
    ]
    geometry = _block(x, y + 50.0, x + width, y + 50.0 + height)
    return spans, geometry


def _detect(spans, geometry):
    return detect_dimension_annotations(
        page_uid="page-g4c-test",
        spans=spans,
        geometry=geometry,
        page_width=900.0,
        page_height=700.0,
        scale=None,
    )


def test_gutter_label_is_attributed_from_its_dimension_geometry():
    left_spans, left_geometry = _titled_view("SNI\u00d0 I", "1:20", 80.0, 80.0, width=390.0)
    right_spans, right_geometry = _titled_view("SNI\u00d0 J", "1:20", 520.0, 80.0)
    # A vertical dimension line sits in the gutter; both extension lines reach
    # into the left view. 200 pt at 1:20 is 1411 mm.
    geometry = left_geometry + right_geometry + [
        _seg(470.0, 150.0, 470.0, 350.0),
        _seg(250.0, 150.0, 470.0, 150.0),
        _seg(250.0, 350.0, 470.0, 350.0),
    ]
    spans = left_spans + right_spans + [
        _span("1411", 478.0, 240.0, 486.0, 250.0, size=8.0, dx=0.0, dy=1.0)
    ]
    detection = _detect(spans, geometry)
    left = next(view for view in detection.views if view.heading == "SNI\u00d0 I")
    annotation = next(item for item in detection.annotations if item.printed_value == 1411)
    assert annotation.view_key == left.view_key
    assert annotation.view_assignment == "dimension_line_geometry"
    assert annotation.span_pt == 200.0
    subject = annotation.evidence["geometric_subject"]
    assert subject["stage"] == STAGE_D
    assert subject["admission"] == ADMISSION_ADMITTED
    assert subject["geometric_subject"]["span_mm"] == 1411.111
    assert subject["printed_value_used_for_subject_selection"] is False


def test_dimension_connecting_two_views_is_not_recovered():
    left_spans, left_geometry = _titled_view("SNI\u00d0 I", "1:20", 80.0, 80.0, width=300.0)
    right_spans, right_geometry = _titled_view("SNI\u00d0 J", "1:20", 520.0, 80.0)

    def tick(x, y, size=8.0):
        return _seg(x - size / 2, y - size / 2, x + size / 2, y + size / 2)

    # A horizontal dimension line crosses the gutter and terminates in each
    # view. Its label is centred in the gutter; the geometry connects two views,
    # so no single view may be claimed.
    geometry = left_geometry + right_geometry + [
        _seg(300.0, 245.0, 600.0, 245.0),
        tick(300.0, 245.0),
        tick(600.0, 245.0),
    ]
    spans = left_spans + right_spans + [
        _span("1764", 445.0, 236.0, 455.0, 244.0, size=8.0, dx=1.0, dy=0.0)
    ]
    detection = _detect(spans, geometry)
    annotation = next(item for item in detection.annotations if item.printed_value == 1764)
    assert annotation.view_key is None
    assert annotation.view_assignment in ("unknown", "ambiguous_view_boundary")
    subject = annotation.evidence["geometric_subject"]
    assert subject["stage"] in (STAGE_A, STAGE_B)
    assert subject["stages"]["C_view_membership_qualified"]["qualified"] is False
    assert subject["admission"] == ADMISSION_REFUSED


def test_annotation_version_marks_the_new_evidence_layer():
    # GENERALIZATION-4F advanced the additive evidence layer with source-pointer
    # localization; the G4C stage-D subject evidence is unchanged. CONSTRUCTION
    # REVIEW-18 advanced it (2.19.0) with candidate-selection evidence only.
    # CONSTRUCTION REVIEW-19 advances it (2.20.0) with the additive geometry-first
    # correspondence record; the G4C stage-D rule itself is unchanged.
    # CONSTRUCTION REVIEW-21 advances it (2.21.0) only for scale-cue recognition;
    # the G4C stage-D rule is unchanged.
    assert DIMENSION_ANNOTATION_VERSION == "2.21.0"


# ---------------------------------------------------------------------------
# Production extract → index path
# ---------------------------------------------------------------------------


def _pdf_with_two_open_sections(path):
    mm_per_pt = 25.4 / 72.0 * 20.0
    length = 1000.0 / mm_per_pt
    doc = fitz.open()
    page = doc.new_page(width=1191.0, height=842.0)

    def comb(x0, x1, y0, y1, count=30):
        page.draw_line((x0, y0), (x1, y0), width=0.6)
        for i in range(count):
            x = x0 + (x1 - x0) * i / (count - 1)
            page.draw_line((x, y0), (x, y1), width=0.6)

    def heading(x, text):
        page.insert_text((x, 110.0), text, fontsize=11.0)
        page.insert_text((x, 130.0), "1:20", fontsize=9.0)

    def dimension(x0, y):
        x1 = x0 + length
        page.draw_line((x0, y), (x1, y), width=0.6)
        for boundary in (x0, x1):
            page.draw_line((boundary, y - 7.0), (boundary, y + 7.0), width=0.6)
        page.insert_text(((x0 + x1) / 2.0 - 12.0, y - 4.0), "1000", fontsize=10.0)

    heading(70.0, "SNI\u00d0 I")
    heading(650.0, "SNI\u00d0 J")
    comb(70.0, 500.0, 220.0, 480.0)
    comb(650.0, 1080.0, 220.0, 480.0)
    dimension(150.0, 380.0)
    dimension(750.0, 380.0)

    save_deterministic(doc, path)
    doc.close()


def test_production_index_persists_value_independent_subject_evidence(tmp_path):
    db, _cfg, run_id, _mapping = run_pdf_run(
        tmp_path, {"two-sections-g4c.pdf": _pdf_with_two_open_sections}
    )
    try:
        rows = [
            dict(row)
            for row in db.conn.execute(
                "SELECT printed_value, evidence_json, view_key, view_assignment, "
                "extractor_version FROM dimension_annotations "
                "WHERE run_id=? AND printed_value=1000",
                (run_id,),
            )
        ]
        assert len(rows) == 2
        identities = set()
        for row in rows:
            assert row["extractor_version"] == DIMENSION_ANNOTATION_VERSION
            evidence = json.loads(row["evidence_json"])
            subject = evidence["geometric_subject"]
            assert subject["stage"] == STAGE_D
            assert subject["admission"] == ADMISSION_ADMITTED
            assert subject["printed_value_used_for_subject_selection"] is False
            assert subject["comparison_admitted"] is False
            identities.add(subject["geometric_subject"]["identity_key"])
        # The two genuinely different spans are different subjects even though
        # both print the same value.
        assert len(identities) == 2
        assert db.conn.execute(
            "SELECT COUNT(*) FROM visual_comparisons WHERE run_id=?", (run_id,)
        ).fetchone()[0] == 0
    finally:
        db.close()
