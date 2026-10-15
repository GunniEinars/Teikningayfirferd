"""Gate-0 W4 - the offline end-to-end rehearsal proves the integrated V2 path.

Runs the finalized synthetic qualification collection through the sanctioned live
entrypoint with the deterministic mock and asserts the measured behaviour. Offline:
no network, synthetic content only.
"""
from __future__ import annotations

import os

import pytest

from tests._v2_phase9_rehearsal import run_rehearsal


def _with_env(base, fn):
    saved = {k: os.environ.get(k) for k in ("BIM_V2_DEV", "BIM_V2_SYNTHETIC_ROOTS")}
    os.environ["BIM_V2_DEV"] = "1"
    os.environ["BIM_V2_SYNTHETIC_ROOTS"] = str(base)
    try:
        return fn()
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


@pytest.fixture(scope="module")
def rehearsal(tmp_path_factory):
    base = tmp_path_factory.mktemp("phase9-rehearsal")
    return _with_env(base, lambda: run_rehearsal(base))


def test_rehearsal_is_offline_and_synthetic(rehearsal):
    assert rehearsal["live_calls"] == 0
    assert rehearsal["synthetic"] is True and rehearsal["confidential"] is False
    assert "mock" in rehearsal["provider"]


def test_engineering_recall_is_exact_with_no_false_positives(rehearsal):
    eng = rehearsal["engineering"]
    assert eng["planted_discrepancies"] == 3
    assert eng["true_positive"] == 3
    assert eng["false_positive"] == 0
    assert eng["false_negative"] == 0
    assert eng["recall"] == 1.0


def test_native_only_pages_never_dispatch(rehearsal):
    assert rehearsal["native_only_pages_never_dispatched"] is True
    overview = rehearsal["passes"]["overview"]
    assert overview["dispatched_task_kinds"] == ["native_evidence_incomplete"]
    assert overview["provider_requests"] >= 1


def test_escalation_renders_genuine_localized_crops(rehearsal):
    esc = rehearsal["passes"]["escalation"]
    assert "low_trust_observation" in esc["dispatched_task_kinds"]
    assert esc["localized_acquisitions"] >= 3
    assert esc["all_crops_smaller_than_page"] is True
    assert set(esc["dispatched_pages"]) <= {"scan-small.pdf", "scan-multi.pdf", "unreadable.pdf"}


def test_supported_subjects_resolve_and_unreadable_stays_open(rehearsal):
    cov = rehearsal["coverage"]
    assert cov["subjects_resolved"] == cov["subjects_total"] == 3
    assert cov["trusted_localized_subjects"] == 3
    assert cov["unresolved_mandatory_questions"] == 1  # the unreadable page only
    assert cov["coverage_complete"] is False
    assert cov["raw_open_origins"] == ["native_evidence_incomplete"]


def test_one_sheet_accounts_for_independent_questions(rehearsal):
    assert rehearsal["coverage"]["scan_multi_independent_subjects"] == 2


def test_repeat_reuses_committed_evidence(rehearsal):
    repeat = rehearsal["passes"]["repeat"]
    assert repeat["localized_redispatched"] is False
    assert repeat["provider_requests"] == 0


def test_rehearsal_is_reproducible_across_runs(tmp_path):
    first = _with_env(tmp_path / "a", lambda: run_rehearsal(tmp_path / "a"))
    second = _with_env(tmp_path / "b", lambda: run_rehearsal(tmp_path / "b"))
    assert first["content_fingerprint"] == second["content_fingerprint"]
    assert first["source_pdfs_sha256"] == second["source_pdfs_sha256"]
    assert first["engineering"]["findings"] == second["engineering"]["findings"]
    assert first["coverage"]["subjects_resolved"] == second["coverage"]["subjects_resolved"]


def test_rehearsal_requires_the_dev_gate(tmp_path):
    saved = os.environ.pop("BIM_V2_DEV", None)
    try:
        with pytest.raises(Exception):
            run_rehearsal(tmp_path / "nogate")
    finally:
        if saved is not None:
            os.environ["BIM_V2_DEV"] = saved


def test_collection_matches_the_pinned_manifest(rehearsal):
    """The authorized content fingerprint/hashes are pinned; guard them in CI."""
    import json
    from pathlib import Path

    repo = Path(__file__).resolve().parents[2]
    manifest = json.loads(
        (repo / "snapshots" / "phase9" / "deepseek-qualification-manifest.json").read_text(
            encoding="utf-8"
        )
    )
    collection = manifest["content"]["collection"]
    assert rehearsal["content_fingerprint"] == collection["content_fingerprint"]
    assert rehearsal["source_pdfs_sha256"] == collection["source_pdfs_sha256"]


def test_qualification_sheets_are_distinct(tmp_path):
    """Guard against content-dedupe collapsing identical deterministic sheets."""
    from bim_engine.drawing_model import build_collection_model
    from tests._v2_phase9_qualification import build_qualification_collection

    collection = build_qualification_collection(tmp_path)
    try:
        assert len(collection.mapping) == 14
        assert len(set(collection.mapping.values())) == 14
        model = build_collection_model(collection.db, collection.run_id)
        assert len({d.page_uid for d in model.drawings}) == 14
    finally:
        collection.db.close()
