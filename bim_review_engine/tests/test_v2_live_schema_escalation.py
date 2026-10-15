"""Live-shaped schema/escalation regression (offline; no provider call).

The context-aware live DeepSeek requalification at revision ``d2e3793`` read the
engineering content correctly (four of four dimensions, six of six grid labels,
accurate coordinates) but the *application* could not act on it. Two defects were
confirmed:

1. **Schema mismatch.** The model-facing response schema advertised
   ``target_identifier`` for an observation; the DIMENSION BINDING CONTRACT prose
   asked for ``element_identifier``; the parser/adapter read ``element_identifier``.
   The live model followed the machine-readable schema and put the grid span in
   ``target_identifier``, so the adapter saw no element (``element_not_a_grid_span``).
2. **Escalation suppression.** ``unverified_target_reference`` is not in
   ``VALID_UNTRUSTED``, so the overview reading of ``GRID A-B`` produced an *advisory*
   ``model_requested_followup`` instead of an inspection-eligible question; the
   localized-escalation planner (which accepted only ``low_trust_observation`` with a
   known coordinate) therefore never planned the GRID A-B context crop. The
   unrelated ``2600`` detail (classified ``overview_only_small_text``) was the only
   region escalated.

These tests reproduce the *actual observed field names and classifications* of the
last live experiment and prove the corrected behaviour end-to-end through the real
parser, coordinate contract, validator, canonical materializer, E-1 dimension
adapter, binding verifier, specialist planner and ``dimension_consistency``
comparison. They fail against the accepted revision and pass after the correction.
"""

from __future__ import annotations

import json
import tempfile

import pytest

from bim_engine.constants import VALID_UNVERIFIED_REF
from bim_engine.drawing_model import build_collection_model
from bim_engine.index_store import stable_hash
from bim_engine.skill_dimension import detect_default_unit, localized_dimension_observations
from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    InstrumentedMockProvider,
    run_v2_dev_analysis,
)
from tests._v2_binding_support import AB_LABELS, AB_VALUE_PT, norm
from tests._v2_realistic_fixture import (
    CONTROL_BAND,
    PLANTED_CONFLICT,
    project_realistic_conflict,
)

DEV = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: tempfile.gettempdir()}

#: The raster GRID B-C control value's intended source coordinate (the fixture's
#: drawn B-C dimension line midpoint).
BC_VALUE_PT = (536.0, 200.0)
#: Located bounding grid-axis bubbles (source coordinates) for GRID B-C.
BC_LABELS = (("B", (416.0, 99.0)), ("C", (656.0, 99.0)))
#: The unrelated local-detail value and its source coordinate in the fixture.
DETAIL_VALUE = "2600"
DETAIL_PT = (1023.0, 294.0)


def _crop_bbox(cx: float, cy: float):
    from tests._v2_realistic_fixture import H, W
    from bim_engine.v2_localized_inspection import (
        DIMENSION_CONTEXT_PT,
        plan_localized_region,
    )

    return plan_localized_region(
        "page", reason="low_trust_observation", centre_pt=(cx, cy),
        bounds=(0.0, 0.0, W, H), context_pt=DIMENSION_CONTEXT_PT,
    ).crop_bbox


def _source_region(prompt: str) -> str:
    for line in (prompt or "").splitlines():
        if line.startswith("Source region: "):
            return line[len("Source region: "):].strip()
    return ""


def _overview_item(value: str, pt, *, target_identifier: str | None) -> dict:
    from tests._v2_realistic_fixture import H, W

    x, y = norm(pt, (0.0, 0.0, W, H))
    item = {
        "observation_type": "dimension",
        "text_seen": value,
        "coordinate_space": "normalized",
        "x_norm": x, "y_norm": y,
        "property": "span_length",
        "unit": "mm",
        "evidence_text": value,
        "confidence": "high",
        "requires_further_inspection": True,
    }
    if target_identifier is not None:
        item["target_identifier"] = target_identifier
    return item


