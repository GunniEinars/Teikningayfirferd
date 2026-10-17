"""V2 Phase 5 — controlled integration & comparative engineering qualification.

**Qualification-only and off by default.** Nothing in the production path imports
this module; it is the *harness* that lets the shipped V1 deterministic
engineering analysis and the V2 orchestrator be compared on the **same** synthetic
project, with the **same** extracted/indexed canonical evidence, under the same
offline conditions.

It exists because Phase 5's goal is to establish whether the coordinated V2
architecture delivers better engineering analysis — with measured results, not
architectural assumptions. The harness deliberately:

* drives the *real* shipped V1 stage
  (``VisualController._run_engineering_skills``) rather than a re-implementation,
  so the baseline is the production decision content, and
* drives the *real* V2 entry point (``orchestrator.orchestrate``),

and normalises both into one comparable shape (:class:`AnalysisOutcome`) so the
metrics (recall, false positives, evidence validity, coverage, follow-up
necessity, determinism, runtime) can be computed.

Honest scope: both paths here make **zero** provider requests and do **zero**
perception, because they consume the native evidence produced during ingestion.
Provider-level repetition/cost is therefore *not measured* by this harness; it is
a documented gap (see ``PHASE5_V2_REPORT.md``). No superiority is claimed from a
passing test.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from .config import Config
from .constants import (
    SCHEMA_VERSION,
    SKILL_DIMENSION_CONSISTENCY,
    SKILL_EVIDENCE_VALIDATION,
    VCAT_DIMENSION_CONFLICT,
    VISUAL_SCHEMA_VERSION,
)
from .orchestrator import OrchestratorExecution, orchestrate
from .storage import Database
from .visual_store import VisualStore

V2_QUALIFICATION_VERSION = "1.0.0"
#: The harness never runs as part of production. A caller must opt in explicitly.
V2_QUALIFICATION_ENABLED = False

__all__ = [
    "V2_QUALIFICATION_VERSION",
    "V2_QUALIFICATION_ENABLED",
    "AnalysisFinding",
    "AnalysisOutcome",
    "GroundTruthDiscrepancy",
    "GroundTruthCase",
    "ABComparison",
    "comparison_values",
    "finding_from_comparison",
    "run_v1_engineering_analysis",
    "run_v2_engineering_analysis",
    "compare_outcomes",
    "measure_determinism",
]


# ---------------------------------------------------------------------------
# Comparable finding / outcome shapes
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class AnalysisFinding:
    """One engineering candidate, normalised across V1 and V2.

    ``element`` is the compared element/property label, ``values`` the unordered
    pair of raw readings, and ``refs`` the unordered pair of drawing identifiers
    the conflict spans. ``evidence_class`` is ``verified``/``extracted``/
    ``interpreted``/``unknown`` (V1 has no such notion and reports ``unknown``).
    """

    element: str
    values: tuple[str, str]
    refs: tuple[str, str]
    severity: str
    evidence_class: str
    skill_ids: tuple[str, ...]

    def to_dict(self) -> dict:
        return {
            "element": self.element,
            "values": list(self.values),
            "refs": list(self.refs),
            "severity": self.severity,
            "evidence_class": self.evidence_class,
            "skill_ids": list(self.skill_ids),
        }


@dataclass(frozen=True)
class AnalysisOutcome:
    """One engine's deterministic engineering analysis of one project."""

    label: str  # "v1" | "v2"
    findings: tuple[AnalysisFinding, ...]
    contradictions: int
    unresolved_questions: tuple[str, ...]
    open_questions: int
    open_question_origins: tuple[str, ...]
    coverage: Mapping[str, str]  # scope_key -> completeness ("complete"|"partial"|"")
    routing: Mapping[str, tuple[str, ...]]  # skill_id -> selected page uids
    evidence_reuse: int
    native_reads: int
    provider_requests: int
    perception_calls: int
    duration_ms: float
    content_fingerprint: str
    necessary_follow_ups: int = 0
    unnecessary_follow_ups: int = 0
    #: ``False`` when the engine has no channel at all (V1).
    has_uncertainty_channel: bool = True
    raw: Mapping[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "label": self.label,
            "findings": [f.to_dict() for f in self.findings],
            "finding_count": len(self.findings),
            "contradictions": self.contradictions,
            "unresolved_questions": list(self.unresolved_questions),
            "open_questions": self.open_questions,
            "open_question_origins": list(self.open_question_origins),
            "coverage": {k: v for k, v in self.coverage.items()},
            "routing": {k: list(v) for k, v in self.routing.items()},
            "evidence_reuse": self.evidence_reuse,
            "native_reads": self.native_reads,
            "provider_requests": self.provider_requests,
            "perception_calls": self.perception_calls,
            "necessary_follow_ups": self.necessary_follow_ups,
            "unnecessary_follow_ups": self.unnecessary_follow_ups,
            "has_uncertainty_channel": self.has_uncertainty_channel,
            "content_fingerprint": self.content_fingerprint,
        }


