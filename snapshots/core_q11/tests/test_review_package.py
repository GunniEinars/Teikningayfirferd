"""CORE-Q11 regression tests for the read-only review package tools.

The tests exercise the readiness/provenance logic and the deterministic
reconciliation comparison. They do not touch the installed database, the
production classifier or any comparison/finding table.
"""

from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"


def _load(name: str):
    path = TOOLS / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"core_q11_{name}", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


build = _load("build_review_package")
reconcile = _load("reconcile_runs")


def _fixture():
    pages = {
        "SHEET-001": {"source_sha256_prefix": "aaaa"},
        "SHEET-002": {"source_sha256_prefix": "bbbb"},
    }
    relations = {
        "shared_section_context_group": {
            "SHEET-001": "SHARED-CONTEXT-01",
            "SHEET-002": "SHARED-CONTEXT-01",
        }
    }
    confirmed = {
        "SHEET-001": [
            {
                "sheet": "SHEET-001",
                "axis_pair": ["A1", "A2"],
                "printed_value": 1000.0,
                "orientation": "H",
                "edge": "top",
                "annotation_key": "src-annotation",
                "scale_denominator": 100,
                "role": "primary",
            }
        ],
        "SHEET-002": [
            {
                "sheet": "SHEET-002",
                "axis_pair": ["A2", "A1"],
                "printed_value": 1000.0,
                "orientation": "H",
                "edge": "top",
                "annotation_key": "tgt-annotation",
                "scale_denominator": 100,
                "role": "primary",
            }
        ],
    }
    inspection = {
        "version": "1.0.0",
        "not_engineer_approved": True,
        "inspection_method": "synthetic test render",
        "render": {"engine": "test", "dpi": 1},
        "pages": {
            "SHEET-001": {
                "source_sha256_prefix": "aaaa",
                "render_sha256": "render-src",
                "roi_pt": [0, 0, 10, 10],
                "manual_readings": [{"axis_pair": ["A1", "A2"], "value_mm": 1000}],
            },
            "SHEET-002": {
                "source_sha256_prefix": "bbbb",
                "render_sha256": "render-tgt",
                "roi_pt": [0, 0, 10, 10],
                "manual_readings": [{"axis_pair": ["A2", "A1"], "value_mm": 1000}],
            },
        },
        "inspected_relationships": [
            {
                "source_page": "SHEET-001",
                "target_page": "SHEET-002",
                "axis_pair": ["A1", "A2"],
                "orientation": "H",
                "edge": "top",
                "value_mm": 1000,
                "scale_denominator": 100,
                "source_annotation_key": "src-annotation",
                "target_annotation_key": "tgt-annotation",
                "relationship_basis": "shared_section_reference_context",
                "shared_context_group": "SHARED-CONTEXT-01",
            }
        ],
    }
    return pages, relations, confirmed, inspection


def _validated(inspection, pages, relations, confirmed):
    return build.validate_inspection_record(
        inspection,
        confirmed_by_sheet=confirmed,
        pages=pages,
        relations=relations,
    )


def _ready(valid_match, *, ambiguous_pages=None, unresolved_pairs=None, shared=True):
    pages, relations, confirmed, _ = _fixture()
    family = ("H", "top", ("A1", "A2"), 1000.0)
    return build.readiness_for_relationship(
        source="SHEET-001",
        target="SHEET-002",
        family=family,
        source_obs=confirmed["SHEET-001"],
        target_obs=confirmed["SHEET-002"],
        page_unresolved_pairs=unresolved_pairs or {},
        page_ambiguous_sheets=ambiguous_pages or set(),
        inspection_match=valid_match,
        shared_context=shared,
    )


def test_valid_inspection_is_ready():
    pages, relations, confirmed, inspection = _fixture()
    valid, errors = _validated(inspection, pages, relations, confirmed)
    assert errors == []
    key = ("SHEET-001", "SHEET-002", ("A1", "A2"), 1000.0, 100)
    assert key in valid
    readiness, missing = _ready(valid[key])
    assert readiness == build.READY
    assert missing


