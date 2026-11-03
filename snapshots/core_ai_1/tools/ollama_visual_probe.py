"""Evaluation-only Ollama visual A/B probe on preserved WP3 crops.

This does not change production code. It reuses the exact WP3 prompt text and
crop images that already exist locally, calls the already-installed Ollama
runtime, and compares the selection with the preserved WP3 ground truth.
"""

from __future__ import annotations

import argparse
import os
import base64
import json
import re
import time
import urllib.request
from pathlib import Path

RESULTS = Path(os.environ.get("WP3_RESULTS_ROOT", r"C:\Users\goe\wp3_vlm_benchmark\results"))


def _post(url: str, body: dict, timeout_s: float) -> dict:
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        url, data=data, method="POST", headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=timeout_s) as response:
        return json.loads(response.read().decode("utf-8"))


def _parse_json(text: str) -> dict:
    try:
        value = json.loads(text)
        return value if isinstance(value, dict) else {}
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text or "", flags=re.DOTALL)
        if match:
            try:
                value = json.loads(match.group(0))
                return value if isinstance(value, dict) else {}
            except json.JSONDecodeError:
                return {}
    return {}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="qwen3-vl:4b-instruct")
    parser.add_argument("--cases", default="A01_heb160,A05_opening,C02_cover")
    parser.add_argument("--out", required=True)
    parser.add_argument("--timeout", type=float, default=300.0)
    args = parser.parse_args()

    benchmark = json.loads((RESULTS / "benchmark_qwen3vl.json").read_text(encoding="utf-8"))
    manifest = json.loads((RESULTS / "crop_manifest.json").read_text(encoding="utf-8"))
    def _prefix(case_id: str) -> str:
        return re.sub(r"_c\d{5}$", "", str(case_id))

    crop_by_case = {_prefix(row["case_id"]): row for row in manifest}
    rows_by_case: dict[str, dict] = {}
    for row in benchmark.get("rows") or []:
        if row.get("variant") == "image_only":
            rows_by_case.setdefault(_prefix(row["case_id"]), row)

    outputs = []
    for case_id in [item.strip() for item in args.cases.split(",") if item.strip()]:
        row = rows_by_case.get(case_id)
        crop = crop_by_case.get(case_id)
        if not row or not crop:
            outputs.append({"case_id": case_id, "status": "missing_source"})
            continue
        crop_path = Path(crop["output"])
        if not crop_path.exists():
            outputs.append({"case_id": case_id, "status": "missing_crop"})
            continue
        image_b64 = base64.b64encode(crop_path.read_bytes()).decode("ascii")
        body = {
            "model": args.model,
            "stream": False,
            "think": False,
            "format": "json",
            "messages": [
                {
                    "role": "user",
                    "content": row["prompt_text"],
                    "images": [image_b64],
                }
            ],
            "options": {"temperature": 0, "num_predict": 128, "num_ctx": 8192},
        }
        started = time.perf_counter()
        try:
            payload = _post("http://127.0.0.1:11434/api/chat", body, args.timeout)
            wall_ms = int((time.perf_counter() - started) * 1000)
            text = (payload.get("message") or {}).get("content") or ""
            parsed = _parse_json(text)
            selected = parsed.get("selected_candidate_id")
            outputs.append({
                "case_id": case_id,
                "status": "ok",
                "ground_truth": row.get("ground_truth"),
                "selected": selected,
                "correct": selected == row.get("ground_truth"),
                "abstained": selected == "__ABSTAIN__" or bool(parsed.get("abstain")),
                "confidence": parsed.get("confidence"),
                "explanation": parsed.get("explanation"),
                "raw_text": text,
                "wall_ms": wall_ms,
                "load_duration_ns": payload.get("load_duration"),
                "prompt_eval_count": payload.get("prompt_eval_count"),
                "eval_count": payload.get("eval_count"),
                "eval_duration_ns": payload.get("eval_duration"),
            })
        except Exception as exc:  # noqa: BLE001
            outputs.append({
                "case_id": case_id,
                "status": "error",
                "error": f"{type(exc).__name__}: {exc}",
                "wall_ms": int((time.perf_counter() - started) * 1000),
            })
        print(json.dumps({k: outputs[-1].get(k) for k in ("case_id", "status", "selected", "correct", "wall_ms")}, ensure_ascii=False))

    payload = {
        "evaluation": "CORE-AI-1",
        "provider": "ollama",
        "model": args.model,
        "source": "preserved WP3 image_only prompts and crops",
        "rows": outputs,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"out": str(out), "rows": len(outputs)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

