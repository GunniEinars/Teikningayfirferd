"""GENERALIZATION-4E: printed cross-view correspondence evidence.

The positive rule is an explicit printed detail/section balloon whose label
equals exactly one printed view heading on the same page. The source view is the
callout's printed parent label (``F`` for ``F.3``), not the nearest heading. A
shared type label such as ``Flatstál t=6mm`` is never instance identity.

These are synthetic production-pipeline proofs; the real-corpus measurement is
recorded in the G4E acceptance documents.
"""

from __future__ import annotations

from bim_engine.dimension_annotations import detect_dimension_annotations
from bim_engine.dimension_subject_binding import (
    STAGE_F,
    build_subject_evidence,
    cross_view_correspondence_payload,
)
from bim_engine.drawing_views import detect_drawing_views
from bim_engine.printed_callouts import (
    LOCAL_CALLOUT_METHOD,
    detect_printed_callouts,
    is_callout_label,
    view_printed_labels,
)

MM_PER_PT = 25.4 / 72.0


def _seg(x0, y0, x1, y1, *, width=0.5, style="solid"):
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


def _callout_balloon(cx, cy):
    """A small closed balloon plus a right-pointing leader at ``(cx, cy)``."""

    return [
        _seg(cx - 16, cy - 12, cx - 2, cy - 26),
        _seg(cx - 2, cy - 26, cx + 18, cy - 8),
        _seg(cx + 18, cy - 8, cx + 2, cy + 12),
        _seg(cx + 2, cy + 12, cx - 16, cy - 12),
        _seg(cx + 18, cy - 8, cx + 34, cy - 8),
    ]


def _two_views():
    spans = [
        _span("SNIÐ F", 80.0, 80.0, 125.0, 94.0, size=11.0, dx=1.0, dy=0.0),
        _span("1:20", 80.0, 100.0, 112.0, 114.0, size=8.0, dx=1.0, dy=0.0),
        _span("SNIÐ F.3", 520.0, 80.0, 585.0, 94.0, size=11.0, dx=1.0, dy=0.0),
        _span("1:10", 520.0, 100.0, 552.0, 114.0, size=8.0, dx=1.0, dy=0.0),
    ]
    geometry = [
        _seg(80.0, 140.0, 470.0, 140.0),
        _seg(520.0, 140.0, 850.0, 140.0),
    ]
    return spans, geometry


def _views(spans, geometry):
    return detect_drawing_views(
        page_uid="page-g4e",
        spans=spans,
        geometry=geometry,
        page_width=900.0,
        page_height=600.0,
    )


def test_printed_view_labels_are_value_blind_and_dotted():
    assert is_callout_label("F.3")
    assert is_callout_label("B.1")
    assert not is_callout_label("U1")
    assert not is_callout_label("1:10")
    assert view_printed_labels("SNIÐ F.3") == ("F.3",)
    assert view_printed_labels("SNIÐ F") == ("F",)


def test_rotated_heading_joins_a_right_side_view_label():
    # On a 90-degree page the label that precedes the heading in reading order
    # appears to the right of the keyword in the display frame. It must still be
    # part of the printed heading.
    spans = [
        _span("F", 84.77, 670.56, 98.03, 677.82, size=11.88, dx=0.0, dy=-1.0),
        _span("SNIÐ", 84.17, 699.23, 97.43, 727.62, size=11.88, dx=0.0, dy=-1.0),
        _span("1:20", 99.29, 704.50, 112.55, 727.62, size=8.0, dx=0.0, dy=-1.0),
    ]
    detection = detect_drawing_views(
        page_uid="page-g4e-rotated",
        spans=spans,
        geometry=[],
        page_width=1191.0,
        page_height=1684.0,
        rotation=90,
    )
    assert len(detection.views) == 1
    assert detection.views[0].heading == "SNIÐ F"


