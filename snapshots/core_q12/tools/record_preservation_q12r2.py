"""Record the CORE-Q12R2 working-tree baseline and touched-path hashes.

Usage:
    python snapshots/core_q12/tools/record_preservation_q12r2.py \
        --out snapshots/core_q12/data/preservation-q12r2.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[3]
Q12R2_PATHS = (
    "CORE_Q12_CROSS_PAGE_GRID_CORRESPONDENCE_RESULT.md",
    "ARCHITECTURE.md",
    "CHANGELOG.md",
    "TESTING.md",
    "README.md",
    "bim_review_engine/bim_engine/grid_correspondence.py",
    "bim_review_engine/tests/_core_q12_fixture.py",
    "bim_review_engine/tests/_core_q10_fixture.py",
    "bim_review_engine/tests/test_core_q12_grid_correspondence.py",
    "bim_review_engine/tests/test_core_q12_reconciliation.py",
    "snapshots/core_q12/README.md",
    "snapshots/core_q12/adversarial-checks.json",
    "snapshots/core_q12/data/correspondence-package.json",
    "snapshots/core_q12/data/summary.json",
    "snapshots/core_q12/data/q12r-blocker-reproduction.json",
    "snapshots/core_q12/data/sqlite-sidecar-observation.json",
    "snapshots/core_q12/tools/build_correspondence_package.py",
    "snapshots/core_q12/tools/verify_correspondence_package.py",
    "snapshots/core_q12/tools/build_blocker_reproduction.py",
    "snapshots/core_q12/tools/observe_sqlite_sidecars.py",
    "snapshots/core_q12/tools/record_preservation_q12r2.py",
)


def _git(*args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=REPO,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return result.stdout


def _sha256(path: Path) -> str | None:
    if not path.is_file():
        return None
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    status = _git("status", "--porcelain=v1")
    modified = [line for line in status.splitlines() if line[:2].strip() == "M"]
    untracked = [line for line in status.splitlines() if line.startswith("??")]
    payload: dict[str, Any] = {
        "version": "1.0.0",
        "scope": "CORE-Q12 family preserved repository baseline and touched-path hashes",
        "branch": _git("branch", "--show-current").strip(),
        "head": _git("rev-parse", "HEAD").strip(),
        "q11_checkpoint": "631148bacb709a8a250dfd6ff7db3101e7b8b185",
        "q11_checkpoint_type": _git(
            "cat-file", "-t", "631148bacb709a8a250dfd6ff7db3101e7b8b185"
        ).strip(),
        "working_tree_counts": {
            "modified_tracked": len(modified),
            "untracked": len(untracked),
            "total": len(modified) + len(untracked),
        },
        "status_sha256": hashlib.sha256(status.encode("utf-8")).hexdigest(),
        "touched_paths": [
            {"path": path, "sha256": _sha256(REPO / path)} for path in Q12R2_PATHS
        ],
        "operations": {
            "reset": False,
            "clean": False,
            "stash": False,
            "checkout": False,
            "commit": False,
            "push": False,
            "tag": False,
            "package": False,
            "distribute": False,
            "installed_data_touched": False,
        },
        "note": (
            "The pre-existing CORE-AI, Results, CORE-REPORTS and CORE-Q8/Q9/Q10/Q11 "
            "evidence is preserved. This record lists the CORE-Q12 family paths "
            "represented in the final checkpoint (including the earlier "
            "test-only _core_q10_fixture.py support change) and the current "
            "baseline; it does not claim the unrelated paths are part of this slice."
        ),
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"head": payload["head"], "path_count": len(Q12R2_PATHS)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
