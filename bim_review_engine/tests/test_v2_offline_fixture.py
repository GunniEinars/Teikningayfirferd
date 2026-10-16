"""DEV-only structured offline fixture through the normal V2 desktop route (offline).

The V2 engineering analysis mode is reachable through the *normal* desktop
workflow (``start_analysis`` -> Rust job runner -> ``bim_bridge.py pipeline --step
visual --analysis-mode v2_engineering``). That route builds no live provider, so
without an explicit fixture a synthetic GUI run cannot produce the model-localized
``GRID A-B`` reading. These tests exercise the **structured response-file**
interface the desktop shell forwards (``--offline-responses``) as a real bridge
child process, against the accepted synthetic GRID fixture, with no network access.

They pin the safety and integration invariants:

* the structured fixture drives the real evidence/materialization pipeline and
  surfaces exactly one ``interpreted`` ``GRID A-B`` finding, persisted into the
  shipped ``visual_findings`` contract;
* the ``GRID B-C`` matching control is genuinely compared and produces no finding;
* a replay does not duplicate findings or re-dispatch provider work;
* a missing, malformed, out-of-root, wrongly-bound or double-specified fixture
  fails closed (``v2_dev_refused``) and leaves the questions unresolved;
* the fixture is inert outside the V2 mode and outside the DEV gate; and
* the run's honest provenance records that a synthetic offline fixture was used.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from bim_engine.constants import VCAT_DIMENSION_CONFLICT
from bim_engine.review_contract import build_review_contract
from bim_engine.storage import Database
from bim_engine.v2_dev_runtime import ENV_V2_DEV, ENV_V2_SYNTHETIC_ROOTS
from bim_engine.v2_offline_fixture import (
    V2OfflineFixtureError,
    load_offline_fixture,
    page_source_identities,
    verify_offline_fixture,
)

from tests._v2_realistic_fixture import PLANTED_CONFLICT, project_realistic_conflict
from tools.v2_offline_fixture import build_fixture

REPO_ROOT = Path(__file__).resolve().parents[2]
BRIDGE = REPO_ROOT / "desktop" / "bridge" / "bim_bridge.py"


def _write_fixture(path: Path, document: dict) -> Path:
    path.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
    return path


def _run_bridge(project, root: Path, *, mode: str | None = "v2_engineering",
                extra: tuple[str, ...] = (), dev: bool = True,
                roots: str | None = None) -> dict:
    """Invoke the bridge exactly as the Rust shell does; return the JSON envelope."""
    env = dict(os.environ)
    if dev:
        env[ENV_V2_DEV] = "1"
        env[ENV_V2_SYNTHETIC_ROOTS] = roots if roots is not None else str(root)
    else:
        env.pop(ENV_V2_DEV, None)
        env.pop(ENV_V2_SYNTHETIC_ROOTS, None)
    args: list[str] = [
        "pipeline",
        "--data-dir", str(project.config.data_dir),
        "--run-id", project.run_id,
        "--step", "visual",
        "--phase", "full",
    ]
    if mode is not None:
        args += ["--analysis-mode", mode, "--v2-localized-escalation"]
    args += list(extra)
    proc = subprocess.run(
        [sys.executable, str(BRIDGE), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
    )
    lines = (proc.stdout or "").strip().splitlines()
    assert lines, f"no bridge output; stderr={proc.stderr!r}"
    return json.loads(lines[-1])


def _conflict_findings(contract: dict) -> list[dict]:
    return [
        f for f in contract["findings"]
        if f["kind"] == "visual_finding" and f["category"] == VCAT_DIMENSION_CONFLICT
    ]


def test_module_rejects_out_of_root_fixture(tmp_path):
    root = tmp_path / "authorized"
    root.mkdir()
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    fixture = _write_fixture(
        outside / "r.json",
        {"fixture_version": "1.0.0", "kind": "v2_offline_provider_responses",
         "bindings": {"page_uids": ["p"]}, "responses": {"t": {"observations": []}}},
    )
    env = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: str(root)}
    try:
        load_offline_fixture(fixture, env)
    except V2OfflineFixtureError:
        return
    raise AssertionError("an out-of-root fixture must be refused")


def test_module_rejects_a_response_without_the_provider_schema(tmp_path):
    root = tmp_path / "authorized"
    root.mkdir()
    fixture = _write_fixture(
        root / "r.json",
        {
            "fixture_version": "1.0.0",
            "kind": "v2_offline_provider_responses",
            "bindings": {"page_uids": ["p"]},
            "responses": {"native_evidence_incomplete": {"not_observations": 1}},
        },
    )
    env = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: str(root)}
    try:
        load_offline_fixture(fixture, env)
    except V2OfflineFixtureError:
        return
    raise AssertionError("a response without an observations list must be refused")


def test_module_requires_the_source_identity_binding(tmp_path):
    root = tmp_path / "authorized"
    root.mkdir()
    fixture = _write_fixture(
        root / "r.json",
        {"fixture_version": "1.0.0", "kind": "v2_offline_provider_responses",
         "responses": {"t": {"observations": []}}},
    )
    env = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: str(root)}
    try:
        load_offline_fixture(fixture, env)
    except V2OfflineFixtureError:
        return
    raise AssertionError("a fixture without bindings must be refused")


def test_module_requires_the_fixture_kind(tmp_path):
    # The kind tag guards against feeding an unrelated JSON file; an absent/blank
    # kind must fail closed rather than defaulting open.
    root = tmp_path / "authorized"
    root.mkdir()
    fixture = _write_fixture(
        root / "r.json",
        {"fixture_version": "1.0.0", "bindings": {"page_uids": ["p"]},
         "responses": {"t": {"observations": []}}},
    )
    env = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: str(root)}
    try:
        load_offline_fixture(fixture, env)
    except V2OfflineFixtureError:
        return
    raise AssertionError("a fixture without a kind tag must be refused")


def test_module_binds_fixture_to_the_run_and_fails_closed_on_mismatch(tmp_path):
    project = project_realistic_conflict(tmp_path)
    try:
        page_uids, fingerprints = page_source_identities(project.db, project.run_id)
        document = build_fixture(project.config.data_dir, project.run_id)
        root = tmp_path
        fixture = _write_fixture(root / "r.json", document)
        env = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: str(root)}
        loaded = load_offline_fixture(fixture, env)
        # A correct binding passes; a wrong page set fails closed.
        verify_offline_fixture(
            loaded, page_uids=page_uids, source_fingerprints=fingerprints
        )
        try:
            verify_offline_fixture(
                loaded, page_uids=frozenset({"other"}), source_fingerprints={}
            )
        except V2OfflineFixtureError:
            return
        raise AssertionError("a page-set mismatch must be refused")
    finally:
        project.db.close()


def test_offline_fixture_drives_the_ab_finding_through_the_normal_route(tmp_path):
    project = project_realistic_conflict(tmp_path)
    run_id = project.run_id
    fixture = _write_fixture(
        tmp_path / "responses.json", build_fixture(project.config.data_dir, run_id)
    )
    try:
        out = _run_bridge(project, tmp_path, extra=("--offline-responses", str(fixture)))
        assert out["ok"] is True, out
        data = out["data"]
        assert data["analysis_mode"] == "v2_engineering"
        assert data["provider_live"] is False and data["live_requests"] == 0
        findings = [
            f for f in data["findings"]
            if f.get("element") == PLANTED_CONFLICT["element"]
        ]
        assert findings, "the structured fixture must surface the GRID A-B reading"
        assert findings[0]["evidence_class"] == "interpreted"
        assert findings[0]["values"] == [
            PLANTED_CONFLICT["native_value"], PLANTED_CONFLICT["raster_value"],
        ]
        assert data["persisted_findings"]["inserted"] == 1
        assert data["pipeline_diagnostics"]["counts"]["binding_reconstructed"] == 1
    finally:
        project.db.close()

    db = Database.open_readonly(project.config.data_dir / "bim_review.sqlite3")
    try:
        contract = build_review_contract(db, run_id)
        assert contract["analysis_mode"]["mode"] == "v2_engineering"
        # Honest synthetic-fixture provenance survives into the review contract.
        assert contract["analysis_mode"]["v2"]["provider_fixture"]["kind"] == (
            "offline_responses"
        )
        conflicts = _conflict_findings(contract)
        assert len(conflicts) == 1
        assert conflicts[0]["evidence"]["source_locations"]
    finally:
        db.close()


def test_structured_fixture_control_band_produces_no_finding(tmp_path):
    project = project_realistic_conflict(tmp_path)
    run_id = project.run_id
    fixture = _write_fixture(
        tmp_path / "control.json",
        build_fixture(project.config.data_dir, run_id, control=True),
    )
    try:
        out = _run_bridge(project, tmp_path, extra=("--offline-responses", str(fixture)))
        assert out["ok"] is True, out
        data = out["data"]
        assert data["pipeline_diagnostics"]["counts"]["comparison_ready_admitted"] >= 1
        assert data["findings"] == []
        assert data["persisted_findings"]["inserted"] == 0
    finally:
        project.db.close()


def test_structured_fixture_replay_does_not_duplicate(tmp_path):
    project = project_realistic_conflict(tmp_path)
    run_id = project.run_id
    fixture = _write_fixture(
        tmp_path / "responses.json", build_fixture(project.config.data_dir, run_id)
    )
    try:
        first = _run_bridge(project, tmp_path, extra=("--offline-responses", str(fixture)))
        assert first["ok"] is True
        assert first["data"]["persisted_findings"]["inserted"] == 1
    finally:
        project.db.close()

    second = _run_bridge(project, tmp_path, extra=("--offline-responses", str(fixture)))
    assert second["ok"] is True
    assert second["data"]["persisted_findings"]["inserted"] == 0
    assert second["data"]["live_requests"] == 0

    db = Database.open_readonly(project.config.data_dir / "bim_review.sqlite3")
    try:
        row = db.conn.execute(
            "SELECT COUNT(*) AS n FROM visual_findings WHERE run_id = ?", (run_id,)
        ).fetchone()
        assert int(row["n"]) == 1
    finally:
        db.close()


def test_missing_malformed_and_out_of_root_fixtures_fail_closed(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    project = project_realistic_conflict(root)
    document = build_fixture(project.config.data_dir, project.run_id)
    good = _write_fixture(root / "good.json", document)
    malformed = root / "bad.json"
    malformed.write_text("{not json", encoding="utf-8")
    outside = tmp_path / "outside"
    outside.mkdir()
    out_of_root = _write_fixture(outside / "r.json", document)
    try:
        for path in (root / "absent.json", malformed, out_of_root):
            out = _run_bridge(
                project, root, extra=("--offline-responses", str(path))
            )
            assert out["ok"] is False, f"{path} must fail closed"
            assert out.get("error_kind") == "v2_dev_refused"
        # The correct fixture still works (the controls above are not vacuous).
        assert _run_bridge(
            project, root, extra=("--offline-responses", str(good))
        )["ok"] is True
    finally:
        project.db.close()


def test_fixture_with_an_extra_page_binding_fails_closed(tmp_path):
    # The fixture's page_uids must exactly match the run's page set: a fixture
    # that also claims a page this run does not have is refused rather than
    # applied to the pages it happens to overlap.
    project = project_realistic_conflict(tmp_path)
    document = build_fixture(project.config.data_dir, project.run_id)
    document["bindings"]["page_uids"] = sorted(
        set(document["bindings"]["page_uids"]) | {"a-page-this-run-does-not-have"}
    )
    fixture = _write_fixture(tmp_path / "extra.json", document)
    try:
        out = _run_bridge(project, tmp_path, extra=("--offline-responses", str(fixture)))
        assert out["ok"] is False
        assert out.get("error_kind") == "v2_dev_refused"
    finally:
        project.db.close()


def test_stale_source_fingerprint_fails_closed(tmp_path):
    project = project_realistic_conflict(tmp_path)
    document = build_fixture(project.config.data_dir, project.run_id)
    page = sorted(document["bindings"]["source_fingerprints"])[0]
    document["bindings"]["source_fingerprints"][page] = "0" * 64
    fixture = _write_fixture(tmp_path / "stale.json", document)
    try:
        out = _run_bridge(project, tmp_path, extra=("--offline-responses", str(fixture)))
        assert out["ok"] is False
        assert out.get("error_kind") == "v2_dev_refused"
    finally:
        project.db.close()


def test_two_fixture_seams_are_mutually_exclusive(tmp_path):
    project = project_realistic_conflict(tmp_path)
    fixture = _write_fixture(
        tmp_path / "responses.json", build_fixture(project.config.data_dir, project.run_id)
    )
    try:
        out = _run_bridge(
            project, tmp_path,
            extra=(
                "--offline-responses", str(fixture),
                "--offline-responder", "tests._v2_binding_support:fixture_ab_responder",
            ),
        )
        assert out["ok"] is False
        assert out.get("error_kind") == "v2_dev_refused"
    finally:
        project.db.close()


def test_v1_route_gains_no_fixture_behaviour(tmp_path):
    project = project_realistic_conflict(tmp_path)
    fixture = _write_fixture(
        tmp_path / "responses.json", build_fixture(project.config.data_dir, project.run_id)
    )
    try:
        out = _run_bridge(
            project, tmp_path, mode=None, extra=("--offline-responses", str(fixture))
        )
        assert out["ok"] is True
        assert "analysis_mode" not in out["data"]
        assert out["data"].get("step") == "visual"
    finally:
        project.db.close()
    db = Database.open_readonly(project.config.data_dir / "bim_review.sqlite3")
    try:
        row = db.conn.execute(
            "SELECT COUNT(*) AS n FROM visual_findings WHERE run_id = ?", (project.run_id,)
        ).fetchone()
        assert int(row["n"]) == 0
    finally:
        db.close()


def test_fixture_is_inert_without_the_dev_gate(tmp_path):
    project = project_realistic_conflict(tmp_path)
    fixture = _write_fixture(
        tmp_path / "responses.json", build_fixture(project.config.data_dir, project.run_id)
    )
    try:
        out = _run_bridge(
            project, tmp_path, extra=("--offline-responses", str(fixture)), dev=False
        )
        assert out["ok"] is False
        assert out.get("error_kind") in {"analysis_mode_refused", "v2_dev_refused"}
    finally:
        project.db.close()


def test_no_fixture_records_no_provider_fixture_provenance(tmp_path):
    project = project_realistic_conflict(tmp_path)
    run_id = project.run_id
    try:
        # No fixture at all -> deterministic synthesis only, zero dispatch, and the
        # run is honestly marked as having used no offline fixture.
        out = _run_bridge(project, tmp_path)
        assert out["ok"] is True, out
        assert out["data"]["provider_requests"] == 0
    finally:
        project.db.close()
    db = Database.open_readonly(project.config.data_dir / "bim_review.sqlite3")
    try:
        contract = build_review_contract(db, run_id)
        assert contract["analysis_mode"]["v2"]["provider_fixture"] is None
    finally:
        db.close()


def test_fixture_provenance_survives_a_later_fixtureless_replay(tmp_path):
    # A fixture-derived finding must never be washed to "no fixture" by a later
    # V2 replay that durably reuses it without a fixture.
    project = project_realistic_conflict(tmp_path)
    run_id = project.run_id
    fixture = _write_fixture(
        tmp_path / "responses.json", build_fixture(project.config.data_dir, run_id)
    )
    try:
        first = _run_bridge(project, tmp_path, extra=("--offline-responses", str(fixture)))
        assert first["ok"] is True and first["data"]["persisted_findings"]["inserted"] == 1
    finally:
        project.db.close()
    # Replay the SAME run with no fixture: durable reuse inserts nothing ...
    second = _run_bridge(project, tmp_path)
    assert second["ok"] is True
    assert second["data"]["persisted_findings"]["inserted"] == 0
    # ... and the synthetic-fixture provenance is still reported in the contract.
    db = Database.open_readonly(project.config.data_dir / "bim_review.sqlite3")
    try:
        contract = build_review_contract(db, run_id)
        assert contract["analysis_mode"]["v2"]["provider_fixture"]["kind"] == (
            "offline_responses"
        )
        assert len(_conflict_findings(contract)) == 1
    finally:
        db.close()
