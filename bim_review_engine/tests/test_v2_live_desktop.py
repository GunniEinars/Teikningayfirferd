"""Live V2 desktop integration through the normal route (offline, no network).

The V2 engineering analysis mode is reachable through the normal desktop workflow
(``start_analysis`` -> Rust job runner -> ``bim_bridge.py pipeline --step visual
--analysis-mode v2_engineering``). By default that route dispatches nothing; with
a structured offline fixture it consumes synthetic readings. These tests exercise
the **live** path: an explicit, content-bound operator consent
(``BIM_V2_LIVE_CONSENT``) that admits the *existing* live provider boundary.

No network request is ever made. A DEV-only deterministic provider factory seam
(``--live-provider``) is used in place of the shipped DeepSeek provider so the
*real* bridge -> consent verification -> provider-boundary -> evidence pipeline
runs end to end. A mocked success is NOT a live-provider success; the shipped
DeepSeek provider build is exercised separately for credential fail-closed
behaviour only.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from bim_engine.constants import VCAT_DIMENSION_CONFLICT
from bim_engine.review_contract import build_review_contract
from bim_engine.storage import Database
from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    V2DevError,
    run_v2_dev_analysis,
)
from bim_engine.v2_live_consent import (
    ENV_V2_LIVE_CONSENT,
    V2LiveConsent,
    V2LiveConsentError,
    V2LiveScope,
    build_live_provider,
    load_live_consent,
)
from bim_engine.v2_offline_fixture import page_source_identities

from tests._v2_binding_support import LiveBindingProvider, live_ab_provider
from tests._v2_realistic_fixture import PLANTED_CONFLICT, project_realistic_conflict

REPO_ROOT = Path(__file__).resolve().parents[2]
BRIDGE = REPO_ROOT / "desktop" / "bridge" / "bim_bridge.py"


def _source_sha_set(project) -> list[str]:
    _pages, fingerprints = page_source_identities(project.db, project.run_id)
    return sorted({sha for sha in fingerprints.values() if sha})


def _consent(project, *, max_requests=None, scope=None, sources=None, provider="deepseek",
             model="deepseek-flash", authorization_id="auth-test-1") -> dict:
    return {
        "consent_version": "1.0.0",
        "kind": "v2_live_analysis_consent",
        "authorization_id": authorization_id,
        "provider": provider,
        "model": model,
        "source_sha256": _source_sha_set(project) if sources is None else sources,
        "scope": scope or {"overview": True, "localized_crops": True, "crop_expansion": True},
        "max_requests": max_requests,
        "authorized_at": "2026-10-16T00:00:00Z",
    }


def _run_bridge(project, root, *, consent=None, extra=(), mode="v2_engineering",
                dev=True, api_key=True) -> dict:
    env = dict(os.environ)
    if dev:
        env[ENV_V2_DEV] = "1"
        env[ENV_V2_SYNTHETIC_ROOTS] = str(root)
    else:
        env.pop(ENV_V2_DEV, None)
        env.pop(ENV_V2_SYNTHETIC_ROOTS, None)
    env.pop(ENV_V2_LIVE_CONSENT, None)
    if consent is not None:
        env[ENV_V2_LIVE_CONSENT] = json.dumps(consent)
    if api_key:
        # A placeholder credential only: the DEV provider factory never reads it.
        env["DEEPSEEK_API_KEY"] = "sk-test-not-used-offline"
    else:
        env.pop("DEEPSEEK_API_KEY", None)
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


# ---------------------------------------------------------------------------
# Consent document validation (in-process, no provider)
# ---------------------------------------------------------------------------


def test_absent_consent_is_none(monkeypatch):
    monkeypatch.delenv(ENV_V2_LIVE_CONSENT, raising=False)
    monkeypatch.setenv(ENV_V2_DEV, "1")
    assert load_live_consent() is None


def test_consent_requires_the_dev_gate(monkeypatch):
    # Parsing a consent always requires the DEV gate; an env without it fails
    # closed even when a consent document is present.
    with pytest.raises(V2DevError):
        load_live_consent({ENV_V2_LIVE_CONSENT: "{}"})


@pytest.mark.parametrize(
    "override",
    [
        {"kind": "wrong"},
        {"consent_version": "9.9.9"},
        {"authorization_id": ""},
        {"provider": "openai"},
        {"model": "gpt-4"},
        {"source_sha256": []},
        {"source_sha256": ["not-a-sha"]},
        {"max_requests": 0},
        {"max_requests": -1},
        {"scope": {"overview": False, "localized_crops": False, "crop_expansion": True}},
        {"scope": {"overview": True, "localized_crops": True, "crop_expansion": False}},
        {"scope": {"overview": "yes", "localized_crops": True, "crop_expansion": True}},
    ],
)
def test_malformed_consent_fails_closed(override):
    document = {
        "consent_version": "1.0.0",
        "kind": "v2_live_analysis_consent",
        "authorization_id": "a1",
        "provider": "deepseek",
        "model": "deepseek-flash",
        "source_sha256": ["0" * 64],
        "scope": {"overview": True, "localized_crops": True, "crop_expansion": True},
        "max_requests": None,
        "authorized_at": "2026-10-16T00:00:00Z",
    }
    document.update(override)
    env = {ENV_V2_DEV: "1", ENV_V2_LIVE_CONSENT: json.dumps(document)}
    with pytest.raises(V2LiveConsentError):
        load_live_consent(env)


def test_consent_defaults_to_no_arbitrary_cap():
    document = {
        "consent_version": "1.0.0",
        "kind": "v2_live_analysis_consent",
        "authorization_id": "a1",
        "provider": "deepseek",
        "model": "deepseek-flash",
        "source_sha256": ["0" * 64],
        "scope": {"overview": True, "localized_crops": True, "crop_expansion": True},
        "max_requests": None,
    }
    consent = load_live_consent({ENV_V2_DEV: "1", ENV_V2_LIVE_CONSENT: json.dumps(document)})
    assert consent is not None
    assert consent.max_requests is None
    assert consent.localized_escalation is True
    assert consent.permits_sources(frozenset({"0" * 64})) is True
    assert consent.permits_sources(frozenset({"1" * 64})) is False


def test_build_live_provider_fails_closed_without_a_credential(monkeypatch):
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    consent = V2LiveConsent(
        authorization_id="a1",
        source_sha256=frozenset({"0" * 64}),
        scope=V2LiveScope(),
    )
    with pytest.raises(V2LiveConsentError):
        build_live_provider(consent, env={})


# ---------------------------------------------------------------------------
# Backend provider-boundary binding (in-process, live-shaped provider)
# ---------------------------------------------------------------------------


def _dev_env(root: Path) -> dict:
    return {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: str(root)}


def test_source_binding_is_enforced_at_the_provider_boundary(tmp_path, monkeypatch):
    monkeypatch.setenv(ENV_V2_DEV, "1")
    monkeypatch.setenv(ENV_V2_SYNTHETIC_ROOTS, str(tmp_path))
    project = project_realistic_conflict(tmp_path)
    provider = LiveBindingProvider()
    wrong = V2LiveConsent(
        authorization_id="stale",
        source_sha256=frozenset({"0" * 64}),  # not this run's content
        scope=V2LiveScope(),
    )
    try:
        with pytest.raises(V2DevError):
            run_v2_dev_analysis(
                project.db, project.config, project.run_id,
                provider=provider, render=True, localized_escalation=True,
                live_authorization=wrong,
            )
        # The refusal happened before any region was dispatched.
        assert provider.analyze_calls == 0
    finally:
        project.db.close()


# ---------------------------------------------------------------------------
# Full desktop route (real bridge child process; no network)
# ---------------------------------------------------------------------------


def test_live_consent_drives_the_ab_finding_through_the_normal_route(tmp_path):
    project = project_realistic_conflict(tmp_path)
    run_id = project.run_id
    consent = _consent(project)
    try:
        out = _run_bridge(
            project, tmp_path, consent=consent,
            extra=("--live-provider", "tests._v2_binding_support:live_ab_provider"),
        )
        assert out["ok"] is True, out
        data = out["data"]
        assert data["analysis_mode"] == "v2_engineering"
        # The provider declared itself live; the boundary counted external requests.
        assert data["provider_live"] is True
        assert data["live_requests"] >= 1
        findings = [
            f for f in data["findings"]
            if f.get("element") == PLANTED_CONFLICT["element"]
        ]
        assert findings, "the live-shaped reading must surface the GRID A-B conflict"
        assert findings[0]["evidence_class"] == "interpreted"
        assert findings[0]["values"] == [
            PLANTED_CONFLICT["native_value"], PLANTED_CONFLICT["raster_value"],
        ]
        assert data["persisted_findings"]["inserted"] == 1
        assert data["pipeline_diagnostics"]["counts"]["binding_reconstructed"] == 1
        # Measured usage is recorded (reported, never an arbitrary cap).
        assert data["provider_usage"]["external_requests"] >= 1
    finally:
        project.db.close()

    db = Database.open_readonly(project.config.data_dir / "bim_review.sqlite3")
    try:
        contract = build_review_contract(db, run_id)
        projection = contract["analysis_mode"]["v2"]
        assert projection["provider_live"] is True
        assert projection["provider_fixture"] is None
        authorization = projection["provider_authorization"]
        assert authorization["kind"] == "live_consent"
        assert authorization["authorization_id"] == "auth-test-1"
        assert authorization["request_ceiling"] is None
        conflicts = _conflict_findings(contract)
        assert len(conflicts) == 1
        assert conflicts[0]["evidence"]["source_locations"]
    finally:
        db.close()


def test_live_consent_control_band_produces_no_finding(tmp_path):
    project = project_realistic_conflict(tmp_path)
    try:
        out = _run_bridge(
            project, tmp_path, consent=_consent(project),
            extra=("--live-provider", "tests._v2_binding_support:live_bc_provider"),
        )
        assert out["ok"] is True, out
        data = out["data"]
        assert data["provider_live"] is True
        assert data["findings"] == []
        assert data["persisted_findings"]["inserted"] == 0
    finally:
        project.db.close()


def test_crops_only_consent_never_transmits_a_whole_page(tmp_path):
    # A crops-only consent (overview=false) must never widen to a whole-page
    # render: the overview pass is skipped and any necessary region without a
    # localized crop descriptor is refused (left unresolved), not rendered full.
    project = project_realistic_conflict(tmp_path)
    run_id = project.run_id
    try:
        out = _run_bridge(
            project, tmp_path,
            consent=_consent(
                project,
                scope={"overview": False, "localized_crops": True, "crop_expansion": True},
            ),
            extra=("--live-provider", "tests._v2_binding_support:live_ab_provider"),
        )
        assert out["ok"] is True, out
    finally:
        project.db.close()

    db = Database.open_readonly(project.config.data_dir / "bim_review.sqlite3")
    try:
        rows = db.conn.execute(
            "SELECT DISTINCT r.render_kind AS kind FROM visual_renders r "
            "JOIN visual_runs vr ON vr.visual_run_id = r.visual_run_id "
            "WHERE vr.run_id = ?",
            (run_id,),
        ).fetchall()
        kinds = {str(r["kind"] or "").lower() for r in rows}
        assert "page_overview" not in kinds, (
            f"a crops-only consent transmitted a whole-page render: {sorted(kinds)}"
        )
    finally:
        db.close()


def test_live_provider_without_consent_fails_closed(tmp_path):
    project = project_realistic_conflict(tmp_path)
    try:
        out = _run_bridge(
            project, tmp_path, consent=None,
            extra=("--live-provider", "tests._v2_binding_support:live_ab_provider"),
        )
        assert out["ok"] is False
        assert out.get("error_kind") == "v2_dev_refused"
    finally:
        project.db.close()


def test_live_consent_with_wrong_source_fails_closed_before_dispatch(tmp_path):
    project = project_realistic_conflict(tmp_path)
    try:
        out = _run_bridge(
            project, tmp_path,
            consent=_consent(project, sources=["0" * 64]),
            extra=("--live-provider", "tests._v2_binding_support:live_ab_provider"),
        )
        assert out["ok"] is False
        assert out.get("error_kind") == "v2_dev_refused"
    finally:
        project.db.close()


def test_consent_and_offline_fixture_are_mutually_exclusive(tmp_path):
    project = project_realistic_conflict(tmp_path)
    from tools.v2_offline_fixture import build_fixture

    fixture = tmp_path / "responses.json"
    fixture.write_text(
        json.dumps(build_fixture(project.config.data_dir, project.run_id)),
        encoding="utf-8",
    )
    try:
        out = _run_bridge(
            project, tmp_path, consent=_consent(project),
            extra=("--offline-responses", str(fixture)),
        )
        assert out["ok"] is False
        assert out.get("error_kind") == "v2_dev_refused"
    finally:
        project.db.close()


def test_live_consent_ceiling_is_a_ceiling_not_a_default(tmp_path):
    # An explicit positive request ceiling is still honored for a bounded
    # experiment, and it is cumulative over the whole run (both passes): with a
    # ceiling of 1 the overview pass uses the one authorized request and the
    # localized region stays unresolved, so the run is honestly partial.
    project = project_realistic_conflict(tmp_path)
    try:
        out = _run_bridge(
            project, tmp_path, consent=_consent(project, max_requests=1),
            extra=("--live-provider", "tests._v2_binding_support:live_ab_provider"),
        )
        assert out["ok"] is True, out
        data = out["data"]
        # The final (localized) pass hits the run-wide ceiling and refuses to
        # dispatch, leaving the question open rather than silently skipping it.
        assert data["provider_outcomes"].get("pilot_budget_exhausted", 0) >= 1
        assert data["engineering_complete"] is False
    finally:
        project.db.close()
    # The run made at most the authorized number of external requests in total.
    db = Database.open_readonly(project.config.data_dir / "bim_review.sqlite3")
    try:
        from bim_engine.v2_durable import V2DurableRun

        assert V2DurableRun(db, project.run_id).provider_request_count() <= 1
    finally:
        db.close()


def test_live_replay_does_not_duplicate_or_redispatch(tmp_path):
    project = project_realistic_conflict(tmp_path)
    run_id = project.run_id
    consent = _consent(project)
    extra = ("--live-provider", "tests._v2_binding_support:live_ab_provider")
    try:
        first = _run_bridge(project, tmp_path, consent=consent, extra=extra)
        assert first["ok"] is True
        assert first["data"]["persisted_findings"]["inserted"] == 1
        assert first["data"]["live_requests"] >= 1
    finally:
        project.db.close()

    second = _run_bridge(project, tmp_path, consent=consent, extra=extra)
    assert second["ok"] is True
    # Durable reuse precedes any external request: identical content is not re-billed.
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


def test_v1_route_is_unchanged_by_a_live_consent(tmp_path):
    project = project_realistic_conflict(tmp_path)
    try:
        out = _run_bridge(
            project, tmp_path, consent=_consent(project), mode=None,
            extra=("--live-provider", "tests._v2_binding_support:live_ab_provider"),
        )
        assert out["ok"] is True
        assert "analysis_mode" not in out["data"]
        assert out["data"].get("step") == "visual"
    finally:
        project.db.close()


def test_live_consent_is_inert_without_the_dev_gate(tmp_path):
    project = project_realistic_conflict(tmp_path)
    try:
        out = _run_bridge(
            project, tmp_path, consent=_consent(project), dev=False,
            extra=("--live-provider", "tests._v2_binding_support:live_ab_provider"),
        )
        assert out["ok"] is False
        assert out.get("error_kind") in {"analysis_mode_refused", "v2_dev_refused"}
    finally:
        project.db.close()


def test_live_consent_never_leaks_a_credential_into_the_envelope(tmp_path):
    project = project_realistic_conflict(tmp_path)
    secret = "sk-super-secret-value-0123456789"
    env = dict(os.environ)
    env[ENV_V2_DEV] = "1"
    env[ENV_V2_SYNTHETIC_ROOTS] = str(tmp_path)
    env[ENV_V2_LIVE_CONSENT] = json.dumps(_consent(project))
    env["DEEPSEEK_API_KEY"] = secret
    try:
        proc = subprocess.run(
            [
                sys.executable, str(BRIDGE), "pipeline",
                "--data-dir", str(project.config.data_dir),
                "--run-id", project.run_id, "--step", "visual", "--phase", "full",
                "--analysis-mode", "v2_engineering", "--v2-localized-escalation",
                "--live-provider", "tests._v2_binding_support:live_ab_provider",
            ],
            capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
        )
    finally:
        project.db.close()
    assert secret not in (proc.stdout or "")
    assert secret not in (proc.stderr or "")
