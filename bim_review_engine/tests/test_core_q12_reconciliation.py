"""CORE-Q12R reconciliation and package-verifier adversarial tests.

These tests do not seed a conclusion into the package. They exercise the
production reconciliation function and the independent verifier against
synthetic packages where one invariant is deliberately broken.
"""

from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "snapshots" / "core_q12" / "tools"


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, TOOLS / filename)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


BUILDER = _load("q12_builder", "build_correspondence_package.py")
VERIFIER = _load("q12_verifier", "verify_correspondence_package.py")

CONFIRMED = "CORRESPONDENCE_CONFIRMED_BY_SUPPORTED_EVIDENCE"
CANDIDATE = "CORRESPONDENCE_CANDIDATE_REQUIRES_REVIEW"
AMBIGUOUS = "AMBIGUOUS_OR_COMPETING_GRID_SYSTEM"


def _authority() -> dict:
    return {
        "text_evidence_origin": "native",
        "titleblock_evidence_origin": "native",
        "ocr_only_titleblock_identity": False,
        "identity_agreement": "agree",
        "identity_ok": True,
        "identity_ambiguity_present": False,
        "identity_row_count": 1,
        "source_ok": True,
        "printed_identity_present": True,
        "printed_identity_problem": None,
        "discipline_valid": True,
        "discipline_problem": None,
        "field_origins": {
            "project_number": "native",
            "discipline": "native",
            "drawing_number": "native",
        },
        "project_value_count": 1,
        "project_ambiguous": False,
        "project_problem": None,
    }


def _page_record(
    sheet: str, authority: dict, *, prefix: str = "a"
) -> dict:
    return {
        "sheet": sheet,
        "source_sha256_prefix": prefix * 16,
        "source_ok": authority["source_ok"],
        "text_evidence_origin": authority["text_evidence_origin"],
        "titleblock_evidence_origin": authority["titleblock_evidence_origin"],
        "ocr_only_titleblock_identity": authority["ocr_only_titleblock_identity"],
        "identity_agreement": authority["identity_agreement"],
        "identity_ok": authority["identity_ok"],
        "identity_ambiguity_present": authority["identity_ambiguity_present"],
        "identity_row_count": authority["identity_row_count"],
        "discipline": "BURÐARVIRKI",
        "discipline_problem": authority["discipline_problem"],
        "field_origins": dict(authority["field_origins"]),
        "project_value_count": authority["project_value_count"],
        "project_ambiguous": authority["project_ambiguous"],
        "project_problem": authority["project_problem"],
        "printed_identity_present": authority["printed_identity_present"],
        "printed_identity_problem": authority["printed_identity_problem"],
    }


def _witnesses() -> dict:
    return {
        "version": "1.0.0",
        "normalization": (
            "project:norm_identifier_v1|discipline:uppercase_whitespace_v1|"
            "drawing_identity:norm_identifier_v1"
        ),
        "project": {"source": "w1", "target": "w1", "relationship": "w1"},
        "discipline": {"source": "w2", "target": "w2", "relationship": "w2"},
        "drawing_identity": {"source": "w3", "target": "w4"},
    }


