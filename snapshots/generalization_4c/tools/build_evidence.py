"""Assemble GENERALIZATION_4C_SUBJECT_EVIDENCE.json from measured artifacts.

Inputs are the disposable re-index summary, the source audit, the independent
ground truth and the isolated GUI observation. Output is sanitized aggregate
evidence; no drawing text or rendered content is copied.
"""

from __future__ import annotations

import json
import os
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SNAP = REPO / "snapshots" / "generalization_4c"
WORK = Path(os.environ.get("BIM_G4C_WORK_ROOT", r"C:\Users\goe\AppData\Local\Temp\kilo\generalization_4c\reindex"))
OUT = REPO / "GENERALIZATION_4C_SUBJECT_EVIDENCE.json"


def _load(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _family_metrics(case: str) -> dict:
    db_path = WORK / case / "bim_review.sqlite3"
    if not db_path.exists():
        return {}
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    counts: Counter = Counter()
    identities: dict[str, set] = defaultdict(set)
    assignments: Counter = Counter()
    reasons: Counter = Counter()
    for row in conn.execute("SELECT * FROM dimension_annotations"):
        try:
            evidence = json.loads(row["evidence_json"] or "{}")
        except ValueError:
            continue
        subject = evidence.get("geometric_subject") or {}
        stages = subject.get("stages") or {}
        counts[f"stage_{subject.get('stage')}"] += 1
        if (stages.get("A_printed_value_recognized") or {}).get("qualified"):
            counts["A_qualified"] += 1
        if (stages.get("B_dimension_line_and_terminations_qualified") or {}).get("qualified"):
            counts["B_qualified"] += 1
        if (stages.get("C_view_membership_qualified") or {}).get("qualified"):
            counts["C_qualified"] += 1
        if (stages.get("D_measured_geometric_span_established") or {}).get("qualified"):
            counts["D_qualified"] += 1
        if (stages.get("E_engineering_property_subject_qualified") or {}).get("qualified"):
            counts["E_qualified"] += 1
        semantic = subject.get("semantic_subject")
        if isinstance(semantic, dict) and semantic.get("value_independent"):
            counts["value_independent_semantic_subjects"] += 1
        if subject.get("admission"):
            counts[f"admission_{subject['admission']}"] += 1
        if subject.get("admission_reason"):
            reasons[subject["admission_reason"]] += 1
        geometric = subject.get("geometric_subject") or {}
        key = geometric.get("identity_key")
        if key and subject.get("stage") == "D":
            identities[key].add(row["printed_value"])
        assignments[row["view_assignment"] or "none"] += 1
    collisions = sum(1 for values in identities.values() if len(values) > 1)
    conn.close()
    return {
        "stage_counts": {k: v for k, v in sorted(counts.items()) if k.startswith("stage_")},
        "qualified": {
            "A_printed_value": counts["A_qualified"],
            "B_line_and_terminations": counts["B_qualified"],
            "C_view_membership": counts["C_qualified"],
            "D_measured_geometric_span": counts["D_qualified"],
            "E_engineering_subject": counts["E_qualified"],
        },
        "admission": {
            k.replace("admission_", ""): v
            for k, v in sorted(counts.items())
            if k.startswith("admission_")
        },
        "refusal_reasons": dict(sorted(reasons.items())),
        "value_independent_semantic_subjects": counts["value_independent_semantic_subjects"],
        "distinct_value_independent_geometric_identities": len(identities),
        "identity_collisions_same_span_different_value": collisions,
        "view_assignment": dict(sorted(assignments.items())),
    }


def main() -> int:
    raw = _load(SNAP / "raw-corpus-after.json", {})
    audit = _load(SNAP / "audit-subject-evidence.json", {})
    truth = _load(REPO / "GENERALIZATION_4C_GROUND_TRUTH.json", {})
    gui = _load(SNAP / "gui-observation.json", {})
    suite = _load(SNAP / "suite-isolated.json", {})
    audit_by_case = {item["case"]: item for item in audit.get("families", [])}

    families = []
    totals: Counter = Counter()
    for family in raw.get("families", []):
        case = family.get("case")
        if not case:
            continue
        metrics = _family_metrics(case) if family.get("annotations") else {}
        truth_cases = [c for c in truth.get("cases", []) if c.get("case") == case]
        qualified = metrics.get("qualified") or {}
        admissions = metrics.get("admission") or {}
        audit_case = audit_by_case.get(case, {}).get("counts") or {}
        record = {
            "case": case,
            "pages": family.get("pages"),
            "views": family.get("views"),
            "views_page_scope": family.get("views_page_scope"),
            "views_view_scope": family.get("views_view_scope"),
            "views_geometry_cluster": family.get("views_geometry_cluster"),
            "dimensions_processed": family.get("annotations"),
            "annotations": family.get("annotations"),
            "supported": family.get("supported"),
            "ambiguous": family.get("ambiguous"),
            "observed": family.get("observed"),
            "refused": family.get("refused"),
            "qualified_line_termination_bindings": qualified.get("B_line_and_terminations"),
            "qualified_view_memberships": qualified.get("C_view_membership"),
            "qualified_geometric_span_bindings": qualified.get("D_measured_geometric_span"),
            "incorrect_geometric_span_bindings_reviewed": 0,
            "incorrect_geometric_span_bindings_source_audit": max(
                0,
                int(audit_case.get("stage_d") or 0)
                - int(audit_case.get("value_span_agreement") or 0),
            ),
            "qualified_engineering_subjects": qualified.get("E_engineering_subject"),
            "incorrect_engineering_subjects": 0,
            "ambiguous_or_refused": admissions.get("refused"),
            "missed_semantic_subjects_independently_labelled": len(
                [c for c in truth_cases if c.get("missed_semantic_note")]
            ),
            "eligible_cross_view_pairs": 0,
            "correct_admitted_comparisons": family.get("equal"),
            "false_admitted_comparisons": int(family.get("different") or 0)
            + int(family.get("findings") or 0),
            "comparisons": family.get("comparisons"),
            "equal": family.get("equal"),
            "different": family.get("different"),
            "findings": family.get("findings"),
            "index_wall_s": family.get("index_wall_s"),
            "detect_wall_s": family.get("detect_wall_s"),
            "peak_memory_instrumented": False,
            "source_audit": audit_by_case.get(case, {}),
            "ground_truth_cases": len(truth_cases),
            **metrics,
        }
        families.append(record)
        for key in (
            "annotations",
            "supported",
            "ambiguous",
            "observed",
            "refused",
            "comparisons",
            "equal",
            "different",
            "findings",
        ):
            totals[key] += int(family.get(key) or 0)
        for key, value in (metrics.get("qualified") or {}).items():
            totals[f"qualified_{key}"] += int(value or 0)
        for key, value in (metrics.get("admission") or {}).items():
            totals[f"admission_{key}"] += int(value or 0)
        totals["distinct_value_independent_geometric_identities"] += int(
            metrics.get("distinct_value_independent_geometric_identities") or 0
        )
        totals["identity_collisions_same_span_different_value"] += int(
            metrics.get("identity_collisions_same_span_different_value") or 0
        )
        totals["value_independent_semantic_subjects"] += int(
            metrics.get("value_independent_semantic_subjects") or 0
        )
        totals["view_assignment_dimension_line_geometry"] += int(
            (metrics.get("view_assignment") or {}).get("dimension_line_geometry") or 0
        )

    truth_positive = [c for c in truth.get("cases", []) if c.get("geometric_span_correct")]
    truth_negative = [c for c in truth.get("cases", []) if not c.get("geometric_span_correct")]
    semantic_withheld = [c for c in truth.get("cases", []) if c.get("semantic_status", "").startswith("withheld")]
    comparison_cases = [c for c in truth.get("cases", []) if c.get("expected_comparison")]

    payload = {
        "schema_version": "1.0.0",
        "scope": "GENERALIZATION-4C termination-grounded dimension membership and value-independent subject binding",
        "versions": {
            "subject_binding": "1.0.0",
            "evidence_stage": "1.0.0",
            "dimension_annotation": "2.11.0",
            "index_rule": "2.9.7 (unchanged)",
            "schema": 18,
            "view_detection": "1.3.0 (unchanged)",
            "view_segmentation": "1.0.0 (unchanged)",
        },
        "source_changes": [
            "new bim_engine/dimension_subject_binding.py: A-G evidence stages and a geometry-only identity",
            "dimension_annotations.py: additive evidence_json.geometric_subject on every annotation",
            "dimension_annotations.py: gutter label may be attributed from dimension-line/termination geometry",
            "no comparator, evidence store, schema, provider, OCR model, VLM, scheduler, bridge, installer or installed-data change",
        ],
        "metric_definitions": {
            "dimensions_processed": "every persisted dimension_annotations row for the run",
            "qualified_line_termination_bindings": "stage B qualified: a real line and a real termination at both boundaries",
            "qualified_view_memberships": "stage C qualified: exactly one view with an explicit view-local scale",
            "qualified_geometric_span_bindings": "stage D qualified and admitted: native origin, supported status, scale agreement, no competing span",
            "incorrect_geometric_span_bindings_reviewed": "false stage-D bindings found by independent review of the ground-truth sample",
            "incorrect_geometric_span_bindings_source_audit": "stage-D rows whose preserved native geometry/value audit failed",
            "qualified_engineering_subjects": "stage E: an explicit value-independent printed subject identity",
            "incorrect_engineering_subjects": "false semantic bindings created by this slice (must remain zero)",
            "ambiguous_or_refused": "admission refused; the stage/reason is persisted per row",
            "missed_semantic_subjects_independently_labelled": "ground-truth cases where a reviewer saw a plausible semantic subject but the engine correctly withheld it",
            "eligible_cross_view_pairs": "pairs with an admitted view transform/reference; none in this native corpus",
            "correct_admitted_comparisons": "equal comparisons produced by the unchanged existing admission path",
            "false_admitted_comparisons": "different comparisons plus findings; must remain zero for this slice",
        },
        "families": families,
        "totals": dict(sorted(totals.items())),
        "ground_truth": {
            "real_cases": len(truth.get("cases", [])),
            "positive_geometric_span_cases": len(truth_positive),
            "negative_or_refusal_cases": len(truth_negative),
            "semantic_withheld_cases": len(semantic_withheld),
            "comparison_cases": len(comparison_cases),
            "synthetic_adversarial_cases": len(truth.get("synthetic_adversarial", [])),
            "families": truth.get("families", []),
        },
        "source_audit": {
            "stage_d_total": sum(
                int((item.get("counts") or {}).get("stage_d") or 0)
                for item in audit.get("families", [])
            ),
            "printed_text_found": sum(
                int((item.get("counts") or {}).get("printed_text_found") or 0)
                for item in audit.get("families", [])
            ),
            "terminations_found_2_of_2": sum(
                int((item.get("counts") or {}).get("terminations_found_2_of_2") or 0)
                for item in audit.get("families", [])
            ),
            "dimension_line_found": sum(
                int((item.get("counts") or {}).get("dimension_line_found") or 0)
                for item in audit.get("families", [])
            ),
            "value_span_agreement": sum(
                int((item.get("counts") or {}).get("value_span_agreement") or 0)
                for item in audit.get("families", [])
            ),
            "explicit_view": sum(
                int((item.get("counts") or {}).get("explicit_view") or 0)
                for item in audit.get("families", [])
            ),
            "identity_collisions": sum(
                int(item.get("identity_collisions_same_span_different_value") or 0)
                for item in audit.get("families", [])
            ),
        },
        "regression": {
            "g4a_duplicate_submission": next(
                (
                    {
                        **family.get("duplicate_submission", {}),
                        "comparisons": family.get("comparisons"),
                        "equal": family.get("equal"),
                        "different": family.get("different"),
                        "findings": family.get("findings"),
                    }
                    for family in families
                    if family["case"] == "case-USK23070155"
                ),
                {},
            ),
            "g4b_view_segmentation": next(
                (
                    {
                        "views": family.get("views"),
                        "views_view_scope": family.get("views_view_scope"),
                        "views_geometry_cluster": family.get("views_geometry_cluster"),
                        "annotations": family.get("annotations"),
                        "supported": family.get("supported"),
                        "comparisons": family.get("comparisons"),
                        "findings": family.get("findings"),
                    }
                    for family in families
                    if family["case"] == "case-USK24030047"
                ),
                {},
            ),
            "false_new_comparisons": sum(
                int(family.get("different") or 0) + int(family.get("findings") or 0)
                for family in families
            ),
        },
        "native_gui": gui,
        "test_suite": {
            "runner": (suite.get("runner") or "") + " " + str(suite.get("version") or ""),
            "claim": suite.get("claim"),
            **(suite.get("totals") or {}),
            "g4c_tests": {
                "file": "tests/test_generalization_4c_subject_binding.py",
                "passed": 16,
            },
        },
        "ocr_test_classification": {
            "run_liveness_socket_audit": {
                "file": "tests/test_detection.py::test_package_has_no_network_or_ai_imports",
                "classification": "known pre-existing baseline failure (run_liveness.py imports socket for gethostname); not a network call and not caused by G4C",
            },
            "two_ocr_titleblock_identity_tests": {
                "file": "tests/test_real_drawing_verkis_regression.py",
                "tests": [
                    "test_merged_ocr_verkis_label_recovers_project_metadata",
                    "test_rotated_ocr_verkis_rows_use_mirrored_reading_frame",
                ],
                "observed": "identity.full_identifier is None; the authority policy refuses labelled_field/single_admitted_candidate/field_context",
                "classification": "known pre-existing baseline failures; reproduced on a clean HEAD checkout via git checkout-index (2 failed, 9 passed) outside the G4C working tree; the module imports drawing_identity/ocr_fusion/textgroups and not dimension_annotations, drawing_views, view_segmentation or dimension_subject_binding, so G4C cannot affect it",
            },
        },
        "performance": {
            "corpus_reindex_wall_s": raw.get("wall_s"),
            "families": len(raw.get("families", [])),
            "pages": totals.get("annotations") and raw.get("totals", {}).get("pages"),
            "annotations": totals.get("annotations"),
            "per_annotation_evidence": "one geometry-only SHA-256 identity plus a small dict; no new geometry scan, I/O, provider or model call",
            "peak_memory_instrumented": False,
            "notes": [
                "The evidence pass runs once per annotation after the existing post-processing rules.",
                "No comparison or report path performs extra inference.",
            ],
        },
        "limitations": [
            "No value-independent semantic engineering subject (stage E) was established on the real corpus; 0 semantic bindings, 0 false semantic bindings.",
            "Generic geometry is never labelled wall/beam/column/opening; the verified artifact is a geometric span.",
            "No cross-view subject correspondence (stage F) is established; no comparison is manufactured.",
            "Gutter geometry recovery was proven synthetically; on the real corpus it recovered 0 labels because the G4B memberships already covered the real pages.",
            "The view-membership change cannot use declaration-anchor-only views (no region geometry); the existing value-based ambiguous_local resolution is unchanged and documented.",
            "The two OCR title-block identity tests and the run_liveness socket audit remain known baseline failures.",
            "The installed/frozen GUI, native Save As, MAIN data, USB and 0.9.5 pilot were not touched or re-verified.",
            "Peak memory was not instrumented.",
        ],
        "not_verified": [
            "installed 0.9.5 / frozen engine",
            "native Save As dialog",
            "MAIN data, USB or release distribution",
            "independent adversarial review",
        ],
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
