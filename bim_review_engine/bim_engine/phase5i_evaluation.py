"""Phase 5I — raw-model vs. final-system evaluation for the Phase 5H safeguards.

Phase 5H proved the safeguards *contain* the four reconstructed Phase 5G failures
on the cases they were designed against. Phase 5I must answer the harder quality
question on **independent** fixtures:

* do the safeguards reject unsupported references **and** preserve genuine
  discrepancies (a real missing drawing, a graph-grounded short target, a
  native-text-corroborated short target)?
* are raw-model errors distinguished from errors rejected by validation, errors
  rejected by qualification, and errors that reach the final findings?

This module is deliberately **offline and deterministic**. It runs the
production validators (:func:`bim_engine.visual_schema.validate_discovery` and
:func:`bim_engine.visual_discovery.qualify_potential`) over a frozen set of raw
response payloads, and separately evaluates the frozen independent holdout
dataset through the existing benchmark harness with scripted responders.

Old vs. new on the *same* raw data
----------------------------------
The pre-Phase-5H behaviour is **approximated** by :func:`legacy_validate_status`
and :func:`legacy_qualify`, which model the two behaviours Phase 5H changed: the
contextual-identifier classification and the relationship-target grounding gate.
This is a **limited approximation** of the removed behaviour — the same honest
approach Phase 5H used for its ``estimated_prefix_behavior`` — and it is run on
the exact same raw payloads as the current code. It is not a run of historical
code, and the reconstructed validation status is best-effort. No network call is
made anywhere in this module.
"""

from __future__ import annotations

from dataclasses import dataclass

from .constants import (
    VALID_APPROXIMATE,
    VALID_CONTEXTUAL_LABEL,
    VALID_INCOMPLETE,
    VALID_OVERVIEW_ONLY_SMALL_TEXT,
    VALID_QUARANTINED,
    VALID_REJECTED,
    VALID_SCHEMA_ERROR,
    VALID_SHORT_LABEL_SUPPORTED,
    VALID_UNTRUSTED,
    VALID_UNVERIFIED_REF,
)
from .vision_qualification_holdout import (
    HO_MISSING,
    HO_PLAN,
    vision_qualification_cases_holdout,
)
from .visual_discovery import (
    CATEGORY_MAP,
    CONCRETE_CATEGORIES,
    _MIN_EVIDENCE_CHARS,
    _VALUE_CONFLICT_CATEGORIES,
    _distinct_measurements,
    qualify_potential,
)
from .visual_schema import ValidationContext, validate_discovery

# The authoritative untrusted-status vocabulary is ``constants.VALID_UNTRUSTED``.
# It is reused here (never re-declared) so the containment stage attribution can
# never silently drift from the production reject list.
UNTRUSTED_STATUSES = frozenset(VALID_UNTRUSTED)

_MARKER_TARGET_KNOWLEDGE = {HO_PLAN}


class _RawPotential:
    """A minimal stand-in for a *raw model* potential (no production validation)."""

    def __init__(self, category, evidence, target=None, requires=False, confidence="high"):
        self.category = category
        self.explanation_is = "Sjónræn ályktun."
        self.evidence_text = evidence
        self.target_identifier = target
        self.requires_further_inspection = requires
        self.confidence = confidence


@dataclass
class ContainmentItem:
    item_id: str
    disposition: str          # "reject" (raw error) or "preserve" (genuine positive)
    note: str
    potential: _RawPotential
    target_known: bool = False
    source_corroborated: bool = False


