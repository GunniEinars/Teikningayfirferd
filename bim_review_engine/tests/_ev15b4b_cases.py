"""EV-15B-4b assistant golden — overview and coverage answer cases.

Captured BEFORE the conversion (see ``_ev15b4b_capture.py``). Every case calls the real
production function; ``run_case`` returns only the Icelandic text fields, so the golden is
an Icelandic-invariance contract, not a snapshot of unrelated facts. ``run_case_english``
renders the same messages in English after the conversion, and ``english_gaps`` names
Icelandic contract text that has no English message (a declared gap).

The branch cases call the answer builders directly with hand-built facts (every ``if`` and
every optional fragment is reached); the ``std_*`` cases run the published question through
``answer_question`` on the EV-15B-4a fixture and on the WP6 and CORE-AI-6 fixtures.
"""
from __future__ import annotations

from typing import Any

from bim_engine import review_assistant as ra
from tests import _ev15b4a_cases as base
from tests import test_core_ai_6_context_assistant as ai6
from tests import test_wp6_review_assistant as wp6


def _text(value: Any, *, lang: str = "is") -> str:
    if hasattr(value, "render"):
        return value.icelandic() if lang == "is" else value.render("en")
    return str(value)


def _render(value: Any, lang: str) -> Any:
    if isinstance(value, (list, tuple)):
        return [_render(item, lang) for item in value]
    if isinstance(value, dict):
        return {key: _render(item, lang) for key, item in value.items()}
    return _text(value, lang=lang)


# ---------------------------------------------------------------------------
# Facts builders (direct branch cases)
# ---------------------------------------------------------------------------


def _base_overview() -> dict[str, Any]:
    return {
        "findings": {
            "total": 0,
            "current": 0,
            "stale": 0,
            "pending_current": 0,
            "accepted_current": 0,
            "rejected_current": 0,
        },
        "comparisons": {"current": 0, "equal": 0, "stale": 0},
        "coverage": {
            "status": "fully_analyzed",
            "engineering_complete": True,
            "pages_evaluated": 5,
            "pages_total": 5,
        },
        "issue_groups": {},
        "scope_applied": None,
    }


