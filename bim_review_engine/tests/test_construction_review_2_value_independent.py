"""CONSTRUCTION REVIEW-2 value-independent cross-drawing correspondence tests.

These tests exercise the production structural correspondence rule, the production
adapter and the production comparison/finding path on real PDFs written by the
shared CORE-Q10/Q12 fixtures. No grid classification, correspondence result or
comparison is injected.

The central proof obligation is deliberately *not* "an equal value is found". It
is:

* the correspondence is established from independent structure;
* the same structure admits a pair whose printed values differ;
* the unchanged comparator then reports the difference as an advisory inquiry;
* an unqualified candidate is refused even when its values happen to agree.
"""

from __future__ import annotations

import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

import pytest

from bim_engine.config import Config
from bim_engine.correspondence_contract import (
    COMPARISON_ELIGIBILITY,
    CORRESPONDENCE_CONTRACT_VERSION,
    LEVEL_ENGINEERING_PROPERTY,
    LEVEL_PHYSICAL_INSTANCE,
    LEVEL_TYPE_LEVEL_SUBJECT,
    CorrespondenceContractError,
    build_correspondence_contract,
    contract_is_comparison_eligible,
)
from bim_engine.grid_correspondence import (
    AMBIGUOUS_OR_COMPETING,
    CORRESPONDENCE_CANDIDATE,
    CORRESPONDENCE_CONFIRMED,
    CORRESPONDENCE_CONFIRMED_VALUE_INDEPENDENT,
    CORRESPONDENCE_MODE_VALUE_AGREEMENT,
    CORRESPONDENCE_MODE_VALUE_INDEPENDENT,
    INSUFFICIENT_EVIDENCE,
    UNSUPPORTED,
    build_grid_correspondence,
)
from bim_engine.grid_subject_comparison import (
    GRID_SUBJECT_COMPARISON_VERSION,
    find_grid_subject_correspondences,
)
from bim_engine.index_store import stable_hash
from bim_engine.native_dimension_comparison import (
    NATIVE_DIMENSION_COMPARISON_VERSION,
    grid_correspondence_engineering_gap,
    run_native_dimension_comparison,
)
from bim_engine.storage import Database
from tests._core_q10_fixture import MM_PER_PT, grid_sheet
from tests._core_q12_fixture import (
    _seed_identity,
    add_identity_row,
    relationship,
    run_pair,
    top_grid,
)
from tests._pdf_fixture import run_pdf_run

LABELS = ("A8", "A9", "A10", "A11")
VALUES = (7380.0, 5820.0, 7400.0)


def _spec(
    name: str,
    *,
    values: tuple[float, ...] = VALUES,
    labels: tuple[str, ...] = LABELS,
    number: str | None = None,
    identifier: str | None = None,
    scale_label: str = "1:100",
    mm_per_pt: float = MM_PER_PT,
    reverse: bool = False,
    project_number: str = "77031",
) -> dict[str, Any]:
    axes, dimensions = top_grid(
        labels, values, reverse=reverse, mm_per_pt=mm_per_pt
    )
    return {
        "name": name,
        "axes": axes,
        "dimensions": dimensions,
        "number": number or name.replace(".pdf", ""),
        "identifier": identifier
        or f"C50.{stable_hash('cr2-spec-identifier', name)[:6].upper()}",
        "scale_label": scale_label,
        "mm_per_pt": mm_per_pt,
        "project_number": project_number,
    }


def _seed_relationship(
    db: Database,
    run_id: str,
    source_page_uid: str,
    target_page_uid: str,
) -> None:
    """Persist the independent shared-section relationship the rule requires.

    The production relationship loader reads
    ``visual_comparisons.deterministic_json.relationship``. This fixture seeds
    that already-persisted relationship; it does not seed any grid result.
    """

    visual_run_id = stable_hash("cr2-seed-visual-run", run_id)
    now = datetime.now(timezone.utc).isoformat()
    db.conn.execute(
        "INSERT OR IGNORE INTO visual_runs ("
        "visual_run_id, run_id, phase, status, prompt_version, "
        "response_schema_version, visual_rule_version, engine_version, "
        "schema_version, authorized, is_live, started_at"
        ") VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            visual_run_id,
            run_id,
            "cr2_relationship_seed",
            "completed",
            "0.0.0",
            "0.0.0",
            "0.0.0",
            "0.0.0",
            18,
            1,
            0,
            now,
        ),
    )
    payload = {
        "relationship": {
            "edge_basis": "shared_section_reference_context",
            "shared_target_page_uids": ["section-target"],
            "shared_target_identifiers": ["SECTION-1"],
            "project": "77031",
            "discipline": "BURÐARVIRKI",
        }
    }
    db.conn.execute(
        "INSERT INTO visual_comparisons ("
        "visual_run_id, run_id, source_page_uid, target_page_uid, outcome, "
        "created_at, deterministic_json"
        ") VALUES (?,?,?,?,?,?,?)",
        (
            visual_run_id,
            run_id,
            source_page_uid,
            target_page_uid,
            "equal",
            now,
            json.dumps(payload),
        ),
    )
    db.conn.commit()


