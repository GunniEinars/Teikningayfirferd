"""Collect isolated CORE 3B-F GUI acceptance evidence.

Read-only against the disposable GUI roots. PDFs are rendered by the production
report builder from the same persisted runs. No installed data, production
database, DEMO21/SLN21, provider, credential or network state is touched.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "bim_review_engine"))

import fitz  # noqa: E402

from bim_engine.report_pdf import (  # noqa: E402
    ReportOptions,
    build_review_report_pdf,
    collect_report_data,
)
from bim_engine.review_contract import build_review_contract  # noqa: E402
from bim_engine.storage import Database  # noqa: E402

ROOT = Path(r"C:\Users\goe\AppData\Local\Temp\kilo\core3bf\gui")
APP = ROOT / "app"
OUT = REPO / "snapshots" / "core3bf"
PDF_OUT = OUT / "pdf"


def _revision_pair_or_refusal(item: dict) -> dict:
    pair = item.get("revision_pair")
    refusal = item.get("revision_pair_refusal")
    if isinstance(pair, dict) and pair:
        return {
            "kind": "admitted",
            "base_identifier": pair.get("base_identifier"),
            "admission_reason": pair.get("admission_reason"),
            "identity_evidence": pair.get("identity_evidence"),
            "source_revision": (pair.get("source") or {}).get("revision"),
            "target_revision": (pair.get("target") or {}).get("revision"),
            "source_page_uid": (pair.get("source") or {}).get("page_uid"),
            "target_page_uid": (pair.get("target") or {}).get("page_uid"),
        }
    if isinstance(refusal, dict) and refusal:
        return {
            "kind": "refused",
            "reason": refusal.get("reason"),
            "base_identifier": refusal.get("base_identifier"),
            "identity_evidence": refusal.get("identity_evidence"),
            "source_revision": refusal.get("source_revision"),
            "target_revision": refusal.get("target_revision"),
            "source_page_uid": refusal.get("source_page_uid"),
            "target_page_uid": refusal.get("target_page_uid"),
        }
    return {}


def _pdf_text(path: Path) -> str:
    doc = fitz.open(path)
    try:
        return "\n".join(page.get_text() for page in doc)
    finally:
        doc.close()


def project_evidence(name: str, entry: dict) -> dict:
    data_dir = Path(entry["engine_data_dir"])
    db = Database(data_dir / "bim_review.sqlite3")
    try:
        run_id = db.conn.execute(
            "SELECT run_id FROM runs ORDER BY created_at DESC LIMIT 1"
        ).fetchone()[0]
        contract = build_review_contract(db, run_id)
        data = collect_report_data(db, run_id, ReportOptions())
        native = dict(contract.get("native_dimension_comparison") or {})
        analysis_mode = dict(contract.get("analysis_mode") or {})
        v2 = dict(analysis_mode.get("v2") or {})
        usage = dict(v2.get("provider_usage") or {})

        identities = []
        for row in db.conn.execute(
            "SELECT page_uid, titleblock_identifier, full_identifier, "
            "filename_identifier, revision_issue, agreement, evidence_json "
            "FROM drawing_identities WHERE run_id = ? ORDER BY page_uid",
            (run_id,),
        ):
            evidence = json.loads(row["evidence_json"] or "{}")
            identities.append(
                {
                    "page_uid": row["page_uid"],
                    "titleblock_identifier": row["titleblock_identifier"],
                    "full_identifier": row["full_identifier"],
                    "filename_identifier": row["filename_identifier"],
                    "revision": row["revision_issue"],
                    "agreement": row["agreement"],
                    "titleblock_evidence_origin": evidence.get(
                        "titleblock_evidence_origin"
                    ),
                    "ocr_only_titleblock_identity": evidence.get(
                        "ocr_only_titleblock_identity"
                    ),
                    "titleblock_field_origins": evidence.get(
                        "titleblock_field_origins"
                    ),
                }
            )

        visual_runs = []
        for row in db.conn.execute(
            "SELECT visual_run_id, phase, status, provider, is_live, "
            "authorized, started_at, completed_at FROM visual_runs "
            "WHERE run_id = ? ORDER BY rowid",
            (run_id,),
        ):
            item = dict(row)
            counts = {
                str(r[0]): int(r[1])
                for r in db.conn.execute(
                    "SELECT status, COUNT(*) FROM visual_tasks "
                    "WHERE visual_run_id = ? GROUP BY status",
                    (item["visual_run_id"],),
                )
            }
            item["task_counts"] = counts
            visual_runs.append(item)

        comparisons = []
        for item in (contract.get("comparisons") or {}).get("items") or ():
            pair_or_refusal = _revision_pair_or_refusal(item)
            if not pair_or_refusal:
                continue
            comparisons.append(
                {
                    "comparison_id": item.get("comparison_id"),
                    "kind": item.get("comparison_kind"),
                    "machine_stale": item.get("machine_stale"),
                    "state": item.get("comparison_state"),
                    "classification": item.get("classification"),
                    "source_value": item.get("source_value_normalized"),
                    "target_value": item.get("target_value_normalized"),
                    "revision_proof": pair_or_refusal,
                }
            )

        findings = []
        for finding in contract.get("findings") or ():
            category = finding.get("category")
            if finding.get("revision_pair") is None and category not in (
                "revision_dimension_change",
                "dimension_consistency",
            ):
                continue
            findings.append(
                {
                    "finding_id": finding.get("finding_id"),
                    "category": category,
                    "severity": finding.get("severity"),
                    "confidence": finding.get("confidence"),
                    "review_status": finding.get("review_status"),
                    "machine_stale": finding.get("machine_stale"),
                    "summary_is": finding.get("summary_is"),
                    "revision_pair": finding.get("revision_pair"),
                }
            )

        provider_rows = [
            dict(row)
            for row in db.conn.execute(
                "SELECT provider, transport_status, http_status, ok, "
                "COUNT(*) AS count FROM visual_model_responses "
                "GROUP BY provider, transport_status, http_status, ok "
                "ORDER BY provider, transport_status, http_status, ok"
            )
        ]

        def _is_local_refusal(row: dict) -> bool:
            return (
                str(row.get("provider") or "").lower()
                not in ("scripted_fixture", "scripted", "deterministic", "null", "")
                and row.get("http_status") is None
                and str(row.get("transport_status") or "") == "refused"
            )

        # A provider attempt that is refused locally before transport is not an
        # external request. HTTP status is the strongest transport evidence.
        external_provider_responses = sum(
            int(row["count"])
            for row in provider_rows
            if str(row.get("provider") or "").lower()
            not in ("scripted_fixture", "scripted", "deterministic", "null", "")
            and not _is_local_refusal(row)
            and (
                row.get("http_status") is not None
                or str(row.get("transport_status") or "") not in ("refused", "")
            )
        )
        local_refused_provider_responses = sum(
            int(row["count"])
            for row in provider_rows
            if _is_local_refusal(row)
        )
        scripted_provider_responses = sum(
            int(row["count"])
            for row in provider_rows
            if str(row.get("provider") or "").lower()
            in ("scripted_fixture", "scripted")
        )

        pdfs = {}
        pdf_text = {}
        for kind in ("management", "detailed"):
            target = PDF_OUT / f"core3bf-{name}-{kind}.pdf"
            result = build_review_report_pdf(
                db,
                run_id,
                options=ReportOptions(
                    report_kind=kind,
                    include_evidence=False,
                    scope="all",
                ),
                output_path=target,
            )
            pdfs[kind] = {
                "path": str(result.output_path),
                "bytes": target.stat().st_size,
            }
            pdf_text[kind] = _pdf_text(target)
            (PDF_OUT / f"core3bf-{name}-{kind}.txt").write_text(
                pdf_text[kind], encoding="utf-8"
            )

        notes = list(contract.get("notes") or ())
        coverage = dict(contract.get("analysis_coverage") or {})
        return {
            "project_id": entry["id"],
            "run_id": run_id,
            "source_root": entry["folder"],
            "identities": identities,
            "visual_runs": visual_runs,
            "findings": findings,
            "revision_change_findings": [
                f
                for f in findings
                if f.get("category") == "revision_dimension_change"
                or f.get("revision_pair") is not None
            ],
            "comparisons": comparisons,
            "native_dimension_comparison": {
                key: native.get(key)
                for key in (
                    "status",
                    "version",
                    "pairs_considered",
                    "pairs_admitted",
                    "pairs_refused",
                    "comparison_input_digest",
                    "cross_revision_status",
                    "cross_revision_version",
                    "cross_revision_reason",
                    "cross_revision_pairs_considered",
                    "cross_revision_pairs_admitted",
                    "cross_revision_pairs_refused",
                    "cross_revision_equal_comparisons",
                    "cross_revision_different_comparisons",
                    "cross_revision_findings",
                    "cross_revision_refusal_counts",
                    "cross_revision_limited",
                    "engineering_complete",
                )
            },
            "analysis_mode": {
                "mode": analysis_mode.get("mode"),
                "provider_live": v2.get("provider_live"),
                "live_requests": v2.get("live_requests"),
                "external_requests": usage.get("external_requests"),
                "mock_external_requests": usage.get("mock_external_requests"),
                "images": usage.get("images"),
                "total_tokens": usage.get("total_tokens"),
                "execution_status": v2.get("execution_status"),
                "engineering_complete": v2.get("engineering_complete"),
                "unresolved_mandatory": v2.get("unresolved_mandatory"),
                "completed_tasks": v2.get("completed_tasks"),
                "planned_tasks": v2.get("planned_tasks"),
            },
            "source_freshness": contract.get("source_freshness"),
            "analysis_coverage": {
                "overall_status": coverage.get("overall_status"),
                "engineering_rules": coverage.get("engineering_rules"),
                "limitations": coverage.get("limitations"),
            },
            "contract_notes": notes,
            "report_limitations": list(data.get("limitations") or ()),
            "provider_accounting": {
                "provider_rows": provider_rows,
                "external_provider_responses": external_provider_responses,
                "local_refused_provider_responses": local_refused_provider_responses,
                "scripted_provider_responses": scripted_provider_responses,
            },
            "pdfs": pdfs,
            "pdf_phrases": {
                kind: {
                    "ocr_only": "OCR-eingöngu" in text
                    or "OCR-only" in text
                    or "aðeins lesið með OCR" in text,
                    "authority_unproven": "nauðsynlegt útgáfu-/verkefnasvið"
                    in text
                    or "required revision/project field" in text,
                    "revision_change": "Breyting á málsetningu milli teikningaútgáfa"
                    in text
                    or "breyting milli" in text.lower(),
                    "v2_partial": "V2 verkfræðileg" in text
                    or "V2-greining" in text,
                }
                for kind, text in pdf_text.items()
            },
        }
    finally:
        db.close()


def main() -> None:
    PDF_OUT.mkdir(parents=True, exist_ok=True)
    projects = json.loads((APP / "projects.json").read_text(encoding="utf-8"))[
        "projects"
    ]
    evidence = {
        "gui_root": str(ROOT),
        "tauri": (
            "source `npm run tauri dev` (debug WebView2), isolated "
            "BIM_APP_ROOT/BIM_ENGINE_DATA_ROOT/WEBVIEW2_USER_DATA_FOLDER; "
            "BIM_V2_DEV=1; BIM_V2_SYNTHETIC_ROOTS=projects+engine; "
            "BIM_DEBUG_WS_PORT=9222; normal offline Full Review through the UI"
        ),
        "projects": {
            entry["name"]: project_evidence(
                entry["name"].lower().replace(" ", "-").replace("core3bf-", ""),
                entry,
            )
            for entry in projects
        },
    }
    by_name = evidence["projects"]

    def _count(name: str, key: str) -> int:
        return len(by_name[name][key])

    def _full_run(name: str) -> dict:
        return next(
            (
                run
                for run in by_name[name]["visual_runs"]
                if run["phase"] == "full"
            ),
            {},
        )

    checks = {
        "v2_offline_full_review_revision_findings": (
            _count("CORE3BF Changed V2", "revision_change_findings") == 2
            and by_name["CORE3BF Changed V2"]["native_dimension_comparison"][
                "cross_revision_pairs_admitted"
            ]
            == 2
            and by_name["CORE3BF Changed V2"]["analysis_mode"]["mode"]
            == "v2_engineering"
            and by_name["CORE3BF Changed V2"]["analysis_mode"][
                "execution_status"
            ]
            == "completed"
            and by_name["CORE3BF Changed V2"]["analysis_mode"][
                "unresolved_mandatory"
            ]
            == 4
        ),
        "v2_offline_full_review_no_external_requests": (
            by_name["CORE3BF Changed V2"]["provider_accounting"][
                "external_provider_responses"
            ]
            == 0
        ),
        "ocr_only_identity_refused_no_revision_finding": (
            _count("CORE3BF Ocr Only", "revision_change_findings") == 0
            and by_name["CORE3BF Ocr Only"]["native_dimension_comparison"][
                "cross_revision_refusal_counts"
            ]
            == {"revision_pair_printed_identity_ocr_supported": 2}
            and by_name["CORE3BF Ocr Only"]["analysis_coverage"][
                "engineering_rules"
            ]
            == "partial"
        ),
        "mixed_native_base_ocr_revision_refused": (
            _count("CORE3BF Mixed Origin", "revision_change_findings") == 0
            and by_name["CORE3BF Mixed Origin"]["native_dimension_comparison"][
                "cross_revision_refusal_counts"
            ]
            == {"revision_pair_evidence_authority_unproven": 2}
            and any(
                ident["titleblock_evidence_origin"] == "native"
                and (ident["titleblock_field_origins"] or {}).get("issue") == "ocr"
                for ident in by_name["CORE3BF Mixed Origin"]["identities"]
            )
        ),
        "visible_ui_v1_resume_creates_full_visual_pass": (
            _full_run("CORE3BF Changed V1 Fixture").get("status") == "completed"
            and _full_run("CORE3BF Changed V1 Fixture").get("provider")
            == "scripted_fixture"
            and _full_run("CORE3BF Changed V1 Fixture").get("is_live") == 0
            and _full_run("CORE3BF Changed V1 Fixture").get("task_counts", {}).get(
                "completed"
            )
            == 3
        ),
        "visible_ui_v1_resume_preserves_findings": (
            _count("CORE3BF Changed V1 Fixture", "revision_change_findings") == 2
            and by_name["CORE3BF Changed V1 Fixture"]["provider_accounting"][
                "external_provider_responses"
            ]
            == 0
            and by_name["CORE3BF Changed V1 Fixture"]["provider_accounting"][
                "scripted_provider_responses"
            ]
            == 3
        ),
        "null_provider_resume_fails_honestly_without_transport": (
            _full_run("CORE3BF Changed V1 Null").get("status")
            == "completed_with_failures"
            and _full_run("CORE3BF Changed V1 Null").get("task_counts", {}).get(
                "failed"
            )
            == 3
            and by_name["CORE3BF Changed V1 Null"]["provider_accounting"][
                "external_provider_responses"
            ]
            == 0
            and by_name["CORE3BF Changed V1 Null"]["provider_accounting"][
                "local_refused_provider_responses"
            ]
            == 3
            and _count("CORE3BF Changed V1 Null", "revision_change_findings") == 2
        ),
        "detailed_and_management_pdfs_surface_refusal": (
            by_name["CORE3BF Ocr Only"]["pdf_phrases"]["detailed"]["ocr_only"]
            and by_name["CORE3BF Ocr Only"]["pdf_phrases"]["management"]["ocr_only"]
            and by_name["CORE3BF Mixed Origin"]["pdf_phrases"]["detailed"][
                "authority_unproven"
            ]
            and by_name["CORE3BF Mixed Origin"]["pdf_phrases"]["management"][
                "authority_unproven"
            ]
        ),
        "pdfs_surface_revision_change_and_v2_partial": (
            by_name["CORE3BF Changed V2"]["pdf_phrases"]["detailed"][
                "revision_change"
            ]
            and by_name["CORE3BF Changed V1 Fixture"]["pdf_phrases"]["detailed"][
                "revision_change"
            ]
            and by_name["CORE3BF Changed V2"]["pdf_phrases"]["management"][
                "v2_partial"
            ]
        ),
    }
    evidence["checks"] = checks
    evidence["provider_notice"] = {
        "accidental_live_runs": [
            {
                "project": name,
                "external_provider_responses": by_name[name][
                    "provider_accounting"
                ]["external_provider_responses"],
                "providers": by_name[name]["provider_accounting"]["provider_rows"],
                "scope": (
                    "synthetic PDFs in an isolated GUI root; no client/production "
                    "content, no production database and no installed state"
                ),
            }
            for name in ("CORE3BF Changed V1",)
            if by_name[name]["provider_accounting"]["external_provider_responses"]
        ],
        "no_network_evidence": [
            "CORE3BF Changed V2",
            "CORE3BF Ocr Only",
            "CORE3BF Mixed Origin",
            "CORE3BF Changed V1 Fixture",
            "CORE3BF Changed V1 Null",
        ],
        "honest_failure_evidence": {
            "project": "CORE3BF Changed V1 Null",
            "detail": (
                "The live-config provider was refused locally because no API key "
                "was available; all 3 visual tasks failed with "
                "NotVisualizableError and no HTTP request was made. The UI showed "
                "the failed visual step rather than a missing-run error."
            ),
        },
        "fixture": "BIM_TEST_VISUAL_FIXTURE=1 + BIM_TEST_VISUAL_RESPONSES (DEV-only scripted provider, is_live=False)",
    }
    (OUT / "gui-verification.json").write_text(
        json.dumps(evidence, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({"checks": checks, "provider_notice": evidence["provider_notice"]}, indent=2, ensure_ascii=False))
    if not all(checks.values()):
        raise SystemExit("GUI verification checks failed")


if __name__ == "__main__":
    main()
