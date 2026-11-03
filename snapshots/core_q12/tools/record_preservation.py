"""Record the uncommitted-work baseline preserved by CORE-Q12 (read-only).

Usage:
    python record_preservation.py --out snapshots/core_q12/preservation.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[3]

# Paths introduced or modified by CORE-Q12 itself. They are excluded from the
# *preserved unrelated-work* baseline; the slice's own changes are listed in the
# result document.
Q12_PATHS = {
    "bim_review_engine/bim_engine/grid_correspondence.py",
    "bim_review_engine/tests/_core_q12_fixture.py",
    "bim_review_engine/tests/test_core_q12_grid_correspondence.py",
    "bim_review_engine/tests/_core_q10_fixture.py",
    "snapshots/core_q12",
    "CORE_Q12_CROSS_PAGE_GRID_CORRESPONDENCE_RESULT.md",
}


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


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _aggregate(path: Path) -> dict[str, Any]:
    files = sorted(item for item in path.rglob("*") if item.is_file())
    h = hashlib.sha256()
    for item in files:
        h.update(str(item.relative_to(path)).encode("utf-8"))
        h.update(b"\x00")
        h.update(_sha256_file(item).encode("ascii"))
        h.update(b"\x00")
    return {"file_count": len(files), "aggregate_sha256": h.hexdigest()}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    status = _git("status", "--porcelain=v1")
    entries: list[dict[str, Any]] = []
    for line in status.splitlines():
        if not line.strip():
            continue
        code = line[:2]
        raw_path = line[3:].strip()
        if " -> " in raw_path:
            raw_path = raw_path.split(" -> ", 1)[1]
        if any(
            raw_path == item or raw_path.startswith(item + "/")
            for item in Q12_PATHS
        ):
            continue
        path = REPO / raw_path
        record: dict[str, Any] = {"status": code, "path": raw_path}
        if path.is_dir():
            record.update(_aggregate(path))
        elif path.is_file():
            record["sha256"] = _sha256_file(path)
            record["size"] = path.stat().st_size
        else:
            record["missing"] = True
        entries.append(record)

    payload = {
        "scope": "CORE-Q12 preserved uncommitted-work baseline",
        "branch": _git("branch", "--show-current").strip(),
        "head": _git("rev-parse", "HEAD").strip(),
        "core_q11_checkpoint": "631148bacb709a8a250dfd6ff7db3101e7b8b185",
        "core_q11_checkpoint_type": _git(
            "cat-file", "-t", "631148bacb709a8a250dfd6ff7db3101e7b8b185"
        ).strip(),
        "status_sha256": hashlib.sha256(status.encode("utf-8")).hexdigest(),
        "status_line_count": len(entries),
        "raw_status_line_count": len(status.splitlines()),
        "preserved_entries_sha256": hashlib.sha256(
            "\n".join(
                sorted(f"{entry['status']} {entry['path']}" for entry in entries)
            ).encode("utf-8")
        ).hexdigest(),
        "entries": entries,
        "note": (
            "CORE-Q12 preserved every unrelated tracked/untracked path. The "
            "entries above are the baseline captured before the slice; this "
            "tool does not modify them. The four canonical Markdown files "
            "(AGENTS.md, ARCHITECTURE.md, CHANGELOG.md, TESTING.md) are "
            "intentionally updated by the slice and are recorded separately in "
            "the checked-in preservation record."
        ),
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"head": payload["head"], "entries": len(entries)}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
