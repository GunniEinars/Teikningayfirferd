"""Stage 4B-2 — ordinary V1 reuse of the deterministic type-level comparison.

The primary cases enter through real synthetic PDFs, the production
extraction/indexing/reconciliation path and the production detection controller.
Only the narrow comparator-contract cases (direction/property mismatch) call
``compare_dimension_pairs`` directly, because a single-axis fixture would itself
be quarantined by the native extractor and could not prove a supported-vs-
unsupported-direction distinction.

Non-claims: these are synthetic fixtures. They prove the integration contract,
not engineering accuracy on customer drawings, instance-level correspondence or
any OCR/provider behaviour.
"""

from __future__ import annotations

import json
import time
import tracemalloc
from dataclasses import replace
from pathlib import Path

import fitz
import pytest

from bim_engine.config import Config
from bim_engine.constants import (
    CSTATE_COMPARABLE_DIFFERENT,
    CSTATE_COMPARABLE_EQUAL,
    CSTATE_NOT_COMPARABLE,
    DIM_BASIS_NATIVE_TAGGED_CHAIN,
    EDGE_SHARED_ELEMENT_MARK,
    VALID_OK,
)
from bim_engine.cross_drawing import build_cross_drawing_graph
from bim_engine.detection import DetectionController
from bim_engine.drawing_model import build_collection_model
from bim_engine.orchestrator import build_evidence_snapshot, run_from_plan
from bim_engine.report_pdf import (
    ReportOptions,
    build_review_report_pdf,
    collect_report_data,
)
from bim_engine.review_contract import build_review_contract
from bim_engine.skill_dimension import (
    DimensionObservation,
    compare_dimension_pairs,
)
from bim_engine.specialist_planning import plan_specialist_work
from bim_engine.v2_comparison import persist_dimension_comparisons
from tests._pdf_fixture import run_pdf_run

W, H = 1191.0, 842.0
MM_PER_PT_1_50 = 25.4 / 72.0 * 50.0


