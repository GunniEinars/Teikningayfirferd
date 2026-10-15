"""Deterministic PDF saving for the synthetic qualification fixtures.

PyMuPDF's ``Document.save`` writes a **random** document identifier into the PDF
trailer ``/ID`` by default. Two generations of the *same* synthetic drawing then
produce different bytes, different SHA-256 values and a different collection
content fingerprint — which makes a content-bound live qualification impossible
(the authorization fingerprint cannot be reproduced). This was Gate-0 finding
G0-3.

``no_new_id=True`` suppresses that random trailer ``/ID`` (the ``/ID`` entry is
*optional* per the PDF specification), so the saved bytes are identical across
separate processes while the page content, rendering and text extraction are
unchanged. It does not rewrite or corrupt any document identifier; it asks
PyMuPDF itself not to generate one.

This is the single sanctioned save path for the qualification fixtures
(``tests/_pdf_fixture.py``, ``tests/_v2_phase6_fixtures.py``, ``tests/_pdfgen.py``).
"""

from __future__ import annotations

from typing import Any


def save_deterministic(doc: Any, path: Any) -> None:
    """Save a PyMuPDF document byte-reproducibly (no random trailer ``/ID``)."""
    doc.save(str(path), no_new_id=True)


def generate_reproducible_pdf_bytes(builder: Any) -> bytes:
    """Build a synthetic PDF via ``builder(path)`` and return its exact bytes.

    Used by the fixture-determinism regression to compare the bytes produced by
    genuinely separate processes (not merely two calls in one process).
    """
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory(prefix="pdf-determinism-") as tmp:
        path = Path(tmp) / "sheet.pdf"
        builder(path)
        return path.read_bytes()


__all__ = ["save_deterministic", "generate_reproducible_pdf_bytes"]
