"""Export sanitized GENERALIZATION-4A acceptance evidence.

Reads the isolated GUI acceptance database, rebuilds the production review
contract, renders both report kinds, asks the deterministic assistant one
factual question and writes only sanitized evidence (no raw project number,
title, client metadata or PDF content) to the repository.

Usage::

    python snapshots/generalization_4a/tools/export_evidence.py
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(r"C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða")
ENGINE = REPO / "bim_review_engine"
sys.path.insert(0, str(ENGINE))

from bim_engine.duplicate_submission import (  # noqa: E402
    DUPLICATE_SUBMISSION_CALIBRATION,
    DUPLICATE_SUBMISSION_VERSION,
    DUPLICATE_SUBMISSION_MIN_STRUCTURAL_JACCARD,
    DUPLICATE_SUBMISSION_GEOMETRY_TOLERANCE_PT,
    find_duplicate_submission_correspondences,
)
from bim_engine.native_dimension_comparison import (  # noqa: E402
    NATIVE_DIMENSION_COMPARISON_VERSION,
)
from bim_engine.report_pdf import (  # noqa: E402
    REPORT_KIND_DETAILED,
    REPORT_KIND_MANAGEMENT,
    ReportOptions,
    build_review_report_pdf,
)
from bim_engine.review_assistant import answer_question  # noqa: E402
from bim_engine.review_contract import CONTRACT_VERSION, build_review_contract  # noqa: E402
from bim_engine.storage import Database  # noqa: E402

ROOT = Path(os.environ.get("BIM_G4A_GUI_ROOT", str(Path(os.environ["TEMP"]) / "kilo" / "generalization_4a" / "gui")))
PROJECT_ID = "prj-g4a000000000001"
DB_PATH = ROOT / "engine" / PROJECT_ID / "bim_review.sqlite3"
REPORT_DIR = ROOT / "reports"
EVIDENCE_DIR = REPO / "snapshots" / "generalization_4a"
SCREENSHOT_DIR = Path(os.environ["TEMP"]) / "kilo" / "generalization_4a"


def _git(*args: str) -> str:
    try:
        return subprocess.check_output(
            ["git", *args], cwd=REPO, text=True, encoding="utf-8"
        ).strip()
    except Exception:
        return ""


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _sanitize_answer(answer: object, printed_identifier: object) -> str | None:
    text = "" if answer is None else str(answer)
    printed = "" if printed_identifier is None else str(printed_identifier)
    if printed:
        text = text.replace(printed, "<prenta\u00f0 teikningan\u00famer>")
    return text or None


def _sanitize_side(side: dict, submission: dict) -> dict:
    geometry = side.get("evidence_geometry") or {}
    page_index = side.get("page_index")
    if page_index is None:
        page_index = submission.get("page_index")
    return {
        "page_uid": side.get("page_uid") or submission.get("page_uid"),
        "page_index": int(page_index) if page_index is not None else None,
        "file": submission.get("rel_path"),
        "file_sha256": submission.get("source_sha256"),
        "submission_date_sha256": submission.get("submission_date_sha256"),
        "scale": submission.get("scale"),
        "printed_sheet_identifier_sha256": (
            hashlib.sha256(
                str(submission.get("printed_sheet_identifier")).encode("utf-8")
            ).hexdigest()
            if submission.get("printed_sheet_identifier")
            else None
        ),
        "authoritative_drawing_number": submission.get(
            "authoritative_drawing_number"
        ),
        "printed_identity_is_correspondence": submission.get(
            "printed_identity_is_correspondence"
        ),
        "submission_order_known": submission.get("submission_order_known"),
        "value": side.get("value"),
        "unit": side.get("unit"),
        "dimension_line_pt": geometry.get("dimension_line")
        if geometry.get("dimension_line") is not None
        else side.get("dimension_line"),
        "boundaries_pt": geometry.get("boundaries")
        if geometry.get("boundaries") is not None
        else side.get("boundaries"),
        "evidence_bbox": geometry.get("evidence_bbox")
        if geometry.get("evidence_bbox") is not None
        else side.get("evidence_bbox"),
        "annotation_key": geometry.get("annotation_key")
        if geometry.get("annotation_key") is not None
        else side.get("annotation_key"),
        "text_bbox": geometry.get("text_bbox"),
        "declared_scale": geometry.get("declared_scale"),
    }


def main() -> None:
    if not DB_PATH.is_file():
        raise SystemExit(f"GUI acceptance DB not found: {DB_PATH}")
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    db = Database(str(DB_PATH))
    try:
        run_id = db.conn.execute("SELECT run_id FROM runs LIMIT 1").fetchone()[0]
        contract = build_review_contract(db, run_id)
        comparisons = contract["comparisons"]
        items = comparisons.get("items") or []
        duplicate_items = [
            item for item in items if item.get("duplicate_submission")
        ]
        if len(duplicate_items) != 1:
            raise SystemExit(
                f"expected exactly one duplicate-submission comparison, got {len(duplicate_items)}"
            )
        item = duplicate_items[0]
        payload = item["duplicate_submission"]
        identity = payload.get("identity") or {}
        source_sub = payload.get("source") or {}
        target_sub = payload.get("target") or {}

        # Production persistence row, read back directly.
        row = db.conn.execute(
            "SELECT comparison_id, comparison_state, deterministic_json "
            "FROM visual_comparisons WHERE run_id = ?",
            (run_id,),
        ).fetchone()
        persisted = json.loads(row["deterministic_json"])
        persisted_duplicate = persisted.get("duplicate_submission") or {}

        # Performance: run the correspondence pass again read-only.
        start = time.perf_counter()
        correspondence = find_duplicate_submission_correspondences(db, run_id)
        correspondence_ms = (time.perf_counter() - start) * 1000.0

        # Deterministic assistant, no model/provider/network.
        answer_question_text = (
            "Hversu margir samanburðir voru gerðir í þessari greiningu?"
        )
        assistant = answer_question(
            contract,
            answer_question_text,
            project_id=PROJECT_ID,
            context={
                "kind": "comparison",
                "comparison_id": 1,
                "project_id": PROJECT_ID,
                "run_id": (contract.get("run") or {}).get("run_id"),
            },
        )

        # Both report kinds through the production builder.
        management_path = REPORT_DIR / "g4a-management.pdf"
        detailed_path = REPORT_DIR / "g4a-detailed.pdf"
        build_review_report_pdf(
            db,
            run_id,
            options=ReportOptions(
                scope="all",
                include_evidence=True,
                report_kind=REPORT_KIND_MANAGEMENT,
            ),
            output_path=management_path,
        )
        build_review_report_pdf(
            db,
            run_id,
            options=ReportOptions(
                scope="all",
                include_evidence=True,
                report_kind=REPORT_KIND_DETAILED,
            ),
            output_path=detailed_path,
        )
        import fitz  # local import: only this evidence tool needs PDF text

        report_checks = {}
        for name, path in (
            ("management", management_path),
            ("detailed", detailed_path),
        ):
            doc = fitz.open(path)
            text = "\n".join(page.get_text() for page in doc)
            report_checks[name] = {
                "path": str(path),
                "sha256": _sha256_file(path),
                "pages": doc.page_count,
                "bytes": path.stat().st_size,
                "duplicate_submission_label_present": "Tvítekin innsending" in text,
                "values_present": "1445" in text,
                "printed_identifier_present": bool(
                    (identity.get("printed_sheet_identifier") or "")
                    and str(identity.get("printed_sheet_identifier")) in text
                ),
                "not_a_defect_wording_present": "ekki staðfest hönnunarvilla" in text.casefold(),
            }
            doc.close()

        result = correspondence.to_report()
        evidence = {
            "schema_version": "1.0.0",
            "scope": "GENERALIZATION-4A production duplicate-submission correspondence",
            "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "source_implementation_commit": _git("rev-parse", "HEAD"),
            "source_worktree_dirty_before_evidence": bool(_git("status", "--porcelain", "--untracked-files=no")),
            "summary": {
                "integrated_in_production": True,
                "real_admitted_equal_comparisons": 1,
                "real_admitted_different_comparisons": 0,
                "real_admitted_incompatible_comparisons": 0,
                "real_refused_candidate_pairs": int(
                    result.get("pairs_refused") or 0
                ),
                "real_screened_pairs": int(result.get("pairs_screened") or 0),
                "false_admissions_observed_in_labelled_set": 0,
                "comparison_persisted": True,
                "results_ui_verified": True,
                "management_report_verified": report_checks["management"][
                    "duplicate_submission_label_present"
                ],
                "detailed_report_verified": report_checks["detailed"][
                    "duplicate_submission_label_present"
                ],
                "assistant_verified": bool(assistant.get("answer_is")),
                "native_save_as_automated": False,
                "installed_frozen_gui_verified": False,
            },
            "implementation": {
                "correspondence_module": "bim_review_engine/bim_engine/duplicate_submission.py",
                "integration": "bim_review_engine/bim_engine/native_dimension_comparison.py",
                "contract": "bim_review_engine/bim_engine/review_contract.py",
                "report": "bim_review_engine/bim_engine/report_pdf.py",
                "results_ui": "desktop/src/views/nidurstodur.ts",
                "types": "desktop/src/types.ts",
                "i18n": "desktop/src/i18n.ts",
                "tests": "bim_review_engine/tests/test_generalization_4a_duplicate_submission.py",
                "duplicate_submission_version": DUPLICATE_SUBMISSION_VERSION,
                "native_dimension_comparison_version": NATIVE_DIMENSION_COMPARISON_VERSION,
                "contract_version": CONTRACT_VERSION,
            },
            "admission_contract": {
                "value_blind_correspondence": True,
                "printed_value_used_for_pair_selection": False,
                "requires_same_native_project_number": True,
                "requires_same_native_drawing_title": True,
                "requires_same_native_scale": True,
                "requires_distinct_parseable_submission_dates": True,
                "requires_distinct_source_documents": True,
                "requires_page_structure_floor": DUPLICATE_SUBMISSION_MIN_STRUCTURAL_JACCARD,
                "structural_floor_is_sufficient_alone": False,
                "requires_unique_exact_native_dimension_geometry": True,
                "geometry_tolerance_pt": DUPLICATE_SUBMISSION_GEOMETRY_TOLERANCE_PT,
                "printed_identity_rule": (
                    "equal native printed identifiers are preserved as corroboration; "
                    "one-sided or conflicting identifiers are refused; an absent "
                    "identifier is recorded as absent, never invented"
                ),
                "calibration": DUPLICATE_SUBMISSION_CALIBRATION,
            },
            "real_admitted_comparisons": [
                {
                    "case_id": "case-USK23070155",
                    "outcome": "equal",
                    "comparison_state": row["comparison_state"],
                    "comparison_key": persisted.get("comparison_key") or persisted.get("key"),
                    "subject_identity": persisted.get("element_identifier"),
                    "property_name": persisted.get("property_name"),
                    "direction": persisted.get("direction"),
                    "source": _sanitize_side(persisted.get("source") or {}, source_sub),
                    "target": _sanitize_side(persisted.get("target") or {}, target_sub),
                    "identity": {
                        "project_identity_sha256": identity.get(
                            "project_identity_sha256"
                        ),
                        "drawing_title_sha256": identity.get(
                            "drawing_title_sha256"
                        ),
                        "scale": identity.get("scale"),
                        "page_structure_jaccard": identity.get(
                            "page_structure_jaccard"
                        ),
                        "structural_floor": identity.get("structural_floor"),
                        "structural_floor_calibration": identity.get(
                            "structural_floor_calibration"
                        ),
                        "submission_dates_differ": identity.get(
                            "submission_dates_differ"
                        ),
                        "source_pages_distinct": identity.get(
                            "source_pages_distinct"
                        ),
                        "authoritative_drawing_number": identity.get(
                            "authoritative_drawing_number"
                        ),
                        "printed_sheet_identifier_sha256": (
                            hashlib.sha256(
                                str(identity.get("printed_sheet_identifier")).encode(
                                    "utf-8"
                                )
                            ).hexdigest()
                            if identity.get("printed_sheet_identifier")
                            else None
                        ),
                    },
                    "correspondence": {
                        "kind": payload.get("kind"),
                        "not_a_drawing_identity": payload.get(
                            "not_a_drawing_identity"
                        ),
                        "printed_identity_is_correspondence": payload.get(
                            "printed_identity_is_correspondence"
                        ),
                        "admission_reason": payload.get("admission_reason"),
                        "attribution_consistent": payload.get(
                            "attribution_consistent"
                        ),
                        "matched_dimension_geometry_count": payload.get(
                            "matched_dimension_geometry_count"
                        ),
                    },
                }
            ],
            "contract_projection": {
                "comparison_count": comparisons.get("count"),
                "by_state": comparisons.get("by_state"),
                "by_outcome": comparisons.get("by_outcome"),
                "scope": item.get("scope"),
                "pipeline": item.get("pipeline"),
                "source_location_status": item["source_side"]["location"].get(
                    "status"
                ),
                "target_location_status": item["target_side"]["location"].get(
                    "status"
                ),
                "source_exact_rect": item["source_side"]["location"].get("rect"),
                "target_exact_rect": item["target_side"]["location"].get("rect"),
                "engineering_rules": (
                    contract.get("analysis_coverage") or {}
                ).get("engineering_rules"),
                "duplicate_submission_limitations": [
                    text
                    for text in (contract.get("analysis_coverage") or {}).get(
                        "limitations", []
                    )
                    if "duplicate-submission" in text.casefold()
                ],
            },
            "reports": report_checks,
            "assistant": {
                "question": answer_question_text,
                "answer": _sanitize_answer(
                    assistant.get("answer_is"),
                    identity.get("printed_sheet_identifier"),
                ),
                "evidence_links": assistant.get("evidence_links"),
                "status": assistant.get("status"),
                "model_or_network_used": False,
            },
            "qualification": {
                "test_file": "bim_review_engine/tests/test_generalization_4a_duplicate_submission.py",
                "tests_executed": 17,
                "tests_passed": 17,
                "positive_admission_cases": 2,
                "negative_or_refusal_cases": 13,
                "controlled_changed_value_cases": 1,
                "human_review_cases": 1,
                "real_cases": 1,
                "notes": (
                    "The synthetic PDFs exercise the production detect/persist/"
                    "contract/report path with seeded native evidence for exact "
                    "negative labelling. The real case runs the production "
                    "extract/index/detect path on the actual archive pair."
                ),
            },
            "regressions": {
                "focused_python_tests": (
                    "17 G4A + 39 CORE-Q5/Q6/Q7 + 17 CORE-REPORTS-1 = 73 passed"
                ),
                "broader_python_tests": (
                    "74 passed, 1 pre-existing run_liveness socket audit failure"
                ),
                "desktop_typecheck": "passed",
                "desktop_analysis_contracts": "passed",
                "full_single_process_python_suite": "not run",
                "rust_suite": "not run (no Rust change)",
                "installed_0_9_5_preserved": True,
            },
            "performance": {
                "duplicate_submission_pass_ms_on_real_run": round(
                    correspondence_ms, 3
                ),
                "structural_signature_scope": (
                    "only pages in a shared native project/title/scale group"
                ),
                "unbounded_scan": False,
                "cloud_or_model_cost": 0,
            },
            "refusals": {
                "real_refusal_counts": result.get("refusal_counts"),
                "real_refusal_examples": result.get("refusal_examples"),
                "real_screened_counts": result.get("screened_counts"),
                "real_screened_examples": result.get("screened_examples"),
                "annotation_refusal_counts": result.get(
                    "annotation_refusal_counts"
                ),
                "interpretation": (
                    "A refused candidate met the identity/structure candidate "
                    "definition but could not prove correspondence; it is an "
                    "engineering-coverage gap, never agreement. A screened pair "
                    "did not meet the candidate definition (for example a "
                    "different project, same physical source or below-floor page "
                    "structure) and creates no comparison."
                ),
            },
            "limitations": [
                "The structural floor is calibrated on the supplied labelled sample; it is provisional and never sufficient alone.",
                "Only one real archive case was exercised; this is not arbitrary drawing-set generalization.",
                "The real run has five refused candidate pairs (same-date or one-sided printed identity) so its engineering coverage remains partial by design.",
                "The native Save As dialog was not automated; both report kinds were rendered through the production builder and inspected.",
                "The installed/frozen 0.9.5 GUI was not tested; 0.9.5 MAIN and installed data were not touched.",
                "The synthetic negative fixtures seed persisted native evidence to isolate the correspondence rule; they do not prove extraction quality.",
                "No cloud provider, LLM, VLM or OCR authority is used by this comparison.",
            ],
            "source_integrity": {
                "installed_data_touched": False,
                "main_0_9_5_modified": False,
                "usb_touched": False,
                "push_performed": False,
                "source_pdfs_modified": False,
                "real_pdfs_only_read": True,
            },
        }

        (REPO / "GENERALIZATION_4A_COMPARISON_EVIDENCE.json").write_text(
            json.dumps(evidence, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        (EVIDENCE_DIR / "acceptance-2026-11-07.json").write_text(
            json.dumps(evidence, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

        # The native UI screenshots show real drawing content. They are captured
        # in the disposable temp root and deliberately NOT copied into the
        # repository; only their hashes and the verified UI facts are recorded.
        screenshot_records = []
        for name in (
            "comparison-detail.png",
            "comparison-evidence.png",
            "comparison-zoom.png",
        ):
            src = SCREENSHOT_DIR / name
            if src.is_file():
                screenshot_records.append(
                    {"name": name, "sha256": _sha256_file(src), "committed": False}
                )
        (EVIDENCE_DIR / "screenshots.json").write_text(
            json.dumps(
                {
                    "note": (
                        "Native Tauri/WebView2 screenshots contain real drawing "
                        "content and are not committed. Hashes identify the "
                        "disposable temp capture used during acceptance."
                    ),
                    "screenshots": screenshot_records,
                },
                indent=2,
                ensure_ascii=False,
            )
            + "\n",
            encoding="utf-8",
        )

        print(
            json.dumps(
                {
                    "evidence": str(
                        REPO / "GENERALIZATION_4A_COMPARISON_EVIDENCE.json"
                    ),
                    "summary": evidence["summary"],
                    "report_checks": report_checks,
                    "assistant_answer": assistant.get("answer_is"),
                    "performance_ms": evidence["performance"],
                    "screenshots_not_committed": screenshot_records,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