def test_stale_source_hash_fails_closed():
    pages, relations, confirmed, inspection = _fixture()
    changed = copy.deepcopy(inspection)
    changed["pages"]["SHEET-001"]["source_sha256_prefix"] = "stale"
    valid, errors = _validated(changed, pages, relations, confirmed)
    assert valid == {}
    assert any("source hash" in error for error in errors)


def test_changed_source_page_identity_fails_closed():
    pages, relations, confirmed, inspection = _fixture()
    changed = copy.deepcopy(inspection)
    changed["pages"]["SHEET-002"]["source_sha256_prefix"] = "other"
    valid, errors = _validated(changed, pages, relations, confirmed)
    assert valid == {}
    assert any("target source hash" in error for error in errors)


def test_missing_annotation_identity_fails_closed():
    pages, relations, confirmed, inspection = _fixture()
    changed = copy.deepcopy(inspection)
    changed["inspected_relationships"][0]["source_annotation_key"] = "unknown"
    valid, errors = _validated(changed, pages, relations, confirmed)
    assert valid == {}
    assert any("source annotation key" in error for error in errors)


def test_missing_render_hash_fails_closed():
    pages, relations, confirmed, inspection = _fixture()
    changed = copy.deepcopy(inspection)
    del changed["pages"]["SHEET-001"]["render_sha256"]
    valid, errors = _validated(changed, pages, relations, confirmed)
    assert valid == {}
    assert any("render hash" in error for error in errors)


def test_missing_roi_fails_closed():
    pages, relations, confirmed, inspection = _fixture()
    changed = copy.deepcopy(inspection)
    del changed["pages"]["SHEET-001"]["roi_pt"]
    valid, errors = _validated(changed, pages, relations, confirmed)
    assert valid == {}
    assert any("ROI" in error for error in errors)


def test_inspection_must_deny_engineer_approval():
    pages, relations, confirmed, inspection = _fixture()
    changed = copy.deepcopy(inspection)
    changed["not_engineer_approved"] = False
    valid, errors = _validated(changed, pages, relations, confirmed)
    assert valid == {}
    assert any("engineer approval" in error for error in errors)


def test_missing_manual_reading_fails_closed():
    pages, relations, confirmed, inspection = _fixture()
    changed = copy.deepcopy(inspection)
    changed["pages"]["SHEET-001"]["manual_readings"] = []
    valid, errors = _validated(changed, pages, relations, confirmed)
    assert valid == {}
    assert any("manual reading" in error for error in errors)


def test_scale_mismatch_fails_closed():
    pages, relations, confirmed, inspection = _fixture()
    changed = copy.deepcopy(inspection)
    changed["inspected_relationships"][0]["scale_denominator"] = 50
    valid, errors = _validated(changed, pages, relations, confirmed)
    assert valid == {}
    assert any("scale" in error for error in errors)


def test_conflicting_manual_value_fails_closed():
    pages, relations, confirmed, inspection = _fixture()
    changed = copy.deepcopy(inspection)
    changed["pages"]["SHEET-001"]["manual_readings"][0]["value_mm"] = 1001
    valid, errors = _validated(changed, pages, relations, confirmed)
    assert valid == {}
    assert any("manual reading" in error for error in errors)


def test_missing_shared_context_fails_closed():
    pages, relations, confirmed, inspection = _fixture()
    relations = {"shared_section_context_group": {}}
    valid, errors = _validated(inspection, pages, relations, confirmed)
    assert valid == {}
    assert any("shared-context" in error for error in errors)


