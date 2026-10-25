"""Stage 4C-2 — real-process crash helper for concurrent V2 worker reservations.

Run in a **separate OS process** (never imported by the engine) so the crash is
genuine, not simulated in-process::

    python tools/v2_stage4c2_worker_crash.py <data_dir> <run_id>

The helper opens the already-planned disposable run, reserves several external
provider attempts **concurrently** through the production durable ledger, waits
until every worker has persisted its in-flight intent, and then hard-exits before
any response can be committed.  A subsequent fresh process can therefore prove
that crash recovery marks exactly those possibly-transmitted requests
``uncertain`` and never re-sends them automatically.

Only disposable synthetic data is touched: the helper enforces the same DEV gate
and synthetic-root allowlist as the runtime it simulates a crash for.
"""

from __future__ import annotations

import os
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bim_engine.config import Config  # noqa: E402
from bim_engine.storage import Database  # noqa: E402
from bim_engine.v2_dev_runtime import (  # noqa: E402
    authorize_synthetic_data_dir,
    require_dev,
)
from bim_engine.v2_durable import V2DurableRun  # noqa: E402

WORKERS = 4


def main(argv: list[str]) -> int:
    data_dir, run_id = argv[1], argv[2]
    require_dev()
    authorize_synthetic_data_dir(data_dir)
    cfg = Config(data_dir=Path(data_dir))
    db = Database(cfg.db_path)
    db.init_schema()
    barrier = threading.Barrier(WORKERS)
    errors: list[str] = []
    lock = threading.Lock()

    def reserve(index: int) -> None:
        worker_db = Database.open_worker(cfg.db_path)
        try:
            worker = V2DurableRun(worker_db, run_id, ensure_schema=False)
            barrier.wait(timeout=30)
            state = worker.begin_provider_attempt(
                f"crash-reservation-{index}",
                content_key=f"crash-content-{index}",
                provider_live=True,
            )
            if state != "started":
                with lock:
                    errors.append(f"worker {index}: {state}")
        finally:
            worker_db.close()

    threads = [
        threading.Thread(target=reserve, args=(i,), name=f"crash-worker-{i}")
        for i in range(WORKERS)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    if errors:
        print("; ".join(errors))
        return 2
    # Every reservation is durably in flight. Hard crash: no cleanup, no graceful
    # database close, no atexit handler.
    sys.stdout.write("reserved\n")
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