def _localized_items(
    value: str, element: str | None, value_pt, labels, *,
    report_labels: bool = True, declared_element: bool = True,
) -> list[dict]:
    """A localized crop reading positioned inside the crop the engine planned.

    ``declared_element=False`` reproduces the live field usage instead: the grid
    span is carried in ``target_identifier`` with no ``element_identifier``.
    """
    bbox = _crop_bbox(*value_pt)
    item = {
        "observation_type": "dimension",
        "text_seen": value,
        "coordinate_space": "normalized",
        "x_norm": 0.5, "y_norm": 0.5,
        "property": "span_length",
        "unit": "mm",
        "evidence_text": f"{value} printed on its grid dimension line",
        "confidence": "high",
    }
    if element:
        if declared_element:
            item["element_identifier"] = element
        else:
            item["target_identifier"] = element
    obs = [item]
    if report_labels:
        for tok, pdf in labels:
            x, y = norm(pdf, bbox)
            obs.append({
                "observation_type": "visible_text",
                "text_seen": tok,
                "coordinate_space": "normalized",
                "x_norm": x, "y_norm": y,
                "evidence_text": f"grid axis label {tok}",
                "confidence": "high",
            })
    return obs


def live_shaped_overview_responder(*, ab_value: str, include_bc: bool, include_detail: bool):
    def _respond(request):
        if not request.images:
            return json.dumps({"observations": []})
        obs = [_overview_item(ab_value, AB_VALUE_PT, target_identifier="GRID A-B")]
        if include_bc:
            obs.append(_overview_item(
                CONTROL_BAND["raster_value"], BC_VALUE_PT, target_identifier="GRID B-C",
            ))
        if include_detail:
            obs.append(_overview_item(DETAIL_VALUE, DETAIL_PT, target_identifier=None))
        return json.dumps({"observations": obs})

    return _respond


def _region_content(project) -> dict[str, str]:
    """Map each overview region key to the value the crop must read.

    The region key is the engine's own ``_region_key`` (``stable_hash("followup-region",
    page, subject)``); the subject is the overview observation's identity key. This
    lets the deterministic mock answer *per region* exactly like a real model would,
    without knowing anything about the fixture's ground truth.
    """
    col = build_collection_model(project.db, project.run_id)
    out: dict[str, str] = {}
    for drawing in col.drawings:
        for obs in drawing.observations:
            acq = obs.acquisition or {}
            if str(acq.get("render_kind") or "") == "region":
                continue
            target = str(obs.target_identifier or "")
            text = str(obs.text_seen or "")
            if target == "GRID A-B" or (target == "" and text in {"9700", "9400"}):
                kind = "ab"
            elif target == "GRID B-C" or (target == "" and text == "5000"):
                kind = "bc"
            elif text == DETAIL_VALUE:
                kind = "detail"
            else:
                continue
            out[stable_hash(
                "followup-region",
                str(drawing.page_uid).strip().casefold(),
                str(obs.identity_key).strip().casefold(),
            )] = kind
    return out


def crop_responder(
    region_content: dict[str, str], *,
    ab_value: str = PLANTED_CONFLICT["raster_value"],
    report_labels: bool = True, declared_element: bool = True,
):
    def _respond(request):
        if not request.images:
            return json.dumps({"observations": []})
        kind = region_content.get(_source_region(request.user_prompt or ""))
        if kind == "ab":
            obs = _localized_items(
                ab_value, "GRID A-B", AB_VALUE_PT, AB_LABELS,
                report_labels=report_labels, declared_element=declared_element,
            )
        elif kind == "bc":
            obs = _localized_items(
                CONTROL_BAND["raster_value"], "GRID B-C", BC_VALUE_PT, BC_LABELS,
                report_labels=report_labels, declared_element=declared_element,
            )
        elif kind == "detail":
            obs = _localized_items(
                DETAIL_VALUE, None, DETAIL_PT, (), report_labels=False,
            )
        else:  # pragma: no cover - defensive
            obs = []
        return json.dumps({"observations": obs})

    return _respond


