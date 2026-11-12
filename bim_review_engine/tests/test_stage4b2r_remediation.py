"""Stage 4B-2R cross-producer, validation, coverage and version regressions.

These tests exercise the production persistence, projection and report paths on
disposable synthetic databases. They do not touch installed state, call a
provider, run OCR or enable the development feature by default.
"""

from __future__ import annotations

import json

import fitz
import pytest
from dataclasses import replace

from bim_engine.config import Config
from bim_engine.constants import INDEX_RULE_VERSION
from bim_engine.detection import DetectionOutcome
from bim_engine.drawing_model import build_collection_model
from bim_engine.orchestrator import build_evidence_snapshot, run_from_plan
from bim_engine.report_pdf import (
    ReportOptions,
    build_review_report_pdf,
    collect_report_data,
)
from bim_engine.review_contract import build_review_contract
from bim_engine.review_mutation import apply_review, list_review_events
from bim_engine.specialist_planning import plan_specialist_work
from bim_engine.storage import Database
from bim_engine.visual_store import VisualStore
from bim_engine.cross_drawing import build_cross_drawing_graph
from bim_engine.v2_comparison import persist_dimension_comparisons
from bim_engine.v2_finding_materialization import materialize_candidate_findings

from tests.test_stage4b2_native_dimension_comparison import (
    _detect,
    _fixture,
    _tagged_column_pdf,
    _visual_rows,
)


def _v2_execution(db, run_id):
    collection = build_collection_model(db, run_id)
    graph = build_cross_drawing_graph(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=collection, graph=graph)
    snapshot = build_evidence_snapshot(
        db, run_id, collection=collection, graph=graph
    )
    return run_from_plan(
        db, plan, collection=collection, graph=graph, snapshot=snapshot
    )


def _v2_materialize(db, run_id, execution, provider="deterministic"):
    return materialize_candidate_findings(
        db,
        run_id,
        execution.synthesis.candidates,
        provider=provider,
        model=None,
        prompt_version="test",
        response_schema_version="test",
    )


def _finding_rows(db, run_id):
    return [
        dict(row)
        for row in db.conn.execute(
            "SELECT * FROM visual_findings WHERE run_id = ? "
            "ORDER BY visual_finding_id",
            (run_id,),
        )
    ]


def _accept_first(db, run_id):
    row = _finding_rows(db, run_id)[0]
    apply_review(
        db,
        run_id=run_id,
        finding_kind="visual_finding",
        finding_id=int(row["visual_finding_id"]),
        new_status="accepted",
        note="samþykkt í prófun",
        reviewed_by="test-reviewer",
    )
    return int(row["visual_finding_id"])


def _by_id(db, finding_id):
    return dict(
        db.conn.execute(
            "SELECT * FROM visual_findings WHERE visual_finding_id = ?",
            (finding_id,),
        ).fetchone()
    )


# ---------------------------------------------------------------------------
# D1 — cross-producer finding integrity
# ---------------------------------------------------------------------------


def test_v1_then_v2_materialization_preserves_native_provenance_and_review(tmp_path):
    db, cfg, run_id, _ = _fixture(tmp_path, a={"size": 500}, b={"size": 550})
    _detect(db, cfg, run_id)
    accepted_id = _accept_first(db, run_id)
    v1_fingerprints = {row["fingerprint"] for row in _finding_rows(db, run_id)}
    assert len(v1_fingerprints) == 2

    execution = _v2_execution(db, run_id)
    report = _v2_materialize(db, run_id, execution)
    assert report.updated == 2

    rows = _finding_rows(db, run_id)
    assert len(rows) == 2
    assert {row["fingerprint"] for row in rows} == v1_fingerprints
    for row in rows:
        comparison = json.loads(row["comparison_json"])
        assert comparison["scope"] == "type_level"
        assert set(comparison["provenance_variants"]) >= {
            "v1_native",
            "v2_deterministic",
        }
        assert comparison["projection_producer"] == "v1_native"
        assert comparison["provenance_class"] == "deterministic_native"
        assert comparison["evidence_class"] in {"verified", "extracted"}
        assert row["provider"] == "deterministic"

    accepted = _by_id(db, accepted_id)
    assert accepted["review_status"] == "accepted"
    assert accepted["reviewed_by"] == "test-reviewer"

    contract = build_review_contract(db, run_id)
    assert contract["counts"]["provider_visual_findings"] == 0
    assert contract["counts"]["deterministic_dimension_findings"] == 2
    assert all(
        finding["origin"] == "native_dimension_comparison"
        for finding in contract["findings"]
    )
    report_data = collect_report_data(db, run_id, ReportOptions())
    assert report_data["ai"]["visual_findings"] == 0
    db.conn.close()


