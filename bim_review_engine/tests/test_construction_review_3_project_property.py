"""CONSTRUCTION REVIEW-3 project-scoped explicit-property consistency tests.

The fixture writes real PDFs and drives the production extract+index path.  The
persisted identity/title-block contract is seeded with the same contract the
production identity layer writes, because the synthetic title block is not always
recognised by that layer.  Level tags and the concrete-cover note block are real
printed text and are read by the production native extractor.

The proof obligations are:

* two sheets in one resolved project with the same explicit printed property
  identity are compared without using the value as correspondence;
* equal values are a completed comparison with no finding;
* different values are an advisory inquiry, not a confirmed defect;
* a sheet whose printed project number is a minority in its drawing series is an
  advisory documentary inquiry and is excluded from the property comparison;
* a 1:1 project-number disagreement is refused rather than guessed;
* a same-page value conflict is preserved as an inquiry and never used as
  cross-sheet agreement;
* the normal V1 comparison pass persists the result and the review contract
  exposes it.
"""

from __future__ import annotations

import json

import pytest

from bim_engine.adaptive_analysis import build_adaptive_plan
from bim_engine.native_dimension_comparison import run_native_dimension_comparison
from bim_engine.project_property_consistency import (
    REFUSAL_PAGE_VALUE_CONFLICT,
    REFUSAL_PROJECT_IDENTITY_CONFLICT,
    REFUSAL_PROJECT_IDENTITY_UNRESOLVED,
    find_project_property_correspondences,
)
from bim_engine.review_contract import build_review_contract
from tests._construction_review_3_fixture import run_property_run

PROJECT = "17184"
OTHER_PROJECT = "03076"


def _two_sheet_specs():
    return [
        {
            "name": "a.pdf",
            "number": "C50.001",
            "identifier": "C50.001",
            "project": PROJECT,
            "levels": ["+41.000 TC10", "+45.800 TC20"],
            "cover": ["Súlur: 40 mm", "Veggir að utanverðu: 45 mm"],
        },
        {
            "name": "b.pdf",
            "number": "C50.002",
            "identifier": "C50.002",
            "project": PROJECT,
            "levels": ["+41.000 TC10", "+45.900 TC20"],
            "cover": ["Súlur: 40 mm", "Veggir að utanverðu: 50 mm"],
        },
    ]


def test_cross_sheet_level_and_cover_consistency(tmp_path):
    db, _cfg, run_id, _mapping = run_property_run(tmp_path, _two_sheet_specs())
    result = find_project_property_correspondences(db, run_id)

    assert result.status == "completed"
    assert result.property_subjects == 4
    assert result.property_readings == 8
    assert result.property_equal_comparisons == 2
    assert result.property_different_comparisons == 2
    assert result.identity_conflicts == ()
    assert result.same_page_conflicts == ()
    assert {c.element_identifier for c in result.property_conflicts} == {
        "TC20",
        "VEGGIRAÐUTANVERÐU",
    }
    # The compared values are never part of the subject identity.  TC10 is a
    # completed equality even though the cover and level values differ.
    assert all(c.source.value == c.target.value for c in result.property_confirmations)
    db.conn.close()


def test_same_page_value_conflict_is_preserved_and_not_compared(tmp_path):
    specs = [
        {
            "name": "a.pdf",
            "number": "C50.001",
            "identifier": "C50.001",
            "project": PROJECT,
            "levels": ["+41.000 TC10", "+41.100 TC10"],
        },
        {
            "name": "b.pdf",
            "number": "C50.002",
            "identifier": "C50.002",
            "project": PROJECT,
            "levels": ["+41.000 TC10"],
        },
    ]
    db, _cfg, run_id, _mapping = run_property_run(tmp_path, specs)
    result = find_project_property_correspondences(db, run_id)

    assert result.property_subjects == 1
    assert len(result.same_page_conflicts) == 1
    conflict = result.same_page_conflicts[0]
    assert conflict.property_name == "level"
    assert conflict.element_identifier == "TC10"
    assert conflict.values == (41000.0, 41100.0)
    assert result.property_different_comparisons == 0
    assert result.property_equal_comparisons == 0
    assert result.refusal_counts.get(REFUSAL_PAGE_VALUE_CONFLICT) == 1
    db.conn.close()


def test_project_number_majority_conflict_excludes_the_sheet(tmp_path):
    specs = [
        {
            "name": "a.pdf",
            "number": "C50.001",
            "identifier": "C50.001",
            "project": PROJECT,
            "levels": ["+41.000 TC10"],
        },
        {
            "name": "b.pdf",
            "number": "C50.002",
            "identifier": "C50.002",
            "project": PROJECT,
            "levels": ["+41.000 TC10"],
        },
        {
            "name": "c.pdf",
            "number": "C50.003",
            "identifier": "C50.003",
            "project": OTHER_PROJECT,
            "levels": ["+41.000 TC10"],
        },
    ]
    db, _cfg, run_id, mapping = run_property_run(tmp_path, specs)
    result = find_project_property_correspondences(db, run_id)

    assert result.identity_conflicts
    assert len(result.identity_conflicts) == 1
    conflict = result.identity_conflicts[0]
    assert conflict.page.source_identifier == "C50.003"
    assert conflict.page.project_number == OTHER_PROJECT
    assert conflict.dominant_project == PROJECT
    assert conflict.series_key == "C50"
    assert result.pages_project_conflict == 1
    assert result.pages_project_resolved == 2
    assert result.refusal_counts.get(REFUSAL_PROJECT_IDENTITY_CONFLICT) == 1
    # Only the two coherent 17184 sheets contribute a property reading.
    assert result.property_readings == 2
    assert result.property_equal_comparisons == 1
    # The minority sheet is never compared against the other project.
    assert all(
        mapping.get("c.pdf") not in (c.source.page_uid, c.target.page_uid)
        for c in result.property_confirmations
        if c.target is not None
    )
    db.conn.close()