def _system(
    classification: str = CONFIRMED,
    *,
    shared: tuple[str, ...] = ("A8", "A9", "A10"),
    page_wide: bool = False,
) -> dict:
    spans = []
    for left, right, value in zip(shared, shared[1:], (7380.0, 5820.0)):
        spans.append(
            {
                "axis_pair": [left, right],
                "printed_value": value,
                "source_printed_value": value,
                "target_printed_value": value,
                "source_scale_denominator": 100,
                "target_scale_denominator": 100,
                "source_grid_line_span_mm": value,
                "target_grid_line_span_mm": value,
                "spacing_relative_difference": 0.0,
                "source_grid_relative_error": 0.0,
                "target_grid_relative_error": 0.0,
                "source_grid_line_coordinates": [100.0, 200.0],
                "target_grid_line_coordinates": [300.0, 400.0],
            }
        )
    return {
        "source_page_uid": "p1",
        "target_page_uid": "p2",
        "source_sheet": "SHEET-001",
        "target_sheet": "SHEET-002",
        "system": {
            "orientation": "H",
            "edge": "top",
            "family_key": "L:A",
            "labels": list(shared),
            "measured_spans": [[left, right] for left, right in zip(shared, shared[1:])],
        },
        "classification": classification,
        "shared_axis_labels": list(shared) if not page_wide else [],
        "shared_span_count": len(spans) if not page_wide else 2,
        "matched_spans": spans if not page_wide else [],
        "source_authority": _authority(),
        "target_authority": _authority(),
        "equality_witnesses": _witnesses(),
        "expected_source_check": {
            "supplied": False,
            "source_expected": False,
            "target_expected": False,
            "source_matches": None,
            "target_matches": None,
        },
        "source_unresolved_observations": (
            [{"status": "ambiguous_axis_identity", "axis_pair": None}]
            if page_wide
            else []
        ),
        "target_unresolved_observations": [],
        "source_unresolved_page_wide": page_wide,
        "target_unresolved_page_wide": False,
        "printed_drawing_identifiers_distinct": True,
        "source_project_count": 1,
        "target_project_count": 1,
        "source_project_ambiguous": False,
        "target_project_ambiguous": False,
        "source_project_problem": None,
        "target_project_problem": None,
        "source_source_sha256_prefix": "a" * 16,
        "target_source_sha256_prefix": "b" * 16,
        "relationship": {
            "bases": ["shared_section_reference_context"],
            "shared_section_context": True,
            "shared_target_page_count": 1,
            "shared_target_set_witness": "s1",
            "shared_target_identifier_count": 1,
            "shared_target_identifier_set_witness": "s2",
            "comparison_count": 1,
            "project_count": 1,
            "discipline_count": 1,
            "details": [],
        },
        "independent_support": [
            "relationship:shared_section_reference_context",
            "independent page-scoped native grid classification: source",
            "independent page-scoped native grid classification: target",
        ],
        "consistency_gates": [
            "project/discipline agreement with the shared-section relationship",
            "native printed drawing identity and field authority",
        ],
        "conflicts": ["page-wide unresolved axis identity"] if page_wide else [],
        "limitations": [],
        "refusal_reasons": [],
        "supporting_reasons": ["synthetic verifier fixture"],
        "authority": "read_only_correspondence_not_admitted",
        "version": "1.2.0",
    }


def _q11_record(
    *,
    readiness: str = "READY_FOR_ENGINEER_SIGNOFF",
    axis_pair: tuple[str, ...] = ("A8", "A9"),
    printed_value: float = 7380.0,
) -> dict:
    return {
        "source_page": "SHEET-001",
        "target_page": "SHEET-002",
        "axis_pair": list(axis_pair),
        "printed_value": printed_value,
        "orientation": "H",
        "edge": "top",
        "source_axis_labels": [list(axis_pair)],
        "target_axis_labels": [list(axis_pair)],
        "source_grid_line_spans_mm": [printed_value],
        "target_grid_line_spans_mm": [printed_value],
        "source_unresolved_page_observations": [],
        "target_unresolved_page_observations": [],
        "shared_section_context": True,
        "inspection_evidence": {
            "relationship_basis": "shared_section_reference_context",
            "source_annotation_key": "a1",
            "target_annotation_key": "a2",
            "source_page_inspection": {
                "source_sha256_prefix": "a" * 16,
                "render_sha256": "r1",
            },
            "target_page_inspection": {
                "source_sha256_prefix": "b" * 16,
                "render_sha256": "r2",
            },
            "source_manual_reading": {
                "axis_pair": list(axis_pair),
                "value_mm": printed_value,
            },
            "target_manual_reading": {
                "axis_pair": list(axis_pair),
                "value_mm": printed_value,
            },
        },
        "readiness": readiness,
    }