def _run(tmp_path, left: Mapping[str, Any], right: Mapping[str, Any], *, seed_relationship: bool = True, competing_identity: bool = False):
    specs = [left, right]
    pdfs = {}
    for spec in specs:
        pdfs[str(spec["name"])] = (
            lambda path, spec=spec: grid_sheet(
                path,
                axes=tuple(spec["axes"]),
                dimension=spec["dimensions"][0],
                extra_dimensions=tuple(spec["dimensions"][1:]),
                scale_label=str(spec["scale_label"]),
                number=str(spec["number"]),
                project=str(spec.get("project_number") or "77031"),
                mm_per_pt=float(spec["mm_per_pt"]),
            )
        )
    db, cfg, run_id, mapping = run_pdf_run(tmp_path, pdfs)
    for spec in specs:
        _seed_identity(
            db,
            run_id,
            mapping[str(spec["name"])],
            identifier=str(spec["identifier"]),
            project_number=str(spec.get("project_number") or "77031"),
            discipline="BURÐARVIRKI",
        )
    if competing_identity:
        add_identity_row(
            db,
            run_id,
            mapping[str(right["name"])],
            identifier="C50.999",
            agreement="disagree",
        )
    if seed_relationship:
        _seed_relationship(
            db,
            run_id,
            mapping[str(left["name"])],
            mapping[str(right["name"])],
        )
    return db, cfg, run_id, mapping


def _projections(db: Database, run_id: str, mapping: Mapping[str, str], *, left: str, right: str, relationships: bool = True):
    pair = (mapping[left], mapping[right])
    rel = (
        {frozenset(pair): relationship()}
        if relationships
        else {}
    )
    q12 = build_grid_correspondence(
        db,
        run_id,
        page_pairs=[pair],
        page_relationships=rel,
        correspondence_mode=CORRESPONDENCE_MODE_VALUE_AGREEMENT,
    )
    vi = build_grid_correspondence(
        db,
        run_id,
        page_pairs=[pair],
        page_relationships=rel,
        correspondence_mode=CORRESPONDENCE_MODE_VALUE_INDEPENDENT,
    )
    return q12, vi


def _comparison_payloads(db: Database, pipeline: str = "v1_grid_correspondence"):
    rows = []
    for (raw,) in db.conn.execute(
        "SELECT deterministic_json FROM visual_comparisons ORDER BY comparison_id"
    ):
        payload = json.loads(raw or "{}")
        if payload.get("comparison_pipeline") == pipeline:
            rows.append(payload)
    return rows


def _run_comparison(db: Database, cfg: Config, run_id: str):
    cfg.native_dimension_comparison_enabled = True
    return run_native_dimension_comparison(db, run_id, config=cfg).to_dict()


# ---------------------------------------------------------------------------
# Gate A: correspondence is established without the compared values
# ---------------------------------------------------------------------------


