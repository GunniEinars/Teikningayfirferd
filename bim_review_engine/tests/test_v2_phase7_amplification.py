"""V2 Phase 7 — SLN21-style follow-up amplification regression (synthetic).

The original 116-PDF run exposed uncontrolled follow-up generation: after the
initial pass, thousands of unnecessary region inspections were proposed. This
suite reproduces the *mechanism* on entirely synthetic evidence and a mock
provider and verifies the controls that prevent it:

* a large population of model-flagged (low-trust) observations authorizes **zero**
  paid reads;
* genuinely unreadable sheets are all preserved as necessary reads (no artificial
  per-page ceiling) and never repeated across rounds;
* equivalent provider work is de-duplicated to one intent per region;
* already-investigated regions are never re-authorized;
* suspended/insufficient work stays visible as partial coverage.

No live provider call is made; no client content is involved.
"""

from __future__ import annotations

import json
import tempfile

from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    InstrumentedMockProvider,
    run_v2_dev_analysis,
    run_v2_dev_rounds,
)

from tests._v2_phase5_fixtures import (
    project_many_unreadable,
    project_model_amplification,
)

ENV = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: tempfile.gettempdir()}

VALID_BODY = {
    "observations": [
        {
            "observation_type": "visible_text",
            "text_seen": "5000",
            "evidence_text": "5000 mm",
        }
    ]
}


def _provider() -> InstrumentedMockProvider:
    return InstrumentedMockProvider(
        responses={"native_evidence_incomplete": json.dumps(VALID_BODY)}
    )


def test_model_flagged_observation_population_authorizes_zero_reads(tmp_path):
    """The DEMO21-shaped case at larger scale: 200 model-flagged readings must
    produce zero authorized provider reads."""
    project = project_model_amplification(tmp_path, count=200)
    provider = _provider()
    reports = run_v2_dev_rounds(
        project.db, project.config, project.run_id, provider=provider, max_rounds=5,
        env=ENV,
    )
    assert provider.calls == []
    assert sum(r.provider_requests for r in reports) == 0
    assert reports[0].necessary_follow_ups == 0
    assert reports[0].unnecessary_follow_ups == 200
    # The uncertainty is not hidden: the low-trust observations stay visible and
    # coverage is partial.
    assert reports[0].engineering_complete is False
    assert "low_trust_observation" in {q["origin"] for q in reports[0].open_questions}
    # Rounds converge immediately (nothing new to inspect).
    assert len(reports) == 1


def test_genuinely_unreadable_sheets_are_preserved_and_never_repeated(tmp_path):
    """Six genuinely unreadable sheets must yield six necessary reads (not a
    capped subset), each dispatched exactly once across all rounds."""
    project = project_many_unreadable(tmp_path)
    provider = _provider()
    reports = run_v2_dev_rounds(
        project.db, project.config, project.run_id, provider=provider, max_rounds=6,
        env=ENV,
    )
    assert reports[0].necessary_follow_ups == 6
    dispatched = sum(r.provider_outcomes.get("dispatched", 0) for r in reports)
    assert dispatched == 6
    fingerprints = [c.request_fingerprint for c in provider.calls]
    assert len(fingerprints) == 6
    assert len(set(fingerprints)) == 6  # no equivalent work repeated
    # Two rounds are enough: the second finds no *new* necessary region.
    assert len(reports) <= 2


def test_a_second_full_pass_does_not_reauthorize_dispatched_regions(tmp_path):
    """After a region has been read once, an independent pass reuses the durable
    result (no new provider call) rather than ordering the same work again."""
    project = project_many_unreadable(tmp_path)
    first = _provider()
    run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=first, env=ENV
    )
    assert len(first.calls) == 6

    second = _provider()
    report = run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=second, env=ENV
    )
    assert second.calls == []  # no region is re-read
    assert report.provider_requests == 0
    assert report.provider_outcomes == {}
    # Phase 8: every one of the six reads is preserved as canonical evidence and
    # the second pass stores no duplicate.
    rows = project.db.conn.execute(
        "SELECT COUNT(*) c FROM visual_observations"
    ).fetchone()["c"]
    assert rows == 6
