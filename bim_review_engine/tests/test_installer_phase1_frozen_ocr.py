"""Frozen offline OCR acceptance (requires an already-built frozen engine).

Run from the repository root with the isolated OCR environment, pointing at an
isolated copy of the staged/frozen engine:

    $env:BIM_FROZEN_ENGINE = "C:\\...\\engine-authorized\\bim_bridge.exe"
    .venv-ocr\\Scripts\\python -m pytest tests\\test_installer_phase1_frozen_ocr.py -q

The test never installs, never touches production data and never calls a
provider. It is skipped in the ordinary source suite when the variable is unset.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
from pathlib import Path

import pytest

pytest.importorskip("rapidocr")
pytest.importorskip("onnxruntime")

from tests._core3b_revision_fixture import build_revision_column_pdf  # noqa: E402
from tests._offline_core1r_fixture import build_tagged_column_pdf  # noqa: E402

FROZEN = os.environ.get("BIM_FROZEN_ENGINE")
pytestmark = pytest.mark.skipif(
    not FROZEN, reason="BIM_FROZEN_ENGINE is not set (frozen acceptance only)"
)


def _frozen_exe() -> Path:
    return Path(str(FROZEN)).resolve()


def _clean_env() -> dict[str, str]:
    env = dict(os.environ)
    for key in (
        "PYTHONPATH",
        "PYTHONHOME",
        "BIM_ENGINE_DIR",
        "BIM_BRIDGE_SCRIPT",
        "BIM_PYTHON",
        "BIM_V2_PRODUCTION",
        "BIM_V2_DEV",
        "BIM_V2_SYNTHETIC_ROOTS",
    ):
        env.pop(key, None)
    env["PATH"] = r"C:\Windows\System32;C:\Windows"
    env["DEEPSEEK_API_KEY"] = "sk-synthetic-offline-sentinel-not-a-real-key"
    env["BIM_API_KEY"] = "sk-synthetic-offline-sentinel-not-a-real-key"
    return env


def _run(exe: Path, *args: str, env: dict[str, str] | None = None) -> dict:
    proc = subprocess.run(
        [str(exe), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env or _clean_env(),
    )
    lines = [line.strip() for line in (proc.stdout or "").splitlines() if line.strip()]
    assert lines, f"no stdout: rc={proc.returncode} stderr={proc.stderr[-2000:]}"
    payload = json.loads(lines[-1])
    assert payload.get("ok") is True, payload
    return payload["data"]


def _bridge(exe: Path, data: Path, *args: str, env: dict[str, str] | None = None) -> dict:
    return _run(exe, *args, "--data-dir", str(data), env=env)


def _scan(exe: Path, data: Path, source: Path) -> str:
    return _bridge(exe, data, "scan", "--source", str(source))["run_id"]


def _pipeline(exe: Path, data: Path, run_id: str, step: str, *extra: str) -> dict:
    return _bridge(
        exe,
        data,
        "pipeline",
        "--run-id",
        run_id,
        "--step",
        step,
        "--offline-full-review",
        "--offline-ocr",
        *extra,
    )


def _make_ocr_pair(root: Path) -> Path:
    source = root / "src"
    source.mkdir()
    build_tagged_column_pdf(
        source / "native.pdf", number="21031-TC-902-20000-1-00-A41", size=500
    )
    build_tagged_column_pdf(
        source / "raster.pdf",
        number="21031-TC-902-20000-1-00-A42",
        size=550,
        raster_width=True,
    )
    for png in source.glob("*.png"):
        png.unlink()
    return source


def _make_native_pair(root: Path) -> Path:
    source = root / "src"
    source.mkdir()
    build_revision_column_pdf(
        source / "a.pdf", number="21031-TC-902-20000-1", issue="A", size=500
    )
    build_revision_column_pdf(
        source / "b.pdf", number="21031-TC-902-20000-1", issue="B", size=550
    )
    return source


def _copy_engine(exe: Path, target: Path) -> Path:
    shutil.copytree(exe.parent, target)
    return target / exe.name


def _copy_engine_hardlinked(exe: Path, target: Path) -> Path:
    """Fast isolated copy for tamper fixtures; replace files before writing."""

    shutil.copytree(exe.parent, target, copy_function=os.link)
    return target / exe.name


def _marker_path(exe: Path) -> Path:
    return (
        exe.parent
        / "_internal"
        / "bim_engine"
        / "ocr_models"
        / "QUALIFICATION_AUTHORIZED"
    )


def test_frozen_engine_reports_its_own_resources_and_real_cpu_provider(tmp_path):
    exe = _frozen_exe()
    doctor = _run(exe, "doctor")
    assert doctor["frozen"] is True
    assert Path(doctor["engine_dir"]).resolve().is_relative_to(exe.parent.resolve())
    status = _run(
        exe, "ocr-status", "--data-dir", str(tmp_path / "probe"), "--offline-full-review"
    )
    assert status["available"] is True
    assert status["provider_required"] is False
    assert status["models_verified"] is True
    assert status["backend_available"] is True
    assert status["doctor"]["execution_provider"] == "CPUExecutionProvider"
    assert "CPUExecutionProvider" in status["doctor"]["onnxruntime_providers"]
    assert Path(status["doctor"]["model_dir"]).resolve().is_relative_to(exe.parent.resolve())


def test_frozen_engine_runs_real_local_ocr_and_persists_provenance(tmp_path):
    exe = _frozen_exe()
    source = _make_ocr_pair(tmp_path)
    data = tmp_path / "data"
    data.mkdir()
    run_id = _scan(exe, data, source)
    _pipeline(exe, data, run_id, "extract")
    index = _pipeline(exe, data, run_id, "index")
    detection = _pipeline(exe, data, run_id, "detect")
    assert index["analysis_coverage"]["ocr_required_pages"] >= 1
    assert index["analysis_coverage"]["ocr_completed_pages"] >= 1
    ndc = detection["native_dimension_comparison"]
    assert ndc["status"] == "completed"
    assert ndc["ocr_observations"] >= 1
    assert ndc["ocr_assisted_findings"] >= 1
    db = sqlite3.connect(data / "bim_review.sqlite3")
    try:
        assert db.execute("SELECT COUNT(*) FROM ocr_runs").fetchone()[0] >= 1
        texts = [
            row[0]
            for row in db.execute(
                "SELECT raw_text FROM ocr_lines WHERE page_uid IN "
                "(SELECT page_uid FROM run_pages WHERE run_id=?)",
                (run_id,),
            )
        ]
        assert "550" in texts
        assert db.execute("SELECT COUNT(*) FROM visual_model_responses").fetchone()[0] == 0
    finally:
        db.close()


def test_missing_marker_refuses_ocr_but_preserves_native_comparison(tmp_path):
    exe = _copy_engine(_frozen_exe(), tmp_path / "no-marker")
    marker = (
        exe.parent
        / "_internal"
        / "bim_engine"
        / "ocr_models"
        / "QUALIFICATION_AUTHORIZED"
    )
    assert marker.is_file()
    marker.unlink()
    status = _run(
        exe, "ocr-status", "--data-dir", str(tmp_path / "probe"), "--offline-full-review"
    )
    assert status["available"] is False
    assert "frozen_build_ocr_not_qualified" in status["reason"]
    source = _make_native_pair(tmp_path)
    data = tmp_path / "data"
    data.mkdir()
    run_id = _scan(exe, data, source)
    for step in ("extract", "index"):
        _pipeline(exe, data, run_id, step)
    detection = _pipeline(exe, data, run_id, "detect")
    ndc = detection["native_dimension_comparison"]
    assert ndc["pairs_admitted"] == 2
    assert ndc["findings_inserted"] == 2
    assert ndc["ocr_observations"] == 0


def test_missing_model_refuses_ocr_and_reports_a_limitation(tmp_path):
    exe = _copy_engine(_frozen_exe(), tmp_path / "missing-model")
    model = (
        exe.parent
        / "_internal"
        / "bim_engine"
        / "ocr_models"
        / "models"
        / "PP-OCRv6_det_small.onnx"
    )
    model.unlink()
    status = _run(
        exe, "ocr-status", "--data-dir", str(tmp_path / "probe"), "--offline-full-review"
    )
    assert status["available"] is False
    assert status["models_verified"] is False
    assert "missing" in status["reason"].lower()
    source = _make_ocr_pair(tmp_path)
    data = tmp_path / "data"
    data.mkdir()
    run_id = _scan(exe, data, source)
    _pipeline(exe, data, run_id, "extract")
    index = _pipeline(exe, data, run_id, "index")
    coverage = index["analysis_coverage"]
    assert coverage["ocr_completed_pages"] == 0
    assert coverage["overall_status"] == "partially_analyzed"
    assert any("missing" in text.lower() for text in coverage["limitations"])


def _assert_native_pair_still_works(exe: Path, tmp_path: Path) -> None:
    source = _make_native_pair(tmp_path)
    data = tmp_path / "native-data"
    data.mkdir()
    run_id = _scan(exe, data, source)
    for step in ("extract", "index"):
        _pipeline(exe, data, run_id, step)
    detection = _pipeline(exe, data, run_id, "detect")
    ndc = detection["native_dimension_comparison"]
    assert ndc["pairs_admitted"] == 2
    assert ndc["findings_inserted"] == 2
    assert ndc["ocr_observations"] == 0


def test_native_only_engine_refuses_ocr_and_keeps_native_comparison(tmp_path):
    exe = _frozen_exe()
    if _marker_path(exe).exists():
        pytest.skip("authorized OCR engine; native-only isolation test requires a native build")
    status = _run(
        exe, "ocr-status", "--data-dir", str(tmp_path / "probe"), "--offline-full-review"
    )
    assert status["frozen_build"] is True
    assert status["qualification_authorized"] is False
    assert status["available"] is False
    assert "frozen_build_ocr_not_qualified" in status["reason"]
    _assert_native_pair_still_works(exe, tmp_path)


@pytest.mark.parametrize("payload", [b"", b'{"kind":"forged"}'])
def test_tampered_marker_refuses_ocr_and_preserves_native_comparison(tmp_path, payload):
    exe = _copy_engine_hardlinked(_frozen_exe(), tmp_path / "tampered")
    marker = _marker_path(exe)
    assert marker.is_file()
    marker.unlink()
    marker.write_bytes(payload)
    status = _run(
        exe, "ocr-status", "--data-dir", str(tmp_path / "probe"), "--offline-full-review"
    )
    assert status["available"] is False
    assert status["qualification_authorized"] is False
    assert "ocr_qualification_marker_invalid" in status["reason"]
    _assert_native_pair_still_works(exe, tmp_path)


def test_repeated_frozen_status_is_consistent(tmp_path):
    exe = _frozen_exe()
    first = _run(
        exe, "ocr-status", "--data-dir", str(tmp_path / "probe1"), "--offline-full-review"
    )
    second = _run(
        exe, "ocr-status", "--data-dir", str(tmp_path / "probe2"), "--offline-full-review"
    )
    assert first["available"] is second["available"]
    assert first["qualification_authorized"] is second["qualification_authorized"]
    assert first.get("reason") == second.get("reason")
    assert first.get("models_verified") == second.get("models_verified")
