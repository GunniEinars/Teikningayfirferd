"""Test helper: seed a run whose pages have real, renderable PDF files.

``seed_run`` writes synthetic spans straight through the production persistence
path. For rendering tests the page must also exist on disk with the *same*
SHA-256 the run recorded, so the visual controller's source-change check passes.
This helper writes a real PDF per page, hashes it, and seeds the run with that
hash.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from bim_engine.storage import Database
from tests._pdfgen import make_pdf
from tests._seed import seed_run


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def seed_renderable_run(
    db: Database, tmp_path, pages, *, run_id: str = "run-vis", subdir: str = "src"
):
    """Write a real PDF per page and seed the run with matching hashes.

    ``pages`` entries: rel_path, spans, optional width/height, optional text.
    Returns ``(run_id, {rel_path: page_uid}, source_dir)``.
    """
    src = Path(tmp_path) / subdir
    src.mkdir(parents=True, exist_ok=True)
    enriched = []
    for p in pages:
        rel = p["rel_path"]
        pdf_path = src / rel
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        width = float(p.get("width", 2384))
        height = float(p.get("height", 1684))
        make_pdf(
            pdf_path,
            [{
                "width": width,
                "height": height,
                "text": p.get("text", "sample engineering drawing body"),
                "x": 40,
                "y": 80,
            }],
        )
        q = dict(p)
        q["sha"] = _sha256(pdf_path)
        q["width"] = width
        q["height"] = height
        enriched.append(q)
    run_id, mapping = seed_run(db, enriched, run_id=run_id, source_root=str(src))
    return run_id, mapping, src
