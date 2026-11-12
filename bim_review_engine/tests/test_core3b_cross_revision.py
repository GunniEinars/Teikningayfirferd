"""CORE 3B — cross-revision type-level engineering comparison.

The primary cases enter through real synthetic PDFs, the production
extraction/index/reconciliation path and the production detection controller.
They prove admission, non-detection, revision-change classification and
fail-closed behaviour. They do not prove real-world drawing accuracy,
physical-instance identity, or that any revision change is intentional.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import fitz
import pytest

from bim_engine.config import Config
from bim_engine.constants import (
    CONF_REVISION_CHANGE,
    CSTATE_COMPARABLE_DIFFERENT,
    CSTATE_COMPARABLE_EQUAL,
    DIM_BASIS_NATIVE_TAGGED_CHAIN,
    SEV_INQUIRY,
    SKILL_DIMENSION_CONSISTENCY_VERSION,
    VALID_OK,
    VCAT_REVISION_CHANGE,
)
from bim_engine.detection import DetectionController
from bim_engine.native_dimension_comparison import (
    CROSS_REVISION_REFUSAL_BASE_UNPROVEN,
    CROSS_REVISION_REFUSAL_CONTEXT_MISMATCH,
    CROSS_REVISION_REFUSAL_EVIDENCE_AUTHORITY_UNPROVEN,
    CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_AMBIGUOUS,
    CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_AUTHORITY_UNPROVEN,
    CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_MISSING,
    CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_OCR_SUPPORTED,
)
from bim_engine.report_pdf import (
    ReportOptions,
    build_review_report_pdf,
    collect_report_data,
)
from bim_engine.review_contract import (
    _dedupe_v2_duplicate_comparisons,
    _dedupe_v2_duplicate_findings,
    build_review_contract,
)
from bim_engine.skill_dimension import (
    DimensionObservation,
    compare_dimension_pairs,
    normalize_dimension_quantity,
    parse_quantity,
)
from bim_engine.storage import Database
from bim_engine.visual_store import VisualStore

from tests._core3b_revision_fixture import build_revision_column_pdf
from tests._pdf_fixture import run_pdf_run

NUMBER = "21031-TC-902-20000-1"


def _run(tmp_path: Path, *, a: dict | None = None, b: dict | None = None):
    a = {"number": NUMBER, "issue": "A", **dict(a or {})}
    b = {"number": NUMBER, "issue": "B", **dict(b or {})}
    return run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda path: build_revision_column_pdf(path, **a),
            "b.pdf": lambda path: build_revision_column_pdf(path, **b),
        },
    )


def _detect(db: Database, cfg: Config, run_id: str, *, enabled: bool = True):
    return DetectionController(
        db, replace(cfg, native_dimension_comparison_enabled=enabled)
    ).detect(run_id)


def _findings(db: Database, run_id: str) -> list[dict]:
    return [
        dict(row)
        for row in db.conn.execute(
            "SELECT * FROM visual_findings WHERE run_id = ? "
            "ORDER BY visual_finding_id",
            (run_id,),
        )
    ]


def _comparisons(db: Database, run_id: str) -> list[dict]:
    out = []
    for row in db.conn.execute(
        "SELECT comparison_state, deterministic_json FROM visual_comparisons "
        "WHERE run_id = ? ORDER BY comparison_id",
        (run_id,),
    ):
        out.append(
            {
                "state": row["comparison_state"],
                "detail": json.loads(row["deterministic_json"]),
            }
        )
    return out


def _pdf_text(path: Path) -> str:
    doc = fitz.open(str(path))
    try:
        return "\n".join(doc[i].get_text() for i in range(doc.page_count))
    finally:
        doc.close()


def _revision_refusals(db: Database, run_id: str) -> list[dict]:
    return [
        item["detail"]["revision_pair_refusal"]
        for item in _comparisons(db, run_id)
        if item["detail"].get("revision_pair_refusal")
    ]


def test_equal_cross_revision_values_produce_no_finding(tmp_path):
    db, cfg, run_id, _mapping = _run(
        tmp_path, a={"size": 500}, b={"size": 500}
    )
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["cross_revision_status"] == "completed"
    assert report["cross_revision_pairs_admitted"] == 2
    assert report["cross_revision_equal_comparisons"] == 2
    assert report["cross_revision_different_comparisons"] == 0
    assert report["cross_revision_findings"] == 0
    assert report["engineering_complete"] is True
    assert _findings(db, run_id) == []
    comparisons = [
        item
        for item in _comparisons(db, run_id)
        if item["detail"].get("revision_pair")
    ]
    assert len(comparisons) == 2
    for item in comparisons:
        assert item["state"] == CSTATE_COMPARABLE_EQUAL
        detail = item["detail"]
        assert detail["pipeline"] == "v1_cross_revision"
        assert detail["scope"] == "cross_revision_type_level"
        pair = detail["revision_pair"]
        assert pair["kind"] == "drawing_revision_of"
        assert pair["revision_order_known"] is False
        assert pair["source"]["revision"] != pair["target"]["revision"]
        assert pair["source"]["value"] == pair["target"]["value"]
    contract = build_review_contract(db, run_id)
    assert contract["counts"]["revision_change_findings"] == 0
    assert contract["native_dimension_comparison"]["engineering_complete"] is True
    assert any("cross-revision" in note for note in contract["notes"])
    db.close()


def test_changed_cross_revision_values_are_revision_changes_not_defects(tmp_path):
    db, cfg, run_id, mapping = _run(
        tmp_path, a={"size": 500}, b={"issue": "B", "size": 550}
    )
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["cross_revision_pairs_admitted"] == 2
    assert report["cross_revision_different_comparisons"] == 2
    assert report["cross_revision_findings"] == 2
    findings = _findings(db, run_id)
    assert len(findings) == 2
    expected = {"a.pdf": mapping["a.pdf"], "b.pdf": mapping["b.pdf"]}
    values_by_revision = {"A": 500.0, "B": 550.0}
    for finding in findings:
        assert finding["category"] == VCAT_REVISION_CHANGE
        assert finding["severity"] == SEV_INQUIRY
        assert finding["confidence"] == CONF_REVISION_CHANGE
        assert "Breyting á málsetningu milli teikningaútgáfa" in finding["title_is"]
        assert "ekki staðfest hönnunarvilla" in finding["summary_is"]
        assert "Ósamræmi sem þarf að leiðrétta" not in finding["summary_is"]
        assert "Munur að stærð: 50 mm" in finding["detail_is"]
        comparison = json.loads(finding["comparison_json"])
        assert comparison["canonical_category"] == VCAT_REVISION_CHANGE
        assert comparison["classification"] == "revision_change"
        assert comparison["revision_change"] is True
        assert comparison["skill_version"] == SKILL_DIMENSION_CONSISTENCY_VERSION
        pair = comparison["revision_pair"]
        assert pair["attribution_consistent"] is not False
        assert {pair["source"]["revision"], pair["target"]["revision"]} == {"A", "B"}
        assert pair["source"]["value"] == values_by_revision[pair["source"]["revision"]]
        assert pair["target"]["value"] == values_by_revision[pair["target"]["revision"]]
        assert pair["source"]["page_uid"] == expected[Path(pair["source"]["rel_path"]).name]
        assert pair["target"]["page_uid"] == expected[Path(pair["target"]["rel_path"]).name]
        assert pair["revision_order_known"] is False
        assert pair["revision_order_basis"] == (
            "not_established_by_authoritative_metadata"
        )
        assert pair["source"]["chain_key"]
        assert pair["target"]["chain_key"]
        # The exact reading belongs to the exact revision side, never the
        # comparator's arbitrary value order.
        assert pair["source"]["chain_key"] == comparison["source"]["evidence_geometry"]["chain_key"]
        assert pair["target"]["chain_key"] == comparison["target"]["evidence_geometry"]["chain_key"]
    contract = build_review_contract(db, run_id)
    assert contract["counts"]["revision_change_findings"] == 2
    assert contract["counts"]["native_dimension_comparison_findings"] == 2
    assert not any(
        item.get("category") == "conflicting_dimension"
        for item in contract["findings"]
    )
    projection = contract["native_dimension_comparison"]
    assert projection["cross_revision_different_comparisons"] == 2
    assert projection["cross_revision_pairs_refused"] == 0
    assert projection["engineering_complete"] is True
    assert any("revision change" in note for note in contract["notes"])
    db.close()


def test_reversed_input_order_and_reversed_value_orientation_preserve_attribution(
    tmp_path,
):
    # Revision A is the *larger* value: a naive "A is old, B is new" or
    # "source is A" assumption would attribute the readings backwards.
    db, cfg, run_id, mapping = _run(
        tmp_path, a={"size": 550}, b={"issue": "B", "size": 500}
    )
    _detect(db, cfg, run_id)
    findings = _findings(db, run_id)
    assert len(findings) == 2
    values_by_revision = {"A": 550.0, "B": 500.0}
    pages_by_file = {"a.pdf": mapping["a.pdf"], "b.pdf": mapping["b.pdf"]}
    for finding in findings:
        comparison = json.loads(finding["comparison_json"])
        pair = comparison["revision_pair"]
        for side in ("source", "target"):
            revision = pair[side]["revision"]
            assert pair[side]["value"] == values_by_revision[revision]
            assert pair[side]["page_uid"] == pages_by_file[
                Path(pair[side]["rel_path"]).name
            ]
            assert pair[side]["chain_key"] == comparison[side]["evidence_geometry"][
                "chain_key"
            ]
        assert pair["attribution_consistent"] is True
        assert "550" in finding["summary_is"]
        assert "500" in finding["summary_is"]
    db.close()


def test_context_mismatch_refuses_cross_revision(tmp_path):
    db, cfg, run_id, _mapping = _run(
        tmp_path,
        a={"size": 500, "drawing_type": "Grunnmynd"},
        b={"issue": "B", "size": 550, "drawing_type": "Detalja"},
    )
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["cross_revision_pairs_admitted"] == 0
    assert report["cross_revision_refusal_counts"] == {
        CROSS_REVISION_REFUSAL_CONTEXT_MISMATCH: 2
    }
    assert _findings(db, run_id) == []
    assert outcome.analysis_coverage["engineering_rules"] == "partial"
    assert any(
        "refused" in note for note in build_review_contract(db, run_id)["notes"]
    )
    db.close()


def test_ambiguous_revision_evidence_refuses_cross_revision(tmp_path):
    db, cfg, run_id, mapping = _run(tmp_path, a={"size": 500}, b={"size": 550})
    from bim_engine.index_store import stable_hash

    # A real conflicting title-block read: issue B and a second explicit
    # revision C. The adapter must not choose one and must not invent a pair.
    field_hash = stable_hash(
        "test-titleblock-field", run_id, mapping["b.pdf"], "revision"
    )
    db.conn.execute(
        "INSERT INTO titleblock_fields (run_id, page_uid, field_key, field_value, "
        "method, confidence, field_key_hash) VALUES (?,?,?,?,?,?,?)",
        (run_id, mapping["b.pdf"], "revision", "C", "test_fixture", 1.0, field_hash),
    )
    db.conn.commit()
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["pairs_admitted"] == 0
    assert report["refusal_counts"] == {"revision_ambiguous": 2}
    assert report["cross_revision_pairs_admitted"] == 0
    assert _findings(db, run_id) == []
    assert outcome.analysis_coverage["engineering_rules"] == "partial"
    db.close()


@pytest.mark.parametrize(
    ("b_kwargs", "reason"),
    [
        ({"issue": "A", "include_issue": False}, "revision_missing"),
        ({"issue": "0"}, "revision_placeholder"),
    ],
)
def test_missing_or_placeholder_revision_refuses_cross_revision(
    tmp_path, b_kwargs, reason
):
    db, cfg, run_id, _mapping = _run(
        tmp_path, a={"size": 500}, b={"size": 550, **b_kwargs}
    )
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["pairs_admitted"] == 0
    assert report["refusal_counts"] == {reason: 2}
    assert report["cross_revision_pairs_admitted"] == 0
    assert _findings(db, run_id) == []
    db.close()


def test_similar_looking_unrelated_identifiers_are_not_a_revision_pair(tmp_path):
    db, cfg, run_id, _mapping = _run(
        tmp_path,
        a={"number": "21031-TC-902-20000-1", "size": 500},
        b={"number": "21031-TC-902-20000-2", "issue": "B", "size": 550},
    )
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["pairs_admitted"] == 0
    # The historical pair-level reason is preserved for compatibility; the new
    # additive reason makes the unproven base explicit.
    assert report["refusal_counts"] == {"revision_mismatch": 2}
    assert report["cross_revision_refusal_counts"] == {
        CROSS_REVISION_REFUSAL_BASE_UNPROVEN: 2
    }
    assert report["cross_revision_pairs_admitted"] == 0
    assert _findings(db, run_id) == []
    refusals = [
        item["detail"].get("revision_pair_refusal")
        for item in _comparisons(db, run_id)
        if item["detail"].get("revision_pair_refusal")
    ]
    assert refusals
    assert all(
        item and item["reason"] == CROSS_REVISION_REFUSAL_BASE_UNPROVEN
        for item in refusals
    )
    assert outcome.analysis_coverage["engineering_rules"] == "partial"
    db.close()


def test_different_element_marks_have_no_shared_subject(tmp_path):
    db, cfg, run_id, _mapping = _run(
        tmp_path, a={"mark": "S2", "size": 500}, b={"mark": "S3", "size": 550}
    )
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["pairs_considered"] == 0
    assert report["cross_revision_pairs_admitted"] == 0
    assert report["cross_revision_status"] == "completed"
    assert report["cross_revision_reason"] == "no_shared_mark_subject"
    assert report["engineering_complete"] is True
    assert _findings(db, run_id) == []
    assert outcome.analysis_coverage["engineering_rules"] == "complete"
    db.close()


def test_same_mark_but_incompatible_property_has_no_shared_subject(tmp_path):
    db, cfg, run_id, _mapping = _run(
        tmp_path,
        a={"size": 500, "include_depth": False},
        b={"issue": "B", "size": 550, "include_width": False},
    )
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["pairs_considered"] == 0
    assert report["cross_revision_pairs_admitted"] == 0
    assert report["cross_revision_reason"] == "no_shared_mark_subject"
    assert _findings(db, run_id) == []
    assert outcome.analysis_coverage["engineering_rules"] == "complete"
    db.close()


def test_duplicate_candidate_chains_do_not_multiply_revision_results(tmp_path):
    db, cfg, run_id, _mapping = _run(
        tmp_path,
        a={"size": 500, "footprints": 2},
        b={"issue": "B", "size": 550, "footprints": 2},
    )
    chains = db.conn.execute(
        "SELECT property_name, validation_status FROM dimension_chains "
        "WHERE run_id = ?",
        (run_id,),
    ).fetchall()
    assert len(chains) == 4
    assert all(row["validation_status"] == VALID_OK for row in chains)
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["cross_revision_different_comparisons"] == 2
    findings = _findings(db, run_id)
    assert len(findings) == 2
    assert len({f["fingerprint"] for f in findings}) == 2
    db.close()


def test_supported_unit_normalization_and_incompatible_units():
    unit, value, family, basis = normalize_dimension_quantity(
        parse_quantity("0.5 m"), None
    )
    assert (unit, value, family, basis) == ("mm", 500.0, "length", "explicit")

    mass_unit, mass_value, mass_family, _basis = normalize_dimension_quantity(
        parse_quantity("500 kg"), None
    )
    assert mass_unit == "kg"
    assert mass_value == 500.0
    assert mass_family != "length"

    # The shared comparator still refuses a non-length family; the cross-revision
    # adapter does not bypass it.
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
    other = replace(
        base,
        page_uid="b" * 64,
        raw_value="500",
        unit="kg",
        family="mass",
    )
    pair = frozenset({base.page_uid, other.page_uid})
    result = compare_dimension_pairs((base, other), connected_pairs={pair})
    assert other.comparable() is False
    assert result.conflicts == []
    assert result.equal_pairs == []


def test_same_revision_comparison_remains_a_native_dimension_conflict(tmp_path):
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda path: build_revision_column_pdf(
                path, number="21031-TC-902-20000-1-00-A41", issue="A", size=500
            ),
            "b.pdf": lambda path: build_revision_column_pdf(
                path, number="21031-TC-902-20000-1-00-A42", issue="A", size=550
            ),
        },
    )
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["cross_revision_pairs_considered"] == 0
    assert report["different_comparisons"] == 2
    findings = _findings(db, run_id)
    assert len(findings) == 2
    for finding in findings:
        assert finding["category"] == "conflicting_dimension"
        comparison = json.loads(finding["comparison_json"])
        assert comparison["pipeline"] == "v1_native"
        assert comparison["revision_pair"] is None
    assert build_review_contract(db, run_id)["counts"]["revision_change_findings"] == 0
    db.close()


def test_cross_revision_quarantine_is_a_limitation_not_a_finding(tmp_path):
    db, cfg, run_id, _mapping = _run(
        tmp_path,
        a={"size": 500},
        b={"issue": "B", "size": 550, "include_mm": False},
    )
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["cross_revision_quarantined_candidates"] == 2
    assert report["cross_revision_status"] == "completed"
    assert report["cross_revision_reason"] == "quarantined_evidence_present"
    assert report["cross_revision_pairs_admitted"] == 0
    assert report["engineering_complete"] is False
    assert _findings(db, run_id) == []
    assert outcome.analysis_coverage["engineering_rules"] == "partial"
    contract = build_review_contract(db, run_id)
    assert any("quarantined" in note for note in contract["notes"])
    assert any("quarantined" in text for text in contract["analysis_coverage"]["limitations"])
    db.close()


def test_three_revisions_have_no_chronology_and_bounded_pairs(tmp_path):
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="A", size=500
            ),
            "b.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="B", size=550
            ),
            "c.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="C", size=600
            ),
        },
    )
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["cross_revision_pairs_considered"] == 6
    assert report["cross_revision_pairs_admitted"] == 4
    assert report["cross_revision_pairs_suppressed_by_subject_anchor"] == 2
    findings = _findings(db, run_id)
    assert len(findings) == 4
    assert len({f["fingerprint"] for f in findings}) == len(findings)
    for finding in findings:
        comparison = json.loads(finding["comparison_json"])
        pair = comparison["revision_pair"]
        assert pair["revision_order_known"] is False
        assert pair["revision_order_basis"] == (
            "not_established_by_authoritative_metadata"
        )
        assert "nýrri" not in finding["summary_is"]
        assert "eldri" not in finding["summary_is"]
        assert pair["source"]["revision"] != pair["target"]["revision"]
    db.close()


def test_source_mutation_withholds_current_confirmation_and_preserves_review(
    tmp_path,
):
    db, cfg, run_id, _mapping = _run(
        tmp_path, a={"size": 500}, b={"issue": "B", "size": 550}
    )
    _detect(db, cfg, run_id)
    finding = _findings(db, run_id)[0]
    finding_id = int(finding["visual_finding_id"])
    fingerprint = finding["fingerprint"]
    VisualStore(db).set_visual_finding_review(
        finding_id,
        "accepted",
        note="CORE 3B review before source change",
        reviewed_by="QA",
    )
    before = build_review_contract(db, run_id)
    before_finding = next(
        item for item in before["findings"]
        if item.get("fingerprint") == fingerprint
    )
    assert before_finding["machine_stale"] is False

    build_revision_column_pdf(
        Path(cfg.source_root) / "b.pdf",
        number=NUMBER,
        issue="B",
        size=600,
    )
    after = build_review_contract(db, run_id)
    assert after["source_freshness"]["stale"] is True
    assert after["counts"]["confirmed_current"] == 0
    after_finding = next(
        item for item in after["findings"]
        if item.get("fingerprint") == fingerprint
    )
    assert after_finding["machine_stale"] is True
    assert after_finding["current_confirmation"] is False
    assert after_finding["review_status"] == "accepted"
    assert after_finding["review_note"] == "CORE 3B review before source change"
    db.close()


def test_repeat_detection_does_not_duplicate_cross_revision_results(tmp_path):
    db, cfg, run_id, _mapping = _run(
        tmp_path, a={"size": 500}, b={"issue": "B", "size": 550}
    )
    first = _detect(db, cfg, run_id).native_dimension_comparison
    assert first["findings_inserted"] == 2
    second = _detect(db, cfg, run_id).native_dimension_comparison
    assert second["findings_inserted"] == 0
    assert second["findings_refreshed"] == 2
    assert len(_findings(db, run_id)) == 2
    assert second["cross_revision_findings"] == 2
    assert second["cross_revision_findings_inserted"] == 0
    contract = build_review_contract(db, run_id)
    assert contract["counts"]["revision_change_findings"] == 2
    revision_items = [
        item
        for item in contract["comparisons"]["items"]
        if item.get("revision_pair")
    ]
    assert len(revision_items) == 2
    db.close()


def test_accepted_human_review_is_preserved_by_repeat_detection(tmp_path):
    db, cfg, run_id, _mapping = _run(
        tmp_path, a={"size": 500}, b={"issue": "B", "size": 550}
    )
    _detect(db, cfg, run_id)
    finding = _findings(db, run_id)[0]
    finding_id = int(finding["visual_finding_id"])
    fingerprint = finding["fingerprint"]
    VisualStore(db).set_visual_finding_review(
        finding_id,
        "accepted",
        note="Intentional revision change confirmed with the designer",
        reviewed_by="QA",
    )
    _detect(db, cfg, run_id)
    contract = build_review_contract(db, run_id)
    reviewed = next(
        item for item in contract["findings"]
        if item.get("fingerprint") == fingerprint
    )
    assert reviewed["review_status"] == "accepted"
    assert reviewed["review_note"] == (
        "Intentional revision change confirmed with the designer"
    )
    assert reviewed["machine_stale"] is False
    assert len(_findings(db, run_id)) == 2
    db.close()


def test_failed_cross_revision_pass_is_never_full_coverage(tmp_path, monkeypatch):
    db, cfg, run_id, _mapping = _run(
        tmp_path, a={"size": 500}, b={"issue": "B", "size": 550}
    )

    import bim_engine.native_dimension_comparison as native

    def _boom(*_args, **_kwargs):
        raise RuntimeError("synthetic cross-revision failure")

    monkeypatch.setattr(native, "_revision_pair_proof", _boom)
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["status"] == "failed"
    assert report["cross_revision_status"] == "failed"
    assert report["engineering_complete"] is False
    assert outcome.analysis_coverage["engineering_rules"] == "partial"
    assert outcome.analysis_coverage["overall_status"] == "partially_analyzed"
    assert _findings(db, run_id) == []
    assert "synthetic cross-revision failure" in str(report.get("reason") or "")
    assert any(
        "cross-revision" in note.lower() or "Cross-revision" in note
        for note in build_review_contract(db, run_id)["notes"]
    )
    db.close()


def test_v2_duplicate_projection_does_not_inflate_revision_counts():
    base = {
        "source_page_uid": "a" * 64,
        "target_page_uid": "b" * 64,
        "source_value_normalized": 500.0,
        "target_value_normalized": 550.0,
        "source_unit": "mm",
        "target_unit": "mm",
        "element_identifier": "COLUMN TYPE S2",
        "property_name": "cross_section_width",
        "direction": "horizontal",
        "comparison_state": "comparable_different",
        "outcome": "different_comparable",
        "machine_stale": False,
        "provenance_kinds": ["v1_native_dimension_consistency"],
    }
    v1 = {
        **base,
        "comparison_id": 1,
        "comparison_kind": "v1_native_dimension_consistency",
        "classification": "revision_change",
    }
    v2 = {
        **base,
        "comparison_id": 2,
        "comparison_kind": "v2_dimension_consistency",
        "classification": None,
        "provenance_kinds": ["v2_dimension_consistency"],
    }
    deduped = _dedupe_v2_duplicate_comparisons([v1, v2])
    assert len(deduped) == 1
    assert deduped[0]["comparison_id"] == 1
    assert len(deduped[0]["duplicate_comparisons"]) == 1
    assert deduped[0]["duplicate_comparisons"][0]["comparison_id"] == 2
    assert set(deduped[0]["provenance_kinds"]) == {
        "v1_native_dimension_consistency",
        "v2_dimension_consistency",
    }

    stale_v1 = {**v1, "machine_stale": True}
    assert len(_dedupe_v2_duplicate_comparisons([stale_v1, v2])) == 2

    f1 = {
        "finding_id": 1,
        "category": VCAT_REVISION_CHANGE,
        "producer": "v1_native",
        "origin": "native_dimension_comparison",
        "confidence": CONF_REVISION_CHANGE,
        "review_status": "unreviewed",
        "review_note": None,
        "machine_stale": False,
        "_claim_signature": ("same",),
    }
    f2 = {
        "finding_id": 3,
        "category": "conflicting_dimension",
        "producer": "v2_deterministic",
        "origin": "v2_deterministic_comparison",
        "confidence": "possible_inconsistency",
        "review_status": "accepted",
        "review_note": "V2 review preserved",
        "machine_stale": False,
        "_claim_signature": ("same",),
    }
    findings = _dedupe_v2_duplicate_findings([f1, f2])
    assert len(findings) == 1
    assert findings[0]["finding_id"] == 1
    assert len(findings[0]["duplicate_claims"]) == 1
    assert findings[0]["duplicate_claims"][0]["review_status"] == "accepted"
    assert findings[0]["duplicate_claims"][0]["review_note"] == "V2 review preserved"
    assert "_claim_signature" not in findings[0]

    stale_f1 = {**f1, "machine_stale": True, "_claim_signature": ("same",)}
    assert len(_dedupe_v2_duplicate_findings([stale_f1, f2])) == 2


def test_contract_and_both_pdfs_expose_revision_meaning(tmp_path):
    db, cfg, run_id, _mapping = _run(
        tmp_path, a={"size": 500}, b={"issue": "B", "size": 550}
    )
    _detect(db, cfg, run_id)
    contract = build_review_contract(db, run_id)
    finding = next(
        item for item in contract["findings"]
        if item["category"] == VCAT_REVISION_CHANGE
    )
    pair = finding["revision_pair"]
    assert pair["attribution_consistent"] is True
    assert pair["revision_order_known"] is False
    assert pair["source"]["value"] in (500.0, 550.0)
    assert pair["target"]["value"] in (500.0, 550.0)
    assert pair["source"]["revision"] in ("A", "B")
    assert pair["target"]["revision"] in ("A", "B")
    assert pair["source"]["revision"] != pair["target"]["revision"]
    identity = pair["identity_evidence"]
    assert identity["admitted"] is True
    assert identity["identity_basis"] == "printed_titleblock_identifier"
    assert identity["competing_titleblock_identifiers"] is False
    assert identity["ambiguity_evaluated"] is True
    assert pair["admission_reason"].startswith(
        "complete_unambiguous_printed_titleblock_identifier_equal"
    )
    for side in ("source", "target"):
        assert identity[side]["printed_titleblock_identifier"] == NUMBER
        assert identity[side]["normalized_printed_titleblock_identifier"] == NUMBER
        assert pair[side]["titleblock_identifier"] == NUMBER
        assert pair[side]["identity_agreement"] == "titleblock_only"
        assert pair[side]["identity_ambiguity"] is None

    report_data = collect_report_data(db, run_id, ReportOptions())
    assert any(
        "cross-revision" in line.lower() or "útgáfa" in line.lower()
        for line in report_data["limitations"]
    )
    management = build_review_report_pdf(
        db,
        run_id,
        options=ReportOptions(
            report_kind="management", include_evidence=False, scope="all"
        ),
        output_path=tmp_path / "core3b-management.pdf",
    )
    detailed = build_review_report_pdf(
        db,
        run_id,
        options=ReportOptions(
            report_kind="detailed", include_evidence=False, scope="all"
        ),
        output_path=tmp_path / "core3b-detailed.pdf",
    )
    management_text = _pdf_text(Path(management.output_path))
    detailed_text = _pdf_text(Path(detailed.output_path))
    for text in (management_text, detailed_text):
        # Both reporting experiences must preserve the *classification* and not
        # relabel an ordinary revision as a dimension defect.
        assert "Breyting" in text
        assert "málsetningu" in text
        assert "Misræmi í vídd" not in text
    assert "500" in detailed_text and "550" in detailed_text
    assert "útgáfu A" in detailed_text or "útgáfa A" in detailed_text
    assert "útgáfu B" in detailed_text or "útgáfa B" in detailed_text
    assert "Röð útgáfa er ekki staðfest" in detailed_text
    assert "ekki staðfest hönnunarvilla" in detailed_text
    assert "Prentað auðkenni í titilblokk" in detailed_text
    assert NUMBER in detailed_text
    assert "engin tvíræðni" in detailed_text
    db.close()

def test_filename_only_identity_is_refused_as_a_revision_base(tmp_path):
    # Two files with the same filename in different folders, no printed
    # title-block drawing-number value, explicit distinct revisions. The
    # filename is supporting context only; it cannot establish a base drawing.
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            f"one/{NUMBER}.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, include_number=False, issue="A", size=500
            ),
            f"two/{NUMBER}.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, include_number=False, issue="B", size=550
            ),
        },
    )
    identities = [
        dict(row)
        for row in db.conn.execute(
            "SELECT full_identifier, titleblock_identifier, filename_identifier, "
            "agreement, evidence_json FROM drawing_identities WHERE run_id = ?",
            (run_id,),
        )
    ]
    assert len(identities) == 2
    for identity in identities:
        assert identity["agreement"] == "filename_only"
        assert identity["titleblock_identifier"] is None
        assert identity["filename_identifier"] == NUMBER
        assert json.loads(identity["evidence_json"])["ambiguity"] is None

    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["cross_revision_pairs_admitted"] == 0
    assert report["cross_revision_pairs_refused"] == 2
    assert report["cross_revision_refusal_counts"] == {
        CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_MISSING: 2
    }
    assert report["cross_revision_findings_inserted"] == 0
    assert report["engineering_complete"] is False
    assert outcome.analysis_coverage["engineering_rules"] == "partial"
    assert _findings(db, run_id) == []

    refusals = _revision_refusals(db, run_id)
    assert len(refusals) == 2
    for refusal in refusals:
        assert refusal["reason"] == CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_MISSING
        assert refusal["base_identifier"] is None
        assert refusal["normalized_base_identifier"] is None
        evidence = refusal["identity_evidence"]
        assert evidence["admitted"] is False
        assert evidence["identity_basis"] == "printed_titleblock_identifier"
        assert evidence["ambiguity_evaluated"] is True
        assert evidence["competing_titleblock_identifiers"] is False
        for side in ("source", "target"):
            assert evidence[side]["agreement"] == "filename_only"
            assert evidence[side]["printed_titleblock_identifier"] is None
            assert evidence[side]["filename_identifier"] == NUMBER
    contract = build_review_contract(db, run_id)
    projection = contract["native_dimension_comparison"]
    assert projection["cross_revision_pairs_admitted"] == 0
    assert projection["cross_revision_pairs_refused"] == 2
    assert projection["cross_revision_refusal_counts"] == {
        CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_MISSING: 2
    }
    assert projection["cross_revision_limited"] is True
    assert contract["analysis_coverage"]["engineering_rules"] == "partial"
    assert any("refused" in note for note in contract["notes"])
    db.close()


def test_competing_printed_titleblock_identifiers_are_refused(tmp_path):
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda path: build_revision_column_pdf(
                path,
                number=NUMBER,
                extra_number="99999-TC-902-20000-9",
                issue="A",
                size=500,
            ),
            "b.pdf": lambda path: build_revision_column_pdf(
                path,
                number=NUMBER,
                extra_number="88888-TC-902-20000-8",
                issue="B",
                size=550,
            ),
        },
    )
    identities = [
        dict(row)
        for row in db.conn.execute(
            "SELECT full_identifier, titleblock_identifier, agreement, evidence_json "
            "FROM drawing_identities WHERE run_id = ?",
            (run_id,),
        )
    ]
    assert len(identities) == 2
    for identity in identities:
        evidence = json.loads(identity["evidence_json"])
        assert identity["agreement"] == "titleblock_only"
        assert identity["titleblock_identifier"] == NUMBER
        assert "multiple competing title-block identifiers" in evidence["ambiguity"]

    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["cross_revision_pairs_admitted"] == 0
    assert report["cross_revision_pairs_refused"] == 2
    assert report["cross_revision_refusal_counts"] == {
        CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_AMBIGUOUS: 2
    }
    assert report["engineering_complete"] is False
    assert outcome.analysis_coverage["engineering_rules"] == "partial"
    assert _findings(db, run_id) == []

    refusals = _revision_refusals(db, run_id)
    assert len(refusals) == 2
    for refusal in refusals:
        assert (
            refusal["reason"]
            == CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_AMBIGUOUS
        )
        # The selected primary number is never presented as a proven base.
        assert refusal["base_identifier"] is None
        assert refusal["normalized_base_identifier"] is None
        evidence = refusal["identity_evidence"]
        assert evidence["admitted"] is False
        assert evidence["competing_titleblock_identifiers"] is True
        ambiguities = [
            evidence[side]["ambiguity"] for side in ("source", "target")
        ]
        assert all(
            ambiguity
            and "multiple competing title-block identifiers" in ambiguity
            for ambiguity in ambiguities
        )
    db.close()


def test_one_printed_and_one_filename_only_identity_is_refused(tmp_path):
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "valid.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="A", size=500
            ),
            f"{NUMBER}.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, include_number=False, issue="B", size=550
            ),
        },
    )
    agreements = {
        row["agreement"]
        for row in db.conn.execute(
            "SELECT agreement FROM drawing_identities WHERE run_id = ?",
            (run_id,),
        )
    }
    assert agreements == {"titleblock_only", "filename_only"}

    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["cross_revision_pairs_admitted"] == 0
    assert report["cross_revision_refusal_counts"] == {
        CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_MISSING: 2
    }
    assert report["engineering_complete"] is False
    assert outcome.analysis_coverage["engineering_rules"] == "partial"
    assert _findings(db, run_id) == []
    for refusal in _revision_refusals(db, run_id):
        evidence = refusal["identity_evidence"]
        assert refusal["base_identifier"] is None
        assert {
            evidence["source"]["agreement"],
            evidence["target"]["agreement"],
        } == {"titleblock_only", "filename_only"}
    db.close()


def test_matching_printed_identity_with_different_filenames_is_admitted(tmp_path):
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "sheet-alpha.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="A", size=500
            ),
            "sheet-beta.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="B", size=550
            ),
        },
    )
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["cross_revision_pairs_admitted"] == 2
    assert report["cross_revision_refusal_counts"] == {}
    assert report["engineering_complete"] is True
    findings = _findings(db, run_id)
    assert len(findings) == 2
    for finding in findings:
        pair = json.loads(finding["comparison_json"])["revision_pair"]
        assert pair["base_identifier"] == NUMBER
        assert pair["normalized_base_identifier"] == NUMBER
        evidence = pair["identity_evidence"]
        assert evidence["admitted"] is True
        assert evidence["identity_basis"] == "printed_titleblock_identifier"
        assert evidence["competing_titleblock_identifiers"] is False
        assert evidence["ambiguity_evaluated"] is True
        for side in ("source", "target"):
            assert evidence[side]["printed_titleblock_identifier"] == NUMBER
            assert evidence[side]["agreement"] == "titleblock_only"
            assert evidence[side]["ambiguity"] is None
    db.close()


def test_placeholder_printed_drawing_number_cannot_establish_a_base(tmp_path):
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda path: build_revision_column_pdf(
                path, number="-", issue="A", size=500
            ),
            "b.pdf": lambda path: build_revision_column_pdf(
                path, number="-", issue="B", size=550
            ),
        },
    )
    # The identity layer rejects a punctuation-only placeholder before it can
    # become a printed identity. The refusal is therefore the existing general
    # identity refusal, and no cross-revision proof is even considered.
    identities = [
        dict(row)
        for row in db.conn.execute(
            "SELECT full_identifier, titleblock_identifier, agreement "
            "FROM drawing_identities WHERE run_id = ?",
            (run_id,),
        )
    ]
    assert all(row["titleblock_identifier"] is None for row in identities)
    assert all(row["agreement"] == "none" for row in identities)

    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["cross_revision_pairs_admitted"] == 0
    assert report["cross_revision_pairs_considered"] == 0
    assert report["refusal_counts"] == {"identity_missing_or_conflicting": 2}
    assert report["engineering_complete"] is False
    assert outcome.analysis_coverage["engineering_rules"] == "partial"
    assert _findings(db, run_id) == []
    assert _revision_refusals(db, run_id) == []
    db.close()


def test_same_revision_is_not_a_cross_revision_change(tmp_path):
    db, cfg, run_id, _mapping = _run(
        tmp_path, a={"size": 500}, b={"issue": "A", "size": 550}
    )
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["cross_revision_pairs_admitted"] == 0
    assert report["cross_revision_findings_inserted"] == 0
    findings = _findings(db, run_id)
    assert findings
    assert all(finding["category"] != VCAT_REVISION_CHANGE for finding in findings)
    contract = build_review_contract(db, run_id)
    assert contract["counts"]["revision_change_findings"] == 0
    for item in _comparisons(db, run_id):
        assert item["detail"].get("revision_pair") is None
    db.close()


def test_unavailable_source_bytes_cannot_claim_a_current_revision_change(tmp_path):
    db, cfg, run_id, _mapping = _run(
        tmp_path, a={"size": 500}, b={"issue": "B", "size": 550}
    )
    _detect(db, cfg, run_id)
    finding = _findings(db, run_id)[0]
    fingerprint = finding["fingerprint"]
    (Path(cfg.source_root) / "b.pdf").unlink()
    contract = build_review_contract(db, run_id)
    assert contract["source_freshness"]["stale"] is True
    assert contract["counts"]["confirmed_current"] == 0
    unavailable = next(
        item for item in contract["findings"]
        if item.get("fingerprint") == fingerprint
    )
    assert unavailable["machine_stale"] is True
    assert unavailable["current_confirmation"] is False
    db.close()


def test_valid_pair_survives_an_unrelated_invalid_identity(tmp_path):
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "alpha.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="A", size=500
            ),
            "beta.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="B", size=550
            ),
            f"invalid/{NUMBER}.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, include_number=False, issue="C", size=600
            ),
        },
    )
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    # The valid printed pair is still compared; the filename-only third page is
    # refused as a candidate revision and never suppresses the valid pair.
    assert report["cross_revision_pairs_admitted"] == 2
    assert report["cross_revision_refusal_counts"] == {
        CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_MISSING: 4
    }
    findings = _findings(db, run_id)
    assert len(findings) == 2
    for finding in findings:
        pair = json.loads(finding["comparison_json"])["revision_pair"]
        assert pair["base_identifier"] == NUMBER
        assert {pair["source"]["revision"], pair["target"]["revision"]} == {
            "A",
            "B",
        }
    assert outcome.analysis_coverage["engineering_rules"] == "partial"
    db.close()


def test_repeat_detection_does_not_duplicate_revision_refusals(tmp_path):
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "one/{}.pdf".format(NUMBER): lambda path: build_revision_column_pdf(
                path, number=NUMBER, include_number=False, issue="A", size=500
            ),
            "two/{}.pdf".format(NUMBER): lambda path: build_revision_column_pdf(
                path, number=NUMBER, include_number=False, issue="B", size=550
            ),
        },
    )
    first = _detect(db, cfg, run_id)
    first_count = len(_comparisons(db, run_id))
    first_refusals = len(_revision_refusals(db, run_id))
    assert first.native_dimension_comparison["cross_revision_pairs_refused"] == 2
    second = _detect(db, cfg, run_id)
    assert second.native_dimension_comparison["cross_revision_pairs_refused"] == 2
    assert second.native_dimension_comparison["cross_revision_findings_inserted"] == 0
    assert len(_comparisons(db, run_id)) == first_count
    assert len(_revision_refusals(db, run_id)) == first_refusals == 2
    assert _findings(db, run_id) == []
    db.close()

def test_revision_proof_orientation_moves_identity_provenance_with_the_sides():
    from bim_engine.native_dimension_comparison import _revision_proof_for_comparator

    proof = {
        "base_identifier": NUMBER,
        "source": {"page_uid": "a" * 64, "rel_path": "a.pdf", "revision": "A"},
        "target": {"page_uid": "b" * 64, "rel_path": "b.pdf", "revision": "B"},
        "identity_evidence": {
            "source": {
                "page_uid": "a" * 64,
                "rel_path": "a.pdf",
                "printed_titleblock_identifier": NUMBER,
                "revision": "A",
            },
            "target": {
                "page_uid": "b" * 64,
                "rel_path": "b.pdf",
                "printed_titleblock_identifier": NUMBER,
                "revision": "B",
            },
        },
    }
    oriented = _revision_proof_for_comparator(
        proof, "b" * 64, "a" * 64
    )
    assert oriented is not None
    assert oriented["orientation_swapped"] is True
    assert oriented["source"]["page_uid"] == "b" * 64
    assert oriented["target"]["page_uid"] == "a" * 64
    assert oriented["identity_evidence"]["source"]["page_uid"] == "b" * 64
    assert oriented["identity_evidence"]["source"]["rel_path"] == "b.pdf"
    assert oriented["identity_evidence"]["target"]["page_uid"] == "a" * 64
    assert oriented["identity_evidence"]["target"]["rel_path"] == "a.pdf"
    assert _revision_proof_for_comparator(proof, "c" * 64, "a" * 64) is None

# ---------------------------------------------------------------------------
# CORE 3B-F � identity evidence authority
# ---------------------------------------------------------------------------


IDENTITY_SELECT = """
SELECT di.identity_id, di.evidence_json, di.titleblock_identifier,
       di.full_identifier, di.normalized_identifier
