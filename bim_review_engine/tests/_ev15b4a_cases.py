"""EV-15B-4a assistant golden — deterministic fixtures and case list.

Captured BEFORE the conversion (see ``_ev15b4a_capture.py``). Every case calls the real
production function; ``run_case`` returns only the Icelandic text fields so the golden is
an Icelandic-invariance contract, not a snapshot of unrelated facts.
"""
from __future__ import annotations

from typing import Any

from bim_engine import review_assistant as ra


def _finding(
    finding_id: int,
    *,
    status: str = "unreviewed",
    drawing: str = "C50.137",
    with_english: bool = True,
) -> dict[str, Any]:
    return {
        "finding_id": finding_id,
        "kind": "phase3_finding",
        "rule_id": "R-T",
        "category": "conflicting_marker_target",
        "severity": "inquiry",
        "confidence": "possible_inconsistency",
        "review_status": status,
        "machine_stale": False,
        "title_is": f"Athugasemd {finding_id}",
        "summary_is": f"Samantekt {finding_id}",
        "uncertainty_is": "Þetta er vélræn athugun.",
        "title_en": f"Finding {finding_id}" if with_english else None,
        "summary_en": f"Summary {finding_id}" if with_english else None,
        "uncertainty_en": (
            "This is a mechanical check." if with_english else None
        ),
        "fingerprint": f"fp-{finding_id}",
        "element_identifier": "U2",
        "evidence": {
            "source": {
                "drawing_identifier": drawing,
                "page_uid": f"page-{drawing}",
                "pdf": {"rel_path": f"{drawing}.pdf"},
                "frame": {},
                "location": {"status": "exact"},
            },
            "target": None,
            "source_locations": [],
            "target_locations": [],
            "target_references": [],
            "linked_drawings": [],
        },
        "source_input_ids": [],
        "input_occurrences": [],
    }


def _comparison(comparison_id: int, *, state: str = "comparable_equal") -> dict[str, Any]:
    return {
        "comparison_id": comparison_id,
        "comparison_key": f"cmp-{comparison_id}",
        "comparison_kind": "native_dimension",
        "comparison_type": "dimension",
        "machine_stale": False,
        "outcome": state,
        "comparison_state": state,
        "reason": None,
        "element_identifier": "U2",
        "property_name": "marked_element_extent",
        "direction": "V",
        "classification": None,
        "delta": 0 if state == "comparable_equal" else 5,
        "evidence_authority": "verified_native",
        "source_identifier": "C50.131",
        "target_identifier": "C50.132",
        "source_value": "1500",
        "target_value": "1500" if state == "comparable_equal" else "1505",
        "unit": "mm",
        "source_page_uid": "p-C50.131",
        "target_page_uid": "p-C50.132",
        "source_side": {"drawing_identifier": "C50.131", "page_uid": "p-C50.131"},
        "target_side": {"drawing_identifier": "C50.132", "page_uid": "p-C50.132"},
        "both_sides_examined": True,
        "attempted": True,
    }


def contract(*, with_findings: bool = True) -> dict[str, Any]:
    drawings = ["C50.137", "C50.131", "C50.132"]
    findings = (
        [
            _finding(1),
            _finding(2, status="accepted", drawing="C50.131", with_english=False),
            _finding(3, status="rejected", drawing="C50.132"),
        ]
        if with_findings
        else []
    )
    comparisons = (
        [
            _comparison(1),
            _comparison(2, state="comparable_different"),
        ]
        if with_findings
        else []
    )
    return {
        "contract": "bim_review_engine.drawing_review",
        "contract_version": "1.69.0",
        "generated_at": "2026-11-16T00:00:00+00:00",
        "run": {
            "run_id": "run-test",
            "source_root": "C:/synthetic",
            "status": "completed",
            "total_files": len(drawings),
            "total_pages": len(drawings),
        },
        "findings": findings,
        "comparisons": {
            "count": len(comparisons),
            "current_count": len(comparisons),
            "stale_count": 0,
            "by_state": {},
            "items": comparisons,
            "pair_coverage": {
                "candidate_pairs_total": 4,
                "planned_pairs": 2,
                "pairs_compared": 2,
                "pairs_refused": 0,
                "pairs_unexamined": 0,
                "pairs_not_eligible": 2,
            },
        },
        "analysis_coverage": {
            "status": "analyzed_with_findings",
            "overall_status": "analyzed_with_findings",
            "pages_total": 5,
            "pages_evaluated": 5,
            "extraction": {"extracted": 5, "alternative_required": 0, "failed": 0},
            "engineering_rules": "complete",
            "identity_coverage": {
                "resolved_pages": 5,
                "ambiguous_pages": 0,
                "unresolved_pages": 0,
            },
            "ocr_engineering_evidence": {
                "annotations_total": 0,
                "geometry_corroborated": 0,
                "comparison_admitted": 0,
            },
            "limitations": ["Skýrsla: þekja er ekki fullnaðarstaðfest."],
            "native_dimension_comparison": {},
        },
        "native_dimension_comparison": {
            "status": "completed",
            "engineering_complete": True,
            "pairs_considered": 2,
            "pairs_admitted": 2,
            "pairs_refused": 0,
            "refusal_counts": {},
            "cross_view_pairs_admitted": 0,
            "cross_revision_pairs_admitted": 0,
        },
        "local_vlm": {
            "available": False,
            "status": "not_run",
            "note_is": "Staðbundin myndgervigreind var ekki keyrð.",
            "note_en": "Local visual language model (VLM) analysis was not run.",
            "engineering_admitted": 0,
            "comparisons_created": 0,
            "findings_created": 0,
            "advisory_only": True,
        },
        "questions": {"available": True, "total": 0, "items": []},
        "inventory": {
            "total_files": len(drawings),
            "total_pages": len(drawings),
            "processed_pages": len(drawings),
            "incomplete_pages": 0,
            "failed_pages": 0,
            "alternative_required_pages": 0,
            "reconciliation": {"unsupported_inputs": 0, "failed_inputs": 0},
            "files": [
                {
                    "input_id": f"inp-{index}",
                    "rel_path": f"{drawing}.pdf",
                    "drawing_identifier": drawing,
                    "status": "extracted",
                    "pages": [{"page_uid": f"page-{drawing}", "page_index": 0}],
                }
                for index, drawing in enumerate(drawings)
            ],
        },
        "analysis_mode": {"mode": "v1", "recorded": False, "v2": None, "v1": None},
        "v1_visual": None,
        "source_freshness": {
            "current": True,
            "stale": False,
            "verification_limited": False,
            "changed_files": [],
            "missing_files": [],
            "unreadable_files": [],
        },
        "counts": {"total": len(findings)},
        "notes": [],
    }


