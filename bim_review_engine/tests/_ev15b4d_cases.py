"""EV-15B-4d assistant golden — selected-record context answer cases.

Captured BEFORE the conversion (see ``_ev15b4d_capture.py``). Every case calls the real
production function; ``run_case`` returns only the Icelandic text fields, so the golden is an
Icelandic-invariance contract, not a snapshot of unrelated facts. ``run_case_english`` renders
the same messages in English after the conversion, and ``english_gaps`` names Icelandic
contract text that has no English message (a declared gap).

The branch cases call the context builders directly with hand-built records (every ``if`` and
every optional fragment is reached); the ``std_*`` cases run real questions through
``answer_question`` on the EV-15B-4a fixture and on the WP6 and CORE-AI-6 fixtures.
"""
from __future__ import annotations

from typing import Any

from bim_engine import review_assistant as ra
from bim_engine.messages import locale_pair
from tests import _ev15b4a_cases as base
from tests import test_core_ai_6_context_assistant as ai6
from tests import test_wp6_review_assistant as wp6

#: A unique title/summary with no English message (never registered with an English pair by
#: another fixture), used to exercise the missing-English note.
UNTRANSLATED_TITLE = "Samtenging án ensks texta 4d"
UNTRANSLATED_SUMMARY = "Samantekt án ensks texta 4d"
UNTRANSLATED_UNCERTAINTY = "Óvissa án ensks texta 4d"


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


# ---------------------------------------------------------------------------
# Record builders (the same shapes ``validate_context`` produces)
# ---------------------------------------------------------------------------


def _evidence(
    *,
    source: dict[str, Any] | None = None,
    target: dict[str, Any] | None = None,
    source_locations: list[dict[str, Any]] | None = None,
    target_locations: list[dict[str, Any]] | None = None,
    references: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "source": source,
        "target": target,
        "source_locations": list(source_locations or ()),
        "target_locations": list(target_locations or ()),
        "target_references": list(references or ()),
        "linked_drawings": [],
    }


def _side(
    drawing: str,
    page: str | None = None,
    location: str | None = None,
    *,
    observed: bool = True,
) -> dict[str, Any]:
    return {
        "drawing_identifier": drawing,
        "page_uid": page,
        "location": {"status": location} if location else {},
        "observed_evidence": observed,
    }


def _finding_item(
    finding_id: int = 1,
    *,
    status: str = "unreviewed",
    severity: str = "inquiry",
    title: str = "Athugasemd 1",
    title_en: str | None = "Finding 1",
    summary: str | None = "Samantekt 1",
    summary_en: str | None = "Summary 1",
    uncertainty: str | None = "Þetta er vélræn athugun.",
    uncertainty_en: str | None = "This is a mechanical check.",
    drawings: tuple[str, ...] = ("C50.137",),
    linked_drawings: tuple[str, ...] = (),
) -> dict[str, Any]:
    return {
        "kind": "finding",
        "finding_kind": "phase3_finding",
        "finding_id": finding_id,
        "title_is": title,
        "title_en": title_en,
        "summary_is": summary,
        "summary_en": summary_en,
        "uncertainty_is": uncertainty,
        "uncertainty_en": uncertainty_en,
        "severity": severity,
        "review_status": status,
        "drawings": list(drawings),
        "linked_drawings": list(linked_drawings),
    }


def _finding_record(
    item: dict[str, Any],
    *,
    evidence: dict[str, Any] | None = None,
    rule_id: str | None = "R-T",
    category: str | None = "conflicting_marker_target",
    confidence: str | None = "possible_inconsistency",
) -> dict[str, Any]:
    record = dict(item)
    record.update(
        {
            "evidence": evidence
            if evidence is not None
            else _evidence(source=_side("C50.137", "page-C50.137", "exact")),
            "rule_id": rule_id,
            "category": category,
            "confidence": confidence,
        }
    )
    return record