def _tagged_column_pdf(
    path: Path,
    *,
    number: str,
    size: int = 500,
    mark: str = "S2",
    include_mark: bool = True,
    include_leader: bool = True,
    include_mm: bool = True,
    include_note: bool = True,
    project: str = "77031",
    issue: str = "A",
    include_project: bool = True,
    include_issue: bool = True,
    extra_revision: str | None = None,
    footprints: int = 1,
) -> Path:
    """A real synthetic sheet with one or more bound column chains.

    The title-block layout is deliberate: the production label-slot parser needs
    enough separation for ``drawing_number``, ``project_number`` and ``issue`` to
    remain distinct fields. Nothing here writes production data.
    """

    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    page.insert_text((60.0, 180.0), "Allar viddir i mm nema annad se tekid fram.", fontsize=9.0)
    if include_note:
        page.insert_text(
            (60.0, 194.0),
            "Steyptar súlur S1 til S11 eru sýndar á teikningum.",
            fontsize=9.0,
        )
    page.insert_text((60.0, 210.0), "Steypuhulur:", fontsize=9.0)
    page.insert_text((60.0, 226.0), "Veggir að innanverðu: 30 mm", fontsize=9.0)

    page.insert_text((900.0, 560.0), "Nr. teikningar:", fontsize=8.0)
    page.insert_text((900.0, 574.0), number, fontsize=12.0)
    if include_project:
        page.insert_text((900.0, 596.0), "Verknúmer:", fontsize=8.0)
        page.insert_text((900.0, 610.0), project, fontsize=12.0)
    if include_issue:
        page.insert_text((1060.0, 596.0), "Útgáfa:", fontsize=8.0)
        page.insert_text((1060.0, 610.0), issue, fontsize=12.0)
    if extra_revision is not None:
        page.insert_text((1060.0, 560.0), "Revision:", fontsize=8.0)
        page.insert_text((1060.0, 574.0), extra_revision, fontsize=12.0)
    page.insert_text((900.0, 632.0), "Tegund teikningar:", fontsize=8.0)
    page.insert_text((900.0, 646.0), "Grunnmynd", fontsize=11.0)
    page.insert_text((1060.0, 632.0), "Mælikvarði@A1:", fontsize=8.0)
    page.insert_text((1060.0, 646.0), "1:50", fontsize=12.0)
    if include_mm:
        page.insert_text((950.0, 780.0), "5000 mm", fontsize=8.0)

    outer = 750.0
    for index in range(max(1, footprints)):
        half = size / 2.0 / MM_PER_PT_1_50
        x1 = 400.0 + index * 260.0
        x2 = x1 + 2.0 * half
        y1 = 300.0
        y2 = y1 + 2.0 * half
        if include_mark:
            page.insert_text((x1 - 40.0, 340.0), mark, fontsize=7.6)
        for a, b in (
            ((x1, y1), (x2, y1)),
            ((x2, y1), (x2, y2)),
            ((x2, y2), (x1, y2)),
            ((x1, y2), (x1, y1)),
        ):
            page.draw_line(a, b, width=0.99, dashes="[5.669 5.669] 0", color=(0, 0, 0))
        if include_mark and include_leader:
            page.draw_line(
                (x1 - 20.0, 340.0),
                (x1, y1),
                width=0.99,
                dashes="[5.669 5.669] 0",
                color=(0, 0, 0),
            )

        def chain(axis: str, low: float, high: float, middle: float, fixed: float) -> None:
            boundaries = [
                low - outer / MM_PER_PT_1_50,
                low,
                high,
                high + outer / MM_PER_PT_1_50,
            ]
            values = (str(int(outer)), str(int(middle)), str(int(outer)))
            for value, lo, hi in zip(values, boundaries[:3], boundaries[1:]):
                mid = (lo + hi) / 2.0
                if axis == "x":
                    page.insert_text((mid - 8.0, fixed + 4.0), value, fontsize=7.6)
                else:
                    page.insert_text(
                        (fixed + 4.0, mid + 6.0), value, fontsize=7.6, rotate=90
                    )
            for boundary in boundaries:
                if axis == "x":
                    page.draw_line(
                        (boundary - 2.0, fixed + 8.0),
                        (boundary + 2.0, fixed + 4.0),
                        width=0.8,
                    )
                else:
                    page.draw_line(
                        (fixed - 6.0, boundary + 2.0),
                        (fixed - 2.0, boundary - 2.0),
                        width=0.8,
                    )

        chain("x", x1, x2, size, fixed=360.0)
        chain("y", y1, y2, size, fixed=380.0)

    doc.save(str(path))
    doc.close()
    return path


def _fixture(tmp_path: Path, *, a: dict, b: dict):
    db, cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda p: _tagged_column_pdf(p, number="21031-TC-902-20000-1-00-A41", **a),
            "b.pdf": lambda p: _tagged_column_pdf(p, number="21031-TC-902-20000-1-00-A42", **b),
        },
    )
    return db, cfg, run_id, mapping


def _detect(db, cfg: Config, run_id: str, *, enabled: bool = True):
    return DetectionController(
        db, replace(cfg, native_dimension_comparison_enabled=enabled)
    ).detect(run_id)


def _is_project_property(row: dict) -> bool:
    try:
        payload = json.loads(row.get("deterministic_json") or "{}")
    except Exception:
        return False
    return payload.get("pipeline") == "v1_project_property"


def _visual_rows(db, run_id: str, table: str):
    rows = [
        dict(row)
        for row in db.conn.execute(
            f"SELECT * FROM {table} WHERE run_id = ? ORDER BY 1", (run_id,)
        )
    ]
    if table == "visual_comparisons":
        # CONSTRUCTION REVIEW-3 adds a legitimate project-property pass to the
        # same native comparison container. These tests exercise the V1
        # type-level dimension comparison only.
        rows = [row for row in rows if not _is_project_property(row)]
    return rows


def _type_level_comparison_count(contract: dict) -> int:
    return len(
        [
            item
            for item in contract["comparisons"]["items"]
            if item.get("scope") == "type_level"
        ]
    )


