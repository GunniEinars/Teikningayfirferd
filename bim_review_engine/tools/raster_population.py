r"""EV-15B-8C: synthetic raster population for scan-identity measurement (DEV data, counts only).

Takes dev-export pages (labelled by the reviewer, never sealed or holdout), rasterises each page into an
image-only PDF with scan-like degradations (quarter turns, skew, noise/blur), runs the full local review
indexing with OCR on it and scores the resulting drawing identity against the labelled truth number:

* correct  - the stored identity equals the truth number
* wrong    - a different number was stored (the costly outcome)
* silent   - no identity was stored

Only counts and non-identifying classes are written. Nothing is committed from here: the PDFs live in a
disposable temp directory. Usage (from ``bim_review_engine``, under ``.venv-ocr``)::

    python tools/raster_population.py --count 24 --out %TEMP%\kilo\ev15b8c\result.json
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import random
import sqlite3
import sys
import re
import tempfile
import time
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
DEV = Path(r"C:\Users\goe\Build\drawing-corpus\truth\dev_export")
VARIANTS = ("clean", "skew", "noise", "rot90", "rot270", "rot180")


def norm(value: str | None) -> str:
    """The frozen dev scorer's normalisation (score_dev.py), so counts are comparable with the native baseline."""
    text = unicodedata.normalize("NFKD", value or "").lower()
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^0-9a-zþæð]", "", text)


def _native_baseline() -> dict[str, str]:
    return {r["sample_id"]: r["number"] for r in csv.DictReader(open(DEV / "baseline_dev_predictions.tsv", encoding="utf-8"), delimiter="	")}


def _load_rows() -> list[dict]:
    pages = list(csv.DictReader(open(DEV / "dev_pages.tsv", encoding="utf-8"), delimiter="\t"))
    labels = {r["sample_id"]: r for r in csv.DictReader(open(DEV / "dev_labels.tsv", encoding="utf-8"), delimiter="\t")}
    rows = []
    for page in pages:
        label = labels.get(page["sample_id"])
        if not label:
            continue
        con = sqlite3.connect(os.path.join(page["data_dir"], "bim_review.sqlite3"))
        con.row_factory = sqlite3.Row
        run = con.execute("SELECT source_root FROM runs ORDER BY rowid DESC LIMIT 1").fetchone()
        found = con.execute(
            "SELECT p.page_index, rf.rel_path FROM pages p JOIN run_pages rp ON rp.page_uid = p.page_uid "
            "JOIN run_files rf ON rf.run_file_id = rp.run_file_id WHERE p.page_uid = ?",
            (page["page_uid"],),
        ).fetchone()
        con.close()
        if not found:
            continue
        path = os.path.join(run["source_root"], found["rel_path"])
        if os.path.isfile(path):
            rows.append(
                {
                    "sample_id": page["sample_id"],
                    "family": page["family"],
                    "path": path,
                    "page_index": int(found["page_index"]),
                    "truth_project": (label["truth_project"] or "").strip(),
                    "truth_revision": (label["truth_revision"] or "").strip(),
                    "truth_number": (label["truth_number"] or "").strip(),
                    "truth_is_drawing": (label["truth_is_drawing"] or "").strip().lower() in ("1", "true", "yes", "y"),
                }
            )
    return rows


def rasterise(src: str, page_index: int, variant: str, out_pdf: Path, dpi: int = 150, max_pixels: int = 36_000_000) -> None:
    import fitz
    import numpy as np
    from PIL import Image, ImageFilter

    doc = fitz.open(src)
    page = doc[page_index]
    rect = page.rect
    scale = dpi / 72.0
    while rect.width * scale * rect.height * scale > max_pixels:
        scale *= 0.9
    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
    image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples).convert("L")
    rng = random.Random(f"{src}:{page_index}:{variant}")
    if variant == "skew":
        image = image.rotate(rng.choice((-1.5, 1.2)), resample=Image.BICUBIC, expand=False, fillcolor=255)
    elif variant == "noise":
        image = image.filter(ImageFilter.GaussianBlur(0.8))
        arr = np.asarray(image).astype("float32")
        arr += np.random.default_rng(7).normal(0, 12, arr.shape)
        image = Image.fromarray(np.clip(arr, 0, 255).astype("uint8"))
    elif variant == "rot90":
        image = image.rotate(90, expand=True)
    elif variant == "rot270":
        image = image.rotate(270, expand=True)
    elif variant == "rot180":
        image = image.rotate(180)
    width_pt, height_pt = image.width * 72.0 / (scale * 72.0), image.height * 72.0 / (scale * 72.0)
    out = fitz.open()
    new = out.new_page(width=width_pt, height=height_pt)
    tmp_png = out_pdf.with_suffix(".png")
    image.save(tmp_png)
    new.insert_image(new.rect, filename=str(tmp_png))
    out.save(str(out_pdf))
    out.close()
    doc.close()
    tmp_png.unlink(missing_ok=True)


