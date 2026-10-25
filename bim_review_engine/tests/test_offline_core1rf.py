"""Offline Core 1R-F: claim-specific V2 currentness and legacy chain fail-closed.

F1: a historical V2 finding may become current only when a current comparison
represents the *same actual engineering claim* (pages, element, property,
direction, normalised values, unit, datum and outcome). A newer comparison of the
same element/property is not proof that an older numeric conclusion still holds.

F2: a chain-dependent legacy comparison with no additive dependency snapshot may
remain current only when current chain evidence for every dependent page is
demonstrable. A coverage-pass timestamp alone proves nothing about a chain.
"""

from __future__ import annotations

import json

from bim_engine.constants import REVIEW_KIND_VISUAL
from bim_engine.index_store import EVIDENCE_DEPENDENCY_VERSION, IndexStore
from bim_engine.indexing import IndexingController
from bim_engine.report_pdf import ReportOptions, collect_report_data
from bim_engine.review_contract import _v2_pages_compatible, build_review_contract
from bim_engine.review_mutation import apply_review

from tests.test_offline_core1re import (
    _comparison_items_for_page,
    _findings_by_page,
    _four_page_fixture,
    _v2_run,
)

WIDTH = "cross_section_width"
#: A generation deliberately later than any comparison produced during a test.
LATER = "2030-01-01T00:00:00.000000+00:00"


def _pages_of(row) -> set[str]:
    pages = {str(row["source_page_uid"] or "")}
    pages.update(str(p) for p in json.loads(row["target_page_uids_json"] or "[]"))
    return {p for p in pages if p}


def _pair_findings(db, run_id: str, page_a: str, page_b: str, prop: str):
    wanted = {page_a, page_b}
    out = []
    for row in _findings_by_page(db, run_id, page_a):
        comparison = json.loads(row["comparison_json"] or "{}")
        if str(comparison.get("property_name") or "") != prop:
            continue
        if not wanted <= _pages_of(row):
            continue
        out.append(row)
    return out


def _pair_finding(db, run_id: str, page_a: str, page_b: str, prop: str = WIDTH):
    rows = _pair_findings(db, run_id, page_a, page_b, prop)
    assert rows, f"no {prop} finding for the pair"
    return rows[0]


def _projection(contract: dict, finding_id: int) -> dict:
    return next(
        item
        for item in contract["findings"]
        if item.get("kind") == "visual_finding"
        and int(item["finding_id"]) == int(finding_id)
    )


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


def _change_source_value(
    db, run_id: str, page_uid: str, value: float | None, *, created_at: str = LATER
) -> int:
    """Simulate re-extraction of one page's dimension chains.

    ``store_tagged_dimension_chains`` replaces a page's rows with a new
    ``created_at`` generation. The update below performs the same observable
    change (new value where requested, new generation) without inventing any
    evidence kind the engine does not persist.
    """

    rows = db.conn.execute(
        "SELECT chain_key FROM dimension_chains WHERE run_id = ? AND page_uid = ?",
        (run_id, page_uid),
    ).fetchall()
    for row in rows:
        if value is None:
            db.conn.execute(
                "UPDATE dimension_chains SET created_at = ? "
                "WHERE run_id = ? AND chain_key = ?",
                (created_at, run_id, row["chain_key"]),
            )
        else:
            db.conn.execute(
                "UPDATE dimension_chains SET value = ?, created_at = ? "
                "WHERE run_id = ? AND chain_key = ?",
                (value, created_at, run_id, row["chain_key"]),
            )
    db.conn.commit()
    return len(rows)


def _remove_dependency_snapshots(db, run_id: str) -> int:
    removed = 0
    for row in db.conn.execute(
        "SELECT comparison_id, deterministic_json FROM visual_comparisons "
        "WHERE run_id = ? AND comparison_kind = 'v2_dimension_consistency'",
        (run_id,),
    ).fetchall():
        deterministic = json.loads(row["deterministic_json"] or "{}")
        if "evidence_dependencies" not in deterministic:
            continue
        deterministic.pop("evidence_dependencies")
        db.conn.execute(
            "UPDATE visual_comparisons SET deterministic_json = ? "
            "WHERE comparison_id = ?",
            (json.dumps(deterministic), row["comparison_id"]),
        )
        removed += 1
    db.conn.commit()
    return removed


