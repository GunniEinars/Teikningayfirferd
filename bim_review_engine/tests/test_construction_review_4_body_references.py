"""CONSTRUCTION REVIEW-4 — printed body-text drawing references.

These tests exercise the production extract → index → reconcile → detect path for
the cue-gated compact/prefixed printed reference families (``P0 000``,
``P1 -11``, ``B1 036``, ``S-006``, ``B201``). They also prove the negative
guards: a code-shaped token without a reference cue, a rebar mark, a steel grade,
a spacing note, a measurement and an OCR-only line never become a documentary
reference.
"""

from __future__ import annotations

from pathlib import Path

import fitz

from bim_engine.constants import AMBIGUOUS, EVAL_CLEAN, RESOLVED_UNIQUE
from bim_engine.detection import DetectionController
from bim_engine.drawing_identity import build_identity
from bim_engine.drawing_set_review import load_drawing_set_review
from bim_engine.index_store import IndexStore
from bim_engine.profiles import DEFAULT, norm_identifier
from bim_engine.reconcile import reconcile
from bim_engine.references import extract_markers_and_references
from bim_engine.review_contract import build_review_contract
from bim_engine.textgroups import SpanRef, group_text_runs
from tests._pdf_fixture import drawing_pdf, run_pdf_run

W, H = 2384.0, 1684.0


def _body_pdf(path: Path, number: str, lines: tuple[str, ...]) -> Path:
    """A normal synthetic sheet plus native body text outside the title block."""
    drawing_pdf(path, number=number)
    doc = fitz.open(path)
    page = doc[0]
    for index, line in enumerate(lines):
        page.insert_text((60.0, 230.0 + index * 16.0), line, fontsize=9.0)
    temporary = path.with_suffix(".body.pdf")
    doc.save(str(temporary))
    doc.close()
    temporary.replace(path)
    return path


def _span(text: str, *, x0: float = 60.0, y0: float = 300.0, origin: str = "native") -> SpanRef:
    return SpanRef(
        block_no=1,
        line_no=0,
        span_no=0,
        text=text,
        x0=x0,
        y0=y0,
        x1=x0 + 6.0 * len(text),
        y1=y0 + 12.0,
        font="Arial",
        size=9.0,
        direction_x=1.0,
        direction_y=0.0,
        evidence_origin=origin,
        confidence=0.99 if origin != "native" else None,
    )


def _extract(spans, self_number: str = "P1 -11"):
    from dataclasses import replace

    runs = group_text_runs(spans, DEFAULT)
    identity = build_identity(
        "f" * 64, f"{self_number}.pdf", runs, DEFAULT, W, H
    )
    identity = replace(
        identity,
        full_identifier=self_number,
        normalized_identifier=norm_identifier(self_number),
    )
    refs, _markers = extract_markers_and_references(
        runs, DEFAULT, identity, W, H
    )
    return refs


def _body_refs(refs):
    return [r for r in refs if r.method == "body_text_reference_cue"]


# ---------------------------------------------------------------------------
# Unit-level admission guards
# ---------------------------------------------------------------------------


def test_cue_gated_families_are_admitted():
    refs = _extract(
        [
            _span("Sja teikningu P0 000.", y0=300.0),
            _span("Stalsvalir sja teikningu B1 036.", y0=320.0),
            _span("Sja serteikn. S-006", y0=340.0),
            _span("Sja teikningu P1 -11", y0=360.0),
            _span("Sja teikningu B201", y0=380.0),
            _span("Sja serteikn. B202", y0=400.0),
        ]
    )
    # S-006 is a short identifier already admitted by the standard cue-gated
    # path; the other compact/prefixed families are added by this slice.
    assert {"P0000", "B1036", "S-006", "P1-11", "B201", "B202"} <= {
        r.normalized_identifier for r in refs
    }
    body = _body_refs(refs)
    assert {"P0000", "B1036", "P1-11", "B201", "B202"} <= {
        r.normalized_identifier for r in body
    }
    assert all(r.evidence_origin == "native" for r in body)


