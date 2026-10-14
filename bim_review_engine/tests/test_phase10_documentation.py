"""Phase 10 — project deletion, clean re-import and orphaned-data cleanup.

Documentation and label integrity for the two project-removal operations and the
orphaned-data cleanup capability. Documentation is a release gate (AGENTS.md);
this keeps the Phase 10 surfaces honest in a cheap, durable way. It does not
validate prose.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

# The Phase 10 implementation module and report the documentation depends on.
PHASE10_PATHS = [
    "desktop/src-tauri/src/deletion.rs",
    "desktop/src-tauri/src/orphans.rs",
    "desktop/src-tauri/src/jobs.rs",
    "desktop/src-tauri/src/registry.rs",
    "desktop/src/views/verkefni.ts",
    "desktop/src/components/settings.ts",
    "PHASE10_REPORT.md",
]

_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def test_phase10_report_exists():
    assert (REPO / "PHASE10_REPORT.md").exists(), "PHASE10_REPORT.md is missing"


def test_phase10_modules_exist():
    missing = [p for p in PHASE10_PATHS if not (REPO / p).exists()]
    assert missing == [], f"documented Phase 10 paths do not exist: {missing}"


def test_i18n_exposes_the_two_operations_and_orphan_cleanup():
    text = (REPO / "desktop/src/i18n.ts").read_text(encoding="utf-8")
    # Option A — remove from the application (non-destructive).
    assert "Fjarlægja úr forriti" in text
    # Option B — permanently delete the project and its analysis data.
    assert "Eyða verkefni og greiningargögnum" in text
    # Orphaned project data cleanup entry point.
    assert "Hreinsa gömul verkefnagögn" in text


def test_removal_ui_requires_typed_confirmation():
    text = (REPO / "desktop/src/views/verkefni.ts").read_text(encoding="utf-8")
    # The destructive operation must require the project name to be typed.
    assert "projects.deleteModal.typePrompt" in text
    # The non-destructive operation keeps the disk-space note.
    assert "projects.remove.diskNote" in text


def test_changelog_records_phase10():
    text = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "Phase 10" in text


def test_phase10_doc_links_resolve():
    doc = REPO / "PHASE10_REPORT.md"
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
    assert broken == [], f"broken links in PHASE10_REPORT.md: {broken}"
