"""V2 Phase 7 — bridge contract for the DEV-only integrated runtime.

The Tauri shell calls the bridge as a child process. These tests exercise the
real `bim_bridge.py` subprocess contract for the ``v2-dev-*`` commands, and pin
the two invariants the shell relies on:

* the commands are inert unless the process sets ``BIM_V2_DEV=1``;
* they return the engine's honest execution-vs-coverage report (never a
  fabricated "complete" verdict), using a mock provider and no network access.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from bim_engine.v2_dev_runtime import ENV_V2_DEV, ENV_V2_SYNTHETIC_ROOTS

from tests._v2_phase5_fixtures import project_unreadable_page

BRIDGE = Path(__file__).resolve().parents[2] / "desktop" / "bridge" / "bim_bridge.py"

SYNTHETIC_ROOT = tempfile.gettempdir()

VALID_BODY = {
    "observations": [
        {
            "observation_type": "visible_text",
            "text_seen": "8200",
            "evidence_text": "8200 mm malikvardi",
        }
    ]
}


def _run_bridge(*args: str, dev: bool, roots: str = SYNTHETIC_ROOT) -> dict:
    env = dict(os.environ)
    if dev:
        env[ENV_V2_DEV] = "1"
        env[ENV_V2_SYNTHETIC_ROOTS] = roots
    else:
        env.pop(ENV_V2_DEV, None)
        env.pop(ENV_V2_SYNTHETIC_ROOTS, None)
    proc = subprocess.run(
        [sys.executable, str(BRIDGE), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
    )
    lines = (proc.stdout or "").strip().splitlines()
    assert lines, f"no output; stderr={proc.stderr!r}"
    return json.loads(lines[-1])


def test_v2_dev_commands_are_inert_without_the_flag(tmp_path):
    project = project_unreadable_page(tmp_path)
    out = _run_bridge(
        "v2-dev-run", "--data-dir", str(project.config.data_dir),
        "--run-id", project.run_id, dev=False,
    )
    assert out["ok"] is False
    assert out.get("error_kind") == "v2_dev_disabled"


def test_v2_dev_run_reports_execution_and_coverage(tmp_path):
    project = project_unreadable_page(tmp_path)
    out = _run_bridge(
        "v2-dev-run", "--data-dir", str(project.config.data_dir),
        "--run-id", project.run_id, "--no-provider", dev=True,
    )
    assert out["ok"] is True
    data = out["data"]
    assert data["run_id"] == project.run_id
    assert "execution_status" in data and "engineering_complete" in data
    # The scanned sheet keeps coverage partial and the review not complete.
    assert data["engineering_complete"] is False
    assert data["provider_requests"] == 0
    assert any(
        q["origin"] == "native_evidence_incomplete" for q in data["open_questions"]
    )


def test_v2_dev_run_with_mock_provider_renders_and_commits(tmp_path):
    project = project_unreadable_page(tmp_path)
    responses = tmp_path / "responses.json"
    responses.write_text(
        json.dumps({"native_evidence_incomplete": json.dumps(VALID_BODY)}),
        encoding="utf-8",
    )
    out = _run_bridge(
        "v2-dev-run", "--data-dir", str(project.config.data_dir),
        "--run-id", project.run_id, "--responses", str(responses), dev=True,
    )
    assert out["ok"] is True
    data = out["data"]
    assert data["provider_requests"] == 1
    assert data["provider_outcomes"].get("dispatched") == 1
    assert data["rendered_regions"] == 1


def test_v2_dev_status_and_control_round_trip(tmp_path):
    project = project_unreadable_page(tmp_path)
    first = _run_bridge(
        "v2-dev-run", "--data-dir", str(project.config.data_dir),
        "--run-id", project.run_id, "--no-provider", dev=True,
    )
    assert first["ok"] is True

    status = _run_bridge(
        "v2-dev-status", "--data-dir", str(project.config.data_dir),
        "--run-id", project.run_id, dev=True,
    )
    assert status["ok"] is True
    assert status["data"]["available"] is True

    paused = _run_bridge(
        "v2-dev-control", "--data-dir", str(project.config.data_dir),
        "--run-id", project.run_id, "--action", "pause", dev=True,
    )
    assert paused["ok"] is True and paused["data"]["status"] == "paused"

    resumed = _run_bridge(
        "v2-dev-control", "--data-dir", str(project.config.data_dir),
        "--run-id", project.run_id, "--action", "resume", dev=True,
    )
    assert resumed["ok"] is True and resumed["data"]["action"] == "resume"

    recovered = _run_bridge(
        "v2-dev-recover", "--data-dir", str(project.config.data_dir),
        "--run-id", project.run_id, dev=True,
    )
    assert recovered["ok"] is True


def test_v2_dev_run_refuses_an_unauthorized_data_directory(tmp_path):
    """The DEV gate alone is not enough: a non-synthetic data dir is refused
    before any database access, so V2 can never be pointed at installed data."""
    project = project_unreadable_page(tmp_path)
    elsewhere = tmp_path / "not-authorized"
    elsewhere.mkdir()
    out = _run_bridge(
        "v2-dev-run", "--data-dir", str(project.config.data_dir),
        "--run-id", project.run_id, "--no-provider", dev=True,
        roots=str(elsewhere),
    )
    assert out["ok"] is False
    assert out.get("error_kind") == "v2_dev_unauthorized_data_dir"
