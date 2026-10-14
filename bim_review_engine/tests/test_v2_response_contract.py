"""V2 region-read response contract — offline regressions for the live-pilot fix.

The first live DeepSeek synthetic pilot returned HTTP 200 with
``finish_reason=stop`` but every observation lacked ``text_seen``/``evidence_text``,
so all readings were ``unusable_response``. Root cause (proven offline here):

* the V2 dispatch request carried **no output schema and no evidence contract**
  (``build_provider_task`` sent an ad-hoc one-line prompt), while the shared,
  versioned discovery schema names the mandatory fields; and
* the V2 dispatch supplied a **bare** ``ValidationContext`` (no render, no render
  regime, no native source text), so even a schema-conformant reading could not be
  coordinate-mapped.

These tests reproduce the failure and prove the corrections:

* the request now carries the exact schema and evidence fields;
* the observed failure shape is (still) rejected — validation quality is not
  sacrificed;
* a coordinate-bound, non-fragment visual read is admitted as a localized
  AI-supported candidate and committed;
* a **short label** read from the whole-page orientation image is honestly
  quarantined (never trusted) — the engine does not manufacture trust;
* hallucinated, out-of-bounds, unreadable and malformed outputs are rejected or
  quarantined;
* an admitted observation is consumable by the canonical evidence model and closes
  a genuine readability gap, while a quarantined one does not.

Every test is offline: it uses the deterministic instrumented mock and the real
synthetic PDF fixtures (no network, no live provider).
"""

from __future__ import annotations

import json
import tempfile

from bim_engine.constants import (
    EVID_AI_SUPPORTED_CANDIDATE,
    EVID_UNSUPPORTED,
    OBS_EVIDENCE_LOCALIZED,
    OBS_EVIDENCE_QUARANTINED,
    PROMPT_VERSION,
    PROVIDER_DEEPSEEK,
    SCHEMA_VERSION,
    VALID_APPROXIMATE,
    VALID_OK,
    VALID_OVERVIEW_ONLY_SMALL_TEXT,
    VALID_QUARANTINED,
    VALID_REJECTED,
    VISUAL_SCHEMA_VERSION,
)
from bim_engine.drawing_model import build_collection_model, _obs_envelope_level
from bim_engine.evidence_envelope import PRODUCER_MODEL
from bim_engine.orchestration import resolve_requirements
from bim_engine.orchestrator import orchestrate
from bim_engine.specialist_planning import derive_evidence_gap_requirements
from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    InstrumentedMockProvider,
    run_v2_dev_analysis,
)
from bim_engine.v2_provider_boundary import (
    V2_REGION_READ_PROMPT_VERSION,
    plan_provider_dispatch,
)
from bim_engine.v2_provider_integration import build_provider_task
from bim_engine.vision import VisionConfig
from bim_engine.visual_schema import ValidationContext, ValidatedObservation
from bim_engine.visual_store import VisualStore
from tests._v2_pilot_fixture import project_deepseek_pilot

DEV = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: tempfile.gettempdir()}

# The shape the first live pilot actually produced: an ``observations`` array whose
# objects used plausible but non-contracted keys (type/value/location/description)
# and therefore carried neither ``text_seen`` nor ``evidence_text``.
OBSERVED_FAILURE_SHAPE = {
    "sheet_summary": {"readable_text_notes": ["scanned sheet"]},
    "observations": [
        {"type": "dimension", "value": "9500", "location": "grid A-B",
         "description": "horizontal dimension under gridline A-B"},
    ],
}

VALID_LOCALIZED = {
    "observations": [
        {
            "observation_type": "dimension",
            "view_label": "GRUNNMYND",
            "text_seen": "9500",
            "image_x": 300,
            "image_y": 700,
            "evidence_text": "9500 (mm) printed beneath grid line A of span A-B",
            "confidence": "high",
            "requires_further_inspection": False,
        }
    ]
}


def _provider(body) -> InstrumentedMockProvider:
    payload = body if isinstance(body, str) else json.dumps(body)
    return InstrumentedMockProvider(
        responses={"native_evidence_incomplete": payload}
    )


def _run(project, provider, **kwargs):
    return run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=provider, env=DEV,
        **kwargs,
    )


def _intent(project):
    execution = orchestrate(project.db, project.run_id)
    config = VisionConfig(
        provider=PROVIDER_DEEPSEEK, model="deepseek-flash", authorized=True,
        thinking=False, max_output_tokens=4096,
    )
    plans = plan_provider_dispatch(execution, config).plans
    assert plans, "fixture must justify a necessary visual read"
    return execution, plans[0]


