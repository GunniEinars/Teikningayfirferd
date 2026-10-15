"""E-1 — canonical localized (model) dimension → dimension-consistency bridge.

The corrective action proved the *comparison layer* (a validated localized reading
supports ``compare_dimension_pairs``) but not production reachability: the V2
``dimension_consistency`` specialist gathered only **native** dimensions
(``drawing.dimensions``), so a trusted localized model observation was never
converted into a ``DimensionObservation`` and never compared.

These tests exercise the completed bridge end-to-end:

* the canonical adapter (:func:`bim_engine.skill_dimension.canonical_dimension_from_observation`)
  admits a localized reading only when it is trusted, source-bound, genuinely
  localized, element-bound and a valid length measurement — and refuses anything
  else (fail closed);
* the dimension specialist consumes it in the *real* V2 plan/orchestrator so the
  planted raster-only discrepancy is detected against independent ground truth;
* a conflict resting on any model-localized reading is an AI-supported candidate,
  never a verified native fact;
* the matching control band and unrelated labels produce no false comparison.

No live provider call is made; the provider is the deterministic instrumented mock.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from bim_engine.constants import (
    DIM_BASIS_MODEL_LOCALIZED,
    DIM_BASIS_NATIVE_AXIS_SPAN,
    DIM_DIRECTION_HORIZONTAL,
    DIM_DIRECTION_UNKNOWN,
    EVID_AI_SUPPORTED_CANDIDATE,
    EVID_VERIFIED_FACT,
    OBS_EVIDENCE_QUARANTINED,
    VALID_OVERVIEW_ONLY_SMALL_TEXT,
    VALID_QUARANTINED,
    VALID_SHORT_LABEL_SUPPORTED,
)
from bim_engine.evidence_envelope import (
    EVK_NATIVE_DIMENSION,
    EVK_VISUAL_OBSERVATION,
    PRODUCER_DETERMINISTIC,
    PRODUCER_MODEL,
    CorroborationProof,
    EvidenceEnvelope,
    ProducerIdentity,
    SourceRef,
)
from bim_engine.orchestration import (
    SCOPE_PAGE,
    AnalysisRequirement,
    resolve_requirements,
)
from bim_engine.specialist_planning import (
    _ExecContext,
    _execute_evidence_validation,
)
from bim_engine.v2_engineering_policy import (
    EVIDENCE_CLASS_INTERPRETED,
    EVIDENCE_CLASS_UNVALIDATED,
    EVIDENCE_CLASS_VERIFIED,
    classify_candidate_evidence,
)
from bim_engine.skill_dimension import (
    DIMENSION_ADAPTER_VERSION,
    DimensionObservation,
    canonical_dimension_from_observation,
    compare_dimension_pairs,
    direction_for_element,
    localized_dimension_observations,
)
from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    InstrumentedMockProvider,
    run_v2_dev_analysis,
)
from tests._v2_corrective_fixture import (
    CONTROL_BAND,
    PLANTED_CONFLICT,
    project_model_dependent_conflict,
)

DEV = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: tempfile.gettempdir()}

PLANTED = PLANTED_CONFLICT["values"][1]  # "9700" — the raster-only reading
NATIVE = PLANTED_CONFLICT["values"][0]   # "9400" — the native reading


# ---------------------------------------------------------------------------
# Canonical adapter — admission and fail-closed refusal
# ---------------------------------------------------------------------------

_SOURCE_SHA = "b" * 64


def _obs(**overrides):
    base = {
        "observation_type": "dimension",
        "validation_status": VALID_SHORT_LABEL_SUPPORTED,
        "text_seen": PLANTED,
        "element_identifier": "GRID A-B",
        "unit": "mm",
        "pdf_x": 295.0,
        "pdf_y": 692.0,
        "page_uid": "page-1",
        "source_identifier": "X-AR-902-1",
        "acquisition": {
            "render_kind": "region",
            "source_content_fingerprint": _SOURCE_SHA,
            "region_key": "region-1",
            "crop_x0": 259.0,
            "crop_y0": 656.0,
            "crop_x1": 331.0,
            "crop_y1": 728.0,
        },
    }
    base.update(overrides)
    return base


def _admit(**overrides):
    return canonical_dimension_from_observation(
        _obs(**overrides), page_source_sha256=_SOURCE_SHA, default_unit="mm"
    )


def test_adapter_version_is_declared():
    assert DIMENSION_ADAPTER_VERSION == "1.0.0"


def test_direction_is_derived_from_the_grid_span_convention():
    assert direction_for_element("GRID A-B") == ("GRID A-B", DIM_DIRECTION_HORIZONTAL)
    assert direction_for_element("A-B") == ("GRID A-B", DIM_DIRECTION_HORIZONTAL)
    assert direction_for_element("beam:B12")[1] == DIM_DIRECTION_UNKNOWN
    assert direction_for_element(None)[1] == DIM_DIRECTION_UNKNOWN


def test_admitted_localized_dimension_is_comparison_ready():
    d = _admit()
    assert isinstance(d, DimensionObservation)
    assert d.element_identifier == "GRID A-B"
    assert d.direction == DIM_DIRECTION_HORIZONTAL
    assert d.property_name == "span_length"
    assert d.value == float(PLANTED)
    assert d.unit == "mm" and d.family == "length"
    assert d.basis == DIM_BASIS_MODEL_LOCALIZED
    assert d.comparable()
    # Provenance is preserved and states it is not an independently verified fact.
    assert PLANTED in d.raw_value
    assert "requires human verification" in d.evidence_text
    assert DIM_BASIS_MODEL_LOCALIZED in d.evidence_text


def test_declared_default_unit_interprets_a_bare_number():
    d = _admit(unit=None)  # no printed/declared unit; the drawing set's default applies
    assert d is not None and d.unit == "mm" and d.unit_basis == "declared_default"


def test_overview_acquisition_is_refused():
    obs = _obs()
    obs["acquisition"] = {**obs["acquisition"], "render_kind": "page_overview"}
    assert canonical_dimension_from_observation(
        obs, page_source_sha256=_SOURCE_SHA, default_unit="mm"
    ) is None


def test_quarantined_reading_is_refused():
    assert _admit(validation_status=VALID_QUARANTINED) is None
    assert _admit(validation_status=VALID_OVERVIEW_ONLY_SMALL_TEXT) is None


def test_structurally_quarantined_evidence_level_is_refused():
    # The canonical envelope authority also quarantines on the structured evidence
    # level; the adapter honours both so it can never admit a reading the shared
    # evidence ladder classifies as quarantined/unsupported.
    assert _admit(evidence_level=OBS_EVIDENCE_QUARANTINED) is None


def test_source_mismatch_is_refused():
    assert canonical_dimension_from_observation(
        _obs(), page_source_sha256="c" * 64, default_unit="mm"
    ) is None
    # A reading with no recorded source fingerprint cannot be bound: fail closed.
    obs = _obs()
    obs["acquisition"] = {**obs["acquisition"], "source_content_fingerprint": ""}
    assert canonical_dimension_from_observation(
        obs, page_source_sha256=_SOURCE_SHA, default_unit="mm"
    ) is None
    # A missing *current* source fingerprint (the caller could not establish it)
    # must also fail closed, never admit.
    assert canonical_dimension_from_observation(
        _obs(), page_source_sha256=None, default_unit="mm"
    ) is None


def test_coordinate_outside_the_crop_is_refused():
    assert _admit(pdf_x=900.0) is None  # far outside crop_x0..crop_x1
    assert _admit(pdf_y=10.0) is None


def test_missing_coordinates_are_refused():
    assert _admit(pdf_x=None) is None
    assert _admit(pdf_y=None) is None


def test_missing_or_unresolvable_element_is_refused():
    assert _admit(element_identifier=None) is None
    assert _admit(element_identifier="") is None
    # A non-grid element has no deterministically established direction.
    assert _admit(element_identifier="beam:B12") is None


def test_combined_or_ambiguous_text_is_refused():
    assert _admit(text_seen="7200/7500") is None
    assert _admit(text_seen="7200,5400 mm") is None


def test_non_length_unit_is_refused():
    assert _admit(text_seen="1:50", unit=None) is None
    assert _admit(text_seen="7200", unit="o") is None  # unknown unit family


def test_printed_and_declared_unit_disagreement_is_refused():
    # Shared rule set: a printed/declared disagreement is quarantined upstream, so
    # the adapter must not silently resolve it either.
    assert _admit(text_seen="7.2 m", unit="mm") is None


def test_bare_single_digit_token_is_never_a_dimension():
    # The shared rule set (native extractor AND the model-dimension validator):
    # a bare single-digit token with no printed unit is a grid-bubble/marker, not
    # a dimension. This is what keeps the fixture's nearby "1"/"A" labels out.
    assert _admit(text_seen="5", unit=None) is None
    assert _admit(text_seen="1", unit=None) is None
    # Two digits (or an explicit unit) make it a real measurement.
    assert _admit(text_seen="50", unit=None) is not None


def test_drawing_number_like_text_is_not_a_dimension_without_binding():
    # A bare token with no element binding is never a comparison-ready dimension.
    assert _admit(text_seen="90071", element_identifier=None) is None
    assert _admit(text_seen="A") is None
    assert _admit(text_seen="2026-10-15") is None


def test_localized_dimension_observations_is_deterministically_ordered():
    page = [
        _obs(text_seen=PLANTED, element_identifier="GRID A-B", pdf_x=295.0, pdf_y=692.0),
        _obs(text_seen="7200", unit="mm", pdf_x=295.0, pdf_y=692.0),
        _obs(text_seen="7200", unit="cm", pdf_x=295.0, pdf_y=692.0),
    ]
    forward = localized_dimension_observations(
        page, page_uid="page-1", page_source_sha256=_SOURCE_SHA, default_unit="mm"
    )
    backward = localized_dimension_observations(
        list(reversed(page)),
        page_uid="page-1", page_source_sha256=_SOURCE_SHA, default_unit="mm",
    )
    # A total ordering key: identical page/coords/raw text but different
    # declared unit/value still orders identically regardless of input order.
    assert [d.raw_value for d in forward] == ["7200", "7200", PLANTED]
    assert [d.value for d in forward] == [7200.0, 72000.0, float(PLANTED)]
    assert [(d.raw_value, d.unit, d.value) for d in forward] == [
        (d.raw_value, d.unit, d.value) for d in backward
    ]


def test_localized_dimension_observations_refuses_unlocated_readings():
    page = [_obs(), _obs(text_seen="5000", element_identifier="GRID B-C", pdf_x=None)]
    first = localized_dimension_observations(
        page, page_uid="page-1", page_source_sha256=_SOURCE_SHA, default_unit="mm"
    )
    second = localized_dimension_observations(
        list(reversed(page)),
        page_uid="page-1", page_source_sha256=_SOURCE_SHA, default_unit="mm",
    )
    assert [d.raw_value for d in first] == [PLANTED]  # the unlocated reading is refused
    assert [d.raw_value for d in second] == [PLANTED]


def test_ordering_key_is_total_even_for_identical_coordinates():
    # Two admitted readings that agree on page/coords/text/unit/value but differ in
    # element must still order identically regardless of input order.
    page = [
        _obs(element_identifier="GRID C-D"),
        _obs(element_identifier="GRID A-B"),
    ]
    forward = localized_dimension_observations(
        page, page_uid="page-1", page_source_sha256=_SOURCE_SHA, default_unit="mm"
    )
    backward = localized_dimension_observations(
        list(reversed(page)),
        page_uid="page-1", page_source_sha256=_SOURCE_SHA, default_unit="mm",
    )
    assert [d.element_identifier for d in forward] == ["GRID A-B", "GRID C-D"]
    assert [d.element_identifier for d in forward] == [
        d.element_identifier for d in backward
    ]


def test_upper_case_default_unit_is_normalised_not_raised():
    # A caller-supplied default that is not already lower-case must not raise.
    d = canonical_dimension_from_observation(
        _obs(unit=None), page_source_sha256=_SOURCE_SHA, default_unit="MM"
    )
    assert d is not None and d.unit == "mm" and d.value == float(PLANTED)


def test_pathologically_long_token_is_refused():
    assert _admit(text_seen="9" * 40) is None


def test_non_string_source_identifier_does_not_break_ordering():
    # A caller may pass an int source identifier; the ordering key must stay
    # comparable (the adapter coerces it to str).
    page = [
        _obs(element_identifier="GRID C-D", source_identifier=123),
        _obs(element_identifier="GRID A-B", source_identifier="abc"),
    ]
    forward = localized_dimension_observations(
        page, page_uid="page-1", page_source_sha256=_SOURCE_SHA, default_unit="mm"
    )
    backward = localized_dimension_observations(
        list(reversed(page)),
        page_uid="page-1", page_source_sha256=_SOURCE_SHA, default_unit="mm",
    )
    assert [d.element_identifier for d in forward] == ["GRID A-B", "GRID C-D"]
    assert [d.source_identifier for d in forward] == ["abc", "123"]
    assert [d.element_identifier for d in forward] == [
        d.element_identifier for d in backward
    ]


# ---------------------------------------------------------------------------
# Comparison layer — correct element binding and negative controls
# ---------------------------------------------------------------------------


def _localized(value: str, element: str, *, page="raster", direction=DIM_DIRECTION_HORIZONTAL):
    return DimensionObservation(
        page_uid=page, source_identifier="X-ST-902-2", raw_value=value,
        value=float(value), unit="mm", family="length", direction=direction,
        element_identifier=element, property_name="span_length",
        pdf_x=295.0, pdf_y=692.0, evidence_text=value,
        basis=DIM_BASIS_MODEL_LOCALIZED, validation_status=VALID_SHORT_LABEL_SUPPORTED,
    )


def _native(value: str, element: str, *, page="native", property_name="span_length"):
    return DimensionObservation(
        page_uid=page, source_identifier="X-AR-902-1", raw_value=value,
        value=float(value), unit="mm", family="length", direction=DIM_DIRECTION_HORIZONTAL,
        element_identifier=element, property_name=property_name,
        pdf_x=295.0, pdf_y=692.0, evidence_text=value, basis=DIM_BASIS_NATIVE_AXIS_SPAN,
    )


def _related(*pages):
    return {frozenset((a, b)) for i, a in enumerate(pages) for b in pages[i + 1:]}


def test_native_versus_localized_dimension_conflict_is_detected():
    analysis = compare_dimension_pairs(
        [_native(NATIVE, "GRID A-B"), _localized(PLANTED, "GRID A-B")],
        connected_pairs=_related("native", "raster"),
    )
    assert len(analysis.conflicts) == 1
    conflict = analysis.conflicts[0]
    assert {conflict.source.value, conflict.target.value} == {9400.0, 9700.0}
    assert {conflict.source.basis, conflict.target.basis} == {
        DIM_BASIS_NATIVE_AXIS_SPAN, DIM_BASIS_MODEL_LOCALIZED
    }


def test_matching_control_band_produces_no_conflict():
    analysis = compare_dimension_pairs(
        [_native("5000", "GRID B-C"), _localized("5000", "GRID B-C")],
        connected_pairs=_related("native", "raster"),
    )
    assert analysis.conflicts == []
    assert len(analysis.equal_pairs) == 1


def test_unrelated_element_is_never_compared():
    analysis = compare_dimension_pairs(
        [_native(NATIVE, "GRID A-B"), _localized(PLANTED, "GRID C-D")],
        connected_pairs=_related("native", "raster"),
    )
    assert analysis.conflicts == []


def test_two_readings_of_the_same_page_are_never_compared():
    """Independence is enforced by page identity.

    The adapter is applied per page, so two readings of one acquisition
    necessarily share a ``page_uid``; ``compare_dimension_pairs`` never pairs two
    readings of the same page, so a single acquisition can never corroborate
    itself (no false independent corroboration).
    """
    analysis = compare_dimension_pairs(
        [_localized(NATIVE, "GRID A-B"), _localized(PLANTED, "GRID A-B")],
        connected_pairs=_related("native", "raster"),
    )
    assert analysis.conflicts == []
    assert analysis.equal_pairs == []


def test_unrelated_pages_are_never_compared():
    analysis = compare_dimension_pairs(
        [_native(NATIVE, "GRID A-B", page="a"), _localized(PLANTED, "GRID A-B", page="b")],
        connected_pairs=set(),
    )
    assert analysis.conflicts == []


# ---------------------------------------------------------------------------
# Evidence authority — a model-involved conflict is never a verified fact
# ---------------------------------------------------------------------------


def _conflict_dict(*, source_basis, target_basis):
    return {
        "kind": "conflicting_dimension",
        "element_identifier": "GRID A-B",
        "property_name": "span_length",
        "direction": "horizontal",
        "source": {
            "page_uid": "page-a", "source_identifier": "X-AR-902-1",
            "raw_value": "9400", "pdf_x": 295.0, "pdf_y": 692.0, "basis": source_basis,
        },
        "target": {
            "page_uid": "page-b", "source_identifier": "X-ST-902-2",
            "raw_value": "9700", "pdf_x": 295.0, "pdf_y": 692.0, "basis": target_basis,
        },
    }


def _assess(conflict):
    requirement = AnalysisRequirement(
        requirement_id="req-evidence", question="validate", scope=SCOPE_PAGE,
        skill_id="evidence_finding_validation", skill_version="1.0.0", page_uid="page-a",
    )
    ctx = _ExecContext(
        db=None, run_id="run", collection=None, graph=None, requirement=requirement,
        availability=None, analysis=None, prior_contradictions=(conflict,),
    )
    return _execute_evidence_validation(ctx).observations[0]


def test_model_localized_target_is_not_promoted_to_verified_fact():
    """A native *source* with a model-localized *target* is still not a fact.

    The pre-bridge validator derived corroboration from the source basis alone, so a
    conflict whose source happened to be native was labelled a verified fact even
    though the other side was a model reading.
    """
    native_source_model_target = _assess(
        _conflict_dict(
            source_basis=DIM_BASIS_NATIVE_AXIS_SPAN,
            target_basis=DIM_BASIS_MODEL_LOCALIZED,
        )
    )
    assert native_source_model_target["classification"] != EVID_VERIFIED_FACT
    assert native_source_model_target["materialize"] is False


def test_native_only_conflict_remains_a_verified_fact():
    native = _assess(
        _conflict_dict(
            source_basis=DIM_BASIS_NATIVE_AXIS_SPAN,
            target_basis=DIM_BASIS_NATIVE_AXIS_SPAN,
        )
    )
    assert native["classification"] == EVID_VERIFIED_FACT
    assert native["materialize"] is True


def test_a_candidate_declaring_a_model_side_is_never_classified_native():
    """The classification honours the candidate's own declared model side.

    Which prerequisite envelope satisfied the page must never make a
    model-supported candidate look native (or ``extracted``).
    """
    subject = ("page-a", "GRID A-B", "span_length", "horizontal", "page-b")
    admitted = {subject: True}
    common = dict(refs=(), model_keys=frozenset(), subject=subject,
                  admitted_by_subject=admitted)
    # A candidate with NO declared model side and an admitting assessment: verified.
    assert classify_candidate_evidence(**common) == EVIDENCE_CLASS_VERIFIED
    # The SAME candidate, now declaring a model-localized side, is interpreted —
    # even though the prerequisite refs contain no model key at all.
    assert classify_candidate_evidence(
        **common, model_involved=True
    ) == EVIDENCE_CLASS_INTERPRETED
    # Without an admission it is neither verified nor extracted: it stays visible.
    assert classify_candidate_evidence(
        refs=(), model_keys=frozenset(), subject=subject,
        admitted_by_subject={subject: False},
    ) == EVIDENCE_CLASS_UNVALIDATED
    # Documented precedence: model-produced evidence outranks the admission check,
    # so a NON-admitted model-supported candidate is still ``interpreted`` (never
    # ``verified``), exactly as the refs-based model rule already behaved.
    assert classify_candidate_evidence(
        refs=(), model_keys=frozenset(), subject=subject,
        admitted_by_subject={subject: False}, model_involved=True,
    ) == EVIDENCE_CLASS_INTERPRETED


# ---------------------------------------------------------------------------
# Native-only authority preservation (the prerequisite disjunction)
# ---------------------------------------------------------------------------


def _native_envelope(page: str = "page-a") -> EvidenceEnvelope:
    return EvidenceEnvelope(
        run_id="run-1", page_uid=page, evidence_kind=EVK_NATIVE_DIMENSION,
        source_file_sha256="sha-aaa", claim={"value": 7200, "unit": "mm"},
        producer=ProducerIdentity(kind=PRODUCER_DETERMINISTIC),
        normalized_value="A-B|span_length|horizontal|7200mm",
        source_refs=(
            SourceRef(
                evidence_kind=EVK_NATIVE_DIMENSION, page_uid=page,
                source_file_sha256="sha-aaa", text="7200", x0=100.0, y0=200.0,
            ),
        ),
        corroboration_proofs=(
            CorroborationProof(
                page_uid=page, source_file_sha256="sha-aaa", matched_text="7200",
                method="deterministic_native_span", x0=100.0, y0=200.0,
            ),
        ),
        evidence_level=EVID_VERIFIED_FACT,
    )


def _model_envelope(page: str = "page-a", normalized: str = "note|x|0") -> EvidenceEnvelope:
    return EvidenceEnvelope(
        run_id="run-1", page_uid=page, evidence_kind=EVK_VISUAL_OBSERVATION,
        source_file_sha256="sha-aaa", claim={"text": "note"},
        producer=ProducerIdentity(kind=PRODUCER_MODEL, provider="deepseek"),
        normalized_value=normalized,
        source_refs=(
            SourceRef(
                evidence_kind=EVK_VISUAL_OBSERVATION, page_uid=page,
                source_file_sha256="sha-aaa", text="note", x0=100.0, y0=200.0,
            ),
        ),
        corroboration_proofs=(),
        evidence_level=EVID_AI_SUPPORTED_CANDIDATE,
    )


def _dimension_requirement() -> AnalysisRequirement:
    return AnalysisRequirement(
        requirement_id="req-dim", question="compare dimensions", scope=SCOPE_PAGE,
        skill_id="dimension_consistency", skill_version="1.0.0", page_uid="page-a",
        any_of_evidence_kinds=(EVK_NATIVE_DIMENSION, EVK_VISUAL_OBSERVATION),
        any_of_evidence_levels=(
            (EVK_VISUAL_OBSERVATION, (EVID_VERIFIED_FACT, EVID_AI_SUPPORTED_CANDIDATE)),
        ),
    )


def test_native_alternative_is_preferred_over_a_model_alternative():
    """A native-only result must not be relabelled ``interpreted``.

    When a page carries BOTH a usable native dimension and an unrelated model
    observation, the dimension prerequisite must deterministically match the
    *native* envelope, so the reported authority of a native-only conflict never
    depends on which envelope happens to hash first.
    """
    native = _native_envelope()
    # Pick a model envelope whose identity key sorts BEFORE the native one, so the
    # pre-fix hash-first selection would have matched the model envelope.
    model = min(
        (_model_envelope(normalized=f"note|x|{i}") for i in range(64)),
        key=lambda e: e.identity_key,
    )
    assert model.identity_key < native.identity_key

    index = {e.identity_key: e for e in (native, model)}
    availability = resolve_requirements((_dimension_requirement(),), index)[0]
    assert availability.satisfied is True
    assert [m.evidence_kind for m in availability.matched] == [EVK_NATIVE_DIMENSION]


def test_model_alternative_still_satisfies_when_no_native_dimension_exists():
    model = _model_envelope()
    index = {model.identity_key: model}
    availability = resolve_requirements((_dimension_requirement(),), index)[0]
    assert availability.satisfied is True
    assert [m.evidence_kind for m in availability.matched] == [EVK_VISUAL_OBSERVATION]


# ---------------------------------------------------------------------------
# End-to-end production bridge (real parser + validator + materializer + skill)
# ---------------------------------------------------------------------------
#
# Only the *positive* test below is the bridge proof: it fails if the adapter or
# the planner wiring is reverted. The negative controls (`matching control band`,
# `unrelated element`, `out-of-frame`, `bare marker`) assert that no FALSE finding
# is produced; they also pass when nothing is admitted at all, so they are
# false-positive guards, not evidence that the bridge is wired.


def _responder(*, crop_element="GRID A-B", crop_value=PLANTED, overview_value=PLANTED,
               overview_norm=(0.2477, 0.8219), crop_raw_pixels=False):
    """A deterministic mock: an overview weak read then a localized crop read."""

    def responder(request):
        origin = str((request.context or {}).get("v2_origin") or "")
        if not request.images:
            return json.dumps({"observations": []})
        if origin == "low_trust_observation":
            if crop_raw_pixels:
                # The historical live failure shape: raw pixels far outside the crop.
                return json.dumps({"observations": [{
                    "observation_type": "dimension", "text_seen": crop_value,
                    "image_x": 5000, "image_y": 5000, "evidence_text": crop_value,
                    "confidence": "high",
                }]})
            return json.dumps({"observations": [{
                "observation_type": "dimension", "text_seen": crop_value,
                "coordinate_space": "normalized", "x_norm": 0.5, "y_norm": 0.5,
                "box_norm": [0.4, 0.4, 0.6, 0.6],
                "element_identifier": crop_element, "property": "span_length",
                "unit": "mm", "evidence_text": f"{crop_value} on its grid dimension line",
                "confidence": "high",
            }]})
        return json.dumps({"observations": [{
            "observation_type": "dimension", "text_seen": overview_value,
            "coordinate_space": "normalized",
            "x_norm": overview_norm[0], "y_norm": overview_norm[1],
            "evidence_text": overview_value, "confidence": "low",
        }]})

    return responder


def _run_two_passes(tmp_path, **responder_kwargs):
    project = project_model_dependent_conflict(tmp_path)
    responder = _responder(**responder_kwargs)
    reports = []
    for localized in (False, True):
        mock = InstrumentedMockProvider(responses={}, responder=responder)
        reports.append(
            run_v2_dev_analysis(
                project.db, project.config, project.run_id, provider=mock, env=DEV,
                render=True, localized_escalation=localized,
            )
        )
    return project, reports


def test_native_only_cannot_reach_the_raster_discrepancy(tmp_path):
    project = project_model_dependent_conflict(tmp_path)
    from bim_engine.drawing_model import build_collection_model
    from bim_engine.specialist_planning import build_shared_analysis
    from bim_engine.skill_dimension import detect_default_unit
    from bim_engine.cross_drawing import build_cross_drawing_graph

    col = build_collection_model(project.db, project.run_id)
    graph = build_cross_drawing_graph(project.db, project.run_id)
    analysis = build_shared_analysis(
        col, connected_pairs=graph.resolved_page_pairs(),
        default_unit=detect_default_unit(project.db, project.run_id),
    )
    assert analysis.conflicts == []


def test_end_to_end_localized_dimension_conflict_is_detected_as_ai_supported(tmp_path):
    project, reports = _run_two_passes(tmp_path)
    final = reports[-1]
    findings = [f.to_dict() for f in final.findings]
    conflicts = [f for f in findings if f["element"] == PLANTED_CONFLICT["element"]]
    assert conflicts, "the planted raster-only discrepancy is detected through the bridge"
    finding = conflicts[0]
    assert set(finding["values"]) == {NATIVE, PLANTED}
    assert finding["severity"] == "inquiry"
    # The model component is honest: AI-supported (interpreted), never verified.
    assert finding["evidence_class"] == "interpreted"
    assert finding["skill_ids"] == ["dimension_consistency"]
    # The planted discrepancy is the *only* finding (no false positives).
    assert len(findings) == 1
    # The candidate carries its honest evidence authority explicitly.
    # A verification question remains open: the review is not overstated as complete.
    assert final.engineering_complete is False
    assert final.partial_coverage is True
    assert "additional_evidence_required" in {
        q["origin"] for q in final.open_questions
    }
    project.db.close()


def test_end_to_end_matching_control_band_is_not_flagged(tmp_path):
    # A localized reading that AGREES with the native control band must not fire.
    project, reports = _run_two_passes(
        tmp_path,
        crop_element=CONTROL_BAND["element"],
        crop_value=CONTROL_BAND["value"],
        overview_value=CONTROL_BAND["value"],
        overview_norm=(0.4693, 0.8219),  # near GRID B-C
    )
    findings = [f.to_dict() for f in reports[-1].findings]
    assert findings == []
    project.db.close()


def test_end_to_end_unrelated_element_binding_is_not_confused(tmp_path):
    # The localized reading is (mis)bound to a different element: no false conflict.
    project, reports = _run_two_passes(tmp_path, crop_element="GRID C-D")
    findings = [f.to_dict() for f in reports[-1].findings]
    assert findings == []
    project.db.close()


def test_end_to_end_out_of_frame_coordinates_still_fail_closed(tmp_path):
    project, reports = _run_two_passes(tmp_path, crop_raw_pixels=True)
    findings = [f.to_dict() for f in reports[-1].findings]
    assert findings == []
    project.db.close()


def test_end_to_end_bare_marker_is_not_a_dimension(tmp_path):
    # A nearby grid marker ("1") is never a dimension: it authorizes no paid
    # escalation and, even if a crop were read, the adapter refuses it.
    project, reports = _run_two_passes(
        tmp_path, crop_element="GRID A-B", crop_value="1", overview_value="1",
    )
    assert [f.to_dict() for f in reports[-1].findings] == []
    project.db.close()


def test_end_to_end_replay_is_idempotent(tmp_path):
    project, reports = _run_two_passes(tmp_path)
    final = reports[-1]
    first_findings = [f.to_dict() for f in final.findings]

    # A further localized pass over the same committed evidence: the subject is
    # already resolved, so no necessary region remains and NO provider request is
    # proposed or attempted (the anti-amplification guard), and the findings are
    # reproduced identically (no drift, no duplicate work).
    mock = InstrumentedMockProvider(responses={}, responder=_responder())
    third = run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=mock, env=DEV,
        render=True, localized_escalation=True,
    )
    assert len(mock.calls) == 0
    assert [f.to_dict() for f in third.findings] == first_findings
    assert third.provider_outcomes.get("dispatched", 0) == 0
    project.db.close()


# ---------------------------------------------------------------------------
# The proposed live manifest stays honest (unauthorized, current)
# ---------------------------------------------------------------------------


def test_manifest_is_still_proposed_and_now_has_no_bridge_prerequisite():
    from tools.v2_corrective_manifest import MANIFEST_PATH, main

    assert main(["--check"]) == 0
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    assert manifest["status"] == "PROPOSED"
    assert "NONE" in manifest["authorization"]


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
