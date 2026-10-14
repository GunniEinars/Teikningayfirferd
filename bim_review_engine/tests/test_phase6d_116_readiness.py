"""Phase 6D readiness — synthetic large-collection (116-PDF) workflow.

The owner will run the first real bulk test over a folder of 116 engineering
PDF drawings. These tests exercise the **production bridge** (the same adapter
the desktop shell calls) end-to-end over a *synthetic* 116-PDF folder, so the
confidential originals are never read, transmitted or modified:

* a large folder is inspected, and the expected PDF inventory is identified
  (116 PDFs, non-PDF files reported as unsupported);
* a fresh run is registered and a full offline visual pass completes with no
  arbitrary financial ceiling (a non-live scripted provider, no budget);
* actual progress and unresolved work are reported honestly;
* a partially-completed run can be stopped (bounded) and resumed, and resumed
  work never re-sends an already-completed request;
* the source PDFs are preserved byte-for-byte;
* registering a new run never corrupts an existing run.

The offline scripted provider is the bridge's isolated development fixture
(``BIM_TEST_VISUAL_FIXTURE``); it is never reachable from the user interface and
no live provider is contacted.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import fitz
import pytest

BRIDGE = Path(__file__).resolve().parents[2] / "desktop" / "bridge" / "bim_bridge.py"

pytestmark = pytest.mark.skipif(not BRIDGE.is_file(), reason="bridge script not present")

DISCOVERY = {
    "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
    "observations": [{
        "observation_type": "visible_text",
        "text_seen": "GRUNNMYND",
        "image_x": 60,
        "image_y": 60,
        "evidence_text": "label GRUNNMYND printed on the sheet",
        "confidence": "high",
        "requires_further_inspection": False,
    }],
    "potential_inconsistencies": [],
    "markers": [],
    "regions_requiring_deeper_inspection": [],
}

_FAST_RENDER = ("--no-adaptive-tiling", "--dpi", "50", "--max-pixels", "2000000")


def _bridge(*args: str, env_extra: dict | None = None) -> dict:
    env = dict(os.environ)
    if env_extra:
        env.update(env_extra)
    proc = subprocess.run(
        [sys.executable, str(BRIDGE), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
    )
    lines = (proc.stdout or "").strip().splitlines()
    assert lines, f"no bridge output; stderr={proc.stderr!r}"
    return json.loads(lines[-1])


def _make_collection(root: Path, *, count: int, prefix: str) -> Path:
    src = root / "src"
    src.mkdir(parents=True, exist_ok=True)
    for i in range(1, count + 1):
        doc = fitz.open()
        page = doc.new_page(width=420, height=594)
        page.insert_text((30, 40), f"Nr. teikningar: {prefix}{i:03d}", fontsize=10)
        page.insert_text((30, 60), f"SHEET {i} GRUNNMYND scale 1:50", fontsize=10)
        doc.save(str(src / f"{prefix}{i:03d}.pdf"))
        doc.close()
    (src / "notes.txt").write_text("not a drawing", encoding="utf-8")
    return src


def _hashes(src: Path) -> dict:
    return {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(src.glob("*.pdf"))
    }


def _fixture_env(root: Path) -> dict:
    responses = root / "responses.json"
    responses.write_text(json.dumps({"page_overview": DISCOVERY}), encoding="utf-8")
    return {
        "BIM_TEST_VISUAL_FIXTURE": "1",
        "BIM_TEST_VISUAL_ROOT": str(root),
        "BIM_TEST_VISUAL_RESPONSES": str(responses),
    }


def _register(data: Path, src: Path) -> str:
    scan = _bridge("scan", "--data-dir", str(data), "--source", str(src),
                   "--notes", "readiness")
    assert scan["ok"], scan
    return scan["data"]["run_id"]


def test_synthetic_116_pdf_full_workflow(tmp_path):
    src = _make_collection(tmp_path, count=116, prefix="77031-TC-902-20000-1-10-A")
    before = _hashes(src)
    assert len(before) == 116

    # Inventory: the exact expected PDF set is identified; non-PDFs are reported.
    inspect = _bridge("inspect-folder", "--path", str(src))
    assert inspect["data"]["pdf_count"] == 116
    assert inspect["data"]["unsupported_count"] == 1

    data = tmp_path / "data"
    run_id = _register(data, src)
    status = _bridge("run-status", "--data-dir", str(data), "--run-id", run_id)
    assert status["data"]["total_files"] == 116
    assert status["data"]["total_pages"] == 116
    assert status["data"]["page_states"] == {"pending": 116}

    assert _bridge("pipeline", "--data-dir", str(data), "--run-id", run_id,
                   "--step", "extract")["ok"]
    indexed = _bridge("pipeline", "--data-dir", str(data), "--run-id", run_id,
                      "--step", "index")
    assert indexed["data"]["indexed"] == 116

    # Full offline visual pass: no live provider, no budget ceiling supplied.
    visual = _bridge("pipeline", "--data-dir", str(data), "--run-id", run_id,
                     "--step", "visual", *_FAST_RENDER, env_extra=_fixture_env(tmp_path))
    assert visual["ok"], visual
    data_out = visual["data"]
    assert data_out["is_live"] is False
    assert data_out["tasks"]["completed"] == 116
    assert data_out["tasks"]["failed"] == 0 and data_out["tasks"]["pending"] == 0
    assert data_out["coverage"] == {"full": 116}

    # Honest progress / unresolved work report.
    vs = _bridge("visual-status", "--data-dir", str(data), "--run-id", run_id)["data"]
    assert vs["task_states"] == {"completed": 116}
    assert vs["coverage"] == {"full": 116}
    assert vs["interrupted_task_count"] == 0

    # Source PDFs are untouched (read-only processing).
    assert _hashes(src) == before


def test_stop_resume_reports_progress_and_never_resends(tmp_path):
    src = _make_collection(tmp_path, count=116, prefix="77031-TC-902-20100-3-10-0")
    data = tmp_path / "data"
    run_id = _register(data, src)
    assert _bridge("pipeline", "--data-dir", str(data), "--run-id", run_id,
                   "--step", "extract")["ok"]
    assert _bridge("pipeline", "--data-dir", str(data), "--run-id", run_id,
                   "--step", "index")["ok"]
    env = _fixture_env(tmp_path)

    # A bounded first pass (as if stopped after a batch).
    first = _bridge("pipeline", "--data-dir", str(data), "--run-id", run_id,
                    "--step", "visual", "--limit", "40", *_FAST_RENDER, env_extra=env)["data"]
    assert first["tasks"]["completed"] == 40
    assert first["tasks"]["pending"] == 76
    vrid = first["visual_run_id"]

    # The unresolved work is reported honestly.
    mid = _bridge("visual-status", "--data-dir", str(data), "--run-id", run_id)["data"]
    assert mid["task_states"].get("completed") == 40
    assert mid["task_states"].get("pending") == 76
    assert mid["coverage"].get("full", 0) == 40

    # Resume completes the remainder.
    second = _bridge("pipeline", "--data-dir", str(data), "--run-id", run_id,
                     "--step", "visual", "--resume", "--visual-run-id", vrid,
                     *_FAST_RENDER, env_extra=env)["data"]
    assert second["visual_run_id"] == vrid, "resume must reuse the same visual run"
    assert second["tasks"]["completed"] == 116
    assert second["tasks"]["pending"] == 0

    # No request was sent twice: parsed responses == distinct fingerprints.
    con = sqlite3.connect(str(data / "bim_review.sqlite3"))
    try:
        rows = con.execute(
            "SELECT COUNT(*), COUNT(DISTINCT request_fingerprint) "
            "FROM visual_model_responses WHERE visual_run_id = ? AND parsed_ok = 1",
            (vrid,),
        ).fetchone()
        assert rows == (116, 116)
    finally:
        con.close()


def test_new_run_does_not_corrupt_existing_run(tmp_path):
    data = tmp_path / "data"
    src_a = _make_collection(tmp_path / "A", count=8, prefix="77031-TC-902-20000-1-10-A")
    run_a = _register(data, src_a)
    assert _bridge("pipeline", "--data-dir", str(data), "--run-id", run_a,
                   "--step", "extract")["ok"]
    assert _bridge("pipeline", "--data-dir", str(data), "--run-id", run_a,
                   "--step", "index")["ok"]
    before = _bridge("run-status", "--data-dir", str(data), "--run-id", run_a)["data"]

    src_b = _make_collection(tmp_path / "B", count=5, prefix="77031-TC-902-20000-1-10-B")
    run_b = _register(data, src_b)
    assert run_a != run_b
    assert _bridge("pipeline", "--data-dir", str(data), "--run-id", run_b,
                   "--step", "extract")["ok"]

    after = _bridge("run-status", "--data-dir", str(data), "--run-id", run_a)["data"]
    assert after["total_files"] == before["total_files"] == 8
    assert after["total_pages"] == before["total_pages"] == 8
    assert after["source_root_hash"] == before["source_root_hash"]

    runs = _bridge("runs", "--data-dir", str(data))["data"]["runs"]
    ids = {r["run_id"] for r in runs}
    assert {run_a, run_b} <= ids
