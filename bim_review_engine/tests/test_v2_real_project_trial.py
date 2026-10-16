"""DEV real-project V2 trial route (offline; no network, no production data).

The V2 live analysis was constrained to an explicitly authorized **synthetic**
root. This suite pins the one narrow relaxation that lets the *normal DEV
application data root* work for a project the operator explicitly authorized: a
content-bound live consent may name the exact engine data directory it binds, and
the engine admits that directory for that run **only**. The relaxation is bounded
by four independent controls, all exercised here:

* it requires a real (content-bound) live authorization — the offline/mock path
  passes ``live_authorization=None`` and therefore stays synthetic-only;
* the bound root must be the run's own data directory (a mismatch fails closed);
* the installed release and portable production roots are refused even when the
  authorization names them;
* no external provider is ever constructed without a valid consent.

Every "real document" used here is a synthetic PDF created in a temporary
directory; no production data, credential or network is used. A DEV-only
deterministic, declared-live provider seam (``--live-provider``) replaces the
shipped DeepSeek provider so the *real* bridge -> consent -> provider-boundary ->
evidence pipeline runs end to end offline.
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
from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    V2DevError,
    authorize_live_data_dir,
)
from bim_engine.v2_live_consent import (
    ENV_V2_LIVE_CONSENT,
    V2LiveConsent,
    V2LiveConsentError,
    V2LiveScope,
    load_live_consent,
)
from bim_engine.v2_offline_fixture import page_source_identities

from tests._v2_realistic_fixture import project_realistic_conflict

REPO_ROOT = Path(__file__).resolve().parents[2]
BRIDGE = REPO_ROOT / "desktop" / "bridge" / "bim_bridge.py"

AB_PROVIDER = "tests._v2_binding_support:live_ab_provider"
BC_PROVIDER = "tests._v2_binding_support:live_bc_provider"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _source_sha_set(project) -> list[str]:
    _pages, fingerprints = page_source_identities(project.db, project.run_id)
    return sorted({sha for sha in fingerprints.values() if sha})


def _consent_doc(project, *, data_root, **overrides) -> dict:
    doc = {
        "consent_version": "1.0.0",
        "kind": "v2_live_analysis_consent",
        "authorization_id": "auth-trial-1",
        "provider": "deepseek",
        "model": "deepseek-flash",
        "source_sha256": _source_sha_set(project),
        "scope": {"overview": True, "localized_crops": True, "crop_expansion": True},
        "max_requests": None,
        "authorized_at": "2026-10-16T00:00:00Z",
        "data_root": str(data_root),
    }
    doc.update(overrides)
    return doc


def _run_bridge(
    project,
    *,
    consent=None,
    extra=(),
    synthetic_root=None,
    localappdata=None,
    dev=True,
    api_key=True,
    mode="v2_engineering",
    resume=False,
) -> dict:
    env = dict(os.environ)
    if dev:
        env[ENV_V2_DEV] = "1"
    else:
        env.pop(ENV_V2_DEV, None)
    if synthetic_root is not None:
        env[ENV_V2_SYNTHETIC_ROOTS] = str(synthetic_root)
    else:
        env.pop(ENV_V2_SYNTHETIC_ROOTS, None)
    if localappdata is not None:
        env["LOCALAPPDATA"] = str(localappdata)
    env.pop(ENV_V2_LIVE_CONSENT, None)
    if consent is not None:
        env[ENV_V2_LIVE_CONSENT] = json.dumps(consent)
    if api_key:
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
    if resume:
        args += ["--resume"]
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


def _dev_project(tmp_path: Path):
    """A synthetic project whose engine data lives in a *non-synthetic* DEV root."""
    fake_local = tmp_path / "Local"
    dev_base = fake_local / "Teikningayfirferd-DEV"
    project = project_realistic_conflict(dev_base)
    return project, fake_local


# ---------------------------------------------------------------------------
# authorize_live_data_dir (in-process, no provider)
# ---------------------------------------------------------------------------


def _consent_for(data_root: str) -> V2LiveConsent:
    return V2LiveConsent(
        authorization_id="auth-unit",
        source_sha256=frozenset({"a" * 64}),
        scope=V2LiveScope(overview=True, localized_crops=True, crop_expansion=True),
        data_root=data_root,
    )


def test_bound_consent_admits_the_dev_root_dir(tmp_path, monkeypatch):
    fake_local = tmp_path / "Local"
    dev_dir = fake_local / "Teikningayfirferd-DEV" / "prj-x" / "engine"
    dev_dir.mkdir(parents=True)
    monkeypatch.setenv("LOCALAPPDATA", str(fake_local))
    consent = _consent_for(str(dev_dir))
    env = {ENV_V2_DEV: "1"}  # no synthetic root authorized
    assert authorize_live_data_dir(dev_dir, consent, env) == dev_dir.resolve()
    # A subdirectory of the bound root is admitted too (both run targets).
    nested = dev_dir / "renders"
    nested.mkdir()
    assert authorize_live_data_dir(nested, consent, env) == nested.resolve()


def test_bound_consent_refuses_the_release_root(tmp_path, monkeypatch):
    fake_local = tmp_path / "Local"
    release_dir = fake_local / "Teikningayfirferd" / "prj-x" / "engine"
    release_dir.mkdir(parents=True)
    monkeypatch.setenv("LOCALAPPDATA", str(fake_local))
    consent = _consent_for(str(release_dir))
    with pytest.raises(V2DevError):
        authorize_live_data_dir(release_dir, consent, {ENV_V2_DEV: "1"})


def test_bound_consent_refuses_a_non_dev_root(tmp_path, monkeypatch):
    # The trial is confined to the DEV application data root: a bound root
    # anywhere else (e.g. an arbitrary operator-chosen engine root) is refused
    # even though it is not a production root.
    fake_local = tmp_path / "Local"
    fake_local.mkdir()
    monkeypatch.setenv("LOCALAPPDATA", str(fake_local))
    arbitrary = tmp_path / "independent_engine_root"
    arbitrary.mkdir()
    consent = _consent_for(str(arbitrary))
    with pytest.raises(V2DevError):
        authorize_live_data_dir(arbitrary, consent, {ENV_V2_DEV: "1"})


def test_unbound_or_mismatched_consent_admits_nothing(tmp_path, monkeypatch):
    fake_local = tmp_path / "Local"
    dev_dir = fake_local / "Teikningayfirferd-DEV" / "prj-x" / "engine"
    dev_dir.mkdir(parents=True)
    monkeypatch.setenv("LOCALAPPDATA", str(fake_local))
    env = {ENV_V2_DEV: "1"}
    # No bound data root at all.
    with pytest.raises(V2DevError):
        authorize_live_data_dir(dev_dir, _consent_for(""), env)
    # A bound root that is a *different* directory.
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    with pytest.raises(V2DevError):
        authorize_live_data_dir(dev_dir, _consent_for(str(elsewhere)), env)
    # No authorization object -> the offline/mock path stays synthetic-only.
    with pytest.raises(V2DevError):
        authorize_live_data_dir(dev_dir, None, env)


def test_consent_parses_and_permits_a_bound_data_root():
    doc = {
        "consent_version": "1.0.0",
        "kind": "v2_live_analysis_consent",
        "authorization_id": "a1",
        "provider": "deepseek",
        "model": "deepseek-flash",
        "source_sha256": ["a" * 64],
        "scope": {"overview": True, "localized_crops": True, "crop_expansion": True},
        "max_requests": None,
        "data_root": str(Path(os.sep + "trial" + os.sep + "prj" + os.sep + "engine")),
    }
    consent = load_live_consent({ENV_V2_DEV: "1", ENV_V2_LIVE_CONSENT: json.dumps(doc)})
    assert consent is not None
    root = Path(doc["data_root"])
    assert consent.permits_data_dir(root) is True
    assert consent.permits_data_dir(root / "renders") is True
    assert consent.permits_data_dir(root.parent) is False
    assert consent.data_root == str(root)


def test_consent_rejects_a_relative_data_root():
    doc = {
        "consent_version": "1.0.0",
        "kind": "v2_live_analysis_consent",
        "authorization_id": "a1",
        "provider": "deepseek",
        "model": "deepseek-flash",
        "source_sha256": ["a" * 64],
        "scope": {"overview": True, "localized_crops": True, "crop_expansion": True},
        "max_requests": None,
        "data_root": "relative/dir",
    }
    with pytest.raises(V2LiveConsentError):
        load_live_consent({ENV_V2_DEV: "1", ENV_V2_LIVE_CONSENT: json.dumps(doc)})


def test_consent_without_a_data_root_is_still_valid():
    doc = {
        "consent_version": "1.0.0",
        "kind": "v2_live_analysis_consent",
        "authorization_id": "a1",
        "provider": "deepseek",
        "model": "deepseek-flash",
        "source_sha256": ["a" * 64],
        "scope": {"overview": True, "localized_crops": True, "crop_expansion": True},
        "max_requests": None,
    }
    consent = load_live_consent({ENV_V2_DEV: "1", ENV_V2_LIVE_CONSENT: json.dumps(doc)})
    assert consent is not None and consent.data_root == ""
    # An unbound consent can never authorize a non-synthetic directory.
    assert consent.permits_data_dir(Path(os.sep + "anywhere")) is False


# ---------------------------------------------------------------------------
# End-to-end through the real bridge (offline, declared-live provider)
# ---------------------------------------------------------------------------


def test_dev_trial_admits_a_non_synthetic_root_and_surfaces_the_ab_finding(tmp_path):
    project, fake_local = _dev_project(tmp_path)
    consent = _consent_doc(project, data_root=project.config.data_dir)
    out = _run_bridge(
        project,
        consent=consent,
        localappdata=fake_local,
        extra=("--live-provider", AB_PROVIDER),
    )
    assert out["ok"] is True, out
    data = out["data"]
    assert data["provider_live"] is True
    assert data["live_requests"] >= 1
    assert data["persisted_findings"]["inserted"] == 1
    assert data["pipeline_diagnostics"]["counts"]["binding_reconstructed"] == 1
    live_findings = data["findings"]
    assert len(live_findings) == 1
    assert live_findings[0]["evidence_class"] == "interpreted"
    # The finding reached the normal review contract (not only the V2 report).
    contract = build_review_contract(project.db, project.run_id)
    assert _conflict_findings(contract)


def test_dev_trial_control_band_yields_no_finding(tmp_path):
    project, fake_local = _dev_project(tmp_path)
    consent = _consent_doc(project, data_root=project.config.data_dir)
    out = _run_bridge(
        project,
        consent=consent,
        localappdata=fake_local,
        extra=("--live-provider", BC_PROVIDER),
    )
    assert out["ok"] is True, out
    assert out["data"]["provider_live"] is True
    assert out["data"]["findings"] == []
    contract = build_review_contract(project.db, project.run_id)
    assert _conflict_findings(contract) == []


def test_dev_trial_without_a_bound_root_is_refused(tmp_path):
    project, fake_local = _dev_project(tmp_path)
    consent = _consent_doc(project, data_root=project.config.data_dir)
    consent.pop("data_root")
    out = _run_bridge(
        project,
        consent=consent,
        localappdata=fake_local,
        extra=("--live-provider", AB_PROVIDER),
    )
    assert out["ok"] is False
    assert out.get("error_kind") == "v2_dev_refused"


def test_dev_trial_with_a_mismatched_root_is_refused(tmp_path):
    project, fake_local = _dev_project(tmp_path)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    consent = _consent_doc(project, data_root=elsewhere)
    out = _run_bridge(
        project,
        consent=consent,
        localappdata=fake_local,
        extra=("--live-provider", AB_PROVIDER),
    )
    assert out["ok"] is False
    assert out.get("error_kind") == "v2_dev_refused"


def test_dev_trial_refuses_the_release_root(tmp_path):
    fake_local = tmp_path / "Local"
    release_base = fake_local / "Teikningayfirferd"
    project = project_realistic_conflict(release_base)
    consent = _consent_doc(project, data_root=project.config.data_dir)
    out = _run_bridge(
        project,
        consent=consent,
        localappdata=fake_local,
        extra=("--live-provider", AB_PROVIDER),
    )
    assert out["ok"] is False
    assert out.get("error_kind") == "v2_dev_refused"


def test_offline_fixture_stays_synthetic_only(tmp_path):
    # Without a live consent, a non-synthetic root is refused even for the
    # synthetic offline fixture: the trial relaxation is consent-bound only.
    project, fake_local = _dev_project(tmp_path)
    fixture = tmp_path / "responses.json"
    fixture.write_text("{}", encoding="utf-8")
    out = _run_bridge(
        project,
        consent=None,
        localappdata=fake_local,
        extra=("--offline-responses", str(fixture)),
    )
    assert out["ok"] is False
    assert out.get("error_kind") == "v2_dev_refused"


def test_historical_run_is_not_resumed_as_v2(tmp_path):
    # A resume of a run created as V1 must never be reprocessed as V2, even in the
    # DEV trial: this pins "historical runs are not resumed".
    project, fake_local = _dev_project(tmp_path)
    consent = _consent_doc(project, data_root=project.config.data_dir)
    out = _run_bridge(
        project,
        consent=consent,
        localappdata=fake_local,
        extra=("--live-provider", AB_PROVIDER),
        resume=True,
    )
    assert out["ok"] is False
    assert out.get("error_kind") == "analysis_mode_refused"


def test_v2_mode_requires_the_dev_gate_in_the_trial(tmp_path):
    project, fake_local = _dev_project(tmp_path)
    consent = _consent_doc(project, data_root=project.config.data_dir)
    out = _run_bridge(
        project,
        consent=consent,
        localappdata=fake_local,
        extra=("--live-provider", AB_PROVIDER),
        dev=False,
    )
    assert out["ok"] is False
    assert out.get("error_kind") == "v2_dev_refused"


def test_synthetic_root_still_works_without_a_data_root(tmp_path):
    # Regression: the previous synthetic-root route is unchanged. The consent here
    # is bound to the (synthetic) data dir but the directory is also inside an
    # authorized synthetic root, so it is admitted either way.
    project = project_realistic_conflict(tmp_path / "synthetic")
    consent = _consent_doc(project, data_root=project.config.data_dir)
    out = _run_bridge(
        project,
        consent=consent,
        synthetic_root=tmp_path / "synthetic",
        extra=("--live-provider", AB_PROVIDER),
    )
    assert out["ok"] is True, out
    assert out["data"]["provider_live"] is True
