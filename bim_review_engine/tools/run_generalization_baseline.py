#!/usr/bin/env python3
"""Run the unchanged engine baseline over an isolated real-world corpus.

This driver calls the existing desktop bridge commands in-process-per-step; it
does not re-implement or modify any analysis logic. Each corpus set is analysed
in its own isolated data directory. The result is a JSON summary per set and the
raw bridge envelopes for audit.

Two modes are supported:

* ``native`` (default): extract -> index -> detect with the accepted
  deterministic V1 native comparison enabled and OCR disabled. This is the
  layout-independent native baseline.
* ``ocr``: the same steps with the canonical ``--offline-full-review`` profile
  (local OCR fusion + OCR-assisted V1 comparison). This is much slower on
  raster pages and is intended for a representative subset.

Usage:
    python tools/run_generalization_baseline.py \
        --corpus C:\\Users\\goe\\Build\\drawing-corpus\\generalization-1 \
        --out C:\\Users\\goe\\Build\\drawing-corpus\\generalization-1\\analysis\\baseline \
        --mode native
"""

from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes
import json
import os
import sqlite3
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
BRIDGE = REPO / "desktop" / "bridge" / "bim_bridge.py"
OCR_PYTHON = REPO / ".venv-ocr" / "Scripts" / "python.exe"