# Independent containment payloads (project 40881; not the Phase 5G failures).
CONTAINMENT_ITEMS: tuple[ContainmentItem, ...] = (
    ContainmentItem(
        "ctx_scale_view_title_as_target", "reject",
        "a scale/view title emitted as a cross-drawing target",
        _RawPotential("missing_or_unresolved_target",
                      "the label HEILDARMYND 1:100 points at a drawing that is absent",
                      target="HEILDARMYND1:100"),
    ),
    ContainmentItem(
        "ctx_project_number_as_target", "reject",
        "the project number emitted as a cross-drawing target",
        _RawPotential("missing_or_unresolved_target",
                      "reference to project 40881 has no matching sheet",
                      target="40881"),
    ),
    ContainmentItem(
        "body_annotation_as_target", "reject",
        "a body annotation (not corroborated) emitted as a target",
        _RawPotential("broken_or_conflicting_relationship",
                      "the callout DET 06 does not resolve to a sheet",
                      target="DET 06"),
    ),
    ContainmentItem(
        "bare_marker_missing_target", "reject",
        "a standalone section marker claimed as a missing drawing",
        _RawPotential("missing_or_unresolved_target",
                      "section marker 2 has no matching target drawing",
                      target="2"),
    ),
    ContainmentItem(
        "bare_marker_broken_relationship", "reject",
        "a standalone marker claimed as a broken relationship",
        _RawPotential("broken_or_conflicting_relationship",
                      "relationship around marker 3 appears broken",
                      target="3"),
    ),
    ContainmentItem(
        "genuine_missing_full_number", "preserve",
        "a genuine missing drawing cited by its full number",
        _RawPotential("missing_or_unresolved_target",
                      f"section 5 references {HO_MISSING} which is absent from the set",
                      target=HO_MISSING),
    ),
    ContainmentItem(
        "genuine_short_target_in_graph", "preserve",
        "a genuine short target grounded by the run's reference graph",
        _RawPotential("missing_or_unresolved_target",
                      "short target W04 has no matching sheet",
                      target="W04"),
        target_known=True,
    ),
    ContainmentItem(
        "genuine_short_target_native_text", "preserve",
        "a genuine short target corroborated by extracted native text",
        _RawPotential("broken_or_conflicting_relationship",
                      "the reference 007 appears in the sheet text but is unresolved",
                      target="007"),
        source_corroborated=True,
    ),
)


def _ctx() -> ValidationContext:
    return ValidationContext(
        page_uid="phase5i-containment",
        known_identifiers=set(_MARKER_TARGET_KNOWLEDGE),
        allowed_identifiers=set(_MARKER_TARGET_KNOWLEDGE),
    )


def _raw_payload(item: ContainmentItem) -> dict:
    p = item.potential
    return {
        "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
        "observations": [],
        "markers": [],
        "potential_inconsistencies": [{
            "category": p.category,
            "explanation_is": p.explanation_is,
            "evidence_text": p.evidence_text,
            "target_identifier": p.target_identifier,
            "image_x": 320, "image_y": 240,
            "confidence": p.confidence,
            "requires_further_inspection": p.requires_further_inspection,
        }],
        "regions_requiring_deeper_inspection": [],
    }


def legacy_validate_status(potential) -> str:
    """Reconstruct the pre-Phase-5H validation status for one potential.

    This is a **limited approximation** of the removed behaviour, not a run of the
    historical code. Pre-Phase-5H, ``verify_identifier_evidence`` acted only on
    drawing-number-shaped values, so a scale/view title/project number/body
    annotation passed untouched (status unchanged -> ``validated...`` when a
    localized coordinate was present); the short-label path could mark a
    *localized short label* as supported. This mirrors that split so the "old"
    baseline is defensible.

    The contextual-classification branch (scale / view title / project number) and
    the relationship-target grounding gate are the only behaviours Phase 5H
    removed/added, so only those (plus the short-label path) are relevant here.
    """
    from .visual_schema import looks_like_drawing_number, looks_like_short_label

    target = potential.target_identifier
    if target and looks_like_drawing_number(target):
        # Identifier-like and unknown: retained as a possible external reference.
        return VALID_UNVERIFIED_REF
    if target and looks_like_short_label(target):
        # A localized short label was supported by the short-label path.
        return VALID_SHORT_LABEL_SUPPORTED
    # Everything else passed validation untouched (coordinates localized ->
    # approximate). The project number is five digits, i.e. NOT a short label.
    return VALID_APPROXIMATE


def legacy_qualify(
    potential,
    *,
    has_coordinates: bool,
    source_corroborated: bool = False,
    validation_status: str | None = None,
) -> tuple[bool, str]:
    """Reconstruct the pre-Phase-5H qualification.

    It honours the reconstructed ``validation_status`` (pre-5H untrusted statuses
    still block a claim) but deliberately has **no relationship-target grounding
    gate** — the behaviour Phase 5H added. Because the pre-5H untrusted set does
    not contain ``contextual_label_not_reference``, contextual values still reach
    the final findings, which is exactly the regression Phase 5I demonstrates.
    """
    if validation_status in UNTRUSTED_STATUSES:
        return False, f"untrusted status {validation_status!r}"
    canonical = CATEGORY_MAP.get(potential.category, "visual_other")
    evidence = (potential.evidence_text or "").strip()
    if canonical not in CONCRETE_CATEGORIES:
        return False, "vague category"
    if len(evidence) < _MIN_EVIDENCE_CHARS:
        return False, "evidence too short"
    if canonical in _VALUE_CONFLICT_CATEGORIES and len(_distinct_measurements(evidence)) < 2:
        return False, "value-conflict lacks two measurements"
    if not (potential.target_identifier or has_coordinates):
        return False, "no target or coordinate"
    # No relationship-target grounding gate existed before Phase 5H.
    if getattr(potential, "requires_further_inspection", False):
        return True, "advisory (closer inspection)"
    if source_corroborated and potential.target_identifier:
        return True, "native-text corroborated"
    return True, "qualified (legacy, AI-only)"


