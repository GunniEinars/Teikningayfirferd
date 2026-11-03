"""Summarize the preserved WP3 local-VLM benchmark JSON without modifying it."""

from __future__ import annotations

import json
import os
from pathlib import Path

BASE = Path(os.environ.get("WP3_RESULTS_ROOT", r"C:\Users\goe\wp3_vlm_benchmark\results"))
OUT = Path(os.environ.get(
    "CORE_AI_1_WP3_SUMMARY",
    r"C:\Users\goe\AppData\Local\Temp\kilo\core_ai_1\historical_wp3_summary.json",
))


def main() -> int:
    summary = {"source": str(BASE), "models": {}}
    for name in ("benchmark_qwen3vl.json", "benchmark_lfm3.json", "benchmark_paddle.json"):
        path = BASE / name
        if not path.exists():
            summary["models"][name] = {"status": "missing"}
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        rows = data.get("rows") or []
        scored = [row for row in rows if row.get("correct") is not None]
        by_family: dict[str, dict] = {}
        for row in rows:
            family = str(row.get("family") or "unknown")
            cell = by_family.setdefault(family, {"n": 0, "scored": 0, "correct": 0})
            cell["n"] += 1
            if row.get("correct") is not None:
                cell["scored"] += 1
                if row.get("correct"):
                    cell["correct"] += 1
        summary["models"][name] = {
            "model_label": data.get("model_label"),
            "load_ms": data.get("load_ms"),
            "peak_rss_mb": data.get("peak_rss_mb"),
            "rows": len(rows),
            "scored": len(scored),
            "correct": sum(1 for row in scored if row.get("correct") is True),
            "incorrect": sum(1 for row in scored if row.get("correct") is False),
            "abstained": sum(1 for row in rows if row.get("abstained") is True),
            "false_confident": sum(1 for row in rows if row.get("false_confident") is True),
            "by_family": by_family,
            "results": [
                {
                    "case_id": __import__("re").sub(r"_c\d{5}$", "", str(row.get("case_id") or "")),
                    "variant": row.get("variant"),
                    "ground_truth": row.get("ground_truth"),
                    "selected": row.get("selected"),
                    "correct": row.get("correct"),
                    "classification": row.get("classification"),
                    "false_confident": row.get("false_confident"),
                    "abstained": row.get("abstained"),
                    "confidence": (row.get("parsed") or {}).get("confidence"),
                }
                for row in rows
            ],
        }
    OUT.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        name: {
            "rows": item.get("rows"),
            "scored": item.get("scored"),
            "correct": item.get("correct"),
            "incorrect": item.get("incorrect"),
            "false_confident": item.get("false_confident"),
            "peak_rss_mb": item.get("peak_rss_mb"),
        }
        for name, item in summary["models"].items()
    }, indent=2))
    print("out", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

