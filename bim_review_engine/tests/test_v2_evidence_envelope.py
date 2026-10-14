"""V2 foundation â€” canonical evidence envelope invariants.

These are the security/integrity invariants from ``ARCHITECTURE_V2.md`` Â§G and
Â§F.4: identity vs generation keys, provenance, the replayable corroboration
proof, the frozen "who may confirm what" matrix, and the envelope-level
promotion gate. No database, no model, no network.
"""

from __future__ import annotations

from dataclasses import replace

from bim_engine.constants import (
    EVID_AI_SUPPORTED_CANDIDATE,
    EVID_UNSUPPORTED,
    EVID_VERIFIED_FACT,
)
from bim_engine.evidence_envelope import (
    EVK_NATIVE_DIMENSION,
    PRODUCER_DETERMINISTIC,
    PRODUCER_MODEL,
    PRODUCER_ORCHESTRATOR,
    CorroborationProof,
    EvidenceEnvelope,
    ProducerIdentity,
    SourceRef,
    authority_violations,
    can_reuse,
    compute_identity_key,
    materialize_allowed,
    may_set_evidence_level,
    proof_binding_violations,
    reuse_decision,
    validate_envelope,
)


def _env(**overrides) -> EvidenceEnvelope:
    base = dict(
        run_id="run-1",
        page_uid="page-a",
        evidence_kind=EVK_NATIVE_DIMENSION,
        source_file_sha256="sha-aaa",
        claim={"value": 7200, "unit": "mm"},
        producer=ProducerIdentity(kind=PRODUCER_DETERMINISTIC),
        normalized_value="A-B|span_length|horizontal|7200mm",
        source_refs=(
            SourceRef(
                evidence_kind=EVK_NATIVE_DIMENSION, page_uid="page-a",
                source_file_sha256="sha-aaa", text="7200", x0=100.0, y0=200.0,
            ),
        ),
        corroboration_proofs=(
            CorroborationProof(
                page_uid="page-a", source_file_sha256="sha-aaa", matched_text="7200",
                method="deterministic_native_span", x0=100.0, y0=200.0,
            ),
        ),
        evidence_level=EVID_VERIFIED_FACT,
    )
    base.update(overrides)
    return EvidenceEnvelope(**base)


def test_identity_key_is_stable_and_content_bound():
    a = compute_identity_key(
        run_id="r", source_file_sha256="sha1", page_uid="p", evidence_kind="k",
        normalized_value="v",
    )
    b = compute_identity_key(
        run_id="r", source_file_sha256="sha1", page_uid="p", evidence_kind="k",
        normalized_value="v",
    )
    assert a == b
    # A changed source fingerprint (a new revision) yields a different identity.
    c = compute_identity_key(
        run_id="r", source_file_sha256="sha2", page_uid="p", evidence_kind="k",
        normalized_value="v",
    )
    assert c != a
    # A changed value yields a different identity.
    d = compute_identity_key(
        run_id="r", source_file_sha256="sha1", page_uid="p", evidence_kind="k",
        normalized_value="v2",
    )
    assert d != a


def test_generation_key_binds_producer_versions_not_identity():
    base = _env()
    # Same identity, new prompt/skill/model generation -> identity preserved,
    # generation changed.
    bumped = replace(
        base,
        producer=ProducerIdentity(kind=PRODUCER_DETERMINISTIC, prompt_version="9.9"),
        generation_key="",
    )
    assert bumped.identity_key == base.identity_key
    assert bumped.generation_key != base.generation_key


def test_reuse_merges_on_identity_and_invalidates_on_generation():
    existing = _env()
    same = _env()
    assert can_reuse(existing, same)
    decision = reuse_decision(existing, same)
    assert decision.reusable and decision.identity_match and decision.generation_match

    # New generation (skill version) -> invalidated, identity unchanged.
    regen = replace(
        existing,
        producer=ProducerIdentity(
            kind=PRODUCER_DETERMINISTIC, skill_id="s", skill_version="2.0.0"
        ),
        generation_key="",
    )
    d2 = reuse_decision(existing, regen)
    assert not d2.reusable
    assert d2.identity_match and not d2.generation_match
    assert "generation" in d2.reason


def test_changed_source_fingerprint_invalidates_reuse():
    existing = _env()
    # A different revision of the same drawing: identity key is recomputed from
    # the new source hash, so it no longer matches.
    other_rev = replace(existing, source_file_sha256="sha-bbb", identity_key="")
    decision = reuse_decision(existing, other_rev)
    assert not decision.reusable
    assert not decision.source_fingerprint_match
    assert other_rev.identity_key != existing.identity_key