FROM drawing_identities di
JOIN run_pages rp ON rp.page_uid = di.page_uid AND rp.run_id = di.run_id
JOIN run_files rf ON rf.run_file_id = rp.run_file_id
WHERE di.run_id = ? AND rf.rel_path = ?
"""


def _identity_by_path(db: Database, run_id: str, rel_path: str) -> dict:
    row = db.conn.execute(IDENTITY_SELECT, (run_id, rel_path)).fetchone()
    assert row is not None, f"no identity for {rel_path}"
    return dict(row)


def _patch_identity(
    db: Database,
    run_id: str,
    rel_path: str,
    mutate_evidence,
    *,
    columns: dict | None = None,
) -> None:
    row = _identity_by_path(db, run_id, rel_path)
    evidence = json.loads(row["evidence_json"] or "{}")
    mutate_evidence(evidence)
    assignments = ["evidence_json = ?"]
    params: list = [json.dumps(evidence, ensure_ascii=False, sort_keys=True)]
    for column, value in (columns or {}).items():
        assignments.append(f"{column} = ?")
        params.append(value)
    params.append(int(row["identity_id"]))
    db.conn.execute(
        f"UPDATE drawing_identities SET {', '.join(assignments)} "
        "WHERE identity_id = ?",
        params,
    )
    db.conn.commit()


def _make_titleblock_ocr_only(evidence: dict) -> None:
    # Exactly the production identity-layer shape for an OCR-only title block.
    evidence["titleblock_evidence_origin"] = "ocr"
    evidence["ocr_only_titleblock_identity"] = True


def _make_titleblock_fused(evidence: dict) -> None:
    evidence["titleblock_evidence_origin"] = "fused"
    evidence["ocr_only_titleblock_identity"] = False


def test_ocr_only_printed_identity_cannot_authorize_a_revision_pair(tmp_path):
    db, cfg, run_id, _mapping = _run(tmp_path, a={"size": 500}, b={"size": 550})
    for rel_path in ("a.pdf", "b.pdf"):
        _patch_identity(db, run_id, rel_path, _make_titleblock_ocr_only)

    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["cross_revision_pairs_admitted"] == 0
    assert report["cross_revision_pairs_refused"] == 2
    assert report["cross_revision_refusal_counts"] == {
        CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_OCR_SUPPORTED: 2
    }
    assert report["cross_revision_findings_inserted"] == 0
    assert report["engineering_complete"] is False
    assert outcome.analysis_coverage["engineering_rules"] == "partial"
    assert _findings(db, run_id) == []

    for refusal in _revision_refusals(db, run_id):
        assert (
            refusal["reason"]
            == CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_OCR_SUPPORTED
        )
        # The actual evidence origin is preserved; no native source is invented.
        for side in ("source", "target"):
            evidence = refusal["identity_evidence"][side]
            assert evidence["titleblock_evidence_origin"] == "ocr"
            assert evidence["ocr_only_titleblock_identity"] is True
    db.close()


def test_wrong_ocr_reading_cannot_pair_two_different_source_drawings(tmp_path):
    # b.pdf really prints a different drawing number. The persisted identity is
    # then given the OCR-only shape of a misread that matches a.pdf's number.
    db, cfg, run_id, _mapping = _run(
        tmp_path,
        a={"number": NUMBER, "size": 500},
        b={"number": "99999-TC-902-20000-9", "size": 550},
    )
    for rel_path in ("a.pdf", "b.pdf"):
        _patch_identity(
            db,
            run_id,
            rel_path,
            _make_titleblock_ocr_only,
            columns={
                "titleblock_identifier": NUMBER,
                "full_identifier": NUMBER,
                "normalized_identifier": NUMBER,
            },
        )

    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["cross_revision_pairs_admitted"] == 0
    assert report["cross_revision_refusal_counts"] == {
        CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_OCR_SUPPORTED: 2
    }
    assert _findings(db, run_id) == []
    assert outcome.analysis_coverage["engineering_rules"] == "partial"
    db.close()


def test_one_native_and_one_ocr_only_identity_is_refused(tmp_path):
    db, cfg, run_id, _mapping = _run(tmp_path, a={"size": 500}, b={"size": 550})
    _patch_identity(db, run_id, "b.pdf", _make_titleblock_ocr_only)

    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["cross_revision_pairs_admitted"] == 0
    assert report["cross_revision_refusal_counts"] == {
        CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_OCR_SUPPORTED: 2
    }
    assert _findings(db, run_id) == []
    for refusal in _revision_refusals(db, run_id):
        # One side may inherit no authority from the other side.
        origins = {
            refusal["identity_evidence"][side]["titleblock_evidence_origin"]
            for side in ("source", "target")
        }
        assert origins == {"native", "ocr"}
    db.close()


def test_fused_native_field_identity_remains_admitted(tmp_path):
    db, cfg, run_id, _mapping = _run(tmp_path, a={"size": 500}, b={"size": 550})
    for rel_path in ("a.pdf", "b.pdf"):
        _patch_identity(db, run_id, rel_path, _make_titleblock_fused)

    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["cross_revision_pairs_admitted"] == 2
    assert report["cross_revision_findings_inserted"] == 2
    findings = _findings(db, run_id)
    assert len(findings) == 2
    for finding in findings:
        evidence = json.loads(finding["comparison_json"])["revision_pair"][
            "identity_evidence"
        ]
        for side in ("source", "target"):
            assert evidence[side]["titleblock_evidence_origin"] == "fused"
            assert evidence[side]["ocr_only_titleblock_identity"] is False
    db.close()


def test_ocr_revision_field_cannot_borrow_native_base_authority(tmp_path):
    db, cfg, run_id, _mapping = _run(tmp_path, a={"size": 500}, b={"size": 550})

    def _ocr_revision(evidence: dict) -> None:
        origins = dict(evidence.get("titleblock_field_origins") or {})
        origins["issue"] = "ocr"
        evidence["titleblock_field_origins"] = origins

    _patch_identity(db, run_id, "b.pdf", _ocr_revision)

    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["cross_revision_pairs_admitted"] == 0
    assert report["cross_revision_refusal_counts"] == {
        CROSS_REVISION_REFUSAL_EVIDENCE_AUTHORITY_UNPROVEN: 2
    }
    assert _findings(db, run_id) == []
    for refusal in _revision_refusals(db, run_id):
        assert (
            refusal["reason"]
            == CROSS_REVISION_REFUSAL_EVIDENCE_AUTHORITY_UNPROVEN
        )
        evidence = refusal["identity_evidence"]
        # The base number itself is still native on both sides; only the
        # independent revision field is unresolved. Comparator orientation may
        # put the mutated page on either side, so inspect the union.
        for side in ("source", "target"):
            assert evidence[side]["titleblock_evidence_origin"] == "native"
            assert evidence[side]["ocr_only_titleblock_identity"] is False
        revision_origins = [
            origin
            for side in ("source", "target")
            for origin in evidence[side]["revision_evidence_origins"]
        ]
        assert "ocr" in revision_origins
    db.close()


def test_unverified_or_legacy_identity_origin_fails_closed(tmp_path):
    db, cfg, run_id, _mapping = _run(tmp_path, a={"size": 500}, b={"size": 550})

    def _drop_origin(evidence: dict) -> None:
        evidence.pop("titleblock_evidence_origin", None)
        evidence.pop("ocr_only_titleblock_identity", None)

    _patch_identity(db, run_id, "a.pdf", _drop_origin)

    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["cross_revision_pairs_admitted"] == 0
    assert report["cross_revision_refusal_counts"] == {
        CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_AUTHORITY_UNPROVEN: 2
    }
    assert _findings(db, run_id) == []
    assert outcome.analysis_coverage["engineering_rules"] == "partial"
    db.close()


def test_valid_pair_survives_an_ocr_only_pair(tmp_path):
    other = "21031-TC-902-20000-2"
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "valid-a.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="A", size=500
            ),
            "valid-b.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="B", size=550
            ),
            "ocr-a.pdf": lambda path: build_revision_column_pdf(
                path, number=other, issue="C", size=500
            ),
            "ocr-b.pdf": lambda path: build_revision_column_pdf(
                path, number=other, issue="D", size=550
            ),
        },
    )
    for rel_path in ("ocr-a.pdf", "ocr-b.pdf"):
        _patch_identity(db, run_id, rel_path, _make_titleblock_ocr_only)

    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["cross_revision_pairs_admitted"] == 2
    # Every candidate pair involving an OCR-only page is refused on authority;
    # the OCR-only pair itself is among them. The exact count depends on the
    # shared-mark pair graph, so assert the honest minimum and the absence of an
    # OCR-derived revision finding.
    assert (
        report["cross_revision_refusal_counts"].get(
            CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_OCR_SUPPORTED, 0
        )
        >= 2
    )
    findings = _findings(db, run_id)
    assert len(findings) == 2
    for finding in findings:
        pair = json.loads(finding["comparison_json"])["revision_pair"]
        assert pair["base_identifier"] == NUMBER
    assert outcome.analysis_coverage["engineering_rules"] == "partial"
    db.close()


def test_repeat_detection_does_not_duplicate_ocr_authority_refusals(tmp_path):
    db, cfg, run_id, _mapping = _run(tmp_path, a={"size": 500}, b={"size": 550})
    for rel_path in ("a.pdf", "b.pdf"):
        _patch_identity(db, run_id, rel_path, _make_titleblock_ocr_only)

    first = _detect(db, cfg, run_id)
    first_count = len(_comparisons(db, run_id))
    first_refusals = len(_revision_refusals(db, run_id))
    assert first.native_dimension_comparison["cross_revision_pairs_refused"] == 2

    second = _detect(db, cfg, run_id)
    assert second.native_dimension_comparison["cross_revision_pairs_refused"] == 2
    assert second.native_dimension_comparison["cross_revision_findings_inserted"] == 0
    assert len(_comparisons(db, run_id)) == first_count
    assert len(_revision_refusals(db, run_id)) == first_refusals == 2
    assert _findings(db, run_id) == []
    db.close()
