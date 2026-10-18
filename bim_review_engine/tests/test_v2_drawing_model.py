"""V2 foundation — canonical Drawing Model projection.

Proves the projection is pure/read-only, deterministic, provenance-complete,
revision-separated, and honest about missing vs insufficient evidence.
"""

from __future__ import annotations

import inspect
from concurrent.futures import ThreadPoolExecutor

from bim_engine.constants import SCHEMA_VERSION
from bim_engine.drawing_model import (
    EVIDENCE_CONTRACT,
    build_collection_model,
    build_drawing_model,
)
from bim_engine.evidence_envelope import materialize_allowed
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database
from bim_engine.config import Config
from tests._seed import callout_spans, seed_run, span, title_block_spans

W, H = 1191.0, 842.0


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


def _seed_dim(tmp_path, *, run_id="run-model"):
    db = Database(tmp_path / "data" / "b.sqlite3")
    db.init_schema()
    pages = [
        {"rel_path": "a.pdf", "width": W, "height": H,
         "spans": _axes_spans() + [_dim_span("7200", 297.0)]},
        {"rel_path": "b.pdf", "width": W, "height": H,
         "spans": _axes_spans() + [_dim_span("7500", 297.0)]},
    ]
    run_id, mapping = seed_run(db, pages, run_id=run_id, source_root=str(tmp_path / "src"))
    return db, run_id, mapping


def _seed_references(tmp_path):
    db = Database(tmp_path / "ref" / "b.sqlite3")
    db.init_schema()
    a_id = "77031-TC-902-20000-1-00-A41"
    d_id = "77031-TC-902-20100-3-00-001"
    absent = "77031-TC-902-20200-3-20-001"
    pages = [
        {"rel_path": "a.pdf", "spans": title_block_spans(a_id) + callout_spans(d_id, "1")},
        {"rel_path": "b.pdf", "spans": title_block_spans(d_id)},
        {"rel_path": "c.pdf",
         "spans": title_block_spans("77031-TC-902-20000-1-00-B42") + callout_spans(absent, "3")},
    ]
    run_id, mapping = seed_run(db, pages, run_id="run-refs", source_root=str(tmp_path / "ref"))
    cfg = Config(data_dir=tmp_path / "ref", source_root=None)
    IndexingController(db, cfg).index_run(run_id)
    return db, run_id, mapping


def test_projection_is_deterministic_and_stable(tmp_path):
    db, run_id, _ = _seed_dim(tmp_path)
    first = build_collection_model(db, run_id)
    second = build_collection_model(db, run_id)
    assert first.fingerprint() == second.fingerprint()
    assert first.to_dict() == second.to_dict()


def test_projection_adapts_to_page_and_carries_canonical_evidence(tmp_path):
    db, run_id, mapping = _seed_dim(tmp_path)
    model = build_drawing_model(db, run_id, mapping["a.pdf"])
    assert model.page_uid == mapping["a.pdf"]
    assert model.source_file_sha256
    assert model.dimensions
    assert any(d.element_identifier for d in model.dimensions)
    # view kinds come from the shared classifier and are never guessed.
    assert model.view_kinds


def test_identity_keys_are_revision_separated(tmp_path):
    """The same reading on two different drawings never shares an identity."""
    db, run_id, _ = _seed_dim(tmp_path)
    collection = build_collection_model(db, run_id)
    index = collection.evidence_index()
    dims = [e for e in index.values() if e.evidence_kind == "native_dimension"]
    # two pages, one dimension each -> two distinct identities.
    assert len({e.identity_key for e in dims}) == len(dims)
    shas = {e.source_file_sha256 for e in dims}
    assert len(shas) == len(dims)


def test_projection_preserves_provenance_and_promotion_gate(tmp_path):
    db, run_id, _ = _seed_dim(tmp_path)
    collection = build_collection_model(db, run_id)
    envs = [
        e for e in collection.envelope_list()
        if e.evidence_kind == "native_dimension"
    ]
    assert envs
    for env in envs:
        assert env.producer.kind == "deterministic"
        assert env.source_refs
        assert env.corroboration_proofs  # replayable proof, not a boolean
        assert env.identity_key and env.generation_key
        assert materialize_allowed(env)


def test_missing_reference_is_an_open_question_not_a_fabrication(tmp_path):
    db, run_id, _ = _seed_references(tmp_path)
    collection = build_collection_model(db, run_id)
    unresolved = [
        q for q in collection.questions
        if q.origin == "reference_resolution"
    ]
    assert unresolved
    assert all(q.status == "open" for q in unresolved)
    # A reference whose target is genuinely absent is missing evidence, not a
    # present-but-insufficient match.
    assert all(q.missing_kind == "missing_evidence" for q in unresolved)


def test_page_without_identity_reports_missing_evidence(tmp_path):
    db = Database(tmp_path / "noid" / "b.sqlite3")
    db.init_schema()
    run_id, mapping = seed_run(
        db, [{"rel_path": "plain.pdf", "spans": [_dim_span("7200", 297.0)]}],
        run_id="run-noid", source_root=str(tmp_path / "noid"),
    )
    model = build_drawing_model(db, run_id, mapping["plain.pdf"])
    assert model.identity is None
    ident_q = [q for q in model.questions if q.origin == "identity_missing"]
    assert ident_q and ident_q[0].missing_kind == "missing_evidence"


