"""GENERALIZATION-4G: cross-drawing printed references and revision authority.

The Phase 21 revision guard was written for two *revisions of the same printed
drawing*. Applying it to two independent drawings wrongly refused real printed
detail callouts (a plan at revision B referring to a detail sheet at revision A).
These tests prove the corrected distinction through the production projection:

* different printed drawings with different revisions are admitted as explicit
  cross-drawing navigation evidence, with both revisions persisted;
* the same printed drawing at different revisions is still refused, because the
  CORE 3B revision proof owns that relationship;
* the revision distinction never bypasses the unique-target-view, bare-marker,
  source-view or subject/comparison gates.
"""

from __future__ import annotations

from bim_engine.view_references import (
    REVISION_RELATION_DIFFERENT_DRAWINGS,
    REVISION_RELATION_SAME_DRAWING,
    REVISION_RELATION_UNKNOWN,
    VIEW_LINK_ADMITTED,
    VIEW_LINK_AMBIGUOUS,
    VIEW_LINK_REFUSED,
    build_view_reference_projection,
)


def _view(
    page_uid,
    key,
    index,
    heading,
    *,
    region_basis="declaration_anchor",
    region=None,
    heading_bbox=None,
    scope="detail",
):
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


def _reference(ref_id, source_page, target_page, marker):
    return {
        "reference_id": ref_id,
        "page_uid": source_page,
        "reference_type": "callout_target",
        "raw_identifier": "ZZ-344",
        "normalized_identifier": "ZZ-344",
        "resolution_status": "resolved_unique",
        "resolved_target_page_uid": target_page,
        "marker_label": marker,
        "marker_kind": "unknown",
        "text_bbox_json": "[100, 100, 200, 110]",
        "confidence": 0.85,
        "marker_bbox": [90.0, 100.0, 110.0, 110.0],
        "marker_method": "callout_marker_above",
        "marker_confidence": 0.8,
    }


def _views():
    return [
        _view(
            "source",
            "source-view",
            0,
            "Grunnmynd",
            region_basis="page_scope_single_declaration",
            region=[0, 0, 1000, 700],
            heading_bbox=[50, 50, 150, 60],
            scope="plan",
        ),
        _view("target", "t1", 0, "1 SNIÐ", heading_bbox=[100, 100, 150, 110]),
        _view("target", "t2", 1, "2 SNIÐ", heading_bbox=[300, 100, 350, 110]),
    ]


def _projection(*, references, views, identities, markers=()):
    return build_view_reference_projection(
        run_id="run-g4g",
        references=references,
        views=views,
        identities=identities,
        markers=list(markers),
    )


def test_cross_drawing_revision_difference_is_admitted_and_persisted():
    proj = _projection(
        references=[_reference(1, "source", "target", "1")],
        views=_views(),
        identities=[
            _identity("source", "ZZ-331", revision="B"),
            _identity("target", "ZZ-344", revision="A"),
        ],
    )
    link = proj.links[0]
    assert link.relationship_status == VIEW_LINK_ADMITTED
    assert link.relationship_basis == (
        "printed_callout_and_unique_target_view_label_cross_drawing_revision_difference"
    )
    assert link.revision_relationship == REVISION_RELATION_DIFFERENT_DRAWINGS
    assert link.revision_difference_accepted is True
    assert link.source_revision == "B"
    assert link.target_revision == "A"
    # The projection never admits a comparison by itself.
    payload = link.to_dict()
    assert payload["comparison_admitted"] is False
    assert payload["comparison_record_written"] is False
    assert payload["revision_relationship"] == REVISION_RELATION_DIFFERENT_DRAWINGS
    assert payload["revision_difference_accepted"] is True


def test_same_drawing_revision_difference_is_still_refused():
    proj = _projection(
        references=[_reference(1, "source", "target", "1")],
        views=_views(),
        identities=[
            _identity("source", "ZZ-900", revision="B"),
            _identity("target", "ZZ-900", revision="A"),
        ],
    )
    link = proj.links[0]
    assert link.relationship_status == VIEW_LINK_REFUSED
    assert link.relationship_basis == "source_target_revision_mismatch"
    assert link.revision_relationship == REVISION_RELATION_SAME_DRAWING
    assert link.revision_difference_accepted is False
    assert "B" in (link.relationship_refusal_reason or "")
    assert "A" in (link.relationship_refusal_reason or "")