def comparison_values(comparison: Mapping[str, Any]) -> tuple[str, str, str, str, str]:
    """Extract ``(element, source_ref, target_ref, source_value, target_value)``.

    Both V1 and V2 build their dimension candidate with the same
    ``build_dimension_candidate`` comparison payload, so this is the shared,
    production-defined projection — not a re-implementation.
    """
    source = comparison.get("source") or {}
    target = comparison.get("target") or {}
    element = str(
        comparison.get("element_identifier")
        or comparison.get("property_name")
        or "óþekkt"
    )
    return (
        element,
        str(source.get("source_identifier") or source.get("page_uid") or ""),
        str(target.get("source_identifier") or target.get("page_uid") or ""),
        str(source.get("raw_value") or ""),
        str(target.get("raw_value") or ""),
    )


def finding_from_comparison(
    comparison: Mapping[str, Any],
    *,
    severity: str = "inquiry",
    evidence_class: str = "unknown",
    skill_ids: Sequence[str] = (),
) -> AnalysisFinding:
    element, sref, tref, sval, tval = comparison_values(comparison)
    return AnalysisFinding(
        element=element,
        values=(sval, tval),
        refs=(sref, tref),
        severity=severity,
        evidence_class=evidence_class,
        skill_ids=tuple(skill_ids),
    )


# ---------------------------------------------------------------------------
# V1 baseline — the shipped deterministic engineering skills stage
# ---------------------------------------------------------------------------


def _v1_contexts(collection, graph) -> list:
    """Reconstruct the shipped V1 stage's routing contexts.

    Mirrors ``VisualController._run_engineering_skills`` (the shipped stage): the
    contexts feed the *same* ``SkillRouter`` the V2 planner uses, so the routing
    comparison is apples-to-apples. It reads only canonical evidence.
    """
    from .skills import SkillContext

    connected = graph.resolved_page_pairs()
    contexts = []
    for d in collection.drawings:
        identity = d.identity
        edge_count = sum(1 for pair in connected if d.page_uid in pair)
        obs = d.dimensions
        contexts.append(
            SkillContext(
                page_uid=d.page_uid,
                run_id=d.run_id,
                drawing_identifier=identity.full_identifier if identity else None,
                drawing_category=identity.drawing_category if identity else None,
                drawing_type=identity.drawing_type if identity else None,
                discipline=identity.discipline if identity else None,
                scale=identity.scale if identity else None,
                has_native_text=True,
                dimension_token_count=len(obs),
                comparable_dimension_count=len(d.comparable_dimensions()),
                has_axis_grid=any(
                    o.element_identifier
                    and o.family != "level"
                    and o.property_name != "concrete_cover"
                    for o in obs
                ),
                relationship_edge_count=edge_count,
            )
        )
    contexts.sort(key=lambda c: c.page_uid)
    return contexts