def _comparison_details(db, run_id: str):
    return [
        (row["comparison_state"], json.loads(row["deterministic_json"]))
        for row in db.conn.execute(
            "SELECT comparison_state, deterministic_json FROM visual_comparisons "
            "WHERE run_id = ? ORDER BY comparison_id",
            (run_id,),
        )
        if not _is_project_property(dict(row))
    ]


def test_same_marked_type_same_dimension_is_a_completed_equal_comparison(tmp_path):
    db, cfg, run_id, _ = _fixture(tmp_path, a={"size": 500}, b={"size": 500})
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["status"] == "completed"
    assert report["equal_comparisons"] == 2
    assert report["different_comparisons"] == 0
    assert report["advisory_candidates"] == 0
    assert report["findings_inserted"] == 0
    assert _visual_rows(db, run_id, "visual_findings") == []
    details = _comparison_details(db, run_id)
    assert len(details) == 2
    assert {state for state, _ in details} == {CSTATE_COMPARABLE_EQUAL}
    for _state, detail in details:
        assert detail["comparison_pipeline"] == "v1_native"
        assert detail["scope"] == "type_level"
        assert detail["correspondence_basis"] == (
            "explicit_element_mark+shared_element_mark_edge"
        )
        assert detail["source"]["direction"] in {"horizontal", "vertical"}
    contract = build_review_contract(db, run_id)
    assert _type_level_comparison_count(contract) == 2
    assert contract["counts"]["visual"] == 0
    assert outcome.analysis_coverage["status"] == "analyzed_with_no_reportable_findings"
    db.conn.close()


def test_grounded_different_dimension_is_one_advisory_candidate_per_property(tmp_path):
    db, cfg, run_id, _ = _fixture(tmp_path, a={"size": 500}, b={"size": 550})
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["different_comparisons"] == 2
    assert report["advisory_candidates"] == 2
    assert report["findings_inserted"] == 2

    findings = _visual_rows(db, run_id, "visual_findings")
    assert len(findings) == 2
    for finding in findings:
        assert finding["category"] == "conflicting_dimension"
        assert finding["severity"] == "inquiry"
        assert "gerðarstig" in finding["title_is"]
        comparison = json.loads(finding["comparison_json"])
        assert comparison["scope"] == "type_level"
        assert comparison["pipeline"] == "v1_native"
        assert comparison["element_type"] == "column"
        assert comparison["source_revision"] == "A"
        assert comparison["target_revision"] == "A"
        assert comparison["source_project"] == "77031"
        assert comparison["target_project"] == "77031"
        assert comparison["source"]["value"] in {500.0, 550.0}
        assert comparison["target"]["value"] in {500.0, 550.0}
        assert comparison["source_value"] in {500.0, 550.0}
        assert comparison["target_value"] in {500.0, 550.0}
        assert comparison["source_unit"] == comparison["target_unit"] == "mm"
        assert comparison["source"]["unit"] == "mm"
        assert comparison["target"]["unit"] == "mm"
        assert abs(comparison["delta"]) == 50.0
        assert comparison["source"]["pdf_x"] is not None
        assert comparison["source"]["pdf_y"] is not None
        assert comparison["target"]["pdf_x"] is not None
        assert comparison["target"]["pdf_y"] is not None
        assert comparison["source"]["validation_status"] == VALID_OK
        assert comparison["target"]["validation_status"] == VALID_OK
        assert "einstakri einingu" in finding["uncertainty_is"]

    details = _comparison_details(db, run_id)
    assert {state for state, _ in details} == {CSTATE_COMPARABLE_DIFFERENT}
    assert {d["property_name"] for _s, d in details} == {
        "cross_section_width",
        "cross_section_depth",
    }

    contract = build_review_contract(db, run_id)
    assert contract["counts"]["native_dimension_comparison_findings"] == 2
    assert contract["counts"]["provider_visual_findings"] == 0
    assert _type_level_comparison_count(contract) == 2
    assert all(f["origin"] == "native_dimension_comparison" for f in contract["findings"])
    assert any("type-level" in note.lower() or "gerð" in note for note in contract["notes"])
    assert any("not a confirmed design defect" in note for note in contract["notes"])

    report_data = collect_report_data(db, run_id, ReportOptions())
    assert report_data["ai"]["visual_findings"] == 0
    assert len(report_data["groups"]["unreviewed"]) == 2
    assert all(
        item["origin"] == "native_dimension_comparison"
        for item in report_data["groups"]["unreviewed"]
    )
    assert any("V1 samanburður" in line for line in report_data["limitations"])
    pdf = build_review_report_pdf(
        db,
        run_id,
        options=ReportOptions(include_evidence=False, scope="all"),
        output_path=tmp_path / "stage4b2-report.pdf",
    )
    assert pdf.included_findings == 2
    assert pdf.page_count > 0
    db.conn.close()