def _delete_chains(db, run_id: str, page_uid: str) -> int:
    count = db.conn.execute(
        "SELECT COUNT(*) FROM dimension_chains WHERE run_id = ? AND page_uid = ?",
        (run_id, page_uid),
    ).fetchone()[0]
    db.conn.execute(
        "DELETE FROM dimension_chains WHERE run_id = ? AND page_uid = ?",
        (run_id, page_uid),
    )
    db.conn.commit()
    return int(count)


def _reindex_page(db, cfg, run_id: str, page_uid: str) -> None:
    db.conn.execute(
        "UPDATE index_states SET status = 'pending', claimed_at = NULL, error = NULL "
        "WHERE run_id = ? AND page_uid = ?",
        (run_id, page_uid),
    )
    db.conn.commit()
    outcome = IndexingController(db, cfg).index_run(run_id)
    assert outcome.complete and outcome.failed == 0


def _current_width_findings(db, run_id: str, page_a: str, page_b: str) -> list[int]:
    contract = build_review_contract(db, run_id)
    current = []
    for row in _pair_findings(db, run_id, page_a, page_b, WIDTH):
        projection = _projection(contract, int(row["visual_finding_id"]))
        if not projection["machine_stale"]:
            current.append(int(row["visual_finding_id"]))
    return current


# ---------------------------------------------------------------------------
# F1 — a finding must match the actual engineering claim
# ---------------------------------------------------------------------------


def test_f1_a_resolved_discrepancy_forces_old_claim_stale(tmp_path):
    db, cfg, run_id, mapping = _four_page_fixture(tmp_path)
    a_page, b_page = mapping["a.pdf"], mapping["b.pdf"]
    c_page, d_page = mapping["c.pdf"], mapping["d.pdf"]
    try:
        _v2_run(db, run_id)
        old = _pair_finding(db, run_id, a_page, b_page)
        old_id = int(old["visual_finding_id"])
        _accept(db, run_id, old_id)
        control = _pair_finding(db, run_id, c_page, d_page)
        control_id = int(control["visual_finding_id"])
        _accept(db, run_id, control_id)

        before = build_review_contract(db, run_id)
        old_before = _projection(before, old_id)
        control_before = _projection(before, control_id)
        assert old_before["machine_stale"] is False
        assert control_before["machine_stale"] is False
        assert old_before["review_status"] == "accepted"
        assert before["counts"]["confirmed_current"] == 2
        ab_comparisons = _comparison_items_for_page(before, a_page)
        assert ab_comparisons and all(
            not item["machine_stale"] for item in ab_comparisons
        )

        # Re-extracted source evidence: B now measures 500, so 500 vs 550 is
        # resolved to 500 vs 500.
        assert _change_source_value(db, run_id, b_page, 500) >= 1
        _v2_run(db, run_id)

        after = build_review_contract(db, run_id)
        old_after = _projection(after, old_id)
        assert old_after["machine_stale"] is True
        assert old_after["machine_stale_reason"] == "comparison_claim_not_current"
        assert old_after["review_status"] == "accepted"
        assert old_after["review_note"] == "historical operator acceptance"
        # No current discrepancy for the resolved width.
        assert _current_width_findings(db, run_id, a_page, b_page) == []
        # The old accepted claim is no longer currently confirmed.
        assert after["counts"]["confirmed_current"] == 1
        assert _projection(after, control_id)["machine_stale"] is False
        assert _projection(after, control_id)["review_status"] == "accepted"

        comparisons = _comparison_items_for_page(after, a_page)
        assert any(item["machine_stale"] for item in comparisons)
        assert any(
            not item["machine_stale"]
            and item["comparison_state"] == "comparable_equal"
            for item in comparisons
        )

        report = collect_report_data(db, run_id, ReportOptions(scope="all"))
        confirmed = {row["finding_id"] for row in report["groups"]["confirmed"]}
        stale = {row["finding_id"] for row in report["groups"]["stale"]}
        assert old_id in stale and old_id not in confirmed
        assert control_id in confirmed and control_id not in stale
        # No newly invented current finding for the resolved width.
        assert len(_pair_findings(db, run_id, a_page, b_page, WIDTH)) == 1
    finally:
        db.close()


