"""Tests for the safe .env loader and the Phase 4B CLI commands."""

from __future__ import annotations

import json
import os

from bim_engine.cli import main
from bim_engine.envloader import load_env_file


def test_env_loader_allowlist_and_never_overrides(tmp_path, monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "real-process-value")
    env_file = tmp_path / ".env"
    env_file.write_text(
        "DEEPSEEK_API_KEY=from-file\n"
        "BIM_VISUAL_PROVIDER=deepseek\n"
        "EVIL_INJECTION=boom\n"
        "# comment\n"
        "MALFORMED_LINE\n",
        encoding="utf-8",
    )
    try:
        names = load_env_file(env_file)
        assert "DEEPSEEK_API_KEY" not in names          # existing value wins
        assert os.environ["DEEPSEEK_API_KEY"] == "real-process-value"
        assert "EVIL_INJECTION" not in os.environ       # not allow-listed
        assert os.environ.get("BIM_VISUAL_PROVIDER") == "deepseek"
    finally:
        os.environ.pop("BIM_VISUAL_PROVIDER", None)


def test_env_loader_ignores_unknown_and_missing_file(tmp_path):
    assert load_env_file(tmp_path / "nope.env") == []
    p = tmp_path / ".env"
    p.write_text("NOT_ALLOWED=x\nBIM_DATA_DIR=\n", encoding="utf-8")
    names = load_env_file(p)
    assert "NOT_ALLOWED" not in names


def test_cli_deepseek_check_reports_without_secret(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    code = main([
        "--data-dir", str(tmp_path), "--no-env-file",
        "deepseek-check", "--provider", "deepseek",
    ])
    out = capsys.readouterr().out
    assert code == 0
    payload = json.loads(out)
    assert payload["model"] == "deepseek-flash"
    assert payload["api_key_env"] == "DEEPSEEK_API_KEY"
    assert payload["api_key_present"] is False
    assert payload["endpoint"] == "https://api.deepseek.com/chat/completions"
    assert payload["pricing"]["effective_date"] == "2026-10-08"


def test_cli_deepseek_check_live_blocked_without_key(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    code = main([
        "--data-dir", str(tmp_path), "--no-env-file",
        "deepseek-check", "--provider", "deepseek",
        "--authorize", "--live",
    ])
    err = capsys.readouterr().err
    assert code == 3
    assert "no API key" in err


def test_cli_offline_benchmark_runs(tmp_path, capsys):
    out_path = tmp_path / "bench.json"
    code = main([
        "--data-dir", str(tmp_path), "--no-env-file",
        "deepseek-benchmark", "--out", str(out_path),
    ])
    out = capsys.readouterr().out
    assert code == 0
    assert "PHASE 4B — ENGINEERING BENCHMARK" in out
    data = json.loads(out_path.read_text(encoding="utf-8"))
    assert data["metrics"]["totals"]["correct"] == data["metrics"]["totals"]["cases"]


def test_cli_live_benchmark_blocked_without_authorization(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    code = main([
        "--data-dir", str(tmp_path), "--no-env-file",
        "deepseek-benchmark", "--live", "--run-id", "run-x",
    ])
    err = capsys.readouterr().err
    assert code == 3
    assert "BLOCKED" in err