def test_different_marks_never_create_a_pair(tmp_path):
    db, cfg, run_id, _ = _fixture(
        tmp_path, a={"size": 500, "mark": "S2"}, b={"size": 550, "mark": "S3"}
    )
    edges = db.conn.execute(
        "SELECT COUNT(*) FROM relationship_edges WHERE run_id = ? AND edge_type = ?",
        (run_id, EDGE_SHARED_ELEMENT_MARK),
    ).fetchone()[0]
    assert edges == 0
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["pairs_considered"] == 0
    assert report["different_comparisons"] == 0
    assert _visual_rows(db, run_id, "visual_comparisons") == []
    assert _visual_rows(db, run_id, "visual_findings") == []
    db.conn.close()


def test_direction_and_property_are_part_of_the_correspondence_key():
    base = DimensionObservation(
        page_uid="a" * 64,
        source_identifier="A-1",
        raw_value="500",
        value=500.0,
        unit="mm",
        family="length",
        direction="horizontal",
        element_identifier="COLUMN TYPE S2",
        property_name="cross_section_width",
        pdf_x=10.0,
        pdf_y=20.0,
        evidence_text="500",
        basis=DIM_BASIS_NATIVE_TAGGED_CHAIN,
        unit_basis="printed_mm_declaration",
        element_type="column",
    )
    other_page = replace(
        base,
        page_uid="b" * 64,
        source_identifier="A-2",
        value=550.0,
        raw_value="550",
    )
    pair = frozenset({base.page_uid, other_page.page_uid})

    different_direction = compare_dimension_pairs(
        (base, replace(other_page, direction="vertical")), connected_pairs={pair}
    )
    assert different_direction.conflicts == []
    assert different_direction.equal_pairs == []

    different_property = compare_dimension_pairs(
        (base, replace(other_page, property_name="span_length")), connected_pairs={pair}
    )
    assert different_property.conflicts == []
    assert different_property.equal_pairs == []

    same_subject = compare_dimension_pairs(
        (base, other_page), connected_pairs={pair}
    )
    assert len(same_subject.conflicts) == 1


def test_missing_mark_or_unsupported_binding_refuses(tmp_path):
    db, cfg, run_id, _mapping = _fixture(
        tmp_path,
        a={"size": 500, "include_mark": False, "include_note": False},
        b={"size": 550},
    )
    assert db.conn.execute(
        "SELECT COUNT(*) FROM dimension_chains WHERE run_id = ? AND page_uid = ?",
        (run_id, _mapping["a.pdf"]),
    ).fetchone()[0] == 0
    outcome = _detect(db, cfg, run_id)
    assert outcome.native_dimension_comparison["pairs_considered"] == 0
    assert _visual_rows(db, run_id, "visual_findings") == []
    db.conn.close()


