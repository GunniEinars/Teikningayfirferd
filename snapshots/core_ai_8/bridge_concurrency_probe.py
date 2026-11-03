"""CORE-AI-8 bridge concurrency / SQLite safety qualification probe.

Read-only qualification harness. It never writes the preserved fixture or any
installed data:

* the source fixture database is opened read-only and copied with SQLite's backup
  API into a disposable directory under ``%TEMP%\\kilo\\coreai_8``;
* every measured command is the real production bridge
  (``desktop/bridge/bim_bridge.py``) run as its own child process, exactly the way
  the Rust ``Bridge`` launches it;
* the only writes happen in the disposable copy, by a synthetic "reviewer"
  writer used to exercise read/write interleaving.

Usage (from the repository root):

    python snapshots/core_ai_8/bridge_concurrency_probe.py \
        --out snapshots/core_ai_8/perf-concurrency.json

The fixture location may be overridden with ``CORE_AI_8_FIXTURE`` /
``CORE_AI_8_PROJECT`` / ``CORE_AI_8_RUN``.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BRIDGE = ROOT / "desktop" / "bridge" / "bim_bridge.py"

FIXTURE_ROOT = Path(
    os.environ.get("CORE_AI_8_FIXTURE", Path(tempfile.gettempdir()) / "kilo" / "coreai6r" / "gui")
)
PROJECT_ID = os.environ.get("CORE_AI_8_PROJECT", "prj-a16a000000000001")
RUN_ID = os.environ.get("CORE_AI_8_RUN", "run-20261102-034757-30db723f")

SOURCE_DB = FIXTURE_ROOT / "engine" / PROJECT_ID / "bim_review.sqlite3"

# The six read-only commands named in the CORE-AI-8 mission.
COMMANDS = [
    ("read_review_contract", ["review-contract"]),
    ("read_dimension_annotations", ["dimension-annotations", "--dev-inspection"]),
    ("read_view_references", ["view-references"]),
    ("run_status", ["run-status"]),
    ("visual_status", ["visual-status"]),
    ("ocr_status", ["ocr-status", "--offline-full-review"]),
]

ENVELOPE_KEYS = {"ok", "bridge_version", "data"}


def utc() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def args_for(base: list[str], data_dir: Path) -> list[str]:
    argv = [sys.executable, str(BRIDGE)]
    argv.extend(base)
    if base[0] == "ocr-status":
        argv.extend(["--data-dir", str(data_dir)])
    else:
        argv.extend(["--data-dir", str(data_dir)])
        if base[0] == "run-status":
            argv.extend(["--run-id", RUN_ID])
        elif base[0] in ("visual-status",):
            argv.extend(["--run-id", RUN_ID])
        else:
            argv.extend(["--run-id", RUN_ID])
    return argv


def copy_database(dest_dir: Path) -> Path:
    """Consistent disposable copy of the preserved read-only fixture."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / "bim_review.sqlite3"
    for sidecar in ("-wal", "-shm"):
        p = Path(str(dest) + sidecar)
        if p.exists():
            p.unlink()
    src = sqlite3.connect(f"file:{SOURCE_DB.as_posix()}?mode=ro", uri=True)
    try:
        dst = sqlite3.connect(str(dest))
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()
    return dest


