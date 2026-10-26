"""Offline Core 2 — real local OCR through the normal bridge (isolated).

Skipped unless the isolated pinned RapidOCR/ONNX Runtime stack is installed. This
proves the source bridge's typed full-review configuration actually reaches the
local OCR runtime, that the recovered value is admitted only with native geometry
corroboration, and that an OCR-assisted V1 comparison/finding is materialized with
provenance. No provider, API key or network is used.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("rapidocr")
pytest.importorskip("onnxruntime")

from bim_engine.review_contract import build_review_contract  # noqa: E402
from bim_engine.storage import Database  # noqa: E402
from tests._offline_core1r_fixture import build_tagged_column_pdf  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
BRIDGE = REPO_ROOT / "desktop" / "bridge" / "bim_bridge.py"


def _bridge(data_dir: Path, *args: str) -> dict:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT / "bim_review_engine")
    env.pop("BIM_V2_DEV", None)
    env.pop("BIM_V2_SYNTHETIC_ROOTS", None)
    proc = subprocess.run(
        [sys.executable, str(BRIDGE), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
    )
    lines = (proc.stdout or "").strip().splitlines()
    assert lines, f"no bridge output; rc={proc.returncode}; stderr={proc.stderr!r}"
    return json.loads(lines[-1])


def _run_step(data_dir: Path, run_id: str, step: str) -> dict:
    out = _bridge(
        data_dir,
        "pipeline", "--data-dir", str(data_dir), "--run-id", run_id,
        "--step", step, "--offline-full-review", "--offline-ocr",
    )
    assert out["ok"] is True, out
    return out["data"]


def test_real_local_ocr_reaches_the_engineering_evidence_layer(tmp_path):
    source = tmp_path / "src"
    source.mkdir()
    build_tagged_column_pdf(
        source / "native.pdf", number="21031-TC-902-20000-1-00-A41", size=500
    )
    build_tagged_column_pdf(
        source / "raster.pdf", number="21031-TC-902-20000-1-00-A42", size=550,
        raster_width=True,
    )
    # The fixture writes its raster source image beside the PDF; it is not a
    # selected drawing input, so remove it before creating the run.
    for png in source.glob("*.png"):
        png.unlink()
    data_dir = tmp_path / "data"

    status = _bridge(
        data_dir,
        "ocr-status", "--data-dir", str(data_dir), "--offline-full-review",
    )["data"]
    assert status["available"] is True, status
    assert status["provider_required"] is False
    assert status["models_verified"] is True
    assert status["backend_available"] is True

    scanned = _bridge(
        data_dir, "scan", "--data-dir", str(data_dir), "--source", str(source)
    )
    assert scanned["ok"] is True, scanned
    run_id = scanned["data"]["run_id"]

    for step in ("extract", "index", "detect"):
        _run_step(data_dir, run_id, step)

    db = Database(data_dir / "bim_review.sqlite3")
    try:
        ocr_runs = db.conn.execute(
            "SELECT * FROM ocr_runs WHERE analysis_run_id = ?", (run_id,)
        ).fetchall()
        assert ocr_runs, "the real local OCR runtime must have recorded a run"
        assert any(int(r["region_count"] or 0) > 0 for r in ocr_runs)
        ocr_annotations = db.conn.execute(
            "SELECT * FROM dimension_annotations WHERE run_id = ? "
            "AND evidence_json LIKE '%\"evidence_origin\": \"ocr\"%'",
            (run_id,),
        ).fetchall()
        assert ocr_annotations, "the OCR number must reach dimension evidence"
        detection = db.conn.execute(
            "SELECT detail FROM run_events WHERE run_id = ? AND kind = ? "
            "ORDER BY event_id DESC LIMIT 1",
            (run_id, "native_dimension_comparison"),
        ).fetchone()
        payload = json.loads(detection["detail"])
        assert payload["status"] == "completed"
        assert payload["ocr_observations"] >= 1
        assert payload["ocr_assisted_comparisons"] >= 1
        assert payload["ocr_assisted_findings"] >= 1

        contract = build_review_contract(db, run_id)
        findings = contract["findings"]
        assert findings
        assert any(
            f["producer"] == "v1_ocr_assisted"
            and f["origin"] == "v1_ocr_assisted_comparison"
            for f in findings
        ), findings
        coverage = contract["analysis_coverage"]
        assert int(coverage.get("ocr_required_pages") or 0) >= 1
        assert int(coverage.get("ocr_completed_pages") or 0) >= 1
        reconciliation = contract["inventory"]["reconciliation"]
        assert reconciliation["selected_occurrences"] == 2
        assert reconciliation["pages_requiring_ocr"] >= 1
        assert reconciliation["pages_ocr_completed"] >= 1
        assert reconciliation["processing_complete"] is True
        # The provider was never selected or called.
        assert contract["analysis_mode"]["mode"] == "v1"
    finally:
        db.close()
