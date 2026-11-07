"""Phase 20 proofs for discipline-neutral view-level reference evidence.

These are synthetic plumbing and admission-gate proofs. They are not SLN21
accuracy evidence and they do not claim qualified-engineer review.
"""

from __future__ import annotations

from bim_engine.constants import AMBIGUOUS
from bim_engine.cross_drawing import RELATIONSHIP_EDGE_TYPES
from bim_engine.index_store import IndexStore
from bim_engine.storage import Database
from bim_engine.structural_notes import collect_view_size_notes, parse_size_note
from bim_engine.view_references import (
    COMPARISON_ADMISSIBLE_TYPE_LEVEL,
    COMPARISON_REFUSED,
    EDGE_VIEW_REFERENCES_VIEW,
    SOURCE_VIEW_PAGE_SCOPE,
    TARGET_VIEW_MISSING,
    VIEW_LINK_ADMITTED,
    VIEW_LINK_AMBIGUOUS,
    VIEW_LINK_REFUSED,
    VIEW_LINK_UNRESOLVED,
    assign_source_view,
    build_view_reference_projection,
    resolve_target_view,
    view_identities,
)


def _view(page_uid, key, index, heading, *, region_basis="declaration_anchor", region=None, heading_bbox=None, scope="detail"):
    return {
        "page_uid": page_uid,
        "view_key": key,
        "view_index": index,
        "heading": heading,
        "scope_kind": scope,
        "scale_status": "explicit",
        "applicable_scales_json": "[50]",
        "region_basis": region_basis,
        "region_json": str(region or heading_bbox or [0, 0, 10, 10]).replace("'", '"'),
        "heading_bbox_json": str(heading_bbox or [0, 0, 10, 10]).replace("'", '"'),
        "references_json": "[]",
    }


def _identity(page_uid, identifier, revision="T01"):
    return {
        "page_uid": page_uid,
        "full_identifier": identifier,
        "normalized_identifier": identifier,
        "filename_identifier": identifier,
        "titleblock_identifier": identifier,
        "agreement": "exact",
        "revision_issue": revision,
        "evidence_json": {"identifier_authority": "native_printed"},
        "discipline": "90200",
        "drawing_type": "Burðarvirki",
        "drawing_category": "Snið og deili",
    }


def _reference(
    ref_id,
    source_page,
    target_page,
    marker,
    *,
    status="resolved_unique",
    raw="21031-TC-902-20000-3-ZZ-020",
    marker_bbox=(90.0, 100.0, 110.0, 110.0),
    marker_method="circle",
    marker_confidence=0.91,
):
    return {
        "reference_id": ref_id,
        "page_uid": source_page,
        "reference_type": "callout_target",
        "raw_identifier": raw,
        "normalized_identifier": raw,
        "resolution_status": status,
        "resolved_target_page_uid": target_page,
        "marker_label": marker,
        "marker_kind": "section",
        "text_bbox_json": "[100, 100, 200, 110]",
        "confidence": 0.85,
        "marker_bbox": marker_bbox,
        "marker_method": marker_method,
        "marker_confidence": marker_confidence,
    }


def _projection(*, references, views, identities, annotations=(), notes=(), candidates=None, markers=(), index_rule_version=None):
    return build_view_reference_projection(
        run_id="run-test",
        references=references,
        views=views,
        identities=identities,
        annotations=annotations,
        note_observations=notes,
        target_candidates=candidates,
        markers=markers,
        index_rule_version=index_rule_version,
    )


def _base_views():
    return [
        _view(
            "source",
            "source-view",
            0,
            "Grunnmynd B41",
            region_basis="page_scope_single_declaration",
            region=[0, 0, 1000, 700],
            heading_bbox=[50, 50, 150, 60],
            scope="plan",
        ),
        _view("target", "t1", 0, "1 SNIÐ", heading_bbox=[100, 100, 150, 110]),
        _view("target", "t2", 1, "2 SNIÐ", heading_bbox=[300, 100, 350, 110]),
    ]