def run_live_shaped(
    tmp_path, *,
    ab_value: str = PLANTED_CONFLICT["raster_value"],
    include_bc: bool = True,
    include_detail: bool = True,
    crop_reports_labels: bool = True,
    localized_declares_element: bool = True,
):
    """Overview (live shape) then localized crops; returns (project, reports, calls)."""
    project = project_realistic_conflict(tmp_path)
    overview = InstrumentedMockProvider(
        responses={},
        responder=live_shaped_overview_responder(
            ab_value=ab_value, include_bc=include_bc, include_detail=include_detail,
        ),
    )
    first = run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=overview, env=DEV,
        render=True, localized_escalation=False,
    )
    region_content = _region_content(project)
    crops = InstrumentedMockProvider(
        responses={},
        responder=crop_responder(
            region_content,
            ab_value=ab_value,
            report_labels=crop_reports_labels,
            declared_element=localized_declares_element,
        ),
    )
    second = run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=crops, env=DEV,
        render=True, localized_escalation=True,
    )
    return project, [first, second], [list(overview.calls), list(crops.calls)]


def _findings(report):
    return [f.to_dict() for f in report.findings]


# ---------------------------------------------------------------------------
# Failing-first: the live overview shape must still justify the GRID A-B crop
# ---------------------------------------------------------------------------


def test_live_shaped_overview_escalates_the_grid_ab_dimension(tmp_path):
    project, reports, calls = run_live_shaped(tmp_path)
    try:
        findings = _findings(reports[-1])
        conflicts = [f for f in findings if f["element"] == PLANTED_CONFLICT["element"]]
        assert conflicts, (
            "the live-shaped overview (target_identifier + unverified_target_reference) "
            "must still justify the GRID A-B crop; no discrepancy was detected"
        )
        finding = conflicts[0]
        assert set(finding["values"]) == {
            PLANTED_CONFLICT["native_value"], PLANTED_CONFLICT["raster_value"]
        }
        assert finding["severity"] == "inquiry"
        assert finding["evidence_class"] == "interpreted"
        assert finding["skill_ids"] == ["dimension_consistency"]
        # Only the planted discrepancy is emitted (the 2600 detail never binds).
        assert len(findings) == 1
        # Human verification remains outstanding; never a verified fact.
        assert reports[-1].engineering_complete is False
        kinds = [c.task_kind for c in calls[-1]]
        assert "low_trust_observation" in kinds, kinds
    finally:
        project.db.close()


def test_live_shaped_overview_reading_is_proposed_not_accepted(tmp_path):
    """The overview reading is a *proposal*: it stays unverified, never admitted."""
    project, reports, _calls = run_live_shaped(tmp_path)
    try:
        col = build_collection_model(project.db, project.run_id)
        raster = col.drawing(project.raster_page_uid)
        overview = [
            o for o in raster.observations
            if str((o.acquisition or {}).get("render_kind") or "") != "region"
        ]
        assert overview, "the overview reading must be materialized"
        assert any(o.validation_status == VALID_UNVERIFIED_REF for o in overview), (
            [o.validation_status for o in overview]
        )
        assert any(
            str(o.target_identifier or "") == PLANTED_CONFLICT["element"]
            for o in overview
        ), "the proposed grid span must be preserved as the observation target"
        # The overview reading itself never becomes comparison-ready (it is not a
        # localized crop): the crop is required before any binding is admitted.
        diag = reports[-1].pipeline_diagnostics
        ready = [r for r in diag["observations"] if r.get("comparison_ready")]
        assert ready, "the crop admits the binding"
        assert all(r["localized"] for r in ready), (
            "only a localized acquisition may be comparison-ready"
        )
        assert any(r.get("binding", {}).get("element") == "GRID A-B" for r in ready)
    finally:
        project.db.close()


