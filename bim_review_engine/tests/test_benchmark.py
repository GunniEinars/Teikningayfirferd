"""Phase 4B benchmark harness tests (offline, synthetic)."""

from __future__ import annotations

import json

from bim_engine.benchmark import export_report, run_benchmark
from bim_engine.benchmark_fixtures import (
    live_extraction_cases,
    reference_responders,
    synthetic_cases,
)
from bim_engine.config import Config
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database
from bim_engine.vision import ScriptedVisionProvider
from tests._seed import title_block_spans
from tests._visualseed import seed_renderable_run

A41 = "77031-TC-902-20000-1-10-A41"


def test_perfect_responder_scores_all_correct():
    cases, perfect, flawed = synthetic_cases()
    perf, _ = reference_responders(cases, perfect, flawed)
    provider = ScriptedVisionProvider(responder=perf)
    report = run_benchmark(cases, provider, mode="offline")
    m = report.metrics()["totals"]
    assert m["cases"] >= 12
    assert m["correct"] == m["cases"]
    assert m["false_positive"] == 0 and m["false_negative"] == 0
    assert m["schema_valid"] == m["cases"]


def test_flawed_responder_is_detected():
    cases, perfect, flawed = synthetic_cases()
    _, bad = reference_responders(cases, perfect, flawed)
    provider = ScriptedVisionProvider(responder=bad)
    report = run_benchmark(cases, provider, mode="offline")
    m = report.metrics()["totals"]
    assert m["false_positive"] >= 1
    assert m["false_negative"] >= 1
    assert m["schema_valid"] < m["cases"]  # the invalid-JSON case is caught


def test_negative_cases_are_present_and_labelled():
    cases, _, _ = synthetic_cases()
    negatives = [c for c in cases if c.negative]
    assert len(negatives) >= 2  # legitimate repeated numbers / no-issue cases


def test_request_cap_defers_remaining_cases():
    cases, perfect, flawed = synthetic_cases()
    perf, _ = reference_responders(cases, perfect, flawed)
    provider = ScriptedVisionProvider(responder=perf)
    report = run_benchmark(cases, provider, mode="offline", max_requests=3)
    assert report.requests == 3
    assert len(report.results) == 3
    assert any("request cap" in n for n in report.notes)


def test_cost_ceiling_prevents_any_call():
    cases, perfect, flawed = synthetic_cases()
    perf, _ = reference_responders(cases, perfect, flawed)
    provider = ScriptedVisionProvider(responder=perf)
    report = run_benchmark(cases, provider, mode="offline", max_cost=0.0)
    assert report.requests == 0
    assert any("cost ceiling" in n for n in report.notes)


def test_export_report_writes_valid_json(tmp_path):
    cases, perfect, flawed = synthetic_cases()
    perf, _ = reference_responders(cases, perfect, flawed)
    report = run_benchmark(cases, ScriptedVisionProvider(responder=perf), mode="offline")
    path = export_report(report, tmp_path / "bench.json")
    data = json.loads(open(path, encoding="utf-8").read())
    assert data["mode"] == "offline"
    assert data["metrics"]["totals"]["cases"] == len(cases)
    assert "disclaimer" in data


def test_live_extraction_cases_use_persisted_identity(tmp_path):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [{"rel_path": "plan.pdf", "spans": title_block_spans(A41)}]
    run_id, mapping, src = seed_renderable_run(db, tmp_path, pages, run_id="run-bench")
    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    IndexingController(db, cfg).index_run(run_id)
    cases = live_extraction_cases(db, cfg, run_id, limit=4, dpi=72.0, max_pixels=20_000_000)
    assert cases, "a page with a persisted identity must produce a case"
    case = cases[0]
    assert case.expected["identifiers"] == [A41]
    assert case.provenance["engineer_verified"] is False
    assert case.provenance["source"] == "real_collection"

    # A responder that reads the number correctly must score as correct, and the
    # ground truth is source-backed (the persisted identity), not fabricated.
    expected = case.expected["identifiers"][0]
    payload = json.dumps({
        "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
        "observations": [{
            "observation_type": "cross_reference", "text_seen": expected,
            "target_identifier": expected, "evidence_text": "title block",
            "confidence": "high",
        }],
        "potential_inconsistencies": [], "markers": [],
        "regions_requiring_deeper_inspection": [],
    })
    report = run_benchmark(cases, ScriptedVisionProvider(responder=lambda req: payload), mode="offline")
    assert report.metrics()["totals"]["correct"] == len(cases)
    db.close()
