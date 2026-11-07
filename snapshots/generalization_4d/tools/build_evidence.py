"""Build the sanitized GENERALIZATION-4D semantic evidence record.

Reads the disposable G4D re-index output and the working database for the one
family that produced stage-E subjects. No drawing text, project name, client
name or drawing number is written; only the generic printed component
designation, hashes, page index, view key and geometry coordinates are kept.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

REPO = Path(r"C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða")
RAW = REPO / "snapshots" / "generalization_4d" / "raw-corpus-after.json"
WORK_DB = Path(
    r"C:\Users\goe\AppData\Local\Temp\kilo\generalization_4d\reindex"
    r"\case-USK24030047\bim_review.sqlite3"
)
OUT = REPO / "snapshots" / "generalization_4d" / "semantic-evidence.json"


def _round_list(values):
    if values is None:
        return None
    return [round(float(value), 3) for value in values]


def main() -> int:
    raw = json.loads(RAW.read_text(encoding="utf-8"))
    db = sqlite3.connect(WORK_DB)
    db.row_factory = sqlite3.Row
    page_map = {
        row["page_uid"]: dict(row)
        for row in db.execute(
            "SELECT rp.page_uid, rp.page_index, rf.sha256 AS source_file_sha256, "
            "rf.rel_path AS source_file_rel_path FROM run_pages rp "
            "JOIN run_files rf ON rf.run_file_id = rp.run_file_id"
        )
    }

    stage_e = []
    refusals = []
    for row in db.execute(
        "SELECT annotation_key, page_uid, printed_text, printed_value, orientation, "
        "status, view_key, boundary0, boundary1, span_pt, "
        "declared_scale_denominator, scale_error, termination_json, evidence_json "
        "FROM dimension_annotations ORDER BY page_uid, printed_value"
    ):
        evidence = json.loads(row["evidence_json"]) if row["evidence_json"] else {}
        subject = evidence.get("geometric_subject") or {}
        semantic = subject.get("semantic_subject")
        page = page_map.get(row["page_uid"], {})
        if isinstance(semantic, dict) and subject.get("stage") == "E":
            association = evidence.get("leader_component_association") or {}
            stage_e.append(
                {
                    "annotation_key": row["annotation_key"],
                    "source_file_sha256": page.get("source_file_sha256"),
                    "page_index": page.get("page_index"),
                    "view_key": row["view_key"],
                    "printed_value_mm": row["printed_value"],
                    "printed_text": row["printed_text"],
                    "drawn_span_pt": round(float(row["span_pt"]), 3),
                    "declared_scale_denominator": row["declared_scale_denominator"],
                    "scale_error": row["scale_error"],
                    "boundary_basis": (subject.get("geometric_subject") or {}).get(
                        "boundary_basis"
                    ),
                    "direction": semantic.get("direction"),
                    "raw_label": association.get("raw_label"),
                    "designation_kind": association.get("designation_kind"),
                    "semantic_category": semantic.get("category"),
                    "property": semantic.get("property"),
                    "identity_scope": semantic.get("identity_scope"),
                    "identity_key": semantic.get("identity_key"),
                    "subject_identifier": semantic.get("identifier"),
                    "value_independent": semantic.get("value_independent"),
                    "leader": association.get("leader"),
                    "label_bbox_stored_frame": _round_list(
                        association.get("mark_bbox")
                    ),
                    "component_footprint_stored_frame": _round_list(
                        association.get("footprint")
                    ),
                    "leader_end_gap_pt": association.get("distance_pt"),
                    "leader_tolerance_pt": association.get("tolerance_pt"),
                    "label_view_key": association.get("label_view_key"),
                    "stage": subject.get("stage"),
                    "admission": subject.get("admission"),
                    "comparison_admitted": subject.get("comparison_admitted"),
                    "cross_view_status": (
                        (subject.get("cross_view_correspondence") or {}).get("status")
                    ),
                }
            )
        refusal = evidence.get("leader_component_refusal")
        if isinstance(refusal, dict):
            refusals.append(
                {
                    "annotation_key": row["annotation_key"],
                    "source_file_sha256": page.get("source_file_sha256"),
                    "page_index": page.get("page_index"),
                    "printed_value_mm": row["printed_value"],
                    "status": subject.get("stage"),
                    "refusal_status": refusal.get("status"),
                    "marks": refusal.get("marks"),
                    "candidate_count": refusal.get("candidate_count"),
                    "footprint_stored_frame": _round_list(refusal.get("footprint")),
                    "reason": refusal.get("reason"),
                }
            )

    payload = {
        "schema_version": "1.0.0",
        "scope": (
            "GENERALIZATION-4D leader-connected component-designation evidence "
            "on the preserved generalization-1 real corpus"
        ),
        "recorded_at": "2026-11-07",
        "corpus": {
            "families_with_annotations": sum(
                1 for family in raw["families"] if family.get("annotations")
            ),
            "families_total": len(raw["families"]),
            "totals": raw["totals"],
            "wall_s": raw["wall_s"],
            "peak_tracemalloc_mb": raw["peak_tracemalloc_mb"],
            "per_family": [
                {
                    key: family.get(key)
                    for key in (
                        "case",
                        "pages",
                        "views",
                        "annotations",
                        "supported",
                        "ambiguous",
                        "observed",
                        "refused",
                        "comparisons",
                        "equal",
                        "different",
                        "findings",
                        "index_wall_s",
                        "detect_wall_s",
                        "stages",
                        "stage_d_audit",
                    )
                }
                for family in raw["families"]
                if family.get("annotations")
            ],
        },
        "versions": {
            "dimension_annotation": "2.12.0",
            "subject_binding": "1.1.0",
            "evidence_stage": "1.1.0",
            "index_rule": "2.9.8",
            "contract": "1.34.0",
            "schema": 18,
        },
        "stage_d_validation": {
            "baseline_g4c_stage_d_rows": 82,
            "g4d_stage_d_or_higher_rows": raw["totals"].get("stage_d_rows"),
            "g4d_stage_d_rows": raw["totals"].get("stage_D"),
            "g4d_stage_e_rows": raw["totals"].get("stage_E"),
            "source_consistent": raw["totals"].get("stage_d_source_consistent"),
            "baseline_anchor_mismatch_found": 6,
            "remaining_anchor_mismatch": raw["totals"].get("stage_d_anchor_mismatch"),
            "reconstruction_failed": raw["totals"].get("stage_d_reconstruction_failed"),
            "correction": (
                "termination selection now ranks an extension line by the "
                "distance of its own constant coordinate from the recorded "
                "boundary before the old centre/length tie-break. The six "
                "plumbing rows whose second termination was a long crossing "
                "line 2.8-2.9 pt away now use the short witness line at the "
                "boundary. The stage-D evidence layer also fails closed when "
                "the two termination anchors do not bound the recorded span."
            ),
            "manual_review": (
                "All 82 stage-D-or-higher rows were source-audited by "
                "reconstruction and anchor checks. The F.2/F.3 detail page, "
                "the B1 034 framing page, the plumbing plan overview and the "
                "F.3 crop were visually inspected. The remaining rows were not "
                "each visually reviewed, so they are not reported as manually "
                "verified."
            ),
        },
        "stage_e": {
            "admitted_rows": stage_e,
            "admitted_count": len(stage_e),
            "distinct_identity_keys": sorted(
                {row["identity_key"] for row in stage_e if row.get("identity_key")}
            ),
            "families": sorted(
                {
                    row["source_file_sha256"]
                    for row in stage_e
                    if row.get("source_file_sha256")
                }
            ),
            "positive_summary": (
                "Two dimensions (90 mm and 200 mm) of one steel detail's "
                "200 x 90 mm component are bound to the explicit printed "
                "designation 'Flatstál t=6mm' through a real native leader. "
                "The 90 mm and 200 mm readings are different extents of the "
                "same type-level component, with different engineering "
                "directions and different semantic identity keys."
            ),
        },
        "stage_e_refusals": {
            "rows": refusals,
            "count": len(refusals),
            "summary": (
                "The second detail (F.2) carries two different leader-connected "
                "designations (Flatstál t=6mm and RHS 70x70x4) reaching the same "
                "measured footprint. The rule refuses the nearest-wins choice "
                "and withholds stage E. The RHS leader in F.3 crosses the plate "
                "to the tube behind it; it is refused by the crossing check."
            ),
        },
        "stage_f": {
            "status": "not_established",
            "admitted_correspondences": 0,
            "new_comparisons": 0,
            "reason": (
                "No independent cross-view relationship is established for the "
                "admitted stage-E subject. The run persists no printed "
                "section/detail reference or view-reference relationship, and "
                "the other detail that carries the same material label is "
                "ambiguous and has different face dimensions. Equal values and "
                "shared labels were not treated as correspondence."
            ),
            "missing_evidence": [
                "a validated printed section/detail callout from a source view "
                "to the detail that carries the same component",
                "and a dimension of that same component in the source view, or "
                "a second independently admitted value-independent subject in "
                "the target view",
                "with compatible property type, direction and independent local "
                "scale authority",
            ],
        },
        "comparisons": {
            "new_comparisons": 0,
            "baseline_g4a_1445_equality_still_supported": True,
            "baseline_comparisons_total": raw["totals"].get("comparisons"),
            "baseline_equal": raw["totals"].get("equal"),
            "baseline_different": raw["totals"].get("different"),
            "findings": raw["totals"].get("findings"),
            "note": (
                "The single real-corpus comparison remains the G4A duplicate-"
                "submission 1445 mm equality. No stage-E subject was converted "
                "into a comparison."
            ),
        },
        "native_app": {
            "target": (
                "actual source Tauri/WebView2 app; the first session used the "
                "embedded custom-protocol bundle and the final DB verification "
                "used the source Vite dev frontend in the same Tauri window"
            ),
            "isolation": (
                "BIM_APP_ROOT and BIM_ENGINE_DATA_ROOT under "
                "%TEMP%\\kilo\\g4d-app; WEBVIEW2_USER_DATA_FOLDER isolated; "
                "the CDP target was the Tauri application window, not a "
                "user browser (embedded session: http://tauri.localhost/; "
                "final source-frontend session: http://127.0.0.1:1420/)"
            ),
            "verified": [
                "the project loaded from the isolated registry and showed the "
                "saved 20-page / 4-file run",
                "Results dimension evidence loaded 248 rows, 43 supported",
                "the 90 mm row opened with Sönnunarstig E, Skilgreint efni "
                "'COMPONENT:...:FLATSTÁLT=6MM (leader_bound_component_extent)' "
                "and Staða efnis 'Skilgreint'",
                "the final 90 mm evidence showed direction H (engineering "
                "direction) and identity key 0cb9f152969101f13e0606e8",
                "the semantic subject row showed Sýnartenging / Ekki staðfest "
                "(stage-F withholding is visible in Results)",
                "the 200 mm row opened with the same identifier and stage E; "
                "the two identity keys are distinct",
                "the marked PDF pane showed the recorded source file and page",
                "Results reported 0 comparisons and 0 findings for this family",
            ],
            "not_verified": [
                "installed/frozen GUI",
                "native Save As",
                "any provider, OCR or VLM path",
            ],
        },
        "verification": {
            "python_isolated_suite": {
                "files": 251,
                "passed": 3000,
                "skipped": 9,
                "failed": 3,
                "crashed_files": [],
                "timed_out_files": [],
                "seconds": 1231.6,
                "known_baseline_failures": [
                    "tests/test_detection.py: the pre-existing run_liveness.py socket audit failure",
                    "tests/test_real_drawing_verkis_regression.py: two pre-existing OCR title-block identity failures",
                ],
                "claim": (
                    "fresh-process per-file coverage only; this is not a "
                    "single-process full-suite pass and does not prove "
                    "long-lived native-process safety"
                ),
            },
            "rust": "173 unit + 3 integration tests passed, 1 ignored",
            "desktop": (
                "typecheck, 146/146 layout checks, analysis status, analysis "
                "copy and assistant context contracts passed"
            ),
            "packaging": (
                "workspace_paths, release_publish, qualification and toolchain "
                "guard scripts passed"
            ),
        },
        "limitations": [
            "The semantic interpretation is source-grounded and visually checked "
            "by the implementer, but it is not independently human-reviewed.",
            "The leader-connected label lies in the detail's parts-list area, so "
            "its own view membership is None; the native leader, not the label's "
            "view region, is the binding evidence.",
            "Only one real family produced stage-E subjects. The other families "
            "either have no stage-D span or no readable/leader-connected "
            "component designation.",
            "Stage F is withheld; no cross-view correspondence or comparison is "
            "claimed.",
            "The installed 0.9.5 application, MAIN data, the USB and the "
            "technical-drafter pilot are untouched.",
        ],
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {OUT}")
    print(f"stage E rows: {len(stage_e)}; refusals: {len(refusals)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
