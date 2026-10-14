"""V2 Phase 5 — documentation and artifact integrity.

Documentation is a release gate (AGENTS.md). This keeps the Phase 5 surfaces
honest in a cheap, durable way: the report, the modules/artifacts it references
and the internal links must exist, and the persisted A/B artifact must be
offline, deterministic and free of any regression.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

PHASE5_PATHS = [
    "bim_review_engine/bim_engine/v2_qualification.py",
    "bim_review_engine/bim_engine/v2_lifecycle.py",
    "bim_review_engine/bim_engine/v2_provider_boundary.py",
    "bim_review_engine/tools/phase5_v2_ab.py",
    "bim_review_engine/tests/_v2_phase5_fixtures.py",
    "bim_review_engine/tests/test_v2_phase5_ab.py",
    "bim_review_engine/tests/test_v2_phase5_followup_amplification.py",
    "bim_review_engine/tests/test_v2_phase5_lifecycle.py",
    "bim_review_engine/tests/test_v2_phase5_provider.py",
    "snapshots/phase5/v2-ab-qualification.json",
    "PHASE5_V2_REPORT.md",
]

_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def test_phase5_report_and_paths_exist():
    missing = [p for p in PHASE5_PATHS if not (REPO / p).exists()]
    assert missing == [], f"documented Phase 5 paths do not exist: {missing}"


def test_changelog_records_phase5():
    text = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "Phase 5" in text
    assert "A/B" in text or "comparative" in text.lower()


def test_authoritative_docs_record_phase5():
    arch = (REPO / "ARCHITECTURE_V2.md").read_text(encoding="utf-8")
    skills = (REPO / "ENGINEERING_SKILLS.md").read_text(encoding="utf-8")
    assert "Phase 5" in arch
    assert "Phase 5" in skills


def test_phase5_report_links_resolve():
    doc = REPO / "PHASE5_V2_REPORT.md"
    broken: list[str] = []
    for target in _LINK_RE.findall(doc.read_text(encoding="utf-8")):
        t = target.strip()
        if t.startswith(("http://", "https://", "mailto:")) or t.startswith("#"):
            continue
        rel = t.split("#", 1)[0]
        if rel and not (doc.parent / rel).exists():
            broken.append(target)
    assert broken == [], f"broken links in PHASE5_V2_REPORT.md: {broken}"


def test_ab_artifact_is_offline_deterministic_and_regression_free():
    data = json.loads(
        (REPO / "snapshots/phase5/v2-ab-qualification.json").read_text(
            encoding="utf-8"
        )
    )
    assert data["offline"] is True
    assert data["provider_requests"] == 0
    assert data["live_provider_calls"] == 0
    # No *unexplained* regression: the only recall divergence is the documented
    # unresolved-relationship case.
    assert data["regression_cases"] == []
    assert data["recall_parity_excluding_documented_divergences"] is True
    assert data["expected_divergences"] == ["unresolved_relationship"]
    assert data["divergence_cases"] == data["expected_divergences"]
    assert data["no_false_positive_regression_all_cases"] is True
    assert data["determinism_all_cases"] is True
    assert data["case_count"] == data["fixture_count"] == 9
    for case in data["cases"]:
        m = case["metrics"]
        if not case["documented_divergence"]:
            assert m["recall_v2"] >= m["recall_v1"]
        assert m["false_positives_v2"] <= m["false_positives_v1"]
        assert case["provider_dispatch_allowed"] is False
        assert case["checkpoint_provider_requests"] == 0