def _recon_record(
    system: dict,
    *,
    readiness: str = "READY_FOR_ENGINEER_SIGNOFF",
    axis_pair: tuple[str, ...] = ("A8", "A9"),
    printed_value: float = 7380.0,
    contained: bool | None = None,
) -> dict:
    shared = set(system["shared_axis_labels"])
    if contained is None:
        contained = set(axis_pair) <= shared
    return {
        "source_page": "SHEET-001",
        "target_page": "SHEET-002",
        "axis_pair": list(axis_pair),
        "printed_value": printed_value,
        "orientation": "H",
        "edge": "top",
        "q11_readiness": readiness,
        "q12_classification": system["classification"],
        "q12_axis_pair_contained": contained,
        "q12_page_wide_ambiguity": bool(system.get("source_unresolved_page_wide")),
        "q12_system": dict(system["system"]),
        "q12_shared_axis_labels": list(system["shared_axis_labels"]),
        "q12_shared_span_count": system["shared_span_count"],
        "q12_conflicts": list(system["conflicts"]),
        "q12_limitations": [],
        "q12_refusal_reasons": [],
        "q12_supporting_reasons": [],
    }


def _package_fixture() -> tuple[dict, dict, dict, dict]:
    system = _system()
    q11_record = _q11_record()
    recon = _recon_record(system)
    labels = [f"{index:064x}" for index in range(1, 45)]
    source_digest = "0" * 32
    source_hash_digest = "1" * 64
    pages = {
        f"SHEET-{index:03d}": _page_record(
            f"SHEET-{index:03d}", _authority(), prefix="a"
        )
        for index in range(1, 45)
    }
    summary = {
        "version": "1.2.0",
        "authority": "read_only_correspondence_not_admitted",
        "systems_evaluated": 1,
        "page_pairs_evaluated": 1,
        "pages": 44,
        "by_classification": {CONFIRMED: 1},
        "page_pairs_by_classification": {CONFIRMED: 1},
        "confirmed_systems": 1,
        "confirmed_page_pairs": 1,
        "source": {
            "source_file_count": 44,
            "source_manifest_digest": source_digest,
            "source_hashes_sha256": source_hash_digest,
            "expected_source_set_supplied": False,
            "expected_source_set_digest": None,
            "source_set_agreement": None,
            "source_set_missing_count": None,
            "source_set_unexpected_count": None,
            "current_on_disk_source_verified": False,
            "source_freshness_scope": "internal_run_consistency_only",
        },
        "q11_reconciliation": {
            "q11_relationship_candidates": 1,
            "mapped": 1,
            "unmapped_count": 0,
            "counts": [
                {
                    "q11_readiness": "READY_FOR_ENGINEER_SIGNOFF",
                    "q12_classification": CONFIRMED,
                    "count": 1,
                }
            ],
        },
    }
    summary["source"]["source_hashes_sha256"] = VERIFIER._digest(
        "source-hashes", *sorted(labels)
    )
    package = {
        "summary": copy.deepcopy(summary),
        "pages": pages,
        "page_pairs": [
            {
                "source_sheet": "SHEET-001",
                "target_sheet": "SHEET-002",
                "classification": CONFIRMED,
                "system_count": 1,
                "classifications": {CONFIRMED: 1},
            }
        ],
        "systems": [system],
        "q11_reconciliation": {
            "q11_relationship_candidates": 1,
            "mapped": 1,
            "unmapped": [],
            "counts": copy.deepcopy(summary["q11_reconciliation"]["counts"]),
            "records": [recon],
        },
    }
    q11 = {
        "summary": {
            "source": {"source_manifest_digest": source_digest},
            "relationship_readiness": {"READY_FOR_ENGINEER_SIGNOFF": 1},
            "page_ambiguous_sheets": [],
        },
        "relationship_candidates": [q11_record],
    }
    q11_inputs = {"fresh": {"source_hashes": labels}}
    return package, summary, q11, q11_inputs


def _failures(package, summary, q11, q11_inputs, q11_summary=None) -> list[str]:
    return VERIFIER._verify(
        package, summary, q11, q11_inputs, q11_summary
    ).failures


