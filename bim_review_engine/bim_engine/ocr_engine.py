"""Offline OCR engine adapter for engineering drawing evidence.

The adapter is intentionally narrow and isolated:

* it accepts an already-rendered page/region image plus its PDF transform;
* it returns raw text observations (text, polygon, confidence, orientation,
  provenance) and never writes findings, identities or graph edges;
* it lazy-loads RapidOCR/ONNX Runtime only when OCR is explicitly invoked;
* every model file is verified against the pinned manifest before inference;
* all models are loaded from local paths, so the runtime never downloads;
* a missing, corrupt or incompatible model fails closed with an explicit error.

Stage 1 does not call this module from the default extraction/index/detection
pipeline. The feature flag remains OFF and the existing V1/V2 behaviour is
unchanged.
"""

from __future__ import annotations

import gc
import hashlib
import json
import math
import sys
import threading
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Mapping, Protocol, Sequence, runtime_checkable

from . import ocr_model_approval as approved
from .ocr_policy import normalize_observation_text

RAPIDOCR_REQUIRED_VERSION = "3.10.0"
ONNXRUNTIME_REQUIRED_VERSION = "1.31.0"
MAX_DESKEW_DEGREES = 15.0
OCR_ENGINE_ID = "rapidocr"
OCR_MANIFEST_SCHEMA_VERSION = "1.0.0"
OCR_MODEL_DIR = Path(__file__).resolve().parent / "ocr_models"
OCR_MANIFEST_PATH = OCR_MODEL_DIR / "manifest.json"

# The engine emits raw observations only. These statuses describe the OCR
# operation, not engineering completeness.
OCR_STATUS_COMPLETED = "completed"
OCR_STATUS_EMPTY = "empty"


class OcrErrorCode(str, Enum):
    """Stable, machine-readable failure codes."""

    MODEL_MANIFEST_MISSING = "model_manifest_missing"
    MODEL_MANIFEST_INVALID = "model_manifest_invalid"
    MODEL_MISSING = "model_missing"
    MODEL_SIZE_MISMATCH = "model_size_mismatch"
    MODEL_HASH_MISMATCH = "model_hash_mismatch"
    MODEL_INCOMPATIBLE = "model_incompatible"
    MODEL_BUNDLE_UNAPPROVED = "model_bundle_unapproved"
    MODEL_DIR_UNAPPROVED = "model_dir_unapproved"
    BACKEND_UNAVAILABLE = "backend_unavailable"
    IMAGE_INVALID = "image_invalid"
    BUDGET_EXCEEDED = "budget_exceeded"
    # CONSTRUCTION REVIEW-29: one native inference exceeded its hard wall-clock
    # budget and its isolated worker process was terminated. This is never a
    # successful or empty OCR region.
    INFERENCE_TIMEOUT = "inference_timeout"
    INFERENCE_FAILED = "inference_failed"
    INVALID_REQUEST = "invalid_request"