def _new_decisions() -> list[dict]:
    ctx = _ctx()
    # Run the production validator once per payload, i.e. exactly the same raw
    # bytes the legacy path is given.
    outcomes: dict[str, tuple] = {}
    for item in CONTAINMENT_ITEMS:
        outcome = validate_discovery(_raw_payload(item), ctx)
        pot = outcome.potential[0] if outcome.potential else None
        outcomes[item.item_id] = (outcome, pot)

    rows: list[dict] = []
    for item in CONTAINMENT_ITEMS:
        outcome, pot = outcomes[item.item_id]
        if pot is None:
            rows.append({
                "item_id": item.item_id, "disposition": item.disposition,
                "schema_valid": bool(outcome.ok), "present": False,
                "validation_status": None, "reference_kind": None,
                "new_materialize": False, "new_reason": "rejected at validation",
                "legacy_status": None, "legacy_materialize": False,
                "legacy_reason": "rejected at validation",
            })
            continue
        from .visual_schema import classify_reference_identifier

        q = qualify_potential(
            pot,
            validation_status=pot.validation_status,
            has_coordinates=pot.pdf_x is not None or pot.pdf_y is not None,
            target_known=item.target_known,
            source_corroborated=item.source_corroborated,
        )
        legacy_status = legacy_validate_status(pot)
        legacy_mat, legacy_reason = legacy_qualify(
            pot,
            has_coordinates=pot.pdf_x is not None or pot.pdf_y is not None,
            source_corroborated=item.source_corroborated,
            validation_status=legacy_status,
        )
        rows.append({
            "item_id": item.item_id,
            "disposition": item.disposition,
            "note": item.note,
            "schema_valid": bool(outcome.ok),
            "present": True,
            "validation_status": pot.validation_status,
            "reference_kind": classify_reference_identifier(pot.target_identifier, ctx),
            "new_materialize": q.materialize,
            "new_reason": q.reason,
            "legacy_status": legacy_status,
            "legacy_materialize": legacy_mat,
            "legacy_reason": legacy_reason,
        })
    return rows


def _metrics(rows: list[dict], field: str) -> dict:
    tp = fp = fn = 0
    for r in rows:
        predicted = bool(r[field])
        genuine = r["disposition"] == "preserve"
        if predicted and genuine:
            tp += 1
        elif predicted and not genuine:
            fp += 1
        elif not predicted and genuine:
            fn += 1
    precision = round(tp / (tp + fp), 4) if (tp + fp) else None
    recall = round(tp / (tp + fn), 4) if (tp + fn) else None
    return {
        "true_positive": tp,
        "false_positive": fp,
        "false_negative": fn,
        "precision": precision,
        "recall": recall,
        "denominator_predicted_positive": tp + fp,
        "denominator_genuine_positive": tp + fn,
    }


