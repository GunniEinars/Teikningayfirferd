"""EV-15B-4c assistant golden — findings, drawings, comparison and chain-member cases.

Captured BEFORE the conversion (see ``_ev15b4c_capture.py``). Every case calls the real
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
from bim_engine.messages import locale_pair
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


def _answers(value: Any) -> dict[str, Any]:
    """Normalise a builder result: ``(text, warnings)`` or a bare text value."""

    if isinstance(value, tuple):
        text, warnings = value
        return {"answer_is": text, "warnings_is": list(warnings)}
    return {"answer_is": value}


# ---------------------------------------------------------------------------
# Finding items and facts builders
# ---------------------------------------------------------------------------


def _finding(
    finding_id: int,
    *,
    status: str = "unreviewed",
    drawings: tuple[str, ...] = ("C50.137",),
    stale: bool = False,
    rule_id: str = "R-T",
    issue_class: str = "document_completeness",
    title: str = "Athugasemd {n}",
    title_en: str | None = None,
    summary: str | None = None,
    summary_en: str | None = None,
) -> dict[str, Any]:
    return {
        "finding_id": finding_id,
        "kind": "phase3_finding",
        "rule_id": rule_id,
        "issue_class": issue_class,
        "review_status": status,
        "machine_stale": stale,
        "title_is": title.format(n=finding_id),
        "title_en": title_en,
        "summary_is": summary,
        "summary_en": summary_en,
        "drawings": list(drawings),
        "linked_drawings": list(drawings),
    }


def _findings_facts(
    *,
    total: int = 0,
    current: int | None = None,
    stale: int = 0,
    pending_current: int = 0,
    pending_stale: int = 0,
    accepted: int = 0,
    rejected: int = 0,
    accepted_current: int = 0,
    rejected_current: int = 0,
    statuses: dict[str, int] | None = None,
    distinct: int = 0,
    compiled: int = 0,
    scope: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "scope_applied": scope,
        "findings": {
            "total": total,
            "current": total if current is None else current,
            "stale": stale,
            "pending_current": pending_current,
            "pending_stale": pending_stale,
            "accepted": accepted,
            "rejected": rejected,
            "accepted_current": accepted_current,
            "rejected_current": rejected_current,
            "current_by_review_status": dict(statuses or {}),
        },
        "issue_groups": {"distinct": distinct, "compiled_documents": compiled},
    }


def _comparisons_facts(
    *,
    current: int = 0,
    equal: int = 0,
    different: int = 0,
    revision_change: int = 0,
    stale: int = 0,
    property_checks: int = 0,
    property_claims: int = 0,
    scope: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "scope_applied": scope,
        "comparisons": {
            "current": current,
            "equal": equal,
            "different": different,
            "different_revision_change": revision_change,
            "not_comparable": 0,
            "unresolved": 0,
            "incomplete": 0,
            "unknown": 0,
            "stale": stale,
        },
        "coverage": {
            "opening_property": {
                "completed_checks": property_checks,
                "distinct_claims": property_claims,
            }
        },
    }


def _unresolved_facts(
    findings: list[dict[str, Any]],
    *,
    questions: int = 0,
    scope: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "scope_applied": scope,
        "data": {"current_findings": findings, "findings": findings},
        "coverage": {"questions_open": questions},
    }


def _chain_facts(
    block: dict[str, Any] | None,
    *,
    current: list[dict[str, Any]] | None = None,
    stale: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    current = current or []
    stale = stale or []
    return {
        "coverage": {"chain_member": block or {}},
        "data": {
            "current_findings": current,
            "findings": current + stale,
        },
    }


def _block(**over: Any) -> dict[str, Any]:
    values = {
        "status": "completed",
        "qualified_chains": 3,
        "advisory_inquiries": 1,
        "members_skipped_by_gate": 0,
        "members_without_usable_ends": 0,
        "members_lost_millimetre_qualification": 0,
        "gated_out": 0,
    }
    values.update(over)
    return values


def _drawing_scope(kind: str = "drawing", label: str = "C50.137") -> dict[str, Any]:
    return {"kind": kind, "label": label}


# ---------------------------------------------------------------------------
# Direct branch cases
# ---------------------------------------------------------------------------


def _findings(**over: Any) -> dict[str, Any]:
    return _answers(ra._findings_answer(_findings_facts(**over)))


def _pending(**over: Any) -> dict[str, Any]:
    return _answers(ra._pending_answer(_findings_facts(**over)))


def _review(status: str, label: str, **over: Any) -> dict[str, Any]:
    return _answers(ra._review_status_answer(_findings_facts(**over), status, label))


def _drawing(
    findings: list[dict[str, Any]],
    *,
    comparisons: list[dict[str, Any]] | None = None,
    kind: str = "drawing",
    label: str = "C50.137",
) -> dict[str, Any]:
    return _answers(
        ra._drawing_findings_answer(
            {
                "scope_applied": _drawing_scope(kind, label),
                "data": {"findings": findings, "comparisons": comparisons or []},
            }
        )
    )


def _unresolved(findings: list[dict[str, Any]], **over: Any) -> dict[str, Any]:
    return _answers(ra._unresolved_answer(_unresolved_facts(findings, **over)))


def _comparison(mode: str, **over: Any) -> dict[str, Any]:
    return _answers(ra._comparison_answer(_comparisons_facts(**over), mode))


def _chain(block: dict[str, Any] | None, **over: Any) -> dict[str, Any]:
    return _answers(ra._chain_member_answer(_chain_facts(block, **over)))


def _finding_line(item: dict[str, Any]) -> dict[str, Any]:
    return {"line": ra._finding_line_msg(item)}


def _comparison_line(item: dict[str, Any]) -> dict[str, Any]:
    return {"line": ra._comparison_line_msg(item)}


def _status_label(status: str) -> dict[str, Any]:
    return {"label": ra._review_status_msg(status)}


def _unresolved_items(findings: list[dict[str, Any]]) -> dict[str, Any]:
    items, _links = ra._items_for_intent(
        "drawings.unresolved", _unresolved_facts(findings)
    )
    return {"items": items}


def _finding_items(intent: str, findings: list[dict[str, Any]]) -> dict[str, Any]:
    facts = {
        "parameters": {},
        "findings": {"current": len(findings)},
        "data": {"current_findings": findings, "findings": findings},
    }
    items, _links = ra._items_for_intent(intent, facts)
    return {"items": items}


def _item_pairs(
    icelandic_items: Any, english_items: Any
) -> list[dict[str, Any]]:
    """The published item fields with their English text paired per key."""

    out: list[dict[str, Any]] = []
    for is_item, en_item in zip(icelandic_items or (), english_items or ()):
        entry: dict[str, Any] = {}
        for key, value in is_item.items():
            if key.endswith("_is"):
                is_text = _text(value, lang="is")
                english = en_item.get(key[:-3])
                entry[key] = locale_pair(
                    is_text,
                    english if isinstance(english, str) and english else is_text,
                )
            elif key in {"kind", "finding_id", "comparison_id", "drawing_identifier"}:
                entry[key] = value
        out.append(entry)
    return out


def _std(contract: dict[str, Any], intent_id: str, project_id: str) -> dict[str, Any]:
    question = next(
        item["question"] for item in ra.SUPPORTED_INTENTS if item["id"] == intent_id
    )
    interpretation = ra.interpret_question(question, contract)
    assert interpretation["intent"] == intent_id, interpretation
    icelandic = ra.answer_question(
        contract, question, project_id=project_id, locale="is"
    )
    english = ra.answer_question(
        contract, question, project_id=project_id, locale="en"
    )
    return {
        "status": icelandic.get("status"),
        "intent": icelandic.get("intent"),
        "answer_is": locale_pair(
            icelandic.get("answer_is", ""), english.get("answer", "")
        ),
        "warnings_is": [
            locale_pair(a, b)
            for a, b in zip(
                icelandic.get("warnings_is") or (),
                english.get("warnings") or (),
            )
        ],
        "item_is": _item_pairs(icelandic.get("items"), english.get("items")),
    }


def _wp6_contract(with_findings: bool) -> dict[str, Any]:
    if with_findings:
        return wp6._contract(
            findings=[wp6._finding(1), wp6._finding(2, status="rejected")],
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
    # findings answer
    "findings_none": lambda: _findings(total=0),
    "findings_distinct": lambda: _findings(total=5, distinct=2),
    "findings_one": lambda: _findings(total=1),
    "findings_many": lambda: _findings(total=4, current=3, stale=1),
    "findings_compiled": lambda: _findings(total=4, compiled=1),
    "findings_statuses": lambda: _findings(
        total=3,
        statuses={"unreviewed": 1, "accepted": 2},
    ),
    "findings_scoped_drawing": lambda: _findings(
        total=1, scope=_drawing_scope("drawing")
    ),
    "findings_scoped_mark": lambda: _findings(
        total=1, scope=_drawing_scope("mark", "U2")
    ),
    # pending answer
    "pending_none": lambda: _pending(total=0, pending_current=0),
    "pending_one": lambda: _pending(total=1, pending_current=1),
    "pending_many": lambda: _pending(total=3, pending_current=3),
    "pending_stale": lambda: _pending(total=2, pending_current=2, pending_stale=1),
    "pending_scoped": lambda: _pending(
        total=1, pending_current=1, scope=_drawing_scope("drawing")
    ),
    # review-status answer
    "review_rejected_one": lambda: _review(
        "rejected", "hafnað", total=1, rejected=1, rejected_current=1
    ),
    "review_rejected_many": lambda: _review(
        "rejected", "hafnað", total=3, rejected=3, rejected_current=2
    ),
    "review_rejected_split": lambda: _review(
        "rejected", "hafnað", total=5, rejected=5, rejected_current=4
    ),
    "review_accepted_one": lambda: _review(
        "accepted", "samþykkt", total=1, accepted=1, accepted_current=1
    ),
    "review_accepted_many": lambda: _review(
        "accepted", "samþykkt", total=4, accepted=4, accepted_current=1
    ),
    "review_scoped": lambda: _review(
        "accepted",
        "samþykkt",
        total=2,
        accepted=2,
        accepted_current=2,
        scope=_drawing_scope("mark", "U2"),
    ),
    # drawing-scoped findings answer
    "drawing_none": lambda: _drawing([]),
    "drawing_none_mark": lambda: _drawing([], kind="mark", label="U2"),
    "drawing_one": lambda: _drawing([_finding(1)]),
    "drawing_many": lambda: _drawing([_finding(1), _finding(2, stale=True)]),
    "drawing_comparisons_one": lambda: _drawing([_finding(1)], comparisons=[{}]),
    "drawing_comparisons_many": lambda: _drawing(
        [_finding(1)], comparisons=[{}, {}, {}]
    ),
    # unresolved drawings answer
    "unresolved_none": lambda: _unresolved([]),
    "unresolved_one_drawing": lambda: _unresolved([_finding(1)]),
    "unresolved_many_drawings": lambda: _unresolved(
        [_finding(1, drawings=("C50.137",)), _finding(2, drawings=("C50.131",))]
    ),
    "unresolved_unknown_drawing": lambda: _unresolved([_finding(1, drawings=())]),
    "unresolved_questions": lambda: _unresolved([_finding(1)], questions=3),
    "unresolved_document": lambda: _unresolved(
        [_finding(1, issue_class="document_completeness")]
    ),
    "unresolved_reference": lambda: _unresolved(
        [_finding(1, rule_id="R-D1", issue_class="reference_quality")]
    ),
    "unresolved_scoped": lambda: _unresolved(
        [_finding(1)], scope=_drawing_scope("drawing")
    ),
    # comparison answer
    "comparison_none": lambda: _comparison("count", current=0),
    "comparison_none_stale": lambda: _comparison("count", current=0, stale=4),
    "comparison_count_one": lambda: _comparison("count", current=1, equal=1),
    "comparison_count_many": lambda: _comparison(
        "count", current=5, equal=3, different=2
    ),
    "comparison_count_scoped": lambda: _comparison(
        "count", current=2, equal=2, scope=_drawing_scope("drawing")
    ),
    "comparison_count_opening": lambda: _comparison(
        "count", current=1, equal=1, property_checks=2, property_claims=1
    ),
    "comparison_equal_none": lambda: _comparison("equal", current=1, equal=0),
    "comparison_equal_one": lambda: _comparison("equal", current=1, equal=1),
    "comparison_equal_many": lambda: _comparison("equal", current=3, equal=3),
    "comparison_equal_scoped": lambda: _comparison(
        "equal", current=1, equal=1, scope=_drawing_scope("mark", "U2")
    ),
    "comparison_different_none": lambda: _comparison(
        "different", current=1, equal=1
    ),
    "comparison_different_one": lambda: _comparison(
        "different", current=1, different=1
    ),
    "comparison_different_many": lambda: _comparison(
        "different", current=4, different=4, revision_change=2
    ),
    "comparison_different_scoped": lambda: _comparison(
        "different", current=1, different=1, scope=_drawing_scope("drawing")
    ),
    "comparison_different_opening": lambda: _comparison(
        "different", current=2, different=1, equal=1, property_checks=1, property_claims=1
    ),
    "comparison_list_one": lambda: _comparison("list", current=1, equal=1),
    "comparison_list_many": lambda: _comparison("list", current=3, equal=1, different=2),
    "comparison_list_scoped": lambda: _comparison(
        "list", current=1, equal=1, scope=_drawing_scope("drawing")
    ),
    # chain-member answer
    "chain_no_block": lambda: _chain(None),
    "chain_not_applicable": lambda: _chain({"status": "not_applicable"}),
    "chain_qualified_one": lambda: _chain(
        _block(qualified_chains=1, advisory_inquiries=1)
    ),
    "chain_qualified_many": lambda: _chain(
        _block(qualified_chains=4, advisory_inquiries=3)
    ),
    "chain_qualified_zero": lambda: _chain(_block(qualified_chains=0)),
    "chain_skipped": lambda: _chain(
        _block(
            qualified_chains=2,
            advisory_inquiries=0,
            members_skipped_by_gate=3,
            members_without_usable_ends=2,
            members_lost_millimetre_qualification=1,
            gated_out=1,
        )
    ),
    "chain_stale": lambda: _chain(
        _block(qualified_chains=1, advisory_inquiries=0),
        stale=[_finding(9, rule_id="R-J7", stale=True)],
    ),
    "chain_current_summary": lambda: _chain(
        _block(qualified_chains=2, advisory_inquiries=1),
        current=[
            _finding(
                4,
                rule_id="R-J7",
                summary="Hlutmál 1300 mm víkur.",
                summary_en="Segment dimension 1300 mm deviates.",
            )
        ],
    ),
    "chain_current_title_only": lambda: _chain(
        _block(qualified_chains=2, advisory_inquiries=1),
        current=[_finding(5, rule_id="R-J7")],
    ),
    "chain_current_no_english": lambda: _chain(
        _block(qualified_chains=2, advisory_inquiries=1),
        current=[
            _finding(
                6,
                rule_id="R-J7",
                title="Athugasemd án ensks texta",
                summary="Hlutmál án ensks texta.",
            )
        ],
    ),
    # line helpers
    "line_finding_default_title": lambda: _finding_line(
        {"finding_id": 1, "title_is": "", "drawings": ["C50.137"]}
    ),
    "line_finding_no_drawings": lambda: _finding_line(
        {"finding_id": 2, "title_is": "Titill", "drawings": []}
    ),
    "line_finding_stale": lambda: _finding_line(
        {
            "finding_id": 3,
            "title_is": "Titill",
            "drawings": ["C50.137"],
            "machine_stale": True,
        }
    ),
    "line_finding_statuses": lambda: _finding_line(
        {
            "finding_id": 4,
            "title_is": "Titill",
            "drawings": ["C50.137"],
            "review_status": "rejected",
        }
    ),
    "line_finding_english_title": lambda: _finding_line(
        {
            "finding_id": 5,
            "title_is": "Titill",
            "title_en": "Title",
            "drawings": ["C50.137"],
        }
    ),
    "line_finding_unknown_status": lambda: _finding_line(
        {
            "finding_id": 6,
            "title_is": "Titill",
            "drawings": ["C50.137"],
            "review_status": "weird_state",
        }
    ),
    "line_comparison_defaults": lambda: _comparison_line({}),
    "line_comparison_full": lambda: _comparison_line(
        {
            "element_identifier": "U2",
            "property_name": "marked_element_extent",
            "unit": "mm",
            "source_value": "1500",
            "target_value": "1505",
            "source_drawing": "C50.131",
            "target_drawing": "C50.132",
        }
    ),
    "line_comparison_source_identifier": lambda: _comparison_line(
        {"source_identifier": "S1", "source_value": "10", "target_value": "11"}
    ),
    # status labels
    "status_unreviewed": lambda: _status_label("unreviewed"),
    "status_open": lambda: _status_label("open"),
    "status_accepted": lambda: _status_label("accepted"),
    "status_rejected": lambda: _status_label("rejected"),
    "status_resolved": lambda: _status_label("resolved"),
    "status_deferred": lambda: _status_label("deferred"),
    "status_unknown": lambda: _status_label("weird_state"),
    # items
    "items_unresolved_unknown": lambda: _unresolved_items(
        [_finding(1, drawings=())]
    ),
    "items_findings_list": lambda: _finding_items(
        "findings.list",
        [_finding(1, title_en="Finding 1"), _finding(2)],
    ),
    # standard published questions on the 4a fixture (full and empty)
    "std_count": lambda: _std(base.contract(), "findings.count", "prj-test"),
    "std_count_empty": lambda: _std(
        base.contract(with_findings=False), "findings.count", "prj-test"
    ),
    "std_list": lambda: _std(base.contract(), "findings.list", "prj-test"),
    "std_list_empty": lambda: _std(
        base.contract(with_findings=False), "findings.list", "prj-test"
    ),
    "std_pending": lambda: _std(base.contract(), "findings.pending", "prj-test"),
    "std_rejected": lambda: _std(base.contract(), "findings.rejected", "prj-test"),
    "std_accepted": lambda: _std(base.contract(), "findings.accepted", "prj-test"),
    "std_for_drawing": lambda: _std(
        base.contract(), "findings.for_drawing", "prj-test"
    ),
    "std_unresolved": lambda: _std(
        base.contract(), "drawings.unresolved", "prj-test"
    ),
    "std_unresolved_empty": lambda: _std(
        base.contract(with_findings=False), "drawings.unresolved", "prj-test"
    ),
    "std_comparisons_count": lambda: _std(
        base.contract(), "comparisons.count", "prj-test"
    ),
    "std_comparisons_count_empty": lambda: _std(
        base.contract(with_findings=False), "comparisons.count", "prj-test"
    ),
    "std_comparisons_equal": lambda: _std(
        base.contract(), "comparisons.equal", "prj-test"
    ),
    "std_comparisons_different": lambda: _std(
        base.contract(), "comparisons.different", "prj-test"
    ),
    "std_comparisons_list": lambda: _std(
        base.contract(), "comparisons.list", "prj-test"
    ),
    "std_chain": lambda: _std(
        base.contract(), "findings.chain_member", "prj-test"
    ),
    "std_wp6_count": lambda: _std(_wp6_contract(True), "findings.count", "prj-test"),
    "std_wp6_list": lambda: _std(_wp6_contract(True), "findings.list", "prj-test"),
    "std_wp6_chain": lambda: _std(
        _wp6_contract(True), "findings.chain_member", "prj-test"
    ),
    "std_ai6_count": lambda: _std(_ai6_contract(), "findings.count", "prj-1"),
    "std_ai6_comparisons": lambda: _std(
        _ai6_contract(), "comparisons.different", "prj-1"
    ),
    "std_ai6_list": lambda: _std(_ai6_contract(), "findings.list", "prj-1"),
}

NAMES = tuple(_CASES)

#: Icelandic contract text embedded as an untranslated gap (no English message exists).
_ENGLISH_GAPS = {
    "chain_current_title_only": ["Athugasemd 5"],
    "chain_current_no_english": ["Hlutmál án ensks texta."],
    "line_finding_no_drawings": ["Titill"],
    "line_finding_stale": ["Titill"],
    "line_finding_statuses": ["Titill"],
    "line_finding_unknown_status": ["Titill"],
}


def run_case(name: str) -> dict[str, Any]:
    return _render(_CASES[name](), "is")


def run_case_english(name: str) -> dict[str, Any]:
    return _render(_CASES[name](), "en")


def english_gaps(name: str) -> list[str]:
    return list(_ENGLISH_GAPS.get(name, ()))
