"""Corrective action — content-aware provider reuse and follow-up necessity.

Regressions for the live failure modes the qualification measured:

* seven whole-page images were re-transmitted in Stage B although the identical
  image had already been read in Stage A (a new ``question_id`` alone justified a
  new paid call);
* the pending follow-up count grew from 20 to 41 because every weak short-label
  observation produced a mandatory inspection.

These tests exercise the real dispatch loop and the real necessity predicate; they
do not simulate a success by injecting a status string.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import fitz
import pytest

from bim_engine.constants import PROVIDER_DEEPSEEK
from bim_engine.specialist_planning import _weak_reading_is_engineering_relevant
from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    InstrumentedMockProvider,
    run_v2_dev_analysis,
)
from bim_engine.v2_provider_integration import (
    MAX_CONTENT_ATTEMPTS,
    OUTCOME_DISPATCHED,
    OUTCOME_REUSED_CONTENT,
    dispatch_provider_requests,
)
from bim_engine.vision import ImageInput
from bim_engine.vision import VisionConfig
from bim_engine.visual_rendering import render_page
from bim_engine.visual_schema import ValidationContext
from tests._v2_pilot_fixture import project_deepseek_pilot

DEV = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: tempfile.gettempdir()}


class _Proposal:
    def __init__(self, region_key, question_id, *, necessary=True,
                 origin="low_trust_observation"):
        self.region_key = region_key
        self.question_id = question_id
        self.necessary = necessary
        self.origin = origin


class _Execution:
    def __init__(self, questions, follow_up):
        self.questions = tuple(questions)
        self.follow_up = tuple(follow_up)
        self.snapshot_id = "snap"


class _Durable:
    """A lightweight in-memory stand-in for the durable ledger (dispatch contract)."""

    def __init__(self):
        self.results: dict[str, dict] = {}
        self.attempts: dict[str, dict] = {}

    def provider_result(self, fp):
        return self.results.get(fp)

    def provider_result_by_content(self, content_key):
        for payload in self.results.values():
            if str(payload.get("content_key") or "") == str(content_key or ""):
                return payload
        return None

    def provider_failed_attempts_by_content(self, content_key):
        return sum(
            1 for p in self.attempts.values()
            if str(p.get("content_key") or "") == str(content_key or "")
        )

    def commit_provider_result(self, fp, payload):
        self.results[fp] = dict(payload)
        return "fp"

    def record_provider_attempt(
        self, fp, payload, *, increment_attempts=True, attempt_class=None
    ):
        self.attempts[fp] = dict(payload)

    def abandon_provider_attempt(self, fp, *, reason):
        return False

    def provider_request_uncertain(self, fp):
        return False

    def begin_provider_attempt(self, fp, *, content_key=None, provider_live=None):
        return "started"


def _page_render(text="9500"):
    doc = fitz.open()
    page = doc.new_page(width=300.0, height=300.0)
    page.insert_text((40.0, 150.0), text, fontsize=12)
    return render_page(doc, 0, "PAGE", dpi=120.0, render_kind="page_overview")


def _page_image(render):
    return ImageInput(media_type="image/png", data=render.image_bytes,
                      label=render.render_kind, page_uid="PAGE")


def _vision():
    return VisionConfig(provider=PROVIDER_DEEPSEEK, model="deepseek-flash", authorized=True)


def _run_two_regions_same_page(render, provider, durable):
    execution = _Execution(
        questions=[
            {"question_id": "Q1", "status": "open", "page_uid": "PAGE"},
            {"question_id": "Q2", "status": "open", "page_uid": "PAGE"},
        ],
        follow_up=[_Proposal("R1", "Q1"), _Proposal("R2", "Q2")],
    )
    ctx = ValidationContext(page_uid="PAGE", render=render, render_kind="page_overview")
    body = json.dumps({"observations": [
        {"observation_type": "dimension", "text_seen": "9500",
         "image_x": 40, "image_y": 150, "evidence_text": "9500"}
    ]})
    provider.responses = {"low_trust_observation": body}
    return dispatch_provider_requests(
        execution, _vision(), provider=provider, durable=durable,
        contexts={"R1": ctx, "R2": ctx},
        images={"R1": (_page_image(render),), "R2": (_page_image(render),)},
        page_by_region={"R1": "PAGE", "R2": "PAGE"},
        source_digest="src",
    )


def test_second_question_on_the_same_page_content_is_not_retransmitted():
    """The live defect: a different question re-sent the identical page image."""
    render = _page_render()
    provider = InstrumentedMockProvider(responses={})
    durable = _Durable()
    report = _run_two_regions_same_page(render, provider, durable)
    assert len(provider.calls) == 1, "the identical page image is dispatched once"
    statuses = [o.status for o in report.outcomes]
    assert statuses.count(OUTCOME_DISPATCHED) == 1
    assert statuses.count(OUTCOME_REUSED_CONTENT) == 1
    assert report.reused_content == 1
    assert report.provider_requests == 1
    reused = next(o for o in report.outcomes if o.status == OUTCOME_REUSED_CONTENT)
    assert reused.observations


def test_distinct_region_content_is_never_conflated():
    """Two genuinely different page images must each be dispatched."""
    render_a = _page_render("9500")
    render_b = _page_render("5400")
    execution = _Execution(
        questions=[
            {"question_id": "Q1", "status": "open", "page_uid": "PAGE"},
            {"question_id": "Q2", "status": "open", "page_uid": "PAGE"},
        ],
        follow_up=[_Proposal("R1", "Q1"), _Proposal("R2", "Q2")],
    )
    provider = InstrumentedMockProvider(responses={"low_trust_observation": json.dumps(
        {"observations": [{"observation_type": "dimension", "text_seen": "9500",
                           "image_x": 40, "image_y": 150, "evidence_text": "9500"}]})})
    durable = _Durable()
    report = dispatch_provider_requests(
        execution, _vision(), provider=provider, durable=durable,
        contexts={
            "R1": ValidationContext(page_uid="PAGE", render=render_a,
                                    render_kind="page_overview"),
            "R2": ValidationContext(page_uid="PAGE", render=render_b,
                                    render_kind="page_overview"),
        },
        images={"R1": (_page_image(render_a),), "R2": (_page_image(render_b),)},
        page_by_region={"R1": "PAGE", "R2": "PAGE"},
        source_digest="src",
    )
    assert len(provider.calls) == 2
    assert report.reused_content == 0


def test_permanently_unreadable_content_is_not_retried_without_bound():
    from bim_engine.v2_provider_integration import _content_key, _geometry_for

    render = _page_render()
    provider = InstrumentedMockProvider(responses={
        "native_evidence_incomplete": json.dumps({"observations": []})})
    durable = _Durable()

    class _Intent:
        region_key = "R1"
        origin = "native_evidence_incomplete"
        question_id = "Q1"
        provider = PROVIDER_DEEPSEEK
        model = "deepseek-flash"

    ctx = ValidationContext(page_uid="PAGE", render=render, render_kind="page_overview")
    geom = _geometry_for(ctx, _Intent(), "PAGE")

    class _Task:
        provider = PROVIDER_DEEPSEEK
        model = "deepseek-flash"
        task_kind = "native_evidence_incomplete"

    ck = _content_key(geom, "follow_up_inspection", _Task())
    for i in range(MAX_CONTENT_ATTEMPTS):
        durable.attempts[f"f{i}"] = {"content_key": ck}
    execution = _Execution(
        questions=[{"question_id": "Q1", "status": "open", "page_uid": "PAGE"}],
        follow_up=[_Proposal("R1", "Q1", origin="native_evidence_incomplete")],
    )
    report = dispatch_provider_requests(
        execution, _vision(), provider=provider, durable=durable,
        contexts={"R1": ctx}, images={"R1": (_page_image(render),)},
        page_by_region={"R1": "PAGE"}, source_digest="src",
    )
    assert len(provider.calls) == 0, "an exhausted content identity is not retried"
    assert report.attempts_exhausted == 1


# ---------------------------------------------------------------------------
# Follow-up necessity: exploratory candidates vs mandatory requirements
# ---------------------------------------------------------------------------


class _Obs:
    def __init__(self, identity_key, text_seen=None, observation_type="visible_text",
                 unit=None, target_identifier=None):
        self.identity_key = identity_key
        self.text_seen = text_seen
        self.observation_type = observation_type
        self.unit = unit
        self.target_identifier = target_identifier


class _Drawing:
    page_uid = "PAGE"

    def __init__(self, observations):
        self.observations = observations


class _Collection:
    def __init__(self, observations):
        self.drawings = [_Drawing(observations)]


@pytest.mark.parametrize(
    "obs, expected",
    [
        (_Obs("k", "A"), False),
        (_Obs("k", "1"), False),
        (_Obs("k", "B", observation_type="view_identifier"), False),
        (_Obs("k", "9500"), True),
        (_Obs("k", "5400", unit="mm"), True),
        (_Obs("k", "note", observation_type="technical_note"), True),
        (_Obs("k", "1.5"), True),
    ],
)
def test_weak_reading_engineering_relevance(obs, expected):
    collection = _Collection([obs])
    question = {"page_uid": "PAGE", "subject_key": "k", "origin": "low_trust_observation"}
    assert _weak_reading_is_engineering_relevant(collection, question) is expected


def test_unknown_subject_defaults_to_relevant():
    """A genuine gap must never be silently suppressed by the relevance filter."""
    collection = _Collection([])
    question = {"page_uid": "PAGE", "subject_key": "missing",
                "origin": "low_trust_observation"}
    assert _weak_reading_is_engineering_relevant(collection, question) is True


def test_content_attempt_count_is_per_attempt_not_per_row(tmp_path):
    """The durable attempt counter must sum real attempts (review C-1).

    A single request fingerprint retried three times must report three attempts, so
    ``MAX_CONTENT_ATTEMPTS`` is a real per-content ceiling and a permanently
    unreadable region is not retried without bound.
    """
    import tempfile

    from bim_engine.v2_dev_runtime import (
        ENV_V2_DEV,
        ENV_V2_SYNTHETIC_ROOTS,
        run_v2_dev_analysis,
    )
    from bim_engine.v2_durable import V2DurableRun

    project = project_deepseek_pilot(tmp_path)
    # Register the durable run (and its plan digest) via the sanctioned entry point.
    run_v2_dev_analysis(
        project.db, project.config, project.run_id, env=DEV
    )
    durable = V2DurableRun(project.db, project.run_id)
    payload = {"content_key": "CK-review", "status": "unusable",
               "observations": [], "resolved_question": False}
    for _ in range(3):
        durable.record_provider_attempt("fp-same", payload)
    assert durable.provider_failed_attempts_by_content("CK-review") == 3
