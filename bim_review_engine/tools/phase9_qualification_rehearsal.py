"""Gate-0 W4 - run the offline end-to-end rehearsal and write a sanitized artifact.

Offline only: the rehearsal drives the sanctioned V2 path with an instrumented mock.
It never calls a provider and writes only into an authorized synthetic root.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from tests._v2_phase9_rehearsal import run_rehearsal


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-dir", required=True, help="authorized synthetic root")
    parser.add_argument("--out", required=True, help="sanitized report path (JSON)")
    args = parser.parse_args()
    report = run_rehearsal(Path(args.base_dir))
    Path(args.out).write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(json.dumps({
        "pages": report["pages"], "passes": report["passes"],
        "engineering": report["engineering"], "coverage": report["coverage"],
        "live_calls": report["live_calls"],
    }, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