def test_equal_values_structural_correspondence_is_value_independent(tmp_path):
    left = _spec("a.pdf", identifier="C50.010")
    right = _spec("b.pdf", identifier="C50.012")
    db, cfg, run_id, mapping = _run(tmp_path, left, right)
    try:
        q12, vi = _projections(
            db, run_id, mapping, left="a.pdf", right="b.pdf"
        )
        assert q12["systems"][0]["classification"] == CORRESPONDENCE_CONFIRMED
        record = vi["systems"][0]
        assert record["classification"] == CORRESPONDENCE_CONFIRMED_VALUE_INDEPENDENT
        assert record["correspondence_qualification"] == "value_independent_structural"
        assert record["value_agreement_observed"] is True
        assert record["q12_value_agreement_corroborated"] is True
        assert record["printed_value_used_for_correspondence"] is False
        assert record["value_differences"] == []
        contract = record["correspondence_contract"]
        assert contract["version"] == CORRESPONDENCE_CONTRACT_VERSION
        assert contract["levels"][LEVEL_TYPE_LEVEL_SUBJECT] is True
        assert contract["levels"][LEVEL_ENGINEERING_PROPERTY] is True
        assert contract["levels"][LEVEL_PHYSICAL_INSTANCE] is False
        assert contract["levels"][COMPARISON_ELIGIBILITY] is True
        assert contract["physical_instance_supported"] is False
        assert contract["value_inputs_used_for_identity"] is False
        assert "printed span values" not in contract["identity_inputs"]
        assert "printed span values" in contract["observed_value_inputs"]
        assert contract_is_comparison_eligible(contract)

        result = find_grid_subject_correspondences(db, run_id, projection=vi)
        report = result.to_report()
        assert result.status == "completed"
        assert report["value_independent_systems_confirmed"] == 1
        assert report["value_agreement_systems_confirmed"] == 1
        assert report["pairs_admitted"] == 3
        assert report["value_independent_pairs_admitted"] == 3
        assert report["pairs_with_value_difference"] == 0
        assert report["pairs_refused"] == 0

        data = _run_comparison(db, cfg, run_id)
        assert data["version"] == NATIVE_DIMENSION_COMPARISON_VERSION
        assert data["grid_correspondence_status"] == "completed"
        assert data["grid_correspondence_value_independent_systems_confirmed"] == 1
        assert data["grid_correspondence_value_agreement_systems_confirmed"] == 1
        assert data["grid_correspondence_pairs_admitted"] == 3
        assert data["grid_correspondence_value_independent_pairs_admitted"] == 3
        assert data["grid_correspondence_pairs_with_value_difference"] == 0
        assert data["grid_correspondence_equal_comparisons"] == 3
        assert data["grid_correspondence_different_comparisons"] == 0
        assert data["grid_correspondence_findings_inserted"] == 0
        assert data["engineering_complete"] is True
        assert grid_correspondence_engineering_gap(data) is None
        payloads = _comparison_payloads(db)
        assert len(payloads) == 3
        for payload in payloads:
            grid = payload["grid_correspondence"]
            assert grid["correspondence_qualification"] == "value_independent_structural"
            assert grid["value_independent_identity"] is True
            assert grid["printed_value_used_for_correspondence"] is False
            assert grid["physical_instance_identity"] is False
            assert grid["same_physical_grid_line_claimed"] is False
            assert grid["comparison_eligible"] is True
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Gate B: a genuine different value reaches the unchanged comparator
# ---------------------------------------------------------------------------