def test_unique_numeric_target_view_is_admitted():
    proj = _projection(
        references=[_reference(1, "source", "target", "1")],
        views=_base_views(),
        identities=[_identity("source", "21031-TC-902-20000-1-00-B41"), _identity("target", "21031-TC-902-20000-3-ZZ-020")],
    )
    link = proj.links[0]
    assert link.relationship_status == VIEW_LINK_ADMITTED
    assert link.source_view_basis == SOURCE_VIEW_PAGE_SCOPE
    assert link.target_view_resolution.status == "resolved_unique"
    assert link.target_view_resolution.target_view.view_key == "t1"
    assert link.comparison_status == "not_attempted"
    assert link.to_dict()["comparison_admitted"] is False
    assert proj.counts["view_links_admitted"] == 1


def test_source_callout_and_target_heading_evidence_are_explicit():
    marker = {
        "page_uid": "target",
        "marker_id": 7,
        "x0": 100.0,
        "y0": 100.0,
        "x1": 150.0,
        "y1": 110.0,
        "marker_label": "1",
        "marker_kind": "section",
        "method": "circle",
        "confidence": 0.88,
    }
    proj = _projection(
        references=[_reference(1, "source", "target", "1")],
        views=_base_views(),
        identities=[_identity("source", "A"), _identity("target", "B")],
        markers=[marker],
        annotations=_note_bound_annotation(
            "target",
            "t1",
            "ann-marker",
            "Steypt veggsúla 300x300mm",
            300,
            300,
        ),
    )
    link = proj.links[0]
    assert link.relationship_status == VIEW_LINK_ADMITTED
    assert link.marker_bbox == (90.0, 100.0, 110.0, 110.0)
    assert link.marker_method == "circle"
    assert link.marker_confidence == 0.91
    assert link.target_heading_kind == "section_marker_bubble"
    assert link.target_heading_marker_bbox == (100.0, 100.0, 150.0, 110.0)
    payload = link.to_dict()
    assert payload["marker_bbox"] == [90.0, 100.0, 110.0, 110.0]
    assert payload["target_heading_kind"] == "section_marker_bubble"
    assert payload["target_heading_marker_bbox"] == [100.0, 100.0, 150.0, 110.0]


def test_same_drawing_revision_mismatch_refuses_the_view_link():
    # GENERALIZATION-4G: the revision guard is a same-printed-base guard. Two
    # revisions of the same drawing are still refused here; CORE 3B owns that
    # relationship. A cross-drawing pair is covered separately.
    proj = _projection(
        references=[_reference(1, "source", "target", "1")],
        views=_base_views(),
        identities=[
            _identity("source", "21031-TC-902-20000-1-00-B41", revision="T02"),
            _identity("target", "21031-TC-902-20000-1-00-B41", revision="T01"),
        ],
    )
    link = proj.links[0]
    assert link.relationship_status == VIEW_LINK_REFUSED
    assert link.relationship_basis == "source_target_revision_mismatch"
    assert link.revision_relationship == "same_drawing"
    assert link.revision_difference_accepted is False
    assert "T02" in (link.relationship_refusal_reason or "")
    assert "T01" in (link.relationship_refusal_reason or "")
    assert link.comparison_status != COMPARISON_ADMISSIBLE_TYPE_LEVEL


def test_instance_scoped_target_subject_is_not_labelled_type_level_context():
    annotations = _note_bound_annotation(
        "target", "t1", "ann-instance", "Steypt veggsúla 300x300mm", 300, 300
    )
    for row in annotations:
        row["identity_scope"] = "instance"
    proj = _projection(
        references=[_reference(1, "source", "target", "1")],
        views=_base_views(),
        identities=[_identity("source", "A"), _identity("target", "B")],
        annotations=annotations,
    )
    link = proj.links[0]
    assert link.target_subjects
    assert link.subject_link_status == "no_source_grounded_subject"
    assert link.comparison_status != "admissible_type_level"


def test_far_note_does_not_make_a_bare_marker_bubble_a_local_detail():
    marker = {
        "page_uid": "target",
        "marker_id": 7,
        "x0": 100.0,
        "y0": 100.0,
        "x1": 150.0,
        "y1": 110.0,
        "marker_label": "1",
        "marker_kind": "unknown",
        "method": "callout_marker_above",
        "confidence": 0.88,
    }
    proj = _projection(
        references=[_reference(1, "source", "target", "1")],
        views=_base_views(),
        identities=[_identity("source", "A"), _identity("target", "B")],
        markers=[marker],
        annotations=_note_bound_annotation(
            "target",
            "t1",
            "ann-far",
            "Steypt veggsúla 300x300mm",
            300,
            300,
            note_bbox=(700, 100, 800, 110),
        ),
    )
    link = proj.links[0]
    assert link.relationship_status == VIEW_LINK_AMBIGUOUS
    assert link.target_heading_kind == "bare_marker_bubble"
    assert link.target_subjects == ()
    assert link.subject_link_status == "no_source_grounded_subject"


