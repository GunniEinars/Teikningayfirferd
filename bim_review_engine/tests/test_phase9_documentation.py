"""Phase 9G — project documentation integrity.

Documentation is a release gate. This test keeps the authoritative documents
honest in a cheap, durable way: every internal Markdown link must resolve to a
file that exists, and the key code modules/scripts the documents reference must
exist. It does not attempt to validate prose.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

AUTHORITATIVE_DOCS = [
    "README.md",
    "ARCHITECTURE.md",
    "BUILD.md",
    "DEVELOPMENT.md",
    "TESTING.md",
    "DEMO.md",
    "RELEASING.md",
    "ENGINEERING_SKILLS.md",
    "OPERATIONS.md",
    "SECURITY.md",
    "CHANGELOG.md",
    "AGENTS.md",
]

# Code paths the documents rely on being real.
REFERENCED_PATHS = [
    "bim_review_engine/bim_engine/storage.py",
    "bim_review_engine/bim_engine/skills.py",
    "bim_review_engine/bim_engine/skill_dimension.py",
    "bim_review_engine/bim_engine/skill_evidence.py",
    "bim_review_engine/bim_engine/skill_router.py",
    "bim_review_engine/bim_engine/cross_drawing.py",
    "bim_review_engine/bim_engine/visual_controller.py",
    "bim_review_engine/bim_engine/visual_planning.py",
    "bim_review_engine/bim_engine/visual_comparison.py",
    "bim_review_engine/bim_engine/reconcile.py",
    "bim_review_engine/bim_engine/index_store.py",
    "bim_review_engine/tools/phase8_qualification.py",
    "bim_review_engine/tools/phase9_qualification.py",
    "build_release.ps1",
    "desktop/packaging/bim_bridge.spec",
    "desktop/src-tauri/src/bridge.rs",
    "desktop/src-tauri/src/job_object.rs",
    "desktop/src-tauri/src/credentials.rs",
    "desktop/src-tauri/src/authorization.rs",
    "desktop/src-tauri/src/deletion.rs",
    "desktop/src-tauri/src/orphans.rs",
    "snapshots/phase8/phase8-qualification.json",
    "snapshots/phase9/phase9-qualification.json",
    "snapshots/phase6d/code-registry-history.json",
]

_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def test_authoritative_docs_exist():
    missing = [d for d in AUTHORITATIVE_DOCS if not (REPO / d).exists()]
    assert missing == [], f"missing authoritative docs: {missing}"


def test_referenced_paths_exist():
    missing = [p for p in REFERENCED_PATHS if not (REPO / p).exists()]
    assert missing == [], f"documented paths do not exist: {missing}"


def test_internal_markdown_links_resolve():
    broken: list[str] = []
    for doc in AUTHORITATIVE_DOCS:
        path = REPO / doc
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        for target in _LINK_RE.findall(text):
            t = target.strip()
            if t.startswith(("http://", "https://", "mailto:")) or t.startswith("#"):
                continue
            rel = t.split("#", 1)[0]
            if not rel:
                continue
            if not (path.parent / rel).exists():
                broken.append(f"{doc} -> {target}")
    assert broken == [], f"broken internal links: {broken}"


def test_changelog_records_current_phase():
    text = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "Phase 9" in text
    assert "0.6.5" in text
