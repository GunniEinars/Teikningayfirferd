"""Deterministic branch cases for the EV-15B-1b conversion (goldens captured first).

Every case calls the real candidate builder with synthetic, value-free inputs and
returns the five persisted Icelandic text fields. The golden file is captured
BEFORE ``skill_dimension.py``, ``project_property_consistency.py`` and
``opening_property_consistency.py`` are converted to catalogue messages, so the
golden test proves the Icelandic output stayed byte-identical on every branch.

Branches covered:

* skill_dimension ``build_dimension_candidate`` — specification and measured-span
  detail, the four evidence authorities (deterministic native, model-localized,
  OCR-corroborated, general annotation), the action suffix of each, all five
  printed property labels plus the unmapped fallback, a missing element mark and
  a fractional delta.
* project_property_consistency — level elevation, concrete cover, an unmapped
  property, a missing target side, a missing delta, an empty element mark, the
  same-page value conflict and the minority printed project number.
* opening_property_consistency — width and height, fabrication and hole basis.
"""

from __future__ import annotations

from bim_engine import skill_dimension as SD
from bim_engine.findings import RuleContext
from bim_engine.opening_property_consistency import (
    FABRICATION_BASIS,
    HOLE_BASIS,
    OUTCOME_DIFFERENT,
    PROPERTY_HEIGHT,
    PROPERTY_WIDTH,
    OpeningPropertyComparison,
    OpeningPropertyConsistency,
    OpeningPropertyObservation,
)
from bim_engine.project_property_consistency import (
    PROPERTY_CONCRETE_COVER,
    PROPERTY_LEVEL,
    ProjectIdentityConflict,
    ProjectPage,
    PropertyConflict,
    SamePagePropertyConflict,
    build_property_conflict_candidate,
    build_project_identity_candidate,
    build_same_page_property_candidate,
)
from bim_engine.visual_comparison import ComparisonResult

FIELDS = ("title_is", "summary_is", "detail_is", "reviewer_action_is", "uncertainty_is")


# ---------------------------------------------------------------------------
# skill_dimension.build_dimension_candidate
# ---------------------------------------------------------------------------


def _obs(
    *,
    basis: str = SD.DIM_BASIS_NATIVE_AXIS_SPAN,
    element: str | None = "K1",
    property_name: str = "cross_section_width",
    raw: str = "300 mm",
    value: float = 300.0,
    page_uid: str = "page-a",
    drawing: str = "A-1",
    direction: str = "horizontal",
) -> SD.DimensionObservation:
    return SD.DimensionObservation(
        page_uid=page_uid,
        source_identifier=drawing,
        raw_value=raw,
        value=value,
        unit="mm",
        family="length",
        direction=direction,
        element_identifier=element,
        property_name=property_name,
        pdf_x=100.0,
        pdf_y=200.0,
        evidence_text="synthetic source span at 100.0, 200.0",
        basis=basis,
    )


def _conflict(
    *,
    property_name: str = "cross_section_width",
    element: str | None = "K1",
    source_basis: str = SD.DIM_BASIS_NATIVE_AXIS_SPAN,
    target_basis: str = SD.DIM_BASIS_NATIVE_AXIS_SPAN,
    source_element: str | None = "K1",
    source_raw: str = "300 mm",
    target_raw: str = "320 mm",
    delta: float = 20.0,
) -> SD.DimensionConflict:
    return SD.DimensionConflict(
        element_identifier=element,
        property_name=property_name,
        direction="horizontal",
        source=_obs(
            basis=source_basis,
            element=source_element,
            property_name=property_name,
            raw=source_raw,
            page_uid="page-a",
            drawing="A-1",
        ),
        target=_obs(
            basis=target_basis,
            element=element,
            property_name=property_name,
            raw=target_raw,
            value=320.0,
            page_uid="page-b",
            drawing="A-2",
        ),
        delta=delta,
        comparison=ComparisonResult(
            comparison_type="numeric",
            outcome="different",
            comparable=True,
            reason="synthetic_case",
        ),
    )


def _sk(conflict: SD.DimensionConflict):
    return SD.build_dimension_candidate(
        conflict,
        run_id="run-ev15b1b-sk",
        source_identifier="A-1",
        rel_path="a.pdf",
        page_index=0,
        target_identifier="A-2",
    )


def case_sk_native():
    return _sk(_conflict())


def case_sk_depth():
    return _sk(_conflict(property_name="cross_section_depth"))


def case_sk_area():
    return _sk(_conflict(property_name="cross_section_area"))


def case_sk_marked():
    return _sk(_conflict(property_name="marked_element_extent"))