def test_stale_view_or_annotation_versions_are_explicit():
    views = [dict(view, detection_version="1.0.0") for view in _base_views()]
    proj = _projection(
        references=[_reference(1, "source", "target", "1")],
        views=views,
        identities=[_identity("source", "A"), _identity("target", "B")],
        index_rule_version="2.4.0",
    )
    assert proj.stale_evidence
    assert proj.evidence_versions["index_rule"] == "2.4.0"
    assert proj.evidence_versions["view_detection"] == ["1.0.0"]
    assert any("index rule" in reason for reason in proj.stale_reasons)
    assert any("view detection" in reason for reason in proj.stale_reasons)


def test_small_marker_heading_offset_still_uses_the_marker_bubble_gate():
    marker = {
        "page_uid": "target",
        "marker_id": 7,
        "x0": 103.0,
        "y0": 100.0,
        "x1": 153.0,
        "y1": 110.0,
        "marker_label": "1",
        "marker_kind": "section",
        "method": "local_glyph_marker",
        "confidence": 0.9,
    }
    proj = _projection(
        references=[_reference(1, "source", "target", "1")],
        views=_base_views(),
        identities=[_identity("source", "A"), _identity("target", "B")],
        markers=[marker],
        annotations=_note_bound_annotation(
            "target", "t1", "ann-offset", "Steypt veggsúla 300x300mm", 300, 300
        ),
    )
    link = proj.links[0]
    assert link.relationship_status == VIEW_LINK_ADMITTED
    assert link.target_heading_kind == "section_marker_bubble"


def test_target_heading_without_bbox_is_ambiguous():
    views = []
    for view in _base_views():
        copy = dict(view)
        if copy.get("view_key") == "t1":
            copy["heading_bbox_json"] = "null"
        views.append(copy)
    proj = _projection(
        references=[_reference(1, "source", "target", "1")],
        views=views,
        identities=[_identity("source", "A"), _identity("target", "B")],
    )
    link = proj.links[0]
    assert link.relationship_status == VIEW_LINK_AMBIGUOUS
    assert link.relationship_basis == "target_heading_bbox_missing"


def test_bare_target_marker_bubble_is_not_admitted_as_a_view_heading():
    marker = {
        "page_uid": "target",
        "marker_id": 7,
        "x0": 100.0,
        "y0": 100.0,
        "x1": 150.0,
        "y1": 110.0,
        "marker_label": "1",
        "marker_kind": "unknown",
        "method": "callout_marker_above",
        "confidence": 0.88,
    }
    proj = _projection(
        references=[_reference(1, "source", "target", "1")],
        views=_base_views(),
        identities=[_identity("source", "A"), _identity("target", "B")],
        markers=[marker],
    )
    link = proj.links[0]
    assert link.relationship_status == VIEW_LINK_AMBIGUOUS
    assert link.relationship_basis == "bare_target_marker_bubble"
    assert link.target_heading_kind == "bare_marker_bubble"
    assert "may be a callout" in (link.relationship_refusal_reason or "")
    assert link.comparison_status == "not_attempted"


def test_hyphenated_label_is_not_split_into_its_parts():
    views = _base_views()[:1] + [_view("target", "t1", 0, "S1-2", heading_bbox=[100, 100, 150, 110])]
    resolution = resolve_target_view(
        view_identities(
            run_id="run-test",
            views=views,
            identities=[_identity("source", "A"), _identity("target", "B")],
        )["target"],
        "1",
    )
    assert resolution.status == "unresolved"
    assert resolution.basis == TARGET_VIEW_MISSING


def test_dotted_label_is_not_split_into_its_parts():
    views = _base_views()[:1] + [_view("target", "t1", 0, "1.2 SNIÐ", heading_bbox=[100, 100, 150, 110])]
    model = view_identities(
        run_id="run-test",
        views=views,
        identities=[_identity("source", "A"), _identity("target", "B")],
    )["target"]
    assert resolve_target_view(model, "1").status == "unresolved"
    assert resolve_target_view(model, "1.2").target_view.view_key == "t1"