def test_printed_detail_callout_admits_a_view_relationship():
    spans, geometry = _two_views()
    label = _span("F.3", 296.0, 294.0, 310.0, 306.0, size=11.0)
    views = _views(spans, geometry)
    detection = detect_printed_callouts(
        page_uid="page-g4e",
        spans=spans + [label],
        geometry=geometry + _callout_balloon(314.0, 300.0),
        views=views.views,
    )
    assert detection.counts["admitted"] == 1
    callout = detection.admitted[0]
    assert callout.normalized_label == "F.3"
    assert callout.source_view_heading == "SNIÐ F"
    assert callout.target_view_heading == "SNIÐ F.3"
    assert callout.source_view_basis == "printed_callout_parent_view_label"
    assert callout.pointer_tip is not None
    assert callout.evidence["basis"] == "printed_native_callout_balloon_and_unique_view_label"
    assert callout.status == "admitted"


def test_second_unrelated_layout_with_a_different_label_transfers():
    # A different page size, different labels and different coordinates must
    # follow the same rule. The rule is the printed label hierarchy plus a real
    # native balloon; it is not tied to the F.3 development example.
    spans = [
        _span("SNIÐ A", 140.0, 160.0, 185.0, 174.0, size=10.0),
        _span("1:25", 140.0, 180.0, 172.0, 194.0, size=8.0),
        _span("DEILI A.2", 900.0, 160.0, 975.0, 174.0, size=10.0),
        _span("1:5", 900.0, 180.0, 925.0, 194.0, size=8.0),
    ]
    geometry = [
        _seg(140.0, 220.0, 780.0, 220.0),
        _seg(900.0, 220.0, 1200.0, 220.0),
    ]
    views = detect_drawing_views(
        page_uid="page-g4e-transfer",
        spans=spans,
        geometry=geometry,
        page_width=1400.0,
        page_height=900.0,
    )
    label = _span("A.2", 400.0, 500.0, 414.0, 512.0, size=10.0)
    detection = detect_printed_callouts(
        page_uid="page-g4e-transfer",
        spans=spans + [label],
        geometry=geometry + _callout_balloon(418.0, 506.0),
        views=views.views,
    )
    assert detection.counts["admitted"] == 1
    callout = detection.admitted[0]
    assert callout.normalized_label == "A.2"
    assert callout.source_view_heading == "SNIÐ A"
    assert callout.target_view_heading == "DEILI A.2"
    assert callout.source_view_basis == "printed_callout_parent_view_label"


def test_competing_target_view_labels_refuse_the_callout():
    spans = [
        _span("SNIÐ F", 80.0, 80.0, 125.0, 94.0, size=11.0),
        _span("1:20", 80.0, 100.0, 112.0, 114.0, size=8.0),
        _span("SNIÐ F.3", 520.0, 80.0, 585.0, 94.0, size=11.0),
        _span("1:10", 520.0, 100.0, 552.0, 114.0, size=8.0),
        _span("SNIÐ F.3", 720.0, 80.0, 785.0, 94.0, size=11.0),
        _span("1:10", 720.0, 100.0, 752.0, 114.0, size=8.0),
    ]
    geometry = [_seg(80.0, 140.0, 840.0, 140.0)]
    views = detect_drawing_views(
        page_uid="page-g4e-competing",
        spans=spans,
        geometry=geometry,
        page_width=900.0,
        page_height=600.0,
    )
    label = _span("F.3", 400.0, 300.0, 414.0, 312.0, size=11.0)
    detection = detect_printed_callouts(
        page_uid="page-g4e-competing",
        spans=spans + [label],
        geometry=geometry + _callout_balloon(418.0, 306.0),
        views=views.views,
    )
    assert detection.counts["admitted"] == 0
    assert any(
        item["reason"] == "callout_label_matches_competing_view_headings"
        for item in detection.refusals
    )


def test_callout_label_without_a_native_balloon_is_refused():
    spans, geometry = _two_views()
    label = _span("F.3", 296.0, 294.0, 310.0, 306.0, size=11.0)
    views = _views(spans, geometry)
    detection = detect_printed_callouts(
        page_uid="page-g4e",
        spans=spans + [label],
        geometry=geometry,
        views=views.views,
    )
    assert detection.counts["admitted"] == 0
    assert detection.refusals
    assert any(
        item["reason"] == "no_native_callout_balloon_or_pointer"
        for item in detection.refusals
    )


