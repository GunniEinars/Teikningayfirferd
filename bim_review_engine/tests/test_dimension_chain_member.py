"""EV-3A — production shadow of the chain-member contradiction signature.

Synthetic rows are inserted into the production schema. The shadow is pure
read-side: these tests assert the frozen definition, the gate, the stored-frame
extent, extent/printed-value independence, read-only behaviour and that the
published results file carries counts only.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from pathlib import Path

import pytest

from bim_engine.dimension_chain_member import (
    ANCHOR_ENDS,
    ANCHOR_SELECTED,
    CHAIN_ALL_MEMBERS_AGREE,
    CHAIN_MEMBER_RULE_ID,
    CHAIN_ONE_CONTRADICTED_OTHER_UNCORROBORATED,
    CHAIN_ONE_CONTRADICTED_OVERALL_MISMATCH,
    CHAIN_SIGNATURE,
    CHAIN_TWO_OR_MORE_CONTRADICTED,
    DIMENSION_CHAIN_MEMBER_VERSION,
    ChainMemberContradiction,
    ends_extent,
    reconstruct_chain_member_chains,
    shadow_chain_member_contradictions,
    summarise_for_coverage,
)
from bim_engine.findings import RuleContext
from bim_engine.findings_store import FindingsStore
from bim_engine.storage import Database

RUN_ID = "run-ev3a"
PAGE_UID = "page-ev3a"
SCALE = 10
MM_PER_PT = 25.4 / 72.0 * SCALE
LINE = 300.0
OVERALL_LINE = 340.0
REPO_ROOT = Path(__file__).resolve().parents[2]


def _mm(value: float) -> float:
    return float(value) / MM_PER_PT


def _seed(tmp_path: Path) -> Database:
    db = Database(tmp_path / "bim_review.sqlite3")
    db.init_schema()
    db.conn.execute(
        "INSERT INTO source_files (sha256, size_bytes, first_seen_at, validation_status) "
        "VALUES (?, ?, ?, ?)",
        ("a" * 64, 1, "2026-11-13T00:00:00Z", "valid"),
    )
    db.conn.execute(
        "INSERT INTO pages (page_uid, sha256, page_index, extraction_status) "
        "VALUES (?, ?, ?, ?)",
        (PAGE_UID, "a" * 64, 0, "native"),
    )
    db.conn.execute(
        "INSERT INTO runs (run_id, created_at, source_root, status, engine_version, "
        "schema_version, min_native_text_chars) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (RUN_ID, "2026-11-13T00:00:00Z", "synthetic", "completed", "test", 18, 0),
    )
    return db


def _ext_lines(
    low: float, high: float, orientation: str, kind: str = "extension_line"
) -> list[dict]:
    ends = []
    for anchor in (low, high):
        if orientation == "H":
            segment = {"x0": anchor, "y0": 50.0, "x1": anchor, "y1": 60.0}
        else:
            segment = {"x0": 50.0, "y0": anchor, "x1": 60.0, "y1": anchor}
        ends.append({"kind": kind, "segment": segment})
    return ends


def _row(
    key: str,
    *,
    low: float,
    high: float,
    value: float,
    line: float,
    corroboration: str = "corroborated",
    plausible: int = 1,
    stable: bool = True,
    orientation: str = "H",
    stored_orientation: str | None = None,
    with_ends: bool = True,
    ends_kind: str = "extension_line",
    ends: tuple[float, float] | None = None,
    status: str = "supported",
    scale_agreement: int = 1,
) -> dict:
    stored = stored_orientation or orientation
    ends_low, ends_high = ends if ends is not None else (low, high)
    return {
        "annotation_key": key,
        "run_id": RUN_ID,
        "page_uid": PAGE_UID,
        "stage": "annotation",
        "status": status,
        "view_key": "v1",
        "view_assignment": "explicit_local",
        "view_scale_status": "explicit",
        "unit_status": "inferred_construction_mm_convention",
        "printed_unit": "mm",
        "printed_text": str(int(value)),
        "printed_value": float(value),
        "orientation": orientation,
        "text_bbox_json": json.dumps([low, line - 4.0, high, line]),
        "dimension_line": float(line),
        "boundary0": float(low),
        "boundary1": float(high),
        "span_pt": float(high - low),
        "declared_scale_denominator": SCALE,
        "scale_error": 0.0,
        "scale_agreement": scale_agreement,
        "termination_json": json.dumps(
            {
                "coordinate_orientation": stored,
                "boundaries": [round(low, 3), round(high, 3)],
                "ends": (
                    _ext_lines(ends_low, ends_high, stored, ends_kind)
                    if with_ends
                    else []
                ),
            }
        ),
        "alternatives_json": "[]",
        "evidence_json": json.dumps(
            {
                "evidence_origin": "native",
                "measurement_corroboration": {
                    "status": corroboration,
                    "relative_error_ratio": 0.0 if corroboration == "corroborated" else 0.25,
                },
                "candidate_selection": {
                    "plausible_geometry_count": int(plausible),
                    "geometry_stable": bool(stable),
                    "geometry_first_applied": False,
                    "subject_geometry_qualified": bool(stable),
                },
            }
        ),
        "annotation_kind": "linear_dimension",
        "extractor_version": "test",
        "reason": "synthetic",
        "created_at": "2026-11-13T00:00:00Z",
    }


def _insert(db: Database, rows: list[dict]) -> None:
    columns = sorted(rows[0])
    placeholders = ", ".join("?" for _ in columns)
    sql = (
        f"INSERT INTO dimension_annotations ({', '.join(columns)}) "
        f"VALUES ({placeholders})"
    )
    for row in rows:
        db.conn.execute(sql, [row[column] for column in columns])


def _chain_rows(
    *,
    member_values: tuple[float, float, float] = (300.0, 200.0, 300.0),
    overall_value: float = 800.0,
    corruptions: dict[int, str] | None = None,
    gates: dict[int, tuple[int, bool]] | None = None,
    stored_orientation: str | None = None,
    with_ends: bool = True,
    ends_kind: str = "extension_line",
    selected_shift: dict[int, float] | None = None,
    row_orientation: str = "H",
) -> list[dict]:
    corruptions = corruptions or {}
    gates = gates or {}
    selected_shift = selected_shift or {}
    spans = [_mm(value) for value in member_values]
    bounds = [0.0]
    for span in spans:
        bounds.append(bounds[-1] + span)
    rows: list[dict] = []
    for index in range(3):
        low, high = bounds[index], bounds[index + 1]
        plausible, stable = gates.get(index, (1, True))
        rows.append(
            _row(
                f"m{index}",
                low=low + selected_shift.get(index, 0.0),
                high=high + selected_shift.get(index, 0.0),
                value=member_values[index],
                line=LINE,
                corroboration=corruptions.get(index, "corroborated"),
                plausible=plausible,
                stable=stable,
                orientation=row_orientation,
                stored_orientation=stored_orientation,
                with_ends=with_ends,
                ends_kind=ends_kind,
                ends=(low, high),
            )
        )
    rows.append(
        _row(
            "overall",
            low=bounds[0],
            high=bounds[-1],
            value=overall_value,
            line=OVERALL_LINE,
            orientation=row_orientation,
            stored_orientation=stored_orientation,
            with_ends=with_ends,
            ends_kind=ends_kind,
        )
    )
    return rows


def _result(tmp_path: Path, rows: list[dict]):
    db = _seed(tmp_path)
    try:
        _insert(db, rows)
        return shadow_chain_member_contradictions(db.conn, RUN_ID)
    finally:
        db.close()


def test_version_is_owned_by_the_shadow_module():
    assert DIMENSION_CHAIN_MEMBER_VERSION == "1.1.1"


def test_signature_positive(tmp_path):
    result = _result(tmp_path, _chain_rows(corruptions={1: "contradicted"}))
    assert result.counts["chains_examined"] == 1
    assert result.counts["signature_without_gate"] == 1
    assert result.counts["signature"] == 1
    assert result.counts["gated_out"] == 0
    assert result.chains[0].chain_class == CHAIN_SIGNATURE
    assert result.chains[0].contradicted_member == 1
    record = result.records[0]
    assert record.member_annotation_key == "m1"
    assert record.overall_annotation_key == "overall"
    assert record.member_printed_mm == 200.0
    assert record.member_geometric_mm == pytest.approx(200.0, abs=0.5)
    assert record.geometric_sum_mm == pytest.approx(800.0, abs=0.5)
    assert record.plausible_geometry_count == 1
    assert record.geometry_stable is True


def test_two_contradicted_members_is_not_a_signature(tmp_path):
    result = _result(
        tmp_path, _chain_rows(corruptions={0: "contradicted", 1: "contradicted"})
    )
    assert result.chains[0].chain_class == CHAIN_TWO_OR_MORE_CONTRADICTED
    assert result.counts["signature"] == 0


def test_overall_value_mismatch_is_not_a_signature(tmp_path):
    result = _result(
        tmp_path,
        _chain_rows(corruptions={1: "contradicted"}, overall_value=900.0),
    )
    assert result.chains[0].chain_class == CHAIN_ONE_CONTRADICTED_OVERALL_MISMATCH
    assert result.chains[0].overall_agrees is False
    assert result.counts["signature"] == 0


def test_all_members_agree_is_not_a_signature(tmp_path):
    result = _result(tmp_path, _chain_rows())
    assert result.chains[0].chain_class == CHAIN_ALL_MEMBERS_AGREE
    assert result.counts["signature"] == 0


def test_one_contradiction_with_another_uncorroborated_member_is_not_a_signature(
    tmp_path,
):
    result = _result(
        tmp_path,
        _chain_rows(corruptions={0: "absent", 1: "contradicted"}),
    )
    assert (
        result.chains[0].chain_class
        == CHAIN_ONE_CONTRADICTED_OTHER_UNCORROBORATED
    )
    assert result.counts["signature"] == 0


def test_selection_gate_turns_a_signature_into_gated_out(tmp_path):
    result = _result(
        tmp_path,
        _chain_rows(corruptions={1: "contradicted"}, gates={1: (2, False)}),
    )
    assert result.chains[0].chain_class == CHAIN_SIGNATURE
    assert result.counts["signature_without_gate"] == 1
    assert result.counts["signature"] == 0
    assert result.counts["gated_out"] == 1
    assert result.records == ()


def test_extent_uses_stored_frame_when_row_orientation_differs(tmp_path):
    # Row column says H (display frame); the stored segments are in the V frame.
    # The selected boundaries are shifted so only the stored-frame ends form a
    # contiguous chain, which proves the ends extent was used.
    result = _result(
        tmp_path,
        _chain_rows(
            corruptions={1: "contradicted"},
            row_orientation="H",
            stored_orientation="V",
            selected_shift={1: 40.0},
        ),
    )
    assert result.counts["signature"] == 1
    record = result.records[0]
    assert record.member_anchor_source == ANCHOR_ENDS
    assert set(record.segment_anchor_sources) == {ANCHOR_ENDS}


def test_extent_falls_back_to_selected_boundaries_without_an_ends_pair(tmp_path):
    result = _result(
        tmp_path,
        _chain_rows(
            corruptions={1: "contradicted"},
            with_ends=True,
            ends_kind="tick",
        ),
    )
    assert result.counts["signature"] == 1
    assert result.records[0].member_anchor_source == ANCHOR_SELECTED
    assert set(result.records[0].segment_anchor_sources) == {ANCHOR_SELECTED}


def test_extent_is_independent_of_the_printed_value(tmp_path):
    first = _result(tmp_path / "a", _chain_rows(corruptions={1: "contradicted"}))
    second_rows = _chain_rows(corruptions={1: "contradicted"})
    second_rows[1]["printed_text"] = "400"
    second_rows[1]["printed_value"] = 400.0
    second = _result(tmp_path / "b", second_rows)
    first_chain = first.chains[0]
    second_chain = second.chains[0]
    assert (first_chain.start, first_chain.end) == (
        second_chain.start,
        second_chain.end,
    )
    assert first.records[0].member_geometric_mm == pytest.approx(
        second.records[0].member_geometric_mm, abs=1e-6
    )
    # The geometric member restores the printed overall in both cases.
    assert second.counts["signature"] == 1


def test_ends_extent_refuses_a_diagonal_pair():
    row = {
        "orientation": "H",
        "termination_json": json.dumps(
            {
                "coordinate_orientation": "H",
                "ends": [
                    {"kind": "extension_line", "segment": {"x0": 0, "y0": 0, "x1": 2, "y1": 9}},
                    {"kind": "extension_line", "segment": {"x0": 10, "y0": 0, "x1": 12, "y1": 9}},
                ],
            }
        ),
    }
    extent, reason = ends_extent(row)
    assert extent is None
    assert reason == "not_perpendicular"


def test_shadow_is_read_only(tmp_path):
    db = _seed(tmp_path)
    try:
        _insert(db, _chain_rows(corruptions={1: "contradicted"}))
        before = hashlib.sha256(db.db_path.read_bytes()).hexdigest()
        changes_before = db.conn.total_changes
        shadow_chain_member_contradictions(db.conn, RUN_ID)
        assert db.conn.total_changes == changes_before
        after = hashlib.sha256(db.db_path.read_bytes()).hexdigest()
        assert before == after
    finally:
        db.close()


def test_reconstruction_returns_chain_classes_for_negatives(tmp_path):
    db = _seed(tmp_path)
    try:
        _insert(db, _chain_rows())
        chains, evidence, _refused = reconstruct_chain_member_chains(db.conn, RUN_ID)
        assert [chain.chain_class for chain in chains] == [CHAIN_ALL_MEMBERS_AGREE]
        assert set(evidence) == {"m0", "m1", "m2", "overall"}
    finally:
        db.close()


def test_published_results_file_has_no_identifiers():
    path = REPO_ROOT / "snapshots" / "ev1" / "results_3a.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    strings: list[str] = []

    def walk(value):
        if isinstance(value, str):
            strings.append(value)
        elif isinstance(value, dict):
            for key, item in value.items():
                walk(key)
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(payload)
    for text in strings:
        assert not re.search(r"[\\/]", text)
        assert not re.search(r"\.(pdf|sqlite3|json|md)\b", text, re.IGNORECASE)
        assert not re.search(r"\d{5,}", text)
    # No drawing text, page identifiers or annotation keys can appear in a
    # counts-only payload.
    forbidden = ("page_uid", "annotation_key", "printed_text", "member_annotation")
    lowered = json.dumps(payload).lower()
    for token in forbidden:
        assert token not in lowered


# ---------------------------------------------------------------------------
# EV-3C: rule R-J7 through the existing rule/finding lifecycle
# ---------------------------------------------------------------------------


def _context(db: Database, *, adaptive_plan=None) -> RuleContext:
    return RuleContext(
        db=db,
        store=FindingsStore(db),
        run_id=RUN_ID,
        detection_id="det-rj7",
        rule_set_version="test",
        identities=[],
        refs=[],
        markers=[],
        run_pages=[],
        rel_path_by_page={PAGE_UID: "synthetic.pdf"},
        page_index_by_page={PAGE_UID: 0},
        identity_by_page={},
        ref_by_id={},
        marker_by_id={},
        collection_prefixes=set(),
        canonical_arity=2,
        manifest_fingerprint=None,
        adaptive_plan=adaptive_plan,
    )


def _rule_result(tmp_path: Path, rows: list[dict], *, adaptive_plan=None):
    db = _seed(tmp_path)
    try:
        _insert(db, rows)
        rule = ChainMemberContradiction()
        result = rule.evaluate(_context(db, adaptive_plan=adaptive_plan))
        return result, db
    finally:
        db.close()


def test_rj7_positive_is_an_advisory_inquiry(tmp_path):
    result, db = _rule_result(
        tmp_path, _chain_rows(corruptions={1: "contradicted"})
    )
    db.close()
    assert len(result.candidates) == 1
    candidate = result.candidates[0]
    assert candidate.rule_id == CHAIN_MEMBER_RULE_ID
    assert candidate.category == "dimension_chain_member_contradiction"
    assert candidate.severity == "inquiry"
    roles = [item.role for item in candidate.evidence]
    assert "chain_member_text" in roles
    assert "chain_overall_text" in roles
    assert roles.count("chain_member_sibling") == 2
    # Both cited text boxes are exactly the persisted text boxes (locatable).
    member = next(item for item in candidate.evidence if item.role == "chain_member_text")
    overall = next(item for item in candidate.evidence if item.role == "chain_overall_text")
    member_row = next(
        row
        for row in _chain_rows(corruptions={1: "contradicted"})
        if row["annotation_key"] == "m1"
    )
    assert [member.x0, member.y0, member.x1, member.y1] == json.loads(
        member_row["text_bbox_json"]
    )
    assert overall.page_uid == PAGE_UID
    assert overall.x0 is not None and overall.x1 > overall.x0
    # The advisory contract never claims a confirmed defect or a correct value.
    comparison = candidate.comparison
    assert comparison["confirmed_defect"] is False
    assert comparison["states_which_value_is_correct"] is False
    assert comparison["physical_instance_identity"] is False
    assert comparison["member"]["anchor_source"] == "ends"
    assert "villa" not in candidate.summary_is.lower()
    assert "villa" not in candidate.detail_is.lower()


def test_rj7_all_members_agree_is_clean(tmp_path):
    result, db = _rule_result(tmp_path, _chain_rows())
    db.close()
    assert result.candidates == []
    drawing = [item for item in result.evaluations if item.scope_kind == "drawing"]
    assert drawing and drawing[0].outcome == "evaluated_clean"


def test_rj7_gated_out_is_not_a_candidate(tmp_path):
    result, db = _rule_result(
        tmp_path,
        _chain_rows(corruptions={1: "contradicted"}, gates={1: (2, True)}),
    )
    db.close()
    assert result.candidates == []
    details = [
        item.details for item in result.evaluations if item.scope_kind == "drawing"
    ][0]
    assert details["gated_out"] == 1
    assert details["advisory_inquiries"] == 0


def test_rj7_two_contradicted_members_is_not_the_signature(tmp_path):
    result, db = _rule_result(
        tmp_path,
        _chain_rows(corruptions={0: "contradicted", 1: "contradicted"}),
    )
    db.close()
    assert result.candidates == []


def test_rj7_overall_mismatch_is_not_the_signature(tmp_path):
    result, db = _rule_result(
        tmp_path,
        _chain_rows(corruptions={1: "contradicted"}, overall_value=780.0),
    )
    db.close()
    assert result.candidates == []


def test_rj7_fingerprint_is_stable_and_value_specific(tmp_path):
    rows = _chain_rows(corruptions={1: "contradicted"})
    first, db = _rule_result(tmp_path / "a", rows)
    db.close()
    second, db = _rule_result(tmp_path / "b", rows)
    db.close()
    fingerprint = first.candidates[0].fingerprint()
    assert second.candidates[0].fingerprint() == fingerprint
    changed = _chain_rows(corruptions={1: "contradicted"})
    changed[1]["printed_value"] = 220.0
    changed[1]["printed_text"] = "220"
    third, db = _rule_result(tmp_path / "c", changed)
    db.close()
    assert third.candidates[0].fingerprint() != fingerprint


def test_rj7_plan_under_selection_is_readded(tmp_path):
    plan = {
        "pages": [
            {
                "page_uid": PAGE_UID,
                "checks": {CHAIN_MEMBER_RULE_ID: "not_applicable"},
            }
        ]
    }
    result, db = _rule_result(
        tmp_path,
        _chain_rows(corruptions={1: "contradicted"}),
        adaptive_plan=plan,
    )
    db.close()
    assert len(result.candidates) == 1
    reasons = [item.reason or "" for item in result.evaluations]
    assert any("under-selected" in reason for reason in reasons)


def test_rj7_coverage_counts_what_could_not_be_examined(tmp_path):
    db = _seed(tmp_path)
    try:
        _insert(
            db,
            _chain_rows(
                corruptions={1: "contradicted"},
                gates={1: (2, True)},
                ends_kind="tick",
            ),
        )
        rule = ChainMemberContradiction()
        result = rule.evaluate(_context(db))
        store = FindingsStore(db)
        store.create_detection(
            "det-rj7",
            RUN_ID,
            "test",
            "test",
            18,
            None,
            None,
            selected_rule_ids=[CHAIN_MEMBER_RULE_ID],
        )
        store.record_evaluations(
            "det-rj7", RUN_ID, rule.rule_id, rule.rule_version, result.evaluations
        )
        coverage = summarise_for_coverage(db, RUN_ID)
        assert coverage["qualified_chains"] == 1
        assert coverage["advisory_inquiries"] == 0
        assert coverage["gated_out"] == 1
        assert coverage["members_skipped_by_gate"] >= 1
        assert coverage["members_without_usable_ends"] >= 3
        assert coverage["members_lost_millimetre_qualification"] == 0
        assert (
            coverage["authority"]
            == "advisory_chain_member_contradiction_not_engineering_signoff"
        )
    finally:
        db.close()


def test_rj7_coverage_is_absent_when_the_rule_did_not_run(tmp_path):
    db = _seed(tmp_path)
    try:
        assert summarise_for_coverage(db, RUN_ID) == {}
    finally:
        db.close()


def test_rj7_coverage_block_is_additive_in_the_contract_shape():
    from bim_engine.analysis_coverage import CoverageSummary

    summary = CoverageSummary(
        run_id=RUN_ID,
        status="fully_analyzed",
        task_complete=True,
        pages_total=1,
        extraction={},
        ocr_required_pages=0,
        ocr_completed_pages=0,
        ocr_regions_total=0,
        ocr_regions_completed=0,
        ocr_regions_unread=0,
        indexing_eligible_pages=1,
        indexing_states={},
        reference_extraction={},
        engineering_rules="complete",
        engineering_analysis_status="complete",
        findings_total=0,
        dimension_chain_member_coverage={
            "qualified_chains": 1,
            "advisory_inquiries": 0,
            "members_skipped_by_gate": 2,
            "members_without_usable_ends": 1,
            "gated_out": 1,
        },
    )
    payload = summary.to_dict()
    block = payload["dimension_chain_member_coverage"]
    assert block["qualified_chains"] == 1
    assert block["members_skipped_by_gate"] == 2
    assert block["members_without_usable_ends"] == 1
    assert block["gated_out"] == 1
    # The pre-existing chain coverage block is still present and separate.
    assert "dimension_chain_coverage" in payload