def _committed_provider_payload(db):
    rows = db.conn.execute(
        "SELECT status, result_json FROM v2_requirement_results "
        "WHERE skill_id = 'provider_visual_read' AND status = 'completed'"
    ).fetchall()
    assert len(rows) == 1, f"expected one committed provider read, got {len(rows)}"
    return json.loads(rows[0]["result_json"] or "{}")


# ---------------------------------------------------------------------------
# 1. The request contract
# ---------------------------------------------------------------------------


def test_region_read_prompt_carries_the_schema_and_evidence_fields(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    _execution, intent = _intent(project)
    page_uid = project.mapping["scan-c.pdf"]
    task = build_provider_task(intent, page_uid=page_uid)

    # The exact evidence fields and the required output-schema key are present in
    # the *task* prompt (the field names appear only in the schema, not in the
    # shared system prompt, so this is a non-vacuous check of the request contract).
    for token in ("text_seen", "evidence_text", "observations"):
        assert token in task.user_prompt, token
    # The exact region, page and unresolved question are named.
    assert intent.region_key in task.user_prompt
    assert page_uid in task.user_prompt
    assert intent.question_id in task.user_prompt
    # The request identity records the versioned region-read contract.
    assert task.region_read_prompt_version == V2_REGION_READ_PROMPT_VERSION
    assert task.request_fingerprint


def test_region_read_request_contract_version_is_part_of_identity(tmp_path):
    """A contract bump must change the request fingerprint (no stale reuse)."""
    project = project_deepseek_pilot(tmp_path)
    _execution, intent = _intent(project)

    import bim_engine.v2_provider_boundary as boundary

    original = boundary.V2_REGION_READ_PROMPT_VERSION
    try:
        boundary.V2_REGION_READ_PROMPT_VERSION = original + "-changed"
        # Re-plan under the changed contract: the identity must differ.
        execution = orchestrate(project.db, project.run_id)
        config = VisionConfig(provider=PROVIDER_DEEPSEEK, model="deepseek-flash",
                              authorized=True, thinking=False, max_output_tokens=4096)
        changed = plan_provider_dispatch(execution, config).plans[0]
    finally:
        boundary.V2_REGION_READ_PROMPT_VERSION = original
    assert changed.request_fingerprint != intent.request_fingerprint


# ---------------------------------------------------------------------------
# 2. The observed failure is (still) rejected — quality is not sacrificed
# ---------------------------------------------------------------------------


def test_uncontracted_field_names_reproduce_the_pilot_failure(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    report = _run(project, _provider(OBSERVED_FAILURE_SHAPE))
    # The model's readings are discarded exactly as in the live pilot...
    assert report.provider_outcomes.get("unusable_response") == 1
    assert report.provider_requests == 0
    # ...the scanned sheet stays an explicit, unresolved gap...
    assert report.engineering_complete is False
    assert report.partial_coverage is True
    assert any(q["origin"] == "native_evidence_incomplete"
               for q in report.open_questions)
    # ...and nothing is committed as a resolved provider result.
    rows = project.db.conn.execute(
        "SELECT COUNT(*) c FROM v2_requirement_results "
        "WHERE skill_id = 'provider_visual_read' AND status = 'completed'"
    ).fetchone()
    assert rows["c"] == 0


def test_empty_observations_is_unusable(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    report = _run(project, _provider({"observations": []}))
    assert report.provider_outcomes.get("unusable_response") == 1
    assert report.partial_coverage is True


def test_malformed_json_is_malformed_not_committed(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    report = _run(project, _provider("this is not json at all"))
    assert report.provider_outcomes.get("malformed_response") == 1
    assert report.partial_coverage is True


# ---------------------------------------------------------------------------
# 3. Valid localized visual evidence is admitted, bound and committed
# ---------------------------------------------------------------------------


def test_short_label_from_a_whole_page_read_is_quarantined_not_trusted(tmp_path):
    """A schema-valid dimension read is admitted as an observation, but a *short*
    label (a bare ``9500``) read from a whole-page image is **not** trusted: the
    whole page is an orientation image, and the shipped validator only trusts a
    short label from a genuinely localized crop."""
    project = project_deepseek_pilot(tmp_path)
    report = _run(project, _provider(VALID_LOCALIZED))
    assert report.provider_outcomes.get("dispatched") == 1
    assert report.provider_requests == 1

    payload = _committed_provider_payload(project.db)
    assert payload["status"] == "dispatched"
    obs = payload["observations"][0]
    assert obs["text_seen"] == "9500"
    assert obs["validation_status"] == VALID_OVERVIEW_ONLY_SMALL_TEXT
    structured = obs["comparison"]["structured"]
    assert structured["render_kind"] == "page_overview"
    assert structured["evidence_level"] == OBS_EVIDENCE_QUARANTINED
    # Versioned provenance is committed.
    assert payload["provenance"]["region_read_prompt_version"] == (
        V2_REGION_READ_PROMPT_VERSION
    )
    assert payload["provenance"]["prompt_version"] == PROMPT_VERSION
    assert payload["provenance"]["response_schema_version"] == VISUAL_SCHEMA_VERSION
    # Coverage is never inflated: the scanned sheet stays a real, open gap.
    assert report.engineering_complete is False
    assert report.partial_coverage is True


def test_localized_text_read_is_admitted_as_a_trusted_candidate(tmp_path):
    """A non-fragment read (a note/legend), bound to a source coordinate, is a
    genuine localized visual contribution and is admitted as ``validated`` /
    ``evidence_localized`` with ``recognition_basis=visual``."""
    body = {
        "observations": [
            {
                "observation_type": "technical_note",
                "text_seen": "Allar viddir i mm nema annad se tekid fram.",
                "image_x": 300, "image_y": 700,
                "evidence_text": "general dimension note printed at the sheet edge",
                "confidence": "high",
            }
        ]
    }
    project = project_deepseek_pilot(tmp_path)
    _run(project, _provider(body))
    obs = _committed_provider_payload(project.db)["observations"][0]
    # A coordinate bound through the provider-normalized image is approximate, not
    # exact; either trusted status is a genuine localized read.
    assert obs["validation_status"] in (VALID_OK, VALID_APPROXIMATE)
    structured = obs["comparison"]["structured"]
    assert structured["recognition_basis"] == "visual"
    assert structured["evidence_level"] == OBS_EVIDENCE_LOCALIZED
    # The model's provider-normalized pixel (scale 0.779 on this page) is mapped to
    # a source location inside the 1191x842 pt page frame.
    assert obs["pdf_x"] is not None and obs["pdf_y"] is not None
    assert 0.0 <= obs["pdf_x"] <= 1191.0 and 0.0 <= obs["pdf_y"] <= 842.0
    # The canonical projection consumes it as an AI-supported candidate.
    assert _obs_envelope_level(
        PRODUCER_MODEL, obs["validation_status"], OBS_EVIDENCE_LOCALIZED, False
    ) == EVID_AI_SUPPORTED_CANDIDATE


def test_observation_with_only_evidence_text_is_admitted(tmp_path):
    body = {
        "observations": [
            {"observation_type": "technical_note",
             "evidence_text": "a scanned dimension is printed under grid line A"}
        ]
    }
    project = project_deepseek_pilot(tmp_path)
    report = _run(project, _provider(body))
    assert report.provider_outcomes.get("dispatched") == 1


def test_repeat_pass_does_not_redispatch_an_already_canonical_region(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    first = _run(project, _provider(VALID_LOCALIZED))
    assert first.provider_outcomes.get("dispatched") == 1

    # Phase 8: the (quarantined) read is canonical evidence, so the whole-page
    # region is already investigated and no equivalent read is re-ordered.
    second_provider = _provider(VALID_LOCALIZED)
    second = _run(project, second_provider)
    assert second.provider_outcomes == {}
    assert second.live_requests == 0
    assert second_provider.telemetry["calls"] == 0


# ---------------------------------------------------------------------------
# 4. Unusable / hallucinated / ambiguous evidence is rejected or quarantined
# ---------------------------------------------------------------------------


def test_out_of_bounds_coordinates_are_not_trusted(tmp_path):
    body = {
        "observations": [
            {"observation_type": "dimension", "text_seen": "9500",
             "image_x": 99999, "image_y": 700, "evidence_text": "out of bounds"}
        ]
    }
    project = project_deepseek_pilot(tmp_path)
    _run(project, _provider(body))
    obs = _committed_provider_payload(project.db)["observations"][0]
    assert obs["validation_status"] == VALID_REJECTED
    assert obs["comparison"]["structured"]["evidence_level"] == (
        OBS_EVIDENCE_QUARANTINED
    )


def test_multiple_observations_with_mixed_outcomes(tmp_path):
    body = {
        "observations": [
            {"observation_type": "technical_note",
             "text_seen": "Allar viddir i mm nema annad se tekid fram.",
             "image_x": 300, "image_y": 700, "evidence_text": "trusted text read"},
            {"observation_type": "dimension", "text_seen": "1111",
             "image_x": 99999, "image_y": 700, "evidence_text": "out of bounds"},
            {"observation_type": "technical_note"},  # neither field -> dropped
        ]
    }
    project = project_deepseek_pilot(tmp_path)
    report = _run(project, _provider(body))
    assert report.provider_outcomes.get("dispatched") == 1
    payload = _committed_provider_payload(project.db)
    statuses = {o["validation_status"] for o in payload["observations"]}
    assert statuses & {VALID_OK, VALID_APPROXIMATE}
    assert VALID_REJECTED in statuses
    # The observation with neither field is rejected at the first gate.
    assert any("unsupported/empty" in e for e in payload["errors"])


def test_fabricated_identifier_is_quarantined():
    """A drawing-number-shaped value claimed as read but absent from the page's
    native text and the manifest is quarantined, never a trusted target."""
    real = "77031-AR-902-30000-1-00-A41"
    bogus = "77031-AR-902-99999-1-00-A41"
    ctx = ValidationContext(
        page_uid="page-text",
        source_text=real,
        render_kind="region_discovery",
        manifest_identifiers={real.replace("-", "")},
    )
    from bim_engine.visual_schema import validate_discovery

    outcome = validate_discovery(
        {"observations": [{"observation_type": "cross_reference",
                           "text_seen": bogus, "target_identifier": bogus,
                           "evidence_text": "points to another sheet"}]},
        ctx,
    )
    assert outcome.observations[0].validation_status == VALID_QUARANTINED


# ---------------------------------------------------------------------------
# 5. Truncated output: retained but never resolved/committed
# ---------------------------------------------------------------------------


class _TruncatingMock(InstrumentedMockProvider):
    def analyze(self, request):
        response = super().analyze(request)
        response.finish_reason = "length"
        return response


def test_truncated_response_is_salvaged_but_not_resolved(tmp_path):
    body = (
        '{"observations":[{"observation_type":"visible_text","text_seen":"9500",'
        '"evidence_text":"9500 mm"},{"observation_type":"dim'
    )
    provider = _TruncatingMock(responses={"native_evidence_incomplete": body})
    project = project_deepseek_pilot(tmp_path)
    report = _run(project, provider)
    assert report.provider_outcomes.get("truncated_salvaged") == 1
    assert report.partial_coverage is True
    rows = project.db.conn.execute(
        "SELECT COUNT(*) c FROM v2_requirement_results WHERE skill_id = "
        "'provider_visual_read' AND status = 'completed'"
    ).fetchone()
    assert rows["c"] == 0


# ---------------------------------------------------------------------------
# 6. Canonical-evidence integration: only genuine evidence closes a gap
# ---------------------------------------------------------------------------


def _materialize_visual_observation(project, *, page_uid, trusted: bool):
    """Materialise one model observation into the canonical visual store.

    This exercises the *consumption* path (``visual_observations`` ->
    ``CollectionModel`` envelopes -> requirement resolution) that Engineering
    Skills use. It is not part of the V2 dev runtime (routing model evidence into
    canonical synthesis remains a documented boundary); it proves that a correctly
    admitted observation *can* be consumed and that a quarantined one cannot.
    """
    vrid = "v2-rc-vis"
    store = VisualStore(project.db)
    store.create_visual_run(
        vrid, project.run_id, "full_sheet", provider="deepseek",
        model="deepseek-flash", model_version="DeepSeek-V4.1-Flash",
        prompt_version=PROMPT_VERSION, response_schema_version=VISUAL_SCHEMA_VERSION,
        visual_rule_version="1.0.0", engine_version="v2", schema_version=SCHEMA_VERSION,
        visual_config={}, manifest_fingerprint=None, index_digest=None,
        detection_id=None, authorized=True, is_live=False, budget={},
        status="completed",
    )
    status = VALID_OK if trusted else VALID_QUARANTINED
    structured = {
        "render_kind": "region_discovery",
        "evidence_level": (
            OBS_EVIDENCE_LOCALIZED if trusted else OBS_EVIDENCE_QUARANTINED
        ),
        "native_text_corroborated": False,
        "recognition_basis": "visual" if trusted else "not_recognized",
        "verification_status": status,
    }
    obs = ValidatedObservation(
        observation_type="dimension",
        text_seen="9500",
        evidence_text="9500 (mm) under grid line A of span A-B",
        pdf_x=231.0, pdf_y=539.0,
        comparison={"structured": structured},
        validation_status=status,
    )
    obs.compute_fingerprint(page_uid)
    store.record_observation(
        vrid, project.run_id, task_id=None, render_id=None, page_uid=page_uid,
        source_identifier=project.mapping.get("scan-c.pdf"), obs=obs,
        provider="deepseek", model="deepseek-flash", prompt_version=PROMPT_VERSION,
        response_schema_version=VISUAL_SCHEMA_VERSION, input_fingerprint="v2-rc",
    )


def _gap_requirement_satisfaction(project):
    collection = build_collection_model(project.db, project.run_id)
    requirements = derive_evidence_gap_requirements(
        project.db, project.run_id, collection
    )
    assert requirements, "fixture must have a readability gap"
    index = {e.identity_key: e for e in collection.envelope_list()}
    availability = resolve_requirements(requirements, index)
    return availability


def test_trusted_observation_satisfies_the_gap_requirement(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    page = project.mapping["scan-c.pdf"]
    _materialize_visual_observation(project, page_uid=page, trusted=True)

    availability = _gap_requirement_satisfaction(project)
    assert availability and all(a.satisfied for a in availability)

    # The canonical projection classifies the admitted observation as an
    # AI-supported candidate (model producer, trusted localized status).
    assert _obs_envelope_level(
        PRODUCER_MODEL, VALID_OK, OBS_EVIDENCE_LOCALIZED, False
    ) == EVID_AI_SUPPORTED_CANDIDATE


def test_quarantined_observation_does_not_satisfy_the_gap_requirement(tmp_path):
    project = project_deepseek_pilot(tmp_path)
    page = project.mapping["scan-c.pdf"]
    _materialize_visual_observation(project, page_uid=page, trusted=False)

    availability = _gap_requirement_satisfaction(project)
    assert availability and not any(a.satisfied for a in availability)
    assert _obs_envelope_level(
        PRODUCER_MODEL, VALID_QUARANTINED, OBS_EVIDENCE_QUARANTINED, False
    ) == EVID_UNSUPPORTED


def test_fixture_scanned_sheet_is_genuinely_unreadable_natively(tmp_path):
    """Independent ground truth for the scanned sheet and the planted conflict.

    The two readable sheets carry the planted 7200/7500 conflict and the equivalent
    5400; the scanned sheet has no native text layer. The scanned sheet's *visual*
    ground truth (9500 under GRID A-B) is re-derived independently by regenerating
    the same source drawing the scanner rasterised, so the expectation does not
    depend on any model response.
    """
    import fitz

    from tests._pdf_fixture import drawing_pdf
    from tests._v2_pilot_fixture import AB, PID, ident

    project = project_deepseek_pilot(tmp_path)
    src = tmp_path / "deepseek_pilot" / "src"
    assert project.mapping.keys() == {"plan-a.pdf", "burd-b.pdf", "scan-c.pdf"}
    a = fitz.open(str(src / "plan-a.pdf"))[0].get_text("text")
    b = fitz.open(str(src / "burd-b.pdf"))[0].get_text("text")
    scan = fitz.open(str(src / "scan-c.pdf"))[0]
    assert "7200" in a and "5400" in a
    assert "7500" in b and "5400" in b
    assert scan.get_text("text").strip() == ""       # raster-only scan
    assert scan.get_images(full=True)                 # ...but it really has an image

    # Re-derive the rasterised ground truth independently: the builder that
    # ``scanned_from`` rendered writes the dimension value into the source text.
    source = tmp_path / "rederived-scan-source.pdf"
    drawing_pdf(source, number=ident("30200", discipline="VS"),
                dimensions=((AB, "9500"),))
    src_page = fitz.open(str(source))[0]
    assert "9500" in src_page.get_text("text")
    # The scan is a faithful full-page raster of that source (same page frame).
    assert (abs(scan.rect.width - src_page.rect.width) < 0.5
            and abs(scan.rect.height - src_page.rect.height) < 0.5)
    assert PID == "90071"
