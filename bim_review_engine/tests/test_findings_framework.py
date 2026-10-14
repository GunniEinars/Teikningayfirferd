"""Tests for the Phase 3 finding framework: fingerprints and field separation."""

from __future__ import annotations

from bim_engine.findings import (
    DrawingRef,
    EvidenceRef,
    FindingCandidate,
    join_is,
    page_ref,
)


def _candidate(**over):
    base = dict(
        rule_id="R-X",
        rule_version="1.0.0",
        category="cat",
        confidence="possible_inconsistency",
        severity="inquiry",
        title_is="t",
        summary_is="s",
        detail_is="d",
        fingerprint_seed=("a", "b"),
    )
    base.update(over)
    return FindingCandidate(**base)


def test_fingerprint_is_content_derived_and_stable():
    c1 = _candidate()
    c2 = _candidate()
    assert c1.fingerprint() == c2.fingerprint()


def test_fingerprint_independent_of_rule_version():
    # A rule revision must not discard a human review status for the same issue.
    a = _candidate(rule_version="1.0.0")
    b = _candidate(rule_version="9.9.9")
    assert a.fingerprint() == b.fingerprint()


def test_fingerprint_changes_with_seed_or_rule():
    base = _candidate().fingerprint()
    assert _candidate(fingerprint_seed=("a", "c")).fingerprint() != base
    assert _candidate(rule_id="R-Y").fingerprint() != base


def test_confidence_and_severity_are_separate_fields():
    c = _candidate(confidence="verified_contradiction", severity="inquiry")
    assert c.confidence == "verified_contradiction"
    assert c.severity == "inquiry"
    # A different combination is independent
    c2 = _candidate(confidence="possible_inconsistency", severity="critical")
    assert c2.confidence != c.confidence
    assert c2.severity != c.severity


def test_join_is_icelandic_style():
    assert join_is(["a"]) == "a"
    assert join_is(["a", "b"]) == "a og b"
    assert join_is(["a", "b", "c"]) == "a, b og c"
    assert join_is([]) == ""


def test_drawing_and_evidence_refs_carry_provenance():
    d = DrawingRef(relation="source", page_uid="p", drawing_identifier="X", rel_path="x.pdf")
    e = EvidenceRef(side="source", role="target", anchor_text="X", x0=1.0, y0=2.0, x1=3.0, y1=4.0)
    assert d.relation == "source" and e.anchor_text == "X"
    assert (e.x0, e.y1) == (1.0, 4.0)
    assert "x.pdf" in page_ref("x.pdf", 0)
