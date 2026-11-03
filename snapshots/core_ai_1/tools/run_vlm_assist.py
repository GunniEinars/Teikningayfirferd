"""CORE-AI-1 evaluation-only runner for the existing bounded VLM assist pass.

This tool does not change production behaviour. It calls the same production
``run_vlm_assist`` entry point the bridge exposes, with an explicit isolated data
directory and the verified local manifest.

Usage:
  python snapshots/core_ai_1/tools/run_vlm_assist.py \
    --data-dir <isolated data dir> --run-id <id> \
    --manifest <snapshots/wp4a/model_manifest.json> \
    --max-tasks 10 --gpu-layers 0 --out <json>
"""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--max-tasks", type=int, default=10)
    parser.add_argument("--per-page", type=int, default=1)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--gpu-layers", type=int, default=0)
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--timeout", type=float, default=180.0)
    parser.add_argument("--no-cache", action="store_true")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    from bim_engine.config import Config
    from bim_engine.storage import Database
    from bim_engine.vlm_assist import run_vlm_assist

    data = Path(args.data_dir).resolve()
    if "LOCALAPPDATA" in str(data).upper() and "TEIKNINGAYFIRFERD" in str(data).upper():
        raise SystemExit("refusing the installed production data directory")
    cfg = Config(
        data_dir=data,
        native_dimension_comparison_enabled=True,
        local_vlm_enabled=True,
        local_vlm_manifest=Path(args.manifest).resolve(),
        local_vlm_max_tasks=args.max_tasks,
        local_vlm_per_page=args.per_page,
        local_vlm_gpu_layers=args.gpu_layers,
        local_vlm_threads=args.threads,
        local_vlm_timeout_s=args.timeout,
    )
    db = Database(cfg.db_path)
    started = time.perf_counter()
    try:
        report = run_vlm_assist(
            db,
            cfg,
            args.run_id,
            max_tasks=args.max_tasks,
            per_page=args.per_page,
            limit=args.limit,
            use_cache=not args.no_cache,
            verify_sources=True,
        )
    finally:
        db.close()
    elapsed = time.perf_counter() - started
    payload = {
        "evaluation": "CORE-AI-1",
        "runner": "run_vlm_assist.py",
        "as_run": {
            "data_dir": str(data),
            "run_id": args.run_id,
            "manifest": str(Path(args.manifest).resolve()),
            "max_tasks": args.max_tasks,
            "per_page": args.per_page,
            "limit": args.limit,
            "gpu_layers": args.gpu_layers,
            "threads": args.threads,
            "timeout_s": args.timeout,
            "use_cache": not args.no_cache,
        },
        "wall_elapsed_s": round(elapsed, 3),
        "report": report.to_dict(),
        "pid": os.getpid(),
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(json.dumps({
        "status": report.status,
        "coverage": report.coverage,
        "timings": report.timings,
        "peak_rss_mb": report.peak_rss_mb,
        "wall_elapsed_s": payload["wall_elapsed_s"],
        "out": str(out),
    }, indent=2, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
