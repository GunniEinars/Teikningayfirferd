"""Strict runtime validation of the frozen OCR qualification record.

The frozen engine must not treat the presence of a file named
``QUALIFICATION_AUTHORIZED`` as authorization.  This module validates the
marker's content, binds it to the *approved* model bundle compiled into
``ocr_model_approval.py``, verifies the actual model bytes against the bundled
manifest and refuses path/links escapes.

The function is intentionally side-effect free and never imports RapidOCR, ONNX
Runtime, OpenCV or Pillow.  The optional runtime-component presence check only
uses :mod:`importlib.util`, so asking whether OCR is authorized cannot itself
load the OCR runtime.

See ``ocr_model_approval.py`` for the trust boundary and the documented threat
model.  This validator is an accidental-corruption / accidental-substitution
gate, not a cryptographic signature or an OS anti-tamper boundary.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import importlib.util
import json
import re
import stat
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

from . import ocr_model_approval as approved
from .ocr_engine import OcrEngineError, OcrModelManifest

# Windows FILE_ATTRIBUTE_REPARSE_POINT.  Checking it in addition to
# ``Path.is_symlink`` catches junctions as well as symbolic links.
_FILE_ATTRIBUTE_REPARSE_POINT = 0x0400
_MAX_MARKER_BYTES = 64 * 1024
_SHA256_RE = re.compile(r"^[0-9A-Fa-f]{64}$")
_COMMIT_RE = re.compile(r"^[0-9A-Fa-f]{7,64}$")


@dataclass(frozen=True)
class QualificationResult:
    """One deterministic authorization result plus traceable refusal detail."""

    authorized: bool
    code: str
    message: str
    detail: Mapping[str, Any] = field(default_factory=dict)
    marker_path: str | None = None
    marker_sha256: str | None = None
    manifest_id: str | None = None
    composite_model_sha256: str | None = None
    models: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "authorized": self.authorized,
            "code": self.code,
            "message": self.message,
            "detail": dict(self.detail),
            "marker_path": self.marker_path,
            "marker_sha256": self.marker_sha256,
            "manifest_id": self.manifest_id,
            "composite_model_sha256": self.composite_model_sha256,
            "models": list(self.models),
        }


class _QualificationRefusal(Exception):
    def __init__(self, code: str, message: str, **detail: Any) -> None:
        self.code = code
        self.message = message
        self.detail = dict(detail)
        super().__init__(f"{code}: {message}")


def default_model_dir() -> Path:
    return Path(__file__).resolve().parent / "ocr_models"


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def _is_reparse_point(path: Path) -> bool:
    try:
        info = path.lstat()
    except OSError:
        return False
    if stat.S_ISLNK(info.st_mode):
        return True
    return bool(
        getattr(info, "st_file_attributes", 0) & _FILE_ATTRIBUTE_REPARSE_POINT
    )


def _assert_no_reparse(path: Path, label: str, *, stop: Path | None = None) -> None:
    current = path
    while True:
        if _is_reparse_point(current):
            raise _QualificationRefusal(
                "ocr_qualification_path_escape",
                f"{label} is a symbolic link/junction, which is not permitted",
                path=str(current),
            )
        if stop is not None and current == stop:
            return
        parent = current.parent
        if parent == current:
            return
        current = parent


def _assert_regular_file(path: Path, label: str) -> None:
    if _is_reparse_point(path):
        raise _QualificationRefusal(
            "ocr_qualification_path_escape",
            f"{label} is a symbolic link/junction, which is not permitted",
            path=str(path),
        )
    if not path.is_file():
        raise _QualificationRefusal(
            "ocr_qualification_resource_missing",
            f"{label} is missing or is not a regular file",
            path=str(path),
        )


def _read_marker(marker_path: Path) -> dict[str, Any]:
    _assert_regular_file(marker_path, "OCR qualification marker")
    try:
        size = marker_path.stat().st_size
    except OSError as exc:
        raise _QualificationRefusal(
            "ocr_qualification_marker_invalid",
            "OCR qualification marker cannot be inspected",
            path=str(marker_path),
            error=str(exc),
        ) from exc
    if size <= 0:
        raise _QualificationRefusal(
            "ocr_qualification_marker_invalid",
            "OCR qualification marker is empty",
            path=str(marker_path),
            bytes=size,
        )
    if size > _MAX_MARKER_BYTES:
        raise _QualificationRefusal(
            "ocr_qualification_marker_invalid",
            "OCR qualification marker is unreasonably large",
            path=str(marker_path),
            bytes=size,
        )
    try:
        raw = marker_path.read_bytes()
        text = raw.decode("utf-8")
        data = json.loads(text)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise _QualificationRefusal(
            "ocr_qualification_marker_invalid",
            "OCR qualification marker is not valid readable JSON",
            path=str(marker_path),
            error=str(exc),
        ) from exc
    if not isinstance(data, dict):
        raise _QualificationRefusal(
            "ocr_qualification_marker_invalid",
            "OCR qualification marker must be a JSON object",
            path=str(marker_path),
        )
    return data


def _required_string(data: Mapping[str, Any], name: str, *, label: str) -> str:
    value = data.get(name)
    if not isinstance(value, str) or not value.strip():
        raise _QualificationRefusal(
            "ocr_qualification_marker_invalid",
            f"OCR qualification marker is missing a valid {label}",
            field=name,
        )
    return value.strip()


def _validate_marker_schema(
    data: Mapping[str, Any],
) -> tuple[dict[str, dict[str, Any]], str]:
    if data.get("kind") != approved.QUALIFICATION_MARKER_KIND:
        raise _QualificationRefusal(
            "ocr_qualification_marker_invalid",
            "OCR qualification marker kind is not recognized",
            expected=approved.QUALIFICATION_MARKER_KIND,
            actual=data.get("kind"),
        )
    if data.get("marker_version") != approved.QUALIFICATION_MARKER_VERSION:
        raise _QualificationRefusal(
            "ocr_qualification_marker_invalid",
            "OCR qualification marker version is not supported",
            expected=approved.QUALIFICATION_MARKER_VERSION,
            actual=data.get("marker_version"),
        )
    if data.get("build_switch") not in approved.QUALIFICATION_BUILD_SWITCHES:
        raise _QualificationRefusal(
            "ocr_qualification_marker_invalid",
            "OCR qualification marker was not created by an explicit OCR build switch",
            expected=list(approved.QUALIFICATION_BUILD_SWITCHES),
            actual=data.get("build_switch"),
        )
    for field_name, label in (
        ("qualification_id", "qualification id"),
        ("build_id", "build id"),
        ("created_at_utc", "creation timestamp"),
    ):
        _required_string(data, field_name, label=label)
    source_commit = _required_string(data, "source_commit", label="source commit")
    if not _COMMIT_RE.match(source_commit):
        raise _QualificationRefusal(
            "ocr_qualification_marker_invalid",
            "OCR qualification marker source commit is not a commit hash",
            source_commit=source_commit,
        )

    manifest_id = _required_string(data, "manifest_id", label="manifest id")
    composite = _required_string(
        data, "composite_model_sha256", label="composite model digest"
    ).upper()
    if not _SHA256_RE.match(composite):
        raise _QualificationRefusal(
            "ocr_qualification_marker_invalid",
            "OCR qualification marker composite digest is not SHA-256",
            composite_model_sha256=composite,
        )
    if manifest_id != approved.APPROVED_OCR_MANIFEST_ID:
        raise _QualificationRefusal(
            "ocr_qualification_manifest_unapproved",
            "OCR qualification marker names a manifest that is not approved",
            expected=approved.APPROVED_OCR_MANIFEST_ID,
            actual=manifest_id,
        )
    if composite != approved.APPROVED_OCR_COMPOSITE_SHA256:
        raise _QualificationRefusal(
            "ocr_qualification_payload_mismatch",
            "OCR qualification marker composite digest does not match the approved model bundle",
            expected=approved.APPROVED_OCR_COMPOSITE_SHA256,
            actual=composite,
        )

    if data.get("engine") != approved.APPROVED_OCR_ENGINE_ID:
        raise _QualificationRefusal(
            "ocr_qualification_payload_mismatch",
            "OCR qualification marker engine is not the approved engine",
            expected=approved.APPROVED_OCR_ENGINE_ID,
            actual=data.get("engine"),
        )
    if data.get("engine_version") != approved.APPROVED_OCR_ENGINE_VERSION:
        raise _QualificationRefusal(
            "ocr_qualification_payload_mismatch",
            "OCR qualification marker engine version is not approved",
            expected=approved.APPROVED_OCR_ENGINE_VERSION,
            actual=data.get("engine_version"),
        )
    if data.get("runtime") != approved.APPROVED_OCR_RUNTIME:
        raise _QualificationRefusal(
            "ocr_qualification_payload_mismatch",
            "OCR qualification marker runtime is not approved",
            expected=approved.APPROVED_OCR_RUNTIME,
            actual=data.get("runtime"),
        )
    if data.get("runtime_version") != approved.APPROVED_OCR_RUNTIME_VERSION:
        raise _QualificationRefusal(
            "ocr_qualification_payload_mismatch",
            "OCR qualification marker runtime version is not approved",
            expected=approved.APPROVED_OCR_RUNTIME_VERSION,
            actual=data.get("runtime_version"),
        )
    if (
        data.get("execution_provider")
        != approved.APPROVED_OCR_EXECUTION_PROVIDER
    ):
        raise _QualificationRefusal(
            "ocr_qualification_payload_mismatch",
            "OCR qualification marker execution provider is not the approved CPU provider",
            expected=approved.APPROVED_OCR_EXECUTION_PROVIDER,
            actual=data.get("execution_provider"),
        )

    engine_digest = _required_string(
        data, "engine_executable_sha256", label="engine executable digest"
    ).upper()
    if not _SHA256_RE.match(engine_digest):
        raise _QualificationRefusal(
            "ocr_qualification_marker_invalid",
            "OCR qualification marker engine executable digest is not SHA-256",
            engine_executable_sha256=engine_digest,
        )
    manifest_version = data.get("manifest_version")
    if manifest_version is not None and manifest_version != approved.APPROVED_OCR_MANIFEST_VERSION:
        raise _QualificationRefusal(
            "ocr_qualification_payload_mismatch",
            "OCR qualification marker manifest version is not approved",
            expected=approved.APPROVED_OCR_MANIFEST_VERSION,
            actual=manifest_version,
        )

    raw_models = data.get("models")
    if not isinstance(raw_models, list) or len(raw_models) != len(
        approved.APPROVED_OCR_MODELS
    ):
        raise _QualificationRefusal(
            "ocr_qualification_marker_invalid",
            "OCR qualification marker must list exactly the approved models",
            expected=sorted(approved.APPROVED_OCR_MODELS),
            count=len(raw_models) if isinstance(raw_models, list) else None,
        )
    marker_models: dict[str, dict[str, Any]] = {}
    for entry in raw_models:
        if not isinstance(entry, dict):
            raise _QualificationRefusal(
                "ocr_qualification_marker_invalid",
                "OCR qualification marker model entry must be an object",
            )
        key = entry.get("key")
        if not isinstance(key, str):
            raise _QualificationRefusal(
                "ocr_qualification_marker_invalid",
                "OCR qualification marker model key must be a string",
            )
        if key not in approved.APPROVED_OCR_MODELS:
            raise _QualificationRefusal(
                "ocr_qualification_payload_mismatch",
                "OCR qualification marker contains an unapproved model key",
                key=key,
                expected=sorted(approved.APPROVED_OCR_MODELS),
            )
        if key in marker_models:
            raise _QualificationRefusal(
                "ocr_qualification_marker_invalid",
                "OCR qualification marker repeats a model key",
                key=key,
            )
        expected = approved.APPROVED_OCR_MODELS[key]
        for field_name in ("model_id", "file"):
            if entry.get(field_name) != expected[field_name]:
                raise _QualificationRefusal(
                    "ocr_qualification_payload_mismatch",
                    f"OCR qualification marker model {field_name} is not approved",
                    key=key,
                    field=field_name,
                    expected=expected[field_name],
                    actual=entry.get(field_name),
                )
        digest = str(entry.get("sha256") or "").upper()
        if digest != expected["sha256"]:
            raise _QualificationRefusal(
                "ocr_qualification_payload_mismatch",
                "OCR qualification marker model digest is not approved",
                key=key,
                expected=expected["sha256"],
                actual=digest,
            )
        size_bytes = entry.get("size_bytes")
        if size_bytes != expected["size_bytes"]:
            raise _QualificationRefusal(
                "ocr_qualification_payload_mismatch",
                "OCR qualification marker model size is not approved",
                key=key,
                expected=expected["size_bytes"],
                actual=size_bytes,
            )
        marker_models[key] = entry
    return marker_models, engine_digest


def _validate_license_files(model_dir: Path) -> None:
    license_path = model_dir / approved.APPROVED_OCR_LICENSE_FILE
    notice_path = model_dir / approved.APPROVED_OCR_NOTICE_FILE
    _assert_regular_file(license_path, "OCR Apache-2.0 licence")
    _assert_regular_file(notice_path, "OCR model notice")
    try:
        license_text = license_path.read_text(encoding="utf-8")
        notice_text = notice_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise _QualificationRefusal(
            "ocr_qualification_license_invalid",
            "OCR licence/notice is unreadable",
            error=str(exc),
        ) from exc
    if (
        "Apache License" not in license_text
        or "Version 2.0" not in license_text
        or len(license_text.strip()) < 100
    ):
        raise _QualificationRefusal(
            "ocr_qualification_license_invalid",
            "OCR Apache-2.0 licence text is not valid",
            path=str(license_path),
        )
    if (
        "Apache" not in notice_text
        or "Version 2.0" not in notice_text
        or len(notice_text.strip()) < 100
    ):
        raise _QualificationRefusal(
            "ocr_qualification_license_invalid",
            "OCR model notice is not valid",
            path=str(notice_path),
        )


def _assert_model_allowlist(model_dir: Path) -> None:
    try:
        entries = list(model_dir.iterdir())
    except OSError as exc:
        raise _QualificationRefusal(
            "ocr_qualification_resource_missing",
            "OCR model directory cannot be read",
            path=str(model_dir),
            error=str(exc),
        ) from exc
    unexpected = sorted(
        entry.name
        for entry in entries
        if entry.name not in approved.APPROVED_OCR_MODEL_DIR_ENTRIES
    )
    if unexpected:
        raise _QualificationRefusal(
            "ocr_qualification_unexpected_resource",
            "OCR model directory contains an unexpected resource",
            path=str(model_dir),
            unexpected=unexpected,
        )
    models_dir = model_dir / "models"
    if not models_dir.is_dir():
        raise _QualificationRefusal(
            "ocr_qualification_resource_missing",
            "OCR model files directory is missing",
            path=str(models_dir),
        )
    _assert_no_reparse(models_dir, "OCR model files directory", stop=model_dir)
    expected = {
        Path(str(spec["file"])).name
        for spec in approved.APPROVED_OCR_MODELS.values()
    }
    try:
        actual = {entry.name for entry in models_dir.iterdir()}
    except OSError as exc:
        raise _QualificationRefusal(
            "ocr_qualification_resource_missing",
            "OCR model files directory cannot be read",
            path=str(models_dir),
            error=str(exc),
        ) from exc
    if actual != expected:
        raise _QualificationRefusal(
            "ocr_qualification_unexpected_resource",
            "OCR model files directory does not contain exactly the approved files",
            expected=sorted(expected),
            actual=sorted(actual),
        )


def _validate_manifest(model_dir: Path) -> OcrModelManifest:
    manifest_path = model_dir / "manifest.json"
    _assert_regular_file(manifest_path, "OCR model manifest")
    try:
        manifest = OcrModelManifest.load(manifest_path)
    except OcrEngineError as exc:
        raise _QualificationRefusal(
            "ocr_qualification_manifest_invalid",
            "Bundled OCR model manifest is invalid or incompatible",
            path=str(manifest_path),
            error=exc.message,
            error_code=exc.code.value,
        ) from exc

    if manifest.manifest_version != approved.APPROVED_OCR_MANIFEST_VERSION:
        raise _QualificationRefusal(
            "ocr_qualification_manifest_unapproved",
            "Bundled OCR manifest version is not approved",
            expected=approved.APPROVED_OCR_MANIFEST_VERSION,
            actual=manifest.manifest_version,
        )
    if manifest.manifest_id != approved.APPROVED_OCR_MANIFEST_ID:
        raise _QualificationRefusal(
            "ocr_qualification_manifest_unapproved",
            "Bundled OCR manifest id is not approved",
            expected=approved.APPROVED_OCR_MANIFEST_ID,
            actual=manifest.manifest_id,
        )
    if manifest.engine_id != approved.APPROVED_OCR_ENGINE_ID:
        raise _QualificationRefusal(
            "ocr_qualification_manifest_unapproved",
            "Bundled OCR manifest engine is not approved",
            expected=approved.APPROVED_OCR_ENGINE_ID,
            actual=manifest.engine_id,
        )
    if manifest.engine_version != approved.APPROVED_OCR_ENGINE_VERSION:
        raise _QualificationRefusal(
            "ocr_qualification_manifest_unapproved",
            "Bundled OCR manifest engine version is not approved",
            expected=approved.APPROVED_OCR_ENGINE_VERSION,
            actual=manifest.engine_version,
        )
    if manifest.runtime != approved.APPROVED_OCR_RUNTIME:
        raise _QualificationRefusal(
            "ocr_qualification_manifest_unapproved",
            "Bundled OCR manifest runtime is not approved",
            expected=approved.APPROVED_OCR_RUNTIME,
            actual=manifest.runtime,
        )
    if manifest.runtime_version != approved.APPROVED_OCR_RUNTIME_VERSION:
        raise _QualificationRefusal(
            "ocr_qualification_manifest_unapproved",
            "Bundled OCR manifest runtime version is not approved",
            expected=approved.APPROVED_OCR_RUNTIME_VERSION,
            actual=manifest.runtime_version,
        )
    if manifest.execution_provider != approved.APPROVED_OCR_EXECUTION_PROVIDER:
        raise _QualificationRefusal(
            "ocr_qualification_manifest_unapproved",
            "Bundled OCR manifest execution provider is not the approved CPU provider",
            expected=approved.APPROVED_OCR_EXECUTION_PROVIDER,
            actual=manifest.execution_provider,
        )

    if set(manifest.models) != set(approved.APPROVED_OCR_MODELS):
        raise _QualificationRefusal(
            "ocr_qualification_manifest_unapproved",
            "Bundled OCR manifest does not contain exactly the approved models",
            expected=sorted(approved.APPROVED_OCR_MODELS),
            actual=sorted(manifest.models),
        )
    for key, expected in approved.APPROVED_OCR_MODELS.items():
        actual = manifest.models[key]
        for field_name in (
            "model_id",
            "file",
            "sha256",
            "size_bytes",
            "task",
            "format",
        ):
            actual_value = getattr(actual, field_name)
            if field_name == "sha256":
                actual_value = str(actual_value).upper()
            if actual_value != expected[field_name]:
                raise _QualificationRefusal(
                    "ocr_qualification_manifest_unapproved",
                    f"Bundled OCR manifest {field_name} is not approved",
                    model=key,
                    field=field_name,
                    expected=expected[field_name],
                    actual=actual_value,
                )

    raw_engine = manifest.raw.get("engine") or {}
    if not isinstance(raw_engine, Mapping):
        raise _QualificationRefusal(
            "ocr_qualification_manifest_invalid",
            "Bundled OCR manifest engine block is not an object",
        )
    if raw_engine.get("deployment") != approved.APPROVED_OCR_ENGINE_DEPLOYMENT:
        raise _QualificationRefusal(
            "ocr_qualification_manifest_unapproved",
            "Bundled OCR manifest does not declare offline-bundled deployment",
            actual=raw_engine.get("deployment"),
        )
    if raw_engine.get("gpu") is not approved.APPROVED_OCR_ENGINE_GPU:
        raise _QualificationRefusal(
            "ocr_qualification_manifest_unapproved",
            "Bundled OCR manifest does not declare CPU-only deployment",
            actual=raw_engine.get("gpu"),
        )
    redistribution = manifest.raw.get("redistribution") or {}
    if not isinstance(redistribution, Mapping):
        raise _QualificationRefusal(
            "ocr_qualification_manifest_invalid",
            "Bundled OCR manifest redistribution block is not an object",
        )
    if redistribution.get("offline_only") is not approved.APPROVED_OCR_OFFLINE_ONLY:
        raise _QualificationRefusal(
            "ocr_qualification_manifest_unapproved",
            "Bundled OCR manifest does not declare offline-only use",
            actual=redistribution.get("offline_only"),
        )
    if (
        redistribution.get("runtime_downloads_allowed")
        is not approved.APPROVED_OCR_RUNTIME_DOWNLOADS_ALLOWED
    ):
        raise _QualificationRefusal(
            "ocr_qualification_manifest_unapproved",
            "Bundled OCR manifest permits runtime model downloads",
            actual=redistribution.get("runtime_downloads_allowed"),
        )
    licenses = manifest.raw.get("licenses") or {}
    if not isinstance(licenses, Mapping):
        raise _QualificationRefusal(
            "ocr_qualification_manifest_invalid",
            "Bundled OCR manifest licenses block is not an object",
        )
    if licenses.get("engine_license_file") != approved.APPROVED_OCR_LICENSE_FILE:
        raise _QualificationRefusal(
            "ocr_qualification_manifest_unapproved",
            "Bundled OCR manifest does not name the approved engine licence file",
            actual=licenses.get("engine_license_file"),
        )
    if licenses.get("model_notice_file") != approved.APPROVED_OCR_NOTICE_FILE:
        raise _QualificationRefusal(
            "ocr_qualification_manifest_unapproved",
            "Bundled OCR manifest does not name the approved model notice file",
            actual=licenses.get("model_notice_file"),
        )
    return manifest


def _verify_model_files(manifest: OcrModelManifest, model_dir: Path) -> None:
    try:
        verified = manifest.verify(model_dir)
    except OcrEngineError as exc:
        code = (
            "ocr_qualification_model_missing"
            if exc.code.value in {"model_missing", "model_manifest_missing"}
            else "ocr_qualification_model_mismatch"
        )
        raise _QualificationRefusal(
            code,
            "Bundled OCR model files do not match the approved manifest",
            error=exc.message,
            error_code=exc.code.value,
            **exc.detail,
        ) from exc
    for spec in verified:
        path = manifest.model_path(model_dir, spec.key)
        _assert_no_reparse(path, f"OCR model file {spec.key}", stop=model_dir)


def _check_runtime_components() -> None:
    for module in approved.APPROVED_OCR_RUNTIME_MODULES:
        try:
            spec = importlib.util.find_spec(module)
        except (ImportError, AttributeError, ValueError):
            spec = None
        if spec is None:
            raise _QualificationRefusal(
                "ocr_qualification_runtime_missing",
                "A required OCR runtime component is not present in the frozen engine",
                module=module,
            )
    for package, expected in (
        ("rapidocr", approved.APPROVED_OCR_ENGINE_VERSION),
        ("onnxruntime", approved.APPROVED_OCR_RUNTIME_VERSION),
    ):
        try:
            installed = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            # PyInstaller does not have to bundle distribution metadata.  The
            # exact version was asserted by the build spec; module presence is
            # still checked above.
            continue
        except Exception:
            continue
        if installed != expected:
            raise _QualificationRefusal(
                "ocr_qualification_runtime_mismatch",
                "Installed OCR runtime version does not match the approved version",
                package=package,
                expected=expected,
                actual=installed,
            )


def _evaluate(
    *,
    model_dir: Path,
    marker_path: Path,
    require_runtime_components: bool,
    engine_executable: Path | None,
) -> QualificationResult:
    if not model_dir.exists():
        raise _QualificationRefusal(
            "frozen_build_ocr_not_qualified",
            "The frozen engine has no bundled OCR model directory",
            path=str(model_dir),
        )
    if not model_dir.is_dir():
        raise _QualificationRefusal(
            "ocr_qualification_resource_invalid",
            "The bundled OCR model path is not a directory",
            path=str(model_dir),
        )
    _assert_no_reparse(model_dir, "OCR model directory")
    if not marker_path.exists():
        raise _QualificationRefusal(
            "frozen_build_ocr_not_qualified",
            "The frozen engine has no explicit OCR qualification marker",
            path=str(marker_path),
        )
    marker_data = _read_marker(marker_path)
    marker_models, engine_digest = _validate_marker_schema(marker_data)

    if engine_executable is None and require_runtime_components and getattr(
        sys, "frozen", False
    ):
        engine_executable = Path(sys.executable)
    if engine_executable is not None:
        _assert_regular_file(engine_executable, "Frozen engine executable")
        actual_engine_digest = _sha256_file(engine_executable)
        if actual_engine_digest != engine_digest:
            raise _QualificationRefusal(
                "ocr_qualification_payload_mismatch",
                "OCR qualification marker does not belong to this engine executable",
                expected=engine_digest,
                actual=actual_engine_digest,
                path=str(engine_executable),
            )

    _validate_license_files(model_dir)
    manifest = _validate_manifest(model_dir)
    _verify_model_files(manifest, model_dir)
    _assert_model_allowlist(model_dir)

    actual_composite = str(manifest.composite_model_sha256).upper()
    if actual_composite != approved.APPROVED_OCR_COMPOSITE_SHA256:
        raise _QualificationRefusal(
            "ocr_qualification_payload_mismatch",
            "Bundled OCR manifest composite digest does not match the approved payload",
            expected=approved.APPROVED_OCR_COMPOSITE_SHA256,
            actual=actual_composite,
        )
    if str(marker_data.get("composite_model_sha256", "")).upper() != actual_composite:
        raise _QualificationRefusal(
            "ocr_qualification_payload_mismatch",
            "OCR qualification marker and bundled manifest composite digests disagree",
            marker=marker_data.get("composite_model_sha256"),
            manifest=actual_composite,
        )
    if require_runtime_components:
        _check_runtime_components()

    try:
        marker_sha256 = _sha256_file(marker_path)
    except OSError as exc:
        raise _QualificationRefusal(
            "ocr_qualification_marker_invalid",
            "OCR qualification marker cannot be hashed",
            error=str(exc),
        ) from exc
    return QualificationResult(
        authorized=True,
        code="ocr_qualification_authorized",
        message="The bundled OCR model payload matches the approved qualification record",
        marker_path=str(marker_path),
        marker_sha256=marker_sha256,
        manifest_id=manifest.manifest_id,
        composite_model_sha256=actual_composite,
        models=tuple(sorted(marker_models)),
    )


def evaluate_model_dir_override(
    requested: str | Path,
    *,
    approved_dir: str | Path,
    requested_resolved: str | Path | None = None,
) -> QualificationResult | None:
    """Validate a caller-supplied OCR model directory against the approved one.

    A qualified frozen engine may only load its bundled approved payload.  An
    explicit override is accepted only when the *raw* path is an absolute
    canonical path (no relative components, ``..`` traversal or symbolic
    link/junction component) and it resolves to exactly the approved bundled
    directory.  A link, alias or traversal that could select another payload is
    refused even if it happens to resolve to the approved directory.

    Returns ``None`` when the override is the approved directory and a refusal
    result otherwise.  This function does not hash model files; the caller's
    qualification status has already validated the approved bundle.
    """

    raw = Path(requested)
    try:
        if not raw.is_absolute():
            raise _QualificationRefusal(
                "ocr_qualification_path_escape",
                "Explicit OCR model directory must be an absolute path",
                path=str(raw),
                reason="relative_path",
            )
        if any(part == ".." for part in raw.parts):
            raise _QualificationRefusal(
                "ocr_qualification_path_escape",
                "Explicit OCR model directory may not contain path traversal",
                path=str(raw),
                reason="path_traversal",
            )
        _assert_no_reparse(raw, "Explicit OCR model directory")
        resolved = (
            Path(requested_resolved).resolve(strict=False)
            if requested_resolved is not None
            else raw.resolve(strict=False)
        )
        approved = Path(approved_dir).resolve(strict=False)
    except _QualificationRefusal as exc:
        return QualificationResult(
            authorized=False,
            code=exc.code,
            message=exc.message,
            detail=exc.detail,
        )
    except OSError as exc:
        return QualificationResult(
            authorized=False,
            code="ocr_qualification_io_error",
            message="Explicit OCR model directory could not be inspected",
            detail={"path": str(raw), "error": str(exc)},
        )
    if resolved != approved:
        return QualificationResult(
            authorized=False,
            code="ocr_qualification_model_dir_unapproved",
            message=(
                "The qualified build may only use its bundled approved OCR "
                "model directory"
            ),
            detail={
                "requested": str(resolved),
                "approved": str(approved),
            },
        )
    return None


def evaluate_qualification(
    model_dir: str | Path | None = None,
    *,
    marker_path: str | Path | None = None,
    require_runtime_components: bool = False,
    engine_executable: str | Path | None = None,
) -> QualificationResult:
    """Validate the qualification record and the actual bundled OCR payload.

    ``require_runtime_components`` is enabled by the frozen build gate.  Source
    tests may disable it to validate the marker/model contract without requiring
    an installed OCR runtime.  ``engine_executable`` binds the marker to a
    specific frozen executable; the frozen runtime defaults it to
    ``sys.executable``.
    """

    resolved_model_dir = (
        Path(model_dir) if model_dir is not None else default_model_dir()
    )
    resolved_marker = (
        Path(marker_path)
        if marker_path is not None
        else resolved_model_dir / approved.QUALIFICATION_MARKER_NAME
    )
    resolved_engine = Path(engine_executable) if engine_executable is not None else None
    try:
        return _evaluate(
            model_dir=resolved_model_dir,
            marker_path=resolved_marker,
            require_runtime_components=bool(require_runtime_components),
            engine_executable=resolved_engine,
        )
    except _QualificationRefusal as exc:
        return QualificationResult(
            authorized=False,
            code=exc.code,
            message=exc.message,
            detail=exc.detail,
            marker_path=str(resolved_marker),
        )
    except OSError as exc:
        return QualificationResult(
            authorized=False,
            code="ocr_qualification_io_error",
            message="OCR qualification validation failed with an I/O error",
            detail={"error": str(exc)},
            marker_path=str(resolved_marker),
        )


__all__ = [
    "QualificationResult",
    "default_model_dir",
    "evaluate_model_dir_override",
    "evaluate_qualification",
]