def test_generic_word_label_is_not_a_unique_identity():
    views = _base_views()[:1] + [_view("target", "t1", 0, "ELEVATION", heading_bbox=[100, 100, 150, 110])]
    model = view_identities(
        run_id="run-test",
        views=views,
        identities=[_identity("source", "A"), _identity("target", "B")],
    )["target"]
    assert resolve_target_view(model, "ELEVATION").status == "not_applicable"


def test_label_suffix_must_be_the_complete_heading_label():
    views = _base_views()[:1] + [_view("target", "t1", 0, "S1 2 SNIÐ", heading_bbox=[100, 100, 150, 110])]
    model = view_identities(
        run_id="run-test",
        views=views,
        identities=[_identity("source", "A"), _identity("target", "B")],
    )["target"]
    assert resolve_target_view(model, "S1").status == "unresolved"
    assert resolve_target_view(model, "2").status == "unresolved"


def test_hyphenated_generic_suffix_is_stripped_but_real_labels_are_not():
    views = _base_views()[:1] + [_view("target", "t1", 0, "7-SNIÐ", heading_bbox=[100, 100, 150, 110])]
    model = view_identities(
        run_id="run-test",
        views=views,
        identities=[_identity("source", "A"), _identity("target", "B")],
    )["target"]
    assert resolve_target_view(model, "7").target_view.view_key == "t1"
    assert resolve_target_view(model, "7-SNIÐ").status == "unresolved"


def test_reference_list_mention_is_not_a_printed_view_label():
    view = _view("target", "t1", 0, "PLAN", heading_bbox=[100, 100, 150, 110])
    view["references_json"] = '["7"]'
    views = _base_views()[:1] + [view]
    model = view_identities(
        run_id="run-test",
        views=views,
        identities=[_identity("source", "A"), _identity("target", "B")],
    )["target"]
    assert resolve_target_view(model, "7").status == "unresolved"


def test_duplicate_target_labels_are_ambiguous_not_guessed():
    views = _base_views() + [_view("target", "t3", 2, "1 SNIÐ", heading_bbox=[500, 100, 550, 110])]
    proj = _projection(
        references=[_reference(1, "source", "target", "1")],
        views=views,
        identities=[_identity("source", "A"), _identity("target", "B")],
    )
    link = proj.links[0]
    assert link.relationship_status == VIEW_LINK_AMBIGUOUS
    assert link.target_view_resolution.status == AMBIGUOUS
    assert len(link.target_view_resolution.candidates) == 2
    assert proj.counts["view_links_admitted"] == 0


def test_only_view_on_page_is_not_a_fallback():
    views = _base_views()[:1] + [_view("target", "t1", 0, "PLAN", heading_bbox=[100, 100, 150, 110])]
    proj = _projection(
        references=[_reference(1, "source", "target", "7")],
        views=views,
        identities=[_identity("source", "A"), _identity("target", "B")],
    )
    link = proj.links[0]
    assert link.relationship_status == VIEW_LINK_UNRESOLVED
    assert link.target_view_resolution.status == "unresolved"


def test_source_view_assignment_refuses_ambiguous_anchor():
    views = [
        _view("source", "a", 0, "1 SNIÐ", heading_bbox=[90, 90, 120, 100]),
        _view("source", "b", 1, "2 SNIÐ", heading_bbox=[110, 90, 140, 100]),
    ]
    proj = _projection(
        references=[_reference(1, "source", "target", "1")],
        views=views,
        identities=[_identity("source", "A"), _identity("target", "B")],
    )
    link = proj.links[0]
    assert link.source_view is None
    assert link.relationship_status == VIEW_LINK_REFUSED
    assert "could not be assigned" in (link.relationship_refusal_reason or "")


