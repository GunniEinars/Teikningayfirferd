"""Synthetic GUI acceptance fixture: a native/raster pair joined by real evidence.

The earlier accepted Gate B fixture (:mod:`tests._v2_realistic_fixture`) injected
the native↔raster relationship **after** indexing with a test helper
(``run_pdf_run(..., edges=...)``). Production reconciliation
(:mod:`bim_engine.reconcile`) is a pure function of stored evidence and rebuilds
the graph from scratch, so the normal ``extract -> index -> detect -> visual``
workflow removed that injected edge: ``candidate_pairs()`` became empty, no
dimension comparison ran, and the review wrongly read as complete.

This fixture fixes the *evidence*, not the engine. The native sheet prints a
legitimate, machine-discoverable reference to the raster sheet's drawing number
(a section callout to the counterpart sheet). The raster sheet is named with its
own drawing number so the engine can resolve that reference to its identity. The
relationship is therefore discovered by the production resolver
(``references.extract_markers_and_references`` -> ``reconcile``) and **survives**
re-indexing; nothing is injected.

The plant is unchanged from the accepted fixture: ``GRID A-B`` native ``9400`` vs
raster-only ``9700`` (the discrepancy), and ``GRID B-C`` ``5000`` on both (the
matching control). The native sheet gains a printed callout, so its source bytes
(and SHA-256) differ from the accepted fixture's native sheet; the raster sheet's
*rendered content* is the same, but it is registered under a different file name
and derives its identity from that name. Offline-response bindings are always
regenerated per project (bound to that project's own ``page_uids`` + source
SHA-256 set), so no binding is reused; this is a property of the binding mechanism,
not of the file bytes.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import fitz

from tests._pdf_fixture import callout, run_pdf_run
from tests._pdf_save import save_deterministic
from tests._v2_phase6_fixtures import scanned_from
from tests._v2_realistic_fixture import (
    CONTROL_BAND,
    PLANTED_CONFLICT,
    ident,
    realistic_dimension_pdf,
)

#: The two sheets' drawing numbers (same project/disc/body grammar as the
#: accepted fixture, but a distinct discipline/sheet pair).
NATIVE_NUMBER = ident("60000")
RASTER_NUMBER = ident("60100", discipline="ST")

#: The native sheet's filename carries no identifier (its identity is read from
#: the title block); the raster sheet's filename *is* its drawing number, because a
#: scan has no text layer and its identity can only come from the file name.
NATIVE_FILENAME = "native-a.pdf"
RASTER_FILENAME = f"{RASTER_NUMBER}.pdf"

#: The callout that ties the raster sheet to the native sheet (a real printed
#: reference, not an injected edge). Placed clear of the grid/dimension/title
#: areas so it is not misread as a dimension.
_CALLOUT_X = 250.0
_CALLOUT_Y = 700.0
_CALLOUT_MARKER = "1"
_CALLOUT_GLYPH = "SECT"


def _native_with_counterpart_callout(path: Path) -> Path:
    """The native sheet (9400/5000) plus a printed callout to the raster sheet."""
    realistic_dimension_pdf(
        path, number=NATIVE_NUMBER, ab="9400", bc="5000", cd="3000", detail="2600",
        deterministic=True,
    )
    doc = fitz.open(str(path))
    callout(
        doc[0], RASTER_NUMBER, _CALLOUT_MARKER,
        x=_CALLOUT_X, y=_CALLOUT_Y, glyph=_CALLOUT_GLYPH,
    )
    # PyMuPDF refuses to overwrite the file it was opened from in one step; write
    # a deterministic sibling and replace, so the saved bytes stay reproducible.
    tmp_path = path.with_name(path.name + ".annotated")
    save_deterministic(doc, tmp_path)
    doc.close()
    tmp_path.replace(path)
    return path


def gui_acceptance_pdfs() -> dict:
    """The ``run_pdf_run`` PDF mapping (native + raster-only counterpart)."""
    return {
        NATIVE_FILENAME: _native_with_counterpart_callout,
        RASTER_FILENAME: lambda p: scanned_from(
            lambda q: realistic_dimension_pdf(
                q, number=RASTER_NUMBER, ab="9700", bc="5000", cd="3000",
                detail="2600", deterministic=True,
            ),
            p, deterministic=True,
        ),
    }


@dataclass
class GuiAcceptanceProject:
    db: object
    config: object
    run_id: str
    mapping: dict

    @property
    def native_page_uid(self) -> str:
        return self.mapping[NATIVE_FILENAME]

    @property
    def raster_page_uid(self) -> str:
        return self.mapping[RASTER_FILENAME]


def project_gui_acceptance(tmp_path: Path) -> GuiAcceptanceProject:
    """Build the fixture through the production extract+index path (no injection).

    ``edges`` is deliberately omitted: the native/raster relationship must be
    discovered by the production resolver from the printed callout, so the graph
    survives the next ``index``/``reconcile`` exactly as a real run does.
    """
    root = tmp_path / "gui_acceptance"
    root.mkdir(parents=True, exist_ok=True)
    db, cfg, run_id, mapping = run_pdf_run(root, gui_acceptance_pdfs())
    return GuiAcceptanceProject(db=db, config=cfg, run_id=run_id, mapping=mapping)


__all__ = [
    "NATIVE_NUMBER",
    "RASTER_NUMBER",
    "NATIVE_FILENAME",
    "RASTER_FILENAME",
    "PLANTED_CONFLICT",
    "CONTROL_BAND",
    "GuiAcceptanceProject",
    "gui_acceptance_pdfs",
    "project_gui_acceptance",
]
