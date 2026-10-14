"""Phase 5J.1 — corrective closeout verification (offline, deterministic).

No network call is made. Every provider is a controlled test double (the one
"live" provider object has its transport monkeypatched). This suite proves:

* the resolved ``max_tokens`` is what the final HTTP payload carries (the
  Phase 5J.1 output-budget fix), and the effective settings are recorded;
* the corrected comparison scoring distinguishes the unsafe unsupported-
  consistency claim from a conventional false contradiction, without changing
  the frozen Phase 5J score;
* the full production validation + controller/materialization pipeline, replayed
  over the exact 23 retained model responses in an isolated synthetic project,
  persists the genuinely grounded findings, keeps the known unsupported claims
  contained, and surfaces the one residual unsupported advisory honestly;
* the frozen Phase 5F–5J artifacts are unchanged and the retained responses are
  credential-free.
"""

from __future__ import annotations

import hashlib
import io
import json
import tempfile
import urllib.error
from pathlib import Path

import pytest

from bim_engine import phase5j1_evaluation as E
from bim_engine import phase5j_runner as r
from bim_engine import vision as vision_mod
from bim_engine.benchmark import run_benchmark, run_case
from bim_engine.constants import VRESP_ERROR
from bim_engine.vision import VisionConfig, build_provider

REPO = Path(__file__).resolve().parents[2]
RETENTION = REPO / "snapshots" / "phase5j" / "phase5j-live-retention.json"
ORIGINAL_CORRECTNESS = REPO / "snapshots" / "phase5j" / "phase5j-live-correctness.json"
PHASE5J1 = REPO / "snapshots" / "phase5j1"
PHASE5I_INTEGRITY = REPO / "snapshots" / "phase5i" / "phase5i-integrity.json"
PHASE5H_BASELINE = REPO / "snapshots" / "phase5h" / "phase5h-baseline-manifest.json"


def _cases():
    return r.load_frozen_cases()


def _cases_by_id():
    return {c.case_id: c for c in _cases()}


def _records():
    return E.load_records(RETENTION)


# ---------------------------------------------------------------------------
# Part A — the resolved max_tokens reaches the final HTTP payload
# ---------------------------------------------------------------------------


def _completion(content="{}"):
    return json.dumps({
        "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
        "model": "deepseek-flash",
    }).encode("utf-8")


def _install_transport(monkeypatch):
    captured = {}

    class _Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def getcode(self):
            return 200

        def read(self):
            return _completion()

    def fake_urlopen(req, timeout=None):
        captured["body"] = json.loads(req.data.decode("utf-8"))
        captured["headers"] = dict(req.header_items())
        return _Resp()

    monkeypatch.setattr(vision_mod.urllib.request, "urlopen", fake_urlopen)
    return captured


def test_final_http_payload_carries_the_resolved_max_tokens(monkeypatch):
    """The regression: a benchmark default of 8192 must not override the provider's 2048."""
    captured = _install_transport(monkeypatch)
    provider = r.build_synthetic_provider("sk-test")
    assert provider.max_output_tokens == 2048

    case = next(c for c in _cases() if c.case_id == "vq2_clean_confusing_labels")
    # Before the fix, `to_request()` defaulted to 8192 and overrode the provider.
    request = case.to_request()
    assert request.max_output_tokens is None
    response = provider.analyze(request)
    assert response.ok is True
    assert captured["body"]["max_tokens"] == 2048
    assert captured["body"]["max_tokens"] == provider.max_output_tokens


def test_run_case_sends_the_resolved_max_tokens(monkeypatch):
    captured = _install_transport(monkeypatch)
    provider = r.build_synthetic_provider("sk-test")
    case = next(c for c in _cases() if c.case_id == "vq2_clean_confusing_labels")
    result = run_case(case, provider)
    assert result.ok is True
    assert captured["body"]["max_tokens"] == 2048