def test_verifier_rejects_untruthful_independent_support() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    package["systems"][0]["independent_support"].append(
        "4 independently confirmed native grid spans"
    )
    failures = _failures(package, summary, q11, q11_inputs)
    assert any(
        "independent_support_allowed_categories" in item for item in failures
    )


def test_reconciliation_rejects_out_of_interval_axis_pair() -> None:
    system = _system(CANDIDATE, shared=("A10", "A11", "A12"))
    result = BUILDER._reconcile_q11(
        {"relationship_candidates": [_q11_record(axis_pair=("A8", "A9"))]},
        [system],
        {"p1": "SHEET-001", "p2": "SHEET-002"},
    )
    assert result["mapped"] == 0
    assert len(result["unmapped"]) == 1
    assert "contains the Q11 axis pair" in result["unmapped"][0]["reason"]


def test_reconciliation_accepts_contained_axis_pair() -> None:
    system = _system(CANDIDATE, shared=("A8", "A9", "A10"))
    result = BUILDER._reconcile_q11(
        {"relationship_candidates": [_q11_record(axis_pair=("A8", "A9"))]},
        [system],
        {"p1": "SHEET-001", "p2": "SHEET-002"},
    )
    assert result["mapped"] == 1
    assert result["records"][0]["q12_axis_pair_contained"] is True


def test_reconciliation_ambiguous_pair_needs_page_wide_q12_ambiguity() -> None:
    clean = _system(CANDIDATE, shared=("A8", "A9", "A10"))
    result = BUILDER._reconcile_q11(
        {
            "relationship_candidates": [
                _q11_record(readiness="AMBIGUOUS_OR_COMPETING_EVIDENCE")
            ]
        },
        [clean],
        {"p1": "SHEET-001", "p2": "SHEET-002"},
    )
    assert result["mapped"] == 0

    ambiguous = _system(AMBIGUOUS, shared=(), page_wide=True)
    result = BUILDER._reconcile_q11(
        {
            "relationship_candidates": [
                _q11_record(readiness="AMBIGUOUS_OR_COMPETING_EVIDENCE")
            ]
        },
        [ambiguous],
        {"p1": "SHEET-001", "p2": "SHEET-002"},
    )
    assert result["mapped"] == 1
    assert result["records"][0]["q12_axis_pair_contained"] is False
    assert result["records"][0]["q12_page_wide_ambiguity"] is True


def test_verifier_accepts_the_minimal_fixture() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    assert _failures(package, summary, q11, q11_inputs) == []


def test_verifier_rejects_fused_identity_authority() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    package["systems"][0]["source_authority"]["text_evidence_origin"] = "fused"
    failures = _failures(package, summary, q11, q11_inputs)
    assert any("source_native_authority" in item for item in failures)


def test_verifier_rejects_missing_project_value() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    package["systems"][0]["source_project_count"] = 0
    package["systems"][0]["source_authority"]["project_value_count"] = 0
    failures = _failures(package, summary, q11, q11_inputs)
    assert any("single_source_project" in item for item in failures)


def test_verifier_rejects_unresolved_observation() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    package["systems"][0]["source_unresolved_observations"] = [
        {"status": "ambiguous_axis_identity", "axis_pair": None}
    ]
    failures = _failures(package, summary, q11, q11_inputs)
    assert any("source_unresolved_empty" in item for item in failures)


def test_verifier_rejects_out_of_interval_reconciliation() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    package["q11_reconciliation"]["records"][0]["axis_pair"] = ["A1", "A2"]
    q11["relationship_candidates"][0]["axis_pair"] = ["A1", "A2"]
    failures = _failures(package, summary, q11, q11_inputs)
    assert any("axis_pair_contained_in_q12_interval" in item for item in failures)


def test_verifier_rejects_source_set_mismatch() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    source = package["summary"]["source"]
    source["expected_source_set_supplied"] = True
    source["expected_source_set_digest"] = VERIFIER._digest(
        "expected-source-set", *sorted(q11_inputs["fresh"]["source_hashes"])
    )
    source["source_set_agreement"] = False
    source["source_set_missing_count"] = 1
    source["source_set_unexpected_count"] = 0
    source["source_freshness_scope"] = "preserved_source_set_agreement_not_on_disk"
    failures = _failures(package, summary, q11, q11_inputs)
    assert "source_set_agreement" in failures


