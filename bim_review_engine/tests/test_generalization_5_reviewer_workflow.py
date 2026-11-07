"""GENERALIZATION-5 reviewer workflow tests.

These tests cover the human-qualification boundary, not the engine's automated
evidence. They prove that a decision is append-only, provenance-bound, validated
and never mixed with engine evidence. They do not claim a human review occurred.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def workflow():
    return _load(
        "g5_reviewer_workflow",
        REPO / "snapshots" / "generalization_5" / "tools" / "reviewer_workflow.py",
    )


@pytest.fixture(scope="module")
def navigation_tool():
    return _load(
        "g5_analyze_navigation",
        REPO / "snapshots" / "generalization_5" / "tools" / "analyze_navigation.py",
    )


@pytest.fixture(scope="module")
def package(workflow):
    return workflow.load_package()


def _valid_decision(workflow, package, **overrides):
    payload = {
        "task_id": "G5-Q1",
        "decision": "valid",
        "relationship_valid": True,
        "same_engineering_subject": False,
        "same_physical_component": False,
        "property_evidence_sufficient": True,
        "reviewer_role": "technical drafter",
        "reviewer_label": "R1",
        "reviewer_confidence": 4,
        "rationale_is": "The callout label and the target view heading agree; navigation only.",
        "engineering_interpretation_is": "The callout is a navigation pointer; it does not prove the same component.",
        "missing_evidence_observed": "The target view has no admitted engineering subject.",
        "feature_requests": ["Show the target heading bbox in the reference detail."],
        "observed": {"decision_seconds": 92, "source_lookup_seconds": 31},
        "app": {
            "reference_correct": "yes",
            "highlight_correct": "yes",
            "comparison_useful": "not_applicable",
            "incorrect_or_misleading_suggestion": False,
            "manual_intervention_required": False,
            "manual_intervention_note": None,
            "useful_assistance": True,
        },
        "notes": "",
    }
    payload.update(overrides)
    return payload


def _valid_trial(workflow, package, **overrides):
    payload = {
        "task_id": "G5-T1",
        "mode": "manual",
        "reviewer_role": "technical drafter",
        "reviewer_label": "R1",
        "task_seconds": 180,
        "source_lookup_seconds": 70,
        "navigation_steps": 8,
        "decision": "cannot_determine",
        "correctness_judgment": "correct",
        "independent_ground_truth": False,
        "ground_truth_source": "qualified_reviewer",
        "engine_assertions_seen": 0,
        "incorrect_or_misleading_assertions": 0,
        "useful_evidence_highlighted": 0,
        "manual_corrections": 0,
        "task_supported": False,
        "notes": "",
    }
    payload.update(overrides)
    return payload


def test_tasks_are_neutral_and_mixed(workflow, package):
    tasks = workflow.build_tasks(package)
    assert tasks["status"] == "pending_human_reviewer"
    assert len(tasks["tasks"]) == 6
    assert len(tasks["manual_vs_assisted"]["trials"]) == 6
    assert tasks["case_mix"]["positive"] == 3
    assert tasks["case_mix"]["caution"] == 1
    assert tasks["case_mix"]["uncertain"] == 1
    assert tasks["case_mix"]["negative"] == 1
    assert tasks["question_neutrality"]["g5_neutral_cases"] == [
        "G4H-Q1",
        "G4H-Q2",
        "G4H-Q3",
        "G4H-Q4",
        "G4H-Q5",
        "G4H-Q6",
    ]
    # The original package contains leading wording; the G5 prompts do not.
    assert "G4H-Q1" not in tasks["question_neutrality"]["original_package_neutral_cases"]
    for task in tasks["tasks"]:
        assert task["question_is"]
        assert task["reviewer_fields"]["decision"] is None
        assert task["engine_authority"]
        assert task["recording"]["engine_provenance_required"] is True


def test_decision_is_bound_to_engine_provenance(workflow, package):
    tasks = workflow.build_tasks(package)
    task_index = workflow._task_index(tasks)
    record = workflow._validate_decision(
        _valid_decision(workflow, package), package, task_index
    )
    assert record["human_qualification"] is True
    assert record["human_judgement"] is True
    assert record["engine_evidence_modified"] is False
    assert record["engine_provenance_sha256"]
    assert record["package_sha256"] == workflow.package_digest(package)
    assert record["source_set_sha256"] == workflow.source_set_digest(package)
    assert record["engineering_interpretation_is"]
    assert record["missing_evidence_observed"]
    assert record["feature_requests"] == [
        "Show the target heading bbox in the reference detail."
    ]


def test_decision_refuses_incomplete_and_confidential_content(workflow, package):
    tasks = workflow.build_tasks(package)
    task_index = workflow._task_index(tasks)
    with pytest.raises(workflow.WorkflowError):
        workflow._validate_decision(
            _valid_decision(workflow, package, decision="maybe"), package, task_index
        )
    with pytest.raises(workflow.WorkflowError):
        workflow._validate_decision(
            _valid_decision(workflow, package, reviewer_confidence=6),
            package,
            task_index,
        )
    with pytest.raises(workflow.WorkflowError):
        workflow._validate_decision(
            _valid_decision(workflow, package, rationale_is="C50.137.pdf"),
            package,
            task_index,
        )
    with pytest.raises(workflow.WorkflowError):
        workflow._validate_decision(
            _valid_decision(workflow, package, feature_requests=["C50.137.pdf"]),
            package,
            task_index,
        )
    with pytest.raises(workflow.WorkflowError):
        workflow._validate_decision(
            _valid_decision(
                workflow,
                package,
                app={
                    **_valid_decision(workflow, package)["app"],
                    "incorrect_or_misleading_suggestion": "no",
                },
            ),
            package,
            task_index,
        )
    with pytest.raises(workflow.WorkflowError):
        workflow._validate_decision(
            _valid_decision(workflow, package, engine_provenance_sha256="0" * 64),
            package,
            task_index,
        )


def test_records_are_append_only_and_supersede_preserves_history(
    workflow, package, tmp_path
):
    tasks = workflow.build_tasks(package)
    task_index = workflow._task_index(tasks)
    decisions = tmp_path / "decisions.jsonl"
    first = workflow._validate_decision(
        _valid_decision(workflow, package), package, task_index
    )
    first_id = workflow.append_record(decisions, first)
    assert len(workflow.load_decisions(decisions)) == 1
    assert workflow._active_records(workflow.load_decisions(decisions), "qualification_decision")[0][
        "task_id"
    ] == "G5-Q1"

    second = workflow._validate_decision(
        _valid_decision(
            workflow,
            package,
            decision="ambiguous",
            supersedes=first_id,
            supersedes_reason="Corrected after re-reading the target view.",
        ),
        package,
        task_index,
    )
    workflow.append_record(decisions, second)
    records = workflow.load_decisions(decisions)
    assert len(records) == 2
    active = workflow._active_records(records, "qualification_decision")
    assert len(active) == 1
    assert active[0]["decision"] == "ambiguous"
    assert active[0]["supersedes"] == first_id


def test_trial_requires_planned_mode_and_observed_values(workflow, package):
    tasks = workflow.build_tasks(package)
    trial_index = workflow._trial_index(tasks)
    record = workflow._validate_trial(
        _valid_trial(workflow, package), package, trial_index
    )
    assert record["mode"] == "manual"
    assert record["human_qualification"] is True
    assert record["engine_evidence_modified"] is False
    with pytest.raises(workflow.WorkflowError):
        workflow._validate_trial(
            _valid_trial(workflow, package, mode="assisted"), package, trial_index
        )
    with pytest.raises(workflow.WorkflowError):
        workflow._validate_trial(
            _valid_trial(workflow, package, task_seconds=-1), package, trial_index
        )
    with pytest.raises(workflow.WorkflowError):
        workflow._validate_trial(
            _valid_trial(workflow, package, independent_ground_truth="yes"),
            package,
            trial_index,
        )


def test_aggregate_is_pending_without_human_records(workflow, package):
    tasks = workflow.build_tasks(package)
    results = workflow.aggregate(package, tasks, [])
    assert results["status"] == "pending_human_reviewer"
    assert results["human_qualification"]["decisions_received"] == 0
    assert len(results["pending_tasks"]) == 6
    assert results["completed_tasks"] == []
    assert results["measured"]["qualification"]["tasks_attempted"] is None
    assert results["measured"]["qualification"]["mean_decision_seconds"] is None
    assert results["measured"]["manual_vs_assisted"]["pairs_completed"] == 0
    assert results["measured"]["manual_vs_assisted"]["time_saving_claimed"] is False


def test_aggregate_uses_only_observed_values(workflow, package, tmp_path):
    tasks = workflow.build_tasks(package)
    task_index = workflow._task_index(tasks)
    decisions = tmp_path / "decisions.jsonl"
    record = workflow._validate_decision(
        _valid_decision(workflow, package), package, task_index
    )
    workflow.append_record(decisions, record)
    results = workflow.aggregate(package, tasks, workflow.load_decisions(decisions))
    assert results["human_qualification"]["decisions_received"] == 1
    assert results["measured"]["qualification"]["tasks_attempted"] == 1
    assert results["measured"]["qualification"]["mean_decision_seconds"] == 92
    assert results["measured"]["qualification"]["mean_source_lookup_seconds"] == 31
    assert results["measured"]["qualification"]["correct_automatic_references"] == 1
    assert results["measured"]["manual_vs_assisted"]["pairs_completed"] == 0
    assert results["status"] == "partially_completed"


def test_reason_codes_are_stable(navigation_tool):
    assert (
        navigation_tool._reason_code(
            "target_view_not_located",
            "no printed target view heading equals callout label '5'",
        )
        == "no_printed_view_label_match"
    )
    assert (
        navigation_tool._reason_code(
            "target_view_not_located",
            "no printed target view heading equals callout label '22'",
        )
        == "no_printed_view_label_match"
    )
    assert (
        navigation_tool._reason_code(
            "source_view_not_grounded",
            "the source callout could not be assigned to a grounded source view without guessing",
        )
        == "source_view_unresolved"
    )
    assert (
        navigation_tool._reason_code(
            "revision_authority_unresolved", "source_target_revision_mismatch"
        )
        == "source_target_revision_mismatch"
    )
