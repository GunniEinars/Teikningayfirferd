"""Phase 11 — 116-document offline end-to-end integration rehearsal.

Exercises :mod:`tools.phase116_rehearsal`: the shipped ingestion, deterministic
detection, the real V1 engineering-skills stage and the V2 specialist/orchestrator
layer (through the sanctioned synthetic-only DEV runtime with a deterministic mock
provider) over **116 distinct synthetic engineering PDFs** with planted ground
truth. No provider call is made and no real/installed data is touched.
"""

from __future__ import annotations

import re
import tempfile
from pathlib import Path

import pytest

from tools.phase116_rehearsal import DOCUMENT_COUNT, run_rehearsal


@pytest.fixture(scope="module")
def rehearsal() -> dict:
    with tempfile.TemporaryDirectory(prefix="phase116_test_") as tmp:
        yield run_rehearsal(Path(tmp))


def test_all_116_distinct_documents_enter_the_pipeline(rehearsal):
    inv = rehearsal["inventory"]
    assert inv["documents"] == DOCUMENT_COUNT == 116
    assert inv["pages"] == 116
    assert inv["relationship_edges"] == 45
    # Phase 20 view-level navigation edges are namespaced separately from the
    # page-level comparison graph. This fixture has no admitted view links, so
    # both counts are the same, and the page-level inventory remains 45.
    assert inv["page_relationship_edges"] == 45
    assert inv["view_reference_edges"] == 0
    assert inv["unreadable_pages"] == 3
    # The 116 source PDFs are genuinely distinct files (not one file relabelled).
    assert inv["all_source_distinct"] is True
    assert inv["distinct_source_sha256"] == 116
    # Every registered file reached a terminal extracted state (no dangling work).
    assert rehearsal["ingest"]["run_files"] == 116
    assert rehearsal["ingest"]["file_states"] == {"extracted": 116}
    assert rehearsal["ingest"]["drawing_identities"] == 116


def test_shipped_v1_stage_finds_every_native_conflict_and_nothing_else(rehearsal):
    v1 = rehearsal["engineering_v1"]
    # 20 native conflict pairs are readable natively; the 8 raster-only conflicts
    # are genuinely invisible to a native-only stage (an honest 20/28).
    assert v1["finding_count"] == 20
    assert v1["recall"] == pytest.approx(20 / 28)
    assert v1["false_positives"] == 0
    # V1 exposes no coverage/uncertainty ledger — the V2 layer adds it.
    assert v1["has_coverage_ledger"] is False


def test_v2_recovers_the_raster_only_discrepancies_without_false_positives(rehearsal):
    v2 = rehearsal["engineering_v2"]
    assert v2["finding_count"] == 28
    assert v2["recall"] == 1.0
    assert v2["false_positives"] == 0
    assert v2["raster_recall"] == 1.0
    assert v2["planted_raster_discrepancies"] == 8
    # Native findings stay verified; model-localized ones stay AI-supported.
    assert v2["by_authority_class"] == {"interpreted": 8, "verified": 20}
    # The raster reads use the live mis-declaration shape, so the engine's
    # geometry-based span *reconstruction* is genuinely exercised (not a declared
    # binding): every planted raster conflict was recovered by reconstruction.
    assert v2["pipeline_diagnostics"].get("binding_reconstructed", 0) >= 8


def test_every_finding_carries_a_real_source_drawing_identifier(rehearsal):
    # A raster finding must still name its source drawing (identity derived from the
    # scanned sheet's file name), never a bare page/again fingerprint.
    ident_re = re.compile(r"^\d{5}-[A-Z]{2}-902-\d+-\d+-\d{2}-[A-Z0-9]+$")
    for finding in rehearsal["engineering_v2"]["findings"]:
        for ref in finding["refs"]:
            assert ident_re.match(ref), f"non-identifier source ref: {ref!r}"
        assert all(finding["values"]), "a finding must carry its two raw readings"


def test_no_live_dispatch_and_no_duplicate_billable_work(rehearsal):
    assert rehearsal["live_calls"] == 0
    budget = rehearsal["provider_budget"]
    assert budget["live_requests"] == 0
    assert budget["provider_live"] is False
    # The three unreadable sheets answer with no observations and stay unresolved.
    assert budget["provider_outcomes"]["unusable_response"] == 3
    # A replay pass dispatches nothing: committed provider results are reused.
    assert budget["no_duplicate_dispatch"] is True


def test_the_analysis_terminates_and_cancels_predictably(rehearsal):
    term = rehearsal["termination"]
    # The replay re-derives the identical findings with zero new provider work.
    assert term["replay"]["findings_identical_to_localized"] is True
    assert term["replay"]["provider_requests"] == 0
    assert term["replay"]["provider_telemetry"].get("calls", 0) == 0
    # A cancelled pass makes no provider call at all (telemetry, not just the
    # usable-dispatch counter), and a mid-flight cancel stops after one region.
    assert term["cancelled"]["dispatched_nothing"] is True
    assert term["cancelled"]["provider_requests"] == 0
    assert term["cancelled"]["telemetry_calls"] == 0
    assert term["midway_cancel"]["stopped_after_first_call"] is True
    # Bounded rounds terminate well inside the ceiling and never re-dispatch.
    assert term["bounded_rounds"]["bounded"] is True
    assert term["bounded_rounds"]["rounds_run"] <= 5
    assert all(
        n == 0
        for n in term["bounded_rounds"]["telemetry_calls_per_round"]
    )


def test_progress_counts_reconcile_with_the_persisted_task_inventory(rehearsal):
    durable = rehearsal["durable_reconciliation"]
    budget = rehearsal["provider_budget"]
    # Committed durable provider reads equal the provider requests actually made
    # across both passes: nothing double-committed, nothing silently re-billed.
    assert durable["reconciled"] is True
    assert durable["provider_reads_committed"] == (
        durable["overview_requests"] + durable["localized_requests"]
    )
    assert budget["durable_provider_reads_committed"] == durable["provider_reads_committed"]
    # The durable committed reads and the total provider attempts both reconcile
    # with the persisted ledger (attempts include the unusable unreadable reads).
    assert durable["attempts_reconciled"] is True
    assert durable["dispatched_total"] == durable["provider_reads_committed"]
    # The durable ledger has no task stuck in a non-terminal state.
    counts = durable["task_counts"]
    assert counts.get("running", 0) == 0
    assert counts.get("pending", 0) == 0


def test_synthetic_findings_reach_the_report_and_the_review_contract(rehearsal):
    report = rehearsal["report"]
    # The shipped report builder (the exact function the desktop shell calls)
    # produced a real multi-page PDF carrying the findings and the inventory.
    assert report["contract_findings"] >= 20
    assert report["contract_inventory_files"] == 116
    assert report["page_count"] > 0
    assert report["size_bytes"] > 0
    assert report["sha256"]
    assert report["included_findings"] >= 20


def test_genuine_uncertainty_stays_visible_and_is_never_a_false_completeness(rehearsal):
    coverage = rehearsal["coverage"]
    # The collection is not declared complete while real questions stay open.
    assert coverage["engineering_complete"] is False
    assert coverage["coverage_complete"] is False
    assert coverage["unresolved_mandatory_questions"] >= 3
    assert "native_evidence_incomplete" in coverage["open_question_origins"]
    # The unreadable sheets are explicitly represented, not silently dropped.
    assert len(coverage["open_question_pages"]) >= 3