def identity_of(pdf: Path, workdir: Path, dpi: int = 200) -> tuple[str | None, str, str | None]:
    sys.path.insert(0, ".")
    sys.path.insert(0, "tests")
    from bim_engine.config import Config
    from bim_engine.indexing import IndexingController
    from bim_engine.offline_review import apply_full_review_config
    from bim_engine.storage import Database
    from tests._stage3_fixtures import seed_pdf_run

    cfg = Config(
        data_dir=workdir / "data",
        ocr_num_threads=4,
        ocr_inter_op_threads=1,
        ocr_max_image_pixels=16_000_000,
        ocr_region_dpi=dpi,
    )
    apply_full_review_config(cfg)
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    run_id, _puid = seed_pdf_run(db, pdf)
    IndexingController(db, cfg).index_run(run_id)
    with db:
        row = db.conn.execute(
            "SELECT * FROM drawing_identities WHERE run_id = ?", (run_id,)
        ).fetchone()
    if row is not None:
        from bim_engine.identity_guard import effective_identity

        row = effective_identity(row)  # the product reads identities through the guard's effective view
    db.close()
    if row is None:
        return None, "no identity row", None
    try:
        evidence = json.loads(row["evidence_json"] or "{}")
    except ValueError:
        evidence = {}
    scope = str(evidence.get("identity_text_scope") or "title_block")
    return (row["full_identifier"] or None), scope, (row["revision_issue"] or None)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=24)
    parser.add_argument("--out", required=True)
    parser.add_argument("--dpi", type=int, default=150)
    parser.add_argument("--variants", default=",".join(VARIANTS), help="comma list; every page is run under each variant")
    parser.add_argument("--no-fallback", action="store_true", help="measure with the body-tile identity fallback switched off")
    parser.add_argument("--one-variant-per-page", action="store_true", help="old behaviour: page i gets variant i mod n")
    args = parser.parse_args()

    if args.no_fallback:
        import bim_engine.indexing as _indexing

        _indexing.fallback_block_is_title_block = lambda *a, **k: False
    rows = [r for r in _load_rows() if r["truth_is_drawing"] and r["truth_number"]]
    random.Random(15).shuffle(rows)
    chosen = rows[: args.count]
    variants = [v for v in args.variants.split(",") if v]
    native = _native_baseline()
    out = Path(args.out)
    private = out.with_suffix(".private.json")  # raw readings: stays in temp, never committed
    jobs = [(i, row, variants[i % len(variants)]) for i, row in enumerate(chosen)] if args.one_variant_per_page else [
        (i, row, v) for i, row in enumerate(chosen) for v in variants
    ]
    results: list[dict] = []
    raw: list[dict] = []
    counts = {"correct": 0, "wrong": 0, "silent": 0, "error": 0}
    vs_native: dict[str, int] = {}
    revisions: dict[str, int] = {}
    by_variant: dict[str, dict[str, int]] = {}
    started = time.time()

    def flush(done: bool) -> None:
        payload = {"dpi": args.dpi, "counts": counts, "vs_native": vs_native, "revision": revisions, "by_variant": by_variant, "pages": results, "seconds": round(time.time() - started), "done": done}
        out.write_text(json.dumps(payload, indent=1), encoding="utf-8")
        private.write_text(json.dumps(raw, indent=1, ensure_ascii=False), encoding="utf-8")

    for i, row, variant in jobs:
        work = Path(tempfile.mkdtemp(prefix="rp_"))
        pdf = work / "scan.pdf"
        tick = time.time()
        try:
            rasterise(row["path"], row["page_index"], variant, pdf, dpi=args.dpi)
            found, scope, revision = identity_of(pdf, work)
        except Exception as exc:  # noqa: BLE001 - recorded as an error class, not hidden
            counts["error"] += 1
            results.append({"i": i, "family": row["family"], "variant": variant, "class": "error", "error": exc.__class__.__name__})
            flush(False)
            continue
        truth, nat = norm(row["truth_number"]), norm(native.get(row["sample_id"]))
        got = norm(found)
        cls = "silent" if not got else ("correct" if got == truth else "wrong")
        # Pairing with the native engine on the same page (no OCR involved): which errors are scan-specific?
        if cls == "wrong" and got == nat:
            rel = "same_as_native_wrong"
        elif cls == "wrong" and got == norm(row["truth_project"]):
            rel = "project_number_as_sheet"
        elif cls == "wrong":
            rel = "other_wrong"
        elif cls == "silent":
            rel = "native_also_silent" if not nat else ("native_correct_scan_silent" if nat == truth else "native_wrong_scan_silent")
        else:
            rel = "native_correct" if nat == truth else "scan_correct_native_not"
        vs_native[rel] = vs_native.get(rel, 0) + 1
        truth_rev = norm(row["truth_revision"])
        if truth_rev and truth_rev not in ("absent", "unreadable"):
            got_rev = norm(revision)
            rcls = "silent" if not got_rev else ("correct" if got_rev == truth_rev else "wrong")
            revisions[rcls] = revisions.get(rcls, 0) + 1
        counts[cls] += 1
        by_variant.setdefault(variant, {"correct": 0, "wrong": 0, "silent": 0})[cls] += 1
        results.append({"i": i, "family": row["family"], "variant": variant, "class": cls, "vs_native": rel, "scope": scope, "seconds": round(time.time() - tick)})
        raw.append({"i": i, "variant": variant, "truth": row["truth_number"], "native": native.get(row["sample_id"]), "scan": found, "truth_revision": row["truth_revision"], "scan_revision": revision})
        flush(False)
    flush(True)
    print(json.dumps({"counts": counts, "vs_native": vs_native, "by_variant": by_variant}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