def test_different_values_correspondence_reaches_comparator_as_inquiry(tmp_path):
    left = _spec("a.pdf", values=(7380.0, 5820.0), labels=("A8", "A9", "A10"), identifier="C50.010")
    right = _spec("b.pdf", values=(7380.0, 6000.0), labels=("A8", "A9", "A10"), identifier="C50.012")
    db, cfg, run_id, mapping = _run(tmp_path, left, right)
    try:
        q12, vi = _projections(db, run_id, mapping, left="a.pdf", right="b.pdf")
        # The accepted CORE-Q12 rule refuses this pair because the values differ.
        assert q12["systems"][0]["classification"] == AMBIGUOUS_OR_COMPETING
        assert any(
            "different values" in item for item in q12["systems"][0]["conflicts"]
        )
        assert q12["summary"]["confirmed_systems"] == 0

        # The structural rule admits it; the value difference is recorded, not
        # used as an identity or refusal criterion.
        record = vi["systems"][0]
        assert record["classification"] == CORRESPONDENCE_CONFIRMED_VALUE_INDEPENDENT
        assert record["value_agreement_observed"] is False
        assert record["q12_value_agreement_corroborated"] is False
        differences = record["value_differences"]
        assert len(differences) == 1
        assert differences[0]["axis_pair"] == ["A9", "A10"]
        assert {
            differences[0]["source_printed_value"],
            differences[0]["target_printed_value"],
        } == {5820.0, 6000.0}
        assert "printed span values" not in record["correspondence_contract"]["identity_inputs"]

        result = find_grid_subject_correspondences(db, run_id, projection=vi)
        report = result.to_report()
        assert report["value_independent_systems_confirmed"] == 1
        assert report["pairs_admitted"] == 2
        assert report["value_independent_pairs_admitted"] == 2
        assert report["pairs_with_value_difference"] == 1
        assert report["pairs_refused"] == 0

        data = _run_comparison(db, cfg, run_id)
        assert data["grid_correspondence_status"] == "completed"
        assert data["grid_correspondence_pairs_admitted"] == 2
        assert data["grid_correspondence_value_independent_pairs_admitted"] == 2
        assert data["grid_correspondence_pairs_with_value_difference"] == 1
        assert data["grid_correspondence_equal_comparisons"] == 1
        assert data["grid_correspondence_different_comparisons"] == 1
        assert data["grid_correspondence_findings_inserted"] == 1
        # A difference is an engineering result, not an incomplete analysis.
        assert data["engineering_complete"] is True
        assert grid_correspondence_engineering_gap(data) is None

        payloads = _comparison_payloads(db)
        different = [
            item for item in payloads if item.get("outcome") == "different_comparable"
        ]
        equal = [
            item for item in payloads if item.get("outcome") == "equal_comparable"
        ]
        assert len(different) == 1
        assert len(equal) == 1
        payload = different[0]
        assert payload["classification"] == "grid_axis_span_disagreement"
        assert payload["scope"] == "cross_page_grid_system"
        grid = payload["grid_correspondence"]
        assert grid["value_independent_identity"] is True
        assert grid["physical_instance_identity"] is False
        assert grid["printed_value_used_for_correspondence"] is False
        assert grid["value_agreement_observed"] is False
        assert len(grid["value_differences"]) == 1

        findings = list(
            db.conn.execute(
                "SELECT category, severity, title_is, summary_is FROM visual_findings"
            )
        )
        assert len(findings) == 1
        category, severity, title, summary = findings[0]
        assert category == "conflicting_dimension"
        assert severity == "inquiry"
        assert "5820" in summary and "6000" in summary
        # Advisory wording: never a confirmed construction defect.
        assert "staðfest" not in title.lower()
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Gate C/D: an unqualified candidate admits nothing, even with equal values
# ---------------------------------------------------------------------------


def test_equal_values_without_independent_relationship_are_not_compared(tmp_path):
    left = _spec("a.pdf", identifier="C50.010")
    right = _spec("b.pdf", identifier="C50.012")
    db, cfg, run_id, mapping = _run(tmp_path, left, right, seed_relationship=False)
    try:
        q12, vi = _projections(
            db, run_id, mapping, left="a.pdf", right="b.pdf", relationships=False
        )
        assert q12["systems"][0]["classification"] == CORRESPONDENCE_CANDIDATE
        assert vi["systems"][0]["classification"] == CORRESPONDENCE_CANDIDATE
        assert vi["summary"]["value_independent_confirmed_systems"] == 0
        result = find_grid_subject_correspondences(db, run_id, projection=vi)
        assert result.status == "not_applicable"
        assert result.confirmations == ()
        data = _run_comparison(db, cfg, run_id)
        assert data["grid_correspondence_pairs_admitted"] == 0
        assert data["grid_correspondence_equal_comparisons"] == 0
        assert data["grid_correspondence_findings_inserted"] == 0
        assert _comparison_payloads(db) == []
    finally:
        db.close()


def test_ambiguous_identity_is_not_compared_even_with_equal_values(tmp_path):
    left = _spec("a.pdf", identifier="C50.010")
    right = _spec("b.pdf", identifier="C50.012")
    db, cfg, run_id, mapping = _run(
        tmp_path, left, right, competing_identity=True
    )
    try:
        q12, vi = _projections(db, run_id, mapping, left="a.pdf", right="b.pdf")
        assert q12["systems"][0]["classification"] == AMBIGUOUS_OR_COMPETING
        assert vi["systems"][0]["classification"] == AMBIGUOUS_OR_COMPETING
        result = find_grid_subject_correspondences(db, run_id, projection=vi)
        assert result.status == "not_applicable"
        data = _run_comparison(db, cfg, run_id)
        assert data["grid_correspondence_pairs_admitted"] == 0
        assert data["grid_correspondence_findings_inserted"] == 0
        assert _comparison_payloads(db) == []
    finally:
        db.close()