def test_evidence_contract_declares_deferred_kinds():
    assert EVIDENCE_CONTRACT["vector_geometry"]["status"] == "implemented_partial"
    assert EVIDENCE_CONTRACT["annotation"]["status"] == "deferred"
    assert EVIDENCE_CONTRACT["native_dimension"]["status"] == "implemented"


def test_projection_is_read_only_and_schema_is_unchanged(tmp_path):
    """The projection performs no writes and requires no migration."""
    import bim_engine.drawing_model as dm
    import bim_engine.evidence_envelope as ee
    import bim_engine.orchestration as oc

    for module in (dm, ee, oc):
        src = inspect.getsource(module)
        for forbidden in ("INSERT INTO", "UPDATE ", "DELETE FROM", "DROP TABLE",
                          "CREATE TABLE", "executescript"):
            assert forbidden not in src, f"{module.__name__} contains {forbidden!r}"

    db, run_id, _ = _seed_dim(tmp_path)
    before = db.get_meta("schema_version")
    build_collection_model(db, run_id)
    assert db.get_meta("schema_version") == before == str(SCHEMA_VERSION)


def test_concurrent_reads_are_safe(tmp_path):
    """Two independent connections can build the model concurrently."""
    db, run_id, _ = _seed_dim(tmp_path)
    expected = build_collection_model(db, run_id).fingerprint()
    path = db.db_path

    def build_once(_):
        other = Database(path)
        return build_collection_model(other, run_id).fingerprint()

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(build_once, range(8)))
    assert results == [expected] * 8


def test_relationship_projection_is_consistent_between_builders(tmp_path):
    """A page that is only a relationship *target* still sees the edge, and the
    collection build matches an independent single-page build."""
    db, run_id, mapping = _seed_references(tmp_path)
    collection = build_collection_model(db, run_id)
    page_b = collection.drawing(mapping["b.pdf"])
    assert page_b is not None
    assert page_b.relationships  # the a->b edge is visible from the target side
    single = build_drawing_model(db, run_id, mapping["b.pdf"])
    assert page_b.fingerprint() == single.fingerprint()


def test_foundation_is_off_by_default_and_network_free():
    import inspect

    import bim_engine.drawing_model as dm
    import bim_engine.evidence_envelope as ee
    import bim_engine.orchestration as oc

    assert ee.V2_EVIDENCE_FOUNDATION_ENABLED is False
    for module in (dm, ee, oc):
        src = inspect.getsource(module).lower()
        # Never target the installed production data.
        assert "teikningayfirferd" not in src
        assert "localappdata" not in src
        # Never import a network stack directly.
        for net in ("import requests", "import httpx", "import urllib", "import socket"):
            assert net not in src, f"{module.__name__} imports {net!r}"

def test_quarantined_deterministic_reading_is_never_a_verified_fact(tmp_path):
    """A combined/ambiguous reading the deterministic skill quarantines must never
    surface as a verified_fact envelope (the pre-fix regression)."""
    from bim_engine.config import Config
    from bim_engine.vision import NullVisionProvider
    from bim_engine.visual_controller import VisualController

    db = Database(tmp_path / "q" / "b.sqlite3")
    db.init_schema()
    pages = [{"rel_path": "a.pdf", "width": W, "height": H,
              "spans": _axes_spans() + [_dim_span("7200,5400", 297.0)]}]
    run_id, mapping = seed_run(db, pages, run_id="run-q", source_root=str(tmp_path / "q"))
    for rel, puid in mapping.items():
        db.conn.execute(
            "INSERT INTO drawing_identities (run_id, page_uid, identity_key, full_identifier, "
            "normalized_identifier, identifier_source, agreement, drawing_category, scale, "
            "confidence, method, rule_version, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (run_id, puid, rel, rel, rel, "test", "agreement", "Grunnmynd", "1:50",
             0.9, "test", "2.0.1", "2026-01-01T00:00:00+00:00"),
        )
    cfg = Config(data_dir=tmp_path / "q", source_root=tmp_path / "q")
    controller = VisualController(db, cfg, provider=NullVisionProvider())
    vrid, _t, _e = controller.plan(run_id, phase="discovery", skills_enabled=True)
    controller.run(run_id, visual_run_id=vrid, limit=0, dry_run=True, skills_enabled=True)

    collection = build_collection_model(db, run_id)
    quarantined = [
        e for e in collection.envelope_list()
        if e.normalized_value and "7200,5400" in e.normalized_value
    ]
    assert quarantined, "expected a persisted quarantined reading"
    assert all(e.evidence_level != "verified_fact" for e in quarantined)
    assert all(not e.may_materialize() for e in quarantined)

    # Single-page projection must agree with the collection projection (the
    # visual run id is auto-detected in both).
    page_a = mapping["a.pdf"]
    assert (collection.drawing(page_a).fingerprint()
            == build_drawing_model(db, run_id, page_a).fingerprint())
