"""V2 Phase 9 — observation evidence identity & reconciliation (finding A1).

Finding A1 (Phase 8 review §P.2#1): a more trustworthy *localized* read of the same
drawing element was silently discarded when an earlier quarantined whole-page read
shared its observation fingerprint.

The regression scenario is exact:

* a whole-page model read produces a quarantined ``9500`` observation;
* a later genuine localized inspection produces stronger evidence for the same text
  and coordinates;
* both share the same *legacy* claim fingerprint;
* ``INSERT OR IGNORE`` therefore discarded the later, stronger evidence.

These tests pin the corrected semantics:

* a genuinely *different* acquisition of the same claim coexists (never discarded);
* a mere validation-classification change of the *same* acquisition is idempotent
  and cannot increase authority;
* the weaker acquisition can never replace the stronger one;
* conflicting values are preserved and surfaced;
* a missing or source-mismatched acquisition fails closed;
* a claim on one page can never receive evidence from another page;
* a model observation never becomes a verified engineering fact.

All offline: synthetic fixtures + the deterministic adapter. No network.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from bim_engine.constants import (
    EVID_AI_SUPPORTED_CANDIDATE,
    EVID_UNSUPPORTED,
    VALID_OK,
    VALID_OVERVIEW_ONLY_SMALL_TEXT,
    VALID_REJECTED,
    VALID_SHORT_LABEL_SUPPORTED,
)
from bim_engine.drawing_model import build_collection_model
from bim_engine.v2_localized_inspection import LOCALIZED_RENDER_KIND
from bim_engine.v2_evidence_identity import (
    AUTHORITY_CANDIDATE,
    AUTHORITY_UNSUPPORTED,
    AcquisitionIdentity,
    acquisition_from,
    authority_rank,
    claim_key,
    evidence_fingerprint,
    reconcile,
    ObservationRecord,
)
from bim_engine.v2_evidence_materialization import (
    materialize_provider_outcomes,
    materialized_visual_run_id,
)
from bim_engine.v2_provider_integration import OUTCOME_DISPATCHED
from bim_engine.visual_schema import ValidatedObservation
from tests._v2_pilot_fixture import project_deepseek_pilot

CLAIM_TEXT = "9500"


def _obs(
    text: str = CLAIM_TEXT,
    *,
    x: float = 300.0,
    y: float = 700.0,
    status: str = VALID_OK,
    otype: str = "dimension",
) -> ValidatedObservation:
    return ValidatedObservation(
        observation_type=otype,
        text_seen=text,
        pdf_x=x,
        pdf_y=y,
        validation_status=status,
    )


def _task(page_uid: str, *, region_key: str, task_kind: str):
    return SimpleNamespace(
        page_uid=page_uid,
        provider="scripted_fixture",
        model="v2-dev-mock-v1",
        prompt_version="1.0.0",
        response_schema_version="1.0.0",
        request_fingerprint=f"req:{region_key}",
        region_key=region_key,
        origin="native_evidence_incomplete",
        question_id="q",
        task_kind=task_kind,
        region_read_prompt_version="2.0.0",
    )


def _outcome(task, obs, *, image_sha: str, render_kind: str, clip=None):
    return SimpleNamespace(
        status=OUTCOME_DISPATCHED,
        task=task,
        observations=(obs,),
        acquisition={
            "image_sha256": image_sha,
            "render_kind": render_kind,
            "clip": clip or [0.0, 0.0, 100.0, 100.0],
        },
    )


def _overview(page_uid, obs):
    return _outcome(
        _task(page_uid, region_key=f"{page_uid}:overview", task_kind="page_overview"),
        obs, image_sha="a" * 64, render_kind="page_overview",
    )


def _crop(page_uid, obs):
    return _outcome(
        _task(page_uid, region_key=f"{page_uid}:crop-9500", task_kind=LOCALIZED_RENDER_KIND),
        obs, image_sha="b" * 64, render_kind=LOCALIZED_RENDER_KIND,
        clip=[280.0, 680.0, 340.0, 720.0],
    )


# ---------------------------------------------------------------------------
# Pure identity semantics
# ---------------------------------------------------------------------------


def test_validation_status_is_not_part_of_the_identity():
    """A classification-only change must not fork the evidence identity."""
    acq = acquisition_from(
        source_content_fingerprint="src", page_uid="p", region_key="r",
        origin="o", task_kind="page_overview", render_kind="page_overview",
        image_sha256="i",
    )
    a = evidence_fingerprint(
        "p", observation_type="dimension", text_seen="9500",
        target_identifier=None, normalized_value=None, acquisition=acq,
    )
    b = evidence_fingerprint(
        "p", observation_type="dimension", text_seen="9500",
        target_identifier=None, normalized_value=None, acquisition=acq,
    )
    assert a == b  # status is not an input at all


def test_distinct_acquisition_yields_distinct_identity():
    base = dict(
        source_content_fingerprint="src", page_uid="p", origin="o",
        task_kind="t", render_kind="page_overview", image_sha256="i",
    )
    overview = acquisition_from(region_key="r1", **base)
    crop = acquisition_from(region_key="r2", **base)
    a = evidence_fingerprint(
        "p", observation_type="dimension", text_seen="9500",
        target_identifier=None, normalized_value=None, acquisition=overview,
    )
    b = evidence_fingerprint(
        "p", observation_type="dimension", text_seen="9500",
        target_identifier=None, normalized_value=None, acquisition=crop,
    )
    assert a != b


def test_claim_on_another_page_never_shares_identity():
    acq = acquisition_from(
        source_content_fingerprint="src", page_uid="pA", region_key="r",
        origin="o", task_kind="t", render_kind="page_overview", image_sha256="i",
    )
    a = evidence_fingerprint(
        "pA", observation_type="dimension", text_seen="9500",
        target_identifier=None, normalized_value=None, acquisition=acq,
    )
    b = evidence_fingerprint(
        "pB", observation_type="dimension", text_seen="9500",
        target_identifier=None, normalized_value=None, acquisition=acq,
    )
    assert a != b


def test_authority_rank_orders_model_readings():
    assert authority_rank(VALID_OK) == AUTHORITY_CANDIDATE
    assert authority_rank(VALID_SHORT_LABEL_SUPPORTED) == AUTHORITY_CANDIDATE
    assert authority_rank(VALID_OVERVIEW_ONLY_SMALL_TEXT) == AUTHORITY_UNSUPPORTED
    assert authority_rank(VALID_REJECTED) == AUTHORITY_UNSUPPORTED


def test_reconcile_selects_strongest_and_flags_upgrade():
    page = "p"
    claim = claim_key(page, observation_type="dimension", text_seen="9500",
                      target_identifier=None, normalized_value=None)
    weak = ObservationRecord(
        fingerprint="f-weak", claim_key=claim, subject_key="s",
        authority=AUTHORITY_UNSUPPORTED, validation_status=VALID_OVERVIEW_ONLY_SMALL_TEXT,
    )
    strong = ObservationRecord(
        fingerprint="f-strong", claim_key=claim, subject_key="s",
        authority=AUTHORITY_CANDIDATE, validation_status=VALID_SHORT_LABEL_SUPPORTED,
    )
    rec = reconcile([weak, strong])
    assert rec.decisions[0].selected_fingerprint == "f-strong"
    assert rec.decisions[0].superseded_fingerprints == ("f-weak",)
    assert rec.decisions[0].upgraded is True


def test_reconcile_reports_conflict_for_same_subject_different_value():
    page = "p"
    c1 = claim_key(page, observation_type="dimension", text_seen="7200",
                   target_identifier=None, normalized_value=None)
    c2 = claim_key(page, observation_type="dimension", text_seen="7500",
                   target_identifier=None, normalized_value=None)
    rec = reconcile([
        ObservationRecord("f1", c1, "s", AUTHORITY_CANDIDATE, VALID_OK),
        ObservationRecord("f2", c2, "s", AUTHORITY_CANDIDATE, VALID_OK),
    ])
    assert len(rec.conflicts) == 1
    assert set(rec.conflicts[0].claim_keys) == {c1, c2}


# ---------------------------------------------------------------------------
# Canonical materialization (the A1 failure scenario)
# ---------------------------------------------------------------------------


def test_stronger_localized_read_is_not_discarded(tmp_path):
    """The exact A1 failure: overview quarantine then trusted crop, same text/coords."""
    project = project_deepseek_pilot(tmp_path)
    page = project.mapping["scan-c.pdf"]

    quarantined = _obs(status=VALID_OVERVIEW_ONLY_SMALL_TEXT)
    trusted = _obs(status=VALID_SHORT_LABEL_SUPPORTED)
    # They share the *legacy* claim fingerprint (the collision that caused A1).
    assert quarantined.compute_fingerprint(page) == trusted.compute_fingerprint(page)

    first = materialize_provider_outcomes(
        project.db, project.run_id, outcomes=(_overview(page, quarantined),)
    )
    second = materialize_provider_outcomes(
        project.db, project.run_id, outcomes=(_crop(page, trusted),)
    )

    assert first.inserted == 1 and first.quarantined == 1
    assert second.inserted == 1, "a genuinely different acquisition must not be discarded"
    assert second.deduplicated == 0
    assert second.upgraded == 1 and second.superseded == 1

    # The canonical projection selects the stronger acquisition, and a model
    # reading never becomes a verified engineering fact.
    vrid = materialized_visual_run_id(project.run_id)
    collection = build_collection_model(project.db, project.run_id, visual_run_id=vrid)
    env = collection.evidence_index()
    obs_envelopes = [e for e in env.values() if e.page_uid == page]
    assert obs_envelopes, "the materialized observation must reach canonical evidence"
    assert any(e.evidence_level == EVID_AI_SUPPORTED_CANDIDATE for e in obs_envelopes)
    assert all(e.evidence_level != "verified_fact" for e in obs_envelopes)

    # Both acquisition rows are retained (the weaker is superseded, never deleted).
    rows = project.db.conn.execute(
        "SELECT COUNT(*) n FROM visual_observations WHERE visual_run_id = ?", (vrid,)
    ).fetchone()
    assert int(rows["n"]) == 2


def test_identical_acquisition_is_idempotent(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    page = project.mapping["scan-c.pdf"]
    outcome = _crop(page, _obs(status=VALID_SHORT_LABEL_SUPPORTED))

    first = materialize_provider_outcomes(project.db, project.run_id, outcomes=(outcome,))
    second = materialize_provider_outcomes(project.db, project.run_id, outcomes=(outcome,))
    assert first.inserted == 1
    assert second.inserted == 0 and second.deduplicated == 1


def test_status_change_on_same_acquisition_does_not_fork_or_upgrade(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    page = project.mapping["scan-c.pdf"]
    # Same acquisition (same region/image/kind), only the classification differs.
    weak = _crop(page, _obs(status=VALID_REJECTED))
    strong = _crop(page, _obs(status=VALID_SHORT_LABEL_SUPPORTED))

    materialize_provider_outcomes(project.db, project.run_id, outcomes=(weak,))
    second = materialize_provider_outcomes(project.db, project.run_id, outcomes=(strong,))
    assert second.inserted == 0 and second.deduplicated == 1
    assert second.upgraded == 0

    vrid = materialized_visual_run_id(project.run_id)
    rows = project.db.conn.execute(
        "SELECT validation_status FROM visual_observations WHERE visual_run_id = ?",
        (vrid,),
    ).fetchall()
    assert len(rows) == 1
    # Authority was NOT increased by a mere status-string change.
    assert rows[0]["validation_status"] == VALID_REJECTED


def test_weaker_acquisition_cannot_replace_stronger(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    page = project.mapping["scan-c.pdf"]
    trusted = _crop(page, _obs(status=VALID_SHORT_LABEL_SUPPORTED))
    weaker = _overview(page, _obs(status=VALID_REJECTED))

    materialize_provider_outcomes(project.db, project.run_id, outcomes=(trusted,))
    second = materialize_provider_outcomes(project.db, project.run_id, outcomes=(weaker,))
    assert second.inserted == 1  # retained, visible
    # The stronger acquisition remains the *selected* one; the weaker is superseded.
    assert second.superseded == 1

    vrid = materialized_visual_run_id(project.run_id)
    collection = build_collection_model(project.db, project.run_id, visual_run_id=vrid)
    levels = {
        e.evidence_level for e in collection.evidence_index().values()
        if e.page_uid == page
    }
    assert EVID_AI_SUPPORTED_CANDIDATE in levels
    assert levels != {EVID_UNSUPPORTED}


def test_conflicting_values_are_preserved_and_surfaced(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    page = project.mapping["scan-c.pdf"]
    # Same subject (same type + coordinates), different value, different acquisition.
    a = _crop(page, _obs("7200", status=VALID_OK))
    b = _outcome(
        _task(page, region_key=f"{page}:crop-7500", task_kind="localized_region"),
        _obs("7500", status=VALID_OK),
        image_sha="c" * 64, render_kind="localized_region", clip=[280.0, 680.0, 340.0, 720.0],
    )
    materialize_provider_outcomes(project.db, project.run_id, outcomes=(a,))
    second = materialize_provider_outcomes(project.db, project.run_id, outcomes=(b,))
    assert second.inserted == 1
    assert second.conflicts == 1

    vrid = materialized_visual_run_id(project.run_id)
    claims = {
        e.identity_key for e in build_collection_model(
            project.db, project.run_id, visual_run_id=vrid
        ).evidence_index().values() if e.page_uid == page
    }
    assert len(claims) == 2, "both conflicting values must remain visible"


def test_source_mismatch_fails_closed(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    page = project.mapping["scan-c.pdf"]
    outcome = _crop(page, _obs(status=VALID_SHORT_LABEL_SUPPORTED))
    report = materialize_provider_outcomes(
        project.db, project.run_id, outcomes=(outcome,),
        source_fingerprints={page: "deadbeef" * 8},
    )
    assert report.inserted == 0 and report.refused == 1
    vrid = materialized_visual_run_id(project.run_id)
    n = project.db.conn.execute(
        "SELECT COUNT(*) n FROM visual_observations WHERE visual_run_id = ?", (vrid,)
    ).fetchone()
    assert int(n["n"]) == 0


def test_missing_source_binding_fails_closed(tmp_path):
    """A page with no canonical source sha cannot be source-bound -> refuse."""
    project = project_deepseek_pilot(tmp_path)
    outcome = _crop("no-such-page", _obs(status=VALID_SHORT_LABEL_SUPPORTED))
    report = materialize_provider_outcomes(
        project.db, project.run_id, outcomes=(outcome,)
    )
    assert report.inserted == 0 and report.refused == 1


def test_model_observation_never_closes_a_claim_as_verified_fact(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    page = project.mapping["scan-c.pdf"]
    materialize_provider_outcomes(
        project.db, project.run_id,
        outcomes=(_crop(page, _obs(status=VALID_SHORT_LABEL_SUPPORTED)),),
    )
    vrid = materialized_visual_run_id(project.run_id)
    collection = build_collection_model(project.db, project.run_id, visual_run_id=vrid)
    for e in collection.evidence_index().values():
        if e.page_uid == page:
            assert e.evidence_level in (
                EVID_AI_SUPPORTED_CANDIDATE, "uncertain_observation", EVID_UNSUPPORTED
            )


def test_acquisition_identity_is_deterministic():
    kwargs = dict(
        source_content_fingerprint="s", page_uid="p", region_key="r", origin="o",
        task_kind="t", render_kind="page_overview", image_sha256="i",
        clip=[1.0, 2.0, 3.0, 4.0], provider="deepseek", model="m",
        prompt_version="1", response_schema_version="2",
        region_read_prompt_version="3",
    )
    a = acquisition_from(**kwargs)
    b = acquisition_from(**kwargs)
    assert isinstance(a, AcquisitionIdentity)
    assert a.digest() == b.digest()
    assert a.is_complete()


def test_localized_reading_outside_the_crop_is_refused(tmp_path):
    """A localized reading that maps outside the requested region is not trusted."""
    project = project_deepseek_pilot(tmp_path)
    page = project.mapping["scan-c.pdf"]
    # Observation at (300,700) but the crop clip is a far-away region.
    outcome = _outcome(
        _task(page, region_key=f"{page}:crop-far", task_kind=LOCALIZED_RENDER_KIND),
        _obs(status=VALID_SHORT_LABEL_SUPPORTED),
        image_sha="d" * 64, render_kind=LOCALIZED_RENDER_KIND,
        clip=[10.0, 10.0, 60.0, 60.0],
    )
    report = materialize_provider_outcomes(
        project.db, project.run_id, outcomes=(outcome,)
    )
    assert report.inserted == 0 and report.refused == 1


def test_localized_reading_inside_the_crop_is_accepted(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    page = project.mapping["scan-c.pdf"]
    outcome = _crop(page, _obs(status=VALID_SHORT_LABEL_SUPPORTED))
    report = materialize_provider_outcomes(
        project.db, project.run_id, outcomes=(outcome,)
    )
    assert report.inserted == 1 and report.refused == 0


def test_same_text_at_different_coordinates_do_not_collapse(tmp_path):
    """Two readings of the same text at DIFFERENT coordinates are different subjects."""
    project = project_deepseek_pilot(tmp_path)
    page = project.mapping["scan-c.pdf"]
    task = _task(page, region_key=f"{page}:crop-9500", task_kind=LOCALIZED_RENDER_KIND)
    outcome = SimpleNamespace(
        status=OUTCOME_DISPATCHED, task=task,
        observations=(
            _obs("9500", x=300.0, y=700.0, status=VALID_OK),
            _obs("9500", x=900.0, y=100.0, status=VALID_OK),
        ),
        acquisition={
            "image_sha256": "b" * 64, "render_kind": LOCALIZED_RENDER_KIND,
            "clip": [0.0, 0.0, 1191.0, 842.0],
        },
    )
    report = materialize_provider_outcomes(
        project.db, project.run_id, outcomes=(outcome,)
    )
    assert report.inserted == 2, "distinct subjects must not collapse into one identity"
    assert report.deduplicated == 0


def test_trusted_reading_does_not_suppress_a_different_subject_question(tmp_path):
    """A trusted read of the same text elsewhere must not suppress another subject."""
    project = project_deepseek_pilot(tmp_path)
    page = project.mapping["scan-c.pdf"]
    # Trusted reading at (300,700); a weak reading of the same text at (900,100).
    trusted = _crop(page, _obs("9500", x=300.0, y=700.0, status=VALID_SHORT_LABEL_SUPPORTED))
    weak = _outcome(
        _task(page, region_key=f"{page}:overview", task_kind="page_overview"),
        _obs("9500", x=900.0, y=100.0, status=VALID_OVERVIEW_ONLY_SMALL_TEXT),
        image_sha="a" * 64, render_kind="page_overview",
        clip=[0.0, 0.0, 1191.0, 842.0],
    )
    materialize_provider_outcomes(project.db, project.run_id, outcomes=(trusted,))
    materialize_provider_outcomes(project.db, project.run_id, outcomes=(weak,))

    vrid = materialized_visual_run_id(project.run_id)
    collection = build_collection_model(project.db, project.run_id, visual_run_id=vrid)
    origins = [
        getattr(q, "origin", None)
        for d in collection.drawings
        for q in getattr(d, "questions", ())
    ]
    assert "low_trust_observation" in origins, (
        "a genuinely unresolved different-subject reading must stay visible"
    )


def test_deterministic_provider_reading_is_refused(tmp_path):
    """A 'deterministic' provider identity must never yield a verified fact."""
    project = project_deepseek_pilot(tmp_path)
    page = project.mapping["scan-c.pdf"]
    task = _task(page, region_key=f"{page}:crop-9500", task_kind=LOCALIZED_RENDER_KIND)
    task.provider = "deterministic"
    outcome = _outcome(task, _obs(status=VALID_OK), image_sha="b" * 64,
                       render_kind=LOCALIZED_RENDER_KIND)
    report = materialize_provider_outcomes(
        project.db, project.run_id, outcomes=(outcome,)
    )
    assert report.inserted == 0


def test_normalized_value_is_order_independent():
    a = claim_key(
        "p", observation_type="dimension", text_seen="9500",
        target_identifier=None,
        normalized_value={"unit": "m", "value": 1.0, "family": "dim"},
    )
    b = claim_key(
        "p", observation_type="dimension", text_seen="9500",
        target_identifier=None,
        normalized_value={"family": "dim", "value": 1.0, "unit": "m"},
    )
    assert a == b


def test_supplied_fingerprint_without_a_stored_page_is_refused(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    outcome = _crop("no-such-page", _obs(status=VALID_SHORT_LABEL_SUPPORTED))
    report = materialize_provider_outcomes(
        project.db, project.run_id, outcomes=(outcome,),
        source_fingerprints={"no-such-page": "f" * 64},
    )
    assert report.inserted == 0 and report.refused >= 1