def test_reversed_view_is_not_compared_even_with_equal_values(tmp_path):
    left = _spec("a.pdf", identifier="C50.010")
    right = _spec("b.pdf", identifier="C50.012", reverse=True)
    db, cfg, run_id, mapping = _run(tmp_path, left, right)
    try:
        q12, vi = _projections(db, run_id, mapping, left="a.pdf", right="b.pdf")
        assert q12["systems"][0]["classification"] == AMBIGUOUS_OR_COMPETING
        assert vi["systems"][0]["classification"] == AMBIGUOUS_OR_COMPETING
        result = find_grid_subject_correspondences(db, run_id, projection=vi)
        assert result.status == "not_applicable"
        data = _run_comparison(db, cfg, run_id)
        assert data["grid_correspondence_pairs_admitted"] == 0
        assert _comparison_payloads(db) == []
    finally:
        db.close()


def test_different_scale_cohort_is_candidate_not_confirmed(tmp_path):
    left = _spec("a.pdf", identifier="C50.010", scale_label="1:100")
    right = _spec(
        "b.pdf",
        identifier="C50.012",
        scale_label="1:200",
        mm_per_pt=25.4 / 72.0 * 200.0,
    )
    db, cfg, run_id, mapping = _run(tmp_path, left, right)
    try:
        _q12, vi = _projections(db, run_id, mapping, left="a.pdf", right="b.pdf")
        assert vi["systems"][0]["classification"] == CORRESPONDENCE_CANDIDATE
        assert vi["summary"]["value_independent_confirmed_systems"] == 0
        result = find_grid_subject_correspondences(db, run_id, projection=vi)
        assert result.status == "not_applicable"
        data = _run_comparison(db, cfg, run_id)
        assert data["grid_correspondence_pairs_admitted"] == 0
        assert _comparison_payloads(db) == []
    finally:
        db.close()


def test_changed_source_refuses_structural_correspondence(tmp_path):
    db, _run_id, _mapping, vi = run_pair(
        tmp_path,
        _spec("a.pdf", identifier="C50.010"),
        _spec("b.pdf", identifier="C50.012"),
        stale_source_name="a.pdf",
        correspondence_mode=CORRESPONDENCE_MODE_VALUE_INDEPENDENT,
    )
    try:
        record = vi["systems"][0]
        assert record["classification"] == INSUFFICIENT_EVIDENCE
        assert any(
            "source document changed" in item for item in record["refusal_reasons"]
        )
        assert vi["summary"]["value_independent_confirmed_systems"] == 0
        result = find_grid_subject_correspondences(db, _run_id, projection=vi)
        assert result.status == "not_applicable"
    finally:
        db.close()


def test_different_project_refuses_structural_correspondence(tmp_path):
    left = _spec("a.pdf", identifier="C50.010")
    right = _spec("b.pdf", identifier="C50.012", project_number="99999")
    db, cfg, run_id, mapping = _run(tmp_path, left, right)
    try:
        _q12, vi = _projections(db, run_id, mapping, left="a.pdf", right="b.pdf")
        assert vi["systems"][0]["classification"] in (
            AMBIGUOUS_OR_COMPETING,
            UNSUPPORTED,
        )
        result = find_grid_subject_correspondences(db, run_id, projection=vi)
        assert result.status == "not_applicable"
        data = _run_comparison(db, cfg, run_id)
        assert data["grid_correspondence_pairs_admitted"] == 0
        assert _comparison_payloads(db) == []
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Contract invariants
# ---------------------------------------------------------------------------


def test_contract_refuses_the_compared_value_as_identity_evidence():
    with pytest.raises(CorrespondenceContractError):
        build_correspondence_contract(
            qualification="test",
            qualification_version="1.0.0",
            documentary_navigation=True,
            view_relationship=False,
            region_assembly=False,
            type_level_subject=True,
            engineering_property=True,
            comparison_eligible=True,
            identity_inputs=["printed span values", "shared axis pair"],
            observed_value_inputs=["printed span values"],
        )


def test_contract_never_claims_physical_instance_and_fails_closed():
    contract = build_correspondence_contract(
        qualification="test",
        qualification_version="1.0.0",
        documentary_navigation=True,
        view_relationship=False,
        region_assembly=False,
        type_level_subject=True,
        engineering_property=True,
        comparison_eligible=True,
        identity_inputs=["shared axis pair"],
        observed_value_inputs=["printed span values"],
    )
    assert contract["levels"][LEVEL_PHYSICAL_INSTANCE] is False
    assert contract["physical_instance_supported"] is False
    assert contract_is_comparison_eligible(contract)
    corrupted = json.loads(json.dumps(contract))
    corrupted["levels"][LEVEL_PHYSICAL_INSTANCE] = True
    assert contract_is_comparison_eligible(corrupted) is False
    corrupted = json.loads(json.dumps(contract))
    corrupted["value_inputs_used_for_identity"] = True
    assert contract_is_comparison_eligible(corrupted) is False


