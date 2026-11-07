"""GENERALIZATION-5 reviewer workflow and human-qualification recording.

This module is deliberately separate from the engine's automated evidence. It
builds a reviewer task package from the GENERALIZATION-4H qualification package,
verifies the six cases against persisted evidence read-only, and records human
decisions in an append-only JSONL sidecar. It never writes the review database
and never modifies engine evidence, comparisons or findings.

Commands:

    python snapshots/generalization_5/tools/reviewer_workflow.py verify \
        --db <isolated bim_review.sqlite3> --source-root <authorized src> \
        --out snapshots/generalization_5/data/case-audit.json

    python snapshots/generalization_5/tools/reviewer_workflow.py build-tasks \
        --out GENERALIZATION_5_REVIEWER_TASKS.json

    python snapshots/generalization_5/tools/reviewer_workflow.py record \
        --task G5-Q1 --decision valid --reviewer-role "technical drafter" \
        --reviewer-label R1 --confidence 4 --decision-seconds 92 \
        --source-lookup-seconds 31 --rationale "..." --yes ...

    python snapshots/generalization_5/tools/reviewer_workflow.py record-trial \
        --task G5-T1 --mode manual --task-seconds 180 --source-lookup-seconds 70 \
        --navigation-steps 8 --decision valid --correctness correct ...

    python snapshots/generalization_5/tools/reviewer_workflow.py aggregate \
        --out GENERALIZATION_5_PILOT_RESULTS.json

The sidecar contains only human decisions, observed timings, non-identifying
reviewer labels and short hashes. It must not contain drawing numbers, file
names, paths, project identifiers or drawing content.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

REPO = Path(__file__).resolve().parents[3]
PACKAGE_DEFAULT = (
    REPO / "snapshots" / "generalization_4h" / "data" / "drafter-qualification-package.json"
)
TASKS_DEFAULT = REPO / "GENERALIZATION_5_REVIEWER_TASKS.json"
RESULTS_DEFAULT = REPO / "GENERALIZATION_5_PILOT_RESULTS.json"
DATA_DIR = REPO / "snapshots" / "generalization_5" / "data"
DECISIONS_DEFAULT = DATA_DIR / "reviewer-decisions.jsonl"
CASE_AUDIT_DEFAULT = DATA_DIR / "case-audit.json"
ENGINE_FACTS_DEFAULT = DATA_DIR / "engine-facts.json"
NAVIGATION_DEFAULT = DATA_DIR / "navigation-review-groups.json"
REGRESSION_DEFAULT = DATA_DIR / "regression.json"

WORKFLOW_VERSION = "1.0.0"
DECISION_RECORD_VERSION = "1.0.0"
TRIAL_RECORD_VERSION = "1.0.0"
TASKS_VERSION = "1.0.0"
RESULTS_VERSION = "1.0.0"

DECISIONS = ("valid", "invalid", "ambiguous", "cannot_determine")
APP_QUALITY = ("yes", "partial", "no", "not_applicable")
TRIAL_MODES = ("manual", "assisted")
CORRECTNESS = ("correct", "incorrect", "cannot_determine")

#: Neutral reviewer questions. They ask what the evidence supports; they do not
#: suggest the desired verdict. The original G4H questions are preserved in the
#: task record as provenance but are not shown as the reviewer prompt.
NEUTRAL_QUESTIONS: dict[str, str] = {
    "G4H-Q1": (
        "Hvaða prentaða kallið er á SHEET-010, hvaða sýn á SHEET-018 á það við, "
        "og hvaða fullyrðingu um samband teikninganna styður það?"
    ),
    "G4H-Q2": (
        "Hvaða einingu og hvaða mál merkja U1-merkið og málsmerkingin á SHEET-010 "
        "og SHEET-013, og hvaða fullyrðingu um eininguna styðja gögnin?"
    ),
    "G4H-Q3": (
        "Hvaða forskrift og hvaða mál er sýnt á SHEET-016 og SHEET-017, og hvaða "
        "fullyrðingu um HEB160-eininguna styðja gögnin?"
    ),
    "G4H-Q4": (
        "Hvaða eining er merkt í upprunasýn SHEET-014, hvað er í markvísun "
        "SHEET-020, og hvaða samband má staðfesta milli þeirra?"
    ),
    "G4H-Q5": (
        "Hvaða einingu og mál sýna SHEET-010 og SHEET-013 fyrir U2, og hvaða "
        "fullyrðingu um líkamlega einingu eða gerð styðja gögnin?"
    ),
    "G4H-Q6": (
        "Hvað sýnir prentaða kallið á SHEET-015, hvaða sýn á SHEET-023 á það við, "
        "og hvaða sönnun þarf til að staðfesta leiðsögnina?"
    ),
}

REVIEW_INTENTS: dict[str, str] = {
    "G4H-Q1": "positive_navigation",
    "G4H-Q2": "positive_type_level",
    "G4H-Q3": "positive_type_level",
    "G4H-Q4": "uncertain_withheld",
    "G4H-Q5": "caution_type_level_only",
    "G4H-Q6": "negative_refusal",
}

#: Conservative leading-question detector for the G4H audit. It reports wording
#: that presupposes a verdict; it is not a linguistic proof.
LEADING_PATTERNS: tuple[str, ...] = (
    r"ekki\s+sem",
    r"ekki\s+fullyr",
    r"m[áa]\s+ekki",
    r"á\s+að\s+halda",
    r"eða\s+á\s+að",
    r"rétt\s+frátekin",
    r"aðeins\s+gerðarstigs",
    r"þótt",
)

CONFIDENTIAL_PATTERNS: tuple[str, ...] = (
    r"[A-Za-z]:\\",
    r"\.pdf\b",
    r"\bC\d{2}\.\d{3}\b",
    r"\bprj-[0-9a-f]{8,}\b",
    r"\brun-\d{8}-",
    r"\bcase-[A-Za-z0-9]+",
)

#: Balanced-order plan. Three pairs give a 2:1 manual-first/assisted-first
#: split; the limitation is recorded rather than hidden. A second session or
#: reviewer should reverse the order to complete counterbalancing.
TRIAL_PLAN: tuple[dict[str, Any], ...] = (
    {
        "task_id": "G5-T1",
        "origin_case_id": "G4H-Q6",
        "pair": "navigation",
        "mode": "manual",
        "order": 1,
        "manual_first": True,
    },
    {
        "task_id": "G5-T2",
        "origin_case_id": "G4H-Q1",
        "pair": "navigation",
        "mode": "assisted",
        "order": 2,
        "manual_first": True,
    },
    {
        "task_id": "G5-T3",
        "origin_case_id": "G4H-Q2",
        "pair": "type_level_mark",
        "mode": "assisted",
        "order": 3,
        "manual_first": False,
    },
    {
        "task_id": "G5-T4",
        "origin_case_id": "G4H-Q5",
        "pair": "type_level_mark",
        "mode": "manual",
        "order": 4,
        "manual_first": False,
    },
    {
        "task_id": "G5-T5",
        "origin_case_id": "G4H-Q3",
        "pair": "component_semantics",
        "mode": "manual",
        "order": 5,
        "manual_first": True,
    },
    {
        "task_id": "G5-T6",
        "origin_case_id": "G4H-Q4",
        "pair": "component_semantics",
        "mode": "assisted",
        "order": 6,
        "manual_first": True,
    },
)


class WorkflowError(RuntimeError):
    """User-facing workflow refusal."""


def now_iso() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def short(value: Any) -> str:
    text = str(value or "")
    return sha256_text(text)[:12] if text else ""


def canonical_json(value: Any) -> str:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str
    )


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, ensure_ascii=False, sort_keys=False, default=str)
        + "\n",
        encoding="utf-8",
    )


def load_package(path: Path = PACKAGE_DEFAULT) -> dict[str, Any]:
    package = read_json(path)
    cases = package.get("cases")
    if not isinstance(cases, list) or not cases:
        raise WorkflowError(f"qualification package has no cases: {path}")
    return package


def package_digest(package: Mapping[str, Any]) -> str:
    return sha256_text(canonical_json(package))


def source_set_digest(package: Mapping[str, Any]) -> str:
    source_set = package.get("source_set") or {}
    return str(source_set.get("combined_source_sha256") or "")


def case_engine_digest(case: Mapping[str, Any]) -> str:
    return sha256_text(canonical_json(case.get("engine_status") or {}))


def case_digests(package: Mapping[str, Any]) -> dict[str, str]:
    return {
        str(case.get("case_id")): case_engine_digest(case)
        for case in package.get("cases") or []
    }


def _engine_versions() -> dict[str, Any]:
    """Read the authoritative version constants without importing at module load."""

    versions: dict[str, Any] = {}
    engine_root = REPO / "bim_review_engine"
    if str(engine_root) not in sys.path:
        sys.path.insert(0, str(engine_root))
    try:
        from bim_engine import (  # type: ignore
            analysis_coverage,
            drawing_set_review,
            report_pdf,
            review_assistant,
            review_contract,
            view_references,
        )

        versions = {
            "contract_version": getattr(review_contract, "CONTRACT_VERSION", None),
            "coverage_version": getattr(analysis_coverage, "COVERAGE_VERSION", None),
            "view_reference_version": getattr(
                view_references, "VIEW_REFERENCE_VERSION", None
            ),
            "drawing_set_review_version": getattr(
                drawing_set_review, "DRAWING_SET_REVIEW_VERSION", None
            ),
            "report_version": getattr(report_pdf, "REPORT_VERSION", None),
            "assistant_version": getattr(review_assistant, "ASSISTANT_VERSION", None),
        }
    except Exception:
        # The task builder remains usable without the engine on PYTHONPATH.
        pass
    return versions


def engine_commit() -> str | None:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=REPO,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if result.returncode == 0:
            return result.stdout.strip() or None
    except Exception:
        return None
    return None


def provenance(
    package: Mapping[str, Any], engine_facts: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    payload = {
        "workflow_version": WORKFLOW_VERSION,
        "source_set": dict(package.get("source_set") or {}),
        "package_sha256": package_digest(package),
        "source_set_sha256": source_set_digest(package),
        "case_engine_sha256": case_digests(package),
        "engine_versions": _engine_versions(),
        "engine_commit": engine_commit(),
        "engine_evidence_modified": False,
        "human_judgement_prefilled": False,
    }
    if engine_facts:
        payload["engine_facts_sha256"] = sha256_text(canonical_json(engine_facts))
    return payload


def _nested_link_status(case: Mapping[str, Any]) -> Mapping[str, Any]:
    engine_status = case.get("engine_status") or {}
    if isinstance(engine_status.get("navigation_candidate"), Mapping):
        return engine_status["navigation_candidate"]
    return engine_status


def _authority_summary(case: Mapping[str, Any]) -> dict[str, Any]:
    engine_status = case.get("engine_status") or {}
    if "element_identifier" in engine_status:
        return {
            "scope": engine_status.get("scope"),
            "comparison_state": engine_status.get("comparison_state"),
            "provenance_class": engine_status.get("provenance_class"),
            "evidence_authority": engine_status.get("evidence_authority"),
            "correspondence_basis": engine_status.get("correspondence_basis"),
            "type_level_not_physical_instance": engine_status.get("scope")
            == "type_level",
            "comparison_record_written": True,
            "finding_written": False,
        }
    link = _nested_link_status(case)
    authority = {
        "scope": "navigation",
        "relationship_status": link.get("relationship_status"),
        "relationship_basis": link.get("relationship_basis"),
        "revision_relationship": link.get("revision_relationship"),
        "revision_difference_accepted": link.get("revision_difference_accepted"),
        "comparison_status": link.get("comparison_status"),
        "comparison_admitted": link.get("comparison_admitted"),
        "comparison_record_written": link.get("comparison_record_written"),
        "subject_link_status": link.get("subject_link_status"),
        "native_subject_status": link.get("native_subject_status"),
        "stage_f_status": link.get("stage_f_status"),
    }
    stage_e = engine_status.get("stage_e_subject")
    if isinstance(stage_e, Mapping):
        cross = stage_e.get("cross_view_correspondence") or {}
        authority["stage_e_subject"] = {
            "identity_scope": stage_e.get("identity_scope"),
            "property_name": stage_e.get("property_name"),
            "type_label": stage_e.get("type_label"),
            "value_independent": stage_e.get("value_independent"),
            "cross_view_status": cross.get("status"),
            "cross_view_comparison_admitted": cross.get("comparison_admitted"),
        }
    return authority


def _reviewer_fields() -> dict[str, Any]:
    return {
        "decision": None,
        "relationship_valid": None,
        "same_engineering_subject": None,
        "same_physical_component": None,
        "property_evidence_sufficient": None,
        "rationale_is": None,
        "engineering_interpretation_is": None,
        "missing_evidence_observed": None,
        "feature_requests": [],
        "reviewer_confidence": None,
        "reviewer_role": None,
        "reviewer_label": None,
        "reviewed_at": None,
        "observed": {
            "decision_seconds": None,
            "source_lookup_seconds": None,
        },
        "app": {
            "reference_correct": None,
            "highlight_correct": None,
            "comparison_useful": None,
            "incorrect_or_misleading_suggestion": None,
            "manual_intervention_required": None,
            "manual_intervention_note": None,
            "useful_assistance": None,
        },
        "notes": None,
    }


def _trial_fields() -> dict[str, Any]:
    return {
        "mode": None,
        "pair": None,
        "order": None,
        "manual_first": None,
        "task_seconds": None,
        "source_lookup_seconds": None,
        "navigation_steps": None,
        "decision": None,
        "correctness_judgment": None,
        "ground_truth_source": None,
        "independent_ground_truth": None,
        "engine_assertions_seen": None,
        "incorrect_or_misleading_assertions": None,
        "useful_evidence_highlighted": None,
        "manual_corrections": None,
        "task_supported": None,
        "notes": None,
    }


def build_tasks(
    package: Mapping[str, Any], engine_facts: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    tasks: list[dict[str, Any]] = []
    for case in package.get("cases") or []:
        case_id = str(case.get("case_id"))
        engine_status = case.get("engine_status") or {}
        link = _nested_link_status(case)
        tasks.append(
            {
                "task_id": "G5-" + case_id.split("-")[-1],
                "origin_case_id": case_id,
                "kind": case.get("kind"),
                "title_is": case.get("title_is"),
                "question_is": NEUTRAL_QUESTIONS[case_id],
                "originating_question_is": case.get("engineering_question_is"),
                "review_intent": REVIEW_INTENTS[case_id],
                "origin_source": case.get("source"),
                "source": link.get("source") or engine_status.get("source"),
                "target": link.get("target") or engine_status.get("target"),
                "engine_conclusion": engine_status,
                "engine_authority": _authority_summary(case),
                "missing_evidence": list(case.get("missing_evidence") or []),
                "reviewer_fields": _reviewer_fields(),
                "recording": {
                    "record_type": "qualification_decision",
                    "task_id": "G5-" + case_id.split("-")[-1],
                    "decisions_file": "snapshots/generalization_5/data/reviewer-decisions.jsonl",
                    "engine_provenance_required": True,
                    "append_only": True,
                },
            }
        )

    trials: list[dict[str, Any]] = []
    case_by_id = {str(c.get("case_id")): c for c in package.get("cases") or []}
    for plan in TRIAL_PLAN:
        case = case_by_id[plan["origin_case_id"]]
        link = _nested_link_status(case)
        trials.append(
            {
                "task_id": plan["task_id"],
                "origin_case_id": plan["origin_case_id"],
                "pair": plan["pair"],
                "mode": plan["mode"],
                "order": plan["order"],
                "manual_first": plan["manual_first"],
                "question_is": NEUTRAL_QUESTIONS[plan["origin_case_id"]],
                "source": link.get("source") or (case.get("engine_status") or {}).get("source"),
                "target": link.get("target") or (case.get("engine_status") or {}).get("target"),
                "engine_authority": _authority_summary(case),
                "measurement": _trial_fields(),
            }
        )

    intents = [REVIEW_INTENTS[str(c.get("case_id"))] for c in package.get("cases") or []]
    return {
        "scope": "GENERALIZATION-5 reviewer tasks and manual-vs-assisted protocol",
        "version": TASKS_VERSION,
        "status": "pending_human_reviewer",
        "human_qualification": {
            "status": "pending",
            "decisions_received": 0,
            "note": (
                "No human reviewer decision is recorded. The engine conclusion is "
                "shown as evidence, not as a pre-filled answer. A qualified reviewer "
                "must answer the neutral question independently and record the "
                "decision through the append-only workflow."
            ),
        },
        "sanitization": (
            "SHEET-NNN labels, view headings, printed marks, values, units, scales, "
            "bounding boxes and short hashes only. No drawing number, title, file "
            "name, path, project identifier or drawing image is included."
        ),
        "provenance": provenance(package, engine_facts),
        "reviewer_instructions": [
            "Open the isolated application or the authorized local PDFs; never a production database.",
            "Use the matching Results section: Samanburðir for type-level cases, Teikningatengsl for navigation cases, or the reviewer-only evidence crop.",
            "Optional: run render-cases to write red-bbox crops under %TEMP%; they are reviewer aids and are never committed.",
            "Answer the neutral question first; then inspect the engine conclusion and authority.",
            "Record valid/invalid/ambiguous/cannot_determine and the reviewer's own rationale.",
            "Record observed timings only; never estimate or invent a time saving.",
            "Do not copy drawing numbers, file names, paths or drawing content into the record.",
            "The engine evidence is immutable; a human decision is a separate, append-only record.",
        ],
        "case_mix": {
            "positive": intents.count("positive_navigation") + intents.count("positive_type_level"),
            "caution": intents.count("caution_type_level_only"),
            "uncertain": intents.count("uncertain_withheld"),
            "negative": intents.count("negative_refusal"),
            "intents": intents,
            "note": (
                "The six cases are not all engine successes: Q4 withholds a "
                "cross-view correspondence, Q6 is an unresolved navigation "
                "refusal, and Q5 tests a type-level claim that must not be read "
                "as physical-instance identity."
            ),
        },
        "question_neutrality": _question_neutrality_audit(package),
        "tasks": tasks,
        "manual_vs_assisted": {
            "status": "pending_human_reviewer",
            "counterbalance_note": (
                "Three pairs give a 2:1 manual-first/assisted-first split in this "
                "plan. This is a disclosed limitation, not full counterbalancing. "
                "A second session or reviewer should reverse the order."
            ),
            "protocol": {
                "manual": (
                    "Use an ordinary PDF reader and the authorized source files "
                    "only. No application assistance."
                ),
                "assisted": (
                    "Use the isolated source Tauri/WebView2 application with the "
                    "G4H project and the same authorized source files."
                ),
                "ordering": (
                    "Run the six tasks in the recorded order. Do not let a later "
                    "task see the earlier answer; use different cases in each pair."
                ),
                "timing": (
                    "Start the timer when the task is shown; stop when the decision "
                    "is recorded. Record source lookup time separately. Record "
                    "navigation steps as discrete actions."
                ),
                "correctness": (
                    "Record a human correctness judgment. The independent-ground-truth "
                    "field stays false unless a second qualified person supplies it."
                ),
            },
            "metrics": {
                "task_seconds": "observed wall time",
                "source_lookup_seconds": "observed time locating the source drawing",
                "navigation_steps": "discrete user actions",
                "correctness_judgment": "correct | incorrect | cannot_determine",
                "independent_ground_truth": "boolean; false unless separately established",
                "engine_assertions_seen": "count of engine assertions inspected",
                "incorrect_or_misleading_assertions": "count",
                "useful_evidence_highlighted": "count",
                "manual_corrections": "count",
                "task_supported": "boolean",
            },
            "aggregate": {
                "pairs_total": 3,
                "pairs_completed": 0,
                "manual_mean_task_seconds": None,
                "assisted_mean_task_seconds": None,
                "observed_difference_seconds": None,
                "time_saving_claimed": False,
                "note": "No aggregate is computed until both sides of a pair are observed.",
            },
            "trials": trials,
        },
        "recording": {
            "decisions_file": "snapshots/generalization_5/data/reviewer-decisions.jsonl",
            "render_command": (
                "python snapshots/generalization_5/tools/reviewer_workflow.py render-cases "
                "--db <isolated bim_review.sqlite3> --source-root <authorized src> "
                "--out-dir <temp>"
            ),
            "record_command": (
                "python snapshots/generalization_5/tools/reviewer_workflow.py record "
                "--task <G5-Qn> --input <reviewer-decision.json>"
            ),
            "trial_command": (
                "python snapshots/generalization_5/tools/reviewer_workflow.py record-trial "
                "--task <G5-Tn> --input <trial-record.json>"
            ),
            "aggregate_command": (
                "python snapshots/generalization_5/tools/reviewer_workflow.py aggregate "
                "--out GENERALIZATION_5_PILOT_RESULTS.json"
            ),
        },
    }


def _question_neutrality_audit(package: Mapping[str, Any]) -> dict[str, Any]:
    rows = []
    for case in package.get("cases") or []:
        case_id = str(case.get("case_id"))
        original = str(case.get("engineering_question_is") or "")
        neutral = NEUTRAL_QUESTIONS.get(case_id, "")
        found = [
            pattern for pattern in LEADING_PATTERNS if re.search(pattern, original, re.I)
        ]
        neutral_found = [
            pattern for pattern in LEADING_PATTERNS if re.search(pattern, neutral, re.I)
        ]
        rows.append(
            {
                "case_id": case_id,
                "original_question_is": original,
                "original_leading_patterns": found,
                "original_neutral": not found,
                "neutral_question_is": neutral,
                "neutral_leading_patterns": neutral_found,
                "neutral": not neutral_found,
            }
        )
    return {
        "method": (
            "Conservative pattern audit for wording that presupposes a verdict. "
            "It is a review aid, not a linguistic proof."
        ),
        "cases": rows,
        "original_package_neutral_cases": [
            row["case_id"] for row in rows if row["original_neutral"]
        ],
        "g5_neutral_cases": [row["case_id"] for row in rows if row["neutral"]],
        "finding": (
            "The G4H questions for several cases presuppose the intended verdict. "
            "The G5 task prompts are neutral rewrites; the originals are retained "
            "only as provenance."
        ),
    }


# ---------------------------------------------------------------------------
# Read-only case verification against persisted evidence
# ---------------------------------------------------------------------------


def _open_readonly(db_path: Path) -> sqlite3.Connection:
    uri = f"file:{db_path.as_posix()}?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
    connection.row_factory = sqlite3.Row
    return connection


def _labels(connection: sqlite3.Connection, run_id: str) -> tuple[dict[str, str], dict[str, dict]]:
    labels: dict[str, str] = {}
    pages: dict[str, dict] = {}
    rows = connection.execute(
        "SELECT rp.page_uid, rp.page_index, rf.run_file_id, rf.rel_path, rf.page_count, "
        "p.width_pt, p.height_pt, p.rotation "
        "FROM run_pages rp JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
        "LEFT JOIN pages p ON p.page_uid = rp.page_uid "
        "WHERE rp.run_id = ? ORDER BY rf.run_file_id, rp.page_index",
        (run_id,),
    )
    for rank, row in enumerate(rows, start=1):
        label = f"SHEET-{rank:03d}"
        labels[row["page_uid"]] = label
        pages[row["page_uid"]] = dict(row)
    return labels, pages


def _all_none(value: Any) -> bool:
    if isinstance(value, Mapping):
        return all(_all_none(item) for item in value.values())
    if isinstance(value, (list, tuple)):
        return all(_all_none(item) for item in value)
    return value is None


def _inside(bbox: Any, page: Mapping[str, Any] | None) -> bool | None:
    if not bbox or not page:
        return None
    if page.get("width_pt") is None or page.get("height_pt") is None:
        return None
    x0, y0, x1, y1 = [float(item) for item in bbox]
    return (
        0.0 <= x0 <= x1 <= float(page["width_pt"])
        and 0.0 <= y0 <= y1 <= float(page["height_pt"])
    )


def _bbox_close(left: Any, right: Any, tolerance: float = 0.05) -> bool:
    if not left or not right or len(left) != 4 or len(right) != 4:
        return False
    return all(abs(float(a) - float(b)) <= tolerance for a, b in zip(left, right))


def _case_source_target(case: Mapping[str, Any]) -> tuple[Mapping[str, Any], Mapping[str, Any]]:
    engine_status = case.get("engine_status") or {}
    if isinstance(engine_status.get("navigation_candidate"), Mapping):
        link = engine_status["navigation_candidate"]
        return link.get("source") or {}, link.get("target") or {}
    return engine_status.get("source") or {}, engine_status.get("target") or {}


def verify_cases(
    db_path: Path, source_root: Path, package: Mapping[str, Any]
) -> dict[str, Any]:
    connection = _open_readonly(db_path)
    try:
        run_row = connection.execute("SELECT run_id FROM runs LIMIT 1").fetchone()
        if run_row is None:
            raise WorkflowError(f"no run in database: {db_path}")
        run_id = str(run_row[0])
        labels, pages = _labels(connection, run_id)

        annotations: dict[str, dict] = {}
        for row in connection.execute(
            "SELECT annotation_key, page_uid, status, printed_value, property_name, "
            "text_bbox_json, evidence_json, identity_scope, stage "
            "FROM dimension_annotations WHERE run_id = ?",
            (run_id,),
        ):
            annotations[short(row["annotation_key"])] = dict(row)

        views: dict[str, dict] = {}
        for row in connection.execute(
            "SELECT page_uid, view_key, heading, scope_kind, scale_status "
            "FROM drawing_views WHERE run_id = ?",
            (run_id,),
        ):
            views[short(row["view_key"])] = dict(row)

        references: list[dict] = []
        for row in connection.execute(
            "SELECT r.reference_id, r.page_uid, r.reference_type, r.raw_identifier, "
            "r.normalized_identifier, r.resolved_target_page_uid, r.resolution_status, "
            "r.x0, r.y0, r.x1, r.y1, r.marker_id, "
            "m.marker_label, m.marker_kind, m.x0 AS mx0, m.y0 AS my0, "
            "m.x1 AS mx1, m.y1 AS my1 "
            'FROM "references" r LEFT JOIN markers m ON m.marker_id = r.marker_id '
            "WHERE r.run_id = ?",
            (run_id,),
        ):
            references.append(dict(row))

        comparisons: list[dict] = []
        for row in connection.execute(
            "SELECT comparison_id, source_page_uid, target_page_uid, source_value, "
            "target_value, comparison_state, deterministic_json "
            "FROM visual_comparisons WHERE run_id = ? ORDER BY comparison_id",
            (run_id,),
        ):
            comparisons.append(dict(row))

        out_cases = []
        for case in package.get("cases") or []:
            case_id = str(case.get("case_id"))
            source, target = _case_source_target(case)
            source_uid = next(
                (uid for uid, label in labels.items() if label == source.get("sheet")), None
            )
            target_uid = next(
                (uid for uid, label in labels.items() if label == target.get("sheet")), None
            )
            checks: dict[str, Any] = {}
            engine_conclusion: dict[str, Any] = {}
            link = _nested_link_status(case)

            checks["reviewer_fields_blank"] = _all_none(case.get("reviewer") or {})
            originality = _question_neutrality_audit({"cases": [case]})
            checks["g4h_question_neutral"] = originality["cases"][0]["original_neutral"]
            checks["g5_question_neutral"] = originality["cases"][0]["neutral"]

            if source_uid:
                page = pages.get(source_uid) or {}
                checks["source_page_registered"] = bool(page)
                checks["source_pdf_present"] = bool(
                    page.get("rel_path") and (source_root / str(page["rel_path"])).is_file()
                )
                checks["source_bbox_inside_page"] = _inside(
                    source.get("evidence_bbox"), page
                )
                checks["source_marker_inside_page"] = _inside(
                    source.get("marker_bbox") or source.get("mark_bbox"), page
                )
                source_view = views.get(str(source.get("view_key") or ""))
                checks["source_view_resolved"] = bool(
                    source_view and source_view.get("page_uid") == source_uid
                )
            else:
                checks["source_page_registered"] = False
                checks["source_pdf_present"] = False
                checks["source_bbox_inside_page"] = False
                checks["source_marker_inside_page"] = False
                checks["source_view_resolved"] = False

            if target_uid:
                page = pages.get(target_uid) or {}
                checks["target_page_registered"] = bool(page)
                checks["target_pdf_present"] = bool(
                    page.get("rel_path") and (source_root / str(page["rel_path"])).is_file()
                )
                target_view = views.get(str(target.get("view_key") or ""))
                resolved = bool(target_view and target_view.get("page_uid") == target_uid)
                if str(link.get("target_view_status") or "") == "unresolved":
                    checks["target_view_resolved"] = None
                    checks["target_view_unresolved_as_expected"] = not resolved
                else:
                    checks["target_view_resolved"] = resolved
                    checks["target_view_unresolved_as_expected"] = None
            else:
                checks["target_page_registered"] = False
                checks["target_pdf_present"] = False
                checks["target_view_resolved"] = False

            if "element_identifier" in (case.get("engine_status") or {}):
                matched = _match_comparison(case, source_uid, target_uid, comparisons)
                checks["comparison_record_found"] = bool(matched)
                if matched:
                    payload = matched["payload"]
                    source_geometry = (payload.get("source") or {}).get(
                        "evidence_geometry"
                    ) or {}
                    target_geometry = (payload.get("target") or {}).get(
                        "evidence_geometry"
                    ) or {}
                    expected_source = case["engine_status"].get("source") or {}
                    expected_target = case["engine_status"].get("target") or {}
                    checks["source_annotation_found"] = bool(
                        annotations.get(str(expected_source.get("annotation_key") or ""))
                    )
                    checks["target_annotation_found"] = bool(
                        annotations.get(str(expected_target.get("annotation_key") or ""))
                    )
                    checks["source_annotation_bbox_matches"] = _bbox_close(
                        source_geometry.get("text_bbox"),
                        expected_source.get("evidence_bbox"),
                    )
                    checks["target_annotation_bbox_matches"] = _bbox_close(
                        target_geometry.get("text_bbox"),
                        expected_target.get("evidence_bbox"),
                    )
                    checks["source_mark_bbox_matches"] = _bbox_close(
                        source_geometry.get("mark_bbox"), expected_source.get("mark_bbox")
                    )
                    checks["target_mark_bbox_matches"] = _bbox_close(
                        target_geometry.get("mark_bbox"), expected_target.get("mark_bbox")
                    )
                    checks["comparison_scope_type_level"] = (
                        payload.get("scope") == "type_level"
                    )
                    checks["comparison_state_matches"] = (
                        payload.get("comparison_state")
                        == case["engine_status"].get("comparison_state")
                    )
                    checks["comparison_authority_matches"] = (
                        payload.get("provenance_class")
                        == case["engine_status"].get("provenance_class")
                        and payload.get("evidence_authority")
                        == case["engine_status"].get("evidence_authority")
                    )
                    checks["comparison_scale_matches"] = (
                        source_geometry.get("declared_scale")
                        == case["engine_status"].get("source_scale")
                        and target_geometry.get("declared_scale")
                        == case["engine_status"].get("target_scale")
                    )
                    engine_conclusion = {
                        "comparison_id": matched["comparison_id"],
                        "element_identifier": payload.get("element_identifier"),
                        "property_name": payload.get("property_name"),
                        "direction": payload.get("direction"),
                        "scope": payload.get("scope"),
                        "comparison_state": payload.get("comparison_state"),
                        "provenance_class": payload.get("provenance_class"),
                        "evidence_authority": payload.get("evidence_authority"),
                        "source_value": matched["source_value"],
                        "target_value": matched["target_value"],
                        "source_scale": source_geometry.get("declared_scale"),
                        "target_scale": target_geometry.get("declared_scale"),
                        "source_annotation_key_short": short(
                            source_geometry.get("annotation_key")
                        ),
                        "target_annotation_key_short": short(
                            target_geometry.get("annotation_key")
                        ),
                    }
                else:
                    for key in (
                        "source_annotation_found",
                        "target_annotation_found",
                        "source_annotation_bbox_matches",
                        "target_annotation_bbox_matches",
                        "source_mark_bbox_matches",
                        "target_mark_bbox_matches",
                        "comparison_scope_type_level",
                        "comparison_state_matches",
                        "comparison_authority_matches",
                        "comparison_scale_matches",
                    ):
                        checks[key] = False

            if "element_identifier" not in (case.get("engine_status") or {}):
                reference = _match_reference(link, source_uid, references)
                checks["reference_record_found"] = bool(reference)
                if reference:
                    checks["reference_target_page_matches"] = (
                        reference.get("resolved_target_page_uid") == target_uid
                    )
                    checks["reference_marker_matches"] = _bbox_close(
                        [
                            reference.get("mx0"),
                            reference.get("my0"),
                            reference.get("mx1"),
                            reference.get("my1"),
                        ],
                        (link.get("source") or {}).get("marker_bbox"),
                    )
                    checks["reference_bbox_matches"] = _bbox_close(
                        [
                            reference.get("x0"),
                            reference.get("y0"),
                            reference.get("x1"),
                            reference.get("y1"),
                        ],
                        (link.get("source") or {}).get("evidence_bbox"),
                    )
                    engine_conclusion = {
                        "printed_marker_label": link.get("printed_marker_label"),
                        "page_resolution_status": link.get("page_resolution_status"),
                        "target_view_status": link.get("target_view_status"),
                        "relationship_status": link.get("relationship_status"),
                        "relationship_basis": link.get("relationship_basis"),
                        "revision_relationship": link.get("revision_relationship"),
                        "revision_difference_accepted": link.get(
                            "revision_difference_accepted"
                        ),
                        "source_revision": link.get("source_revision"),
                        "target_revision": link.get("target_revision"),
                        "comparison_status": link.get("comparison_status"),
                        "comparison_admitted": link.get("comparison_admitted"),
                        "source_subjects": list(link.get("source_subjects") or []),
                        "target_subjects": list(link.get("target_subjects") or []),
                    }
                    if link.get("relationship_status") == "admitted":
                        checks["navigation_admitted_as_expected"] = True
                        checks["no_comparison_written"] = not bool(
                            link.get("comparison_record_written")
                        )
                    elif link.get("target_view_status") == "unresolved":
                        checks["navigation_unresolved_as_expected"] = True
                    else:
                        checks["navigation_status_recorded"] = True
                else:
                    for key in (
                        "reference_target_page_matches",
                        "reference_marker_matches",
                        "reference_bbox_matches",
                    ):
                        checks[key] = False

            stage_e = (case.get("engine_status") or {}).get("stage_e_subject")
            if isinstance(stage_e, Mapping):
                annotation = annotations.get(str(stage_e.get("annotation_key") or ""))
                checks["stage_e_annotation_found"] = bool(annotation)
                if annotation:
                    evidence = json.loads(annotation.get("evidence_json") or "{}")
                    geometric = evidence.get("geometric_subject") or {}
                    checks["stage_e_stage_recorded"] = (
                        str(geometric.get("stage") or "").upper() == "E"
                    )
                    checks["stage_e_bbox_matches"] = _bbox_close(
                        evidence.get("text_bbox"), stage_e.get("evidence_bbox")
                    )
                    cross = geometric.get("cross_view_correspondence") or {}
                    checks["stage_e_cross_view_withheld"] = (
                        cross.get("status") == "withheld_no_validated_view_relationship"
                        and not cross.get("comparison_admitted")
                    )

            applicable = {
                key: value
                for key, value in checks.items()
                if value is not None and key != "g4h_question_neutral"
            }
            verified = all(bool(value) for value in applicable.values())
            out_cases.append(
                {
                    "case_id": case_id,
                    "kind": case.get("kind"),
                    "review_intent": REVIEW_INTENTS.get(case_id),
                    "source_sheet": source.get("sheet"),
                    "target_sheet": target.get("sheet"),
                    "verified": verified,
                    "checks": checks,
                    "engine_conclusion": engine_conclusion,
                    "missing_evidence": list(case.get("missing_evidence") or []),
                    "evidence_authority": _authority_summary(case),
                }
            )
    finally:
        connection.close()

    verified_count = sum(1 for case in out_cases if case["verified"])
    return {
        "scope": "GENERALIZATION-5 read-only audit of the six G4H reviewer cases",
        "version": "1.0.0",
        "source_set": dict(package.get("source_set") or {}),
        "package_sha256": package_digest(package),
        "sanitization": (
            "SHEET-NNN labels, view headings, printed marks, values, units, scales, "
            "booleans, counts and short hashes only. No drawing number, title, file "
            "name, path, project identifier or drawing image."
        ),
        "summary": {
            "cases": len(out_cases),
            "verified": verified_count,
            "failed": len(out_cases) - verified_count,
            "all_verified": verified_count == len(out_cases),
        },
        "case_mix": {
            "positive": sum(
                1
                for case in out_cases
                if case["review_intent"] in ("positive_navigation", "positive_type_level")
            ),
            "caution": sum(
                1 for case in out_cases if case["review_intent"] == "caution_type_level_only"
            ),
            "uncertain": sum(
                1 for case in out_cases if case["review_intent"] == "uncertain_withheld"
            ),
            "negative": sum(
                1 for case in out_cases if case["review_intent"] == "negative_refusal"
            ),
        },
        "question_neutrality": _question_neutrality_audit(package),
        "cases": out_cases,
    }


def _match_comparison(
    case: Mapping[str, Any],
    source_uid: str | None,
    target_uid: str | None,
    comparisons: Iterable[Mapping[str, Any]],
) -> dict[str, Any] | None:
    engine_status = case.get("engine_status") or {}
    expected_source = engine_status.get("source") or {}
    expected_target = engine_status.get("target") or {}
    for row in comparisons:
        payload = json.loads(row.get("deterministic_json") or "{}")
        if payload.get("element_identifier") != engine_status.get("element_identifier"):
            continue
        if payload.get("property_name") != engine_status.get("property_name"):
            continue
        if payload.get("direction") != engine_status.get("direction"):
            continue
        if row.get("source_page_uid") != source_uid or row.get("target_page_uid") != target_uid:
            continue
        source_geometry = (payload.get("source") or {}).get("evidence_geometry") or {}
        target_geometry = (payload.get("target") or {}).get("evidence_geometry") or {}
        if short(source_geometry.get("annotation_key")) != expected_source.get("annotation_key"):
            continue
        if short(target_geometry.get("annotation_key")) != expected_target.get("annotation_key"):
            continue
        return {
            "comparison_id": row.get("comparison_id"),
            "source_value": row.get("source_value"),
            "target_value": row.get("target_value"),
            "payload": payload,
        }
    return None


def _match_reference(
    link: Mapping[str, Any], source_uid: str | None, references: Iterable[Mapping[str, Any]]
) -> dict[str, Any] | None:
    source = link.get("source") or {}
    expected_bbox = source.get("evidence_bbox")
    expected_marker = source.get("marker_bbox")
    for row in references:
        if row.get("page_uid") != source_uid:
            continue
        if not _bbox_close(
            [row.get("x0"), row.get("y0"), row.get("x1"), row.get("y1")], expected_bbox
        ):
            continue
        if expected_marker and not _bbox_close(
            [row.get("mx0"), row.get("my0"), row.get("mx1"), row.get("my1")],
            expected_marker,
        ):
            continue
        return dict(row)
    return None


# ---------------------------------------------------------------------------
# Optional reviewer-only evidence crops (never committed)
# ---------------------------------------------------------------------------


def _union_bboxes(*bboxes: Any) -> list[float] | None:
    values = [
        [float(item) for item in bbox]
        for bbox in bboxes
        if isinstance(bbox, (list, tuple)) and len(bbox) == 4
    ]
    if not values:
        return None
    return [
        min(item[0] for item in values),
        min(item[1] for item in values),
        max(item[2] for item in values),
        max(item[3] for item in values),
    ]


def _view_heading_bboxes(connection: sqlite3.Connection, run_id: str) -> dict[str, list[float]]:
    out: dict[str, list[float]] = {}
    for row in connection.execute(
        "SELECT view_key, heading_bbox_json FROM drawing_views WHERE run_id = ?",
        (run_id,),
    ):
        try:
            bbox = json.loads(row["heading_bbox_json"] or "[]")
        except json.JSONDecodeError:
            bbox = []
        if isinstance(bbox, list) and len(bbox) == 4:
            try:
                out[short(row["view_key"])] = [float(item) for item in bbox]
            except (TypeError, ValueError):
                continue
    return out


def _render_crop(
    pdf_path: Path,
    page_index: int,
    bbox: list[float] | None,
    out_path: Path,
    *,
    zoom: float = 2.0,
    margin: float = 40.0,
    mark: bool = True,
) -> None:
    import fitz  # PyMuPDF
    from PIL import Image, ImageDraw

    document = fitz.open(str(pdf_path))
    try:
        if page_index < 0 or page_index >= document.page_count:
            raise WorkflowError(f"page index {page_index} outside {pdf_path.name}")
        page = document[page_index]
        page_rect = page.rect
        if bbox:
            clip = fitz.Rect(
                max(page_rect.x0, bbox[0] - margin),
                max(page_rect.y0, bbox[1] - margin),
                min(page_rect.x1, bbox[2] + margin),
                min(page_rect.y1, bbox[3] + margin),
            )
        else:
            clip = page_rect
        pixmap = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=clip, alpha=False)
        image = Image.frombytes("RGB", [pixmap.width, pixmap.height], pixmap.samples)
        if bbox and mark:
            draw = ImageDraw.Draw(image)
            rect = [
                (bbox[0] - clip.x0) * zoom,
                (bbox[1] - clip.y0) * zoom,
                (bbox[2] - clip.x0) * zoom,
                (bbox[3] - clip.y0) * zoom,
            ]
            draw.rectangle(rect, outline=(220, 20, 20), width=3)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        image.save(out_path)
    finally:
        document.close()


def render_case_crops(
    db_path: Path,
    source_root: Path,
    package: Mapping[str, Any],
    out_dir: Path,
) -> dict[str, Any]:
    connection = _open_readonly(db_path)
    try:
        run_row = connection.execute("SELECT run_id FROM runs LIMIT 1").fetchone()
        if run_row is None:
            raise WorkflowError(f"no run in database: {db_path}")
        run_id = str(run_row[0])
        labels, pages = _labels(connection, run_id)
        headings = _view_heading_bboxes(connection, run_id)
        views: dict[str, dict] = {}
        for row in connection.execute(
            "SELECT page_uid, view_key, heading FROM drawing_views WHERE run_id = ?",
            (run_id,),
        ):
            views[short(row["view_key"])] = dict(row)
    finally:
        connection.close()

    manifest = {
        "scope": "G5 reviewer-only evidence crops",
        "note": (
            "These PNG files are reviewer aids under %TEMP%. They are not committed "
            "and are not part of the engine evidence. Each red rectangle is the "
            "recorded source or target evidence bbox."
        ),
        "cases": [],
    }
    for case in package.get("cases") or []:
        case_id = str(case.get("case_id"))
        source, target = _case_source_target(case)
        source_uid = next(
            (uid for uid, label in labels.items() if label == source.get("sheet")), None
        )
        target_uid = next(
            (uid for uid, label in labels.items() if label == target.get("sheet")), None
        )
        entry = {"case_id": case_id, "source": None, "target": None}
        if source_uid:
            page = pages.get(source_uid) or {}
            source_bbox = _union_bboxes(
                source.get("evidence_bbox"),
                source.get("marker_bbox") or source.get("mark_bbox"),
            )
            stage_e = (case.get("engine_status") or {}).get("stage_e_subject")
            if isinstance(stage_e, Mapping):
                source_bbox = _union_bboxes(source_bbox, stage_e.get("evidence_bbox"))
            if page.get("rel_path") and source_bbox:
                out_path = out_dir / f"{case_id}-source.png"
                _render_crop(
                    source_root / str(page["rel_path"]),
                    int(page.get("page_index") or 0),
                    source_bbox,
                    out_path,
                )
                entry["source"] = {
                    "sheet": source.get("sheet"),
                    "page_index": int(page.get("page_index") or 0),
                    "bbox": source_bbox,
                    "file": str(out_path.name),
                }
        if target_uid:
            page = pages.get(target_uid) or {}
            heading_bbox = headings.get(str(target.get("view_key") or ""))
            target_bbox = heading_bbox
            if "element_identifier" in (case.get("engine_status") or {}):
                target_bbox = _union_bboxes(
                    heading_bbox,
                    target.get("evidence_bbox"),
                    target.get("mark_bbox"),
                )
            if page.get("rel_path"):
                out_path = out_dir / f"{case_id}-target.png"
                _render_crop(
                    source_root / str(page["rel_path"]),
                    int(page.get("page_index") or 0),
                    target_bbox,
                    out_path,
                    mark=bool(target_bbox),
                )
                entry["target"] = {
                    "sheet": target.get("sheet"),
                    "page_index": int(page.get("page_index") or 0),
                    "bbox": target_bbox,
                    "file": str(out_path.name),
                }
        manifest["cases"].append(entry)
    (out_dir / "manifest.json").parent.mkdir(parents=True, exist_ok=True)
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False, default=str) + "\n",
        encoding="utf-8",
    )
    return manifest


# ---------------------------------------------------------------------------
# Append-only human records
# ---------------------------------------------------------------------------


def _sanitize_text(value: Any, field: str) -> str:
    text = str(value or "").strip()
    if not text:
        return text
    for pattern in CONFIDENTIAL_PATTERNS:
        if re.search(pattern, text, re.I):
            raise WorkflowError(
                f"{field} appears to contain confidential drawing/file content; "
                "use SHEET-NNN labels only"
            )
    return text


def _sanitize_short_list(
    value: Any, field: str, *, max_items: int = 10, max_length: int = 200
) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise WorkflowError(f"{field} must be a list of short strings")
    if len(value) > max_items:
        raise WorkflowError(f"{field} must contain at most {max_items} items")
    out: list[str] = []
    for item in value:
        text = _sanitize_text(item, field)
        if len(text) > max_length:
            raise WorkflowError(
                f"{field} items must be at most {max_length} characters"
            )
        if text:
            out.append(text)
    return out


def _require_bool(value: Any, field: str) -> bool:
    if not isinstance(value, bool):
        raise WorkflowError(f"{field} must be true or false")
    return value


def _require_choice(value: Any, field: str, choices: Iterable[str]) -> str:
    text = str(value or "").strip()
    if text not in set(choices):
        raise WorkflowError(f"{field} must be one of: {', '.join(sorted(set(choices)))}")
    return text


def _require_number(value: Any, field: str, *, minimum: float = 0.0) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise WorkflowError(f"{field} must be an observed number")
    number = float(value)
    if not number >= minimum:
        raise WorkflowError(f"{field} must be >= {minimum}")
    return number


def _validate_decision(
    payload: Mapping[str, Any],
    package: Mapping[str, Any],
    tasks: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    task_id = str(payload.get("task_id") or "").strip()
    if task_id not in tasks:
        raise WorkflowError(f"unknown task_id: {task_id}")
    task = tasks[task_id]
    case_id = str(task.get("origin_case_id"))
    package_case = next(
        (case for case in package.get("cases") or [] if case.get("case_id") == case_id),
        None,
    )
    if package_case is None:
        raise WorkflowError(f"origin case not found: {case_id}")

    reviewer_role = _sanitize_text(payload.get("reviewer_role"), "reviewer_role")
    reviewer_label = _sanitize_text(payload.get("reviewer_label"), "reviewer_label")
    if not reviewer_role or not reviewer_label:
        raise WorkflowError("reviewer_role and reviewer_label are required")
    rationale = _sanitize_text(payload.get("rationale_is"), "rationale_is")
    if len(rationale) < 10:
        raise WorkflowError("rationale_is must contain the reviewer's own reasoning")
    engineering_interpretation = _sanitize_text(
        payload.get("engineering_interpretation_is"),
        "engineering_interpretation_is",
    )
    missing_evidence = _sanitize_text(
        payload.get("missing_evidence_observed"), "missing_evidence_observed"
    )
    feature_requests = _sanitize_short_list(
        payload.get("feature_requests"), "feature_requests"
    )

    confidence = payload.get("reviewer_confidence")
    if isinstance(confidence, bool) or not isinstance(confidence, int):
        raise WorkflowError("reviewer_confidence must be an integer 1-5")
    if not 1 <= confidence <= 5:
        raise WorkflowError("reviewer_confidence must be 1-5")

    observed = payload.get("observed") or {}
    decision_seconds = _require_number(
        observed.get("decision_seconds"), "observed.decision_seconds"
    )
    source_lookup_seconds = _require_number(
        observed.get("source_lookup_seconds"), "observed.source_lookup_seconds"
    )

    app = payload.get("app") or {}
    reference_correct = _require_choice(
        app.get("reference_correct"), "app.reference_correct", APP_QUALITY
    )
    highlight_correct = _require_choice(
        app.get("highlight_correct"), "app.highlight_correct", APP_QUALITY
    )
    comparison_useful = _require_choice(
        app.get("comparison_useful"), "app.comparison_useful", ("yes", "no", "not_applicable")
    )
    incorrect = _require_bool(
        app.get("incorrect_or_misleading_suggestion"),
        "app.incorrect_or_misleading_suggestion",
    )
    manual = _require_bool(
        app.get("manual_intervention_required"), "app.manual_intervention_required"
    )
    useful = _require_bool(app.get("useful_assistance"), "app.useful_assistance")
    manual_note = _sanitize_text(
        app.get("manual_intervention_note"), "app.manual_intervention_note"
    )

    expected_provenance = case_engine_digest(package_case)
    supplied_provenance = payload.get("engine_provenance_sha256")
    if supplied_provenance and supplied_provenance != expected_provenance:
        raise WorkflowError(
            "engine_provenance_sha256 does not match the current qualification case; "
            "the engine evidence changed or the record belongs to another case"
        )
    expected_package = package_digest(package)
    supplied_package = payload.get("package_sha256")
    if supplied_package and supplied_package != expected_package:
        raise WorkflowError("package_sha256 does not match the current package")

    record = {
        "record_type": "qualification_decision",
        "record_version": DECISION_RECORD_VERSION,
        "recorded_at": _sanitize_text(payload.get("recorded_at"), "recorded_at")
        or now_iso(),
        "task_id": task_id,
        "origin_case_id": case_id,
        "reviewer": {
            "role": reviewer_role,
            "label": reviewer_label,
            "confidence": confidence,
        },
        "decision": _require_choice(payload.get("decision"), "decision", DECISIONS),
        "relationship_valid": payload.get("relationship_valid"),
        "same_engineering_subject": payload.get("same_engineering_subject"),
        "same_physical_component": payload.get("same_physical_component"),
        "property_evidence_sufficient": payload.get("property_evidence_sufficient"),
        "rationale_is": rationale,
        "engineering_interpretation_is": engineering_interpretation or None,
        "missing_evidence_observed": missing_evidence or None,
        "feature_requests": feature_requests,
        "observed": {
            "decision_seconds": decision_seconds,
            "source_lookup_seconds": source_lookup_seconds,
        },
        "app": {
            "reference_correct": reference_correct,
            "highlight_correct": highlight_correct,
            "comparison_useful": comparison_useful,
            "incorrect_or_misleading_suggestion": incorrect,
            "manual_intervention_required": manual,
            "manual_intervention_note": manual_note or None,
            "useful_assistance": useful,
        },
        "notes": _sanitize_text(payload.get("notes"), "notes") or None,
        "human_qualification": True,
        "human_judgement": True,
        "engine_evidence_modified": False,
        "engine_provenance_sha256": expected_provenance,
        "package_sha256": expected_package,
        "source_set_sha256": source_set_digest(package),
        "supersedes": payload.get("supersedes"),
        "supersedes_reason": _sanitize_text(
            payload.get("supersedes_reason"), "supersedes_reason"
        )
        or None,
    }
    for field in (
        "relationship_valid",
        "same_engineering_subject",
        "same_physical_component",
        "property_evidence_sufficient",
    ):
        if record[field] is not None and not isinstance(record[field], bool):
            raise WorkflowError(f"{field} must be true, false or null")
    if (
        record["decision"] in ("valid", "invalid", "ambiguous")
        and not record["engineering_interpretation_is"]
    ):
        raise WorkflowError(
            "engineering_interpretation_is is required for a substantive decision"
        )
    return record


def _validate_trial(
    payload: Mapping[str, Any],
    package: Mapping[str, Any],
    trials: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    task_id = str(payload.get("task_id") or "").strip()
    if task_id not in trials:
        raise WorkflowError(f"unknown trial task_id: {task_id}")
    trial = trials[task_id]
    case_id = str(trial.get("origin_case_id"))
    package_case = next(
        (case for case in package.get("cases") or [] if case.get("case_id") == case_id),
        None,
    )
    if package_case is None:
        raise WorkflowError(f"origin case not found: {case_id}")

    mode = _require_choice(payload.get("mode"), "mode", TRIAL_MODES)
    if mode != trial.get("mode"):
        raise WorkflowError(
            f"trial {task_id} is planned as {trial.get('mode')}, not {mode}"
        )
    reviewer_role = _sanitize_text(payload.get("reviewer_role"), "reviewer_role")
    reviewer_label = _sanitize_text(payload.get("reviewer_label"), "reviewer_label")
    if not reviewer_role or not reviewer_label:
        raise WorkflowError("reviewer_role and reviewer_label are required")

    task_seconds = _require_number(payload.get("task_seconds"), "task_seconds")
    source_lookup_seconds = _require_number(
        payload.get("source_lookup_seconds"), "source_lookup_seconds"
    )
    navigation_steps = payload.get("navigation_steps")
    if isinstance(navigation_steps, bool) or not isinstance(navigation_steps, int):
        raise WorkflowError("navigation_steps must be an observed integer")
    if navigation_steps < 0:
        raise WorkflowError("navigation_steps must be >= 0")

    decision = _require_choice(payload.get("decision"), "decision", DECISIONS)
    correctness = _require_choice(
        payload.get("correctness_judgment"), "correctness_judgment", CORRECTNESS
    )
    independent = _require_bool(
        payload.get("independent_ground_truth"), "independent_ground_truth"
    )
    engine_assertions = payload.get("engine_assertions_seen")
    if engine_assertions is not None:
        if isinstance(engine_assertions, bool) or not isinstance(engine_assertions, int):
            raise WorkflowError("engine_assertions_seen must be an integer or null")
        if engine_assertions < 0:
            raise WorkflowError("engine_assertions_seen must be >= 0")
    incorrect = payload.get("incorrect_or_misleading_assertions")
    if incorrect is not None:
        if isinstance(incorrect, bool) or not isinstance(incorrect, int):
            raise WorkflowError(
                "incorrect_or_misleading_assertions must be an integer or null"
            )
        if incorrect < 0:
            raise WorkflowError(
                "incorrect_or_misleading_assertions must be >= 0"
            )
    useful_evidence = payload.get("useful_evidence_highlighted")
    if useful_evidence is not None:
        if isinstance(useful_evidence, bool) or not isinstance(useful_evidence, int):
            raise WorkflowError(
                "useful_evidence_highlighted must be an integer or null"
            )
        if useful_evidence < 0:
            raise WorkflowError("useful_evidence_highlighted must be >= 0")
    manual_corrections = payload.get("manual_corrections")
    if manual_corrections is not None:
        if isinstance(manual_corrections, bool) or not isinstance(manual_corrections, int):
            raise WorkflowError("manual_corrections must be an integer or null")
        if manual_corrections < 0:
            raise WorkflowError("manual_corrections must be >= 0")
    task_supported = payload.get("task_supported")
    if task_supported is not None:
        task_supported = _require_bool(task_supported, "task_supported")

    expected_provenance = case_engine_digest(package_case)
    supplied_provenance = payload.get("engine_provenance_sha256")
    if supplied_provenance and supplied_provenance != expected_provenance:
        raise WorkflowError(
            "engine_provenance_sha256 does not match the current qualification case"
        )

    return {
        "record_type": "trial_measurement",
        "record_version": TRIAL_RECORD_VERSION,
        "recorded_at": _sanitize_text(payload.get("recorded_at"), "recorded_at")
        or now_iso(),
        "task_id": task_id,
        "origin_case_id": case_id,
        "pair": trial.get("pair"),
        "mode": mode,
        "order": trial.get("order"),
        "manual_first": trial.get("manual_first"),
        "reviewer": {"role": reviewer_role, "label": reviewer_label},
        "task_seconds": task_seconds,
        "source_lookup_seconds": source_lookup_seconds,
        "navigation_steps": navigation_steps,
        "decision": decision,
        "correctness_judgment": correctness,
        "ground_truth_source": _sanitize_text(
            payload.get("ground_truth_source") or "qualified_reviewer",
            "ground_truth_source",
        ),
        "independent_ground_truth": independent,
        "engine_assertions_seen": engine_assertions,
        "incorrect_or_misleading_assertions": incorrect,
        "useful_evidence_highlighted": useful_evidence,
        "manual_corrections": manual_corrections,
        "task_supported": task_supported,
        "notes": _sanitize_text(payload.get("notes"), "notes") or None,
        "human_qualification": True,
        "human_judgement": True,
        "engine_evidence_modified": False,
        "engine_provenance_sha256": expected_provenance,
        "package_sha256": package_digest(package),
        "source_set_sha256": source_set_digest(package),
    }


def load_decisions(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    records = []
    for line_number, line in enumerate(
        path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise WorkflowError(f"invalid JSON on line {line_number} of {path}: {exc}")
        if not isinstance(record, dict):
            raise WorkflowError(f"line {line_number} of {path} is not an object")
        records.append(record)
    return records


def append_record(path: Path, record: Mapping[str, Any]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    record = dict(record)
    record["record_id"] = sha256_text(
        canonical_json(record) + now_iso() + os.urandom(8).hex()
    )[:20]
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=False) + "\n")
    return str(record["record_id"])


def _latest_records(records: Iterable[Mapping[str, Any]], record_type: str) -> dict[str, dict]:
    latest: dict[str, dict] = {}
    for record in records:
        if record.get("record_type") != record_type:
            continue
        task_id = str(record.get("task_id"))
        previous = latest.get(task_id)
        if previous is None or str(record.get("recorded_at") or "") >= str(
            previous.get("recorded_at") or ""
        ):
            latest[task_id] = dict(record)
    return latest


def _record_is_superseded(record: Mapping[str, Any], records: Iterable[Mapping[str, Any]]) -> bool:
    record_id = record.get("record_id")
    return any(
        other.get("supersedes") == record_id
        for other in records
        if other.get("record_type") == record.get("record_type")
    )


def _active_records(records: Iterable[Mapping[str, Any]], record_type: str) -> list[dict]:
    all_records = [dict(r) for r in records if r.get("record_type") == record_type]
    return [r for r in all_records if not _record_is_superseded(r, all_records)]


def aggregate(
    package: Mapping[str, Any],
    tasks: Mapping[str, Any],
    records: Iterable[Mapping[str, Any]],
    *,
    case_audit: Mapping[str, Any] | None = None,
    engine_facts: Mapping[str, Any] | None = None,
    navigation: Mapping[str, Any] | None = None,
    regression: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    all_records = list(records)
    decisions = _active_records(all_records, "qualification_decision")
    trials = _active_records(all_records, "trial_measurement")
    task_list = list(tasks.get("tasks") or [])
    task_ids = {str(task.get("task_id")) for task in task_list}
    decision_by_task = {str(r.get("task_id")): r for r in decisions if r.get("task_id") in task_ids}

    completed_tasks = []
    pending_tasks = []
    for task in task_list:
        task_id = str(task.get("task_id"))
        record = decision_by_task.get(task_id)
        if record is None:
            pending_tasks.append(
                {
                    "task_id": task_id,
                    "origin_case_id": task.get("origin_case_id"),
                    "review_intent": task.get("review_intent"),
                    "state": "pending_human_reviewer",
                }
            )
        else:
            completed_tasks.append(
                {
                    "task_id": task_id,
                    "origin_case_id": task.get("origin_case_id"),
                    "review_intent": task.get("review_intent"),
                    "human_judgment": _human_summary(record),
                }
            )

    aggregate_metrics = _decision_aggregate(decisions)
    trial_aggregate = _trial_aggregate(trials, tasks)
    human_decisions = len(decisions)
    status = (
        "pending_human_reviewer"
        if human_decisions == 0 and not trials
        else "partially_completed"
        if len(completed_tasks) < len(task_list) or trial_aggregate["pairs_completed"] < 3
        else "completed_human_review"
    )

    unmeasured = []
    if human_decisions == 0:
        unmeasured.extend(
            [
                "qualification_decisions",
                "mean_decision_seconds",
                "mean_source_lookup_seconds",
                "mean_reviewer_confidence",
                "app_reference_correctness",
                "app_highlight_correctness",
                "app_comparison_usefulness",
                "incorrect_or_misleading_suggestions",
                "manual_interventions",
                "tasks_with_no_useful_assistance",
            ]
        )
    if trial_aggregate["pairs_completed"] < trial_aggregate["pairs_total"]:
        unmeasured.extend(
            [
                "manual_vs_assisted_task_seconds",
                "manual_vs_assisted_source_lookup_seconds",
                "manual_vs_assisted_navigation_steps",
                "manual_vs_assisted_correctness",
                "observed_time_difference",
            ]
        )

    return {
        "scope": "GENERALIZATION-5 drafter pilot and review-value results",
        "version": RESULTS_VERSION,
        "status": status,
        "generated_at": now_iso(),
        "human_qualification": {
            "status": "pending" if human_decisions == 0 else "in_progress",
            "decisions_received": human_decisions,
            "trials_recorded": len(trials),
            "note": (
                "No human reviewer decision is recorded. This file contains verified "
                "engine facts and pending human tasks; it does not claim a completed "
                "pilot, a human correctness result or a time saving."
                if human_decisions == 0
                else "Human decisions are recorded as supplied. Aggregates use only observed values."
            ),
        },
        "provenance": provenance(package, engine_facts),
        "case_mix": tasks.get("case_mix"),
        "engine_facts": engine_facts,
        "case_verification": case_audit,
        "navigation_review": navigation,
        "pending_tasks": pending_tasks,
        "completed_tasks": completed_tasks,
        "human_judgments": [_human_summary(record, full=True) for record in decisions],
        "measured": {
            "qualification": aggregate_metrics,
            "manual_vs_assisted": trial_aggregate,
        },
        "unmeasured": sorted(set(unmeasured)),
        "regression": regression,
        "not_verified": [
            "A qualified human reviewer has not supplied the six decisions.",
            "No manual-vs-assisted timing or correctness result has been observed.",
            "The installed 0.9.5 pilot does not contain the unreleased G4A-G4H source features.",
            "Installed/frozen GUI operation and native Save As were not exercised for this G5 readiness package.",
            "No external provider, cloud call, OCR inference or VLM was used.",
        ],
        "claim_boundary": (
            "Engine facts are read from persisted evidence. Human judgments are separate "
            "append-only records. No human judgment is inferred, prefilled or converted "
            "into an engine conclusion. No time saving is claimed."
        ),
    }


def _human_summary(record: Mapping[str, Any], full: bool = False) -> dict[str, Any]:
    summary = {
        "record_id": record.get("record_id"),
        "task_id": record.get("task_id"),
        "origin_case_id": record.get("origin_case_id"),
        "decision": record.get("decision"),
        "relationship_valid": record.get("relationship_valid"),
        "same_engineering_subject": record.get("same_engineering_subject"),
        "same_physical_component": record.get("same_physical_component"),
        "property_evidence_sufficient": record.get("property_evidence_sufficient"),
        "rationale_is": record.get("rationale_is"),
        "engineering_interpretation_is": record.get("engineering_interpretation_is"),
        "missing_evidence_observed": record.get("missing_evidence_observed"),
        "feature_requests": list(record.get("feature_requests") or []),
        "reviewer": record.get("reviewer"),
        "observed": record.get("observed"),
        "app": record.get("app"),
        "human_qualification": True,
        "engine_evidence_modified": False,
        "engine_provenance_sha256": record.get("engine_provenance_sha256"),
        "recorded_at": record.get("recorded_at"),
    }
    if full:
        summary["notes"] = record.get("notes")
        summary["supersedes"] = record.get("supersedes")
    return summary


def _decision_aggregate(decisions: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    records = [dict(record) for record in decisions]
    if not records:
        return {
            "tasks_attempted": None,
            "correct_automatic_references": None,
            "correctly_highlighted_evidence": None,
            "useful_confirmed_comparisons": None,
            "incorrect_or_misleading_suggestions": None,
            "items_requiring_manual_intervention": None,
            "total_decision_seconds": None,
            "total_source_lookup_seconds": None,
            "mean_decision_seconds": None,
            "mean_source_lookup_seconds": None,
            "mean_reviewer_confidence": None,
            "tasks_with_no_useful_assistance": None,
            "note": "All aggregates are null until a human reviewer supplies observed results.",
        }
    decision_seconds = [float((r.get("observed") or {}).get("decision_seconds") or 0) for r in records]
    lookup_seconds = [float((r.get("observed") or {}).get("source_lookup_seconds") or 0) for r in records]
    confidences = [int((r.get("reviewer") or {}).get("confidence") or 0) for r in records]
    app = [r.get("app") or {} for r in records]
    return {
        "tasks_attempted": len(records),
        "correct_automatic_references": sum(
            1 for item in app if item.get("reference_correct") == "yes"
        ),
        "correctly_highlighted_evidence": sum(
            1 for item in app if item.get("highlight_correct") == "yes"
        ),
        "useful_confirmed_comparisons": sum(
            1 for item in app if item.get("comparison_useful") == "yes"
        ),
        "incorrect_or_misleading_suggestions": sum(
            1 for item in app if item.get("incorrect_or_misleading_suggestion") is True
        ),
        "items_requiring_manual_intervention": sum(
            1 for item in app if item.get("manual_intervention_required") is True
        ),
        "total_decision_seconds": round(sum(decision_seconds), 3),
        "total_source_lookup_seconds": round(sum(lookup_seconds), 3),
        "mean_decision_seconds": round(sum(decision_seconds) / len(records), 3),
        "mean_source_lookup_seconds": round(sum(lookup_seconds) / len(records), 3),
        "mean_reviewer_confidence": round(sum(confidences) / len(records), 3),
        "tasks_with_no_useful_assistance": sum(
            1 for item in app if item.get("useful_assistance") is False
        ),
        "note": "Descriptive aggregate of the observed sample only; no generalisation is claimed.",
    }


def _trial_aggregate(
    trials: Iterable[Mapping[str, Any]], tasks: Mapping[str, Any]
) -> dict[str, Any]:
    trial_records = [dict(record) for record in trials]
    trial_tasks = list((tasks.get("manual_vs_assisted") or {}).get("trials") or [])
    latest: dict[tuple[str, str], dict] = {}
    for record in trial_records:
        key = (str(record.get("pair")), str(record.get("mode")))
        previous = latest.get(key)
        if previous is None or str(record.get("recorded_at") or "") >= str(
            previous.get("recorded_at") or ""
        ):
            latest[key] = record
    pairs = sorted({str(task.get("pair")) for task in trial_tasks})
    pair_results = []
    completed = 0
    for pair in pairs:
        manual = latest.get((pair, "manual"))
        assisted = latest.get((pair, "assisted"))
        if manual and assisted:
            completed += 1
            pair_results.append(
                {
                    "pair": pair,
                    "manual": _trial_summary(manual),
                    "assisted": _trial_summary(assisted),
                    "observed_task_seconds_difference": round(
                        float(manual.get("task_seconds") or 0)
                        - float(assisted.get("task_seconds") or 0),
                        3,
                    ),
                    "observed_source_lookup_seconds_difference": round(
                        float(manual.get("source_lookup_seconds") or 0)
                        - float(assisted.get("source_lookup_seconds") or 0),
                        3,
                    ),
                    "note": (
                        "Paired observed difference for this task pair; not a general "
                        "time-saving claim."
                    ),
                }
            )
        else:
            pair_results.append(
                {
                    "pair": pair,
                    "manual": _trial_summary(manual) if manual else None,
                    "assisted": _trial_summary(assisted) if assisted else None,
                    "observed_task_seconds_difference": None,
                    "observed_source_lookup_seconds_difference": None,
                    "note": "Pending: both sides of the pair must be observed.",
                }
            )
    return {
        "pairs_total": len(pairs),
        "pairs_completed": completed,
        "task_pairs": pair_results,
        "time_saving_claimed": False,
        "note": (
            "Only paired observed values are reported. No estimate, extrapolation or "
            "general time saving is claimed. A second session or reviewer should "
            "reverse the order to complete counterbalancing."
        ),
    }


def _trial_summary(record: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "record_id": record.get("record_id"),
        "task_id": record.get("task_id"),
        "mode": record.get("mode"),
        "task_seconds": record.get("task_seconds"),
        "source_lookup_seconds": record.get("source_lookup_seconds"),
        "navigation_steps": record.get("navigation_steps"),
        "decision": record.get("decision"),
        "correctness_judgment": record.get("correctness_judgment"),
        "independent_ground_truth": record.get("independent_ground_truth"),
        "engine_assertions_seen": record.get("engine_assertions_seen"),
        "incorrect_or_misleading_assertions": record.get(
            "incorrect_or_misleading_assertions"
        ),
        "useful_evidence_highlighted": record.get("useful_evidence_highlighted"),
        "manual_corrections": record.get("manual_corrections"),
        "task_supported": record.get("task_supported"),
        "human_qualification": True,
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _load_tasks(path: Path) -> dict[str, Any]:
    return read_json(path)


def _task_index(tasks: Mapping[str, Any]) -> dict[str, Mapping[str, Any]]:
    return {str(task.get("task_id")): task for task in tasks.get("tasks") or []}


def _trial_index(tasks: Mapping[str, Any]) -> dict[str, Mapping[str, Any]]:
    return {
        str(task.get("task_id")): task
        for task in (tasks.get("manual_vs_assisted") or {}).get("trials") or []
    }


def _read_input(path: Path | None) -> dict[str, Any]:
    if path is None:
        raise WorkflowError("--input is required when explicit fields are not supplied")
    return read_json(path)


def cmd_verify(args: argparse.Namespace) -> int:
    package = load_package(Path(args.package))
    payload = verify_cases(Path(args.db), Path(args.source_root), package)
    write_json(Path(args.out), payload)
    print(
        json.dumps(
            {
                "cases": payload["summary"]["cases"],
                "verified": payload["summary"]["verified"],
                "failed": payload["summary"]["failed"],
                "case_mix": payload["case_mix"],
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0 if payload["summary"]["all_verified"] else 1


def cmd_build_tasks(args: argparse.Namespace) -> int:
    package = load_package(Path(args.package))
    engine_facts = read_json(Path(args.engine_facts)) if args.engine_facts else None
    payload = build_tasks(package, engine_facts)
    write_json(Path(args.out), payload)
    print(
        json.dumps(
            {
                "tasks": len(payload["tasks"]),
                "trials": len(payload["manual_vs_assisted"]["trials"]),
                "status": payload["status"],
                "neutral_cases": payload["question_neutrality"]["g5_neutral_cases"],
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


def cmd_render_cases(args: argparse.Namespace) -> int:
    package = load_package(Path(args.package))
    out_dir = Path(args.out_dir)
    manifest = render_case_crops(
        Path(args.db), Path(args.source_root), package, out_dir
    )
    print(
        json.dumps(
            {
                "cases": len(manifest["cases"]),
                "out_dir": str(out_dir),
                "note": manifest["note"],
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


def cmd_record(args: argparse.Namespace) -> int:
    package = load_package(Path(args.package))
    tasks = _load_tasks(Path(args.tasks))
    task_index = _task_index(tasks)
    payload = _read_input(Path(args.input)) if args.input else _record_from_args(args)
    record = _validate_decision(payload, package, task_index)
    if getattr(args, "supersedes", None):
        record["supersedes"] = args.supersedes
    if getattr(args, "supersedes_reason", None):
        record["supersedes_reason"] = _sanitize_text(
            args.supersedes_reason, "supersedes_reason"
        )
    decisions_path = Path(args.decisions)
    existing = load_decisions(decisions_path)
    active = _active_records(existing, "qualification_decision")
    previous = next(
        (r for r in active if r.get("task_id") == record["task_id"]), None
    )
    if previous is not None and not args.replace:
        raise WorkflowError(
            f"task {record['task_id']} already has a human decision; use --replace "
            "with --supersedes and --supersedes-reason to append a corrected record"
        )
    if previous is not None:
        if not args.supersedes and not record.get("supersedes"):
            record["supersedes"] = previous.get("record_id")
        if not record.get("supersedes_reason"):
            raise WorkflowError(
                "--replace requires --supersedes-reason explaining the correction"
            )
    record_id = append_record(decisions_path, record)
    print(
        json.dumps(
            {
                "record_id": record_id,
                "task_id": record["task_id"],
                "decision": record["decision"],
                "human_qualification": True,
                "engine_evidence_modified": False,
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


def _record_from_args(args: argparse.Namespace) -> dict[str, Any]:
    return {
        "task_id": args.task,
        "decision": args.decision,
        "relationship_valid": args.relationship_valid,
        "same_engineering_subject": args.same_engineering_subject,
        "same_physical_component": args.same_physical_component,
        "property_evidence_sufficient": args.property_evidence_sufficient,
        "reviewer_role": args.reviewer_role,
        "reviewer_label": args.reviewer_label,
        "reviewer_confidence": args.confidence,
        "rationale_is": args.rationale,
        "engineering_interpretation_is": args.engineering_interpretation,
        "missing_evidence_observed": args.missing_evidence,
        "feature_requests": args.feature_request or [],
        "observed": {
            "decision_seconds": args.decision_seconds,
            "source_lookup_seconds": args.source_lookup_seconds,
        },
        "app": {
            "reference_correct": args.reference_correct,
            "highlight_correct": args.highlight_correct,
            "comparison_useful": args.comparison_useful,
            "incorrect_or_misleading_suggestion": args.incorrect_suggestion,
            "manual_intervention_required": args.manual_intervention,
            "manual_intervention_note": args.manual_note,
            "useful_assistance": args.useful_assistance,
        },
        "notes": args.notes,
    }


def cmd_record_trial(args: argparse.Namespace) -> int:
    package = load_package(Path(args.package))
    tasks = _load_tasks(Path(args.tasks))
    trial_index = _trial_index(tasks)
    payload = _read_input(Path(args.input)) if args.input else _trial_from_args(args)
    record = _validate_trial(payload, package, trial_index)
    decisions_path = Path(args.decisions)
    existing = load_decisions(decisions_path)
    active = _active_records(existing, "trial_measurement")
    previous = next(
        (
            r
            for r in active
            if r.get("task_id") == record["task_id"] and r.get("mode") == record["mode"]
        ),
        None,
    )
    if previous is not None and not args.replace:
        raise WorkflowError(
            f"trial {record['task_id']} already has a {record['mode']} measurement; "
            "use --replace to append a corrected record"
        )
    if previous is not None:
        record["supersedes"] = previous.get("record_id")
        record["supersedes_reason"] = args.supersedes_reason or "corrected observation"
    record_id = append_record(decisions_path, record)
    print(
        json.dumps(
            {
                "record_id": record_id,
                "task_id": record["task_id"],
                "mode": record["mode"],
                "human_qualification": True,
                "engine_evidence_modified": False,
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


def _trial_from_args(args: argparse.Namespace) -> dict[str, Any]:
    return {
        "task_id": args.task,
        "mode": args.mode,
        "reviewer_role": args.reviewer_role,
        "reviewer_label": args.reviewer_label,
        "task_seconds": args.task_seconds,
        "source_lookup_seconds": args.source_lookup_seconds,
        "navigation_steps": args.navigation_steps,
        "decision": args.decision,
        "correctness_judgment": args.correctness,
        "independent_ground_truth": args.independent_ground_truth,
        "ground_truth_source": args.ground_truth_source,
        "engine_assertions_seen": args.engine_assertions_seen,
        "incorrect_or_misleading_assertions": args.incorrect_assertions,
        "useful_evidence_highlighted": args.useful_evidence,
        "manual_corrections": args.manual_corrections,
        "task_supported": args.task_supported,
        "notes": args.notes,
    }


def _optional_json(path: Path | None) -> Any:
    if path is None or not path.is_file():
        return None
    return read_json(path)


def cmd_aggregate(args: argparse.Namespace) -> int:
    package = load_package(Path(args.package))
    tasks = _load_tasks(Path(args.tasks))
    records = load_decisions(Path(args.decisions))
    case_audit = _optional_json(Path(args.case_audit)) if args.case_audit else None
    engine_facts = _optional_json(Path(args.engine_facts)) if args.engine_facts else None
    navigation = _optional_json(Path(args.navigation)) if args.navigation else None
    regression = _optional_json(Path(args.regression)) if args.regression else None
    payload = aggregate(
        package,
        tasks,
        records,
        case_audit=case_audit,
        engine_facts=engine_facts,
        navigation=navigation,
        regression=regression,
    )
    write_json(Path(args.out), payload)
    print(
        json.dumps(
            {
                "status": payload["status"],
                "human_decisions": payload["human_qualification"]["decisions_received"],
                "pending_tasks": len(payload["pending_tasks"]),
                "completed_tasks": len(payload["completed_tasks"]),
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    records = load_decisions(Path(args.decisions))
    decisions = _active_records(records, "qualification_decision")
    trials = _active_records(records, "trial_measurement")
    print(
        json.dumps(
            {
                "decisions": len(decisions),
                "trials": len(trials),
                "decision_tasks": sorted(str(r.get("task_id")) for r in decisions),
                "trial_tasks": sorted(str(r.get("task_id")) for r in trials),
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--package", default=str(PACKAGE_DEFAULT))
    parser.add_argument("--tasks", default=str(TASKS_DEFAULT))
    parser.add_argument("--decisions", default=str(DECISIONS_DEFAULT))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    verify = sub.add_parser("verify", help="Read-only audit of the six G4H cases.")
    verify.add_argument("--db", required=True)
    verify.add_argument("--source-root", required=True)
    verify.add_argument("--package", default=str(PACKAGE_DEFAULT))
    verify.add_argument("--out", default=str(CASE_AUDIT_DEFAULT))
    verify.set_defaults(func=cmd_verify)

    build = sub.add_parser("build-tasks", help="Build the neutral G5 reviewer tasks.")
    build.add_argument("--package", default=str(PACKAGE_DEFAULT))
    build.add_argument("--engine-facts", default=None)
    build.add_argument("--out", default=str(TASKS_DEFAULT))
    build.set_defaults(func=cmd_build_tasks)

    render = sub.add_parser(
        "render-cases", help="Render reviewer-only evidence crops under %TEMP%."
    )
    render.add_argument("--db", required=True)
    render.add_argument("--source-root", required=True)
    render.add_argument("--package", default=str(PACKAGE_DEFAULT))
    render.add_argument(
        "--out-dir",
        default=str(
            Path(os.environ.get("TEMP", "."))
            / "kilo"
            / "generalization_5"
            / "crops"
        ),
    )
    render.set_defaults(func=cmd_render_cases)

    record = sub.add_parser("record", help="Append a human qualification decision.")
    _add_common(record)
    record.add_argument("--input", default=None)
    record.add_argument("--task")
    record.add_argument("--decision", choices=DECISIONS)
    record.add_argument("--relationship-valid", dest="relationship_valid", action="store_true", default=None)
    record.add_argument("--no-relationship-valid", dest="relationship_valid", action="store_false")
    record.add_argument("--same-engineering-subject", dest="same_engineering_subject", action="store_true", default=None)
    record.add_argument("--no-same-engineering-subject", dest="same_engineering_subject", action="store_false")
    record.add_argument("--same-physical-component", dest="same_physical_component", action="store_true", default=None)
    record.add_argument("--no-same-physical-component", dest="same_physical_component", action="store_false")
    record.add_argument("--property-evidence-sufficient", dest="property_evidence_sufficient", action="store_true", default=None)
    record.add_argument("--no-property-evidence-sufficient", dest="property_evidence_sufficient", action="store_false")
    record.add_argument("--reviewer-role")
    record.add_argument("--reviewer-label")
    record.add_argument("--confidence", type=int)
    record.add_argument("--decision-seconds", type=float)
    record.add_argument("--source-lookup-seconds", type=float)
    record.add_argument("--rationale")
    record.add_argument("--engineering-interpretation")
    record.add_argument("--missing-evidence")
    record.add_argument("--feature-request", action="append", default=[])
    record.add_argument("--reference-correct", choices=APP_QUALITY)
    record.add_argument("--highlight-correct", choices=APP_QUALITY)
    record.add_argument("--comparison-useful", choices=("yes", "no", "not_applicable"))
    record.add_argument("--incorrect-suggestion", action="store_true", default=None)
    record.add_argument("--no-incorrect-suggestion", dest="incorrect_suggestion", action="store_false")
    record.add_argument("--manual-intervention", action="store_true", default=None)
    record.add_argument("--no-manual-intervention", dest="manual_intervention", action="store_false")
    record.add_argument("--manual-note")
    record.add_argument("--useful-assistance", action="store_true", default=None)
    record.add_argument("--no-useful-assistance", dest="useful_assistance", action="store_false")
    record.add_argument("--notes")
    record.add_argument("--replace", action="store_true")
    record.add_argument("--supersedes")
    record.add_argument("--supersedes-reason")
    record.set_defaults(func=cmd_record)

    trial = sub.add_parser("record-trial", help="Append a manual/assisted measurement.")
    _add_common(trial)
    trial.add_argument("--input", default=None)
    trial.add_argument("--task")
    trial.add_argument("--mode", choices=TRIAL_MODES)
    trial.add_argument("--reviewer-role")
    trial.add_argument("--reviewer-label")
    trial.add_argument("--task-seconds", type=float)
    trial.add_argument("--source-lookup-seconds", type=float)
    trial.add_argument("--navigation-steps", type=int)
    trial.add_argument("--decision", choices=DECISIONS)
    trial.add_argument("--correctness", choices=CORRECTNESS)
    trial.add_argument("--independent-ground-truth", action="store_true", default=None)
    trial.add_argument("--no-independent-ground-truth", dest="independent_ground_truth", action="store_false")
    trial.add_argument("--ground-truth-source")
    trial.add_argument("--engine-assertions-seen", type=int)
    trial.add_argument("--incorrect-assertions", type=int)
    trial.add_argument("--useful-evidence", type=int)
    trial.add_argument("--manual-corrections", type=int)
    trial.add_argument("--task-supported", action="store_true", default=None)
    trial.add_argument("--no-task-supported", dest="task_supported", action="store_false")
    trial.add_argument("--notes")
    trial.add_argument("--replace", action="store_true")
    trial.add_argument("--supersedes-reason")
    trial.set_defaults(func=cmd_record_trial)

    aggregate_parser = sub.add_parser("aggregate", help="Build the pilot results file.")
    _add_common(aggregate_parser)
    aggregate_parser.add_argument("--case-audit", default=str(CASE_AUDIT_DEFAULT))
    aggregate_parser.add_argument("--engine-facts", default=str(ENGINE_FACTS_DEFAULT))
    aggregate_parser.add_argument("--navigation", default=str(NAVIGATION_DEFAULT))
    aggregate_parser.add_argument("--regression", default=str(REGRESSION_DEFAULT))
    aggregate_parser.add_argument("--out", default=str(RESULTS_DEFAULT))
    aggregate_parser.set_defaults(func=cmd_aggregate)

    status = sub.add_parser("status", help="Show recorded human decisions.")
    status.add_argument("--decisions", default=str(DECISIONS_DEFAULT))
    status.set_defaults(func=cmd_status)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except WorkflowError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