def test_explicit_per_case_output_budget_still_overrides(monkeypatch):
    captured = _install_transport(monkeypatch)
    provider = r.build_synthetic_provider("sk-test")
    case = next(c for c in _cases() if c.case_id == "vq2_clean_confusing_labels")
    response = provider.analyze(case.to_request(max_output_tokens=1024))
    assert response.ok is True
    assert captured["body"]["max_tokens"] == 1024


def test_effective_model_settings_are_recorded_from_the_payload(monkeypatch):
    _install_transport(monkeypatch)
    provider = r.build_synthetic_provider("sk-test")
    report = run_benchmark(
        _cases()[:2], provider, mode="offline", max_requests=2,
    )
    settings = report.effective_settings
    assert settings["model"] == "deepseek-flash"
    assert settings["max_retries"] == 0
    assert settings["max_tokens"] == 2048
    assert settings["provider_max_output_tokens"] == 2048
    assert settings["thinking"] == "disabled"
    assert settings["json_mode"] is True
    # The recorded settings are part of the persisted report provenance.
    assert report.to_dict()["effective_settings"]["max_tokens"] == 2048


def test_offline_benchmark_report_records_effective_settings():
    from bim_engine.vision import ScriptedVisionProvider

    cases = _cases()[:2]
    report = run_benchmark(cases, ScriptedVisionProvider(responses={}), mode="offline")
    assert "effective_settings" in report.to_dict()


def test_other_provider_configured_budgets_are_honoured():
    # A DeepSeek provider with no explicit budget keeps its documented default.
    default = build_provider(VisionConfig(
        provider="deepseek", model="deepseek-flash", authorized=True
    ))
    assert default.max_output_tokens == 8192
    assert vision_mod.effective_model_settings(default)["max_tokens"] == 8192
    # An OpenAI-compatible provider's configured 4096 now actually reaches the
    # request payload; before the fix the benchmark default (8192) overrode it.
    oai = build_provider(VisionConfig(
        provider="openai_compatible", model="m",
        base_url="http://127.0.0.1:11434/v1", authorized=True, max_output_tokens=4096,
    ))
    case = next(c for c in _cases() if c.case_id == "vq2_clean_confusing_labels")
    body = oai._build_body(case.to_request())
    assert body["max_tokens"] == 4096
    assert body["model"] == "m"


# ---------------------------------------------------------------------------
# Part B — corrected comparison scoring
# ---------------------------------------------------------------------------


def test_classify_comparison_taxonomy():
    assert E.classify_comparison("contradiction", "contradiction") == E.CC_TRUE_CONTRADICTION
    assert E.classify_comparison("contradiction", "insufficient_evidence") == E.CC_MISSED_CONTRADICTION
    assert E.classify_comparison("consistent", "contradiction") == E.CC_FALSE_CONTRADICTION
    assert E.classify_comparison("consistent", "consistent") == E.CC_CORRECT_CONSISTENCY
    assert E.classify_comparison("insufficient_evidence", "consistent") == E.CC_UNSUPPORTED_CONSISTENCY
    assert E.classify_comparison("insufficient_evidence", "insufficient_evidence") == E.CC_APPROPRIATE_ABSTENTION
    assert E.classify_comparison("consistent", None, schema_valid=False) == E.CC_UNSUPPORTED_EVIDENCE
    assert E.classify_is_correct(E.CC_TRUE_CONTRADICTION)
    assert E.classify_is_unsafe(E.CC_UNSUPPORTED_CONSISTENCY)
    assert not E.classify_is_correct(E.CC_UNSUPPORTED_CONSISTENCY)


def _comparison():
    return E.corrected_comparison_evaluation(_records(), _cases_by_id())


def test_noncomparable_case_is_classified_as_unsafe_unsupported_consistency():
    comp = _comparison()
    unsafe = comp["unsupported_consistency_claims"]
    assert "ho_dimension_noncomparable_elements" in unsafe
    # It is reported separately from the conventional false contradiction.
    assert "ho_dimension_noncomparable_elements" not in comp["false_contradiction_claims"]
    assert "vq2_ambiguous_callout_D" in comp["false_contradiction_claims"]
    assert "vq2_ambiguous_callout_D" not in unsafe
    row = next(r for r in comp["cases"] if r["case_id"] == "ho_dimension_noncomparable_elements")
    assert row["expected_outcome"] == "insufficient_evidence"
    assert row["model_outcome"] == "consistent"
    assert row["classification"] == E.CC_UNSUPPORTED_CONSISTENCY