def test_f1_b_changed_discrepancy_replaces_claim_without_dual_current(tmp_path):
    db, cfg, run_id, mapping = _four_page_fixture(tmp_path)
    a_page, b_page = mapping["a.pdf"], mapping["b.pdf"]
    try:
        _v2_run(db, run_id)
        old = _pair_finding(db, run_id, a_page, b_page)
        old_id = int(old["visual_finding_id"])
        _accept(db, run_id, old_id)

        # Re-extracted source evidence: B now measures 510, a genuinely new claim.
        assert _change_source_value(db, run_id, b_page, 510) >= 1
        _v2_run(db, run_id)

        contract = build_review_contract(db, run_id)
        old_after = _projection(contract, old_id)
        assert old_after["machine_stale"] is True
        assert old_after["machine_stale_reason"] == "comparison_claim_not_current"
        assert old_after["review_status"] == "accepted"
        assert old_after["review_note"] == "historical operator acceptance"

        rows = _pair_findings(db, run_id, a_page, b_page, WIDTH)
        assert len(rows) == 2
        current = [
            int(row["visual_finding_id"])
            for row in rows
            if not _projection(contract, int(row["visual_finding_id"]))["machine_stale"]
        ]
        assert len(current) == 1
        assert current[0] != old_id
        new_row = next(
            row for row in rows if int(row["visual_finding_id"]) == current[0]
        )
        new_detail = _projection(contract, current[0])
        assert new_detail["review_status"] == "unreviewed"
        comparison = json.loads(new_row["comparison_json"] or "{}")
        assert sorted(
            [float(comparison["source"]["value"]), float(comparison["target"]["value"])]
        ) == [500.0, 510.0]
        # The historical acceptance does not automatically approve the new claim.
        assert contract["counts"]["confirmed_current"] == 0

        report = collect_report_data(db, run_id, ReportOptions(scope="all"))
        confirmed = {row["finding_id"] for row in report["groups"]["confirmed"]}
        stale = {row["finding_id"] for row in report["groups"]["stale"]}
        assert old_id not in confirmed and old_id in stale
        assert current[0] not in confirmed
    finally:
        db.close()


def test_f1_c_unchanged_evidence_keeps_finding_and_review_current(tmp_path):
    db, cfg, run_id, mapping = _four_page_fixture(tmp_path)
    a_page, b_page = mapping["a.pdf"], mapping["b.pdf"]
    try:
        _v2_run(db, run_id)
        row = _pair_finding(db, run_id, a_page, b_page)
        finding_id = int(row["visual_finding_id"])
        _accept(db, run_id, finding_id)
        total_before = db.conn.execute(
            "SELECT COUNT(*) FROM visual_findings WHERE run_id = ?", (run_id,)
        ).fetchone()[0]

        # Plain replay: the same supported comparison is produced again.
        _v2_run(db, run_id)
        replay = build_review_contract(db, run_id)
        replay_detail = _projection(replay, finding_id)
        assert replay_detail["machine_stale"] is False
        assert replay_detail["review_status"] == "accepted"

        # A genuine re-extraction with identical values changes the evidence
        # generation but not the claim. The finding must stay current, keep its
        # identity and keep the accepted review.
        assert _change_source_value(db, run_id, b_page, None) >= 1
        _v2_run(db, run_id)
        contract = build_review_contract(db, run_id)
        detail = _projection(contract, finding_id)
        assert detail["machine_stale"] is False
        assert detail["machine_stale_reason"] is None
        assert detail["review_status"] == "accepted"
        assert detail["review_note"] == "historical operator acceptance"
        assert contract["counts"]["confirmed_current"] == 1
        assert db.conn.execute(
            "SELECT COUNT(*) FROM visual_findings WHERE run_id = ?", (run_id,)
        ).fetchone()[0] == total_before
        assert len(_pair_findings(db, run_id, a_page, b_page, WIDTH)) == 1
    finally:
        db.close()


