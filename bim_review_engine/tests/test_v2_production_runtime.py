"""Production V2 runtime boundaries.

The installed release enables the integrated V2 engineering layer for its own
engine child (``BIM_V2_PRODUCTION=1``) without an end-user mode switch. These
tests pin the fail-closed boundaries of that runtime:

* it is inert unless the production flag is present;
* it admits only the canonical release data root, never the DEV or portable root;
* a live consent must additionally bind the exact project directory;
* the development runtime remains available under its own flag.
"""

from __future__ import annotations

import json
import os

import pytest

from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_PRODUCTION,
    ENV_V2_QUALIFICATION,
    ENV_V2_QUALIFICATION_ROOT,
    V2DevError,
    authorize_live_data_dir,
    authorize_production_data_dir,
    authorize_qualification_data_dir,
    production_enabled,
    qualification_enabled,
    runtime_enabled,
)
from bim_engine.v2_live_consent import V2LiveConsentError, load_live_consent


def _env(tmp_path, **extra):
    env = {"LOCALAPPDATA": str(tmp_path), "USERPROFILE": str(tmp_path)}
    env.update(extra)
    return env


def _release_project(tmp_path):
    root = tmp_path / "Teikningayfirferd"
    project = root / "engine" / "prj-test"
    project.mkdir(parents=True)
    return project


def test_production_runtime_is_inert_without_its_flag(tmp_path):
    project = _release_project(tmp_path)
    assert production_enabled(_env(tmp_path)) is False
    assert runtime_enabled(_env(tmp_path)) is False
    with pytest.raises(V2DevError):
        authorize_production_data_dir(project, _env(tmp_path))


def test_production_runtime_admits_only_the_release_root(tmp_path):
    project = _release_project(tmp_path)
    env = _env(tmp_path, **{ENV_V2_PRODUCTION: "1"})
    assert authorize_production_data_dir(project, env) == project.resolve()

    dev_project = tmp_path / "Teikningayfirferd-DEV" / "engine" / "prj-test"
    dev_project.mkdir(parents=True)
    with pytest.raises(V2DevError):
        authorize_production_data_dir(dev_project, env)

    outside = tmp_path / "elsewhere" / "prj-test"
    outside.mkdir(parents=True)
    with pytest.raises(V2DevError):
        authorize_production_data_dir(outside, env)


def test_production_live_consent_binds_the_project_directory(tmp_path):
    project = _release_project(tmp_path)
    env = _env(tmp_path, **{ENV_V2_PRODUCTION: "1"})

    class Consent:
        def __init__(self, bound):
            self.bound = bound

        def permits_data_dir(self, path):
            return os.path.normcase(str(path)) == os.path.normcase(str(self.bound))

    assert authorize_live_data_dir(project, Consent(project), env) == project.resolve()
    with pytest.raises(V2DevError):
        authorize_live_data_dir(project, Consent(project.parent), env)


def test_load_live_consent_is_admitted_in_production(tmp_path):
    project = _release_project(tmp_path)
    env = _env(
        tmp_path,
        **{
            ENV_V2_PRODUCTION: "1",
            "BIM_V2_LIVE_CONSENT": json.dumps(
                {
                    "consent_version": "1.0.0",
                    "kind": "v2_live_analysis_consent",
                    "authorization_id": "v2live-test",
                    "provider": "deepseek",
                    "model": "deepseek-flash",
                    "source_sha256": ["a" * 64],
                    "scope": {
                        "overview": True,
                        "localized_crops": True,
                        "crop_expansion": True,
                    },
                    "max_requests": None,
                    "authorized_at": "2026-10-18T00:00:00Z",
                    "data_root": str(project),
                }
            ),
        },
    )
    consent = load_live_consent(env)
    assert consent is not None
    assert consent.permits_data_dir(project)

    # Without either runtime flag the same document is refused.
    off = dict(env)
    off.pop(ENV_V2_PRODUCTION)
    off.pop(ENV_V2_DEV, None)
    with pytest.raises(V2DevError):
        load_live_consent(off)


def _qualification_root(tmp_path):
    root = tmp_path / "qual-root"
    root.mkdir(parents=True)
    return root


def _qualification_env(tmp_path, root, **extra):
    env = _env(
        tmp_path,
        **{
            ENV_V2_QUALIFICATION: "1",
            ENV_V2_QUALIFICATION_ROOT: str(root),
        },
    )
    env.update(extra)
    return env


def test_qualification_runtime_is_inert_without_its_flag(tmp_path):
    root = _qualification_root(tmp_path)
    project = root / "engine" / "prj-test"
    project.mkdir(parents=True)
    env = _env(tmp_path, **{ENV_V2_QUALIFICATION_ROOT: str(root)})
    assert qualification_enabled(env) is False
    assert runtime_enabled(env) is False
    with pytest.raises(V2DevError):
        authorize_qualification_data_dir(project, env)


def test_qualification_runtime_admits_only_its_authorized_root(tmp_path):
    root = _qualification_root(tmp_path)
    project = root / "engine" / "prj-test"
    project.mkdir(parents=True)
    env = _qualification_env(tmp_path, root)
    assert qualification_enabled(env) is True
    assert runtime_enabled(env) is True
    assert authorize_qualification_data_dir(project, env) == project.resolve()

    outside = tmp_path / "elsewhere" / "prj-test"
    outside.mkdir(parents=True)
    with pytest.raises(V2DevError):
        authorize_qualification_data_dir(outside, env)

    release = _release_project(tmp_path)
    with pytest.raises(V2DevError):
        authorize_qualification_data_dir(release, env)


def test_qualification_runtime_requires_an_absolute_authorized_root(tmp_path):
    project = tmp_path / "engine" / "prj-test"
    project.mkdir(parents=True)
    env = _env(tmp_path, **{ENV_V2_QUALIFICATION: "1"})
    with pytest.raises(V2DevError):
        authorize_qualification_data_dir(project, env)

    env[ENV_V2_QUALIFICATION_ROOT] = "relative/root"
    with pytest.raises(V2DevError):
        authorize_qualification_data_dir(project, env)


def test_qualification_runtime_refuses_a_live_consent(tmp_path):
    root = _qualification_root(tmp_path)
    project = root / "engine" / "prj-test"
    project.mkdir(parents=True)
    env = _qualification_env(tmp_path, root)

    class Consent:
        def permits_data_dir(self, path):
            return True

    with pytest.raises(V2DevError):
        authorize_live_data_dir(project, Consent(), env)