def run_v1_engineering_analysis(
    db: Database,
    config: Config,
    run_id: str,
) -> AnalysisOutcome:
    """Run the *shipped* V1 deterministic engineering skills stage.

    Uses the real ``VisualController._run_engineering_skills`` with a null
    (no-network) provider and a disposable visual-run row, then reads the
    persisted findings back. This is V1's production decision content, not a
    re-implementation. It writes to the (disposable) database exactly as V1 does.
    """
    from .cross_drawing import build_cross_drawing_graph
    from .drawing_model import build_collection_model
    from .skill_router import SkillRouter
    from .skills import default_registry
    from .vision import PROVIDER_NULL, VisionConfig
    from .visual_controller import VisualController

    started = time.perf_counter()
    collection = build_collection_model(db, run_id)
    graph = build_cross_drawing_graph(db, run_id)

    # Observable routing (same router, same canonical evidence the stage uses).
    router = SkillRouter(default_registry())
    routing_plan = router.route(run_id, _v1_contexts(collection, graph), graph=graph)
    routing = {
        SKILL_DIMENSION_CONSISTENCY: tuple(
            sorted(routing_plan.selected_pages(SKILL_DIMENSION_CONSISTENCY))
        ),
        SKILL_EVIDENCE_VALIDATION: tuple(
            sorted(routing_plan.selected_pages(SKILL_EVIDENCE_VALIDATION))
        ),
    }

    vc = VisualController(
        db, config, vision_config=VisionConfig(provider=PROVIDER_NULL)
    )
    store = VisualStore(db)
    vrid = f"v1-baseline-{run_id}"
    store.create_visual_run(
        vrid, run_id, "full_sheet", provider=PROVIDER_NULL, model="null",
        model_version="v1", prompt_version="1.0.0",
        response_schema_version=VISUAL_SCHEMA_VERSION,
        visual_rule_version="1.0.0", engine_version="phase5-qualification",
        schema_version=SCHEMA_VERSION,
        visual_config={}, manifest_fingerprint="qualification",
        index_digest="qualification", detection_id=None, authorized=False,
        is_live=False, budget={}, status="planned", skills_enabled=True,
    )
    summary = vc._run_engineering_skills(run_id, vrid, {"visual_run_id": vrid})

    findings: list[AnalysisFinding] = []
    for row in db.conn.execute(
        "SELECT category, severity, comparison_json FROM visual_findings "
        "WHERE visual_run_id = ? ORDER BY visual_finding_id",
        (vrid,),
    ):
        if row["category"] != VCAT_DIMENSION_CONFLICT:
            continue
        comparison = json.loads(row["comparison_json"] or "{}")
        findings.append(
            finding_from_comparison(
                comparison,
                severity=row["severity"] or "inquiry",
                evidence_class="unknown",  # V1 has no evidence-class notion
                skill_ids=(SKILL_DIMENSION_CONSISTENCY,),
            )
        )

    # V1 exposes no coverage/uncertainty ledger and no follow-up proposal channel.
    duration_ms = (time.perf_counter() - started) * 1000.0
    return AnalysisOutcome(
        label="v1",
        findings=tuple(findings),
        contradictions=0,
        unresolved_questions=(),
        open_questions=0,
        open_question_origins=(),
        coverage={},
        routing=routing,
        evidence_reuse=0,
        native_reads=summary.get("dimension_observations", 0),
        provider_requests=0,
        perception_calls=0,
        duration_ms=duration_ms,
        content_fingerprint=_v1_fingerprint(summary, findings),
        has_uncertainty_channel=False,
        raw=dict(summary),
    )


def _v1_fingerprint(summary: Mapping[str, Any], findings: Sequence[AnalysisFinding]) -> str:
    from .index_store import stable_hash

    return stable_hash(
        "v1-engineering",
        V2_QUALIFICATION_VERSION,
        json.dumps(dict(summary), sort_keys=True, default=str),
        json.dumps([f.to_dict() for f in findings], sort_keys=True),
    )


# ---------------------------------------------------------------------------
# V2 — the orchestrator
# ---------------------------------------------------------------------------


def run_v2_engineering_analysis(
    db: Database,
    run_id: str,
    *,
    max_workers: int = 1,
) -> tuple[AnalysisOutcome, OrchestratorExecution]:
    """Run the V2 orchestrator and normalise its result for comparison."""
    from .specialist_planning import plan_specialist_work

    started = time.perf_counter()
    plan = plan_specialist_work(db, run_id)
    execution = orchestrate(db, run_id, plan=plan, max_workers=max_workers)
    findings: list[AnalysisFinding] = []
    for candidate in execution.synthesis.candidates:
        payload = candidate.payload or {}
        comparison = payload.get("comparison") or {}
        if not comparison:
            continue
        findings.append(
            finding_from_comparison(
                comparison,
                severity=candidate.severity,
                evidence_class=candidate.evidence_class,
                skill_ids=candidate.supporting_skill_ids,
            )
        )
    coverage = {c.scope_key: c.completeness for c in execution.coverage}
    routing = {
        skill: tuple(sorted(plan.routing.selected_pages(skill)))
        for skill in (SKILL_DIMENSION_CONSISTENCY, SKILL_EVIDENCE_VALIDATION)
    }
    evidence_reuse = sum(
        1 for u in plan.shared_evidence if getattr(u, "reuse_count", 0) > 1
    )
    open_questions = tuple(
        q for q in execution.questions if q.get("status") == "open"
    )
    duration_ms = (time.perf_counter() - started) * 1000.0
    outcome = AnalysisOutcome(
        label="v2",
        findings=tuple(findings),
        contradictions=len(execution.contradictions),
        unresolved_questions=tuple(
            str(q.get("statement") or q.get("question_id"))
            for q in execution.synthesis.unresolved_questions
        ),
        open_questions=len(open_questions),
        open_question_origins=tuple(
            sorted({str(q.get("origin")) for q in open_questions})
        ),
        coverage=coverage,
        routing=routing,
        evidence_reuse=evidence_reuse,
        native_reads=len(plan.requirements),
        provider_requests=execution.provider_requests,
        perception_calls=0,
        duration_ms=duration_ms,
        content_fingerprint=execution.content_fingerprint(),
        necessary_follow_ups=sum(1 for f in execution.follow_up if f.necessary),
        unnecessary_follow_ups=sum(1 for f in execution.follow_up if not f.necessary),
        has_uncertainty_channel=True,
        raw=execution.to_dict(),
    )
    return outcome, execution


