"""Shared CR29 test support (no pytest dependency).

Used by the focused tests and by the parent-death helper process. The fake
manifest is only for the isolated boundary tests; the real OCR tests continue to
use the pinned bundle.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from bim_engine.ocr_engine import (
    ONNXRUNTIME_REQUIRED_VERSION,
    OCR_ENGINE_ID,
    OCR_MANIFEST_SCHEMA_VERSION,
    RAPIDOCR_REQUIRED_VERSION,
    OcrEngine,
    OcrEngineConfig,
    OcrImage,
    OcrRequest,
)

TEST_BACKEND_SPEC = "tests._cr29_inference_backend:make_backend"

_FAKE_MODELS = {
    "det": "cr29-det.onnx",
    "rec": "cr29-rec.onnx",
    "cls": "cr29-cls.onnx",
}


def make_fake_manifest(root: Path) -> tuple[Path, Path]:
    root = Path(root)
    model_dir = root / "models"
    model_dir.mkdir(parents=True, exist_ok=True)
    models = {}
    for key, filename in _FAKE_MODELS.items():
        path = model_dir / filename
        path.write_bytes(b"cr29-test-model")
        models[key] = {
            "model_id": f"cr29-{key}",
            "file": filename,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest().upper(),
            "size_bytes": path.stat().st_size,
            "task": key,
            "format": "onnx",
        }
    manifest = {
        "manifest_version": OCR_MANIFEST_SCHEMA_VERSION,
        "manifest_id": "cr29-test-manifest",
        "engine": {
            "id": OCR_ENGINE_ID,
            "version": RAPIDOCR_REQUIRED_VERSION,
            "runtime": "onnxruntime",
            "runtime_version": ONNXRUNTIME_REQUIRED_VERSION,
            "execution_provider": "CPUExecutionProvider",
        },
        "models": models,
    }
    manifest_path = model_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return model_dir, manifest_path


def make_inner_engine(root: Path) -> OcrEngine:
    model_dir, manifest_path = make_fake_manifest(root)
    return OcrEngine(
        OcrEngineConfig(
            model_dir=model_dir,
            manifest_path=manifest_path,
            verify_assets=True,
        )
    )


def make_isolated(root: Path, *, backend_spec: str = TEST_BACKEND_SPEC, **kwargs):
    """Return ``(isolated_engine, scratch_dir)`` for the focused tests."""

    from bim_engine.ocr_worker import IsolatedOcrEngine

    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    inner = make_inner_engine(root)
    scratch = root / "scratch"
    scratch.mkdir(parents=True, exist_ok=True)
    # CR29-R3: the production child environment is a strict allowlist. Tests
    # that inject a controlled stall must pass their control flags explicitly
    # instead of relying on inherited parent environment.
    control_env = {
        name: value
        for name, value in os.environ.items()
        if str(name).upper().startswith("BIM_CR29_")
    }
    if control_env:
        existing = dict(kwargs.get("worker_env") or {})
        existing.update(control_env)
        kwargs["worker_env"] = existing
    engine = IsolatedOcrEngine(
        inner,
        backend_spec=backend_spec,
        scratch_dir_factory=lambda: scratch,
        **kwargs,
    )
    return engine, scratch


def make_request(
    *,
    page_uid: str = "cr29-page",
    region_id: str = "cr29-region",
    render_id: str = "cr29-render",
    width: int = 300,
    height: int = 200,
) -> OcrRequest:
    import numpy as np

    pixels = np.zeros((height, width, 3), dtype=np.uint8)
    image = OcrImage(
        pixels=pixels,
        clip=(0.0, 0.0, float(width), float(height)),
        page_uid=page_uid,
        page_index=0,
        page_width_pt=float(width),
        page_height_pt=float(height),
        rotation=0,
        dpi=72.0,
        render_id=render_id,
        channel_order="rgb",
        image_sha256=render_id,
    )
    return OcrRequest(
        image=image,
        region_id=region_id,
        role="body",
        source_file_sha256="a" * 64,
        preprocessing="none",
        preprocessing_version="ocr-preprocess-1",
        pre_rotation_degrees=0,
        deskew_degrees=0.0,
    )
