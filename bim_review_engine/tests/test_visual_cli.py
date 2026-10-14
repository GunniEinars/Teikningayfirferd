"""Phase 4 CLI tests."""

from __future__ import annotations

import json

import pytest

from bim_engine.cli import main
from bim_engine.config import Config
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database
from tests._seed import callout_spans, title_block_spans
from tests._visualseed import seed_renderable_run

A41 = "77031-TC-902-20000-1-10-A41"
ZZ1 = "77031-TC-902-20000-3-ZZ-001"
MISSING = "77031-TC-902-20200-3-10-001"

RESPONSE = {
    "observations": [
        {"observation_type": "section_detail_marker", "text_seen": "SNIÐ 1",
         "target_identifier": MISSING, "image_x": 100, "image_y": 100,
         "evidence_text": "marker", "confidence": "high"}
    ],
    "potential_inconsistencies": [
        {"category": "missing_or_unresolved_target",
         "explanation_is": "Tilvísun sem finnst ekki.", "evidence_text": "SNIÐ 1",
         "target_identifier": MISSING, "image_x": 100, "image_y": 100,
         "confidence": "medium", "requires_further_inspection": True}
    ],
    "markers": [], "regions_requiring_deeper_inspection": [],
}


def _seed(tmp_path):
    data_dir = tmp_path / "data"
    db = Database(data_dir / "bim_review.sqlite3")
    db.init_schema()
    pages = [
        {"rel_path": "plan.pdf",
         "spans": title_block_spans(A41)
         + callout_spans(MISSING, "1", marker_x=900, marker_y=500, block_no=3)},
        {"rel_path": "elev.pdf", "spans": title_block_spans(ZZ1)},
    ]
    run_id, mapping, src = seed_renderable_run(db, tmp_path, pages, run_id="run-cli-vis")
    cfg = Config(data_dir=data_dir, source_root=src)
    IndexingController(db, cfg).index_run(run_id)
    db.close()
    return data_dir, run_id, mapping, src


def _vision_config(tmp_path, mapping):
    cfg = {
        "provider": "scripted_fixture",
        "dpi": 72.0,
        "max_pixels": 20000000,
        "params": {"responses": {
            f"page_overview:{mapping['plan.pdf']}": RESPONSE,
            f"page_overview:{mapping['elev.pdf']}": RESPONSE,
        }},
    }
    path = tmp_path / "vision_config.json"
    path.write_text(json.dumps(cfg), encoding="utf-8")
    return path


def test_visual_plan_and_dry_run_and_status(tmp_path, capsys):
    data_dir, run_id, mapping, src = _seed(tmp_path)
    dd = str(data_dir)
    assert main(["--data-dir", dd, "visual-plan", "--run-id", run_id, "--phase", "discovery"]) == 0
    out = capsys.readouterr().out
    assert "VISUAL ANALYSIS PLAN" in out
    assert "Tasks planned" in out

    assert main(["--data-dir", dd, "visual-dry-run", "--run-id", run_id, "--phase", "discovery"]) == 0
    out = capsys.readouterr().out
    assert "VISUAL ANALYSIS OUTCOME" in out
    assert "dry_run" in out

    assert main(["--data-dir", dd, "visual-status", "--run-id", run_id]) == 0
    status = json.loads(capsys.readouterr().out)
    assert status["run_id"] == run_id
    assert status["visual_run_id"]


def test_visual_run_requires_provider(tmp_path, capsys):
    data_dir, run_id, mapping, src = _seed(tmp_path)
    rc = main(["--data-dir", str(data_dir), "visual-run", "--run-id", run_id, "--phase", "discovery"])
    assert rc == 3
    capsys.readouterr()


def test_visual_run_scripted_then_inspect_and_export(tmp_path, capsys, monkeypatch):
    data_dir, run_id, mapping, src = _seed(tmp_path)
    dd = str(data_dir)
    vcfg = _vision_config(tmp_path, mapping)
    rc = main(["--data-dir", dd, "visual-run", "--run-id", run_id, "--phase", "discovery",
               "--vision-config", str(vcfg)])
    assert rc == 0
    out = capsys.readouterr().out
    assert "completed" in out

    assert main(["--data-dir", dd, "visual-observations", "--run-id", run_id]) == 0
    obs_out = capsys.readouterr().out
    assert "observation(s)" in obs_out

    assert main(["--data-dir", dd, "visual-findings", "--run-id", run_id]) == 0
    find_out = capsys.readouterr().out
    assert "visual finding(s)" in find_out

    # export produces the report + coverage files
    assert main(["--data-dir", dd, "visual-export", "--run-id", run_id]) == 0
    capsys.readouterr()
    reports = list((data_dir / "reports").glob(f"{run_id}_*_visual.json"))
    assert reports
    assert list((data_dir / "reports").glob(f"{run_id}_*_visual_coverage.json"))

    assert main(["--data-dir", dd, "visual-coverage", "--run-id", run_id]) == 0
    assert "VISUAL ANALYSIS COVERAGE" in capsys.readouterr().out
