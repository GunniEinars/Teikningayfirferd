"""Stage 3 closure A1/A0 large-page benchmark (real RapidOCR, offline).

One case per process keeps peak RSS attributable to that case:

    .venv-ocr\\Scripts\\python tools\\benchmark_stage3_closure.py \\
        --label A1 --width-pt 2384 --height-pt 1684 --source-dpi 200 \\
        --fixture sparse --out snapshots/phase34-stage3-closure/bench-sparse-A1-200.json

The ``sparse`` fixture has a title block and three short detail marks with a
mostly blank sheet. The ``dense`` fixture is the border + full-width line
fixture used by the earlier Stage 3 benchmark. Both use the production indexing
and OCR path; no network is available to the engine.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import fitz
from PIL import Image, ImageDraw, ImageFont

from bim_engine.config import Config
from bim_engine.indexing import IndexingController
from bim_engine.ocr_integration import build_ocr_runtime
from bim_engine.storage import Database
from tests._pdf_save import save_deterministic
from tests._stage3_fixtures import seed_pdf_run
from tests._stage3_real_fixtures import build_raster_text_pdf

ARIAL = Path(r"C:\Windows\Fonts\arial.ttf")


def peak_rss_mb() -> float:
    import ctypes
    from ctypes import wintypes

    class PMC(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("PageFaultCount", wintypes.DWORD),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    info = PMC()
    info.cb = ctypes.sizeof(info)
    fn = ctypes.windll.psapi.GetProcessMemoryInfo
    fn.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
    fn.restype = wintypes.BOOL
    if fn(ctypes.windll.kernel32.GetCurrentProcess(), ctypes.byref(info), info.cb):
        return round(info.PeakWorkingSetSize / 1048576, 1)
    return 0.0


def build_sparse_raster(path: Path, width_pt: float, height_pt: float, dpi: int) -> Path:
    px_w = int(round(width_pt / 72.0 * dpi))
    px_h = int(round(height_pt / 72.0 * dpi))
    image = Image.new("RGB", (px_w, px_h), "white")
    draw = ImageDraw.Draw(image)
    small = ImageFont.truetype(str(ARIAL), max(10, int(round(11 * dpi / 72.0))))
    big = ImageFont.truetype(str(ARIAL), max(12, int(round(20 * dpi / 72.0))))
    x = int(px_w * 0.86)
    y = int(px_h * 0.88)
    for index, (label, value) in enumerate(
        (("DRAWING NO.", "S-201"), ("REVISION", "C"), ("SCALE", "1:50"))
    ):
        draw.text((x, y + index * 120), label, fill="black", font=small)
        draw.text((x, y + index * 120 + 40), value, fill="black", font=big)
    for index in range(4):
        yy = int(px_h * 0.25) + index * 70
        draw.line([int(px_w * 0.10), yy, int(px_w * 0.38), yy], fill="black", width=2)
        draw.text(
            (int(px_w * 0.11), yy - 30),
            f"{100 + index * 25}",
            fill="black",
            font=small,
        )
    png = path.with_suffix(".png")
    image.save(png)
    doc = fitz.open()
    page = doc.new_page(width=width_pt, height=height_pt)
    page.insert_image(fitz.Rect(0, 0, width_pt, height_pt), filename=str(png))
    save_deterministic(doc, path)
    doc.close()
    png.unlink(missing_ok=True)
    return path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", default="A1")
    parser.add_argument("--width-pt", type=float, default=2384.0)
    parser.add_argument("--height-pt", type=float, default=1684.0)
    parser.add_argument("--source-dpi", type=int, default=200)
    parser.add_argument("--render-dpi", type=int, default=200)
    parser.add_argument("--intra-op-threads", type=int, default=4)
    parser.add_argument("--inter-op-threads", type=int, default=1)
    parser.add_argument("--max-image-pixels", type=int, default=16_000_000)
    parser.add_argument("--fixture", choices=("sparse", "dense"), default="sparse")
    parser.add_argument("--out", required=True)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    root = Path(tempfile.mkdtemp(prefix=f"stage3-closure-{args.label}-{args.source_dpi}-"))
    started = time.perf_counter()
    if args.fixture == "sparse":
        pdf = build_sparse_raster(
            root / f"{args.label}.pdf",
            args.width_pt,
            args.height_pt,
            args.source_dpi,
        )
    else:
        pdf, _truth = build_raster_text_pdf(
            root / f"{args.label}.pdf",
            page_w_pt=args.width_pt,
            page_h_pt=args.height_pt,
            dpi=args.source_dpi,
            number="S-201",
        )
    fixture_build = time.perf_counter() - started

    cfg = Config(
        data_dir=root / "data",
        ocr_experimental_enabled=True,
        ocr_fusion_enabled=True,
        ocr_num_threads=args.intra_op_threads,
        ocr_inter_op_threads=args.inter_op_threads,
        ocr_max_image_pixels=args.max_image_pixels,
        ocr_region_dpi=args.render_dpi,
    )
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    run_id, page_uid = seed_pdf_run(
        db, pdf, run_id=f"bench-{args.label}-{args.source_dpi}"
    )

    controller = IndexingController(db, cfg)
    started = time.perf_counter()
    outcome = controller.index_run(run_id)
    cold_s = time.perf_counter() - started
    cold = controller._last_ocr_outcome

    warm_controller = IndexingController(db, cfg)
    warm_controller._ocr_runtime = build_ocr_runtime(db, cfg)
    started = time.perf_counter()
    warm_outcome = warm_controller.index_run(run_id, force=True)
    warm_s = time.perf_counter() - started
    warm = warm_controller._last_ocr_outcome

    regions = db.conn.execute(
        "SELECT COUNT(*) n, SUM(CASE WHEN rotation != 0 THEN 1 ELSE 0 END) r, "
        "SUM(CASE WHEN deskew_degrees != 0 THEN 1 ELSE 0 END) d, "
        "MIN(dpi) dmin, MAX(dpi) dmax, "
        "SUM(CASE WHEN status = 'inspected_no_text' THEN 1 ELSE 0 END) skipped "
        "FROM ocr_regions WHERE page_uid = ? AND generation_id != ''",
        (page_uid,),
    ).fetchone()
    identity = db.conn.execute(
        "SELECT full_identifier, titleblock_identifier, identifier_source "
        "FROM drawing_identities WHERE run_id = ?",
        (run_id,),
    ).fetchone()
    result = {
        "label": args.label,
        "fixture": args.fixture,
        "source_raster_dpi": args.source_dpi,
        "page_pt": [args.width_pt, args.height_pt],
        "page_px": [
            int(round(args.width_pt / 72 * args.source_dpi)),
            int(round(args.height_pt / 72 * args.source_dpi)),
        ],
        "render_dpi_requested": args.render_dpi,
        "effective_crop_dpi": [
            round(float(regions["dmin"]), 1),
            round(float(regions["dmax"]), 1),
        ],
        "ocr_regions": int(regions["n"]),
        "regions_with_nonzero_rotation": int(regions["r"] or 0),
        "regions_with_nonzero_deskew": int(regions["d"] or 0),
        "regions_inspected_no_text": int(regions["skipped"] or 0),
        "cold": {
            "seconds": round(cold_s, 2),
            "inferences": cold.inferences if cold else None,
            "rotations_attempted": cold.rotations_attempted if cold else None,
            "deskew_attempts": cold.deskew_attempts if cold else None,
            "renders": cold.renders if cold else None,
            "skipped_blank_regions": cold.skipped_blank_regions if cold else None,
            "render_dpi": [cold.render_dpi_min, cold.render_dpi_max] if cold else None,
            "coverage": outcome.coverage_status,
        },
        "warm": {
            "seconds": round(warm_s, 2),
            "inferences": warm.inferences if warm else None,
            "cache_hits": warm.cache_hits if warm else None,
            "rotations_attempted": warm.rotations_attempted if warm else None,
            "deskew_attempts": warm.deskew_attempts if warm else None,
            "coverage": warm_outcome.coverage_status,
        },
        "identity": dict(identity) if identity else None,
        "peak_rss_mb": peak_rss_mb(),
        "cpu": {
            "intra_op_threads": args.intra_op_threads,
            "inter_op_threads": args.inter_op_threads,
        },
        "fixture_build_seconds": round(fixture_build, 2),
        "db": str(cfg.db_path),
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
