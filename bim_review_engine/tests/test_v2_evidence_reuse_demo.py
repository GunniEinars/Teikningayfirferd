"""V2 foundation — synthetic end-to-end evidence-reuse demonstration.

This is the acceptance demonstration required by the Phase 1 brief §4. It uses
the *existing* authorised synthetic fixtures and the *production* persistence
path (no real drawings, no provider call, an isolated temp database) to show:

1. the same canonical evidence is available to more than one specialist Skill;
2. two different analysis requirements reference that evidence;
3. the canonical evidence identity is stable;
4. no duplicate visual interpretation is required for the second specialist;
5. source, uncertainty, validation and version provenance remain intact;
6. a changed source fingerprint / evidence version invalidates unsafe reuse;
7. unsupported or incomplete evidence yields an explicit unresolved result,
   never fabricated certainty.

The provider is a raising stub: the demonstration must make **zero** provider
calls.
"""

from __future__ import annotations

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
    PRODUCER_MODEL,
    QUESTION_OPEN,
    EvidenceEnvelope,
    ProducerIdentity,
    authority_violations,
    materialize_allowed,
    reuse_decision,
)
from bim_engine.index_store import stable_hash
from bim_engine.orchestration import (
    SCOPE_PAGE,
    AnalysisRequirement,
    assemble_plan,
    decide_follow_up,
    resolve_requirements,
    shared_evidence_use,
)
from bim_engine.skill_router import SkillRouter
from bim_engine.skills import SkillContext, default_registry
from bim_engine.storage import Database
from bim_engine.vision import NullVisionProvider
from bim_engine.visual_controller import VisualController
from tests._seed import callout_spans, seed_run, span, title_block_spans

W, H = 1191.0, 842.0


class _ExplodingProvider(NullVisionProvider):
    """Any provider call is a test failure: this demonstration is offline."""

    name = "exploding_fixture"

    def analyze(self, *args, **kwargs):  # pragma: no cover - must never run
        raise AssertionError("provider must not be called during the V2 foundation demo")


def _axes_spans() -> list[dict]:
    s = []
    for label, x in (("A", 176.0), ("B", 416.0), ("C", 656.0)):
        s.append(span(label, x, 84.0, x + 8.0, 99.0, 11.0))
    for label, y in (("1", 150.0), ("2", 350.0), ("3", 550.0)):
        s.append(span(label, 58.0, y, 64.0, y + 15.0, 11.0))
    return s


def _dim_span(value: str, cx: float) -> dict:
    w = max(20.0, len(value) * 4.5)
    return span(value, cx - w / 2, 681.0, cx + w / 2, 697.0, 12.0, block_no=3, line_no=0, span_no=0)


def _seed(tmp_path):
    """Two related sheets with a genuine native dimension conflict.

    Drives the production path: synthetic spans -> run -> index identities ->
    relationship edge -> dimension skill pass. No model is involved.
    """
    db = Database(tmp_path / "data" / "b.sqlite3")
    db.init_schema()
    pages = [
        {"rel_path": "a.pdf", "width": W, "height": H,
         "spans": _axes_spans() + [_dim_span("7200", 297.0), _dim_span("5400", 537.0)]},
        {"rel_path": "b.pdf", "width": W, "height": H,
         "spans": _axes_spans() + [_dim_span("7500", 297.0), _dim_span("5400", 537.0)]},
    ]
    run_id, mapping = seed_run(db, pages, run_id="run-v2-demo", source_root=str(tmp_path / "src"))
    for rel, puid in mapping.items():
        db.conn.execute(
            "INSERT INTO drawing_identities (run_id, page_uid, identity_key, full_identifier, "
            "normalized_identifier, identifier_source, agreement, drawing_category, scale, "
            "confidence, method, rule_version, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (run_id, puid, rel, rel, rel, "test", "agreement", "Grunnmynd", "1:50",
             0.9, "test", "2.0.1", "2026-01-01T00:00:00+00:00"),
        )
    nodes = {}
    for rel, puid in mapping.items():
        cur = db.conn.execute(
            "INSERT INTO relationship_nodes (run_id, node_type, node_key, page_uid, label) "
            "VALUES (?,?,?,?,?)", (run_id, "page", rel, puid, rel),
        )
        nodes[rel] = int(cur.lastrowid)
    db.conn.execute(
        "INSERT INTO relationship_edges (run_id, edge_type, src_node_id, dst_node_id, "
        "basis, confidence, edge_key) VALUES (?,?,?,?,?,?,?)",
        (run_id, "drawing_mentions_drawing", nodes["a.pdf"], nodes["b.pdf"], "direct", 0.9, "e-ab"),
    )
    cfg = Config(data_dir=tmp_path / "data", source_root=tmp_path / "src")
    return db, cfg, run_id, mapping


