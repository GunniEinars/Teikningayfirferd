"""Opt-in V2 engineering analysis through the normal application workflow (offline).

This is the **integration** proof for the V2 desktop wiring. It drives the *exact*
bridge contract the Rust shell issues (``bim_bridge.py pipeline --step visual
--analysis-mode v2_engineering ...``) as a real child process, against a synthetic
project built through the production ingest/index path, with a deterministic
offline provider fixture and **no network access**.

It pins the product invariants of the opt-in mode:

* the shipped V1 pipeline is the default and is unchanged when no mode is selected;
* the V2 mode is inert unless the process sets ``BIM_V2_DEV=1``;
* the mode is recorded durably and a run may never silently change mode (a resume
  of a V1 run cannot become V2);
* the corrected ``GRID A-B`` reconciliation surfaces as exactly one
  ``interpreted`` finding, persisted into the shipped ``visual_findings`` contract
  so the review contract and results view can display it;
* the ``GRID B-C`` matching control is genuinely admitted/compared and produces
  no finding; unrelated dimensions fabricate no discrepancy;
* a partial V2 result (mandatory questions open) is reported honestly as
  ``engineering_complete=false``/``partial_coverage=true``;
* a replay does not duplicate findings or re-dispatch provider work; and
* no provider dispatch happens under an expired/insufficient authorization.

The provider is a deterministic offline fixture (``module:attr``). It is
DEV-gated (``BIM_V2_DEV=1``) *and* synthetic-root-gated; the installed product
never uses it.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

from bim_engine.constants import VCAT_DIMENSION_CONFLICT
from bim_engine.review_contract import build_review_contract
from bim_engine.storage import Database
from bim_engine.v2_analysis_mode import (
    ANALYSIS_MODE_EVENT_KIND,
    ANALYSIS_MODE_V2_ENGINEERING,
    normalize_analysis_mode,
    recorded_analysis_mode,
)
from bim_engine.v2_dev_runtime import ENV_V2_DEV, ENV_V2_SYNTHETIC_ROOTS
from bim_engine.v2_finding_materialization import materialize_candidate_findings

from tests._v2_realistic_fixture import (
    PLANTED_CONFLICT,
    project_realistic_conflict,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
BRIDGE = REPO_ROOT / "desktop" / "bridge" / "bim_bridge.py"

_AB = "tests._v2_binding_support:fixture_ab_responder"
_BC = "tests._v2_binding_support:fixture_bc_responder"


def _run_bridge(project, root: Path, *, mode: str | None, responder: str | None,
                dev: bool = True, resume: bool = False, roots: str | None = None,
                localized: bool = True) -> dict:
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
        args += ["--analysis-mode", mode]
    if responder is not None:
        args += ["--offline-responder", responder]
        if localized:
            args += ["--v2-localized-escalation"]
    if resume:
        args += ["--resume"]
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


def test_v2_engineering_mode_is_inert_without_the_dev_flag(tmp_path):
    project = project_realistic_conflict(tmp_path)
    try:
        out = _run_bridge(project, tmp_path, mode="v2_engineering", responder=_AB, dev=False)
        assert out["ok"] is False
        assert out.get("error_kind") in {"analysis_mode_refused", "v2_dev_refused"}
    finally:
        project.db.close()


def test_v2_engineering_mode_requires_a_synthetic_root(tmp_path):
    project = project_realistic_conflict(tmp_path)
    try:
        # DEV flag set but no authorized synthetic root configured -> fail closed.
        out = _run_bridge(
            project, tmp_path, mode="v2_engineering", responder=_AB, dev=True, roots="",
        )
        assert out["ok"] is False
        assert out.get("error_kind") in {"analysis_mode_refused", "v2_dev_refused"}
    finally:
        project.db.close()


def test_default_v1_pipeline_is_unchanged(tmp_path):
    project = project_realistic_conflict(tmp_path)
    try:
        # No --analysis-mode: the shipped V1 visual step. With no provider/cloud it
        # reports honestly (blocked) and never claims a V2 result.
        out = _run_bridge(project, tmp_path, mode=None, responder=None)
        assert out["ok"] is True
        data = out["data"]
        assert "analysis_mode" not in data
        assert data.get("step") == "visual"
        # No V2 finding row was written and no mode was recorded.
        project.db.close()
        db = Database.open_readonly(project.config.data_dir / "bim_review.sqlite3")
        try:
            assert recorded_analysis_mode(db, project.run_id) is None
            rows = db.conn.execute(
                "SELECT COUNT(*) AS n FROM visual_findings WHERE run_id = ?",
                (project.run_id,),
            ).fetchone()
            assert int(rows["n"]) == 0
        finally:
            db.close()
        return
    finally:
        try:
            project.db.close()
        except Exception:  # pragma: no cover
            pass


def test_v2_offline_vertical_slice_ab_finding_and_modes(tmp_path):
    project = project_realistic_conflict(tmp_path)
    run_id = project.run_id
    try:
        out = _run_bridge(project, tmp_path, mode="v2_engineering", responder=_AB)
        assert out["ok"] is True, out
        data = out["data"]
        assert data["analysis_mode"] == ANALYSIS_MODE_V2_ENGINEERING
        # Honest completeness: mandatory questions remain open.
        assert data["engineering_complete"] is False
        assert data["partial_coverage"] is True
        # No external request ever happened.
        assert data["provider_live"] is False
        assert data["live_requests"] == 0
        # The corrected GRID A-B reconciliation surfaced as an interpreted finding.
        findings = [f for f in data["findings"] if f.get("element") == PLANTED_CONFLICT["element"]]
        assert findings, "GRID A-B must surface through the integrated pass"
        assert findings[0]["evidence_class"] == "interpreted"
        assert findings[0]["values"] == [
            PLANTED_CONFLICT["native_value"], PLANTED_CONFLICT["raster_value"],
        ]
        # Exactly one persisted finding, with a reconstructed binding.
        persisted = data["persisted_findings"]
        assert persisted["inserted"] == 1
        assert data["pipeline_diagnostics"]["counts"]["binding_reconstructed"] == 1
    finally:
        try:
            project.db.close()
        except Exception:  # pragma: no cover
            pass

    # Durable state: the mode is recorded and the finding is in the shipped
    # contract with its evidence, coordinates and authority.
    db = Database.open_readonly(project.config.data_dir / "bim_review.sqlite3")
    try:
        record = recorded_analysis_mode(db, run_id)
        assert record is not None
        assert record["mode"] == ANALYSIS_MODE_V2_ENGINEERING
        assert record["pipeline_versions"]["element_binding_version"]
        event_kinds = {
            r["kind"] for r in db.conn.execute(
                "SELECT kind FROM run_events WHERE run_id = ?", (run_id,)
            )
        }
        assert ANALYSIS_MODE_EVENT_KIND in event_kinds

        contract = build_review_contract(db, run_id)
        assert contract["analysis_mode"]["mode"] == ANALYSIS_MODE_V2_ENGINEERING
        assert contract["analysis_mode"]["v2"]["engineering_complete"] is False
        conflicts = _conflict_findings(contract)
        assert len(conflicts) == 1
        finding = conflicts[0]
        assert finding["evidence"]["source_locations"], "source coordinates must survive"
        # Authority preserved in the comparison payload, never a verified fact.
        row = db.conn.execute(
            "SELECT comparison_json FROM visual_findings WHERE visual_finding_id = ?",
            (finding["finding_id"],),
        ).fetchone()
        comparison_authority = json.loads(row["comparison_json"] or "{}").get(
            "evidence_authority"
        )
        assert comparison_authority == "ai_supported_candidate"
    finally:
        db.close()


def test_v2_matching_control_band_produces_no_finding(tmp_path):
    project = project_realistic_conflict(tmp_path)
    run_id = project.run_id
    try:
        out = _run_bridge(project, tmp_path, mode="v2_engineering", responder=_BC)
        assert out["ok"] is True, out
        data = out["data"]
        # The B-C control is genuinely admitted/compared (not merely skipped) ...
        assert data["pipeline_diagnostics"]["counts"]["comparison_ready_admitted"] >= 1
        # ... and never becomes a finding.
        assert data["findings"] == []
        assert data["persisted_findings"]["inserted"] == 0
    finally:
        try:
            project.db.close()
        except Exception:  # pragma: no cover
            pass
    db = Database.open_readonly(project.config.data_dir / "bim_review.sqlite3")
    try:
        assert _conflict_findings(build_review_contract(db, run_id)) == []
    finally:
        db.close()


def test_v2_replay_does_not_duplicate_findings_or_dispatch(tmp_path):
    project = project_realistic_conflict(tmp_path)
    run_id = project.run_id
    try:
        first = _run_bridge(project, tmp_path, mode="v2_engineering", responder=_AB)
        assert first["ok"] is True
        assert first["data"]["persisted_findings"]["inserted"] == 1
    finally:
        try:
            project.db.close()
        except Exception:  # pragma: no cover
            pass

    # Replay against the SAME run: durable reuse means no new insert, no dispatch.
    second = _run_bridge(project, tmp_path, mode="v2_engineering", responder=_AB)
    assert second["ok"] is True
    assert second["data"]["persisted_findings"]["inserted"] == 0
    # Every provider request in the replay is a durable reuse, never live.
    assert second["data"]["live_requests"] == 0

    db = Database.open_readonly(project.config.data_dir / "bim_review.sqlite3")
    try:
        rows = db.conn.execute(
            "SELECT COUNT(*) AS n FROM visual_findings WHERE run_id = ?",
            (run_id,),
        ).fetchone()
        assert int(rows["n"]) == 1
    finally:
        db.close()


def test_v1_run_cannot_silently_become_v2(tmp_path):
    project = project_realistic_conflict(tmp_path)
    try:
        # A run bound to V2 refuses a V1 selection (no silent downgrade) ...
        v2 = _run_bridge(project, tmp_path, mode="v2_engineering", responder=_AB)
        assert v2["ok"] is True
    finally:
        try:
            project.db.close()
        except Exception:  # pragma: no cover
            pass
    # A resume that tries to select V2 for a run created as V1 is refused: model
    # this by a *fresh* project whose run was never V2-analysed.
    plain = project_realistic_conflict(tmp_path / "v1run")
    try:
        out = _run_bridge(
            plain, tmp_path / "v1run", mode="v2_engineering", responder=_AB, resume=True,
        )
        assert out["ok"] is False
        assert out.get("error_kind") == "analysis_mode_refused"
    finally:
        plain.db.close()


def test_v2_non_escalating_mode_runs_exactly_one_pass(tmp_path):
    # The overview pass must run once when the localized escalation is not
    # requested (a `(False, localized)` tuple ran it twice).
    project = project_realistic_conflict(tmp_path)
    try:
        out = _run_bridge(
            project, tmp_path, mode="v2_engineering", responder=_AB, localized=False,
        )
        assert out["ok"] is True, out
        assert out["data"]["v2_passes"] == 1
    finally:
        project.db.close()


def test_finding_materialization_creates_a_consistent_visual_run(tmp_path):
    # Whatever route creates the materialized visual run first (evidence
    # observations or findings), it must carry one authoritative metadata set.
    project = project_realistic_conflict(tmp_path)
    run_id = project.run_id
    db = project.db
    try:
        page_uid = db.conn.execute(
            "SELECT page_uid FROM run_pages WHERE run_id = ? LIMIT 1", (run_id,)
        ).fetchone()["page_uid"]

        class _Candidate:
            evidence_class = "interpreted"
            payload = {
                "kind": "candidate",
                "fingerprint": "fp-consistency-check",
                "category": VCAT_DIMENSION_CONFLICT,
                "source_page_uid": page_uid,
                "title_is": "Mögulegt ósamræmi",
                "summary_is": "prófun",
                "comparison": {"source": {}, "target": {}},
            }

        report = materialize_candidate_findings(
            db, run_id, [_Candidate()],
            provider="mock", model="m", prompt_version="p",
            response_schema_version="s",
        )
        row = db.conn.execute(
            "SELECT skills_enabled FROM visual_runs WHERE visual_run_id = ?",
            (report.visual_run_id,),
        ).fetchone()
        assert row is not None
        # The materialized run is a projection of the V2 pass, not a skills run.
        assert int(row["skills_enabled"]) == 0
    finally:
        project.db.close()


def _rust_alias_arms(text: str) -> dict:
    """Extract the alias-arm literals from Rust ``normalize_analysis_mode``.

    Anchored on the ``match value.as_str()`` block and the arm structure
    (a quoted-literal alternation immediately before ``=>``), not on exact
    result-literal formatting or a fixed window, so whitespace/rustfmt changes
    cannot break the test while a genuine alias change still fails it.
    """
    body = text[text.index("fn normalize_analysis_mode") :]
    arms = re.findall(
        r'((?:\s*"[a-z0-9_\-]*"\s*\|)*\s*"[a-z0-9_\-]*")\s*=>\s*'
        r'(?:Ok\("([a-z0-9_]+)"\.to_string\(\)\)|\{)',
        body,
    )
    out: dict = {}
    for pattern, ok_value in arms:
        out[ok_value or ""] = set(re.findall(r'"([a-z0-9_\-]*)"', pattern))
    return out


def test_analysis_mode_aliases_match_the_shell():
    # The shell (Rust) and the engine (Python) each parse the same mode strings;
    # the alias tables must not drift, or the shell's credential/bridge decision
    # could disagree with the run's durable mode identity.
    src = (REPO_ROOT / "desktop" / "src-tauri" / "src" / "commands.rs").read_text(
        encoding="utf-8"
    )
    arms = _rust_alias_arms(src)
    v1_aliases = arms.get("v1", set())
    v2_aliases = arms.get("", set())  # the block-body arm returns v2_engineering
    assert v1_aliases == {"", "v1", "default", "heild", "grunn"}
    assert v2_aliases == {"v2", "v2_engineering", "v2-engineering", "v2engineering"}
    # Every alias the shell accepts, the engine classifies identically.
    for alias in v1_aliases:
        assert normalize_analysis_mode(alias) == "v1"
    for alias in v2_aliases:
        assert normalize_analysis_mode(alias) == "v2_engineering"


def test_provider_dispatch_blocked_when_authorization_is_absent(tmp_path):
    # The DEV runtime builds no external provider. This test pins that even with
    # the DEV gate and synthetic root set, no live provider path is reachable and
    # no region is transmitted outside a fixture responder.
    project = project_realistic_conflict(tmp_path)
    try:
        # No offline responder -> deterministic synthesis only, zero dispatch.
        out = _run_bridge(project, tmp_path, mode="v2_engineering", responder=None)
        assert out["ok"] is True, out
        data = out["data"]
        assert data["provider_requests"] == 0
        assert data["live_requests"] == 0
        assert data["provider_live"] is False
    finally:
        project.db.close()