def test_v2_materialization_then_v1_preserves_producer_evidence_and_review(tmp_path):
    db, cfg, run_id, _ = _fixture(tmp_path, a={"size": 500}, b={"size": 550})
    execution = _v2_execution(db, run_id)
    persist_dimension_comparisons(db, run_id, execution)
    first = _v2_materialize(db, run_id, execution)
    assert first.inserted == 2
    accepted_id = _accept_first(db, run_id)

    contract_before = build_review_contract(db, run_id)
    assert contract_before["counts"]["provider_visual_findings"] == 0
    assert contract_before["counts"]["v2_deterministic_comparison_findings"] == 2

    _detect(db, cfg, run_id)
    rows = _finding_rows(db, run_id)
    assert len(rows) == 2
    for row in rows:
        comparison = json.loads(row["comparison_json"])
        assert comparison["scope"] == "type_level"
        assert set(comparison["provenance_variants"]) >= {
            "v1_native",
            "v2_deterministic",
        }
        assert row["provider"] == "deterministic"

    accepted = _by_id(db, accepted_id)
    assert accepted["review_status"] == "accepted"
    for row in rows:
        assert json.loads(row["comparison_json"])["projection_producer"] == "v1_native"

    contract = build_review_contract(db, run_id)
    assert contract["counts"]["provider_visual_findings"] == 0
    assert contract["counts"]["deterministic_dimension_findings"] == 2
    assert all(
        finding["origin"] == "native_dimension_comparison"
        for finding in contract["findings"]
    )
    # One logical type-level comparison per evidence pair, with both
    # producers preserved. CONSTRUCTION REVIEW-3 may add a separate
    # project-property comparison in the same run; it is not part of this
    # V1/V2 dimension claim.
    type_level = [
        item
        for item in contract["comparisons"]["items"]
        if item.get("scope") == "type_level"
    ]
    assert len(type_level) == 2
    for item in type_level:
        assert set(item["provenance_kinds"]) == {
            "v1_native_dimension_consistency",
            "v2_dimension_consistency",
        }
    db.conn.close()


def test_repeated_v1_and_v2_refreshes_do_not_lose_variants_or_review(tmp_path):
    db, cfg, run_id, _ = _fixture(tmp_path, a={"size": 500}, b={"size": 550})
    _detect(db, cfg, run_id)
    accepted_id = _accept_first(db, run_id)
    execution = _v2_execution(db, run_id)

    _v2_materialize(db, run_id, execution)
    _detect(db, cfg, run_id)
    _v2_materialize(db, run_id, execution)

    rows = _finding_rows(db, run_id)
    assert len(rows) == 2
    for row in rows:
        comparison = json.loads(row["comparison_json"])
        assert set(comparison["provenance_variants"]) == {
            "v1_native",
            "v2_deterministic",
        }
    assert _by_id(db, accepted_id)["review_status"] == "accepted"
    db.conn.close()


def test_materially_changed_machine_claim_invalidates_review_with_audit(tmp_path):
    db, cfg, run_id, _ = _fixture(tmp_path, a={"size": 500}, b={"size": 550})
    _detect(db, cfg, run_id)
    accepted_id = _accept_first(db, run_id)
    row = _by_id(db, accepted_id)
    comparison = json.loads(row["comparison_json"])
    store = VisualStore(db)

    # Same fingerprint (the store's logical identity) but a materially different
    # compared value: the human decision must not silently carry over.
    changed = json.loads(json.dumps(comparison))
    changed["source"] = dict(changed["source"])
    changed["source"]["value"] = 999.0
    changed["source"]["raw_value"] = "999"
    store.upsert_visual_finding(
        row["visual_run_id"],
        run_id,
        fingerprint=row["fingerprint"],
        category=row["category"],
        confidence=row["confidence"],
        severity=row["severity"],
        title_is=row["title_is"],
        summary_is=row["summary_is"],
        detail_is=row["detail_is"],
        reviewer_action_is=None,
        uncertainty_is=row["uncertainty_is"],
        source_identifier=row["source_identifier"],
        source_page_uid=row["source_page_uid"],
        target_identifiers=json.loads(row["target_identifiers_json"] or "[]"),
        target_page_uids=json.loads(row["target_page_uids_json"] or "[]"),
        comparison=changed,
        observation_id=None,
        provider="deterministic",
        model=None,
        prompt_version=row["prompt_version"],
        response_schema_version=row["response_schema_version"],
        duplicate_of_finding_id=None,
        duplicate_group_key=None,
        skill_id=row["skill_id"],
        skill_version=row["skill_version"],
    )
    refreshed = _by_id(db, accepted_id)
    assert refreshed["review_status"] == "unreviewed"
    assert refreshed["review_note"] is None
    assert int(refreshed["review_revision"]) == int(row["review_revision"] or 0) + 1
    events = list_review_events(db, run_id, "visual_finding", accepted_id)
    assert any(event["origin"] == "machine_claim_changed" for event in events)
    assert any(event["new_status"] == "accepted" for event in events)
    db.conn.close()


