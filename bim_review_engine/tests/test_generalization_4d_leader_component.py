"""GENERALIZATION-4D: leader-connected component designation evidence.

The positive rule is deliberately narrow: an explicit printed component
designation (a structural profile size or a material/thickness declaration) must
be connected by a real native leader to the exact closed footprint whose extent
the dimension already measures. The printed value is never an input to the
subject rule.

The negative cases prove that a leader crossing the footprint to a component
behind it, a label with no leader, and two different leader-connected
designations are all refused rather than resolved by proximity.
"""

from __future__ import annotations

import json

from bim_engine.constants import INDEX_RULE_VERSION
from bim_engine.dimension_annotations import (
    ASSOCIATION_KIND_LEADER_COMPONENT,
    DIMENSION_ANNOTATION_VERSION,
    detect_dimension_annotations,
)
from bim_engine.dimension_subject_binding import (
    ADMISSION_ADMITTED,
    STAGE_D,
    STAGE_E,
    SUBJECT_CATEGORY_LEADER_COMPONENT,
    build_subject_evidence,
)


MM_PER_PT = 25.4 / 72.0


def _seg(x0, y0, x1, y1, *, style="solid", width=0.6):
    return {
        "k": "s",
        "x0": x0,
        "y0": y0,
        "x1": x1,
        "y1": y1,
        "style": style,
        "w": width,
        "path": 1,
        "item": 0,
        "seqno": 1,
        "layer": "",
    }


def _span(text, x0, y0, x1, y1, *, size=8.0, dx=1.0, dy=0.0):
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


def _view_geometry():
    """A view heading, a declared 1:10 scale and a harmless body comb."""
    spans = [
        _span("SNI\u00d0 F.3", 80.0, 80.0, 170.0, 92.0, size=10.0),
        _span("1:10", 80.0, 96.0, 112.0, 110.0, size=8.0),
    ]
    geometry = [_seg(80.0, 120.0, 500.0, 120.0)]
    for i in range(30):
        x = 80.0 + (420.0 * i / 29.0)
        geometry.append(_seg(x, 120.0, x, 500.0))
    return spans, geometry


def _plate_geometry(scale=10.0):
    """A 200 x 90 mm plate at the declared scale, plus its 200 mm dimension."""
    width = 200.0 / (MM_PER_PT * scale)
    height = 90.0 / (MM_PER_PT * scale)
    x0, y0 = 300.0, 250.0
    x1, y1 = x0 + width, y0 + height
    line_y = 320.0
    geometry = [
        _seg(x0, y0, x1, y0),
        _seg(x1, y0, x1, y1),
        _seg(x1, y1, x0, y1),
        _seg(x0, y1, x0, y0),
        # The measured dimension line is outside the plate; the two extension
        # lines reach from the plate's own edges through the line, so the line
        # is a separate dimension claim rather than one side of a closed box.
        _seg(x0, line_y, x1, line_y),
        _seg(x0, y1, x0, line_y + 6.0),
        _seg(x1, y1, x1, line_y + 6.0),
    ]
    spans = [
        _span("200", x0 + 24.0, line_y + 3.0, x0 + 32.0, line_y + 11.0, size=8.0),
    ]
    return spans, geometry, (x0, y0, x1, y1)


def _detect(spans, geometry):
    return detect_dimension_annotations(
        page_uid="page-g4d-test",
        spans=spans,
        geometry=geometry,
        page_width=900.0,
        page_height=700.0,
        scale=None,
    )


def _annotation(detection):
    return next(item for item in detection.annotations if item.printed_value == 200)


