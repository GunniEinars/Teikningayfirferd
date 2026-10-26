"""Offline Core 1R-G: per-chain V2 evidence freshness.

F2-P1: a chain-dependent V2 comparison/finding may be current only when the
*exact* dimension chain it consumed is still present, compatible, comparison
eligible and generation-current. A surviving depth chain must never validate a
missing width chain, in either the legacy (no dependency snapshot) or the current
snapshot persistence path.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from bim_engine.constants import (
    DIM_BASIS_NATIVE_SPECIFICATION,
    DIM_DIRECTION_NOT_APPLICABLE,
    REVIEW_KIND_VISUAL,
)
from bim_engine.index_store import EVIDENCE_DEPENDENCY_VERSION, IndexStore, stable_hash
from bim_engine.indexing import IndexingController
from bim_engine.report_pdf import ReportOptions, collect_report_data
from bim_engine.review_contract import build_review_contract
from bim_engine.review_mutation import apply_review
from bim_engine.v2_comparison import (
    V2_COMPARISON_KIND,
    ensure_comparison_visual_run,
)
from bim_engine.visual_store import VisualStore

from tests.test_offline_core1re import _comparison_items_for_page
from tests.test_offline_core1rf import (
    WIDTH,
    _four_page_fixture,
    _pair_findings,
    _projection,
    _remove_dependency_snapshots,
    _v2_run,
)

DEPTH = "cross_section_depth"


def _accept(db, run_id: str, finding_id: int) -> None:
    apply_review(
        db,
        run_id=run_id,
        finding_kind=REVIEW_KIND_VISUAL,
        finding_id=int(finding_id),
        new_status="accepted",
        note="historical operator acceptance",
        reviewed_by="operator",
    )


def _chain_key(db, run_id: str, page_uid: str, prop: str) -> str:
    row = db.conn.execute(
        "SELECT chain_key FROM dimension_chains WHERE run_id = ? "
        "AND page_uid = ? AND property_name = ?",
        (run_id, page_uid, prop),
    ).fetchone()
    assert row is not None
    return str(row["chain_key"])


def _delete_chain(db, run_id: str, chain_key: str) -> None:
    db.conn.execute(
        "DELETE FROM dimension_chains WHERE run_id = ? AND chain_key = ?",
        (run_id, chain_key),
    )
    db.conn.commit()


def _clear_chain_generation(db, run_id: str, chain_key: str) -> None:
    db.conn.execute(
        "UPDATE dimension_chains SET created_at = '' "
        "WHERE run_id = ? AND chain_key = ?",
        (run_id, chain_key),
    )
    db.conn.commit()


def _duplicate_chain_as_other_element(
    db, run_id: str, chain_key: str, *, element_mark: str
) -> str:
    row = db.conn.execute(
        "SELECT * FROM dimension_chains WHERE run_id = ? AND chain_key = ?",
        (run_id, chain_key),
    ).fetchone()
    assert row is not None
    values = {key: row[key] for key in row.keys()}
    values["chain_key"] = stable_hash("1rg-other-element", chain_key, element_mark)
    values["element_mark"] = element_mark
    columns = ", ".join(values)
    placeholders = ", ".join("?" for _ in values)
    db.conn.execute(
        f"INSERT INTO dimension_chains ({columns}) VALUES ({placeholders})",
        tuple(values.values()),
    )
    db.conn.commit()
    return str(values["chain_key"])


def _strip_chain_keys_from_payloads(db, run_id: str) -> int:
    """Simulate a comparison persisted before ``evidence_geometry.chain_key``."""

    changed = 0
    for table, id_col, json_col in (
        ("visual_comparisons", "comparison_id", "deterministic_json"),
        ("visual_findings", "visual_finding_id", "comparison_json"),
    ):
        rows = db.conn.execute(
            f"SELECT {id_col}, {json_col} FROM {table} WHERE run_id = ?", (run_id,)
        ).fetchall()
        for row in rows:
            payload = json.loads(row[json_col] or "{}")
            touched = False
            for side in ("source", "target"):
                anchor = payload.get(side)
                if not isinstance(anchor, dict):
                    continue
                geometry = anchor.get("evidence_geometry")
                if isinstance(geometry, dict) and geometry.pop("chain_key", None):
                    touched = True
            if touched:
                db.conn.execute(
                    f"UPDATE {table} SET {json_col} = ? WHERE {id_col} = ?",
                    (json.dumps(payload), row[id_col]),
                )
                changed += 1
    db.conn.commit()
    return changed


def _pair_finding_for(db, run_id: str, page_a: str, page_b: str, prop: str) -> dict:
    rows = _pair_findings(db, run_id, page_a, page_b, prop)
    assert rows, f"no {prop} finding for the pair"
    return rows[0]


def _comparison_for(
    contract: dict, page_a: str, page_b: str, prop: str
) -> dict:
    for item in contract["comparisons"]["items"]:
        if item.get("comparison_kind") != V2_COMPARISON_KIND:
            continue
        if str(item.get("property_name") or "") != prop:
            continue
        pages = {
            str(item.get("source_page_uid") or ""),
            str(item.get("target_page_uid") or ""),
        }
        if {page_a, page_b} <= pages:
            return item
    raise AssertionError(f"no {prop} comparison for the pair")


def _assert_chain_fail_closed(
    contract: dict,
    *,
    width_finding_id: int,
    depth_finding_id: int,
    page_a: str,
    page_b: str,
    reason: str = "source_evidence_unproven",
) -> None:
    width_detail = _projection(contract, width_finding_id)
    depth_detail = _projection(contract, depth_finding_id)
    assert width_detail["machine_stale"] is True
    assert width_detail["review_status"] == "accepted"
    assert width_detail["review_note"] == "historical operator acceptance"
    # The finding may name the missing chain explicitly or, when the chain row
    # itself survived but its generation did not, name the now-stale comparison.
    assert (
        width_detail["machine_stale_reason"] == f"{reason}:{page_a}"
        or width_detail["machine_stale_reason"] == "comparison_claim_not_current"
    )
    width_comparison = _comparison_for(contract, page_a, page_b, WIDTH)
    assert width_comparison["machine_stale"] is True
    assert width_comparison["machine_stale_reason"] == f"{reason}:{page_a}"
    # The independent depth chain on the very same page is unaffected.
    assert depth_detail["machine_stale"] is False
    assert depth_detail["review_status"] == "accepted"
    depth_comparison = _comparison_for(contract, page_a, page_b, DEPTH)
    assert depth_comparison["machine_stale"] is False
    assert contract["counts"]["confirmed_current"] == 1


@pytest.mark.parametrize("snapshot", [True, False], ids=["snapshot", "legacy"])
@pytest.mark.parametrize("mode", ["deleted", "generation_missing"])
def test_p1_p4_consumed_width_chain_fails_closed(tmp_path, snapshot, mode):
    db, cfg, run_id, mapping = _four_page_fixture(tmp_path)
    a_page, b_page = mapping["a.pdf"], mapping["b.pdf"]
    try:
        _v2_run(db, run_id)
        width = _pair_finding_for(db, run_id, a_page, b_page, WIDTH)
        depth = _pair_finding_for(db, run_id, a_page, b_page, DEPTH)
        width_id = int(width["visual_finding_id"])
        depth_id = int(depth["visual_finding_id"])
        _accept(db, run_id, width_id)
        _accept(db, run_id, depth_id)

        before = build_review_contract(db, run_id)
        assert _projection(before, width_id)["machine_stale"] is False
        assert _projection(before, depth_id)["machine_stale"] is False
        assert before["counts"]["confirmed_current"] == 2

        if not snapshot:
            assert _remove_dependency_snapshots(db, run_id) >= 1
            legacy = build_review_contract(db, run_id)
            assert _projection(legacy, width_id)["machine_stale"] is False

        chain_key = _chain_key(db, run_id, a_page, WIDTH)
        if mode == "deleted":
            _delete_chain(db, run_id, chain_key)
        else:
            _clear_chain_generation(db, run_id, chain_key)

        contract = build_review_contract(db, run_id)
        _assert_chain_fail_closed(
            contract,
            width_finding_id=width_id,
            depth_finding_id=depth_id,
            page_a=a_page,
            page_b=b_page,
        )

        # Coverage and completion cannot claim the unsupported comparison.
        coverage = contract["analysis_coverage"]
        assert coverage["engineering_analysis_status"] == "partial"
        assert coverage["v2_results_stale"] is True
        assert coverage["native_comparison_complete"] is False

        # Historical acceptance survives but is not counted as current.
        assert contract["counts"]["confirmed_current"] == 1
        report = collect_report_data(db, run_id, ReportOptions(scope="all"))
        confirmed = {row["finding_id"] for row in report["groups"]["confirmed"]}
        stale = {row["finding_id"] for row in report["groups"]["stale"]}
        assert width_id not in confirmed and width_id in stale
        assert depth_id in confirmed and depth_id not in stale
    finally:
        db.close()


def test_p5_unchanged_chain_keeps_findings_and_reviews_current(tmp_path):
    db, cfg, run_id, mapping = _four_page_fixture(tmp_path)
    a_page, b_page = mapping["a.pdf"], mapping["b.pdf"]
    try:
        _v2_run(db, run_id)
        width_id = int(_pair_finding_for(db, run_id, a_page, b_page, WIDTH)["visual_finding_id"])
        depth_id = int(_pair_finding_for(db, run_id, a_page, b_page, DEPTH)["visual_finding_id"])
        _accept(db, run_id, width_id)
        _accept(db, run_id, depth_id)
        total = db.conn.execute(
            "SELECT COUNT(*) FROM visual_findings WHERE run_id = ?", (run_id,)
        ).fetchone()[0]

        # Plain replay: no reindex, no new finding, no state change.
        _v2_run(db, run_id)
        contract = build_review_contract(db, run_id)
        for finding_id in (width_id, depth_id):
            detail = _projection(contract, finding_id)
            assert detail["machine_stale"] is False
            assert detail["machine_stale_reason"] is None
            assert detail["review_status"] == "accepted"
        assert _comparison_for(contract, a_page, b_page, WIDTH)["machine_stale"] is False
        assert _comparison_for(contract, a_page, b_page, DEPTH)["machine_stale"] is False
        assert contract["counts"]["confirmed_current"] == 2
        assert db.conn.execute(
            "SELECT COUNT(*) FROM visual_findings WHERE run_id = ?", (run_id,)
        ).fetchone()[0] == total
        assert len(_pair_findings(db, run_id, a_page, b_page, WIDTH)) == 1
        assert IndexStore(db).evidence_revalidation_pages(run_id) == []
        assert db.conn.execute(
            "SELECT COUNT(*) FROM index_states WHERE run_id = ? AND status = 'pending'",
            (run_id,),
        ).fetchone()[0] == 0
    finally:
        db.close()


def test_p6_unrelated_property_on_same_page_remains_current(tmp_path):
    db, cfg, run_id, mapping = _four_page_fixture(tmp_path)
    a_page, b_page = mapping["a.pdf"], mapping["b.pdf"]
    c_page, d_page = mapping["c.pdf"], mapping["d.pdf"]
    try:
        _v2_run(db, run_id)
        width_id = int(_pair_finding_for(db, run_id, a_page, b_page, WIDTH)["visual_finding_id"])
        depth_id = int(_pair_finding_for(db, run_id, a_page, b_page, DEPTH)["visual_finding_id"])
        control_id = int(_pair_finding_for(db, run_id, c_page, d_page, WIDTH)["visual_finding_id"])
        for fid in (width_id, depth_id, control_id):
            _accept(db, run_id, fid)

        # Remove only the width chain; the page still carries a valid depth chain.
        _delete_chain(db, run_id, _chain_key(db, run_id, a_page, WIDTH))
        contract = build_review_contract(db, run_id)
        assert _projection(contract, width_id)["machine_stale"] is True
        assert _projection(contract, depth_id)["machine_stale"] is False
        assert _projection(contract, control_id)["machine_stale"] is False
        assert contract["counts"]["confirmed_current"] == 2
        assert _comparison_items_for_page(contract, c_page)
        assert all(
            not item["machine_stale"]
            for item in _comparison_items_for_page(contract, c_page)
        )
    finally:
        db.close()


@pytest.mark.parametrize("snapshot", [True, False], ids=["snapshot", "legacy"])
def test_p7_same_value_other_element_never_validates(tmp_path, snapshot):
    db, cfg, run_id, mapping = _four_page_fixture(tmp_path)
    a_page, b_page = mapping["a.pdf"], mapping["b.pdf"]
    try:
        _v2_run(db, run_id)
        width_id = int(_pair_finding_for(db, run_id, a_page, b_page, WIDTH)["visual_finding_id"])
        depth_id = int(_pair_finding_for(db, run_id, a_page, b_page, DEPTH)["visual_finding_id"])
        _accept(db, run_id, width_id)
        _accept(db, run_id, depth_id)
        if not snapshot:
            assert _remove_dependency_snapshots(db, run_id) >= 1
            assert _strip_chain_keys_from_payloads(db, run_id) >= 1

        chain_key = _chain_key(db, run_id, a_page, WIDTH)
        # A valid chain for another element carries the identical number,
        # property, direction and geometry. It must not stand in for S2.
        _duplicate_chain_as_other_element(db, run_id, chain_key, element_mark="S9")
        _delete_chain(db, run_id, chain_key)

        contract = build_review_contract(db, run_id)
        _assert_chain_fail_closed(
            contract,
            width_finding_id=width_id,
            depth_finding_id=depth_id,
            page_a=a_page,
            page_b=b_page,
        )
    finally:
        db.close()


def test_p8_p10_recreated_chain_is_not_automatically_current(tmp_path):
    db, cfg, run_id, mapping = _four_page_fixture(tmp_path)
    a_page, b_page = mapping["a.pdf"], mapping["b.pdf"]
    try:
        _v2_run(db, run_id)
        width_id = int(_pair_finding_for(db, run_id, a_page, b_page, WIDTH)["visual_finding_id"])
        _accept(db, run_id, width_id)
        total = db.conn.execute(
            "SELECT COUNT(*) FROM visual_findings WHERE run_id = ?", (run_id,)
        ).fetchone()[0]

        # Remove the consumed chain, then re-extract the same drawing. The new
        # chain has the same value/geometry but a later durable generation.
        _delete_chain(db, run_id, _chain_key(db, run_id, a_page, WIDTH))
        db.conn.execute(
            "UPDATE index_states SET status = 'pending', claimed_at = NULL, error = NULL "
            "WHERE run_id = ? AND page_uid = ?",
            (run_id, a_page),
        )
        db.conn.commit()
        outcome = IndexingController(db, cfg).index_run(run_id)
        assert outcome.complete and outcome.failed == 0

        # No automatic reactivation: re-indexing alone is not a fresh comparison.
        stale = build_review_contract(db, run_id)
        stale_detail = _projection(stale, width_id)
        assert stale_detail["machine_stale"] is True
        assert stale_detail["review_status"] == "accepted"
        assert stale["counts"]["confirmed_current"] == 0

        # A fresh V2 comparison/materialization is genuine recovery.
        _v2_run(db, run_id)
        fresh = build_review_contract(db, run_id)
        fresh_detail = _projection(fresh, width_id)
        assert fresh_detail["machine_stale"] is False
        assert fresh_detail["machine_stale_reason"] is None
        assert fresh_detail["review_status"] == "accepted"
        assert fresh_detail["review_note"] == "historical operator acceptance"
        assert fresh["counts"]["confirmed_current"] == 1
        assert db.conn.execute(
            "SELECT COUNT(*) FROM visual_findings WHERE run_id = ?", (run_id,)
        ).fetchone()[0] == total
        assert len(_pair_findings(db, run_id, a_page, b_page, WIDTH)) == 1
        report = collect_report_data(db, run_id, ReportOptions(scope="all"))
        confirmed = {row["finding_id"] for row in report["groups"]["confirmed"]}
        assert width_id in confirmed
    finally:
        db.close()


def test_p9_non_chain_v2_result_is_not_rejected(tmp_path):
    db, cfg, run_id, mapping = _four_page_fixture(tmp_path)
    a_page, b_page = mapping["a.pdf"], mapping["b.pdf"]
    try:
        state = IndexStore(db).evidence_revalidation_state(run_id)
        snapshot = IndexStore(db).evidence_dependency_snapshot(
            run_id, [a_page, b_page], chain_dependent=False, state=state
        )
        assert snapshot["version"] == EVIDENCE_DEPENDENCY_VERSION
        store = VisualStore(db)
        vrid = ensure_comparison_visual_run(db, run_id, store=store)
        anchor = {
            "value": 40.0,
            "raw_value": "Undirstöður: 40 mm",
            "unit": "mm",
            "family": "length",
            "basis": DIM_BASIS_NATIVE_SPECIFICATION,
            "element_identifier": "Undirstöður",
            "property_name": "concrete_cover",
            "direction": DIM_DIRECTION_NOT_APPLICABLE,
            "validation_status": "validated",
        }
        payload = {
            "comparison_key": "1rg-p9-non-chain",
            "comparison_version": "1.1.0",
            "source": {**anchor, "page_uid": a_page},
            "target": {**anchor, "page_uid": b_page},
            "element_identifier": "Undirstöður",
            "property_name": "concrete_cover",
            "direction": DIM_DIRECTION_NOT_APPLICABLE,
            "outcome": "equal_comparable",
            "comparison_state": "comparable_equal",
            "evidence_authority": "verified_native",
            "evidence_dependencies": snapshot,
        }
        store.record_comparison_once(
            vrid,
            run_id,
            source_page_uid=a_page,
            target_page_uid=b_page,
            relationship_edge_id=None,
            both_sides_examined=True,
            cmp=SimpleNamespace(
                outcome="equal_comparable",
                confidence="high",
                explanation_is="deterministic specification equality",
                source_value="Undirstöður: 40 mm",
                target_value="Undirstöður: 40 mm",
                limitations_is="advisory",
            ),
            observation_id=None,
            comparison_kind=V2_COMPARISON_KIND,
            comparison_type="numeric",
            deterministic_outcome="equal_comparable",
            deterministic=payload,
            rule_version="test",
            comparison_state="comparable_equal",
            completeness={"attempted": True, "comparison_key": "1rg-p9-non-chain"},
            source_region={"evidence": payload["source"]},
            target_region={"evidence": payload["target"]},
            skill_id="dimension_consistency",
            skill_version="test",
        )
        contract = build_review_contract(db, run_id)
        item = _comparison_for(contract, a_page, b_page, "concrete_cover")
        assert item["machine_stale"] is False
        assert item["machine_stale_reason"] is None
    finally:
        db.close()