def test_failed_refresh_rolls_back_variant_and_review_state(tmp_path):
    db, cfg, run_id, _ = _fixture(tmp_path, a={"size": 500}, b={"size": 550})
    _detect(db, cfg, run_id)
    accepted_id = _accept_first(db, run_id)
    before = _by_id(db, accepted_id)
    comparison = json.loads(before["comparison_json"])

    class _Unserializable:
        def __str__(self):
            raise RuntimeError("serialisation failure")

    comparison["not_serializable"] = _Unserializable()
    store = VisualStore(db)
    with pytest.raises(RuntimeError):
        store.upsert_visual_finding(
            before["visual_run_id"],
            run_id,
            fingerprint=before["fingerprint"],
            category=before["category"],
            confidence=before["confidence"],
            severity=before["severity"],
            title_is=before["title_is"],
            summary_is=before["summary_is"],
            detail_is=before["detail_is"],
            reviewer_action_is=None,
            uncertainty_is=before["uncertainty_is"],
            source_identifier=before["source_identifier"],
            source_page_uid=before["source_page_uid"],
            target_identifiers=json.loads(before["target_identifiers_json"] or "[]"),
            target_page_uids=json.loads(before["target_page_uids_json"] or "[]"),
            comparison=comparison,
            observation_id=None,
            provider="deterministic",
            model=None,
            prompt_version=before["prompt_version"],
            response_schema_version=before["response_schema_version"],
            duplicate_of_finding_id=None,
            duplicate_group_key=None,
            skill_id=before["skill_id"],
            skill_version=before["skill_version"],
        )
    after = _by_id(db, accepted_id)
    assert after["review_status"] == "accepted"
    assert after["comparison_json"] == before["comparison_json"]
    db.conn.close()


def test_distinct_subjects_never_share_provenance_variants(tmp_path):
    db, cfg, run_id, _ = _fixture(tmp_path, a={"size": 500}, b={"size": 550})
    _detect(db, cfg, run_id)
    execution = _v2_execution(db, run_id)
    _v2_materialize(db, run_id, execution)
    rows = _finding_rows(db, run_id)
    comparisons = [json.loads(row["comparison_json"]) for row in rows]
    subjects = {
        (
            comparison.get("element_identifier"),
            comparison.get("property_name"),
            comparison.get("direction"),
        )
        for comparison in comparisons
    }
    assert len(subjects) == 2
    assert len({row["fingerprint"] for row in rows}) == 2
    db.conn.close()


# ---------------------------------------------------------------------------
# D2 — conservative revision/project validation
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("b_kwargs", "reason"),
    [
        ({"issue": "N/A"}, "revision_placeholder"),
        ({"issue": "n/a"}, "revision_placeholder"),
        ({"issue": "-"}, "revision_placeholder"),
        ({"issue": "0"}, "revision_placeholder"),
        ({"project": "N/A"}, "project_placeholder"),
        ({"project": "-"}, "project_placeholder"),
        ({"project": "0"}, "project_placeholder"),
    ],
)
def test_placeholders_never_establish_compatibility(tmp_path, b_kwargs, reason):
    db, cfg, run_id, _ = _fixture(
        tmp_path, a={"size": 500}, b={"size": 550, **b_kwargs}
    )
    report = _detect(db, cfg, run_id).native_dimension_comparison
    assert report["pairs_admitted"] == 0
    assert report["pairs_refused"] == 2
    assert report["refusal_counts"] == {reason: 2}
    assert _visual_rows(db, run_id, "visual_findings") == []
    db.conn.close()


