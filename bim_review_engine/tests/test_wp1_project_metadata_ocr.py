"""WP1: local OCR fills missing project-metadata title-block fields.

These tests use a deterministic fake OCR engine so the adapter, native-first
precedence, provenance and failure behaviour are exercised without the OCR stack.
The real pinned-model path is covered by ``test_wp1_project_metadata_ocr_real.py``.
"""

from __future__ import annotations

from pathlib import Path

import fitz
import pytest

import bim_engine.project_metadata as pm
from bim_engine.ocr_engine import OcrLine, OcrResult


class _FakeEngine:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.calls = 0

    def recognize(self, request):
        self.calls += 1
        if self.fail:
            raise RuntimeError("synthetic OCR failure")
        clip = request.image.clip
        x = clip[0] + 10.0
        y = clip[1] + 10.0
        rows = (
            ("PROJECT", "FAKE PROJECT"),
            ("PROJECT NO.", "FAKE-77"),
            ("DISCIPLINE", "BURDARVIRKI"),
            ("DRAWING NO.", "FAKE-D-1"),
        )
        lines: list[OcrLine] = []
        index = 0
        for label, value in rows:
            for text, size in ((label, 10.0), (value, 14.0)):
                width = max(20.0, len(text) * size * 0.6)
                height = size * 1.2
                polygon = (
                    (x, y),
                    (x + width, y),
                    (x + width, y + height),
                    (x, y + height),
                )
                lines.append(
                    OcrLine(
                        raw_text=text,
                        normalized_text=text.lower(),
                        polygon=polygon,
                        bbox=(x, y, x + width, y + height),
                        pixel_polygon=(),
                        confidence=0.95,
                        line_index=index,
                        orientation=0,
                        region_id=request.region_id,
                    )
                )
                index += 1
                y += height + 8.0
            y += 10.0
        return OcrResult(
            region_id=request.region_id,
            page_uid=request.image.page_uid,
            source_file_sha256=request.source_file_sha256,
            render_id=request.image.render_id,
            lines=tuple(lines),
            engine="fake",
            engine_version="1.0",
            manifest_id="fake",
            model_sha256="0" * 64,
            preprocessing="none",
            preprocessing_version="1.0",
            elapsed_ms=1.0,
            image_width=100,
            image_height=100,
            rotation=0,
        )

    def close(self) -> None:
        pass


def _session(*, fail: bool = False) -> pm._OcrSession:
    session = pm._OcrSession(
        requested=True,
        available=True,
        engine=_FakeEngine(fail=fail),
    )
    session.engine_meta = {
        "engine": "fake",
        "engine_version": "1.0",
        "manifest_id": "fake",
        "composite_model_sha256": "0" * 64,
        "model_dir": "fake",
    }
    return session


def _image_only_page(path: Path, *, width: float = 1000.0, height: float = 700.0) -> None:
    doc = fitz.open()
    page = doc.new_page(width=width, height=height)
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, int(width), int(height)), False)
    pix.clear_with(255)
    page.insert_image(fitz.Rect(0, 0, width, height), pixmap=pix)
    doc.save(str(path))
    doc.close()


def _native_page(path: Path, *, project: str = "NATIVE PROJECT") -> None:
    doc = fitz.open()
    page = doc.new_page(width=1000, height=700)
    x = 820.0
    y = 430.0
    for label, value in (
        ("PROJECT", project),
        ("PROJECT NO.", "NATIVE-77"),
        ("DISCIPLINE", "BURDARVIRKI"),
        ("DRAWING NO.", "NATIVE-D-1"),
    ):
        page.insert_text((x, y), label, fontsize=10)
        page.insert_text((x, y + 20), value, fontsize=14)
        y += 55.0
    doc.save(str(path))
    doc.close()


def test_native_first_does_not_ocr_when_required_fields_exist(tmp_path, monkeypatch):
    src = tmp_path / "src"
    src.mkdir()
    _native_page(src / "native.pdf")
    session = _session()
    engine = session.engine
    monkeypatch.setattr(pm, "_open_ocr_session", lambda *a, **k: session)

    draft = pm.build_project_draft(src, ocr=True)

    assert draft.field_map()["project"] == "NATIVE PROJECT"
    assert engine.calls == 0
    assert draft.ocr["pages_attempted"] == 0
    assert draft.ocr["available"] is True
    assert all(f.source_kind == "pdf_text" for f in draft.fields if f.value)


