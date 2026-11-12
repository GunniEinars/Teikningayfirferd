"""Parent process for the CR29 orphan test.

The focused test starts this helper, reads the live inference-worker PID, kills
the helper, and verifies that the worker exits through its parent-death watch.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from tests._cr29_worker_support import make_isolated, make_request


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    root = Path(args[0]) if args else Path("cr29-parent")
    engine, _scratch = make_isolated(root, timeout_s=5.0, startup_timeout_s=30.0)
    try:
        result = engine.recognize(make_request(page_uid="cr29-parent", region_id="first"))
        metrics = engine.worker_metrics()
        print(
            json.dumps(
                {
                    "ok": True,
                    "worker_pid": metrics.get("worker_pid"),
                    "worker_child_pid": metrics.get("worker_child_pid"),
                    "worker_starts": metrics.get("worker_starts"),
                    "lines": len(result.lines),
                }
            ),
            flush=True,
        )
        # Stay alive while the test kills this process. The child's parent-death
        # watch is the only cleanup mechanism that can run after a hard kill.
        time.sleep(120.0)
        return 0
    finally:
        engine.close()


if __name__ == "__main__":
    raise SystemExit(main())