def case_sk_transverse():
    return _sk(_conflict(property_name="member_transverse_extent"))


def case_sk_unknown_property():
    return _sk(_conflict(property_name="custom_property"))


def case_sk_unknown_element():
    return _sk(_conflict(element=None, source_element=None))


def case_sk_model():
    return _sk(_conflict(target_basis=SD.DIM_BASIS_MODEL_LOCALIZED))


def case_sk_ocr():
    return _sk(_conflict(target_basis=SD.DIM_BASIS_OCR_CORROBORATED_CHAIN))


def case_sk_annotation():
    return _sk(_conflict(target_basis=SD.DIM_BASIS_NATIVE_GENERAL_ANNOTATION))


def case_sk_specification():
    return _sk(_conflict(target_basis=SD.DIM_BASIS_NATIVE_SPECIFICATION))


def case_sk_specification_model():
    return _sk(
        _conflict(
            source_basis=SD.DIM_BASIS_NATIVE_SPECIFICATION,
            target_basis=SD.DIM_BASIS_MODEL_LOCALIZED,
        )
    )


def case_sk_specification_ocr():
    return _sk(
        _conflict(
            source_basis=SD.DIM_BASIS_NATIVE_SPECIFICATION,
            target_basis=SD.DIM_BASIS_OCR_CORROBORATED_CHAIN,
        )
    )


def case_sk_fractional_delta():
    return _sk(_conflict(delta=20.5))


# ---------------------------------------------------------------------------
# project_property_consistency
# ---------------------------------------------------------------------------


def _property_conflict(
    *,
    property_name: str = PROPERTY_LEVEL,
    element: str = "TS50",
    with_target: bool = True,
    delta: float | None = 100.0,
) -> PropertyConflict:
    source = _obs(
        element=element,
        property_name=property_name,
        raw="+41,000",
        page_uid="page-a",
        drawing="C50.001",
    )
    target = (
        _obs(
            element=element,
            property_name=property_name,
            raw="+41,100",
            value=41100.0,
            page_uid="page-b",
            drawing="C50.002",
        )
        if with_target
        else None
    )
    return PropertyConflict(
        property_name=property_name,
        element_identifier=element,
        source=source,
        target=target,
        delta=delta,
    )


def _pp(conflict: PropertyConflict):
    return build_property_conflict_candidate(
        conflict,
        run_id="run-ev15b1b-pp",
        project_key="17184",
    )


def case_pp_level():
    return _pp(_property_conflict())


def case_pp_cover():
    return _pp(_property_conflict(property_name=PROPERTY_CONCRETE_COVER, element="Veggur"))


def case_pp_unknown_property():
    return _pp(_property_conflict(property_name="custom_property", element="E1"))


def case_pp_no_target():
    return _pp(_property_conflict(with_target=False, delta=None))


def case_pp_no_delta():
    return _pp(_property_conflict(delta=None))


def case_pp_empty_element():
    return _pp(_property_conflict(element=""))


def case_pp_same_page():
    readings = (
        _obs(element="TS50", property_name=PROPERTY_CONCRETE_COVER, raw="40", page_uid="page-a", drawing="C50.001"),
        _obs(element="TS50", property_name=PROPERTY_CONCRETE_COVER, raw="45", value=45.0, page_uid="page-a", drawing="C50.001"),
    )
    conflict = SamePagePropertyConflict(
        property_name=PROPERTY_CONCRETE_COVER,
        element_identifier="TS50",
        page_uid="page-a",
        values=(40.0, 45.0),
        readings=readings,
    )
    return build_same_page_property_candidate(
        conflict,
        run_id="run-ev15b1b-pp",
        project_key="17184",
        source_identifier="C50.001",
    )


def _project_page(
    page_uid: str = "page-a",
    *,
    drawing: str = "C50.001",
    project: str = "17184",
    rel_path: str = "a.pdf",
) -> ProjectPage:
    return ProjectPage(
        page_uid=page_uid,
        page_index=0,
        rel_path=rel_path,
        source_identifier=drawing,
        normalized_identifier=drawing,
        discipline="Burðarþol",
        discipline_key="burdar",
        series_key="17184-C50",
        project_number=project,
        project_key=project,
        project_method="titleblock_label",
        project_field={
            "x0": 1.0,
            "y0": 2.0,
            "x1": 3.0,
            "y1": 4.0,
            "label_text": "Verkefni",
        },
        identity_source="titleblock",
        native_project_authority=True,
        project_ambiguous=False,
        project_unresolved=False,
    )