def test_source_view_page_scope_and_co_equal_frames_are_grounded_or_refused():
    page_scope = _view(
        "p",
        "scope",
        0,
        "Grunnmynd",
        region_basis="identity_scale_page_scope",
        region=[0, 0, 1000, 700],
        heading_bbox=[10, 10, 100, 20],
    )
    model = view_identities(
        run_id="r", views=[page_scope], identities=[_identity("p", "X")]
    )["p"]
    view, basis, alternatives = assign_source_view(model, [100, 100, 200, 110])
    assert view.view_key == "scope"
    assert basis == SOURCE_VIEW_PAGE_SCOPE
    assert alternatives == ()

    frames = [
        _view("p", "f1", 0, "1 SNIÐ", region_basis="closed_frame", region=[0, 0, 500, 500]),
        _view("p", "f2", 1, "2 SNIÐ", region_basis="closed_frame", region=[1, 1, 501, 501]),
    ]
    model = view_identities(
        run_id="r", views=frames, identities=[_identity("p", "X")]
    )["p"]
    view, basis, alternatives = assign_source_view(model, [100, 100, 200, 110])
    assert view is None
    assert basis == "unresolved"
    assert len(alternatives) == 2


def test_structural_note_outside_the_bounded_band_is_not_attached():
    views = [
        _view("p", "v1", 0, "S4", heading_bbox=[500, 100, 520, 118]),
    ]
    model = view_identities(
        run_id="r", views=views, identities=[_identity("p", "X")]
    )["p"]
    spans = [
        {"text": "Steypt veggsúla 300x300mm", "x0": 1200, "y0": 100, "x1": 1370, "y1": 118},
        {"text": "Steypt veggsúla 300x150mm", "x0": 80, "y0": 100, "x1": 250, "y1": 118},
    ]
    notes = collect_view_size_notes(
        page_uid="p",
        identity=_identity("p", "X"),
        spans=spans,
        views=model,
    )
    assert len(notes) == 2
    assert all(note["view_key"] is None for note in notes)


def test_target_note_context_does_not_create_a_comparison():
    notes = [
        {
            "page_uid": "target",
            "view_key": "t1",
            "text": "Steypt veggsúla 300x300mm",
            "bbox": [160, 100, 300, 110],
            "width_mm": 300,
            "height_mm": 300,
            "element_type": "wall_column",
            "discipline": "structural",
            "specialization": "cast_element_size_note",
            "unit": "mm",
            "unit_status": "explicit_note_notation",
            "basis": "printed_size_note_same_band_as_view_heading",
        }
    ]
    proj = _projection(
        references=[_reference(1, "source", "target", "1")],
        views=_base_views(),
        identities=[_identity("source", "A"), _identity("target", "B")],
        notes=notes,
    )
    link = proj.links[0]
    assert link.relationship_status == VIEW_LINK_ADMITTED
    assert len(link.target_subjects) == 1
    assert link.comparison_status == COMPARISON_REFUSED
    assert "source view does not independently identify" in (link.comparison_refusal_reason or "")
    assert proj.counts["property_comparisons_admissible"] == 0


def _note_bound_annotation(page_uid, view_key, key, note_text, width, depth, note_bbox=(100, 100, 200, 110)):
    return {
        "annotation_key": key,
        "page_uid": page_uid,
        "view_key": view_key,
        "property_status": "type_level_note_binding",
        "property_name": "cross_section_width",
        "element_type": "column",
        "identity_scope": "type_level_local_detail",
        "printed_value": width,
        "printed_unit": "mm",
        "unit_status": "explicit_note_notation",
        "text_bbox_json": f"[{width}, 0, {width + 10}, 10]",
        "note_binding_json": {
            "note_text": note_text,
            "note_bbox": list(note_bbox),
            "discipline": "structural",
            "specialization": "cast_element_size_note",
        },
    }, {
        "annotation_key": key + "-d",
        "page_uid": page_uid,
        "view_key": view_key,
        "property_status": "type_level_note_binding",
        "property_name": "cross_section_depth",
        "element_type": "column",
        "identity_scope": "type_level_local_detail",
        "printed_value": depth,
        "printed_unit": "mm",
        "unit_status": "explicit_note_notation",
        "text_bbox_json": f"[{depth}, 0, {depth + 10}, 10]",
        "note_binding_json": {
            "note_text": note_text,
            "note_bbox": list(note_bbox),
            "discipline": "structural",
            "specialization": "cast_element_size_note",
        },
    }


