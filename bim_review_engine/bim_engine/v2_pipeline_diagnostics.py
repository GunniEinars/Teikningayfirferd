"""Deterministic per-stage pipeline diagnostics for the V2 localized path.

The targeted live qualification at revision ``e663f5c`` materialized two trusted
localized observations but admitted **zero** comparison-ready dimensions, and the
only visible symptom was an empty findings list. There was no per-stage record
distinguishing "the model returned a value" from "the value was located" from "the
element binding was refused" (see the corrective action's observability gap).

This module is the missing ledger. It is a **pure, read-only projection** over the
already-materialized canonical evidence and the run's findings; it adds no store,
no second evidence model and no provider. For every dimension-like observation it
reuses the *same* admission function the production path uses
(:func:`bim_engine.skill_dimension.dimension_admission`) and records which stage
the reading reached, with a machine-readable reason code. Nothing confidential is
recorded: no raw provider payload, no credentials, only reason codes, source
coordinates and the located binding labels.

Stages (in order):

1. ``model_observation_received``   — a canonical observation exists;
2. ``coordinate_validation_passed`` — it carries a source coordinate;
3. ``source_localization_passed``   — it came from a genuine localized crop;
4. ``dimension_value_parsed``       — its text is a single parseable measurement;
5. ``unit_established``             — a length unit was resolved;
6. ``element_binding_established``  — the proposed element is verified against the
   located grid labels of the same acquisition;
7. ``binding_rejected``             — the binding could not be supported (reason);
8. ``comparison_ready_admitted``    — a comparison-ready dimension was produced;
9. ``engineering_finding_generated``— a finding was synthesized;
10. ``human_verification_required`` — the finding is model-involved (never a
    verified fact) and needs an engineer.

A quoted/readable value is *not* engineering verification: stage 4/5 do not imply
stage 6, and stage 6 requires located source geometry, never a task name.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from .v2_element_binding import (
    BASIS_RECONSTRUCTED,
    context_labels_from_observations,
)

#: Version of the diagnostics projection (a behavioural change is a new version).
#: 2.0.0 (schema/escalation correction) adds the *proposal* and *inspection* records:
#: "the model proposed an identifier", "the identifier was classified unverified",
#: "an engineering inspection is still necessary" and "a localized crop was
#: recorded", so the live ``d2e3793`` failure (a correct reading that never justified
#: a crop) is distinguishable from a model that simply produced nothing.
#: 2.1.0 (independent review correction) reports the *decided* inspection necessity
#: (the planner's own ``necessary`` flag) rather than the raw low-trust question
#: origin, so the count cannot overstate authorizable paid work.
#: 2.2.0 (source-grounded relationship reconciliation) distinguishes a binding the
#: model *declared and the geometry corroborated* from one the engine
#: *reconstructed from located geometry* after an absent/inconsistent declaration
#: (the live ``GRID 1 - B`` shape), and records each decision's ``basis``.
PIPELINE_DIAGNOSTICS_VERSION = "2.2.0"

#: The ordered stage names, for a stable report shape.
STAGES = (
    "model_observation_received",
    "coordinate_validation_passed",
    "source_localization_passed",
    "dimension_value_parsed",
    "unit_established",
    "element_binding_established",
    "binding_rejected",
    "comparison_ready_admitted",
    "engineering_finding_generated",
    "human_verification_required",
)

#: New *proposal / inspection* stage names (additive; the linear engineering stage
#: order above is unchanged). These make the live ``d2e3793`` failure distinguishable:
#: a correct, located reading whose identifier was unverified must still be recorded
#: as "engineering inspection necessary" and reach "localized crop proposed/admitted".
PROPOSAL_STAGES = (
    "model_value_recognized",
    "target_identifier_proposed",
    "identifier_classified_unverified",
    "engineering_inspection_necessary",
    "localized_crop_recorded",
)


def _question_field(question: Any, name: str, default: Any = None) -> Any:
    if isinstance(question, Mapping):
        return question.get(name, default)
    return getattr(question, name, default)


def _inspection_summary(collection: Any, follow_ups: Any = ()) -> dict:
    """Necessary vs advisory inspection subjects, and recorded localized crops.

    ``necessary_inspections_decided`` is the *decided* necessity from the planner's
    follow-up proposals (``FollowUpProposalV3.necessary``), never the raw question
    origin — a ``low_trust_observation`` subject that has already been read is not
    "necessary". ``inspection_eligible_subjects`` reports the open inspection-eligible
    (low-trust) origins for visibility. Derived only from the canonical collection
    and the planner's own decision — no provider and no second evidence model.
    """
    eligible = 0
    advisory = 0
    for question in getattr(collection, "questions", ()) or ():
        if str(_question_field(question, "status", "")) != "open":
            continue
        origin = str(_question_field(question, "origin", "") or "")
        if origin == "low_trust_observation":
            eligible += 1
        elif origin == "model_requested_followup":
            advisory += 1
    decided = 0
    for proposal in follow_ups or ():
        if bool(getattr(proposal, "necessary", False)):
            decided += 1
    localized_observations = 0
    crops: set = set()
    for drawing in getattr(collection, "drawings", ()) or ():
        page_uid = str(getattr(drawing, "page_uid", "") or "")
        for obs in getattr(drawing, "observations", ()) or ():
            acquisition = getattr(obs, "acquisition", None)
            if not isinstance(acquisition, Mapping):
                continue
            if str(acquisition.get("render_kind") or "").lower() != "region":
                continue
            localized_observations += 1
            # One *crop* is identified by its image content (or, failing that, its
            # region key); several observations from the same crop count once.
            crop_key = (
                page_uid,
                str(acquisition.get("image_sha256") or "")
                or str(acquisition.get("region_key") or ""),
            )
            crops.add(crop_key)
    return {
        "necessary_inspections_decided": decided,
        "inspection_eligible_subjects": eligible,
        "advisory_subjects": advisory,
        "localized_crops": len(crops),
        "localized_crop_observations": localized_observations,
    }


def _proposal_state(obs: Any) -> dict:
    """Per-observation proposal/authority state (additive diagnostics record).

    Purely observational: it reports what the model *proposed* and how the
    (frozen) validator classified it. A grid span carried in ``target_identifier``
    is recorded as what it is — a proposal in the cross-reference field — and is
    never treated as an element binding.
    """
    from .constants import VALID_UNVERIFIED_REF

    element_declared = str(getattr(obs, "element_identifier", "") or "").strip()
    target = str(getattr(obs, "target_identifier", "") or "").strip()
    status = str(getattr(obs, "validation_status", "") or "")
    return {
        "model_value_recognized": bool(str(getattr(obs, "text_seen", "") or "").strip()),
        "proposed_identifier": element_declared or target or None,
        "element_identifier_proposed": element_declared or None,
        "target_identifier": target or None,
        "identifier_validation_status": status,
        "identifier_unverified": status == VALID_UNVERIFIED_REF,
    }


#: Reason codes grouped by the *stage that they fail*. Each group is the set of
#: reasons that mean the reading did NOT reach that stage (the admission function
#: returns the first failing condition). Deriving each stage independently (rather
#: than from a single linear index) keeps the counters truthful when the admission
#: order and the reporting order differ.
_TRUST_FAIL = frozenset({"reading_not_trusted", "evidence_quarantined"})
_LOCALIZATION_FAIL = frozenset({
    "no_acquisition_provenance", "not_a_localized_crop", "source_content_mismatch",
})
_COORDINATE_FAIL = frozenset({"no_source_coordinate", "coordinate_outside_crop"})
_ELEMENT_FAIL = frozenset({"element_not_a_grid_span"})
_PARSE_FAIL = frozenset({
    "text_missing_or_too_long", "not_a_single_measurement", "value_not_parsed",
    "bare_marker_token",
})
_UNIT_FAIL = frozenset({
    "printed_declared_unit_disagreement", "unit_not_established",
    "not_a_length_unit", "non_length_value",
})
_BINDING_FAIL = frozenset({"binding_not_supported"})


def _reached_stage(reason: str) -> int:
    """The highest stage (1..8) a reading reached, from its reason code only.

    Advisory *ordering* only: the truthful per-stage counts are computed
    independently from the reason sets, not from this index.
    """
    if reason == "comparison_ready_admitted":
        return 8
    if reason in _BINDING_FAIL:
        return 6
    if reason in _UNIT_FAIL:
        return 5
    if reason in _ELEMENT_FAIL or reason in _PARSE_FAIL:
        return 3
    if reason in _COORDINATE_FAIL:
        return 2
    if reason in _LOCALIZATION_FAIL:
        return 1
    return 1


def _is_dimension_like(obs: Any) -> bool:
    from .constants import OBS_DIMENSION

    field = getattr(obs, "observation_type", None)
    return str(field or "") == OBS_DIMENSION


def pipeline_diagnostics(
    collection: Any,
    findings: Sequence[Any] = (),
    *,
    default_unit: str | None = None,
    follow_ups: Any = (),
) -> dict:
    """Build the deterministic per-stage diagnostics ledger for one run."""
    from .drawing_model import _OBSERVATION_TRUSTED  # noqa: F401 (documented mirror)
    from .skill_dimension import dimension_admission

    counts = {stage: 0 for stage in STAGES}
    dimension_observations = 0
    records: list[dict] = []
    for drawing in getattr(collection, "drawings", ()) or ():
        page_uid = str(getattr(drawing, "page_uid", "") or "")
        source_identifier = (
            drawing.identity.full_identifier if getattr(drawing, "identity", None) else None
        )
        page_sha = getattr(drawing, "source_file_sha256", None)
        observations = tuple(getattr(drawing, "observations", ()) or ())
        context = context_labels_from_observations(
            observations,
            trusted_statuses=_trusted_statuses(),
            localized_render_kind="region",
            observation_field=lambda o, name, default=None: getattr(o, name, default),
            observation_float=lambda o, name: _as_float(getattr(o, name, None)),
        )
        for obs in observations:
            counts["model_observation_received"] += 1
            if not _is_dimension_like(obs):
                continue
            dimension_observations += 1
            admission = dimension_admission(
                obs, page_uid=page_uid, source_identifier=source_identifier,
                page_source_sha256=page_sha, default_unit=default_unit,
                context_labels=context,
            )
            reason = admission.reason
            # Each stage is derived independently from the reason group that bounds
            # it, so a reading refused *before* a stage is never counted as having
            # passed it (a coordinate-less reading is not "coordinate passed").
            trusted = reason not in _TRUST_FAIL
            localized = trusted and reason not in _LOCALIZATION_FAIL
            coordinate = localized and reason not in _COORDINATE_FAIL
            parsed = coordinate and reason not in _ELEMENT_FAIL and reason not in _PARSE_FAIL
            unit = parsed and reason not in _UNIT_FAIL
            if coordinate:
                counts["coordinate_validation_passed"] += 1
            if localized:
                counts["source_localization_passed"] += 1
            if parsed:
                counts["dimension_value_parsed"] += 1
            if unit:
                counts["unit_established"] += 1
            binding = admission.binding
            if admission.admitted:
                counts["element_binding_established"] += 1
                counts["comparison_ready_admitted"] += 1
            elif reason == "binding_not_supported":
                counts["binding_rejected"] += 1
            record = {
                "page_uid": page_uid,
                "observation_type": str(getattr(obs, "observation_type", "") or ""),
                "reason": reason,
                "stage": _reached_stage(reason),
                "trusted": trusted,
                "localized": localized,
                "coordinate_validated": coordinate,
                "value_parsed": parsed,
                "unit_established": unit,
                "pdf_x": getattr(obs, "pdf_x", None),
                "pdf_y": getattr(obs, "pdf_y", None),
                "comparison_ready": admission.admitted,
            }
            record.update(_proposal_state(obs))
            if binding is not None:
                record["binding"] = {
                    "bound": bool(binding.bound),
                    "element": binding.element,
                    "direction": binding.direction,
                    "reason": binding.reason,
                    "basis": getattr(binding, "basis", None),
                    "supporting": [
                        {"token": s.token, "pdf_x": s.pdf_x, "pdf_y": s.pdf_y}
                        for s in binding.supporting
                    ],
                }
            records.append(record)

    finding_dicts: list[dict] = []
    for f in findings or ():
        data = f.to_dict() if hasattr(f, "to_dict") else dict(f)
        finding_dicts.append(data)
    counts["engineering_finding_generated"] = len(finding_dicts)
    # Human verification is required for any finding that is not an independently
    # verified fact: the finding vocabulary is verified/extracted/interpreted/
    # unvalidated/unknown, so a model-derived finding is any non-`verified` one.
    counts["human_verification_required"] = sum(
        1 for f in finding_dicts if str(f.get("evidence_class") or "") != "verified"
    )

    # Additive proposal/inspection counters: distinguish a correct reading whose
    # identifier was unverified from a model that produced nothing.
    inspection = _inspection_summary(collection, follow_ups)
    counts["model_value_recognized"] = sum(
        1 for r in records if r.get("model_value_recognized")
    )
    counts["target_identifier_proposed"] = sum(
        1 for r in records if r.get("proposed_identifier")
    )
    counts["identifier_classified_unverified"] = sum(
        1 for r in records if r.get("identifier_unverified")
    )
    # The *decided* necessity (planner), not the raw low-trust origin.
    counts["engineering_inspection_necessary"] = inspection["necessary_inspections_decided"]
    counts["localized_crop_recorded"] = inspection["localized_crops"]
    # A binding admitted from located geometry after an absent/inconsistent model
    # declaration is reported distinctly from a declared+verified one (never mixed).
    # Only *admitted* reconstructions are counted (a declined reconstruction carries
    # the reconstructed basis too, but produced no comparison-ready dimension).
    counts["binding_reconstructed"] = sum(
        1 for r in records
        if r.get("comparison_ready")
        and (r.get("binding") or {}).get("basis") == BASIS_RECONSTRUCTED
    )

    return {
        "diagnostics_version": PIPELINE_DIAGNOSTICS_VERSION,
        "stages": list(STAGES),
        "proposal_stages": list(PROPOSAL_STAGES),
        "counts": counts,
        "inspection": inspection,
        "dimension_observations": dimension_observations,
        "observations": records,
    }


def _trusted_statuses() -> frozenset[str]:
    from .constants import VALID_APPROXIMATE, VALID_OK, VALID_SHORT_LABEL_SUPPORTED

    return frozenset({VALID_OK, VALID_APPROXIMATE, VALID_SHORT_LABEL_SUPPORTED})


def _as_float(value: Any) -> float | None:
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    if f != f or f in (float("inf"), float("-inf")):  # NaN / inf
        return None
    return f


__all__ = [
    "PIPELINE_DIAGNOSTICS_VERSION",
    "STAGES",
    "PROPOSAL_STAGES",
    "pipeline_diagnostics",
]