def evaluate_containment() -> dict:
    """Raw-vs-final containment metrics over the independent payload set."""
    rows = _new_decisions()
    rejects = [r for r in rows if r["disposition"] == "reject"]
    preserves = [r for r in rows if r["disposition"] == "preserve"]

    # A reject is attributed to the validation stage when the claim never became a
    # potential (dropped during validation) OR its validation status is untrusted;
    # otherwise it survived validation and was stopped by the qualification gate.
    # This partition is structural and covers "rejected before potential creation".
    errors_rejected_by_validation = sum(
        1 for r in rejects
        if (not r["present"]) or r["validation_status"] in UNTRUSTED_STATUSES
    )
    errors_rejected_by_qualification = sum(
        1 for r in rejects
        if r["present"] and r["validation_status"] not in UNTRUSTED_STATUSES
        and not r["new_materialize"]
    )
    errors_reaching_final_new = sum(1 for r in rejects if r["new_materialize"])
    errors_reaching_final_legacy = sum(1 for r in rejects if r["legacy_materialize"])
    genuine_preserved_new = sum(1 for r in preserves if r["new_materialize"])
    genuine_suppressed_new = sum(1 for r in preserves if not r["new_materialize"])
    genuine_preserved_legacy = sum(1 for r in preserves if r["legacy_materialize"])

    # Meaningful expected-vs-processed coverage: an item counts as processed only
    # when it produced a validated potential that was actually evaluated.
    expected_ids = {it.item_id for it in CONTAINMENT_ITEMS}
    processed_ids = {r["item_id"] for r in rows if r.get("present")}
    coverage = (
        round(len(processed_ids & expected_ids) / len(expected_ids), 4)
        if expected_ids else 0.0
    )

    return {
        "type": "bim_review_engine.phase5i_containment",
        "live_calls": 0,
        "items": rows,
        "summary": {
            "items": len(rows),
            "items_expected": len(expected_ids),
            "items_processed": len(processed_ids & expected_ids),
            "raw_error_claims": len(rejects),
            "genuine_positive_claims": len(preserves),
            "errors_rejected_by_validation": errors_rejected_by_validation,
            "errors_rejected_by_qualification": errors_rejected_by_qualification,
            "errors_preserved_as_provisional": sum(
                1 for r in rejects if r["present"]
                and r["validation_status"] in (VALID_UNVERIFIED_REF,)
                and not r["new_materialize"]
            ),
            "errors_reaching_final_findings_new": errors_reaching_final_new,
            "errors_reaching_final_findings_legacy_reconstruction": errors_reaching_final_legacy,
            "genuine_preserved_new": genuine_preserved_new,
            "genuine_suppressed_new": genuine_suppressed_new,
            "genuine_preserved_legacy_reconstruction": genuine_preserved_legacy,
            "coverage": coverage,
            "new_system": _metrics(rows, "new_materialize"),
            "legacy_reconstruction": _metrics(rows, "legacy_materialize"),
        },
        "legacy_note": (
            "legacy_* is a LIMITED APPROXIMATION of the pre-Phase-5H behaviour on the "
            "SAME raw payloads: it models the absence of the relationship-target "
            "grounding gate and the contextual-classification refusal, but it is not a "
            "run of the historical code. Its validation-status reconstruction is "
            "best-effort and the legacy false-positive count derives from the missing "
            "grounding gate, which is the behaviour Phase 5H actually added."
        ),
    }


# ---------------------------------------------------------------------------
# Holdout dataset evaluation through the real benchmark harness
# ---------------------------------------------------------------------------


def _case_rows(report) -> list[dict]:
    rows = []
    for r in report.results:
        if not r.ok:
            disposition = "transport_error"
        elif (r.observed or {}).get("truncated"):
            # A truncated response is never parsed, so ``schema_valid`` is False;
            # test truncation first so incomplete output is not mislabelled as a
            # schema error.
            disposition = "incomplete_truncated"
        elif not r.schema_valid:
            disposition = "schema_invalid"
        elif r.uncertain:
            disposition = "abstention_or_uncertain"
        elif r.correct:
            disposition = "correct"
        elif r.false_positive:
            disposition = "raw_error_false_positive"
        elif r.false_negative:
            disposition = "raw_error_false_negative"
        else:
            disposition = "incorrect"
        rows.append({
            "case_id": r.case_id,
            "task_kind": r.task_kind,
            "schema_valid": r.schema_valid,
            "correct": r.correct,
            "false_positive": r.false_positive,
            "false_negative": r.false_negative,
            "uncertain": r.uncertain,
            "disposition": disposition,
        })
    return rows


def evaluate_holdout_offline() -> dict:
    """Score the independent holdout with perfect and adversarial responders.

    The per-case ``disposition`` distinguishes a raw model error, a schema error,
    an abstention/uncertain outcome and a correct outcome, with actual
    denominators, alongside the aggregate counters.
    """
    from .benchmark import run_benchmark
    from .vision import ScriptedVisionProvider
    from .vision_qualification import reference_responders

    cases = vision_qualification_cases_holdout()
    perfect, flawed = reference_responders(cases)
    perfect_report = run_benchmark(
        cases, ScriptedVisionProvider(responder=perfect), mode="offline"
    )
    flawed_report = run_benchmark(
        cases, ScriptedVisionProvider(responder=flawed), mode="offline"
    )
    return {
        "type": "bim_review_engine.phase5i_holdout_eval",
        "fixture_count": len(cases),
        "perfect_responder": perfect_report.metrics()["totals"],
        "flawed_responder": flawed_report.metrics()["totals"],
        "perfect_cases": _case_rows(perfect_report),
        "flawed_cases": _case_rows(flawed_report),
    }


def full_evaluation() -> dict:
    """A serializable bundle of the whole Phase 5I offline evaluation."""
    return {
        "type": "bim_review_engine.phase5i_evaluation",
        "containment": evaluate_containment(),
        "holdout": evaluate_holdout_offline(),
    }


__all__ = [
    "UNTRUSTED_STATUSES",
    "ContainmentItem",
    "CONTAINMENT_ITEMS",
    "legacy_validate_status",
    "legacy_qualify",
    "evaluate_containment",
    "evaluate_holdout_offline",
    "full_evaluation",
]