def test_verifier_rejects_page_source_prefix_mismatch() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    q11["pages"] = {"SHEET-001": {"source_sha256_prefix": "c" * 16}}
    failures = _failures(package, summary, q11, q11_inputs)
    assert "page_source_prefixes_match_q11" in failures


# --- CORE-Q12R2 mutation matrix ---------------------------------------------


def test_valid_artifact_passes_before_each_mutation() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    assert _failures(package, summary, q11, q11_inputs) == []


def test_verifier_rejects_incorrect_matched_axis_pair() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    package["systems"][0]["matched_spans"][0]["axis_pair"] = ["A8", "A10"]
    failures = _failures(package, summary, q11, q11_inputs)
    assert any("matched_axis_pairs_in_order" in item for item in failures)


def test_verifier_rejects_fabricated_printed_value() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    span = package["systems"][0]["matched_spans"][0]
    span["printed_value"] = 9999.0
    span["source_printed_value"] = 9999.0
    span["target_printed_value"] = 9999.0
    failures = _failures(package, summary, q11, q11_inputs)
    assert any("source_grid_error_recomputed" in item for item in failures)


def test_verifier_rejects_partial_printed_value_mismatch() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    package["systems"][0]["matched_spans"][0]["target_printed_value"] = 9999.0
    failures = _failures(package, summary, q11, q11_inputs)
    assert any(
        "declared_value_equals_source_and_target" in item for item in failures
    )


def test_verifier_rejects_altered_system_labels() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    package["systems"][0]["system"]["labels"] = ["A8", "A10"]
    failures = _failures(package, summary, q11, q11_inputs)
    assert any(
        "system_labels_contain_shared_interval" in item for item in failures
    )


def test_verifier_rejects_altered_system_family_key() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    package["systems"][0]["system"]["family_key"] = "L:Z"
    failures = _failures(package, summary, q11, q11_inputs)
    assert any(
        "system_family_key_consistent" in item for item in failures
    )


def test_verifier_rejects_false_reconciliation_readiness() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    package["q11_reconciliation"]["records"][0]["q11_readiness"] = (
        "REQUIRES_MORE_SOURCE_EVIDENCE"
    )
    failures = _failures(package, summary, q11, q11_inputs)
    assert any(
        "q11_reconciliation_records_match_source_readiness" in item
        for item in failures
    )


def test_verifier_rejects_modified_q11_source_readiness() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    q11["relationship_candidates"][0]["readiness"] = (
        "REQUIRES_MORE_SOURCE_EVIDENCE"
    )
    failures = _failures(package, summary, q11, q11_inputs)
    assert any(
        "q11_every_readiness_supported_by_record" in item for item in failures
    )
    assert any(
        "q11_source_summary_counts_consistent" in item for item in failures
    )


def test_verifier_rejects_standalone_summary_divergence() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    standalone = copy.deepcopy(summary)
    standalone["q11_reconciliation"]["counts"][0]["count"] = 2
    assert _failures(package, summary, q11, q11_inputs) == []
    failures_with_standalone = _failures(
        package, standalone, q11, q11_inputs
    )
    assert any(
        "embedded_summary_equals_standalone" in item
        for item in failures_with_standalone
    )
    assert any(
        "q11_reconciliation_counts_recomputed" in item
        for item in failures_with_standalone
    )


def test_verifier_rejects_inconsistent_embedded_summary_counts() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    package["summary"]["q11_reconciliation"]["counts"][0]["count"] = 2
    failures = _failures(package, summary, q11, q11_inputs)
    assert any(
        "embedded_summary_equals_standalone" in item for item in failures
    )
    assert any(
        "q11_reconciliation_counts_recomputed" in item for item in failures
    )


