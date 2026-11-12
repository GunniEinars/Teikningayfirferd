"""CONSTRUCTION REVIEW-22 — V2 engineering integration.

The shipped V2 planner/executor already had a deterministic dimension
comparison, but the canonical V2 drawing model did not project the admitted
general printed-dimension annotation subjects and the router did not admit the
independently derived shared-section sibling relation. These tests prove the
bounded integration:

* the canonical drawing model sees the same admitted type-level subjects the V1
  comparison consumes;
* the planner produces a relationship-scope requirement and the executor
  performs a real comparison for those subjects;
* a changed value reaches the comparator as an advisory candidate;
* a different mark / equal value never creates a subject correspondence;
* the existing shared-section relation admits only the exact shared subject
  slots (never a value-derived pair);
* a persisted V2 comparison that restates a V1 claim is attached as provenance
  and is not counted twice.
"""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from bim_engine import native_dimension_comparison as ndc
from bim_engine.cross_drawing import build_cross_drawing_graph
from bim_engine.detection import DetectionController
from bim_engine.drawing_model import build_collection_model
from bim_engine.review_contract import build_review_contract
from bim_engine.skill_dimension import (
    DIM_BASIS_NATIVE_GENERAL_ANNOTATION,
    dimension_subject,
)
from bim_engine.specialist_planning import (
    comparison_connected_pairs,
    plan_specialist_work,
    run_deterministic_specialists,
    shared_section_annotation_pair_subjects,
)
from bim_engine.v2_analysis_mode import record_analysis_mode, select_analysis_mode
from bim_engine.v2_comparison import persist_dimension_comparisons
from tests._pdf_fixture import run_pdf_run
from tests.test_general_annotation_comparison import annotation_pdf

A_NUMBER = "21031-TC-902-20000-1-01"
B_NUMBER = "21031-TC-902-20000-1-02"


def _run_pair(tmp_path, *, a_value=2000, b_value=2000, b_mark="Z1", edge=True):
    return run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda path: annotation_pdf(
                path, number=A_NUMBER, value=a_value
            ),
            "b.pdf": lambda path: annotation_pdf(
                path, number=B_NUMBER, value=b_value, mark=b_mark
            ),
        },
        edges=(("a.pdf", "b.pdf"),) if edge else (),
    )


def _general_annotation_dimensions(collection, page_uid):
    drawing = collection.drawing(page_uid)
    assert drawing is not None
    return [
        d
        for d in drawing.dimensions
        if d.basis == DIM_BASIS_NATIVE_GENERAL_ANNOTATION
    ]


def _execute(db, collection, graph, *, additional_pair_subjects=None):
    mapping = additional_pair_subjects
    if mapping is None:
        mapping = shared_section_annotation_pair_subjects(
            db, collection.run_id, collection, graph=graph
        )
    plan = plan_specialist_work(
        db,
        collection.run_id,
        collection=collection,
        graph=graph,
        additional_pair_subjects=mapping,
    )
    connected = comparison_connected_pairs(
        db, collection.run_id, collection, graph=graph
    )
    execution = run_deterministic_specialists(
        db, plan, collection=collection, graph=graph, connected_pairs=connected
    )
    return plan, execution


def _pair_records(execution):
    return [
        observation
        for result in execution.results
        for observation in result.observations
        if isinstance(observation, dict)
        and observation.get("kind") == "pair_comparison"
    ]


def test_drawing_model_projects_admitted_general_annotation_subject(tmp_path):
    db, _cfg, run_id, mapping = _run_pair(tmp_path)
    collection = build_collection_model(db, run_id)
    dimensions = _general_annotation_dimensions(collection, mapping["a.pdf"])
    assert len(dimensions) == 1
    assert dimensions[0].element_identifier == "TYPELEVEL:Z1"
    assert dimensions[0].property_name == "marked_element_extent"
    assert dimensions[0].comparable is True
    # The V2 model and the V1 comparison consume the same value-independent
    # subject identity.
    assert dimension_subject(dimensions[0]) == (
        "TYPELEVEL:Z1",
        "MARKED_ELEMENT_EXTENT",
        "horizontal",
    )
    db.close()


def test_v2_planner_executes_a_real_relationship_scope_comparison(tmp_path):
    db, _cfg, run_id, _mapping = _run_pair(tmp_path)
    collection = build_collection_model(db, run_id)
    graph = build_cross_drawing_graph(db, run_id)
    plan, execution = _execute(db, collection, graph)
    relationship = [r for r in plan.requirements if r.scope == "relationship"]
    assert len(relationship) == 1
    assert relationship[0].skill_id == "dimension_consistency"
    # A stored resolved relationship keeps the established broader authority; the
    # exact subject is still enforced by the shared-subject router gate, so no
    # additional allow-list is required here.
    assert relationship[0].subject_element_identifiers == ()
    records = _pair_records(execution)
    assert len(records) == 1
    assert records[0]["outcome"] == "equal_comparable"
    assert records[0]["scope"] == "type_level"
    assert records[0]["element_identifier"] == "TYPELEVEL:Z1"
    db.close()


