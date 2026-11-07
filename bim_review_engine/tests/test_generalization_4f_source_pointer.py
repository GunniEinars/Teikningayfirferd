"""GENERALIZATION-4F — source-pointer localization and cross-view correspondence.

An admitted printed callout relates two views. GENERALIZATION-4F additionally
localizes the callout's native pointer to *source drawing geometry* and records
whether the pointer reaches one closed component, a region/assembly, competing
components or nothing. A valid view reference alone never establishes that a
source component is the same component shown in the target detail.

These are synthetic production-pipeline proofs; the real-corpus measurement is
recorded in the G4F acceptance documents.
"""

from __future__ import annotations

from dataclasses import dataclass

from bim_engine.dimension_annotations import (
    DimensionAnnotation,
    _bind_cross_view_relationships,
)
from bim_engine.dimension_subject_binding import (
    STAGE_F,
    build_subject_evidence,
    cross_view_correspondence_payload,
)
from bim_engine.drawing_views import detect_drawing_views
from bim_engine.printed_callouts import detect_printed_callouts
from bim_engine.source_pointer import (
    STATUS_AMBIGUOUS,
    STATUS_COMPONENT,
    STATUS_NO_CONTACT,
    STATUS_NO_POINTER,
    STATUS_REGION,
    localize_source_pointer,
)
from bim_engine.spatial_geometry import SpatialIndex

MM_PER_PT = 25.4 / 72.0


# ---------------------------------------------------------------------------
# Synthetic native primitives
# ---------------------------------------------------------------------------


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


def _rect(x0, y0, x1, y1, *, width=0.5):
    return [
        _seg(x0, y0, x1, y0, width=width),
        _seg(x1, y0, x1, y1, width=width),
        _seg(x1, y1, x0, y1, width=width),
        _seg(x0, y1, x0, y0, width=width),
    ]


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


def _leader(x0, y, x1, *, width=0.5):
    return _seg(x0, y, x1, y, width=width)


def _box(box):
    return [round(float(value), 3) for value in box]


# ---------------------------------------------------------------------------
# Source-pointer localization unit proofs
# ---------------------------------------------------------------------------


def test_pointer_inside_a_closed_component_is_localized_as_a_component():
    geometry = _rect(100.0, 100.0, 160.0, 140.0)
    result = localize_source_pointer(
        pointer_tip=(130.0, 120.0),
        pointer_segments=[],
        geometry=geometry,
        index=SpatialIndex(geometry),
    )
    assert result["status"] == STATUS_COMPONENT
    assert result["component_count"] == 1
    assert result["components"][0]["pointer_inside"] is True
    assert result["components"][0]["bbox"] == _box((100.0, 100.0, 160.0, 140.0))
    assert result["printed_value_used"] is False
    assert result["authority"] == "geometric_localization_not_engineering_subject"


def test_pointer_on_an_open_drawing_line_is_region_context():
    # A single long line is real drawing geometry but has no closed boundary, so
    # it is region/assembly context, not a component identity.
    geometry = [_seg(50.0, 200.0, 400.0, 200.0)]
    result = localize_source_pointer(
        pointer_tip=(220.0, 200.0),
        pointer_segments=[],
        geometry=geometry,
        index=SpatialIndex(geometry),
    )
    assert result["status"] == STATUS_REGION
    assert result["component_count"] == 0
    assert result["region_bbox"] is not None


def test_pointer_in_empty_space_is_refused_not_snapped_to_the_nearest_line():
    geometry = [_seg(50.0, 300.0, 400.0, 300.0)]
    result = localize_source_pointer(
        pointer_tip=(220.0, 260.0),
        pointer_segments=[],
        geometry=geometry,
        index=SpatialIndex(geometry),
    )
    assert result["status"] == STATUS_NO_CONTACT
    assert result["nearest_distance_pt"] == 40.0


def test_pointer_between_two_components_is_ambiguous():
    geometry = _rect(100.0, 100.0, 160.0, 160.0) + _rect(164.0, 100.0, 224.0, 160.0)
    # Two closed footprints exist; the pointer sits inside the left one but its
    # contact group connects both through the shared drafting edge, so the
    # engine refuses to pick one.
    result = localize_source_pointer(
        pointer_tip=(160.0, 120.0),
        pointer_segments=[],
        geometry=geometry,
        index=SpatialIndex(geometry),
    )
    assert result["status"] == STATUS_AMBIGUOUS
    assert result["component_count"] == 2


