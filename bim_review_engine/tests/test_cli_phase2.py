"""CLI tests for the Phase 2 commands."""

from __future__ import annotations

import json

from bim_engine.cli import main
from bim_engine.storage import Database
from tests._seed import callout_spans, seed_run, title_block_spans

A41 = "77031-TC-902-20000-1-00-A41"
D001 = "77031-TC-902-20100-3-00-001"


def _seed(tmp_path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    db = Database(data_dir / "bim_review.sqlite3")
    db.init_schema()
    run_id, mapping = seed_run(db, [
        {"rel_path": "source.pdf", "spans": title_block_spans(A41) + callout_spans(D001, "1")},
        {"rel_path": "target.pdf", "spans": title_block_spans(D001)},
    ])
    db.close()
    return data_dir, run_id


def test_cli_index_status_refs_unresolved_reconcile_reindex(tmp_path, capsys):
    data_dir, run_id = _seed(tmp_path)
    dd = str(data_dir)

    assert main(["--data-dir", dd, "index", "--run-id", run_id]) == 0
    out = capsys.readouterr().out
    assert "INDEX COVERAGE REPORT (PHASE 2)" in out

    assert main(["--data-dir", dd, "index-status", "--run-id", run_id]) == 0
    status = json.loads(capsys.readouterr().out)
    assert status["pages_total"] == 2
    assert status["page_states"].get("indexed") == 2

    assert main(["--data-dir", dd, "refs", "--run-id", run_id, "--drawing", D001]) == 0
    refs_out = capsys.readouterr().out
    assert D001 in refs_out
    assert "callout_target" in refs_out

    assert main(["--data-dir", dd, "unresolved", "--run-id", run_id]) == 0
    capsys.readouterr()

    assert main(["--data-dir", dd, "reconcile", "--run-id", run_id]) == 0
    assert "RECONCILIATION" in capsys.readouterr().out

    assert main(["--data-dir", dd, "reindex", "--run-id", run_id]) == 0
    assert "INDEX" in capsys.readouterr().out


def test_cli_index_unknown_run_returns_1(tmp_path, capsys):
    data_dir = tmp_path / "data"
    assert main(["--data-dir", str(data_dir), "index", "--run-id", "run-nope"]) == 1
    capsys.readouterr()
