"""Synthetic native PDF fixtures for Stage 2 native generalisation.

Every drawing is built at test time in a temporary directory. No real client
drawing, project metadata or production database is used. Ground truth lives in
``test_native_generalization.py`` and is hand-authored independently of the
implementation.

The fixtures deliberately cover:

* the existing SLN21/Tekla title block;
* English and Icelandic alternate layouts;
* an unlabeled structured right-side block;
* A3 portrait, A2 landscape, A1 landscape and A0 landscape page sizes;
* short identifiers (``A-101``, ``S-201``, ``S-202``);
* a long identifier (``PRJ-2026-STR-DWG-1042``);
* 90/180/270-degree native text;
* a missing project title;
* competing candidates;
* an unrelated detail reference;
* two visually similar but distinct identifiers;
* a clean drawing.
"""

from __future__ import annotations

import os
from pathlib import Path

import fitz

from tests._pdf_save import save_deterministic

_WINDIR = Path(os.environ.get("WINDIR", r"C:\Windows"))
_ARIAL = _WINDIR / "Fonts" / "arial.ttf"


def _new_page(doc: "fitz.Document", width: float, height: float) -> "fitz.Page":
    page = doc.new_page(width=width, height=height)
    if _ARIAL.exists():
        page.insert_font(fontname="F0", fontfile=str(_ARIAL))
    return page


def _font_name() -> str:
    return "F0" if _ARIAL.exists() else "helv"


def _text(
    page: "fitz.Page",
    x: float,
    y: float,
    text: str,
    *,
    size: float = 10.0,
    rotate: int = 0,
) -> None:
    if not text:
        return
    page.insert_text(
        (x, y),
        text,
        fontsize=size,
        rotate=rotate,
        fontname=_font_name(),
    )


def _titleblock(
    page: "fitz.Page",
    x: float,
    y: float,
    rows,
    *,
    label_size: float = 8.0,
    value_size: float = 11.0,
    row_gap: float = 30.0,
    value_gap: float = 14.0,
) -> None:
    for label, value in rows:
        _text(page, x, y, label, size=label_size)
        _text(page, x, y + value_gap, value, size=value_size)
        y += row_gap


def _save(doc: "fitz.Document", path: Path) -> Path:
    save_deterministic(doc, path)
    doc.close()
    return path


# ---------------------------------------------------------------------------
# Individual drawings
# ---------------------------------------------------------------------------


def build_tekla_sln21(path: Path) -> Path:
    doc = fitz.open()
    page = _new_page(doc, 2384.0, 1684.0)
    _titleblock(
        page,
        2040.0,
        1180.0,
        [
            ("Verkefni:", "DEMO SYNTHETIC"),
            ("Verknúmer:", "77031"),
            ("Fyrirtæki:", "SYNTHETIC ENGINEERING"),
            ("Fagsvið/AD:", "90200"),
            ("Landnúmer:", "123456"),
            ("Staðgreinir:", "A-41"),
            ("Mælikvarði@A1:", "1:50"),
            ("Tegund teikningar:", "Burðarvirki"),
            ("Nr. teikningar:", "77031-TC-902-20000-1-00-A41"),
            ("Útgáfa:", "T01"),
        ],
    )
    return _save(doc, path)


def build_english_a0(path: Path) -> Path:
    doc = fitz.open()
    page = _new_page(doc, 3370.0, 2384.0)
    _titleblock(
        page,
        3030.0,
        1900.0,
        [
            ("Project", "SYNTHETIC A0"),
            ("Drawing No.", "PRJ-2026-STR-DWG-1042"),
            ("Revision", "C"),
            ("Scale", "1:100"),
            ("Title", "GENERAL ARRANGEMENT"),
        ],
    )
    return _save(doc, path)


def build_icelandic_alt_a2(path: Path) -> Path:
    doc = fitz.open()
    page = _new_page(doc, 1684.0, 1191.0)
    _titleblock(
        page,
        1360.0,
        760.0,
        [
            ("Heiti", "GRUNNMYND"),
            ("Teikninganúmer", "S-201"),
            ("Kvarði", "1:50"),
            ("Dagsetning", "2026-10-22"),
            ("Útgáfa", "B"),
        ],
    )
    return _save(doc, path)


def build_unlabeled_a1(path: Path) -> Path:
    doc = fitz.open()
    page = _new_page(doc, 2384.0, 1684.0)
    x = 2050.0
    y = 1450.0
    for value, size in (
        ("PRJ-2026-STR-DWG-1043", 12.0),
        ("BURDARHONNUN", 10.0),
        ("1:100", 9.0),
        ("2026-10-22", 9.0),
        ("REV C", 9.0),
    ):
        _text(page, x, y, value, size=size)
        y += 24.0
    return _save(doc, path)


def build_a3_portrait_short(path: Path) -> Path:
    doc = fitz.open()
    page = _new_page(doc, 842.0, 1191.0)
    _titleblock(
        page,
        540.0,
        820.0,
        [
            ("Drawing No.", "A-101"),
            ("Revision", "A"),
            ("Scale", "1:100"),
        ],
    )
    return _save(doc, path)


def build_a2_landscape_short(path: Path) -> Path:
    doc = fitz.open()
    page = _new_page(doc, 1684.0, 1191.0)
    _titleblock(
        page,
        1380.0,
        780.0,
        [
            ("DWG No.", "S-202"),
            ("Rev.", "2"),
            ("Scale", "1:200"),
        ],
    )
    return _save(doc, path)


def build_short_a101(path: Path) -> Path:
    doc = fitz.open()
    page = _new_page(doc, 2384.0, 1684.0)
    _titleblock(
        page,
        2040.0,
        1200.0,
        [
            ("Project", "SHORT ID"),
            ("Drawing No.", "A-101"),
            ("Revision", "C"),
            ("Scale", "1:50"),
        ],
    )
    return _save(doc, path)


