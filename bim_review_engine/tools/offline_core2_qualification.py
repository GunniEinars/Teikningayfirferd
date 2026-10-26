"""Offline Core 2 isolated qualification runner (source development only).

Runs the same bridge child process the Rust desktop shell starts, against
disposable synthetic collections. It records exact run identifiers, input/page
reconciliation, V1/V2 stage outcomes, finding fingerprints, pause/resume and
offline/OCR-unavailable behavior. It never touches installed application data,
production databases, historical collections, credentials or a provider.

Run from the repository root with the isolated OCR virtual environment:

    .venv-ocr\\Scripts\\python.exe bim_review_engine\\tools\\offline_core2_qualification.py

The output is JSON on stdout and, with ``--output``, the same JSON in a file.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
REPO = ENGINE.parent
BRIDGE = REPO / "desktop" / "bridge" / "bim_bridge.py"
sys.path.insert(0, str(ENGINE))

import fitz  # noqa: E402

from bim_engine.review_contract import build_review_contract  # noqa: E402
from bim_engine.storage import Database  # noqa: E402
from tests._offline_core1r_fixture import build_tagged_column_pdf  # noqa: E402


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _seconds(start: str | None, end: str | None) -> float | None:
    if not start or not end:
        return None
    return round(
        (datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds(),
        3,
    )


def _clean_pngs(root: Path) -> None:
    for png in root.rglob("*.png"):
        png.unlink()


def _plain_pdf(path: Path, *, text: str = "drawing", pages: int = 1) -> None:
    doc = fitz.open()
    for index in range(pages):
        page = doc.new_page()
        page.insert_text((72, 72), f"{text} {index + 1}")
    doc.save(str(path))
    doc.close()


def _accountability_collection(root: Path) -> Path:
    src = root / "src"
    src.mkdir()
    _plain_pdf(src / "a.pdf")
    (src / "sub").mkdir()
    shutil.copyfile(src / "a.pdf", src / "sub" / "a-copy.pdf")
    _plain_pdf(src / "multi.pdf", pages=3, text="multi")
    (src / "corrupt.pdf").write_bytes(b"not a pdf at all")
    doc = fitz.open()
    doc.new_page().insert_text((72, 72), "secret")
    doc.save(
        str(src / "encrypted.pdf"),
        encryption=fitz.PDF_ENCRYPT_AES_256,
        owner_pw="owner",
        user_pw="user",
    )
    doc.close()
    (src / "zero.pdf").write_bytes(
        b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
        b"2 0 obj<</Type/Pages/Count 0/Kids[]>>endobj\n"
        b"trailer<</Root 1 0 R>>\n%%EOF\n"
    )
    (src / "notes.txt").write_text("unsupported", encoding="utf-8")
    return src


def _tagged_pair(root: Path, *, size_b: int, raster_b: bool = False) -> Path:
    src = root / "src"
    src.mkdir(parents=True)
    build_tagged_column_pdf(
        src / "native.pdf", number="21031-TC-902-20000-1-00-A41", size=500
    )
    build_tagged_column_pdf(
        src / "compare.pdf",
        number="21031-TC-902-20000-1-00-A42",
        size=size_b,
        raster_width=raster_b,
    )
    _clean_pngs(src)
    return src


class Runner:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.cases: dict[str, dict] = {}
        self.child_provider_keys_present: bool | None = None
        self.ocr_runtime: dict | None = None
        self.network_block_dir = root / "_network_block"
        self.network_block_dir.mkdir()
        (self.network_block_dir / "sitecustomize.py").write_text(
            "import socket\n"
            "def _blocked(*args, **kwargs):\n"
            "    raise OSError('network disabled by Offline Core 2 qualification')\n"
            "class _BlockedSocket(socket.socket):\n"
            "    def __init__(self, *args, **kwargs):\n"
            "        raise OSError('network disabled by Offline Core 2 qualification')\n"
            "socket.socket = _BlockedSocket\n"
            "socket.create_connection = _blocked\n"
            "socket.getaddrinfo = _blocked\n",
            encoding="utf-8",
        )

    def probe_ocr(self) -> None:
        probe = self.root / "_ocr_probe"
        probe.mkdir(parents=True, exist_ok=True)
        out = self.bridge(
            probe,
            "ocr-status", "--data-dir", str(probe), "--offline-full-review",
            dev=False,
        )
        self.ocr_runtime = out.get("data") if out.get("ok") else {
            "ok": False,
            "error": out.get("error"),
        }

    def bridge(
        self,
        data_dir: Path,
        *args: str,
        dev: bool = True,
        model_dir: Path | None = None,
        block_network: bool = False,
    ) -> dict:
        env = dict(os.environ)
        python_path = [str(ENGINE)]
        if block_network:
            python_path.insert(0, str(self.network_block_dir))
        env["PYTHONPATH"] = os.pathsep.join(python_path)
        for key in (
            "DEEPSEEK_API_KEY",
            "BIM_API_KEY",
            "BIM_V2_PRODUCTION",
            "BIM_V2_DEV",
            "BIM_V2_SYNTHETIC_ROOTS",
            "BIM_OCR_EXPERIMENTAL",
            "BIM_OCR_FUSION",
        ):
            env.pop(key, None)
        # The child environment is the proof: no provider credential exists in
        # the process that runs the analysis.
        self.child_provider_keys_present = any(
            key in env for key in ("DEEPSEEK_API_KEY", "BIM_API_KEY")
        )
        if dev:
            env["BIM_V2_DEV"] = "1"
            env["BIM_V2_SYNTHETIC_ROOTS"] = str(self.root)
        if model_dir is not None:
            args = (*args, "--ocr-model-dir", str(model_dir))
        started = time.perf_counter()
        proc = subprocess.run(
            [sys.executable, str(BRIDGE), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
        )
        elapsed = round(time.perf_counter() - started, 3)
        lines = (proc.stdout or "").strip().splitlines()
        if not lines:
            raise RuntimeError(
                f"bridge produced no JSON: rc={proc.returncode} stderr={proc.stderr[-1000:]}"
            )
        payload = json.loads(lines[-1])
        payload["_elapsed_s"] = elapsed
        return payload

    def full_review(
        self,
        name: str,
        source: Path,
        *,
        include_visual: bool = True,
        model_dir: Path | None = None,
        block_network: bool = False,
        pause_resume: bool = False,
        run_label: str = "",
        data_dir_override: Path | None = None,
    ) -> dict:
        case_root = self.root / name
        data_dir = data_dir_override or (case_root / "data")
        data_dir.mkdir(parents=True, exist_ok=True)
        started = _now()
        stages: dict[str, dict] = {}
        scanned = self.bridge(
            data_dir,
            "scan", "--data-dir", str(data_dir), "--source", str(source),
            dev=True,
        )
        if not scanned.get("ok"):
            raise RuntimeError(f"{name}: scan failed: {scanned}")
        run_id = scanned["data"]["run_id"]
        stages["scan"] = {"ok": True, "elapsed_s": scanned["_elapsed_s"]}

        def step(step_name: str, *extra: str) -> dict:
            out = self.bridge(
                data_dir,
                "pipeline", "--data-dir", str(data_dir), "--run-id", run_id,
                "--step", step_name, "--offline-full-review", "--offline-ocr",
                *extra,
                dev=True,
                model_dir=model_dir,
                block_network=block_network,
            )
            stages[step_name] = {
                "ok": bool(out.get("ok")),
                "elapsed_s": out.get("_elapsed_s"),
                "error": out.get("error"),
                "status": out.get("data", {}).get("status"),
                "reused": out.get("data", {}).get("reused"),
            }
            return out

        for step_name in ("extract", "index", "detect"):
            out = step(step_name)
            if not out.get("ok") and step_name != "detect":
                raise RuntimeError(f"{name}: {step_name} failed: {out}")

        pause_status = None
        resume_status = None
        if pause_resume:
            control = self.bridge(
                data_dir,
                "visual-control", "--data-dir", str(data_dir),
                "--run-id", run_id, "--action", "pause",
                dev=True,
            )
            paused = step("visual", "--analysis-mode", "v2_engineering", "--phase", "full")
            pause_status = {
                "control_ok": bool(control.get("ok")),
                "paused": bool(paused.get("data", {}).get("paused")),
                "status": paused.get("data", {}).get("run_status"),
                "elapsed_s": paused.get("_elapsed_s"),
            }
            resumed = step(
                "visual", "--analysis-mode", "v2_engineering", "--phase", "full",
                "--resume",
            )
            resume_status = {
                "ok": bool(resumed.get("ok")),
                "paused": bool(resumed.get("data", {}).get("paused")),
                "status": resumed.get("data", {}).get("run_status"),
                "execution_status": resumed.get("data", {}).get("execution_status"),
                "elapsed_s": resumed.get("_elapsed_s"),
            }
        elif include_visual:
            step("visual", "--analysis-mode", "v2_engineering", "--phase", "full")

        run_status = self.bridge(
            data_dir, "run-status", "--data-dir", str(data_dir),
            "--run-id", run_id, dev=False,
        )["data"]
        visual_status = self.bridge(
            data_dir, "visual-status", "--data-dir", str(data_dir),
            "--run-id", run_id, dev=False,
        )["data"]

        db = Database(data_dir / "bim_review.sqlite3")
        try:
            contract = build_review_contract(db, run_id)
            findings = contract.get("findings") or []
            comparison_block = contract.get("comparisons") or {}
            comps = comparison_block.get("items") or []
            comparison_count = int(
                comparison_block.get("count") or (contract.get("counts") or {}).get(
                    "comparisons", 0
                )
            )
            ocr_runs = db.conn.execute(
                "SELECT region_count, line_count, status, started_at, completed_at "
                "FROM ocr_runs WHERE analysis_run_id = ?",
                (run_id,),
            ).fetchall()
            finding_keys = sorted({
                str(item.get("fingerprint") or (
                    item.get("producer"), item.get("category"),
                    item.get("element_identifier"), item.get("source_value"),
                    item.get("target_value"),
                ))
                for item in findings
            })
            case = {
                "run_id": run_id,
                "run_label": run_label,
                "source_root": str(source),
                "data_dir": str(data_dir),
                "started_at": started,
                "finished_at": _now(),
                "run_status": run_status.get("status"),
                "stages": stages,
                "pause_resume": {"pause": pause_status, "resume": resume_status},
                "inventory": {
                    key: contract.get("inventory", {}).get(key)
                    for key in (
                        "total_files", "total_pages", "processed_pages",
                        "incomplete_pages", "alternative_required_pages",
                        "failed_pages", "unique_evidence_pages",
                        "occurrence_authoritative",
                    )
                },
                "reconciliation": {
                    key: contract.get("inventory", {}).get("reconciliation", {}).get(key)
                    for key in (
                        "selected_occurrences", "pdf_occurrences",
                        "unsupported_inputs", "accepted_supported_pdfs",
                        "corrupted_unreadable_inputs", "duplicate_content_inputs",
                        "discovered_pdf_pages", "registered_pages",
                        "unique_evidence_pages", "shared_evidence_page_reuses",
                        "pages_analyzed_natively", "pages_alternative_required",
                        "pages_requiring_ocr", "pages_ocr_completed",
                        "pages_ocr_incomplete", "pages_limited_or_unreadable",
                        "processed_inputs", "limited_inputs", "failed_inputs",
                        "pending_inputs", "deferred_inputs", "outstanding_work",
                        "accountability_complete", "processing_complete",
                        "v1_complete", "v2_complete", "engineering_complete",
                        "complete", "limitations",
                    )
                },
                "inputs": [
                    {
                        "input_id": item.get("input_id"),
                        "rel_path": item.get("rel_path"),
                        "kind": item.get("kind"),
                        "status": item.get("input_status") or item.get("status"),
                        "disposition": item.get("disposition"),
                        "reason": item.get("reason"),
                        "page_count": item.get("page_count"),
                        "pages_registered": item.get("pages_registered"),
                        "pages_processed": item.get("pages_processed"),
                        "pages_failed": item.get("pages_failed"),
                        "content_duplicate_of_input_id": item.get(
                            "content_duplicate_of_input_id"
                        ),
                    }
                    for item in contract.get("inventory", {}).get("files", [])
                ],
                "analysis_mode": contract.get("analysis_mode"),
                "findings": {
                    "count": len(findings),
                    "fingerprints": finding_keys,
                    "producers": sorted({
                        str(item.get("producer")) for item in findings
                    }),
                    "ocr_assisted": sorted({
                        str(item.get("producer")) for item in findings
                        if "ocr" in str(item.get("producer") or "")
                    }),
                    "input_occurrences": sorted({
                        str(uid) for item in findings
                        for uid in (item.get("input_occurrences") or [])
                    }),
                },
                "comparisons": {
                    "count": comparison_count,
                    "by_kind": comparison_block.get("by_kind") or {},
                    "by_outcome": comparison_block.get("by_outcome") or {},
                },
                "ocr": {
                    "required_pages": contract.get("analysis_coverage", {}).get(
                        "ocr_required_pages"
                    ),
                    "completed_pages": contract.get("analysis_coverage", {}).get(
                        "ocr_completed_pages"
                    ),
                    "coverage_status": contract.get("analysis_coverage", {}).get(
                        "status"
                    ),
                    "runs": [
                        {
                            "regions": int(row["region_count"] or 0),
                            "lines": int(row["line_count"] or 0),
                            "status": row["status"],
                            "started_at": row["started_at"],
                            "completed_at": row["completed_at"],
                            "duration_s": _seconds(
                                row["started_at"], row["completed_at"]
                            ),
                        }
                        for row in ocr_runs
                    ],
                },
                "provider": {
                    "live": bool(
                        (contract.get("analysis_mode") or {}).get("v2", {}).get(
                            "provider_live", False
                        )
                    ),
                    "requests": int(
                        (visual_status.get("progress") or {}).get("provider", {}).get(
                            "requests", 0
                        )
                    ),
                },
                "visual_status": {
                    "status": visual_status.get("status"),
                    "task_states": visual_status.get("task_states"),
                    "engineering_complete": visual_status.get("engineering_complete"),
                    "partial_coverage": visual_status.get("partial_coverage"),
                },
                "db_bytes": (data_dir / "bim_review.sqlite3").stat().st_size,
            }
            self.cases[name] = case
            return case
        finally:
            db.close()

    def result(self) -> dict:
        return {
            "type": "offline_core2_qualification",
            "version": "1.0.0",
            "generated_at": _now(),
            "host": {
                "platform": sys.platform,
                "python": sys.version.split()[0],
                "executable": sys.executable,
            },
            "source": {
                "head": subprocess.check_output(
                    ["git", "-C", str(REPO), "rev-parse", "HEAD"], text=True
                ).strip(),
                "tree": subprocess.check_output(
                    ["git", "-C", str(REPO), "rev-parse", "HEAD^{tree}"], text=True
                ).strip(),
            },
            "offline": {
                # Parent credentials (if any) are deliberately removed from every
                # child process; this reports the child environment, not the host.
                "provider_keys_present": bool(self.child_provider_keys_present),
                "provider_keys_removed": True,
                "network_blocked_case": "G_offline_network_blocked",
            },
            "ocr_runtime": self.ocr_runtime,
            "cases": self.cases,
            "limitations": [
                "This runs the source bridge, not the installed Windows GUI. A real "
                "graphical Tauri session was not automated in this environment.",
                "V2 remains native-equivalent and does not consume OCR in this slice; "
                "OCR-assisted comparisons are V1 and require native geometry.",
                "The normal desktop folder selection cannot select the same path twice; "
                "identical content at distinct paths is preserved as distinct inputs.",
            ],
        }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default=None)
    parser.add_argument("--keep", action="store_true")
    args = parser.parse_args()
    root = Path(tempfile.mkdtemp(prefix="offline-core2-qual-"))
    runner = Runner(root)
    error: str | None = None
    result: dict | None = None
    try:
        runner.probe_ocr()
        native = _tagged_pair(root / "native", size_b=550)
        mixed = _tagged_pair(root / "mixed", size_b=550, raster_b=True)
        control = _tagged_pair(root / "control", size_b=500)
        accountability = _accountability_collection(root)
        empty_models = root / "empty_models"
        empty_models.mkdir()

        print("A: native-only full review", file=sys.stderr)
        runner.full_review("A_native_full_review", native, run_label="native 500 vs 550")
        print("B: mixed raster/native with real local OCR", file=sys.stderr)
        runner.full_review(
            "B_mixed_ocr_full_review", mixed, run_label="native 500 vs raster 550"
        )
        print("C: input accountability collection", file=sys.stderr)
        runner.full_review(
            "C_input_accountability", accountability,
            run_label="duplicate/corrupt/encrypted/zero/unsupported",
        )
        print("D: matching control", file=sys.stderr)
        runner.full_review("D_matching_control", control, run_label="native 500 vs 500")
        print("E: pause/resume", file=sys.stderr)
        runner.full_review(
            "E_pause_resume", _tagged_pair(root / "pause", size_b=550),
            pause_resume=True, run_label="pause at safe boundary then resume",
        )
        print("F: OCR unavailable", file=sys.stderr)
        runner.full_review(
            "F_ocr_unavailable", _tagged_pair(root / "nocr", size_b=550, raster_b=True),
            model_dir=empty_models, run_label="empty pinned model dir",
        )
        print("G: offline network block", file=sys.stderr)
        runner.full_review(
            "G_offline_network_blocked",
            _tagged_pair(root / "offline", size_b=550, raster_b=True),
            block_network=True, run_label="socket-blocked real OCR",
        )
        print("H: repeatability / cache reuse", file=sys.stderr)
        repeat_source = _tagged_pair(root / "repeat", size_b=550, raster_b=True)
        first = runner.full_review(
            "H_repeatability_run1", repeat_source, run_label="first run"
        )
        repeat_data = Path(first["data_dir"])
        # A second run in the same isolated data root: content and OCR cache reuse.
        second = runner.full_review(
            "H_repeatability_run2", repeat_source, run_label="second run",
            data_dir_override=repeat_data,
        )
        result = runner.result()
        result["repeatability"] = {
            "run1": {
                "run_id": first["run_id"],
                "findings": first["findings"]["fingerprints"],
                "ocr_runs": first["ocr"]["runs"],
                "processing_complete": first["reconciliation"]["processing_complete"],
            },
            "run2": {
                "run_id": second["run_id"],
                "findings": second["findings"]["fingerprints"],
                "ocr_runs": second["ocr"]["runs"],
                "processing_complete": second["reconciliation"]["processing_complete"],
            },
            "same_findings": first["findings"]["fingerprints"]
            == second["findings"]["fingerprints"],
            "data_root": str(repeat_data),
        }
    except Exception as exc:  # noqa: BLE001 - surfaced in the evidence payload
        import traceback

        error = f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}"
    finally:
        payload = result or runner.result()
        if error:
            payload["error"] = error
        text = json.dumps(payload, ensure_ascii=False, indent=2)
        if args.output:
            out = Path(args.output)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(text, encoding="utf-8")
            print(f"wrote {out}", file=sys.stderr)
        print(text)
        if not args.keep:
            shutil.rmtree(root, ignore_errors=True)
    return 1 if error else 0


if __name__ == "__main__":
    raise SystemExit(main())