def test_the_callout_leader_is_excluded_from_localization():
    # The pointer tip is on the callout's own leader stroke. The real drawing
    # geometry is the closed rectangle a little further away. A naive nearest
    # rule would localize the balloon to itself.
    component = _rect(200.0, 100.0, 260.0, 160.0)
    leader = _seg(190.0, 130.0, 202.0, 130.0)
    geometry = component + [leader]
    result = localize_source_pointer(
        pointer_tip=(202.0, 130.0),
        pointer_segments=[dict(leader)],
        geometry=geometry,
        index=SpatialIndex(geometry),
    )
    assert result["status"] == STATUS_COMPONENT
    assert result["components"][0]["bbox"] == _box((200.0, 100.0, 260.0, 160.0))


def test_contiguous_collinear_leader_strokes_are_both_excluded():
    component = _rect(200.0, 100.0, 260.0, 160.0)
    first = _seg(190.0, 130.0, 202.0, 130.0)
    second = _seg(180.0, 130.0, 189.0, 130.0)
    geometry = component + [first, second]
    result = localize_source_pointer(
        pointer_tip=(202.0, 130.0),
        pointer_segments=[dict(first)],
        geometry=geometry,
        index=SpatialIndex(geometry),
    )
    assert result["status"] == STATUS_COMPONENT


def test_double_line_drafting_is_one_component_not_two():
    outer = _rect(100.0, 100.0, 160.0, 160.0)
    inner = _rect(102.0, 102.0, 158.0, 158.0)
    geometry = outer + inner
    result = localize_source_pointer(
        pointer_tip=(130.0, 130.0),
        pointer_segments=[],
        geometry=geometry,
        index=SpatialIndex(geometry),
    )
    assert result["status"] == STATUS_COMPONENT
    assert result["component_count"] == 1


def test_nested_but_distinct_footprints_are_competing_components():
    outer = _rect(100.0, 100.0, 220.0, 220.0)
    inner = _rect(130.0, 130.0, 190.0, 190.0)
    result = localize_source_pointer(
        pointer_tip=(160.0, 160.0),
        pointer_segments=[],
        geometry=outer + inner,
        index=SpatialIndex(outer + inner),
    )
    assert result["status"] == STATUS_AMBIGUOUS
    assert result["component_count"] == 2


def test_missing_pointer_is_an_explicit_refusal():
    result = localize_source_pointer(
        pointer_tip=None,
        geometry=_rect(100.0, 100.0, 160.0, 160.0),
    )
    assert result["status"] == STATUS_NO_POINTER


def test_localization_is_value_blind_and_frame_stable():
    geometry = _rect(100.0, 100.0, 160.0, 140.0)
    first = localize_source_pointer(
        pointer_tip=(130.0, 120.0),
        pointer_segments=[],
        source_view_key="view-source",
        source_view_basis="printed_callout_parent_view_label",
        source_view_region=(80.0, 80.0, 120.0, 110.0),
        geometry=geometry,
        index=SpatialIndex(geometry),
        page_width=1000.0,
        page_height=700.0,
    )
    second = localize_source_pointer(
        pointer_tip=(130.0, 120.0),
        pointer_segments=[],
        source_view_key="view-source",
        source_view_basis="printed_callout_parent_view_label",
        source_view_region=(80.0, 80.0, 120.0, 110.0),
        geometry=geometry,
        index=SpatialIndex(geometry),
        page_width=1000.0,
        page_height=700.0,
    )
    assert first == second
    assert first["printed_value_used"] is False
    assert first["status"] == STATUS_COMPONENT


# ---------------------------------------------------------------------------
# Stage-F payload proofs
# ---------------------------------------------------------------------------


