"""V2 Phase 9 — stable provider request identity & crash-window recovery (A2).

Finding A2 (Phase 8 review §P.2#2): the provider request fingerprint included an
``evidence_digest`` that defaulted to ``execution.snapshot_id`` — the
``EvidenceSnapshot.fingerprint()``, which embeds the *derived* envelope set and
therefore the materialized ``visual_run_id``. A crash *after* the materialized
``visual_runs`` row was created but *before* its first observation left a restart
state whose fingerprint differed from the original, so the already-paid durable
result was not reused and a duplicate paid dispatch occurred.

These tests pin the corrected identity: a provider request is identified by the
**authorized source content and the requested visual work** (source digest, region
and crop identity, task kind, provider/model settings and prompt/schema/contract
versions) — never by mutable intermediate projection state.

All offline: no network, no installed data.
"""

from __future__ import annotations

from types import SimpleNamespace

from bim_engine.constants import PROMPT_VERSION, VISUAL_SCHEMA_VERSION
from bim_engine.v2_provider_boundary import (
    V2_PROVIDER_BOUNDARY_VERSION,
    V2_REGION_READ_PROMPT_VERSION,
    plan_provider_dispatch,
)


class _Cfg:
    authorized = True
    thinking = None
    reasoning_effort = None
    max_output_tokens = None

    def provenance(self):
        return {"provider": "deepseek", "model": "deepseek-vl-2"}


def _execution(snapshot_id: str, *, region="region:p:crop", question="q1"):
    proposal = SimpleNamespace(
        region_key=region, necessary=True, question_id=question,
        origin="native_evidence_incomplete",
    )
    return SimpleNamespace(snapshot_id=snapshot_id, follow_up=(proposal,))


def _fingerprint(snapshot_id, *, source_digest=None, **kw):
    report = plan_provider_dispatch(
        _execution(snapshot_id, **{k: v for k, v in kw.items() if k in ("region", "question")}),
        _Cfg(), source_digest=source_digest, **{k: v for k, v in kw.items() if k in ("region_digest", "task_kind")},
    )
    assert len(report.plans) == 1
    return report.plans[0].request_fingerprint


def test_source_scoped_identity_is_stable_across_snapshot_changes():
    """Crash window C: materialization changes the snapshot but not the identity."""
    pre = _fingerprint("snapshot-before-materialization", source_digest="SRC-CONTENT")
    post = _fingerprint("snapshot-after-materialization", source_digest="SRC-CONTENT")
    assert pre == post


def test_identity_changes_with_source_content():
    a = _fingerprint("s", source_digest="SRC-A")
    b = _fingerprint("s", source_digest="SRC-B")
    assert a != b


def test_identity_changes_with_region_and_task_kind():
    base = dict(source_digest="SRC")
    a = _fingerprint("s", region="region:p:overview", **base)
    b = _fingerprint("s", region="region:p:crop", **base)
    assert a != b
    c = _fingerprint("s", region="region:p:crop", source_digest="SRC", task_kind="page_overview")
    d = _fingerprint("s", region="region:p:crop", source_digest="SRC", task_kind="localized_region")
    assert c != d


def test_identity_changes_with_region_geometry():
    a = _fingerprint("s", source_digest="SRC", region_digest="crop:0,0,10,10")
    b = _fingerprint("s", source_digest="SRC", region_digest="crop:20,20,30,30")
    assert a != b


def test_identity_changes_with_question():
    a = _fingerprint("s", source_digest="SRC", question="q1")
    b = _fingerprint("s", source_digest="SRC", question="q2")
    assert a != b


def test_fallback_to_snapshot_is_a_documented_limitation():
    """Without a source digest the legacy mutable-snapshot fallback still applies."""
    a = _fingerprint("snapshot-1")
    b = _fingerprint("snapshot-2")
    assert a != b  # documents the legacy caller's limitation, not a guarantee


def test_identity_version_and_contract_versions_participate():
    plan = plan_provider_dispatch(
        _execution("s"), _Cfg(), source_digest="SRC"
    ).plans[0]
    assert plan.source_digest == "SRC"
    assert plan.region_read_prompt_version == V2_REGION_READ_PROMPT_VERSION
    assert plan.prompt_version == PROMPT_VERSION
    assert plan.response_schema_version == VISUAL_SCHEMA_VERSION
    assert V2_PROVIDER_BOUNDARY_VERSION == "2.0.0"
