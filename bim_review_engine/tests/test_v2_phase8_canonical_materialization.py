"""V2 Phase 8 — canonical visual-evidence materialization (offline regressions).

The second live pilot produced admissible, source-bound model observations but they
were never routed into the canonical ``visual_observations`` evidence model, so the
scanned sheet stayed unresolved and coverage stayed partial. These tests pin the
integration that closes that gap:

* a *trusted* localized read is materialized into canonical evidence and is
  consumed by the existing deterministic synthesis, closing the readability gap;
* a *short label* read from a whole-page image is materialized but never trusted —
  it stays visible and distinguishable and can never inflate coverage (no false
  completeness, never promoted to a verified fact);
* a model cannot close an engineering question by returning ``resolved_question``;
* materialization is idempotent across a replay and reconstructs across a restart;
* a changed **source** fingerprint fails closed, while derived-evidence enrichment
  does not;
* one admissible observation can support more than one compatible requirement.

Every test is offline: the deterministic instrumented mock plus real synthetic PDF
fixtures. No network, no installed data.
"""

from __future__ import annotations

import dataclasses
import json
import shutil
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from bim_engine.constants import (
    EVID_AI_SUPPORTED_CANDIDATE,
    EVID_UNCERTAIN_OBSERVATION,
    EVID_UNSUPPORTED,
    EVID_VERIFIED_FACT,
    VALID_OK,
    VALID_OVERVIEW_ONLY_SMALL_TEXT,
    VALID_REJECTED,
)
from bim_engine.drawing_model import build_collection_model
from bim_engine.orchestration import resolve_requirements, shared_evidence_use
from bim_engine.specialist_planning import plan_specialist_work
from bim_engine.storage import Database
from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    InstrumentedMockProvider,
    run_v2_dev_analysis,
)
from bim_engine.v2_durable import V2DurableError
from bim_engine.v2_evidence_materialization import (
    materialize_provider_outcomes,
    materialized_visual_run_id,
)
from bim_engine.v2_provider_integration import OUTCOME_DISPATCHED
from bim_engine.visual_schema import ValidatedObservation
from tests._v2_pilot_fixture import project_deepseek_pilot

DEV = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: tempfile.gettempdir()}

# A non-fragment, coordinate-bound read: a genuine localized visual contribution.
TRUSTED_NOTE = {
    "observations": [
        {
            "observation_type": "technical_note",
            "text_seen": "Allar viddir i mm nema annad se tekid fram.",
            "image_x": 300,
            "image_y": 700,
            "evidence_text": "general dimension note printed at the sheet edge",
            "confidence": "high",
        }
    ]
}
# The live pilot's quarantined raster-only dimension: a short label from a whole-page
# orientation image. The shipped validator never trusts this.
SHORT_LABEL = {
    "observations": [
        {
            "observation_type": "dimension",
            "text_seen": "9500",
            "image_x": 300,
            "image_y": 700,
            "evidence_text": "9500",
            "confidence": "low",
        }
    ]
}
# The transport signals success, but the observation is still a quarantined short
# label — the flag must not close the question.
RESOLVED_CLAIM = {"resolved_question": True, **SHORT_LABEL}
OUT_OF_BOUNDS = {
    "observations": [
        {
            "observation_type": "dimension",
            "text_seen": "9500",
            "image_x": 99999,
            "image_y": 700,
            "evidence_text": "out of bounds",
        }
    ]
}


def _provider(body) -> InstrumentedMockProvider:
    return InstrumentedMockProvider(
        responses={"native_evidence_incomplete": json.dumps(body)}
    )


def _run(project, body):
    return run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=_provider(body), env=DEV
    )


def _collection_coverage(report) -> dict:
    return next(c for c in report.coverage if c["scope_kind"] == "collection")


def _observations(db):
    return db.conn.execute(
        "SELECT * FROM visual_observations ORDER BY observation_fingerprint"
    ).fetchall()


# ---------------------------------------------------------------------------
# 1. A trusted localized read is materialized into canonical evidence
# ---------------------------------------------------------------------------


