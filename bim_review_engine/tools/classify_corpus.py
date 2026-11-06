#!/usr/bin/env python3
"""Classify an acquired real-world drawing corpus from actual PDF structure.

This tool is development/qualification tooling. It does not change analysis
logic. For every set it records page sizes, rotation, native text, image
coverage and vector-path counts, then renders the bottom-right title-block area
of the first page and runs the pinned local OCR engine on that crop. The OCR
text is evidence for apparent age, title-block structure and drawing-number
conventions; it is not used to make an engineering claim.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ENGINE_ROOT = Path(__file__).resolve().parents[1]
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

import fitz
import numpy as np
from PIL import Image

from bim_engine.ocr_engine import OcrEngine, OcrEngineConfig, OcrImage, OcrRequest

DATE_RE = re.compile(r"\b([0-3]?\d[./-][0-1]?\d[./-](?:19|20)?\d{2})\b")
SCALE_RE = re.compile(r"\b1\s*:\s*(\d{1,5})\b")


def page_stats(pdf: Path) -> dict:
    with fitz.open(pdf) as doc:
        pages = []
        for page in doc:
            rect = page.rect
            text = page.get_text("text")
            infos = page.get_image_info()
            image_area = sum(
                max(0.0, info["bbox"][2] - info["bbox"][0])
                * max(0.0, info["bbox"][3] - info["bbox"][1])
                for info in infos
            )
            pages.append(
                {
                    "page_index": page.number,
                    "width_pt": round(rect.width, 1),
                    "height_pt": round(rect.height, 1),
                    "rotation": page.rotation,
                    "text_chars": len(text.strip()),
                    "images": len(page.get_images(full=True)),
                    "image_area_fraction": round(
                        image_area / max(rect.width * rect.height, 1.0), 3
                    ),
                    "vector_paths": len(page.get_drawings()),
                }
            )
        meta = doc.metadata or {}
        return {
            "pages": len(doc),
            "bytes": pdf.stat().st_size,
            "pdf_metadata": {
                "producer": meta.get("producer"),
                "creator": meta.get("creator"),
                "creation_date": meta.get("creationDate"),
                "mod_date": meta.get("modDate"),
                "title": meta.get("title"),
            },
            "page_stats": pages,
        }


def aggregate(stats: dict) -> dict:
    pages = stats["page_stats"]
    native = [p for p in pages if p["text_chars"] >= 20]
    raster = [
        p for p in pages if p["image_area_fraction"] >= 0.5 and p["text_chars"] < 20
    ]
    mixed = [
        p for p in pages if p["image_area_fraction"] >= 0.2 and p["text_chars"] >= 20
    ]
    vector = [p for p in pages if p["vector_paths"] >= 20]
    sizes = sorted({(p["width_pt"], p["height_pt"]) for p in pages})
    rotations = sorted({p["rotation"] for p in pages})
    if len(raster) == len(pages):
        representation = "raster_scan"
    elif len(native) == len(pages) and len(raster) == 0:
        representation = "native_vector_or_text"
    elif native and raster:
        representation = "mixed_native_and_raster"
    else:
        representation = "other"
    return {
        "representation": representation,
        "native_text_pages": len(native),
        "raster_pages": len(raster),
        "mixed_pages": len(mixed),
        "pages_with_vector_paths": len(vector),
        "page_sizes_pt": [list(s) for s in sizes],
        "rotations": rotations,
        "text_chars_total": sum(p["text_chars"] for p in pages),
        "vector_paths_total": sum(p["vector_paths"] for p in pages),
    }


def titleblock_crop(pdf: Path, dpi: int = 220) -> tuple[Image.Image, tuple[int, int, int, int]]:
    with fitz.open(pdf) as doc:
        page = doc[0]
        pix = page.get_pixmap(dpi=dpi, colorspace=fitz.csRGB)
        image = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    width, height = image.size
    # The archive's title blocks are predominantly bottom-right. The crop is
    # deliberately generous so a different corner layout still becomes visible
    # evidence in the saved image.
    box = (int(width * 0.55), int(height * 0.68), width, height)
    return image.crop(box), box


def ocr_crop(image: Image.Image, dpi: int) -> dict:
    engine = OcrEngine(OcrEngineConfig(num_threads=4))
    request = OcrRequest(
        image=OcrImage(
            pixels=np.array(image),
            clip=(0.0, 0.0, float(image.width), float(image.height)),
            page_uid="titleblock-crop",
            dpi=dpi,
        ),
        region_id="titleblock-crop",
    )
    try:
        result = engine.recognize(request)
        lines = [
            {
                "text": line.raw_text,
                "confidence": round(float(line.confidence), 4),
                "bbox": [round(v, 1) for v in line.bbox],
            }
            for line in result.lines
        ]
    finally:
        engine.close()
    text = "\n".join(line["text"] for line in lines)
    dates = sorted(set(DATE_RE.findall(text)))
    scales = sorted({f"1:{m}" for m in SCALE_RE.findall(text)})
    return {"text": text, "lines": lines, "dates": dates, "scales": scales}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument("--dpi", type=int, default=220)
    parser.add_argument("--skip-ocr", action="store_true")
    args = parser.parse_args(argv)

    corpus = args.corpus
    out = corpus / "metadata" / "classification.json"
    renders = corpus / "renders" / "titleblocks"
    renders.mkdir(parents=True, exist_ok=True)
    sets = []
    for set_dir in sorted((corpus / "originals").iterdir()):
        if not set_dir.is_dir():
            continue
        pdfs = sorted(set_dir.glob("*.pdf"))
        if not pdfs:
            continue
        all_stats = []
        for pdf in pdfs:
            stats = page_stats(pdf)
            stats["filename"] = pdf.name
            all_stats.append(stats)
        aggregate_row = {
            "pages": sum(s["pages"] for s in all_stats),
            "bytes": sum(s["bytes"] for s in all_stats),
            "files": len(pdfs),
            "native_text_pages": sum(
                1 for s in all_stats for p in s["page_stats"] if p["text_chars"] >= 20
            ),
            "raster_pages": sum(
                1
                for s in all_stats
                for p in s["page_stats"]
                if p["image_area_fraction"] >= 0.5 and p["text_chars"] < 20
            ),
            "mixed_pages": sum(
                1
                for s in all_stats
                for p in s["page_stats"]
                if p["image_area_fraction"] >= 0.2 and p["text_chars"] >= 20
            ),
            "pages_with_vector_paths": sum(
                1 for s in all_stats for p in s["page_stats"] if p["vector_paths"] >= 20
            ),
            "page_sizes_pt": sorted(
                {tuple((p["width_pt"], p["height_pt"])) for s in all_stats for p in s["page_stats"]}
            ),
            "rotations": sorted(
                {p["rotation"] for s in all_stats for p in s["page_stats"]}
            ),
            "text_chars_total": sum(
                p["text_chars"] for s in all_stats for p in s["page_stats"]
            ),
            "vector_paths_total": sum(
                p["vector_paths"] for s in all_stats for p in s["page_stats"]
            ),
        }
        if aggregate_row["raster_pages"] == aggregate_row["pages"]:
            aggregate_row["representation"] = "raster_scan"
        elif (
            aggregate_row["native_text_pages"] == aggregate_row["pages"]
            and aggregate_row["raster_pages"] == 0
        ):
            aggregate_row["representation"] = "native_vector_or_text"
        elif aggregate_row["native_text_pages"] and aggregate_row["raster_pages"]:
            aggregate_row["representation"] = "mixed_native_and_raster"
        else:
            aggregate_row["representation"] = "other"
        crop, box = titleblock_crop(pdfs[0], dpi=args.dpi)
        crop_path = renders / f"{set_dir.name}-tb.png"
        crop.save(crop_path)
        tb = {"crop_path": str(crop_path), "crop_box_px": list(box), "dpi": args.dpi}
        if not args.skip_ocr:
            tb.update(ocr_crop(crop, args.dpi))
        sets.append(
            {
                "set_id": set_dir.name,
                "files": [s["filename"] for s in all_stats],
                "aggregate": aggregate_row,
                "pdfs": all_stats,
                "titleblock_ocr": tb,
            }
        )
        print(f"{set_dir.name}: {aggregate_row['representation']} pages={aggregate_row['pages']} dates={tb.get('dates')} scales={tb.get('scales')}")
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "corpus": str(corpus),
        "sets": sets,
    }
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
