"""Phase 4 reporting: structured visual results, Icelandic text and coverage.

The report keeps four things strictly separate, because conflating them is the
main risk with AI-assisted review:

1. **Confirmed source observations** — text/coordinates read from the drawing.
2. **Machine interpretations** — the model's reading of the image, labelled as
   such and always carrying an uncertainty note.
3. **Recorded usage/cost** — provider-reported numbers, never estimated as fact.
4. **Coverage actually achieved** — pages/regions genuinely analysed, with
   unanalysed work shown as incomplete rather than omitted.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .constants import (
    ASSESS_CORROBORATED,
    ASSESS_INSUFFICIENT,
    ASSESS_LEGITIMATE,
    ASSESS_PLAUSIBLE,
    ASSESS_UNABLE,
    OBS_POTENTIAL_INCONSISTENCY,
    PROMPT_VERSION,
    VISUAL_RULE_VERSION,
    VISUAL_SCHEMA_VERSION,
)
from .findings_store import FindingsStore
from .messages import cat_evidence as EVM
from .storage import Database
from .visual_store import VisualStore

REPORT_TYPE = "bim_review_engine.visual_analysis"
REPORT_VERSION = 1

# EV-15B-2: the assessment labels render from the message catalogue. The Icelandic
# dictionary keeps its exact former bytes so every existing consumer is unchanged;
# the English dictionary is additive.
_ASSESSMENT_MESSAGES = {
    ASSESS_CORROBORATED: EVM.ASSESS_CORROBORATED,
    ASSESS_PLAUSIBLE: EVM.ASSESS_PLAUSIBLE,
    ASSESS_LEGITIMATE: EVM.ASSESS_LEGITIMATE,
    ASSESS_INSUFFICIENT: EVM.ASSESS_INSUFFICIENT,
    ASSESS_UNABLE: EVM.ASSESS_UNABLE,
}
_ASSESSMENT_IS = {
    key: message().render("is") for key, message in _ASSESSMENT_MESSAGES.items()
}
_ASSESSMENT_EN = {
    key: message().render("en") for key, message in _ASSESSMENT_MESSAGES.items()
}


def _loads(value):
    if not value:
        return None
    try:
        return json.loads(value)
    except Exception:
        return None


def _observation_payload(row) -> dict:
    return {
        "observation_id": row["observation_id"],
        "page_uid": row["page_uid"],
        "source_identifier": row["source_identifier"],
        "observation_type": row["observation_type"],
        "view_label": row["view_label"],
        "text_seen": row["text_seen"],
        "target_identifier": row["target_identifier"],
        "target_page_uid": row["target_page_uid"],
        "image_x": row["image_x0"],
        "image_y": row["image_y0"],
        "pdf_x": row["pdf_x0"],
        "pdf_y": row["pdf_y0"],
        "coordinate_approximate": bool(row["coordinate_approximate"]),
        "evidence_text": row["evidence_text"],
        "explanation_is": row["explanation_is"],
        "confidence": row["confidence"],
        "requires_further_inspection": bool(row["requires_further_inspection"]),
        "validation_status": row["validation_status"],
        "validation_note": row["validation_note"],
        "observation_fingerprint": row["observation_fingerprint"],
    }


def _visual_finding_payload(row) -> dict:
    return {
        "visual_finding_id": row["visual_finding_id"],
        "fingerprint": row["fingerprint"],
        "category": row["category"],
        "confidence": row["confidence"],
        "severity": row["severity"],
        "title_is": row["title_is"],
        "summary_is": row["summary_is"],
        "detail_is": row["detail_is"],
        "reviewer_action_is": row["reviewer_action_is"],
        "uncertainty_is": row["uncertainty_is"],
        "source_identifier": row["source_identifier"],
        "source_page_uid": row["source_page_uid"],
        "target_identifiers": _loads(row["target_identifiers_json"]) or [],
        "target_page_uids": _loads(row["target_page_uids_json"]) or [],
        "comparison": _loads(row["comparison_json"]) or {},
        "observation_id": row["observation_id"],
        "provider": row["provider"],
        "model": row["model"],
        "prompt_version": row["prompt_version"],
        "response_schema_version": row["response_schema_version"],
        "review_status": row["review_status"],
        "review_note": row["review_note"],
        "duplicate_of_finding_id": row["duplicate_of_finding_id"],
        "duplicate_group_key": row["duplicate_group_key"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "origin": "visual_discovery",
    }


def build_visual_report(
    db: Database, run_id: str, visual_run_id: str | None = None
) -> dict:
    run = db.get_run(run_id)
    if run is None:
        raise KeyError(f"run not found: {run_id}")
    store = VisualStore(db)
    fstore = FindingsStore(db)
    vrun = store.get_visual_run(visual_run_id) if visual_run_id else store.latest_visual_run(run_id)
    if vrun is None:
        raise KeyError(f"no visual run found for run {run_id}")
    vrid = vrun["visual_run_id"]

    observations = [_observation_payload(o) for o in store.list_observations(vrid)]
    potentials = [o for o in observations if o["observation_type"] == OBS_POTENTIAL_INCONSISTENCY]
    readable = [o for o in observations if o["observation_type"] != OBS_POTENTIAL_INCONSISTENCY]
    rejected = [o for o in observations if o["validation_status"] in ("rejected", "schema_error")]

    findings = fstore.list_findings(run_id)
    by_id = {int(f["finding_id"]): f for f in findings}
    assessments = []
    for a in store.list_assessments(run_id, vrid):
        f = by_id.get(int(a["finding_id"]))
        assessments.append(
            {
                "finding_id": a["finding_id"],
                "finding_fingerprint": a["finding_fingerprint"],
                "rule_id": f["rule_id"] if f else None,
                "original_title_is": f["title_is"] if f else None,
                "original_summary_is": f["summary_is"] if f else None,
                "original_severity": f["severity"] if f else None,
                "original_review_status": f["review_status"] if f else None,
                "assessment": a["assessment"],
                "assessment_is": _ASSESSMENT_IS.get(a["assessment"], a["assessment"]),
                "assessment_en": _ASSESSMENT_EN.get(a["assessment"]),
                "confidence": a["confidence"],
                "both_sides_examined": bool(a["both_sides_examined"]),
                "explanation_is": a["explanation_is"],
                "limitations_is": a["limitations_is"],
                "source_evidence": _loads(a["source_evidence_json"]),
                "target_evidence": _loads(a["target_evidence_json"]),
                "provider": a["provider"],
                "model": a["model"],
                "prompt_version": a["prompt_version"],
                "origin": "visual_verification",
            }
        )

    comparisons = [
        {
            "comparison_id": c["comparison_id"],
            "source_page_uid": c["source_page_uid"],
            "target_page_uid": c["target_page_uid"],
            "relationship_edge_id": c["relationship_edge_id"],
            "both_sides_examined": bool(c["both_sides_examined"]),
            "outcome": c["outcome"],
            "comparison_type": c["comparison_type"],
            "deterministic_outcome": c["deterministic_outcome"],
            "disagreement_status": c["disagreement_status"],
            "comparison_state": c["comparison_state"],
            "completeness": _loads(c["completeness_json"]) or {},
            "followup_required": bool(c["followup_required"]),
            "source_observation_id": c["source_observation_id"],
            "target_observation_id": c["target_observation_id"],
            "source_region": _loads(c["source_region_json"]),
            "target_region": _loads(c["target_region_json"]),
            "confidence": c["confidence"],
            "explanation_is": c["explanation_is"],
            "source_value": c["source_value"],
            "target_value": c["target_value"],
            "limitations_is": c["limitations_is"],
        }
        for c in db.conn.execute(
            "SELECT * FROM visual_comparisons WHERE visual_run_id = ? ORDER BY comparison_id",
            (vrid,),
        )
    ]
    disagreement_counts = store.disagreement_counts(vrid)
    comparison_state_counts: dict[str, int] = {}
    for c in comparisons:
        key = c["comparison_state"] or "unset"
        comparison_state_counts[key] = comparison_state_counts.get(key, 0) + 1

    visual_findings = [_visual_finding_payload(f) for f in store.list_visual_findings(run_id, vrid)]
    duplicates = [f for f in visual_findings if f["duplicate_of_finding_id"]]

    coverage_rows = store.list_coverage(vrid)
    page_coverage = [dict(r) for r in coverage_rows if r["scope_kind"] == "page"]
    coverage_by_status: dict[str, int] = {}
    for r in page_coverage:
        coverage_by_status[r["status"]] = coverage_by_status.get(r["status"], 0) + 1

    task_counts = store.task_counts(vrid)
    task_kinds = store.task_kind_counts(vrid)
    usage = store.usage_totals(vrid)
    budget = _loads(vrun["budget_json"])

    return {
        "report_type": REPORT_TYPE,
        "report_version": REPORT_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "analysis": {
            "run_id": run_id,
            "visual_run_id": vrid,
            "phase": vrun["phase"],
            "status": vrun["status"],
            "provider": vrun["provider"],
            "model": vrun["model"],
            "model_version": vrun["model_version"],
            "is_live": bool(vrun["is_live"]),
            "authorized": bool(vrun["authorized"]),
            "prompt_version": vrun["prompt_version"],
            "response_schema_version": vrun["response_schema_version"],
            "visual_rule_version": vrun["visual_rule_version"],
            "engine_version": vrun["engine_version"],
            "schema_version": vrun["schema_version"],
            "manifest_fingerprint": vrun["manifest_fingerprint"],
            "index_digest": vrun["index_digest"],
            "detection_id": vrun["detection_id"],
            "started_at": vrun["started_at"],
            "completed_at": vrun["completed_at"],
            "config": _loads(vrun["visual_config_json"]),
            "budget": budget,
        },
        "provenance": {
            "provider_is_live": bool(vrun["is_live"]),
            "provider_authorized": bool(vrun["authorized"]),
            "prompt_version": vrun["prompt_version"],
            "response_schema_version": vrun["response_schema_version"],
            "distinction": (
                "Live model provenance is recorded when a live provider was used. "
                "A scripted/offline provider is NOT live validation."
            ),
        },
        "tasks": {"counts": task_counts, "by_kind": task_kinds},
        "coverage": {
            "page_status": coverage_by_status,
            "pages": page_coverage,
            "tasks": task_counts,
            "task_kinds": task_kinds,
            "note": (
                "Coverage counts reflect tasks actually completed. A page is not "
                "'covered' because an image was submitted; it reflects completed "
                "analysis units."
            ),
        },
        "observations": {
            "count": len(readable),
            "by_type": store.observation_counts(vrid),
            "rejected_or_schema_error": len(rejected),
            "items": readable,
        },
        "potential_inconsistencies": {"count": len(potentials), "items": potentials},
        "phase3_verification": {
            "total_assessments": len(assessments),
            "by_outcome": store.assessment_counts(vrid),
            "assessments": assessments,
        },
        "cross_drawing_comparisons": {
            "count": len(comparisons),
            "deterministic_rule_version": VISUAL_RULE_VERSION,
            "by_state": comparison_state_counts,
            "followups_required": sum(1 for c in comparisons if c["followup_required"]),
            "verdict_disagreements": disagreement_counts,
            "disagreement_note": (
                "A model verdict that conflicts with the deterministic comparison "
                "is preserved as model_verdict_conflicts_with_evidence; it is never "
                "silently folded into a clean/successful result."
            ),
            "items": comparisons,
        },
        "new_visual_findings": {
            "count": len(visual_findings),
            "duplicate_of_existing_findings": len(duplicates),
            "items": visual_findings,
        },
        "usage": usage,
        "uncertainty_summary": {
            "observations_requiring_further_inspection": sum(
                1 for o in readable if o["requires_further_inspection"]
            ),
            "assessments_insufficient": sum(
                1 for a in assessments if a["assessment"] == ASSESS_INSUFFICIENT
            ),
            "assessments_unable": sum(
                1 for a in assessments if a["assessment"] == ASSESS_UNABLE
            ),
            "comparisons_insufficient": sum(
                1 for c in comparisons if c["outcome"] in ("insufficient_evidence", "unable_to_evaluate")
            ),
            "unverified_target_references": sum(
                1 for o in observations if o["validation_status"] == "unverified_target_reference"
            ),
        },
        "distinctions": {
            "source_observations": "text/coordinates read from the drawing",
            "machine_interpretation": "the model's reading of the image; not human-approved",
            "human_engineering_confirmation": "NOT provided by this report",
            "usage_cost": "provider-reported where available; otherwise absent",
        },
        "note": (
            "Visual findings and assessments are machine interpretations, not "
            "confirmed engineering errors and not human approval. Original Phase 3 "
            "findings and their review states are preserved unchanged alongside this "
            "visual adjudication."
        ),
    }


def render_visual_human(report: dict) -> str:
    a = report["analysis"]
    lines: list[str] = []
    lines.append("=" * 72)
    lines.append("PHASE 4 — VISUAL AI DRAWING ANALYSIS")
    lines.append("=" * 72)
    lines.append(f"Run ID                : {a['run_id']}")
    lines.append(f"Visual run ID         : {a['visual_run_id']}")
    lines.append(f"Phase                 : {a['phase']}")
    lines.append(f"Status                : {a['status']}")
    lines.append(f"Provider              : {a['provider']}  (live={a['is_live']}, authorized={a['authorized']})")
    lines.append(f"Model                 : {a['model']}")
    lines.append(f"Prompt / schema       : {a['prompt_version']} / {a['response_schema_version']}")
    lines.append(f"Manifest fingerprint  : {a['manifest_fingerprint']}")
    lines.append("")
    lines.append("TASKS")
    for k, v in sorted(report["tasks"]["counts"].items()):
        lines.append(f"  {k:<14}: {v}")
    lines.append("  by kind: " + ", ".join(f"{k}={v}" for k, v in sorted(report["tasks"]["by_kind"].items())))
    lines.append("")
    cov = report["coverage"]
    lines.append("COVERAGE (pages)")
    for k, v in sorted(cov["page_status"].items()):
        lines.append(f"  {k:<14}: {v}")
    lines.append("")
    obs = report["observations"]
    lines.append(f"OBSERVATIONS : {obs['count']} (rejected/schema_error: {obs['rejected_or_schema_error']})")
    for t, n in sorted(obs["by_type"].items()):
        lines.append(f"  {t:<32}: {n}")
    lines.append("")
    pv = report["phase3_verification"]
    lines.append(f"PHASE 3 CANDIDATE VERIFICATION : {pv['total_assessments']} assessed")
    for k, v in sorted(pv["by_outcome"].items()):
        lines.append(f"  {k:<48}: {v}")
    for a_ in pv["assessments"]:
        lines.append(
            f"  [{a_['finding_id']}] {a_['rule_id'] or '?'} -> {a_['assessment']} "
            f"(both_sides={a_['both_sides_examined']})"
        )
        if a_["explanation_is"]:
            lines.append(f"      {a_['explanation_is']}")
    lines.append("")
    nv = report["new_visual_findings"]
    lines.append(f"NEW VISUAL FINDINGS : {nv['count']} (duplicates of existing: {nv['duplicate_of_existing_findings']})")
    for f in nv["items"]:
        dup = f" [dup of finding {f['duplicate_of_finding_id']}]" if f["duplicate_of_finding_id"] else ""
        lines.append(f"  [{f['visual_finding_id']}] {f['severity']:<7} {f['category']:<34}{dup}")
        lines.append(f"      {f['summary_is']}")
    lines.append("")
    cmp_ = report["cross_drawing_comparisons"]
    lines.append(f"CROSS-DRAWING COMPARISONS : {cmp_['count']}")
    for c in cmp_["items"]:
        det = c.get("deterministic_outcome") or "-"
        dis = c.get("disagreement_status") or "-"
        lines.append(
            f"  {c['source_page_uid'][:12]} -> "
            f"{c['target_page_uid'][:12] if c['target_page_uid'] else '-'} : "
            f"model={c['outcome']} / deterministic={det} / {dis}"
        )
    lines.append("  verdict disagreements: " + ", ".join(
        f"{k}={v}" for k, v in sorted((cmp_.get("verdict_disagreements") or {}).items())
    ))
    lines.append("")
    u = report["usage"]
    lines.append("USAGE (provider-reported where available)")
    lines.append(f"  records={u['records']} input_tokens={u['input_tokens']} "
                 f"output_tokens={u['output_tokens']} images={u['images']} cost={u['cost']} {u['currency'] or ''}")
    us = report["uncertainty_summary"]
    lines.append("")
    lines.append("UNCERTAINTY")
    for k, v in us.items():
        lines.append(f"  {k}: {v}")
    lines.append("")
    lines.append(
        "NOTE: visual findings/assessments are machine interpretations, not human "
        "engineering confirmation. Original Phase 3 findings are preserved."
    )
    lines.append("=" * 72)
    return "\n".join(lines)


def export_visual_reports(
    db: Database, run_id: str, reports_dir: str | Path, visual_run_id: str | None = None
) -> tuple[Path, Path]:
    reports_dir = Path(reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)
    report = build_visual_report(db, run_id, visual_run_id)
    vrid = report["analysis"]["visual_run_id"]
    json_path = reports_dir / f"{run_id}_{vrid}_visual.json"
    txt_path = reports_dir / f"{run_id}_{vrid}_visual.txt"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    txt_path.write_text(render_visual_human(report), encoding="utf-8")
    return json_path, txt_path


def export_visual_alias(
    db: Database, run_id: str, reports_dir: str | Path, visual_run_id: str | None = None
) -> Path:
    reports_dir = Path(reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)
    report = build_visual_report(db, run_id, visual_run_id)
    path = reports_dir / f"{run_id}_visual.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def build_visual_coverage(
    db: Database, run_id: str, visual_run_id: str | None = None
) -> dict:
    report = build_visual_report(db, run_id, visual_run_id)
    return {
        "report_type": "bim_review_engine.visual_coverage",
        "report_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "run_id": run_id,
        "visual_run_id": report["analysis"]["visual_run_id"],
        "status": report["analysis"]["status"],
        "provider": report["analysis"]["provider"],
        "is_live": report["analysis"]["is_live"],
        "coverage": report["coverage"],
        "tasks": report["tasks"],
        "observations": report["observations"]["by_type"],
        "phase3_verification": report["phase3_verification"]["by_outcome"],
        "new_findings": report["new_visual_findings"]["count"],
        "usage": report["usage"],
        "uncertainty": report["uncertainty_summary"],
    }


def render_visual_coverage_human(cov: dict) -> str:
    lines = [
        "=" * 72,
        "PHASE 4 — VISUAL ANALYSIS COVERAGE",
        "=" * 72,
        f"Run ID          : {cov['run_id']}",
        f"Visual run ID   : {cov['visual_run_id']}",
        f"Status          : {cov['status']}  (provider={cov['provider']}, live={cov['is_live']})",
        "",
        "TASKS",
    ]
    for k, v in sorted(cov["tasks"]["counts"].items()):
        lines.append(f"  {k:<14}: {v}")
    lines.append("  by kind: " + ", ".join(f"{k}={v}" for k, v in sorted(cov["tasks"]["by_kind"].items())))
    lines.append("")
    lines.append("PAGE COVERAGE")
    for k, v in sorted(cov["coverage"]["page_status"].items()):
        lines.append(f"  {k:<14}: {v}")
    lines.append("")
    lines.append("OBSERVATION TYPES")
    for k, v in sorted(cov["observations"].items()):
        lines.append(f"  {k:<32}: {v}")
    lines.append("")
    lines.append(f"PHASE 3 VERIFICATION: {cov['phase3_verification']}")
    lines.append(f"NEW VISUAL FINDINGS : {cov['new_findings']}")
    u = cov["usage"]
    lines.append(
        f"USAGE: records={u['records']} input_tokens={u['input_tokens']} "
        f"output_tokens={u['output_tokens']} images={u['images']} cost={u['cost']} {u['currency'] or ''}"
    )
    lines.append("")
    lines.append(
        "NOTE: pages listed as not_covered/partial were not fully analysed; this is "
        "reported as incomplete rather than omitted."
    )
    lines.append("=" * 72)
    return "\n".join(lines)


def export_visual_coverage(
    db: Database, run_id: str, reports_dir: str | Path, visual_run_id: str | None = None
) -> tuple[Path, Path]:
    reports_dir = Path(reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)
    cov = build_visual_coverage(db, run_id, visual_run_id)
    vrid = cov["visual_run_id"]
    json_path = reports_dir / f"{run_id}_{vrid}_visual_coverage.json"
    txt_path = reports_dir / f"{run_id}_{vrid}_visual_coverage.txt"
    json_path.write_text(json.dumps(cov, ensure_ascii=False, indent=2), encoding="utf-8")
    txt_path.write_text(render_visual_coverage_human(cov), encoding="utf-8")
    return json_path, txt_path


def visual_finding_detail_json(db: Database, visual_finding_id: int) -> dict:
    store = VisualStore(db)
    row = store.get_visual_finding(visual_finding_id)
    if row is None:
        raise KeyError(f"visual finding not found: {visual_finding_id}")
    return _visual_finding_payload(row)


__all__ = [
    "build_visual_report",
    "render_visual_human",
    "export_visual_reports",
    "export_visual_alias",
    "build_visual_coverage",
    "render_visual_coverage_human",
    "export_visual_coverage",
    "visual_finding_detail_json",
]