def test_equal_placeholders_on_both_sides_still_refuse(tmp_path):
    db, cfg, run_id, _ = _fixture(
        tmp_path,
        a={"size": 500, "issue": "N/A", "project": "-"},
        b={"size": 550, "issue": "N/A", "project": "-"},
    )
    report = _detect(db, cfg, run_id).native_dimension_comparison
    assert report["pairs_admitted"] == 0
    assert report["pairs_refused"] == 2
    assert "revision_placeholder" in report["refusal_counts"]
    db.conn.close()


def test_explicit_revision_zero_is_supported(tmp_path):
    db, cfg, run_id, mapping = _fixture(
        tmp_path,
        a={"size": 500, "include_issue": False},
        b={"size": 550, "include_issue": False},
    )
    # Seed the *source metadata* the production title-block spatial reader emits
    # for an explicit ``REV 0`` token. This is evidence, not a comparison result:
    # ``label_text='REV'`` is the independent token that distinguishes a genuine
    # initial revision from an unlabelled ``0`` placeholder.
    from bim_engine.index_store import stable_hash

    for page_uid in mapping.values():
        field_hash = stable_hash("test-rev-zero", run_id, page_uid)
        db.conn.execute(
            "INSERT INTO titleblock_fields (run_id, page_uid, field_key, "
            "field_value, label_text, method, confidence, field_key_hash) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (
                run_id, page_uid, "revision", "0", "REV",
                "titleblock_spatial_pattern", 1.0, field_hash,
            ),
        )
        db.conn.execute(
            "UPDATE drawing_identities SET revision_issue = '0' "
            "WHERE run_id = ? AND page_uid = ?",
            (run_id, page_uid),
        )
    db.conn.commit()
    report = _detect(db, cfg, run_id).native_dimension_comparison
    assert report["pairs_admitted"] == 2
    assert report["pairs_refused"] == 0
    assert report["different_comparisons"] == 2
    for row in _visual_rows(db, run_id, "visual_findings"):
        comparison = json.loads(row["comparison_json"])
        assert comparison["source_revision"] == "0"
        assert comparison["target_revision"] == "0"
    db.conn.close()


def test_mixed_case_valid_revision_is_equal(tmp_path):
    db, cfg, run_id, _ = _fixture(
        tmp_path, a={"size": 500, "issue": "b"}, b={"size": 550, "issue": "B"}
    )
    report = _detect(db, cfg, run_id).native_dimension_comparison
    assert report["pairs_admitted"] == 2
    assert report["pairs_refused"] == 0
    db.conn.close()


def test_multiple_competing_project_values_refuse(tmp_path):
    db, cfg, run_id, mapping = _fixture(tmp_path, a={"size": 500}, b={"size": 550})
    from bim_engine.index_store import stable_hash

    field_hash = stable_hash("test-titleblock-field", run_id, mapping["b.pdf"], "project2")
    db.conn.execute(
        "INSERT INTO titleblock_fields (run_id, page_uid, field_key, field_value, "
        "method, confidence, field_key_hash) VALUES (?,?,?,?,?,?,?)",
        (run_id, mapping["b.pdf"], "project_number", "99999", "test_fixture", 1.0, field_hash),
    )
    db.conn.commit()
    report = _detect(db, cfg, run_id).native_dimension_comparison
    assert report["pairs_admitted"] == 0
    assert report["refusal_counts"] == {"project_ambiguous": 2}
    db.conn.close()


# ---------------------------------------------------------------------------
# D3 — bridge/detection status transport
# ---------------------------------------------------------------------------


def test_detection_outcome_serialises_native_comparison_status():
    outcome = DetectionOutcome(
        detection_id="det-x",
        run_id="run-x",
        status="completed",
        rule_set_version="x",
        native_dimension_comparison={
            "status": "completed",
            "pairs_admitted": 2,
            "pairs_refused": 1,
        },
    )
    payload = outcome.to_dict()
    assert payload["native_dimension_comparison"]["pairs_refused"] == 1


# ---------------------------------------------------------------------------
# D4 — coverage/refusal truthfulness
# ---------------------------------------------------------------------------