def test_leader_connected_material_designation_qualifies_stage_e():
    view_spans, view_geometry = _view_geometry()
    plate_spans, plate_geometry, (x0, y0, x1, y1) = _plate_geometry()
    label = _span("Flatst\u00e1l t=6mm", x1 + 24.0, y0 + 2.0, x1 + 100.0, y0 + 10.0, size=8.0)
    # The leader starts at the label and ends 3.3 pt outside the plate's right
    # edge. It reaches the boundary but never enters the footprint.
    leader = _seg(x1 + 24.0, y0 + 6.0, x1 + 3.3, y0 + 22.0)
    detection = _detect(
        view_spans + plate_spans + [label],
        view_geometry + plate_geometry + [leader],
    )
    annotation = _annotation(detection)
    assert annotation.status == "supported"
    association = annotation.evidence.get("mark_association")
    assert association is not None
    assert association["kind"] == ASSOCIATION_KIND_LEADER_COMPONENT
    assert association["raw_label"] == "Flatst\u00e1l t=6mm"
    assert association["property_name"] == "component_extent_along_annotation_axis"
    assert association["subject_identifier"].startswith("COMPONENT:")
    assert association["leader"]["end_gap_pt"] <= association["tolerance_pt"]
    subject = annotation.evidence["geometric_subject"]
    assert subject["stage"] == STAGE_E
    assert subject["admission"] == ADMISSION_ADMITTED
    assert subject["semantic_subject"]["category"] == SUBJECT_CATEGORY_LEADER_COMPONENT
    assert subject["printed_value_used_for_subject_selection"] is False
    assert subject["comparison_admitted"] is False
    correspondence = subject["cross_view_correspondence"]
    assert correspondence["status"] == "withheld_no_validated_view_relationship"
    assert correspondence["correspondence_admitted"] is False
    assert correspondence["comparison_admitted"] is False
    assert correspondence["subject_identity_key"] == (
        subject["semantic_subject"]["identity_key"]
    )


def test_leader_crossing_the_footprint_is_refused():
    view_spans, view_geometry = _view_geometry()
    plate_spans, plate_geometry, (x0, y0, x1, y1) = _plate_geometry()
    # The profile label's leader passes through the plate and ends inside it, so
    # it points at a component behind the plate, not at the plate itself.
    label = _span("RHS 70x70x4", x1 + 24.0, y0 + 32.0, x1 + 90.0, y0 + 40.0, size=8.0)
    leader = _seg(x1 + 24.0, y0 + 36.0, x0 + 40.0, y0 + 20.0)
    detection = _detect(
        view_spans + plate_spans + [label],
        view_geometry + plate_geometry + [leader],
    )
    annotation = _annotation(detection)
    assert annotation.evidence.get("mark_association") is None
    assert annotation.evidence["geometric_subject"]["stage"] == STAGE_D
    assert annotation.evidence["geometric_subject"]["semantic_subject"] is None


def test_label_without_a_native_leader_is_not_bound():
    view_spans, view_geometry = _view_geometry()
    plate_spans, plate_geometry, (x0, y0, x1, y1) = _plate_geometry()
    label = _span("Flatst\u00e1l t=6mm", x1 + 24.0, y0 + 2.0, x1 + 100.0, y0 + 10.0, size=8.0)
    detection = _detect(
        view_spans + plate_spans + [label],
        view_geometry + plate_geometry,
    )
    annotation = _annotation(detection)
    assert annotation.evidence.get("mark_association") is None
    assert annotation.evidence["geometric_subject"]["stage"] == STAGE_D


def test_two_different_leader_connected_designations_are_ambiguous():
    view_spans, view_geometry = _view_geometry()
    plate_spans, plate_geometry, (x0, y0, x1, y1) = _plate_geometry()
    first = _span("Flatst\u00e1l t=6mm", x1 + 24.0, y0 + 2.0, x1 + 100.0, y0 + 10.0, size=8.0)
    second = _span("RHS 70x70x4", x1 + 24.0, y0 + 18.0, x1 + 90.0, y0 + 26.0, size=8.0)
    leaders = [
        _seg(x1 + 24.0, y0 + 6.0, x1 + 3.3, y0 + 22.0),
        _seg(x1 + 24.0, y0 + 22.0, x1 + 3.3, y0 + 30.0),
    ]
    detection = _detect(
        view_spans + plate_spans + [first, second],
        view_geometry + plate_geometry + leaders,
    )
    annotation = _annotation(detection)
    refusal = annotation.evidence.get("leader_component_refusal")
    assert refusal is not None
    assert refusal["status"] == "ambiguous"
    assert len(refusal["marks"]) == 2
    subject = annotation.evidence["geometric_subject"]
    assert subject["stage"] == STAGE_D
    assert subject["semantic_subject"] is None
    assert subject["competing_semantic_subjects"]


