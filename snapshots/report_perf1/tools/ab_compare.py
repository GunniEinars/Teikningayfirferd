"""Deterministic before/after equivalence proof for the report fast path.

Builds the same report twice with the production renderer: once with the
pre-optimization ``Font.text_length`` measurement and once with the cached
glyph-advance measurement. It then compares page count, whole-file bytes, page
text, text layout (span positions/styles), every placed image's pixels/rect,
the full drawing primitive set (markers, widths, dashes, opacity, items),
rendered page pixels and the output size.

This is qualification tooling; the database is opened read-only and no
production/installed data is used.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
from pathlib import Path

import fitz
from PIL import Image

from bim_engine import report_pdf
from bim_engine.storage import Database


def _legacy_width(self, text: str, size: float, bold: bool = False) -> float:
    raw = "" if text is None else str(text)
    font = self.bold if bold else self.reg
    measured = raw if self._needs_unicode_text(raw, bold) else self.sanitize(raw)
    return float(font.text_length(measured, fontsize=size))


_FAST_WIDTH = report_pdf.Fonts.width


def _build(db_path: Path, run_id: str, out: Path, *, kind: str, template: str,
           generated_at: str) -> tuple[Path, report_pdf.ReportResult]:
    db = Database.open_readonly(db_path)
    try:
        options = report_pdf.ReportOptions(
            scope="all",
            report_kind=kind,
            template=template,
            include_history=True,
            generated_at=generated_at,
        )
        result = report_pdf.build_review_report_pdf(
            db, run_id, options=options, output_path=out
        )
        return out, result
    finally:
        db.close()


def _pixel_hash(image_bytes: bytes) -> str:
    with Image.open(io.BytesIO(image_bytes)) as image:
        return hashlib.sha256(image.convert("RGB").tobytes()).hexdigest()


def _json_safe(value):
    """Normalise PyMuPDF tuples, Rects and Points into JSON-safe values."""
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, float):
        return round(value, 6)
    if isinstance(value, fitz.Rect):
        return [round(value.x0, 6), round(value.y0, 6),
                round(value.x1, 6), round(value.y1, 6)]
    if isinstance(value, fitz.IRect):
        return [value.x0, value.y0, value.x1, value.y1]
    if isinstance(value, fitz.Point):
        return [round(value.x, 6), round(value.y, 6)]
    # Other tuples/lists were handled above; any remaining object is kept as
    # its repr so a comparison can never silently pass on an unnormalised type.
    return repr(value)


def _stable_hash(value) -> str:
    encoded = json.dumps(
        _json_safe(value), sort_keys=True, ensure_ascii=False, separators=(",", ":")
    )
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


_PDF_DOCUMENT_ID = re.compile(rb"/ID\[<[0-9A-Fa-f]+><[0-9A-Fa-f]+>\]")


def _file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _normalized_file_hash(path: Path) -> str:
    """Hash all bytes except the random PDF trailer document ID.

    PyMuPDF writes a new random ``/ID[<...><...>]`` for each document, so two
    otherwise identical renders never share raw bytes. The document ID has no
    layout or content meaning; everything else is compared byte-for-byte.
    """
    data = _PDF_DOCUMENT_ID.sub(
        b"/ID[<" + b"0" * 32 + b"><" + b"0" * 32 + b">]", path.read_bytes()
    )
    return hashlib.sha256(data).hexdigest()


def _snapshot(path: Path) -> dict:
    doc = fitz.open(str(path))
    try:
        pages = []
        for page in doc:
            # Text layout includes every span bbox/origin/font/size/colour, so a
            # width regression that moves centred or right-aligned text is
            # detected even when the plain text is unchanged.
            text_layout_hash = _stable_hash(page.get_text("dict"))
            # The full drawing record includes width, dashes, caps, joins,
            # opacity, even/odd fill, closePath and the item geometry.
            drawing_records = page.get_drawings()
            drawings_hash = _stable_hash(drawing_records)
            # Render the page itself at a fixed resolution. This is stronger
            # than hashing only embedded image bytes.
            pixmap = page.get_pixmap(dpi=120, alpha=False)
            rendered_hash = hashlib.sha256(pixmap.samples).hexdigest()
            images = []
            for image in page.get_images(full=True):
                xref = image[0]
                info = doc.extract_image(xref)
                rects = sorted(
                    tuple(round(v, 3) for v in rect)
                    for rect in page.get_image_rects(xref)
                )
                images.append(
                    {
                        "width": info["width"],
                        "height": info["height"],
                        "pixels": _pixel_hash(info["image"]),
                        "rects": rects,
                    }
                )
            drawings = sorted(
                (
                    {
                        "type": item["type"],
                        "rect": tuple(round(v, 3) for v in item["rect"]),
                        "color": item.get("color"),
                        "fill": item.get("fill"),
                    }
                    for item in page.get_drawings()
                ),
                key=lambda item: (item["type"], item["rect"]),
            )
            pages.append(
                {
                    "text": page.get_text(),
                    "text_layout_hash": text_layout_hash,
                    "images": sorted(images, key=lambda i: (i["pixels"], i["rects"])),
                    "drawings": drawings,
                    "drawings_hash": drawings_hash,
                    "rendered_hash": rendered_hash,
                    "render_size": [pixmap.width, pixmap.height],
                }
            )
        return {"page_count": doc.page_count, "pages": pages}
    finally:
        doc.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--json-out", required=True)
    ap.add_argument("--generated-at", default="2026-11-05T00:00:00+00:00")
    args = ap.parse_args()

    db_path = Path(args.db).resolve()
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    cases = []
    for kind in ("management", "detailed"):
        for template in ("default", "verkis"):
            stem = f"{kind}-{template}"
            report_pdf.Fonts.width = _legacy_width
            before, rb = _build(
                db_path, args.run_id, out_dir / f"{stem}-before.pdf",
                kind=kind, template=template, generated_at=args.generated_at,
            )
            report_pdf.Fonts.width = _FAST_WIDTH
            after, ra = _build(
                db_path, args.run_id, out_dir / f"{stem}-after.pdf",
                kind=kind, template=template, generated_at=args.generated_at,
            )
            a, b = _snapshot(before), _snapshot(after)
            cases.append(
                {
                    "case": stem,
                    "pages": [a["page_count"], b["page_count"]],
                    "bytes": [rb.size_bytes, ra.size_bytes],
                    "file_sha256": [_file_hash(before), _file_hash(after)],
                    "bytes_identical": _file_hash(before) == _file_hash(after),
                    "normalized_file_sha256": [
                        _normalized_file_hash(before),
                        _normalized_file_hash(after),
                    ],
                    "bytes_identical_except_document_id": (
                        _normalized_file_hash(before) == _normalized_file_hash(after)
                    ),
                    "page_text_identical": [p["text"] for p in a["pages"]]
                    == [p["text"] for p in b["pages"]],
                    "text_layout_identical": [
                        p["text_layout_hash"] for p in a["pages"]
                    ]
                    == [p["text_layout_hash"] for p in b["pages"]],
                    "placed_images_identical": [p["images"] for p in a["pages"]]
                    == [p["images"] for p in b["pages"]],
                    "drawings_and_markers_identical": [
                        p["drawings"] for p in a["pages"]
                    ]
                    == [p["drawings"] for p in b["pages"]],
                    "drawings_full_identical": [
                        p["drawings_hash"] for p in a["pages"]
                    ]
                    == [p["drawings_hash"] for p in b["pages"]],
                    "rendered_pixels_identical": [
                        (p["rendered_hash"], p["render_size"]) for p in a["pages"]
                    ]
                    == [
                        (p["rendered_hash"], p["render_size"]) for p in b["pages"]
                    ],
                    "rendered_dpi": 120,
                    "evidence_images": [rb.evidence_images, ra.evidence_images],
                    "evidence_unavailable": [
                        rb.evidence_unavailable,
                        ra.evidence_unavailable,
                    ],
                    "buckets": [rb.buckets, ra.buckets],
                }
            )
    payload = {
        "schema_version": "2.0.0",
        "generated_at": args.generated_at,
        "cases": cases,
    }
    text = json.dumps(payload, indent=2)
    print(text)
    Path(args.json_out).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