def test_ocr_fills_only_missing_fields_and_keeps_provenance(tmp_path, monkeypatch):
    src = tmp_path / "src"
    src.mkdir()
    _image_only_page(src / "scan.pdf")
    session = _session()
    monkeypatch.setattr(pm, "_open_ocr_session", lambda *a, **k: session)

    draft = pm.build_project_draft(src, ocr=True)

    fields = draft.field_map()
    assert fields["project"] == "FAKE PROJECT"
    assert fields["project_number"] == "FAKE-77"
    assert fields["discipline"] == "BURDARVIRKI"
    by_key = {f.key: f for f in draft.fields}
    for key in ("project", "project_number", "discipline"):
        field = by_key[key]
        assert field.source_kind == "ocr"
        assert field.confidence <= pm.OCR_FIELD_CONFIDENCE_CEILING
        assert field.sources and field.sources[0].source_kind == "ocr"
        assert field.sources[0].verification == "ocr_text"
    # The printed OCR drawing number wins over the non-identifying filename.
    assert draft.drawing_numbers == [{"identifier": "FAKE-D-1", "count": 1}]
    assert draft.ocr["pages_with_fields"] == 1
    assert draft.ocr["filled_fields"]


def test_later_image_only_sheets_are_not_ocr_ed_once_metadata_is_established(
    tmp_path, monkeypatch
):
    src = tmp_path / "src"
    src.mkdir()
    _image_only_page(src / "sheet-a.pdf")
    _image_only_page(src / "sheet-b.pdf")
    session = _session()
    engine = session.engine
    monkeypatch.setattr(pm, "_open_ocr_session", lambda *a, **k: session)

    draft = pm.build_project_draft(src, ocr=True)

    assert draft.field_map()["project"] == "FAKE PROJECT"
    assert engine.calls == 1
    assert draft.ocr["pages_attempted"] == 1
    assert draft.ocr["inferences"] == 1


def test_native_value_is_never_replaced_by_ocr(tmp_path, monkeypatch):
    src = tmp_path / "src"
    src.mkdir()
    _native_page(src / "mixed.pdf", project="NATIVE WINS")
    session = _session()
    monkeypatch.setattr(pm, "_open_ocr_session", lambda *a, **k: session)

    # Remove one native field so OCR is actually invoked on this page.
    doc = fitz.open(str(src / "mixed.pdf"))
    page = doc[0]
    page.add_redact_annot(fitz.Rect(800, 530, 999, 560))
    page.apply_redactions()
    doc.saveIncr()
    doc.close()

    draft = pm.build_project_draft(src, ocr=True)
    project = next(f for f in draft.fields if f.key == "project")
    assert project.value == "NATIVE WINS"
    assert project.source_kind == "pdf_text"
    assert all(s.source_kind == "pdf_text" for s in project.sources)


def _partial_native_page(path: Path) -> None:
    doc = fitz.open()
    page = doc.new_page(width=1000, height=700)
    page.insert_text((820, 430), "PROJECT", fontsize=10)
    page.insert_text((820, 450), "NATIVE PARTIAL", fontsize=14)
    page.insert_text((820, 485), "PROJECT NO.", fontsize=10)
    page.insert_text((820, 505), "NAT-2", fontsize=14)
    doc.save(str(path))
    doc.close()


def test_ambiguous_native_projects_are_preserved_with_ocr_enabled(tmp_path, monkeypatch):
    src = tmp_path / "src"
    src.mkdir()
    _native_page(src / "a.pdf", project="PROJECT A")
    _native_page(src / "b.pdf", project="PROJECT B")
    session = _session()
    engine = session.engine
    monkeypatch.setattr(pm, "_open_ocr_session", lambda *a, **k: session)

    draft = pm.build_project_draft(src, ocr=True)

    project = next(field for field in draft.fields if field.key == "project")
    assert project.complete is False
    assert project.source_kind == "pdf_text"
    assert project.value in {"PROJECT A", "PROJECT B"}
    assert set(project.conflicts) == {"PROJECT A", "PROJECT B"} - {project.value}
    assert engine.calls == 0


def test_ocr_render_failure_keeps_native_fields(tmp_path, monkeypatch):
    src = tmp_path / "src"
    src.mkdir()
    _partial_native_page(src / "partial-native.pdf")
    session = _session()
    monkeypatch.setattr(pm, "_open_ocr_session", lambda *a, **k: session)

    import bim_engine.visual_rendering as vr

    def _boom(*_args, **_kwargs):
        raise RuntimeError("synthetic render failure")

    monkeypatch.setattr(vr, "render_region", _boom)

    draft = pm.build_project_draft(src, ocr=True)

    assert draft.field_map()["project"] == "NATIVE PARTIAL"
    assert draft.field_map()["project_number"] == "NAT-2"
    assert draft.ocr["pages_attempted"] == 1
    assert draft.ocr["pages_completed"] == 0
    assert draft.ocr["refusals"]
    assert "error" not in draft.sampled[0]