def _comparison_item(
    comparison_id: int = 1,
    *,
    state: str = "comparable_equal",
    subject: str | None = "U2",
    property_name: str | None = "marked_element_extent",
    direction: str | None = "V",
    unit: str | None = "mm",
    source_drawing: str | None = "C50.131",
    target_drawing: str | None = "C50.132",
    source_value: str | None = "1500",
    target_value: str | None = "1500",
) -> dict[str, Any]:
    return {
        "kind": "comparison",
        "comparison_id": comparison_id,
        "comparison_state": state,
        "element_identifier": subject,
        "source_identifier": source_drawing,
        "property_name": property_name,
        "direction": direction,
        "unit": unit,
        "source_drawing": source_drawing,
        "target_drawing": target_drawing,
        "source_value": source_value,
        "target_value": target_value,
        "source_page_uid": "p-source",
        "target_page_uid": "p-target",
    }


def _comparison_record(
    item: dict[str, Any],
    *,
    source_side: dict[str, Any] | None = None,
    target_side: dict[str, Any] | None = None,
    source_evidence: dict[str, Any] | None = None,
    target_evidence: dict[str, Any] | None = None,
    matching_basis: str | None = None,
    reason: str | None = None,
    stale_reason: str | None = None,
    both_sides_examined: bool | None = True,
    evidence_authority: str | None = "verified_native",
) -> dict[str, Any]:
    record = dict(item)
    record.update(
        {
            "source_side": source_side
            if source_side is not None
            else _side("C50.131", "p-source", "exact"),
            "target_side": target_side
            if target_side is not None
            else _side("C50.132", "p-target", "exact"),
            "source_evidence": source_evidence or {},
            "target_evidence": target_evidence or {},
            "matching_basis": matching_basis,
            "reason": reason,
            "machine_stale_reason": stale_reason,
            "both_sides_examined": both_sides_examined,
            "evidence_authority": evidence_authority,
        }
    )
    return record


# ---------------------------------------------------------------------------
# Direct builder wrappers
# ---------------------------------------------------------------------------


def _answers(value: Any) -> dict[str, Any]:
    if isinstance(value, tuple):
        text, _warnings = value[0], value[1] if len(value) > 1 else []
        return {"answer_is": text, "warnings_is": list(_warnings)}
    return {"answer_is": value}


def _finding_answer(
    item: dict[str, Any], mode: str, **record: Any
) -> dict[str, Any]:
    text, items, _links = ra._finding_context_answer(
        _finding_record(item, **record), item, mode
    )
    return {"answer_is": text, "item_is": _item_texts(items)}


def _comparison_answer(
    item: dict[str, Any], mode: str, **record: Any
) -> dict[str, Any]:
    text, items, _links = ra._comparison_context_answer(
        _comparison_record(item, **record), item, mode
    )
    return {"answer_is": text, "item_is": _item_texts(items)}


def _finding_status(item: dict[str, Any]) -> dict[str, Any]:
    return {"text": ra._finding_status_sentence_msg(item)}


def _finding_evidence(record: dict[str, Any]) -> dict[str, Any]:
    return {"text": ra._finding_evidence_text_msg(record)}


def _comparison_evidence(record: dict[str, Any]) -> dict[str, Any]:
    return {"text": ra._comparison_evidence_text_msg(record)}


def _by_id(facts: dict[str, Any]) -> dict[str, Any]:
    text, _warnings = ra._by_id_answer(facts)
    return {"answer_is": text}


def _payload(answer: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": answer.get("status"),
        "intent": answer.get("intent"),
        "answer_is": answer.get("answer_is", ""),
        "warnings_is": list(answer.get("warnings_is") or ()),
        "item_is": _item_texts(answer.get("items")),
    }


def _payload_both(is_answer: dict[str, Any], en_answer: dict[str, Any]) -> dict[str, Any]:
    """One payload whose answer/warnings render per locale (the ``*_is`` fields do not)."""

    payload = _payload(is_answer)
    payload["answer_is"] = locale_pair(
        is_answer.get("answer_is", ""), en_answer.get("answer", "")
    )
    payload["warnings_is"] = [
        locale_pair(a, b)
        for a, b in zip(
            is_answer.get("warnings_is") or (),
            en_answer.get("warnings") or (),
        )
    ]
    return payload


