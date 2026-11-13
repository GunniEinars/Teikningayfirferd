"""WP6B — grounded review assistant: intent contract and factual retrieval.

Every assertion here uses the production functions. The synthetic contracts make
the expected facts explicit; the final test builds a real SQLite review contract
with persisted human review decisions so no test-local reimplementation of the
counts can pass.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bim_engine import review_assistant as ra
from bim_engine.findings import FindingCandidate
from bim_engine.findings_store import FindingsStore
from bim_engine.review_contract import build_review_contract
from bim_engine.review_mutation import apply_review
from bim_engine.storage import Database


# ---------------------------------------------------------------------------
# Synthetic contract helpers
# ---------------------------------------------------------------------------


def _finding(
    finding_id: int,
    *,
    status: str = "unreviewed",
    drawing: str = "C50.137",
    title: str = "Athugasemd",
    stale: bool = False,
    kind: str = "phase3_finding",
) -> dict:
    return {
        "finding_id": finding_id,
        "kind": kind,
        "rule_id": "R-T",
        "category": "conflicting_marker_target",
        "severity": "inquiry",
        "confidence": "possible_inconsistency",
        "review_status": status,
        "review_note": None,
        "reviewed_by": None,
        "reviewed_at": None,
        "review_revision": 1,
        "machine_stale": stale,
        "title_is": title,
        "summary_is": f"Samantekt {finding_id}",
        "detail_is": "",
        "uncertainty_is": None,
        "fingerprint": f"fp-{finding_id}",
        "evidence": {
            "source": {
                "drawing_identifier": drawing,
                "page_uid": f"p-{drawing}",
                "pdf": {"rel_path": f"{drawing}.pdf"},
                "frame": {},
                "location": {},
            },
            "target": None,
            "source_locations": [],
            "target_locations": [],
            "linked_drawings": [],
        },
        "source_input_ids": [],
        "input_occurrences": [],
    }


def _comparison(
    comparison_id: int,
    *,
    state: str,
    source: str = "C50.131",
    target: str = "C50.132",
    element: str = "U2",
    property_name: str = "marked_element_extent",
    direction: str = "V",
    source_value: str = "1500",
    target_value: str = "1500",
    unit: str = "mm",
    classification: str | None = None,
) -> dict:
    return {
        "comparison_id": comparison_id,
        "comparison_key": f"cmp-{comparison_id}",
        "comparison_kind": "native_dimension",
        "comparison_type": "dimension",
        "machine_stale": False,
        "outcome": state,
        "comparison_state": state,
        "reason": None,
        "element_identifier": element,
        "property_name": property_name,
        "direction": direction,
        "classification": classification,
        "delta": 0 if state == "comparable_equal" else 5,
        "evidence_authority": "verified_native",
        "source_page_uid": f"p-{source}",
        "target_page_uid": f"p-{target}",
        "source_identifier": source,
        "target_identifier": target,
        "source_value": source_value,
        "target_value": target_value,
        "unit": unit,
        "source_side": {"drawing_identifier": source, "page_uid": f"p-{source}"},
        "target_side": {"drawing_identifier": target, "page_uid": f"p-{target}"},
        "both_sides_examined": True,
        "attempted": True,
    }


def _contract(
    *,
    findings: list[dict] | None = None,
    comparisons: list[dict] | None = None,
    drawings: list[str] | None = None,
    coverage: dict | None = None,
    native: dict | None = None,
    local_vlm: dict | None = None,
    freshness: dict | None = None,
    questions: int = 0,
) -> dict:
    comparison_items = comparisons or []
    findings = findings or []
    drawings = drawings or sorted(
        {
            str(item.get("drawing_identifier"))
            for finding in findings
            for item in (finding.get("evidence", {}).get("source"),)
            if item
        }
        | {str(c.get("source_identifier")) for c in comparison_items}
        | {str(c.get("target_identifier")) for c in comparison_items}
    )
    analysis_coverage = {
        "coverage_version": "1.6.0",
        "status": "analyzed_with_findings",
        "overall_status": "analyzed_with_findings",
        "pages_total": 5,
        "pages_evaluated": 5,
        "extraction": {"extracted": 5, "alternative_required": 0, "failed": 0},
        "ocr_required_pages": 0,
        "ocr_completed_pages": 0,
        "ocr_regions_total": 0,
        "ocr_regions_completed": 0,
        "engineering_rules": "complete",
        "identity_coverage": {
            "resolved_pages": 5,
            "ambiguous_pages": 0,
            "unresolved_pages": 0,
        },
        "engineering_evidence": {"annotations_total": 20, "annotations_native": 20},
        "ocr_engineering_evidence": {
            "annotations_total": 0,
            "geometry_corroborated": 0,
            "comparison_admitted": 0,
        },
        "limitations": [],
        "native_dimension_comparison": {},
    }
    if coverage:
        analysis_coverage.update(coverage)
    return {
        "contract": "bim_review_engine.drawing_review",
        "contract_version": "1.29.0",
        "generated_at": "2026-10-31T00:00:00+00:00",
        "run": {
            "run_id": "run-test",
            "source_root": "C:/synthetic",
            "status": "completed",
            "total_files": len(drawings),
            "total_pages": len(drawings),
        },
        "findings": findings,
        "comparisons": {
            "count": len(comparison_items),
            "current_count": sum(1 for c in comparison_items if not c.get("machine_stale")),
            "stale_count": sum(1 for c in comparison_items if c.get("machine_stale")),
            "by_state": {},
            "items": comparison_items,
            "pair_coverage": {
                "candidate_pairs_total": 4,
                "planned_pairs": 2,
                "pairs_compared": 2,
                "pairs_refused": 0,
                "pairs_unexamined": 0,
                "pairs_not_eligible": 2,
            },
        },
        "analysis_coverage": analysis_coverage,
        "native_dimension_comparison": native
        or {
            "status": "completed",
            "engineering_complete": True,
            "pairs_considered": 2,
            "pairs_admitted": 2,
            "pairs_refused": 0,
            "refusal_counts": {},
            "cross_view_pairs_admitted": 0,
            "cross_revision_pairs_admitted": 0,
        },
        "local_vlm": local_vlm
        or {
            "available": False,
            "status": "not_run",
            "note_is": "Staðbundin myndgervigreind var ekki keyrð í þessari yfirferð.",
            "engineering_admitted": 0,
            "comparisons_created": 0,
            "findings_created": 0,
            "advisory_only": True,
        },
        "questions": {"available": True, "total": questions, "items": []},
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
                    "pages": [{"page_uid": f"p-{drawing}", "page_index": 0}],
                }
                for index, drawing in enumerate(drawings)
            ],
        },
        "analysis_mode": {"mode": "v1", "recorded": False, "v2": None, "v1": None},
        "v1_visual": None,
        "source_freshness": freshness
        or {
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


def _answer(contract: dict, question: str) -> dict:
    return ra.answer_question(contract, question, project_id="prj-test")


# ---------------------------------------------------------------------------
# Explicit intent contract
# ---------------------------------------------------------------------------


def test_every_published_example_maps_to_its_own_intent():
    contract = _contract(findings=[_finding(1)])
    for item in ra.SUPPORTED_INTENTS:
        interpretation = ra.interpret_question(item["question"], contract)
        assert interpretation["intent"] == item["id"], (
            item["question"],
            interpretation,
        )


@pytest.mark.parametrize(
    "question",
    [
        "Er hægt að mála húsið?",
        "Hvað er veðrið í dag?",
        "Hver er besti byggingarhlutinn?",
        "Hversu hratt er kerfið?",
    ],
)
def test_unsupported_questions_are_refused_without_items(question):
    answer = _answer(_contract(findings=[_finding(1)]), question)
    assert answer["status"] == "unsupported"
    assert answer["supported"] is False
    assert answer["items"] == []
    assert "ekki svara" in answer["answer_is"]


# ---------------------------------------------------------------------------
# Exact counts and review decisions
# ---------------------------------------------------------------------------


def test_counts_match_the_contract_and_keep_stale_separate():
    contract = _contract(
        findings=[
            _finding(1, status="unreviewed"),
            _finding(2, status="accepted"),
            _finding(3, status="rejected"),
            _finding(4, status="unreviewed", stale=True),
        ]
    )
    answer = _answer(contract, "Hversu margar athugasemdir fundust?")
    facts = answer["facts"]["findings"]
    assert facts["total"] == 4
    assert facts["current"] == 3
    assert facts["stale"] == 1
    assert facts["current_by_review_status"] == {
        "unreviewed": 1,
        "accepted": 1,
        "rejected": 1,
    }
    assert "4 athugasemdir" in answer["answer_is"]
    assert "gildandi niðurstöðu: 3" in answer["answer_is"]


def test_rejected_is_excluded_from_pending_but_preserved_in_history():
    contract = _contract(
        findings=[
            _finding(1, status="unreviewed"),
            _finding(2, status="accepted"),
            _finding(3, status="rejected"),
        ]
    )
    pending = _answer(contract, "Hvað er eftir að yfirfara?")
    assert pending["facts"]["findings"]["pending_current"] == 1
    assert [item["finding_id"] for item in pending["items"]] == [1]

    rejected = _answer(contract, "Hversu mörgum athugasemdum hefur verið hafnað?")
    assert rejected["facts"]["findings"]["rejected"] == 1
    assert [item["finding_id"] for item in rejected["items"]] == [3]
    assert all(item["finding_id"] != 3 for item in pending["items"])


def test_accepted_answer_lists_only_accepted_findings():
    contract = _contract(
        findings=[
            _finding(1, status="unreviewed"),
            _finding(2, status="accepted"),
            _finding(3, status="rejected"),
        ]
    )
    answer = _answer(contract, "Hvaða athugasemdir hafa verið samþykktar?")
    assert answer["facts"]["findings"]["accepted"] == 1
    assert [item["finding_id"] for item in answer["items"]] == [2]
    assert answer["evidence_links"] == [
        {
            "kind": "finding",
            "finding_kind": "phase3_finding",
            "finding_id": 2,
            "title_is": "Athugasemd",
        }
    ]


def test_open_is_pending_and_resolved_is_closed():
    contract = _contract(
        findings=[
            _finding(1, status="open", drawing="C50.130"),
            _finding(2, status="resolved", drawing="C50.131"),
            _finding(3, status="unreviewed", drawing="C50.132"),
        ],
        drawings=["C50.130", "C50.131", "C50.132"],
    )
    pending = _answer(contract, "Hvað er eftir að yfirfara?")
    assert pending["facts"]["findings"]["pending_current"] == 2
    assert [item["finding_id"] for item in pending["items"]] == [1, 3]

    unresolved = _answer(contract, "Hvaða teikningar eru með óleyst atriði?")
    drawings = {item["drawing_identifier"] for item in unresolved["items"]}
    assert drawings == {"C50.130", "C50.132"}


# ---------------------------------------------------------------------------
# Drawing parameters, ambiguity and evidence links
# ---------------------------------------------------------------------------


def test_ambiguous_drawing_prefix_asks_for_clarification():
    contract = _contract(
        findings=[_finding(1, drawing="C50.130"), _finding(2, drawing="C50.137")],
        drawings=["C50.130", "C50.137"],
    )
    answer = _answer(contract, "Hvaða athugasemdir tengjast teikningu C50.13?")
    assert answer["status"] == "clarification_required"
    assert sorted(answer["clarification"]["candidates"]) == ["C50.130", "C50.137"]
    assert answer["items"] == []


def test_unknown_drawing_is_reported_not_replaced():
    contract = _contract(findings=[_finding(1)], drawings=["C50.137"])
    answer = _answer(contract, "Hvaða athugasemdir tengjast teikningu C99.999?")
    assert answer["status"] == "not_found"
    assert "C99.999" in answer["answer_is"]
    assert answer["items"] == []


def test_finding_for_drawing_filters_correctly_and_links_evidence():
    contract = _contract(
        findings=[
            _finding(1, drawing="C50.137"),
            _finding(2, drawing="C50.138"),
        ],
        drawings=["C50.137", "C50.138"],
    )
    answer = _answer(contract, "Hvaða athugasemdir tengjast teikningu c50.137?")
    assert answer["status"] == "answered"
    assert [item["finding_id"] for item in answer["items"]] == [1]
    assert answer["evidence_links"][0]["finding_id"] == 1
    assert answer["evidence_links"][0]["kind"] == "finding"


def test_drawing_answer_mentions_grounded_comparison_count():
    contract = _contract(
        findings=[_finding(1, drawing="C50.137")],
        comparisons=[
            _comparison(1, state="comparable_equal", source="C50.137", target="C50.138")
        ],
        drawings=["C50.137", "C50.138"],
    )
    answer = _answer(contract, "Hvaða athugasemdir tengjast teikningu C50.137?")
    assert "1 samanburður" in answer["answer_is"]
    assert [item["finding_id"] for item in answer["items"]] == [1]


def test_no_findings_for_drawing_is_not_a_clean_drawing_claim():
    contract = _contract(findings=[_finding(1, drawing="C50.138")], drawings=["C50.137", "C50.138"])
    answer = _answer(contract, "Hvaða athugasemdir tengjast teikningu C50.137?")
    assert answer["items"] == []
    assert "staðfestir ekki" in answer["answer_is"]


# ---------------------------------------------------------------------------
# Comparison truthfulness
# ---------------------------------------------------------------------------


def test_equal_comparisons_are_not_described_as_discrepancies():
    contract = _contract(
        comparisons=[
            _comparison(1, state="comparable_equal"),
            _comparison(2, state="comparable_different", source_value="1500", target_value="1510"),
            _comparison(3, state="not_comparable"),
        ]
    )
    equal = _answer(contract, "Hvaða samanburðir voru jafnir?")
    assert equal["facts"]["comparisons"]["equal"] == 1
    assert [item["comparison_id"] for item in equal["items"]] == [1]
    assert "samsvara" in equal["answer_is"]
    assert "hönnunarvilla" not in equal["answer_is"]

    different = _answer(contract, "Fundust mismunandi málsetningar fyrir sama byggingarhluta?")
    assert different["facts"]["comparisons"]["different"] == 1
    assert [item["comparison_id"] for item in different["items"]] == [2]
    assert "krefst yfirferðar" in different["answer_is"]


def test_refused_comparison_is_not_presented_as_valid():
    contract = _contract(comparisons=[_comparison(1, state="not_comparable")])
    equal = _answer(contract, "Hvaða samanburðir voru jafnir?")
    different = _answer(contract, "Fundust mismunandi málsetningar fyrir sama byggingarhluta?")
    listed = _answer(contract, "Hvaða málsetningar voru bornar saman?")
    assert equal["items"] == []
    assert different["items"] == []
    assert [item["comparison_state"] for item in listed["items"]] == ["not_comparable"]
    assert listed["facts"]["comparisons"]["not_comparable"] == 1


def test_revision_change_is_labelled_separately_from_a_discrepancy():
    contract = _contract(
        comparisons=[
            _comparison(
                1,
                state="comparable_different",
                classification="revision_change",
                source="C50.137",
                target="C50.137",
                source_value="1500",
                target_value="1520",
            )
        ]
    )
    answer = _answer(contract, "Fundust mismunandi málsetningar fyrir sama byggingarhluta?")
    assert answer["facts"]["comparisons"]["different"] == 1
    assert answer["facts"]["comparisons"]["different_revision_change"] == 1
    assert "breytingar milli útgáfa" in answer["answer_is"]


def test_element_mark_filters_comparisons_instead_of_returning_all():
    contract = _contract(
        comparisons=[
            _comparison(1, state="comparable_equal", element="U2"),
            _comparison(2, state="comparable_equal", element="U1"),
        ]
    )
    scoped = _answer(contract, "Hvaða samanburðir voru jafnir fyrir U2?")
    assert scoped["facts"]["mark_scope"]["mark"] == "U2"
    assert scoped["facts"]["mark_scope"]["matched"] == 1
    assert [item["comparison_id"] for item in scoped["items"]] == [1]
    assert "Fyrir auðkennið U2" in scoped["answer_is"]

    missing = _answer(contract, "Hvaða samanburðir voru jafnir fyrir HEB160?")
    assert missing["status"] == "not_found"
    assert missing["items"] == []
    assert "HEB160" in missing["answer_is"]


def test_short_unknown_mark_is_refused_and_never_answered_project_wide():
    # WP7-ASSIST-01: "U9" is short enough that it was not recognised as an
    # identifier, so the mark restriction vanished and the answer listed every
    # comparison in the project.
    contract = _contract(
        comparisons=[
            _comparison(1, state="comparable_equal", element="U2"),
            _comparison(2, state="comparable_equal", element="U1"),
        ]
    )
    answer = _answer(contract, "Hvaða samanburðir voru jafnir fyrir U9?")
    assert answer["status"] == "not_found"
    assert answer["items"] == []
    assert answer["facts"] == {}
    assert "U9" in answer["answer_is"]
    assert answer["clarification"]["kind"] == "mark"
    # The project-wide total must never leak into the answer.
    assert "2 samanburðir" not in answer["answer_is"]


def test_multiple_short_unknown_marks_ask_for_clarification():
    contract = _contract(
        comparisons=[_comparison(1, state="comparable_equal", element="U2")]
    )
    answer = _answer(contract, "Hvaða samanburðir voru jafnir fyrir U8 og U9?")
    assert answer["status"] == "clarification_required"
    assert answer["items"] == []
    assert sorted(answer["clarification"]["candidates"]) == ["U8", "U9"]
    assert "1 samanburður" not in answer["answer_is"]


def test_known_short_mark_still_filters_comparisons():
    contract = _contract(
        comparisons=[
            _comparison(n, state="comparable_equal", element="U2") for n in range(1, 7)
        ]
        + [_comparison(7, state="comparable_equal", element="U1")]
    )
    answer = _answer(contract, "Hvaða samanburðir voru jafnir fyrir U2?")
    assert answer["status"] == "answered"
    assert [item["comparison_id"] for item in answer["items"]] == [1, 2, 3, 4, 5, 6]
    assert answer["facts"]["mark_scope"]["matched"] == 6


def test_mark_recorded_only_on_a_finding_is_known():
    finding = _finding(1)
    finding["element_identifier"] = "U2"
    contract = _contract(findings=[finding], drawings=["C50.137"])
    answer = _answer(contract, "Hvaða athugasemdir tengjast auðkenninu U2?")
    assert answer["status"] == "answered"
    assert [item["finding_id"] for item in answer["items"]] == [1]


def test_system_terms_and_ordinary_words_are_not_treated_as_marks():
    contract = _contract(
        comparisons=[_comparison(1, state="comparable_equal", element="U2")]
    )
    for question in (
        "Var V2 notað?",
        "Var OCR notað?",
        "Hversu margir samanburðir voru gerðir?",
        "Hvað fannst í yfirferðinni?",
    ):
        answer = _answer(contract, question)
        assert answer["status"] in {"answered", "unsupported"}, question
        assert answer["status"] != "not_found", question


# ---------------------------------------------------------------------------
# Coverage honesty
# ---------------------------------------------------------------------------


def test_partial_coverage_and_ocr_advisory_are_explicit():
    contract = _contract(
        findings=[_finding(1)],
        coverage={
            "overall_status": "partially_analyzed",
            "extraction": {"extracted": 3, "alternative_required": 2, "failed": 0},
            "ocr_required_pages": 2,
            "ocr_completed_pages": 2,
            "ocr_regions_total": 20,
            "ocr_regions_completed": 20,
            "ocr_engineering_evidence": {
                "annotations_total": 40,
                "geometry_corroborated": 0,
                "comparison_admitted": 0,
            },
            "limitations": ["2 page(s) required an alternative read"],
        },
        native={"status": "completed", "pairs_considered": 0, "pairs_admitted": 0, "pairs_refused": 0},
    )
    answer = _answer(contract, "Hvað gat kerfið ekki yfirfarið?")
    text = answer["answer_is"]
    assert "hlutaþekja" in text
    assert "2 síður þurftu aðra lestur" in text
    assert "40 málsetningartextar fundust" in text
    assert "0 fengu staðfesta rúmfræði" in text
    assert "staðfesta ekki hönnunina" in text
    technical = answer["data_layer"]["technical_limitations"]
    assert "2 page(s) required an alternative read" in technical


def test_ocr_answer_reports_admission_not_just_characters():
    contract = _contract(
        coverage={
            "ocr_required_pages": 2,
            "ocr_completed_pages": 2,
            "ocr_regions_total": 20,
            "ocr_regions_completed": 20,
            "ocr_engineering_evidence": {
                "annotations_total": 40,
                "geometry_corroborated": 3,
                "comparison_admitted": 1,
            },
        }
    )
    answer = _answer(contract, "Var OCR notað?")
    assert "Já, staðbundið OCR var notað" in answer["answer_is"]
    assert "3 þeirra fengu óháða sannreyningu" in answer["answer_is"]
    assert "1 var notaður í verkfræðilegan samanburð" in answer["answer_is"]
    assert "OCR-texti einn og sér" in answer["answer_is"]


def test_vlm_used_but_zero_admitted_is_stated_plainly():
    contract = _contract(
        local_vlm={
            "available": True,
            "status": "completed",
            "engineering_admitted": 0,
            "comparisons_created": 0,
            "findings_created": 0,
            "advisory_only": True,
            "coverage": {"planned": 10, "calls": 10, "advisory_candidates": 8},
        }
    )
    answer = _answer(contract, "Var staðbundið VLM notað og bætti það einhverju við?")
    assert "Já, staðbundið VLM var notað" in answer["answer_is"]
    assert "8 tillögur voru skráðar sem ráðgefandi" in answer["answer_is"]
    assert "bætti engu við verkfræðilegar niðurstöður" in answer["answer_is"]


def test_vlm_not_used_is_stated_without_engineering_claim():
    answer = _answer(_contract(), "Var staðbundið VLM notað og bætti það einhverju við?")
    assert "ekki keyrð" in answer["answer_is"]


def test_source_change_warns_and_does_not_claim_current_results():
    contract = _contract(
        findings=[_finding(1)],
        freshness={
            "current": False,
            "stale": True,
            "verification_limited": False,
            "changed_files": ["C50.137.pdf"],
            "missing_files": [],
            "unreadable_files": [],
        },
    )
    answer = _answer(contract, "Hvað fannst í yfirferðinni?")
    assert any("ATHUGIÐ" in warning for warning in answer["warnings_is"])
    assert "sögulegar" in answer["warnings_is"][0]
    assert answer["scope"]["run_id"] == "run-test"


def test_empty_project_invents_nothing():
    contract = _contract()
    overview = _answer(contract, "Hvað fannst í yfirferðinni?")
    assert "Engar athugasemdir" in overview["answer_is"]
    assert "Engir samanburðir" in overview["answer_is"]
    assert all(item["kind"] == "summary" for item in overview["items"])
    counts = _answer(contract, "Hversu margar athugasemdir fundust?")
    assert counts["facts"]["findings"]["total"] == 0
    assert counts["items"] == []


def test_unsupported_question_never_returns_unrelated_rows():
    contract = _contract(findings=[_finding(1)], comparisons=[_comparison(1, state="comparable_equal")])
    answer = _answer(contract, "Hver er stærsta teikningin?")
    assert answer["status"] == "unsupported"
    assert answer["items"] == []
    support = answer["data_layer"]["supported_intents"]
    assert "findings.count" in support


# ---------------------------------------------------------------------------
# Production contract + persisted human review decisions
# ---------------------------------------------------------------------------


def _candidate(seed: str) -> FindingCandidate:
    return FindingCandidate(
        rule_id="R-T",
        rule_version="3.0.0",
        category="conflicting_marker_target",
        confidence="possible_inconsistency",
        severity="inquiry",
        title_is="Prófun",
        summary_is="Samantekt",
        detail_is="Smáatriði",
        fingerprint_seed=(seed,),
        group_key=None,
        drawings=[],
        evidence=[],
    )


def test_real_contract_respects_persisted_review_decisions(tmp_path: Path):
    db = Database(tmp_path / "wp6.sqlite3")
    try:
        db.init_schema()
        db.create_run("run-real", str(tmp_path), "0.4.0", 20)
        store = FindingsStore(db)
        store.create_detection("det-1", "run-real", "3.0.0", "t", 3, "mf", "dg")
        ids = []
        for seed in ("a", "b", "c"):
            finding_id, _ = store.upsert_finding(
                "run-real", "det-1", "3.0.0", _candidate(seed)
            )
            ids.append(finding_id)
        apply_review(
            db,
            run_id="run-real",
            finding_kind="phase3_finding",
            finding_id=ids[0],
            new_status="accepted",
            reviewed_by="prófari",
        )
        apply_review(
            db,
            run_id="run-real",
            finding_kind="phase3_finding",
            finding_id=ids[1],
            new_status="rejected",
            reviewed_by="prófari",
        )
        contract = build_review_contract(db, "run-real")
        assert {f["finding_id"]: f["review_status"] for f in contract["findings"]} == {
            ids[0]: "accepted",
            ids[1]: "rejected",
            ids[2]: "unreviewed",
        }

        rejected = ra.answer_question(
            contract, "Hversu mörgum athugasemdum hefur verið hafnað?", project_id="p"
        )
        assert rejected["facts"]["findings"]["rejected"] == 1
        assert [item["finding_id"] for item in rejected["items"]] == [ids[1]]

        pending = ra.answer_question(
            contract, "Hvað er eftir að yfirfara?", project_id="p"
        )
        assert pending["facts"]["findings"]["pending_current"] == 1
        assert [item["finding_id"] for item in pending["items"]] == [ids[2]]

        accepted = ra.answer_question(
            contract, "Hvaða athugasemdir hafa verið samþykktar?", project_id="p"
        )
        assert [item["finding_id"] for item in accepted["items"]] == [ids[0]]
    finally:
        db.close()


def test_assistant_module_has_no_model_or_network_dependency():
    source = Path(ra.__file__).read_text(encoding="utf-8")
    for forbidden in (
        "import requests",
        "import httpx",
        "from .local_vlm",
        "from bim_engine.local_vlm",
        "from .deepseek",
        "from bim_engine.deepseek",
        "openai",
    ):
        assert forbidden not in source
    info = ra.assistant_info()
    assert info["language"] == "is"
    assert info["examples"]
    assert all(item["id"] in {entry["id"] for entry in ra.SUPPORTED_INTENTS} for item in info["examples"])


# ---------------------------------------------------------------------------
# WP6-C-R adversarial matrix
# ---------------------------------------------------------------------------


def test_f01_drawing_scoped_comparison_excludes_unrelated_sheets():
    contract = _contract(
        findings=[_finding(1, drawing="C50.137")],
        comparisons=[
            _comparison(1, state="comparable_equal", source="C50.137", target="C50.138"),
            _comparison(2, state="comparable_equal", source="C50.200", target="C50.201"),
        ],
        drawings=["C50.137", "C50.138", "C50.200", "C50.201"],
    )
    answer = _answer(contract, "Hvaða samanburðir voru jafnir fyrir C50.137?")
    assert answer["status"] == "answered"
    assert [item["comparison_id"] for item in answer["items"]] == [1]
    assert answer["facts"]["comparisons"]["current"] == 1
    assert "Fyrir teikningu C50.137" in answer["answer_is"]


def test_f01_unknown_drawing_does_not_return_project_totals():
    contract = _contract(findings=[_finding(1)], drawings=["C50.137"])
    answer = _answer(
        contract, "Hversu margar athugasemdir eru á teikningu C99.999?"
    )
    assert answer["status"] == "not_found"
    assert answer["items"] == []
    assert "C99.999" in answer["answer_is"]


def test_f01_mark_scoped_findings_use_authoritative_mark_identity():
    first = _finding(1)
    first["element_identifier"] = "U2"
    second = _finding(2)
    second["element_identifier"] = "U1"
    contract = _contract(
        findings=[first, second],
        comparisons=[
            _comparison(1, state="comparable_equal", element="TYPELEVEL:U2"),
            _comparison(2, state="comparable_equal", element="TYPELEVEL:U1"),
        ],
        drawings=["C50.137", "C50.138"],
    )
    answer = _answer(
        contract, "Hvaða athugasemdir tengjast auðkenninu U2?"
    )
    assert [item["finding_id"] for item in answer["items"]] == [1]
    assert "Fyrir auðkennið U2" in answer["answer_is"]


def test_f02_failed_native_pass_does_not_claim_full_coverage():
    contract = _contract(
        findings=[_finding(1)],
        coverage={
            "overall_status": "analyzed_with_findings",
            "engineering_rules": "partial",
        },
        native={
            "status": "failed",
            "pairs_considered": 1,
            "pairs_admitted": 0,
            "pairs_refused": 1,
        },
    )
    answer = _answer(contract, "Hvað fannst í yfirferðinni?")
    assert "Verkfræðileg þekja er ekki full" in answer["answer_is"]
    assert "V1 samanburður mistókst" in answer["answer_is"]
    assert "Jöfn gildi staðfesta" not in answer["answer_is"]


def test_f02_zero_equal_comparisons_does_not_claim_confirmed_equality():
    contract = _contract(
        comparisons=[_comparison(1, state="not_comparable")],
    )
    answer = _answer(contract, "Hvað fannst í yfirferðinni?")
    assert "Engir jafnir samanburðir" in answer["answer_is"]
    assert "Jöfn gildi staðfesta" not in answer["answer_is"]


def test_f03_every_persisted_comparison_state_is_accounted():
    states = [
        "comparable_equal",
        "comparable_different",
        "conflicting_source_observations",
        "not_comparable",
        "insufficient_evidence",
        "model_verdict_conflicts_with_evidence",
        "model_claim_unsupported",
        "incomplete_or_failed",
    ]
    contract = _contract(
        comparisons=[
            _comparison(index + 1, state=state) for index, state in enumerate(states)
        ]
    )
    answer = _answer(contract, "Hversu margir samanburðir voru gerðir?")
    summary = answer["facts"]["comparisons"]
    assert summary["current"] == len(states)
    assert sum(summary["by_state"].values()) == len(states)
    assert sum(summary["by_group"].values()) == len(states)
    assert summary["unresolved"] >= 1
    assert summary["incomplete"] >= 2
    assert "óleystir" in answer["answer_is"]
    assert "ófullnægjandi" in answer["answer_is"]

    different = _answer(
        contract, "Fundust mismunandi málsetningar fyrir sama byggingarhluta?"
    )
    ids = {item["comparison_id"] for item in different["items"]}
    assert 2 in ids  # comparable_different
    assert 3 in ids  # conflicting_source_observations
    assert 5 not in ids  # insufficient_evidence


def test_f04_vlm_not_applicable_is_not_reported_as_used():
    contract = _contract(
        local_vlm={
            "available": True,
            "status": "not_applicable",
            "engineering_admitted": 0,
            "comparisons_created": 0,
            "findings_created": 0,
            "coverage": {"planned": 0, "model_calls": 0, "visual_candidates": 0},
        }
    )
    answer = _answer(contract, "Var staðbundið VLM notað og bætti það einhverju við?")
    assert "ekki viðeigandi" in answer["answer_is"]
    assert "Já, staðbundið VLM var notað" not in answer["answer_is"]


def test_f04_vlm_counts_come_from_model_calls_and_visual_candidates():
    contract = _contract(
        local_vlm={
            "available": True,
            "status": "completed",
            "engineering_admitted": 0,
            "comparisons_created": 0,
            "findings_created": 0,
            "coverage": {"planned": 6, "model_calls": 6, "visual_candidates": 4},
        }
    )
    answer = _answer(contract, "Var staðbundið VLM notað og bætti það einhverju við?")
    assert "6 af 6 fyrirspurnum keyrðar" in answer["answer_is"]
    assert "4 tillögur voru skráðar sem ráðgefandi" in answer["answer_is"]


def test_f04_vlm_failed_before_call_is_not_used():
    contract = _contract(
        local_vlm={
            "available": True,
            "status": "failed",
            "engineering_admitted": 0,
            "comparisons_created": 0,
            "findings_created": 0,
            "coverage": {"planned": 3, "model_calls": 0, "visual_candidates": 0},
        }
    )
    answer = _answer(contract, "Var staðbundið VLM notað og bætti það einhverju við?")
    assert "mistókst áður en líkan var kallað" in answer["answer_is"]
    assert "Já, staðbundið VLM var notað" not in answer["answer_is"]


def test_f05_open_questions_exclude_resolved_questions():
    contract = _contract()
    contract["questions"] = {
        "available": True,
        "total": 3,
        "items": [
            {"status": "open"},
            {"status": "resolved"},
            {"status": "open"},
        ],
    }
    answer = _answer(contract, "Hvað gat kerfið ekki yfirfarið?")
    assert answer["facts"]["coverage"]["questions_open"] == 2
    assert answer["facts"]["coverage"]["questions_total"] == 3
    assert "2 opnar greiningarspurningar" in answer["answer_is"]


def test_f06_colliding_finding_ids_require_kind_qualification():
    contract = _contract(
        findings=[
            _finding(1, kind="phase3_finding", title="Fasi 3"),
            _finding(1, kind="visual_finding", title="Sjónræn"),
        ],
        drawings=["C50.137"],
    )
    ambiguous = _answer(contract, "Hvað segir athugasemd 1?")
    assert ambiguous["status"] == "clarification_required"
    assert len(ambiguous["clarification"]["candidates"]) == 2
    assert len(ambiguous["items"]) == 2

    qualified = _answer(contract, "Hvað segir athugasemd phase3_finding 1?")
    assert qualified["status"] == "answered"
    assert [item["finding_kind"] for item in qualified["items"]] == ["phase3_finding"]


def test_f07_required_ocr_with_zero_completed_is_not_success():
    contract = _contract(
        coverage={
            "ocr_required_pages": 1,
            "ocr_completed_pages": 0,
            "ocr_regions_total": 2,
            "ocr_regions_completed": 0,
            "ocr_engineering_evidence": {
                "annotations_total": 0,
                "geometry_corroborated": 0,
                "comparison_admitted": 0,
            },
        }
    )
    answer = _answer(contract, "Var OCR notað?")
    assert "engin síða var OCR-uð" in answer["answer_is"]
    assert "Já, staðbundið OCR var notað" not in answer["answer_is"]

    historical = _contract(
        coverage={
            "ocr_required_pages": 0,
            "ocr_completed_pages": 0,
            "ocr_engineering_evidence": {
                "annotations_total": 2,
                "geometry_corroborated": 0,
                "comparison_admitted": 0,
            },
        }
    )
    historical_answer = _answer(historical, "Var OCR notað?")
    assert "frá fyrri vinnslu" in historical_answer["answer_is"]
    assert "Já, staðbundið OCR var notað" not in historical_answer["answer_is"]


def test_f08_failed_native_pass_does_not_claim_completed_search():
    contract = _contract(
        coverage={"overall_status": "partially_analyzed"},
        native={
            "status": "failed",
            "pairs_considered": 0,
            "pairs_admitted": 0,
            "pairs_refused": 0,
        },
    )
    answer = _answer(
        contract, "Af hverju var ekki hægt að bera saman ákveðnar teikningar?"
    )
    assert "V1 samanburði lauk ekki" in answer["answer_is"]
    assert "Enginn samanburðarhæfur þáttur fannst" not in answer["answer_is"]


def test_f08_admitted_cross_view_work_is_not_reported_as_none():
    contract = _contract(
        native={
            "status": "completed",
            "pairs_considered": 0,
            "pairs_admitted": 0,
            "pairs_refused": 0,
            "cross_view_pairs_admitted": 2,
        }
    )
    answer = _answer(
        contract, "Af hverju var ekki hægt að bera saman ákveðnar teikningar?"
    )
    assert "Fjölteikningssamanburður" in answer["answer_is"]
    assert "Enginn samanburðarhæfur þáttur fannst" not in answer["answer_is"]


def test_f09_subject_and_linked_drawings_follow_results_projection():
    finding = _finding(1, drawing="C50.137")
    finding["evidence"]["source_locations"] = [
        {
            "drawing_identifier": "C50.137",
            "observed_evidence": False,
            "pdf": {"rel_path": "C50.137.pdf"},
        },
        {
            "drawing_identifier": "C50.138",
            "observed_evidence": True,
            "pdf": {"rel_path": "C50.138.pdf"},
        },
    ]
    finding["evidence"]["target_references"] = [
        {
            "drawing_identifier": "C50.999",
            "pdf": {"rel_path": "C50.999.pdf", "available": False},
        }
    ]
    finding["source_input_ids"] = ["inp-x"]
    contract = _contract(
        findings=[finding],
        drawings=["C50.137", "C50.138", "C50.999", "C50.200"],
    )
    contract["inventory"]["files"].append(
        {
            "input_id": "inp-x",
            "rel_path": "C50.200.pdf",
            "drawing_identifier": "C50.200",
            "status": "extracted",
            "pages": [{"page_uid": "p-C50.200", "page_index": 0}],
        }
    )
    item = _answer(
        contract, "Hvaða athugasemdir tengjast teikningu C50.138?"
    )["items"][0]
    assert item["drawings"] == ["C50.138"]
    assert "C50.999" in item["linked_drawings"]

    reference = _answer(
        contract, "Hvaða athugasemdir tengjast teikningu C50.999?"
    )
    assert [entry["finding_id"] for entry in reference["items"]] == [1]

    input_fallback = _answer(
        contract, "Hvaða athugasemdir tengjast teikningu C50.200?"
    )
    assert [entry["finding_id"] for entry in input_fallback["items"]] == [1]


def test_f11_f12_f17_transport_fields_are_bounded_and_truthful():
    contract = _contract(
        findings=[_finding(1)],
        comparisons=[_comparison(1, state="comparable_equal")],
        coverage={
            "ocr_required_pages": 1,
            "ocr_completed_pages": 1,
            "ocr_regions_total": 3,
            "ocr_regions_completed": 3,
            "ocr_engineering_evidence": {
                "annotations_total": 4,
                "geometry_corroborated": 1,
                "comparison_admitted": 1,
            },
        },
    )
    limitations = _answer(contract, "Hvað gat kerfið ekki yfirfarið?")
    item = limitations["items"][0]
    assert item["pages_evaluated"] == 5
    assert item["ocr_geometry_corroborated"] == 1
    assert item["ocr_comparison_admitted"] == 1
    assert "data" not in limitations["facts"]
    assert "facts" not in limitations["data_layer"]

    count = _answer(contract, "Hversu margir samanburðir voru gerðir?")
    assert count["items"][0]["comparisons_current"] == 1


def test_f13_all_known_statuses_have_icelandic_labels():
    contract = _contract(
        findings=[_finding(1, status="open"), _finding(2, status="resolved")],
        coverage={"overall_status": "not_analyzed"},
    )
    findings = _answer(contract, "Hvaða athugasemdir eru skráðar?")
    assert "opin" in findings["answer_is"]
    assert "leyst" in findings["answer_is"]
    coverage = _answer(contract, "Hvað gat kerfið ekki yfirfarið?")
    assert "ógreint" in coverage["answer_is"]


def test_rj7_chain_member_question_uses_persisted_finding_and_coverage():
    finding = _finding(
        7,
        title="Hlutmál í víddarkeðju stemmir ekki við teiknaða lengd sína",
    )
    finding["rule_id"] = "R-J7"
    finding["category"] = "dimension_chain_member_contradiction"
    finding["summary_is"] = (
        "Á teikningunni C50.137 stemmir hlutmálið 250 mm ekki við teiknaða "
        "lengd sína (200 mm)."
    )
    contract = _contract(
        findings=[finding],
        coverage={
            "dimension_chain_member_coverage": {
                "version": "1.1.1",
                "status": "completed",
                "qualified_chains": 3,
                "signature_chains": 1,
                "advisory_inquiries": 1,
                "gated_out": 0,
                "members_skipped_by_gate": 2,
                "members_without_usable_ends": 4,
                "members_lost_millimetre_qualification": 1,
                "readings_included": 40,
            }
        },
    )
    answer = _answer(
        contract, "Hvað er R-J7 og hvaða hlutmál stangast á við heildarmálið?"
    )
    assert answer["intent"] == "findings.chain_member"
    assert "R-J7" in answer["answer_is"]
    assert "250 mm" in answer["answer_is"] or "hlutmál" in answer["answer_is"]
    assert "ekki staðfest hönnunarvilla" in answer["answer_is"]
    assert [item["finding_id"] for item in answer["items"]] == [7]
    assert (
        answer["facts"]["coverage"]["chain_member"]["qualified_chains"] == 3
    )
    english = _answer(
        contract,
        "What is R-J7 and which chain member contradicts its overall dimension?",
    )
    assert english["intent"] == "findings.chain_member"


def test_f19_assistant_info_declares_capability_and_exact_intent_count():
    info = ra.assistant_info()
    assert info["version"] == "1.3.19"
    assert info["capabilities"]["review_assistant"] is True
    assert info["capabilities"]["model_required"] is False
    assert info["capabilities"]["english_question_variants"] is True
    assert info["capabilities"]["short_selected_record_followups"] is True
    assert info["question_languages"] == ["is", "en"]
    assert len(info["intents"]) == 18
    assert {item["id"] for item in info["intents"]} == {
        item["id"] for item in ra.SUPPORTED_INTENTS
    }
    assert all(item.get("question_en") for item in info["intents"])


def test_english_question_variants_map_to_their_published_intent():
    contract = _contract(
        findings=[_finding(1)],
        comparisons=[_comparison(1, state="comparable_equal")],
    )
    for item in ra.SUPPORTED_INTENTS:
        english = ra._ENGLISH_QUESTIONS[item["id"]]
        interpretation = ra.interpret_question(english, contract)
        assert interpretation["intent"] == item["id"], (
            english,
            interpretation,
        )


def _finding_context(finding_id: int = 1, *, kind: str = "phase3_finding") -> dict:
    return {
        "kind": "finding",
        "project_id": "prj-test",
        "run_id": "run-test",
        "finding_kind": kind,
        "finding_id": finding_id,
    }


def test_short_followups_require_and_use_a_validated_selected_record():
    contract = _contract(findings=[_finding(1)])
    context = _finding_context()

    without_context = ra.answer_question(
        contract, "Af hverju?", project_id="prj-test"
    )
    assert without_context["status"] == "unsupported"
    assert without_context["items"] == []

    explanation = ra.answer_question(
        contract, "Af hverju?", project_id="prj-test", context=context
    )
    assert explanation["intent"] == "context.record"
    assert explanation["status"] == "answered"
    assert explanation["context"]["status"] == "resolved"
    assert "#1" in explanation["answer_is"]
    assert "athugasemd" in explanation["answer_is"].lower()

    evidence = ra.answer_question(
        contract, "Hvaða gögn?", project_id="prj-test", context=context
    )
    assert evidence["intent"] == "context.record"
    assert evidence["context"]["mode"] == "evidence"
    assert "sönnunargögn" in evidence["answer_is"].lower()

    english = ra.answer_question(
        contract, "Why?", project_id="prj-test", context=context
    )
    assert english["intent"] == "context.record"
    assert english["context"]["mode"] == "explain"


def test_short_followup_does_not_override_an_explicit_question():
    contract = _contract(
        findings=[_finding(1)],
        comparisons=[_comparison(1, state="comparable_equal")],
    )
    context = _finding_context()
    coverage = ra.answer_question(
        contract,
        "Why could the drawings not be compared?",
        project_id="prj-test",
        context=context,
    )
    assert coverage["intent"] == "coverage.why_not_compared"
    explicit = ra.answer_question(
        contract,
        "What does finding 1 say?",
        project_id="prj-test",
        context=context,
    )
    assert explicit["intent"] == "findings.by_id"