def _finding_context() -> dict[str, Any]:
    return {
        "kind": "finding",
        "project_id": "prj-test",
        "run_id": "run-test",
        "finding_kind": "phase3_finding",
        "finding_id": 1,
    }


_CONTEXT_QUESTIONS = {
    "context_explain": "Af hverju?",
    "context_status": "Hver er staðan?",
    "context_evidence": "Hvaða gögn?",
}


def _as_text(value: Any) -> str:
    """The Icelandic text of a producer result (str today, Msg after conversion)."""
    if hasattr(value, "render"):
        return value.render("is")
    return str(value)


def _item_texts(items: Any) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in items or ():
        entry = {
            key: item.get(key)
            for key in ("kind", "finding_id", "comparison_id", "drawing_identifier")
            if item.get(key) is not None
        }
        for key, value in item.items():
            if key.endswith("_is"):
                entry[key] = value
        out.append(entry)
    return out


def _answer_case(name: str) -> dict[str, Any]:
    full = contract(with_findings=True)
    empty = contract(with_findings=False)
    if name.startswith("intent."):
        intent_id = name.split(".", 1)[1].split(".empty")[0]
        question = next(
            item["question"] for item in ra.SUPPORTED_INTENTS if item["id"] == intent_id
        )
        target = empty if name.endswith(".empty") else full
        answer = ra.answer_question(target, question, project_id="prj-test")
        return _payload(answer)
    if name == "unsupported":
        return _payload(ra.answer_question(full, "Er hægt að mála húsið?", project_id="prj-test"))
    if name == "empty_question":
        return _payload(ra.answer_question(full, "   ", project_id="prj-test"))
    if name == "clarify_drawing_not_found":
        return _payload(
            ra.answer_question(
                full, "Hvaða athugasemdir tengjast teikningu C99.999?", project_id="prj-test"
            )
        )
    if name == "clarify_drawing_absent":
        return _payload(
            ra.answer_question(
                full, "Hvaða athugasemdir tengjast teikningunni?", project_id="prj-test"
            )
        )
    if name == "clarify_mark_ambiguous":
        text, candidates = ra._clarification_answer(
            {"parameters": {"mark_status": "ambiguous", "mark_candidates": ["U1", "U2"]}}
        )
        return {"status": "clarification_required", "answer_is": _as_text(text)}
    if name == "clarify_mark_not_found":
        text, _candidates = ra._clarification_answer(
            {"parameters": {"mark_status": "not_found", "mark_token": "Q9"}}
        )
        return {"status": "clarification_required", "answer_is": _as_text(text)}
    if name in _CONTEXT_QUESTIONS:
        answer = ra.answer_question(
            full, _CONTEXT_QUESTIONS[name], project_id="prj-test", context=_finding_context()
        )
        return _payload(answer)
    if name == "context_unselected":
        return _payload(
            ra.answer_question(full, "Hvað segir þessi athugasemd?", project_id="prj-test")
        )
    if name in {"context_rejection_project", "context_rejection_run"}:
        context = dict(_finding_context())
        if name == "context_rejection_project":
            context["project_id"] = "prj-other"
        else:
            context["run_id"] = "run-other"
        return _payload(
            ra.answer_question(
                full,
                "Hvað segir þessi athugasemd?",
                project_id="prj-test",
                context=context,
            )
        )
    if name.startswith("rejection."):
        reason = name.split(".", 1)[1]
        return {"answer_is": _as_text(ra._context_rejection_text(reason))}
    raise KeyError(name)


def _payload(answer: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": answer.get("status"),
        "intent": answer.get("intent"),
        "answer_is": answer.get("answer_is", ""),
        "warnings_is": list(answer.get("warnings_is") or ()),
        "item_is": _item_texts(answer.get("items")),
    }


_INTENT_NAMES = [
    f"intent.{item['id']}" for item in ra.SUPPORTED_INTENTS
] + [f"intent.{item['id']}.empty" for item in ra.SUPPORTED_INTENTS]

NAMES = (
    _INTENT_NAMES
    + [
        "unsupported",
        "empty_question",
        "clarify_drawing_not_found",
        "clarify_drawing_absent",
        "clarify_mark_ambiguous",
        "clarify_mark_not_found",
        "context_explain",
        "context_status",
        "context_evidence",
        "context_unselected",
        "context_rejection_project",
        "context_rejection_run",
        "rejection.context_invalid",
        "rejection.context_project_mismatch",
        "rejection.context_project_unproven",
        "rejection.context_run_mismatch",
        "rejection.context_run_unproven",
        "rejection.context_kind_invalid",
        "rejection.context_id_invalid",
        "rejection.context_record_not_found",
        "rejection.context_record_stale",
        "rejection.context_record_ambiguous",
    ]
)


def run_case(name: str) -> dict[str, Any]:
    return _answer_case(name)