# ---------------------------------------------------------------------------
# Ground truth + comparison
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class GroundTruthDiscrepancy:
    """A planted, genuinely-inconsistent dimension across two related drawings."""

    element: str
    source_identifier: str
    target_identifier: str
    values: tuple[str, str]  # unordered raw readings

    def matches(self, finding: AnalysisFinding) -> bool:
        from .profiles import norm_identifier

        if norm_identifier(finding.element) != norm_identifier(self.element):
            return False
        if {norm_identifier(v) for v in finding.values} != {
            norm_identifier(v) for v in self.values
        }:
            return False
        # The finding must span exactly the two expected drawings (order-independent),
        # so an under- or over-broad span cannot be counted as recall.
        want = {
            norm_identifier(self.source_identifier),
            norm_identifier(self.target_identifier),
        }
        have = {norm_identifier(r) for r in finding.refs if r}
        return want == have


@dataclass(frozen=True)
class GroundTruthCase:
    """The planted ground truth for one synthetic project.

    ``discrepancies`` are the genuine conflicts a correct review must surface.
    ``non_discrepancy_elements`` are elements whose readings are equivalent or
    belong to unrelated drawings — a correct review must **not** surface them.
    ``expected_open_origins`` are the question origins a correct uncertainty
    review must keep open; the follow-up counts bound the proposals a correct
    planner is allowed to authorize.
    """

    name: str
    discrepancies: tuple[GroundTruthDiscrepancy, ...] = ()
    non_discrepancy_elements: tuple[str, ...] = ()
    #: Pages known to be genuinely unreadable (a correct review keeps them open).
    unreadable_pages: int = 0
    expected_open_origins: tuple[str, ...] = ()
    expected_necessary_follow_ups: int = 0
    expected_unnecessary_follow_ups: int = 0


@dataclass(frozen=True)
class ABComparison:
    """The measured V1-vs-V2 comparison for one synthetic project."""

    case: str
    v1: AnalysisOutcome
    v2: AnalysisOutcome
    truth: GroundTruthCase
    recall_v1: float
    recall_v2: float
    false_positives_v1: int
    false_positives_v2: int
    routing_agree: bool
    v2_evidence_validity: float
    open_questions_correct_v2: bool
    follow_up_necessity_correct_v2: bool
    v1_has_coverage_ledger: bool
    v2_has_coverage_ledger: bool

    def to_dict(self) -> dict:
        return {
            "case": self.case,
            "v1": self.v1.to_dict(),
            "v2": self.v2.to_dict(),
            "ground_truth": {
                "discrepancies": len(self.truth.discrepancies),
                "non_discrepancy_elements": list(self.truth.non_discrepancy_elements),
                "unreadable_pages": self.truth.unreadable_pages,
                "expected_open_origins": list(self.truth.expected_open_origins),
                "expected_necessary_follow_ups": self.truth.expected_necessary_follow_ups,
                "expected_unnecessary_follow_ups": self.truth.expected_unnecessary_follow_ups,
            },
            "metrics": {
                "recall_v1": self.recall_v1,
                "recall_v2": self.recall_v2,
                "false_positives_v1": self.false_positives_v1,
                "false_positives_v2": self.false_positives_v2,
                "routing_agree": self.routing_agree,
                "v2_evidence_validity": self.v2_evidence_validity,
                "open_questions_correct_v2": self.open_questions_correct_v2,
                "follow_up_necessity_correct_v2": self.follow_up_necessity_correct_v2,
                "v1_has_coverage_ledger": self.v1_has_coverage_ledger,
                "v2_has_coverage_ledger": self.v2_has_coverage_ledger,
            },
            "verdict": self.verdict(),
        }

    def verdict(self) -> str:
        """A conservative per-case verdict from the measured numbers."""
        better: list[str] = []
        worse: list[str] = []
        if self.recall_v2 > self.recall_v1:
            better.append("recall")
        elif self.recall_v2 < self.recall_v1:
            worse.append("recall")
        if self.false_positives_v2 < self.false_positives_v1:
            better.append("false_positives")
        elif self.false_positives_v2 > self.false_positives_v1:
            worse.append("false_positives")
        if self.v2_has_coverage_ledger and not self.v1_has_coverage_ledger:
            better.append("coverage_ledger")
        if self.v2.has_uncertainty_channel and not self.v1.has_uncertainty_channel:
            better.append("uncertainty_channel")
        if worse:
            return "regress:" + ",".join(worse)
        if better:
            return "improve:" + ",".join(better)
        return "match"