class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.wintypes.DWORD),
        ("PageFaultCount", ctypes.wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def peak_ws(handle) -> int | None:
    try:
        counters = PROCESS_MEMORY_COUNTERS()
        counters.cb = ctypes.sizeof(counters)
        if ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
            return int(counters.PeakWorkingSetSize)
    except Exception:
        pass
    return None


def run_step(cmd: list[str], *, timeout: int, log_path: Path) -> dict:
    started = time.perf_counter()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(
        cmd,
        cwd=str(REPO),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    peak = {"value": None}
    stop = threading.Event()

    def sample_memory():
        # OpenProcess with QUERY_INFORMATION | VM_READ is required on Windows;
        # the Popen handle can be a restricted launcher handle. A pseudo-handle
        # from GetCurrentProcess does not work with GetProcessMemoryInfo.
        PROCESS_QUERY_INFORMATION = 0x0400
        PROCESS_VM_READ = 0x0010
        handle = ctypes.windll.kernel32.OpenProcess(
            PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, proc.pid
        )
        try:
            while not stop.is_set() and proc.poll() is None:
                if handle:
                    val = peak_ws(handle)
                    if val:
                        peak["value"] = max(peak["value"] or 0, val)
                stop.wait(0.2)
        finally:
            if handle:
                ctypes.windll.kernel32.CloseHandle(handle)

    sampler = threading.Thread(target=sample_memory, daemon=True)
    sampler.start()
    try:
        # communicate() drains both pipes concurrently; polling poll() without
        # reading can deadlock when a bridge writes warnings to stderr.
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        out, err = proc.communicate()
        stop.set()
        return {
            "ok": False,
            "timed_out": True,
            "wall_s": round(time.perf_counter() - started, 2),
            "peak_ws_bytes": peak["value"],
            "stdout_tail": out[-4000:],
            "stderr_tail": err[-4000:],
        }
    finally:
        stop.set()
    # The bridge can persist a completed detection and then leave a worker
    # thread alive in a small number of cases. Do not block the corpus run on
    # interpreter shutdown; the persisted state is authoritative and checked
    # by the caller. communicate() above still waits for normal exits.
    if proc.poll() is None:
        proc.kill()
        try:
            proc.communicate(timeout=10)
        except Exception:
            pass
    log_path.write_text(out + ("\n--- STDERR ---\n" + err if err else ""), encoding="utf-8")
    payload = None
    for line in reversed(out.splitlines()):
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            candidate = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(candidate, dict) and "ok" in candidate:
            payload = candidate
            break
    return {
        "ok": bool(payload and payload.get("ok")),
        "exit_code": proc.returncode,
        "wall_s": round(time.perf_counter() - started, 2),
        "peak_ws_bytes": peak,
        "payload": payload,
        "stdout_tail": out[-2000:] if payload is None else None,
        "stderr_tail": err[-2000:] if err else None,
    }


def bridge_cmd(python: str, *args: str) -> list[str]:
    return [python, str(BRIDGE), *args]


def find_run_id(db_path: Path, source_root: Path) -> str | None:
    if not db_path.exists():
        return None
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        row = con.execute(
            "select run_id from runs where source_root = ? order by rowid desc limit 1",
            (str(source_root),),
        ).fetchone()
        return row[0] if row else None
    finally:
        con.close()


def q(con: sqlite3.Connection, sql: str, params=()):
    try:
        return con.execute(sql, params).fetchall()
    except Exception:
        return []


def db_summary(db_path: Path, run_id: str) -> dict:
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        def count(table: str, where: str = "", params=()):
            row = q(con, f"select count(*) from {table} {where}", params)
            return row[0][0] if row else None

        page_states = dict(q(con, "select status,count(*) from run_pages group by status"))
        index_states = dict(q(con, "select status,count(*) from index_states group by status"))
        identities = {
            "total": count("drawing_identities"),
            "by_source": dict(q(con, "select coalesce(identifier_source,''),count(*) from drawing_identities group by identifier_source")),
            "by_agreement": dict(q(con, "select coalesce(agreement,''),count(*) from drawing_identities group by agreement")),
            "by_discipline": dict(q(con, "select coalesce(discipline,''),count(*) from drawing_identities group by discipline")),
            "by_method": dict(q(con, "select coalesce(method,''),count(*) from drawing_identities group by method")),
            "sample": [dict(zip([c[0] for c in con.execute("select * from drawing_identities limit 0").description], row)) for row in q(con, "select full_identifier,filename_identifier,titleblock_identifier,identifier_source,agreement,discipline,revision_issue,scale,confidence from drawing_identities limit 8")],
        }
        fields = {
            "total": count("titleblock_fields"),
            "by_key": dict(q(con, "select field_key,count(*) from titleblock_fields group by field_key")),
            "by_method": dict(q(con, "select coalesce(method,''),count(*) from titleblock_fields group by method")),
            "distinct_values": dict(q(con, "select field_key,count(distinct field_value) from titleblock_fields group by field_key")),
        }
        annotations = {
            "total": count("dimension_annotations"),
            "by_status": dict(q(con, "select coalesce(status,''),count(*) from dimension_annotations group by status")),
            "by_stage": dict(q(con, "select coalesce(stage,''),count(*) from dimension_annotations group by stage")),
            "by_property": dict(q(con, "select coalesce(property_name,''),count(*) from dimension_annotations group by property_name")),
            "by_kind": dict(q(con, "select coalesce(annotation_kind,''),count(*) from dimension_annotations group by annotation_kind")),
            "comparison_eligible": count("dimension_annotations", "where comparison_eligible=1"),
        }
        chains = {
            "total": count("dimension_chains"),
            "by_validation": dict(q(con, "select coalesce(validation_status,''),count(*) from dimension_chains group by validation_status")),
            "by_property": dict(q(con, "select coalesce(property_name,''),count(*) from dimension_chains group by property_name")),
        }
        views = {
            "total": count("drawing_views"),
            "by_scope": dict(q(con, "select coalesce(scope,''),count(*) from drawing_views group by scope")),
            "by_scale_status": dict(q(con, "select coalesce(scale_status,''),count(*) from drawing_views group by scale_status")),
        }
        comparisons = {
            "total": count("visual_comparisons"),
            "by_kind": dict(q(con, "select coalesce(comparison_kind,''),count(*) from visual_comparisons group by comparison_kind")),
            "by_outcome": dict(q(con, "select coalesce(deterministic_outcome,''),count(*) from visual_comparisons group by deterministic_outcome")),
            "by_state": dict(q(con, "select coalesce(comparison_state,''),count(*) from visual_comparisons group by comparison_state")),
            "by_skill": dict(q(con, "select coalesce(skill_id,''),count(*) from visual_comparisons group by skill_id")),
        }
        findings = {
            "total": count("findings"),
            "by_rule": dict(q(con, "select rule_id,count(*) from findings group by rule_id")),
            "by_severity": dict(q(con, "select severity,count(*) from findings group by severity")),
            "by_category": dict(q(con, "select category,count(*) from findings group by category")),
            "by_machine_status": dict(q(con, "select machine_status,count(*) from findings group by machine_status")),
            "by_review_status": dict(q(con, "select review_status,count(*) from findings group by review_status")),
        }
        visual_findings = {
            "total": count("visual_findings"),
            "by_category": dict(q(con, "select category,count(*) from visual_findings group by category")),
            "by_review_status": dict(q(con, "select review_status,count(*) from visual_findings group by review_status")),
        }
        ocr = {
            "runs": count("ocr_runs"),
            "by_status": dict(q(con, "select status,count(*) from ocr_runs group by status")),
            "regions": count("ocr_regions"),
            "regions_by_status": dict(q(con, "select status,count(*) from ocr_regions group by status")),
            "regions_by_inspection": dict(q(con, "select coalesce(inspection_status,''),count(*) from ocr_regions group by inspection_status")),
            "lines": count("ocr_lines"),
            "hypotheses": count("ocr_hypotheses"),
        }
        refs = {
            "markers": count("markers"),
            "reference_candidates": count("reference_candidates"),
            "ref_candidates_by_status": dict(q(con, "select coalesce(status,''),count(*) from reference_candidates group by status")),
            "relationship_edges": count("relationship_edges"),
            "edges_by_type": dict(q(con, "select edge_type,count(*) from relationship_edges group by edge_type")),
        }
        completeness = {
            "rows": count("analysis_run_completeness"),
            "by_page_status": dict(q(con, "select page_status,count(*) from analysis_run_completeness group by page_status")),
            "by_identity_status": dict(q(con, "select identity_status,count(*) from analysis_run_completeness group by identity_status")),
            "by_engineering_status": dict(q(con, "select engineering_analysis_status,count(*) from analysis_run_completeness group by engineering_analysis_status")),
        }
        return {
            "page_states": page_states,
            "index_states": index_states,
            "identities": identities,
            "titleblock_fields": fields,
            "annotations": annotations,
            "chains": chains,
            "views": views,
            "comparisons": comparisons,
            "findings": findings,
            "visual_findings": visual_findings,
            "ocr": ocr,
            "references": refs,
            "completeness": completeness,
        }
    finally:
        con.close()


def contract_summary(data: dict) -> dict:
    return {
        "contract_version": data.get("contract_version"),
        "counts": data.get("counts"),
        "comparisons": {
            k: v
            for k, v in (data.get("comparisons") or {}).items()
            if k not in ("items",)
        },
        "coverage": data.get("coverage"),
        "analysis_coverage": data.get("analysis_coverage"),
        "inventory": {
            k: v
            for k, v in (data.get("inventory") or {}).items()
            if k not in ("files", "reconciliation", "inputs")
        },
        "reconciliation": (data.get("inventory") or {}).get("reconciliation"),
        "source_freshness": data.get("source_freshness"),
        "native_dimension_comparison": data.get("native_dimension_comparison"),
        "notes": data.get("notes"),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--mode", choices=("native", "ocr"), default="native")
    parser.add_argument("--sets", default=None, help="comma-separated set ids; default all")
    parser.add_argument("--timeout", type=int, default=2400, help="per-step timeout seconds")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)

    corpus = args.corpus
    out = args.out
    originals = corpus / "originals"
    raw_dir = out / "raw"
    summary_dir = out / "summary"
    data_root = out / "data"
    for d in (raw_dir, summary_dir, data_root):
        d.mkdir(parents=True, exist_ok=True)

    set_ids = sorted(p.name for p in originals.iterdir() if p.is_dir())
    if args.sets:
        wanted = {s.strip() for s in args.sets.split(",") if s.strip()}
        set_ids = [s for s in set_ids if s in wanted]

    # Use the real venv interpreter for both modes. The Windows Store
    # ``python.exe`` alias can hang when its stdout is piped by this driver.
    python = str(OCR_PYTHON)
    profile_flags = (
        ["--offline-full-review"] if args.mode == "ocr"
        else ["--native-dimension-comparison"]
    )

    index = {"mode": args.mode, "generated_at": datetime.now(timezone.utc).isoformat(), "sets": []}
    for set_id in set_ids:
        summary_path = summary_dir / f"{set_id}.json"
        if summary_path.exists() and not args.force:
            print(f"= {set_id}: summary exists")
            index["sets"].append(json.loads(summary_path.read_text(encoding="utf-8")))
            continue
        source = originals / set_id
        data_dir = data_root / set_id
        data_dir.mkdir(parents=True, exist_ok=True)
        db_path = data_dir / "bim_review.sqlite3"
        set_raw = raw_dir / set_id
        steps = {}
        print(f"+ {set_id} ({args.mode})")
        run_id = find_run_id(db_path, source)
        if not run_id:
            res = run_step(
                bridge_cmd(python, "scan", "--data-dir", str(data_dir), "--source", str(source)),
                timeout=args.timeout,
                log_path=set_raw / "scan.log",
            )
            steps["scan"] = {k: v for k, v in res.items() if k != "payload"}
            if res.get("payload"):
                (set_raw / "scan.json").write_text(json.dumps(res["payload"], indent=2, ensure_ascii=False), encoding="utf-8")
                run_id = ((res["payload"].get("data") or {}).get("run_id"))
            if not run_id:
                steps["scan"]["failure"] = "no run id"
                summary = {"set_id": set_id, "mode": args.mode, "steps": steps, "status": "scan_failed"}
                summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
                index["sets"].append(summary)
                continue
        else:
            steps["scan"] = {"ok": True, "reused": True, "run_id": run_id}
        for step in ("extract", "index", "detect"):
            # ``--resume`` is meaningful for extract/index. The detect resume
            # branch refreshes the native comparison through a path that can
            # leave the bridge process alive after it has already persisted a
            # completed detection; run detect without resume so the process
            # exits deterministically. Detection is idempotent and preserves
            # human review.
            extra = ["--resume"] if step in ("extract", "index") else []
            res = run_step(
                bridge_cmd(python, "pipeline", "--data-dir", str(data_dir), "--run-id", run_id,
                           "--step", step, *extra, *profile_flags),
                timeout=args.timeout,
                log_path=set_raw / f"{step}.log",
            )
            steps[step] = {k: v for k, v in res.items() if k != "payload"}
            if res.get("payload"):
                (set_raw / f"{step}.json").write_text(json.dumps(res["payload"], indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"  {step}: ok={res.get('ok')} wall={res.get('wall_s')}s")
            if not res.get("ok"):
                break
        contract = None
        if steps.get("detect", {}).get("ok"):
            res = run_step(
                bridge_cmd(python, "review-contract", "--data-dir", str(data_dir), "--run-id", run_id),
                timeout=args.timeout,
                log_path=set_raw / "review-contract.log",
            )
            steps["review_contract"] = {k: v for k, v in res.items() if k != "payload"}
            if res.get("payload") and res["payload"].get("data"):
                (set_raw / "review-contract.json").write_text(json.dumps(res["payload"], indent=2, ensure_ascii=False), encoding="utf-8")
                contract = contract_summary(res["payload"]["data"])
        detect_payload = None
        detect_file = set_raw / "detect.json"
        if detect_file.exists():
            detect_payload = json.loads(detect_file.read_text(encoding="utf-8"))
        summary = {
            "set_id": set_id,
            "mode": args.mode,
            "run_id": run_id,
            "data_dir": str(data_dir),
            "status": "complete" if steps.get("detect", {}).get("ok") else "failed",
            "steps": steps,
            "detect": (detect_payload or {}).get("data"),
            "contract": contract,
            "db": db_summary(db_path, run_id) if db_path.exists() and run_id else None,
            "finished_at": datetime.now(timezone.utc).isoformat(),
        }
        summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
        index["sets"].append({k: summary[k] for k in ("set_id", "mode", "run_id", "status", "steps")})
        print(f"  -> {summary_path}")
    (out / f"baseline-index-{args.mode}.json").write_text(
        json.dumps(index, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
