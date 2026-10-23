r"""Stage 3 final-gate remediation benchmark (offline, synthetic, disposable).

Measures, on isolated temporary databases and synthetic fixtures only:

* native/OCR fusion matching time with the current bbox grid and with the old
  global same-orientation fallback (the before/after comparison);
* real local RapidOCR identity/reference recovery on 90/180/270/skew/mixed
  fixtures, cold and warm cache, with peak process RSS.

No production database, installed project, provider or network call is used.
Run with the isolated OCR interpreter:

    ..\.venv-ocr\Scripts\python tools\benchmark_stage3_remediation.py
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bim_engine.config import Config
from bim_engine.indexing import IndexingController
from bim_engine.ocr_evidence import OcrObservation
from bim_engine.ocr_fusion import (
    _NativeRunBuckets,
    fuse_native_and_ocr,
    orientation_key,
)
from bim_engine.storage import Database
from bim_engine.textgroups import SpanRef
from tests._stage3_fixtures import seed_pdf_run
from tests._stage3_real_fixtures import (
    build_mixed_rotated_titleblock_pdf,
    build_rotated_reference_raster,
    build_rotated_titleblock_pdf,
    build_skewed_titleblock_pdf,
)


def _peak_rss_mb() -> float:
    try:
        import psutil

        process = psutil.Process(os.getpid())
        info = process.memory_info()
        peak = getattr(info, "peak_wset", None)
        return float(peak or info.rss) / (1024 * 1024)
    except Exception:
        pass
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes

            class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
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

            counters = PROCESS_MEMORY_COUNTERS()
            counters.cb = ctypes.sizeof(counters)
            function = ctypes.windll.psapi.GetProcessMemoryInfo
            function.argtypes = [
                wintypes.HANDLE,
                ctypes.POINTER(PROCESS_MEMORY_COUNTERS),
                wintypes.DWORD,
            ]
            function.restype = wintypes.BOOL
            handle = ctypes.windll.kernel32.GetCurrentProcess()
            if function(handle, ctypes.byref(counters), counters.cb):
                return counters.PeakWorkingSetSize / (1024 * 1024)
        except Exception:
            return 0.0
    return 0.0


def _span(
    text: str,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    *,
    direction_x: float = 1.0,
    direction_y: float = 0.0,
) -> SpanRef:
    return SpanRef(
        block_no=1,
        line_no=0,
        span_no=0,
        text=text,
        x0=x0,
        y0=y0,
        x1=x1,
        y1=y1,
        font="Arial",
        size=10.0,
        direction_x=direction_x,
        direction_y=direction_y,
    )


def _observation(index: int, text: str, bbox, orientation: int = 0) -> OcrObservation:
    x0, y0, x1, y1 = bbox
    polygon = ((x0, y0), (x1, y0), (x1, y1), (x0, y1))
    return OcrObservation(
        observation_id=f"obs-{index}",
        source_file_sha256="a" * 64,
        page_uid="p" * 64,
        page_index=0,
        region_id=f"r{index}",
        region_key=f"r{index}",
        role="body",
        raw_text=text,
        normalized_text=text,
        polygon=polygon,
        bbox=bbox,
        pixel_polygon=polygon,
        confidence=0.9,
        engine="benchmark",
        engine_version="1.0",
        model_id="benchmark",
        model_sha256="0" * 64,
        manifest_id="benchmark",
        preprocessing="none",
        preprocessing_version="ocr-preprocess-1",
        render_id="r",
        line_index=0,
        orientation=orientation,
    )


def _fusion_case(name: str, native: list[SpanRef], observations: list[OcrObservation], page: float) -> dict:
    started = time.perf_counter()
    result = fuse_native_and_ocr(
        native, observations, page_width=page, page_height=page
    )
    current = time.perf_counter() - started

    original = _NativeRunBuckets.candidates

    def old_candidates(self, run):
        orientation = orientation_key(run.direction_x, run.direction_y)
        found: dict[int, object] = {}
        for bucket in self.buckets.values():
            for index, candidate in bucket:
                found[index] = candidate
        for index, candidate in self.oversized:
            found[index] = candidate
        return sorted(
            (
                (index, candidate)
                for index, candidate in found.items()
                if orientation_key(
                    candidate.direction_x, candidate.direction_y
                )
                == orientation
            ),
            key=lambda item: item[0],
        )

    _NativeRunBuckets.candidates = old_candidates
    try:
        started = time.perf_counter()
        fuse_native_and_ocr(native, observations, page_width=page, page_height=page)
        before = time.perf_counter() - started
    finally:
        _NativeRunBuckets.candidates = original
    return {
        "case": name,
        "native_runs": len(native),
        "ocr_runs": len(observations),
        "links": len(result.links),
        "before_global_fallback_s": round(before, 4),
        "after_bbox_grid_s": round(current, 4),
        "speedup": round(before / current, 1) if current else None,
    }


def fusion_benchmarks() -> list[dict]:
    cases = []
    # Dense native-like page, many OCR runs, zero spatial overlap.
    native = [
        _span(f"N-{i}", 20 + (i % 40) * 20, 20 + (i // 40) * 18,
              70 + (i % 40) * 20, 34 + (i // 40) * 18)
        for i in range(3000)
    ]
    far = [
        _observation(i, f"O-{i}", (5000 + (i % 40) * 20, 5000 + (i // 40) * 18,
                                   5050 + (i % 40) * 20, 5014 + (i // 40) * 18))
        for i in range(3000)
    ]
    cases.append(_fusion_case("dense_native_zero_overlap_3000x3000", native, far, 6000.0))

    # Mixed native/OCR over the same dense region (every OCR line has a candidate).
    mixed = [
        _observation(i, f"N-{i}", (20 + (i % 40) * 20, 20 + (i // 40) * 18,
                                   70 + (i % 40) * 20, 34 + (i // 40) * 18))
        for i in range(3000)
    ]
    cases.append(_fusion_case("mixed_native_ocr_3000", native, mixed, 6000.0))

    # Rotated native/OCR content, same orientations.
    rotated_native = [
        _span(
            f"R-{i}",
            800 + (i // 50) * 18,
            20 + (i % 50) * 20,
            814 + (i // 50) * 18,
            70 + (i % 50) * 20,
            direction_x=0.0,
            direction_y=1.0,
        )
        for i in range(1500)
    ]
    rotated_ocr = [
        _observation(i, f"R-{i}", (800 + (i // 50) * 18, 20 + (i % 50) * 20,
                                   814 + (i // 50) * 18, 70 + (i % 50) * 20), 90)
        for i in range(1500)
    ]
    cases.append(_fusion_case("rotated_content_1500", rotated_native, rotated_ocr, 2000.0))

    # Boundary case: the boxes straddle a 128pt cell boundary.
    native_boundary = [_span("A-101", 126.0, 126.0, 190.0, 140.0)]
    ocr_boundary = [_observation(0, "A-101", (126.0, 126.0, 190.0, 140.0))]
    cases.append(_fusion_case("cell_boundary", native_boundary, ocr_boundary, 1024.0))
    return cases


def candidate_enumeration_benchmark(native_count: int = 5000, ocr_count: int = 5000) -> dict:
    """Isolate native/OCR candidate matching from grouping and dedupe."""

    native = [
        _span(f"N-{i}", 20 + (i % 50) * 20, 20 + (i // 50) * 18,
              70 + (i % 50) * 20, 34 + (i // 50) * 18)
        for i in range(native_count)
    ]
    from bim_engine.textgroups import TextRun

    native_runs = [
        _span(f"N-{i}", 20 + (i % 50) * 20, 20 + (i // 50) * 18,
              70 + (i % 50) * 20, 34 + (i // 50) * 18)
        for i in range(native_count)
    ]
    ocr_runs = [
        TextRun(
            run_id=i,
            text=f"O-{i}",
            x0=50000 + (i % 50) * 20,
            y0=50000 + (i // 50) * 18,
            x1=50050 + (i % 50) * 20,
            y1=50014 + (i // 50) * 18,
            size=10.0,
            font="Arial",
            direction_x=1.0,
            direction_y=0.0,
            members=[],
            char_map=[],
        )
        for i in range(ocr_count)
    ]
    buckets = _NativeRunBuckets(native_runs, page_width=60000.0, page_height=60000.0)
    started = time.perf_counter()
    current = 0
    for ocr_run in ocr_runs:
        current += len(buckets.candidates(ocr_run))
    current_s = time.perf_counter() - started

    original = _NativeRunBuckets.candidates

    def old_candidates(self, run):
        orientation = orientation_key(run.direction_x, run.direction_y)
        found: dict[int, object] = {}
        for bucket in self.buckets.values():
            for index, candidate in bucket:
                found[index] = candidate
        for index, candidate in self.oversized:
            found[index] = candidate
        return sorted(
            (
                (index, candidate)
                for index, candidate in found.items()
                if orientation_key(candidate.direction_x, candidate.direction_y)
                == orientation
            ),
            key=lambda item: item[0],
        )

    _NativeRunBuckets.candidates = old_candidates
    try:
        started = time.perf_counter()
        before = 0
        for ocr_run in ocr_runs:
            before += len(buckets.candidates(ocr_run))
        before_s = time.perf_counter() - started
    finally:
        _NativeRunBuckets.candidates = original
    return {
        "case": "candidate_enumeration_5000x5000_zero_overlap",
        "native_runs": native_count,
        "ocr_runs": ocr_count,
        "before_global_fallback_s": round(before_s, 4),
        "after_bbox_grid_s": round(current_s, 4),
        "speedup": round(before_s / current_s, 1) if current_s else None,
        "candidates_enumerated_current": current,
    }


def _config(root: Path, name: str) -> Config:
    cfg = Config(
        data_dir=root / name,
        ocr_experimental_enabled=True,
        ocr_fusion_enabled=True,
        ocr_num_threads=4,
        ocr_inter_op_threads=1,
        ocr_max_image_pixels=16_000_000,
        ocr_region_dpi=150,
    )
    cfg.ensure_dirs()
    return cfg


def _run_case(root: Path, name: str, truth: dict, expected_identity: str | None,
              expected_reference: str | None) -> dict:
    cfg = _config(root, name)
    pdf = truth["path"]
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, puid = seed_pdf_run(db, pdf, run_id=f"bench-{name}")
        controller = IndexingController(db, cfg)
        cold_started = time.perf_counter()
        cold = controller.index_run(run_id)
        cold_s = time.perf_counter() - cold_started
        identity_row = db.conn.execute(
            "SELECT full_identifier FROM drawing_identities WHERE run_id = ?",
            (run_id,),
        ).fetchone()
        identity = identity_row["full_identifier"] if identity_row else None
        reference = db.conn.execute(
            'SELECT COUNT(*) AS n FROM "references" WHERE run_id = ? '
            "AND normalized_identifier = ?",
            (run_id, expected_reference or "__none__"),
        ).fetchone()["n"]
        last = controller._last_ocr_outcome
        observations = list(last.observations) if last else []
        tokens = [o.normalized_text for o in observations]
        required = [token for token in ("A-101", "DRAWING NO.", "REVISION", "SCALE", "1:50")]
        recall = sum(1 for token in required if any(token in text for text in tokens)) / len(required)
        warm_controller = IndexingController(db, cfg)
        warm_started = time.perf_counter()
        warm = warm_controller.index_run(run_id, force=True)
        warm_s = time.perf_counter() - warm_started
        cache_hits = warm_controller._last_ocr_outcome.cache_hits if warm_controller._last_ocr_outcome else 0
        warm_inferences = warm_controller._last_ocr_outcome.inferences if warm_controller._last_ocr_outcome else 0
    return {
        "case": name,
        "cold_s": round(cold_s, 2),
        "warm_s": round(warm_s, 2),
        "cold_coverage": cold.coverage_status,
        "warm_coverage": warm.coverage_status,
        "identity": identity,
        "identity_expected": expected_identity,
        "identity_exact_match": identity == expected_identity,
        "reference": expected_reference,
        "reference_found": reference > 0 if expected_reference else None,
        "ocr_text_token_recall": round(recall, 3),
        "warm_cache_hits": cache_hits,
        "warm_inferences": warm_inferences,
        "peak_rss_mb": round(_peak_rss_mb(), 1),
    }


def ocr_benchmarks() -> list[dict]:
    root = Path(tempfile.mkdtemp(prefix="stage3-bench-"))
    cases = []
    for rotation in (90, 180, 270):
        truth = build_rotated_titleblock_pdf(
            root / f"rotated-{rotation}.pdf", rotation=rotation
        )
        cases.append(
            _run_case(root, f"rotated_{rotation}", truth, "A-101", None)
        )
    skew = build_skewed_titleblock_pdf(root / "skewed.pdf", degrees=5.0)
    cases.append(_run_case(root, "skewed_5deg", skew, "A-101", None))
    mixed = build_mixed_rotated_titleblock_pdf(root / "mixed.pdf", rotation=90)
    cases.append(_run_case(root, "mixed_native_rotated_90", mixed, "A-101", None))
    reference = build_rotated_reference_raster(root / "ref.pdf", rotation=90)
    cases.append(_run_case(root, "rotated_reference", reference, None, "S-202"))
    return cases


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-ocr", action="store_true")
    args = parser.parse_args()
    payload = {
        "fusion": fusion_benchmarks(),
        "candidate_enumeration": candidate_enumeration_benchmark(),
    }
    if not args.skip_ocr:
        payload["real_ocr"] = ocr_benchmarks()
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
