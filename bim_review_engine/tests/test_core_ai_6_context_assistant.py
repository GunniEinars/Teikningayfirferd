"""CORE-AI-6 — validated selected-record context for the Results assistant.

These tests exercise the production assistant, context validator and navigation
link shapes. They deliberately keep the selected record separate from the rest
of the contract so a project-wide fallback cannot pass by accident.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from bim_engine import review_assistant as ra
from bim_engine.findings import FindingCandidate
from bim_engine.findings_store import FindingsStore
from bim_engine.storage import Database


def _finding(
    finding_id: int,
    *,
    status: str = "unreviewed",
    severity: str = "inquiry",
    stale: bool = False,
    kind: str = "phase3_finding",
    drawing: str = "C50.137",
    with_evidence: bool = True,
) -> dict:
    evidence = {
        "source": (
            {
                "drawing_identifier": drawing,
                "page_uid": f"page-{drawing}",
                "pdf": {"rel_path": f"{drawing}.pdf"},
                "frame": {},
                "location": {"status": "exact"},
            }
            if with_evidence
            else None
        ),
        "target": None,
        "source_locations": [],
        "target_locations": [],
        "target_references": [],
        "linked_drawings": [],
    }
    return {
        "finding_id": finding_id,
        "kind": kind,
        "rule_id": "R-T",
        "category": "conflicting_marker_target",
        "severity": severity,
        "confidence": "possible_inconsistency",
        "review_status": status,
        "machine_stale": stale,
        "title_is": f"Athugasemd {finding_id}",
        "summary_is": f"Samantekt {finding_id}",
        "uncertainty_is": "Skráð óvissa",
        "fingerprint": f"fp-{finding_id}",
        "element_identifier": "U2",
        "evidence": evidence,
        "source_input_ids": [],
    }


def _comparison(
    comparison_id: int,
    *,
    state: str = "comparable_equal",
    source_value: str = "1500",
    target_value: str = "1500",
    stale: bool = False,
) -> dict:
    return {
        "comparison_id": comparison_id,
        "comparison_key": f"cmp-{comparison_id}",
        "comparison_kind": "native_dimension",
        "comparison_type": "dimension",
        "machine_stale": stale,
        "outcome": state,
        "comparison_state": state,
        "reason": "recorded reason" if state != "comparable_equal" else None,
        "element_identifier": "U2",
        "property_name": "marked_element_extent",
        "direction": "V",
        "classification": None,
        "delta": 0 if state == "comparable_equal" else -10,
        "evidence_authority": "verified_native",
        "both_sides_examined": True,
        "attempted": True,
        "source_page_uid": "p-source",
        "target_page_uid": "p-target",
        "source_identifier": "C50.131",
        "target_identifier": "C50.132",
        "source_value": source_value,
        "target_value": target_value,
        "unit": "mm",
        "source_side": {
            "drawing_identifier": "C50.131",
            "page_uid": "p-source",
            "location": {"status": "exact"},
        },
        "target_side": {
            "drawing_identifier": "C50.132",
            "page_uid": "p-target",
            "location": {"status": "exact"},
        },
    }


def _contract(*, findings: list[dict], comparisons: list[dict]) -> dict:
    return {
        "contract": "bim_review_engine.drawing_review",
        "contract_version": "1.32.1",
        "generated_at": "2026-11-02T00:00:00+00:00",
        "run": {
            "run_id": "run-1",
            "source_root": "C:/synthetic",
            "status": "completed",
            "total_files": 2,
            "total_pages": 2,
        },
        "findings": findings,
        "comparisons": {
            "count": len(comparisons),
            "current_count": sum(1 for item in comparisons if not item.get("machine_stale")),
            "stale_count": sum(1 for item in comparisons if item.get("machine_stale")),
            "by_state": {},
            "items": comparisons,
            "pair_coverage": {},
        },
        "analysis_coverage": {
            "status": "analyzed_with_findings",
            "overall_status": "analyzed_with_findings",
            "pages_total": 2,
            "pages_evaluated": 2,
            "extraction": {"extracted": 2, "alternative_required": 0, "failed": 0},
            "engineering_rules": "complete",
            "identity_coverage": {
                "resolved_pages": 2,
                "ambiguous_pages": 0,
                "unresolved_pages": 0,
            },
            "ocr_engineering_evidence": {
                "annotations_total": 0,
                "geometry_corroborated": 0,
                "comparison_admitted": 0,
            },
            "limitations": [],
            "native_dimension_comparison": {},
        },
        "native_dimension_comparison": {
            "status": "completed",
            "engineering_complete": True,
            "pairs_considered": len(comparisons),
            "pairs_admitted": len(comparisons),
            "pairs_refused": 0,
            "refusal_counts": {},
        },
        "inventory": {
            "total_files": 2,
            "total_pages": 2,
            "processed_pages": 2,
            "files": [
                {
                    "input_id": "inp-1",
                    "rel_path": "C50.137.pdf",
                    "drawing_identifier": "C50.137",
                    "status": "extracted",
                    "pages": [{"page_uid": "page-C50.137", "page_index": 0}],
                }
            ],
        },
        "questions": {"available": True, "total": 0, "items": []},
        "analysis_mode": {"mode": "v1", "recorded": False, "v2": None, "v1": None},
        "source_freshness": {
            "current": True,
            "stale": False,
            "verification_limited": False,
            "changed_files": [],
            "missing_files": [],
            "unreadable_files": [],
        },
        "counts": {"total": len(findings)},
    }


def _finding_context(finding_id: int = 5, **overrides) -> dict:
    context = {
        "kind": "finding",
        "project_id": "prj-1",
        "run_id": "run-1",
        "finding_kind": "phase3_finding",
        "finding_id": finding_id,
    }
    context.update(overrides)
    return context


def _comparison_context(comparison_id: int = 3, **overrides) -> dict:
    context = {
        "kind": "comparison",
        "project_id": "prj-1",
        "run_id": "run-1",
        "comparison_id": comparison_id,
    }
    context.update(overrides)
    return context


def _answer(contract: dict, question: str, context: dict | None = None) -> dict:
    return ra.answer_question(
        contract, question, project_id="prj-1", context=context
    )


@pytest.fixture()
def contract() -> dict:
    return _contract(
        findings=[
            _finding(5),
            _finding(6, status="rejected"),
            _finding(7, status="accepted", severity="warning"),
            _finding(8, stale=True),
            _finding(9, with_evidence=False),
        ],
        comparisons=[
            _comparison(3),
            _comparison(4, state="comparable_different", target_value="1510"),
            _comparison(5, state="not_comparable"),
            _comparison(6, stale=True),
        ],
    )


def test_selected_finding_explains_only_that_record(contract):
    answer = _answer(contract, "Útskýrðu þessa athugasemd.", _finding_context())
    assert answer["status"] == "answered"
    assert answer["intent"] == "context.record"
    assert answer["context"]["status"] == "resolved"
    assert answer["context"]["kind"] == "finding"
    assert answer["context"]["finding_id"] == 5
    assert answer["facts"]["findings"]["total"] == 1
    assert [item["finding_id"] for item in answer["items"]] == [5]
    assert answer["evidence_links"] == [
        {
            "kind": "finding",
            "finding_kind": "phase3_finding",
            "finding_id": 5,
            "title_is": "Athugasemd 5",
            "context_selected": True,
        }
    ]
    # The other five current/stale findings must not leak into the answer.
    assert "6" not in answer["answer_is"]


def test_selected_comparison_explains_what_was_compared(contract):
    answer = _answer(contract, "Hvað var borið saman hér?", _comparison_context())
    assert answer["status"] == "answered"
    assert answer["context"]["status"] == "resolved"
    assert answer["context"]["kind"] == "comparison"
    assert answer["context"]["comparison_id"] == 3
    assert [item["comparison_id"] for item in answer["items"]] == [3]
    assert answer["evidence_links"][0]["kind"] == "comparison"
    assert answer["evidence_links"][0]["comparison_id"] == 3
    assert "1500" in answer["answer_is"]
    assert "C50.131" in answer["answer_is"]


def test_navigation_link_is_the_selected_record_not_an_unrelated_row(contract):
    finding = _answer(contract, "Opnaðu þessa athugasemd.", _finding_context())
    comparison = _answer(contract, "Opnaðu þennan samanburð.", _comparison_context())
    assert finding["evidence_links"][0]["finding_id"] == 5
    assert comparison["evidence_links"][0]["comparison_id"] == 3
    assert all(
        link.get("context_selected") for link in finding["evidence_links"] + comparison["evidence_links"]
    )


def test_unknown_record_identity_is_refused_without_project_totals(contract):
    answer = _answer(contract, "Útskýrðu þessa athugasemd.", _finding_context(999))
    assert answer["status"] == "not_found"
    assert answer["items"] == []
    assert answer["evidence_links"] == []
    assert answer["facts"] == {}
    assert answer["context"]["reason"] == "context_record_not_found"
    assert "3 samanburðir" not in answer["answer_is"]


def test_stale_analysis_run_identity_is_refused(contract):
    answer = _answer(
        contract,
        "Útskýrðu þessa athugasemd.",
        _finding_context(run_id="previous-run"),
    )
    assert answer["status"] == "not_found"
    assert answer["context"]["reason"] == "context_run_mismatch"
    assert answer["items"] == []


def test_cross_project_context_is_refused(contract):
    answer = _answer(
        contract,
        "Útskýrðu þennan samanburð.",
        _comparison_context(project_id="prj-other"),
    )
    assert answer["status"] == "not_found"
    assert answer["context"]["reason"] == "context_project_mismatch"
    assert answer["items"] == []


def test_stale_record_is_not_used_as_current_context(contract):
    finding = _answer(contract, "Útskýrðu þessa athugasemd.", _finding_context(8))
    comparison = _answer(contract, "Útskýrðu þennan samanburð.", _comparison_context(6))
    assert finding["context"]["reason"] == "context_record_stale"
    assert comparison["context"]["reason"] == "context_record_stale"
    assert finding["items"] == []
    assert comparison["items"] == []


@pytest.mark.parametrize(
    "question",
    [
        "Útskýrðu þetta.",
        "Hvað var borið saman hér?",
        "Explain this finding.",
    ],
)
def test_ambiguous_reference_without_selection_asks_for_clarification(contract, question):
    answer = _answer(contract, question)
    assert answer["status"] == "clarification_required"
    assert answer["items"] == []
    assert answer["evidence_links"] == []
    assert answer["facts"] == {}
    assert "giska" in answer["answer_is"]


def test_selected_record_type_must_match_the_question(contract):
    answer = _answer(
        contract,
        "Hvað var borið saman hér?",
        _finding_context(),
    )
    assert answer["status"] == "clarification_required"
    assert answer["items"] == []
    assert "samanburð" in answer["answer_is"]


def test_deictic_drawing_reference_does_not_bind_to_a_selected_finding(contract):
    answer = _answer(
        contract,
        "Hvaða athugasemdir tengjast þessari teikningu?",
        _finding_context(),
    )
    assert answer["status"] == "clarification_required"
    assert answer["items"] == []
    assert "teikning" in answer["answer_is"]


def test_whole_review_wording_does_not_bind_to_a_selected_record(contract):
    answer = _answer(
        contract,
        "Hvaða athugasemdir eru skráðar í þessari yfirferð?",
        _finding_context(),
    )
    assert answer["status"] == "answered"
    assert answer["intent"] == "findings.list"
    assert answer["context"]["status"] == "resolved"


def test_missing_source_evidence_is_stated_not_invented(contract):
    answer = _answer(
        contract,
        "Hvaða gögn styðja þessa athugun?",
        _finding_context(9),
    )
    assert answer["status"] == "answered"
    assert "Engin staðbundin sönnunargögn" in answer["answer_is"]
    assert "page-" not in answer["answer_is"]


def test_rejected_pending_and_accepted_findings_are_distinguished(contract):
    rejected = _answer(contract, "Af hverju var þetta merkt sem fyrirspurn?", _finding_context(6))
    pending = _answer(contract, "Af hverju var þetta merkt sem fyrirspurn?", _finding_context(5))
    accepted = _answer(contract, "Af hverju var þetta merkt sem fyrirspurn?", _finding_context(7))
    assert "hafnað" in rejected["answer_is"]
    assert "ekki gild staðfest" in rejected["answer_is"]
    assert "bíður" in pending["answer_is"]
    assert "ekki staðfest" in pending["answer_is"]
    assert "samþykkt" in accepted["answer_is"]
    assert "mannleg" in accepted["answer_is"]


def test_inquiry_wording_does_not_promote_a_candidate_to_a_defect(contract):
    answer = _answer(contract, "Af hverju var þetta merkt sem fyrirspurn?", _finding_context())
    assert "fyrirspurn" in answer["answer_is"]
    assert "ekki staðfestur hönnunargalli" in answer["answer_is"]
    assert "staðfestur galli" not in answer["answer_is"].replace(
        "ekki staðfestur galli", ""
    )


def test_admission_answer_uses_recorded_state_and_reason(contract):
    refused = _answer(contract, "Af hverju var þessi samanburður hafnaður?", _comparison_context(5))
    changed = _answer(contract, "Af hverju var þessi samanburður samþykktur?", _comparison_context(4))
    assert refused["status"] == "answered"
    assert "Skráð staða" in refused["answer_is"]
    assert "recorded reason" in refused["answer_is"]
    assert "vélræn ábending" in changed["answer_is"] or "mismun" in changed["answer_is"].lower()
    assert "staðfest hönnunarvilla" in changed["answer_is"]


def test_no_selected_context_preserves_the_existing_answer(contract):
    baseline = _answer(contract, "Hvað fannst í yfirferðinni?")
    assert baseline["status"] == "answered"
    assert baseline["intent"] == "overview.summary"
    assert baseline["context"]["status"] == "absent"
    assert baseline["items"]


def test_context_is_backward_compatible_with_direct_engine_calls(contract):
    direct = ra.answer_question(contract, "Hversu margar athugasemdir fundust?", project_id="prj-1")
    assert direct["status"] == "answered"
    assert direct["context"]["status"] == "absent"
    assert direct["facts"]["findings"]["total"] == 5


def test_context_contract_is_published_and_includes_the_chain_member_intent():
    info = ra.assistant_info()
    assert info["capabilities"]["selected_record_context"] is True
    assert info["context"]["version"] == ra.ASSISTANT_CONTEXT_VERSION
    assert set(info["context"]["kinds"]) == {"finding", "comparison"}
    # The published intent set is the contract; assert it, including the
    # EV-3D `findings.chain_member` intent, instead of pinning a bare count that
    # silently drifted when that intent was added.
    intent_ids = {item["id"] for item in info["intents"]}
    assert len(intent_ids) == len(info["intents"]) == 18
    assert intent_ids == {
        "overview.summary",
        "findings.count",
        "comparisons.count",
        "findings.pending",
        "findings.rejected",
        "findings.accepted",
        "findings.for_drawing",
        "drawings.unresolved",
        "comparisons.list",
        "comparisons.different",
        "comparisons.equal",
        "coverage.limitations",
        "coverage.why_not_compared",
        "coverage.ocr",
        "coverage.vlm",
        "findings.chain_member",
        "findings.by_id",
        "findings.list",
    }


def test_real_bridge_transport_carries_and_revalidates_context(tmp_path: Path):
    db = Database(tmp_path / "bim_review.sqlite3")
    try:
        db.init_schema()
        db.create_run("run-1", str(tmp_path), "0.4.0", 1)
        store = FindingsStore(db)
        store.create_detection("det-1", "run-1", "3.0.0", "t", 3, "mf", "dg")
        candidate = FindingCandidate(
            rule_id="R-T",
            rule_version="3.0.0",
            category="conflicting_marker_target",
            confidence="possible_inconsistency",
            severity="inquiry",
            title_is="Prófun",
            summary_is="Samantekt",
            detail_is="Smáatriði",
            fingerprint_seed=("bridge",),
            group_key=None,
            drawings=[],
            evidence=[],
        )
        finding_id, _ = store.upsert_finding("run-1", "det-1", "3.0.0", candidate)
    finally:
        db.close()

    bridge = Path(__file__).resolve().parents[2] / "desktop" / "bridge" / "bim_bridge.py"
    context = {
        "kind": "finding",
        "project_id": "prj-1",
        "run_id": "run-1",
        "finding_kind": "phase3_finding",
        "finding_id": finding_id,
    }

    def call(payload: dict) -> dict:
        completed = subprocess.run(
            [
                sys.executable,
                str(bridge),
                "review-assistant",
                "--data-dir",
                str(tmp_path),
                "--run-id",
                "run-1",
                "--question",
                "Útskýrðu þessa athugasemd.",
                "--project-id",
                "prj-1",
                "--context-json",
                json.dumps(payload, ensure_ascii=False),
            ],
            cwd=str(bridge.parents[2]),
            text=True,
            capture_output=True,
            timeout=120,
        )
        assert completed.returncode == 0, completed.stderr
        return json.loads(completed.stdout)

    answer = call(context)["data"]
    assert answer["status"] == "answered"
    assert answer["context"]["status"] == "resolved"
    assert answer["evidence_links"][0]["finding_id"] == finding_id

    stale = call({**context, "run_id": "older-run"})["data"]
    assert stale["status"] == "not_found"
    assert stale["context"]["reason"] == "context_run_mismatch"
    assert stale["items"] == []
