"""Realistic, byte-deterministic synthetic engineering drawing pair.

The Phase 9 corrective fixture (:mod:`tests._v2_corrective_fixture`) planted the
right *numbers* but drew no engineering geometry: the dimension values were
isolated text with no drawn grid lines, no dimension lines, no extension lines and
no grid-axis bubbles anywhere near them. A localized crop around a value therefore
contained only the number. DeepSeek correctly refused to invent an
``element_identifier`` and the E-1 adapter correctly failed closed — 0/2 element
bindings (see the targeted live qualification at revision ``e663f5c``).

This module draws a *visually coherent* plan fragment so the measured value is
genuinely connected to the grid span it measures:

* drawn grid lines (vertical letter axes, horizontal digit axes);
* grid-axis bubbles with their letters/numerals placed near the grid dimension
  row so a bounded crop can contain them;
* a horizontal grid dimension line per span with extension lines, arrowheads and
  the measurement value printed in the middle;
* a default-unit note (so the drawing set declares ``mm``);
* nearby *unrelated* numeric labels (an unrelated ``GRID C-D`` band, a local detail
  measurement, a bare section marker) that must never be misbound;
* a native-readable reference sheet (``native-a.pdf``) and a raster-only
  corresponding sheet (``scan-b.pdf`` — rendered to pixels, no text layer).

The planted discrepancy is ``GRID A-B`` native ``9400`` vs raster-only ``9700``;
``GRID B-C`` is the matching control (``5000`` on both). Ground truth is defined
here, **before any analysis runs**, and is never passed to the model request, the
validator or the adapter.

Every produced byte sequence is deterministic (``save_deterministic``), so the
collection content fingerprint is reproducible across processes.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import fitz

from tests._pdf_fixture import DEFAULT_UNIT_TEXT, run_pdf_run
from tests._pdf_save import save_deterministic
from tests._v2_phase6_fixtures import scanned_from

# --- page geometry (PDF points) -------------------------------------------
W, H = 1191.0, 842.0
BUBBLE_Y = 99.0
GRID_TOP = 170.0
GRID_BOTTOM = 640.0
DIM_Y = 200.0           # the grid dimension line row
DIM_VALUE_Y = 191.0     # baseline of the printed measurement

#: Vertical letter axes (x) — each defines a vertical grid line.
AXIS_LETTERS = (("A", 176.0), ("B", 416.0), ("C", 656.0), ("D", 896.0))
#: Horizontal digit axes (y).
AXIS_DIGITS = (("1", 165.0), ("2", 365.0))

PID = "90071"

#: The planted ground truth, declared before any analysis. It is *not* fed to the
#: model, the request context or the adapter.
PLANTED_CONFLICT = {
    "element": "GRID A-B",
    "native_value": "9400",
    "raster_value": "9700",
    "native_page": "native-a.pdf",
    "raster_page": "scan-b.pdf",
    "direction": "horizontal",
}
CONTROL_BAND = {
    "element": "GRID B-C",
    "native_value": "5000",
    "raster_value": "5000",
}
#: Nearby values that must never be bound to GRID A-B: an unrelated span band and
#: a local detail measurement (no grid span) plus a bare section-marker glyph.
UNRELATED_VALUES = {
    "unrelated_span": ("GRID C-D", "3000"),
    "local_detail": ("(no grid span)", "2600"),
    "section_marker": ("(marker)", "1"),
}


def ident(sheet: str, *, discipline: str = "AR", rev: str = "A41") -> str:
    return f"{PID}-{discipline}-902-{sheet}-1-00-{rev}"


def _insert(page, x: float, baseline: float, text: str, size: float) -> None:
    page.insert_text((float(x), float(baseline)), text, fontsize=float(size))


def _arrowhead(page, x: float, y: float, direction: float) -> None:
    """A small filled-V arrowhead at ``(x, y)`` pointing along ``direction``."""
    tip = fitz.Point(x, y)
    a = fitz.Point(x - direction * 10.0, y - 4.0)
    b = fitz.Point(x - direction * 10.0, y + 4.0)
    page.draw_line(tip, a, color=(0, 0, 0), width=0.6)
    page.draw_line(tip, b, color=(0, 0, 0), width=0.6)


def _dimension_line(page, x0: float, x1: float, value: str) -> None:
    """A horizontal dimension line (extension lines + arrowheads + value)."""
    for x in (x0, x1):
        page.draw_line(fitz.Point(x, 150.0), fitz.Point(x, DIM_Y + 14.0),
                       color=(0.25, 0.25, 0.25), width=0.5)
    page.draw_line(fitz.Point(x0, DIM_Y), fitz.Point(x1, DIM_Y),
                   color=(0, 0, 0), width=0.7)
    _arrowhead(page, x0, DIM_Y, -1.0)
    _arrowhead(page, x1, DIM_Y, 1.0)
    mid = (x0 + x1) / 2.0
    _insert(page, mid - 7.0 * len(value), DIM_VALUE_Y, value, 12.0)


def realistic_dimension_pdf(
    path: Path,
    *,
    number: str,
    ab: str,
    bc: str,
    cd: str = "3000",
    detail: str = "2600",
    deterministic: bool = True,
) -> Path:
    """Write one realistic synthetic plan fragment with drawn grid geometry."""
    doc = fitz.open()
    page = doc.new_page(width=float(W), height=float(H))
    page.draw_rect(fitz.Rect(40, 40, W - 40, H - 40), color=(0, 0, 0), width=0.7)

    # The drawing set's declared default length unit (enables a bare "9400" = mm).
    _insert(page, 60.0, 470.0, DEFAULT_UNIT_TEXT, 9.0)

    # Drawn vertical grid lines with their letter bubbles at the top border.
    for label, x in AXIS_LETTERS:
        page.draw_line(fitz.Point(x, GRID_TOP), fitz.Point(x, GRID_BOTTOM),
                       color=(0, 0, 0), width=0.6)
        page.draw_circle(fitz.Point(x, BUBBLE_Y), 11.0, color=(0, 0, 0), width=0.6)
        _insert(page, x - 4.0, BUBBLE_Y + 4.0, label, 11.0)
    # Drawn horizontal grid lines with their numeral bubbles at the left border.
    for label, y in AXIS_DIGITS:
        page.draw_line(fitz.Point(90.0, y), fitz.Point(940.0, y),
                       color=(0, 0, 0), width=0.6)
        page.draw_circle(fitz.Point(58.0, y), 11.0, color=(0, 0, 0), width=0.6)
        _insert(page, 55.0, y + 4.0, label, 11.0)

    # Grid-span dimension lines, one per span, printed inside the bubbles' row.
    _dimension_line(page, 176.0, 416.0, ab)   # GRID A-B  (the planted span)
    _dimension_line(page, 416.0, 656.0, bc)   # GRID B-C  (the control band)
    _dimension_line(page, 656.0, 896.0, cd)   # GRID C-D  (unrelated, equal)

    # A local detail measurement with no grid span (must never be bound to a grid).
    page.draw_line(fitz.Point(980.0, 300.0), fitz.Point(1080.0, 300.0),
                   color=(0, 0, 0), width=0.6)
    _arrowhead(page, 980.0, 300.0, -1.0)
    _arrowhead(page, 1080.0, 300.0, 1.0)
    _insert(page, 1023.0, 294.0, detail, 11.0)

    # A bare section-marker glyph (a single digit; never a dimension).
    _insert(page, 150.0, 240.0, "1", 10.0)

    # Title block (bottom-right; never read as a dimension).
    tx, ty = 900.0, 600.0
    _insert(page, tx, ty, "Nr. teikningar:", 8.0)
    _insert(page, tx, ty + 14.0, number, 12.0)
    _insert(page, tx, ty + 34.0, "Tegund teikningar:", 8.0)
    _insert(page, tx, ty + 48.0, "Grunnteikning", 12.0)
    _insert(page, tx + 200.0, ty + 34.0, "Mailikvardi@A1:", 8.0)
    _insert(page, tx + 200.0, ty + 48.0, "1:50", 12.0)

    if deterministic:
        save_deterministic(doc, path)
    else:
        doc.save(str(path))
    doc.close()
    return path


@dataclass
class RealisticProject:
    db: object
    config: object
    run_id: str
    mapping: dict
    native_page_uid: str
    raster_page_uid: str

    @property
    def related_pairs(self):
        return {frozenset((self.native_page_uid, self.raster_page_uid))}


def project_realistic_conflict(tmp_path: Path) -> RealisticProject:
    """The native (9400) vs raster-only (9700) GRID A-B discrepancy pair."""
    native = ident("60000")
    raster = ident("60100", discipline="ST")
    pdfs = {
        "native-a.pdf": lambda p: realistic_dimension_pdf(
            p, number=native, ab="9400", bc="5000", cd="3000", detail="2600",
            deterministic=True,
        ),
        "scan-b.pdf": lambda p: scanned_from(
            lambda q: realistic_dimension_pdf(
                q, number=raster, ab="9700", bc="5000", cd="3000", detail="2600",
                deterministic=True,
            ),
            p, deterministic=True,
        ),
    }
    root = tmp_path / "realistic_conflict"
    root.mkdir(parents=True, exist_ok=True)
    db, cfg, run_id, mapping = run_pdf_run(
        root, pdfs, edges=(("native-a.pdf", "scan-b.pdf"),)
    )
    return RealisticProject(
        db=db, config=cfg, run_id=run_id, mapping=mapping,
        native_page_uid=mapping["native-a.pdf"],
        raster_page_uid=mapping["scan-b.pdf"],
    )


def raster_native_text(project: RealisticProject) -> str:
    """The native text of the raster-only sheet (expected: empty)."""
    rows = project.db.conn.execute(
        "SELECT text FROM text_spans WHERE page_uid = ?",
        (project.raster_page_uid,),
    ).fetchall()
    return " ".join((r["text"] or "") for r in rows)


__all__ = [
    "W",
    "H",
    "BUBBLE_Y",
    "DIM_Y",
    "DIM_VALUE_Y",
    "AXIS_LETTERS",
    "AXIS_DIGITS",
    "PLANTED_CONFLICT",
    "CONTROL_BAND",
    "UNRELATED_VALUES",
    "ident",
    "realistic_dimension_pdf",
    "RealisticProject",
    "project_realistic_conflict",
    "raster_native_text",
]