def test_repeated_type_level_instances_do_not_multiply_findings(tmp_path):
    db, cfg, run_id, _ = _fixture(
        tmp_path, a={"size": 500, "footprints": 2}, b={"size": 550, "footprints": 2}
    )
    chains = db.conn.execute(
        "SELECT property_name, validation_status FROM dimension_chains WHERE run_id = ?",
        (run_id,),
    ).fetchall()
    assert len(chains) == 4
    assert all(row["validation_status"] == VALID_OK for row in chains)
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["different_comparisons"] == 2
    findings = _visual_rows(db, run_id, "visual_findings")
    assert len(findings) == 2
    for finding in findings:
        comparison = json.loads(finding["comparison_json"])
        assert comparison["scope"] == "type_level"
    assert db.conn.execute(
        "SELECT COUNT(*) FROM findings WHERE run_id = ?", (run_id,)
    ).fetchone()[0] == 0
    db.conn.close()


def test_missing_units_quarantines_and_never_compares(tmp_path):
    db, cfg, run_id, mapping = _fixture(
        tmp_path,
        a={"size": 500, "include_mm": False},
        b={"size": 550},
    )
    statuses = [
        row["validation_status"]
        for row in db.conn.execute(
            "SELECT validation_status FROM dimension_chains WHERE run_id = ? AND page_uid = ?",
            (run_id, mapping["a.pdf"]),
        )
    ]
    assert statuses and all(status != VALID_OK for status in statuses)
    outcome = _detect(db, cfg, run_id)
    assert outcome.native_dimension_comparison["pairs_considered"] == 0
    assert _visual_rows(db, run_id, "visual_findings") == []
    db.conn.close()


@pytest.mark.parametrize(
    ("b_kwargs", "reason"),
    [
        ({"issue": "B"}, "revision_mismatch"),
        ({"include_issue": False}, "revision_missing"),
        ({"project": "99999"}, "project_mismatch"),
        ({"include_project": False}, "project_missing"),
    ],
)
def test_revision_and_project_incompatibility_fails_closed(tmp_path, b_kwargs, reason):
    db, cfg, run_id, _ = _fixture(
        tmp_path, a={"size": 500}, b={"size": 550, **b_kwargs}
    )
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["pairs_admitted"] == 0
    assert report["pairs_refused"] == 2
    assert report["refusal_counts"] == {reason: 2}
    assert report["different_comparisons"] == 0
    assert _visual_rows(db, run_id, "visual_findings") == []
    details = _comparison_details(db, run_id)
    assert len(details) == 2
    assert all(state == CSTATE_NOT_COMPARABLE for state, _ in details)
    assert all(detail["reason"] == f"refused:{reason}" for _state, detail in details)
    # A refused comparison is an explicit coverage gap, never a clean result.
    assert outcome.analysis_coverage["engineering_rules"] == "partial"
    assert outcome.analysis_coverage["overall_status"] == "partially_analyzed"
    db.conn.close()


def test_ambiguous_revision_evidence_refuses(tmp_path):
    db, cfg, run_id, mapping = _fixture(tmp_path, a={"size": 500}, b={"size": 550})
    # Simulate a real conflicting title-block read: the same page carries two
    # explicit revision/issue values. This seeds *source metadata*, not a
    # comparison result; the production adapter must see the ambiguity and
    # refuse rather than choose one value.
    from bim_engine.index_store import stable_hash

    field_hash = stable_hash("test-titleblock-field", run_id, mapping["b.pdf"], "revision")
    db.conn.execute(
        "INSERT INTO titleblock_fields (run_id, page_uid, field_key, field_value, "
        "method, confidence, field_key_hash) VALUES (?,?,?,?,?,?,?)",
        (run_id, mapping["b.pdf"], "revision", "B", "test_fixture", 1.0, field_hash),
    )
    db.conn.commit()
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["pairs_admitted"] == 0
    assert report["refusal_counts"] == {"revision_ambiguous": 2}
    assert _visual_rows(db, run_id, "visual_findings") == []
    db.conn.close()


def test_unrelated_pages_without_a_relationship_are_not_compared(tmp_path):
    db, cfg, run_id, _ = _fixture(tmp_path, a={"size": 500}, b={"size": 550})
    db.conn.execute(
        "DELETE FROM relationship_edges WHERE run_id = ? AND edge_type = ?",
        (run_id, EDGE_SHARED_ELEMENT_MARK),
    )
    db.conn.commit()
    outcome = _detect(db, cfg, run_id)
    assert outcome.native_dimension_comparison["pairs_considered"] == 0
    assert _visual_rows(db, run_id, "visual_findings") == []
    db.conn.close()