# ---------------------------------------------------------------------------
# Idempotence and preservation
# ---------------------------------------------------------------------------


def test_repeat_pass_does_not_duplicate_comparisons_or_findings(tmp_path):
    left = _spec("a.pdf", values=(7380.0, 5820.0), labels=("A8", "A9", "A10"), identifier="C50.010")
    right = _spec("b.pdf", values=(7380.0, 6000.0), labels=("A8", "A9", "A10"), identifier="C50.012")
    db, cfg, run_id, _mapping = _run(tmp_path, left, right)
    try:
        first = _run_comparison(db, cfg, run_id)
        assert first["grid_correspondence_findings_inserted"] == 1
        comparison_rows = db.conn.execute(
            "SELECT COUNT(*) FROM visual_comparisons"
        ).fetchone()[0]
        finding_rows = db.conn.execute(
            "SELECT COUNT(*) FROM visual_findings"
        ).fetchone()[0]
        assert finding_rows == 1

        second = _run_comparison(db, cfg, run_id)
        assert second["grid_correspondence_findings_inserted"] == 0
        assert second["grid_correspondence_findings_refreshed"] == 1
        assert (
            db.conn.execute("SELECT COUNT(*) FROM visual_comparisons").fetchone()[0]
            == comparison_rows
        )
        assert (
            db.conn.execute("SELECT COUNT(*) FROM visual_findings").fetchone()[0]
            == finding_rows
        )
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Real 44-sheet regression (opt-in)
# ---------------------------------------------------------------------------

_REAL_DB = Path(os.environ.get("BIM_CR2_REAL_DB", ""))


@pytest.mark.skipif(
    not str(_REAL_DB) or not _REAL_DB.is_file(),
    reason="preserved 44-sheet evaluation database is not available",
)
def test_real_44_sheet_value_independent_regression(tmp_path):
    work = tmp_path / "cr2-real"
    work.mkdir()
    db_path = work / "bim_review.sqlite3"
    shutil.copy2(_REAL_DB, db_path)
    db = Database(str(db_path))
    try:
        run_id = db.conn.execute("SELECT run_id FROM runs LIMIT 1").fetchone()[0]
        cfg = Config(data_dir=str(work), source_root=str(work))
        data = _run_comparison(db, cfg, run_id)
        assert data["status"] == "completed"
        assert data["version"] == NATIVE_DIMENSION_COMPARISON_VERSION
        assert data["grid_correspondence_status"] == "completed"
        assert data["grid_correspondence_systems_confirmed"] == 2
        assert data["grid_correspondence_value_independent_systems_confirmed"] == 2
        assert data["grid_correspondence_value_agreement_systems_confirmed"] == 2
        assert data["grid_correspondence_pairs_admitted"] == 5
        assert data["grid_correspondence_value_independent_pairs_admitted"] == 5
        assert data["grid_correspondence_pairs_with_value_difference"] == 0
        assert data["grid_correspondence_equal_comparisons"] == 5
        assert data["grid_correspondence_different_comparisons"] == 0
        assert data["grid_correspondence_pairs_refused"] == 0
        assert data["grid_correspondence_findings_inserted"] == 0
        assert data["engineering_complete"] is True
        assert grid_correspondence_engineering_gap(data) is None
        # Existing findings are preserved; the accepted 13 general-annotation
        # comparisons still exist in the persisted history.
        assert db.conn.execute("SELECT COUNT(*) FROM findings").fetchone()[0] == 1
        payloads = _comparison_payloads(db)
        assert len(payloads) >= 5
        current = [
            p
            for p in payloads
            if (p.get("grid_correspondence") or {}).get(
                "correspondence_qualification"
            )
            == "value_independent_structural"
        ]
        assert len(current) == 5
        for payload in current:
            grid = payload["grid_correspondence"]
            assert grid["correspondence_qualification"] == "value_independent_structural"
            assert grid["value_independent_identity"] is True
            assert grid["physical_instance_identity"] is False
            assert grid["printed_value_used_for_correspondence"] is False
            assert grid["value_agreement_observed"] is True
    finally:
        db.close()