def test_verifier_rejects_missing_shared_target() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    relationship = package["systems"][0]["relationship"]
    relationship["shared_target_page_count"] = 0
    relationship["shared_target_set_witness"] = None
    relationship["shared_target_identifier_count"] = 0
    relationship["shared_target_identifier_set_witness"] = None
    failures = _failures(package, summary, q11, q11_inputs)
    assert any("shared_target_positive" in item for item in failures)
    assert any("shared_target_set_witness" in item for item in failures)
    assert any(
        "shared_target_identifier_count_positive" in item for item in failures
    )


def test_verifier_rejects_contradictory_printed_identity_presence() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    package["systems"][0]["source_authority"]["printed_identity_present"] = False
    failures = _failures(package, summary, q11, q11_inputs)
    assert any("source_native_authority" in item for item in failures)
    assert any(
        "source_page_authority_consistency" in item for item in failures
    )


def test_verifier_rejects_page_level_printed_identity_absence() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    package["pages"]["SHEET-001"]["printed_identity_present"] = False
    failures = _failures(package, summary, q11, q11_inputs)
    assert any(
        "source_page_authority_consistency" in item for item in failures
    )


def test_verifier_rejects_fused_page_origin_with_native_system_flag() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    package["pages"]["SHEET-001"]["field_origins"]["project_number"] = "fused"
    failures = _failures(package, summary, q11, q11_inputs)
    assert any(
        "source_page_authority_consistency" in item for item in failures
    )


def test_verifier_rejects_placeholder_discipline() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    package["systems"][0]["source_authority"]["discipline_valid"] = False
    package["systems"][0]["source_authority"]["discipline_problem"] = "placeholder"
    package["pages"]["SHEET-001"]["discipline_problem"] = "placeholder"
    failures = _failures(package, summary, q11, q11_inputs)
    assert any("source_native_authority" in item for item in failures)


def test_verifier_rejects_incorrect_project_equality_witness() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    package["systems"][0]["equality_witnesses"]["project"]["relationship"] = "other"
    failures = _failures(package, summary, q11, q11_inputs)
    assert any("project_equality_witness" in item for item in failures)


def test_verifier_rejects_incorrect_discipline_equality_witness() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    package["systems"][0]["equality_witnesses"]["discipline"]["target"] = "other"
    failures = _failures(package, summary, q11, q11_inputs)
    assert any("discipline_equality_witness" in item for item in failures)


def test_verifier_rejects_incorrect_drawing_identity_distinctness() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    package["systems"][0]["equality_witnesses"]["drawing_identity"]["target"] = "w3"
    failures = _failures(package, summary, q11, q11_inputs)
    assert any(
        "printed_identity_distinctness_truthful" in item for item in failures
    )


def test_verifier_rejects_missing_equality_witness_version() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    package["systems"][0]["equality_witnesses"]["version"] = "0.9.0"
    failures = _failures(package, summary, q11, q11_inputs)
    assert any("equality_witness_version" in item for item in failures)


def test_verifier_accepts_consistent_q11_standalone_summary() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    q11_summary = {
        "relationship_readiness": {"READY_FOR_ENGINEER_SIGNOFF": 1},
        "page_ambiguous_sheets": [],
    }
    assert _failures(package, summary, q11, q11_inputs, q11_summary) == []


def test_verifier_rejects_q11_standalone_summary_divergence() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    q11_summary = {
        "relationship_readiness": {
            "READY_FOR_ENGINEER_SIGNOFF": 2,
            "REQUIRES_MORE_SOURCE_EVIDENCE": 1,
        },
        "page_ambiguous_sheets": [],
    }
    failures = _failures(package, summary, q11, q11_inputs, q11_summary)
    assert any(
        "q11_standalone_summary_counts_consistent" in item for item in failures
    )


def test_verifier_rejects_contradictory_unmapped_count() -> None:
    package, summary, q11, q11_inputs = _package_fixture()
    package["summary"]["q11_reconciliation"]["unmapped_count"] = 1
    failures = _failures(package, summary, q11, q11_inputs)
    assert any(
        "q11_package_summary_unmapped_count" in item for item in failures
    )
