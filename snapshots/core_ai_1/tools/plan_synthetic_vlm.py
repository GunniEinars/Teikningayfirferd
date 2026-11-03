"""Count VLM-eligible tasks on the CORE-Q8 synthetic production-pipeline cases."""

from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> int:
    work = Path(sys.argv[1])
    out_path = Path(sys.argv[2])
    from bim_engine.storage import Database
    from bim_engine.vlm_assist import plan_vlm_tasks

    rows = []
    for case_dir in sorted(path for path in work.iterdir() if path.is_dir()):
        db_path = case_dir / "data" / "bim_review.sqlite3"
        if not db_path.exists():
            continue
        db = Database(db_path)
        try:
            run = db.conn.execute(
                "SELECT run_id FROM runs ORDER BY created_at DESC LIMIT 1"
            ).fetchone()
            if not run:
                rows.append({"case": case_dir.name, "status": "no_run"})
                continue
            plan = plan_vlm_tasks(db, str(run[0]), max_tasks=20, per_page=2, verify_sources=True)
            rows.append({
                "case": case_dir.name,
                "eligibility": plan.eligibility,
                "planned": len(plan.tasks),
                "verification_classes": sorted({
                    str((task.priority or {}).get("verification_class") or "")
                    for task in plan.tasks
                }),
                "verification_paths": sum(
                    1 for task in plan.tasks
                    if (task.priority or {}).get("verification_class") == "deterministic_admission_path"
                ),
            })
        finally:
            db.close()
    payload = {
        "scope": "CORE-Q8 synthetic cases, VLM eligibility probe (no model call)",
        "cases": len(rows),
        "rows": rows,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
