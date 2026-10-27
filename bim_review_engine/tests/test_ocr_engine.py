"""Stage 1 OCR engine tests: integrity, mapping, limits and real offline OCR."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pytest

from bim_engine.config import Config
from bim_engine.ocr_engine import (
    OCR_ENGINE_ID,
    OCR_MANIFEST_PATH,
    OCR_MODEL_DIR,
    OcrEngine,
    OcrEngineConfig,
    OcrEngineError,
    OcrErrorCode,
    OcrImage,
    OcrModelManifest,
    OcrRequest,
    RawOcrLine,
    _inverse_rotate_points,
)
from _ocr_network import block_python_network
from bim_engine.ocr_feature import (
    OcrFeatureDisabled,
    ocr_feature_enabled,
    require_ocr_feature,
)


class FakeBackend:
    engine_id = "fake"
    engine_version = "1.0"

    def __init__(self, lines: tuple[RawOcrLine, ...] = ()) -> None:
        self.lines = lines
        self.calls = 0
        self.closed = False

    def recognize(self, pixels):
        self.calls += 1
        return self.lines

    def close(self) -> None:
        self.closed = True


def _fake_engine(lines=(RawOcrLine("DWG NO A-101", 0.92, ((10.0, 10.0), (30.0, 10.0), (30.0, 20.0), (10.0, 20.0))),)):
    backend = FakeBackend(tuple(lines))
    created: list[FakeBackend] = []

    def factory(manifest, config):
        created.append(backend)
        return backend

    engine = OcrEngine(
        OcrEngineConfig(verify_assets=False, serialize=True),
        manifest=OcrModelManifest.load(OCR_MANIFEST_PATH),
        backend_factory=factory,
    )
    return engine, backend, created


def _image(pixels=None, *, clip=(0.0, 0.0, 50.0, 25.0), dpi=144.0, rotation=0):
    if pixels is None:
        pixels = np.zeros((50, 100, 3), dtype=np.uint8)
    return OcrImage(
        pixels=pixels,
        clip=clip,
        page_uid="page-1",
        page_index=0,
        dpi=dpi,
        rotation=rotation,
        render_id="render-1",
    )


def _request(image=None, *, pre_rotation=0):
    return OcrRequest(
        image=image or _image(),
        region_id="region-1",
        role="title_block",
        source_file_sha256="a" * 64,
        pre_rotation_degrees=pre_rotation,
    )


# ---------------------------------------------------------------------------
# Pinned manifest and fail-closed model verification
# ---------------------------------------------------------------------------


def test_bundled_manifest_matches_pinned_assets():
    manifest = OcrModelManifest.load(OCR_MANIFEST_PATH)
    assert manifest.manifest_id == "ppocrv6-small-onnx-rapidocr-3.10.0"
    assert manifest.engine_id == "rapidocr"
    assert manifest.engine_version == "3.10.0"
    assert manifest.runtime_version == "1.31.0"
    assert set(manifest.models) == {"det", "rec", "cls"}

    verified = manifest.verify(OCR_MODEL_DIR)
    by_key = {spec.key: spec for spec in verified}
    assert by_key["det"].sha256 == "090F04ABCD9D9A7498BC4EBF677E4CB9BDCE1FE4197DDB7E529F1EF44E1FF94F"
    assert by_key["rec"].sha256 == "6F327246B50388F3C176AE304BD95767EA6DC0C9AE92153EF8CBE210B3C14884"
    assert by_key["cls"].sha256 == "E47ACEDF663230F8863FF1AB0E64DD2D82B838FCEB5957146DAB185A89D6215C"
    assert len(manifest.composite_model_sha256) == 64


def test_missing_model_fails_closed(tmp_path):
    shutil.copy(OCR_MANIFEST_PATH, tmp_path / "manifest.json")
    engine = OcrEngine(
        OcrEngineConfig(model_dir=tmp_path, manifest_path=tmp_path / "manifest.json")
    )
    with pytest.raises(OcrEngineError) as excinfo:
        engine.verify_models()
    assert excinfo.value.code is OcrErrorCode.MODEL_MISSING


def test_corrupt_model_size_fails_closed(tmp_path):
    shutil.copy(OCR_MANIFEST_PATH, tmp_path / "manifest.json")
    models = tmp_path / "models"
    models.mkdir()
    for name in (
        "PP-OCRv6_det_small.onnx",
        "PP-OCRv6_rec_small.onnx",
        "ch_ppocr_mobile_v2.0_cls_mobile.onnx",
    ):
        (models / name).write_bytes(b"not-a-model")
    engine = OcrEngine(
        OcrEngineConfig(model_dir=tmp_path, manifest_path=tmp_path / "manifest.json")
    )
    with pytest.raises(OcrEngineError) as excinfo:
        engine.verify_models()
    assert excinfo.value.code is OcrErrorCode.MODEL_SIZE_MISMATCH


def test_wrong_model_hash_fails_closed(tmp_path):
    raw = json.loads(OCR_MANIFEST_PATH.read_text(encoding="utf-8"))
    raw["models"]["det"]["sha256"] = "0" * 64
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(raw), encoding="utf-8")
    engine = OcrEngine(
        OcrEngineConfig(model_dir=OCR_MODEL_DIR, manifest_path=manifest_path)
    )
    with pytest.raises(OcrEngineError) as excinfo:
        engine.verify_models()
    assert excinfo.value.code is OcrErrorCode.MODEL_HASH_MISMATCH


def test_wrong_engine_version_fails_closed(tmp_path):
    raw = json.loads(OCR_MANIFEST_PATH.read_text(encoding="utf-8"))
    raw["engine"]["version"] = "9.9.9"
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(raw), encoding="utf-8")
    engine = OcrEngine(
        OcrEngineConfig(model_dir=OCR_MODEL_DIR, manifest_path=manifest_path)
    )
    with pytest.raises(OcrEngineError) as excinfo:
        engine.verify_models()
    assert excinfo.value.code is OcrErrorCode.MODEL_INCOMPATIBLE


def test_manifest_path_traversal_is_rejected(tmp_path):
    raw = json.loads(OCR_MANIFEST_PATH.read_text(encoding="utf-8"))
    raw["models"]["det"]["file"] = "../escape.onnx"
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(raw), encoding="utf-8")
    manifest = OcrModelManifest.load(manifest_path)
    with pytest.raises(OcrEngineError) as excinfo:
        manifest.model_path(tmp_path, "det")
    assert excinfo.value.code is OcrErrorCode.MODEL_MANIFEST_INVALID


# ---------------------------------------------------------------------------
# Coordinate mapping and rotation
# ---------------------------------------------------------------------------


def test_pixel_to_pdf_uses_render_zoom():
    image = _image(clip=(100.0, 200.0, 300.0, 400.0), dpi=144.0)  # zoom = 2
    assert image.pixel_to_pdf(20.0, 40.0) == (110.0, 220.0)
    assert image.pdf_to_pixel(110.0, 220.0) == (20.0, 40.0)


@pytest.mark.parametrize("degrees", [0, 90, 180, 270])
def test_rotation_inverse_round_trip(degrees):
    width, height = 100, 50
    original = (17.0, 33.0)
    if degrees == 0:
        rotated = original
    elif degrees == 90:
        rotated = (height - 1 - original[1], original[0])
    elif degrees == 180:
        rotated = (width - 1 - original[0], height - 1 - original[1])
    else:
        rotated = (original[1], width - 1 - original[0])
    mapped = _inverse_rotate_points([rotated], degrees, width, height)
    assert mapped[0] == original


def test_engine_maps_backend_box_to_pdf_and_reuses_session():
    engine, backend, created = _fake_engine()
    result = engine.recognize(_request())
    assert len(created) == 1
    assert result.lines[0].bbox == (5.0, 5.0, 15.0, 10.0)
    assert result.lines[0].confidence == 0.92
    assert result.lines[0].region_id == "region-1"
    assert result.engine == OCR_ENGINE_ID
    assert result.model_id == (
        "PP-OCRv6_small_det+PP-OCRv6_small_rec+ch_ppocr_mobile_v2.0_cls"
    )

    second = engine.recognize(_request())
    assert len(created) == 1  # initialized inference session reused
    assert backend.calls == 2
    assert second.lines[0].bbox == result.lines[0].bbox


def test_engine_maps_pre_rotated_backend_box_back_to_pdf():
    engine, _, _ = _fake_engine(
        lines=(
            RawOcrLine(
                "A-101",
                0.9,
                ((10.0, 20.0), (30.0, 20.0), (30.0, 30.0), (10.0, 30.0)),
            ),
        )
    )
    result = engine.recognize(_request(pre_rotation=90))
    # Original image is 100x50. New (10,20) -> old (20, 39); zoom 2.
    assert result.lines[0].orientation == 90
    assert result.lines[0].bbox == (10.0, 9.5, 15.0, 19.5)


def test_engine_empty_result_is_explicit_and_warned():
    engine, _, _ = _fake_engine(lines=())
    result = engine.recognize(_request())
    assert result.status == "empty"
    assert result.lines == ()
    assert result.line_count == 0
    assert any("no recognized text" in warning for warning in result.warnings)


def test_image_budget_fails_closed_before_inference():
    engine, backend, created = _fake_engine()
    engine.config = OcrEngineConfig(
        verify_assets=False,
        max_image_pixels=100,
    )
    image = _image(pixels=np.zeros((40, 40, 3), dtype=np.uint8))
    with pytest.raises(OcrEngineError) as excinfo:
        engine.recognize(_request(image))
    assert excinfo.value.code is OcrErrorCode.BUDGET_EXCEEDED
    assert created == []
    assert backend.calls == 0


def test_invalid_image_type_is_rejected():
    engine, _, _ = _fake_engine()
    image = OcrImage(pixels=[[0]], clip=(0.0, 0.0, 1.0, 1.0), dpi=72.0)
    with pytest.raises(OcrEngineError) as excinfo:
        engine.recognize(_request(image))
    assert excinfo.value.code is OcrErrorCode.IMAGE_INVALID


def test_close_releases_backend_and_allows_reinitialization():
    engine, backend, created = _fake_engine()
    engine.recognize(_request())
    assert backend.closed is False
    engine.close()
    assert backend.closed is True
    assert engine.initialized is False
    engine.recognize(_request())
    assert len(created) == 2


def test_doctor_reports_models_without_initializing():
    engine = OcrEngine(OcrEngineConfig())
    report = engine.doctor()
    assert report["manifest_loaded"] is True
    assert report["models_verified"] is True
    assert report["initialized"] is False
    assert len(report["models"]) == 3
    assert report["models_verified"] is True


def test_doctor_reports_the_actual_local_execution_provider():
    pytest.importorskip("rapidocr")
    onnxruntime = pytest.importorskip("onnxruntime")
    report = OcrEngine(OcrEngineConfig()).doctor()
    assert report["models_verified"] is True
    assert report["backend_available"] is True
    assert report["execution_provider"] == "CPUExecutionProvider"
    assert "CPUExecutionProvider" in report["onnxruntime_providers"]
    assert "CPUExecutionProvider" in onnxruntime.get_available_providers()


# ---------------------------------------------------------------------------
# Feature flag
# ---------------------------------------------------------------------------


def test_experimental_ocr_flag_defaults_off(monkeypatch):
    monkeypatch.delenv("BIM_OCR_EXPERIMENTAL", raising=False)
    config = Config(data_dir=Path("."))
    assert config.ocr_experimental_enabled is False
    assert ocr_feature_enabled(config) is False
    with pytest.raises(OcrFeatureDisabled):
        require_ocr_feature(config)


def test_experimental_ocr_flag_requires_explicit_opt_in(monkeypatch):
    monkeypatch.setenv("BIM_OCR_EXPERIMENTAL", "1")
    assert ocr_feature_enabled(None) is True
    require_ocr_feature(None)


# ---------------------------------------------------------------------------
# Real offline OCR (requires the isolated OCR environment)
# ---------------------------------------------------------------------------


def _real_image(*, rotate_cw: int = 0):
    pytest.importorskip("rapidocr")
    pytest.importorskip("onnxruntime")
    from PIL import Image, ImageDraw, ImageFont

    image = Image.new("RGB", (1200, 360), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 54)
    draw.text((30, 30), "DWG NO  PRJ-2026-STR-DWG-1042", fill="black", font=font)
    draw.text((30, 130), "REV C   SCALE 1:100", fill="black", font=font)
    draw.text((30, 230), "TEIKNING   A-101   S-201", fill="black", font=font)
    if rotate_cw:
        image = image.rotate(-rotate_cw, expand=True)
    return np.asarray(image)


def _real_engine():
    return OcrEngine(
        OcrEngineConfig(
            num_threads=4,
            inter_op_threads=1,
            max_side_len=2000,
            max_image_pixels=16_000_000,
            serialize=True,
        )
    )


def test_real_fixed_synthetic_crop_reads_expected_fields():
    pixels = _real_image()
    image = OcrImage(
        pixels=pixels,
        clip=(40.0, 300.0, 472.0, 429.6),
        page_uid="page-real",
        page_index=0,
        dpi=200.0,
        render_id="synthetic-real",
    )
    with _real_engine() as engine:
        result = engine.recognize(
            OcrRequest(
                image=image,
                region_id="title-real",
                role="title_block",
                source_file_sha256="b" * 64,
            )
        )
    text = result.text
    assert "PRJ-2026-STR-DWG-1042" in text
    assert "A-101" in text
    assert "S-201" in text
    assert "REV C" in text
    assert result.lines
    assert all(0.0 <= line.confidence <= 1.0 for line in result.lines)
    assert result.model_sha256 == OcrModelManifest.load(OCR_MANIFEST_PATH).composite_model_sha256
    for line in result.lines:
        assert 40.0 - 1.0 <= line.bbox[0] <= 472.0 + 1.0
        assert 300.0 - 1.0 <= line.bbox[1] <= 429.6 + 1.0


def test_real_ocr_runs_with_python_network_and_downloads_blocked(monkeypatch):
    pytest.importorskip("rapidocr")
    import requests

    
    def _blocked(*args, **kwargs):
        raise AssertionError("network/download attempted during OCR")

    monkeypatch.setattr(requests, "get", _blocked)
    try:
        from rapidocr.utils.download_file import DownloadFile

        monkeypatch.setattr(DownloadFile, "run", _blocked)
    except ImportError:  # pragma: no cover
        pass

    pixels = _real_image()
    image = OcrImage(
        pixels=pixels,
        clip=(40.0, 300.0, 472.0, 429.6),
        page_uid="page-offline",
        dpi=200.0,
    )
    with block_python_network():
        with _real_engine() as engine:
            result = engine.recognize(
                OcrRequest(
                    image=image,
                    region_id="title-offline",
                    role="title_block",
                    source_file_sha256="c" * 64,
                )
            )
    assert "PRJ-2026-STR-DWG-1042" in result.text


def test_real_ocr_rotated_region_maps_back_into_pdf_clip():
    pixels = _real_image(rotate_cw=90)
    # The rotated image is 360x1200; the clip is correspondingly portrait.
    image = OcrImage(
        pixels=pixels,
        clip=(40.0, 300.0, 169.6, 732.0),
        page_uid="page-rotated",
        dpi=200.0,
        rotation=90,
    )
    with _real_engine() as engine:
        result = engine.recognize(
            OcrRequest(
                image=image,
                region_id="title-rotated",
                role="title_block",
                source_file_sha256="d" * 64,
                pre_rotation_degrees=270,
            )
        )
    assert "PRJ-2026-STR-DWG-1042" in result.text
    assert result.lines[0].orientation == 270
    for line in result.lines:
        assert 40.0 - 1.0 <= line.bbox[0] <= 169.6 + 1.0
        assert 300.0 - 1.0 <= line.bbox[1] <= 732.0 + 1.0
