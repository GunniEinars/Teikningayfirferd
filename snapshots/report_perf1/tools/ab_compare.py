"""Deterministic before/after equivalence proof for the report fast path.

Builds the same report twice with the production renderer: once with the
pre-optimization ``Font.text_length`` measurement and once with the cached
glyph-advance measurement. It then compares page count, page text, every placed
image's pixels/rect, every drawing primitive (markers) and the output size.

This is qualification tooling; the database is opened read-only and no
production/installed data is used.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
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


def _snapshot(path: Path) -> dict:
    doc = fitz.open(str(path))
    try:
        pages = []
        for page in doc:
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
                    "images": sorted(images, key=lambda i: (i["pixels"], i["rects"])),
                    "drawings": drawings,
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
                    "page_text_identical": [p["text"] for p in a["pages"]]
                    == [p["text"] for p in b["pages"]],
                    "placed_images_identical": [p["images"] for p in a["pages"]]
                    == [p["images"] for p in b["pages"]],
                    "drawings_and_markers_identical": [
                        p["drawings"] for p in a["pages"]
                    ]
                    == [p["drawings"] for p in b["pages"]],
                    "evidence_images": [rb.evidence_images, ra.evidence_images],
                    "evidence_unavailable": [
                        rb.evidence_unavailable,
                        ra.evidence_unavailable,
                    ],
                    "buckets": [rb.buckets, ra.buckets],
                }
            )
    payload = {"generated_at": args.generated_at, "cases": cases}
    text = json.dumps(payload, indent=2)
    print(text)
    Path(args.json_out).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