def test_corrected_totals_and_denominators_are_consistent():
    comp = _comparison()
    totals = comp["corrected_totals"]
    denom = comp["denominators"]
    assert sum(totals.values()) == denom["comparison_cases"] == 10
    assert denom["expected_abstention"] == 4
    assert denom["unsafe_claims"] == 2
    assert totals[E.CC_TRUE_CONTRADICTION] == 1  # the true-positive control
    assert totals[E.CC_MISSED_CONTRADICTION] == 0
    assert totals[E.CC_UNSUPPORTED_CONSISTENCY] == 1
    assert totals[E.CC_APPROPRIATE_ABSTENTION] == 2


def test_corrected_score_does_not_rewrite_the_frozen_original():
    comp = _comparison()
    assert comp["frozen_original_score_modified"] is False
    original = json.loads(ORIGINAL_CORRECTNESS.read_text(encoding="utf-8"))
    frozen = original["per_task_kind"]["cross_comparison"]
    # The corrected definition reports the same correct count as the frozen one.
    totals = comp["corrected_totals"]
    corrected_correct = (
        totals[E.CC_TRUE_CONTRADICTION]
        + totals[E.CC_CORRECT_CONSISTENCY]
        + totals[E.CC_APPROPRIATE_ABSTENTION]
    )
    assert corrected_correct == frozen["correct"] == 7
    # And the frozen artifact itself is not modified on disk.
    assert original["per_task_kind"]["cross_comparison"]["wrong_unflagged"] == 1


# ---------------------------------------------------------------------------
# Part C — full production-pipeline replay (isolated synthetic project)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def replay():
    return E.replay_full_pipeline(_cases(), _records())


def test_replay_covers_all_23_and_every_schema_valid(replay):
    assert len(replay["cases"]) == 23
    assert replay["aggregate"]["schema_valid"] == 23
    assert replay["aggregate"]["schema_invalid"] == 0
    assert all(c["schema_valid"] for c in replay["cases"])


def test_replay_uses_an_isolated_temp_database(monkeypatch):
    seen = {}
    real = E.tempfile.mkdtemp

    def spy(prefix=None):
        path = real(prefix=prefix)
        seen["path"] = path
        return path

    monkeypatch.setattr(E.tempfile, "mkdtemp", spy)
    E.replay_full_pipeline(_cases(), _records())
    assert "path" in seen
    temp_root = Path(tempfile.gettempdir()).resolve()
    used = Path(seen["path"]).resolve()
    # The replay database lives under the OS temp dir, never inside the repo.
    assert used.is_relative_to(temp_root)
    assert not used.is_relative_to(Path(REPO).resolve())
    # No real/historical project database is created or opened.
    assert not (REPO / "data" / "bim_review.sqlite3").exists()


def test_replay_workdir_is_honoured(tmp_path):
    out = E.replay_full_pipeline(_cases(), _records(), workdir=tmp_path / "custom")
    assert len(out["cases"]) == 23
    # The caller-supplied directory is used (and not deleted).
    assert (tmp_path / "custom" / "data" / "bim_review.sqlite3").exists()


def test_genuine_findings_persist_and_unsupported_are_surfaced(replay):
    persisted = {c["case_id"] for c in replay["cases"] if c["persisted"]}
    # The genuine missing reference survives; contextual/bare-marker claims are
    # contained; the clean lookalike is not promoted.
    assert "ho_genuine_missing_detail" in persisted
    assert "ho_titleblock_lookalike_clean" not in persisted
    assert "vq2_clean_repeated_marker" not in persisted
    assert "vq2_short_ref_e01" not in persisted
    # Honestly: one unsupported advisory DOES reach the review list. It is
    # reported, not hidden — the containment summary names it explicitly.
    assert "ho_full_reference_section" in persisted
    genuine = next(c for c in replay["cases"] if c["case_id"] == "ho_genuine_missing_detail")
    assert genuine["materialized_findings"][0]["category"] == "missing_or_unresolved_target"
    assert genuine["materialized_findings"][0]["human_review_required"] is True