def test_unrelated_detail_does_not_displace_the_engineering_question(tmp_path):
    project, reports, _calls = run_live_shaped(tmp_path)
    try:
        findings = _findings(reports[-1])
        # Non-vacuous: the A-B discrepancy fired …
        assert any(f["element"] == PLANTED_CONFLICT["element"] for f in findings)
        # … and the unrelated detail produced no finding of its own.
        assert all(f["element"] != DETAIL_VALUE for f in findings)
        assert all(DETAIL_VALUE not in f["values"] for f in findings)
        # Non-vacuous: the detail crop genuinely reached the adapter and was refused
        # there (it is not merely absent because it never became an observation).
        diag = reports[-1].pipeline_diagnostics
        detail_records = [
            r for r in diag["observations"]
            if r["page_uid"] == project.raster_page_uid
            and r.get("proposed_identifier") is None
            and r["reason"] == "element_not_a_grid_span"
        ]
        assert detail_records, "the unrelated detail must reach and be refused by the adapter"
    finally:
        project.db.close()


def test_matching_control_band_reaches_comparison_and_is_not_flagged(tmp_path):
    """A matching control must genuinely reach the comparison (non-vacuous)."""
    project, reports, _calls = run_live_shaped(tmp_path, ab_value="9400")
    try:
        assert _findings(reports[-1]) == []
        col = build_collection_model(project.db, project.run_id)
        drawing = col.drawing(project.raster_page_uid)
        admitted = localized_dimension_observations(
            drawing.observations, page_uid=project.raster_page_uid,
            source_identifier=(
                drawing.identity.full_identifier if drawing.identity else None
            ),
            page_source_sha256=drawing.source_file_sha256,
            default_unit=detect_default_unit(project.db, project.run_id),
        )
        elements = {d.element_identifier for d in admitted}
        assert "GRID A-B" in elements
        assert "GRID B-C" in elements, (
            "the matching control must be admitted and comparable, not rejected"
        )
        assert all(d.raw_value != DETAIL_VALUE for d in admitted)
        # Non-vacuous: the control pair genuinely participates in the real
        # deterministic comparison as an *equal* pair (not merely admitted).
        from bim_engine.cross_drawing import build_cross_drawing_graph
        from bim_engine.specialist_planning import build_shared_analysis

        graph = build_cross_drawing_graph(project.db, project.run_id)
        analysis = build_shared_analysis(
            col, connected_pairs=graph.resolved_page_pairs(),
            default_unit=detect_default_unit(project.db, project.run_id),
        )
        equal_elements = {a.element_identifier for a, _b in analysis.equal_pairs}
        assert "GRID B-C" in equal_elements, (
            "the B-C control must reach compare_dimension_pairs and compare equal"
        )
    finally:
        project.db.close()


# ---------------------------------------------------------------------------
# §6 case B — the actual live field usage (target_identifier, no element_id)
# ---------------------------------------------------------------------------


def test_live_field_usage_localized_target_identifier_is_not_auto_accepted(tmp_path):
    """The actual live field usage: the localized reading carries the span in
    ``target_identifier`` only.

    ``target_identifier`` means a cross-drawing *reference*, so such a reading is
    classified ``unverified_target_reference`` and is **not** accepted as an element
    binding on its own. The correct outcome is refusal (with the overview question
    still open for corroboration) — never automatic acceptance of the proposed
    relationship.
    """
    project, reports, _calls = run_live_shaped(
        tmp_path, localized_declares_element=False,
    )
    try:
        assert _findings(reports[-1]) == []
        diag = reports[-1].pipeline_diagnostics
        assert diag["counts"]["comparison_ready_admitted"] == 0
        assert diag["counts"]["model_observation_received"] >= 1
    finally:
        project.db.close()