def test_property_gate_requires_independent_supported_source_property():
    note = "Steypt súla 500x500mm"
    source_ann, source_ann_d = _note_bound_annotation("source", "source-view", "s", note, 500, 500)
    target_ann, target_ann_d = _note_bound_annotation("target", "t1", "t", note, 500, 500)
    views = _base_views()
    proj = _projection(
        references=[_reference(1, "source", "target", "1")],
        views=views,
        identities=[_identity("source", "A"), _identity("target", "B")],
        annotations=[source_ann, source_ann_d, target_ann, target_ann_d],
    )
    link = proj.links[0]
    assert len(link.source_subjects) == 1
    assert len(link.target_subjects) == 1
    assert link.comparison_status == COMPARISON_ADMISSIBLE_TYPE_LEVEL
    assert link.to_dict()["comparison_eligible"] is True
    assert link.to_dict()["comparison_admitted"] is False
    # Even an admissible type-level gate is not written as a comparison record.
    assert link.to_dict()["comparison_record_written"] is False


def test_same_drawing_revision_mismatch_refuses_property_comparison():
    # GENERALIZATION-4G: same-printed-base revisions stay refused; the
    # cross-drawing case is exercised by the G4G test file.
    note = "Steypt súla 500x500mm"
    source_ann, source_ann_d = _note_bound_annotation("source", "source-view", "s", note, 500, 500)
    target_ann, target_ann_d = _note_bound_annotation("target", "t1", "t", note, 500, 500)
    proj = _projection(
        references=[_reference(1, "source", "target", "1")],
        views=_base_views(),
        identities=[_identity("source", "A", "T01"), _identity("target", "A", "T02")],
        annotations=[source_ann, source_ann_d, target_ann, target_ann_d],
    )
    assert proj.links[0].relationship_status == VIEW_LINK_REFUSED
    assert proj.links[0].comparison_status == COMPARISON_REFUSED
    assert "revisions differ" in (proj.links[0].comparison_refusal_reason or "")


def test_property_gate_uses_only_the_matched_subject_pair():
    """An unrelated supported subject must not rescue a note-only matched pair."""

    note_a = "Steypt súla 500x500mm"
    note_b = "Steypt súla 700x700mm"
    source_ann, source_ann_d = _note_bound_annotation("source", "source-view", "a", note_a, 500, 500)
    source_note = {
        "page_uid": "source",
        "view_key": "source-view",
        "text": note_b,
        "bbox": [200, 100, 340, 110],
        "width_mm": 700,
        "height_mm": 700,
        "element_type": "column",
        "discipline": "structural",
        "specialization": "cast_element_size_note",
        "unit": "mm",
        "unit_status": "explicit_note_notation",
    }
    target_note = dict(source_note, page_uid="target", view_key="t1")
    proj = _projection(
        references=[_reference(1, "source", "target", "1")],
        views=_base_views(),
        identities=[_identity("source", "A"), _identity("target", "B")],
        annotations=[source_ann, source_ann_d],
        notes=[source_note, target_note],
    )
    link = proj.links[0]
    assert len(link.source_subjects) == 2
    assert len(link.target_subjects) == 1
    assert link.comparison_status == COMPARISON_REFUSED
    assert "only as a printed note" in (link.comparison_refusal_reason or "")

    # Positive control: the matched source subject itself is independently
    # supported, so the same target note is admissible type-level context.
    source_ann_b, source_ann_b_d = _note_bound_annotation(
        "source", "source-view", "b", note_b, 700, 700
    )
    proj2 = _projection(
        references=[_reference(1, "source", "target", "1")],
        views=_base_views(),
        identities=[_identity("source", "A"), _identity("target", "B")],
        annotations=[source_ann, source_ann_d, source_ann_b, source_ann_b_d],
        notes=[target_note],
    )
    assert proj2.links[0].comparison_status == COMPARISON_ADMISSIBLE_TYPE_LEVEL


def test_identities_are_namespaced_by_drawing_revision_page_and_view():
    views = _base_views()
    identities = [_identity("source", "A"), _identity("target", "B")]
    ids = view_identities(run_id="run-test", views=views, identities=identities)
    target_a = ids["target"][0]
    other = _view("target2", "t1", 0, "1 SNIÐ", heading_bbox=[100, 100, 150, 110])
    ids2 = view_identities(
        run_id="run-test",
        views=[other],
        identities=[_identity("target2", "C")],
    )
    assert target_a.namespaced_key != ids2["target2"][0].namespaced_key
    assert target_a.namespaced_key.startswith("run:run-test/drawing:B/rev:T01/page:target/view:t1")