def test_changed_index_digest_makes_stored_comparison_stale(tmp_path):
    db, cfg, run_id, _ = _fixture(tmp_path, a={"size": 500}, b={"size": 550})
    _detect(db, cfg, run_id)
    db.conn.execute(
        "UPDATE index_run_meta SET digest = ? WHERE run_id = ?",
        ("different-index-digest", run_id),
    )
    db.conn.commit()
    contract = build_review_contract(db, run_id)
    projection = contract["native_dimension_comparison"]
    assert projection["stale_index"] is True
    assert projection["current_index_digest"] == "different-index-digest"
    assert all(f["machine_stale"] is True for f in contract["findings"])
    assert any("predates the current index" in note for note in contract["notes"])
    db.conn.close()


def test_stale_source_content_is_refused(tmp_path):
    db, cfg, run_id, mapping = _fixture(tmp_path, a={"size": 500}, b={"size": 550})
    page_uid = mapping["a.pdf"]
    db.conn.execute(
        "UPDATE run_pages SET page_index = page_index + 1 "
        "WHERE run_id = ? AND page_uid = ?",
        (run_id, page_uid),
    )
    db.conn.commit()
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["pairs_refused"] == 2
    assert report["refusal_counts"] == {"source_content_mismatch": 2}
    assert _visual_rows(db, run_id, "visual_findings") == []
    db.conn.close()


def test_revision_change_invalidates_old_comparison_findings(tmp_path):
    db, cfg, run_id, mapping = _fixture(tmp_path, a={"size": 500}, b={"size": 550})
    first = _detect(db, cfg, run_id).native_dimension_comparison
    assert first["findings_inserted"] == 2

    db.conn.execute(
        "UPDATE titleblock_fields SET field_value = 'B' "
        "WHERE run_id = ? AND page_uid = ? AND field_key = 'issue'",
        (run_id, mapping["b.pdf"]),
    )
    db.conn.execute(
        "UPDATE drawing_identities SET revision_issue = 'B' "
        "WHERE run_id = ? AND page_uid = ?",
        (run_id, mapping["b.pdf"]),
    )
    db.conn.commit()

    second = _detect(db, cfg, run_id).native_dimension_comparison
    assert second["pairs_admitted"] == 0
    assert second["pairs_refused"] == 2
    assert second["refusal_counts"] == {"revision_mismatch": 2}
    assert second["findings_inserted"] == 0
    assert len(_visual_rows(db, run_id, "visual_findings")) == 2
    contract = build_review_contract(db, run_id)
    assert contract["counts"]["native_dimension_comparison_findings"] == 2
    assert all(f["machine_stale"] is True for f in contract["findings"])
    assert any("refused" in note for note in contract["notes"])
    db.conn.close()


def test_second_v1_pass_is_idempotent_and_avoids_duplicates(tmp_path):
    db, cfg, run_id, _ = _fixture(tmp_path, a={"size": 500}, b={"size": 550})
    first = _detect(db, cfg, run_id).native_dimension_comparison
    assert first["findings_inserted"] == 2
    second = _detect(db, cfg, run_id).native_dimension_comparison
    assert second["comparisons_inserted"] == 0
    # Two type-level V1 comparisons plus the CONSTRUCTION REVIEW-3 cover
    # comparison are all deduplicated on the repeat pass.
    assert second["comparisons_deduplicated"] == 3
    assert second["findings_inserted"] == 0
    assert second["findings_refreshed"] == 2
    assert second["duplicate_findings_avoided"] == 2
    assert len(_visual_rows(db, run_id, "visual_comparisons")) == 2
    assert len(_visual_rows(db, run_id, "visual_findings")) == 2
    db.conn.close()


