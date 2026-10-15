"""Synthetic **real** drawing PDFs for the V2 Phase 2 native-evidence tests.

Unlike :mod:`tests._seed` (which writes database rows directly), these helpers
write actual PDFs with PyMuPDF and drive them through the *production*
extraction and indexing paths (``ProcessingController`` → ``IndexingController``).
That is what lets a Phase 2 test prove that **native PDF evidence**, not only a
hand-seeded row, reaches the canonical model.
"""

from __future__ import annotations

from pathlib import Path

import fitz

from bim_engine.config import Config
from bim_engine.controller import ProcessingController
from bim_engine.index_store import stable_hash
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database
from tests._pdf_save import save_deterministic

W, H = 1191.0, 842.0
DIM_Y = 697.0
DEFAULT_UNIT_TEXT = "Allar viddir i mm nema annad se tekid fram."
AXIS_LETTERS = (("A", 176.0), ("B", 416.0), ("C", 656.0))
AXIS_DIGITS = (("1", 165.0), ("2", 365.0), ("3", 565.0))


def _insert(page, x: float, baseline: float, text: str, size: float) -> None:
    page.insert_text((float(x), float(baseline)), text, fontsize=float(size))


def callout(
    page,
    target: str,
    marker_label: str,
    *,
    x: float = 300.0,
    y: float = 500.0,
    glyph: str | None = None,
) -> None:
    """A callout: a larger marker glyph above a standalone target drawing number.

    ``glyph`` (e.g. ``"SECT"``) is a nearby section/detail glyph that makes the
    marker kind determinable; without it the marker kind stays ``unknown``.
    """
    _insert(page, x, y, target, 9.4)
    _insert(page, x + 5.0, y - 20.0, marker_label, 13.2)
    if glyph:
        _insert(page, x - 38.0, y - 18.0, glyph, 9.0)


def _save_pdf(doc, path: Path, deterministic: bool) -> None:
    """Save via the deterministic writer only when explicitly requested.

    Default saves keep PyMuPDF's behaviour (a random trailer ``/ID``); the
    qualification collection opts in so its source bytes are reproducible.
    """
    if deterministic:
        save_deterministic(doc, path)
    else:
        doc.save(str(path))


def drawing_pdf(
    path: Path,
    *,
    number: str,
    dimensions: tuple[tuple[float, str], ...] = (),
    category: str | None = "Grunnmynd",
    default_unit: bool = True,
    callouts: tuple[dict, ...] = (),
    width: float = W,
    height: float = H,
    axes: bool = True,
    deterministic: bool = False,
) -> Path:
    """Write one synthetic drawing sheet with a real, extractable layout."""
    doc = fitz.open()
    page = doc.new_page(width=float(width), height=float(height))
    if default_unit:
        _insert(page, 60.0, 200.0, DEFAULT_UNIT_TEXT, 9.0)
    if axes:
        for label, x in AXIS_LETTERS:
            _insert(page, x, 99.0, label, 11.0)
        for label, y in AXIS_DIGITS:
            _insert(page, 58.0, y, label, 11.0)
    for cx, value in dimensions:
        _insert(page, cx - 15.0, DIM_Y, value, 12.0)
    tx, ty = 900.0, 600.0
    _insert(page, tx, ty, "Nr. teikningar:", 8.0)
    _insert(page, tx, ty + 14.0, number, 12.0)
    _insert(page, tx, ty + 34.0, "Tegund teikningar:", 8.0)
    _insert(page, tx, ty + 48.0, "Grunnteikning", 12.0)
    _insert(page, tx + 200.0, ty + 34.0, "Mailikvardi@A1:", 8.0)
    _insert(page, tx + 200.0, ty + 48.0, "1:50", 12.0)
    if category:
        _insert(page, tx, ty + 62.0, category, 11.0)
    for c in callouts:
        callout(page, **c)
    _save_pdf(doc, path, deterministic)
    doc.close()
    return path


def blank_pdf(
    path: Path, *, width: float = W, height: float = H, deterministic: bool = False
) -> Path:
    """A page with no native text (forces an alternative/visual read)."""
    doc = fitz.open()
    doc.new_page(width=float(width), height=float(height))
    _save_pdf(doc, path, deterministic)
    doc.close()
    return path


def add_page_relationships(db: Database, run_id: str, pairs) -> None:
    """Add deterministic page→page relationship edges (reusing page nodes).

    The Phase 2 deterministic dimension comparison only compares *related*
    drawings; a real synthetic fixture must therefore establish the relationship
    explicitly (no relationship is ever invented by the engine).
    """
    nodes = {
        n["page_uid"]: int(n["node_id"])
        for n in db.conn.execute(
            "SELECT node_id, page_uid FROM relationship_nodes "
            "WHERE run_id = ? AND node_type = 'page'",
            (run_id,),
        )
    }
    for a, b in pairs:
        if a not in nodes or b not in nodes:
            continue
        key = stable_hash("pdf-fixture-edge", run_id, a, b)
        db.conn.execute(
            "INSERT OR IGNORE INTO relationship_edges (run_id, edge_type, src_node_id, "
            "dst_node_id, basis, confidence, edge_key) VALUES (?,?,?,?,?,?,?)",
            (run_id, "drawing_mentions_drawing", nodes[a], nodes[b], "direct", 0.9, key),
        )
    db.conn.commit()


def run_pdf_run(tmp_path, pdfs, *, edges=(), min_native_text_chars: int = 20):
    """Write the PDFs, run the production extract+index path, return the db/run.

    ``pdfs`` is a mapping ``rel_path -> callable(path)`` (or ``-> None``).
    Returns ``(db, cfg, run_id, {rel_path: page_uid})``.
    """
    src = tmp_path / "src"
    src.mkdir(parents=True, exist_ok=True)
    for rel, builder in pdfs.items():
        builder(src / rel)
    cfg = Config(
        data_dir=tmp_path / "data", source_root=src,
        min_native_text_chars=min_native_text_chars,
    )
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    outcome = ProcessingController(db, cfg).start_run(src)
    IndexingController(db, cfg).index_run(outcome.run_id)
    mapping = {}
    for row in db.conn.execute(
        "SELECT rp.page_uid, rf.rel_path FROM run_pages rp "
        "JOIN run_files rf ON rf.run_file_id = rp.run_file_id WHERE rp.run_id = ?",
        (outcome.run_id,),
    ):
        mapping[row["rel_path"]] = row["page_uid"]
    if edges:
        add_page_relationships(
            db, outcome.run_id, [(mapping[a], mapping[b]) for a, b in edges if a in mapping and b in mapping]
        )
    return db, cfg, outcome.run_id, mapping
