"""CORE-Q10 reproducible synthetic fixture matrix (production pipeline).

The fixture cases themselves live in
``bim_review_engine/tests/test_core_q10_grid_axes.py``: every case writes a real
PDF through the production extraction/indexing path and asserts the read-only
classifier result. This tool runs that file in a fresh process and records the
collected case ids and pass/fail counts as JSON evidence.

Usage:
    python fixture_matrix.py --out <json>
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ENGINE = REPO / "bim_review_engine"
TEST_FILE = "tests/test_core_q10_grid_axes.py"

SUMMARY_RE = re.compile(
    r"(?:(?P<passed>\d+) passed)?"
    r"(?:, )?(?:(?P<skipped>\d+) skipped)?"
    r"(?:, )?(?:(?P<failed>\d+) failed)?"
    r"(?:, )?(?:(?P<errors>\d+) error)?"
)


def _counts(output: str) -> dict[str, int]:
    for line in reversed(output.splitlines()):
        if " passed" not in line and " failed" not in line and " error" not in line:
            continue
        match = SUMMARY_RE.search(line)
        if match:
            return {
                "passed": int(match.group("passed") or 0),
                "skipped": int(match.group("skipped") or 0),
                "failed": int(match.group("failed") or 0),
                "errors": int(match.group("errors") or 0),
            }
    return {"passed": 0, "skipped": 0, "failed": 0, "errors": 0}


def _run(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "pytest", TEST_FILE, "-q", "-p", "no:cacheprovider", *args],
        cwd=str(ENGINE),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=900,
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    collected = _run(["--collect-only"])
    cases = [
        line.strip()
        for line in (collected.stdout or "").splitlines()
        if "::" in line and not line.strip().startswith("[")
    ]
    completed = _run([])
    output = (completed.stdout or "") + (completed.stderr or "")
    counts = _counts(output)
    payload = {
        "scope": "CORE-Q10 synthetic production-pipeline grid-axis fixture matrix",
        "test_file": f"bim_review_engine/{TEST_FILE}",
        "collection_exit_code": collected.returncode,
        "run_exit_code": completed.returncode,
        "cases": cases,
        "case_count": len(cases),
        "counts": counts,
        "tail": "\n".join(output.strip().splitlines()[-8:]),
        "note": (
            "Each case writes a real PDF and runs extraction/indexing before the "
            "read-only classifier. No classification result is injected directly."
        ),
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"case_count": payload["case_count"], **counts}, indent=1))
    return 0 if completed.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