def _target_subject(*, key="target-1", type_label="FLATSTÁL T=6MM", direction="V", value=200.0):
    return {
        "annotation_key": key,
        "category": "leader_bound_component_extent",
        "type_label": type_label,
        "component_instance_key": f"instance-{key}",
        "property": "component_extent_along_annotation_axis",
        "direction": direction,
        "value": value,
        "unit": "mm",
    }


def _source_subject(*, key="source-1", type_label="FLATSTÁL T=6MM", direction="V", value=200.0):
    return {
        "annotation_key": key,
        "category": "leader_bound_component_extent",
        "type_label": type_label,
        "component_instance_key": f"instance-{key}",
        "property": "component_extent_along_annotation_axis",
        "direction": direction,
        "value": value,
        "unit": "mm",
    }


def _payload(*, source_pointer, source_subjects=(), target_subjects=None):
    return cross_view_correspondence_payload(
        callout={"page_uid": "page-g4f", "label": "F.3", "source_view_key": "view-f", "target_view_key": "view-f3"},
        target_subjects=[_target_subject()] if target_subjects is None else target_subjects,
        source_subjects=source_subjects,
        source_pointer=source_pointer,
    )


def test_region_localization_admits_region_correspondence_but_not_subject_identity():
    payload = _payload(source_pointer={"status": STATUS_REGION})
    assert payload["stage"] == STAGE_F
    assert payload["status"] == "region_or_assembly_correspondence_admitted"
    assert payload["region_correspondence_admitted"] is True
    assert payload["correspondence_admitted"] is False
    assert payload["qualified"] is False
    assert payload["correspondence_scope"] == "region_or_assembly"
    assert payload["subject_correspondence"]["admitted"] is False
    assert payload["comparison_admitted"] is False


def test_unlocalized_pointer_withholds_even_a_region_relationship():
    payload = _payload(source_pointer={"status": STATUS_NO_CONTACT})
    assert payload["status"] == "view_correspondence_admitted_source_pointer_unlocalized"
    assert payload["region_correspondence_admitted"] is False
    assert payload["correspondence_scope"] == "view_only"


def test_competing_source_components_withhold_the_relationship():
    payload = _payload(source_pointer={"status": STATUS_AMBIGUOUS})
    assert payload["status"] == "withheld_source_pointer_has_competing_components"
    assert payload["region_correspondence_admitted"] is False


def test_same_type_component_correspondence_is_admitted_without_a_comparison():
    payload = _payload(
        source_pointer={"status": STATUS_COMPONENT, "components": [{"bbox": [1, 2, 3, 4]}]},
        source_subjects=[_source_subject()],
    )
    assert payload["status"] == "cross_view_subject_correspondence_admitted"
    assert payload["qualified"] is True
    assert payload["correspondence_admitted"] is True
    assert payload["region_correspondence_admitted"] is True
    assert payload["correspondence_scope"] == "component_property"
    assert payload["comparison_admitted"] is False


def test_different_component_types_are_not_the_same_instance():
    payload = _payload(
        source_pointer={"status": STATUS_COMPONENT, "components": [{"bbox": [1, 2, 3, 4]}]},
        source_subjects=[_source_subject(type_label="RHS 70X70X4")],
    )
    assert payload["status"] == "withheld_source_and_target_components_differ"
    assert payload["type_match"] is False
    assert payload["correspondence_admitted"] is False
    assert payload["region_correspondence_admitted"] is True


def test_same_type_with_different_direction_withholds_the_property_pair():
    payload = _payload(
        source_pointer={"status": STATUS_COMPONENT, "components": [{"bbox": [1, 2, 3, 4]}]},
        source_subjects=[_source_subject(direction="H")],
    )
    assert payload["status"] == "view_and_component_correspondence_admitted_property_pair_withheld"
    assert payload["qualified"] is False
    assert payload["correspondence_scope"] == "component"


def test_payload_outcome_does_not_depend_on_the_printed_value():
    localized = {"status": STATUS_COMPONENT, "components": [{"bbox": [1, 2, 3, 4]}]}
    equal = _payload(
        source_pointer=localized,
        source_subjects=[_source_subject(value=200.0)],
        target_subjects=[_target_subject(value=200.0)],
    )
    different = _payload(
        source_pointer=localized,
        source_subjects=[_source_subject(value=199.0)],
        target_subjects=[_target_subject(value=200.0)],
    )
    assert equal["status"] == different["status"] == "cross_view_subject_correspondence_admitted"
    assert equal["qualified"] == different["qualified"] is True
    assert equal["comparison_admitted"] is False
    assert different["comparison_admitted"] is False