def test_review_coverage_and_pdf_surface_refused_native_work(tmp_path):
    db, cfg, run_id, _ = _fixture(
        tmp_path, a={"size": 500}, b={"size": 550, "issue": "B"}
    )
    outcome = _detect(db, cfg, run_id)
    assert outcome.analysis_coverage["overall_status"] == "partially_analyzed"
    contract = build_review_contract(db, run_id)
    native = contract["coverage"]["native_dimension_comparison"]
    assert native["pairs_refused"] == 2
    assert native["engineering_complete"] is False
    assert contract["analysis_coverage"]["overall_status"] == "partially_analyzed"
    assert any("refused" in note for note in contract["notes"])

    pdf = build_review_report_pdf(
        db,
        run_id,
        options=ReportOptions(include_evidence=False, scope="all"),
        output_path=tmp_path / "refusal-report.pdf",
    )
    assert pdf.page_count > 0
    doc = fitz.open(str(tmp_path / "refusal-report.pdf"))
    try:
        text = "\n".join(page.get_text() for page in doc)
    finally:
        doc.close()
    assert "V1" in text
    assert "hafn" in text.lower()
    db.conn.close()


def test_inapplicable_pairs_do_not_downgrade_completed_coverage(tmp_path):
    db, cfg, run_id, _ = _fixture(tmp_path, a={"size": 500}, b={"size": 500})
    outcome = _detect(db, cfg, run_id)
    contract = build_review_contract(db, run_id)
    native = contract["coverage"]["native_dimension_comparison"]
    assert native["pairs_refused"] == 0
    assert native["engineering_complete"] is True
    # CR29 reconciliation: the pre-CR26 expectation asserted the *overall* status
    # as clean. The current authoritative coverage contract (CR26/CR28) truthfully
    # reports this fixture as partially analyzed because it also has supported
    # but unevaluated rule families (R-C1/R-G1) and no discipline-specific check.
    # The invariant this test protects is the native comparison, which is still
    # complete and was not downgraded by the inapplicable pairs. Assert the
    # explicit limitation rather than silently accepting a partial status.
    coverage = outcome.analysis_coverage
    assert coverage["engineering_rules"] == "complete"
    assert coverage["overall_status"] == "partially_analyzed"
    assert any(
        "R-C1/R-G1" in str(text) or "not evaluated" in str(text).lower()
        for text in coverage.get("limitations", [])
    )
    db.conn.close()


# ---------------------------------------------------------------------------
# D6 — index version compatibility
# ---------------------------------------------------------------------------


def test_incompatible_index_rule_version_cannot_qualify(tmp_path):
    db, cfg, run_id, _ = _fixture(tmp_path, a={"size": 500}, b={"size": 550})
    db.conn.execute(
        "UPDATE index_run_meta SET rule_version = '0.0.0' WHERE run_id = ?",
        (run_id,),
    )
    db.conn.commit()
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["status"] == "deferred_index_incompatible"
    assert "index_rule_version_incompatible" in report["reason"]
    assert report["pairs_considered"] == 0
    assert _visual_rows(db, run_id, "visual_comparisons") == []
    assert _visual_rows(db, run_id, "visual_findings") == []
    assert outcome.analysis_coverage["overall_status"] == "partially_analyzed"
    contract = build_review_contract(db, run_id)
    assert any("did not complete" in note for note in contract["notes"])
    db.conn.close()


def test_current_index_remains_reusable(tmp_path):
    db, cfg, run_id, _ = _fixture(tmp_path, a={"size": 500}, b={"size": 550})
    assert db.conn.execute(
        "SELECT rule_version FROM index_run_meta WHERE run_id = ?", (run_id,)
    ).fetchone()["rule_version"] == INDEX_RULE_VERSION
    report = _detect(db, cfg, run_id).native_dimension_comparison
    assert report["status"] == "completed"
    assert report["different_comparisons"] == 2
    db.conn.close()


def test_mismatched_extractor_generation_is_not_admitted(tmp_path):
    db, cfg, run_id, _ = _fixture(tmp_path, a={"size": 500}, b={"size": 550})
    db.conn.execute(
        "UPDATE dimension_chains SET extractor_version = '1.0.0' WHERE run_id = ?",
        (run_id,),
    )
    db.conn.commit()
    report = _detect(db, cfg, run_id).native_dimension_comparison
    # Offline Core 1R-D: an old extractor generation is semantic evidence
    # incompatibility. The comparison defers for revalidation instead of
    # reporting a "completed" pass with every observation silently missing.
    assert report["status"] == "deferred_evidence_incompatible"
    assert "engineering_evidence_version_incompatible" in report["reason"]
    assert report["pairs_admitted"] == 0
    assert report["pairs_considered"] == 0
    assert _visual_rows(db, run_id, "visual_comparisons") == []
    assert _visual_rows(db, run_id, "visual_findings") == []
    db.conn.close()


# ---------------------------------------------------------------------------
# D5 — shared-mark fan-out measurement / bound
# ---------------------------------------------------------------------------