def _answer_both(
    contract: dict[str, Any],
    question: str,
    project_id: str,
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return _payload_both(
        ra.answer_question(
            contract, question, project_id=project_id, context=context, locale="is"
        ),
        ra.answer_question(
            contract, question, project_id=project_id, context=context, locale="en"
        ),
    )


def _clarification_both(
    contract: dict[str, Any],
    question: str,
    project_id: str,
) -> dict[str, Any]:
    is_answer = ra.answer_question(
        contract, question, project_id=project_id, locale="is"
    )
    en_answer = ra.answer_question(
        contract, question, project_id=project_id, locale="en"
    )
    payload = _payload_both(is_answer, en_answer)
    is_clarification = is_answer.get("clarification") or {}
    en_clarification = en_answer.get("clarification") or {}
    payload["clarification_candidates"] = list(
        is_clarification.get("candidates") or ()
    )
    payload["clarification_questions"] = [
        locale_pair(a, b)
        for a, b in zip(
            is_clarification.get("questions") or (),
            en_clarification.get("questions_en") or (),
        )
    ]
    return payload


# ---------------------------------------------------------------------------
# Standard fixture contexts
# ---------------------------------------------------------------------------


def _finding_context() -> dict[str, Any]:
    return {
        "kind": "finding",
        "project_id": "prj-test",
        "run_id": "run-test",
        "finding_kind": "phase3_finding",
        "finding_id": 1,
    }


def _comparison_context() -> dict[str, Any]:
    return {
        "kind": "comparison",
        "project_id": "prj-test",
        "run_id": "run-test",
        "comparison_id": 1,
    }


def _ai6_finding_context(finding_id: int = 5) -> dict[str, Any]:
    return ai6._finding_context(finding_id)


def _ai6_comparison_context() -> dict[str, Any]:
    return ai6._comparison_context(3)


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


def _wp6_contract() -> dict[str, Any]:
    return wp6._contract(
        findings=[wp6._finding(1), wp6._finding(2, status="rejected")],
        comparisons=[wp6._comparison(1, state="comparable_different")],
    )


def _multi_kind_contract() -> dict[str, Any]:
    """Two current findings share id 1 but have different kinds (the multi-match branch)."""

    contract = base.contract()
    duplicate = dict(contract["findings"][0], kind="other_finding_kind")
    contract["findings"] = [*contract["findings"], duplicate]
    return contract


def _std(
    contract: dict[str, Any], question: str, project_id: str, context: dict[str, Any] | None
) -> dict[str, Any]:
    return _answer_both(contract, question, project_id, context)


# ---------------------------------------------------------------------------
# Case table
# ---------------------------------------------------------------------------


def _by_id_facts(
    item: dict[str, Any], *, identifier: int = 1, kind: str = "phase3_finding"
) -> dict[str, Any]:
    facts = {
        "parameters": {"finding_id": identifier, "finding_kind": kind},
        "data": {"findings": [item], "current_findings": [item]},
    }
    return facts


_CASES = {
    # -- finding explain / open -------------------------------------------
    "finding_explain": lambda: _finding_answer(_finding_item(), "explain"),
    "finding_explain_open": lambda: _finding_answer(
        _finding_item(status="open"), "open"
    ),
    "finding_explain_rejected": lambda: _finding_answer(
        _finding_item(status="rejected"), "explain"
    ),
    "finding_explain_accepted": lambda: _finding_answer(
        _finding_item(status="accepted"), "explain"
    ),
    "finding_explain_resolved": lambda: _finding_answer(
        _finding_item(status="resolved"), "explain"
    ),
    "finding_explain_no_summary": lambda: _finding_answer(
        _finding_item(summary=None), "explain"
    ),
    "finding_explain_empty_title": lambda: _finding_answer(
        _finding_item(title=""), "explain"
    ),
    "finding_explain_untranslated": lambda: _finding_answer(
        _finding_item(
            title=UNTRANSLATED_TITLE,
            title_en=None,
            summary=UNTRANSLATED_SUMMARY,
            summary_en=None,
            uncertainty=UNTRANSLATED_UNCERTAINTY,
            uncertainty_en=None,
        ),
        "explain",
    ),
    "finding_explain_stale_title": lambda: _finding_answer(
        _finding_item(title="Titill", title_en=None), "explain"
    ),
    # -- finding status sentences ----------------------------------------
    "finding_status_inquiry": lambda: _finding_status(_finding_item()),
    "finding_status_severity": lambda: _finding_status(
        _finding_item(severity="warning")
    ),
    "finding_status_critical": lambda: _finding_status(
        _finding_item(severity="critical")
    ),
    "finding_status_unknown_severity": lambda: _finding_status(
        _finding_item(severity="odd_severity")
    ),
    "finding_status_none": lambda: _finding_status(_finding_item(severity="")),
    "finding_status_accepted": lambda: _finding_status(
        _finding_item(status="accepted")
    ),
    "finding_status_rejected": lambda: _finding_status(
        _finding_item(status="rejected")
    ),
    "finding_status_pending": lambda: _finding_status(_finding_item(status="open")),
    "finding_status_resolved": lambda: _finding_status(
        _finding_item(status="resolved")
    ),
    # -- finding evidence -------------------------------------------------
    "finding_evidence_full": lambda: _finding_evidence(
        _finding_record(
            _finding_item(),
            evidence=_evidence(
                source=_side("C50.137", "page-C50.137", "exact"),
                target=_side("C50.131", "page-C50.131", "approximate"),
                references=[
                    {"drawing_identifier": "C50.200"},
                    {"drawing_identifier": ""},
                ],
            ),
        )
    ),
    "finding_evidence_locations": lambda: _finding_evidence(
        _finding_record(
            _finding_item(),
            evidence=_evidence(
                source_locations=[
                    _side("C50.137", "p-1", "exact"),
                    _side("C50.138", None, None),
                ],
                target_locations=[_side("C50.131", "p-2", "sheet_only")],
            ),
        )
    ),
    "finding_evidence_unknown_drawing": lambda: _finding_evidence(
        _finding_record(
            _finding_item(),
            evidence=_evidence(
                source={"page_uid": "p-anon", "location": {"status": "exact"}},
            ),
        )
    ),
    "finding_evidence_none": lambda: _finding_evidence(
        _finding_record(_finding_item(), evidence=_evidence())
    ),
    "finding_evidence_no_metadata": lambda: _finding_evidence(
        _finding_record(
            _finding_item(),
            rule_id=None,
            category=None,
            confidence=None,
            evidence=_evidence(source=_side("C50.137", None, None)),
        )
    ),
    "finding_evidence_uncertainty": lambda: _finding_evidence(
        _finding_record(
            _finding_item(uncertainty=UNTRANSLATED_UNCERTAINTY, uncertainty_en=None),
            evidence=_evidence(source=_side("C50.137", None, None)),
        )
    ),
    # -- finding drawings -------------------------------------------------
    "finding_drawings_full": lambda: _finding_answer(
        _finding_item(
            drawings=("C50.137", "C50.138"), linked_drawings=("C50.139", "C50.140")
        ),
        "drawings",
    ),
    "finding_drawings_subject_only": lambda: _finding_answer(
        _finding_item(drawings=("C50.137",)), "drawings"
    ),
    "finding_drawings_no_subject": lambda: _finding_answer(
        _finding_item(drawings=(), linked_drawings=("C50.140",)), "drawings"
    ),
    "finding_drawings_none": lambda: _finding_answer(
        _finding_item(drawings=(), linked_drawings=()), "drawings"
    ),
    # -- comparison explain ----------------------------------------------
    "comparison_explain": lambda: _comparison_answer(_comparison_item(), "explain"),
    "comparison_explain_different": lambda: _comparison_answer(
        _comparison_item(state="comparable_different", target_value="1505"), "explain"
    ),
    "comparison_explain_unknown_state": lambda: _comparison_answer(
        _comparison_item(state="odd_state"), "explain"
    ),
    "comparison_explain_no_unit": lambda: _comparison_answer(
        _comparison_item(unit=None), "explain"
    ),
    "comparison_explain_no_direction": lambda: _comparison_answer(
        _comparison_item(direction=None), "explain"
    ),
    "comparison_explain_no_subject": lambda: _comparison_answer(
        _comparison_item(subject=None, property_name=None), "explain"
    ),
    "comparison_explain_open": lambda: _comparison_answer(
        _comparison_item(), "open"
    ),
    # -- comparison drawings ---------------------------------------------
    "comparison_drawings": lambda: _comparison_answer(
        _comparison_item(), "drawings"
    ),
    "comparison_drawings_unknown": lambda: _comparison_answer(
        _comparison_item(source_drawing=None, target_drawing=None), "drawings"
    ),
    # -- comparison evidence ---------------------------------------------
    "comparison_evidence_full": lambda: _comparison_evidence(_comparison_record(
        _comparison_item(),
        source_evidence={"evidence_text": "skráður texti", "matching_basis": "same_mark"},
        target_evidence={"evidence_text": "annað"},
    )),
    "comparison_evidence_anchor_only": lambda: _comparison_evidence(
        _comparison_record(
            _comparison_item(),
            source_side={},
            target_side={},
            target_evidence={"evidence_text": "aðeins texti"},
            matching_basis="same_geometry",
        )
    ),
    "comparison_evidence_none": lambda: _comparison_evidence(
        _comparison_record(
            _comparison_item(source_drawing=None, target_drawing=None),
            source_side={},
            target_side={},
        )
    ),
    # -- comparison admission --------------------------------------------
    "comparison_admission_refused": lambda: _comparison_answer(
        _comparison_item(state="not_comparable"),
        "admission",
        reason="unit_mismatch",
        both_sides_examined=False,
    ),
    "comparison_admission_no_reason": lambda: _comparison_answer(
        _comparison_item(state="not_comparable"),
        "admission",
        stale_reason="stale_record",
    ),
    "comparison_admission_different": lambda: _comparison_answer(
        _comparison_item(state="comparable_different"),
        "admission",
        reason="values_differ",
    ),
    "comparison_admission_equal": lambda: _comparison_answer(
        _comparison_item(), "admission"
    ),
    "comparison_admission_no_authority": lambda: _comparison_answer(
        _comparison_item(state="not_comparable"),
        "admission",
        reason="no_authority",
        evidence_authority=None,
    ),
    # -- findings.by_id ---------------------------------------------------
    "by_id_found": lambda: _by_id(_by_id_facts(_finding_item())),
    "by_id_no_summary": lambda: _by_id(
        _by_id_facts(_finding_item(summary=None, uncertainty=None))
    ),
    "by_id_untranslated": lambda: _by_id(
        _by_id_facts(
            _finding_item(
                title=UNTRANSLATED_TITLE,
                title_en=None,
                summary=UNTRANSLATED_SUMMARY,
                summary_en=None,
                uncertainty=UNTRANSLATED_UNCERTAINTY,
                uncertainty_en=None,
            )
        )
    ),
    "by_id_not_found": lambda: _by_id(_by_id_facts(_finding_item(), identifier=99)),
    # -- inline payload branches (answer_question) -----------------------
    "context_unselected": lambda: _answer_both(
        base.contract(),
        "Hvað segir þessi athugasemd?",
        "prj-test",
    ),
    "context_kind_mismatch": lambda: _answer_both(
        base.contract(),
        "Hvað var borið saman hér?",
        "prj-test",
        _finding_context(),
    ),
    "context_mode_invalid": lambda: _answer_both(
        base.contract(),
        "Hvað er staðan hér?",
        "prj-test",
        _comparison_context(),
    ),
    "coverage_scoped_refusal": lambda: _answer_both(
        base.contract(),
        "Var OCR notað fyrir teikningu C50.137?",
        "prj-test",
    ),
    "by_id_multi": lambda: _clarification_both(
        _multi_kind_contract(), "Hvað segir athugasemd 1?", "prj-test"
    ),
    # -- standard questions on the 4a fixture ----------------------------
    "std_finding_explain": lambda: _std(
        base.contract(), "Af hverju?", "prj-test", _finding_context()
    ),
    "std_finding_status": lambda: _std(
        base.contract(), "Hver er staðan?", "prj-test", _finding_context()
    ),
    "std_finding_evidence": lambda: _std(
        base.contract(), "Hvaða gögn?", "prj-test", _finding_context()
    ),
    "std_finding_drawings": lambda: _std(
        base.contract(),
        "Hvaða teikningar varða þessa athugasemd?",
        "prj-test",
        _finding_context(),
    ),
    "std_finding_open": lambda: _std(
        base.contract(), "Opnaðu þessa athugasemd.", "prj-test", _finding_context()
    ),
    "std_comparison_explain": lambda: _std(
        base.contract(), "Af hverju?", "prj-test", _comparison_context()
    ),
    "std_comparison_evidence": lambda: _std(
        base.contract(), "Hvaða gögn?", "prj-test", _comparison_context()
    ),
    "std_comparison_drawings": lambda: _std(
        base.contract(),
        "Hvaða teikningar varða þennan samanburð?",
        "prj-test",
        _comparison_context(),
    ),
    "std_comparison_admission": lambda: _std(
        base.contract(),
        "Af hverju var þessi samanburður hafnaður?",
        "prj-test",
        _comparison_context(),
    ),
    "std_comparison_open": lambda: _std(
        base.contract(), "Opnaðu þennan samanburð.", "prj-test", _comparison_context()
    ),
    "std_by_id": lambda: _std(
        base.contract(), "Hvað segir athugasemd 1?", "prj-test", None
    ),
    "std_wp6_finding_explain": lambda: _std(
        _wp6_contract(), "Af hverju?", "prj-test", wp6._finding_context()
    ),
    "std_wp6_finding_evidence": lambda: _std(
        _wp6_contract(), "Hvaða gögn?", "prj-test", wp6._finding_context()
    ),
    "std_ai6_finding_explain": lambda: _std(
        _ai6_contract(),
        "Útskýrðu þessa athugasemd.",
        "prj-1",
        _ai6_finding_context(),
    ),
    "std_ai6_finding_evidence": lambda: _std(
        _ai6_contract(),
        "Hvaða gögn styðja þessa athugun?",
        "prj-1",
        _ai6_finding_context(9),
    ),
    "std_ai6_comparison_explain": lambda: _std(
        _ai6_contract(),
        "Hvað var borið saman hér?",
        "prj-1",
        _ai6_comparison_context(),
    ),
    "std_ai6_comparison_admission": lambda: _std(
        _ai6_contract(),
        "Af hverju var þessi samanburður hafnaður?",
        "prj-1",
        ai6._comparison_context(5),    ),
}

NAMES = tuple(_CASES)

#: Icelandic contract text embedded as an untranslated gap (no English message exists).
_ENGLISH_GAPS = {
    name: [UNTRANSLATED_TITLE, UNTRANSLATED_SUMMARY, UNTRANSLATED_UNCERTAINTY]
    for name in (
        "finding_explain_untranslated",
        "by_id_untranslated",
    )
}
_ENGLISH_GAPS.update(
    {
        "std_wp6_finding_explain": ["Athugasemd", "Samantekt 1"],
        "std_wp6_finding_evidence": ["Athugasemd"],
        "std_ai6_finding_explain": [
            "Athugasemd 5",
            "Samantekt 5",
            "Skráð óvissa",
        ],
        "std_ai6_finding_evidence": ["Athugasemd 9", "Skráð óvissa"],
        "finding_explain_stale_title": ["Titill"],
        "finding_evidence_uncertainty": [UNTRANSLATED_UNCERTAINTY],
        "comparison_evidence_full": ["skráður texti", "annað"],
        "comparison_evidence_anchor_only": ["aðeins texti"],
    }
)


def run_case(name: str) -> dict[str, Any]:
    return _render(_CASES[name](), "is")


def run_case_english(name: str) -> dict[str, Any]:
    return _render(_CASES[name](), "en")


def english_gaps(name: str) -> list[str]:
    return list(_ENGLISH_GAPS.get(name, ()))
