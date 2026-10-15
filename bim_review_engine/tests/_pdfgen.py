"""Synthetic PDF generators for deterministic, offline testing."""

from __future__ import annotations

import fitz

from tests._pdf_save import save_deterministic


def make_pdf(path, pages, *, deterministic: bool = False):
    """Create a PDF with the given page specs.

    Each spec may contain: width, height, text, fontsize, x, y, rotation, cropbox.
    """
    doc = fitz.open()
    for spec in pages:
        page = doc.new_page(
            width=float(spec.get("width", 595)), height=float(spec.get("height", 842))
        )
        text = spec.get("text")
        if text:
            page.insert_text(
                (float(spec.get("x", 30)), float(spec.get("y", 50))),
                text,
                fontsize=float(spec.get("fontsize", 12)),
            )
        if spec.get("rotation"):
            page.set_rotation(int(spec["rotation"]))
        if spec.get("cropbox"):
            page.set_cropbox(fitz.Rect(*spec["cropbox"]))
    if deterministic:
        save_deterministic(doc, path)
    else:
        doc.save(str(path))
    doc.close()
    return path


def make_encrypted_pdf(path, text: str = "secret content") -> None:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((30, 50), text, fontsize=12)
    doc.save(
        str(path),
        encryption=fitz.PDF_ENCRYPT_AES_256,
        owner_pw="owner",
        user_pw="user",
    )
    doc.close()


def make_corrupt_pdf(path) -> None:
    path.write_bytes(b"%PDF-1.4\nthis is not a real pdf body\n")


def marker_text(index: int = 0) -> str:
    return (
        f"SHEET {index} 77031-TC-902-20000-1-10-A4{index} "
        "GRUNNMYND scale 1:50 mótlína"
    )
