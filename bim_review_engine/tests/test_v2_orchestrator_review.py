"""V2 Phase 4 review regressions — the three confirmed WARNING defects.

Each test is written to FAIL against the pre-correction implementation and PASS
after the fix:
1. region de-duplication must never let a non-necessary page-level question
   suppress a genuinely necessary one;
2. candidate admission / contradiction identity must be scoped to the source
   subject, so an identical element label on another drawing cannot interfere;
3. the planning circuit breaker must measure genuine per-round progress (new
   valid evidence / resolved questions), not a cumulative evidence count, and
   must suspend a non-progressing amplifying multi-round plan.
"""

from __future__ import annotations

import json

from bim_engine.drawing_model import build_collection_model
from bim_engine.orchestration import SpecialistResult
from bim_engine.orchestrator import (
    PlanRound,
    build_evidence_snapshot,
    orchestrate,
    plan_follow_ups_v3,
    synthesize,
)
from bim_engine.specialist_planning import plan_specialist_work
from tests._pdf_fixture import blank_pdf, drawing_pdf, run_pdf_run

ID_A = "77031-TC-902-20000-1-00-A41"
ID_B = "77031-TC-902-20100-3-00-001"


class _Analysis:
    def __init__(self, *, equal_pairs=(), conflicts=()):
        self.equal_pairs = list(equal_pairs)
        self.conflicts = list(conflicts)


def _candidate(page_uid, element, *, fingerprint, value_a="7200", value_b="7500"):
    return {
        "kind": "candidate",
        "category": "dimension_conflict",
        "canonical_category": "dimension_conflict",
        "severity": "inquiry",
        "source_page_uid": page_uid,
        "target_page_uids": ["p-other"],
        "summary_is": f"{value_a} vs {value_b}",
        "fingerprint": fingerprint,
        "comparison": {
            "element_identifier": element,
            "property_name": "span_length",
            "direction": "horizontal",
            "source": {"page_uid": page_uid},
            "target": {"page_uid": "p-other"},
        },
    }


def _assessment(page_uid, element, *, materialize):
    return {
        "kind": "evidence_assessment",
        "candidate_page_uid": page_uid,
        "candidate_element": element,
        "candidate_property_name": "span_length",
        "candidate_direction": "horizontal",
        "candidate_target_page_uid": "p-other",
        "materialize": materialize,
    }


# ---------------------------------------------------------------------------
# Finding 1 — region de-dupe must not suppress a necessary inspection
# ---------------------------------------------------------------------------


def test_non_necessary_region_question_does_not_suppress_a_necessary_one(tmp_path):
    db, _cfg, run_id, mapping = run_pdf_run(
        tmp_path, {"blank.pdf": lambda p: blank_pdf(p)}
    )
    col = build_collection_model(db, run_id)
    uid = mapping["blank.pdf"]
    # A page-level question that is never a paid perception (projection
    # truncation) and one that is genuinely necessary (unreadable page). They are
    # the same page region; the necessary one must survive.
    truncation = {
        "question_id": "a-truncation", "statement": "s",
        "origin": "native_projection_truncated", "status": "open",
        "existing_evidence": [], "why_insufficient": "w",
        "resolution_requirement": "full projection", "missing_kind": "insufficient_evidence",
        "page_uid": uid, "subject_key": None,
    }
    necessary = {
        "question_id": "b-readability", "statement": "s",
        "origin": "native_evidence_incomplete", "status": "open",
        "existing_evidence": [], "why_insufficient": "w",
        "resolution_requirement": "a higher-resolution read", "missing_kind": "missing_evidence",
        "page_uid": uid, "subject_key": None,
    }
    proposals = plan_follow_ups_v3(db, col, [truncation, necessary])
    necessary_proposals = [p for p in proposals if p.necessary]
    assert len(necessary_proposals) == 1, (
        "the necessary inspection for the page region was suppressed by a "
        "non-necessary question: " + repr([(p.question_id, p.necessary, p.duplicate_of) for p in proposals])
    )
    assert necessary_proposals[0].region_key == proposals[0].region_key
    assert necessary_proposals[0].question_id == "b-readability"


# ---------------------------------------------------------------------------
# Finding 2 — subject-scoped admission / contradiction identity
# ---------------------------------------------------------------------------


