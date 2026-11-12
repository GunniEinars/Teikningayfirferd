"""CORE-Q6 — view-reference projection consistency and independent-relation audit.

The projection is a *read-only description* of evidence. These tests prove:

* the printed-note subject signature no longer contains the compared value;
* the projection consumes the same admitted native geometry subjects the native
  comparator consumes, with the same value-independent
  ``(element_identifier, property, direction)`` identity;
* a candidate match is never reported as an admitted comparison or finding and
  adds no write to the database;
* CORE-Q5 ambiguity/refusal semantics are preserved;
* the independent-relation (mention / shared-section) exemption provides only
  page-level relatedness and never a view or physical-instance claim.

Synthetic PDF fixtures follow the existing CORE-Q1..Q5 drafting conventions.
They prove admission semantics, not real-world drawing accuracy.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from bim_engine.detection import DetectionController
from bim_engine.index_store import IndexStore
from bim_engine.native_dimension_comparison import (
    NATIVE_DIMENSION_COMPARISON_VERSION,
    VIEW_REFERENCE_BINDING_VERSION,
    VIEW_REFERENCE_SCOPE,
    _PageContext,
    _shared_section_context_pairs,
)
from bim_engine.skill_dimension import (
    DIM_BASIS_NATIVE_GENERAL_ANNOTATION,
    DimensionObservation,
    dimension_subject,
)
from bim_engine.view_references import (
    INSUFFICIENT_EVIDENCE,
    NATIVE_SUBJECT_AUTHORITY,
    NATIVE_SUBJECT_EVIDENCE_VERSION,
    SUBJECT_CANDIDATE,
    SUBJECT_CANDIDATE_MATCH,
    SUBJECT_EVIDENCE_UNAVAILABLE,
    VALUE_INDEPENDENT_SUBJECT_IDENTITY_VERSION,
    VIEW_LINK_ADMITTED,
    VIEW_LINK_AMBIGUOUS,
    VIEW_REFERENCE_VERSION,
    _native_subject_identity,
    _subject_signature,
    build_view_reference_graph,
    subject_observations_from_annotations,
    subject_observations_from_native,
    view_identities,
)
from tests._core_q5_fixture import SCENES
from tests._pdf_fixture import _insert, run_pdf_run

try:
    import fitz
except Exception:  # pragma: no cover - PyMuPDF is a test dependency
    fitz = None


# ---------------------------------------------------------------------------
# Fixtures and helpers
# ---------------------------------------------------------------------------


def _view(page_uid, key, index, heading, *, heading_bbox=(100, 100, 150, 110)):
    return {
        "page_uid": page_uid,
        "view_key": key,
        "view_index": index,
        "heading": heading,
        "scope_kind": "detail",
        "scale_status": "explicit",
        "applicable_scales_json": "[50]",
        "region_basis": "page_scope_single_declaration",
        "region_json": json.dumps([0, 0, 1000, 700]),
        "heading_bbox_json": json.dumps(list(heading_bbox)),
        "references_json": "[]",
    }


def _identity(page_uid, identifier, revision="A"):
    return {
        "page_uid": page_uid,
        "full_identifier": identifier,
        "normalized_identifier": identifier,
        "filename_identifier": identifier,
        "titleblock_identifier": identifier,
        "agreement": "exact",
        "revision_issue": revision,
        "discipline": "BURÐARVIRKI",
        "drawing_type": "Burðarvirki",
        "drawing_category": "Snið og deili",
    }


def _note_bound_annotation(
    page_uid, view_key, key, note_text, width, depth=(100, 100, 200, 110)
):
    def row(property_name, value, suffix):
        return {
            "annotation_key": key + suffix,
            "page_uid": page_uid,
            "view_key": view_key,
            "property_status": "type_level_note_binding",
            "property_name": property_name,
            "element_type": "column",
            "identity_scope": "type_level_local_detail",
            "printed_value": value,
            "printed_unit": "mm",
            "unit_status": "explicit_note_notation",
            "text_bbox_json": json.dumps([value, 0, value + 10, 10]),
            "note_binding_json": {
                "note_text": note_text,
                "note_bbox": list(depth),
                "discipline": "structural",
                "specialization": "cast_element_size_note",
            },
        }

    return [
        row("cross_section_width", width, ""),
        row("cross_section_depth", depth[0], "-d"),
    ]


def _run_scene(tmp_path: Path, scene: str, *, edges=()):
    db, cfg, run_id, mapping = run_pdf_run(tmp_path, SCENES[scene]["pdfs"], edges=edges)
    cfg.native_dimension_comparison_enabled = True
    detection = DetectionController(db, cfg).detect(run_id)
    return detection, db, run_id, mapping


def _projection(db, run_id):
    return build_view_reference_graph(db, IndexStore(db), run_id)


def _comparisons(db, run_id):
    db.conn.row_factory = sqlite3.Row
    return [
        (dict(row), json.loads(row["deterministic_json"] or "{}"))
        for row in db.conn.execute(
            "SELECT * FROM visual_comparisons WHERE run_id=?", (run_id,)
        )
    ]


def _findings(db, run_id):
    db.conn.row_factory = sqlite3.Row
    return [
        dict(row)
        for row in db.conn.execute(
            "SELECT * FROM visual_findings WHERE run_id=?", (run_id,)
        )
    ]


def _rows(db, run_id, table):
    return db.conn.execute(
        f"SELECT COUNT(*) FROM {table} WHERE run_id=?", (run_id,)
    ).fetchone()[0]


def _source_with_body_mention(path: Path, *, value: int = 2000):
    """A real production source sheet with a printed body mention."""

    from tests._core_q5_fixture import build_source_sheet

    build_source_sheet(path, value=value)
    doc = fitz.open(path)
    _insert(doc[0], 60.0, 300.0, "Sja C50.901", 9.0)
    doc.saveIncr()
    doc.close()
    return path


# ---------------------------------------------------------------------------
# Phase B — value-independent identity
# ---------------------------------------------------------------------------


def test_projection_subject_signature_excludes_the_compared_value():
    views = [_view("source", "v", 0, "1 SNIÐ")]
    model = view_identities(
        run_id="r", views=views, identities=[_identity("source", "C50.900")]
    )
    low = subject_observations_from_annotations(
        model, _note_bound_annotation("source", "v", "a", "Steypt súla", 500)
    )
    high = subject_observations_from_annotations(
        model, _note_bound_annotation("source", "v", "b", "Steypt súla", 700)
    )
    assert len(low) == 1 and len(high) == 1
    assert low[0].properties[0].value == 500.0
    assert high[0].properties[0].value == 700.0
    # Only the compared numeric values differ.
    assert _subject_signature(low[0]) == _subject_signature(high[0])


def _native_observation(**overrides):
    base = dict(
        page_uid="page",
        source_identifier="C50.900",
        raw_value="2000",
        value=2000.0,
        unit="mm",
        family="length",
        direction="horizontal",
        element_identifier="TYPELEVEL:U1",
        property_name="marked_element_extent",
        pdf_x=10.0,
        pdf_y=20.0,
        evidence_text="2000",
        basis=DIM_BASIS_NATIVE_GENERAL_ANNOTATION,
        unit_basis="annotation_explicit",
        element_type="marked_element",
        matching_basis="printed_element_mark+dimension_line_association",
        evidence_geometry={"annotation_key": "ann-1", "text_bbox": [1, 2, 3, 4]},
        view_key="view-1",
    )
    base.update(overrides)
    return DimensionObservation(**base)


def test_native_subject_identity_is_the_engine_value_independent_identity():
    views = [_view("page", "view-1", 0, "1 SNIÐ")]
    model = view_identities(
        run_id="r", views=views, identities=[_identity("page", "C50.900")]
    )
    low = subject_observations_from_native(
        model, [_native_observation(value=2000.0)]
    )
    high = subject_observations_from_native(
        model, [_native_observation(value=9999.0)]
    )
    assert len(low) == 1 and len(high) == 1
    assert _native_subject_identity(low[0]) == _native_subject_identity(high[0])
    # The projection identity is exactly the comparator's identity.
    assert _native_subject_identity(low[0]) == dimension_subject(
        _native_observation(value=2000.0)
    )


def test_native_match_does_not_claim_value_equality_across_units():
    views = [_view("page", "view-1", 0, "1 SNIÐ")]
    model = view_identities(
        run_id="r", views=views, identities=[_identity("page", "C50.900")]
    )
    source = subject_observations_from_native(
        model, [_native_observation(value=7.2, unit="m")]
    )
    target = subject_observations_from_native(
        model, [_native_observation(value=7200.0, unit="mm")]
    )
    assert len(source) == 1 and len(target) == 1
    from bim_engine.view_references import _native_subject_match

    match = _native_subject_match(source[0], target[0])
    assert match["values_equal"] is None
    assert match["value_relation_basis"] == "unit_not_comparable"
    assert match["is_engineering_finding"] is False


def test_native_subject_requires_a_persisted_resolved_view():
    views = [_view("page", "view-1", 0, "1 SNIÐ")]
    model = view_identities(
        run_id="r", views=views, identities=[_identity("page", "C50.900")]
    )
    assert subject_observations_from_native(
        model, [_native_observation(view_key=None)]
    ) == []
    assert subject_observations_from_native(
        model, [_native_observation(view_key="unknown-view")]
    ) == []
    # An instance-scoped identifier is not projected as a type-level subject.
    assert subject_observations_from_native(
        model, [_native_observation(element_identifier="E-17")]
    ) == []


def test_native_subject_requires_the_admitted_general_annotation_basis():
    views = [_view("page", "view-1", 0, "1 SNIÐ")]
    model = view_identities(
        run_id="r", views=views, identities=[_identity("page", "C50.900")]
    )
    assert subject_observations_from_native(
        model, [_native_observation(basis="native_axis_span")]
    ) == []


# ---------------------------------------------------------------------------
# Phase E — production projection consumes admitted native subjects
# ---------------------------------------------------------------------------


def test_production_projection_consumes_native_subjects_value_independently(tmp_path):
    equal_dir = tmp_path / "equal"
    equal_dir.mkdir()
    _detection, db, run_id, _mapping = _run_scene(equal_dir, "same_subject_equal")
    different_dir = tmp_path / "different"
    different_dir.mkdir()
    _detection2, db2, run_id2, _mapping2 = _run_scene(
        different_dir, "same_subject_different"
    )
    try:
        equal = _projection(db, run_id)
        different = _projection(db2, run_id2)
        equal_links = [link for link in equal.links if link.admitted]
        different_links = [link for link in different.links if link.admitted]
        assert len(equal_links) == 1 and len(different_links) == 1
        equal_link = equal_links[0]
        different_link = different_links[0]

        for link in (equal_link, different_link):
            assert link.native_subject_status == SUBJECT_CANDIDATE_MATCH
            assert link.native_source_subjects and link.native_target_subjects
            assert len(link.native_subject_matches) == 1
            match = link.native_subject_matches[0]
            assert match["subject_identity"] == [
                "TYPELEVEL:U1",
                "MARKED_ELEMENT_EXTENT",
                "horizontal",
            ]
            assert match["authority"] == NATIVE_SUBJECT_AUTHORITY
            assert match["is_engineering_finding"] is False
            # The legacy note gate is unchanged: it never becomes admission.
            assert link.comparison_status != "admissible_type_level"
            assert link.to_dict()["comparison_admitted"] is False
            assert link.to_dict()["comparison_record_written"] is False

        # Only the value differs; identity and provenance are identical.
        assert equal_link.native_subject_matches[0]["values_equal"] is True
        assert different_link.native_subject_matches[0]["values_equal"] is False
        assert (
            equal_link.native_subject_matches[0]["subject_identity"]
            == different_link.native_subject_matches[0]["subject_identity"]
        )
        assert equal.counts["native_subject_candidate_matches"] == 1
        assert equal.counts["native_comparisons_admitted"] == 0
        assert equal.counts["native_subject_bindings_admitted"] == 0
    finally:
        db.close()
        db2.close()


def test_projection_does_not_promote_a_different_subject_in_the_referenced_view(
    tmp_path,
):
    _detection, db, run_id, _mapping = _run_scene(
        tmp_path, "conflicting_view_subject"
    )
    try:
        projection = _projection(db, run_id)
        admitted = [link for link in projection.links if link.admitted]
        assert len(admitted) == 1
        link = admitted[0]
        assert link.native_subject_status == SUBJECT_CANDIDATE
        assert link.native_subject_matches == ()
        assert [
            subject["subject_identity"] for subject in link.native_source_subjects
        ] == [["TYPELEVEL:U1", "MARKED_ELEMENT_EXTENT", "horizontal"]]
        assert [
            subject["subject_identity"] for subject in link.native_target_subjects
        ] == [["TYPELEVEL:U2", "MARKED_ELEMENT_EXTENT", "horizontal"]]
        assert projection.counts["native_subject_candidate_matches"] == 0
    finally:
        db.close()


def test_equal_values_with_different_marks_do_not_match(tmp_path):
    """Value equality is never identity; the projection must not create a match."""

    _detection, db, run_id, _mapping = _run_scene(
        tmp_path, "similar_values_different_subjects"
    )
    try:
        projection = _projection(db, run_id)
        admitted = [link for link in projection.links if link.admitted]
        assert len(admitted) == 1
        link = admitted[0]
        assert link.native_subject_status == SUBJECT_CANDIDATE
        assert link.native_subject_matches == ()
        assert link.native_source_subjects[0]["subject_identity"][0] == "TYPELEVEL:U1"
        assert link.native_target_subjects[0]["subject_identity"][0] == "TYPELEVEL:U9"
        assert projection.counts["native_subject_candidate_matches"] == 0
    finally:
        db.close()


def test_native_subject_evidence_failure_is_reported_and_fails_closed(
    tmp_path, monkeypatch
):
    _detection, db, run_id, _mapping = _run_scene(tmp_path, "same_subject_equal")
    try:
        import bim_engine.skill_dimension as skill_dimension

        def _boom(*_args, **_kwargs):
            raise RuntimeError("adapter unavailable")

        monkeypatch.setattr(
            skill_dimension, "general_annotation_dimensions", _boom
        )
        projection = _projection(db, run_id)
        assert (
            projection.evidence_versions["native_subject_evidence_status"]
            == SUBJECT_EVIDENCE_UNAVAILABLE
        )
        assert (
            projection.evidence_versions["native_subject_evidence_error"]
            == "RuntimeError"
        )
        assert projection.counts["native_source_subject_candidates"] == 0
        assert projection.counts["native_target_subject_candidates"] == 0
        assert projection.counts["native_subject_candidate_matches"] == 0
        # Relationship evidence is still produced; only the additive native layer
        # is unavailable.
        assert projection.by_status.get(VIEW_LINK_ADMITTED) == 1
    finally:
        db.close()


def test_projection_preserves_ambiguous_reference_semantics(tmp_path):
    _detection, db, run_id, _mapping = _run_scene(tmp_path, "ambiguous_target_view")
    try:
        projection = _projection(db, run_id)
        assert projection.by_status.get(VIEW_LINK_AMBIGUOUS) == 1
        link = projection.links[0]
        assert link.relationship_status == VIEW_LINK_AMBIGUOUS
        assert link.native_subject_status == INSUFFICIENT_EVIDENCE
        assert link.native_subject_matches == ()
        assert link.to_dict()["comparison_admitted"] is False
    finally:
        db.close()


def test_projection_can_withhold_native_subjects_without_changing_relationships(
    tmp_path,
):
    """Relationship admission is independent of the additive native layer."""

    _detection, db, run_id, _mapping = _run_scene(tmp_path, "same_subject_equal")
    try:
        store = IndexStore(db)
        with_native = build_view_reference_graph(db, store, run_id)
        without_native = build_view_reference_graph(
            db, store, run_id, include_native_subjects=False
        )
        assert dict(with_native.by_status) == dict(without_native.by_status)
        assert without_native.counts["native_source_subject_candidates"] == 0
        assert without_native.counts["native_target_subject_candidates"] == 0
        assert without_native.counts["native_subject_candidate_matches"] == 0
        assert (
            without_native.evidence_versions["native_subject_evidence_status"]
            == "disabled"
        )
        assert with_native.counts["native_subject_candidate_matches"] == 1
    finally:
        db.close()


def test_projection_is_read_only_and_adds_no_comparison_or_finding(tmp_path):
    _detection, db, run_id, _mapping = _run_scene(tmp_path, "same_subject_equal")
    try:
        before = {
            table: _rows(db, run_id, table)
            for table in (
                "visual_comparisons",
                "visual_findings",
                "relationship_edges",
                "dimension_annotations",
            )
        }
        statements: list[str] = []
        db.conn.set_trace_callback(statements.append)
        try:
            projection = _projection(db, run_id)
        finally:
            db.conn.set_trace_callback(None)
        after = {table: _rows(db, run_id, table) for table in before}
        assert after == before
        write_prefixes = (
            "insert",
            "update",
            "delete",
            "replace",
            "create",
            "drop",
            "alter",
            "vacuum",
        )
        assert not [
            statement
            for statement in statements
            if statement.strip().lower().startswith(write_prefixes)
        ]
        assert any(link.native_subject_matches for link in projection.links)
        assert projection.counts["native_comparisons_admitted"] == 0
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Phase F — independent-relation adversarial audit
# ---------------------------------------------------------------------------


def test_callout_only_ambiguous_reference_stays_refused(tmp_path):
    detection, db, run_id, _mapping = _run_scene(tmp_path, "ambiguous_target_view")
    try:
        report = dict(detection.native_dimension_comparison or {})
        assert report["view_reference_subject_pairs_admitted"] == 0
        assert report["view_reference_subject_pairs_refused"] == 1
        assert report["refusal_counts"].get("view_reference_ambiguous") == 1
        assert _findings(db, run_id) == []
    finally:
        db.close()


def test_printed_body_mention_can_admit_a_page_level_type_comparison(tmp_path):
    """Q1/Q3: an independent relation is page-level, never a view claim."""

    pdfs = {
        "source.pdf": _source_with_body_mention,
        "target.pdf": lambda path: SCENES["ambiguous_target_view"]["pdfs"][
            "target.pdf"
        ](path),
    }
    db, cfg, run_id, _mapping = run_pdf_run(tmp_path, pdfs, edges=())
    cfg.native_dimension_comparison_enabled = True
    detection = DetectionController(db, cfg).detect(run_id)
    try:
        edges = {
            (row["edge_type"], row["basis"])
            for row in db.conn.execute(
                "SELECT edge_type, basis FROM relationship_edges WHERE run_id=?",
                (run_id,),
            )
        }
        assert ("drawing_mentions_drawing", "direct") in edges
        comparisons = _comparisons(db, run_id)
        assert len(comparisons) == 1
        _row, payload = comparisons[0]
        assert payload["comparison_state"] == "comparable_different"
        # The comparison is page-level and type-level. It never claims the
        # referenced view, an instance or a revision chronology.
        assert payload["scope"] == "type_level"
        assert payload["relationship"] in (None, {})
        assert payload["evidence_authority"] == "native_mark_association_candidate"
        assert payload["provenance_class"] == "deterministic_native_advisory"
        assert payload["correspondence_basis"] == (
            "printed_element_mark+dimension_line_association"
        )
        findings = _findings(db, run_id)
        assert len(findings) == 1
        finding_payload = json.loads(findings[0]["comparison_json"] or "{}")
        assert finding_payload.get("advisory_authority") == (
            "advisory_type_level_printed_mark_association"
        )
        assert finding_payload.get("scope") == "type_level"
        # The read-only projection still reports the ambiguous callout, while
        # the native report correctly says its view gate is not applicable.
        projection = _projection(db, run_id)
        assert projection.by_status.get(VIEW_LINK_AMBIGUOUS) == 1
        report = dict(detection.native_dimension_comparison or {})
        assert report["view_reference_status"] == "not_applicable"
        assert report["view_reference_subject_pairs_refused"] == 0
    finally:
        db.close()


def test_mention_does_not_claim_the_referenced_view_for_a_conflicting_subject(tmp_path):
    """Q1/Q3: a page-level relation cannot be read as view/instance continuity."""

    pdfs = {
        "source.pdf": _source_with_body_mention,
        "target.pdf": lambda path: SCENES["conflicting_view_subject"]["pdfs"][
            "target.pdf"
        ](path),
    }
    db, cfg, run_id, _mapping = run_pdf_run(tmp_path, pdfs, edges=())
    cfg.native_dimension_comparison_enabled = True
    DetectionController(db, cfg).detect(run_id)
    try:
        comparisons = _comparisons(db, run_id)
        assert len(comparisons) == 1
        _row, payload = comparisons[0]
        assert payload["scope"] == "type_level"
        assert payload["relationship"] in (None, {})
        assert payload["revision_pair"] is None
        assert (payload.get("relationship") or {}).get("kind") != (
            "cross_drawing_view_reference"
        )
        projection = _projection(db, run_id)
        admitted = [link for link in projection.links if link.admitted]
        assert len(admitted) == 1
        assert admitted[0].native_subject_status == SUBJECT_CANDIDATE
        assert admitted[0].native_subject_matches == ()
    finally:
        db.close()


def test_shared_section_context_is_only_page_level_relatedness():
    """Q2/Q3/Q6: the shared-section gate requires page context, not subjects."""

    contexts = {
        "plan-a": _PageContext(
            page_uid="plan-a",
            page_index=0,
            rel_path="plan-a.pdf",
            source_identifier="C50.901",
            normalized_identifier="C50.901",
            titleblock_identifier="C50.901",
            titleblock_normalized_identifier="C50.901",
            filename_identifier="C50.901",
            identifier_source="titleblock",
            identity_agreement="exact",
            identity_ambiguity=None,
            titleblock_evidence_origin="native",
            ocr_only_titleblock_identity=False,
            revision_evidence_origins=("native",),
            project_evidence_origins=("native",),
            drawing_type="Burðarvirki",
            drawing_category="Grunnmynd",
            discipline="BURÐARVIRKI",
            scale="1:50",
            revision="A",
            revision_ambiguous=False,
            revision_problem=None,
            project="77031",
            project_ambiguous=False,
            project_problem=None,
            source_ok=True,
            identity_ok=True,
            drawing_title="Veggir Grunnmynd 1/4",
        ),
        "plan-b": _PageContext(
            page_uid="plan-b",
            page_index=1,
            rel_path="plan-b.pdf",
            source_identifier="C50.902",
            normalized_identifier="C50.902",
            titleblock_identifier="C50.902",
            titleblock_normalized_identifier="C50.902",
            filename_identifier="C50.902",
            identifier_source="titleblock",
            identity_agreement="exact",
            identity_ambiguity=None,
            titleblock_evidence_origin="native",
            ocr_only_titleblock_identity=False,
            revision_evidence_origins=("native",),
            project_evidence_origins=("native",),
            drawing_type="Burðarvirki",
            drawing_category="Grunnmynd",
            discipline="BURÐARVIRKI",
            scale="1:50",
            revision="A",
            revision_ambiguous=False,
            revision_problem=None,
            project="77031",
            project_ambiguous=False,
            project_problem=None,
            source_ok=True,
            identity_ok=True,
            drawing_title="Veggir Grunnmynd 2/4",
        ),
        "section": _PageContext(
            page_uid="section",
            page_index=2,
            rel_path="section.pdf",
            source_identifier="C50.910",
            normalized_identifier="C50.910",
            titleblock_identifier="C50.910",
            titleblock_normalized_identifier="C50.910",
            filename_identifier="C50.910",
            identifier_source="titleblock",
            identity_agreement="exact",
            identity_ambiguity=None,
            titleblock_evidence_origin="native",
            ocr_only_titleblock_identity=False,
            revision_evidence_origins=("native",),
            project_evidence_origins=("native",),
            drawing_type="Burðarvirki",
            drawing_category="Snið og deili",
            discipline="BURÐARVIRKI",
            scale="1:50",
            revision="A",
            revision_ambiguous=False,
            revision_problem=None,
            project="77031",
            project_ambiguous=False,
            project_problem=None,
            source_ok=True,
            identity_ok=True,
            drawing_title="Snið og deili",
        ),
    }

    class _Relation:
        def __init__(self, source, target):
            self.edge_type = "drawing_references_drawing"
            self.is_resolved = True
            self.source_page_uid = source
            self.target_page_uid = target

    class _Graph:
        relationships = (
            _Relation("plan-a", "section"),
            _Relation("plan-b", "section"),
        )
        resolved_page_pairs = frozenset()

    pairs, evidence = _shared_section_context_pairs(_Graph(), contexts)
    assert pairs == {frozenset(("plan-a", "plan-b"))}
    record = evidence[frozenset(("plan-a", "plan-b"))]
    assert record["edge_basis"] == "shared_section_reference_context"
    # The recorded evidence is page-level context only. It contains no subject
    # identity, no property and no direction.
    assert "element_mark" not in record
    assert "properties" not in record

    # A different project breaks the page-level relation, proving this gate is
    # not a same-mark shortcut.
    from dataclasses import replace

    contexts["plan-b"] = replace(contexts["plan-b"], project="99999")
    pairs, evidence = _shared_section_context_pairs(_Graph(), contexts)
    assert pairs == set()
    assert evidence == {}


# ---------------------------------------------------------------------------
# Version contract
# ---------------------------------------------------------------------------


def test_core_q6_versions_are_recorded_and_relationship_version_is_unchanged():
    # CORE-Q7 advanced only the persisted comparison view-field semantics; the
    # view-reference binding and embedded link identity versions are unchanged.
    assert NATIVE_DIMENSION_COMPARISON_VERSION == "1.22.0"
    assert VIEW_REFERENCE_BINDING_VERSION == "1.0.0"
    # GENERALIZATION-4F adds the read-only stage-F/source-pointer projection
    # fields to the embedded link identity, so the view-reference version is
    # bumped; the CORE-Q6 binding and subject-evidence versions are unchanged.
    assert VIEW_REFERENCE_VERSION == "view-reference/1.5.0"
    assert NATIVE_SUBJECT_EVIDENCE_VERSION == "1.0.0"
    assert VALUE_INDEPENDENT_SUBJECT_IDENTITY_VERSION == "1.0.0"
    assert VIEW_REFERENCE_SCOPE == "cross_drawing_view_reference"

