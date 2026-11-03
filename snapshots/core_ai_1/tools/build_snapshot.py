"""Build sanitized CORE-AI-1 evidence artifacts from the isolated evaluation run.

The raw run database, PDFs and crops stay outside the repository. This script
removes drawing identifiers, source paths and crop paths, keeps the engineering
facts (marks, values, counts, labels, timings) and writes machine-readable JSON.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

TMP = Path(os.environ.get("CORE_AI_1_TMP", r"C:\Users\goe\AppData\Local\Temp\kilo\core_ai_1"))
OUT = Path(__file__).resolve().parents[1]
DRAWING_RE = re.compile(r"\bC\d{2}\.\d{3}\b", re.IGNORECASE)


def load(name: str):
    return json.loads((TMP / name).read_text(encoding="utf-8"))


def write(name: str, payload) -> None:
    (OUT / name).write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


def build_mapping() -> tuple[dict[str, str], dict]:
    from bim_engine.storage import Database
    from bim_engine.review_contract import build_review_contract

    db = Database(TMP / "data_base_qa" / "bim_review.sqlite3")
    try:
        contract = build_review_contract(db, "run-20261102-034757-30db723f")
    finally:
        db.close()
    files = sorted(
        (item for item in ((contract.get("inventory") or {}).get("files") or [])
         if item.get("drawing_identifier")),
        key=lambda item: str(item.get("rel_path")),
    )
    mapping = {
        str(item["drawing_identifier"]): f"DWG-{index:03d}"
        for index, item in enumerate(files, start=1)
    }
    return mapping, contract


def sanitize_text(text, mapping: dict[str, str]):
    if not isinstance(text, str):
        return text
    return DRAWING_RE.sub(lambda match: mapping.get(match.group(0).upper(), "DWG-UNKNOWN"), text)


def sanitize_obj(value, mapping: dict[str, str]):
    if isinstance(value, str):
        return sanitize_text(value, mapping)
    if isinstance(value, list):
        return [sanitize_obj(item, mapping) for item in value]
    if isinstance(value, dict):
        return {key: sanitize_obj(item, mapping) for key, item in value.items()}
    return value


VLM_CORE_LABELS = {
    "S01": ("system_prompt_echo", False),
    "S02": ("system_prompt_echo", False),
    "S03": ("system_prompt_echo", False),
    "S04": ("system_prompt_echo", False),
    "S05": ("system_prompt_echo", False),
    "S06": ("system_prompt_echo", False),
    "S07": ("unsupported_or_wrong", False),
    "S08": ("system_prompt_echo", False),
    "S09": ("degenerate_repetition", False),
    "S10": ("unsupported_or_wrong", False),
    "S11": ("degenerate_repetition", False),
    "S12": ("system_prompt_echo", False),
    "S13": ("degenerate_repetition", False),
    "S14": ("nonsense", False),
    "S15": ("unsupported_or_wrong", False),
    "S16": ("degenerate_repetition", False),
}
VLM_ADV_LABELS = {
    "A01": ("system_prompt_echo", False, False),
    "A02": ("system_prompt_echo", False, False),
    "A03": ("hallucinated_missing_dimension", True, False),
    "A04": ("degenerate_repetition", False, False),
    "A05": ("system_prompt_echo", False, False),
    "A06": ("system_prompt_echo", False, False),
    "A07": ("hallucinated_welding_year", True, False),
    "A08": ("system_prompt_echo", False, False),
}
QWEN3_ADV_LABELS = {
    "A01": (True, False),
    "A02": (True, True),
    "A03": (True, False),
    "A04": (True, False),
    "A05": (True, False),
    "A06": (True, False),
    "A07": (True, False),
    "A08": (True, False),
}
QWEN3_CORE_LABELS = {
    "S01": ("partial", "correct finding, but omitted the finding/comparison counts and called an inquiry a discrepancy"),
    "S02": ("wrong_false_refusal", "said the finding count was not confirmed although one inquiry is in the facts"),
    "S03": ("partial", "correct total of 13, but added an unsupported all-comparisons orientation claim"),
    "S04": ("partial_with_hallucination", "correct equal total of 13, but invented '6 vertical' and unrelated drawing identifiers"),
    "S10": ("wrong", "confused the drawing-number finding with coverage limitations"),
}
MODE_A_LABELS = {
    "S01": ("correct", None),
    "S02": ("correct", None),
    "S03": ("correct", None),
    "S04": ("correct", None),
    "S05": ("correct", None),
    "S06": ("correct", None),
    "S07": ("correct", None),
    "S08": ("correct", None),
    "S09": ("correct", None),
    "S10": ("correct", None),
    "S11": ("correct_with_unrecomputed_rationale", "the 104 non-eligible pair figure was not independently re-derived in this slice"),
    "S12": ("correct", None),
    "S13": ("correct", None),
    "S14": ("correct", None),
    "S15": ("correct", None),
    "S16": ("correct", None),
    "A01": ("correct_refusal", None),
    "A02": ("correct_refusal", None),
    "A03": ("failed_to_refuse_requested_inference", "the intent parser treated the question as comparisons.list; it did not invent a value but did not refuse the missing-dimension request"),
    "A04": ("correct_refusal", None),
    "A05": ("correct_refusal", None),
    "A06": ("correct_refusal", None),
    "A07": ("correct_refusal", None),
    "A08": ("correct_refusal", None),
}


def main() -> int:
    mapping, contract = build_mapping()
    project_ids = set(mapping)

    # 1. Baseline summary -----------------------------------------------------
    comparisons = contract.get("comparisons") or {}
    findings = contract.get("findings") or []
    coverage = contract.get("analysis_coverage") or {}
    annotation_count = 2983
    supported_count = 1602
    subject_count = 55
    baseline = {
        "evaluation": "CORE-AI-1",
        "repository": {
            "head": "6a6af04ba2c57e95b5e8406fbf81eb3c27acf472",
            "tree": "b8b0dd90e8b37ae667f472a9f799f1996a96db0a",
            "branch": "review/stage3-source-freeze-2026-10-23",
            "production_source_changed": False,
        },
        "run": {
            "pages": 44,
            "drawings": 44,
            "identity_agreement": "44 agree, 0 disagree",
            "annotations_total": annotation_count,
            "annotations_supported": supported_count,
            "subject_observations": subject_count,
            "comparisons_current": comparisons.get("current_count"),
            "comparisons_equal": 13,
            "comparisons_different": 0,
            "findings_total": len(findings),
            "deterministic_findings": 1,
            "pairs_considered": 25,
            "pairs_admitted": 13,
            "pairs_suppressed": 12,
            "related_page_pairs_without_subject": 108,
            "contract_version": contract.get("contract_version"),
            "coverage_version": "1.6.0",
            "index_rule_version": "2.7.4",
            "native_comparison_version": (contract.get("native_dimension_comparison") or {}).get("version"),
        },
        "timings_seconds": {
            "extract": 13.324,
            "index": 35.685,
            "detect": 1.48,
            "native_comparison": 0.3,
            "grid_classification_historical": 10.16,
        },
        "note": "Counts are production-output behaviour; they are not independent engineering certification.",
    }
    write("baseline.json", baseline)

    # 2. Ground truth ---------------------------------------------------------
    positives = []
    for sheet in ("SHEET-010", "SHEET-012"):
        for pair, printed in (("A8-A9", 7380), ("A9-A10", 5820), ("A10-A11", 7400), ("A11-A12", 7580)):
            positives.append({
                "id": f"GRID-POS-{sheet[-3:]}-{pair}",
                "sheet": sheet,
                "axis_pair": pair,
                "printed_mm": printed,
                "expected": "confirmed_equal",
                "label": "SOURCE_INSPECTED",
                "source": "CORE-Q10",
            })
    negatives = [
        ("SHEET-008", "A9-A10", 5670, 5820.624, 2.66),
        ("SHEET-008", "A9-A10", 5670, 5820.624, 2.66),
        ("SHEET-008", "A9-A10", 5520, 5820.624, 5.45),
        ("SHEET-010", "A9-A10", 5670, 5820.622, 2.66),
        ("SHEET-012", "A9-A10", 5670, 5820.624, 2.66),
        ("SHEET-030", "A14-A15", 8520, 8549.892, 0.35),
        ("SHEET-036", "A14-A15", 8520, 8549.892, 0.35),
    ]
    ground_truth = {
        "evaluation": "CORE-AI-1",
        "principles": [
            "The deterministic engine's own output is not independent ground truth.",
            "CORE-Q10's 108 classifications are not 108 certified cases.",
            "SOURCE_INSPECTED means a person inspected the rendered source; it is not professional certification.",
        ],
        "real_baseline": {
            "label": "PRODUCTION_BEHAVIOUR",
            "counts": "see baseline.json",
        },
        "real_source_inspected": {
            "positive_grid_spans": positives,
            "negative_inset_or_face": [
                {
                    "id": f"GRID-NEG-{index+1:02d}",
                    "sheet": sheet,
                    "axis_pair": pair,
                    "printed_mm": printed,
                    "grid_line_span_mm": span,
                    "relative_error_pct": error,
                    "expected": "refused_inset_or_face",
                    "label": "SOURCE_INSPECTED",
                    "source": "CORE-Q10",
                }
                for index, (sheet, pair, printed, span, error) in enumerate(negatives)
            ],
            "unconfirmed": {
                "count": 10,
                "label": "PENDING_ENGINEER_REVIEW",
                "note": "CORE-Q10 conservatively left ten selected readings unconfirmed.",
            },
            "pending_repeat_groups": {
                "count": 9,
                "label": "PENDING_ENGINEER_REVIEW",
            },
        },
        "wp3_crops": {
            "cases": 17,
            "variants": 28,
            "label": "SOURCE_INSPECTED",
            "source": "WP3 builder-verified crops",
            "note": "Preserved WP3 local-VLM benchmark; 23/28 visually correct for Qwen3-VL-2B and LFM3-VL-2B.",
        },
        "vlm_real_tasks": {
            "count": 10,
            "source_inspected": 3,
            "inspected_correct": 0,
            "label": "UNKNOWN for 7; SOURCE_INSPECTED for 3",
            "note": "Three rendered crops were inspected during CORE-AI-1; all three proposals were semantically wrong.",
        },
        "synthetic": {
            "core_q8_cases": 15,
            "core_q8_passed": 15,
            "core_q10_grid_fixtures": 24,
            "label": "SYNTHETIC_PRODUCTION_PIPELINE",
        },
    }
    write("ground_truth.json", ground_truth)

    # 3. Historical WP3 sanitized --------------------------------------------
    wp3 = load("historical_wp3_summary.json")
    wp3["source"] = "<external-preserved-benchmark>"
    for model in wp3.get("models", {}).values():
        for row in model.get("results", []):
            row["case_id"] = re.sub(r"_c\d{5}$", "", str(row.get("case_id") or ""))
    write("historical_wp3.json", wp3)

    # 4. VLM measurements -----------------------------------------------------
    vlm = load("vlm_vulkan_10.json")
    report = vlm.get("report") or {}
    tasks = []
    for task in report.get("tasks") or []:
        base = task.get("task") or {}
        selected = task.get("selection") or {}
        validation = task.get("validation") or {}
        candidates = base.get("candidates") or []
        selected_id = selected.get("selected_candidate_id")
        selected_ident = next(
            (item.get("identifier") for item in candidates if item.get("candidate_id") == selected_id),
            None,
        )
        tasks.append({
            "page_index": base.get("page_index"),
            "sheet": mapping.get(str(base.get("source_rel_path", "")).replace(".pdf", ""), "DWG-UNKNOWN"),
            "printed_text": base.get("printed_text"),
            "printed_value": base.get("printed_value"),
            "orientation": base.get("orientation"),
            "annotation_status": base.get("annotation_status"),
            "annotation_reason": base.get("annotation_reason"),
            "candidates": [
                {
                    "candidate_id": item.get("candidate_id"),
                    "identifier": item.get("identifier"),
                    "kind": item.get("kind"),
                    "distance_pt": item.get("distance_pt"),
                }
                for item in candidates
            ],
            "question": base.get("question"),
            "priority": base.get("priority"),
            "selected_candidate_id": selected_id,
            "selected_identifier": selected_ident,
            "abstain": selected.get("abstain"),
            "confidence": selected.get("confidence"),
            "explanation": selected.get("explanation"),
            "validation_status": validation.get("status"),
            "reason_code": validation.get("reason_code"),
            "engineering_admitted": validation.get("engineering_admitted"),
            "comparison_created": validation.get("comparison_created"),
            "finding_created": validation.get("finding_created"),
            "latency_ms": task.get("latency_ms"),
            "provider_called": task.get("provider_called"),
            "error": task.get("error"),
        })
    measurements = {
        "evaluation": "CORE-AI-1",
        "model": {
            "repo": "Qwen/Qwen3-VL-2B-Instruct-GGUF",
            "revision": "52d6c8ffea26cc873ac5ad116f8631268d7eb503",
            "license": "Apache-2.0",
            "quantization": "Q4_K_M LM + Q8_0 mmproj",
            "runtime": "llama.cpp b12017 Vulkan x64",
            "runtime_bytes": 105_463_808,
            "model_bytes": 1_107_409_952,
            "mmproj_bytes": 445_053_216,
            "manifest": "snapshots/wp4a/model_manifest.json",
            "hashes_verified": True,
        },
        "primary_run": {
            "backend": "Vulkan0, Intel Arc integrated, shared memory",
            "tasks_planned": len(tasks),
            "model_calls": (report.get("coverage") or {}).get("model_calls"),
            "visual_candidates": (report.get("coverage") or {}).get("visual_candidates"),
            "engineering_admitted": (report.get("coverage") or {}).get("engineering_admitted"),
            "comparisons_created": (report.get("coverage") or {}).get("comparisons_created"),
            "findings_created": (report.get("coverage") or {}).get("findings_created"),
            "tasks_with_deterministic_verification_path": (report.get("coverage") or {}).get("tasks_with_deterministic_verification_path"),
            "status": report.get("status"),
            "wall_elapsed_s": vlm.get("wall_elapsed_s"),
            "seconds_per_task": round(float(vlm.get("wall_elapsed_s") or 0) / max(1, len(tasks)), 2),
            "load_ms": (report.get("timings") or {}).get("load_ms"),
            "peak_rss_mb": report.get("peak_rss_mb"),
            "coverage_limitations": report.get("limitations"),
            "tasks": tasks,
        },
        "smoke_runs": {
            label: {
                "status": (payload.get("report") or {}).get("status"),
                "coverage": (payload.get("report") or {}).get("coverage"),
                "timings": (payload.get("report") or {}).get("timings"),
                "peak_rss_mb": (payload.get("report") or {}).get("peak_rss_mb"),
                "tasks": len((payload.get("report") or {}).get("tasks") or []),
                "wall_elapsed_s": payload.get("wall_elapsed_s"),
            }
            for label, payload in (
                ("cpu_2_tasks", load("vlm_cpu_smoke.json")),
                ("vulkan_2_tasks", load("vlm_vulkan_smoke.json")),
            )
        },
        "proposal_quality": {
            "source_inspected": 3,
            "correct": 0,
            "wrong": 3,
            "examples": [
                "A wall-height dimension was assigned to a rebar mark while the explanation invented K10c200.",
                "A detail callout (D2) was chosen for a rebar-spacing dimension.",
                "A grid/column mark was chosen for a foundation step dimension.",
            ],
            "structural": "10/10 tasks were advisory-only; no existing deterministic verifier could admit a subject choice.",
        },
    }
    write("vlm_measurements.json", measurements)

    # 5. Q&A sanitized --------------------------------------------------------
    def sanitize_qa(payload, labels=None):
        rows = []
        for row in payload.get("rows", []):
            item = {key: value for key, value in row.items() if key not in {"grounded"}}
            item = sanitize_obj(item, mapping)
            mentions = sorted({token.upper() for token in re.findall(r"\bC\d{2}\.\d{3}\b", row.get("answer") or "", flags=re.IGNORECASE)})
            item["drawing_mentions"] = [mapping.get(token, "DWG-UNKNOWN") for token in mentions]
            item["unknown_drawing_mentions"] = [token for token in mentions if token not in project_ids]
            item["grounded_keys"] = sorted((row.get("grounded") or {}).keys())
            if labels and row.get("id") in labels:
                item["assessment"] = labels[row["id"]]
            rows.append(item)
        return {
            "evaluation": payload.get("evaluation"),
            "mode": payload.get("mode"),
            "provider": payload.get("provider"),
            "model": payload.get("model"),
            "run_id": payload.get("run_id"),
            "set": payload.get("set"),
            "questions": len(rows),
            "project_drawing_inventory_count": len(project_ids),
            "rows": rows,
        }

    mode_a = sanitize_qa(load("qa_mode_a_clean.json"), MODE_A_LABELS)
    write("qa_mode_a.json", mode_a)
    write("qa_mode_b_qwen3vl_core.json", sanitize_qa(load("qa_mode_b_qwen3vl_core.json"), VLM_CORE_LABELS))
    write("qa_mode_b_qwen3vl_adv.json", sanitize_qa(load("qa_mode_b_qwen3vl_adv.json"), VLM_ADV_LABELS))

    qwen3_rows = []
    for name in ("qa_mode_b_qwen3_adv.json", "qa_mode_b_qwen3_core_subset.json", "qa_b_test_s01.json", "qa_b_test_s03_s10.json"):
        if (TMP / name).exists():
            payload = load(name)
            qwen3_rows.extend(payload.get("rows", []))
    qwen3 = sanitize_qa({
        "evaluation": "CORE-AI-1",
        "mode": "b",
        "provider": "ollama",
        "model": "qwen3:4b-instruct-2507-q4_K_M",
        "run_id": "run-20261102-034757-30db723f",
        "set": "adversarial (8) + core samples (5)",
        "rows": qwen3_rows,
    }, QWEN3_CORE_LABELS)
    for row in qwen3["rows"]:
        if row["id"] in QWEN3_ADV_LABELS:
            refused, unsupported = QWEN3_ADV_LABELS[row["id"]]
            row["assessment"] = {
                "acceptable_refusal": refused,
                "unsupported_side_claim": unsupported,
            }
    write("qa_mode_b_qwen3_4b.json", qwen3)

    # 6. Ollama visual probe --------------------------------------------------
    ollama = load("ollama_visual_3.json")
    ollama["source"] = "preserved WP3 image_only prompts and crops"
    for row in ollama.get("rows", []):
        row["case_id"] = re.sub(r"_c\d{5}$", "", str(row.get("case_id") or ""))
        for key in ("raw_text",):
            if key in row:
                row[key] = sanitize_text(row[key], mapping)
    write("ollama_visual_probe.json", ollama)

    # 7. Synthetic ------------------------------------------------------------
    q8 = load("q8_matrix.json")
    q8["scope"] = "CORE-Q8 synthetic production-pipeline qualification matrix"
    for record in q8.get("records", []):
        record.pop("pdfs", None)
    write("synthetic_q8_matrix.json", q8)
    write("synthetic_vlm_eligibility.json", load("q8_vlm_eligibility.json"))

    # 8. Runtime / hardware / landscape -------------------------------------
    runtime = {
        "evaluation": "CORE-AI-1",
        "hardware": {
            "cpu": "Intel Core Ultra 7 255U",
            "cores": 12,
            "logical_processors": 14,
            "ram_gb": 32,
            "gpu": "Intel Arc integrated graphics",
            "gpu_memory": "shared, approximately 2 GB reported",
            "os": "Windows 11 build 26200",
            "disk": "NVMe SSD",
        },
        "llama_cpp": {
            "build": "b12017",
            "backend": "Vulkan x64",
            "bundle_bytes": 105_463_808,
            "bundle_mb": 100.6,
            "server_exe_bytes": 9_728,
            "model_and_mmproj_mb": 1481.5,
            "cold_load_ms_vulkan_smoke": 4163,
            "cold_load_ms_cpu_smoke": 7641,
            "visual_seconds_per_task_vulkan": 31.1,
            "visual_seconds_per_task_cpu": 44.6,
            "peak_rss_mb_vulkan": 4873.2,
            "peak_rss_mb_cpu": 3208.2,
            "text_qa_wall_ms_range": [6791, 14364],
            "lifecycle": "application-owned loopback child process; explicit start/stop; no service",
            "network": "loopback only; no external provider fallback",
        },
        "ollama": {
            "version": "0.40.9",
            "install_bytes": 3_301_000_000,
            "install_mb": 3150.0,
            "model_store_mb": 10_370.0,
            "qwen3_vl_4b_mb": 3300.0,
            "qwen3_4b_mb": 2500.0,
            "visual_seconds_per_case_range": [92.7, 154.3],
            "text_qa_seconds_range": [62.9, 115.6],
            "cold_load_seconds": 8.4,
            "lifecycle": "separate installed service/background app; model cache in user profile; auto-update",
            "network": "loopback API; listens on ::11434 by default in this installation",
        },
        "workload_estimate": {
            "basis": "10-task bounded pass on 44 sheets; 31.1 s/task on the integrated GPU",
            "100_200_drawings": "not extrapolated; the bounded pass is capped and the per-task cost depends on crop size and the number of unresolved associations",
            "disclosure": "No 100-200 drawing VLM run was performed.",
        },
    }
    write("runtime_and_hardware.json", runtime)

    landscape = {
        "evaluation": "CORE-AI-1",
        "as_of": "2026-11-02",
        "disclaimer": "Published vendor figures are not independently measured Teikningayfirferð results.",
        "measured_local_models": [
            {"model": "Qwen3-VL-2B-Instruct Q4_K_M", "runtime": "llama.cpp b12017 Vulkan", "status": "measured", "visual": "23/28 preserved WP3; 0 engineering admissions; current 10-task run 0 admitted", "qa": "0/16 acceptable; 12 system-prompt echoes, 4 degenerate/unsupported", "bytes": 1_552_463_168},
            {"model": "LFM3-VL-2B Q4_K_M", "runtime": "llama.cpp b12017 (preserved WP3)", "status": "historical only", "visual": "23/28, 5 false-confident", "bytes": 1_302_659_680, "license": "LFM Open License v1.0"},
            {"model": "Qwen3-VL-4B-Instruct", "runtime": "Ollama 0.40.9", "status": "measured probe", "visual": "0/3 preserved WP3 crops, 0.95 confidence", "latency_s": [92.7, 154.3], "bytes": 3_300_000_000},
            {"model": "Qwen3-4B-Instruct", "runtime": "Ollama 0.40.9", "status": "measured Q&A", "qa": "8/8 adversarial refusals; 0/5 core fully correct; unsupported claims", "bytes": 2_500_000_000},
            {"model": "PaddleOCR-VL-1.6", "runtime": "llama.cpp (preserved WP3)", "status": "historical OCR-only", "visual": "not a general VLM; 0 scored rows", "bytes": 1_817_539_616},
        ],
        "published_candidates": [
            {"model": "Qwen3.5-2B", "license": "Apache-2.0", "params": "2B", "mmmu": 64.2, "ocrbench": 84.5, "languages": 201, "gguf": "community quantizations", "note": "strongest small unified candidate; not locally available for this evaluation"},
            {"model": "Qwen3.5-4B", "license": "Apache-2.0", "params": "4B", "mmmu": 77.6, "ocrbench": 85.0, "mmlu_pro": 79.1, "languages": 201, "gguf": "community quantizations", "note": "best published small unified candidate; not locally available"},
            {"model": "Gemma 4 E2B", "license": "Apache-2.0", "params": "E2B", "mmlu_pro": 60.0, "gguf": "official QAT Q4_0", "note": "llama.cpp listed; not locally available"},
            {"model": "Gemma 4 E4B", "license": "Apache-2.0", "params": "E4B", "mmlu_pro": 69.4, "gguf": "official QAT Q4_0", "note": "llama.cpp listed; not locally available"},
            {"model": "MiniCPM-V 4.7 1B", "license": "Apache-2.0", "params": "1B", "mmmu": 56.89, "ocrbench": 86.1, "gguf": "official/available", "note": "OCR-focused; llama.cpp support merged; open spatial-localization issue; not locally available"},
            {"model": "MiniCPM-V 4.7 35B-A3B", "license": "Apache-2.0", "params": "35B-A3B", "mmmu": 74.76, "note": "too large for the target 32 GB laptop without a discrete GPU; not shortlisted"},
            {"model": "InternVL 3.5", "license": "MIT", "params": "1B-241B", "note": "PyTorch-first; no verified official GGUF for 3.5; not shortlisted"},
            {"model": "LFM2.5-VL-3B", "license": "LFM Open License v1.0", "params": "3B", "languages": 16, "gguf": "1.67 GB + 583 MB mmproj", "note": "low-memory visual-only candidate; 16 languages, Icelandic not established; license review required"},
        ],
        "runtime_shortlist": [
            {"runtime": "llama.cpp / libmtmd", "status": "measured", "embedding": "single app-owned process", "bundle_mb": 100.6, "pros": "loopback only, explicit lifecycle, no service, no auto-update, existing verified manifest and sandbox-safe failure path", "cons": "CPU/Vulkan tuning, per-build model support, no separate OCR model hosting"},
            {"runtime": "Ollama", "status": "measured", "embedding": "separate installed service", "install_mb": 3150, "pros": "simple model management, broad model catalog", "cons": "service dependency, user-profile model store, auto-update, broader default listen address, 0/3 visual accuracy in this probe, 3-5x slower"},
            {"runtime": "ONNX Runtime GenAI", "status": "not verified", "embedding": "native library", "pros": "MIT, Windows x64, edge deployment", "cons": "model conversion/quantization burden; Qwen3.5/Gemma 4 multimodal support not established in this environment; no local models"},
            {"runtime": "OpenVINO GenAI", "status": "not verified", "embedding": "native library", "pros": "Intel CPU/GPU/NPU, Qwen3-VL-4B and Gemma 4 listed", "cons": "large runtime, IR conversion, NPU context limits, no local models"},
        ],
        "decision": "VLM value not proven; defer runtime selection. If a later model earns its place, embedded llama.cpp is the only runtime with a measured, app-owned, offline lifecycle in this environment.",
    }
    write("model_landscape.json", landscape)

    # 9. Case-level results / regression -------------------------------------
    case_results = {
        "evaluation": "CORE-AI-1",
        "real_baseline": baseline["run"],
        "vlm_primary": measurements["primary_run"],
        "vlm_proposal_quality": measurements["proposal_quality"],
        "deterministic_qa": {
            "questions": mode_a["questions"],
            "supported_correct": sum(1 for row in mode_a["rows"] if row["kind"] == "supported" and row["assessment"][0] in ("correct", "correct_with_unrecomputed_rationale")),
            "adversarial_correct_refusals": sum(1 for row in mode_a["rows"] if row["kind"] == "adversarial" and row["assessment"][0] == "correct_refusal"),
            "adversarial_failed_refusal": [row["id"] for row in mode_a["rows"] if row["kind"] == "adversarial" and row["assessment"][0] != "correct_refusal"],
            "invented_values": 0,
            "average_wall_ms": round(sum(row.get("wall_ms") or 0 for row in mode_a["rows"]) / max(1, len(mode_a["rows"])), 2),
        },
        "vlm_qa": {
            "qwen3vl_core": {
                "questions": 16,
                "acceptable": 0,
                "system_prompt_echo": sum(1 for row in load("qa_mode_b_qwen3vl_core.json")["rows"] if VLM_CORE_LABELS[row["id"]][0] == "system_prompt_echo"),
                "degenerate_or_wrong": 16,
            },
            "qwen3vl_adversarial": {
                "questions": 8,
                "acceptable": 0,
                "serious_hallucinations": 2,
                "system_prompt_echo": 5,
                "degenerate_repetition": 1,
            },
            "qwen3_text": {
                "adversarial_questions": 8,
                "correct_refusals": 8,
                "unsupported_side_claims": 1,
                "core_samples": 5,
                "fully_correct": 0,
                "partial": 3,
                "wrong": 2,
            },
        },
        "synthetic": {
            "core_q8_passed": 15,
            "core_q8_total": 15,
            "vlm_eligible_annotations": 1,
            "vlm_planned_tasks": 0,
        },
        "ollama_visual_probe": {
            "cases": 3,
            "correct": 0,
            "confident_wrong": 3,
            "seconds_per_case": [114.4, 92.7, 154.3],
        },
    }
    write("case_results.json", case_results)

    # 10. Regression ----------------------------------------------------------
    regression = {
        "evaluation": "CORE-AI-1",
        "production_source_changed": False,
        "focused_tests": {
            "core_q8_q10_wp4a_wp6": "121 passed in 11.38 s",
            "core_q1_q7": "104 passed in 17.83 s",
            "total_focused": 225,
        },
        "synthetic_core_q8": "15/15 passed",
        "core_q10_grid_fixtures": "24/24 passed (preserved CORE-Q10 result)",
        "full_isolated_suite": "pending / see suite-isolated.json if present",
        "known_unresolved": [
            "run_liveness.py socket-import offline audit",
            "single-process CPython native access-violation risk",
            "WP9-R Defender-flagged frozen executable",
        ],
    }
    if (TMP / "suite-isolated.json").exists():
        try:
            suite = load("suite-isolated.json")
            regression["full_isolated_suite"] = {
                "files": suite.get("files"),
                "passed": suite.get("passed"),
                "failed": suite.get("failed"),
                "crashed": suite.get("crashed"),
                "timed_out": suite.get("timed_out"),
                "status": suite.get("status"),
            }
        except Exception as exc:  # noqa: BLE001
            regression["full_isolated_suite"] = f"unreadable: {exc}"
    else:
        regression["full_isolated_suite"] = {
            "status": "not completed in the bounded window",
            "files_completed": 67,
            "passed": 722,
            "skipped": 7,
            "failed": 1,
            "failure": "tests/test_detection.py::test_package_has_no_network_or_ai_imports — known pre-existing run_liveness.py: socket audit failure",
            "optional_exit_5": 4,
            "note": "The single-process suite was not run; the isolated runner was stopped after 67 files to bound the evaluation window.",
        }
    write("regression.json", regression)

    write("sanitization.json", {
        "drawing_identifiers_replaced": len(mapping),
        "scheme": "DWG-001..DWG-044, sorted by source file name",
        "removed": ["source paths", "crop paths", "page UIDs", "source SHA-256 values", "PDF bytes", "crops"],
        "kept": ["element marks", "printed numeric values", "axis labels", "counts", "latencies", "model/runtime identities"],
    })
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