def test_code_shapes_without_a_cue_are_refused():
    refs = _extract(
        [
            _span("45x95 c/c400, sja nanar", y0=300.0),
            _span("Styrktarstal merkt K12 a teikningum.", y0=320.0),
            _span("Stal S235 i grind.", y0=340.0),
            _span("B1 036", y0=360.0),
            _span("Sja teikningu B1 036 mm", y0=380.0),
            _span("Sja teikningar. Sidan B1 036", y0=400.0),
            _span("sja teikningu c400", y0=420.0),
        ]
    )
    assert _body_refs(refs) == []


def test_sentence_ending_period_does_not_hide_a_dotted_reference():
    refs = _extract([_span("Sja almennar skyringar, teikn. C50.003.", y0=300.0)])
    body = _body_refs(refs)
    assert [r.normalized_identifier for r in body] == ["C50.003"]
    assert body[0].raw_identifier == "C50.003"


def test_ocr_only_body_reference_is_refused():
    refs = _extract([_span("Sja teikningu P0 000.", y0=300.0, origin="ocr")])
    assert _body_refs(refs) == []


def test_self_reference_is_preserved_as_self():
    refs = _extract(
        [_span("Sja teikningu P1 -11.", y0=300.0)], self_number="P1 -11"
    )
    body = _body_refs(refs)
    assert len(body) == 1
    assert body[0].is_self_reference is True


# ---------------------------------------------------------------------------
# Production pipeline: resolution, missing-target inquiry and relationships
# ---------------------------------------------------------------------------


def _run(tmp_path, pdfs):
    db, cfg, run_id, mapping = run_pdf_run(tmp_path, pdfs)
    reconcile(db, IndexStore(db), run_id)
    DetectionController(db, cfg).detect(run_id)
    return db, cfg, run_id, mapping


def _refs(db, run_id):
    return [dict(r) for r in db.conn.execute(
        'SELECT * FROM "references" WHERE run_id = ? ORDER BY reference_id', (run_id,)
    )]


def _findings(db, run_id):
    return [dict(r) for r in db.conn.execute(
        "SELECT * FROM findings WHERE run_id = ? ORDER BY finding_id", (run_id,)
    )]


def test_resolved_body_reference_creates_documentary_relationship(tmp_path):
    db, _cfg, run_id, _mapping = _run(
        tmp_path,
        {
            "p0.pdf": lambda p: drawing_pdf(p, number="P0 000"),
            "p1.pdf": lambda p: _body_pdf(
                p, "P1 -11", ("Almennar skyringar sja teikningu P0 000.",)
            ),
        },
    )
    refs = _refs(db, run_id)
    body = [r for r in refs if r["method"] == "body_text_reference_cue"]
    assert len(body) == 1
    assert body[0]["raw_identifier"] == "P0 000"
    assert body[0]["normalized_identifier"] == "P0000"
    assert body[0]["resolution_status"] == RESOLVED_UNIQUE
    assert not any(
        f["rule_id"] == "R-D1" for f in _findings(db, run_id)
    )
    edges = [
        dict(r) for r in db.conn.execute(
            "SELECT edge_type FROM relationship_edges WHERE run_id = ?", (run_id,)
        )
    ]
    assert any(e["edge_type"] == "drawing_mentions_drawing" for e in edges)


