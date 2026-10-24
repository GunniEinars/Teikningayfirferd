"""Stage 4C-1R — real-process crash inside an uncertain-release transaction.

Run in a **separate OS process** (never imported by the engine):

    python tools/v2_stage4c1r_release_crash.py <db_path> <run_id> <fingerprint> <reason>

The helper executes the production ``release_uncertain`` transition and is killed
at the audit-insert step, i.e. after the state ``UPDATE`` but before the write
transaction commits. A fresh process must then observe the original ``uncertain``
row and **no** audit event: SQLite atomicity means a crash cannot produce a
successful release without its audit record.

Only disposable synthetic data is touched.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import bim_engine.v2_durable as durable_module  # noqa: E402
from bim_engine.storage import Database  # noqa: E402
from bim_engine.v2_durable import V2DurableRun  # noqa: E402


def _crash_inside_transaction(*args, **kwargs):
    # The caller's BEGIN IMMEDIATE transaction is still open; a hard exit gives
    # SQLite no COMMIT, so the state update must be rolled back.
    os._exit(0)


def main(argv):
    db_path, run_id, fingerprint, reason = argv[1:5]
    durable_module._insert_release_audit = _crash_inside_transaction
    db = Database(Path(db_path))
    try:
        V2DurableRun(db, run_id).release_uncertain(
            request_fingerprint=fingerprint, reason=reason,
        )
    finally:
        # Unreachable when the injected crash fires.
        db.close()
    print("release committed without crashing")
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