def test_project_number_tie_is_refused_not_guessed(tmp_path):
    specs = [
        {
            "name": "a.pdf",
            "number": "C50.001",
            "identifier": "C50.001",
            "project": PROJECT,
            "levels": ["+41.000 TC10"],
        },
        {
            "name": "b.pdf",
            "number": "C50.002",
            "identifier": "C50.002",
            "project": OTHER_PROJECT,
            "levels": ["+42.000 TC10"],
        },
    ]
    db, _cfg, run_id, _mapping = run_property_run(tmp_path, specs)
    result = find_project_property_correspondences(db, run_id)

    assert result.identity_conflicts == ()
    assert result.project_scopes == ()
    assert result.property_pairs_considered == 0
    assert result.refusal_counts.get(REFUSAL_PROJECT_IDENTITY_UNRESOLVED) == 2
    db.conn.close()


def test_production_pass_persists_and_contract_exposes(tmp_path):
    specs = [
        {
            "name": "a.pdf",
            "number": "C50.001",
            "identifier": "C50.001",
            "project": PROJECT,
            "levels": ["+45.800 TC20"],
        },
        {
            "name": "b.pdf",
            "number": "C50.002",
            "identifier": "C50.002",
            "project": PROJECT,
            "levels": ["+45.900 TC20"],
        },
    ]
    db, cfg, run_id, _mapping = run_property_run(tmp_path, specs)
    cfg.native_dimension_comparison_enabled = True
    report = run_native_dimension_comparison(db, run_id, config=cfg)
    body = report.to_dict()

    assert body["status"] == "completed"
    assert body["project_property_status"] == "completed"
    assert body["project_property_pairs_admitted"] == 1
    assert body["project_property_different_comparisons"] == 1
    assert body["project_property_findings_inserted"] == 1
    persisted = db.conn.execute(
        "SELECT deterministic_json FROM visual_comparisons "
        "WHERE run_id = ? AND visual_run_id = ?",
        (run_id, body["visual_run_id"]),
    ).fetchall()
    payloads = [json.loads(row[0] or "{}") for row in persisted]
    assert any(
        p.get("pipeline") == "v1_project_property"
        and p.get("property_name") == "level"
        and p.get("element_identifier") == "TC20"
        and p.get("outcome") == "different_comparable"
        for p in payloads
    )
    finding_rows = db.conn.execute(
        "SELECT category FROM visual_findings WHERE run_id = ?", (run_id,)
    ).fetchall()
    assert any(row[0] == "conflicting_explicit_property" for row in finding_rows)

    contract = build_review_contract(db, run_id)
    native = contract["native_dimension_comparison"]
    assert native["project_property_different_comparisons"] == 1
    assert native["project_property_pairs_admitted"] == 1
    assert native["project_property_engineering_gap"] is None
    categories = {f.get("category") for f in contract["findings"]}
    assert "conflicting_explicit_property" in categories
    db.conn.close()


def test_project_identity_integration_contract(tmp_path):
    specs = [
        {
            "name": "a.pdf",
            "number": "C50.001",
            "identifier": "C50.001",
            "project": PROJECT,
        },
        {
            "name": "b.pdf",
            "number": "C50.002",
            "identifier": "C50.002",
            "project": PROJECT,
        },
        {
            "name": "c.pdf",
            "number": "C50.003",
            "identifier": "C50.003",
            "project": OTHER_PROJECT,
        },
    ]
    db, cfg, run_id, _mapping = run_property_run(tmp_path, specs)
    cfg.native_dimension_comparison_enabled = True
    report = run_native_dimension_comparison(db, run_id, config=cfg)
    body = report.to_dict()

    assert body["project_property_identity_conflicts"] == 1
    assert body["project_property_engineering_gap"] == "project_property_identity_conflict"
    assert body["engineering_complete"] is False
    contract = build_review_contract(db, run_id)
    native = contract["native_dimension_comparison"]
    assert native["project_property_identity_conflicts"] == 1
    assert native["project_property_engineering_gap"] == "project_property_identity_conflict"
    categories = {f.get("category") for f in contract["findings"]}
    assert "conflicting_project_identity" in categories
    coverage = contract["analysis_coverage"]
    assert coverage["engineering_rules"] == "partial"
    assert any(
        "verkefnisnúmer" in str(text).lower()
        for text in (coverage.get("limitations") or [])
    )
    db.conn.close()


def test_adaptive_plan_selects_the_check_only_with_property_evidence(tmp_path):
    specs = [
        {
            "name": "a.pdf",
            "number": "C50.001",
            "identifier": "C50.001",
            "project": PROJECT,
            "levels": ["+41.000 TC10"],
            "cover": ["Súlur: 40 mm"],
        },
        {
            "name": "b.pdf",
            "number": "C50.002",
            "identifier": "C50.002",
            "project": PROJECT,
        },
    ]
    db, _cfg, run_id, _mapping = run_property_run(tmp_path, specs)
    plan = build_adaptive_plan(db, run_id)
    checks = {c["check_id"]: c for c in plan.selection["checks"]}
    property_check = checks["v1_project_property_consistency"]
    identity_check = checks["v1_project_identity_coherence"]
    assert property_check["eligible"] == 1
    assert property_check["not_applicable"] == 1
    assert identity_check["eligible"] == 2
    assert plan.selection["pages_with_explicit_property_evidence"] == 1
    db.conn.close()
