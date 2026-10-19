"""V2 Phase 2 — replayable semantic corroboration over real native evidence.

Every claim is verified against the drawing's own native text; the tests prove
the verifier agrees when it should, **fails closed** when it cannot establish a
semantic match, and never promotes an unsupported or ambiguous claim.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

from bim_engine.config import Config
from bim_engine.drawing_model import build_collection_model
from bim_engine.evidence_envelope import (
    EVID_VERIFIED_FACT,
    EVK_DRAWING_MARKER,
    EVK_DRAWING_REFERENCE,
    EVK_NATIVE_DIMENSION,
    EVK_NATIVE_TEXT,
    EVK_VISUAL_OBSERVATION,
    ProducerIdentity,
)
from bim_engine.semantic_corroboration import (
    ASPECT_ENTITY_BINDING,
    ASPECT_PROVENANCE_BOUND,
    ASPECT_SEMANTIC_AGREEMENT,
    ASPECT_SOURCE_IDENTIFIED,
    ASPECT_UNIT_NORMALIZATION,
    SEMANTIC_REFUTED,
    SEMANTIC_UNCERTAIN,
    SEMANTIC_UNPROVABLE,
    SEMANTIC_UNSUPPORTED,
    SEMANTIC_VERIFIED,
    PROOF_DIMENSION_NATIVE_REPLAY,
    attach_semantic_proof,
    proof_type_for,
    semantic_promotion_allowed,
    verify_collection,
    verify_evidence_claim,
)
from bim_engine.storage import Database
from tests._pdf_fixture import drawing_pdf, run_pdf_run

ID_A = "77031-TC-902-20000-1-00-A41"
ID_B = "77031-TC-902-20100-3-00-001"
ID_ABSENT = "77031-TC-902-20200-3-20-001"


def _run(tmp_path):
    pdfs = {
        "a.pdf": lambda p: drawing_pdf(
            p, number=ID_A, dimensions=((297.0, "7200"), (537.0, "5400")),
            callouts=(
                {"target": ID_B, "marker_label": "A12", "glyph": "SECT"},
                {"target": ID_ABSENT, "marker_label": "A13", "glyph": "SECT",
                 "x": 300.0, "y": 560.0},
            ),
        ),
        "b.pdf": lambda p: drawing_pdf(
            p, number=ID_B, dimensions=((297.0, "7500"), (537.0, "5400")),
        ),
    }
    db, cfg, run_id, mapping = run_pdf_run(tmp_path, pdfs, edges=(("a.pdf", "b.pdf"),))
    collection = build_collection_model(db, run_id)
    return db, run_id, mapping, collection


def _dimension(collection):
    return next(
        e for e in collection.envelope_list()
        if e.evidence_kind == EVK_NATIVE_DIMENSION
        and e.claim.get("raw_value") == "7200"
    )


def _reference(collection, raw, *, page_uid=None):
    return next(
        e for e in collection.envelope_list()
        if e.evidence_kind == EVK_DRAWING_REFERENCE
        and e.claim.get("raw_identifier") == raw
        and (page_uid is None or e.page_uid == page_uid)
    )


def _marker(collection):
    return next(
        e for e in collection.envelope_list() if e.evidence_kind == EVK_DRAWING_MARKER
    )


def test_dimension_claim_is_semantically_verified(tmp_path):
    db, run_id, _mapping, collection = _run(tmp_path)
    env = _dimension(collection)
    v = verify_evidence_claim(db, run_id, env)
    assert v.outcome == SEMANTIC_VERIFIED and v.verified
    assert v.proof_type == PROOF_DIMENSION_NATIVE_REPLAY
    assert set(v.verified_aspects) == {
        ASPECT_SOURCE_IDENTIFIED, ASPECT_UNIT_NORMALIZATION, ASPECT_ENTITY_BINDING,
        ASPECT_PROVENANCE_BOUND, ASPECT_SEMANTIC_AGREEMENT,
    }
    assert v.missing_aspects == () and v.violations == ()
    assert env.evidence_level == EVID_VERIFIED_FACT
    assert semantic_promotion_allowed(db, run_id, env, verification=v) is True


def test_wrong_unit_is_refuted(tmp_path):
    db, run_id, _mapping, collection = _run(tmp_path)
    env = _dimension(collection)
    bad = replace(env, claim={**env.claim, "unit": "cm"})
    v = verify_evidence_claim(db, run_id, bad)
    assert v.outcome == SEMANTIC_REFUTED and not v.verified
    assert any("unit" in x for x in v.violations)
    assert semantic_promotion_allowed(db, run_id, bad, verification=v) is False


def test_wrong_element_binding_is_refuted(tmp_path):
    db, run_id, _mapping, collection = _run(tmp_path)
    env = _dimension(collection)
    bad = replace(env, claim={**env.claim, "element_identifier": "GRID B-C"})
    v = verify_evidence_claim(db, run_id, bad)
    assert v.outcome == SEMANTIC_REFUTED
    assert any("element" in x for x in v.violations)


def test_relocated_claim_fails_closed(tmp_path):
    """The same digits at a different location are not the claimed measurement."""
    db, run_id, _mapping, collection = _run(tmp_path)
    env = _dimension(collection)
    moved = replace(env, claim={**env.claim, "pdf_x": 5.0, "pdf_y": 5.0})
    v = verify_evidence_claim(db, run_id, moved)
    assert not v.verified
    assert v.outcome in (SEMANTIC_REFUTED, SEMANTIC_UNCERTAIN)
    assert ASPECT_SOURCE_IDENTIFIED not in v.verified_aspects


def test_ambiguous_reading_is_never_verified(tmp_path):
    db, run_id, _mapping, collection = _run(tmp_path)
    env = _dimension(collection)
    ambiguous = replace(
        env, claim={**env.claim, "raw_value": "7200,5400"}, normalized_value="",
    )
    v = verify_evidence_claim(db, run_id, ambiguous)
    assert not v.verified and v.outcome != SEMANTIC_VERIFIED


def test_missing_source_fingerprint_fails_closed(tmp_path):
    db, run_id, _mapping, collection = _run(tmp_path)
    env = _dimension(collection)
    tampered = replace(env, source_file_sha256="0" * 64)
    v = verify_evidence_claim(db, run_id, tampered)
    assert not v.verified
    assert ASPECT_PROVENANCE_BOUND not in v.verified_aspects


def test_model_producer_is_never_semantically_verified(tmp_path):
    db, run_id, _mapping, collection = _run(tmp_path)
    env = _dimension(collection)
    model_claim = replace(
        env,
        producer=ProducerIdentity(kind="model_perception", provider="deepseek"),
        evidence_level=EVID_VERIFIED_FACT,
    )
    v = verify_evidence_claim(db, run_id, model_claim)
    assert v.outcome == SEMANTIC_UNSUPPORTED and not v.verified
    # Neither the structural nor the semantic gate permits this.
    assert semantic_promotion_allowed(db, run_id, model_claim, verification=v) is False


def test_resolved_reference_is_verified_and_unresolved_is_not(tmp_path):
    db, run_id, mapping, collection = _run(tmp_path)
    resolved = _reference(collection, ID_A, page_uid=mapping["a.pdf"])
    vr = verify_evidence_claim(db, run_id, resolved)
    assert vr.verified and vr.outcome == SEMANTIC_VERIFIED

    unresolved = _reference(collection, ID_ABSENT, page_uid=mapping["a.pdf"])
    assert unresolved.claim.get("resolution_status") == "target_absent"
    vu = verify_evidence_claim(db, run_id, unresolved)
    assert not vu.verified and vu.outcome == SEMANTIC_UNCERTAIN

    # Even if a (wrong) producer flagged the unresolved reference as a fact, the
    # semantic gate refuses to promote it.
    forced = replace(unresolved, evidence_level=EVID_VERIFIED_FACT)
    vf = verify_evidence_claim(db, run_id, forced)
    assert semantic_promotion_allowed(db, run_id, forced, verification=vf) is False


def test_marker_kind_must_match_the_source(tmp_path):
    db, run_id, _mapping, collection = _run(tmp_path)
    env = _marker(collection)
    assert verify_evidence_claim(db, run_id, env).verified is True

    # A claimed kind that disagrees with the persisted deterministic marker is
    # refuted (the source contradicts the claim).
    wrong = replace(env, claim={**env.claim, "marker_kind": "detail"})
    assert verify_evidence_claim(db, run_id, wrong).outcome == SEMANTIC_REFUTED
    unknown = replace(env, claim={**env.claim, "marker_kind": "unknown"})
    v = verify_evidence_claim(db, run_id, unknown)
    assert v.outcome == SEMANTIC_REFUTED and not v.verified


def test_glyph_less_marker_is_uncertain(tmp_path):
    """A callout with no section/detail glyph yields an unknown marker kind, which
    cannot be semantically verified."""
    pdfs = {
        "a.pdf": lambda p: drawing_pdf(
            p, number=ID_A, dimensions=((297.0, "7200"),),
            callouts=({"target": ID_ABSENT, "marker_label": "A13", "x": 300.0, "y": 560.0},),
        ),
    }
    db, _cfg, run_id, _mapping = run_pdf_run(tmp_path, pdfs)
    collection = build_collection_model(db, run_id)
    markers = [
        e for e in collection.envelope_list() if e.evidence_kind == EVK_DRAWING_MARKER
    ]
    assert markers
    v = verify_evidence_claim(db, run_id, markers[0])
    assert not v.verified and v.outcome == SEMANTIC_UNCERTAIN


def test_model_produced_claims_are_never_verified_for_any_kind(tmp_path):
    """Producer authorization is enforced by every verifier, not just dimensions."""
    db, run_id, mapping, collection = _run(tmp_path)
    producer = ProducerIdentity(kind="model_perception", provider="deepseek")
    for kind in (EVK_DRAWING_REFERENCE, EVK_DRAWING_MARKER):
        env = next(e for e in collection.envelope_list() if e.evidence_kind == kind)
        model_claim = replace(env, producer=producer, evidence_level=EVID_VERIFIED_FACT)
        v = verify_evidence_claim(db, run_id, model_claim)
        assert v.outcome == SEMANTIC_UNSUPPORTED and not v.verified


def test_relocated_reference_fails_closed(tmp_path):
    """A reference bound to a location where its identifier is not printed must
    not verify, even though the identifier appears elsewhere on the sheet."""
    db, run_id, mapping, collection = _run(tmp_path)
    env = _reference(collection, ID_A, page_uid=mapping["a.pdf"])
    assert verify_evidence_claim(db, run_id, env).verified is True
    relocated = replace(env, claim={**env.claim, "x0": 1.0, "y0": 1.0, "x1": 2.0, "y1": 2.0})
    v = verify_evidence_claim(db, run_id, relocated)
    assert not v.verified
    assert v.outcome == SEMANTIC_REFUTED


def test_injected_verification_must_be_bound_to_the_claim(tmp_path):
    """A verification computed for one claim cannot promote a different claim."""
    db, run_id, _mapping, collection = _run(tmp_path)
    env = _dimension(collection)
    good = verify_evidence_claim(db, run_id, env)
    assert good.verified
    # A different claim (wrong unit) whose own proof is refuted must not be
    # promoted by injecting the good verification.
    bad = replace(env, claim={**env.claim, "unit": "cm"})
    assert verify_evidence_claim(db, run_id, bad).outcome == SEMANTIC_REFUTED
    assert semantic_promotion_allowed(db, run_id, bad, verification=good) is False
    # The bound verification still promotes the claim it was computed for.
    assert semantic_promotion_allowed(db, run_id, env, verification=good) is True


def test_verified_fact_index_excludes_model_claims(tmp_path):
    """The promotable-fact index re-checks the producer: a model-produced
    verified_fact is never surfaced, even when it shares an identity key."""
    db, run_id, _mapping, collection = _run(tmp_path)
    idx = verify_collection(db, collection)
    env = _dimension(collection)
    model_fact = replace(env, producer=ProducerIdentity(kind="model_perception"))
    assert idx.verified_fact_envelopes((model_fact,)) == ()
    assert env in idx.verified_fact_envelopes((env,))


def test_identity_and_relationship_edge_proof_types_verify(tmp_path):
    """The identity and relationship-edge proof types are reachable and correct
    (the projection does not yet emit these envelopes, so they are exercised
    directly)."""
    from bim_engine.evidence_envelope import (
        EVK_DRAWING_IDENTITY,
        EVK_RELATIONSHIP_EDGE,
        EvidenceEnvelope,
        SourceRef,
    )

    db, run_id, mapping, collection = _run(tmp_path)
    page_a = mapping["a.pdf"]
    sha = collection.drawing(page_a).source_file_sha256
    ref = SourceRef(
        evidence_kind=EVK_DRAWING_IDENTITY, page_uid=page_a,
        source_file_sha256=sha, text=ID_A,
    )
    identity_env = EvidenceEnvelope(
        run_id=run_id, page_uid=page_a, evidence_kind=EVK_DRAWING_IDENTITY,
        source_file_sha256=sha,
        claim={"full_identifier": ID_A, "normalized_identifier": ID_A},
        producer=ProducerIdentity(kind="deterministic"),
        normalized_value=ID_A, source_refs=(ref,),
    )
    vi = verify_evidence_claim(db, run_id, identity_env)
    assert vi.verified and vi.outcome == SEMANTIC_VERIFIED

    edge_ref = SourceRef(
        evidence_kind=EVK_RELATIONSHIP_EDGE, page_uid=page_a,
        source_file_sha256=sha, text="a->b",
    )
    edge_env = EvidenceEnvelope(
        run_id=run_id, page_uid=page_a, evidence_kind=EVK_RELATIONSHIP_EDGE,
        source_file_sha256=sha,
        claim={
            "source_page_uid": page_a, "target_page_uid": mapping["b.pdf"],
            "edge_type": "drawing_mentions_drawing", "resolution_status": "resolved_unique",
        },
        producer=ProducerIdentity(kind="deterministic"),
        normalized_value="a->b", source_refs=(edge_ref,),
    )
    ve = verify_evidence_claim(db, run_id, edge_env)
    assert ve.verified and ve.outcome == SEMANTIC_VERIFIED

    # A view-reference edge must never be verifiable as a comparison
    # relationship edge, even if a caller names its type explicitly.
    view_edge = replace(
        edge_env,
        claim={**edge_env.claim, "edge_type": "view_references_view"},
    )
    vv = verify_evidence_claim(db, run_id, view_edge)
    assert not vv.verified
    assert any("not an admitted comparison" in x for x in vv.violations)


def test_evidence_kind_without_a_proof_type_fails_closed(tmp_path):
    db, run_id, _mapping, collection = _run(tmp_path)
    # A native_text envelope has no proof type: it must be unprovable, and must
    # never be promotable as a verified fact through the semantic gate.
    text_env = replace(
        _dimension(collection), evidence_kind=EVK_NATIVE_TEXT,
        evidence_level=EVID_VERIFIED_FACT,
    )
    assert proof_type_for(EVK_NATIVE_TEXT) is None
    v = verify_evidence_claim(db, run_id, text_env)
    assert v.outcome == SEMANTIC_UNPROVABLE and not v.verified
    assert semantic_promotion_allowed(db, run_id, text_env, verification=v) is False


def test_attach_semantic_proof_does_not_raise_level(tmp_path):
    db, run_id, _mapping, collection = _run(tmp_path)
    env = _dimension(collection)
    v = verify_evidence_claim(db, run_id, env)
    attached = attach_semantic_proof(env, v)
    assert attached.evidence_level == env.evidence_level
    assert attached.identity_key == env.identity_key
    assert attached.properties["semantic_verification"]["outcome"] == SEMANTIC_VERIFIED


def test_verification_is_deterministic_and_replayable(tmp_path):
    db, run_id, _mapping, collection = _run(tmp_path)
    env = _dimension(collection)
    a = verify_evidence_claim(db, run_id, env)
    b = verify_evidence_claim(db, run_id, env)
    assert a.to_dict() == b.to_dict()
    assert a.digest() == b.digest()

    idx1 = verify_collection(db, collection)
    idx2 = verify_collection(db, collection)
    assert idx1.to_dict() == idx2.to_dict()


def test_collection_verification_covers_all_real_evidence(tmp_path):
    db, run_id, _mapping, collection = _run(tmp_path)
    idx = verify_collection(db, collection)
    kinds = {v.evidence_kind for v in idx.verifications.values()}
    assert {EVK_NATIVE_DIMENSION, EVK_DRAWING_REFERENCE, EVK_DRAWING_MARKER} <= kinds
    # Every deterministic dimension/marker claim on the fixture is verified; the
    # one unresolved reference is explicitly *not* (it fails closed).
    for v in idx.verifications.values():
        if v.evidence_kind in (EVK_NATIVE_DIMENSION, EVK_DRAWING_MARKER):
            assert v.verified, (v.evidence_kind, v.outcome, v.violations)
    # And exactly the verified_fact envelopes are the promotable ones.
    fact_envs = [e for e in collection.envelope_list() if e.evidence_level == EVID_VERIFIED_FACT]
    for e in fact_envs:
        assert idx.get(e.identity_key).verified
    promotable = idx.verified_fact_envelopes(collection.envelope_list())
    assert set(e.identity_key for e in promotable) == set(
        e.identity_key for e in fact_envs
    )


def test_concurrent_verification_is_read_safe(tmp_path):
    db, run_id, _mapping, collection = _run(tmp_path)
    expected = verify_collection(db, collection).to_dict()
    path = db.db_path

    def check(_):
        other = Database(path)
        return verify_collection(other, build_collection_model(other, run_id)).to_dict()

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(check, range(8)))
    assert all(r == expected for r in results)


def _run_with_skill_pass(tmp_path):
    """Run the run fixture plus the deterministic Engineering Skills pass."""
    from bim_engine.vision import NullVisionProvider
    from bim_engine.visual_controller import VisualController

    db, run_id, mapping, _collection = _run(tmp_path)
    cfg = Config(data_dir=tmp_path / "data", source_root=tmp_path / "src")
    controller = VisualController(db, cfg, provider=NullVisionProvider())
    vrid, _t, _e = controller.plan(run_id, phase="discovery", skills_enabled=True)
    controller.run(run_id, visual_run_id=vrid, limit=0, dry_run=True, skills_enabled=True)
    return db, run_id, mapping, build_collection_model(db, run_id)


def test_deterministic_measurement_observation_is_verified(tmp_path):
    db, run_id, _mapping, collection = _run_with_skill_pass(tmp_path)
    observations = [
        e for e in collection.envelope_list() if e.evidence_kind == EVK_VISUAL_OBSERVATION
    ]
    assert observations, "the deterministic skill pass must persist native readings"
    for env in observations:
        v = verify_evidence_claim(db, run_id, env)
        assert v.verified, (env.claim.get("text_seen"), v.outcome, v.violations)


def test_non_measurement_and_model_observations_fail_closed(tmp_path):
    db, run_id, _mapping, collection = _run_with_skill_pass(tmp_path)
    env = next(
        e for e in collection.envelope_list() if e.evidence_kind == EVK_VISUAL_OBSERVATION
    )
    # A deterministic observation whose text is not a native measurement cannot be
    # verified by native replay.
    not_measurement = replace(env, claim={**env.claim, "text_seen": "NOTE: see detail"})
    v = verify_evidence_claim(db, run_id, not_measurement)
    assert not v.verified

    # A model-produced observation is never semantically verified here.
    model_obs = replace(
        env,
        producer=ProducerIdentity(kind="model_perception", provider="deepseek"),
        evidence_level=EVID_VERIFIED_FACT,
    )
    vm = verify_evidence_claim(db, run_id, model_obs)
    assert vm.outcome == SEMANTIC_UNSUPPORTED and not vm.verified


def test_unit_normalization_is_shared_with_the_extractor(tmp_path):
    """The semantic re-derivation and the deterministic extractor must use one
    normalisation rule (no drift): the shared helper reproduces the extractor's
    unit/value/family/unit_basis exactly."""
    from bim_engine.skill_dimension import (
        classify_dimension_text,
        detect_default_unit,
        extract_native_dimensions,
        normalize_dimension_quantity,
    )

    db, run_id, mapping, _collection = _run(tmp_path)
    default_unit = detect_default_unit(db, run_id)
    assert default_unit == "mm"
    extractor = extract_native_dimensions(
        db, run_id, mapping["a.pdf"], ID_A, default_unit=default_unit
    )
    assert extractor
    for o in extractor:
        classified = classify_dimension_text(o.raw_value)
        unit, value, family, unit_basis = normalize_dimension_quantity(
            classified.quantity, default_unit
        )
        assert (unit, family, unit_basis) == (o.unit, o.family, o.unit_basis)
        assert abs(value - o.value) < 1e-9


def test_normalize_dimension_quantity_covers_every_branch():
    """The shared rule is a frozen contract: exercise every branch directly so a
    silent family/value change is a test failure, not a hidden drift."""
    from bim_engine.skill_dimension import normalize_dimension_quantity
    from bim_engine.visual_comparison import Quantity, to_base_value

    assert normalize_dimension_quantity(
        Quantity(7200.0, "", "unitless"), "mm"
    ) == ("mm", 7200.0, "length", "declared_default")
    assert normalize_dimension_quantity(
        Quantity(7200.0, "", "unitless"), None
    ) == ("", 7200.0, "unitless", None)
    metres = Quantity(2.0, "m", "length")
    assert normalize_dimension_quantity(metres, None) == (
        "mm", to_base_value(metres), "length", "explicit"
    )
    seconds = Quantity(5.0, "s", "time")
    assert normalize_dimension_quantity(seconds, "mm") == ("s", 5.0, "time", "explicit")


def test_collection_verification_matches_per_claim_verification(tmp_path):
    """The shared, memoised verification context changes no outcome: every
    collection verification equals verifying the claim on its own."""
    db, run_id, _mapping, collection = _run(tmp_path)
    index = verify_collection(db, collection)
    for env in collection.envelope_list():
        assert index.get(env.identity_key).to_dict() == verify_evidence_claim(
            db, run_id, env
        ).to_dict()


def test_shared_context_caches_by_page_fingerprint_and_fails_closed(tmp_path):
    """The per-operation derivation cache is keyed by the page's own source
    fingerprint, and a tampered-fingerprint clone through the same context still
    fails closed (no revision mixing)."""
    from bim_engine.semantic_corroboration import _VerifyContext, _verify_with

    db, run_id, _mapping, collection = _run(tmp_path)
    env = _dimension(collection)
    ctx = _VerifyContext(db, run_id)
    assert _verify_with(ctx, env).verified is True
    # The page derivation is cached and reused (identical object) within one op,
    # and the cache key includes the page's source fingerprint.
    assert ctx.dimensions(env.page_uid) is ctx.dimensions(env.page_uid)
    page_sha = ctx.page(env.page_uid)["sha256"]
    assert list(ctx._dimensions.keys()) == [(env.page_uid, page_sha)]

    tampered = replace(env, source_file_sha256="f" * 64)
    v = _verify_with(ctx, tampered)
    assert not v.verified
    assert v.outcome == SEMANTIC_REFUTED
    assert ASPECT_PROVENANCE_BOUND not in v.verified_aspects


def test_malformed_claim_fails_closed_without_raising(tmp_path):
    """A malformed claim must never abort a verification batch: it fails closed."""
    from bim_engine.semantic_corroboration import _VerifyContext, _verify_with

    db, run_id, _mapping, collection = _run(tmp_path)
    env = _dimension(collection)
    ctx = _VerifyContext(db, run_id)
    for bad_claim in (
        {**env.claim, "value": "not-a-number"},
        {**env.claim, "pdf_x": "n/a", "pdf_y": "n/a"},
        {**env.claim, "element_identifier": 12345},
    ):
        v = _verify_with(ctx, replace(env, claim=bad_claim))
        assert not v.verified