def test_existing_v2_after_v1_reuses_the_same_issue_identity(tmp_path):
    db, cfg, run_id, _ = _fixture(tmp_path, a={"size": 500}, b={"size": 550})
    _detect(db, cfg, run_id)
    v1_findings = _visual_rows(db, run_id, "visual_findings")
    v1_fingerprints = {row["fingerprint"] for row in v1_findings}
    assert len(v1_fingerprints) == 2

    collection = build_collection_model(db, run_id)
    graph = build_cross_drawing_graph(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=collection, graph=graph)
    snapshot = build_evidence_snapshot(db, run_id, collection=collection, graph=graph)
    execution = run_from_plan(
        db, plan, collection=collection, graph=graph, snapshot=snapshot
    )
    v2_fingerprints = {c["fingerprint"] for c in execution.candidates}
    assert v2_fingerprints == v1_fingerprints

    persist_dimension_comparisons(db, run_id, execution)
    # The durable rows may carry two provenance kinds, but the operator-facing
    # comparison projection collapses the same logical pair to one item.
    contract = build_review_contract(db, run_id)
    assert _type_level_comparison_count(contract) == 2
    assert len(_visual_rows(db, run_id, "visual_findings")) == 2
    assert contract["counts"]["native_dimension_comparison_findings"] == 2
    db.conn.close()


def test_r_c1_stays_deferred_and_emits_no_phase3_findings(tmp_path):
    db, cfg, run_id, _ = _fixture(tmp_path, a={"size": 500}, b={"size": 550})
    outcome = _detect(db, cfg, run_id)
    assert outcome.native_dimension_comparison["different_comparisons"] == 2
    assert db.conn.execute(
        "SELECT COUNT(*) FROM findings WHERE run_id = ?", (run_id,)
    ).fetchone()[0] == 0
    rows = db.conn.execute(
        "SELECT DISTINCT outcome FROM rule_evaluations WHERE run_id = ? AND rule_id = 'R-C1'",
        (run_id,),
    ).fetchall()
    assert rows and all(row["outcome"] == "deferred_visual" for row in rows)
    db.conn.close()


def test_incremental_cost_and_peak_memory_are_bounded(tmp_path):
    # Two independent fixtures so the comparison cost is not confused with a
    # warm cache from the disabled pass.
    db_off, cfg_off, run_off, _ = _fixture(
        tmp_path / "off", a={"size": 500}, b={"size": 550}
    )
    started = time.perf_counter()
    _detect(db_off, cfg_off, run_off, enabled=False)
    off_elapsed = time.perf_counter() - started

    db_on, cfg_on, run_on, _ = _fixture(
        tmp_path / "on", a={"size": 500}, b={"size": 550}
    )
    tracemalloc.start()
    started = time.perf_counter()
    outcome = _detect(db_on, cfg_on, run_on, enabled=True)
    on_elapsed = time.perf_counter() - started
    _current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    report = outcome.native_dimension_comparison
    assert report["status"] == "completed"
    assert report["pairs_considered"] == 2
    assert report["pairs_admitted"] == 2
    assert report["different_comparisons"] == 2
    assert report["duration_ms"] < 5_000
    assert peak < 200 * 1024 * 1024
    # Loose guard against an accidental all-pairs or re-extraction regression.
    assert on_elapsed - off_elapsed < 15.0
    db_off.conn.close()
    db_on.conn.close()


def test_disabled_flag_preserves_historical_v1_behaviour(tmp_path):
    db, cfg, run_id, _ = _fixture(tmp_path, a={"size": 500}, b={"size": 550})
    outcome = _detect(db, cfg, run_id, enabled=False)
    assert outcome.native_dimension_comparison is None
    assert _visual_rows(db, run_id, "visual_comparisons") == []
    assert _visual_rows(db, run_id, "visual_findings") == []
    assert db.conn.execute(
        "SELECT COUNT(*) FROM run_events WHERE run_id = ? AND kind = ?",
        (run_id, "native_dimension_comparison"),
    ).fetchone()[0] == 0
    assert outcome.analysis_coverage["engineering_rules"] == "complete"
    db.conn.close()