def case_pp_identity():
    conflict = ProjectIdentityConflict(
        page=_project_page(),
        dominant_project="17184",
        dominant_page=_project_page("page-b", drawing="C50.002", rel_path="b.pdf"),
        series_key="17184-C50",
        series_pages=12,
        dominant_pages=11,
        conflicting_pages=1,
    )
    return build_project_identity_candidate(conflict, run_id="run-ev15b1b-pp")


# ---------------------------------------------------------------------------
# opening_property_consistency
# ---------------------------------------------------------------------------


def _opening(
    *,
    mark: str = "D1",
    property_kind: str = PROPERTY_WIDTH,
    basis: str = FABRICATION_BASIS,
    raw: str = "900",
    page_uid: str = "page-a",
    drawing: str = "A-11",
    rel_path: str = "north.pdf",
) -> OpeningPropertyObservation:
    return OpeningPropertyObservation(
        mark=mark,
        element_class="hurð",
        project_number="17184",
        series="17184-A",
        property_kind=property_kind,
        basis=basis,
        value_mm=float(raw),
        raw_value=raw,
        unit="mm",
        page_uid=page_uid,
        view_key="view-1",
        scale_denominator=50,
        drawing_identifier=drawing,
        heading="NORÐURHORNA",
        source_rel_path=rel_path,
        page_index=0,
        mark_bbox=(10.0, 10.0, 20.0, 20.0),
        rectangle=(10.0, 10.0, 30.0, 40.0),
        text_bbox=(40.0, 10.0, 60.0, 20.0),
        scale_error=0.012,
    )


def _opening_case(property_kind: str, basis: str, target_raw: str):
    source = _opening(property_kind=property_kind, basis=basis)
    target = _opening(
        property_kind=property_kind,
        basis=basis,
        raw=target_raw,
        page_uid="page-b",
        drawing="A-12",
        rel_path="south.pdf",
    )
    item = OpeningPropertyComparison(
        source=source,
        target=target,
        outcome=OUTCOME_DIFFERENT,
        delta=float(target_raw) - float(source.raw_value),
    )
    ctx = RuleContext(
        db=None,
        store=None,
        run_id="run-ev15b1b-op",
        detection_id="det-ev15b1b-op",
        rule_set_version="synthetic",
        identities=[],
        refs=[],
        markers=[],
        run_pages=[],
        rel_path_by_page={"page-a": "north.pdf", "page-b": "south.pdf"},
        page_index_by_page={"page-a": 0, "page-b": 1},
        identity_by_page={
            "page-a": {"full_identifier": "A-11", "drawing_category": "Grunnmynd"},
            "page-b": {"full_identifier": "A-12", "drawing_category": "Grunnmynd"},
        },
        ref_by_id={},
        marker_by_id={},
        collection_prefixes=set(),
        canonical_arity=6,
    )
    return OpeningPropertyConsistency()._candidate(ctx, item)


def case_op_width_fabrication():
    return _opening_case(PROPERTY_WIDTH, FABRICATION_BASIS, "1000")


def case_op_height_fabrication():
    return _opening_case(PROPERTY_HEIGHT, FABRICATION_BASIS, "2100")


def case_op_width_hole():
    return _opening_case(PROPERTY_WIDTH, HOLE_BASIS, "910")


def case_op_height_hole():
    return _opening_case(PROPERTY_HEIGHT, HOLE_BASIS, "2110")


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

CASES = {
    "sk_native": case_sk_native,
    "sk_depth": case_sk_depth,
    "sk_area": case_sk_area,
    "sk_marked": case_sk_marked,
    "sk_transverse": case_sk_transverse,
    "sk_unknown_property": case_sk_unknown_property,
    "sk_unknown_element": case_sk_unknown_element,
    "sk_model": case_sk_model,
    "sk_ocr": case_sk_ocr,
    "sk_annotation": case_sk_annotation,
    "sk_specification": case_sk_specification,
    "sk_specification_model": case_sk_specification_model,
    "sk_specification_ocr": case_sk_specification_ocr,
    "sk_fractional_delta": case_sk_fractional_delta,
    "pp_level": case_pp_level,
    "pp_cover": case_pp_cover,
    "pp_unknown_property": case_pp_unknown_property,
    "pp_no_target": case_pp_no_target,
    "pp_no_delta": case_pp_no_delta,
    "pp_empty_element": case_pp_empty_element,
    "pp_same_page": case_pp_same_page,
    "pp_identity": case_pp_identity,
    "op_width_fabrication": case_op_width_fabrication,
    "op_height_fabrication": case_op_height_fabrication,
    "op_width_hole": case_op_width_hole,
    "op_height_hole": case_op_height_hole,
}


def run_case(name: str) -> dict[str, str]:
    candidate = CASES[name]()
    return {field: getattr(candidate, field) for field in FIELDS}