def run_one(name: str, base: list[str], data_dir: Path, timeout: float = 180.0) -> dict:
    argv = args_for(base, data_dir)
    started = time.perf_counter()
    try:
        proc = subprocess.run(
            argv,
            cwd=str(ROOT),
            capture_output=True,
            timeout=timeout,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        elapsed = time.perf_counter() - started
        payload = None
        parse_error = None
        try:
            payload = json.loads(proc.stdout)
        except Exception as exc:  # noqa: BLE001 - record the real failure
            parse_error = f"{type(exc).__name__}: {exc}"
        ok = bool(payload and payload.get("ok") is True)
        data = payload.get("data") if isinstance(payload, dict) else None
        return {
            "command": name,
            "ok": ok,
            "elapsed_ms": round(elapsed * 1000, 1),
            "returncode": proc.returncode,
            "stdout_bytes": len(proc.stdout.encode("utf-8")),
            "parse_error": parse_error,
            "error": (payload or {}).get("error") if isinstance(payload, dict) else None,
            "error_kind": (payload or {}).get("error_kind") if isinstance(payload, dict) else None,
            "keys": sorted(data.keys()) if isinstance(data, dict) else None,
            "data": data,
            "stderr_tail": (proc.stderr or "")[-400:],
        }
    except subprocess.TimeoutExpired:
        return {
            "command": name,
            "ok": False,
            "elapsed_ms": round((time.perf_counter() - started) * 1000, 1),
            "timeout": True,
            "error": "subprocess timed out",
        }


def stable_facts(result: dict) -> dict:
    """Small comparable projection; never stores drawing/project payload."""
    name = result["command"]
    data = result.get("data") or {}
    if name == "read_review_contract":
        counts = data.get("counts") or {}
        findings = data.get("findings") or []
        return {
            "contract_version": data.get("contract_version"),
            "run_id": (data.get("run") or {}).get("run_id"),
            "finding_count": len(findings),
            "by_review_status": counts.get("by_review_status"),
            "comparisons": counts.get("comparisons"),
            "current": counts.get("current"),
            "finding_status": [f.get("review_status") for f in findings],
        }
    if name == "read_dimension_annotations":
        counts = data.get("counts") or {}
        return {
            "available": data.get("available"),
            "total": (counts.get("total") if isinstance(counts, dict) else None),
            "annotations": len(data.get("annotations") or []),
        }
    if name == "read_view_references":
        return {
            "available": data.get("available"),
            "counts": data.get("counts"),
            "groups": len(data.get("groups") or []),
            "refused_total": data.get("refused_references_total"),
        }
    if name == "run_status":
        return {
            "run_id": data.get("run_id"),
            "status": data.get("status"),
            "total_pages": data.get("total_pages"),
            "counts": data.get("counts"),
        }
    if name == "visual_status":
        return {
            "run_id": data.get("run_id"),
            "available": data.get("available"),
            "status": data.get("status"),
        }
    if name == "ocr_status":
        return {
            "available": data.get("available"),
            "state": data.get("state"),
            "models_verified": data.get("models_verified"),
            "backend_available": data.get("backend_available"),
            "reason": data.get("reason"),
        }
    return {}


def percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    k = (len(ordered) - 1) * (pct / 100.0)
    lo = int(k)
    hi = min(lo + 1, len(ordered) - 1)
    frac = k - lo
    return ordered[lo] * (1 - frac) + ordered[hi] * frac


def summary(values: list[float]) -> dict:
    if not values:
        return {"n": 0}
    return {
        "n": len(values),
        "p50_ms": round(statistics.median(values), 1),
        "p95_ms": round(percentile(values, 95) or 0.0, 1),
        "max_ms": round(max(values), 1),
        "min_ms": round(min(values), 1),
    }


class ReviewerWriter:
    """Synthetic reviewer: flips one finding's status in the disposable copy."""

    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.stop = threading.Event()
        self.commits = 0
        self.errors: list[str] = []
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self) -> None:
        self.thread.start()

    def _run(self) -> None:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.row_factory = sqlite3.Row
        statuses = ["accepted", "rejected", "open", "deferred"]
        revision = 0
        try:
            while not self.stop.is_set():
                status = statuses[self.commits % len(statuses)]
                try:
                    conn.execute("BEGIN IMMEDIATE")
                    row = conn.execute(
                        "SELECT review_status, review_note, review_revision FROM findings "
                        "WHERE finding_id = 1"
                    ).fetchone()
                    if row is None:
                        conn.execute("ROLLBACK")
                        time.sleep(0.02)
                        continue
                    revision += 1
                    conn.execute(
                        "UPDATE findings SET review_status = ?, review_note = ?, "
                        "review_revision = ?, updated_at = ? WHERE finding_id = 1",
                        (status, f"synthetic-core-ai-8-{revision}", revision, utc()),
                    )
                    conn.execute(
                        "INSERT INTO review_events (run_id, finding_kind, finding_id, "
                        "finding_fingerprint, previous_status, new_status, previous_note, "
                        "note, reviewed_by, reviewed_at, expected_revision, "
                        "resulting_revision, origin, created_at) "
                        "VALUES (?, 'phase3_finding', 1, NULL, ?, ?, ?, ?, "
                        "'core-ai-8-probe', ?, ?, ?, 'synthetic_concurrency_probe', ?)",
                        (
                            RUN_ID,
                            row["review_status"],
                            status,
                            row["review_note"],
                            f"synthetic-core-ai-8-{revision}",
                            utc(),
                            row["review_revision"],
                            revision,
                            utc(),
                        ),
                    )
                    conn.execute("COMMIT")
                    self.commits += 1
                except Exception as exc:  # noqa: BLE001 - record contention truthfully
                    self.errors.append(f"{type(exc).__name__}: {exc}")
                    try:
                        conn.execute("ROLLBACK")
                    except Exception:
                        pass
                time.sleep(0.01)
        finally:
            conn.close()

    def finish(self) -> None:
        self.stop.set()
        self.thread.join(timeout=10)


