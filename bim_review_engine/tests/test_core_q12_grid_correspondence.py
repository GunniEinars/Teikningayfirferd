"""CORE-Q12 — deterministic cross-page grid-system correspondence.

Every grid-evidence test writes real PDFs and drives the production extraction
and indexing path, then calls the production CORE-Q10 classifier through the
production CORE-Q12 projection. No grid classification or correspondence result
is injected into the projection.

The synthetic title block is not always recognised by the production identity
layer, so these rule tests seed the persisted drawing-identity and
shared-section relationship contracts that the production layer writes. The real
44-sheet run exercises the production identity/relationship path end to end (see
``CORE_Q12_CROSS_PAGE_GRID_CORRESPONDENCE_RESULT.md``).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from bim_engine.constants import EDGE_DRAWING_REFERENCES
from bim_engine.grid_correspondence import (
    AMBIGUOUS_OR_COMPETING,
    CORRESPONDENCE_CANDIDATE,
    CORRESPONDENCE_CONFIRMED,
    GRID_CORRESPONDENCE_AUTHORITY,
    GRID_CORRESPONDENCE_VERSION,
    INSUFFICIENT_EVIDENCE,
    RELATIONSHIP_DRAWING_REFERENCE,
    RELATIONSHIP_EXISTING_COMPARISON,
    RELATIONSHIP_SHARED_SECTION,
    UNSUPPORTED,
    build_grid_correspondence,
    load_page_relationship_evidence,
)
from bim_engine.index_store import IndexStore
from tests._core_q12_fixture import (
    MM_PER_PT,
    add_identity_row,
    only_system,
    relationship,
    run_pair,
    top_grid,
)

LABELS = ("A8", "A9", "A10", "A11", "A12")
VALUES = (7380.0, 5820.0, 7400.0, 7580.0)


def _spec(name: str, *, labels=LABELS, values=VALUES, **kwargs) -> dict:
    axes, dims = top_grid(
        labels,
        values,
        start=float(kwargs.pop("start", 150.0)),
        mm_per_pt=float(kwargs.pop("mm_per_pt", MM_PER_PT)),
        reverse=bool(kwargs.pop("reverse", False)),
    )
    spec = {
        "name": name,
        "axes": axes,
        "dimensions": dims,
        "number": f"T-{name}",
    }
    spec.update(kwargs)
    return spec


def _counts(db, run_id: str) -> tuple[int, int, int]:
    comparisons = db.conn.execute(
        "SELECT COUNT(*) FROM visual_comparisons WHERE run_id=?", (run_id,)
    ).fetchone()[0]
    findings = db.conn.execute(
        "SELECT COUNT(*) FROM visual_findings WHERE run_id=?", (run_id,)
    ).fetchone()[0]
    annotations = db.conn.execute(
        "SELECT COUNT(*) FROM dimension_annotations WHERE run_id=?", (run_id,)
    ).fetchone()[0]
    return int(comparisons), int(findings), int(annotations)


def test_confirmed_correspondence_from_real_pdfs(tmp_path) -> None:
    left = _spec("a.pdf")
    right = _spec("b.pdf")
    db, run_id, mapping, projection = run_pair(tmp_path, left, right)
    record = only_system(projection)

    assert record["classification"] == CORRESPONDENCE_CONFIRMED
    assert record["authority"] == GRID_CORRESPONDENCE_AUTHORITY
    assert record["version"] == GRID_CORRESPONDENCE_VERSION
    assert record["shared_axis_labels"] == list(LABELS)
    assert record["shared_span_count"] == 4
    assert len(record["matched_spans"]) == 4
    assert all(
        span["spacing_relative_difference"] <= 0.001
        for span in record["matched_spans"]
    )
    assert record["relationship"]["shared_section_context"] is True
    assert record["relationship"]["shared_target_page_count"] >= 1
    assert record["relationship"]["shared_target_set_witness"]
    witnesses = record["equality_witnesses"]
    assert witnesses["version"] == "1.0.0"
    assert witnesses["project"]["source"] == witnesses["project"]["target"]
    assert witnesses["project"]["source"] == witnesses["project"]["relationship"]
    assert witnesses["discipline"]["source"] == witnesses["discipline"]["target"]
    assert witnesses["discipline"]["source"] == witnesses["discipline"]["relationship"]
    assert witnesses["drawing_identity"]["source"]
    assert witnesses["drawing_identity"]["target"]
    assert record["refusal_reasons"] == []
    assert record["supporting_reasons"]
    assert projection["summary"]["visual_comparisons_created"] == 0
    assert projection["summary"]["visual_findings_created"] == 0
    assert projection["summary"]["subject_identities_created"] == 0
    assert projection["summary"]["review_decisions_created"] == 0
    db.close()


def test_same_grid_without_relationship_is_candidate(tmp_path) -> None:
    db, _run_id, _mapping, projection = run_pair(
        tmp_path, _spec("a.pdf"), _spec("b.pdf"), page_relationships={}
    )
    record = only_system(projection)
    assert record["classification"] == CORRESPONDENCE_CANDIDATE
    assert any("no existing independent page relationship" in item for item in record["limitations"])
    db.close()


def test_different_scale_cohort_is_candidate(tmp_path) -> None:
    left = _spec("a.pdf", scale_label="1:100")
    right = _spec(
        "b.pdf",
        scale_label="1:200",
        mm_per_pt=25.4 / 72.0 * 200.0,
    )
    db, _run_id, _mapping, projection = run_pair(tmp_path, left, right)
    record = only_system(projection)
    assert record["classification"] == CORRESPONDENCE_CANDIDATE
    assert record["shared_span_count"] == 4
    assert any("different declared scale cohorts" in item for item in record["limitations"])
    db.close()


def test_partial_axis_sequence_is_insufficient(tmp_path) -> None:
    left = _spec("a.pdf")
    right = _spec("b.pdf", labels=("A8", "A9"), values=(7380.0,))
    db, _run_id, _mapping, projection = run_pair(tmp_path, left, right)
    record = only_system(projection)
    assert record["classification"] == INSUFFICIENT_EVIDENCE
    assert any("at least 3" in item for item in record["refusal_reasons"])
    db.close()


def test_reversed_view_is_ambiguous(tmp_path) -> None:
    left = _spec("a.pdf")
    right = _spec("b.pdf", reverse=True)
    db, _run_id, _mapping, projection = run_pair(tmp_path, left, right)
    record = only_system(projection)
    assert record["classification"] == AMBIGUOUS_OR_COMPETING
    assert any("opposite stored-coordinate directions" in item for item in record["conflicts"])
    db.close()


def test_rotated_page_is_not_silently_matched(tmp_path) -> None:
    left = _spec("a.pdf")
    right = _spec("b.pdf", rotation=90)
    db, _run_id, _mapping, projection = run_pair(tmp_path, left, right)
    records = projection["systems"]
    assert records
    assert all(record["classification"] == UNSUPPORTED for record in records)
    assert projection["summary"]["confirmed_page_pairs"] == 0
    db.close()


def test_multiple_grid_families_are_ambiguous(tmp_path) -> None:
    axes_a, dims_a = top_grid(("A8", "A9"), (7380.0,), start=150.0)
    axes_b, dims_b = top_grid(("B8", "B9"), (4000.0,), start=850.0)
    left = {
        "name": "a.pdf",
        "axes": axes_a + axes_b,
        "dimensions": dims_a + dims_b,
        "number": "T-001",
    }
    right = _spec("b.pdf", labels=("A8", "A9"), values=(7380.0,))
    db, _run_id, _mapping, projection = run_pair(tmp_path, left, right)
    record = only_system(projection)
    assert record["classification"] == AMBIGUOUS_OR_COMPETING
    assert any("more than one confirmed axis family" in item for item in record["conflicts"])
    db.close()


def test_duplicate_axis_labels_are_refused(tmp_path) -> None:
    axes_a, dims_a = top_grid(("A8", "A9"), (4000.0,), start=150.0)
    axes_b, dims_b = top_grid(("A8", "A9"), (4000.0,), start=650.0)
    left = {
        "name": "a.pdf",
        "axes": axes_a + axes_b,
        "dimensions": dims_a + dims_b,
        "number": "T-001",
    }
    right = _spec("b.pdf", labels=("A8", "A9"), values=(4000.0,))
    db, _run_id, _mapping, projection = run_pair(tmp_path, left, right)
    assert projection["summary"]["confirmed_page_pairs"] == 0
    assert all(
        record["classification"] in (UNSUPPORTED, AMBIGUOUS_OR_COMPETING, INSUFFICIENT_EVIDENCE)
        for record in projection["systems"]
    )
    db.close()


def test_inset_is_ignored_when_confirmed_spans_exist(tmp_path) -> None:
    labels = ("A8", "A9", "A10")
    values = (7380.0, 5820.0)
    axes, dims = top_grid(labels, values, start=150.0)
    second_start = 150.0 + 7380.0 / MM_PER_PT
    second_span = 5820.0 / MM_PER_PT
    inset_value = 5670.0
    inset_span = inset_value / MM_PER_PT
    delta = second_span - inset_span
    inset = {
        "value": inset_value,
        "endpoints": (
            second_start + delta * 0.6,
            second_start + second_span - delta * 0.4,
        ),
        "y": 380.0,
    }
    left = {
        "name": "a.pdf",
        "axes": axes,
        "dimensions": dims + (inset,),
        "number": "T-001",
    }
    right = {
        "name": "b.pdf",
        "axes": axes,
        "dimensions": dims,
        "number": "T-002",
    }
    db, _run_id, _mapping, projection = run_pair(tmp_path, left, right)
    record = only_system(projection)
    assert record["classification"] == CORRESPONDENCE_CONFIRMED
    assert record["shared_span_count"] == 2
    db.close()


def test_inset_only_page_is_not_a_grid_system(tmp_path) -> None:
    grid_value = 5820.0
    span = grid_value / MM_PER_PT
    start = 150.0
    inset_value = 5670.0
    inset_span = inset_value / MM_PER_PT
    delta = span - inset_span
    left = {
        "name": "a.pdf",
        "axes": (
            {"label": "A9", "coord": start, "edge": "top"},
            {"label": "A10", "coord": start + span, "edge": "top"},
        ),
        "dimensions": (
            {
                "value": inset_value,
                "endpoints": (
                    start + delta * 0.6,
                    start + span - delta * 0.4,
                ),
                "y": 250.0,
            },
        ),
        "number": "T-001",
    }
    right = _spec("b.pdf", labels=("A9", "A10"), values=(5820.0,))
    db, _run_id, _mapping, projection = run_pair(tmp_path, left, right)
    assert projection["summary"]["confirmed_page_pairs"] == 0
    assert all(record["classification"] == UNSUPPORTED for record in projection["systems"])
    db.close()


def test_page_wide_ambiguous_observation_blocks_confirmation(tmp_path) -> None:
    labels = ("A8", "A9", "A10")
    values = (7380.0, 5820.0)
    axes, dims = top_grid(labels, values, start=150.0)
    left_axes = (
        {"label": "1", "coord": 200.0, "edge": "left", "label_x": 58.0},
        {"label": "2", "coord": 203.0, "edge": "left", "label_x": 70.0},
        {"label": "3", "coord": 263.0, "edge": "left", "label_x": 58.0},
    )
    vertical = {
        "value": 2225.0,
        "endpoints": (200.0, 263.0),
        "y": 100.0,
        "vertical": True,
    }
    left = {
        "name": "a.pdf",
        "axes": axes + left_axes,
        "dimensions": dims + (vertical,),
        "number": "T-001",
    }
    right = {
        "name": "b.pdf",
        "axes": axes,
        "dimensions": dims,
        "number": "T-002",
    }
    db, _run_id, _mapping, projection = run_pair(tmp_path, left, right)
    record = only_system(projection)
    assert record["classification"] == AMBIGUOUS_OR_COMPETING
    assert any(
        "unresolved axis-identity observation with no resolved axis pair" in item
        for item in record["conflicts"]
    )
    db.close()


def test_stale_source_is_insufficient(tmp_path) -> None:
    db, _run_id, _mapping, projection = run_pair(
        tmp_path, _spec("a.pdf"), _spec("b.pdf"), stale_source_name="a.pdf"
    )
    record = only_system(projection)
    assert record["classification"] == INSUFFICIENT_EVIDENCE
    assert any("source document changed" in item for item in record["refusal_reasons"])
    db.close()


def test_ocr_identity_authority_is_insufficient(tmp_path) -> None:
    db, _run_id, _mapping, projection = run_pair(
        tmp_path,
        _spec("a.pdf", text_evidence_origin="ocr"),
        _spec("b.pdf"),
    )
    record = only_system(projection)
    assert record["classification"] == INSUFFICIENT_EVIDENCE
    assert any("not native" in item for item in record["refusal_reasons"])
    db.close()


def test_missing_field_origins_is_candidate(tmp_path) -> None:
    db, _run_id, _mapping, projection = run_pair(
        tmp_path,
        _spec("a.pdf", field_origins={}),
        _spec("b.pdf"),
    )
    record = only_system(projection)
    assert record["classification"] == CORRESPONDENCE_CANDIDATE
    assert any(
        "not recorded as native" in item
        for item in record["limitations"] + record["refusal_reasons"]
    )
    db.close()


def test_identity_ambiguity_is_ambiguous(tmp_path) -> None:
    db, _run_id, _mapping, projection = run_pair(
        tmp_path,
        _spec("a.pdf", identity_ambiguity="competing admitted title-block identifiers"),
        _spec("b.pdf"),
    )
    record = only_system(projection)
    assert record["classification"] == AMBIGUOUS_OR_COMPETING
    assert any("ambiguous/competing drawing identity" in item for item in record["conflicts"])
    db.close()


def test_different_project_is_not_confirmed(tmp_path) -> None:
    db, _run_id, _mapping, projection = run_pair(
        tmp_path,
        _spec("a.pdf", project_number="11111"),
        _spec("b.pdf", project_number="22222"),
    )
    record = only_system(projection)
    assert record["classification"] in (AMBIGUOUS_OR_COMPETING, UNSUPPORTED)
    assert projection["summary"]["confirmed_page_pairs"] == 0
    db.close()


def test_explicit_pair_without_shared_system_is_unsupported(tmp_path) -> None:
    left = _spec("a.pdf", labels=("A8", "A9", "A10"), values=(7380.0, 5820.0))
    right = _spec(
        "b.pdf",
        labels=("B8", "B9", "B10"),
        values=(7380.0, 5820.0),
    )
    db, _run_id, _mapping, projection = run_pair(tmp_path, left, right)
    assert len(projection["systems"]) == 1
    assert projection["systems"][0]["classification"] == UNSUPPORTED
    db.close()


def test_read_only_and_deterministic(tmp_path) -> None:
    left = _spec("a.pdf")
    right = _spec("b.pdf")
    db, run_id, _mapping, first = run_pair(
        tmp_path, left, right, page_relationships={}
    )
    before = _counts(db, run_id)
    second = build_grid_correspondence(db, run_id, page_relationships={})
    after = _counts(db, run_id)
    assert before == after
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)
    db.close()



def _seed_visual_run(db, run_id: str) -> str:
    visual_run_id = f"vr-{run_id}"
    db.conn.execute(
        "INSERT OR IGNORE INTO visual_runs ("
        "visual_run_id, run_id, phase, status, prompt_version, "
        "response_schema_version, visual_rule_version, engine_version, schema_version"
        ") VALUES (?,?,?,?,?,?,?,?,?)",
        (
            visual_run_id,
            run_id,
            "full",
            "completed",
            "q12-test",
            "q12-test",
            "q12-test",
            "q12-test",
            18,
        ),
    )
    db.conn.commit()
    return visual_run_id


def _insert_comparison(
    db,
    run_id: str,
    source: str,
    target: str,
    payload: dict,
) -> None:
    visual_run_id = _seed_visual_run(db, run_id)
    db.conn.execute(
        "INSERT INTO visual_comparisons ("
        "visual_run_id, run_id, source_page_uid, target_page_uid, outcome, "
        "deterministic_json, created_at"
        ") VALUES (?,?,?,?,?,?,?)",
        (
            visual_run_id,
            run_id,
            source,
            target,
            "equal",
            json.dumps(payload),
            datetime.now(timezone.utc).isoformat(),
        ),
    )
    db.conn.commit()


def _shared_section_payload(project: str = "77031") -> dict:
    return {
        "source_project": project,
        "target_project": project,
        "relationship": {
            "edge_basis": "shared_section_reference_context",
            "shared_context_basis": "same_section_or_detail_reference",
            "shared_target_page_uids": ["section-target"],
            "project": project,
            "discipline": "BURÐARVIRKI",
        },
    }


def test_fused_text_origin_is_insufficient(tmp_path) -> None:
    db, _run_id, _mapping, projection = run_pair(
        tmp_path, _spec("a.pdf", text_evidence_origin="fused"), _spec("b.pdf")
    )
    record = only_system(projection)
    assert record["classification"] == INSUFFICIENT_EVIDENCE
    assert any("fused" in item and "not native" in item for item in record["refusal_reasons"])
    db.close()


def test_fused_titleblock_origin_is_insufficient(tmp_path) -> None:
    db, _run_id, _mapping, projection = run_pair(
        tmp_path,
        _spec("a.pdf", titleblock_evidence_origin="fused"),
        _spec("b.pdf"),
    )
    record = only_system(projection)
    assert record["classification"] == INSUFFICIENT_EVIDENCE
    assert any("identity is OCR-only/fused" in item for item in record["refusal_reasons"])
    db.close()


def test_ocr_project_number_does_not_borrow_native_project_name(tmp_path) -> None:
    db, _run_id, _mapping, projection = run_pair(
        tmp_path,
        _spec(
            "a.pdf",
            field_origins={
                "project_number": "ocr",
                "project": "native",
                "discipline": "native",
                "drawing_number": "native",
            },
        ),
        _spec("b.pdf"),
    )
    record = only_system(projection)
    assert record["classification"] == INSUFFICIENT_EVIDENCE
    assert any(
        "project_number field authority is ocr" in item
        for item in record["refusal_reasons"]
    )
    db.close()


def test_fused_project_number_does_not_borrow_native_project_name(tmp_path) -> None:
    db, _run_id, _mapping, projection = run_pair(
        tmp_path,
        _spec(
            "a.pdf",
            field_origins={
                "project_number": "fused",
                "project": "native",
                "discipline": "native",
                "drawing_number": "native",
            },
        ),
        _spec("b.pdf"),
    )
    record = only_system(projection)
    assert record["classification"] == INSUFFICIENT_EVIDENCE
    assert any(
        "project_number field authority is fused" in item
        for item in record["refusal_reasons"]
    )
    db.close()


def test_ocr_drawing_number_is_insufficient(tmp_path) -> None:
    db, _run_id, _mapping, projection = run_pair(
        tmp_path,
        _spec(
            "a.pdf",
            field_origins={
                "project_number": "native",
                "project": "native",
                "discipline": "native",
                "drawing_number": "ocr",
            },
        ),
        _spec("b.pdf"),
    )
    record = only_system(projection)
    assert record["classification"] == INSUFFICIENT_EVIDENCE
    assert any(
        "drawing_number field authority is ocr" in item
        for item in record["refusal_reasons"]
    )
    db.close()


def test_ocr_only_titleblock_identity_is_insufficient(tmp_path) -> None:
    db, _run_id, _mapping, projection = run_pair(
        tmp_path,
        _spec("a.pdf", ocr_only_titleblock_identity=True),
        _spec("b.pdf"),
    )
    record = only_system(projection)
    assert record["classification"] == INSUFFICIENT_EVIDENCE
    assert any("OCR-only/fused" in item for item in record["refusal_reasons"])
    db.close()


def test_real_filename_only_producer_state_is_candidate(tmp_path) -> None:
    """The real persisted state carries no title-block evidence.

    ``agreement="filename_only"`` with ``titleblock_evidence_origin="none"`` and
    ``ocr_only_titleblock_identity=False`` is the conservative CANDIDATE case:
    the title-block origin is unproven, so the filename cannot establish native
    correspondence.
    """
    db, _run_id, _mapping, projection = run_pair(
        tmp_path,
        _spec("a.pdf", identity_agreement="filename_only"),
        _spec("b.pdf"),
    )
    record = only_system(projection)
    assert record["classification"] == CORRESPONDENCE_CANDIDATE
    filename_auth = next(
        authority
        for authority in (
            record["source_authority"],
            record["target_authority"],
        )
        if authority["identity_agreement"] == "filename_only"
    )
    assert filename_auth["titleblock_evidence_origin"] == "none"
    assert filename_auth["ocr_only_titleblock_identity"] is False
    assert any(
        "title-block identity origin is not recorded as native" in item
        for item in record["limitations"] + record["refusal_reasons"]
    )
    db.close()


def test_filename_only_with_contradictory_native_titleblock_is_insufficient(
    tmp_path,
) -> None:
    """Adversarial inconsistent-contract case: native origin + filename-only.

    This state cannot be produced by the real producer (a native title-block
    identity would not agree with the filename only), so it is retained only as
    an explicit contract contradiction test.
    """
    db, _run_id, _mapping, projection = run_pair(
        tmp_path,
        _spec(
            "a.pdf",
            identity_agreement="filename_only",
            titleblock_evidence_origin="native",
            field_origins={
                "project_number": "native",
                "project": "native",
                "discipline": "native",
                "drawing_number": "native",
            },
        ),
        _spec("b.pdf"),
    )
    record = only_system(projection)
    assert record["classification"] == INSUFFICIENT_EVIDENCE
    assert any("filename-only" in item for item in record["refusal_reasons"])
    db.close()


def test_missing_project_number_is_candidate_not_confirmed(tmp_path) -> None:
    db, _run_id, _mapping, projection = run_pair(
        tmp_path,
        _spec("a.pdf", include_project_number=False),
        _spec("b.pdf"),
    )
    record = only_system(projection)
    assert record["classification"] == CORRESPONDENCE_CANDIDATE
    assert any(
        "no single usable project number" in item
        for item in record["limitations"] + record["refusal_reasons"]
    )
    assert not any(
        "project/discipline agreement" in item
        for item in record["independent_support"]
    )
    db.close()


def test_conflicting_project_numbers_are_ambiguous(tmp_path) -> None:
    db, _run_id, _mapping, projection = run_pair(
        tmp_path,
        _spec("a.pdf", project_numbers=("77031", "88031")),
        _spec("b.pdf"),
    )
    record = only_system(projection)
    assert record["classification"] == AMBIGUOUS_OR_COMPETING
    assert any("more than one different project number" in item for item in record["conflicts"])
    db.close()


def test_equivalent_normalized_project_numbers_confirm(tmp_path) -> None:
    db, _run_id, _mapping, projection = run_pair(
        tmp_path,
        _spec("a.pdf", project_numbers=("77 031",)),
        _spec("b.pdf", project_numbers=("77031",)),
    )
    record = only_system(projection)
    assert record["classification"] == CORRESPONDENCE_CONFIRMED
    db.close()


def test_mention_only_relationship_is_candidate(tmp_path) -> None:
    db, run_id, mapping, _projection = run_pair(
        tmp_path, _spec("a.pdf"), _spec("b.pdf"), page_relationships={}
    )
    pair = frozenset((mapping["a.pdf"], mapping["b.pdf"]))
    projection = build_grid_correspondence(
        db,
        run_id,
        page_pairs=[(mapping["a.pdf"], mapping["b.pdf"])],
        page_relationships={
            pair: {
                "bases": ["resolved_drawing_mention"],
                "shared_target_page_uids": [],
                "shared_target_identifiers": [],
                "project_values": ["77031"],
                "discipline_values": ["BURÐARVIRKI"],
                "comparison_count": 1,
                "details": [{"source": "cross_drawing_graph", "edge_type": "drawing_mentions"}],
                "graph_error": None,
            }
        },
    )
    record = only_system(projection)
    assert record["classification"] == CORRESPONDENCE_CANDIDATE
    assert any("weaker relationship basis" in item for item in record["limitations"])
    db.close()


def test_relationship_loader_transitive_shared_section(tmp_path) -> None:
    left = _spec("a.pdf")
    right = _spec("b.pdf")
    db, run_id, mapping, _projection = run_pair(
        tmp_path, left, right, page_relationships={}
    )
    a = mapping["a.pdf"]
    b = mapping["b.pdf"]
    _insert_comparison(db, run_id, a, "section-target", _shared_section_payload())
    _insert_comparison(db, run_id, b, "section-target", _shared_section_payload())
    evidence = load_page_relationship_evidence(db, run_id)
    record = evidence[frozenset((a, b))]
    assert RELATIONSHIP_SHARED_SECTION in record["bases"]
    assert record["comparison_count"] == 0
    assert record["project_values"] == ["77031"]
    db.close()


def test_relationship_loader_comparison_payload(tmp_path) -> None:
    db, run_id, mapping, _projection = run_pair(
        tmp_path, _spec("a.pdf"), _spec("b.pdf"), page_relationships={}
    )
    a = mapping["a.pdf"]
    b = mapping["b.pdf"]
    _insert_comparison(db, run_id, a, b, _shared_section_payload())
    evidence = load_page_relationship_evidence(db, run_id)
    record = evidence[frozenset((a, b))]
    assert RELATIONSHIP_EXISTING_COMPARISON in record["bases"]
    assert RELATIONSHIP_SHARED_SECTION in record["bases"]
    assert record["comparison_count"] == 1
    db.close()


def test_relationship_loader_drawing_reference_graph(tmp_path) -> None:
    db, run_id, mapping, _projection = run_pair(
        tmp_path, _spec("a.pdf"), _spec("b.pdf"), page_relationships={}
    )
    a = mapping["a.pdf"]
    b = mapping["b.pdf"]
    store = IndexStore(db)
    src = store.upsert_node(run_id, "page", a, a, a, None)
    dst = store.upsert_node(run_id, "page", b, b, b, None)
    store.add_edge(
        run_id,
        EDGE_DRAWING_REFERENCES,
        src,
        dst,
        "direct",
        1.0,
        None,
        None,
        src_key=a,
        dst_key=b,
    )
    evidence = load_page_relationship_evidence(db, run_id)
    record = evidence[frozenset((a, b))]
    assert RELATIONSHIP_DRAWING_REFERENCE in record["bases"]
    db.close()


def test_180_degree_rotation_is_not_confirmed(tmp_path) -> None:
    db, _run_id, _mapping, projection = run_pair(
        tmp_path, _spec("a.pdf"), _spec("b.pdf", rotation=180)
    )
    assert projection["summary"]["confirmed_page_pairs"] == 0
    assert all(record["classification"] != CORRESPONDENCE_CONFIRMED for record in projection["systems"])
    db.close()


def test_equal_printed_values_with_mismatched_spacing_are_ambiguous(tmp_path) -> None:
    left = _spec("a.pdf", mm_per_pt=MM_PER_PT * 1.0009)
    right = _spec("b.pdf", mm_per_pt=MM_PER_PT * 0.9991)
    db, _run_id, _mapping, projection = run_pair(tmp_path, left, right)
    record = only_system(projection)
    assert record["classification"] == AMBIGUOUS_OR_COMPETING
    assert any("spacings disagree" in item for item in record["conflicts"])
    db.close()


def test_same_family_disjoint_axis_sequences_are_candidate(tmp_path) -> None:
    axes_a, dims_a = top_grid(("A8", "A9", "A10"), (7380.0, 5820.0))
    axes_b, dims_b = top_grid(("A12", "A13", "A14"), (7400.0, 7580.0), start=700.0)
    left = {
        "name": "a.pdf",
        "axes": axes_a + axes_b,
        "dimensions": dims_a + dims_b,
        "number": "T-001",
    }
    right = _spec("b.pdf", labels=("A8", "A9", "A10"), values=(7380.0, 5820.0))
    db, _run_id, _mapping, projection = run_pair(tmp_path, left, right)
    record = only_system(projection)
    assert record["classification"] == CORRESPONDENCE_CANDIDATE
    assert any("axis sequence has a gap" in item for item in record["limitations"])
    db.close()


def test_duplicate_label_on_other_border_does_not_block(tmp_path) -> None:
    axes_top, dims_top = top_grid(("A8", "A9", "A10"), (7380.0, 5820.0))
    axes_left, dims_left = top_grid(
        ("A8", "A9"), (4000.0,), start=150.0
    )
    left_axes = axes_top + tuple(
        {**item, "edge": "left"} for item in axes_left
    )
    right = _spec("b.pdf", labels=("A8", "A9", "A10"), values=(7380.0, 5820.0))
    db, _run_id, _mapping, projection = run_pair(
        tmp_path,
        {
            "name": "a.pdf",
            "axes": left_axes,
            "dimensions": dims_top,
            "number": "T-001",
        },
        right,
    )
    record = only_system(projection)
    assert record["classification"] == CORRESPONDENCE_CONFIRMED
    db.close()


def test_missing_identity_row_is_candidate(tmp_path) -> None:
    db, _run_id, _mapping, projection = run_pair(
        tmp_path,
        _spec("a.pdf"),
        _spec("b.pdf"),
        seed_identities=False,
    )
    record = only_system(projection)
    assert record["classification"] == CORRESPONDENCE_CANDIDATE
    assert any(
        "identity" in item or "native" in item
        for item in record["limitations"] + record["refusal_reasons"]
    )
    db.close()


def test_competing_identity_rows_are_ambiguous(tmp_path) -> None:
    db, run_id, mapping, _projection = run_pair(
        tmp_path, _spec("a.pdf"), _spec("b.pdf"), page_relationships={}
    )
    add_identity_row(
        db,
        run_id,
        mapping["a.pdf"],
        identifier="T-other",
        agreement="agree",
    )
    projection = build_grid_correspondence(
        db,
        run_id,
        page_pairs=[(mapping["a.pdf"], mapping["b.pdf"])],
        page_relationships={
            frozenset((mapping["a.pdf"], mapping["b.pdf"])): relationship()
        },
    )
    record = only_system(projection)
    assert record["classification"] == AMBIGUOUS_OR_COMPETING
    assert any("ambiguous/competing drawing identity" in item for item in record["conflicts"])
    db.close()


def test_expected_source_match_confirms(tmp_path) -> None:
    db, _run_id, mapping, _projection = run_pair(
        tmp_path, _spec("a.pdf"), _spec("b.pdf"), expected_source_sha256={}
    )
    expected = {
        page_uid: db.conn.execute(
            "SELECT rf.sha256 FROM run_pages rp JOIN run_files rf "
            "ON rf.run_file_id=rp.run_file_id WHERE rp.page_uid=?",
            (page_uid,),
        ).fetchone()[0]
        for page_uid in mapping.values()
    }
    projection = build_grid_correspondence(
        db,
        _run_id,
        page_pairs=[(mapping["a.pdf"], mapping["b.pdf"])],
        page_relationships={
            frozenset((mapping["a.pdf"], mapping["b.pdf"])): relationship()
        },
        expected_source_sha256=expected,
    )
    record = only_system(projection)
    assert record["classification"] == CORRESPONDENCE_CONFIRMED
    assert record["expected_source_check"]["source_matches"] is True
    assert record["expected_source_check"]["target_matches"] is True
    db.close()


def test_shared_section_basis_without_targets_is_candidate(tmp_path) -> None:
    db, run_id, mapping, _projection = run_pair(
        tmp_path, _spec("a.pdf"), _spec("b.pdf"), page_relationships={}
    )
    pair = frozenset((mapping["a.pdf"], mapping["b.pdf"]))
    projection = build_grid_correspondence(
        db,
        run_id,
        page_pairs=[(mapping["a.pdf"], mapping["b.pdf"])],
        page_relationships={pair: relationship(targets=())},
    )
    record = only_system(projection)
    assert record["classification"] == CORRESPONDENCE_CANDIDATE
    assert any(
        "no shared target page evidence" in item for item in record["limitations"]
    )
    db.close()


def test_shared_section_basis_without_identifiers_is_candidate(tmp_path) -> None:
    db, run_id, mapping, _projection = run_pair(
        tmp_path, _spec("a.pdf"), _spec("b.pdf"), page_relationships={}
    )
    pair = frozenset((mapping["a.pdf"], mapping["b.pdf"]))
    projection = build_grid_correspondence(
        db,
        run_id,
        page_pairs=[(mapping["a.pdf"], mapping["b.pdf"])],
        page_relationships={pair: relationship(identifiers=())},
    )
    record = only_system(projection)
    assert record["classification"] == CORRESPONDENCE_CANDIDATE
    assert any(
        "names no printed shared section/detail identifier" in item
        for item in record["limitations"]
    )
    db.close()


def test_shared_target_including_a_compared_page_is_candidate(tmp_path) -> None:
    db, run_id, mapping, _projection = run_pair(
        tmp_path, _spec("a.pdf"), _spec("b.pdf"), page_relationships={}
    )
    pair = frozenset((mapping["a.pdf"], mapping["b.pdf"]))
    projection = build_grid_correspondence(
        db,
        run_id,
        page_pairs=[(mapping["a.pdf"], mapping["b.pdf"])],
        page_relationships={pair: relationship(targets=(mapping["a.pdf"],))},
    )
    record = only_system(projection)
    assert record["classification"] == CORRESPONDENCE_CANDIDATE
    assert any(
        "includes one of the compared pages" in item for item in record["limitations"]
    )
    db.close()


@pytest.mark.parametrize("discipline", ["N/A", "NA", "---", "UNKNOWN", "TBD", ""])
def test_placeholder_or_empty_discipline_is_candidate(tmp_path, discipline) -> None:
    db, _run_id, _mapping, projection = run_pair(
        tmp_path,
        _spec("a.pdf", discipline=discipline),
        _spec("b.pdf"),
    )
    record = only_system(projection)
    assert record["classification"] == CORRESPONDENCE_CANDIDATE
    assert any(
        "not usable discipline authority" in item
        for item in record["limitations"] + record["refusal_reasons"]
    )
    db.close()


def test_placeholder_relationship_discipline_is_candidate(tmp_path) -> None:
    db, run_id, mapping, _projection = run_pair(
        tmp_path, _spec("a.pdf"), _spec("b.pdf"), page_relationships={}
    )
    pair = frozenset((mapping["a.pdf"], mapping["b.pdf"]))
    projection = build_grid_correspondence(
        db,
        run_id,
        page_pairs=[(mapping["a.pdf"], mapping["b.pdf"])],
        page_relationships={pair: relationship(discipline="N/A")},
    )
    record = only_system(projection)
    assert record["classification"] == CORRESPONDENCE_CANDIDATE
    assert any(
        "one usable canonical project and one usable discipline" in item
        for item in record["limitations"]
    )
    db.close()


@pytest.mark.parametrize("identifier", ["---", "N/A", "0000"])
def test_placeholder_printed_identifier_is_candidate(tmp_path, identifier) -> None:
    db, _run_id, _mapping, projection = run_pair(
        tmp_path,
        _spec("a.pdf", number=identifier),
        _spec("b.pdf"),
    )
    record = only_system(projection)
    assert record["classification"] == CORRESPONDENCE_CANDIDATE
    assert any(
        "printed drawing identifier is placeholder" in item
        for item in record["limitations"] + record["refusal_reasons"]
    )
    db.close()


def test_label_without_grid_line_is_same_pair_unresolved_not_page_wide(
    tmp_path,
) -> None:
    """Production reproduction of ``insufficient_grid_system_scope``.

    The A7 label has no native grid line, so the A7-A8 dimension is an
    unresolved same-pair reading. It does not block the independently confirmed
    A8-A12 system, because A7 is not part of that confirmed system.
    """
    labels = LABELS
    values = VALUES
    start = 350.0
    axes, dims = top_grid(labels, values, start=start)
    gap_value = 5000.0
    a7 = start - gap_value / MM_PER_PT
    left_axes = (
        {"label": "A7", "coord": a7, "edge": "top", "line": False},
    ) + axes
    left_dims = (
        {"value": gap_value, "endpoints": (a7, start), "y": 380.0},
    ) + dims
    left = {
        "name": "a.pdf",
        "axes": left_axes,
        "dimensions": left_dims,
        "number": "T-001",
    }
    right = _spec("b.pdf")
    db, _run_id, _mapping, projection = run_pair(tmp_path, left, right)
    record = only_system(projection)
    assert record["classification"] == CORRESPONDENCE_CONFIRMED
    assert record["source_unresolved_page_wide"] is False
    statuses = {
        str(observation.get("status"))
        for observation in record["source_unresolved_observations"]
    }
    assert "insufficient_grid_system_scope" in statuses
    observed_pairs = {
        tuple(observation.get("axis_pair") or ())
        for observation in record["source_unresolved_observations"]
        if observation.get("status") == "insufficient_grid_system_scope"
    }
    assert ("A7", "A8") in observed_pairs
    db.close()


def test_insufficient_grid_scope_is_an_unresolved_state() -> None:
    from bim_engine.grid_axes import STATUS_INSUFFICIENT_SCOPE
    from bim_engine.grid_correspondence import _UNRESOLVED_STATUSES

    assert STATUS_INSUFFICIENT_SCOPE in _UNRESOLVED_STATUSES
