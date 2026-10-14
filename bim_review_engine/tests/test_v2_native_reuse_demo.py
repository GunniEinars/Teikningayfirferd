"""V2 Phase 2 — meaningful engineering evidence reuse over real synthetic PDFs.

Uses *real* synthetic drawing PDFs (not hand-seeded rows) driven through the
production extract → index → deterministic-skill path, and proves the Phase 2
requirements:

1. native extraction supplies canonical evidence;
2. that evidence is available to more than one specialist requirement;
3. the existing Engineering Skills consume it without redundant perception;
4. source identity/revision changes invalidate unsafe reuse;
5. independent claims require appropriate evidence bindings;
6. contradictory measurements remain detectable;
7. equivalent measurements do not produce false inconsistencies;
8. ambiguous or absent evidence remains explicitly unresolved.

**Structural reuse vs. actual model avoidance.** The provider used here raises on
any call, so the demonstration proves a *real* avoidance of a model request for
the deterministic path (not merely that a plan mentions shared evidence). What is
*not* claimed here: any measured change to live engineering recall, runtime or
cost on the real collection.
"""

from __future__ import annotations

import json
from dataclasses import replace

from bim_engine.config import Config
from bim_engine.constants import (
    EVID_VERIFIED_FACT,
    SKILL_DIMENSION_CONSISTENCY,
    SKILL_EVIDENCE_VALIDATION,
    VCAT_DIMENSION_CONFLICT,
)
from bim_engine.cross_drawing import build_cross_drawing_graph
from bim_engine.drawing_model import build_collection_model
from bim_engine.evidence_envelope import (
    EVK_NATIVE_DIMENSION,
    EVK_VECTOR_GEOMETRY,
    ProducerIdentity,
    reuse_decision,
)
from bim_engine.index_store import stable_hash
from bim_engine.orchestration import (
    SCOPE_PAGE,
    AnalysisRequirement,
    resolve_requirements,
    shared_evidence_use,
)
from bim_engine.semantic_corroboration import verify_collection
from bim_engine.skill_router import SkillRouter
from bim_engine.skills import SkillContext, default_registry
from bim_engine.vision import NullVisionProvider
from bim_engine.visual_controller import VisualController
from tests._pdf_fixture import drawing_pdf, run_pdf_run

ID_A = "77031-TC-902-20000-1-00-A41"
ID_B = "77031-TC-902-20100-3-00-001"
ID_ABSENT = "77031-TC-902-20200-3-20-001"


class _CountingExplodingProvider(NullVisionProvider):
    """Every provider call is a failure: the deterministic path must be offline."""

    name = "counting_exploding_fixture"

    def __init__(self):
        super().__init__()
        self.calls = 0

    def analyze(self, *args, **kwargs):  # pragma: no cover - must never run
        self.calls += 1
        raise AssertionError("provider must not be called for deterministic reuse")


def _fixture(tmp_path):
    pdfs = {
        "a.pdf": lambda p: drawing_pdf(
            p, number=ID_A, dimensions=((297.0, "7200"), (537.0, "5400")),
            callouts=({"target": ID_ABSENT, "marker_label": "A13", "glyph": "SECT",
                       "x": 300.0, "y": 560.0},),
        ),
        "b.pdf": lambda p: drawing_pdf(
            p, number=ID_B, dimensions=((297.0, "7500"), (537.0, "5400")),
        ),
    }
    return run_pdf_run(tmp_path, pdfs, edges=(("a.pdf", "b.pdf"),))


def _contexts(model):
    out = []
    for d in model.drawings:
        out.append(
            SkillContext(
                page_uid=d.page_uid, run_id=d.run_id,
                drawing_identifier=d.identity.full_identifier if d.identity else None,
                drawing_category=d.identity.drawing_category if d.identity else None,
                scale=d.identity.scale if d.identity else None,
                has_native_text=bool(d.native_text),
                dimension_token_count=len(d.dimensions),
                comparable_dimension_count=len(d.comparable_dimensions()),
                has_axis_grid=any(x.element_identifier for x in d.dimensions),
                relationship_edge_count=len(d.relationships),
                observation_types=tuple(sorted({o.observation_type for o in d.observations})),
            )
        )
    return out


