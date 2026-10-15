"""Corrective action §7 — durable findings assessment.

The live report observed that the three native findings appeared in the report
layer but not as durable ``findings``/``visual_findings`` rows. Investigation
(recorded in ARCHITECTURE_V2 §M.7) shows this is the intended projection design,
not an auditability gap:

* the **authoritative** candidate findings are durably persisted by the production
  pipeline — Phase 3 deterministic detection writes ``findings``
  (:class:`~bim_engine.findings_store.FindingsStore`) and Phase 4 visual discovery
  writes ``visual_findings`` (:class:`~bim_engine.visual_store.VisualStore`);
* the V2 *dev* report's ``findings`` list is an **advisory projection** of those
  same candidates, recomputed deterministically from the canonical evidence, and
  is deliberately not a second source of truth.

This test shows the projection is recomputed identically from canonical evidence
after the database is reopened through a **separate connection object** (a close
and reopen of the same file). It does not run a second OS process, and it does not
read persisted finding rows: the V2 dev runtime deliberately persists none (its
findings are a projection). It therefore demonstrates *recoverability by
deterministic recomputation*, which is the recorded decision — not row-level
durability of the projection.
"""

from __future__ import annotations

import json
import tempfile

from bim_engine.storage import Database
from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    run_v2_dev_analysis,
)
from tests._v2_phase6_fixtures import project_multi_conflict

DEV = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: tempfile.gettempdir()}


def _signature(report):
    return json.dumps(
        [
            {k: f.get(k) for k in ("category", "element_identifier", "severity")}
            if isinstance(f, dict) else str(f)
            for f in (report.findings or ())
        ],
        sort_keys=True,
    )


def test_findings_are_recoverable_after_restart(tmp_path):
    project = project_multi_conflict(tmp_path)
    db_path = project.config.db_path

    first = run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=None, env=DEV
    )
    assert first.findings, "the planted native conflicts are projected as findings"

    # Reopen the database through a separate connection object over the same file.
    project.db.close()
    db = Database(db_path)
    try:
        second = run_v2_dev_analysis(db, project.config, project.run_id, env=DEV)
    finally:
        db.close()
    assert _signature(first) == _signature(second), (
        "findings are recomputed identically from canonical evidence after restart"
    )


def test_projected_findings_are_evidence_backed_candidates(tmp_path):
    """Each projected finding is a human-reviewable candidate with provenance."""
    project = project_multi_conflict(tmp_path)
    report = run_v2_dev_analysis(
        project.db, project.config, project.run_id, env=DEV
    )
    assert report.findings
    for finding in report.findings:
        data = finding if isinstance(finding, dict) else finding.to_dict()
        assert data.get("element"), "a finding names the engineering element"
        assert data.get("refs"), "a finding cites its source drawings"