def test_missing_compact_references_are_advisory_inquiries(tmp_path):
    db, _cfg, run_id, _mapping = _run(
        tmp_path,
        {
            "p1.pdf": lambda p: _body_pdf(
                p,
                "P1 -11",
                (
                    "Almennar skyringar sja teikningu P0 000 og P0 001.",
                    "Sja teikningu P2 013.",
                ),
            ),
            "r1.pdf": lambda p: _body_pdf(
                p, "R1 -04", ("Almennar skyringar sja teikningu R0 000.",)
            ),
        },
    )
    findings = [f for f in _findings(db, run_id) if f["rule_id"] == "R-D1"]
    assert {f["severity"] for f in findings} == {"inquiry"}
    assert len(findings) == 4
    targets = {f["target_identifiers_json"] for f in findings}
    for expected in ('["P0000"]', '["P0001"]', '["P2013"]', '["R0000"]'):
        assert expected in targets
    evidence = [
        dict(r) for r in db.conn.execute(
            "SELECT anchor_text FROM finding_evidence WHERE finding_id IN "
            "(SELECT finding_id FROM findings WHERE rule_id = 'R-D1')"
        )
    ]
    text = " ".join(e["anchor_text"] or "" for e in evidence)
    assert "P0 000" in text
    assert "P0 001" in text
    assert "P2 013" in text
    assert "R0 000" in text

    review = load_drawing_set_review(db, run_id)
    counts = review["counts"]
    assert counts["not_supplied_target_count"] == 4
    assert counts.get("document_references_resolved", 0) == 0
    assert counts["references_needing_review"] == 4


def test_foreign_series_reference_is_external_and_creates_no_finding(tmp_path):
    """A reference to another project/series is external, not a missing sheet."""

    db, _cfg, run_id, _mapping = _run(
        tmp_path,
        {
            "p1.pdf": lambda p: _body_pdf(
                p, "P1 -11", ("Sja teikningu Q7 001.",)
            ),
        },
    )
    refs = [r for r in _refs(db, run_id) if r["method"] == "body_text_reference_cue"]
    assert [r["normalized_identifier"] for r in refs] == ["Q7001"]
    assert refs[0]["resolution_status"] != RESOLVED_UNIQUE
    r_d1 = [f for f in _findings(db, run_id) if f["rule_id"] == "R-D1"]
    assert r_d1 == []
    evaluations = [
        dict(r)
        for r in db.conn.execute(
            "SELECT outcome, details_json FROM rule_evaluations "
            "WHERE run_id = ? AND rule_id = 'R-D1'",
            (run_id,),
        )
    ]
    assert any(e["outcome"] == EVAL_CLEAN for e in evaluations)


def test_exact_identifier_does_not_partially_match_a_longer_code(tmp_path):
    """``C50.003`` must resolve to itself, never to ``C50.0031``."""

    db, _cfg, run_id, _mapping = _run(
        tmp_path,
        {
            "c50003.pdf": lambda p: _body_pdf(
                p, "C50.003", ("Grunnskilyrdi.",)
            ),
            "c500031.pdf": lambda p: _body_pdf(
                p, "C50.0031", ("Annad skilyrdi.",)
            ),
            "p1.pdf": lambda p: _body_pdf(
                p, "P1 -11", ("Sja almennar skyringar, teikn. C50.003.",)
            ),
        },
    )
    refs = [
        r
        for r in _refs(db, run_id)
        if r["method"] == "body_text_reference_cue"
        and r["normalized_identifier"] == "C50.003"
    ]
    assert len(refs) == 1
    assert refs[0]["resolution_status"] == RESOLVED_UNIQUE
    target = refs[0]["resolved_target_page_uid"]
    target_identity = db.conn.execute(
        "SELECT titleblock_identifier FROM drawing_identities "
        "WHERE run_id = ? AND page_uid = ?",
        (run_id, target),
    ).fetchone()
    assert target_identity is not None
    assert target_identity["titleblock_identifier"] == "C50.003"