def test_model_may_never_set_verified_fact():
    assert not may_set_evidence_level(PRODUCER_MODEL, EVID_VERIFIED_FACT)
    model_fact = _env(
        producer=ProducerIdentity(kind=PRODUCER_MODEL, provider="deepseek"),
        evidence_level=EVID_VERIFIED_FACT,
    )
    violations = authority_violations(model_fact)
    assert any("never set verified_fact" in v for v in violations)
    assert not materialize_allowed(model_fact)


def test_verified_fact_requires_a_replayable_proof_not_a_boolean():
    no_proof = _env(corroboration_proofs=())
    assert any("replayable corroboration proof" in v for v in validate_envelope(no_proof))
    assert not materialize_allowed(no_proof)
    # The proof is a durable object with its own digest, not a boolean.
    proof = CorroborationProof(
        page_uid="page-a", source_file_sha256="sha-aaa", matched_text="7200",
        method="deterministic_native_span",
    )
    assert proof.proof_digest()
    assert proof.to_dict()["proof_digest"] == proof.proof_digest()


def test_orchestrator_may_never_raise_an_evidence_level():
    assert not may_set_evidence_level(PRODUCER_ORCHESTRATOR, EVID_VERIFIED_FACT)
    assert not may_set_evidence_level(PRODUCER_ORCHESTRATOR, EVID_AI_SUPPORTED_CANDIDATE)
    orch = _env(
        producer=ProducerIdentity(kind=PRODUCER_ORCHESTRATOR),
        evidence_level=EVID_AI_SUPPORTED_CANDIDATE,
    )
    assert not materialize_allowed(orch)


def test_unsupported_claim_never_materializes():
    unsupported = _env(
        producer=ProducerIdentity(kind=PRODUCER_MODEL, provider="deepseek"),
        evidence_level=EVID_UNSUPPORTED,
        corroboration_proofs=(),
    )
    assert not materialize_allowed(unsupported)


def test_envelope_requires_page_and_source_fingerprint():
    no_page = _env(page_uid="", source_refs=(), corroboration_proofs=())
    assert any("no page identity" in v for v in validate_envelope(no_page))
    no_fp = _env(source_file_sha256="")
    assert any("source content fingerprint" in v for v in validate_envelope(no_fp))


def test_materialize_allowed_for_a_valid_model_candidate():
    candidate = _env(
        producer=ProducerIdentity(kind=PRODUCER_MODEL, provider="deepseek"),
        evidence_level=EVID_AI_SUPPORTED_CANDIDATE,
        corroboration_proofs=(),
    )
    assert not authority_violations(candidate)
    assert materialize_allowed(candidate)

def test_materialize_rejects_unlocatable_or_unbound_verified_fact():
    # A proof is present, but the envelope has no page identity / fingerprint:
    # it cannot be located or revision-bound, so it must never be promoted.
    orphan = _env(page_uid="", source_file_sha256="")
    assert not materialize_allowed(orphan)
    assert any("no page identity" in v for v in validate_envelope(orphan))


def test_verified_fact_proof_must_bind_to_the_envelope_source():
    mismatched = _env(
        corroboration_proofs=(
            CorroborationProof(
                page_uid="some-other-page", source_file_sha256="sha-other",
                matched_text="unrelated", method="m",
            ),
        ),
    )
    # The authority matrix alone does not catch this; proof binding does.
    assert authority_violations(mismatched) == ()
    assert proof_binding_violations(mismatched)
    assert not materialize_allowed(mismatched)


def test_keys_are_always_derived_so_replace_cannot_desync():
    e = _env()
    changed = replace(e, normalized_value="A-B|span_length|horizontal|9999mm")
    assert changed.identity_key != e.identity_key
    assert not reuse_decision(e, changed).reusable
    # A supplied key is ignored (never trusted verbatim).
    forged = EvidenceEnvelope(
        run_id="r", page_uid="p", evidence_kind=EVK_NATIVE_DIMENSION,
        source_file_sha256="sha", claim={}, producer=ProducerIdentity(kind=PRODUCER_DETERMINISTIC),
        identity_key="deadbeef",
    )
    assert forged.identity_key != "deadbeef"
    assert compute_identity_key(
        run_id="r", source_file_sha256="sha", page_uid="p",
        evidence_kind=EVK_NATIVE_DIMENSION, normalized_value=None,
    ) == forged.identity_key


def test_identity_distinguishes_subject_and_location():
    a = _env(subject_key="marker-1", normalized_value="section|A")
    b = _env(subject_key="marker-2", normalized_value="section|A")
    assert a.identity_key != b.identity_key
    assert not can_reuse(a, b)


def test_envelope_version_change_invalidates_reuse():
    e = _env()
    v2 = replace(e, envelope_version="2.0.0")
    assert v2.identity_key == e.identity_key  # identity is generation-independent
    assert not reuse_decision(e, v2).reusable
    assert reuse_decision(e, v2).version_match is False