def run_concurrent(data_dir: Path, timeout: float = 180.0) -> dict:
    started = time.perf_counter()
    procs = []
    for name, base in COMMANDS:
        argv = args_for(base, data_dir)
        procs.append(
            (
                name,
                subprocess.Popen(
                    argv,
                    cwd=str(ROOT),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                ),
                time.perf_counter(),
            )
        )
    results = []
    for name, proc, proc_started in procs:
        try:
            out, err = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            out, err = proc.communicate()
            results.append(
                {
                    "command": name,
                    "ok": False,
                    "elapsed_ms": round((time.perf_counter() - proc_started) * 1000, 1),
                    "timeout": True,
                    "error": "subprocess timed out",
                }
            )
            continue
        elapsed = time.perf_counter() - proc_started
        payload = None
        parse_error = None
        try:
            payload = json.loads(out)
        except Exception as exc:  # noqa: BLE001
            parse_error = f"{type(exc).__name__}: {exc}"
        data = payload.get("data") if isinstance(payload, dict) else None
        results.append(
            {
                "command": name,
                "ok": bool(payload and payload.get("ok") is True),
                "elapsed_ms": round(elapsed * 1000, 1),
                "returncode": proc.returncode,
                "parse_error": parse_error,
                "error": (payload or {}).get("error") if isinstance(payload, dict) else None,
                "keys": sorted(data.keys()) if isinstance(data, dict) else None,
                "data": data,
                "stderr_tail": (err or "")[-400:],
            }
        )
    wall = time.perf_counter() - started
    return {
        "wall_ms": round(wall * 1000, 1),
        "all_ok": all(r["ok"] for r in results),
        "max_child_ms": round(max((r["elapsed_ms"] for r in results), default=0.0), 1),
        "results": results,
    }