def _merged(base: dict[str, Any], over: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for key, value in over.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merged(out[key], value)
        else:
            out[key] = value
    return out


def _overview(**over: Any) -> dict[str, Any]:
    text, _warnings = ra._overview_answer(_merged(_base_overview(), over))
    return {"answer_is": text}


def _base_coverage() -> dict[str, Any]:
    return {
        "status": "fully_analyzed",
        "pages_evaluated": 5,
        "pages_total": 5,
        "extraction": {"extracted": 5, "alternative_required": 0, "failed": 0},
        "identity": {
            "resolved_pages": 5,
            "ambiguous_pages": 0,
            "unresolved_pages": 0,
            "state": None,
            "limitation": None,
        },
        "ocr": {
            "required_pages": 0,
            "completed_pages": 0,
            "regions_total": 0,
            "regions_completed": 0,
            "annotations_total": 0,
            "geometry_corroborated": 0,
            "comparison_admitted": 0,
            "documentary_candidates": 0,
            "documentary_pages": 0,
            "documentary_corroborated": 0,
            "documentary_not_present": 0,
            "documentary_qualified": 0,
        },
        "native": {
            "status": "completed",
            "pairs_considered": 2,
            "pairs_refused": 0,
            "cross_view_pairs_admitted": 0,
            "cross_revision_pairs_admitted": 0,
            "refusal_counts": {},
        },
        "vlm": {
            "available": False,
            "status": "not_run",
            "status_label": "ekki keyrt",
            "note_is": None,
            "engineering_admitted": 0,
            "comparisons_created": 0,
            "findings_created": 0,
            "planned": 0,
            "model_calls": 0,
            "visual_candidates": 0,
        },
        "questions_open": 0,
        "engineering_complete": True,
        "engineering_gap_reasons": [],
        "source_freshness": {"stale": False, "verification_limited": False},
        "measurement_subjects": {},
        "opening_property": {},
        "comparison_pair_coverage": {},
    }


def _coverage(mode: str, *, finding_total: int = 0, **over: Any) -> dict[str, Any]:
    cov = _merged(_base_coverage(), over)
    text, _warnings = ra._coverage_answer(
        {"coverage": cov, "findings": {"total": finding_total}}, mode
    )
    return {"answer_is": text}


def _label(status: str) -> dict[str, Any]:
    return {"text": ra._coverage_label_msg(status)}


def _pages(status: str, evaluated: int, total: int) -> dict[str, Any]:
    return {"text": ra._coverage_pages_phrase_msg(status, evaluated, total)}


def _warnings(**over: Any) -> dict[str, Any]:
    base_facts = {
        "scope": {"run_status": "completed"},
        "coverage": {"source_freshness": {"stale": False, "verification_limited": False}},
    }
    return {"warnings": ra._scope_warnings_msg(_merged(base_facts, over))}


def _freshness(**over: Any) -> dict[str, Any]:
    message = ra._freshness_suffix_msg(
        {
            "source_freshness": _merged(
                {"stale": False, "verification_limited": False}, over
            )
        }
    )
    return {"text": message if message is not None else ""}


def _gap(reasons: list[str]) -> dict[str, Any]:
    message = ra._engineering_gap_msg(reasons)
    return {"text": message if message is not None else ""}


def _breakdown(summary: dict[str, Any], include_zero: bool = False) -> dict[str, Any]:
    return {
        "text": ra._comparison_breakdown_msg(summary, include_zero=include_zero)
    }


def _qualifier(summary: dict[str, Any]) -> dict[str, Any]:
    message = ra._comparison_claim_qualifier_msg(summary)
    return {"text": message if message is not None else ""}


_COVERAGE_MODES = {
    "coverage.ocr": "ocr",
    "coverage.vlm": "vlm",
    "coverage.why_not_compared": "why_not_compared",
    "coverage.limitations": "limitations",
}


def _std(contract: dict[str, Any], intent_id: str, project_id: str) -> dict[str, Any]:
    question = next(
        item["question"] for item in ra.SUPPORTED_INTENTS if item["id"] == intent_id
    )
    interpretation = ra.interpret_question(question, contract)
    assert interpretation["intent"] == intent_id, interpretation
    facts = ra.retrieve_facts(contract, interpretation)
    if intent_id == "overview.summary":
        text, _warnings = ra._overview_answer(facts)
    else:
        text, _warnings = ra._coverage_answer(facts, _COVERAGE_MODES[intent_id])
    return {"answer_is": text}


def _wp6_contract(with_findings: bool) -> dict[str, Any]:
    if with_findings:
        return wp6._contract(
            findings=[wp6._finding(1)],
            comparisons=[wp6._comparison(1, state="comparable_equal")],
        )
    return wp6._contract()


def _ai6_contract() -> dict[str, Any]:
    return ai6._contract(
        findings=[
            ai6._finding(5),
            ai6._finding(6, status="rejected"),
            ai6._finding(7, status="accepted", severity="warning"),
            ai6._finding(8, stale=True),
            ai6._finding(9, with_evidence=False),
        ],
        comparisons=[
            ai6._comparison(3),
            ai6._comparison(4, state="comparable_different", target_value="1510"),
            ai6._comparison(5, state="not_comparable"),
            ai6._comparison(6, stale=True),
        ],
    )


# ---------------------------------------------------------------------------
# Case table
# ---------------------------------------------------------------------------

_CASES = {
    # -- overview branches ------------------------------------------------
    "ov_empty": lambda: _overview(),
    "ov_total_one": lambda: _overview(
        findings={"total": 1, "current": 1, "pending_current": 1},
        comparisons={"current": 1, "equal": 1},
    ),
    "ov_total_many": lambda: _overview(
        findings={
            "total": 5,
            "current": 4,
            "stale": 1,
            "pending_current": 2,
            "accepted_current": 1,
            "rejected_current": 1,
        },
        comparisons={"current": 3, "equal": 1, "different": 2},
    ),
    "ov_groups_compiled": lambda: _overview(
        findings={"total": 5, "current": 5, "pending_current": 5},
        issue_groups={"distinct": 2, "compiled_documents": 1},
        comparisons={"current": 1, "equal": 1},
    ),
    "ov_comparisons_stale": lambda: _overview(
        comparisons={"current": 0, "stale": 2},
    ),
    "ov_grid_admitted": lambda: _overview(
        comparisons={"current": 2, "equal": 2},
        coverage={
            "measurement_subjects": {"grid_axis_span": 4, "distinct_identities": 3},
            "native": {
                "grid_correspondence_pairs_admitted": 2,
                "grid_correspondence_systems_confirmed": 2,
                "grid_correspondence_value_independent_systems_confirmed": 1,
                "grid_correspondence_value_independent_pairs_admitted": 1,
                "grid_correspondence_different_comparisons": 1,
            },
        },
    ),
    "ov_grid_systems": lambda: _overview(
        comparisons={"current": 2, "equal": 2},
        coverage={
            "measurement_subjects": {"grid_axis_span": 4, "distinct_identities": 3},
            "native": {
                "grid_correspondence_pairs_admitted": 2,
                "grid_correspondence_systems_confirmed": 2,
                "grid_correspondence_value_independent_systems_confirmed": 0,
                "grid_correspondence_different_comparisons": 0,
            },
        },
    ),
    "ov_grid_unadmitted": lambda: _overview(
        comparisons={"current": 2, "equal": 2},
        coverage={
            "measurement_subjects": {"grid_axis_span": 4, "distinct_identities": 3},
            "native": {"grid_correspondence_pairs_admitted": 0},
        },
    ),
    "ov_chain": lambda: _overview(
        comparisons={"current": 1, "equal": 1},
        coverage={
            "dimension_chain": {
                "qualified_chains": 3,
                "consistent_exact": 2,
                "consistent_within_rounding": 1,
                "arithmetic_disagreements": 1,
                "raster_qualified_chains": 1,
                "status": "completed",
            }
        },
    ),
    "ov_chain_clean": lambda: _overview(
        comparisons={"current": 1, "equal": 1},
        coverage={
            "dimension_chain": {
                "qualified_chains": 2,
                "consistent_exact": 2,
                "consistent_within_rounding": 0,
                "arithmetic_disagreements": 0,
                "raster_qualified_chains": 0,
                "status": "completed",
            }
        },
    ),
    "ov_chain_none": lambda: _overview(
        comparisons={"current": 1, "equal": 1},
        coverage={"dimension_chain": {"qualified_chains": 0, "status": "not_applicable"}},
    ),
    "ov_foundation": lambda: _overview(
        comparisons={"current": 1, "equal": 1},
        coverage={
            "foundation_pad": {
                "completed_checks": 4,
                "type_definitions": 2,
                "consistent": 3,
                "inconsistent": 1,
            }
        },
    ),
    "ov_foundation_clean": lambda: _overview(
        comparisons={"current": 1, "equal": 1},
        coverage={
            "foundation_pad": {
                "completed_checks": 3,
                "type_definitions": 2,
                "consistent": 3,
                "inconsistent": 0,
            }
        },
    ),
    "ov_foundation_partial": lambda: _overview(
        comparisons={"current": 1, "equal": 1},
        coverage={"foundation_pad": {"completed_checks": 0, "status": "partial"}},
    ),
    "ov_opening": lambda: _overview(
        comparisons={"current": 1, "equal": 1},
        coverage={
            "opening_schedule": {
                "completed_checks": 5,
                "types_defined": 3,
                "consistent": 4,
                "inconsistent": 1,
            }
        },
    ),
    "ov_opening_partial": lambda: _overview(
        comparisons={"current": 1, "equal": 1},
        coverage={"opening_schedule": {"completed_checks": 0, "status": "partial"}},
    ),
    "ov_opening_property": lambda: _overview(
        comparisons={"current": 1, "equal": 1},
        coverage={
            "opening_property": {
                "completed_checks": 3,
                "distinct_claims": 2,
                "consistent": 2,
                "inconsistent": 1,
                "incompatible_basis_pairs": 1,
                "incompatible_basis_claims": 1,
            }
        },
    ),
    "ov_opening_property_clean": lambda: _overview(
        comparisons={"current": 1, "equal": 1},
        coverage={
            "opening_property": {
                "completed_checks": 2,
                "distinct_claims": 1,
                "consistent": 2,
                "inconsistent": 0,
                "incompatible_basis_pairs": 0,
            }
        },
    ),
    "ov_level": lambda: _overview(
        comparisons={"current": 1, "equal": 1},
        coverage={
            "level_consistency": {
                "completed_checks": 4,
                "pages_with_level_sets": 3,
                "consistent": 3,
                "inconsistent": 1,
            }
        },
    ),
    "ov_level_partial": lambda: _overview(
        comparisons={"current": 1, "equal": 1},
        coverage={"level_consistency": {"completed_checks": 0, "pages_with_level_sets": 3}},
    ),
    "ov_gap": lambda: _overview(
        comparisons={"current": 1, "equal": 1},
        coverage={
            "engineering_complete": False,
            "engineering_gap_reasons": [
                "alternative_read_required",
                "ocr_evidence_advisory",
                "native_failed",
                "native_incomplete",
                "cross_comparison_limited",
                "project_property_limited",
                "engineering_rules_partial",
                "v2_partial_coverage",
                "custom_reason",
            ],
        },
    ),
    "ov_gap_empty": lambda: _overview(
        comparisons={"current": 1, "equal": 1},
        coverage={"engineering_complete": False, "engineering_gap_reasons": []},
    ),
    "ov_caveat_no_equal": lambda: _overview(
        comparisons={"current": 2, "equal": 0},
        coverage={"foundation_pad": {"completed_checks": 0, "consistent": 0}},
    ),
    "ov_caveat_partial": lambda: _overview(
        comparisons={"current": 1, "equal": 1},
        coverage={"status": "partially_analyzed", "engineering_complete": False},
    ),
    "ov_scope_drawing": lambda: _overview(
        comparisons={"current": 1, "equal": 1},
        scope_applied={"kind": "drawing", "label": "C50.137"},
    ),
    "ov_scope_mark": lambda: _overview(
        comparisons={"current": 1, "equal": 1},
        scope_applied={"kind": "mark", "label": "U2"},
    ),
    "ov_status_unknown": lambda: _overview(
        comparisons={"current": 1, "equal": 1},
        coverage={"status": "weird_state"},
    ),
    # -- coverage status labels and the pages phrase ----------------------
    "label_fully_analyzed": lambda: _label("fully_analyzed"),
    "label_analyzed_with_findings": lambda: _label("analyzed_with_findings"),
    "label_analyzed_with_no_reportable_findings": lambda: _label(
        "analyzed_with_no_reportable_findings"
    ),
    "label_partially_analyzed": lambda: _label("partially_analyzed"),
    "label_not_analyzed": lambda: _label("not_analyzed"),
    "label_not_evaluated": lambda: _label("not_evaluated"),
    "label_not_run": lambda: _label("not_run"),
    "label_failed": lambda: _label("failed"),
    "label_completed": lambda: _label("completed"),
    "label_paused": lambda: _label("paused"),
    "label_stopped": lambda: _label("stopped"),
    "label_interrupted": lambda: _label("interrupted"),
    "label_unknown": lambda: _label("weird_state"),
    "pages_normal": lambda: _pages("fully_analyzed", 5, 5),
    "pages_legacy": lambda: _pages("not_evaluated", 0, 116),
    # -- scope warnings and source freshness -----------------------------
    "warn_stale": lambda: _warnings(
        coverage={"source_freshness": {"stale": True, "verification_limited": False}}
    ),
    "warn_verification": lambda: _warnings(
        coverage={"source_freshness": {"stale": False, "verification_limited": True}}
    ),
    "warn_run_status": lambda: _warnings(scope={"run_status": "paused"}),
    "warn_none": lambda: _warnings(),
    "fresh_stale": lambda: _freshness(stale=True),
    "fresh_limited": lambda: _freshness(verification_limited=True),
    "fresh_none": lambda: _freshness(),
    # -- engineering-gap fragments ---------------------------------------
    "gap_empty": lambda: _gap([]),
    "gap_unknown_native": lambda: _gap(["native_queued"]),
    "gap_unknown_generic": lambda: _gap(["some_other_reason"]),
    # -- comparison fragments --------------------------------------------
    "breakdown_default": lambda: _breakdown(
        {"equal": 2, "different": 1, "not_comparable": 0}
    ),
    "breakdown_include_zero": lambda: _breakdown({"equal": 1}, include_zero=True),
    "breakdown_empty": lambda: _breakdown({}),
    "qualifier_distinct": lambda: _qualifier(
        {"current": 4, "distinct_claims": 2, "by_scope": {}}
    ),
    "qualifier_type_level": lambda: _qualifier(
        {"current": 3, "distinct_claims": 3, "by_scope": {"type_level": 3}}
    ),
    "qualifier_project_property": lambda: _qualifier(
        {
            "current": 3,
            "distinct_claims": 3,
            "by_scope": {"project_scoped_explicit_property": 2},
        }
    ),
    "qualifier_none": lambda: _qualifier(
        {"current": 2, "distinct_claims": 2, "by_scope": {"type_level": 1}}
    ),
    # -- coverage.ocr branches -------------------------------------------
    "ocr_none": lambda: _coverage("ocr"),
    "ocr_prior": lambda: _coverage(
        "ocr", ocr={"required_pages": 0, "annotations_total": 2}
    ),
    "ocr_required_zero_completed": lambda: _coverage(
        "ocr", ocr={"required_pages": 3, "completed_pages": 0}
    ),
    "ocr_one_one": lambda: _coverage(
        "ocr", ocr={"required_pages": 1, "completed_pages": 1}
    ),
    "ocr_many": lambda: _coverage(
        "ocr",
        ocr={
            "required_pages": 3,
            "completed_pages": 2,
            "regions_total": 10,
            "regions_completed": 4,
        },
    ),
    "ocr_annotations_one": lambda: _coverage(
        "ocr",
        ocr={
            "required_pages": 1,
            "completed_pages": 1,
            "annotations_total": 1,
            "geometry_corroborated": 1,
            "comparison_admitted": 1,
        },
    ),
    "ocr_annotations_many": lambda: _coverage(
        "ocr",
        ocr={
            "required_pages": 2,
            "completed_pages": 2,
            "annotations_total": 3,
            "geometry_corroborated": 2,
            "comparison_admitted": 1,
        },
    ),
    "ocr_annotations_zero": lambda: _coverage(
        "ocr", ocr={"required_pages": 1, "completed_pages": 1}
    ),
    "ocr_documentary_qualified": lambda: _coverage(
        "ocr", ocr={"required_pages": 1, "completed_pages": 1, "documentary_qualified": 2}
    ),
    # -- coverage.vlm branches -------------------------------------------
    "vlm_unavailable_note": lambda: _coverage(
        "vlm", vlm={"note_is": "Staðbundin myndgreining var ekki keyrð (prófunartexti 4b)."}
    ),
    "vlm_unavailable_no_note": lambda: _coverage("vlm"),
    "vlm_not_applicable": lambda: _coverage(
        "vlm",
        vlm={
            "available": True,
            "status": "not_applicable",
            "status_label": "ekki viðeigandi",
            "model_calls": 0,
        },
    ),
    "vlm_failed": lambda: _coverage(
        "vlm",
        vlm={
            "available": True,
            "status": "failed",
            "status_label": "mistókst",
            "model_calls": 0,
            "visual_candidates": 2,
        },
    ),
    "vlm_not_used_other": lambda: _coverage(
        "vlm",
        vlm={"available": True, "status": "paused", "status_label": "í bið", "model_calls": 0},
    ),
    "vlm_used_zero_admitted": lambda: _coverage(
        "vlm",
        vlm={
            "available": True,
            "status": "completed",
            "status_label": "lokið",
            "model_calls": 2,
            "planned": 3,
            "visual_candidates": 4,
        },
    ),
    "vlm_used_admitted": lambda: _coverage(
        "vlm",
        vlm={
            "available": True,
            "status": "completed",
            "status_label": "lokið",
            "model_calls": 2,
            "planned": 2,
            "visual_candidates": 2,
            "engineering_admitted": 1,
            "comparisons_created": 1,
            "findings_created": 1,
        },
    ),
    "vlm_used_not_completed": lambda: _coverage(
        "vlm",
        vlm={
            "available": True,
            "status": "paused",
            "status_label": "í bið",
            "model_calls": 1,
            "planned": 2,
        },
    ),
    # -- coverage.why_not_compared branches ------------------------------
    "wnc_no_status": lambda: _coverage("why_not_compared", native={"status": None}),
    "wnc_not_completed": lambda: _coverage(
        "why_not_compared", native={"status": "failed"}
    ),
    "wnc_none_found": lambda: _coverage(
        "why_not_compared", native={"status": "completed", "pairs_considered": 0}
    ),
    "wnc_pairs": lambda: _coverage(
        "why_not_compared",
        native={"pairs_considered": 6, "pairs_refused": 4},
    ),
    "wnc_cross_view": lambda: _coverage(
        "why_not_compared", native={"cross_view_pairs_admitted": 2}
    ),
    "wnc_cross_revision": lambda: _coverage(
        "why_not_compared", native={"cross_revision_pairs_admitted": 3}
    ),
    "wnc_grid_admitted": lambda: _coverage(
        "why_not_compared",
        measurement_subjects={"grid_axis_span": 4, "distinct_identities": 2},
        native={
            "grid_correspondence_pairs_admitted": 2,
            "grid_correspondence_systems_confirmed": 2,
            "grid_correspondence_value_independent_systems_confirmed": 1,
            "grid_correspondence_different_comparisons": 1,
        },
    ),
    "wnc_grid_unadmitted": lambda: _coverage(
        "why_not_compared",
        measurement_subjects={"grid_axis_span": 4},
        native={"grid_correspondence_pairs_admitted": 0},
    ),
    "wnc_pair_not_eligible": lambda: _coverage(
        "why_not_compared", comparison_pair_coverage={"pairs_not_eligible": 3}
    ),
    "wnc_ocr": lambda: _coverage(
        "why_not_compared",
        ocr={"annotations_total": 5, "comparison_admitted": 2},
    ),
    "wnc_refusals": lambda: _coverage(
        "why_not_compared", native={"refusal_counts": {"ambiguous": 2, "stale": 1}}
    ),
    "wnc_alternative": lambda: _coverage(
        "why_not_compared", extraction={"alternative_required": 2}
    ),
    "wnc_gap": lambda: _coverage(
        "why_not_compared",
        engineering_complete=False,
        engineering_gap_reasons=["native_failed"],
    ),
    "wnc_freshness": lambda: _coverage(
        "why_not_compared",
        source_freshness={"stale": True, "verification_limited": False},
    ),
    # -- coverage.limitations branches -----------------------------------
    "lim_alternative_one": lambda: _coverage(
        "limitations", extraction={"alternative_required": 1}
    ),
    "lim_alternative_many": lambda: _coverage(
        "limitations", extraction={"alternative_required": 3}
    ),
    "lim_failed_one": lambda: _coverage("limitations", extraction={"failed": 1}),
    "lim_failed_many": lambda: _coverage("limitations", extraction={"failed": 4}),
    "lim_ambiguous_one": lambda: _coverage(
        "limitations", identity={"ambiguous_pages": 1}
    ),
    "lim_ambiguous_many": lambda: _coverage(
        "limitations", identity={"ambiguous_pages": 2}
    ),
    "lim_unresolved_one": lambda: _coverage(
        "limitations", identity={"unresolved_pages": 1}
    ),
    "lim_unresolved_many": lambda: _coverage(
        "limitations", identity={"unresolved_pages": 3}
    ),
    "lim_identity_low": lambda: _coverage(
        "limitations",
        identity={
            "state": "identity_low",
            "limitation": "Aðeins hluti teikninga hefur lesið auðkenni.",
        },
    ),
    "lim_identity_low_without_text": lambda: _coverage(
        "limitations", identity={"state": "identity_low", "limitation": None}
    ),
    "lim_ocr_pages": lambda: _coverage(
        "limitations", ocr={"required_pages": 3, "completed_pages": 2}
    ),
    "lim_ocr_annotations_one": lambda: _coverage(
        "limitations",
        ocr={
            "annotations_total": 1,
            "geometry_corroborated": 1,
            "comparison_admitted": 1,
        },
    ),
    "lim_ocr_annotations_many": lambda: _coverage(
        "limitations",
        ocr={
            "annotations_total": 3,
            "geometry_corroborated": 2,
            "comparison_admitted": 1,
        },
    ),
    "lim_documentary": lambda: _coverage(
        "limitations",
        ocr={
            "documentary_candidates": 4,
            "documentary_pages": 2,
            "documentary_corroborated": 3,
            "documentary_not_present": 1,
        },
    ),
    "lim_documentary_qualified": lambda: _coverage(
        "limitations", ocr={"documentary_qualified": 2}
    ),
    "lim_native_not_completed": lambda: _coverage(
        "limitations", native={"status": "interrupted"}
    ),
    "lim_native_none": lambda: _coverage(
        "limitations", native={"status": "completed", "pairs_considered": 0}
    ),
    "lim_refused_one": lambda: _coverage(
        "limitations", native={"status": "completed", "pairs_refused": 1}
    ),
    "lim_refused_many": lambda: _coverage(
        "limitations", native={"status": "completed", "pairs_refused": 4}
    ),
    "lim_opening_property": lambda: _coverage(
        "limitations",
        opening_property={
            "completed_checks": 3,
            "distinct_claims": 2,
            "consistent": 2,
            "inconsistent": 1,
            "incompatible_basis_pairs": 0,
            "incompatible_basis_claims": 0,
        },
    ),
    "lim_opening_property_basis": lambda: _coverage(
        "limitations",
        opening_property={
            "completed_checks": 3,
            "distinct_claims": 2,
            "consistent": 2,
            "inconsistent": 1,
            "incompatible_basis_pairs": 1,
            "incompatible_basis_claims": 1,
        },
    ),
    "lim_questions_one": lambda: _coverage("limitations", questions_open=1),
    "lim_questions_many": lambda: _coverage("limitations", questions_open=2),
    "lim_vlm_used": lambda: _coverage(
        "limitations",
        vlm={"available": True, "model_calls": 3, "engineering_admitted": 1},
    ),
    "lim_vlm_not_used": lambda: _coverage("limitations"),
    "lim_gap": lambda: _coverage(
        "limitations",
        engineering_complete=False,
        engineering_gap_reasons=["v2_partial_coverage"],
    ),
    "lim_closing_with_findings": lambda: _coverage(
        "limitations", finding_total=2
    ),
    "lim_closing_without_findings": lambda: _coverage("limitations"),
    "lim_freshness": lambda: _coverage(
        "limitations",
        source_freshness={"stale": False, "verification_limited": True},
    ),
    # -- the published questions on the standard fixture contracts --------
    "std_ov_full": lambda: _std(base.contract(), "overview.summary", "prj-test"),
    "std_ov_empty": lambda: _std(
        base.contract(with_findings=False), "overview.summary", "prj-test"
    ),
    "std_coverage_limitations": lambda: _std(
        base.contract(), "coverage.limitations", "prj-test"
    ),
    "std_coverage_ocr": lambda: _std(base.contract(), "coverage.ocr", "prj-test"),
    "std_wp6_ov_full": lambda: _std(
        _wp6_contract(True), "overview.summary", "prj-test"
    ),
    "std_wp6_ov_empty": lambda: _std(
        _wp6_contract(False), "overview.summary", "prj-test"
    ),
    "std_wp6_coverage_ocr": lambda: _std(
        _wp6_contract(True), "coverage.ocr", "prj-test"
    ),
    "std_ai6_ov": lambda: _std(_ai6_contract(), "overview.summary", "prj-1"),
}

NAMES = tuple(_CASES)

#: Icelandic contract text embedded as an untranslated gap (no English message exists).
_ENGLISH_GAPS = {
    "vlm_unavailable_note": ["Staðbundin myndgreining var ekki keyrð (prófunartexti 4b)."],
    "lim_identity_low": ["Aðeins hluti teikninga hefur lesið auðkenni."],
}


def run_case(name: str) -> dict[str, Any]:
    return _render(_CASES[name](), "is")


def run_case_english(name: str) -> dict[str, Any]:
    return _render(_CASES[name](), "en")


def english_gaps(name: str) -> list[str]:
    return list(_ENGLISH_GAPS.get(name, ()))