def test_ocr_callout_label_is_never_geometry_authority():
    spans, geometry = _two_views()
    label = _span("F.3", 296.0, 294.0, 310.0, 306.0, size=11.0)
    label["evidence_origin"] = "ocr"
    views = _views(spans, geometry)
    detection = detect_printed_callouts(
        page_uid="page-g4e",
        spans=spans + [label],
        geometry=geometry + _callout_balloon(314.0, 300.0),
        views=views.views,
    )
    assert detection.counts["admitted"] == 0
    assert any(
        item["reason"] == "callout_label_is_not_native"
        for item in detection.refusals
    )


def _subject_payload(*, label="FLATSTÁL T=6MM", footprint, direction="H", value=90.0):
    return build_subject_evidence(
        annotation_key=f"ann-{value}-{direction}",
        page_uid="page-g4e",
        printed_text=str(int(value)),
        printed_value=value,
        orientation=direction,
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
        association={"status": "associated", "footprint": list(footprint)},
        mark_association={
            "status": "associated",
            "kind": "leader_bound_component_designation",
            "mark": label,
            "raw_label": label,
            "subject_identifier": f"COMPONENT:view-f3:{label}",
            "identity_scope": "view_component_designation",
            "property_name": "component_extent_along_annotation_axis",
            "direction": direction,
            "footprint": list(footprint),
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


def test_same_type_label_on_two_footprints_is_not_one_instance():
    left = _subject_payload(footprint=[300.0, 250.0, 356.69, 275.51])
    right = _subject_payload(footprint=[500.0, 250.0, 556.69, 275.51])
    left_semantic = left["semantic_subject"]
    right_semantic = right["semantic_subject"]
    assert left_semantic["type_label"] == right_semantic["type_label"]
    assert (
        left_semantic["component_instance_key"]
        != right_semantic["component_instance_key"]
    )
    assert left_semantic["instance_scope"] == "view_component_instance"


def test_two_extents_of_one_footprint_share_the_instance_but_not_the_axis():
    horizontal = _subject_payload(footprint=[300.0, 250.0, 356.69, 275.51], direction="H")
    vertical = _subject_payload(footprint=[300.0, 250.0, 356.69, 275.51], direction="V")
    h = horizontal["semantic_subject"]
    v = vertical["semantic_subject"]
    assert h["component_instance_key"] == v["component_instance_key"]
    assert h["identity_key"] != v["identity_key"]


def test_stage_f_withholds_property_when_source_has_no_subject():
    target = {
        "annotation_key": "target-1",
        "category": "leader_bound_component_extent",
        "type_label": "FLATSTÁL T=6MM",
        "component_instance_key": "instance-1",
        "property": "component_extent_along_annotation_axis",
        "direction": "V",
        "value": 200.0,
        "unit": "mm",
    }
    payload = cross_view_correspondence_payload(
        callout={
            "page_uid": "page-g4e",
            "label": "F.3",
            "source_view_key": "view-f",
            "target_view_key": "view-f3",
            "basis": "printed_callout",
        },
        target_subjects=[target],
        source_subjects=[],
    )
    assert payload["stage"] == STAGE_F
    assert payload["qualified"] is False
    assert payload["view_relationship"]["admitted"] is True
    assert payload["subject_correspondence"]["admitted"] is False
    assert payload["status"] == "view_correspondence_admitted_subject_property_withheld"
    assert payload["comparison_admitted"] is False


def test_stage_f_admits_a_type_property_pair_without_a_comparison():
    target = {
        "annotation_key": "target-1",
        "category": "leader_bound_component_extent",
        "type_label": "RHS 70X70X4",
        "component_instance_key": "instance-target",
        "property": "component_extent_along_annotation_axis",
        "direction": "H",
        "value": 90.0,
        "unit": "mm",
    }
    source = {
        "annotation_key": "source-1",
        "category": "leader_bound_component_extent",
        "type_label": "RHS 70X70X4",
        "component_instance_key": "instance-source",
        "property": "component_extent_along_annotation_axis",
        "direction": "H",
        "value": 90.0,
        "unit": "mm",
    }
    payload = cross_view_correspondence_payload(
        callout={
            "page_uid": "page-g4e",
            "label": "F.3",
            "source_view_key": "view-f",
            "target_view_key": "view-f3",
            "basis": "printed_callout",
        },
        target_subjects=[target],
        source_subjects=[source],
    )
    assert payload["qualified"] is True
    assert payload["subject_correspondence"]["admitted"] is True
    assert payload["comparison_admitted"] is False


def test_stage_f_refuses_competing_target_component_instances():
    targets = [
        {
            "annotation_key": "target-1",
            "category": "leader_bound_component_extent",
            "type_label": "FLATSTÁL T=6MM",
            "component_instance_key": "instance-a",
            "property": "component_extent_along_annotation_axis",
            "direction": "H",
            "value": 90.0,
            "unit": "mm",
        },
        {
            "annotation_key": "target-2",
            "category": "leader_bound_component_extent",
            "type_label": "FLATSTÁL T=6MM",
            "component_instance_key": "instance-b",
            "property": "component_extent_along_annotation_axis",
            "direction": "H",
            "value": 90.0,
            "unit": "mm",
        },
    ]
    payload = cross_view_correspondence_payload(
        callout={"page_uid": "page-g4e", "label": "F.3"},
        target_subjects=targets,
        source_subjects=[],
    )
    assert payload["qualified"] is False
    assert payload["status"] == "withheld_target_has_competing_component_instances"


def test_leadered_component_is_not_emitted_to_the_comparator(tmp_path):
    # The comparison adapter must not turn a local material label into a
    # comparison subject. A leader-bound row is skipped; an ordinary printed
    # element mark on the same shape is still emitted, proving the guard is
    # selective rather than a blanket disabling of the adapter.
    import sqlite3

    from bim_engine.skill_dimension import general_annotation_dimensions

    class _FakeDb:
        pass

    db = _FakeDb()
    db.conn = sqlite3.connect(":memory:")
    db.conn.row_factory = sqlite3.Row
    db.conn.execute(
        """
        CREATE TABLE dimension_annotations (
            annotation_key TEXT, run_id TEXT, page_uid TEXT,
            status TEXT, scale_agreement INTEGER, printed_text TEXT,
            evidence_json TEXT, orientation TEXT, text_bbox_json TEXT,
            dimension_line REAL, boundary0 REAL, boundary1 REAL,
            printed_value REAL, span_pt REAL, declared_scale_denominator INTEGER,
            scale_error REAL, printed_unit TEXT, unit_status TEXT,
            view_key TEXT, extractor_version TEXT
        )
        """
    )

    def evidence(kind, mark):
        return {
            "page_role": "drawing",
            "coordinate_orientation": "H",
            "mark_association": {
                "status": "associated",
                "kind": kind,
                "mark": mark,
                "subject_identifier": f"COMPONENT:view:{mark}",
                "property_name": "component_extent_along_annotation_axis",
                "direction": "H",
            },
        }

    import json

    for key, kind, mark in (
        ("leader", "leader_bound_component_designation", "FLATSTÁL T=6MM"),
        ("mark", "printed_element_mark", "U2"),
    ):
        db.conn.execute(
            """
            INSERT INTO dimension_annotations VALUES (
                ?, 'run-g4e', 'page-g4e', 'supported', 1, '200', ?, 'H', '[0,0,10,10]',
                320.0, 300.0, 356.69, 200.0, 56.69, 10, 0.0001,
                '', 'inferred_construction_mm_convention', 'view-f3', '2.12.0'
            )
            """,
            (key, json.dumps(evidence(kind, mark))),
        )
    observations = general_annotation_dimensions(db, "run-g4e", "page-g4e")
    assert [item.element_identifier for item in observations] == ["TYPELEVEL:U2"]


def test_detector_does_not_invent_a_callout_without_a_balloon():
    detection = detect_dimension_annotations(
        page_uid="page-g4e",
        spans=[
            _span("SNIÐ F.3", 80.0, 80.0, 145.0, 94.0, size=11.0),
            _span("1:10", 80.0, 100.0, 112.0, 114.0, size=8.0),
        ],
        geometry=[_seg(80.0, 140.0, 500.0, 140.0)],
        page_width=900.0,
        page_height=600.0,
        scale=None,
    )
    assert detection.cross_view_relationships == ()


def test_local_callout_method_is_explicit():
    assert LOCAL_CALLOUT_METHOD == "local_callout_bubble"