def test_backward_compatible_payload_without_source_pointer_keeps_g4e_behaviour():
    payload = cross_view_correspondence_payload(
        callout={"page_uid": "page-g4f", "label": "F.3"},
        target_subjects=[_target_subject()],
        source_subjects=[],
    )
    assert payload["status"] == "view_correspondence_admitted_subject_property_withheld"
    assert payload["source_pointer_localization"] is None


# ---------------------------------------------------------------------------
# Binding-boundary integration proofs (production function + real evidence)
# ---------------------------------------------------------------------------


def _stage_e_annotation(
    *,
    annotation_key,
    page_uid,
    view_key,
    footprint,
    type_label,
    direction,
    value,
):
    evidence = build_subject_evidence(
        annotation_key=annotation_key,
        page_uid=page_uid,
        printed_text=str(int(value)),
        printed_value=value,
        orientation=direction,
        coordinate_orientation=direction,
        dimension_line=120.0,
        boundaries=[100.0, 100.0 + value * MM_PER_PT * 10.0],
        span_pt=value * MM_PER_PT * 10.0,
        termination={
            "boundary_basis": "dimension_line_termination",
            "ends": [
                {"kind": "extension_line", "segment": {"x0": 100.0, "y0": 90.0, "x1": 100.0, "y1": 120.0}},
                {"kind": "extension_line", "segment": {"x0": 100.0 + value * MM_PER_PT * 10.0, "y0": 90.0, "x1": 100.0 + value * MM_PER_PT * 10.0, "y1": 120.0}},
            ],
        },
        declared_scale_denominator=10,
        scale_error=0.0001,
        scale_agreement=True,
        view_key=view_key,
        view_assignment="dimension_line_geometry",
        view_scale_status="explicit",
        applicable_scales=(10,),
        scale_authority="view_declaration",
        association={"status": "associated", "footprint": list(footprint)},
        mark_association={
            "status": "associated",
            "kind": "leader_bound_component_designation",
            "mark": type_label,
            "raw_label": type_label,
            "subject_identifier": f"COMPONENT:{view_key}:{type_label}",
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
    return DimensionAnnotation(
        annotation_key=annotation_key,
        page_uid=page_uid,
        stage="E",
        status="supported",
        printed_text=str(int(value)),
        printed_value=value,
        orientation=direction,
        text_bbox=(90.0, 90.0, 100.0, 100.0),
        dimension_line=120.0,
        boundaries=(100.0, 100.0 + value * MM_PER_PT * 10.0),
        span_pt=value * MM_PER_PT * 10.0,
        implied_mm_per_pt=value / (value * MM_PER_PT * 10.0),
        declared_scale_denominator=10,
        scale_error=0.0001,
        scale_agreement=True,
        termination=evidence.get("termination") or {},
        alternatives=(),
        association={"status": "associated", "footprint": list(footprint)},
        note_binding=None,
        linkage=None,
        property_name="component_extent_along_annotation_axis",
        element_type=None,
        identity_scope="view_component_designation",
        comparison_eligible=False,
        reason="",
        evidence={"geometric_subject": evidence},
        view_key=view_key,
        view_assignment="dimension_line_geometry",
        view_scale_status="explicit",
        applicable_scales=(10,),
        scale_authority="view_declaration",
        printed_unit="mm",
        unit_status="inferred_construction_mm_convention",
    )


@dataclass
class _ViewStub:
    view_key: str
    region: tuple[float, float, float, float] | None
    region_basis: str


@dataclass
class _CalloutStub:
    label: str
    source_view_key: str
    target_view_key: str
    pointer_tip: tuple[float, float]
    pointer_segments: tuple[dict, ...]
    label_bbox: tuple[float, float, float, float]
    source_view_basis: str = "printed_callout_parent_view_label"

    @property
    def admitted(self):
        return True

    def to_dict(self):
        return {
            "label": self.label,
            "source_view_key": self.source_view_key,
            "target_view_key": self.target_view_key,
            "pointer_tip": list(self.pointer_tip),
            "label_bbox": list(self.label_bbox),
            "evidence_origin": "native",
        }


def _bind_scene(*, source_footprint, target_footprint, source_type, target_type, pointer, geometry):
    source_view = _ViewStub("view-source", (0.0, 0.0, 500.0, 500.0), "geometry_cluster")
    target_view = _ViewStub("view-target", (600.0, 0.0, 1000.0, 500.0), "geometry_cluster")
    callout = _CalloutStub(
        label="A.2",
        source_view_key="view-source",
        target_view_key="view-target",
        pointer_tip=pointer,
        pointer_segments=(),
        label_bbox=(20.0, 20.0, 34.0, 32.0),
    )
    annotations = [
        _stage_e_annotation(
            annotation_key="source-ann",
            page_uid="page-g4f",
            view_key="view-source",
            footprint=source_footprint,
            type_label=source_type,
            direction="H",
            value=90.0,
        ),
        _stage_e_annotation(
            annotation_key="target-ann",
            page_uid="page-g4f",
            view_key="view-target",
            footprint=target_footprint,
            type_label=target_type,
            direction="H",
            value=90.0,
        ),
    ]
    return _bind_cross_view_relationships(
        annotations,
        [callout],
        page_identity={"drawing_identifier": "B1 033", "authority": "native_printed", "identifier_source": "titleblock", "agreement": "titleblock_only"},
        geometry=geometry,
        spatial_index=SpatialIndex(geometry),
        views=(source_view, target_view),
        page_width=1000.0,
        page_height=500.0,
    )


def test_binding_records_region_level_when_the_target_component_is_a_different_object():
    # The pointer reaches a source component, but the target detail's component
    # is a different object (different type identity). The binding must not
    # promote the shared view into same-instance identity.
    geometry = _rect(100.0, 100.0, 160.0, 160.0)
    bound, relationships = _bind_scene(
        source_footprint=[100.0, 100.0, 160.0, 160.0],
        target_footprint=[700.0, 100.0, 760.0, 160.0],
        source_type="COLUMN HEA 200",
        target_type="FLATSTÁL T=6MM",
        pointer=(130.0, 130.0),
        geometry=geometry,
    )
    payload = relationships[0]["stage_f"]
    assert payload["status"] == "withheld_source_and_target_components_differ"
    assert payload["source_pointer_localization"]["status"] == STATUS_COMPONENT
    assert payload["region_correspondence_admitted"] is True
    assert payload["qualified"] is False
    # The target row persists the same truthful stage-F evidence.
    target = next(item for item in bound if item.annotation_key == "target-ann")
    persisted = target.evidence["geometric_subject"]["cross_view_correspondence"]
    assert persisted["status"] == "withheld_source_and_target_components_differ"
    assert persisted["comparison_admitted"] is False


def test_binding_admits_same_type_component_correspondence_without_a_comparison():
    geometry = _rect(100.0, 100.0, 160.0, 160.0)
    bound, relationships = _bind_scene(
        source_footprint=[100.0, 100.0, 160.0, 160.0],
        target_footprint=[700.0, 100.0, 760.0, 160.0],
        source_type="FLATSTÁL T=6MM",
        target_type="FLATSTÁL T=6MM",
        pointer=(130.0, 130.0),
        geometry=geometry,
    )
    payload = relationships[0]["stage_f"]
    assert payload["status"] == "cross_view_subject_correspondence_admitted"
    assert payload["qualified"] is True
    assert payload["comparison_admitted"] is False
    target = next(item for item in bound if item.annotation_key == "target-ann")
    subject = target.evidence["geometric_subject"]
    assert subject["highest_stage"] == STAGE_F
    assert subject["cross_view_correspondence"]["qualified"] is True
    # Stage G remains false.
    assert subject["stages"]["G_comparison_admitted"]["qualified"] is False


def test_binding_rejects_a_nearby_unrelated_source_subject_not_bound_to_the_component():
    # A source stage-E subject exists close to the pointer, but its footprint is
    # a different closed component. It must not be promoted merely because it is
    # near the pointer.
    geometry = _rect(100.0, 100.0, 160.0, 160.0) + _rect(200.0, 100.0, 260.0, 160.0)
    bound, relationships = _bind_scene(
        source_footprint=[200.0, 100.0, 260.0, 160.0],
        target_footprint=[700.0, 100.0, 760.0, 160.0],
        source_type="FLATSTÁL T=6MM",
        target_type="FLATSTÁL T=6MM",
        pointer=(130.0, 130.0),
        geometry=geometry,
    )
    payload = relationships[0]["stage_f"]
    assert payload["source_pointer_localization"]["status"] == STATUS_COMPONENT
    assert payload["source_pointer_localization"]["components"][0]["bbox"] == _box(
        (100.0, 100.0, 160.0, 160.0)
    )
    # The unrelated nearby subject is not bound to the localized component.
    assert payload["subject_correspondence"]["source_component_instances"] == []
    assert payload["status"] == "region_or_assembly_correspondence_admitted"
    assert payload["qualified"] is False


def test_binding_with_no_native_contact_records_an_explicit_refusal():
    geometry = _rect(100.0, 100.0, 160.0, 160.0)
    _bound, relationships = _bind_scene(
        source_footprint=[100.0, 100.0, 160.0, 160.0],
        target_footprint=[700.0, 100.0, 760.0, 160.0],
        source_type="FLATSTÁL T=6MM",
        target_type="FLATSTÁL T=6MM",
        pointer=(300.0, 300.0),
        geometry=geometry,
    )
    payload = relationships[0]["stage_f"]
    assert payload["source_pointer_localization"]["status"] == STATUS_NO_CONTACT
    assert payload["status"] == "view_correspondence_admitted_source_pointer_unlocalized"
    assert payload["qualified"] is False


def test_view_reference_projection_indexes_persisted_stage_f_evidence():
    from bim_engine.view_references import _stage_f_index

    payload = {
        "status": "region_or_assembly_correspondence_admitted",
        "region_correspondence_admitted": True,
        "correspondence_admitted": False,
        "view_relationship": {
            "source_view_key": "view-source",
            "target_view_key": "view-target",
            "label": "F.3",
        },
        "source_pointer_localization": {"status": STATUS_REGION},
    }
    annotation = {
        "page_uid": "page-g4f",
        "evidence": {"geometric_subject": {"cross_view_correspondence": payload}},
    }
    index = _stage_f_index([annotation])
    assert ("page-g4f", "view-source", "view-target", "F.3") in index
    assert index[("page-g4f", "view-source", "view-target", "F.3")]["status"] == (
        "region_or_assembly_correspondence_admitted"
    )


def test_real_callout_detection_still_admits_a_view_relationship():
    # Preserve the G4E admission rule: the callout itself is not weakened by the
    # new localization layer.
    spans = [
        _span("SNIÐ A", 80.0, 80.0, 125.0, 94.0, size=11.0),
        _span("1:20", 80.0, 100.0, 112.0, 114.0, size=8.0),
        _span("DEILI A.2", 520.0, 80.0, 585.0, 94.0, size=11.0),
        _span("1:10", 520.0, 100.0, 552.0, 114.0, size=8.0),
    ]
    geometry = [_seg(80.0, 140.0, 470.0, 140.0), _seg(520.0, 140.0, 850.0, 140.0)]
    views = detect_drawing_views(
        page_uid="page-g4f",
        spans=spans,
        geometry=geometry,
        page_width=900.0,
        page_height=600.0,
    )
    label = _span("A.2", 296.0, 294.0, 310.0, 306.0, size=11.0)
    balloon = [
        _seg(280.0, 312.0, 294.0, 298.0),
        _seg(294.0, 298.0, 314.0, 316.0),
        _seg(314.0, 316.0, 298.0, 336.0),
        _seg(298.0, 336.0, 280.0, 312.0),
    ]
    detection = detect_printed_callouts(
        page_uid="page-g4f",
        spans=spans + [label],
        geometry=geometry + balloon,
        views=views.views,
    )
    assert detection.counts["admitted"] == 1
    assert detection.admitted[0].normalized_label == "A.2"