def test_target_identifier_is_never_read_as_an_element():
    """``target_identifier`` (a cross-drawing reference) is never the measured element.

    There is deliberately no typed mapping: even for an otherwise-trusted reading,
    a grid span carried only in ``target_identifier`` is not an element binding. The
    adapter refuses it (``element_not_a_grid_span``) so a proposed reference can
    never masquerade as proven engineering fact.
    """
    from bim_engine.constants import VALID_SHORT_LABEL_SUPPORTED
    from bim_engine.skill_dimension import dimension_admission
    from bim_engine.v2_element_binding import ContextLabel

    labels = (
        ContextLabel("A", 176.0, 99.0, ("region", "r")),
        ContextLabel("B", 416.0, 99.0, ("region", "r")),
    )
    base = {
        "observation_type": "dimension",
        "validation_status": VALID_SHORT_LABEL_SUPPORTED,
        "text_seen": PLANTED_CONFLICT["raster_value"],
        "unit": "mm",
        "pdf_x": 296.0,
        "pdf_y": 200.0,
        "page_uid": "page-1",
        "acquisition": {
            "render_kind": "region",
            "source_content_fingerprint": "b" * 64,
            "region_key": "r",
            "crop_x0": 146.0, "crop_y0": 50.0, "crop_x1": 446.0, "crop_y1": 350.0,
        },
    }
    for target in ("GRID A-B", "GRID B-C", "90071-TC-902-20000-1-10-A41", "1:50"):
        refused = dimension_admission(
            dict(base, target_identifier=target),
            page_source_sha256="b" * 64, default_unit="mm", context_labels=labels,
        )
        assert refused.dimension is None, target
        assert refused.reason == "element_not_a_grid_span", target
    # The declared field (the only element field) is what is verified.
    admitted = dimension_admission(
        dict(base, element_identifier="GRID A-B"),
        page_source_sha256="b" * 64, default_unit="mm", context_labels=labels,
    )
    assert admitted.admitted and admitted.dimension.element_identifier == "GRID A-B"
    # A declared element with no located labels is refused (never bound alone).
    unsupported = dimension_admission(
        dict(base, element_identifier="GRID A-B"),
        page_source_sha256="b" * 64, default_unit="mm", context_labels=(),
    )
    assert unsupported.dimension is None and unsupported.reason == "binding_not_supported"


def test_adapter_fails_closed_for_source_mismatch_and_out_of_frame():
    """Source-mismatched and out-of-frame evidence are refused with a reason code."""
    from bim_engine.constants import VALID_SHORT_LABEL_SUPPORTED
    from bim_engine.skill_dimension import dimension_admission

    base = {
        "observation_type": "dimension",
        "validation_status": VALID_SHORT_LABEL_SUPPORTED,
        "text_seen": PLANTED_CONFLICT["raster_value"],
        "element_identifier": "GRID A-B",
        "unit": "mm",
        "pdf_x": 296.0,
        "pdf_y": 200.0,
        "page_uid": "page-1",
        "acquisition": {
            "render_kind": "region",
            "source_content_fingerprint": "b" * 64,
            "region_key": "r",
            "crop_x0": 146.0, "crop_y0": 50.0, "crop_x1": 446.0, "crop_y1": 350.0,
        },
    }
    mismatch = dimension_admission(
        dict(base), page_source_sha256="c" * 64, default_unit="mm", context_labels=(),
    )
    assert mismatch.dimension is None and mismatch.reason == "source_content_mismatch"
    outside = dict(base)
    outside["pdf_x"] = 99999.0
    out_of_frame = dimension_admission(
        outside, page_source_sha256="b" * 64, default_unit="mm", context_labels=(),
    )
    assert out_of_frame.dimension is None
    assert out_of_frame.reason == "coordinate_outside_crop"


def test_live_field_usage_without_labels_cannot_manufacture_a_dimension(tmp_path):
    project, reports, _calls = run_live_shaped(
        tmp_path, localized_declares_element=False, crop_reports_labels=False,
    )
    try:
        assert _findings(reports[-1]) == []
        diag = reports[-1].pipeline_diagnostics
        assert diag["counts"]["comparison_ready_admitted"] == 0
        # Non-vacuous: the live-field-usage reading is refused at the trust gate
        # (``reading_not_trusted``), independent of whether labels were reported —
        # so this test measures the *authority* refusal, not a missing binding.
        assert diag["counts"]["identifier_classified_unverified"] >= 1
        reasons = {r["reason"] for r in diag["observations"]}
        assert "reading_not_trusted" in reasons, reasons
    finally:
        project.db.close()


