"""V2 Phase 7 final review — synthetic data-directory allowlist (fail-closed).

The final branch review found that the DEV gate was environment-only: an operator
who set ``BIM_V2_DEV=1`` and pointed a DEV command at an installed database would
create ``v2_*`` rows there. This suite pins the minimum control added in
response: even when the DEV gate is on, V2 refuses to run unless the data
directory is inside an explicitly authorized synthetic root
(``BIM_V2_SYNTHETIC_ROOTS``) and is not a known installed/portable production
data root. No installed data is read or written; the production root used here is
a disposable temporary directory.
"""

from __future__ import annotations

import pytest

from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    V2DevError,
    authorize_synthetic_data_dir,
    run_v2_dev_analysis,
    v2_dev_status,
)

from tests._v2_phase5_fixtures import project_unreadable_page

#: DEV gate on but no synthetic root authorized.
DEV_ONLY = {ENV_V2_DEV: "1"}


def test_authorize_accepts_a_dir_inside_an_authorized_root(tmp_path):
    root = tmp_path / "synthetic"
    data = root / "project" / "data"
    data.mkdir(parents=True)
    env = {ENV_V2_SYNTHETIC_ROOTS: str(root)}
    assert authorize_synthetic_data_dir(data, env) == data.resolve()


def test_authorize_fails_closed_without_any_authorized_root(tmp_path):
    with pytest.raises(V2DevError):
        authorize_synthetic_data_dir(tmp_path, {})


def test_authorize_rejects_a_dir_outside_every_authorized_root(tmp_path):
    root = tmp_path / "authorized"
    root.mkdir()
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    with pytest.raises(V2DevError):
        authorize_synthetic_data_dir(outside, {ENV_V2_SYNTHETIC_ROOTS: str(root)})


def test_authorize_rejects_the_installed_root_even_if_an_operator_lists_it(
    tmp_path, monkeypatch
):
    # A disposable stand-in for %LOCALAPPDATA%\Teikningayfirferd. The real
    # installed directory is never touched.
    fake_local = tmp_path / "LocalAppData"
    prod_data = fake_local / "Teikningayfirferd" / "engine" / "data"
    prod_data.mkdir(parents=True)
    monkeypatch.setenv("LOCALAPPDATA", str(fake_local))
    # Even when the operator authorizes the parent as a synthetic root, the
    # production directory itself is refused.
    with pytest.raises(V2DevError):
        authorize_synthetic_data_dir(
            prod_data, {ENV_V2_SYNTHETIC_ROOTS: str(fake_local)}
        )


def test_dev_runtime_refuses_an_unauthorized_data_dir(tmp_path):
    project = project_unreadable_page(tmp_path)
    # DEV gate on, but no synthetic root authorized -> refuse before any work.
    with pytest.raises(V2DevError):
        run_v2_dev_analysis(project.db, project.config, project.run_id, env=DEV_ONLY)


def test_lifecycle_helper_refuses_an_unauthorized_data_dir(tmp_path):
    project = project_unreadable_page(tmp_path)
    with pytest.raises(V2DevError):
        v2_dev_status(project.db, project.run_id, env=DEV_ONLY)
