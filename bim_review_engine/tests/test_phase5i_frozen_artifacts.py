"""Phase 5I — frozen-artifact integrity guard (offline).

Fails closed if any frozen Phase 5F/5G/5H evaluation artifact, or any Phase 5H
production/test file, is modified after the Phase 5I baseline. This is the
"protect the frozen artifacts against accidental modification" guard.

No network call is made.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
ENGINE = REPO / "bim_review_engine"
BASELINE = REPO / "snapshots" / "phase5h" / "phase5h-baseline-manifest.json"
PHASE5I_INTEGRITY = REPO / "snapshots" / "phase5i" / "phase5i-integrity.json"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_phase5h_baseline_manifest_exists():
    assert BASELINE.exists()
    manifest = _load(BASELINE)
    assert manifest["phase5g_frozen"]["correct"] == 11
    assert manifest["phase5g_frozen"]["cases"] == 16


def test_frozen_phase5f_5g_artifacts_are_unmodified():
    manifest = _load(BASELINE)
    mismatches = []
    for rel, expected in manifest["frozen_artifact_hashes"].items():
        path = REPO / rel
        got = _sha256(path) if path.exists() else "MISSING"
        if got != expected:
            mismatches.append((rel, expected, got))
    assert mismatches == [], mismatches


def test_phase5h_code_is_unmodified_by_phase5i():
    manifest = _load(BASELINE)
    mismatches = []
    for rel, expected in manifest["phase5h_changed_code_hashes"].items():
        path = ENGINE / rel
        got = _sha256(path) if path.exists() else "MISSING"
        if got != expected:
            mismatches.append((rel, expected, got))
    assert mismatches == [], mismatches


def test_phase5i_integrity_artifact_matches_frozen_hashes():
    if not PHASE5I_INTEGRITY.exists():
        pytest.skip("phase5i integrity artifact not generated yet")
    integrity = _load(PHASE5I_INTEGRITY)
    mismatches = []
    for rel, expected in integrity["frozen_artifact_hashes"].items():
        path = REPO / rel
        got = _sha256(path) if path.exists() else "MISSING"
        if got != expected:
            mismatches.append((rel, expected, got))
    assert mismatches == [], mismatches