def test_unresolved_axis_identity_without_pair_blocks_page():
    refusals = [
        {
            "status": "ambiguous_axis_identity",
            "sheet": "SHEET-001",
            "orientation": "H",
            "edge": "top",
            "axis_pair": None,
            "printed_value": None,
            "scale_denominator": None,
            "reason": "two labels compete",
            "annotation_key": "ambiguous",
            "view_key": "view",
        }
    ]
    exact, page_wide, observations = build._unresolved_state(refusals)
    assert exact == {}
    assert page_wide == {"SHEET-001"}
    assert observations["SHEET-001"]
    pages, relations, confirmed, inspection = _fixture()
    valid, _ = _validated(inspection, pages, relations, confirmed)
    key = ("SHEET-001", "SHEET-002", ("A1", "A2"), 1000.0, 100)
    readiness, missing = _ready(
        valid[key], ambiguous_pages=page_wide
    )
    assert readiness == build.AMBIGUOUS
    assert any("axis-identity" in reason for reason in missing)


def test_unresolved_exact_pair_blocks_only_that_pair():
    refusals = [
        {
            "status": "insufficient_scale_evidence",
            "sheet": "SHEET-001",
            "orientation": "H",
            "edge": "top",
            "axis_pair": ["A1", "A2"],
            "printed_value": 1000.0,
            "scale_denominator": 100,
            "reason": "scale disagreement",
            "annotation_key": "ambiguous",
            "view_key": "view",
        }
    ]
    exact, page_wide, _ = build._unresolved_state(refusals)
    pair_key = ("H", "top", ("A1", "A2"))
    assert pair_key in exact["SHEET-001"]
    assert page_wide == set()
    pages, relations, confirmed, inspection = _fixture()
    valid, _ = _validated(inspection, pages, relations, confirmed)
    key = ("SHEET-001", "SHEET-002", ("A1", "A2"), 1000.0, 100)
    readiness, _ = _ready(valid[key], unresolved_pairs=exact)
    assert readiness == build.AMBIGUOUS


def test_no_inspection_never_becomes_ready():
    pages, relations, confirmed, inspection = _fixture()
    readiness, missing = _ready(None)
    assert readiness == build.MORE
    assert any("inspection" in reason for reason in missing)


def test_conflicting_relationship_values_are_ambiguous():
    pages, relations, confirmed, inspection = _fixture()
    valid, _ = _validated(inspection, pages, relations, confirmed)
    key = ("SHEET-001", "SHEET-002", ("A1", "A2"), 1000.0, 100)
    target = [dict(item) for item in confirmed["SHEET-002"]]
    target[0]["printed_value"] = 1001.0
    readiness, missing = build.readiness_for_relationship(
        source="SHEET-001",
        target="SHEET-002",
        family=("H", "top", ("A1", "A2"), 1000.0),
        source_obs=confirmed["SHEET-001"],
        target_obs=target,
        page_unresolved_pairs={},
        page_ambiguous_sheets=set(),
        inspection_match=valid[key],
        shared_context=True,
    )
    assert readiness == build.AMBIGUOUS
    assert any("agree" in reason for reason in missing)


def test_inspection_without_shared_context_is_not_ready():
    pages, relations, confirmed, inspection = _fixture()
    valid, _ = _validated(inspection, pages, relations, confirmed)
    key = ("SHEET-001", "SHEET-002", ("A1", "A2"), 1000.0, 100)
    readiness, missing = _ready(valid[key], shared=False)
    assert readiness == build.MORE
    assert any("shared-context" in reason for reason in missing)


def test_reconciliation_reproduces_and_detects_a_change():
    rows = [["SHEET-001", "grid_axis_span_confirmed", ["A1", "A2"], 1000.0]]
    preserved = {"run_id": "p", "rows": rows, "source_hashes": ["a", "b"]}
    fresh = {"run_id": "f", "rows": copy.deepcopy(rows), "source_hashes": ["a", "b"]}
    result = reconcile._compare(preserved, fresh)
    assert result["row_level_identical"] is True
    assert result["rows_compared"] == 1
    assert result["source_hash_set_equal"] is True

    changed = copy.deepcopy(fresh)
    changed["rows"][0][3] = 1001.0
    result = reconcile._compare(preserved, changed)
    assert result["row_level_identical"] is False
    assert result["only_preserved"] == 1
    assert result["only_fresh"] == 1
