"""Regression tests for the desktop bridge commands (Phase 5B).

The bridge is the thin adapter the Tauri shell calls. These run it as a real
subprocess (the same way Rust does) so the JSON envelope contract is exercised
end to end, without a GUI.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import fitz
import pytest

BRIDGE = Path(__file__).resolve().parents[2] / "desktop" / "bridge" / "bim_bridge.py"


def _run_bridge(*args: str) -> dict:
    proc = subprocess.run(
        [sys.executable, str(BRIDGE), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    line = (proc.stdout or "").strip().splitlines()
    assert line, f"no output; stderr={proc.stderr!r}"
    return json.loads(line[-1])


def _make_sheet(path: Path) -> None:
    doc = fitz.open()
    page = doc.new_page(width=600, height=900)
    y = 60.0
    for label, value in (
        ("Verkefni:", "DEMO21"),
        ("Verknúmer:", "77031"),
        ("Fagsvið/AD:", "Burðarvirki"),
        ("Nr. teikningar:", "77031-TC-902-20000-1-10-A41"),
    ):
        page.insert_text((40, y), label, fontsize=12)
        page.insert_text((40, y + 26), value, fontsize=12)
        y += 90.0
    doc.save(str(path))
    doc.close()


@pytest.fixture(scope="module")
def bridge_available() -> bool:
    if not BRIDGE.is_file():
        pytest.skip("bridge script not present")
    return True


def test_doctor_reports_engine_importable(bridge_available):
    out = _run_bridge("doctor")
    assert out["ok"] is True
    assert out["data"]["engine_importable"] is True


def test_inspect_folder_counts_pdfs(tmp_path, bridge_available):
    src = tmp_path / "src"
    src.mkdir()
    _make_sheet(src / "sheet.pdf")
    (src / "notes.txt").write_text("ignore me", encoding="utf-8")
    out = _run_bridge("inspect-folder", "--path", str(src))
    assert out["ok"] is True
    assert out["data"]["pdf_count"] == 1
    assert out["data"]["unsupported_count"] == 1
    assert out["data"]["inaccessible_count"] == 0


def test_project_metadata_is_source_grounded(tmp_path, bridge_available):
    src = tmp_path / "src"
    src.mkdir()
    _make_sheet(src / "77031-TC-902-20000-1-10-A41.pdf")
    out = _run_bridge("project-metadata", "--source", str(src), "--limit", "2")
    assert out["ok"] is True
    fields = {f["key"]: f for f in out["data"]["fields"]}
    assert fields["project"]["value"] == "DEMO21"
    assert fields["project"]["sources"], "suggested value must cite a source"
    assert out["data"]["ai_used"] is False


def test_detect_step_transports_native_comparison_status(tmp_path, bridge_available):
    """The bridge must source comparison status from the detection result.

    Installed analysis deliberately does not enable the development feature, so
    the contract field is present and truthfully ``null``. The enabled-path
    serialisation is covered by the engine's ``DetectionOutcome.to_dict`` test.
    """
    src = tmp_path / "src"
    src.mkdir()
    _make_sheet(src / "sheet.pdf")
    data_dir = tmp_path / "data"

    scanned = _run_bridge("scan", "--data-dir", str(data_dir), "--source", str(src))
    assert scanned["ok"] is True
    run_id = scanned["data"]["run_id"]

    index_out = _run_bridge(
        "pipeline", "--data-dir", str(data_dir), "--run-id", run_id, "--step", "index"
    )
    assert index_out["ok"] is True
    assert "native_dimension_comparison" not in index_out["data"]

    detected = _run_bridge(
        "pipeline", "--data-dir", str(data_dir), "--run-id", run_id, "--step", "detect"
    )
    assert detected["ok"] is True
    assert "native_dimension_comparison" in detected["data"]
    assert detected["data"]["native_dimension_comparison"] is None


def test_run_recover_marks_an_abandoned_run_and_is_idempotent(tmp_path, bridge_available):
    """R1 bridge contract: a running row with no live worker is reconciled."""
    import sqlite3

    src = tmp_path / "src"
    src.mkdir()
    _make_sheet(src / "sheet.pdf")
    data_dir = tmp_path / "data"

    scanned = _run_bridge("scan", "--data-dir", str(data_dir), "--source", str(src))
    assert scanned["ok"] is True
    run_id = scanned["data"]["run_id"]

    db_path = data_dir / "bim_review.sqlite3"
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("UPDATE runs SET status = 'running' WHERE run_id = ?", (run_id,))
        conn.commit()
    finally:
        conn.close()

    recovered = _run_bridge(
        "run-recover",
        "--data-dir",
        str(data_dir),
        "--run-id",
        run_id,
        "--outcome",
        "interrupted",
    )
    assert recovered["ok"] is True
    assert recovered["data"]["changed"] is True
    assert recovered["data"]["status"] == "interrupted"

    again = _run_bridge(
        "run-recover",
        "--data-dir",
        str(data_dir),
        "--run-id",
        run_id,
        "--outcome",
        "interrupted",
    )
    assert again["ok"] is True
    assert again["data"]["changed"] is False

    status = _run_bridge("run-status", "--data-dir", str(data_dir), "--run-id", run_id)
    assert status["ok"] is True
    assert status["data"]["status"] == "interrupted"
