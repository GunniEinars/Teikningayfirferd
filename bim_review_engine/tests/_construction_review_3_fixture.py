"""Real-PDF fixtures for the CONSTRUCTION REVIEW-3 project-property pass.

Each sheet is written as a real PDF, extracted and indexed by the production
pipeline.  Drawing identity and the printed project number are then seeded with
the same persisted title-block contract the production identity layer writes
(the synthetic title block is not always recognised).  Level tags and the
concrete-cover note block are real printed text in the PDF and are read by the
production native extractor.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

import fitz

from bim_engine.storage import Database
from tests._core_q10_fixture import grid_sheet
from tests._core_q12_fixture import _seed_identity
from tests._pdf_fixture import run_pdf_run
from tests._pdf_save import save_deterministic


def property_sheet(
    path: Path,
    *,
    number: str,
    project: str,
    levels: Sequence[str] = (),
    cover: Sequence[str] = (),
    legacy_unit_note: bool = True,
) -> Path:
    """Write one real sheet carrying printed levels and/or a cover note block."""

    base = path.with_suffix(".base.pdf")
    grid_sheet(base, number=number, project=project)
    doc = fitz.open(base)
    page = doc[0]
    y = 250.0
    for text in levels:
        page.insert_text((60.0, y), str(text), fontsize=10.0)
        y += 18.0
    if cover:
        page.insert_text((60.0, y + 16.0), "Steypuhulur:", fontsize=10.0)
        cy = y + 34.0
        for text in cover:
            page.insert_text((60.0, cy), str(text), fontsize=10.0)
            cy += 18.0
    save_deterministic(doc, path)
    doc.close()
    base.unlink(missing_ok=True)
    return path


def run_property_run(
    tmp_path,
    specs: Iterable[Mapping[str, Any]],
) -> tuple[Database, Any, str, dict[str, str]]:
    """Write and index the sheets, then seed their persisted identity contract."""

    specs = list(specs)
    pdfs: dict[str, Any] = {}
    for spec in specs:
        rel = str(spec["name"])
        pdfs[rel] = (
            lambda path, spec=spec: property_sheet(
                path,
                number=str(spec["number"]),
                project=str(spec["project"]),
                levels=tuple(spec.get("levels") or ()),
                cover=tuple(spec.get("cover") or ()),
            )
        )
    db, cfg, run_id, mapping = run_pdf_run(tmp_path, pdfs)
    for spec in specs:
        rel = str(spec["name"])
        page_uid = mapping.get(rel)
        if not page_uid:
            continue
        _seed_identity(
            db,
            run_id,
            page_uid,
            identifier=str(spec["identifier"]),
            project_number=str(spec["project"]),
        )
    return db, cfg, run_id, mapping


def run_pass(db: Database, run_id: str):
    from bim_engine.project_property_consistency import (
        find_project_property_correspondences,
    )

    return find_project_property_correspondences(db, run_id)


__all__ = ["property_sheet", "run_property_run", "run_pass"]