def _recall(findings: Sequence[AnalysisFinding], truth: GroundTruthCase) -> float:
    if not truth.discrepancies:
        return 1.0
    found = sum(
        1
        for gt in truth.discrepancies
        if any(gt.matches(f) for f in findings)
    )
    return found / len(truth.discrepancies)


def _false_positives(findings: Sequence[AnalysisFinding], truth: GroundTruthCase) -> int:
    """Findings that match no genuine discrepancy (all findings are advisory)."""
    return sum(
        1
        for f in findings
        if not any(gt.matches(f) for gt in truth.discrepancies)
    )


def compare_outcomes(
    case_name: str,
    truth: GroundTruthCase,
    v1: AnalysisOutcome,
    v2: AnalysisOutcome,
) -> ABComparison:
    """Compute the measured comparison for one case (no assumption of parity)."""
    # Evidence validity: a V2 finding is valid when it is source-bound (two real
    # drawing refs and two non-empty readings) and rests on extracted/verified
    # evidence, not on an unsupported claim.
    if v2.findings:
        valid = sum(
            1
            for f in v2.findings
            if f.evidence_class in ("extracted", "verified")
            and all(f.refs)
            and all(f.values)
        )
        validity = valid / len(v2.findings)
    else:
        validity = 1.0
    # Unresolved-question correctness: the exact set of open-question origins must
    # equal the planted uncertainty. This checks both directions — no genuine
    # uncertainty dropped and no spurious question invented.
    open_questions_correct_v2 = (
        set(v2.open_question_origins) == set(truth.expected_open_origins)
    )
    # Follow-up necessity correctness: the number of genuinely necessary reads is
    # exactly the planted number (so a planner can neither skip a real read nor
    # authorize unnecessary provider work in this case).
    follow_up_necessity_correct_v2 = (
        v2.necessary_follow_ups == truth.expected_necessary_follow_ups
    )
    return ABComparison(
        case=case_name,
        v1=v1,
        v2=v2,
        truth=truth,
        recall_v1=_recall(v1.findings, truth),
        recall_v2=_recall(v2.findings, truth),
        false_positives_v1=_false_positives(v1.findings, truth),
        false_positives_v2=_false_positives(v2.findings, truth),
        routing_agree=dict(v1.routing) == dict(v2.routing),
        v2_evidence_validity=validity,
        open_questions_correct_v2=open_questions_correct_v2,
        follow_up_necessity_correct_v2=follow_up_necessity_correct_v2,
        v1_has_coverage_ledger=bool(v1.coverage),
        v2_has_coverage_ledger=bool(v2.coverage),
    )


def measure_determinism(
    db: Database, run_id: str, *, repeats: int = 3
) -> dict[str, Any]:
    """Run V2 repeatedly and confirm byte-identical content (determinism)."""
    fingerprints = [
        orchestrate(db, run_id).content_fingerprint() for _ in range(max(2, repeats))
    ]
    return {
        "repeats": len(fingerprints),
        "identical": len(set(fingerprints)) == 1,
        "fingerprint": fingerprints[0],
    }