def test_ambiguous_target_drawing_preserves_candidates():
    proj = _projection(
        references=[_reference(1, "source", None, "1", status="ambiguous")],
        views=_base_views()[:1],
        identities=[_identity("source", "A")],
        candidates={
            1: [
                {"target_page_uid": "p1", "match_kind": "partial", "match_score": 0.86, "evidence": "parts=1"},
                {"target_page_uid": "p2", "match_kind": "partial", "match_score": 0.86, "evidence": "parts=2"},
            ]
        },
    )
    link = proj.links[0]
    assert link.relationship_status == VIEW_LINK_AMBIGUOUS
    assert len(link.target_candidates) == 2


def test_persisted_view_edges_are_idempotent_and_outside_comparison_edges(tmp_path):
    db = Database(tmp_path / "view.sqlite3")
    db.init_schema()
    with db.transaction() as cur:
        cur.execute(
            "INSERT INTO runs (run_id, created_at, source_root, status, engine_version, "
            "schema_version, min_native_text_chars) VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("run-test", "2026-10-18T00:00:00Z", "synthetic", "completed", "test", 13, 20),
        )
    store = IndexStore(db)
    nodes = [
        {"node_type": "drawing_view", "node_key": "v1", "page_uid": None, "label": "1", "attrs": {}},
        {"node_type": "drawing_view", "node_key": "v2", "page_uid": None, "label": "2", "attrs": {}},
    ]
    edges = [
        {
            "edge_type": EDGE_VIEW_REFERENCES_VIEW,
            "src_key": "v1",
            "dst_key": "v2",
            "basis": "printed_callout_and_unique_target_view_label",
                "confidence": 1.0,
                "reference_id": None,
                "evidence": {"version": "test"},
        }
    ]
    assert store.write_view_reference_edges("run-test", nodes, edges) == 1
    assert store.write_view_reference_edges("run-test", nodes, edges) == 0
    assert db.conn.execute(
        "SELECT COUNT(*) n FROM relationship_edges WHERE run_id = 'run-test'"
    ).fetchone()["n"] == 1
    assert EDGE_VIEW_REFERENCES_VIEW not in RELATIONSHIP_EDGE_TYPES
    db.close()


def test_structural_note_heading_is_not_reassigned_to_a_neighbouring_view():
    views = [
        _view("p", "v0", 0, "S1-2", heading_bbox=[232, 1107, 260, 1125]),
        _view("p", "v1", 1, "Steypt súla 500x500mm", heading_bbox=[691, 1141, 833, 1159]),
        _view("p", "v2", 2, "Steypt súla 1000x300mm", heading_bbox=[1102, 1161, 1251, 1178]),
        _view("p", "s4", 3, "S4", heading_bbox=[1369, 1177, 1385, 1195]),
        _view("p", "s5", 4, "S5", heading_bbox=[1637, 1189, 1654, 1206]),
    ]
    from bim_engine.view_references import view_identities as _ids

    model_views = _ids(run_id="r", views=views, identities=[_identity("p", "X")])["p"]
    spans = [
        {"text": "Steypt súla 500x500mm", "x0": 691, "y0": 1141, "x1": 833, "y1": 1159},
        {"text": "Steypt súla 1000x300mm", "x0": 1102, "y0": 1161, "x1": 1251, "y1": 1178},
        {"text": "Steypt veggsúla 300x150mm", "x0": 1674, "y0": 1189, "x1": 1844, "y1": 1206},
        {"text": "Steypt veggsúla 300x300mm", "x0": 1405, "y0": 1177, "x1": 1576, "y1": 1195},
        {"text": "Steypt súla 1000x1000mm", "x0": 275, "y0": 1107, "x1": 431, "y1": 1125},
    ]
    notes = collect_view_size_notes(
        page_uid="p",
        identity=_identity("p", "X"),
        spans=spans,
        views=model_views,
    )
    by_text = {note["text"]: note for note in notes}
    assert by_text["Steypt súla 1000x300mm"]["view_key"] == "v2"
    assert by_text["Steypt veggsúla 300x300mm"]["view_key"] == "s4"
    assert by_text["Steypt veggsúla 300x150mm"]["view_key"] == "s5"
    assert by_text["Steypt súla 500x500mm"]["view_key"] == "v1"


def test_parse_size_note_rejects_non_structural_numbers():
    assert parse_size_note("Steypt súla 500x500mm") is not None
    assert parse_size_note("300x300mm") is None
    assert parse_size_note("Steypt plata 1000x300mm") is None