def _multi_sheet_fixture(tmp_path, count, *, size=500, same=True):
    pages = {}
    for index in range(count):
        number = f"21031-TC-902-20000-{index + 1:02d}-A4{index + 1}"
        pages[f"p{index}.pdf"] = lambda p, n=number, i=index: _tagged_column_pdf(
            p,
            number=n,
            size=size if same else size + (10 * i),
        )
    from tests._pdf_fixture import run_pdf_run

    return run_pdf_run(tmp_path, pages)


def test_shared_mark_fan_out_is_bounded_and_evidence_is_preserved(tmp_path):
    db, cfg, run_id, _ = _multi_sheet_fixture(tmp_path, 5, same=False)
    edges = db.conn.execute(
        "SELECT COUNT(*) FROM relationship_edges WHERE run_id = ? "
        "AND edge_type = 'shared_element_mark'",
        (run_id,),
    ).fetchone()[0]
    # One shared mark on five pages -> ten page-pair edges. Each edge carries\n    # both cross-section properties, so twenty candidate comparisons exist.\n    assert edges == 10
    report = _detect(db, cfg, run_id).native_dimension_comparison
    # Candidate pairs are still enumerated honestly (O(P^2) graph fan-out), but
    # the comparison/finding work uses one deterministic anchor per subject.
    assert report["pairs_considered"] == 20
    assert report["pair_selection"] == "subject_anchor"
    assert report["pairs_suppressed_by_subject_anchor"] == 12
    assert report["pairs_admitted"] == 8
    assert report["different_comparisons"] == 8
    assert len(_visual_rows(db, run_id, "visual_findings")) == 8
    for row in _visual_rows(db, run_id, "visual_findings"):
        comparison = json.loads(row["comparison_json"])
        observations = comparison["subject_observations"]
        assert len(observations) == 5
        assert len({item["value"] for item in observations}) == 5
        assert comparison["pair_selection"] == "subject_anchor"
    db.conn.close()


def test_shared_mark_fan_out_equal_pages_do_not_multiply_findings(tmp_path):
    db, cfg, run_id, _ = _multi_sheet_fixture(tmp_path, 5, same=True)
    report = _detect(db, cfg, run_id).native_dimension_comparison
    assert report["pairs_considered"] == 20
    assert report["pairs_suppressed_by_subject_anchor"] == 12
    assert report["different_comparisons"] == 0
    assert _visual_rows(db, run_id, "visual_findings") == []
    db.conn.close()


def test_rejected_review_survives_a_new_producer_observation(tmp_path):
    db, cfg, run_id, _ = _fixture(tmp_path, a={"size": 500}, b={"size": 550})
    _detect(db, cfg, run_id)
    row = _finding_rows(db, run_id)[0]
    apply_review(
        db,
        run_id=run_id,
        finding_kind="visual_finding",
        finding_id=int(row["visual_finding_id"]),
        new_status="rejected",
        note="ekki talið vandamál",
        reviewed_by="test-reviewer",
    )
    rejected_id = int(row["visual_finding_id"])
    execution = _v2_execution(db, run_id)
    _v2_materialize(db, run_id, execution)
    rejected = _by_id(db, rejected_id)
    assert rejected["review_status"] == "rejected"
    assert rejected["review_note"] == "ekki talið vandamál"
    comparison = json.loads(rejected["comparison_json"])
    assert set(comparison["provenance_variants"]) == {
        "v1_native",
        "v2_deterministic",
    }
    db.conn.close()


def test_stale_source_after_review_keeps_history_but_marks_machine_stale(tmp_path):
    db, cfg, run_id, mapping = _fixture(tmp_path, a={"size": 500}, b={"size": 550})
    _detect(db, cfg, run_id)
    accepted_id = _accept_first(db, run_id)
    db.conn.execute(
        "UPDATE run_pages SET page_index = page_index + 1 "
        "WHERE run_id = ? AND page_uid = ?",
        (run_id, mapping["a.pdf"]),
    )
    db.conn.commit()
    report = _detect(db, cfg, run_id).native_dimension_comparison
    assert report["pairs_refused"] == 2
    assert report["refusal_counts"] == {"source_content_mismatch": 2}
    contract = build_review_contract(db, run_id)
    accepted = next(
        finding for finding in contract["findings"]
        if finding["finding_id"] == accepted_id
    )
    assert accepted["review_status"] == "accepted"
    assert accepted["machine_stale"] is True
    assert len(_finding_rows(db, run_id)) == 2
    db.conn.close()
