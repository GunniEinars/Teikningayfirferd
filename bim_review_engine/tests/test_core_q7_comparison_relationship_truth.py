"""CORE-Q7 — comparison relationship semantics and evidence truth.

The defect: a persisted comparison used ``source_view_key``/``target_view_key``
for the view each *reading* was observed in, even when no view-to-view
relationship had been established. A downstream consumer could read those keys
as a proven matched-view pair.

These tests drive the real production pipeline (extraction → indexing →
reference resolution → detection → native comparison → review contract → PDF /
assistant) on synthetic PDFs. They prove:

* comparison-level view keys carry only validated relationship evidence;
* observation location remains traceable in separate explicit fields;
* a page-level body mention or shared-section relation never becomes a view or
  physical-instance claim;
* a validated same-sheet cross-view pair and an admitted cross-drawing printed
  view reference do expose their exact views;
* legacy rows are normalized on read, never rewritten;
* findings and consumer wording keep type-level advisory claims distinct from
  proved same-instance discrepancies.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import replace
from pathlib import Path

import fitz

from bim_engine.detection import DetectionController
from bim_engine.native_dimension_comparison import (
    NATIVE_DIMENSION_COMPARISON_VERSION,
    VIEW_REFERENCE_BINDING_VERSION,
    VIEW_REFERENCE_SCOPE,
)
from bim_engine.report_pdf import ReportOptions, build_review_report_pdf
from bim_engine.review_assistant import answer_question
from bim_engine.review_contract import (
    CONTRACT_VERSION,
    _comparison_view_authority,
    build_review_contract,
)
from bim_engine.storage import Database
from bim_engine.visual_store import VisualStore
from tests._core3a_cross_view_fixture import build_cross_view_column_pdf
from tests._core3b_revision_fixture import build_revision_column_pdf
from tests._core_q5_fixture import SCENES, build_source_sheet
from tests._offline_core1r_fixture import FakeOcrEngine, run_ocr_pdf_run
from tests._pdf_fixture import _insert, run_pdf_run

CROSS_VIEW_SCOPE = "same_sheet_distinct_views"
CROSS_REVISION_SCOPE = "cross_revision_type_level"
REVISION_NUMBER = "C50.200"


# ---------------------------------------------------------------------------
# Production-pipeline fixtures
# ---------------------------------------------------------------------------


def _rows(db: Database, run_id: str, table: str) -> list[dict]:
    db.conn.row_factory = sqlite3.Row
    return [
        dict(row)
        for row in db.conn.execute(
            f"SELECT * FROM {table} WHERE run_id = ?", (run_id,)
        )
    ]


def _comparisons(db: Database, run_id: str) -> list[tuple[dict, dict]]:
    return [
        (row, json.loads(row.get("deterministic_json") or "{}"))
        for row in _rows(db, run_id, "visual_comparisons")
    ]


def _findings(db: Database, run_id: str) -> list[dict]:
    return _rows(db, run_id, "visual_findings")


def _contract(db: Database, run_id: str) -> dict:
    return build_review_contract(db, run_id)


def _pdf_text(path: Path) -> str:
    doc = fitz.open(str(path))
    try:
        return "\n".join(doc[i].get_text() for i in range(doc.page_count))
    finally:
        doc.close()


def _run_q5_scene(tmp_path: Path, scene: str):
    truth = SCENES[scene]
    db, cfg, run_id, mapping = run_pdf_run(tmp_path, truth["pdfs"], edges=())
    cfg.native_dimension_comparison_enabled = True
    detection = DetectionController(db, cfg).detect(run_id)
    return detection, db, run_id, mapping


def _source_with_body_mention(path: Path, *, value: int = 2000):
    """A real production source sheet with an independent printed mention."""

    build_source_sheet(path, value=value)
    doc = fitz.open(path)
    _insert(doc[0], 60.0, 300.0, "Sja C50.901", 9.0)
    doc.saveIncr()
    doc.close()
    return path


def _run_mention_scene(tmp_path: Path):
    pdfs = {
        "source.pdf": _source_with_body_mention,
        "target.pdf": lambda path: SCENES["ambiguous_target_view"]["pdfs"][
            "target.pdf"
        ](path),
    }
    db, cfg, run_id, mapping = run_pdf_run(tmp_path, pdfs, edges=())
    cfg.native_dimension_comparison_enabled = True
    detection = DetectionController(db, cfg).detect(run_id)
    return detection, db, run_id, mapping


def _run_cross_view(tmp_path: Path):
    pdfs = {
        "cross.pdf": lambda path: build_cross_view_column_pdf(
            path, size_a=550, size_b=560
        )
    }
    return run_ocr_pdf_run(
        tmp_path,
        pdfs,
        engine_for=lambda _rel, _builder: FakeOcrEngine(
            number="", absolute_lines=()
        ),
        detect=True,
    )


def _run_revision(tmp_path: Path):
    db, cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda path: build_revision_column_pdf(
                path, number=REVISION_NUMBER, issue="A", size=500
            ),
            "b.pdf": lambda path: build_revision_column_pdf(
                path, number=REVISION_NUMBER, issue="B", size=560
            ),
        },
    )
    DetectionController(
        db, replace(cfg, native_dimension_comparison_enabled=True)
    ).detect(run_id)
    return db, run_id, mapping


# ---------------------------------------------------------------------------
# 1. Page-level independent relation: observation is not relationship
# ---------------------------------------------------------------------------


def test_body_mention_type_level_comparison_separates_observation_from_relationship(
    tmp_path,
):
    _detection, db, run_id, _mapping = _run_mention_scene(tmp_path)
    try:
        comparisons = _comparisons(db, run_id)
        assert len(comparisons) == 1
        _row, payload = comparisons[0]
        assert payload["scope"] == "type_level"
        assert payload["cross_view"] is None
        assert payload["relationship"] in (None, {})
        # The old ambiguous population is gone: comparison-level view keys are
        # empty because no view-to-view relation was admitted.
        assert payload["source_view_key"] is None
        assert payload["target_view_key"] is None
        # Observation location is still exact and traceable.
        assert payload["source_observation_view_key"]
        assert payload["target_observation_view_key"]
        assert (
            payload["source_observation_view_key"]
            != payload["target_observation_view_key"]
        )

        contract = _contract(db, run_id)
        item = contract["comparisons"]["items"][0]
        assert item["scope"] == "type_level"
        assert item["source_view_key"] is None
        assert item["target_view_key"] is None
        assert item["source_observation_view_key"] == payload[
            "source_observation_view_key"
        ]
        assert item["target_observation_view_key"] == payload[
            "target_observation_view_key"
        ]
        assert item["view_relationship_established"] is False
        assert item["relationship"] in (None, {})
    finally:
        db.close()


def test_body_mention_finding_never_claims_view_or_instance_continuity(tmp_path):
    _detection, db, run_id, _mapping = _run_mention_scene(tmp_path)
    try:
        findings = _findings(db, run_id)
        assert len(findings) == 1
        comparison = json.loads(findings[0]["comparison_json"] or "{}")
        assert comparison.get("scope") == "type_level"
        assert comparison.get("cross_view") is None
        assert comparison.get("advisory_authority") == (
            "advisory_type_level_printed_mark_association"
        )
        assert comparison.get("source_view_key") is None
        assert comparison.get("target_view_key") is None
        assert comparison.get("source_observation_view_key")
        assert comparison.get("target_observation_view_key")

        contract = _contract(db, run_id)
        finding = contract["findings"][0]
        assert finding["cross_view"] is None
        assert finding["revision_pair"] is None
        assert "gerðarstig" in finding["title_is"]
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 2. Admitted printed view reference: relationship views are exposed
# ---------------------------------------------------------------------------


def test_admitted_view_reference_exposes_validated_relationship_views(tmp_path):
    _detection, db, run_id, _mapping = _run_q5_scene(tmp_path, "same_subject_equal")
    try:
        comparisons = _comparisons(db, run_id)
        assert len(comparisons) == 1
        _row, payload = comparisons[0]
        assert payload["comparison_state"] == "comparable_equal"
        # The subject identity stays type-level; the view relationship is an
        # independent, admitted piece of evidence.
        assert payload["scope"] == "type_level"
        assert payload["relationship"]["kind"] == VIEW_REFERENCE_SCOPE
        assert payload["relationship"]["binding_status"] == "admitted"
        assert payload["source_view_key"] == payload["relationship"][
            "source_view_key"
        ]
        assert payload["target_view_key"] == payload["relationship"][
            "target_view_key"
        ]
        assert payload["source_observation_view_key"] == payload[
            "source_view_key"
        ]
        assert payload["target_observation_view_key"] == payload[
            "target_view_key"
        ]

        contract = _contract(db, run_id)
        item = contract["comparisons"]["items"][0]
        assert item["scope"] == "type_level"
        assert item["view_relationship_established"] is True
        assert item["source_view_key"] == payload["source_view_key"]
        assert item["target_view_key"] == payload["target_view_key"]
        assert item["relationship"]["binding_status"] == "admitted"
    finally:
        db.close()


def test_ambiguous_printed_callout_keeps_observation_but_refuses_relationship(
    tmp_path,
):
    _detection, db, run_id, _mapping = _run_q5_scene(
        tmp_path, "ambiguous_target_view"
    )
    try:
        comparisons = _comparisons(db, run_id)
        assert len(comparisons) == 1
        _row, payload = comparisons[0]
        assert payload["comparison_state"] == "not_comparable"
        assert payload["source_view_key"] is None
        assert payload["target_view_key"] is None
        assert payload["source_observation_view_key"]
        assert payload["target_observation_view_key"]
        assert payload["relationship"]["binding_status"] == (
            "view_reference_ambiguous"
        )

        contract = _contract(db, run_id)
        item = contract["comparisons"]["items"][0]
        assert item["view_relationship_established"] is False
        assert item["source_view_key"] is None
        assert item["target_view_key"] is None
        # The refusal is a comparison result, never a finding.
        assert contract["findings"] == []
    finally:
        db.close()


def test_different_value_view_reference_is_advisory_with_validated_views(tmp_path):
    _detection, db, run_id, _mapping = _run_q5_scene(
        tmp_path, "same_subject_different"
    )
    try:
        comparisons = _comparisons(db, run_id)
        assert len(comparisons) == 1
        _row, payload = comparisons[0]
        assert payload["comparison_state"] == "comparable_different"
        assert payload["scope"] == "type_level"
        assert payload["source_view_key"]
        assert payload["target_view_key"]
        assert payload["relationship"]["binding_status"] == "admitted"
        findings = _findings(db, run_id)
        assert len(findings) == 1
        finding_payload = json.loads(findings[0]["comparison_json"] or "{}")
        assert finding_payload.get("advisory_authority") == (
            "advisory_type_level_printed_mark_association"
        )
        assert finding_payload.get("cross_view") is None
        assert finding_payload.get("source_view_key") == payload[
            "source_view_key"
        ]
    finally:
        db.close()


def test_conflicting_view_subject_refuses_without_a_view_claim(tmp_path):
    _detection, db, run_id, _mapping = _run_q5_scene(
        tmp_path, "conflicting_view_subject"
    )
    try:
        comparisons = _comparisons(db, run_id)
        assert len(comparisons) == 1
        _row, payload = comparisons[0]
        assert payload["comparison_state"] == "not_comparable"
        assert payload["source_view_key"] is None
        assert payload["target_view_key"] is None
        assert payload["source_observation_view_key"]
        assert payload["target_observation_view_key"]
        assert payload["relationship"]["binding_status"] == (
            "view_reference_subject_outside_view"
        )
        assert _findings(db, run_id) == []
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 3. Same-sheet cross-view and cross-revision remain honest
# ---------------------------------------------------------------------------


def test_same_sheet_cross_view_exposes_both_validated_views_and_finding(tmp_path):
    db, _cfg, run_id, _mapping, _dispatcher, _outcome, _detection = _run_cross_view(
        tmp_path
    )
    try:
        comparisons = _comparisons(db, run_id)
        assert comparisons
        for _row, payload in comparisons:
            assert payload["scope"] == CROSS_VIEW_SCOPE
            assert payload["cross_view"]
            assert payload["source_view_key"] == payload["cross_view"][
                "source_view"
            ]["view_key"]
            assert payload["target_view_key"] == payload["cross_view"][
                "target_view"
            ]["view_key"]
            assert payload["source_observation_view_key"] == payload[
                "source_view_key"
            ]
            assert payload["target_observation_view_key"] == payload[
                "target_view_key"
            ]
            assert payload["relationship"]["kind"] == (
                "same_sheet_cross_view_explicit_element_mark"
            )

        contract = _contract(db, run_id)
        for item in contract["comparisons"]["items"]:
            assert item["scope"] == CROSS_VIEW_SCOPE
            assert item["view_relationship_established"] is True
        assert contract["findings"]
        for finding in contract["findings"]:
            assert finding["cross_view"]
            assert finding["revision_pair"] is None
    finally:
        db.close()


def test_cross_revision_comparison_has_no_view_relationship(tmp_path):
    db, run_id, _mapping = _run_revision(tmp_path)
    try:
        comparisons = [
            (row, payload)
            for row, payload in _comparisons(db, run_id)
            if payload.get("revision_pair")
        ]
        assert comparisons
        for _row, payload in comparisons:
            assert payload["scope"] == CROSS_REVISION_SCOPE
            assert payload["cross_view"] is None
            assert payload["source_view_key"] is None
            assert payload["target_view_key"] is None
            assert payload["revision_pair"]
            # A shared-element-mark edge is page-level relatedness. It carries
            # no view relationship and is never promoted to one.
            relationship = payload.get("relationship") or {}
            assert relationship.get("kind") is None
            assert "source_view_key" not in relationship
            assert "target_view_key" not in relationship

        contract = _contract(db, run_id)
        revision_items = [
            item
            for item in contract["comparisons"]["items"]
            if item.get("revision_pair")
        ]
        assert revision_items
        for item in revision_items:
            assert item["scope"] == CROSS_REVISION_SCOPE
            assert item["view_relationship_established"] is False
            assert item["revision_pair"]
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 4. Legacy read-side normalization (no persisted rewrite)
# ---------------------------------------------------------------------------


def test_legacy_type_level_row_is_normalized_on_read_without_rewrite():
    legacy = {
        "scope": "type_level",
        "source_view_key": "view-observed-source",
        "target_view_key": "view-observed-target",
        "relationship": {"edge_basis": "shared_section_reference_context"},
        "cross_view": None,
    }
    normalized = _comparison_view_authority(legacy)
    assert normalized["scope"] == "type_level"
    assert normalized["source_view_key"] is None
    assert normalized["target_view_key"] is None
    assert normalized["source_observation_view_key"] == "view-observed-source"
    assert normalized["target_observation_view_key"] == "view-observed-target"
    assert normalized["view_relationship_established"] is False
    # The raw evidence is untouched.
    assert legacy["source_view_key"] == "view-observed-source"


def test_legacy_cross_view_row_uses_cross_view_evidence_for_relationship():
    legacy = {
        "scope": CROSS_VIEW_SCOPE,
        "source_view_key": "view-a",
        "target_view_key": "view-b",
        "cross_view": {
            "source_view": {"view_key": "view-a"},
            "target_view": {"view_key": "view-b"},
        },
        "relationship": {},
    }
    normalized = _comparison_view_authority(legacy)
    assert normalized["source_view_key"] == "view-a"
    assert normalized["target_view_key"] == "view-b"
    assert normalized["source_observation_view_key"] == "view-a"
    assert normalized["target_observation_view_key"] == "view-b"
    assert normalized["view_relationship_established"] is True


def test_refused_legacy_view_reference_does_not_promote_reported_views():
    legacy = {
        "scope": "type_level",
        "source_view_key": "view-observed-source",
        "target_view_key": "view-observed-target",
        "relationship": {
            "kind": VIEW_REFERENCE_SCOPE,
            "binding_status": "view_reference_ambiguous",
            "source_view_key": "view-report-source",
            "target_view_key": "view-report-target",
        },
        "cross_view": None,
    }
    normalized = _comparison_view_authority(legacy)
    assert normalized["source_view_key"] is None
    assert normalized["target_view_key"] is None
    assert normalized["source_observation_view_key"] == "view-observed-source"
    assert normalized["target_observation_view_key"] == "view-observed-target"
    assert normalized["view_relationship_established"] is False


def test_missing_observation_view_identity_never_becomes_a_relationship():
    normalized = _comparison_view_authority(
        {
            "scope": "type_level",
            "source_view_key": None,
            "target_view_key": None,
            "source_observation_view_key": None,
            "target_observation_view_key": None,
            "relationship": {},
            "cross_view": None,
        }
    )
    assert normalized["source_view_key"] is None
    assert normalized["target_view_key"] is None
    assert normalized["source_observation_view_key"] is None
    assert normalized["target_observation_view_key"] is None
    assert normalized["view_relationship_established"] is False


# ---------------------------------------------------------------------------
# 5. Consumer truth: PDF, assistant, review persistence
# ---------------------------------------------------------------------------


def test_management_and_detailed_pdfs_do_not_claim_cross_view_for_type_level(
    tmp_path,
):
    _detection, db, run_id, _mapping = _run_mention_scene(tmp_path)
    try:
        for kind in ("detailed", "management"):
            out = tmp_path / f"q7-{kind}.pdf"
            build_review_report_pdf(
                db,
                run_id,
                options=ReportOptions(
                    scope="all", report_kind=kind, include_evidence=False
                ),
                output_path=out,
            )
            text = _pdf_text(out)
            assert "Sömu teikning — mismunandi sjónarhorn" not in text
            assert "milli teikninga" in text or "teikninga" in text
    finally:
        db.close()


def test_assistant_comparison_answer_adds_no_view_relationship_claim(tmp_path):
    _detection, db, run_id, _mapping = _run_mention_scene(tmp_path)
    try:
        contract = _contract(db, run_id)
        answer = answer_question(
            contract, "Hvaða málsetningar voru bornar saman?", project_id="p"
        )
        assert answer["supported"] is True
        assert answer["intent"] == "comparisons.list"
        assert answer["facts"]["comparisons"]["current"] == 1
        rendered = answer.get("answer_is") or answer.get("answer") or ""
        assert "sjónarhorn" not in rendered.lower()
    finally:
        db.close()


def test_accepted_review_survives_relationship_truth_projection(tmp_path):
    db, _cfg, run_id, _mapping, _dispatcher, _outcome, _detection = _run_cross_view(
        tmp_path
    )
    try:
        findings = _findings(db, run_id)
        assert findings
        finding_id = int(findings[0]["visual_finding_id"])
        VisualStore(db).set_visual_finding_review(
            finding_id,
            "accepted",
            note="CORE-Q7 review",
            reviewed_by="QA",
        )
        contract = _contract(db, run_id)
        projected = next(
            item
            for item in contract["findings"]
            if int(item["finding_id"]) == finding_id
        )
        assert projected["review_status"] == "accepted"
        assert projected["review_note"] == "CORE-Q7 review"
        # The accepted finding keeps its validated cross-view evidence.
        assert projected["cross_view"]
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 6. Versions / identity invariants
# ---------------------------------------------------------------------------


def test_q7_versions_record_the_semantic_change():
    assert NATIVE_DIMENSION_COMPARISON_VERSION == "1.22.0"
    assert VIEW_REFERENCE_BINDING_VERSION == "1.0.0"
    assert CONTRACT_VERSION == "1.63.0"


def test_comparison_identity_is_not_changed_by_observation_or_relationship_keys(
    tmp_path,
):
    # Two identical runs on the same inputs must produce the same comparison
    # keys. The keys are derived from the engineering claim, not from the new
    # presentation fields.
    first_dir = tmp_path / "first"
    second_dir = tmp_path / "second"
    _detection, db, run_id, _mapping = _run_q5_scene(first_dir, "same_subject_equal")
    try:
        first_keys = {
            payload["comparison_key"] for _row, payload in _comparisons(db, run_id)
        }
    finally:
        db.close()
    _detection, db, run_id, _mapping = _run_q5_scene(second_dir, "same_subject_equal")
    try:
        second_keys = {
            payload["comparison_key"] for _row, payload in _comparisons(db, run_id)
        }
    finally:
        db.close()
    assert first_keys == second_keys





