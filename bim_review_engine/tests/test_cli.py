"""Tests for the CLI and for source/database integrity after processing."""

from __future__ import annotations

import json

from bim_engine import discovery
from bim_engine.cli import main
from bim_engine.storage import Database
from tests._pdfgen import make_corrupt_pdf, make_pdf, marker_text


def _collection(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    make_pdf(src / "a.pdf", [{"text": marker_text(1)}, {"text": marker_text(2)}])
    return src


def _only_run_id(db_file):
    db = Database(db_file)
    db.init_schema()
    run_id = db.list_runs()[0]["run_id"]
    db.close()
    return run_id


def test_cli_run_status_report_and_runs(tmp_path, capsys):
    src = _collection(tmp_path)
    data_dir = tmp_path / "data"

    assert main(["--data-dir", str(data_dir), "run", "--source", str(src)]) == 0
    out = capsys.readouterr().out
    assert "EXTRACTION COVERAGE REPORT" in out
    db_file = data_dir / "bim_review.sqlite3"
    assert db_file.exists()

    assert main(["--data-dir", str(data_dir), "runs"]) == 0
    assert "run-" in capsys.readouterr().out

    run_id = _only_run_id(db_file)

    assert main(["--data-dir", str(data_dir), "status", "--run-id", run_id]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["run_id"] == run_id
    assert payload["status"] == "completed"

    assert main(["--data-dir", str(data_dir), "report", "--run-id", run_id]) == 0
    capsys.readouterr()


def test_cli_run_with_failures_returns_2(tmp_path, capsys):
    src = tmp_path / "src"
    src.mkdir()
    make_pdf(src / "a.pdf", [{"text": marker_text(1)}])
    make_corrupt_pdf(src / "bad.pdf")
    data_dir = tmp_path / "data"
    assert main(["--data-dir", str(data_dir), "run", "--source", str(src)]) == 2
    capsys.readouterr()


def test_cli_resume_unknown_run_returns_1(tmp_path, capsys):
    data_dir = tmp_path / "data"
    assert main(["--data-dir", str(data_dir), "resume", "--run-id", "run-nope"]) == 1
    capsys.readouterr()


def test_cli_resume_detects_changed_manifest(tmp_path, capsys):
    src = _collection(tmp_path)
    data_dir = tmp_path / "data"
    assert main(["--data-dir", str(data_dir), "scan", "--source", str(src)]) == 0
    capsys.readouterr()

    run_id = _only_run_id(data_dir / "bim_review.sqlite3")
    make_pdf(src / "a.pdf", [{"text": marker_text(77)}])  # change input
    assert main(["--data-dir", str(data_dir), "resume", "--run-id", run_id]) == 3
    capsys.readouterr()


def test_processing_does_not_modify_sources_or_leak_files(tmp_path):
    src = _collection(tmp_path)
    before = {p.name: discovery.sha256_file(p) for p in src.iterdir()}
    entries_before = sorted(p.name for p in src.iterdir())

    data_dir = tmp_path / "data"
    assert main(["--data-dir", str(data_dir), "run", "--source", str(src)]) == 0

    after = {p.name: discovery.sha256_file(p) for p in src.iterdir()}
    assert before == after
    assert sorted(p.name for p in src.iterdir()) == entries_before
    assert (data_dir / "bim_review.sqlite3").exists()
