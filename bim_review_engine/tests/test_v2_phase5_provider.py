"""V2 Phase 5 — provider integration boundary and evidence-first efficiency.

The provider boundary records *what a future authorized call would be* while
dispatching nothing. These tests prove that boundary is off by default, records
the provider/prompt/reasoning configuration as provenance, authorizes no
equivalent work twice, and that the V2 path reuses native evidence without
re-extracting or perceiving.

No network call is made and no client content is transmitted.
"""

from __future__ import annotations

import bim_engine.v2_provider_boundary as boundary
from bim_engine.drawing_model import build_collection_model
from bim_engine.orchestrator import orchestrate
from bim_engine.vision import PROVIDER_NULL, VisionConfig
from tests import _v2_phase5_fixtures as fx


def _config(**overrides):
    base = dict(provider=PROVIDER_NULL, model="deepseek-v4.1-flash", authorized=False,
                thinking=True, reasoning_effort="medium")
    base.update(overrides)
    return VisionConfig(**base)


def test_provider_boundary_is_off_by_default_and_dispatches_nothing(tmp_path):
    project = fx.project_many_unreadable(tmp_path)
    execution = orchestrate(project.db, project.run_id)
    report = boundary.plan_provider_dispatch(execution, _config())
    assert boundary.V2_PROVIDER_DISPATCH_ENABLED is False
    # Six genuinely unreadable pages => six justified intents, zero calls.
    assert len(report.plans) == 6
    assert all(p.dispatch_allowed is False for p in report.plans)
    assert report.provider_requests == 0
    assert report.live is False
    assert execution.provider_requests == 0


def test_provenance_records_provider_prompt_reasoning_and_budget(tmp_path):
    project = fx.project_many_unreadable(tmp_path)
    execution = orchestrate(project.db, project.run_id)
    report = boundary.plan_provider_dispatch(execution, _config())
    for plan in report.plans:
        payload = plan.to_dict()
        assert payload["provider"] == PROVIDER_NULL
        assert payload["model"] == "deepseek-v4.1-flash"
        assert payload["prompt_version"]
        assert payload["response_schema_version"]
        assert payload["thinking"] is True
        assert payload["reasoning_effort"] == "medium"
        assert payload["max_output_tokens"] > 0
        assert payload["request_fingerprint"]


def test_model_flagged_amplification_authorizes_no_dispatch(tmp_path):
    project = fx.project_model_amplification(tmp_path, count=40)
    execution = orchestrate(project.db, project.run_id)
    report = boundary.plan_provider_dispatch(execution, _config(authorized=True))
    assert report.plans == ()
    assert report.provider_requests == 0


def test_no_duplicate_dispatch_for_equivalent_regions(tmp_path):
    project = fx.project_many_unreadable(tmp_path)
    execution = orchestrate(project.db, project.run_id)
    report = boundary.plan_provider_dispatch(execution, _config())
    regions = [p.region_key for p in report.plans]
    assert len(regions) == len(set(regions))
    assert set(report.necessary_regions) == set(regions)


def test_dispatch_requires_explicit_enablement_and_authorization(tmp_path, monkeypatch):
    """The gate is real: even enabled, an unauthorized config cannot dispatch."""
    project = fx.project_many_unreadable(tmp_path)
    execution = orchestrate(project.db, project.run_id)
    monkeypatch.setattr(boundary, "V2_PROVIDER_DISPATCH_ENABLED", True)
    # Unauthorized => still no dispatch.
    unauthorized = boundary.plan_provider_dispatch(execution, _config(authorized=False))
    assert all(p.dispatch_allowed is False for p in unauthorized.plans)
    # Authorized + explicitly enabled => the plan would be dispatchable.
    authorized = boundary.plan_provider_dispatch(execution, _config(authorized=True))
    assert authorized.plans and all(p.dispatch_allowed is True for p in authorized.plans)
    # Still no call was made by planning.
    assert authorized.provider_requests == 0


def test_v2_reuses_native_evidence_without_re_extraction_or_perception(tmp_path):
    """The V2 path consumes the canonical projection; it never re-extracts a page
    and derives the shared comparison exactly once."""
    import bim_engine.skill_dimension as skill_dimension
    import bim_engine.orchestrator as orch

    project = fx.project_dense_annotations(tmp_path)
    collection = build_collection_model(project.db, project.run_id)

    calls = {"extract": 0}
    original_extract = skill_dimension.extract_native_dimensions

    def _counting(*args, **kwargs):
        calls["extract"] += 1
        return original_extract(*args, **kwargs)

    derivations = {"n": 0}
    original_shared = orch.build_shared_analysis

    def _count_shared(*args, **kwargs):
        derivations["n"] += 1
        return original_shared(*args, **kwargs)

    skill_dimension.extract_native_dimensions = _counting
    orch.build_shared_analysis = _count_shared
    try:
        execution = orch.orchestrate(
            project.db, project.run_id, collection=collection
        )
    finally:
        skill_dimension.extract_native_dimensions = original_extract
        orch.build_shared_analysis = original_shared

    assert calls["extract"] == 0
    assert derivations["n"] == 1
    assert execution.provider_requests == 0
