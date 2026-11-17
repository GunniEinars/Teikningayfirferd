"""Offline Core 1R-E: stale V2 projections and OCR coverage truth.

D-1 reproduces a persisted V2 canonical materialization (a deterministic
comparison plus its finding and an accepted human review). Invalidating one
source page's engineering admission must make only the results that depend on it
non-current, preserve the review, and keep an unrelated pair current. Re-indexing
the page must not, by itself, make the old V2 result current again.

D-2 reproduces a persisted OCR-assisted annotation whose engineering-admission
marker is no longer current. Coverage must separate historical observations from
current engineering evidence, must not count the stale row as admitted, and must
say so explicitly.
"""

from __future__ import annotations

import json

from bim_engine.analysis_coverage import build_coverage_summary
from bim_engine.constants import REVIEW_KIND_VISUAL
from bim_engine.cross_drawing import build_cross_drawing_graph
from bim_engine.drawing_model import build_collection_model
from bim_engine.index_store import IndexStore
from bim_engine.indexing import IndexingController
from bim_engine.native_dimension_comparison import run_native_dimension_comparison
from bim_engine.ocr_integration import OcrRuntime
from bim_engine.ocr_store import OcrStore
from bim_engine.orchestrator import build_evidence_snapshot, run_from_plan
from bim_engine.report_pdf import ReportOptions, collect_report_data
from bim_engine.review_contract import build_review_contract
from bim_engine.review_mutation import apply_review
from bim_engine.specialist_planning import plan_specialist_work
from bim_engine.v2_comparison import persist_dimension_comparisons
from bim_engine.v2_finding_materialization import materialize_candidate_findings

from tests._pdf_fixture import run_pdf_run
from tests.test_offline_core1rd import _finding_projection, _ocr_native_pair
from tests.test_stage4b2_native_dimension_comparison import _tagged_column_pdf


IDENTIFIER_A = "21031-TC-902-20000-1-00-A41"
IDENTIFIER_B = "21031-TC-902-20000-1-00-A42"
IDENTIFIER_C = "21031-TC-902-20000-1-00-A43"
IDENTIFIER_D = "21031-TC-902-20000-1-00-A44"


def _four_page_fixture(tmp_path):
    """Two independent native chain pairs (S2: A/B, S3: C/D) in one run."""

    db, cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda p: _tagged_column_pdf(
                p, number=IDENTIFIER_A, size=500, mark="S2"
            ),
            "b.pdf": lambda p: _tagged_column_pdf(
                p, number=IDENTIFIER_B, size=550, mark="S2"
            ),
            "c.pdf": lambda p: _tagged_column_pdf(
                p, number=IDENTIFIER_C, size=400, mark="S3"
            ),
            "d.pdf": lambda p: _tagged_column_pdf(
                p, number=IDENTIFIER_D, size=450, mark="S3"
            ),
        },
    )
    return db, cfg, run_id, mapping


def _v2_run(db, run_id):
    """Produce V2 comparisons and canonical findings through production APIs."""

    collection = build_collection_model(db, run_id)
    graph = build_cross_drawing_graph(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=collection, graph=graph)
    snapshot = build_evidence_snapshot(
        db, run_id, collection=collection, graph=graph
    )
    execution = run_from_plan(
        db, plan, collection=collection, graph=graph, snapshot=snapshot
    )
    persisted = persist_dimension_comparisons(db, run_id, execution)
    findings = materialize_candidate_findings(
        db,
        run_id,
        execution.synthesis.candidates,
        provider="deterministic",
        model=None,
        prompt_version="test",
        response_schema_version="test",
    )
    return execution, persisted, findings


def _invalidate_first_chain(db, run_id, page_uid):
    row = db.conn.execute(
        "SELECT chain_key, chain_json FROM dimension_chains "
        "WHERE run_id = ? AND page_uid = ? ORDER BY chain_key LIMIT 1",
        (run_id, page_uid),
    ).fetchone()
    assert row is not None
    payload = json.loads(row["chain_json"])
    payload.pop("evidence_admission_version", None)
    db.conn.execute(
        "UPDATE dimension_chains SET chain_json = ? WHERE run_id = ? AND chain_key = ?",
        (json.dumps(payload, sort_keys=True), run_id, row["chain_key"]),
    )
    db.conn.commit()


def _findings_by_page(db, run_id, page_uid):
    rows = db.conn.execute(
        "SELECT * FROM visual_findings WHERE run_id = ? ORDER BY visual_finding_id",
        (run_id,),
    ).fetchall()
    return [
        row
        for row in rows
        if str(row["source_page_uid"] or "") == page_uid
        or page_uid in (json.loads(row["target_page_uids_json"] or "[]") or [])
    ]


def _comparison_items_for_page(contract, page_uid):
    return [
        item
        for item in contract["comparisons"]["items"]
        if str(item.get("source_page_uid") or "") == page_uid
        or str(item.get("target_page_uid") or "") == page_uid
    ]


