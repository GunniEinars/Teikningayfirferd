"""Deterministic branch cases for EV-15B-3a (PDF limitations and execution status).

Each case calls the real, un-converted producer with a synthetic data mapping and
returns the Icelandic texts it emits. The golden captured BEFORE the conversion
proves that ``locale="is"`` still reproduces them byte for byte. No database, no
drawing, no network: every input is a hand-built mapping.

Cases are grouped by the function under test so a failing branch is named.
"""
from __future__ import annotations

import copy


def _data(**over) -> dict:
    base = {
        "ai": {},
        "analysis": {},
        "analysis_mode": {},
        "analysis_coverage": {},
        "native_dimension_comparison": {},
        "source_freshness": {},
        "comparisons": {},
        "inventory": {},
        "drawing_set_review": {},
        "review_history": {"audit_events_available": True},
        "scope": {"locale": "is"},
    }
    base.update(over)
    return base


def _v1(**over) -> dict:
    full = {
        "available": True,
        "tasks_total": 5,
        "tasks_failed": 2,
        "pages_total": 10,
        "pages_failed": 0,
        "pages_not_full": 0,
    }
    full.update(over)
    return {"full_visual": full}


def _lines(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    data = copy.deepcopy(_LIMITATION_DATA[name])
    data.setdefault("scope", {})["locale"] = locale
    out = rp._limitations(data)
    return {f"{i:02d}": text for i, text in enumerate(out)}


def _execution(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    data, run_detail = _STATUS_DATA[name]
    data = copy.deepcopy(data)
    data.setdefault("scope", {})["locale"] = locale
    result = rp._execution_status_projection(data, {}, run_detail)
    return {
        "execution_status": result["execution_status"],
        "execution_label": result["execution_label"],
        "coverage": result["coverage"],
    }


def _callout(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    data, run_detail = _STATUS_DATA[name]
    data = copy.deepcopy(data)
    data.setdefault("scope", {})["locale"] = locale
    execution = rp._execution_status_projection(data, {}, run_detail)
    text = rp._v1_visual_callout(execution)
    return {"callout": "" if text is None else text}


def _provider_lines(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    data = copy.deepcopy(_PROVIDER_DATA[name])
    data.setdefault("scope", {})["locale"] = locale
    out = rp._provider_limitation_lines(data)
    return {f"{i:02d}": text for i, text in enumerate(out)}


def _provider_label(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    return {"label": rp._provider_mode_label(_PROVIDER_DATA[name]["ai"], locale)}


def _source_callout(name: str, locale: str = "is") -> dict[str, str]:
    from bim_engine import report_pdf as rp

    text = rp._source_verification_callout(_FRESHNESS_DATA[name], locale)
    return {"callout": "" if text is None else text}


# -- _limitations branches ----------------------------------------------------
_LIMITATION_DATA = {
    "base": _data(),
    "provider_origin": _data(ai={"provider_used": True}),
    "provider_findings_only": _data(ai={"visual_findings": 2}),
    "coverage_promoted": _data(
        analysis_coverage={
            "limitations": [
                "local OCR inference(s) exceeded the hard wall-clock limit on 3 pages",
                "another unrelated coverage sentence",
            ],
            "ocr_documentary_qualification": {
                "state": "could_not_check",
                "limitation": "R-D2 could not check the documentary references",
            },
            "identity_coverage": {
                "state": "identity_low",
                "limitation": "identity coverage is low",
            },
        }
    ),
    "coverage_timeout_first": _data(
        analysis_coverage={
            "limitations": ["OCR inference exceeded the limit on 1 page"],
        }
    ),
    "cross_view_failed": _data(
        native_dimension_comparison={
            "cross_view_status": "failed",
            "cross_view_reason": "reader failed",
        }
    ),
    "cross_view_stopped": _data(
        native_dimension_comparison={
            "cross_view_status": "stopped",
            "cross_view_reason": "operator stop",
        }
    ),
    "cross_view_other": _data(
        native_dimension_comparison={"cross_view_status": "interrupted"}
    ),
    "native_completed_refusals": _data(
        native_dimension_comparison={
            "status": "completed",
            "refusal_counts": {"a": 2, "b": 1},
            "cross_view_quarantined_candidates": 2,
            "cross_view_refusal_events": 5,
            "pairs_suppressed_by_subject_anchor": 3,
            "cross_revision_status": "completed",
            "cross_revision_pairs_admitted": 3,
            "cross_revision_different_comparisons": 2,
            "cross_revision_pairs_refused": 4,
            "cross_revision_refusal_counts": {
                "subject_local_unproven": 1,
                "printed_identity_ocr_supported": 2,
            },
            "cross_revision_quarantined_candidates": 1,
        }
    ),
    "native_completed_no_difference": _data(
        native_dimension_comparison={
            "status": "completed",
            "cross_revision_status": "completed",
            "cross_revision_pairs_admitted": 2,
            "cross_revision_different_comparisons": 0,
        }
    ),
    "native_cross_revision_gap": _data(
        native_dimension_comparison={
            "status": "completed",
            "cross_revision_status": "failed",
        }
    ),
    "native_not_completed": _data(
        native_dimension_comparison={"status": "failed", "reason": "no pairs"}
    ),
    "native_not_completed_no_reason": _data(
        native_dimension_comparison={"status": "stopped"}
    ),
    "overall_partial": _data(
        analysis_coverage={"overall_status": "partially_analyzed"}
    ),
    "overall_not_analyzed": _data(
        analysis_coverage={"overall_status": "not_analyzed"}
    ),
    "legacy_history": _data(review_history={"audit_events_available": False}),
    "freshness_stale": _data(
        source_freshness={
            "stale": True,
            "changed_files": ["a.pdf"],
            "missing_files": ["b.pdf", "c.pdf"],
            "unreadable_files": [],
            "limitations": ["a source limitation"],
        }
    ),
    "freshness_limited": _data(
        source_freshness={
            "verification_limited": True,
            "source_root_available": True,
            "limitations": ["a verification limitation"],
        }
    ),
    "v2_incomplete": _data(
        analysis_mode={"v2": {"engineering_complete": False, "unresolved_mandatory": 4}}
    ),
    "extraction_partial": _data(
        inventory={
            "total_pages": 10,
            "processed_pages": 8,
            "incomplete_pages": 2,
            "failed_pages": 1,
            "alternative_required_pages": 2,
            "files": [
                {"disposition": "processed"},
                {"disposition": "failed"},
            ],
            "occurrence_authoritative": True,
            "reconciliation": {
                "unsupported_inputs": 1,
                "corrupted_unreadable_inputs": 1,
                "duplicate_content_inputs": 1,
            },
        }
    ),
    "inventory_non_authoritative": _data(
        inventory={
            "files": [
                {"status": "extracted", "drawing_identifier": "X", "needs_alternative": False},
                {"status": "extracted", "drawing_identifier": "", "needs_alternative": False},
                {"status": "extracted", "drawing_identifier": "Y", "needs_alternative": True},
            ],
            "occurrence_authoritative": False,
        }
    ),
    "review_available": _data(
        drawing_set_review={"available": True, "counts": {"review_groups": 2}}
    ),
    "review_reason": _data(
        drawing_set_review={"available": False, "reason": "review could not load"}
    ),
    "v1_lines_completed_with_failures": _data(
        analysis_mode={"v1": {"full_visual": _v1()["full_visual"], "execution_status": "completed_with_failures"}}
    ),
    "v1_lines_not_full": _data(
        analysis_mode={
            "v1": {
                "full_visual": _v1(pages_not_full=3)["full_visual"],
                "execution_status": "completed_with_failures",
            }
        }
    ),
}


# -- _execution_status_projection / _v1_visual_callout branches ---------------
def _status(data: dict, run_detail: dict | None = None):
    return data, dict(run_detail or {"status": "completed"})


_STATUS_DATA = {
    "v2_failed": _status({"analysis_mode": {"v2": {"execution_status": "failed"}}}),
    "v2_interrupted": _status(
        {"analysis_mode": {"v2": {"durable_status": "interrupted"}}}
    ),
    "v2_stopped": _status({"analysis_mode": {"v2": {"durable_status": "cancelled"}}}),
    "v2_paused": _status({"analysis_mode": {"v2": {"durable_status": "pausing"}}}),
    "v2_running": _status({"analysis_mode": {"v2": {"durable_status": "planned"}}}),
    "v2_engineering_complete": _status(
        {"analysis_mode": {"v2": {"engineering_complete": True}}}
    ),
    "v2_partial_unresolved": _status(
        {"analysis_mode": {"v2": {"unresolved_mandatory": 4}}}
    ),
    "raw_failed": _status({}, {"status": "failed"}),
    "raw_interrupted": _status({}, {"status": "interrupted"}),
    "raw_stopped": _status({}, {"status": "stopped"}),
    "raw_paused": _status({}, {"status": "paused"}),
    "raw_running": _status({}, {"status": "running"}),
    "raw_incomplete": _status({}, {"status": "preparing"}),
    "v1_failed": _status(
        {"analysis_mode": {"v1": {**_v1(), "execution_status": "failed"}}}
    ),
    "v1_interrupted": _status(
        {"analysis_mode": {"v1": {**_v1(), "execution_status": "interrupted"}}}
    ),
    "v1_stopped": _status(
        {"analysis_mode": {"v1": {**_v1(), "execution_status": "stopped"}}}
    ),
    "v1_paused": _status(
        {"analysis_mode": {"v1": {**_v1(), "execution_status": "paused"}}}
    ),
    "v1_running": _status(
        {"analysis_mode": {"v1": {**_v1(), "execution_status": "running"}}}
    ),
    "v1_failures_pages_failed": _status(
        {
            "analysis_mode": {
                "v1": {
                    "full_visual": _v1(pages_failed=1)["full_visual"],
                    "execution_status": "completed_with_failures",
                }
            }
        }
    ),
    "v1_failures_not_full": _status(
        {
            "analysis_mode": {
                "v1": {
                    "full_visual": _v1(pages_not_full=3)["full_visual"],
                    "execution_status": "completed_with_failures",
                }
            }
        }
    ),
    "v1_unknown": _status(
        {"analysis_mode": {"v1": {**_v1(), "execution_status": "unknown"}}}
    ),
    "v1_completed_with_limits": _status(
        {
            "analysis_mode": {
                "v1": {
                    "full_visual": _v1(pages_not_full=4)["full_visual"],
                    "execution_status": "completed_with_limits",
                }
            }
        }
    ),
    "coverage_fully_analyzed": _status(
        {"analysis_coverage": {"overall_status": "fully_analyzed"}}
    ),
    "coverage_with_findings": _status(
        {"analysis_coverage": {"overall_status": "analyzed_with_findings"}}
    ),
    "coverage_no_findings": _status(
        {"analysis_coverage": {"overall_status": "analyzed_with_no_reportable_findings"}}
    ),
    "coverage_partial": _status(
        {"analysis_coverage": {"overall_status": "partially_analyzed"}}
    ),
    "coverage_not_analyzed": _status(
        {"analysis_coverage": {"overall_status": "not_analyzed"}}
    ),
    "coverage_not_evaluated": _status(
        {"analysis_coverage": {"overall_status": "not_evaluated"}}
    ),
    "coverage_unknown_status": _status(
        {"analysis_coverage": {"overall_status": "something_else"}}
    ),
    "cross_view_gap_partial": _status(
        {
            "analysis_mode": {"v1": {**_v1(), "execution_status": "failed"}},
            "native_dimension_comparison": {"cross_view_status": "failed"},
        }
    ),
    "cross_view_gap_nonpartial": _status(
        {"native_dimension_comparison": {"cross_view_status": "stopped"}}
    ),
    "cross_view_gap_other": _status(
        {"native_dimension_comparison": {"cross_view_status": "aborted"}}
    ),
    "plain_completed": _status({}),
}


# -- provider limitation lines / mode label ----------------------------------
_PROVIDER_DATA = {
    "external_responses": _data(
        ai={
            "provider_state": "external_confirmed",
            "external_provider_responses": 4,
            "provider_names": ["Provider One", "Provider Two"],
            "live_requests": 4,
        },
        analysis={"model": "model-x"},
    ),
    "external_requests_only": _data(
        ai={
            "provider_state": "external_confirmed",
            "external_provider_responses": None,
            "live_requests": 3,
        }
    ),
    "attempted_refused": _data(
        ai={
            "provider_state": "attempted_refused_locally",
            "local_refused_provider_responses": 2,
        },
        analysis={"model": "model-y"},
    ),
    "scripted_local": _data(ai={"provider_state": "scripted_local"}),
    "offline_local_model": _data(
        ai={"provider_state": "offline_local"}, analysis={"model": "model-z"}
    ),
    "offline_local_no_model": _data(ai={"provider_state": "offline_local"}),
    "configured_not_invoked": _data(
        ai={"provider_state": "configured_not_invoked"},
        analysis={"model": "model-q"},
    ),
    "configured_not_invoked_no_model": _data(
        ai={"provider_state": "configured_not_invoked"}
    ),
    "no_visual_pass": _data(ai={"provider_state": "no_visual_pass"}),
    "unknown_state": _data(ai={"provider_state": "unknown"}),
}


# -- source verification callout ---------------------------------------------
_FRESHNESS_DATA = {
    "root_unavailable": {
        "verification_limited": True,
        "source_root_available": False,
    },
    "partly_unverifiable": {
        "verification_limited": True,
        "source_root_available": True,
    },
    "not_limited": {"verification_limited": False},
    "empty": {},
}


CASES = {}
for _name in _LIMITATION_DATA:
    CASES[f"limitations_{_name}"] = (lambda locale="is", n=_name: _lines(n, locale))
for _name in _STATUS_DATA:
    CASES[f"status_{_name}"] = (lambda locale="is", n=_name: _execution(n, locale))
    CASES[f"callout_{_name}"] = (lambda locale="is", n=_name: _callout(n, locale))
for _name in _PROVIDER_DATA:
    CASES[f"provider_lines_{_name}"] = (
        lambda locale="is", n=_name: _provider_lines(n, locale)
    )
    CASES[f"provider_label_{_name}"] = (
        lambda locale="is", n=_name: _provider_label(n, locale)
    )
for _name in _FRESHNESS_DATA:
    CASES[f"source_callout_{_name}"] = (
        lambda locale="is", n=_name: _source_callout(n, locale)
    )

NAMES = list(CASES)


def run_case(name: str, locale: str = "is") -> dict[str, str]:
    return dict(CASES[name](locale))

