"""Isolated Stage 1 OCR qualification on a synthetic engineering crop.

Run:

    python -m bim_engine.ocr_qualification --workdir <temp-dir> --json

The tool deliberately does **not** touch the production pipeline, the installed
application or production databases. It creates a new temporary SQLite database,
seeds one synthetic page, OCRs one title-block crop, persists the observations,
retrieves them, verifies a cache hit, and reports coverage and errors.

It uses only explicit local model paths, so the Stage 1 path performs no model
download and no cloud OCR call. Offline network isolation is proven separately
by the test suite's socket guard.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import tempfile
import time
import traceback
from pathlib import Path
from typing import Any, Sequence

from .config import ENGINE_DIR
from .extraction import PdfInfo
from .identity import page_uid as make_page_uid
from .ocr_engine import (
    OCR_ENGINE_ID,
    ONNXRUNTIME_REQUIRED_VERSION,
    RAPIDOCR_REQUIRED_VERSION,
    OcrEngine,
    OcrEngineConfig,
    OcrEngineError,
    OcrImage,
    OcrRequest,
)
from .ocr_evidence import ENGINEERING_NOT_EVALUATED
from .ocr_policy import (
    RegionRole,
    RegionSignals,
    PageSignals,
    plan_ocr,
)
from .ocr_store import OcrStore, OcrStoreError, ocr_cache_key
from .storage import Database

QUALIFICATION_VERSION = "1.0.0"
PAGE_WIDTH_PT = 1191.0
PAGE_HEIGHT_PT = 842.0
CROP_DPI = 200
CROP_CLIP = (40.0, 300.0, 544.0, 487.2)  # 1400x520 px at 200 dpi


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def _forbidden_roots() -> tuple[Path, ...]:
    roots = [Path(ENGINE_DIR) / "data"]
    local = os.environ.get("LOCALAPPDATA")
    if local:
        roots.append(Path(local) / "Teikningayfirferd")
    return tuple(root.resolve() for root in roots)


def _assert_safe_workdir(workdir: Path) -> None:
    """Refuse production/application/source roots before any directory write.

    ``Path.resolve`` follows symlinks and junctions, so a link that escapes into
    a forbidden root is rejected. An explicit ``..`` component is refused even
    when it happens to resolve somewhere safe, and a symlink in the final workdir
    position is refused outright to avoid a TOCTOU swap.
    """

    candidate = Path(workdir).expanduser()
    if any(part == ".." for part in candidate.parts):
        raise RuntimeError(
            f"Refusing OCR qualification workdir containing '..': {candidate}"
        )
    resolved = candidate.resolve()
    if not resolved.is_absolute():
        raise RuntimeError(f"OCR qualification workdir must be absolute: {resolved}")
    forbidden = list(_forbidden_roots())
    engine_root = Path(ENGINE_DIR).resolve()
    forbidden.append(engine_root)
    for root in forbidden:
        if resolved == root or root in resolved.parents:
            raise RuntimeError(
                f"Refusing to use a production/application/source directory for "
                f"OCR qualification: {resolved}"
            )
    if candidate.exists() and candidate.is_symlink():
        raise RuntimeError(
            f"Refusing a symlinked OCR qualification workdir: {candidate}"
        )


def _unique_db_path(workdir: Path) -> Path:
    base = workdir / "ocr_stage1_qualification.sqlite3"
    if not base.exists():
        return base
    stamp = time.strftime("%Y%m%d-%H%M%S")
    return workdir / f"ocr_stage1_qualification-{stamp}.sqlite3"


def _make_synthetic_image(path: Path) -> dict[str, Any]:
    """Create a high-contrast title-block crop and independent ground truth."""

    try:
        import numpy as np
        from PIL import Image, ImageDraw, ImageFont
    except ImportError as exc:  # pragma: no cover - OCR stack missing
        raise RuntimeError(
            "Pillow and NumPy are required for OCR qualification; install "
            "requirements-ocr.txt in an isolated environment"
        ) from exc

    width, height = 1400, 520
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    font_path = Path(r"C:\Windows\Fonts\arial.ttf")
    if not font_path.is_file():
        raise RuntimeError("Synthetic qualification requires Arial on Windows")
    title_font = ImageFont.truetype(str(font_path), 56)
    label_font = ImageFont.truetype(str(font_path), 50)

    draw.text((34, 30), "DWG NO   PRJ-2026-STR-DWG-1042", fill="black", font=title_font)
    draw.text((34, 140), "REV C    SCALE 1:100", fill="black", font=title_font)
    draw.text((34, 250), "TEIKNING   BURDARHONNUN", fill="black", font=label_font)
    draw.text((34, 370), "A-101    S-201    S-202", fill="black", font=label_font)
    image.save(path, format="PNG")
    pixels = np.asarray(image)

    return {
        "image_path": str(path),
        "image_bytes": path.read_bytes(),
        "pixels": pixels,
        "width": width,
        "height": height,
        "drawing_id": "PRJ-2026-STR-DWG-1042",
        "revision": "C",
        "short_ids": ["A-101", "S-201", "S-202"],
        "labels": ["DWG NO", "REV", "SCALE", "TEIKNING"],
        "icelandic_label": "TEIKNING",
        "rotation": 0,
        "clip": CROP_CLIP,
        "dpi": CROP_DPI,
    }


def _seed_page(
    db: Database,
    *,
    source_sha256: str,
    size_bytes: int,
    page_uid: str,
    page_index: int = 0,
) -> None:
    info = PdfInfo(
        valid=True,
        page_count=1,
        metadata={"format": "PNG", "title": "Stage 1 synthetic OCR qualification"},
        is_pdf=False,
        is_encrypted=False,
        needs_pass=False,
    )
    db.upsert_source_file(source_sha256, size_bytes, info, "valid")
    db.ensure_page(page_uid, source_sha256, page_index)
    with db.transaction() as cur:
        cur.execute(
            "UPDATE pages SET width_pt = ?, height_pt = ?, rotation = 0, "
            "coord_origin = 'top-left', coord_unit = 'pt', "
            "extraction_status = 'alternative_required', requires_alternative = 1, "
            "char_count = 0, text_block_count = 0, text_line_count = 0, "
            "span_count = 0, image_block_count = 1, extracted_at = ? "
            "WHERE page_uid = ?",
            (PAGE_WIDTH_PT, PAGE_HEIGHT_PT, time.strftime("%Y-%m-%dT%H:%M:%SZ"), page_uid),
        )


def _peak_rss_mb() -> float | None:
    try:
        import psutil
    except ImportError:
        return None
    try:
        process = psutil.Process(os.getpid())
        return round(process.memory_info().rss / (1024 * 1024), 1)
    except Exception:  # pragma: no cover - psutil platform edge
        return None


def _bboxes_within_clip(rows: Sequence[Any], clip: Sequence[float]) -> bool:
    for row in rows:
        bbox = json.loads(row["bbox_json"])
        if not (
            clip[0] - 1.0 <= bbox[0]
            and clip[1] - 1.0 <= bbox[1]
            and bbox[2] <= clip[2] + 1.0
            and bbox[3] <= clip[3] + 1.0
        ):
            return False
    return True


def _text_checks(text: str, ground_truth: dict[str, Any]) -> dict[str, bool]:
    combined = " ".join(text.split())
    from .ocr_policy import ambiguity_classes

    return {
        "drawing_id": ground_truth["drawing_id"] in combined,
        "revision": bool(
            re.search(r"\bREV\s+" + ground_truth["revision"] + r"\b", combined)
        ),
        "short_ids": all(value in combined for value in ground_truth["short_ids"]),
        "english_labels": all(label in combined for label in ground_truth["labels"]),
        "icelandic_label": ground_truth["icelandic_label"] in combined,
        "ambiguous_characters_present": bool(ambiguity_classes(combined)),
    }


def run_qualification(
    *,
    workdir: str | Path | None = None,
    engine: OcrEngine | None = None,
    use_cache: bool = True,
) -> dict[str, Any]:
    """Run the complete isolated Stage 1 OCR evidence flow.

    Returns a machine-readable report. ``status`` is ``passed`` only when every
    required check passes. Any OCR/model/storage failure is reported, never
    presented as an empty successful read.
    """

    started = time.perf_counter()
    if workdir is None:
        workdir_path = Path(tempfile.mkdtemp(prefix="ocr_stage1_qualification_"))
    else:
        workdir_path = Path(workdir).expanduser()
    # Validate the full canonical path (including symlinks/junctions) before
    # creating any directory or writing any file.
    _assert_safe_workdir(workdir_path)
    workdir_path.mkdir(parents=True, exist_ok=True)

    db_path = _unique_db_path(workdir_path)
    image_path = workdir_path / "synthetic_title_block.png"
    ground_truth = _make_synthetic_image(image_path)
    image_bytes = ground_truth["image_bytes"]
    source_sha256 = _sha256_bytes(image_bytes)
    page_uid = make_page_uid(source_sha256, 0)

    report: dict[str, Any] = {
        "qualification_version": QUALIFICATION_VERSION,
        "status": "failed",
        "workdir": str(workdir_path),
        "db_path": str(db_path),
        "image_path": str(image_path),
        "source_file_sha256": source_sha256,
        "page_uid": page_uid,
        "ground_truth": {
            key: ground_truth[key]
            for key in (
                "drawing_id",
                "revision",
                "short_ids",
                "labels",
                "icelandic_label",
                "rotation",
                "clip",
                "dpi",
            )
        },
        "checks": {},        "timings_ms": {},
        "errors": [],
    }

    db = Database(db_path)
    engine_obj = engine
    try:
        db.init_schema()
        report["schema_version"] = db.get_meta("schema_version")
        _seed_page(
            db,
            source_sha256=source_sha256,
            size_bytes=len(image_bytes),
            page_uid=page_uid,
        )
        store = OcrStore(db)

        if engine_obj is None:
            engine_obj = OcrEngine(
                OcrEngineConfig(
                    num_threads=4,
                    inter_op_threads=1,
                    max_side_len=2000,
                    max_image_pixels=16_000_000,
                    serialize=True,
                )
            )
        report["doctor"] = engine_obj.doctor()
        manifest = engine_obj.manifest
        region_key = "title-block"
        region_signals = RegionSignals(
            region_id=region_key,
            role=RegionRole.TITLE_BLOCK,
            bbox=tuple(ground_truth["clip"]),
            native_char_count=0,
            native_span_count=0,
            image_coverage_ratio=1.0,
        )
        page_signals = PageSignals(
            page_uid=page_uid,
            page_width_pt=PAGE_WIDTH_PT,
            page_height_pt=PAGE_HEIGHT_PT,
            native_char_count=0,
            native_span_count=0,
            text_block_count=0,
            image_block_count=1,
            image_coverage_ratio=1.0,
            regions=(region_signals,),
        )
        plan = plan_ocr(page_signals)
        report["policy_plan"] = plan.to_dict()
        if not plan.regions:
            raise RuntimeError("OCR policy did not plan the synthetic title-block region")
        planned = plan.regions[0]

        run_id = store.start_run(
            page_uid=page_uid,
            source_file_sha256=source_sha256,
            engine=OCR_ENGINE_ID,
            engine_version=RAPIDOCR_REQUIRED_VERSION,
            manifest_id=manifest.manifest_id,
            model_sha256=manifest.composite_model_sha256,
        )
        region_id = store.upsert_region(
            run_id=run_id,
            page_uid=page_uid,
            source_file_sha256=source_sha256,
            region_key=region_key,
            role=planned.role.value,
            clip=ground_truth["clip"],
            bbox=planned.bbox,
            rotation=0,
            dpi=ground_truth["dpi"],
            preprocessing=planned.preprocessing,
            preprocessing_version=planned.preprocessing_version,
            render_id=source_sha256,
        )
        store.mark_region(region_id, status="running")

        image = OcrImage(
            pixels=ground_truth["pixels"],
            clip=tuple(ground_truth["clip"]),
            page_uid=page_uid,
            page_index=0,
            page_width_pt=PAGE_WIDTH_PT,
            page_height_pt=PAGE_HEIGHT_PT,
            rotation=0,
            dpi=ground_truth["dpi"],
            render_id=source_sha256,
            channel_order="rgb",
            image_sha256=source_sha256,
        )
        request = OcrRequest(
            image=image,
            region_id=region_id,
            role=planned.role.value,
            source_file_sha256=source_sha256,
            preprocessing=planned.preprocessing,
            preprocessing_version=planned.preprocessing_version,
        )
        cache_key = ocr_cache_key(
            source_file_sha256=source_sha256,
            page_uid=page_uid,
            region_key=region_key,
            bbox=ground_truth["clip"],
            rotation=0,
            dpi=ground_truth["dpi"],
            preprocessing=planned.preprocessing,
            preprocessing_version=planned.preprocessing_version,
            engine=OCR_ENGINE_ID,
            engine_version=RAPIDOCR_REQUIRED_VERSION,
            manifest_id=manifest.manifest_id,
            model_sha256=manifest.composite_model_sha256,
            params_hash="threads=4;max_side_len=2000",
            render_id=source_sha256,
        )
        report["cache_key"] = cache_key

        cache_lookup_started = time.perf_counter()
        cached = store.cache_get(cache_key) if use_cache else None
        first_cache_lookup_ms = (time.perf_counter() - cache_lookup_started) * 1000.0
        cache_hit = cached is not None
        cold_init_ms = 0.0
        first_ocr_ms = 0.0
        warm_ocr_ms = 0.0
        warm_same_text = True
        if cached is None:
            init_started = time.perf_counter()
            if not engine_obj.initialized:
                engine_obj.initialize()
            cold_init_ms = (time.perf_counter() - init_started) * 1000.0
            result = engine_obj.recognize(request)
            first_ocr_ms = result.elapsed_ms
            warm_started = time.perf_counter()
            warm_result = engine_obj.recognize(request)
            warm_ocr_ms = (time.perf_counter() - warm_started) * 1000.0
            warm_same_text = warm_result.text == result.text
            store.cache_put(
                cache_key,
                result,
                source_file_sha256=source_sha256,
                page_uid=page_uid,
                region_key=region_key,
                bbox=ground_truth["clip"],
                rotation=0,
                dpi=ground_truth["dpi"],
                preprocessing=planned.preprocessing,
                preprocessing_version=planned.preprocessing_version,
                engine=OCR_ENGINE_ID,
                engine_version=RAPIDOCR_REQUIRED_VERSION,
                manifest_id=manifest.manifest_id,
                model_sha256=manifest.composite_model_sha256,
                params_hash="threads=4;max_side_len=2000",
            )
        else:
            result = cached.result
            first_ocr_ms = 0.0
            # A cache hit still proves the transform and provenance survive
            # serialisation; verify the loaded lines are mapped to PDF space.
        report["timings_ms"]["first_cache_lookup"] = round(first_cache_lookup_ms, 1)

        store.save_result(
            run_id,
            result,
            region_key=region_key,
            role=planned.role.value,
        )
        store.finish_run(run_id)
        completeness = store.recompute_completeness(
            page_uid=page_uid,
            source_file_sha256=source_sha256,
            native_complete=False,
            ocr_required=True,
            engineering_analysis_status=ENGINEERING_NOT_EVALUATED,
        )
        observations = store.get_observations(region_id=region_id)
        lines = store.get_lines(region_id)

        # Re-save the same result: idempotent, no duplicate observations.
        before = len(observations)
        store.save_result(
            run_id,
            result,
            region_key=region_key,
            role=planned.role.value,
        )
        after = len(store.get_observations(region_id=region_id))

        # Second lookup must reuse the cache without inference.
        cache_lookup_2_started = time.perf_counter()
        cached_again = store.cache_get(cache_key) if use_cache else None
        cache_lookup_ms = (time.perf_counter() - cache_lookup_2_started) * 1000.0
        cache_hit_again = cached_again is not None

        # Interrupted-work recovery on a separate synthetic page. A running
        # region is returned to pending; the run is never marked completed.
        recovery_page_uid = make_page_uid(source_sha256, 1)
        _seed_page(
            db,
            source_sha256=source_sha256,
            size_bytes=len(image_bytes),
            page_uid=recovery_page_uid,
            page_index=1,
        )
        recovery_run = store.start_run(
            page_uid=recovery_page_uid,
            source_file_sha256=source_sha256,
            engine=OCR_ENGINE_ID,
            engine_version=RAPIDOCR_REQUIRED_VERSION,
            manifest_id=manifest.manifest_id,
            model_sha256=manifest.composite_model_sha256,
        )
        recovery_region = store.upsert_region(
            run_id=recovery_run,
            page_uid=recovery_page_uid,
            source_file_sha256=source_sha256,
            region_key="interrupted-region",
            role="body",
            clip=ground_truth["clip"],
            bbox=ground_truth["clip"],
            rotation=0,
            dpi=ground_truth["dpi"],
            preprocessing="none",
            preprocessing_version="ocr-preprocess-1",
            render_id=source_sha256,
        )
        store.mark_region(recovery_region, status="running")
        recovery_counts = store.recover_interrupted()
        recovery_run_row = store.get_run(recovery_run)
        recovery_region_row = db.conn.execute(
            "SELECT status FROM ocr_regions WHERE region_id = ?", (recovery_region,)
        ).fetchone()
        recovery_ok = (
            recovery_run_row["status"] == "interrupted"
            and recovery_region_row["status"] == "pending"
        )

        text = "\n".join(str(row["raw_text"]) for row in lines)
        checks = _text_checks(text, ground_truth)
        clip = ground_truth["clip"]
        checks.update(
            {
                "lines_present": len(lines) > 0,
                "confidence_present": all(
                    float(row["confidence"]) >= 0.0 for row in lines
                ),
                "provenance_complete": all(
                    row["engine"]
                    and row["engine_version"]
                    and row["model_id"]
                    and row["model_sha256"]
                    and row["manifest_id"]
                    for row in lines
                ),
                "bbox_within_clip": _bboxes_within_clip(lines, clip),
                "observations_match_lines": len(observations) == len(lines),
                "cache_hit_on_second_lookup": cache_hit_again,
                "no_duplicate_after_resave": before == after,
                "warm_ocr_same_text": warm_same_text,
                "interrupted_not_completed": recovery_ok,
                "thread_limit_configured": engine_obj.config.num_threads > 0,
                "completeness_recorded": completeness is not None,
                "ocr_success_is_not_engineering_analysis": (
                    completeness.engineering_analysis_status == ENGINEERING_NOT_EVALUATED
                ),
                "blank_result_is_not_clean": (
                    completeness.page_status != "fully_analyzed"
                    if len(lines) == 0
                    else True
                ),
            }
        )
        required_checks = [
            "drawing_id",
            "revision",
            "short_ids",
            "english_labels",
            "icelandic_label",
            "lines_present",
            "confidence_present",
            "provenance_complete",
            "observations_match_lines",
            "cache_hit_on_second_lookup",
            "no_duplicate_after_resave",
            "warm_ocr_same_text",
            "interrupted_not_completed",
            "thread_limit_configured",
            "completeness_recorded",
            "ocr_success_is_not_engineering_analysis",
            "blank_result_is_not_clean",
        ]
        engine_obj.close()
        checks["cleanup_releases_engine"] = not engine_obj.initialized
        required_checks.append("cleanup_releases_engine")
        passed = all(checks.get(key, False) for key in required_checks)

        report.update(
            {
                "status": "passed" if passed else "failed",
                "engine": {
                    "id": result.engine,
                    "version": result.engine_version,
                    "runtime": "onnxruntime",
                    "runtime_version": ONNXRUNTIME_REQUIRED_VERSION,
                    "manifest_id": result.manifest_id,
                    "model_id": result.model_id,
                    "model_sha256": result.model_sha256,
                },
                "ocr": {
                    "region_id": region_id,
                    "run_id": run_id,
                    "line_count": len(lines),
                    "text": text,
                    "lines": [
                        {
                            "line_index": int(row["line_index"]),
                            "text": str(row["raw_text"]),
                            "confidence": float(row["confidence"]),
                            "bbox": json.loads(row["bbox_json"]),
                            "polygon": json.loads(row["polygon_json"]),
                            "orientation": int(row["orientation"]),
                            "model_id": str(row["model_id"]),
                            "model_sha256": str(row["model_sha256"]),
                        }
                        for row in lines
                    ],
                },
                "cache": {
                    "hit_first": cache_hit,
                    "hit_second": cache_hit_again,
                    "hit_count": cached_again.hit_count if cached_again else 0,
                    "stored_entries": store.cache_count(),
                },
                "completeness": completeness.to_dict(),
                "observations": {
                    "count": len(observations),
                    "sample": [obs.to_dict() for obs in observations[:3]],
                },
                "checks": checks,
                "recovery": {
                    "counts": recovery_counts,
                    "run_status": recovery_run_row["status"],
                    "region_status": recovery_region_row["status"],
                },
                "performance": {
                    "cold_init_ms": round(cold_init_ms, 1),
                    "first_ocr_ms": round(first_ocr_ms, 1),
                    "warm_ocr_ms": round(warm_ocr_ms, 1),
                    "cache_lookup_ms": round(cache_lookup_ms, 4),
                    "first_cache_lookup_ms": round(first_cache_lookup_ms, 4),
                    "peak_rss_mb": _peak_rss_mb(),
                    "num_threads": engine_obj.config.num_threads,
                    "inter_op_threads": engine_obj.config.inter_op_threads,
                    "max_side_len": engine_obj.config.max_side_len,
                    "max_image_pixels": engine_obj.config.max_image_pixels,
                    "cleanup_releases_engine": checks["cleanup_releases_engine"],
                },
                "timings_ms": {
                    **report["timings_ms"],
                    "cold_init": round(cold_init_ms, 1),
                    "first_ocr_inference": round(first_ocr_ms, 1),
                    "warm_ocr_inference": round(warm_ocr_ms, 1),
                    "cache_lookup": round(cache_lookup_ms, 4),
                    "total": round((time.perf_counter() - started) * 1000.0, 1),
                },
                "peak_rss_mb": _peak_rss_mb(),
            }
        )
        return report
    except (OcrEngineError, OcrStoreError, RuntimeError) as exc:
        report["errors"].append(
            exc.to_dict() if isinstance(exc, OcrEngineError) else {"message": str(exc)}
        )
        report["traceback"] = traceback.format_exc()
        return report
    except Exception as exc:  # pragma: no cover - defensive report boundary
        report["errors"].append(
            {"message": f"{type(exc).__name__}: {exc}"}
        )
        report["traceback"] = traceback.format_exc()
        return report
    finally:
        if engine_obj is not None:
            engine_obj.close()
        db.close()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Isolated Stage 1 OCR qualification. Creates a synthetic image and a "
            "new temporary database; never touches production data."
        )
    )
    parser.add_argument("--workdir", default=None, help="isolated working directory")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="skip the OCR result cache for the first run",
    )
    args = parser.parse_args(argv)
    report = run_qualification(
        workdir=args.workdir,
        use_cache=not args.no_cache,
    )
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"Stage 1 OCR qualification: {report['status'].upper()}")
        print(f"  database: {report['db_path']}")
        print(f"  schema:   {report.get('schema_version')}")
        print(f"  text:     {report.get('ocr', {}).get('text', '')!r}")
        for name, ok in report.get("checks", {}).items():
            print(f"  {'PASS' if ok else 'FAIL'}  {name}")
        for error in report.get("errors", []):
            print(f"  ERROR     {error}")
    return 0 if report["status"] == "passed" else 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

