r"""Run the Python test tree one file per fresh process (WP7-R R1 containment).

Why this exists
---------------
The Windows MSIX CPython 3.12.10 interpreter used for the workstation suite can
terminate with a native access violation (``0xc0000005`` in ``python312.dll``)
only after a long accumulated single-process run. Individual files, ordered
blocks and per-file processes pass. That is an unresolved native-process risk,
not a deterministic test failure.

This runner gives bounded, reproducible coverage without claiming that the
single-process suite is green:

* every collected test file runs in its own process with ``faulthandler``;
* the exit code, crash class and pytest counts are recorded per file;
* a non-zero or crashed file fails the whole run;
* the result JSON is written atomically (``os.replace``).

It is not evidence that a long-running production analysis process is safe. Run
representative long-lived analysis separately; production bridge commands are
one process per command, but one analysis job is one long-lived engine process.

Usage (from ``bim_review_engine``)::

    python tools/run_suite_isolated.py --json ..\snapshots\wp7r\suite-isolated.json

Options:
    --start N / --end N   inclusive zero-based slice of the sorted file list
    --order PATH          use an explicit file order (one path per line)
    --timeout SECONDS     per-file timeout (default 900)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path

# CR29: pytest emits the counts in any order (for a failing file:
# ``12 failed, 11 passed in ...``). The old anchored pattern only saw the first
# token and undercounted the passed/skipped tests in every failing file.
SUMMARY_TOKEN_RE = re.compile(r"(\d+)\s+(passed|skipped|failed|error|errors)\b")


@dataclass
class FileResult:
    index: int
    file: str
    exit_code: int
    seconds: float
    passed: int
    skipped: int
    failed: int
    errors: int
    crashed: bool
    no_tests: bool
    timed_out: bool
    tail: str


def _parse_counts(output: str) -> tuple[int, int, int, int]:
    """Return (passed, skipped, failed, errors) from pytest's summary line."""

    counts = {"passed": 0, "skipped": 0, "failed": 0, "errors": 0}
    for line in reversed(output.splitlines()):
        if (
            " passed" not in line
            and " failed" not in line
            and " error" not in line
            and " skipped" not in line
        ):
            continue
        found = SUMMARY_TOKEN_RE.findall(line)
        if not found:
            continue
        for number, kind in found:
            key = "errors" if kind in ("error", "errors") else kind
            counts[key] = int(number)
        return (
            counts["passed"],
            counts["skipped"],
            counts["failed"],
            counts["errors"],
        )
    return (0, 0, 0, 0)


def _crash_class(exit_code: int) -> bool:
    # Windows NTSTATUS access violation arrives as a large negative exit code
    # (0xC0000005 -> -1073741819); other hard native exits are negative too.
    return exit_code < 0


def _file_order(tests_dir: Path, order: Path | None) -> list[str]:
    if order is not None:
        lines = [
            line.strip()
            for line in order.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]
        return lines
    return [
        str(path.relative_to(tests_dir.parent)).replace("\\", "/")
        for path in sorted(tests_dir.glob("test_*.py"))
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", type=Path, default=None)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--end", type=int, default=None)
    parser.add_argument("--order", type=Path, default=None)
    parser.add_argument("--timeout", type=float, default=900.0)
    args = parser.parse_args(argv)

    engine_root = Path(__file__).resolve().parents[1]
    tests_dir = engine_root / "tests"
    files = _file_order(tests_dir, args.order)
    end = len(files) - 1 if args.end is None else args.end
    selected = list(enumerate(files))[args.start : end + 1]

    results: list[FileResult] = []
    started = time.time()
    for index, rel in selected:
        began = time.time()
        timed_out = False
        try:
            completed = subprocess.run(
                [
                    sys.executable,
                    "-X",
                    "faulthandler",
                    "-u",
                    "-m",
                    "pytest",
                    rel,
                    "-q",
                    "-p",
                    "no:cacheprovider",
                ],
                cwd=str(engine_root),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=args.timeout,
            )
            output = (completed.stdout or "") + (completed.stderr or "")
            exit_code = completed.returncode
        except subprocess.TimeoutExpired as exc:
            timed_out = True
            output = (
                (exc.stdout or "") if isinstance(exc.stdout, str) else ""
            ) + ((exc.stderr or "") if isinstance(exc.stderr, str) else "")
            exit_code = -1
        seconds = round(time.time() - began, 1)
        passed, skipped, failed, errors = _parse_counts(output)
        crashed = _crash_class(exit_code)
        # pytest exit code 5 means no tests were collected (for example a module
        # whose only test is skipped by an opt-in marker). It is not a failure.
        no_tests = exit_code == 5 and not crashed
        tail = "\n".join(output.strip().splitlines()[-6:])
        result = FileResult(
            index=index,
            file=rel,
            exit_code=exit_code,
            seconds=seconds,
            passed=passed,
            skipped=skipped,
            failed=failed,
            errors=errors,
            crashed=crashed,
            no_tests=no_tests,
            timed_out=timed_out,
            tail=tail,
        )
        results.append(result)
        status = "CRASH" if crashed else ("TIMEOUT" if timed_out else exit_code)
        print(
            f"[{index:03d}] {rel} exit={status} "
            f"{passed} passed, {skipped} skipped, {failed} failed, {errors} errors "
            f"({seconds}s)",
            flush=True,
        )

    totals = {
        "files": len(results),
        "passed": sum(item.passed for item in results),
        "skipped": sum(item.skipped for item in results),
        "failed": sum(item.failed for item in results),
        "errors": sum(item.errors for item in results),
        "crashed_files": [item.file for item in results if item.crashed],
        "timed_out_files": [item.file for item in results if item.timed_out],
        "nonzero_files": [
            item.file
            for item in results
            if item.exit_code != 0 and not item.no_tests
        ],
        "seconds": round(time.time() - started, 1),
    }
    payload = {
        "runner": "bim_review_engine.tools.run_suite_isolated",
        "version": "1.0.2",
        "python": sys.version,
        "executable": sys.executable,
        "scope": {
            "start": args.start,
            "end": end,
            "order": str(args.order) if args.order else "sorted test_*.py",
        },
        "totals": totals,
        "files": [asdict(item) for item in results],
        "claim": (
            "Fresh-process per-file coverage only. This is not a single-process "
            "full-suite pass and does not prove long-lived native-process safety."
        ),
    }

    if args.json is not None:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            prefix=args.json.name, dir=str(args.json.parent)
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                json.dump(payload, handle, indent=2, sort_keys=True)
                handle.write("\n")
            os.replace(tmp_name, args.json)
        finally:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)

    print(json.dumps(totals, indent=2, sort_keys=True))
    return 0 if not totals["nonzero_files"] and not totals["timed_out_files"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