def test_cross_drawing_same_revision_keeps_the_legacy_basis():
    proj = _projection(
        references=[_reference(1, "source", "target", "1")],
        views=_views(),
        identities=[
            _identity("source", "ZZ-331", revision="B"),
            _identity("target", "ZZ-344", revision="B"),
        ],
    )
    link = proj.links[0]
    assert link.relationship_status == VIEW_LINK_ADMITTED
    assert link.relationship_basis == "printed_callout_and_unique_target_view_label"
    assert link.revision_relationship == REVISION_RELATION_DIFFERENT_DRAWINGS
    assert link.revision_difference_accepted is False


def test_unknown_printed_base_with_revision_difference_fails_closed():
    source = _identity("source", "", revision="B")
    target = _identity("target", "", revision="A")
    proj = _projection(
        references=[_reference(1, "source", "target", "1")],
        views=_views(),
        identities=[source, target],
    )
    link = proj.links[0]
    assert link.relationship_status == VIEW_LINK_REFUSED
    assert link.relationship_basis == "source_target_revision_mismatch"
    assert link.revision_relationship == REVISION_RELATION_UNKNOWN
    assert link.revision_difference_accepted is False


def test_unproven_printed_base_authority_fails_closed():
    # GENERALIZATION-4H: a filename-suggestion or OCR-only identifier is not
    # proof of the printed drawing base. Even though the identifiers differ, the
    # cross-drawing revision distinction must not admit the link until both bases
    # carry native/fused printed identity authority.
    for authority in ("filename_suggestion", "ocr_supported", "", None):
        source = _identity("source", "ZZ-331", revision="B")
        target = _identity("target", "ZZ-344", revision="A")
        source["evidence_json"] = (
            {"identifier_authority": authority} if authority is not None else {}
        )
        target["evidence_json"] = (
            {"identifier_authority": authority} if authority is not None else {}
        )
        proj = _projection(
            references=[_reference(1, "source", "target", "1")],
            views=_views(),
            identities=[source, target],
        )
        link = proj.links[0]
        assert link.relationship_status == VIEW_LINK_REFUSED
        assert link.relationship_basis == "source_target_revision_mismatch"
        assert link.revision_relationship == REVISION_RELATION_UNKNOWN
        assert link.revision_difference_accepted is False


def test_cross_drawing_revision_difference_still_requires_a_unique_target_view():
    views = _views() + [
        _view("target", "t3", 2, "1 SNIÐ", heading_bbox=[500, 100, 550, 110]),
    ]
    proj = _projection(
        references=[_reference(1, "source", "target", "1")],
        views=views,
        identities=[
            _identity("source", "ZZ-331", revision="B"),
            _identity("target", "ZZ-344", revision="A"),
        ],
    )
    link = proj.links[0]
    assert link.relationship_status == VIEW_LINK_AMBIGUOUS
    assert link.revision_difference_accepted is False


def test_cross_drawing_revision_difference_does_not_bypass_bare_marker_gate():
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
        views=_views(),
        identities=[
            _identity("source", "ZZ-331", revision="B"),
            _identity("target", "ZZ-344", revision="A"),
        ],
        markers=[marker],
    )
    link = proj.links[0]
    assert link.relationship_status == VIEW_LINK_AMBIGUOUS
    assert link.relationship_basis == "bare_target_marker_bubble"
    assert link.revision_difference_accepted is False


def test_cross_drawing_revision_difference_does_not_bypass_source_view_grounding():
    proj = _projection(
        references=[_reference(1, "source", "target", "1")],
        views=[
            _view("target", "t1", 0, "1 SNIÐ", heading_bbox=[100, 100, 150, 110]),
        ],
        identities=[
            _identity("source", "ZZ-331", revision="B"),
            _identity("target", "ZZ-344", revision="A"),
        ],
    )
    link = proj.links[0]
    assert link.relationship_status == VIEW_LINK_REFUSED
    assert link.relationship_basis == "source_view_unresolved"
    assert link.revision_difference_accepted is False


def test_cross_drawing_revision_difference_has_no_subject_or_comparison_authority():
    proj = _projection(
        references=[_reference(1, "source", "target", "1")],
        views=_views(),
        identities=[
            _identity("source", "ZZ-331", revision="B"),
            _identity("target", "ZZ-344", revision="A"),
        ],
    )
    link = proj.links[0]
    assert link.relationship_status == VIEW_LINK_ADMITTED
    assert link.subject_link_status == "no_source_grounded_subject"
    assert link.comparison_status != "admissible_type_level"
    assert link.to_dict()["comparison_admitted"] is False
    assert link.to_dict()["native_subject_authority"] == "projection_candidate_not_admitted"