def test_trusted_model_read_is_materialized_and_consumes_the_gap(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    report = _run(project, TRUSTED_NOTE)

    assert report.provider_outcomes.get("dispatched") == 1
    mat = report.materialization
    assert mat["inserted"] == 1
    assert mat["trusted"] == 1
    assert mat["quarantined"] == 0
    assert mat["materialized"] is True
    assert report.reassessed is True

    # The scanned sheet's readability gap is now closed by canonical evidence, so
    # the collection scope is complete and no question remains open.
    coverage = _collection_coverage(report)
    assert coverage["completeness"] == "complete"
    assert coverage["open_questions"] == 0
    assert report.open_questions == ()
    assert report.engineering_complete is True

    rows = _observations(project.db)
    assert len(rows) == 1
    assert rows[0]["validation_status"] not in (
        VALID_REJECTED, VALID_OVERVIEW_ONLY_SMALL_TEXT,
    )


def test_materialized_row_retains_full_provenance(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    _run(project, TRUSTED_NOTE)
    (row,) = _observations(project.db)

    scan_page = project.mapping["scan-c.pdf"]
    assert row["page_uid"] == scan_page
    assert row["run_id"] == project.run_id
    assert row["visual_run_id"] == materialized_visual_run_id(project.run_id)
    # Versioned provider provenance.
    assert row["provider"]
    assert row["model"]
    assert row["prompt_version"]
    assert row["response_schema_version"]
    # Durable lineage: the request fingerprint of the committed paid read.
    assert row["input_fingerprint"]
    # Region provenance (region key / origin / render kind).
    region = json.loads(row["region_json"])
    assert region["region_key"]
    assert "origin" in region and "task_kind" in region
    # Coordinate provenance: pixel + provider-normalized source coordinates.
    assert row["image_x0"] is not None and row["image_y0"] is not None
    assert row["pdf_x0"] is not None and row["pdf_y0"] is not None
    assert row["observation_fingerprint"]


def test_trusted_observation_is_never_promoted_to_a_verified_fact(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    report = _run(project, TRUSTED_NOTE)
    collection = build_collection_model(
        project.db, project.run_id,
        visual_run_id=materialized_visual_run_id(project.run_id),
    )
    env = next(
        e for e in collection.envelope_list()
        if e.evidence_kind == "visual_observation"
    )
    # A model observation can at most be an AI-supported candidate.
    assert env.evidence_level in (EVID_AI_SUPPORTED_CANDIDATE, EVID_UNSUPPORTED)
    assert env.evidence_level != EVID_VERIFIED_FACT
    assert report.findings  # the native conflict is still reported


# ---------------------------------------------------------------------------
# 2. Short labels stay quarantined and honest (never inflated)
# ---------------------------------------------------------------------------


def test_short_label_is_materialized_but_never_trusted(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    report = _run(project, SHORT_LABEL)

    mat = report.materialization
    assert mat["inserted"] == 1
    assert mat["trusted"] == 0
    assert mat["quarantined"] == 1

    (row,) = _observations(project.db)
    assert row["validation_status"] == VALID_OVERVIEW_ONLY_SMALL_TEXT
    # The observation stays *visible* (an open low-trust question) but cannot close
    # the readability gap: coverage stays partial and completeness is False.
    coverage = _collection_coverage(report)
    assert coverage["completeness"] == "partial"
    assert report.engineering_complete is False
    origins = {q["origin"] for q in report.open_questions}
    assert "native_evidence_incomplete" in origins
    assert "low_trust_observation" in origins


def test_resolved_question_flag_cannot_close_an_engineered_question(tmp_path):
    """A model must not close a question by merely returning ``resolved_question``."""
    project = project_deepseek_pilot(tmp_path)
    report = _run(project, RESOLVED_CLAIM)
    assert report.engineering_complete is False
    assert _collection_coverage(report)["completeness"] == "partial"
    assert any(
        q["origin"] == "native_evidence_incomplete" for q in report.open_questions
    )


def test_out_of_bounds_reading_is_rejected_and_not_trusted(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    report = _run(project, OUT_OF_BOUNDS)
    (row,) = _observations(project.db)
    assert row["validation_status"] == VALID_REJECTED
    assert report.engineering_complete is False


# ---------------------------------------------------------------------------
# 3. Durable reuse, idempotency, restart, fail-closed
# ---------------------------------------------------------------------------


def test_replay_is_idempotent_and_stores_no_duplicate(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    _run(project, TRUSTED_NOTE)
    after_first = len(_observations(project.db))
    assert after_first == 1

    report = _run(project, TRUSTED_NOTE)  # replay: no new dispatch, no duplicate
    assert len(_observations(project.db)) == 1
    assert report.engineering_complete is True
    assert report.provider_outcomes == {}


def test_materialization_adapter_dedupes_committed_outcomes(tmp_path):
    """Duplicate durable events do not produce duplicate canonical observations.

    Driven directly through the adapter with a *replayed* committed outcome, so a
    duplicate delivery (the same durable event routed twice) can never double-store
    the evidence.
    """
    project = project_deepseek_pilot(tmp_path)
    scan_page = project.mapping["scan-c.pdf"]
    obs = ValidatedObservation(
        observation_type="technical_note",
        text_seen="Allar viddir i mm.",
        evidence_text="a general dimension note",
        validation_status=VALID_OK,
    )
    task = SimpleNamespace(
        page_uid=scan_page, provider="scripted_fixture", model="v2-dev-mock-v1",
        prompt_version="1.0.0", response_schema_version="1.0.0",
        request_fingerprint="req-fingerprint", region_key="region-key",
        origin="native_evidence_incomplete", question_id="q",
        task_kind="page_overview", region_read_prompt_version="1.0.0",
    )
    outcome = SimpleNamespace(
        status=OUTCOME_DISPATCHED, task=task, observations=(obs,)
    )
    first = materialize_provider_outcomes(
        project.db, project.run_id, outcomes=(outcome,)
    )
    second = materialize_provider_outcomes(
        project.db, project.run_id, outcomes=(outcome,)
    )
    assert first.inserted == 1 and first.deduplicated == 0
    assert second.inserted == 0 and second.deduplicated == 1
    assert len(_observations(project.db)) == 1


def test_restart_reconstructs_the_same_evidence_and_coverage(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    first = _run(project, TRUSTED_NOTE)
    assert first.engineering_complete is True

    # A genuine restart: copy the SQLite file and open it with a fresh connection.
    project.db.close()
    restarted_dir = tmp_path / "restart"
    restarted_dir.mkdir()
    clone = restarted_dir / "bim_review.sqlite3"
    shutil.copy2(project.db.db_path, clone)
    db = Database(clone)
    db.init_schema()
    try:
        assert len(_observations(db)) == 1
        collection = build_collection_model(
            db, project.run_id,
            visual_run_id=materialized_visual_run_id(project.run_id),
        )
        plan = plan_specialist_work(db, project.run_id, collection=collection)
        index = collection.evidence_index()
        availability = resolve_requirements(plan.requirements, index)
        assert all(a.satisfied for a in availability), availability
    finally:
        db.close()


def test_changed_source_fingerprint_fails_closed(tmp_path):
    """A changed *source* fails closed; derived-evidence enrichment does not.

    The durable run identity is source-bound, so persisting the same run against a
    different source fingerprint is refused (never silently re-planned), while
    re-persisting against the unchanged source is an idempotent no-op.
    """
    from bim_engine.orchestrator import build_evidence_snapshot
    from bim_engine.v2_dev_runtime import plan_dev_durable
    from bim_engine.v2_durable import V2DurableRun

    project = project_deepseek_pilot(tmp_path)
    _run(project, TRUSTED_NOTE)  # establishes the durable run identity

    vrid = materialized_visual_run_id(project.run_id)
    collection = build_collection_model(project.db, project.run_id, visual_run_id=vrid)
    snapshot = build_evidence_snapshot(project.db, project.run_id, collection=collection)
    plan = plan_specialist_work(project.db, project.run_id, collection=collection)
    durable = V2DurableRun(project.db, project.run_id)

    # Materialized (derived) evidence does not change the source identity: the same
    # snapshot is accepted idempotently.
    assert plan_dev_durable(durable, plan, snapshot) == 0

    class _ChangedSource:
        # The same projection schema, but a different page source fingerprint.
        snapshot_version = snapshot.snapshot_version
        page_source_fingerprints = (("page", "0" * 64),)

    with pytest.raises(V2DurableError):
        plan_dev_durable(durable, plan, _ChangedSource())


# ---------------------------------------------------------------------------
# 4. One observation supports more than one compatible requirement
# ---------------------------------------------------------------------------


def test_one_observation_supports_multiple_compatible_requirements(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    _run(project, TRUSTED_NOTE)
    collection = build_collection_model(
        project.db, project.run_id,
        visual_run_id=materialized_visual_run_id(project.run_id),
    )
    plan = plan_specialist_work(project.db, project.run_id, collection=collection)
    index = collection.evidence_index()
    availability = resolve_requirements(plan.requirements, index)
    shared = shared_evidence_use(plan.requirements, availability)
    # The materialized observation is consumed by more than one requirement without
    # any re-perception.
    assert any(
        s.evidence_kind == "visual_observation"
        and s.reuse_count >= 1
        and s.avoids_duplicate_perception
        for s in shared
    ), shared


# ---------------------------------------------------------------------------
# 5. Adversarial-review regressions (found during independent review)
# ---------------------------------------------------------------------------


def test_evidence_validation_alternative_requires_a_supported_level(tmp_path):
    """The `any_of` disjunction may not be satisfied by a *weak* model reading.

    A trusted model observation (``ai_supported_candidate``) satisfies the
    evidence-validation prerequisite; downgrading the same envelope to
    ``uncertain_observation`` must not.
    """
    project = project_deepseek_pilot(tmp_path)
    _run(project, TRUSTED_NOTE)
    vrid = materialized_visual_run_id(project.run_id)
    collection = build_collection_model(project.db, project.run_id, visual_run_id=vrid)
    plan = plan_specialist_work(project.db, project.run_id, collection=collection)
    scan_page = project.mapping["scan-c.pdf"]
    val_req = next(
        r for r in plan.requirements
        if r.skill_id == "evidence_finding_validation" and r.page_uid == scan_page
    )
    index = dict(collection.evidence_index())

    before = {a.requirement_id: a for a in resolve_requirements(plan.requirements, index)}
    assert before[val_req.requirement_id].satisfied is True

    obs_env = next(
        e for e in index.values() if e.evidence_kind == "visual_observation"
    )
    index[obs_env.identity_key] = dataclasses.replace(
        obs_env, evidence_level=EVID_UNCERTAIN_OBSERVATION
    )
    after = {a.requirement_id: a for a in resolve_requirements(plan.requirements, index)}
    assert after[val_req.requirement_id].satisfied is False


def test_reopen_deferred_requeues_only_deferred_requirements(tmp_path):
    """`reopen_deferred` re-queues only `deferred` rows, and is idempotent."""
    from bim_engine.v2_durable import STATE_DEFERRED, STATE_PENDING, V2DurableRun

    project = project_deepseek_pilot(tmp_path)
    _run(project, SHORT_LABEL)  # the weak read leaves the gap requirement deferred
    durable = V2DurableRun(project.db, project.run_id)

    deferred = project.db.conn.execute(
        "SELECT requirement_id FROM v2_requirement_results WHERE status = ?",
        (STATE_DEFERRED,),
    ).fetchone()
    assert deferred is not None, "expected a deferred requirement"
    key = deferred["requirement_id"]

    assert durable.reopen_deferred([key]) == 1
    assert project.db.conn.execute(
        "SELECT status FROM v2_requirement_results WHERE requirement_id = ?", (key,)
    ).fetchone()["status"] == STATE_PENDING
    assert durable.reopen_deferred([key]) == 0  # no longer deferred

    done = project.db.conn.execute(
        "SELECT requirement_id FROM v2_requirement_results WHERE status = 'completed'"
    ).fetchone()
    if done is not None:
        assert durable.reopen_deferred([done["requirement_id"]]) == 0


def test_report_separates_dispatch_from_remaining_follow_ups(tmp_path):
    """The report never conflates the pass's dispatch decision with the enriched
    remainder (both are reported, honestly distinct)."""
    project = project_deepseek_pilot(tmp_path)
    report = _run(project, SHORT_LABEL)
    assert report.necessary_follow_ups == 1  # the pass dispatched one region
    assert report.remaining_necessary_follow_ups == 0  # none remain after enrichment
    assert report.engineering_complete is False  # ...but coverage is honestly open


def test_native_dimension_alternative_keeps_its_permissive_bar():
    """The per-kind level bar tightens only the model alternative.

    The native-dimension alternative must keep the permissive bar it has always
    had as a prerequisite kind (no level restriction), so an *uncertain* native
    dimension is not newly excluded.
    """
    from bim_engine.evidence_envelope import (
        EVK_NATIVE_DIMENSION,
        EVK_VISUAL_OBSERVATION,
    )
    from bim_engine.specialist_planning import (
        SKILL_ANY_OF_EVIDENCE_LEVELS,
        SKILL_EVIDENCE_VALIDATION,
    )

    bars = SKILL_ANY_OF_EVIDENCE_LEVELS[SKILL_EVIDENCE_VALIDATION]
    assert EVK_NATIVE_DIMENSION not in bars  # absent => permissive (unchanged)
    assert bars[EVK_VISUAL_OBSERVATION] == (
        EVID_VERIFIED_FACT,
        EVID_AI_SUPPORTED_CANDIDATE,
    )


def test_dev_plan_digest_is_sensitive_to_a_skill_version_bump(monkeypatch):
    """A skill-version change must change the durable run identity (fail closed)."""
    from bim_engine import v2_dev_runtime as rt

    baseline = rt.dev_plan_digest("run-x")
    assert rt.dev_plan_digest("run-x") == baseline  # deterministic

    real = rt.skill_version_fingerprint

    def bumped() -> str:
        import bim_engine.index_store as ids

        return ids.stable_hash("v2-skill-versions", "bumped-skill=9.9.9")

    monkeypatch.setattr(rt, "skill_version_fingerprint", bumped)
    assert rt.dev_plan_digest("run-x") != baseline
    monkeypatch.setattr(rt, "skill_version_fingerprint", real)
    assert rt.dev_plan_digest("run-x") == baseline