def test_semantic_identity_is_value_independent():
    def evidence(value):
        return build_subject_evidence(
            annotation_key="ann-g4d",
            page_uid="page-g4d",
            printed_text=str(int(value)),
            printed_value=value,
            orientation="H",
            coordinate_orientation="H",
            dimension_line=320.0,
            boundaries=[300.0, 356.69],
            span_pt=56.69,
            termination={
                "boundary_basis": "dimension_line_termination",
                "ends": [
                    {
                        "kind": "extension_line",
                        "segment": {"x0": 300.0, "y0": 275.51, "x1": 300.0, "y1": 320.0},
                    },
                    {
                        "kind": "extension_line",
                        "segment": {"x0": 356.69, "y0": 275.51, "x1": 356.69, "y1": 320.0},
                    },
                ],
            },
            declared_scale_denominator=10,
            scale_error=0.0001,
            scale_agreement=True,
            view_key="view-f3",
            view_assignment="dimension_line_geometry",
            view_scale_status="explicit",
            applicable_scales=(10,),
            scale_authority="view_declaration",
            association={"status": "associated", "footprint": [300.0, 250.0, 356.69, 275.51]},
            mark_association={
                "status": "associated",
                "kind": ASSOCIATION_KIND_LEADER_COMPONENT,
                "mark": "FLATST\u00c1L T=6MM",
                "raw_label": "Flatst\u00e1l t=6mm",
                "subject_identifier": "COMPONENT:view-f3:FLATST\u00c1LT=6MM",
                "identity_scope": "view_component_designation",
                "property_name": "component_extent_along_annotation_axis",
                "direction": "H",
            },
            mark_refusal=None,
            member_profile_refusal=None,
            leader_component_refusal=None,
            note_binding=None,
            property_name="component_extent_along_annotation_axis",
            element_type=None,
            identity_scope="view_component_designation",
            alternatives=(),
            status="supported",
            unit_status="inferred_construction_mm_convention",
            coordinate_frame="cropbox_unrotated",
            page_rotation=0,
        )

    left = evidence(200.0)
    right = evidence(9999.0)
    assert left["stage"] == STAGE_E
    assert right["stage"] == STAGE_E
    assert (
        left["semantic_subject"]["identity_key"]
        == right["semantic_subject"]["identity_key"]
    )
    assert left["semantic_subject"]["value_independent"] is True


def test_stage_d_requires_terminations_to_bound_the_recorded_span():
    payload = build_subject_evidence(
        annotation_key="ann-g4d-mismatch",
        page_uid="page-g4d",
        printed_text="200",
        printed_value=200.0,
        orientation="H",
        coordinate_orientation="H",
        dimension_line=320.0,
        boundaries=[300.0, 356.69],
        span_pt=56.69,
        termination={
            "boundary_basis": "dimension_line_stroke",
            "ends": [
                {
                    "kind": "extension_line",
                    "segment": {"x0": 297.0, "y0": 275.51, "x1": 297.0, "y1": 320.0},
                },
                {
                    "kind": "extension_line",
                    "segment": {"x0": 356.69, "y0": 275.51, "x1": 356.69, "y1": 320.0},
                },
            ],
        },
        declared_scale_denominator=10,
        scale_error=0.0001,
        scale_agreement=True,
        view_key="view-f3",
        view_assignment="dimension_line_geometry",
        view_scale_status="explicit",
        applicable_scales=(10,),
        scale_authority="view_declaration",
        association=None,
        mark_association=None,
        mark_refusal=None,
        member_profile_refusal=None,
        note_binding=None,
        property_name=None,
        element_type=None,
        identity_scope=None,
        alternatives=(),
        status="supported",
        unit_status="inferred_construction_mm_convention",
        coordinate_frame="cropbox_unrotated",
        page_rotation=0,
    )
    assert payload["stage"] != STAGE_D
    assert payload["stages"]["D_measured_geometric_span_established"]["qualified"] is False
    assert (
        payload["stages"]["D_measured_geometric_span_established"]["reason"]
        == "recorded_terminations_do_not_bound_the_recorded_span"
    )
    assert payload["admission"] == "refused"


def test_versions_mark_the_new_layer():
    # GENERALIZATION-4F advanced the annotation evidence layer and re-queued
    # indexes for source-pointer localization; the G4D leader rule is unchanged.
    # CONSTRUCTION REVIEW-4 re-queued indexes again for native body-text
    # references (2.9.12); the annotation/leader evidence is unchanged.
    # CONSTRUCTION REVIEW-18 advances both (2.19.0 / 2.9.16) with independent
    # candidate-selection evidence; the leader/component rule is unchanged.
    # CONSTRUCTION REVIEW-19 advances both (2.20.0 / 2.9.17) with the additive
    # geometry-first correspondence record; the leader/component rule is unchanged.
    # CONSTRUCTION REVIEW-21 advances both (2.21.0 / 2.9.18) only for scale-cue
    # recognition; the leader/component rule is unchanged.
    assert DIMENSION_ANNOTATION_VERSION == "2.21.0"
    assert INDEX_RULE_VERSION == "2.9.19"
