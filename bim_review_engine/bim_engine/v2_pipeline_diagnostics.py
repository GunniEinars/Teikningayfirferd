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

from .v2_element_binding import context_labels_from_observations

#: Version of the diagnostics projection (a behavioural change is a new version).
PIPELINE_DIAGNOSTICS_VERSION = "1.0.0"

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
            if binding is not None:
                record["binding"] = {
                    "bound": bool(binding.bound),
                    "element": binding.element,
                    "direction": binding.direction,
                    "reason": binding.reason,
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

    return {
        "diagnostics_version": PIPELINE_DIAGNOSTICS_VERSION,
        "stages": list(STAGES),
        "counts": counts,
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
    "pipeline_diagnostics",
]