def test_declared_element_crop_reports_stages_and_authority(tmp_path):
    project, reports, _calls = run_live_shaped(tmp_path)
    try:
        diag = reports[-1].pipeline_diagnostics
        counts = diag["counts"]
        assert counts["comparison_ready_admitted"] >= 1
        assert counts["element_binding_established"] >= 1
        assert counts["engineering_finding_generated"] == 1
        assert counts["human_verification_required"] == 1
    finally:
        project.db.close()


def test_provider_disabled_replay_has_no_dispatch_and_equivalent_findings(tmp_path):
    project, reports, _calls = run_live_shaped(tmp_path)
    try:
        first = _findings(reports[-1])
        replay_mock = InstrumentedMockProvider(
            responses={}, responder=crop_responder(_region_content(project)),
        )
        replay = run_v2_dev_analysis(
            project.db, project.config, project.run_id, provider=replay_mock, env=DEV,
            render=True, localized_escalation=True,
        )
        assert len(replay_mock.calls) == 0, "a replay must dispatch nothing"
        assert _findings(replay) == first
        assert replay.provider_outcomes.get("dispatched", 0) == 0
    finally:
        project.db.close()


def test_inspection_task_identities_are_stable_and_recorded(tmp_path):
    """Exact inspection task identities before/after the correction are reportable."""
    project, reports, calls = run_live_shaped(tmp_path)
    try:
        first_pass_kinds = [c.task_kind for c in calls[0]]
        second_pass_kinds = [c.task_kind for c in calls[1]]
        assert "low_trust_observation" not in first_pass_kinds
        assert second_pass_kinds.count("low_trust_observation") == 3, (
            "A-B, B-C and the unrelated detail are each escalated exactly once "
            f"(one crop per region); got {second_pass_kinds}"
        )
        fingerprints = [c.request_fingerprint for c in calls[1]]
        assert len(fingerprints) == len(set(fingerprints)), "identities are unique"
        del reports
    finally:
        project.db.close()


def test_workload_is_bounded_and_redundant_reads_are_suppressed(tmp_path):
    """§7 — provider-work accounting: one overview, one crop per subject, no repeats."""
    project, reports, calls = run_live_shaped(tmp_path)
    try:
        # Pass 1 (overview only) + pass 2 (localized): one overview read and one crop
        # per justified engineering subject; no whole-page re-transmission.
        assert len(calls[0]) == 1, [c.task_kind for c in calls[0]]
        assert [c.task_kind for c in calls[0]] == ["native_evidence_incomplete"]
        assert len(calls[1]) == 3
        assert reports[-1].provider_outcomes.get("dispatched", 0) == 3
        assert reports[-1].provider_outcomes.get("reused_content", 0) == 0
        # A further localized pass dispatches nothing (all regions already read).
        again = InstrumentedMockProvider(
            responses={}, responder=crop_responder(_region_content(project)),
        )
        report = run_v2_dev_analysis(
            project.db, project.config, project.run_id, provider=again, env=DEV,
            render=True, localized_escalation=True,
        )
        assert len(again.calls) == 0
        assert report.provider_outcomes.get("dispatched", 0) == 0
        assert report.remaining_necessary_follow_ups == 0
    finally:
        project.db.close()


def test_diagnostics_record_proposal_and_necessity(tmp_path):
    """§8 — the diagnostics distinguish a correct-but-unverified reading."""
    project, reports, _calls = run_live_shaped(tmp_path)
    try:
        diag = reports[-1].pipeline_diagnostics
        assert diag["diagnostics_version"] == "2.1.0"
        for stage in (
            "model_value_recognized", "target_identifier_proposed",
            "identifier_classified_unverified", "engineering_inspection_necessary",
            "localized_crop_recorded",
        ):
            assert stage in diag["proposal_stages"]
            assert stage in diag["counts"]
        assert diag["counts"]["identifier_classified_unverified"] >= 1
        assert diag["inspection"]["localized_crops"] == 3
        # The "necessary" count is the *decided* necessity, not the raw low-trust
        # origin: the eligible subjects remain visible but no further crop is
        # justified once each region has been read.
        assert diag["inspection"]["inspection_eligible_subjects"] >= 1
        assert diag["counts"]["engineering_inspection_necessary"] == 0
        # The overview A-B reading is recorded as an unverified proposal.
        proposals = [
            r for r in diag["observations"]
            if r.get("proposed_identifier") == "GRID A-B" and r["identifier_unverified"]
        ]
        assert proposals, "the unverified overview proposal must be observable"
    finally:
        project.db.close()