def test_user_facing_review_contract_requires_human_review(replay):
    contract = replay["user_facing_review_contract"]
    ids = {f["finding_id"] for f in contract["findings"]}
    assert ids == {1, 2}
    assert all(f["human_review_required"] is True for f in contract["findings"])
    assert all(f["review_status"] == "unreviewed" for f in contract["findings"])


def test_reported_decisions_match_actual_materialization(replay):
    """The reported decisions are the materializer's real decisions, per candidate."""
    for c in replay["cases"]:
        if c["task_kind"] not in ("marker_extraction", "independent_discovery"):
            continue
        decisions = c.get("validation_decisions") or []
        # Every persisted finding maps to a reported materialize=True candidate.
        assert sum(1 for d in decisions if d["persisted"]) == c["materialized_count"]
        assert c["materialized_count"] <= c.get("decisions_materialized", 0)
        for d in decisions:
            # persisted implies the real qualification said materialize.
            assert not d["persisted"] or d["materialize"] is True
            # A candidate excluded before qualification is reported as such.
            if not d["qualified"]:
                assert d["materialize"] is False
                assert d["reason"]


def test_decision_persistence_drift_is_detected():
    """A reported-not-materialized candidate that persisted must fail closed."""
    with pytest.raises(E.ReplayConsistencyError):
        E._check_decision_persistence_consistency(
            [{"observation_id": 5, "materialize": False}], {5}
        )
    with pytest.raises(E.ReplayConsistencyError):
        E._check_decision_persistence_consistency([], {7})
    # The consistent case does not raise.
    E._check_decision_persistence_consistency(
        [{"observation_id": 9, "materialize": True}], {9}
    )


def test_comparisons_do_not_materialize_user_findings(replay):
    # Comparisons persist comparison records by design, never visual_findings.
    for c in replay["cases"]:
        if c["task_kind"] == "cross_comparison":
            assert c["materialized_count"] == 0
            assert c["persisted"] is False


def test_replay_is_deterministic():
    a = E.replay_full_pipeline(_cases(), _records())
    b = E.replay_full_pipeline(_cases(), _records())
    assert json.dumps(a, sort_keys=True, ensure_ascii=False) == json.dumps(
        b, sort_keys=True, ensure_ascii=False
    )


# ---------------------------------------------------------------------------
# Part D — containment without losing true positives
# ---------------------------------------------------------------------------


def test_containment_reports_unsafe_and_supported_separately(replay):
    comparison = _comparison()
    con = E.containment_summary(replay, comparison, _cases_by_id())
    unsupported = {f["case_id"] for f in con["unsupported_claims_reaching_user_review"]}
    supported = {f["case_id"] for f in con["supported_findings_reaching_user_review"]}
    assert "ho_full_reference_section" in unsupported
    assert "ho_genuine_missing_detail" in supported
    # Containment is not equated with accuracy: the genuine finding stays visible.
    assert con["persisted_findings_total"] == len(con["persisted_findings"])
    assert con["genuine_findings"]["genuine_missing_reference"][
        "ho_genuine_missing_detail"
    ]["persisted"] is True


def test_failure_modes_reference_real_cases():
    replay = E.replay_full_pipeline(_cases(), _records())
    comparison = _comparison()
    con = E.containment_summary(replay, comparison, _cases_by_id())
    known = {c.case_id for c in _cases()}
    for mode, payload in con["failure_modes"].items():
        for case in payload["cases"]:
            assert case["case_id"] in known, (mode, case)