def build_short_s201(path: Path) -> Path:
    doc = fitz.open()
    page = _new_page(doc, 2384.0, 1684.0)
    _titleblock(
        page,
        2040.0,
        1200.0,
        [
            ("Project", "SHORT ID 2"),
            ("Drawing No.", "S-201"),
            ("Revision", "D"),
            ("Scale", "1:100"),
        ],
    )
    return _save(doc, path)


def build_long_prj(path: Path) -> Path:
    doc = fitz.open()
    page = _new_page(doc, 3370.0, 2384.0)
    _titleblock(
        page,
        3030.0,
        1900.0,
        [
            ("Project", "LONG ID"),
            ("Drawing Number", "PRJ-2026-STR-DWG-1042"),
            ("Revision", "E"),
            ("Scale", "1:100"),
        ],
    )
    return _save(doc, path)


def build_rotated(path: Path) -> Path:
    doc = fitz.open()
    page = _new_page(doc, 2384.0, 1684.0)
    # 90-degree fields: text reads upward, value to the right.
    _text(page, 2100.0, 1450.0, "TEIKNINGANUMER", size=8.0, rotate=90)
    _text(page, 2120.0, 1450.0, "S-203", size=11.0, rotate=90)
    _text(page, 2100.0, 1250.0, "KVARDI", size=8.0, rotate=90)
    _text(page, 2120.0, 1250.0, "1:100", size=11.0, rotate=90)
    _text(page, 2100.0, 1050.0, "UTGAFA", size=8.0, rotate=90)
    _text(page, 2120.0, 1050.0, "F", size=11.0, rotate=90)
    # 180-degree title.
    _text(page, 1800.0, 1000.0, "HEITI", size=8.0, rotate=180)
    _text(page, 1800.0, 980.0, "BURDARHONNUN", size=11.0, rotate=180)
    # 270-degree date: text reads downward, value to the left.
    _text(page, 1720.0, 1200.0, "DAGS", size=8.0, rotate=270)
    _text(page, 1680.0, 1200.0, "2026-10-22", size=11.0, rotate=270)
    return _save(doc, path)


def build_missing_project(path: Path) -> Path:
    doc = fitz.open()
    page = _new_page(doc, 2384.0, 1684.0)
    _titleblock(
        page,
        2040.0,
        1200.0,
        [
            ("Drawing No.", "A-102"),
            ("Revision", "G"),
            ("Scale", "1:100"),
        ],
    )
    return _save(doc, path)


def build_multiple_candidates(path: Path) -> Path:
    doc = fitz.open()
    page = _new_page(doc, 2384.0, 1684.0)
    _titleblock(
        page,
        2040.0,
        1200.0,
        [
            ("Drawing No.", "A-101"),
            ("Reference", "S-201"),
            ("Scale", "1:50"),
            ("Revision", "H"),
        ],
    )
    return _save(doc, path)


def build_detail_reference(path: Path) -> Path:
    doc = fitz.open()
    page = _new_page(doc, 2384.0, 1684.0)
    _titleblock(
        page,
        2040.0,
        1200.0,
        [
            ("Drawing No.", "S-204"),
            ("Revision", "J"),
            ("Scale", "1:100"),
        ],
    )
    _text(page, 600.0, 600.0, "DETAIL", size=14.0)
    _text(page, 600.0, 630.0, "A-999", size=10.0)
    return _save(doc, path)


def build_similar_a101(path: Path) -> Path:
    doc = fitz.open()
    page = _new_page(doc, 2384.0, 1684.0)
    _titleblock(
        page,
        2040.0,
        1200.0,
        [("Drawing No.", "A-101"), ("Revision", "K"), ("Scale", "1:100")],
    )
    return _save(doc, path)


def build_similar_a102(path: Path) -> Path:
    doc = fitz.open()
    page = _new_page(doc, 2384.0, 1684.0)
    _titleblock(
        page,
        2040.0,
        1200.0,
        [("Drawing No.", "A-102"), ("Revision", "K"), ("Scale", "1:100")],
    )
    return _save(doc, path)


def build_clean(path: Path) -> Path:
    doc = fitz.open()
    page = _new_page(doc, 2384.0, 1684.0)
    _titleblock(
        page,
        2040.0,
        1200.0,
        [("Drawing No.", "A-103"), ("Revision", "L"), ("Scale", "1:50")],
    )
    return _save(doc, path)


BUILDERS = {
    "tekla_sln21_a1": build_tekla_sln21,
    "english_a0": build_english_a0,
    "icelandic_alt_a2": build_icelandic_alt_a2,
    "unlabeled_a1": build_unlabeled_a1,
    "a3_portrait_short": build_a3_portrait_short,
    "a2_landscape_short": build_a2_landscape_short,
    "short_a101": build_short_a101,
    "short_s201": build_short_s201,
    "long_prj": build_long_prj,
    "rotated": build_rotated,
    "missing_project": build_missing_project,
    "multiple_candidates": build_multiple_candidates,
    "detail_reference": build_detail_reference,
    "similar_a101": build_similar_a101,
    "similar_a102": build_similar_a102,
    "clean": build_clean,
}


def build_case(name: str, path: Path) -> Path:
    try:
        builder = BUILDERS[name]
    except KeyError as exc:  # pragma: no cover - test-time misuse
        raise KeyError(f"unknown Stage 2 fixture: {name}") from exc
    path.parent.mkdir(parents=True, exist_ok=True)
    return builder(path)


__all__ = ["BUILDERS", "build_case"]