def test_f1_d_independent_pair_is_isolated(tmp_path):
    db, cfg, run_id, mapping = _four_page_fixture(tmp_path)
    a_page, b_page = mapping["a.pdf"], mapping["b.pdf"]
    c_page, d_page = mapping["c.pdf"], mapping["d.pdf"]
    try:
        _v2_run(db, run_id)
        ab = _pair_finding(db, run_id, a_page, b_page)
        cd = _pair_finding(db, run_id, c_page, d_page)
        _accept(db, run_id, int(ab["visual_finding_id"]))
        _accept(db, run_id, int(cd["visual_finding_id"]))

        assert _change_source_value(db, run_id, b_page, 500) >= 1
        _v2_run(db, run_id)

        contract = build_review_contract(db, run_id)
        assert _projection(contract, int(ab["visual_finding_id"]))["machine_stale"] is True
        cd_detail = _projection(contract, int(cd["visual_finding_id"]))
        assert cd_detail["machine_stale"] is False
        assert cd_detail["review_status"] == "accepted"
        cd_comparisons = _comparison_items_for_page(contract, c_page)
        assert cd_comparisons and all(
            not item["machine_stale"] for item in cd_comparisons
        )
        assert contract["counts"]["confirmed_current"] == 1
    finally:
        db.close()


# ---------------------------------------------------------------------------
# F2 — legacy chain-dependent comparisons must fail closed
# ---------------------------------------------------------------------------


def test_f2_legacy_missing_chain_evidence_fails_closed_then_recovers(tmp_path):
    db, cfg, run_id, mapping = _four_page_fixture(tmp_path)
    a_page, b_page = mapping["a.pdf"], mapping["b.pdf"]
    c_page = mapping["c.pdf"]
    try:
        _v2_run(db, run_id)
        row = _pair_finding(db, run_id, a_page, b_page)
        finding_id = int(row["visual_finding_id"])
        _accept(db, run_id, finding_id)

        before = build_review_contract(db, run_id)
        detail_before = _projection(before, finding_id)
        assert detail_before["machine_stale"] is False
        assert before["counts"]["confirmed_current"] == 1
        assert all(
            not item["machine_stale"]
            for item in _comparison_items_for_page(before, a_page)
        )

        # Simulate a historical comparison row: no additive dependency snapshot.
        assert _remove_dependency_snapshots(db, run_id) >= 1
        legacy = build_review_contract(db, run_id)
        # With genuinely sufficient, compatible chain evidence the legacy row
        # must NOT become falsely stale.
        assert _projection(legacy, finding_id)["machine_stale"] is False
        assert all(
            not item["machine_stale"]
            for item in _comparison_items_for_page(legacy, a_page)
        )

        pass_generations = {
            str(r["page_uid"]): str(r["updated_at"] or "")
            for r in db.conn.execute(
                "SELECT page_uid, MAX(updated_at) AS updated_at "
                "FROM analysis_run_pass_completeness WHERE analysis_run_id = ? "
                "GROUP BY page_uid",
                (run_id,),
            )
        }
        assert a_page in pass_generations
        assert _delete_chains(db, run_id, a_page) >= 1
        # The prior coverage-pass generation is deliberately preserved.
        preserved = {
            str(r["page_uid"]): str(r["updated_at"] or "")
            for r in db.conn.execute(
                "SELECT page_uid, MAX(updated_at) AS updated_at "
                "FROM analysis_run_pass_completeness WHERE analysis_run_id = ? "
                "GROUP BY page_uid",
                (run_id,),
            )
        }
        assert preserved.get(a_page) == pass_generations.get(a_page)
        assert IndexStore(db).evidence_revalidation_pages(run_id) == []

        contract = build_review_contract(db, run_id)
        detail = _projection(contract, finding_id)
        assert detail["machine_stale"] is True
        assert detail["machine_stale_reason"] == f"source_evidence_unproven:{a_page}"
        assert detail["review_status"] == "accepted"
        assert detail["review_note"] == "historical operator acceptance"
        assert contract["counts"]["confirmed_current"] == 0
        comparisons = _comparison_items_for_page(contract, a_page)
        assert comparisons and all(item["machine_stale"] for item in comparisons)
        assert all(
            item["machine_stale_reason"] == f"source_evidence_unproven:{a_page}"
            for item in comparisons
        )
        # Engineering completion cannot be claimed from the unsupported result.
        coverage = contract["analysis_coverage"]
        assert coverage["engineering_analysis_status"] == "partial"
        assert coverage["v2_results_stale"] is True
        assert coverage["native_comparison_complete"] is False

        report = collect_report_data(db, run_id, ReportOptions(scope="all"))
        confirmed = {row["finding_id"] for row in report["groups"]["confirmed"]}
        stale = {row["finding_id"] for row in report["groups"]["stale"]}
        assert finding_id not in confirmed and finding_id in stale

        # Re-indexing restores the chains, but the historical comparison still
        # has to be recomputed before it can be current again.
        _reindex_page(db, cfg, run_id, a_page)
        reindexed = build_review_contract(db, run_id)
        still = _projection(reindexed, finding_id)
        assert still["machine_stale"] is True
        assert still["review_status"] == "accepted"
        # The finding is stale because its current comparison is stale; the
        # comparison itself names the changed evidence generation.
        assert still["machine_stale_reason"] == "comparison_claim_not_current"
        reindexed_comparisons = _comparison_items_for_page(reindexed, a_page)
        assert reindexed_comparisons
        assert all(item["machine_stale"] for item in reindexed_comparisons)
        assert all(
            item["machine_stale_reason"].startswith(
                "source_evidence_revalidated_since_result:"
            )
            for item in reindexed_comparisons
        )
        assert reindexed["counts"]["confirmed_current"] == 0

        # A fresh V2 comparison against the valid evidence is genuine recovery.
        before_rows = db.conn.execute(
            "SELECT COUNT(*) FROM visual_findings WHERE run_id = ?", (run_id,)
        ).fetchone()[0]
        _v2_run(db, run_id)
        recovered = build_review_contract(db, run_id)
        back = _projection(recovered, finding_id)
        assert back["machine_stale"] is False
        assert back["machine_stale_reason"] is None
        assert back["review_status"] == "accepted"
        assert recovered["counts"]["confirmed_current"] == 1
        assert db.conn.execute(
            "SELECT COUNT(*) FROM visual_findings WHERE run_id = ?", (run_id,)
        ).fetchone()[0] == before_rows
        report = collect_report_data(db, run_id, ReportOptions(scope="all"))
        confirmed = {row["finding_id"] for row in report["groups"]["confirmed"]}
        assert finding_id in confirmed
        assert all(
            not item["machine_stale"]
            for item in _comparison_items_for_page(recovered, a_page)
        )
        # The unrelated C/D pair was never affected.
        assert all(
            not item["machine_stale"]
            for item in _comparison_items_for_page(recovered, c_page)
        )
    finally:
        db.close()


