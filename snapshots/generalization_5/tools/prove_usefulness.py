"""GENERALIZATION-5 system-usefulness proof.

Read-only over an isolated run. It reads the review contract, the view-reference
projection and the drawing-set review, renders both production PDF report kinds
through the same engine builder, extracts their text, and runs the deterministic
assistant on supported questions. It writes only sanitized counts and check
booleans; the rendered PDFs stay under ``%TEMP%`` and are not committed.

Usage:
    python snapshots/generalization_5/tools/prove_usefulness.py \
        --db <isolated bim_review.sqlite3> \
        --out snapshots/generalization_5/data/system-usefulness.json \
        --engine-facts snapshots/generalization_5/data/engine-facts.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "bim_review_engine"))

from bim_engine.analysis_coverage import COVERAGE_VERSION  # noqa: E402
from bim_engine.drawing_set_review import (  # noqa: E402
    DRAWING_SET_REVIEW_VERSION,
    build_review_from_context,
    load_view_reference_context,
)
from bim_engine.index_store import IndexStore  # noqa: E402
from bim_engine.report_pdf import (  # noqa: E402
    REPORT_KIND_DETAILED,
    REPORT_KIND_MANAGEMENT,
    REPORT_VERSION,
    ReportOptions,
    build_review_report_pdf,
)
from bim_engine.review_assistant import (  # noqa: E402
    ASSISTANT_VERSION,
    answer_question,
)
from bim_engine.review_contract import CONTRACT_VERSION, build_review_contract  # noqa: E402
from bim_engine.storage import Database  # noqa: E402
from bim_engine.view_references import (  # noqa: E402
    VIEW_REFERENCE_VERSION,
    build_view_reference_graph,
)


def _normalized(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip().lower()


def _contains(text: str, *phrases: str) -> bool:
    normalized = _normalized(text)
    return all(_normalized(phrase) in normalized for phrase in phrases)


def _counts(value: object) -> dict:
    if isinstance(value, dict):
        return {
            str(key): int(item)
            for key, item in value.items()
            if isinstance(item, (int, float)) and not isinstance(item, bool)
        }
    return {}


def _report_text(path: Path) -> str:
    import fitz  # PyMuPDF

    document = fitz.open(str(path))
    try:
        return "\n".join(page.get_text() for page in document)
    finally:
        document.close()


def _assistant_check(
    contract: dict, question: str, *, must_contain: list[str], must_not_contain: list[str]
) -> dict:
    payload = answer_question(contract, question)
    text = str(payload.get("answer_is") or payload.get("answer") or "")
    checks = {
        "question": question,
        "intent": payload.get("intent"),
        "supported": bool(payload.get("supported")),
        "answer_is": text,
        "must_contain": must_contain,
        "must_not_contain": must_not_contain,
        "contains_all": all(_normalized(item) in _normalized(text) for item in must_contain),
        "contains_none": all(
            _normalized(item) not in _normalized(text) for item in must_not_contain
        ),
    }
    checks["passed"] = (
        checks["supported"] and checks["contains_all"] and checks["contains_none"]
    )
    return checks


def prove(db_path: Path, output_dir: Path) -> tuple[dict, dict]:
    db = Database.open_readonly(db_path)
    try:
        run_row = db.conn.execute("SELECT run_id FROM runs LIMIT 1").fetchone()
        if run_row is None:
            raise SystemExit(f"no run in database: {db_path}")
        run_id = str(run_row[0])
        contract = build_review_contract(db, run_id)
        context = load_view_reference_context(db, run_id)
        review = build_review_from_context(context)
        projection = build_view_reference_graph(db, IndexStore(db), run_id)
    except Exception:
        db.close()
        raise

    comparisons = contract.get("comparisons") or {}
    coverage = contract.get("analysis_coverage") or {}
    counts = contract.get("counts") or {}
    review_counts = review.get("counts") or {}
    projection_counts = dict(projection.counts)
    by_status = dict(projection.by_status)

    output_dir.mkdir(parents=True, exist_ok=True)
    report_checks: dict = {}
    report_meta: dict = {}
    for kind in (REPORT_KIND_MANAGEMENT, REPORT_KIND_DETAILED):
        path = output_dir / f"g5-{kind}.pdf"
        options = ReportOptions(
            scope="all",
            include_evidence=False,
            report_kind=kind,
            report_title="GENERALIZATION-5 usefulness proof",
            generated_at="2026-11-07T00:00:00Z",
            generated_by="GENERALIZATION-5 self-check",
        )
        result = build_review_report_pdf(db, run_id, options=options, output_path=path)
        text = _report_text(path)
        report_meta[kind] = {
            "page_count": result.page_count,
            "sha256": result.sha256,
            "size_bytes": result.size_bytes,
            "findings_included": result.included_findings,
            "evidence_images": result.evidence_images,
            "warnings": list(result.warnings),
        }
        report_checks[kind] = {
            "zero_not_clean": _contains(
                text, "Núll tillögur", "ekki hrein", "verkfræðileg"
            ),
            "type_level_scope": _contains(text, "gerðarstig", "type_level"),
            "reference_review_counts": _contains(text, "191") and _contains(text, "26"),
            "reference_review_split": _contains(text, "158") and _contains(text, "33"),
            "navigation_counts": _contains(text, "289") and _contains(text, "244"),
            "distinct_claim_note": _contains(text, "5") and (
                _contains(text, "ólík") or _contains(text, "gildisviðföng")
            ),
            "coverage_breakdown": _contains(text, "2.983") or _contains(text, "2983"),
            "no_clean_review_claim": not _contains(
                text, "engin frávik", "hrein yfirferð"
            ),
        }

    assistant_checks = {
        "comparison_count": _assistant_check(
            contract,
            "Hversu margir samanburðir voru gerðir?",
            must_contain=["13"],
            must_not_contain=[],
        ),
        "coverage_limitations": _assistant_check(
            contract,
            "Hvað gat kerfið ekki yfirfarið?",
            must_contain=[],
            must_not_contain=["hrein yfirferð", "engin frávik"],
        ),
        "why_not_compared": _assistant_check(
            contract,
            "Af hverju var ekki hægt að bera saman ákveðnar teikningar?",
            must_contain=[],
            must_not_contain=["hrein yfirferð", "engin frávik"],
        ),
        "overview": _assistant_check(
            contract,
            "Hvað fannst í yfirferðinni?",
            must_contain=[],
            must_not_contain=["hrein yfirferð", "engin frávik"],
        ),
    }

    db.close()

    # The comparison-count qualifier is the load-bearing claim: 13 records are
    # five distinct value claims, all type-level, not physical-instance agreement.
    comparison_answer = assistant_checks["comparison_count"]["answer_is"]
    comparison_qualifier = {
        "mentions_five_distinct_claims": _contains(comparison_answer, "5")
        and (
            _contains(comparison_answer, "ólík")
            or _contains(comparison_answer, "gildisviðföng")
        ),
        "mentions_type_level": _contains(
            comparison_answer, "gerðarstig", "type_level"
        ),
        "denies_physical_instance": _contains(
            comparison_answer, "staðfesta ekki", "líkamlega einingu"
        ),
    }

    engine_facts = {
        "scope": "GENERALIZATION-5 verified engine facts (read-only)",
        "versions": {
            "contract_version": CONTRACT_VERSION,
            "coverage_version": COVERAGE_VERSION,
            "view_reference_version": VIEW_REFERENCE_VERSION,
            "drawing_set_review_version": DRAWING_SET_REVIEW_VERSION,
            "report_version": REPORT_VERSION,
            "assistant_version": ASSISTANT_VERSION,
        },
        "comparisons": {
            "count": comparisons.get("count"),
            "current_count": comparisons.get("current_count"),
            "stale_count": comparisons.get("stale_count"),
            "distinct_current_claims": comparisons.get("distinct_current_claims"),
            "by_current_state": _counts(comparisons.get("by_current_state")),
            "by_current_scope": _counts(comparisons.get("by_current_scope")),
            "by_current_authority": _counts(comparisons.get("by_current_authority")),
            "pair_coverage": _counts(comparisons.get("pair_coverage")),
        },
        "engineering_evidence": {
            key: value
            for key, value in (coverage.get("engineering_evidence") or {}).items()
            if isinstance(value, (int, float)) and not isinstance(value, bool)
        },
        "analysis_coverage": {
            "coverage_version": coverage.get("coverage_version"),
            "pages_total": coverage.get("pages_total"),
            "pages_evaluated": coverage.get("pages_evaluated"),
            "status": coverage.get("status"),
            "engineering_rules": coverage.get("engineering_rules"),
            "engineering_analysis_status": coverage.get("engineering_analysis_status"),
            "limitations": list(coverage.get("limitations") or []),
        },
        "view_references": {
            key: projection_counts.get(key)
            for key in (
                "references_total",
                "callout_references",
                "view_links_admitted",
                "view_links_ambiguous",
                "view_links_refused",
                "view_links_unresolved",
                "view_links_self",
                "distinct_view_pairs",
                "distinct_target_views",
                "distinct_target_drawings",
                "view_links_with_reciprocal_page_reference",
                "view_links_with_reciprocal_view",
                "distinct_target_engineering_subjects",
                "property_comparisons_admissible",
                "property_comparisons_written",
                "native_comparisons_admitted",
            )
        },
        "drawing_set_review": {
            key: review_counts.get(key)
            for key in (
                "references_needing_review",
                "review_groups",
                "target_view_not_located_records",
                "source_view_unresolved_records",
                "revision_conflict_records",
                "view_references_resolved",
                "cross_drawing_view_links_admitted",
                "same_drawing_view_links_admitted",
                "view_links_admitted",
                "view_links_refused",
                "view_links_unresolved",
            )
        },
        "findings": {
            "total": counts.get("total"),
            "current": counts.get("current"),
            "by_review_status": _counts(counts.get("by_review_status")),
            "by_severity": _counts(counts.get("by_severity")),
        },
        "view_reference_status": dict(sorted(by_status.items())),
        "report_meta": report_meta,
    }

    # Sanitize any accidental paths from report warnings.
    for meta in engine_facts["report_meta"].values():
        meta["warnings"] = [
            re.sub(r"[A-Za-z]:\\[^ ]+", "<path>", str(item))
            for item in meta.get("warnings") or []
        ]

    checks = {
        "reports": report_checks,
        "report_required": {
            REPORT_KIND_MANAGEMENT: [
                "zero_not_clean",
                "type_level_scope",
                "reference_review_counts",
                "reference_review_split",
                "distinct_claim_note",
                "coverage_breakdown",
                "no_clean_review_claim",
            ],
            REPORT_KIND_DETAILED: [
                "zero_not_clean",
                "type_level_scope",
                "reference_review_counts",
                "reference_review_split",
                "navigation_counts",
                "distinct_claim_note",
                "coverage_breakdown",
                "no_clean_review_claim",
            ],
        },
        "assistant": {
            key: {
                "question": value["question"],
                "intent": value["intent"],
                "supported": value["supported"],
                "passed": value["passed"],
                "contains_all": value["contains_all"],
                "contains_none": value["contains_none"],
            }
            for key, value in assistant_checks.items()
        },
        "comparison_qualifier": comparison_qualifier,
        "engine_fact_consistency": {
            "comparison_count_is_13": comparisons.get("count") == 13,
            "distinct_claims_is_5": comparisons.get("distinct_current_claims") == 5,
            "all_current_comparisons_type_level": _counts(
                comparisons.get("by_current_scope")
            ).get("type_level")
            == comparisons.get("current_count"),
            "navigation_targets_zero": projection_counts.get(
                "distinct_target_engineering_subjects"
            )
            == 0,
            "navigation_comparisons_zero": projection_counts.get(
                "property_comparisons_written"
            )
            == 0,
            "review_items_191": review_counts.get("references_needing_review") == 191,
            "review_groups_26": review_counts.get("review_groups") == 26,
            "revision_conflicts_zero": review_counts.get("revision_conflict_records") == 0,
            "zero_findings_is_not_clean_note_present": all(
                report_checks[kind]["zero_not_clean"]
                for kind in (REPORT_KIND_MANAGEMENT, REPORT_KIND_DETAILED)
            ),
        },
    }

    payload = {
        "scope": "GENERALIZATION-5 Results/report/assistant usefulness proof",
        "version": "1.0.0",
        "sanitization": (
            "Counts, version strings, report page counts/hashes and check booleans "
            "only. Rendered PDFs stay under %TEMP% and are not committed. No drawing "
            "number, title, path, project identifier or drawing content."
        ),
        "engine_facts": engine_facts,
        "checks": checks,
        "assistant_answers": {
            key: value["answer_is"] for key, value in assistant_checks.items()
        },
        "passed": all(
            [
                all(value["passed"] for value in checks["assistant"].values()),
                all(
                    all(
                        bool(checks["reports"][kind][key])
                        for key in checks["report_required"][kind]
                    )
                    for kind in (REPORT_KIND_MANAGEMENT, REPORT_KIND_DETAILED)
                ),
                all(checks["comparison_qualifier"].values()),
                all(checks["engine_fact_consistency"].values()),
            ]
        ),
        "not_verified": [
            "The native Save As dialog was not automated.",
            "The installed/frozen 0.9.5 application was not used.",
            "No human reviewer validated the six cases.",
        ],
    }
    return payload, engine_facts


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--engine-facts", required=True)
    parser.add_argument(
        "--report-dir",
        default=str(Path(os.environ.get("TEMP", ".")) / "kilo" / "generalization_5" / "reports"),
    )
    args = parser.parse_args()
    payload, engine_facts = prove(Path(args.db), Path(args.report_dir))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, default=str) + "\n",
        encoding="utf-8",
    )
    facts_path = Path(args.engine_facts)
    facts_path.parent.mkdir(parents=True, exist_ok=True)
    facts_path.write_text(
        json.dumps(engine_facts, indent=2, ensure_ascii=False, default=str) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "passed": payload["passed"],
                "report_checks": payload["checks"]["reports"],
                "assistant": payload["checks"]["assistant"],
                "engine_fact_consistency": payload["checks"]["engine_fact_consistency"],
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0 if payload["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
