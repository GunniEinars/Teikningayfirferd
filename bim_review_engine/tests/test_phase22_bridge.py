"""Phase 22 bridge wiring: the package review is read-only and DEV-gated."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from bim_engine.cli import main
from bim_engine.storage import Database
from tests._seed import callout_spans, seed_run, span, title_block_spans

BRIDGE = Path(__file__).resolve().parents[2] / "desktop" / "bridge" / "bim_bridge.py"

SOURCE = "77031-TC-902-20000-1-00-A41"
PRESENT = "77031-TC-902-20100-3-ZZ-020"
ABSENT = "77031-TC-902-20200-3-20-002"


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


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _seed(tmp_path: Path) -> tuple[Path, str]:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    db = Database(data_dir / "bim_review.sqlite3")
    db.init_schema()
    run_id, _mapping = seed_run(
        db,
        [
            {
                "rel_path": "source.pdf",
                "spans": title_block_spans(SOURCE)
                + callout_spans(PRESENT, "1", marker_x=900.0, marker_y=500.0, block_no=2)
                + callout_spans(ABSENT, "2", marker_x=900.0, marker_y=700.0, block_no=3),
            },
            {
                "rel_path": "present.pdf",
                "spans": title_block_spans(PRESENT)
                + [span("1 SNIÐ", 300.0, 300.0, 380.0, 315.0, 13.0, block_no=4)]
                + [span("1:20", 300.0, 320.0, 340.0, 335.0, 9.0, block_no=5)],
            },
        ],
        run_id="run-phase22-bridge",
    )
    db.close()
    assert main(["--data-dir", str(data_dir), "index", "--run-id", run_id]) == 0
    assert main(["--data-dir", str(data_dir), "reconcile", "--run-id", run_id]) == 0
    return data_dir, run_id


def test_view_references_read_only_returns_drawing_set_review(tmp_path):
    data_dir, run_id = _seed(tmp_path)
    db_path = data_dir / "bim_review.sqlite3"
    before = _sha(db_path)

    out = _run_bridge(
        "view-references",
        "--data-dir",
        str(data_dir),
        "--run-id",
        run_id,
        "--dev-inspection",
    )
    after = _sha(db_path)
    assert before == after, "view-references must not write the database"
    assert out["ok"] is True
    data = out["data"]
    review = data["drawing_set_review"]
    assert review is not None
    assert review["version"] == "drawing-set-review/1.0.0"
    assert review["counts"]["supplied_drawings"] == 2
    assert review["counts"]["printed_reference_records"] >= 2
    assert review["counts"]["references_needing_review"] >= 1
    categories = {group["category"] for group in review["groups"]}
    assert "referenced_target_not_supplied" in categories
    group = next(
        group
        for group in review["groups"]
        if group["category"] == "referenced_target_not_supplied"
    )
    assert group["target_drawing_identifier"] == ABSENT
    assert group["occurrence_count"] == 1
    assert group["occurrences"][0]["target"] is None
    assert group["summary_is"]
    assert "hönnun" in group["summary_is"]
    assert "villa" not in group["summary_is"].lower()


def test_view_references_read_only_projection_is_available_without_dev_gate(tmp_path):
    """Phase 23: the accepted read-only review is part of the installed product.

    It must remain read-only and deterministic, but it is no longer refused merely
    because the process is a production build.
    """
    data_dir, run_id = _seed(tmp_path)
    before = (data_dir / "bim_review.sqlite3").read_bytes()
    out = _run_bridge(
        "view-references",
        "--data-dir",
        str(data_dir),
        "--run-id",
        run_id,
    )
    assert out["ok"] is True
    assert out["data"]["drawing_set_review"] is not None
    assert (data_dir / "bim_review.sqlite3").read_bytes() == before


def test_stale_index_evidence_is_refused_without_a_review(tmp_path):
    data_dir, run_id = _seed(tmp_path)
    db = Database(data_dir / "bim_review.sqlite3")
    try:
        db.conn.execute(
            "UPDATE index_run_meta SET rule_version = '2.4.0' WHERE run_id = ?",
            (run_id,),
        )
    finally:
        db.close()
    out = _run_bridge(
        "view-references",
        "--data-dir",
        str(data_dir),
        "--run-id",
        run_id,
        "--dev-inspection",
    )
    assert out["ok"] is True
    assert out["data"]["available"] is False
    assert out["data"]["stale_evidence"] is True
    assert out["data"]["drawing_set_review"] is None
