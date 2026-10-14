"""V2 Phase 4 — documentation and artifact integrity.

Documentation is a release gate (AGENTS.md). This keeps the Phase 4 surfaces
honest in a cheap, durable way: the report and the code/artifact paths it and the
authoritative docs reference must exist, the persisted benchmark must be offline
and order-independent, and the internal report links must resolve. It does not
validate prose.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

PHASE4_PATHS = [
    "bim_review_engine/bim_engine/orchestrator.py",
    "bim_review_engine/bim_engine/specialist_planning.py",
    "bim_review_engine/tools/benchmark_v2_orchestrator.py",
    "bim_review_engine/tests/test_v2_orchestrator.py",
    "bim_review_engine/tests/test_v2_orchestrator_reliability.py",
    "bim_review_engine/tests/test_v2_orchestrator_review.py",
    "snapshots/phase4/orchestrator-concurrency.json",
    "PHASE_V2_PHASE4_REPORT.md",
]

_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def test_phase4_report_exists():
    assert (REPO / "PHASE_V2_PHASE4_REPORT.md").exists()


def test_phase4_modules_and_artifacts_exist():
    missing = [p for p in PHASE4_PATHS if not (REPO / p).exists()]
    assert missing == [], f"documented Phase 4 paths do not exist: {missing}"


def test_changelog_records_phase4():
    text = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "Phase 4" in text


def test_authoritative_docs_record_phase4():
    arch = (REPO / "ARCHITECTURE_V2.md").read_text(encoding="utf-8")
    skills = (REPO / "ENGINEERING_SKILLS.md").read_text(encoding="utf-8")
    assert "Phase 4" in arch
    assert "Phase 4" in skills
    assert "orchestrator" in skills.lower()


def test_phase4_report_links_resolve():
    doc = REPO / "PHASE_V2_PHASE4_REPORT.md"
    if not doc.exists():
        return
    broken: list[str] = []
    for target in _LINK_RE.findall(doc.read_text(encoding="utf-8")):
        t = target.strip()
        if t.startswith(("http://", "https://", "mailto:")) or t.startswith("#"):
            continue
        rel = t.split("#", 1)[0]
        if rel and not (doc.parent / rel).exists():
            broken.append(target)
    assert broken == [], f"broken links in PHASE_V2_PHASE4_REPORT.md: {broken}"


def test_benchmark_artifact_is_offline_and_order_independent():
    data = json.loads(
        (REPO / "snapshots/phase4/orchestrator-concurrency.json").read_text(
            encoding="utf-8"
        )
    )
    assert data["provider_requests"] == 0
    assert data["aggregation_identical_across_workers"] is True
    fingerprints = {
        row["content_fingerprint"] for row in data["by_workers"].values()
    }
    assert len(fingerprints) == 1
    for row in data["by_workers"].values():
        assert row["provider_requests"] == 0