def test_same_element_label_on_other_page_does_not_interfere(tmp_path):
    db, _cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda p: drawing_pdf(p, number=ID_A, dimensions=((297.0, "7200"),)),
            "b.pdf": lambda p: drawing_pdf(p, number=ID_B, dimensions=((297.0, "7500"),)),
        },
    )
    col = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col)
    # Two candidates share the element label "GRID A-B" but live on different
    # source pages; only the first was admitted by its own validation.
    results = [
        SpecialistResult(
            skill_id="dimension_consistency", skill_version="1.0.0", status="completed",
            candidates=(
                _candidate("page-1", "GRID A-B", fingerprint="fp-1"),
                _candidate("page-2", "GRID A-B", fingerprint="fp-2"),
            ),
        ),
        SpecialistResult(
            skill_id="evidence_finding_validation", skill_version="1.0.0", status="completed",
            observations=(
                _assessment("page-1", "GRID A-B", materialize=True),
                _assessment("page-2", "GRID A-B", materialize=False),
            ),
        ),
    ]
    report = synthesize(run_id, plan=plan, results=results, analysis=_Analysis())
    by_page = {c.payload.get("source_page_uid"): c for c in report.candidates}
    assert by_page["page-1"].evidence_class == "verified", (
        "an admitted candidate was demoted because an identical element label on "
        "another page was not admitted"
    )
    assert by_page["page-2"].evidence_class != "verified"
    unadmitted = [c for c in report.contradictions if c["kind"] == "unadmitted_candidate"]
    assert len(unadmitted) == 1
    assert unadmitted[0]["candidate_id"] == by_page["page-2"].candidate_id


# ---------------------------------------------------------------------------
# Finding 3 — breaker must use per-round (delta) progress
# ---------------------------------------------------------------------------


def test_breaker_detects_non_progressing_amplification_multi_round(tmp_path):
    # A run that yields both a concordant measurement (compatible_observations>0)
    # and several genuinely-unreadable pages (necessary inspections>0).
    pdfs = {
        "a.pdf": lambda p: drawing_pdf(p, number=ID_A, dimensions=((297.0, "7200"), (537.0, "5400"))),
        "b.pdf": lambda p: drawing_pdf(p, number=ID_B, dimensions=((297.0, "7500"), (537.0, "5400"))),
    }
    for i in range(3):
        pdfs[f"blank{i}.pdf"] = (lambda p: blank_pdf(p))
    db, _cfg, run_id, _mapping = run_pdf_run(tmp_path, pdfs, edges=(("a.pdf", "b.pdf"),))
    col = build_collection_model(db, run_id)
    snapshot = build_evidence_snapshot(db, run_id, collection=col)

    round0 = orchestrate(db, run_id, collection=col)
    assert round0.suspended is False
    assert round0.synthesis.compatible_observations  # the per-run cumulative count is > 0
    necessary0 = [f for f in round0.follow_up if f.necessary]
    assert len(necessary0) >= 3  # genuinely-unreadable pages are not suppressed

    # A prior round that requested (a strict subset of) nothing yet, and the same
    # evidence as this round: this round adds new *necessary* inspections while
    # resolving nothing and adding no new evidence.
    prior = PlanRound(round_index=0, necessary_question_ids=("prior-x",))
    now = orchestrate(
        db, run_id, collection=col, prior_rounds=(prior,),
        prior_evidence_keys=tuple(snapshot.index()),
    )
    assert now.suspended is True, (
        "a non-progressing amplifying multi-round plan was not suspended "
        "(circuit breaker fed a cumulative evidence count)"
    )
    assert now.circuit_breaker.triggered is True


def test_public_serializers_are_present_and_stable(tmp_path):
    """Exercise the artifact serializers (snapshot, round, telemetry) so the
    documented surface stays wired and its shape is frozen."""
    from bim_engine.orchestrator import build_evidence_snapshot

    db, _cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda p: drawing_pdf(p, number=ID_A, dimensions=((297.0, "7200"),)),
            "b.pdf": lambda p: drawing_pdf(p, number=ID_B, dimensions=((297.0, "7500"),)),
        },
        edges=(("a.pdf", "b.pdf"),),
    )
    col = build_collection_model(db, run_id)
    snapshot = build_evidence_snapshot(db, run_id, collection=col)
    snapshot_dict = snapshot.to_dict()
    assert snapshot_dict["snapshot_id"] == snapshot.fingerprint()
    assert snapshot_dict["evidence_keys"] == sorted(snapshot_dict["evidence_keys"])
    assert json.loads(json.dumps(snapshot_dict, sort_keys=True)) == snapshot_dict

    round_dict = PlanRound(0, necessary_question_ids=("q-a", "q-b")).to_dict()
    assert round_dict["necessary_question_ids"] == ["q-a", "q-b"]

    execution = orchestrate(db, run_id, collection=col)
    telemetry = execution.telemetry()
    assert {"mode", "max_workers", "wave_count", "duration_ms"} <= set(telemetry)
    assert "synthesis_fingerprint" in execution.content_dict()
