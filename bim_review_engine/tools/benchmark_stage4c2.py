"""Stage 4C-2 — reproducible performance profile and worker-pilot benchmark.

The harness is deliberately **offline and synthetic**.  It produces real PDFs
through the production extract/index path, then measures the V2 analysis pass at
``worker_pilot`` 1, 2 and 4 over *cloned copies of the same run database*, so
worker counts operate on identical evidence and provider work.

Two modes exist:

* **candidate** (default) — the current source; runs 1/2/4 workers.
* **baseline** — an extracted copy of the accepted pre-change source
  (``--engine-root <path>`` and ``--workers 1``); the same fixture is used, but
  the pass is the original sequential implementation.  This is how the report's
  "existing sequential baseline" is measured without touching the repository.

Every scenario runs in its **own subprocess**, so peak working set is meaningful
and a slow/failed scenario cannot contaminate the next one.  Stage timings come
from the production runtime's own ``timings_ms`` (the execution boundaries it
already records); ingestion/extraction/indexing are measured separately by
building the fixture once.

No network call is made, no credential is read and no production data directory
is touched.  The injected provider latency is explicitly **artificial** and must
never be presented as real DeepSeek throughput.

Usage::

    python tools/benchmark_stage4c2.py --out snapshots/stage4c2/baseline.json
    python tools/benchmark_stage4c2.py --engine-root <old>/bim_review_engine \
        --baseline --workers 1 --out snapshots/stage4c2/sequential-baseline.json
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
import time
from dataclasses import dataclass
from pathlib import Path

ENGINE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ENGINE_ROOT.parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

AB = 297.0
BC = 537.0
PID = "77031"
DEFAULT_LATENCY_MS = 120.0


# ---------------------------------------------------------------------------
# Fixture construction (current engine; deterministic PDF bytes)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Template:
    root: Path
    db_path: Path
    source_root: Path
    run_id: str
    ingest_s: float
    index_s: float
    discovery_s: float
    pages: int
    files: int


def _ident(sheet: str, *, discipline: str = "AR", rev: str = "A41") -> str:
    return f"{PID}-{discipline}-902-{sheet}-1-00-{rev}"


def _scanned_from(builder, path: Path, *, deterministic: bool = True) -> Path:
    import fitz

    from tests._pdf_save import save_deterministic

    source_path = Path(str(path) + ".src.pdf")
    builder(source_path)
    source = fitz.open(str(source_path))
    source_page = source[0]
    pixmap = source_page.get_pixmap(dpi=120)
    document = fitz.open()
    page = document.new_page(
        width=source_page.rect.width, height=source_page.rect.height
    )
    page.insert_image(page.rect, pixmap=pixmap)
    if deterministic:
        save_deterministic(document, path)
    else:  # pragma: no cover - the harness always requests deterministic bytes
        document.save(str(path))
    document.close()
    source.close()
    source_path.unlink(missing_ok=True)
    return path


def build_template(root: Path, n_pdfs: int) -> Template:
    """Build a deterministic synthetic collection and ingest it once."""
    if n_pdfs < 2 or n_pdfs % 2:
        raise ValueError("n_pdfs must be an even number >= 2")
    from bim_engine.config import Config
    from bim_engine.controller import ProcessingController
    from bim_engine.indexing import IndexingController
    from bim_engine.storage import Database
    from tests._pdf_fixture import add_page_relationships, drawing_pdf

    pairs = n_pdfs // 2
    src = root / "src"
    src.mkdir(parents=True, exist_ok=True)
    names: list[tuple[str, str]] = []
    for index in range(pairs):
        native_name = f"native-{index:02d}.pdf"
        scan_name = f"scan-{index:02d}.pdf"
        identifier = _ident(str(40000 + index * 10))
        # Every pair shares the B-C band (a repeated/shared mark).  Every fourth
        # pair is an equal-value negative control; the rest carry a genuine
        # native/scanned conflict (only the raster twin is unreadable natively).
        value = str(7000 + index * 100)
        twin = value if index % 4 == 3 else str(7300 + index * 100)
        bands: tuple[tuple[float, str], ...] = ((AB, value), (BC, "5000"))
        if index % 8 == 7:
            # A dense sheet: repeated readings of the same shared mark.
            bands = bands + tuple(
                (200.0 + (j % 3) * 260.0, str(4200 + j)) for j in range(12)
            )
        drawing_pdf(
            src / native_name,
            number=identifier,
            dimensions=bands,
            deterministic=True,
        )
        _scanned_from(
            lambda path, identifier=identifier, twin=twin: drawing_pdf(
                path,
                number=identifier,
                dimensions=((AB, twin), (BC, "5000")),
                deterministic=True,
            ),
            src / scan_name,
        )
        names.append((native_name, scan_name))

    config = Config(
        data_dir=root / "data", source_root=src, min_native_text_chars=20
    )
    config.ensure_dirs()
    db = Database(config.db_path)
    db.init_schema()
    controller = ProcessingController(db, config)

    started = time.perf_counter()
    run_id = controller.create_run(src)
    discovery_s = time.perf_counter() - started
    started = time.perf_counter()
    processed = controller.process(run_id)
    ingest_s = time.perf_counter() - started
    started = time.perf_counter()
    indexed = IndexingController(db, config).index_run(run_id)
    index_s = time.perf_counter() - started

    mapping = {
        str(row["rel_path"]): str(row["page_uid"])
        for row in db.conn.execute(
            "SELECT rp.page_uid, rf.rel_path FROM run_pages rp "
            "JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
            "WHERE rp.run_id = ?",
            (run_id,),
        )
    }
    edges: list[tuple[str, str]] = []
    for index, (native, scan) in enumerate(names):
        edges.append((native, scan))
        if index + 1 < len(names):
            edges.append((native, names[index + 1][0]))
    if edges:
        add_page_relationships(
            db,
            run_id,
            [(mapping[a], mapping[b]) for a, b in edges if a in mapping and b in mapping],
        )
    # Materialise all WAL content into the main database file before the
    # template is cloned, so no child inherits an unreplayed sidecar.
    db.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    db.close()

    template_db = root / "template.sqlite3"
    source = sqlite3.connect(str(config.db_path))
    target = sqlite3.connect(str(template_db))
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()
    page_states = processed.counts or {}
    return Template(
        root=root,
        db_path=template_db,
        source_root=src,
        run_id=run_id,
        ingest_s=round(ingest_s, 4),
        index_s=round(index_s, 4),
        discovery_s=round(discovery_s, 4),
        pages=int(sum(page_states.values())) if page_states else int(processed.total_pages),
        files=len(names) * 2,
    )


# ---------------------------------------------------------------------------
# One measured scenario (runs in a child process)
# ---------------------------------------------------------------------------


def _peak_working_set_mb() -> float | None:
    if os.name != "nt":  # pragma: no cover - the project targets Windows
        return None
    import ctypes
    from ctypes import wintypes

    class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("PageFaultCount", wintypes.DWORD),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    counters = PROCESS_MEMORY_COUNTERS()
    counters.cb = ctypes.sizeof(counters)
    function = ctypes.windll.psapi.GetProcessMemoryInfo
    function.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(PROCESS_MEMORY_COUNTERS),
        wintypes.DWORD,
    ]
    function.restype = wintypes.BOOL
    process = ctypes.windll.kernel32.GetCurrentProcess()
    if not function(process, ctypes.byref(counters), counters.cb):
        return None
    return round(counters.PeakWorkingSetSize / (1024 * 1024), 1)


def _directory_bytes(path: Path) -> tuple[int, int]:
    total = 0
    count = 0
    if not path.exists():
        return 0, 0
    for item in path.rglob("*"):
        if item.is_file():
            total += item.stat().st_size
            count += 1
    return total, count


def run_scenario(
    template_dir: Path,
    destination: Path,
    *,
    engine_root: Path,
    workers: int,
    latency_ms: float,
    baseline: bool,
    responses: dict,
) -> dict:
    """Run one measured V2 pass in this process (one child process)."""
    sys.path.insert(0, str(engine_root))
    import importlib

    v2_dev_runtime = importlib.import_module("bim_engine.v2_dev_runtime")
    config_module = importlib.import_module("bim_engine.config")
    storage_module = importlib.import_module("bim_engine.storage")
    durable_module = importlib.import_module("bim_engine.v2_durable")
    review_module = importlib.import_module("bim_engine.review_contract")
    try:
        performance = importlib.import_module("bim_engine.performance")
    except ModuleNotFoundError:
        performance = None

    destination.mkdir(parents=True, exist_ok=True)
    shutil.copy2(template_dir / "template.sqlite3", destination / "bim_review.sqlite3")
    config = config_module.Config(
        data_dir=destination,
        source_root=template_dir / "src",
        min_native_text_chars=20,
    )
    config.ensure_dirs()
    db = storage_module.Database(config.db_path)

    template_meta = json.loads(
        (template_dir / "template.json").read_text(encoding="utf-8")
    )
    run_id = template_meta["run_id"]

    class LatencyProvider(v2_dev_runtime.InstrumentedMockProvider):
        def __init__(self):
            super().__init__(responses=dict(responses))
            import threading

            self.active = 0
            self.max_active = 0
            self.call_count = 0
            self.image_bytes = 0
            self.image_count = 0
            self._lock = threading.Lock()
            self._busy_ms = 0.0

        def analyze(self, request):
            images = tuple(getattr(request, "images", ()) or ())
            sent = sum(image.size_bytes() for image in images)
            with self._lock:
                self.active += 1
                self.max_active = max(self.max_active, self.active)
                self.call_count += 1
                self.image_bytes += sent
                self.image_count += len(images)
            started = time.perf_counter()
            try:
                if latency_ms:
                    time.sleep(latency_ms / 1000.0)
                return v2_dev_runtime.InstrumentedMockProvider.analyze(self, request)
            finally:
                elapsed = (time.perf_counter() - started) * 1000.0
                with self._lock:
                    self.active -= 1
                    self._busy_ms += elapsed

    provider = LatencyProvider()
    env = {
        v2_dev_runtime.ENV_V2_DEV: "1",
        v2_dev_runtime.ENV_V2_SYNTHETIC_ROOTS: str(template_dir.parent),
    }
    if performance is not None:
        performance.reset()
        performance.enable()
    cpu_started = time.process_time()
    started = time.perf_counter()
    kwargs = dict(
        provider=provider,
        max_workers=1,
        env=env,
        persist_findings=False,
    )
    if not baseline:
        kwargs["worker_pilot"] = int(workers)
    report = v2_dev_runtime.run_v2_dev_analysis(db, config, run_id, **kwargs)
    pass_s = time.perf_counter() - started
    cpu_s = time.process_time() - cpu_started
    sqlite = performance.snapshot() if performance is not None else None
    if performance is not None:
        performance.disable()

    started = time.perf_counter()
    contract = review_module.build_review_contract(db, run_id)
    contract_ms = (time.perf_counter() - started) * 1000.0
    durable = durable_module.V2DurableRun(db, run_id, ensure_schema=False)
    provider_rows = durable.provider_row_count()
    provider_requests = durable.provider_request_count()
    rendered_bytes, rendered_files = _directory_bytes(config.visual_dir)
    db_bytes = Path(config.db_path).stat().st_size
    wal_path = Path(str(config.db_path) + "-wal")
    wal_bytes = wal_path.stat().st_size if wal_path.exists() else 0
    db.close()

    findings = [f.to_dict() for f in getattr(report, "findings", ())]
    outcome = {
        "mode": "baseline" if baseline else "candidate",
        "workers": int(workers),
        "engine_root": engine_root.name,
        "pass_s": round(pass_s, 4),
        "review_contract_ms": round(contract_ms, 3),
        "cpu_s": round(cpu_s, 4),
        "peak_working_set_mb": _peak_working_set_mb(),
        "timings_ms": dict(getattr(report, "timings_ms", {}) or {}),
        "provider_calls": int(provider.call_count),
        "provider_distinct_fingerprints": provider.telemetry[
            "distinct_fingerprints"
        ],
        "provider_max_active": int(provider.max_active),
        "provider_busy_ms": round(provider._busy_ms, 3),
        "provider_outcomes": dict(getattr(report, "provider_outcomes", {}) or {}),
        "durable_counts": dict(getattr(report, "durable_counts", {}) or {}),
        "provider_rows": provider_rows,
        "provider_requests": provider_requests,
        "provider_retry_rows": max(0, provider_requests - provider_rows),
        "content_fingerprint": getattr(report, "content_fingerprint", ""),
        "findings": findings,
        "finding_count": len(findings),
        "run_status": getattr(report, "run_status", ""),
        "worker_pilot": int(getattr(report, "worker_pilot", 1)),
        "sqlite": sqlite,
        "persisted_render_bytes": rendered_bytes,
        "persisted_render_files": rendered_files,
        "provider_image_bytes": int(provider.image_bytes),
        "provider_image_count": int(provider.image_count),
        "db_bytes": db_bytes,
        "wal_bytes": wal_bytes,
        "contract_sections": len(contract) if isinstance(contract, dict) else None,
        "run_id": run_id,
        "snapshot_id": getattr(report, "snapshot_id", ""),
        "plan_digest": getattr(report, "plan_digest", ""),
    }
    return outcome


def _child_main(args: argparse.Namespace) -> int:
    result = run_scenario(
        Path(args.template_dir),
        Path(args.destination),
        engine_root=Path(args.engine_root),
        workers=args.workers,
        latency_ms=args.latency_ms,
        baseline=args.baseline,
        responses=_responses(),
    )
    Path(args.json_out).write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return 0


def _responses() -> dict:
    return {
        "native_evidence_incomplete": json.dumps(
            {
                "observations": [
                    {
                        "observation_type": "visible_text",
                        "text_seen": "8200",
                        "evidence_text": "8200 mm malikvardi",
                    }
                ]
            }
        ),
        "low_trust_observation": json.dumps(
            {
                "observations": [
                    {
                        "observation_type": "visible_text",
                        "text_seen": "8200",
                        "evidence_text": "8200 mm malikvardi",
                    }
                ]
            }
        ),
        "dimensions_not_comparable": json.dumps(
            {
                "observations": [
                    {
                        "observation_type": "visible_text",
                        "text_seen": "8200",
                        "evidence_text": "8200 mm malikvardi",
                    }
                ]
            }
        ),
    }


# ---------------------------------------------------------------------------
# Parent orchestration
# ---------------------------------------------------------------------------


def _spawn_child(
    template_dir: Path,
    destination: Path,
    *,
    engine_root: Path,
    workers: int,
    latency_ms: float,
    baseline: bool,
) -> dict:
    out = destination / "scenario.json"
    destination.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable,
        str(Path(__file__).resolve()),
        "--child-scenario",
        "--template-dir",
        str(template_dir),
        "--destination",
        str(destination),
        "--engine-root",
        str(engine_root),
        "--workers",
        str(workers),
        "--latency-ms",
        str(latency_ms),
        "--json-out",
        str(out),
    ]
    if baseline:
        command.append("--baseline")
    child_env = os.environ.copy()
    completed = subprocess.run(
        command, capture_output=True, text=True, timeout=1800, env=child_env
    )
    if completed.returncode != 0:
        raise RuntimeError(
            f"scenario failed ({completed.returncode}):\n"
            f"stdout:\n{completed.stdout}\nstderr:\n{completed.stderr}"
        )
    return json.loads(out.read_text(encoding="utf-8"))


def _equivalence(rows: list[dict]) -> dict:
    """Compare the stable engineering content across worker counts."""
    baseline = next(row for row in rows if row["workers"] == 1)
    result = {}
    for row in rows:
        result[str(row["workers"])] = {
            "content_fingerprint_equal": (
                row["content_fingerprint"] == baseline["content_fingerprint"]
            ),
            "findings_equal": row["findings"] == baseline["findings"],
            "provider_outcomes_equal": (
                row["provider_outcomes"] == baseline["provider_outcomes"]
            ),
            "durable_counts_equal": (
                row["durable_counts"] == baseline["durable_counts"]
            ),
            "finding_count": row["finding_count"],
            "provider_calls": row["provider_calls"],
            "provider_max_active": row["provider_max_active"],
            "run_status": row["run_status"],
        }
    return result


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--child-scenario",
        action="store_true",
        help="Run exactly one measured scenario in this process.",
    )
    parser.add_argument("--template-dir")
    parser.add_argument("--destination")
    parser.add_argument("--engine-root", default=str(ENGINE_ROOT))
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--worker-counts", default="1,2,4")
    parser.add_argument("--sizes", default="8,24,48")
    parser.add_argument("--latency-ms", type=float, default=DEFAULT_LATENCY_MS)
    parser.add_argument("--baseline", action="store_true")
    parser.add_argument(
        "--baseline-engine-root",
        default=None,
        help=(
            "Interleave the accepted sequential engine (extracted source tree) "
            "with the candidate in the same session. Baseline rows use worker 1."
        ),
    )
    parser.add_argument("--baseline-label", default="accepted-695de810")
    parser.add_argument("--json-out")
    parser.add_argument("--out", default=None)
    parser.add_argument(
        "--repeat", type=int, default=3, help="Repeats per (size, worker) scenario."
    )
    args = parser.parse_args(argv)

    if args.child_scenario:
        return _child_main(args)
    if args.baseline and args.worker_counts != "1":
        args.worker_counts = "1"

    sizes = [int(value) for value in args.sizes.split(",") if value.strip()]
    worker_counts = [
        int(value) for value in args.worker_counts.split(",") if value.strip()
    ]
    engine_root = Path(args.engine_root).resolve()
    output = Path(args.out) if args.out else Path(
        "snapshots/stage4c2/baseline.json"
    )

    scenarios: list[dict] = []
    fixtures: list[dict] = []
    equivalence: dict[str, dict] = {}
    aggregates: list[dict] = []
    baseline_root = (
        Path(args.baseline_engine_root).resolve()
        if args.baseline_engine_root
        else None
    )
    interleaved = baseline_root is not None and not args.baseline

    def aggregate(repeats: list[dict], *, size: int, workers: int, mode: str) -> dict:
        first = dict(repeats[0])
        pass_values = [r["pass_s"] for r in repeats]
        first["mode"] = mode
        first["size"] = size
        first["workers"] = workers
        first["repeats"] = len(repeats)
        first["pass_s_median"] = round(statistics.median(pass_values), 4)
        first["pass_s_mean"] = round(statistics.mean(pass_values), 4)
        first["pass_s_min"] = round(min(pass_values), 4)
        first["pass_s_max"] = round(max(pass_values), 4)
        for key in (
            "review_contract_ms",
            "cpu_s",
            "peak_working_set_mb",
            "provider_image_bytes",
            "provider_image_count",
            "db_bytes",
            "wal_bytes",
        ):
            values = [r.get(key) for r in repeats if r.get(key) is not None]
            if values:
                first[f"{key}_median"] = round(statistics.median(values), 4)
        timing_keys = sorted(
            {key for r in repeats for key in (r.get("timings_ms") or {})}
        )
        first["timings_ms_median"] = {
            key: round(
                statistics.median(
                    (r.get("timings_ms") or {}).get(key, 0.0) for r in repeats
                ),
                3,
            )
            for key in timing_keys
        }
        sqlite_keys = sorted(
            {
                key
                for r in repeats
                for key in (r.get("sqlite") or {})
                if isinstance((r.get("sqlite") or {}).get(key), (int, float))
            }
        )
        if sqlite_keys:
            first["sqlite_median"] = {
                key: round(
                    statistics.median(
                        (r.get("sqlite") or {}).get(key, 0) for r in repeats
                    ),
                    3,
                )
                for key in sqlite_keys
            }
        return first

    with tempfile.TemporaryDirectory(
        prefix="s4c2-bench-", ignore_cleanup_errors=True
    ) as temporary:
        base = Path(temporary)
        for size in sizes:
            template_dir = base / f"size-{size}"
            template_dir.mkdir(parents=True, exist_ok=True)
            template = build_template(template_dir, size)
            (template_dir / "template.json").write_text(
                json.dumps(
                    {
                        "run_id": template.run_id,
                        "files": template.files,
                        "pages": template.pages,
                    }
                ),
                encoding="utf-8",
            )
            fixtures.append(
                {
                    "size": size,
                    "files": template.files,
                    "pages": template.pages,
                    "discovery_s": template.discovery_s,
                    "ingest_s": template.ingest_s,
                    "index_s": template.index_s,
                }
            )
            rows: list[dict] = []
            candidate_runs: dict[int, list[dict]] = {w: [] for w in worker_counts}
            baseline_runs: list[dict] = []
            for repeat in range(max(1, args.repeat)):
                if interleaved:
                    measured = _spawn_child(
                        template_dir,
                        template_dir / f"baseline-r{repeat}",
                        engine_root=baseline_root,
                        workers=1,
                        latency_ms=args.latency_ms,
                        baseline=True,
                    )
                    measured["repeat"] = repeat
                    measured["size"] = size
                    measured["mode"] = "baseline"
                    baseline_runs.append(measured)
                    scenarios.append(measured)
                for workers in worker_counts:
                    measured = _spawn_child(
                        template_dir,
                        template_dir / f"run-w{workers}-r{repeat}",
                        engine_root=engine_root,
                        workers=workers,
                        latency_ms=args.latency_ms,
                        baseline=args.baseline,
                    )
                    measured["repeat"] = repeat
                    measured["size"] = size
                    measured["mode"] = (
                        "baseline" if args.baseline else "candidate"
                    )
                    candidate_runs[workers].append(measured)
                    scenarios.append(measured)
            for workers in worker_counts:
                row = aggregate(
                    candidate_runs[workers],
                    size=size,
                    workers=workers,
                    mode="baseline" if args.baseline else "candidate",
                )
                rows.append(row)
                aggregates.append(row)
            if baseline_runs:
                aggregates.append(
                    aggregate(baseline_runs, size=size, workers=1, mode="baseline")
                )
            if not args.baseline:
                equivalence[str(size)] = _equivalence(rows)

    candidate_w1_by_size = {
        row["size"]: row
        for row in aggregates
        if row["workers"] == 1 and row.get("mode") == "candidate"
    }
    accepted_by_size = {
        row["size"]: row
        for row in aggregates
        if row["workers"] == 1 and row.get("mode") == "baseline"
    }
    speedups = {}
    accepted_speedups = {}
    for row in aggregates:
        if row.get("mode") != "candidate":
            continue
        base = candidate_w1_by_size.get(row["size"])
        if base and row.get("pass_s_median"):
            speedups.setdefault(str(row["size"]), {})[str(row["workers"])] = round(
                base["pass_s_median"] / row["pass_s_median"], 3
            )
        accepted = accepted_by_size.get(row["size"])
        if accepted and row.get("pass_s_median"):
            accepted_speedups.setdefault(str(row["size"]), {})[
                str(row["workers"])
            ] = round(accepted["pass_s_median"] / row["pass_s_median"], 3)

    snapshot = {
        "stage": "4C-2",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "note": (
            "Synthetic PDFs, disposable SQLite databases, deterministic scripted "
            "provider with an ARTIFICIAL injected latency. These are not real "
            "DeepSeek/provider throughput measurements. Each scenario ran in its "
            "own subprocess; peak_working_set_mb is that process's high-water mark."
        ),
        "candidate_engine": ENGINE_ROOT.name,
        "baseline_engine": (
            args.baseline_label
            if args.baseline or interleaved
            else None
        ),
        "interleaved_baseline": bool(interleaved),
        "latency_ms": args.latency_ms,
        "repeat": max(1, args.repeat),
        "worker_counts": worker_counts,
        "fixtures": fixtures,
        "aggregates": aggregates,
        "scenarios": scenarios,
        "aggregate_statistic": "median over repeats",
        "speedup_vs_worker_1_candidate_median": speedups,
        "speedup_vs_accepted_baseline_median": accepted_speedups,
        "equivalence": equivalence,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(snapshot, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
