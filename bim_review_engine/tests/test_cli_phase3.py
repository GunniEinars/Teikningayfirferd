"""CLI tests for the Phase 3 commands."""

from __future__ import annotations

import json

from bim_engine.cli import main
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database
from tests._seed import callout_spans, seed_run, title_block_spans

A41 = "77031-TC-902-20000-1-00-A41"
ZZ1 = "77031-TC-902-20000-3-ZZ-001"
ZZ2 = "77031-TC-902-20000-3-ZZ-002"
# CR31 changed R-B1 so an unrecognised marker kind is insufficient evidence and
# produces no finding. The CLI fixture therefore keeps a resolvable-callout rule
# that is still emitted: a callout to a drawing that is absent from the supplied
# collection is documentary completeness (R-D1), not an R-B1 warning.
ZZ3 = "77031-TC-902-20000-3-ZZ-003"


def _page(rel, number, extra=None):
    return {"rel_path": rel, "spans": title_block_spans(number) + (extra or [])}


def _seed(tmp_path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    db = Database(data_dir / "bim_review.sqlite3")
    db.init_schema()
    run_id, _ = seed_run(db, [
        _page("src.pdf", A41,
              callout_spans(ZZ1, "1")
              + callout_spans(ZZ2, "1", marker_x=300, marker_y=800, block_no=3)
              + callout_spans(ZZ3, "1", marker_x=500, marker_y=700, block_no=4)),
        _page("z1.pdf", ZZ1),
        _page("z2.pdf", ZZ2),
    ], run_id="run-cli3", source_root="C:/cli")
    db.close()
    return data_dir, run_id


def _index(data_dir, run_id):
    from bim_engine.config import Config

    cfg = Config(data_dir=data_dir)
    db = Database(cfg.db_path)
    IndexingController(db, cfg).index_run(run_id)
    db.close()


def test_cli_detect_findings_finding_coverage_export(tmp_path, capsys):
    data_dir, run_id = _seed(tmp_path)
    _index(data_dir, run_id)
    dd = str(data_dir)

    assert main(["--data-dir", dd, "detect", "--run-id", run_id]) == 0
    out = capsys.readouterr().out
    assert "CANDIDATE FINDINGS" in out
    assert (data_dir / "reports" / f"{run_id}_finding_candidates.json").exists()

    assert main(["--data-dir", dd, "detections", "--run-id", run_id]) == 0
    assert "det-" in capsys.readouterr().out

    assert main(["--data-dir", dd, "findings", "--run-id", run_id]) == 0
    findings_out = capsys.readouterr().out
    assert "finding(s):" in findings_out
    # Unknown-marker R-B1 is intentionally not emitted since CR31; the absent
    # callout target still produces the documentary R-D1 finding.
    assert "R-D1" in findings_out

    # grab a finding id
    report = json.loads((data_dir / "reports" / f"{run_id}_finding_candidates.json").read_text(encoding="utf-8"))
    fid = report["candidates"][0]["finding_id"]

    assert main(["--data-dir", dd, "finding", "--finding-id", str(fid)]) == 0
    detail = json.loads(capsys.readouterr().out)
    assert detail["evidence"]
    assert detail["finding_fingerprint"]

    assert main(["--data-dir", dd, "rule-coverage", "--run-id", run_id]) == 0
    assert "RULE COVERAGE" in capsys.readouterr().out

    out_path = tmp_path / "export.json"
    assert main(["--data-dir", dd, "export-findings", "--run-id", run_id, "--out", str(out_path)]) == 0
    exported = json.loads(out_path.read_text(encoding="utf-8"))
    assert exported["candidates"]


def test_cli_review_status_survives_rerun(tmp_path, capsys):
    data_dir, run_id = _seed(tmp_path)
    _index(data_dir, run_id)
    dd = str(data_dir)
    assert main(["--data-dir", dd, "detect", "--run-id", run_id]) == 0
    capsys.readouterr()
    report = json.loads((data_dir / "reports" / f"{run_id}_finding_candidates.json").read_text(encoding="utf-8"))
    fid = report["candidates"][0]["finding_id"]

    assert main(["--data-dir", dd, "review-finding", "--finding-id", str(fid),
                 "--status", "accepted", "--note", "staðfest"]) == 0
    capsys.readouterr()

    # Re-run detection; the human review status must survive.
    assert main(["--data-dir", dd, "detect", "--run-id", run_id]) == 0
    capsys.readouterr()
    report2 = json.loads((data_dir / "reports" / f"{run_id}_finding_candidates.json").read_text(encoding="utf-8"))
    same = [c for c in report2["candidates"] if c["finding_id"] == fid]
    assert same and same[0]["review_status"] == "accepted"


def test_cli_detect_unknown_run_returns_1(tmp_path, capsys):
    data_dir = tmp_path / "data"
    assert main(["--data-dir", str(data_dir), "detect", "--run-id", "run-nope"]) == 1
    capsys.readouterr()
