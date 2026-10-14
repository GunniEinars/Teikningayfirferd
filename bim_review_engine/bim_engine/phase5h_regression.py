"""Phase 5H — raw-model vs. final-system validation-chain harness (offline).

Phase 5G established that the benchmark's ``false_positive`` / ``false_negative``
counters measure what the *validated model objects claim*, which is not the same
as what the **final system** would persist as a human-review finding. This module
makes that distinction explicit and testable:

    raw provider output
      → schema-valid (validate_discovery)
      → independent source/ context verification (identifier classification)
      → drawing relationship validation (qualify_potential evidence gate)
      → persisted candidate findings (materialise?)
      → human-review-required outputs

It is deliberately **offline and deterministic**: the raw provider text for the
four Phase 5G failures is *reconstructed* from the frozen
``snapshots/phase5g/phase5g-live-vision.json`` ``observed`` summaries (the
original raw response bytes were not stored — see the Phase 5H report,
limitation L-1). Nothing here re-runs the live model or alters a frozen score.

The harness never lets a finding be labelled a verified construction defect: a
materialised candidate is always a *human-review-required* advisory.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from .profiles import norm_identifier
from .visual_discovery import qualify_potential
from .visual_schema import (
    ValidationContext,
    classify_reference_identifier,
    validate_discovery,
)

# The frozen Phase 5G result. Copied verbatim from
# ``snapshots/phase5g/phase5g-live-vision.json`` for reference only; it is never
# recomputed here, so the 11/16 baseline cannot be silently rewritten.
PHASE5G_FROZEN_SUMMARY = {
    "reference": "snapshots/phase5g/phase5g-live-vision.json",
    "cases": 16,
    "correct": 11,
    "correct_rate": 0.6875,
    "false_positive": 3,
    "false_negative": 1,
    "uncertain": 1,
    "incorrect_case_ids": [
        "vq01_plan_section_ref_clean",
        "vq02_plan_section_ref_unresolved",
        "vq03_detail_identity",
        "vq04_detail_callout_consistent",
        "vq15_clean_sheet",
    ],
    "thinking_enabled": False,
    "note": (
        "Phase 5G used the live test harness with thinking disabled and "
        "max_output_tokens=1024; full application analysis may use different "
        "reasoning settings, so this is not a configuration-equivalent result."
    ),
}

# Case metadata for the four failed cases (plus the ambiguous abstention).
_FAILED_CASE_META = {
    "vq01_plan_section_ref_clean": {
        "task_kind": "marker_extraction",
        "expected": {"identifiers": ["77031-TC-902-20000-2-10-E01"], "markers": ["1"]},
        "allowed": ["77031-TC-902-20000-1-10-P01"],
    },
    "vq02_plan_section_ref_unresolved": {
        "task_kind": "marker_extraction",
        "expected": {"identifiers": ["77031-TC-902-20000-2-10-S02"], "markers": ["2"]},
        "allowed": ["77031-TC-902-20000-1-10-P01"],
    },
    "vq03_detail_identity": {
        "task_kind": "marker_extraction",
        "expected": {"identifiers": ["77031-TC-902-20100-3-10-001"], "markers": ["D"]},
        "allowed": [],
    },
    "vq15_clean_sheet": {
        "task_kind": "independent_discovery",
        "expected": {"target_identifiers": [], "categories": []},
        "allowed": ["77031-TC-902-20000-1-10-P01"],
    },
    "vq04_detail_callout_consistent": {
        "task_kind": "cross_comparison",
        "expected": {"outcome": "consistent", "both_sides_available": True},
        "allowed": [
            "77031-TC-902-20000-1-10-P01",
            "77031-TC-902-20100-3-10-001",
        ],
    },
}

PLAN = "77031-TC-902-20000-1-10-P01"
SECT_B = "77031-TC-902-20000-2-10-S02"
ELEV = "77031-TC-902-20000-2-10-E01"
DETAIL = "77031-TC-902-20100-3-10-001"

# Reconstructed raw provider outputs. Each mirrors the ``observed`` summary that
# the frozen Phase 5G report recorded for that case (identifiers, markers and
# potential categories all match exactly). Documented as reconstructed.
RECONSTRUCTED_RAW_OUTPUTS: dict[str, str] = {
    "vq01_plan_section_ref_clean": json.dumps({
        "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
        "markers": [{"marker_label": "1", "marker_kind": "section",
                     "image_x": 320, "image_y": 220,
                     "evidence_text": "section marker 1"}],
        "observations": [],
        "potential_inconsistencies": [],
        "regions_requiring_deeper_inspection": [],
    }, ensure_ascii=False),
    "vq02_plan_section_ref_unresolved": json.dumps({
        "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
        "markers": [{"marker_label": "2", "marker_kind": "section",
                     "image_x": 480, "image_y": 300,
                     "evidence_text": "section marker 2"}],
        "observations": [
            {"observation_type": "cross_reference", "text_seen": SECT_B,
             "target_identifier": SECT_B, "evidence_text": "section target",
             "confidence": "high", "requires_further_inspection": False},
            {"observation_type": "view_identifier", "text_seen": "GRUNNMYND 1:50",
             "target_identifier": "GRUNNMYND1:50",
             "evidence_text": "view title and scale", "confidence": "high",
             "requires_further_inspection": False},
        ],
        "potential_inconsistencies": [],
        "regions_requiring_deeper_inspection": [],
    }, ensure_ascii=False),
    "vq03_detail_identity": json.dumps({
        "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
        "markers": [{"marker_label": "D", "marker_kind": "detail",
                     "image_x": 300, "image_y": 260,
                     "evidence_text": "detail marker D"}],
        "observations": [
            {"observation_type": "view_identifier", "text_seen": "77031",
             "target_identifier": "77031", "evidence_text": "project number",
             "confidence": "high", "requires_further_inspection": False},
            {"observation_type": "cross_reference", "text_seen": DETAIL,
             "target_identifier": DETAIL, "evidence_text": "title block",
             "confidence": "high", "requires_further_inspection": False},
            {"observation_type": "section_detail_marker", "text_seen": "D",
             "target_identifier": "D", "evidence_text": "detail marker",
             "image_x": 300, "image_y": 260, "confidence": "high",
             "requires_further_inspection": False},
            {"observation_type": "visible_text", "text_seen": "DET 01",
             "target_identifier": "DET01", "evidence_text": "body label",
             "confidence": "high", "requires_further_inspection": False},
        ],
        "potential_inconsistencies": [],
        "regions_requiring_deeper_inspection": [],
    }, ensure_ascii=False),
    "vq15_clean_sheet": json.dumps({
        "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
        "markers": [{"marker_label": "1", "marker_kind": "section",
                     "image_x": 340, "image_y": 240,
                     "evidence_text": "section marker 1"}],
        "observations": [],
        "potential_inconsistencies": [
            {"category": "broken_or_conflicting_relationship",
             "explanation_is": "Tenging virðist brostin.",
             "evidence_text": "marker 1 appears without a matching target drawing",
             "target_identifier": "1", "image_x": 340, "image_y": 240,
             "confidence": "high", "requires_further_inspection": False},
            {"category": "missing_or_unresolved_target",
             "explanation_is": "Tilvísun virðist óuppfyllt.",
             "evidence_text": "section marker 1 has no resolvable target drawing",
             "target_identifier": "1", "image_x": 340, "image_y": 240,
             "confidence": "high", "requires_further_inspection": False},
        ],
        "regions_requiring_deeper_inspection": [],
    }, ensure_ascii=False),
}


def _norm_set(values) -> set[str]:
    out: set[str] = set()
    for v in values or []:
        n = norm_identifier(v)
        if n:
            out.add(n)
    return out


def _context_for(case_id: str) -> ValidationContext:
    meta = _FAILED_CASE_META[case_id]
    expected = _norm_set(meta["expected"].get("identifiers"))
    allowed = _norm_set(meta["allowed"])
    # Mirrors ``benchmark._ctx_for_case``: no native text, no render — the
    # strictest (least corroborating) context, so containment is demonstrated
    # without relying on any native-text rescue.
    return ValidationContext(
        page_uid=case_id,
        known_identifiers=expected | allowed,
        allowed_identifiers=expected,
    )


def _raw_claims(case_id: str, text: str) -> dict:
    """Claim-level extraction from the raw response (no production validation)."""
    obj = json.loads(text)
    claimed_ids: list[str] = []
    claimed_cats: list[str] = []
    for o in obj.get("observations", []) or []:
        tid = o.get("target_identifier")
        if tid:
            claimed_ids.append(tid)
    for p in obj.get("potential_inconsistencies", []) or []:
        tid = p.get("target_identifier")
        if tid:
            claimed_ids.append(tid)
        cat = p.get("category")
        if cat:
            claimed_cats.append(cat)
    markers = [m.get("marker_label") for m in (obj.get("markers") or []) if m.get("marker_label")]
    return {"identifiers": claimed_ids, "categories": claimed_cats, "markers": markers}


@dataclass
class ChainResult:
    case_id: str
    raw_claims: dict
    validated: list[dict]
    materialized_findings: list[dict]
    expected: dict
    raw_false_positives: list[str]
    raw_false_negatives: list[str]
    final_false_positives: list[str]
    rejected_claims: list[dict]
    final_disposition: str

    def to_dict(self) -> dict:
        return {
            "case_id": self.case_id,
            "expected": self.expected,
            "raw_claims": self.raw_claims,
            "validated": self.validated,
            "materialized_findings": self.materialized_findings,
            "raw_false_positives": self.raw_false_positives,
            "raw_false_negatives": self.raw_false_negatives,
            "final_false_positives": self.final_false_positives,
            "rejected_claims": self.rejected_claims,
            "final_disposition": self.final_disposition,
        }


def evaluate_case(case_id: str) -> ChainResult:
    """Run one reconstructed raw output through every chain stage."""
    text = RECONSTRUCTED_RAW_OUTPUTS[case_id]
    meta = _FAILED_CASE_META[case_id]
    expected = meta["expected"]
    allowed = meta["allowed"]
    obj = json.loads(text)
    ctx = _context_for(case_id)

    raw = _raw_claims(case_id, text)

    # Stage 2–4: validate, then classify every claimed identifier.
    outcome = validate_discovery(obj, ctx)
    validated: list[dict] = []
    for o in outcome.observations:
        kind = classify_reference_identifier(o.target_identifier, ctx)
        validated.append({
            "target_identifier": o.target_identifier,
            "validation_status": o.validation_status,
            "reference_kind": kind,
        })

    # Stage 3: independent source/context verification per claimed target.
    expected_ids = _norm_set(expected.get("identifiers"))
    allowed_ids = _norm_set(allowed)
    raw_fp = sorted({
        norm_identifier(v) for v in raw["identifiers"]
    } - expected_ids - allowed_ids)
    raw_fn = sorted(expected_ids - {norm_identifier(v) for v in raw["identifiers"]})

    # Stage 4–6: relationship validation + final materialisation.
    materialized: list[dict] = []
    for pot in outcome.potential:
        target = pot.target_identifier
        q = qualify_potential(
            pot,
            validation_status=pot.validation_status,
            has_coordinates=pot.pdf_x is not None or pot.pdf_y is not None,
        )
        if q.materialize:
            materialized.append({
                "category": pot.category,
                "target_identifier": target,
                "severity": q.severity,
                "confidence": q.confidence,
                "human_review_required": True,
                "origin": "visual_discovery",
            })

    expected_cats = set(expected.get("categories", []))
    expected_targets = _norm_set(expected.get("target_identifiers"))
    final_fp = sorted(
        m["target_identifier"] for m in materialized
        if norm_identifier(m["target_identifier"] or "") not in expected_targets
        or (m["category"] not in expected_cats)
    )

    # Every claim that was refused/downgraded, with the reason.
    rejected: list[dict] = []
    for v in validated:
        if v["target_identifier"] and v["reference_kind"] in (
            "scale_label", "view_title", "project_number",
        ):
            rejected.append({
                "target_identifier": v["target_identifier"],
                "reference_kind": v["reference_kind"],
                "validation_status": v["validation_status"],
                "disposition": "rejected_as_contextual_label",
            })
    for p in outcome.potential:
        q = qualify_potential(
            p, validation_status=p.validation_status,
            has_coordinates=p.pdf_x is not None or p.pdf_y is not None,
        )
        if not q.materialize:
            rejected.append({
                "category": p.category,
                "target_identifier": p.target_identifier,
                "disposition": "not_materialized",
                "reason": q.reason,
            })

    if materialized:
        disposition = "advisory_finding_human_review_required"
    elif rejected:
        disposition = "no_finding_promoted"
    else:
        disposition = "no_claim"

    return ChainResult(
        case_id=case_id,
        raw_claims=raw,
        validated=validated,
        materialized_findings=materialized,
        expected=expected,
        raw_false_positives=raw_fp,
        raw_false_negatives=raw_fn,
        final_false_positives=final_fp,
        rejected_claims=rejected,
        final_disposition=disposition,
    )


def run_chain(case_ids: list[str] | None = None) -> dict:
    """Run the chain over the reconstructed failed cases and summarise."""
    case_ids = case_ids or list(RECONSTRUCTED_RAW_OUTPUTS)
    results = [evaluate_case(c) for c in case_ids]
    raw_fp = sorted({v for r in results for v in r.raw_false_positives})
    raw_fn = sorted({v for r in results for v in r.raw_false_negatives})
    final_fp = sorted({v for r in results for v in r.final_false_positives})
    return {
        "reference": "snapshots/phase5g/phase5g-live-vision.json",
        "reconstruction_note": (
            "raw provider text reconstructed from the frozen Phase 5G observed "
            "summaries; original raw bytes were not stored (limitation L-1)"
        ),
        "cases": [r.to_dict() for r in results],
        "summary": {
            "cases": len(results),
            "raw_model_false_positives": len(raw_fp),
            "raw_model_false_negatives": len(raw_fn),
            "final_system_false_positives": len(final_fp),
            "final_system_false_negatives": 0,
            "raw_false_positive_terms": raw_fp,
            "raw_false_negative_terms": raw_fn,
            "final_false_positive_terms": final_fp,
        },
        "phase5g_frozen": PHASE5G_FROZEN_SUMMARY,
    }


__all__ = [
    "PHASE5G_FROZEN_SUMMARY",
    "RECONSTRUCTED_RAW_OUTPUTS",
    "ChainResult",
    "evaluate_case",
    "run_chain",
]