# ---------------------------------------------------------------------------
# §2 — the rendered prompt, advertised schema, parser and adapter agree
# ---------------------------------------------------------------------------


def test_rendered_prompt_schema_and_parser_agree():
    from bim_engine.constants import PROMPT_VERSION, VISUAL_SCHEMA_VERSION
    from bim_engine.v2_provider_boundary import (
        V2_REGION_READ_PROMPT_VERSION,
        ProviderDispatchPlan,
    )
    from bim_engine.v2_provider_integration import region_read_user_prompt
    from bim_engine.v2_response_schema import schema_field_names

    intent = ProviderDispatchPlan(
        request_fingerprint="f", question_id="q", region_key="r",
        origin="low_trust_observation", provider="deepseek", model="m",
        prompt_version=PROMPT_VERSION, response_schema_version=VISUAL_SCHEMA_VERSION,
        thinking=None, reasoning_effort=None, max_output_tokens=100,
        authorized=False, dispatch_allowed=False,
    )
    prompt = region_read_user_prompt(intent, page_uid="page")
    # The advertised schema documents the fields the parser/adapter consume.
    fields = set(schema_field_names())
    assert {"element_identifier", "property", "unit", "target_identifier"} <= fields
    assert '"element_identifier"' in prompt
    assert '"target_identifier"' in prompt
    # The planted fixture's expected answer is not leaked into the rendered prompt.
    assert "GRID A-B" not in prompt


def test_new_requalification_manifest_is_current_proposed_and_unauthorized():
    from tools.v2_schema_escalation_manifest import MANIFEST_PATH, main

    assert main(["--check"]) == 0
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    assert manifest["status"] == "PROPOSED"
    assert "NONE" in manifest["authorization"]
    assert manifest["cumulative_external_attempt_accounting"]["this_manifest_attempts"] == 0
    wl = manifest["workload"]
    assert wl["max_external_requests"] >= wl["content_identities"]
    assert wl["measured_localized_crops"] == 3
    assert wl["max_external_requests"] == 2 * wl["content_identities"]
    fields = manifest["provider"]["advertised_observation_fields"]
    assert "element_identifier" in fields
    assert manifest["collection"]["per_file_fingerprint"]
    assert set(manifest["fingerprints"]) >= {
        "per_file_fingerprint", "collection_fingerprint", "source_snapshot_id",
        "authorization_gate_checks",
    }


def test_necessity_predicate_ignores_the_model_flag_and_non_engineering_reading():
    """A model transport flag alone must never manufacture a mandatory inspection."""
    from types import SimpleNamespace

    from bim_engine.drawing_model import engineering_reading_requires_localized_inspection

    # A non-engineering fragment with the model's flag set is not an engineering
    # measurement: it stays advisory (recorded, not a paid crop).
    fragment = SimpleNamespace(
        observation_type="cross_reference", unit=None,
        text_seen="77031-TC-902-20000-1-10-A41", pdf_x=1.0, pdf_y=2.0,
        requires_further_inspection=True,
    )
    assert engineering_reading_requires_localized_inspection(fragment) is False
    # An unlocated engineering measurement cannot justify a bounded crop.
    unlocated = SimpleNamespace(
        observation_type="dimension", unit="mm", text_seen="9700",
        pdf_x=None, pdf_y=None, requires_further_inspection=True,
    )
    assert engineering_reading_requires_localized_inspection(unlocated) is False
    # A located engineering measurement is eligible — independent of the flag.
    located = SimpleNamespace(
        observation_type="dimension", unit="mm", text_seen="9700",
        pdf_x=296.0, pdf_y=200.0, requires_further_inspection=False,
    )
    assert engineering_reading_requires_localized_inspection(located) is True


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