def test_ocr_hash_failure_keeps_native_fields(tmp_path, monkeypatch):
    src = tmp_path / "src"
    src.mkdir()
    _partial_native_page(src / "partial-native.pdf")
    session = _session()
    monkeypatch.setattr(pm, "_open_ocr_session", lambda *a, **k: session)

    def _boom(_path):
        raise OSError("synthetic hash failure")

    monkeypatch.setattr(pm, "_file_sha256", _boom)

    draft = pm.build_project_draft(src, ocr=True)

    assert draft.field_map()["project"] == "NATIVE PARTIAL"
    assert draft.field_map()["project_number"] == "NAT-2"
    assert draft.ocr["pages_attempted"] == 1
    assert draft.ocr["refusals"]
    assert "error" not in draft.sampled[0]


def test_ocr_failure_is_refused_and_native_draft_survives(tmp_path, monkeypatch):
    src = tmp_path / "src"
    src.mkdir()
    _native_page(src / "native.pdf", project="STILL NATIVE")
    session = _session(fail=True)
    monkeypatch.setattr(pm, "_open_ocr_session", lambda *a, **k: session)

    # Redact all native title-block text so OCR is required and then fails.
    doc = fitz.open(str(src / "native.pdf"))
    page = doc[0]
    page.add_redact_annot(fitz.Rect(800, 400, 999, 700))
    page.apply_redactions()
    doc.saveIncr()
    doc.close()

    draft = pm.build_project_draft(src, ocr=True)

    assert draft.field_map()["project"] is None
    assert draft.ocr["pages_attempted"] == 1
    assert draft.ocr["pages_completed"] == 0
    assert draft.ocr["refusals"]
    assert any("skilaði engum" in warning for warning in draft.warnings)


def test_ocr_unavailable_is_truthful(tmp_path, monkeypatch):
    src = tmp_path / "src"
    src.mkdir()
    _native_page(src / "native.pdf", project="NATIVE OK")
    session = pm._OcrSession(
        requested=True,
        available=False,
        reason="the local OCR backend (rapidocr/onnxruntime) is unavailable",
    )
    monkeypatch.setattr(pm, "_open_ocr_session", lambda *a, **k: session)

    draft = pm.build_project_draft(src, ocr=True)
    payload = draft.to_dict()

    assert payload["ocr_requested"] is True
    assert payload["ocr_available"] is False
    assert payload["ocr"]["reason"].startswith("the local OCR backend")
    assert payload["fields"][0]["value"] == "NATIVE OK"
    assert any("ekki tiltækt" in warning for warning in payload["warnings"])


def test_repeated_folder_selection_does_not_leak_metadata(tmp_path, monkeypatch):
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    second.mkdir()
    _image_only_page(first / "scan.pdf")
    _native_page(second / "native.pdf", project="SECOND PROJECT")
    monkeypatch.setattr(pm, "_open_ocr_session", lambda *a, **k: _session())

    one = pm.build_project_draft(first, ocr=True)
    two = pm.build_project_draft(second, ocr=True)

    assert one.field_map()["project"] == "FAKE PROJECT"
    assert two.field_map()["project"] == "SECOND PROJECT"
    assert two.field_map()["project_number"] == "NATIVE-77"
    assert not any(
        source.text == "FAKE PROJECT"
        for field in two.fields
        for source in field.sources
    )


def test_aggregate_prefers_native_over_ocr_and_preserves_conflict():
    native = pm.FieldValue(
        value="NATIVE",
        confidence=0.85,
        source_kind="pdf_text",
        sources=[pm.SourceRef("a.pdf", 0, "NATIVE", 0, 0, 1, 1)],
    )
    ocr = pm.FieldValue(
        value="OCR",
        confidence=0.8,
        source_kind="ocr",
        sources=[
            pm.SourceRef(
                "b.pdf",
                0,
                "OCR",
                0,
                0,
                1,
                1,
                source_kind="ocr",
                verification="ocr_text",
            )
        ],
    )
    fields = pm._aggregate({"project": [ocr, ocr, native]})
    project = next(f for f in fields if f.key == "project")

    assert project.value == "NATIVE"
    assert project.source_kind == "pdf_text"
    assert project.conflicts == ["OCR"]
    assert project.complete is False


def test_bridge_project_metadata_ocr_flag_is_off_by_default():
    # Importing the bridge parser must keep the historical native-only default.
    import importlib.util
    from pathlib import Path

    bridge = Path(__file__).resolve().parents[2] / "desktop" / "bridge" / "bim_bridge.py"
    spec = importlib.util.spec_from_file_location("wp1_bridge_probe", bridge)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    parser = module.build_parser()
    args = parser.parse_args(["project-metadata", "--source", "C:/drawings"])
    assert getattr(args, "ocr", False) is False