def test_changed_value_reaches_the_v2_checker_as_an_advisory_candidate(tmp_path):
    db, _cfg, run_id, _mapping = _run_pair(tmp_path, b_value=2100)
    collection = build_collection_model(db, run_id)
    graph = build_cross_drawing_graph(db, run_id)
    plan, execution = _execute(db, collection, graph)
    records = _pair_records(execution)
    assert len(records) == 1
    assert records[0]["outcome"] == "different_comparable"
    assert records[0]["comparison_state"] == "comparable_different"
    assert records[0]["element_identifier"] == "TYPELEVEL:Z1"
    assert execution.candidates, "a supported difference must become a candidate"
    assert execution.candidates[0]["comparison"]["scope"] == "type_level"
    assert execution.candidates[0]["comparison"]["pipeline"] == "v2_deterministic"
    db.close()


def test_different_mark_with_equal_value_never_creates_a_correspondence(tmp_path):
    db, _cfg, run_id, _mapping = _run_pair(tmp_path, b_mark="Z2")
    collection = build_collection_model(db, run_id)
    graph = build_cross_drawing_graph(db, run_id)
    plan, execution = _execute(db, collection, graph)
    assert not [r for r in plan.requirements if r.scope == "relationship"]
    assert _pair_records(execution) == []
    db.close()


def test_shared_section_relation_admits_only_the_exact_shared_subject(
    tmp_path, monkeypatch
):
    db, _cfg, run_id, mapping = _run_pair(tmp_path, edge=False)
    collection = build_collection_model(db, run_id)
    graph = build_cross_drawing_graph(db, run_id)
    pair = frozenset((mapping["a.pdf"], mapping["b.pdf"]))
    monkeypatch.setattr(
        ndc,
        "shared_section_context_pairs",
        lambda *_args, **_kwargs: (
            {pair},
            {
                pair: {
                    "edge_basis": "shared_section_reference_context",
                    "shared_target_page_uids": ["section-page"],
                    "shared_target_identifiers": ["S-1"],
                }
            },
        ),
    )
    admitted = shared_section_annotation_pair_subjects(
        db, run_id, collection, graph=graph
    )
    assert admitted == {
        pair: frozenset(
            {("TYPELEVEL:Z1", "MARKED_ELEMENT_EXTENT", "horizontal")}
        )
    }
    plan, execution = _execute(
        db, collection, graph, additional_pair_subjects=admitted
    )
    relationship = [r for r in plan.requirements if r.scope == "relationship"]
    assert len(relationship) == 1
    records = _pair_records(execution)
    assert len(records) == 1
    assert records[0]["outcome"] == "equal_comparable"
    db.close()


def test_shared_section_relation_without_a_shared_subject_is_not_admitted(
    tmp_path, monkeypatch
):
    db, _cfg, run_id, mapping = _run_pair(tmp_path, b_mark="Z2", edge=False)
    collection = build_collection_model(db, run_id)
    graph = build_cross_drawing_graph(db, run_id)
    pair = frozenset((mapping["a.pdf"], mapping["b.pdf"]))
    monkeypatch.setattr(
        ndc,
        "shared_section_context_pairs",
        lambda *_args, **_kwargs: ({pair}, {pair: {"edge_basis": "shared_section_reference_context"}}),
    )
    assert shared_section_annotation_pair_subjects(
        db, run_id, collection, graph=graph
    ) == {}
    db.close()


def test_persisted_v2_comparison_is_provenance_not_a_second_claim(tmp_path):
    db, cfg, run_id, _mapping = _run_pair(tmp_path)
    DetectionController(
        db, replace(cfg, native_dimension_comparison_enabled=True)
    ).detect(run_id)
    v1_contract = build_review_contract(db, run_id)
    assert v1_contract["comparisons"]["current_count"] == 1

    collection = build_collection_model(db, run_id)
    graph = build_cross_drawing_graph(db, run_id)
    _plan, execution = _execute(db, collection, graph)
    persisted = persist_dimension_comparisons(db, run_id, execution)
    assert persisted["inserted"] == 1
    select_analysis_mode(db, run_id, "v2_engineering", is_resume=False)
    record_analysis_mode(
        db,
        run_id,
        "v2_engineering",
        extra={
            "execution_status": "completed",
            "engineering_complete": True,
            "partial_coverage": False,
            "unresolved_mandatory": 0,
            "unresolved_advisory": 0,
            "comparisons": dict(persisted),
        },
    )

    contract = build_review_contract(db, run_id)
    comparisons = contract["comparisons"]
    assert comparisons["current_count"] == 1
    assert comparisons["distinct_current_claims"] == 1
    item = comparisons["items"][0]
    assert item["comparison_kind"] == "v1_native_dimension_consistency"
    duplicates = item.get("duplicate_comparisons") or []
    assert any(
        duplicate.get("comparison_kind") == "v2_dimension_consistency"
        for duplicate in duplicates
    )
    v2 = contract["analysis_mode"]["v2"]
    assert v2["comparisons"]["inserted"] == 1
    assert v2["comparisons"]["summary"]["records"] == 1
    db.close()