class OcrEngineError(RuntimeError):
    """One explicit OCR failure. Callers must not treat this as empty text."""

    def __init__(
        self,
        code: OcrErrorCode | str,
        message: str,
        *,
        detail: Mapping[str, Any] | None = None,
    ) -> None:
        self.code = OcrErrorCode(code) if not isinstance(code, OcrErrorCode) else code
        self.message = message
        self.detail = dict(detail or {})
        super().__init__(f"{self.code.value}: {message}")

    def to_dict(self) -> dict:
        return {
            "code": self.code.value,
            "message": self.message,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class OcrModelSpec:
    key: str
    model_id: str
    file: str
    sha256: str
    size_bytes: int
    task: str
    format: str = "onnx"

    def to_dict(self) -> dict:
        return {
            "key": self.key,
            "model_id": self.model_id,
            "file": self.file,
            "sha256": self.sha256,
            "size_bytes": self.size_bytes,
            "task": self.task,
            "format": self.format,
        }


@dataclass(frozen=True)
class OcrModelManifest:
    """The pinned, versioned model manifest."""

    manifest_version: str
    manifest_id: str
    engine_id: str
    engine_version: str
    runtime: str
    runtime_version: str
    execution_provider: str
    models: Mapping[str, OcrModelSpec]
    raw: Mapping[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def load(cls, path: str | Path) -> "OcrModelManifest":
        manifest_path = Path(path)
        if not manifest_path.is_file():
            raise OcrEngineError(
                OcrErrorCode.MODEL_MANIFEST_MISSING,
                f"OCR model manifest not found: {manifest_path}",
                detail={"path": str(manifest_path)},
            )
        try:
            raw = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise OcrEngineError(
                OcrErrorCode.MODEL_MANIFEST_INVALID,
                f"OCR model manifest is unreadable: {manifest_path}",
                detail={"path": str(manifest_path), "error": str(exc)},
            ) from exc

        try:
            manifest_version = str(raw["manifest_version"])
            manifest_id = str(raw["manifest_id"])
            engine = raw["engine"]
            engine_id = str(engine["id"])
            engine_version = str(engine["version"])
            runtime = str(engine["runtime"])
            runtime_version = str(engine["runtime_version"])
            execution_provider = str(engine["execution_provider"])
            model_rows = raw["models"]
            if not isinstance(model_rows, dict) or not model_rows:
                raise ValueError("models must be a non-empty object")
            models: dict[str, OcrModelSpec] = {}
            for key, row in model_rows.items():
                if not isinstance(row, dict):
                    raise ValueError(f"model {key!r} must be an object")
                models[str(key)] = OcrModelSpec(
                    key=str(key),
                    model_id=str(row["model_id"]),
                    file=str(row["file"]),
                    sha256=str(row["sha256"]).upper(),
                    size_bytes=int(row["size_bytes"]),
                    task=str(row["task"]),
                    format=str(row.get("format", "onnx")),
                )
        except (KeyError, TypeError, ValueError) as exc:
            raise OcrEngineError(
                OcrErrorCode.MODEL_MANIFEST_INVALID,
                f"OCR model manifest is missing required fields: {manifest_path}",
                detail={"path": str(manifest_path), "error": str(exc)},
            ) from exc

        if manifest_version != OCR_MANIFEST_SCHEMA_VERSION:
            raise OcrEngineError(
                OcrErrorCode.MODEL_INCOMPATIBLE,
                f"Unsupported OCR manifest version {manifest_version!r}; "
                f"expected {OCR_MANIFEST_SCHEMA_VERSION!r}",
                detail={"manifest_version": manifest_version},
            )
        if engine_id != OCR_ENGINE_ID:
            raise OcrEngineError(
                OcrErrorCode.MODEL_INCOMPATIBLE,
                f"Manifest engine {engine_id!r} does not match adapter {OCR_ENGINE_ID!r}",
                detail={"engine_id": engine_id},
            )
        if engine_version != RAPIDOCR_REQUIRED_VERSION:
            raise OcrEngineError(
                OcrErrorCode.MODEL_INCOMPATIBLE,
                f"Manifest engine version {engine_version!r} does not match "
                f"the pinned adapter version {RAPIDOCR_REQUIRED_VERSION!r}",
                detail={"engine_version": engine_version},
            )
        if runtime != "onnxruntime" or runtime_version != ONNXRUNTIME_REQUIRED_VERSION:
            raise OcrEngineError(
                OcrErrorCode.MODEL_INCOMPATIBLE,
                "Manifest runtime is not the pinned ONNX Runtime version",
                detail={
                    "runtime": runtime,
                    "runtime_version": runtime_version,
                    "expected": ONNXRUNTIME_REQUIRED_VERSION,
                },
            )

        return cls(
            manifest_version=manifest_version,
            manifest_id=manifest_id,
            engine_id=engine_id,
            engine_version=engine_version,
            runtime=runtime,
            runtime_version=runtime_version,
            execution_provider=execution_provider,
            models=models,
            raw=raw,
        )

    @property
    def bundle_model_id(self) -> str:
        """Human-readable identity of the complete model bundle."""

        return "+".join(
            self.models[key].model_id
            for key in ("det", "rec", "cls")
            if key in self.models
        )

    @property
    def composite_model_sha256(self) -> str:
        """Stable digest of the complete model identity, for cache keys."""

        payload = "|".join(
            [
                self.manifest_id,
                self.engine_id,
                self.engine_version,
                self.runtime,
                self.runtime_version,
                *(
                    f"{key}:{spec.sha256}"
                    for key, spec in sorted(self.models.items())
                ),
            ]
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest().upper()

    def model_path(self, model_dir: str | Path, key: str) -> Path:
        spec = self.models.get(key)
        if spec is None:
            raise OcrEngineError(
                OcrErrorCode.MODEL_MANIFEST_INVALID,
                f"Manifest has no {key!r} model",
                detail={"model_dir": str(model_dir)},
            )
        root = Path(model_dir).resolve()
        relative = Path(spec.file)
        if relative.is_absolute() or ".." in relative.parts:
            raise OcrEngineError(
                OcrErrorCode.MODEL_MANIFEST_INVALID,
                f"Model path must be a relative path inside the model directory: {spec.file!r}",
                detail={"model": key, "file": spec.file},
            )
        path = (root / relative).resolve()
        if root != path and root not in path.parents:
            raise OcrEngineError(
                OcrErrorCode.MODEL_MANIFEST_INVALID,
                f"Model path escapes the model directory: {spec.file!r}",
                detail={"model": key, "file": spec.file},
            )
        return path

    def verify(self, model_dir: str | Path) -> tuple[OcrModelSpec, ...]:
        """Verify every pinned file; fail closed on the first defect."""

        verified: list[OcrModelSpec] = []
        for key, spec in sorted(self.models.items()):
            path = self.model_path(model_dir, key)
            if not path.is_file():
                raise OcrEngineError(
                    OcrErrorCode.MODEL_MISSING,
                    f"Required OCR model is missing: {path}",
                    detail={
                        "model": key,
                        "model_id": spec.model_id,
                        "path": str(path),
                    },
                )
            actual_size = path.stat().st_size
            if actual_size != spec.size_bytes:
                raise OcrEngineError(
                    OcrErrorCode.MODEL_SIZE_MISMATCH,
                    f"OCR model {spec.model_id!r} has size {actual_size}, "
                    f"expected {spec.size_bytes}",
                    detail={
                        "model": key,
                        "model_id": spec.model_id,
                        "path": str(path),
                        "actual_size": actual_size,
                        "expected_size": spec.size_bytes,
                    },
                )
            digest = _sha256_file(path)
            if digest != spec.sha256:
                raise OcrEngineError(
                    OcrErrorCode.MODEL_HASH_MISMATCH,
                    f"OCR model {spec.model_id!r} failed SHA-256 verification",
                    detail={
                        "model": key,
                        "model_id": spec.model_id,
                        "path": str(path),
                        "actual_sha256": digest,
                        "expected_sha256": spec.sha256,
                    },
                )
            verified.append(spec)
        return tuple(verified)


def _frozen_build() -> bool:
    return bool(getattr(sys, "frozen", False))


def _frozen_model_dir_error(model_dir: str | Path) -> OcrEngineError | None:
    """Refuse any non-bundled model directory in a frozen build.

    The qualification gate already refuses an explicit override, but the loader
    enforces the same authority independently so a direct ``OcrEngine`` caller
    cannot bypass it.  Only the package's own ``ocr_models`` directory is ever
    loaded by a frozen engine.
    """

    if not _frozen_build():
        return None
    resolved = Path(model_dir).resolve()
    approved_dir = OCR_MODEL_DIR.resolve()
    if resolved != approved_dir:
        return OcrEngineError(
            OcrErrorCode.MODEL_DIR_UNAPPROVED,
            "The frozen OCR engine may only load its bundled approved model directory",
            detail={"requested": str(resolved), "approved": str(approved_dir)},
        )
    return None


def _approved_bundle_error(manifest: OcrModelManifest) -> OcrEngineError | None:
    """Compare a loaded manifest with the compiled approval record.

    The bundled ``manifest.json`` is editable.  A frozen engine therefore
    re-verifies the manifest identity and the three model identities/digests
    against the compiled record immediately before constructing the inference
    backend.  This closes the check-then-use gap between qualification and
    loading: a model + manifest rewritten together after qualification still
    fails here.
    """

    if not _frozen_build():
        return None
    problems: list[str] = []
    if manifest.manifest_version != approved.APPROVED_OCR_MANIFEST_VERSION:
        problems.append("manifest_version")
    if manifest.manifest_id != approved.APPROVED_OCR_MANIFEST_ID:
        problems.append("manifest_id")
    if manifest.engine_id != approved.APPROVED_OCR_ENGINE_ID:
        problems.append("engine_id")
    if manifest.engine_version != approved.APPROVED_OCR_ENGINE_VERSION:
        problems.append("engine_version")
    if manifest.runtime != approved.APPROVED_OCR_RUNTIME:
        problems.append("runtime")
    if manifest.runtime_version != approved.APPROVED_OCR_RUNTIME_VERSION:
        problems.append("runtime_version")
    if manifest.execution_provider != approved.APPROVED_OCR_EXECUTION_PROVIDER:
        problems.append("execution_provider")
    if str(manifest.composite_model_sha256).upper() != approved.APPROVED_OCR_COMPOSITE_SHA256:
        problems.append("composite_model_sha256")
    if set(manifest.models) != set(approved.APPROVED_OCR_MODELS):
        problems.append("model_keys")
    else:
        for key, expected in approved.APPROVED_OCR_MODELS.items():
            actual = manifest.models[key]
            for field_name in ("model_id", "file", "sha256", "size_bytes", "task", "format"):
                actual_value = getattr(actual, field_name)
                if field_name == "sha256":
                    actual_value = str(actual_value).upper()
                if actual_value != expected[field_name]:
                    problems.append(f"{key}.{field_name}")
    if not problems:
        return None
    return OcrEngineError(
        OcrErrorCode.MODEL_BUNDLE_UNAPPROVED,
        "The OCR model manifest does not match the compiled approval record",
        detail={"mismatches": problems[:16], "truncated": len(problems) > 16},
    )


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


@dataclass(frozen=True)
class OcrImage:
    """One rendered image plus the exact transform back to PDF points.

    ``pixels`` is an ``H x W x C`` uint8 array (or 2-D grayscale). The default
    channel order is RGB, matching the existing PyMuPDF/renderer path; the
    adapter converts to BGR for RapidOCR. ``clip`` is in the page's *unrotated*
    PDF coordinate space, matching ``visual_rendering`` after rotation
    neutralisation.
    """

    pixels: Any
    clip: tuple[float, float, float, float]
    page_uid: str = ""
    page_index: int | None = None
    page_width_pt: float | None = None
    page_height_pt: float | None = None
    rotation: int = 0
    dpi: float = 200.0
    render_id: str = ""
    channel_order: str = "rgb"
    image_sha256: str = ""

    def __post_init__(self) -> None:
        if len(self.clip) != 4:
            raise OcrEngineError(
                OcrErrorCode.IMAGE_INVALID,
                "Image clip must contain four PDF coordinates",
            )
        x0, y0, x1, y1 = (float(v) for v in self.clip)
        if x1 < x0 or y1 < y0:
            raise OcrEngineError(
                OcrErrorCode.IMAGE_INVALID,
                "Image clip must be ordered x0<=x1, y0<=y1",
                detail={"clip": [x0, y0, x1, y1]},
            )
        if self.dpi <= 0:
            raise OcrEngineError(
                OcrErrorCode.IMAGE_INVALID,
                f"Image dpi must be positive, got {self.dpi}",
            )
        if self.channel_order not in ("rgb", "bgr", "gray"):
            raise OcrEngineError(
                OcrErrorCode.IMAGE_INVALID,
                f"Unsupported channel order {self.channel_order!r}",
            )

    @property
    def zoom(self) -> float:
        return float(self.dpi) / 72.0

    @property
    def width_pt(self) -> float:
        return float(self.clip[2]) - float(self.clip[0])

    @property
    def height_pt(self) -> float:
        return float(self.clip[3]) - float(self.clip[1])

    def pixel_to_pdf(self, px: float, py: float) -> tuple[float, float]:
        """Map a pixel in this image to the stored PDF coordinate space."""

        return (float(self.clip[0]) + float(px) / self.zoom, float(self.clip[1]) + float(py) / self.zoom)

    def pdf_to_pixel(self, x: float, y: float) -> tuple[float, float]:
        return ((float(x) - float(self.clip[0])) * self.zoom, (float(y) - float(self.clip[1])) * self.zoom)

    @classmethod
    def from_rendered_image(
        cls,
        rendered: Any,
        *,
        pixels: Any | None = None,
        channel_order: str = "rgb",
    ) -> "OcrImage":
        """Build from the existing ``visual_rendering.RenderedImage``.

        This reuses the renderer's verified clip/zoom/rotation metadata instead
        of recomputing a second coordinate system.
        """

        if pixels is None:
            pixels = load_rgb_pixels(rendered.image_bytes)
        return cls(
            pixels=pixels,
            clip=tuple(float(v) for v in rendered.clip),  # type: ignore[arg-type]
            page_uid=str(getattr(rendered, "page_uid", "")),
            page_index=getattr(rendered, "page_index", None),
            page_width_pt=float(getattr(rendered, "page_width", 0.0)) or None,
            page_height_pt=float(getattr(rendered, "page_height", 0.0)) or None,
            rotation=int(getattr(rendered, "rotation", 0) or 0),
            dpi=float(getattr(rendered, "dpi", 200.0)),
            render_id=str(getattr(rendered, "image_sha256", "")),
            channel_order=channel_order,
            image_sha256=str(getattr(rendered, "image_sha256", "")),
        )


def load_rgb_pixels(image_bytes: bytes) -> Any:
    """Decode PNG/JPEG bytes into an RGB uint8 array (lazy Pillow import)."""

    try:
        from io import BytesIO

        import numpy as np
        from PIL import Image
    except ImportError as exc:  # pragma: no cover - exercised only without OCR stack
        raise OcrEngineError(
            OcrErrorCode.BACKEND_UNAVAILABLE,
            "Pillow and NumPy are required to decode OCR images",
            detail={"error": str(exc)},
        ) from exc
    with Image.open(BytesIO(image_bytes)) as image:
        return np.asarray(image.convert("RGB"))


@dataclass(frozen=True)
class OcrRequest:
    """One narrow OCR invocation on an already-rendered region."""

    image: OcrImage
    region_id: str
    role: str = "unknown"
    source_file_sha256: str = ""
    preprocessing: str = "none"
    preprocessing_version: str = "ocr-preprocess-1"
    pre_rotation_degrees: int = 0
    # Bounded deskew for scanned drawings. The rendered crop is rotated by this
    # angle (PIL, expanded canvas) before inference and every polygon is mapped
    # back through the exact inverse transform.
    deskew_degrees: float = 0.0
    language: str = "ch"  # PP-OCRv6 small uses the multilingual recognizer

    def __post_init__(self) -> None:
        if not self.region_id:
            raise OcrEngineError(
                OcrErrorCode.INVALID_REQUEST, "OCR request requires a region_id"
            )
        if self.pre_rotation_degrees % 90 != 0:
            raise OcrEngineError(
                OcrErrorCode.INVALID_REQUEST,
                "pre_rotation_degrees must be a multiple of 90",
                detail={"pre_rotation_degrees": self.pre_rotation_degrees},
            )
        deskew = float(self.deskew_degrees)
        if not math.isfinite(deskew) or abs(deskew) > MAX_DESKEW_DEGREES:
            raise OcrEngineError(
                OcrErrorCode.INVALID_REQUEST,
                f"deskew_degrees must be finite and within +/-{MAX_DESKEW_DEGREES}",
                detail={"deskew_degrees": self.deskew_degrees},
            )


@dataclass(frozen=True)
class RawOcrLine:
    """Backend-neutral raw line before coordinate mapping."""

    text: str
    confidence: float
    box: tuple[tuple[float, float], ...]


@dataclass(frozen=True)
class OcrLine:
    """One mapped OCR observation in PDF coordinates."""

    raw_text: str
    normalized_text: str
    polygon: tuple[tuple[float, float], ...]
    bbox: tuple[float, float, float, float]
    pixel_polygon: tuple[tuple[float, float], ...]
    confidence: float
    line_index: int
    orientation: int
    region_id: str
    parent_observation_id: str | None = None

    def to_dict(self) -> dict:
        return {
            "raw_text": self.raw_text,
            "normalized_text": self.normalized_text,
            "polygon": [list(p) for p in self.polygon],
            "bbox": list(self.bbox),
            "pixel_polygon": [list(p) for p in self.pixel_polygon],
            "confidence": self.confidence,
            "line_index": self.line_index,
            "orientation": self.orientation,
            "region_id": self.region_id,
            "parent_observation_id": self.parent_observation_id,
        }

    @classmethod
    def from_dict(cls, row: Mapping[str, Any]) -> "OcrLine":
        return cls(
            raw_text=str(row["raw_text"]),
            normalized_text=str(row.get("normalized_text", "")),
            polygon=tuple(tuple(float(v) for v in p) for p in row["polygon"]),
            bbox=tuple(float(v) for v in row["bbox"]),  # type: ignore[arg-type]
            pixel_polygon=tuple(
                tuple(float(v) for v in p) for p in row.get("pixel_polygon", [])
            ),
            confidence=float(row["confidence"]),
            line_index=int(row["line_index"]),
            orientation=int(row.get("orientation", 0)),
            region_id=str(row["region_id"]),
            parent_observation_id=row.get("parent_observation_id"),
        )


@dataclass(frozen=True)
class OcrResult:
    """The complete, explicit result of one OCR invocation."""

    region_id: str
    page_uid: str
    source_file_sha256: str
    render_id: str
    lines: tuple[OcrLine, ...]
    engine: str
    engine_version: str
    manifest_id: str
    model_sha256: str
    preprocessing: str
    preprocessing_version: str
    elapsed_ms: float
    image_width: int
    image_height: int
    rotation: int
    deskew_degrees: float = 0.0
    model_id: str = ""
    status: str = OCR_STATUS_COMPLETED
    warnings: tuple[str, ...] = ()

    @property
    def line_count(self) -> int:
        return len(self.lines)

    @property
    def text(self) -> str:
        return "\n".join(line.raw_text for line in self.lines)

    def to_dict(self) -> dict:
        return {
            "region_id": self.region_id,
            "page_uid": self.page_uid,
            "source_file_sha256": self.source_file_sha256,
            "render_id": self.render_id,
            "lines": [line.to_dict() for line in self.lines],
            "engine": self.engine,
            "engine_version": self.engine_version,
            "manifest_id": self.manifest_id,
            "model_sha256": self.model_sha256,
            "model_id": self.model_id,
            "preprocessing": self.preprocessing,
            "preprocessing_version": self.preprocessing_version,
            "elapsed_ms": self.elapsed_ms,
            "image_width": self.image_width,
            "image_height": self.image_height,
            "rotation": self.rotation,
            "deskew_degrees": self.deskew_degrees,
            "status": self.status,
            "warnings": list(self.warnings),
        }

    @classmethod
    def from_dict(cls, row: Mapping[str, Any]) -> "OcrResult":
        return cls(
            region_id=str(row["region_id"]),
            page_uid=str(row.get("page_uid", "")),
            source_file_sha256=str(row.get("source_file_sha256", "")),
            render_id=str(row.get("render_id", "")),
            lines=tuple(OcrLine.from_dict(line) for line in row.get("lines", [])),
            engine=str(row.get("engine", OCR_ENGINE_ID)),
            engine_version=str(row.get("engine_version", RAPIDOCR_REQUIRED_VERSION)),
            manifest_id=str(row.get("manifest_id", "")),
            model_sha256=str(row.get("model_sha256", "")),
            preprocessing=str(row.get("preprocessing", "none")),
            preprocessing_version=str(row.get("preprocessing_version", "")),
            elapsed_ms=float(row.get("elapsed_ms", 0.0)),
            image_width=int(row.get("image_width", 0)),
            image_height=int(row.get("image_height", 0)),
            rotation=int(row.get("rotation", 0)),
            deskew_degrees=float(row.get("deskew_degrees", 0.0)),
            model_id=str(row.get("model_id", "")),
            status=str(row.get("status", OCR_STATUS_COMPLETED)),
            warnings=tuple(str(w) for w in row.get("warnings", [])),
        )


@dataclass(frozen=True)
class OcrEngineConfig:
    """Resource and runtime limits for one OCR engine instance."""

    model_dir: Path | None = None
    manifest_path: Path | None = None
    num_threads: int = 4
    inter_op_threads: int = 1
    max_side_len: int = 2000
    max_image_pixels: int = 16_000_000
    min_confidence: float = 0.0
    max_lines: int = 4000
    use_cls: bool = True
    serialize: bool = True
    log_level: str = "error"
    verify_assets: bool = True

    def __post_init__(self) -> None:
        if self.num_threads < 1:
            raise ValueError("num_threads must be >= 1")
        if self.inter_op_threads < 1:
            raise ValueError("inter_op_threads must be >= 1")
        if self.max_side_len < 32:
            raise ValueError("max_side_len must be >= 32")
        if self.max_image_pixels < 1:
            raise ValueError("max_image_pixels must be >= 1")
        if self.max_lines < 1:
            raise ValueError("max_lines must be >= 1")
        if not (0.0 <= self.min_confidence <= 1.0):
            raise ValueError("min_confidence must be between 0 and 1")
        if self.model_dir is not None:
            object.__setattr__(self, "model_dir", Path(self.model_dir))
        if self.manifest_path is not None:
            object.__setattr__(self, "manifest_path", Path(self.manifest_path))

    def resolved_model_dir(self) -> Path:
        return Path(self.model_dir) if self.model_dir is not None else OCR_MODEL_DIR

    def resolved_manifest_path(self) -> Path:
        if self.manifest_path is not None:
            return Path(self.manifest_path)
        return self.resolved_model_dir() / "manifest.json"


@runtime_checkable
class OcrBackend(Protocol):
    """Minimal backend contract, intentionally independent of RapidOCR."""

    engine_id: str
    engine_version: str

    def recognize(self, pixels: Any) -> Sequence[RawOcrLine]:
        ...

    def close(self) -> None:
        ...


class RapidOcrBackend:
    """RapidOCR/ONNX Runtime backend using only explicit local model paths."""

    engine_id = OCR_ENGINE_ID
    engine_version = RAPIDOCR_REQUIRED_VERSION

    def __init__(self, manifest: OcrModelManifest, config: OcrEngineConfig) -> None:
        try:
            import numpy as np  # noqa: F401
            import rapidocr
        except ImportError as exc:
            raise OcrEngineError(
                OcrErrorCode.BACKEND_UNAVAILABLE,
                "RapidOCR/ONNX Runtime is not installed in this environment. "
                "Install the pinned OCR dependencies from requirements-ocr.txt.",
                detail={"error": str(exc)},
            ) from exc

        actual = getattr(rapidocr, "__version__", None)
        if actual and actual != RAPIDOCR_REQUIRED_VERSION:
            raise OcrEngineError(
                OcrErrorCode.MODEL_INCOMPATIBLE,
                f"Installed RapidOCR version {actual!r} does not match "
                f"the pinned {RAPIDOCR_REQUIRED_VERSION!r}",
                detail={"installed": actual, "expected": RAPIDOCR_REQUIRED_VERSION},
            )

        model_dir = config.resolved_model_dir()
        det = manifest.model_path(model_dir, "det")
        rec = manifest.model_path(model_dir, "rec")
        cls = manifest.model_path(model_dir, "cls")

        # Explicit model paths are the no-network guard: RapidOCR only enters
        # its download branch when model_path is None.
        params = {
            "Global.text_score": 0.0,
            "Global.log_level": config.log_level,
            "Global.max_side_len": int(config.max_side_len),
            "EngineConfig.onnxruntime.intra_op_num_threads": int(config.num_threads),
            "EngineConfig.onnxruntime.inter_op_num_threads": int(config.inter_op_threads),
            "EngineConfig.onnxruntime.enable_cpu_mem_arena": False,
            "EngineConfig.onnxruntime.use_cuda": False,
            "EngineConfig.onnxruntime.use_dml": False,
            "EngineConfig.onnxruntime.use_cann": False,
            "EngineConfig.onnxruntime.use_coreml": False,
            # The default RapidOCR config already selects PP-OCRv6 small
            # detection/recognition and the PP-OCRv4 mobile classifier. Only
            # explicit local paths and resource limits are overridden here.
            "Det.model_path": str(det),
            "Rec.model_path": str(rec),
            "Cls.model_path": str(cls),
        }
        self._rapid = rapidocr.RapidOCR(params=params)
        self._use_cls = bool(config.use_cls)

    def recognize(self, pixels: Any) -> Sequence[RawOcrLine]:
        try:
            result = self._rapid(
                pixels,
                use_det=True,
                use_cls=self._use_cls,
                use_rec=True,
                text_score=0.0,
            )
        except Exception as exc:  # RapidOCR raises several backend-specific types
            raise OcrEngineError(
                OcrErrorCode.INFERENCE_FAILED,
                "OCR inference failed",
                detail={"exception": type(exc).__name__, "error": str(exc)},
            ) from exc

        texts = getattr(result, "txts", None)
        scores = getattr(result, "scores", None)
        boxes = getattr(result, "boxes", None)
        if texts is None and boxes is None:
            return ()
        if texts is None or boxes is None or scores is None:
            raise OcrEngineError(
                OcrErrorCode.INFERENCE_FAILED,
                "OCR backend returned an incomplete result",
                detail={
                    "texts": texts is not None,
                    "scores": scores is not None,
                    "boxes": boxes is not None,
                },
            )

        lines: list[RawOcrLine] = []
        for text, score, box in zip(texts, scores, boxes):
            points = tuple((float(p[0]), float(p[1])) for p in box)
            lines.append(
                RawOcrLine(text=str(text), confidence=float(score), box=points)
            )
        return lines

    def close(self) -> None:
        # RapidOCR/ONNX Runtime expose no public close(); dropping the
        # references releases the sessions on the next collection.
        self._rapid = None


BackendFactory = Callable[[OcrModelManifest, OcrEngineConfig], OcrBackend]


class OcrEngine:
    """Lazy, reusable, fail-closed OCR adapter."""

    def __init__(
        self,
        config: OcrEngineConfig | None = None,
        *,
        manifest: OcrModelManifest | None = None,
        backend_factory: BackendFactory | None = None,
    ) -> None:
        self.config = config or OcrEngineConfig()
        error = _frozen_model_dir_error(self.config.resolved_model_dir())
        if error is not None:
            raise error
        self._manifest = manifest
        self._backend_factory = backend_factory
        self._backend: OcrBackend | None = None
        self._lock = threading.RLock()

    # -- lifecycle ---------------------------------------------------------
    @property
    def initialized(self) -> bool:
        return self._backend is not None

    @property
    def manifest(self) -> OcrModelManifest:
        if self._manifest is None:
            self._manifest = OcrModelManifest.load(self.config.resolved_manifest_path())
        return self._manifest

    def verify_models(self) -> tuple[OcrModelSpec, ...]:
        """Verify pinned files without importing or initialising the backend."""

        manifest = self.manifest
        if not self.config.verify_assets:
            approved_error = _approved_bundle_error(manifest)
            if approved_error is not None:
                raise approved_error
            return tuple(manifest.models.values())
        verified = manifest.verify(self.config.resolved_model_dir())
        approved_error = _approved_bundle_error(manifest)
        if approved_error is not None:
            raise approved_error
        return verified

    def initialize(self) -> None:
        """Lazily verify models and construct the inference session once."""

        with self._lock:
            if self._backend is not None:
                return
            manifest = self.manifest
            if self.config.verify_assets:
                manifest.verify(self.config.resolved_model_dir())
            approved_error = _approved_bundle_error(manifest)
            if approved_error is not None:
                raise approved_error
            factory = self._backend_factory or RapidOcrBackend
            self._backend = factory(manifest, self.config)

    def close(self) -> None:
        with self._lock:
            backend = self._backend
            self._backend = None
            if backend is not None:
                try:
                    backend.close()
                except Exception:  # pragma: no cover - defensive cleanup
                    pass
        gc.collect()

    def __enter__(self) -> "OcrEngine":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    # -- diagnostics -------------------------------------------------------
    def doctor(self) -> dict:
        """Report dependency/model readiness without initialising inference."""

        out: dict[str, Any] = {
            "engine": OCR_ENGINE_ID,
            "engine_version": RAPIDOCR_REQUIRED_VERSION,
            "runtime": "onnxruntime",
            "runtime_version": ONNXRUNTIME_REQUIRED_VERSION,
            "model_dir": str(self.config.resolved_model_dir()),
            "manifest_path": str(self.config.resolved_manifest_path()),
            "manifest_loaded": False,
            "manifest_id": None,
            "composite_model_sha256": None,
            "models_verified": False,
            "backend_available": False,
            "execution_provider": None,
            "onnxruntime_providers": [],
            "initialized": self.initialized,
            "resource_budget": {
                "num_threads": self.config.num_threads,
                "inter_op_threads": self.config.inter_op_threads,
                "max_side_len": self.config.max_side_len,
                "max_image_pixels": self.config.max_image_pixels,
                "max_lines": self.config.max_lines,
            },
            "models": [],
            "errors": [],
        }
        try:
            manifest = self.manifest
            out["manifest_loaded"] = True
            out["manifest_id"] = manifest.manifest_id
            out["composite_model_sha256"] = manifest.composite_model_sha256
            out["execution_provider"] = manifest.execution_provider
        except OcrEngineError as exc:
            out["errors"].append(exc.to_dict())
            return out
        approved_error = _approved_bundle_error(manifest)
        if approved_error is not None:
            out["errors"].append(approved_error.to_dict())
            return out
        try:
            verified = manifest.verify(self.config.resolved_model_dir())
            out["models_verified"] = True
            out["models"] = [
                {
                    **spec.to_dict(),
                    "verified": True,
                    "path": str(manifest.model_path(self.config.resolved_model_dir(), spec.key)),
                }
                for spec in verified
            ]
        except OcrEngineError as exc:
            out["errors"].append(exc.to_dict())
            out["models"] = [spec.to_dict() for spec in manifest.models.values()]
        try:
            import rapidocr  # noqa: F401
            import onnxruntime  # noqa: F401

            out["backend_available"] = True
            out["installed_rapidocr"] = getattr(rapidocr, "__version__", "unknown")
            out["installed_onnxruntime"] = getattr(onnxruntime, "__version__", "unknown")
            try:
                out["onnxruntime_providers"] = list(
                    onnxruntime.get_available_providers()
                )
            except Exception as exc:  # diagnostic only; never a false success
                out["errors"].append(
                    {
                        "code": OcrErrorCode.BACKEND_UNAVAILABLE.value,
                        "message": "could not enumerate ONNX Runtime providers",
                        "detail": {"error": type(exc).__name__},
                    }
                )
        except ImportError as exc:
            out["errors"].append(
                {
                    "code": OcrErrorCode.BACKEND_UNAVAILABLE.value,
                    "message": str(exc),
                    "detail": {},
                }
            )
        return out

    # -- inference ---------------------------------------------------------
    def recognize(self, request: OcrRequest) -> OcrResult:
        """Run one OCR request and return mapped observations.

        Inference is lazy and the session is reused. A failure raises an
        ``OcrEngineError``; it never returns an empty result that could be
        mistaken for a verified clean region.
        """

        if self.config.serialize:
            with self._lock:
                return self._recognize(request)
        return self._recognize(request)

    def _recognize(self, request: OcrRequest) -> OcrResult:
        image = request.image
        pixels, image_width, image_height = self._validate_image(image)
        self.initialize()
        assert self._backend is not None

        pre_rotation = int(request.pre_rotation_degrees) % 360
        deskew = float(request.deskew_degrees or 0.0)
        rotated = _rotate_pixels(pixels, pre_rotation)
        rotated_height, rotated_width = (int(v) for v in rotated.shape[:2])
        deskew_width, deskew_height = rotated_width, rotated_height
        if deskew:
            rotated = _deskew_pixels(rotated, deskew)
            deskew_height, deskew_width = (int(v) for v in rotated.shape[:2])
        started = time.perf_counter()
        raw_lines = self._backend.recognize(_to_bgr(rotated, image.channel_order))
        elapsed_ms = (time.perf_counter() - started) * 1000.0

        if len(raw_lines) > self.config.max_lines:
            raise OcrEngineError(
                OcrErrorCode.BUDGET_EXCEEDED,
                f"OCR produced {len(raw_lines)} lines, above the configured "
                f"limit {self.config.max_lines}",
                detail={"line_count": len(raw_lines), "max_lines": self.config.max_lines},
            )

        mapped: list[OcrLine] = []
        for index, raw in enumerate(raw_lines):
            if not raw.text.strip():
                continue
            if deskew:
                points = _inverse_deskew_points(
                    raw.box,
                    deskew,
                    rotated_width,
                    rotated_height,
                    deskew_width,
                    deskew_height,
                )
            else:
                points = raw.box
            pixel_polygon = _inverse_rotate_points(
                points,
                pre_rotation,
                image_width,
                image_height,
            )
            pdf_polygon = tuple(image.pixel_to_pdf(px, py) for px, py in pixel_polygon)
            bbox = _bbox(pdf_polygon)
            mapped.append(
                OcrLine(
                    raw_text=raw.text,
                    normalized_text=_normalize_text(raw.text),
                    polygon=pdf_polygon,
                    bbox=bbox,
                    pixel_polygon=pixel_polygon,
                    confidence=float(raw.confidence),
                    line_index=index,
                    orientation=pre_rotation,
                    region_id=request.region_id,
                )
            )

        # Deterministic reading order in PDF space: top-to-bottom, then
        # left-to-right. The raw backend order is preserved as a tie-break.
        mapped.sort(key=lambda line: (round(line.bbox[1], 2), round(line.bbox[0], 2), line.line_index))
        lines = tuple(
            OcrLine(
                raw_text=line.raw_text,
                normalized_text=line.normalized_text,
                polygon=line.polygon,
                bbox=line.bbox,
                pixel_polygon=line.pixel_polygon,
                confidence=line.confidence,
                line_index=index,
                orientation=line.orientation,
                region_id=line.region_id,
                parent_observation_id=line.parent_observation_id,
            )
            for index, line in enumerate(mapped)
        )

        manifest = self.manifest
        status = OCR_STATUS_COMPLETED if lines else OCR_STATUS_EMPTY
        warnings: list[str] = []
        low_confidence = [line for line in lines if line.confidence < self.config.min_confidence]
        if low_confidence:
            warnings.append(
                f"{len(low_confidence)} line(s) below confidence threshold "
                f"{self.config.min_confidence:.2f}"
            )
        if not lines:
            warnings.append("OCR produced no recognized text; region is unread")

        return OcrResult(
            region_id=request.region_id,
            page_uid=image.page_uid,
            source_file_sha256=request.source_file_sha256,
            render_id=image.render_id,
            lines=lines,
            engine=OCR_ENGINE_ID,
            engine_version=RAPIDOCR_REQUIRED_VERSION,
            manifest_id=manifest.manifest_id,
            model_sha256=manifest.composite_model_sha256,
            preprocessing=request.preprocessing,
            preprocessing_version=request.preprocessing_version,
            elapsed_ms=elapsed_ms,
            image_width=image_width,
            image_height=image_height,
            rotation=pre_rotation,
            deskew_degrees=deskew,
            model_id=manifest.bundle_model_id,
            status=status,
            warnings=tuple(warnings),
        )

    def _validate_image(self, image: OcrImage) -> tuple[Any, int, int]:
        try:
            import numpy as np
        except ImportError as exc:  # pragma: no cover
            raise OcrEngineError(
                OcrErrorCode.BACKEND_UNAVAILABLE,
                "NumPy is required for OCR image handling",
                detail={"error": str(exc)},
            ) from exc
        pixels = image.pixels
        if not isinstance(pixels, np.ndarray):
            raise OcrEngineError(
                OcrErrorCode.IMAGE_INVALID,
                "OCR image pixels must be a NumPy array",
                detail={"type": type(pixels).__name__},
            )
        if pixels.ndim not in (2, 3):
            raise OcrEngineError(
                OcrErrorCode.IMAGE_INVALID,
                "OCR image must be 2-D grayscale or 3-D color",
                detail={"shape": list(pixels.shape)},
            )
        if pixels.size == 0:
            raise OcrEngineError(OcrErrorCode.IMAGE_INVALID, "OCR image is empty")
        if pixels.dtype != np.uint8:
            raise OcrEngineError(
                OcrErrorCode.IMAGE_INVALID,
                "OCR image must be uint8",
                detail={"dtype": str(pixels.dtype)},
            )
        height, width = int(pixels.shape[0]), int(pixels.shape[1])
        if width * height > self.config.max_image_pixels:
            raise OcrEngineError(
                OcrErrorCode.BUDGET_EXCEEDED,
                f"OCR image is {width}x{height} = {width * height} pixels, above "
                f"the configured limit {self.config.max_image_pixels}",
                detail={
                    "width": width,
                    "height": height,
                    "pixels": width * height,
                    "max_image_pixels": self.config.max_image_pixels,
                },
            )
        return pixels, width, height


def _normalize_text(text: str) -> str:
    # One normalization contract shared with policy/fusion.
    return normalize_observation_text(text)


def _to_bgr(pixels: Any, channel_order: str) -> Any:
    import numpy as np

    if pixels.ndim == 2:
        return pixels
    if channel_order == "gray":
        return pixels
    if pixels.shape[2] == 1:
        return pixels[:, :, 0]
    if pixels.shape[2] >= 3:
        rgb = pixels[:, :, :3]
        return np.ascontiguousarray(rgb[:, :, ::-1]) if channel_order == "rgb" else pixels
    raise OcrEngineError(
        OcrErrorCode.IMAGE_INVALID,
        "Unsupported OCR image channel count",
        detail={"shape": list(pixels.shape)},
    )


def _deskew_pixels(pixels: Any, degrees: float) -> Any:
    """Rotate rendered pixels for bounded deskew (PIL, expanded canvas)."""

    try:
        import numpy as np
        from PIL import Image
    except ImportError as exc:  # pragma: no cover - OCR stack absent
        raise OcrEngineError(
            OcrErrorCode.BACKEND_UNAVAILABLE,
            "Pillow and NumPy are required for OCR deskew",
            detail={"error": str(exc)},
        ) from exc
    image = Image.fromarray(pixels)
    # ``rotate`` is counter-clockwise; the inverse mapping below mirrors it.
    rotated = image.rotate(
        float(degrees),
        resample=Image.BICUBIC,
        expand=True,
        fillcolor=255 if image.mode == "L" else (255, 255, 255),
    )
    return np.asarray(rotated)


def _inverse_deskew_points(
    points: Sequence[tuple[float, float]],
    degrees: float,
    src_width: int,
    src_height: int,
    dst_width: int,
    dst_height: int,
) -> tuple[tuple[float, float], ...]:
    """Map points from the deskewed canvas back to the quadrant-rotated frame."""

    if not degrees:
        return tuple((float(x), float(y)) for x, y in points)
    theta = math.radians(float(degrees))
    cos_t, sin_t = math.cos(theta), math.sin(theta)
    cx, cy = src_width / 2.0, src_height / 2.0
    cx2, cy2 = dst_width / 2.0, dst_height / 2.0
    out: list[tuple[float, float]] = []
    for x, y in points:
        dx, dy = float(x) - cx2, float(y) - cy2
        ox = cos_t * dx - sin_t * dy + cx
        oy = sin_t * dx + cos_t * dy + cy
        out.append((ox, oy))
    return tuple(out)


def _rotate_pixels(pixels: Any, degrees: int) -> Any:
    import numpy as np

    if degrees == 0:
        return pixels
    if degrees == 90:
        return np.ascontiguousarray(np.rot90(pixels, k=-1))
    if degrees == 180:
        return np.ascontiguousarray(np.rot90(pixels, k=2))
    if degrees == 270:
        return np.ascontiguousarray(np.rot90(pixels, k=1))
    raise OcrEngineError(
        OcrErrorCode.INVALID_REQUEST, f"Unsupported rotation {degrees}"
    )


def _inverse_rotate_points(
    points: Sequence[tuple[float, float]],
    degrees: int,
    width: int,
    height: int,
) -> tuple[tuple[float, float], ...]:
    """Map points from a pre-rotated image back to the original pixel frame."""

    degrees %= 360
    out: list[tuple[float, float]] = []
    for x, y in points:
        if degrees == 0:
            ox, oy = x, y
        elif degrees == 90:
            # Clockwise 90: new (x, y) came from old (y, height-1-x).
            ox, oy = y, (height - 1) - x
        elif degrees == 180:
            ox, oy = (width - 1) - x, (height - 1) - y
        elif degrees == 270:
            # Clockwise 270: new (x, y) came from old (width-1-y, x).
            ox, oy = (width - 1) - y, x
        else:  # pragma: no cover - guarded by OcrRequest
            raise OcrEngineError(
                OcrErrorCode.INVALID_REQUEST, f"Unsupported rotation {degrees}"
            )
        out.append((ox, oy))
    return tuple(out)


def _bbox(points: Sequence[tuple[float, float]]) -> tuple[float, float, float, float]:
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return (min(xs), min(ys), max(xs), max(ys))