def test_stale_v2_finding_and_comparison_do_not_remain_current(tmp_path):
    db, cfg, run_id, mapping = _four_page_fixture(tmp_path)
    a_page, b_page = mapping["a.pdf"], mapping["b.pdf"]
    c_page, d_page = mapping["c.pdf"], mapping["d.pdf"]
    try:
        _execution, _persisted, findings = _v2_run(db, run_id)
        assert findings.inserted >= 2

        ab_raw = _findings_by_page(db, run_id, a_page)
        cd_raw = _findings_by_page(db, run_id, c_page)
        assert ab_raw and cd_raw
        ab_id = int(ab_raw[0]["visual_finding_id"])
        cd_id = int(cd_raw[0]["visual_finding_id"])
        for finding_id in (ab_id, cd_id):
            apply_review(
                db,
                run_id=run_id,
                finding_kind=REVIEW_KIND_VISUAL,
                finding_id=finding_id,
                new_status="accepted",
                note="historical operator acceptance",
                reviewed_by="operator",
            )

        contract_before = build_review_contract(db, run_id)
        ab_before = _finding_projection(contract_before, ab_id)
        cd_before = _finding_projection(contract_before, cd_id)
        assert ab_before["machine_stale"] is False
        assert cd_before["machine_stale"] is False
        assert ab_before["review_status"] == "accepted"
        assert contract_before["counts"]["confirmed_current"] == 2
        assert IndexStore(db).evidence_revalidation_pages(run_id) == []

        # Invalidate a comparison-relevant source page's engineering admission.
        _invalidate_first_chain(db, run_id, a_page)
        assert IndexStore(db).evidence_revalidation_pages(run_id) == [a_page]

        contract_stale = build_review_contract(db, run_id)
        ab_stale = _finding_projection(contract_stale, ab_id)
        cd_control = _finding_projection(contract_stale, cd_id)
        assert ab_stale["machine_stale"] is True
        assert ab_stale["review_status"] == "accepted"
        assert ab_stale["review_note"] == "historical operator acceptance"
        assert ab_stale["machine_stale_reason"]
        assert cd_control["machine_stale"] is False
        assert contract_stale["counts"]["confirmed_current"] == 1

        ab_comparisons = _comparison_items_for_page(contract_stale, a_page)
        cd_comparisons = _comparison_items_for_page(contract_stale, c_page)
        assert ab_comparisons and all(item["machine_stale"] for item in ab_comparisons)
        assert cd_comparisons and all(
            not item["machine_stale"] for item in cd_comparisons
        )

        report = collect_report_data(db, run_id, ReportOptions(scope="all"))
        confirmed_ids = {row["finding_id"] for row in report["groups"]["confirmed"]}
        stale_ids = {row["finding_id"] for row in report["groups"]["stale"]}
        assert ab_id in stale_ids and ab_id not in confirmed_ids
        assert cd_id in confirmed_ids and cd_id not in stale_ids
        assert contract_stale["analysis_coverage"]["overall_status"] in (
            "partially_analyzed",
            "not_analyzed",
        )
        assert (
            contract_stale["analysis_coverage"]["engineering_analysis_status"]
            == "partial"
        )
        native = contract_stale["coverage"].get("native_dimension_comparison")
        if native is not None:
            assert native["stale_evidence"] is True
            assert native["engineering_complete"] is False

        # Revalidating the page removes the *incompatibility*, but must not
        # reactivate the historical V2 result without a fresh comparison.
        outcome = IndexingController(db, cfg).index_run(run_id)
        assert outcome.complete and outcome.failed == 0
        assert IndexStore(db).evidence_revalidation_pages(run_id) == []
        contract_revalidated = build_review_contract(db, run_id)
        still_stale = _finding_projection(contract_revalidated, ab_id)
        assert still_stale["machine_stale"] is True
        assert still_stale["review_status"] == "accepted"
        ab_comparisons_after = _comparison_items_for_page(contract_revalidated, a_page)
        assert ab_comparisons_after
        assert all(item["machine_stale"] for item in ab_comparisons_after)
        assert contract_revalidated["counts"]["confirmed_current"] == 1

        # A genuine fresh V2 comparison/materialization is what makes the
        # identical engineering claim current again. It must preserve the review
        # and must not duplicate the finding.
        _v2_run(db, run_id)
        contract_fresh = build_review_contract(db, run_id)
        ab_fresh = _finding_projection(contract_fresh, ab_id)
        assert ab_fresh["machine_stale"] is False
        assert ab_fresh["review_status"] == "accepted"
        ab_comparisons_fresh = _comparison_items_for_page(contract_fresh, a_page)
        assert ab_comparisons_fresh
        assert all(not item["machine_stale"] for item in ab_comparisons_fresh)
        assert contract_fresh["counts"]["confirmed_current"] == 2
        assert len(_findings_by_page(db, run_id, a_page)) == len(ab_raw)
        assert db.conn.execute(
            "SELECT COUNT(*) FROM visual_findings WHERE run_id = ?", (run_id,)
        ).fetchone()[0] == len(ab_raw) + len(cd_raw)
    finally:
        db.close()


