"""Stage 4B-P1 — per-finding evidence provenance preservation.

The review contract is a real serialization boundary (CLI and Tauri bridge). These
tests drive the production evidence producer and projection, then assert the same
values survive JSON/bridge serialization. No provider, OCR, or production data is
used.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from bim_engine.config import Config
from bim_engine.detection import DetectionController
from bim_engine.drawing_evidence import (
    CONTRACT_VERSION as EVIDENCE_CONTRACT_VERSION,
    EVIDENCE_SEMANTICS,
    build_finding_evidence,
)
from bim_engine.findings import FindingCandidate
from bim_engine.findings_store import FindingsStore
from bim_engine.indexing import IndexingController
import bim_engine.review_contract as rc
from bim_engine.review_contract import (
    CONTRACT_VERSION as REVIEW_CONTRACT_VERSION,
    build_review_contract,
)
from bim_engine.storage import Database
from tests._seed import callout_spans, seed_run, title_block_spans

BRIDGE = Path(__file__).resolve().parents[2] / "desktop" / "bridge" / "bim_bridge.py"

PLAN = "77031-TC-902-20000-1-10-A41"
MISSING_1 = "77031-TC-902-20200-3-10-001"
MISSING_2 = "77031-TC-902-20200-3-10-002"


def _seed_phase3_run(tmp_path, run_id="run-stage4b-p1"):
    """A real indexed/detected run with two unresolved-reference findings."""
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [
        {
            "rel_path": "plan.pdf",
            "spans": title_block_spans(PLAN)
            + callout_spans(MISSING_1, "1", marker_x=900, marker_y=500, block_no=3)
            + callout_spans(MISSING_2, "2", marker_x=900, marker_y=700, block_no=4),
        }
    ]
    run_id, mapping = seed_run(db, pages, run_id=run_id, source_root="C:/stage4b-p1")
    cfg = Config(data_dir=tmp_path / "data", source_root="C:/stage4b-p1")
    IndexingController(db, cfg).index_run(run_id)
    DetectionController(db, cfg).detect(run_id)
    return db, cfg, run_id


def _phase3(contract):
    return [f for f in contract["findings"] if f["kind"] == "phase3_finding"]


def _findings_run(tmp_path, run_id="run-stage4b-p1-mix"):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    db.create_run(run_id, "C:/stage4b-p1", "test", 20)
    store = FindingsStore(db)
    store.create_detection("det-1", run_id, "3.0.0", "test", 3, None, None)
    fids = []
    for seed in ("one", "two"):
        cand = FindingCandidate(
            rule_id="R-T",
            rule_version="3.0.0",
            category="missing_or_unresolved_target",
            confidence="possible_inconsistency",
            severity="inquiry",
            title_is="T",
            summary_is="S",
            detail_is="D",
            fingerprint_seed=(seed,),
            group_key=None,
            drawings=[],
            evidence=[],
        )
        fids.append(store.upsert_finding(run_id, "det-1", "3.0.0", cand)[0])
    return db, run_id, fids


def _bare_evidence(**overrides):
    ev = {
        "source": None,
        "target": None,
        "source_locations": [],
        "target_locations": [],
        "target_references": [],
        "linked_drawings": [],
    }
    ev.update(overrides)
    return ev


def test_finding_level_provenance_is_preserved_end_to_end(tmp_path):
    db, _, run_id = _seed_phase3_run(tmp_path)
    contract = build_review_contract(db, run_id)
    findings = _phase3(contract)
    assert len(findings) >= 2, "fixture should yield two unresolved-reference findings"

    # Top-level document metadata is present and unchanged.
    assert contract["evidence_contract_version"] == EVIDENCE_CONTRACT_VERSION
    assert contract["evidence_semantics"] == EVIDENCE_SEMANTICS

    for item in findings:
        ev = item["evidence"]
        assert ev["origin"] == "phase3_finding"
        assert ev["evidence_contract_version"] == EVIDENCE_CONTRACT_VERSION
        assert ev["evidence_semantics"] == EVIDENCE_SEMANTICS
        # Existing locators/links are still exactly what the producer returned.
        produced = build_finding_evidence(db, run_id, item["finding_id"])
        assert ev["source"] == produced["source"]
        assert ev["target"] == produced["target"]
        assert ev["source_locations"] == produced["source_locations"]
        assert ev["target_locations"] == produced["target_locations"]
        assert ev["target_references"] == produced["target_references"]
        assert ev["linked_drawings"] == produced["linked_drawings"]
    db.close()


def test_provenance_survives_json_and_bridge_serialization(tmp_path):
    db, _, run_id = _seed_phase3_run(tmp_path, run_id="run-stage4b-p1-bridge")
    contract = build_review_contract(db, run_id)
    expected = {
        f["finding_id"]: (
            f["evidence"]["origin"],
            f["evidence"]["evidence_contract_version"],
        )
        for f in _phase3(contract)
    }
    assert expected and all(v[0] and v[1] for v in expected.values())

    round_tripped = json.loads(json.dumps(contract))
    for item in _phase3(round_tripped):
        assert item["evidence"]["origin"] == "phase3_finding"
        assert (
            item["evidence"]["evidence_contract_version"]
            == EVIDENCE_CONTRACT_VERSION
        )
        assert item["evidence"]["evidence_semantics"] == EVIDENCE_SEMANTICS
        assert (
            item["evidence"]["origin"],
            item["evidence"]["evidence_contract_version"],
        ) == expected[item["finding_id"]]
    db.close()

    data_dir = tmp_path / "data"
    proc = subprocess.run(
        [
            sys.executable,
            str(BRIDGE),
            "review-contract",
            "--data-dir",
            str(data_dir),
            "--run-id",
            run_id,
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    lines = (proc.stdout or "").strip().splitlines()
    assert lines, f"no bridge output; stderr={proc.stderr!r}"
    envelope = json.loads(lines[-1])
    assert envelope["ok"] is True, envelope
    bridge_findings = _phase3(envelope["data"])
    assert {f["finding_id"] for f in bridge_findings} == set(expected)
    for item in bridge_findings:
        assert item["evidence"]["origin"] == "phase3_finding"
        assert (
            item["evidence"]["evidence_contract_version"]
            == EVIDENCE_CONTRACT_VERSION
        )
        assert item["evidence"]["evidence_semantics"] == EVIDENCE_SEMANTICS


@pytest.mark.parametrize(
    "provenance, expected",
    [
        ({}, (None, None, None)),
        (
            {
                "origin": "phase3_finding",
                "evidence_contract_version": EVIDENCE_CONTRACT_VERSION,
                "evidence_semantics": {"source_locations": "kept"},
            },
            (
                "phase3_finding",
                EVIDENCE_CONTRACT_VERSION,
                {"source_locations": "kept"},
            ),
        ),
        (
            {
                "origin": "phase3_finding",
                "evidence_contract_version": None,
            },
            ("phase3_finding", None, None),
        ),
        (
            {
                "origin": 42,
                "evidence_contract_version": {"bad": True},
                "evidence_semantics": ["not", "a", "mapping"],
            },
            (None, None, None),
        ),
        (
            {
                "origin": "   ",
                "evidence_contract_version": "",
                "evidence_semantics": None,
            },
            (None, None, None),
        ),
    ],
)
def test_optional_provenance_has_explicit_safe_behavior(
    tmp_path, monkeypatch, provenance, expected
):
    db, run_id, _ = _findings_run(tmp_path)
    monkeypatch.setattr(
        rc, "build_finding_evidence", lambda *a, **k: _bare_evidence(**provenance)
    )
    projected = rc._phase3_findings(db, run_id, {})
    assert projected
    for item in projected:
        ev = item["evidence"]
        assert ev["origin"] == expected[0]
        assert ev["evidence_contract_version"] == expected[1]
        assert ev["evidence_semantics"] == expected[2]
        # Nothing is borrowed from the document-level contract.
        if expected[0] is None:
            assert ev["origin"] is not EVIDENCE_CONTRACT_VERSION
        assert ev["source_locations"] == [] and ev["linked_drawings"] == []
    db.close()


def test_distinct_findings_do_not_share_or_mix_provenance(tmp_path, monkeypatch):
    db, run_id, fids = _findings_run(tmp_path)

    def fake_evidence(_db, _run_id, finding_id, *, index=None):
        return _bare_evidence(
            origin=f"producer-{finding_id}",
            evidence_contract_version=f"version-{finding_id}",
            evidence_semantics={"finding": int(finding_id)},
        )

    monkeypatch.setattr(rc, "build_finding_evidence", fake_evidence)
    projected = rc._phase3_findings(db, run_id, {})
    assert len(projected) == len(fids) == 2
    by_id = {item["finding_id"]: item["evidence"] for item in projected}
    for fid in fids:
        assert by_id[fid]["origin"] == f"producer-{fid}"
        assert by_id[fid]["evidence_contract_version"] == f"version-{fid}"
        assert by_id[fid]["evidence_semantics"] == {"finding": fid}
    db.close()


def test_review_contract_version_is_additive_minor_bump():
    # Stage 4B-P1 introduced 1.8.0; Stage 4B-2 adds the native comparison origin
    # and projection as another additive minor bump; Offline Core 1R-D adds the
    # explicit stale-evidence projection; Offline Core 1R-E adds page-scoped V2
    # evidence dependency/freshness semantics; Offline Core 1R-F adds the
    # value-specific claim identity and explicit legacy chain-proof requirement;
    # Offline Core 1R-G adds per-chain consumed-evidence validation; Offline
    # Core 2R adds the source-freshness guard, the execution/coverage/work
    # disposition projection and the local-OCR finding classification. CORE 3A-R
    # adds oriented cross-view finding evidence, explicit counting units and
    # quarantined-candidate coverage. CORE 3A-F propagates a failed/stopped
    # cross-view pass into engineering coverage and the explicit gap projection.
    # CORE 3B adds the cross-revision evidence/refusal projection, revision-change
    # classification, current-vs-history comparison counts and the duplicate-claim
    # provenance attached to the canonical revision change. CORE 3B-R adds the
    # printed-titleblock identity provenance to the revision-pair projection.
    # CORE 3B-F adds the per-field identity evidence authority and the OCR-only
    # authority refusal to the revision-pair/revision-refusal projection.
    # CORE 3B-P adds the V1 full-visual execution/coverage projection and the
    # per-run provider accounting (configured/attempted/used/unknown).
    # 1.25.0 adds the truthful no-comparable-subject coverage reason and the
    # two-sided V1 general-annotation evidence anchors.
    # 1.26.0 adds the bounded shared section/detail sibling context for
    # type-level printed-mark comparisons across plan parts.
    # 1.28.0 adds the read-only advisory local-VLM projection (WP4A). It cannot
    # add a finding or comparison; it only reports whether the bounded pass ran.
    # 1.29.0 adds the WP4B benefit-aware task classification and the additional
    # footprint-relative type-level subjects. Shape remains additive.
    # 1.30.0 adds the truthful stopped/interrupted/partial core-run status
    # vocabulary used by the durable worker-lease reconciliation (WP8-R).
    # 1.31.0 adds the printed view-reference scope constraint (CORE-Q5).
    # 1.32.0 separates comparison observation-view location from validated view
    # relationship evidence (CORE-Q7). 1.33.0 is the CORE-Q12/R2 correspondence
    # projection. 1.34.0 adds the GENERALIZATION-4A duplicate-submission
    # comparison/refusal/identity projection. Shape remains additive.
    assert REVIEW_CONTRACT_VERSION == "1.66.0"