def test_native_pdf_evidence_reuse_demonstration(tmp_path):
    db, cfg, run_id, mapping = _fixture(tmp_path)
    page_a = mapping["a.pdf"]
    page_b = mapping["b.pdf"]

    # (0) Run the deterministic Engineering Skills pass offline; the provider is a
    # hard failure if touched, so a pass proves a real model request was avoided.
    provider = _CountingExplodingProvider()
    controller = VisualController(db, cfg, provider=provider)
    vrid, _tasks, _est = controller.plan(run_id, phase="discovery", skills_enabled=True)
    controller.run(run_id, visual_run_id=vrid, limit=0, dry_run=True, skills_enabled=True)
    assert provider.calls == 0

    # (1) Native extraction supplied canonical evidence.
    collection = build_collection_model(db, run_id)
    index = collection.evidence_index()
    dims_a = [
        e for e in index.values()
        if e.evidence_kind == EVK_NATIVE_DIMENSION and e.page_uid == page_a
    ]
    assert {e.claim["raw_value"] for e in dims_a} == {"7200", "5400"}
    for e in dims_a:
        assert e.producer.kind == "deterministic"
        assert e.source_refs and e.corroboration_proofs
        assert e.evidence_level == EVID_VERIFIED_FACT

    # (3) The existing Skills consumed the canonical evidence: each routed page's
    # persisted observations are exactly its canonical native dimensions, with no
    # extra perception.
    observed = {
        r["text_seen"]
        for r in db.conn.execute(
            "SELECT text_seen FROM visual_observations WHERE visual_run_id = ?", (vrid,)
        )
    }
    assert observed == {"7200", "7500", "5400"}
    assert sum(1 for _ in db.conn.execute(
        "SELECT 1 FROM visual_observations WHERE visual_run_id = ?", (vrid,)
    )) == 4

    # The real SkillRouter selects both shipped skills for the shared page.
    graph = build_cross_drawing_graph(db, run_id)
    plan = SkillRouter(default_registry()).route(run_id, _contexts(collection), graph=graph)
    selected = {d.skill_id for d in plan.selected if d.page_uid == page_a}
    assert {SKILL_DIMENSION_CONSISTENCY, SKILL_EVIDENCE_VALIDATION} <= selected

    # (2)+(5) Two independent requirements share the same evidence kind; a
    # requirement for a deferred kind is unsatisfied (missing evidence = new work).
    requirements = (
        AnalysisRequirement(
            requirement_id=stable_hash("req", run_id, page_a, "dimension_conflict"),
            question="do the related sheets agree on the A-B span length?",
            scope=SCOPE_PAGE, skill_id=SKILL_DIMENSION_CONSISTENCY, skill_version="1.0.0",
            page_uid=page_a, required_evidence_kinds=(EVK_NATIVE_DIMENSION,),
        ),
        AnalysisRequirement(
            requirement_id=stable_hash("req", run_id, page_a, "evidence_validation"),
            question="is the conflicting dimension claim evidentially supported?",
            scope=SCOPE_PAGE, skill_id=SKILL_EVIDENCE_VALIDATION, skill_version="1.0.0",
            page_uid=page_a, required_evidence_kinds=(EVK_NATIVE_DIMENSION,),
        ),
        AnalysisRequirement(
            requirement_id=stable_hash("req", run_id, page_a, "geometry"),
            question="does the vector geometry contain the span?",
            scope=SCOPE_PAGE, page_uid=page_a,
            required_evidence_kinds=(EVK_VECTOR_GEOMETRY,),
        ),
    )
    availability = resolve_requirements(requirements, index, known_envelopes=index)
    satisfied = [a for a in availability if a.satisfied]
    assert len(satisfied) == 2
    geom_req_id = stable_hash("req", run_id, page_a, "geometry")
    geom = next(a for a in availability if a.requirement_id == geom_req_id)
    # The deferred evidence kind is genuinely absent: explicit missing evidence.
    assert geom.satisfied is False and EVK_VECTOR_GEOMETRY in geom.missing_kinds

    shared = shared_evidence_use(requirements, availability)
    assert shared and all(s.avoids_duplicate_perception for s in shared)

    obs_before = sum(1 for _ in db.conn.execute(
        "SELECT 1 FROM visual_observations WHERE visual_run_id = ?", (vrid,)))
    # Resolving the second consumer again creates no new perception.
    resolve_requirements(requirements, index, known_envelopes=index)
    obs_after = sum(1 for _ in db.conn.execute(
        "SELECT 1 FROM visual_observations WHERE visual_run_id = ?", (vrid,)))
    assert obs_after == obs_before == 4

    # (6)+(7) Contradictory measurements are detectable; equivalents are equal.
    skill_detail = json.loads(
        db.conn.execute(
            "SELECT detail_json FROM visual_skill_runs WHERE visual_run_id = ? "
            "AND skill_id = ?", (vrid, SKILL_DIMENSION_CONSISTENCY),
        ).fetchone()["detail_json"]
    )
    assert skill_detail["conflicts"] == 1
    assert skill_detail["equal_pairs"] >= 1
    assert skill_detail["incomparable"] == 0
    conflicts = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_findings WHERE visual_run_id = ? AND category = ?",
        (vrid, VCAT_DIMENSION_CONFLICT),
    ).fetchone()["n"]
    assert conflicts == 1
    # The 5400/5400 pair did NOT become a conflict (no false inconsistency).
    finding = db.conn.execute(
        "SELECT comparison_json FROM visual_findings WHERE visual_run_id = ? AND category = ?",
        (vrid, VCAT_DIMENSION_CONFLICT),
    ).fetchone()
    claim = json.loads(finding["comparison_json"])
    assert {claim["source"]["raw_value"], claim["target"]["raw_value"]} == {"7200", "7500"}

    # (4) A changed source revision or producer generation invalidates reuse.
    env = dims_a[0]
    other_revision = replace(env, source_file_sha256="sha-other-revision")
    assert other_revision.identity_key != env.identity_key
    assert not reuse_decision(env, other_revision).reusable
    regenerated = replace(
        env, producer=ProducerIdentity(kind="deterministic", prompt_version="next")
    )
    d = reuse_decision(env, regenerated)
    assert not d.reusable and d.identity_match and not d.generation_match

    # (8) Absent evidence stays explicitly unresolved: an unresolved reference is
    # an open question and is never semantically verified.
    open_q = [
        q for q in collection.questions
        if q.origin == "reference_resolution" and q.page_uid == page_a
    ]
    assert open_q and open_q[0].status == "open"
    assert open_q[0].missing_kind == "missing_evidence"

    idx = verify_collection(db, collection)
    absent_ref = [
        e.identity_key for e in collection.envelope_list()
        if e.evidence_kind == "drawing_reference"
        and e.page_uid == page_a
        and e.claim.get("raw_identifier") == ID_ABSENT
    ]
    assert absent_ref
    assert idx.get(absent_ref[0]).verified is False
    # Every promoted verified_fact on the fixture is semantically corroborated.
    for e in collection.envelope_list():
        if e.evidence_level == EVID_VERIFIED_FACT:
            assert idx.get(e.identity_key).verified, e.evidence_kind
