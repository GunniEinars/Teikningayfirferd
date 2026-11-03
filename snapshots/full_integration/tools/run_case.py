"""Run one production pipeline case and emit a sanitized aggregate summary.

Read-only with respect to the drawing collection: the collection is only scanned
by the engine. All run state is written under ``--data-dir`` (a disposable
directory outside the repository). The emitted summary contains counts, states
and report page counts only - never drawing text, finding text, coordinates or
source folder names.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

PROVIDER_ENV = (
    "BIM_API_KEY",
    "BIM_PROVIDER",
    "BIM_MODEL",
    "BIM_BASE_URL",
    "DEEPSEEK_API_KEY",
    "DEEPSEEK_BASE_URL",
    "BIM_TEST_VISUAL_FIXTURE",
    "BIM_V2_PRODUCTION",
    "BIM_OCR_EXPERIMENTAL",
    "BIM_OCR_FUSION",
)


def _env(data_dir: Path) -> dict[str, str]:
    env = dict(os.environ)
    for key in PROVIDER_ENV:
        env.pop(key, None)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["BIM_V2_DEV"] = "1"
    env["BIM_V2_SYNTHETIC_ROOTS"] = str(data_dir)
    return env


def run(cmd: list[str], *, cwd: Path, env: dict[str, str], timeout: int = 7200) -> dict:
    started = time.perf_counter()
    proc = subprocess.run(
        cmd,
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    payload = None
    if proc.stdout.strip():
        try:
            payload = json.loads(proc.stdout)
        except ValueError:
            payload = None
    return {
        "ok": bool(payload and payload.get("ok")),
        "returncode": proc.returncode,
        "payload": payload,
        "stdout_tail": proc.stdout[-400:] if payload is None else None,
        "stderr_tail": proc.stderr[-800:] or None,
        "elapsed_s": round(time.perf_counter() - started, 3),
    }


def data(payload: dict | None) -> dict:
    if isinstance(payload, dict) and isinstance(payload.get("data"), dict):
        return payload["data"]
    return {}


V2_KEYS = (
    "execution_status",
    "engineering_complete",
    "partial_coverage",
    "failure_reason",
    "durable_status",
    "durable_paused",
    "durable_stopped",
    "task_states",
    "pending_tasks",
    "running_tasks",
    "failed_tasks",
    "provider_live",
    "live_requests",
    "unresolved_mandatory",
    "unresolved_advisory",
)


def _analysis_mode(value: dict | None) -> dict | None:
    if not isinstance(value, dict):
        return None
    v2 = value.get("v2")
    return {
        "mode": value.get("mode"),
        "recorded": value.get("recorded"),
        "pipeline_versions": value.get("pipeline_versions"),
        "v2": ({key: v2.get(key) for key in V2_KEYS} | {"provider_usage": v2.get("provider_usage")})
        if isinstance(v2, dict)
        else None,
        "v1": value.get("v1"),
    }


def _counts(contract: dict) -> dict:
    counts = contract.get("counts") or {}
    comparisons = contract.get("comparisons") or {}
    if not isinstance(comparisons, dict):
        comparisons = {}
    findings = contract.get("findings") or []
    coverage = contract.get("coverage") or {}
    analysis_coverage = contract.get("analysis_coverage") or {}
    nc = contract.get("native_dimension_comparison") or {}
    ocr = (analysis_coverage.get("ocr_engineering_evidence") or {}) if isinstance(analysis_coverage, dict) else {}
    eng = (analysis_coverage.get("engineering_evidence") or {}) if isinstance(analysis_coverage, dict) else {}
    idc = (analysis_coverage.get("identity_coverage") or {}) if isinstance(analysis_coverage, dict) else {}
    finding_kinds: dict[str, int] = {}
    for row in findings:
        if isinstance(row, dict):
            kind = str(row.get("kind") or "unknown")
            finding_kinds[kind] = finding_kinds.get(kind, 0) + 1
    freshness = contract.get("source_freshness") or {}
    return {
        "run_status": (contract.get("run") or {}).get("status"),
        "pages": (contract.get("run") or {}).get("total_pages"),
        "files": (contract.get("run") or {}).get("total_files"),
        "counts": {
            "findings_total": counts.get("total"),
            "findings_by_review_status": counts.get("by_review_status") or {},
            "findings_by_severity": counts.get("by_severity") or {},
            "finding_kinds": finding_kinds,
        },
        "comparisons": {
            "total": comparisons.get("count"),
            "by_outcome": comparisons.get("by_outcome") or {},
            "by_state": comparisons.get("by_state") or {},
            "by_kind": comparisons.get("by_kind") or {},
            "current": comparisons.get("current_count"),
            "stale": comparisons.get("stale_count"),
            "by_current_state": comparisons.get("by_current_state") or {},
        },
        "engineering_evidence": {
            "annotations_total": eng.get("annotations_total"),
            "annotations_native": eng.get("annotations_native"),
            "annotations_ocr": eng.get("annotations_ocr"),
        },
        "identity_coverage": {
            "required_pages": idc.get("required_pages"),
            "resolved_pages": idc.get("resolved_pages"),
            "ambiguous_pages": idc.get("ambiguous_pages"),
            "unresolved_pages": idc.get("unresolved_pages"),
            "ocr_supported_pages": idc.get("ocr_supported_pages"),
            "native_supported_pages": idc.get("native_supported_pages"),
        },
        "ocr": {
            "required_pages": analysis_coverage.get("ocr_required_pages"),
            "completed_pages": analysis_coverage.get("ocr_completed_pages"),
            "regions_total": analysis_coverage.get("ocr_regions_total"),
            "regions_completed": analysis_coverage.get("ocr_regions_completed"),
            "annotations_total": ocr.get("annotations_total"),
            "annotations_current": ocr.get("annotations_current"),
            "annotations_stale": ocr.get("annotations_stale"),
            "geometry_corroborated": ocr.get("geometry_corroborated"),
            "comparison_admitted": ocr.get("comparison_admitted"),
            "advisory": ocr.get("observed_advisory"),
        },
        "coverage": {
            "status": analysis_coverage.get("status") or coverage.get("status"),
            "pass_status": analysis_coverage.get("pass_status"),
            "task_complete": analysis_coverage.get("task_complete"),
            "engineering_rules": analysis_coverage.get("engineering_rules"),
            "visual_pass_complete": analysis_coverage.get("visual_pass_complete"),
            "overall_status": analysis_coverage.get("overall_status"),
            "analysis_mode": _analysis_mode(contract.get("analysis_mode")),
        },
        "native_comparison": {
            key: nc.get(key)
            for key in (
                "status",
                "version",
                "pairs_considered",
                "pairs_admitted",
                "pairs_refused",
                "equal_comparisons",
                "different_comparisons",
                "comparisons_inserted",
                "findings_inserted",
                "ocr_observations",
                "ocr_assisted_comparisons",
                "ocr_assisted_findings",
                "cross_view_status",
                "cross_view_pairs_admitted",
                "cross_revision_status",
                "cross_revision_pairs_admitted",
                "engineering_complete",
                "engineering_gap_reason",
            )
        },
        "provider_accounting": contract.get("provider_accounting"),
        "source_freshness": {
            key: freshness.get(key)
            for key in (
                "status",
                "current",
                "stale",
                "verification_limited",
                "source_root_available",
                "checked_files",
            )
        },
    }


def _pdf_pages(path: Path) -> int | None:
    try:
        import fitz  # type: ignore

        with fitz.open(path) as doc:
            return int(doc.page_count)
    except Exception:
        return None


def _report_summary(result: dict, out_pdf: Path) -> dict:
    d = data(result.get("payload"))
    return {
        "ok": result["ok"],
        "elapsed_s": result["elapsed_s"],
        "bytes": out_pdf.stat().st_size if out_pdf.exists() else d.get("bytes"),
        "pages": _pdf_pages(out_pdf) if out_pdf.exists() else d.get("pages"),
        "report_version": d.get("report_version"),
        "contract_version": d.get("contract_version"),
        "exists": out_pdf.exists(),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--python", required=True)
    parser.add_argument("--bridge", required=True)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--skip-visual", action="store_true")
    args = parser.parse_args()

    repo = Path(args.repo)
    src = Path(args.source)
    data_dir = Path(args.data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    out_path = Path(args.out)
    env = _env(data_dir)
    py, bridge = args.python, args.bridge
    base = [py, bridge]

    summary: dict = {
        "case": args.case,
        "pipeline": {
            "offline_full_review": True,
            "offline_ocr": True,
            "native_dimension_comparison": True,
            "visual_step": not args.skip_visual,
            "provider_configured": False,
        },
        "stages": {},
    }

    steps: list[tuple[str, list[str]]] = [
        ("scan", [*base, "scan", "--data-dir", str(data_dir), "--source", str(src)]),
    ]
    scan = run(steps[0][1], cwd=repo, env=env)
    summary["stages"]["scan"] = {k: scan[k] for k in ("ok", "returncode", "elapsed_s", "stderr_tail")}
    if not scan["ok"]:
        summary["failed"] = "scan"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        return 1
    run_id = data(scan["payload"]).get("run_id")
    summary["run_id"] = run_id

    common = [
        *base,
        "pipeline",
        "--data-dir",
        str(data_dir),
        "--run-id",
        run_id,
        "--offline-full-review",
        "--offline-ocr",
        "--native-dimension-comparison",
    ]
    for step in ("extract", "index", "detect"):
        res = run([*common, "--step", step], cwd=repo, env=env)
        summary["stages"][step] = {k: res[k] for k in ("ok", "returncode", "elapsed_s", "stderr_tail")}
        if res["ok"]:
            d = data(res["payload"])
            if step == "index":
                summary["stages"][step]["indexed"] = d.get("indexed")
                summary["stages"][step]["references"] = d.get("references")
                summary["stages"][step]["analysis_coverage"] = d.get("analysis_coverage")
            if step == "detect":
                summary["stages"][step]["findings_total"] = (d.get("analysis_coverage") or {}).get("findings_total")
                nc = d.get("native_dimension_comparison") or {}
                summary["stages"][step]["native_dimension_comparison"] = {
                    key: nc.get(key)
                    for key in (
                        "status",
                        "version",
                        "pairs_considered",
                        "pairs_admitted",
                        "pairs_refused",
                        "equal_comparisons",
                        "different_comparisons",
                        "comparisons_inserted",
                        "findings_inserted",
                        "ocr_observations",
                        "ocr_assisted_comparisons",
                        "ocr_assisted_findings",
                        "cross_view_status",
                        "cross_view_pairs_admitted",
                        "cross_revision_status",
                        "cross_revision_pairs_admitted",
                        "engineering_complete",
                        "engineering_gap_reason",
                        "refusal_counts",
                    )
                }
        else:
            summary["failed"] = step
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
            return 1

    if not args.skip_visual:
        visual = run(
            [
                *common,
                "--step",
                "visual",
                "--phase",
                "full",
                "--analysis-mode",
                "v2_engineering",
                "--v2-localized-escalation",
                "--max-concurrency",
                "1",
            ],
            cwd=repo,
            env=env,
        )
        summary["stages"]["visual"] = {
            k: visual[k] for k in ("ok", "returncode", "elapsed_s", "stderr_tail")
        }
        if visual["ok"]:
            d = data(visual["payload"])
            summary["stages"]["visual"]["status"] = d.get("status")
            summary["stages"]["visual"]["analysis_coverage"] = d.get("analysis_coverage")
        else:
            summary["failed"] = "visual"

    status = run(
        [*base, "run-status", "--data-dir", str(data_dir), "--run-id", run_id],
        cwd=repo,
        env=env,
    )
    summary["stages"]["run_status"] = {
        "ok": status["ok"],
        "returncode": status["returncode"],
        "elapsed_s": status["elapsed_s"],
    }
    if status["ok"]:
        d = data(status["payload"])
        summary["run_status"] = {
            "status": d.get("status"),
            "pages": d.get("total_pages"),
            "files": d.get("total_files"),
            "errors": d.get("errors"),
            "counts": d.get("counts"),
            "reconciliation": {
                k: (d.get("reconciliation") or {}).get(k)
                for k in (
                    "pages_requiring_ocr",
                    "pages_ocr_completed",
                    "pages_ocr_incomplete",
                    "v1_complete",
                    "processing_complete",
                    "accountability_complete",
                    "outstanding_work",
                )
            },
        }

    contract_res = run(
        [*base, "review-contract", "--data-dir", str(data_dir), "--run-id", run_id],
        cwd=repo,
        env=env,
    )
    summary["stages"]["review_contract"] = {
        "ok": contract_res["ok"],
        "returncode": contract_res["returncode"],
        "elapsed_s": contract_res["elapsed_s"],
    }
    if contract_res["ok"]:
        contract = data(contract_res["payload"])
        summary["contract"] = _counts(contract)
        info = data(run([*base, "review-assistant-info"], cwd=repo, env=env)["payload"])
        summary["assistant_info"] = {
            "version": info.get("version"),
            "language": info.get("language"),
            "answer_language": info.get("answer_language"),
            "question_languages": info.get("question_languages"),
            "capabilities": info.get("capabilities"),
            "intent_count": len(info.get("intents") or []),
        }

        questions = [
            ("overview", "Hvað fannst í yfirferðinni?"),
            ("status", "Hvað er eftir að yfirfara?"),
            ("ocr", "Var OCR notað?"),
            ("why_not", "Af hverju var ekki hægt að bera saman ákveðnar teikningar?"),
            ("english", "What did the review find?"),
        ]
        assistant = {}
        for label, question in questions:
            res = run(
                [
                    *base,
                    "review-assistant",
                    "--data-dir",
                    str(data_dir),
                    "--run-id",
                    run_id,
                    "--question",
                    question,
                ],
                cwd=repo,
                env=env,
            )
            d = data(res["payload"])
            assistant[label] = {
                "ok": res["ok"],
                "elapsed_s": res["elapsed_s"],
                "intent": d.get("intent"),
                "status": d.get("status"),
                "supported": d.get("supported"),
                "warnings": d.get("warnings_is"),
                "facts_summary": {
                    "findings": (d.get("facts") or {}).get("findings"),
                    "comparisons": (d.get("facts") or {}).get("comparisons"),
                },
            }
        summary["assistant"] = assistant

        reports_dir = data_dir / "reports"
        reports_dir.mkdir(parents=True, exist_ok=True)
        summary["reports"] = {}
        for kind in ("management", "detailed"):
            out_pdf = reports_dir / f"{kind}.pdf"
            res = run(
                [
                    *base,
                    "review-report",
                    "--data-dir",
                    str(data_dir),
                    "--run-id",
                    run_id,
                    "--out",
                    str(out_pdf),
                    "--report-kind",
                    kind,
                    "--scope",
                    "all",
                    "--project-root",
                    str(src),
                ],
                cwd=repo,
                env=env,
            )
            summary["reports"][kind] = _report_summary(res, out_pdf)

    try:
        sys.path.insert(0, str(repo / "bim_review_engine"))
        from tools.core_q1_real_funnel import main as funnel  # type: ignore

        raw = funnel(str(data_dir / "bim_review.sqlite3"), run_id)
        summary["funnel"] = {
            key: raw.get(key)
            for key in (
                "pages",
                "identities",
                "annotations_total",
                "annotation_status",
                "boundary_basis",
                "subject_associations",
                "comparisons",
                "native_comparison",
                "relationships",
            )
        }
    except Exception as exc:  # evidence only; never mask the pipeline result
        summary["funnel_error"] = f"{exc.__class__.__name__}: {exc}"

    total = 0.0
    for stage in summary["stages"].values():
        total += float(stage.get("elapsed_s") or 0)
    summary["total_elapsed_s"] = round(total, 3)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"case": args.case, "run_id": run_id, "failed": summary.get("failed"), "out": str(out_path)}))
    return 0 if not summary.get("failed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
