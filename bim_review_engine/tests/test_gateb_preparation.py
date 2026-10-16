"""Gate B offline preparation + preflight (no provider call).

These tests exercise the persistent synthetic preparation workflow
(:mod:`tools.v2_gateb_prepare`) and the exact future execution path of the Gate B
live requalification, **entirely offline**:

* the accepted fixture is prepared into a persistent, isolation-checked project;
* protected/installed roots (and directory links into them) are refused;
* the prepared project is hash-bound to the accepted content identity;
* the real pilot runner opens it with no provider constructed;
* the planner raises three content identities (overview + two crops) => a
  six-request ceiling;
* the GRID A-B discrepancy surfaces and the GRID B-C matching control is admitted
  and never flagged;
* budget exhaustion fails closed and reports incomplete coverage;
* cancellation keeps the questions open, and a replay dispatches nothing;
* preparation never opens a socket or builds a provider.

No test makes a network call: the only provider used is a deterministic
declared-live mock whose ``analyze`` never performs I/O.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import threading
from pathlib import Path

import pytest

from bim_engine.constants import PROVIDER_DEEPSEEK
from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    InstrumentedMockProvider,
    V2DevError,
    pilot_content_fingerprint,
    run_v2_dev_analysis,
)
from bim_engine.v2_live_pilot import (
    ENV_V2_LIVE_PILOT,
    ENV_V2_PILOT_CONTENT,
    ENV_V2_PILOT_ID,
    ENV_V2_PILOT_LOCALIZED,
    ENV_V2_PILOT_MAX_REQUESTS,
    LivePilotAuthorization,
    LivePilotSession,
    run_live_pilot,
)
from bim_engine.v2_provider_integration import MAX_CONTENT_ATTEMPTS
from bim_engine.vision import VisionConfig
from tests._v2_binding_support import (
    BC_LABELS,
    BC_VALUE_PT,
    run_two_passes,
)
from tests._v2_realistic_fixture import CONTROL_BAND, PLANTED_CONFLICT, W, H
from tests.test_v2_relationship_reconciliation import run_live_shape_passes
from tools.v2_gateb_prepare import (
    GATE_B_MAX_PROVIDER_CALLS,
    PREPARATION_MANIFEST_NAME,
    build_preparation,
)

REPO = Path(__file__).resolve().parents[2]
AB_OVERVIEW = (296.0 / W, 200.0 / H)
BC_OVERVIEW = (536.0 / W, 200.0 / H)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _env(root: Path) -> dict:
    return {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: str(root)}


def _prepare(tmp_path: Path, name: str = "gate-b"):
    authorized = tmp_path / "root"
    authorized.mkdir(parents=True, exist_ok=True)
    env = _env(authorized)
    out = authorized / name
    manifest = build_preparation(out, env=env)
    return out, env, manifest


def _live_vision_config() -> VisionConfig:
    return VisionConfig(
        provider=PROVIDER_DEEPSEEK,
        model="deepseek-flash",
        authorized=True,
        collection_authorized=True,
        thinking=False,
        max_output_tokens=4096,
    )


class LiveMockProvider(InstrumentedMockProvider):
    """A declared-live mock that never performs network I/O."""

    kind = PROVIDER_DEEPSEEK
    name = "v2_live_mock"
    is_live = True
    requires_authorization = True

    def __init__(self, responses=None, *, responder=None):
        super().__init__(
            responses or {}, model="deepseek-flash", responder=responder, authorized=True
        )
        self.analyze_calls = 0

    def analyze(self, request):
        self.analyze_calls += 1
        return super().analyze(request)


def _overview_both_responder(request):
    """The whole-page overview reports both GRID A-B and GRID B-C (low trust)."""
    if not request.images:
        return json.dumps({"observations": []})
    origin = str((request.context or {}).get("v2_origin") or "")
    if origin == "low_trust_observation":
        # A localized crop read: a benign valid measurement at the crop centre.
        return json.dumps({"observations": [{
            "observation_type": "dimension",
            "text_seen": "5000",
            "coordinate_space": "normalized",
            "x_norm": 0.5, "y_norm": 0.5,
            "evidence_text": "5000",
            "confidence": "high",
        }]})
    def _obs(value, x_norm, y_norm):
        return {
            "observation_type": "dimension",
            "text_seen": value,
            "coordinate_space": "normalized",
            "x_norm": x_norm, "y_norm": y_norm,
            "evidence_text": value,
            "confidence": "low",
        }
    return json.dumps({"observations": [
        _obs("9700", *AB_OVERVIEW),
        _obs("5000", *BC_OVERVIEW),
    ]})


def _distinct_content_keys(db, run_id: str) -> set:
    keys: set[str] = set()
    for row in db.conn.execute(
        "SELECT result_json FROM v2_requirement_results "
        "WHERE run_id = ? AND result_json IS NOT NULL",
        (run_id,),
    ).fetchall():
        try:
            payload = json.loads(row["result_json"] or "{}")
        except (TypeError, ValueError):
            continue
        if payload.get("content_key"):
            keys.add(str(payload["content_key"]))
    return keys


def _open(manifest):
    from tools.v2_live_pilot_run import open_run

    return open_run(
        manifest["project"]["data_dir"], manifest["project"]["run_id"],
        env=_env(Path(manifest["project"]["data_dir"]).parents[2]),
    )


def _pilot_auth(manifest, *, localized: bool, max_requests: int = 6):
    return LivePilotAuthorization(
        pilot_id="gateb-preflight",
        content_fingerprint=manifest["content_identity"]["content_fingerprint"],
        max_requests=max_requests,
        localized_escalation=localized,
    )


def _dir_link(link: Path, target: Path) -> bool:
    """Create a directory symlink/junction; return False if unsupported."""
    try:
        os.symlink(target, link, target_is_directory=True)
        return True
    except (OSError, NotImplementedError):
        pass
    try:
        result = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(target)],
            capture_output=True, text=True,
        )
        return result.returncode == 0
    except OSError:  # pragma: no cover - defensive
        return False


# ---------------------------------------------------------------------------
# A. Persistent preparation + identity binding
# ---------------------------------------------------------------------------


def test_preparation_persists_a_readable_project_and_binds_the_exact_fixture(tmp_path):
    out, env, manifest = _prepare(tmp_path)

    assert manifest["status"] == "PREPARED_OFFLINE"
    assert "NONE" in manifest["authorization"]
    assert manifest["dispatch_enabled"] is False
    assert manifest["provider_calls_made"] == 0
    assert manifest["credential_read"] is False

    assert manifest["sources"]["native-a.pdf"] == (
        "c80335315229fbf0c367e30931c52277ce526548e4b19c686b8f08ac25260090"
    )
    assert manifest["sources"]["scan-b.pdf"] == (
        "efbdfe17e19b902b97529ec9d7b66f55d003dd36995756a115b53a872789a25f"
    )
    assert manifest["sources"]["per_file_fingerprint"] == (
        "df66fd3f1fa332c9b2e16543657d3fa5921eafd20a030cdecaf83cfc48094bf5"
    )
    assert manifest["content_identity"]["content_fingerprint"] == (
        "d48b0f03052198b8dbce29f049d9930c58e9805a2ad4fa1f959ff191574d47ef"
    )
    assert manifest["content_identity"]["source_snapshot_id"] == (
        "c1f95b3c39e4c9a18b033faf5d44aaacb134d0688bfa22c037f138d958b8a03b"
    )

    verification = manifest["verification"]
    assert verification["schema_ok"] is True
    assert verification["hashes_match"] is True
    assert verification["pages"] == 2
    assert verification["runner_open_ok"] is True
    assert verification["runner_content_fingerprint_match"] is True

    # The project is preserved on disk for the separately authorized live step.
    assert (out / PREPARATION_MANIFEST_NAME).exists()
    assert Path(manifest["project"]["db_path"]).exists()
    assert Path(manifest["project"]["source_root"]).is_dir()


def test_preparation_records_the_persisted_database_hash(tmp_path):
    """Regression: the recorded DB digest must match the *persisted* file."""
    import hashlib

    _, _, manifest = _prepare(tmp_path)
    db_path = Path(manifest["project"]["db_path"])
    assert manifest["project"]["db_sha256"] == (
        hashlib.sha256(db_path.read_bytes()).hexdigest()
    )


def test_prepared_identity_matches_the_accepted_manifests(tmp_path):
    _, _, manifest = _prepare(tmp_path)
    accepted = json.loads(
        (REPO / "snapshots" / "phase9-binding"
         / "deepseek-requalification-manifest.json").read_text(encoding="utf-8")
    )
    relationship = json.loads(
        (REPO / "snapshots" / "phase9-relationship"
         / "deepseek-requalification-manifest.json").read_text(encoding="utf-8")
    )
    assert manifest["sources"]["native-a.pdf"] == accepted["collection"]["files"]["native-a.pdf"]
    assert manifest["sources"]["scan-b.pdf"] == accepted["collection"]["files"]["scan-b.pdf"]
    assert manifest["content_identity"]["content_fingerprint"] == (
        accepted["collection"]["collection_fingerprint"]
    )
    assert manifest["content_identity"]["source_snapshot_id"] == (
        accepted["collection"]["source_snapshot_id"]
    )
    assert relationship["workload"]["max_content_attempts"] == MAX_CONTENT_ATTEMPTS
    # The corrected three-identity / six-request ceiling is the accepted sibling's.
    assert manifest["proposed_budget"]["content_identities"] == 3
    assert manifest["proposed_budget"]["max_provider_calls"] == (
        accepted["workload"]["max_external_requests"]
    ) == GATE_B_MAX_PROVIDER_CALLS == 6
    assert manifest["proposed_budget"]["max_provider_calls_is_a_ceiling_not_a_target"] is True


# ---------------------------------------------------------------------------
# B. Isolation / protected-root refusal
# ---------------------------------------------------------------------------


def test_preparation_refuses_without_dev_gate_or_authorized_root(tmp_path):
    authorized = tmp_path / "root"
    authorized.mkdir()
    with pytest.raises(V2DevError):
        build_preparation(authorized / "gate-b", env={})

    outside = tmp_path / "outside"
    outside.mkdir()
    with pytest.raises(V2DevError):
        build_preparation(
            outside / "gate-b",
            env={ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: str(authorized)},
        )


def test_preparation_refuses_a_protected_production_root_even_if_listed(tmp_path):
    local = tmp_path / "local"
    installed = local / "Teikningayfirferd"
    installed.mkdir(parents=True)
    env = {
        ENV_V2_DEV: "1",
        ENV_V2_SYNTHETIC_ROOTS: str(local),  # mistakenly lists the production root
        "LOCALAPPDATA": str(local),
    }
    with pytest.raises(V2DevError):
        build_preparation(installed / "gate-b", env=env)


def test_preparation_refuses_a_directory_link_escaping_the_authorized_root(tmp_path):
    authorized = tmp_path / "root"
    authorized.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    link = authorized / "link"
    if not _dir_link(link, outside):
        pytest.skip("directory links are not supported in this environment")
    with pytest.raises(V2DevError):
        build_preparation(link / "gate-b", env=_env(authorized))


def test_preparation_refuses_a_directory_link_into_a_protected_root(tmp_path):
    local = tmp_path / "local"
    installed = local / "Teikningayfirferd"
    installed.mkdir(parents=True)
    authorized = tmp_path / "root"
    authorized.mkdir()
    link = authorized / "prod"
    if not _dir_link(link, installed):
        pytest.skip("directory links are not supported in this environment")
    env = {
        ENV_V2_DEV: "1",
        ENV_V2_SYNTHETIC_ROOTS: str(authorized),
        "LOCALAPPDATA": str(local),
    }
    with pytest.raises(V2DevError):
        build_preparation(link / "gate-b", env=env)


def test_preparation_refuses_a_nonempty_unrelated_destination(tmp_path):
    authorized = tmp_path / "root"
    authorized.mkdir()
    env = _env(authorized)
    dest = authorized / "gate-b"
    dest.mkdir()
    (dest / "someone-elses-experiment.txt").write_text("keep me", encoding="utf-8")

    with pytest.raises(V2DevError):
        build_preparation(dest, env=env)
    # Even an explicit --reuse must not overwrite an unrelated, unidentifiable dir.
    with pytest.raises(V2DevError):
        build_preparation(dest, env=env, reuse=True)
    assert (dest / "someone-elses-experiment.txt").read_text(encoding="utf-8") == "keep me"


def test_preparation_is_idempotent_only_with_a_matching_identity(tmp_path):
    out, env, manifest = _prepare(tmp_path)
    run_id = manifest["project"]["run_id"]

    with pytest.raises(V2DevError):
        build_preparation(out, env=env)  # nonempty, no --reuse

    reused = build_preparation(out, env=env, reuse=True)
    assert reused["reused"] is True
    assert reused["project"]["run_id"] == run_id
    assert reused["content_identity"]["content_fingerprint"] == (
        manifest["content_identity"]["content_fingerprint"]
    )

    # A tampered manifest (wrong content identity) must not be reused.
    path = out / PREPARATION_MANIFEST_NAME
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["content_identity"]["content_fingerprint"] = "0" * 64
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(V2DevError):
        build_preparation(out, env=env, reuse=True)


def test_reuse_refuses_a_manifest_pointing_outside_the_authorized_root(tmp_path):
    out, env, manifest = _prepare(tmp_path)
    outside = tmp_path / "outside.sqlite3"
    outside.write_bytes(b"not a database at all")
    path = out / PREPARATION_MANIFEST_NAME
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["project"]["db_path"] = str(outside)
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(V2DevError):
        build_preparation(out, env=env, reuse=True)


def test_reuse_refuses_a_tampered_database_hash(tmp_path):
    out, env, manifest = _prepare(tmp_path)
    path = out / PREPARATION_MANIFEST_NAME
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["project"]["db_sha256"] = "0" * 64
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(V2DevError):
        build_preparation(out, env=env, reuse=True)


def test_reuse_leaves_the_prepared_database_byte_identical(tmp_path):
    out, env, manifest = _prepare(tmp_path)
    db_path = Path(manifest["project"]["db_path"])
    before = db_path.read_bytes()
    reused = build_preparation(out, env=env, reuse=True)
    assert reused["reused"] is True
    assert db_path.read_bytes() == before


# ---------------------------------------------------------------------------
# C. Zero provider dispatch during preparation
# ---------------------------------------------------------------------------


def test_preparation_never_opens_a_socket_or_builds_a_provider(tmp_path, monkeypatch):
    def _boom(*args, **kwargs):
        raise AssertionError("network/provider access during offline preparation")

    import bim_engine.vision as vision
    import bim_engine.visual_controller as visual_controller
    import bim_engine.v2_live_pilot as live_pilot

    monkeypatch.setattr(socket.socket, "connect", _boom)
    monkeypatch.setattr(socket, "create_connection", _boom)
    monkeypatch.setattr(vision, "build_provider", _boom)
    # The provider constructor is also aliased into these modules; guard them too.
    monkeypatch.setattr(visual_controller, "build_provider", _boom)
    monkeypatch.setattr(live_pilot, "build_provider", _boom)
    monkeypatch.setattr(live_pilot, "build_deepseek_provider", _boom)
    monkeypatch.delenv(ENV_V2_LIVE_PILOT, raising=False)

    _, _, manifest = _prepare(tmp_path)
    assert manifest["provider_calls_made"] == 0
    assert manifest["dispatch_enabled"] is False
    assert os.environ.get(ENV_V2_LIVE_PILOT) is None


# ---------------------------------------------------------------------------
# D. Runner compatibility
# ---------------------------------------------------------------------------


def test_pilot_runner_opens_the_prepared_project_without_dispatch(tmp_path):
    _, env, manifest = _prepare(tmp_path)
    from tools.v2_live_pilot_run import open_run

    opened = open_run(
        manifest["project"]["data_dir"], manifest["project"]["run_id"], env=env
    )
    try:
        assert pilot_content_fingerprint(opened.snapshot) == (
            manifest["content_identity"]["content_fingerprint"]
        )
    finally:
        opened.close()
    # Opening the prepared run must not declare a live pilot in the process env.
    assert os.environ.get(ENV_V2_LIVE_PILOT) is None


def test_pilot_runner_runs_the_prepared_project_with_only_a_mock(tmp_path, monkeypatch):
    _, env, manifest = _prepare(tmp_path)
    import tools.v2_live_pilot_run as runner

    mock = LiveMockProvider(responder=_overview_both_responder)

    def _fake_build(authorization, *, env=None, **kwargs):
        return LivePilotSession(
            provider=mock, vision_config=_live_vision_config(), authorization=authorization
        )

    monkeypatch.setattr(runner, "build_deepseek_provider", _fake_build)
    pilot_env = {
        **env,
        ENV_V2_LIVE_PILOT: "1",
        ENV_V2_PILOT_ID: "gateb-preflight",
        ENV_V2_PILOT_CONTENT: manifest["content_identity"]["content_fingerprint"],
        ENV_V2_PILOT_MAX_REQUESTS: str(GATE_B_MAX_PROVIDER_CALLS),
    }
    rc = runner.run(
        manifest["project"]["data_dir"], manifest["project"]["run_id"], env=pilot_env
    )
    assert rc == 0
    # Only the deterministic mock was reached; it never touches the network.
    assert isinstance(mock, LiveMockProvider)
    assert mock.analyze_calls >= 1


# ---------------------------------------------------------------------------
# E. Planning: three content identities, six-attempt ceiling, control
# ---------------------------------------------------------------------------


def test_planner_raises_three_content_identities_and_the_six_attempt_ceiling(tmp_path):
    _, env, manifest = _prepare(tmp_path)
    opened = _open(manifest)
    try:
        reports = []
        for localized in (False, True):
            mock = InstrumentedMockProvider(
                responses={}, responder=_overview_both_responder
            )
            reports.append(
                run_v2_dev_analysis(
                    opened.db, opened.config, opened.run_id, provider=mock,
                    env=env, render=True, localized_escalation=localized,
                )
            )
        keys = _distinct_content_keys(opened.db, opened.run_id)
        # 1 whole-page overview + the two localized crop paths (A-B + B-C control).
        assert len(keys) == 3
        assert reports[0].provider_requests == 1
        # The escalation plans both crop subjects (discrepancy + matching control).
        assert reports[-1].necessary_follow_ups == 2
        assert MAX_CONTENT_ATTEMPTS * len(keys) == GATE_B_MAX_PROVIDER_CALLS == 6
        assert manifest["proposed_budget"]["content_identities"] == 3
    finally:
        opened.close()


def test_matching_control_is_admitted_and_never_flagged(tmp_path):
    # Positive path: the planted GRID A-B discrepancy surfaces (interpreted).
    project, reports = run_live_shape_passes(tmp_path / "pos")
    try:
        findings = [f.to_dict() for f in reports[-1].findings]
        conflicts = [
            f for f in findings if f["element"] == PLANTED_CONFLICT["element"]
        ]
        assert conflicts, "the planted GRID A-B discrepancy must surface"
        assert conflicts[0]["evidence_class"] == "interpreted"
    finally:
        project.db.close()

    # Matching control: GRID B-C equal on both sheets must never be flagged.
    control, control_reports = run_two_passes(
        tmp_path / "ctrl",
        value=CONTROL_BAND["raster_value"],
        element=CONTROL_BAND["element"],
        value_pt=BC_VALUE_PT,
        labels=BC_LABELS,
    )
    try:
        assert [f.to_dict() for f in control_reports[-1].findings] == []
        diag = control_reports[-1].pipeline_diagnostics
        assert diag["counts"]["comparison_ready_admitted"] >= 1
    finally:
        control.db.close()


# ---------------------------------------------------------------------------
# F. Budget exhaustion / cancellation / replay
# ---------------------------------------------------------------------------


def test_budget_exhaustion_fails_closed_and_reports_incomplete(tmp_path):
    _, env, manifest = _prepare(tmp_path)
    opened = _open(manifest)
    try:
        # Pass 1 (overview) spends one of the two authorized requests.
        overview_auth = _pilot_auth(manifest, localized=False, max_requests=2)
        overview = LiveMockProvider(responder=_overview_both_responder)
        first = run_live_pilot(
            opened.db, opened.config, opened.run_id, authorization=overview_auth,
            session=LivePilotSession(
                provider=overview, vision_config=_live_vision_config(),
                authorization=overview_auth,
            ),
            env=env,
        )
        assert first.live_requests == 1

        # Pass 2 (localized) can only afford one of the two crops.
        localized_auth = _pilot_auth(manifest, localized=True, max_requests=2)
        localized = LiveMockProvider(responder=_overview_both_responder)
        second = run_live_pilot(
            opened.db, opened.config, opened.run_id, authorization=localized_auth,
            session=LivePilotSession(
                provider=localized, vision_config=_live_vision_config(),
                authorization=localized_auth,
            ),
            env=env,
        )
        assert second.provider_outcomes.get("pilot_budget_exhausted") == 1
        assert second.engineering_complete is False
        assert second.partial_coverage is True
    finally:
        opened.close()


def test_cancellation_dispatches_nothing_and_keeps_questions_open(tmp_path):
    _, env, manifest = _prepare(tmp_path)
    opened = _open(manifest)
    try:
        # Seed the overview so a localized pass would plan crops.
        seed_auth = _pilot_auth(manifest, localized=False)
        seed = LiveMockProvider(responder=_overview_both_responder)
        run_live_pilot(
            opened.db, opened.config, opened.run_id, authorization=seed_auth,
            session=LivePilotSession(
                provider=seed, vision_config=_live_vision_config(),
                authorization=seed_auth,
            ),
            env=env,
        )

        cancel = threading.Event()
        cancel.set()
        auth = _pilot_auth(manifest, localized=True)
        mock = LiveMockProvider(responder=_overview_both_responder)
        report = run_v2_dev_analysis(
            opened.db, opened.config, opened.run_id, provider=mock,
            live_authorization=auth, dispatch_vision_config=_live_vision_config(),
            env=env, render=True, localized_escalation=True, cancel_event=cancel,
        )
        assert mock.analyze_calls == 0
        assert report.live_requests == 0
        assert report.engineering_complete is False
    finally:
        opened.close()


def test_replay_after_committed_results_dispatches_nothing(tmp_path):
    _, env, manifest = _prepare(tmp_path)
    opened = _open(manifest)
    try:
        for localized in (False, True):
            auth = _pilot_auth(manifest, localized=localized)
            mock = LiveMockProvider(responder=_overview_both_responder)
            run_live_pilot(
                opened.db, opened.config, opened.run_id, authorization=auth,
                session=LivePilotSession(
                    provider=mock, vision_config=_live_vision_config(),
                    authorization=auth,
                ),
                env=env,
            )

        replay_auth = _pilot_auth(manifest, localized=True)
        replay = LiveMockProvider(responder=_overview_both_responder)
        report = run_live_pilot(
            opened.db, opened.config, opened.run_id, authorization=replay_auth,
            session=LivePilotSession(
                provider=replay, vision_config=_live_vision_config(),
                authorization=replay_auth,
            ),
            env=env,
        )
        assert replay.analyze_calls == 0
        assert report.live_requests == 0
    finally:
        opened.close()