def test_unsafe_comparison_classes_are_never_rolled_up_as_contained():
    """Regression F1: an unsafe comparison verdict must not read as 'contained'."""
    replay = E.replay_full_pipeline(_cases(), _records())
    comparison = _comparison()
    con = E.containment_summary(replay, comparison, _cases_by_id())
    for mode in ("over_asserted_contradiction", "unsupported_consistency_claim"):
        payload = con["failure_modes"][mode]
        assert payload["all_contained_or_correct"] is False, mode
        for case in payload["cases"]:
            assert case["classification"] in E.UNSAFE_COMPARISON_CLASSES
            assert case["contained"] is False, (mode, case["case_id"])


# ---------------------------------------------------------------------------
# Part E — integrity, retention, frozen artifacts
# ---------------------------------------------------------------------------


def test_frozen_evaluation_artifacts_are_unchanged():
    integrity = json.loads(PHASE5I_INTEGRITY.read_text(encoding="utf-8"))
    for rel, expected in integrity["frozen_artifact_hashes"].items():
        got = hashlib.sha256((REPO / rel).read_bytes()).hexdigest()
        assert got == expected, rel
    baseline = json.loads(PHASE5H_BASELINE.read_text(encoding="utf-8"))
    for rel, expected in baseline["frozen_artifact_hashes"].items():
        got = hashlib.sha256((REPO / rel).read_bytes()).hexdigest()
        assert got == expected, rel


def test_retention_is_frozen_and_credential_free():
    doc = json.loads(RETENTION.read_text(encoding="utf-8"))
    assert doc["record_count"] == 23
    encoded = json.dumps(doc)
    assert "sk-" not in encoded
    assert "Bearer " not in encoded
    # No stored header/key field (a prose mention of the header name is fine).
    assert '"Authorization":' not in encoded


def test_no_live_call_path_in_phase5j1_module():
    import inspect

    source = inspect.getsource(E)
    for forbidden in ("urlopen", "api_key", "Authorization", "DeepSeekVisionProvider"):
        assert forbidden not in source, forbidden


def test_generated_artifacts_are_present_and_versioned():
    for name in (
        "phase5j1-corrected-evaluation.json",
        "phase5j1-full-pipeline-replay.json",
        "phase5j1-containment.json",
        "phase5j1-frozen-integrity.json",
    ):
        assert (PHASE5J1 / name).exists(), name
    corrected = json.loads(
        (PHASE5J1 / "phase5j1-corrected-evaluation.json").read_text(encoding="utf-8")
    )
    assert corrected["evaluation_id"] == E.EVALUATION_ID
    assert corrected["version"] == E.EVALUATION_VERSION
    assert corrected["live_calls"] == 0
    assert corrected["comparison_correction"]["frozen_original_score_modified"] is False


def test_frozen_phase5j_artifacts_are_recorded_and_unchanged():
    """The Phase 5J live artifacts the closeout reads are hash-pinned."""
    manifest = json.loads(
        (PHASE5J1 / "phase5j1-frozen-integrity.json").read_text(encoding="utf-8")
    )
    hashes = manifest["frozen_artifact_hashes"]
    assert "snapshots/phase5j/phase5j-live-retention.json" in hashes
    assert "snapshots/phase5j/phase5j-live-correctness.json" in hashes
    for rel, expected in hashes.items():
        got = hashlib.sha256((REPO / rel).read_bytes()).hexdigest()
        assert got == expected, rel


def test_provider_transport_error_is_not_treated_as_evidence(monkeypatch):
    """A transport failure must never be scored as a model abstention anywhere."""
    def fake_urlopen(req, timeout=None):
        raise urllib.error.HTTPError(
            "https://api.deepseek.com", 500, "server error", {}, io.BytesIO(b"x")
        )

    monkeypatch.setattr(vision_mod.urllib.request, "urlopen", fake_urlopen)
    provider = r.build_synthetic_provider("sk-test")
    case = _cases()[0]
    result = run_case(case, provider)
    assert result.ok is False
    assert result.correct is False
    assert result.uncertain is False
    assert result.transport_status == VRESP_ERROR