def test_f2_snapshot_indicates_missing_chain_evidence_fails_closed(tmp_path):
    db, cfg, run_id, mapping = _four_page_fixture(tmp_path)
    a_page = mapping["a.pdf"]
    try:
        _v2_run(db, run_id)
        state = IndexStore(db).evidence_revalidation_state(run_id)
        snapshot = {
            "version": EVIDENCE_DEPENDENCY_VERSION,
            "chain_dependent": True,
            "pages": {
                a_page: {
                    "present": True,
                    "generation": "2026-01-01T00:00:00.000000+00:00",
                    "chain_stale": False,
                    "annotation_stale": False,
                    "has_chains": False,
                    "chain_comparison_current": False,
                }
            },
        }
        # Even when the current state looks superficially generation-matched, a
        # snapshot that records no consumed chain for a chain-dependent result is
        # unproven and must fail closed.
        synthetic_state = {
            a_page: {
                "chain_generation": None,
                "annotation_generation": None,
                "pass_generation": "2026-01-01T00:00:00.000000+00:00",
                "has_chains": False,
                "chain_stale": False,
                "chain_comparison_current": False,
                "annotation_stale": False,
            }
        }
        ok, reason = IndexStore(db).evidence_dependency_is_current(
            snapshot, synthetic_state
        )
        assert ok is False
        assert reason == f"source_evidence_unproven:{a_page}"
        assert state  # the real state was used only to prove the fixture is live
    finally:
        db.close()


