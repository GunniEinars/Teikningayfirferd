"""Stage 4C-1R2 — reopen a durable V2 database in a separate OS process.

Run by ``tests/test_v2_stage4c1r2_accounting.py`` only against a disposable
synthetic SQLite file. It reads the persisted run and prints the production
``provider_accounting()`` projection as JSON, proving the accounting envelope is
reconstructed from durable state after a fresh-process reopen (not from in-memory
objects or mocks).

    python tools/v2_stage4c1r2_accounting_reopen.py <db_path> <run_id>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bim_engine.storage import Database  # noqa: E402
from bim_engine.v2_durable import V2DurableRun  # noqa: E402


def main(argv):
    db_path, run_id = argv[1:3]
    db = Database(Path(db_path))
    try:
        durable = V2DurableRun(db, run_id)
        print(json.dumps({
            "accounting": durable.provider_accounting(),
            "provider_request_count": durable.provider_request_count(),
            "checkpoint_status": durable.checkpoint().status,
            "attempt_format_version": durable.provider_accounting()[
                "attempt_format_version"
            ],
        }, sort_keys=True))
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