def count_cpus() -> int:
    return os.cpu_count() or 1


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(Path(__file__).with_name("perf-concurrency.json")))
    parser.add_argument("--rounds", type=int, default=7)
    parser.add_argument("--keep", action="store_true")
    parser.add_argument("--json", action="store_true")
    ns = parser.parse_args()

    report: dict = {
        "probe": "core_ai_8.bridge_concurrency",
        "generated_at": utc(),
        "fixture_root": str(FIXTURE_ROOT),
        "project_id": PROJECT_ID,
        "run_id": RUN_ID,
        "source_db_read_only": True,
        "cpu_count": count_cpus(),
        "python": sys.version.split()[0],
        "bridge": str(BRIDGE.relative_to(ROOT)),
        "commands": [name for name, _ in COMMANDS],
        "rounds": ns.rounds,
    }

    if not SOURCE_DB.exists():
        report["BLOCKED"] = f"fixture database not found: {SOURCE_DB}"
        Path(ns.out).write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report, indent=2))
        return 2

    work = Path(tempfile.gettempdir()) / "kilo" / "coreai_8" / f"work-{os.getpid()}"
    if work.exists():
        shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    try:
        db = copy_database(work)
        data_dir = db.parent
        report["disposable_copy"] = str(work)

        # One warm-up round (OS file cache / .pyc) before recording.
        warm = {name: run_one(name, base, data_dir) for name, base in COMMANDS}
        report["warmup_all_ok"] = all(r["ok"] for r in warm.values())
        report["warmup"] = {name: {"ok": r["ok"], "elapsed_ms": r["elapsed_ms"]} for name, r in warm.items()}

        baseline = {name: stable_facts(r) for name, r in warm.items()}

        sequential: dict[str, list[float]] = {name: [] for name, _ in COMMANDS}
        sequential_failures: dict[str, int] = {name: 0 for name, _ in COMMANDS}
        sequential_ok: dict[str, bool] = {name: True for name, _ in COMMANDS}
        for _ in range(ns.rounds):
            for name, base in COMMANDS:
                r = run_one(name, base, data_dir)
                sequential[name].append(r["elapsed_ms"])
                if not r["ok"]:
                    sequential_failures[name] += 1
                    sequential_ok[name] = False
                elif stable_facts(r) != baseline[name]:
                    sequential_ok[name] = False
        report["sequential"] = {
            name: {
                **summary(sequential[name]),
                "failures": sequential_failures[name],
                "facts_match_baseline": sequential_ok[name],
            }
            for name, _ in COMMANDS
        }
        report["sequential_total_ms"] = round(sum(summary(v)["p50_ms"] for v in sequential.values()), 1)

        # Concurrent rounds: all six bridge children at once (the proposed
        # async/spawn_blocking dispatch shape), no synthetic writer.
        concurrent_wall: list[float] = []
        concurrent_child: list[float] = []
        concurrent_failures = 0
        concurrent_facts_ok = True
        for _ in range(ns.rounds):
            batch = run_concurrent(data_dir)
            concurrent_wall.append(batch["wall_ms"])
            concurrent_child.extend(r["elapsed_ms"] for r in batch["results"])
            if not batch["all_ok"]:
                concurrent_failures += 1
            for r in batch["results"]:
                if not r["ok"] or stable_facts(r) != baseline[r["command"]]:
                    concurrent_facts_ok = False
        report["concurrent_no_writer"] = {
            "wall": summary(concurrent_wall),
            "child": summary(concurrent_child),
            "failed_batches": concurrent_failures,
            "facts_match_sequential": concurrent_facts_ok,
            "speedup_vs_sequential_p50": round(
                (report["sequential_total_ms"] or 0)
                / (summary(concurrent_wall)["p50_ms"] or 1),
                2,
            ),
        }

        # Concurrent reads while a reviewer writes the same database.
        writer = ReviewerWriter(db)
        writer.start()
        time.sleep(0.05)
        contended_batches = []
        for _ in range(max(3, ns.rounds - 2)):
            batch = run_concurrent(data_dir)
            contracted = next(
                (r for r in batch["results"] if r["command"] == "read_review_contract"), None
            )
            consistently_counted = None
            if contracted and contracted.get("data"):
                data = contracted["data"]
                counts = data.get("counts") or {}
                by_status = counts.get("by_review_status") or {}
                actual: dict[str, int] = {}
                for f in data.get("findings") or []:
                    status = str(f.get("review_status") or "")
                    actual[status] = actual.get(status, 0) + 1
                consistently_counted = by_status == actual
            contended_batches.append(
                {
                    "wall_ms": batch["wall_ms"],
                    "all_ok": batch["all_ok"],
                    "failed": [
                        {"command": r["command"], "error": r.get("error")}
                        for r in batch["results"]
                        if not r["ok"]
                    ],
                    "contract_counts_match_findings": consistently_counted,
                    "observed_review_status": (
                        (contracted.get("data") or {}).get("counts", {}).get("by_review_status")
                        if contracted
                        else None
                    ),
                }
            )
        writer.finish()
        report["concurrent_with_reviewer_writer"] = {
            "batches": contended_batches,
            "writer_commits": writer.commits,
            "writer_errors": writer.errors[:5],
            "writer_error_count": len(writer.errors),
            "all_reads_ok": all(b["all_ok"] for b in contended_batches),
            "all_contract_counts_consistent": all(
                b["contract_counts_match_findings"] is not False
                for b in contended_batches
            ),
        }

        # Database locked under a rollback-journal exclusive lock: a read must
        # fail truthfully, never report success.
        lock_db = copy_database(work / "locked")
        lock_conn = sqlite3.connect(str(lock_db))
        lock_conn.execute("PRAGMA journal_mode=DELETE")
        lock_conn.execute("BEGIN EXCLUSIVE")
        lock_conn.execute(
            "UPDATE findings SET review_status = 'accepted' WHERE finding_id = 1"
        )
        try:
            locked = run_one("read_review_contract", ["review-contract"], lock_db.parent, timeout=60)
        finally:
            lock_conn.execute("ROLLBACK")
            lock_conn.close()
        report["exclusive_lock_read"] = {
            "ok": locked.get("ok"),
            "elapsed_ms": locked.get("elapsed_ms"),
            "error_kind": locked.get("error_kind"),
            "error": locked.get("error"),
            "truthful_failure": locked.get("ok") is False,
        }

        # Missing database and corrupt database must fail closed.
        missing_dir = work / "missing"
        missing_dir.mkdir()
        report["missing_database"] = {
            "command": "run_status",
            "result": run_one("run_status", ["run-status"], missing_dir),
        }
        corrupt_dir = work / "corrupt"
        corrupt_dir.mkdir()
        corrupt_db = corrupt_dir / "bim_review.sqlite3"
        raw = bytearray(db.read_bytes()[: 1024 * 1024])
        for i in range(0, len(raw), 4096):
            raw[i] = 0xFF
        corrupt_db.write_bytes(raw)
        corrupt = run_one("read_review_contract", ["review-contract"], corrupt_dir, timeout=60)
        report["corrupt_database"] = {
            "ok": corrupt.get("ok"),
            "error_kind": corrupt.get("error_kind"),
            "error": corrupt.get("error"),
            "truthful_failure": corrupt.get("ok") is False,
        }

        # Kill a bridge child mid-read; it must terminate and leave no lock.
        argv = args_for(["review-contract"], data_dir)
        victim = subprocess.Popen(
            argv,
            cwd=str(ROOT),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        time.sleep(0.25)
        victim.kill()
        victim.wait(timeout=15)
        after_kill = run_one("read_review_contract", ["review-contract"], data_dir)
        report["killed_child"] = {
            "returncode": victim.returncode,
            "subsequent_read_ok": after_kill.get("ok"),
        }
    finally:
        if not ns.keep:
            shutil.rmtree(work, ignore_errors=True)
        else:
            report["kept_work_dir"] = str(work)

    out = Path(ns.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    if ns.json:
        print(json.dumps(report))
    else:
        print(
            json.dumps(
                {
                    "out": str(out),
                    "warmup_all_ok": report.get("warmup_all_ok"),
                    "sequential": report.get("sequential"),
                    "sequential_total_ms": report.get("sequential_total_ms"),
                    "concurrent_no_writer": report.get("concurrent_no_writer"),
                    "concurrent_with_reviewer_writer": {
                        k: v
                        for k, v in report.get("concurrent_with_reviewer_writer", {}).items()
                        if k != "batches"
                    },
                    "exclusive_lock_read": report.get("exclusive_lock_read"),
                    "missing_database_ok": report.get("missing_database", {}).get("result", {}).get("ok"),
                    "corrupt_database": report.get("corrupt_database"),
                    "killed_child": report.get("killed_child"),
                },
                indent=2,
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