def test_ambiguous_exact_reference_is_not_reported_as_missing(tmp_path):
    """Two exact targets are ambiguous: R-D1 must not claim a missing sheet."""

    db, _cfg, run_id, _mapping = _run(
        tmp_path,
        {
            "a.pdf": lambda p: _body_pdf(p, "P0 000", ("Eintak A.",)),
            "b.pdf": lambda p: _body_pdf(p, "P0 000", ("Eintak B.",)),
            "p1.pdf": lambda p: _body_pdf(
                p, "P1 -11", ("Sja teikningu P0 000.",)
            ),
        },
    )
    refs = [r for r in _refs(db, run_id) if r["method"] == "body_text_reference_cue"]
    assert len(refs) == 1
    assert refs[0]["resolution_status"] == AMBIGUOUS
    r_d1 = [f for f in _findings(db, run_id) if f["rule_id"] == "R-D1"]
    assert r_d1 == []


def test_body_reference_contract_and_assistant_agree(tmp_path):
    db, _cfg, run_id, _mapping = _run(
        tmp_path,
        {
            "p1.pdf": lambda p: _body_pdf(
                p, "P1 -11", ("Sja teikningu P0 000.",)
            ),
            "r1.pdf": lambda p: _body_pdf(
                p, "R1 -04", ("Sja teikningu R0 000.",)
            ),
        },
    )
    contract = build_review_contract(db, run_id)
    assert contract["counts"]["total"] == 2
    assert contract["counts"]["phase3"] == 2
    # CONSTRUCTION REVIEW-5 additive projection. A native-only run has no OCR
    # evidence, so the section is present but empty and can never admit anything.
    documentary = contract["ocr_documentary_evidence"]
    assert documentary["admission"] == "not_admitted"
    assert documentary["creates_reference"] is False
    assert documentary["creates_finding"] is False
    assert documentary["creates_relationship"] is False
    assert documentary["comparison_admitted"] is False
    from bim_engine.review_assistant import answer_question

    answer = answer_question(
        contract, "Hversu margar athugasemdir fundust?", project_id="p"
    )
    assert answer["status"] == "answered"
    assert "2" in answer["answer_is"]


# ---------------------------------------------------------------------------
# EV-9A: non-drawing field labels and blank target slots (production pipeline)
# ---------------------------------------------------------------------------


def test_review_id_field_never_becomes_a_drawing_reference(tmp_path):
    db, _cfg, run_id, _mapping = _run(
        tmp_path,
        {
            "field.pdf": lambda p: _body_pdf(
                p, "P1 -11", ("Review ID: 24-28777-01A",)
            ),
        },
    )
    refs = _refs(db, run_id)
    assert not any(
        r["normalized_identifier"] == norm_identifier("24-28777-01A")
        for r in refs
    )


def test_blank_target_slot_never_becomes_a_drawing_reference(tmp_path):
    db, _cfg, run_id, _mapping = _run(
        tmp_path,
        {
            "blank.pdf": lambda p: _body_pdf(
                p, "P1 -11", ("RISER E-1 ON DWG --",)
            ),
        },
    )
    refs = _refs(db, run_id)
    assert not any(
        r["normalized_identifier"] == norm_identifier("E-1") for r in refs
    )


def test_real_target_after_the_cue_is_still_extracted(tmp_path):
    db, _cfg, run_id, _mapping = _run(
        tmp_path,
        {
            "real.pdf": lambda p: _body_pdf(
                p, "P1 -11", ("RISER E-1 ON DWG E-101",)
            ),
        },
    )
    refs = _refs(db, run_id)
    assert any(
        r["normalized_identifier"] == norm_identifier("E-101") for r in refs
    )


def test_wrapped_reference_keeps_the_token_with_its_own_cue(tmp_path):
    # EV-9A-F: a cue at the end of a line (``... og teikningu``) must not drop
    # the earlier A-101, which has its own cue before it. This is the production
    # extract -> index path, not only the unit extractor.
    db, _cfg, run_id, _mapping = _run(
        tmp_path,
        {
            "wrapped.pdf": lambda p: _body_pdf(
                p,
                "P1 -11",
                ("sjá teikningu A-101 og teikningu", "A-102"),
            ),
        },
    )
    refs = _refs(db, run_id)
    assert any(
        r["normalized_identifier"] == norm_identifier("A-101") for r in refs
    )