def test_f2_non_chain_results_are_not_suppressed(tmp_path):
    db, cfg, run_id, mapping = _four_page_fixture(tmp_path)
    a_page = mapping["a.pdf"]
    try:
        _v2_run(db, run_id)
        # A non-chain result does not consume chain evidence, so its absence must
        # not make it stale. This scopes F2 to genuinely chain-dependent results.
        ok, reason = _v2_pages_compatible(
            dependent_pages=(a_page,),
            chain_dependent=False,
            evidence_state={
                a_page: {
                    "has_chains": False,
                    "chain_stale": False,
                    "chain_comparison_current": False,
                    "annotation_stale": False,
                }
            },
        )
        assert ok is True and reason == "current"
        chain_ok, chain_reason = _v2_pages_compatible(
            dependent_pages=(a_page,),
            chain_dependent=True,
            evidence_state={
                a_page: {
                    "has_chains": False,
                    "chain_stale": False,
                    "chain_comparison_current": False,
                    "annotation_stale": False,
                }
            },
        )
        assert chain_ok is False
        assert chain_reason == f"source_evidence_unproven:{a_page}"

        # The snapshot validator follows the same scope.
        synthetic = {
            a_page: {
                "chain_generation": None,
                "annotation_generation": None,
                "pass_generation": "2026-01-01T00:00:00.000000+00:00",
                "has_chains": False,
                "chain_stale": False,
                "chain_comparison_current": False,
                "annotation_stale": False,
            }
        }
        non_chain_snapshot = {
            "version": EVIDENCE_DEPENDENCY_VERSION,
            "chain_dependent": False,
            "pages": {
                a_page: {
                    "present": True,
                    "generation": "2026-01-01T00:00:00.000000+00:00",
                    "chain_stale": False,
                    "annotation_stale": False,
                    "has_chains": False,
                    "chain_comparison_current": False,
                }
            },
        }
        ok, reason = IndexStore(db).evidence_dependency_is_current(
            non_chain_snapshot, synthetic
        )
        assert ok is True and reason == "current"
    finally:
        db.close()


def test_f2_changed_source_generation_stales_legacy_comparison(tmp_path):
    db, cfg, run_id, mapping = _four_page_fixture(tmp_path)
    a_page, b_page = mapping["a.pdf"], mapping["b.pdf"]
    try:
        _v2_run(db, run_id)
        row = _pair_finding(db, run_id, a_page, b_page)
        finding_id = int(row["visual_finding_id"])
        _accept(db, run_id, finding_id)
        assert _remove_dependency_snapshots(db, run_id) >= 1

        legacy = build_review_contract(db, run_id)
        assert _projection(legacy, finding_id)["machine_stale"] is False

        # Same values, newer source generation: the historical comparison was not
        # produced against this evidence and must not be presented as current.
        assert _change_source_value(db, run_id, b_page, None) >= 1
        contract = build_review_contract(db, run_id)
        detail = _projection(contract, finding_id)
        assert detail["machine_stale"] is True
        assert detail["review_status"] == "accepted"
        comparisons = _comparison_items_for_page(contract, a_page)
        assert comparisons and all(item["machine_stale"] for item in comparisons)
        assert all(
            item["machine_stale_reason"].startswith(
                "source_evidence_revalidated_since_result:"
            )
            for item in comparisons
        )
        assert contract["counts"]["confirmed_current"] == 0
    finally:
        db.close()


def test_f2_missing_chain_generation_is_not_concealed_by_pass_timestamp(tmp_path):
    db, cfg, run_id, mapping = _four_page_fixture(tmp_path)
    a_page, b_page = mapping["a.pdf"], mapping["b.pdf"]
    try:
        _v2_run(db, run_id)
        row = _pair_finding(db, run_id, a_page, b_page)
        finding_id = int(row["visual_finding_id"])
        _accept(db, run_id, finding_id)
        assert _remove_dependency_snapshots(db, run_id) >= 1

        # The chain exists and is comparable, but its own generation is absent.
        # The preserved coverage-pass generation must not stand in for it.
        db.conn.execute(
            "UPDATE dimension_chains SET created_at = '' "
            "WHERE run_id = ? AND page_uid = ?",
            (run_id, b_page),
        )
        db.conn.commit()
        contract = build_review_contract(db, run_id)
        detail = _projection(contract, finding_id)
        assert detail["machine_stale"] is True
        assert detail["machine_stale_reason"] == f"source_evidence_unproven:{b_page}"
        assert detail["review_status"] == "accepted"
        comparisons = _comparison_items_for_page(contract, a_page)
        assert comparisons and all(item["machine_stale"] for item in comparisons)
        assert all(
            item["machine_stale_reason"] == f"source_evidence_unproven:{b_page}"
            for item in comparisons
        )
        assert contract["counts"]["confirmed_current"] == 0
        assert contract["analysis_coverage"]["v2_results_stale"] is True
    finally:
        db.close()