def _run_dimension_pass(db, cfg, run_id):
    """Run the deterministic Engineering Skills stage offline (no provider)."""
    controller = VisualController(db, cfg, provider=_ExplodingProvider())
    vrid, _tasks, _est = controller.plan(run_id, phase="discovery", skills_enabled=True)
    controller.run(run_id, visual_run_id=vrid, limit=0, dry_run=True, skills_enabled=True)
    return controller, vrid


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


def test_evidence_reuse_demonstration(tmp_path):
    db, cfg, run_id, mapping = _seed(tmp_path)
    controller, vrid = _run_dimension_pass(db, cfg, run_id)
    page_a = mapping["a.pdf"]

    # (0) The deterministic skill produced a candidate with zero provider calls.
    conflicts = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_findings WHERE visual_run_id = ? AND category = ?",
        (vrid, VCAT_DIMENSION_CONFLICT),
    ).fetchone()["n"]
    assert conflicts == 1
    obs_before = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_observations WHERE visual_run_id = ?", (vrid,)
    ).fetchone()["n"]
    assert obs_before >= 4  # 2 pages x 2 native dimensions

    # (1) Canonical model + shared evidence index.
    collection = build_collection_model(db, run_id)
    index = collection.evidence_index()
    dim_envs_page_a = [
        e for e in index.values()
        if e.evidence_kind == EVK_NATIVE_DIMENSION and e.page_uid == page_a
    ]
    assert dim_envs_page_a

    # (2) The real SkillRouter selects both shipped skills for the same page.
    graph = build_cross_drawing_graph(db, run_id)
    plan = SkillRouter(default_registry()).route(run_id, _contexts(collection), graph=graph)
    selected = {d.skill_id for d in plan.selected if d.page_uid == page_a}
    assert {SKILL_DIMENSION_CONSISTENCY, SKILL_EVIDENCE_VALIDATION} <= selected

    # (3) Two independent analysis requirements reference the same evidence kind.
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
    )
    availability = resolve_requirements(requirements, index, known_envelopes=index)
    assert all(a.satisfied for a in availability)

    # (1)+(4) Shared evidence: the same canonical identity, two consumers, one
    # reuse, no second perception.
    shared = shared_evidence_use(requirements, availability)
    assert len(shared) == 1
    assert shared[0].reuse_count == 1
    assert shared[0].avoids_duplicate_perception is True
    for av in availability:
        for match in av.matched:
            assert match.reuse.reusable is True
    obs_after = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_observations WHERE visual_run_id = ?", (vrid,)
    ).fetchone()["n"]
    assert obs_after == obs_before  # resolving the 2nd consumer created no work

    # (4b) A stale consumer (different generation of the same identity) must NOT
    # be allowed to claim reuse: the reuse claim above is only meaningful because
    # this control fails closed.
    stale_prior = replace(
        index[shared[0].identity_key],
        producer=ProducerIdentity(kind="deterministic", prompt_version="old"),
    )
    stale_avail = resolve_requirements(
        requirements, index,
        known_envelopes={shared[0].identity_key: stale_prior},
    )
    assert all(not a.satisfied for a in stale_avail)
    assert shared_evidence_use(requirements, stale_avail) == ()

    # (5) Provenance intact for the shared evidence.
    env = index[shared[0].identity_key]
    assert env.producer.kind == "deterministic"
    assert env.source_refs and env.corroboration_proofs
    assert env.identity_key and env.generation_key and env.input_hash
    assert materialize_allowed(env)

    # (3) Identity is stable across independent rebuilds of the projection.
    assert build_collection_model(db, run_id).fingerprint() == collection.fingerprint()

    # (6) A changed source fingerprint or generation invalidates unsafe reuse.
    other_revision = replace(env, source_file_sha256="sha-different-revision", identity_key="")
    assert other_revision.identity_key != env.identity_key
    assert not reuse_decision(env, other_revision).reusable
    regenerated = replace(
        env, producer=ProducerIdentity(kind="deterministic", prompt_version="next"),
        generation_key="",
    )
    d_gen = reuse_decision(env, regenerated)
    assert not d_gen.reusable and d_gen.identity_match and not d_gen.generation_match

    # (7) A model still may not fabricate a verified fact.
    model_fact = replace(
        env,
        producer=ProducerIdentity(kind=PRODUCER_MODEL, provider="deepseek"),
        evidence_level=EVID_VERIFIED_FACT,
    )
    assert authority_violations(model_fact)
    assert not materialize_allowed(model_fact)

    # (7b) An unresolved reference becomes an explicit open question, and a
    # genuine gap (no native answer, new region, marginal gain) is the only case
    # in which a paid follow-up is necessary.
    question = {
        "question_id": stable_hash("q", page_a, "unresolved"),
        "status": QUESTION_OPEN,
        "why_insufficient": "no native resolution edge",
    }
    necessary = decide_follow_up(
        question, native_answer_available=False, marginal_resolution_gain=True,
        already_investigated=False,
    )
    assert necessary.necessary and necessary.native_answer_available is False
    not_necessary = decide_follow_up(
        question, native_answer_available=True, marginal_resolution_gain=True,
        already_investigated=False,
    )
    assert not not_necessary.necessary

    # The plan artifact is deterministic and records the shared evidence.
    artifact = assemble_plan(
        run_id, requirements=requirements, evidence_index=index,
        questions=[q.to_dict() for q in collection.questions],
    )
    assert artifact.shared_evidence
    assert artifact.coverage[0].planned == 2
    assert artifact.to_dict() == assemble_plan(
        run_id, requirements=requirements, evidence_index=index,
        questions=[q.to_dict() for q in collection.questions],
    ).to_dict()


def test_unresolved_reference_is_explicit_not_fabricated(tmp_path):
    """A reference to an unissued drawing yields an open question, never an edge."""
    db = Database(tmp_path / "refs" / "b.sqlite3")
    db.init_schema()
    a_id = "77031-TC-902-20000-1-00-A41"
    absent = "77031-TC-902-20200-3-20-001"
    pages = [
        {"rel_path": "a.pdf", "spans": title_block_spans(a_id) + callout_spans(absent, "3")},
    ]
    run_id, _mapping = seed_run(db, pages, run_id="run-v2-refs", source_root=str(tmp_path / "refs"))
    from bim_engine.indexing import IndexingController

    IndexingController(db, Config(data_dir=tmp_path / "refs", source_root=None)).index_run(run_id)
    collection = build_collection_model(db, run_id)
    questions = [q for q in collection.questions if q.origin == "reference_resolution"]
    assert questions
    assert questions[0].status == QUESTION_OPEN
    # A target that genuinely does not exist is missing evidence; an ambiguous
    # match would remain insufficient_evidence.
    assert questions[0].missing_kind == "missing_evidence"