def test_stale_ocr_annotation_is_not_current_engineering_evidence(tmp_path):
    db, cfg, run_id, mapping, dispatcher, _outcome, _detection = _ocr_native_pair(
        tmp_path, a_size=500, b_size=550
    )
    b_page = mapping["b.pdf"]
    try:
        before = build_coverage_summary(db, run_id, engineering_rules="complete")
        ocr_before = before.ocr_engineering_evidence
        assert ocr_before["annotations_total"] >= 1
        assert ocr_before["annotations_current"] >= 1
        assert ocr_before["annotations_stale"] == 0
        assert ocr_before["geometry_corroborated"] >= 1
        assert ocr_before["comparison_admitted"] >= 1

        # Remove only the semantic admission marker: a pre-correction persisted
        # row. The raw OCR observation/cache is deliberately untouched.
        stale_rows = []
        for row in db.conn.execute(
            "SELECT annotation_key, evidence_json FROM dimension_annotations "
            "WHERE run_id = ? AND page_uid = ?",
            (run_id, b_page),
        ).fetchall():
            evidence = json.loads(row["evidence_json"] or "{}")
            if str(evidence.get("evidence_origin") or "") != "ocr":
                continue
            evidence.pop("ocr_engineering_version", None)
            db.conn.execute(
                "UPDATE dimension_annotations SET evidence_json = ? "
                "WHERE annotation_key = ?",
                (json.dumps(evidence, sort_keys=True), row["annotation_key"]),
            )
            stale_rows.append(row["annotation_key"])
        db.conn.commit()
        assert stale_rows
        assert IndexStore(db).evidence_revalidation_pages(run_id) == [b_page]

        coverage = build_coverage_summary(db, run_id, engineering_rules="complete")
        ocr = coverage.ocr_engineering_evidence
        assert ocr["annotations_total"] == ocr_before["annotations_total"]
        assert ocr["annotations_current"] == 0
        assert ocr["annotations_stale"] == ocr["annotations_total"]
        assert ocr["geometry_corroborated"] == 0
        assert ocr["comparison_admitted"] == 0
        assert ocr["geometry_corroborated_stale"] >= 1
        assert ocr["comparison_admitted_stale"] >= 1
        assert ocr["deferred_comparison_candidates"] >= 1
        assert coverage.engineering_analysis_status == "partial"
        assert coverage.overall_status == "partially_analyzed"
        # EV-15B-8B: the Icelandic summary now says it in Icelandic; the English bytes are unchanged.
        limitations = " ".join(coverage.limitations)
        assert "EKKI samþykkt í gildan verkfræðilegan samanburð" in limitations
        english = " ".join(
            build_coverage_summary(
                db, run_id, engineering_rules="complete", locale="en"
            ).limitations
        )
        assert "excluded from current engineering coverage" in english
        assert "NOT currently admitted" in english

        contract = build_review_contract(db, run_id)
        native = contract["coverage"]["native_dimension_comparison"]
        assert native["stale_evidence"] is True
        assert native["engineering_complete"] is False
        # The stale value cannot be described as having entered a current valid
        # comparison.
        assert "entered the existing deterministic V1 type-level comparison" not in (
            " ".join(contract["analysis_coverage"].get("limitations") or [])
        )

        comparison = run_native_dimension_comparison(
            db, run_id, config=cfg, index_store=IndexStore(db)
        )
        assert comparison.status == "deferred_evidence_incompatible"

        # Revalidate with the existing raw OCR cache: no new inference, and the
        # current engineering counts recover.
        calls_before = len(dispatcher.calls)
        controller = IndexingController(db, cfg)
        controller._ocr_runtime = OcrRuntime(
            db=db, config=cfg, store=OcrStore(db), engine=dispatcher
        )
        resumed = controller.index_run(run_id)
        assert resumed.complete and resumed.failed == 0
        assert len(dispatcher.calls) == calls_before
        assert IndexStore(db).evidence_revalidation_pages(run_id) == []

        recovered = build_coverage_summary(db, run_id, engineering_rules="complete")
        ocr_after = recovered.ocr_engineering_evidence
        assert ocr_after["annotations_stale"] == 0
        assert ocr_after["annotations_current"] >= 1
        assert ocr_after["geometry_corroborated"] >= 1
        assert ocr_after["comparison_admitted"] >= 1
        assert ocr_after["deferred_comparison_candidates"] == 0
    finally:
        db.close()
