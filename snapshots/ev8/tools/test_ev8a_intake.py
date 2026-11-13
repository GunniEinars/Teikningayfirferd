"""EV-8A unit tests: classification, limits, privacy and gating (synthetic only).

Every PDF here is generated in ``tmp_path``; no real drawing, no network and no
production data is touched. The tests prove the *tool's* deterministic rules,
not that the application works on real drawings (that is the report's blind run).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import fitz
import pytest

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import ev8a_intake as ev8a  # noqa: E402


# ---------------------------------------------------------------------------
# Synthetic PDF helpers
# ---------------------------------------------------------------------------


def _text_pdf(path: Path, text: str, pages: int = 1) -> Path:
    document = fitz.open()
    try:
        for index in range(pages):
            page = document.new_page(width=842, height=595)
            page.insert_text((72, 100), f"{text} {index}")
        document.save(str(path))
    finally:
        document.close()
    return path


def _mixed_pdf(path: Path) -> Path:
    """One native-text page and one raster (no native text) page."""

    document = fitz.open()
    try:
        page = document.new_page(width=595, height=842)
        page.insert_text((72, 100), "Grunnmynd arkitekt 1:100")
        document.new_page(width=595, height=842)
        document.save(str(path))
    finally:
        document.close()
    return path


# ---------------------------------------------------------------------------
# Raster / text classification
# ---------------------------------------------------------------------------


def test_characterise_separates_native_and_raster_pages(tmp_path: Path) -> None:
    pdf = _mixed_pdf(tmp_path / "mixed.pdf")
    detail = ev8a.characterise_pdf(pdf)
    assert detail["readable"] is True
    assert detail["pages"] == 2
    assert detail["native_pages"] == 1
    assert detail["raster_pages"] == 1
    assert detail["single_sheet"] is False


def test_classify_raster_page_uses_character_threshold() -> None:
    assert ev8a.classify_raster_page("") == "raster"
    assert ev8a.classify_raster_page("short") == "raster"
    assert ev8a.classify_raster_page("x" * ev8a.MIN_NATIVE_TEXT_CHARS) == "native_text"


def test_unreadable_pdf_is_recorded_not_raised(tmp_path: Path) -> None:
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(b"not a pdf at all")
    detail = ev8a.characterise_pdf(broken)
    assert detail["readable"] is False
    assert detail["pages"] == 0


# ---------------------------------------------------------------------------
# Discipline labelling (fixed keyword list; unverified by design)
# ---------------------------------------------------------------------------


def test_sheet_title_keyword_labels() -> None:
    assert ev8a.classify_sheet_title("Grunnmynd og útlit") == "arkitekt"
    assert ev8a.classify_sheet_title("Loftræstikerfi A álmu") == "loftraesting"
    assert ev8a.classify_sheet_title("Nýjar raflagnir") == "rafmagn"
    assert ev8a.classify_sheet_title("Burðarþol bitar") == "burdarthol"
    assert ev8a.classify_sheet_title("Gatnagerð og veitur") == "gotur_veitur"
    assert ev8a.classify_sheet_title("Lóð og girðing") == "lod"
    assert ev8a.classify_sheet_title("Brunavarnir") == "brunahonnun"


def test_not_a_drawing_label_for_long_text_without_number() -> None:
    prose = " ".join(["þessi greinargerð lýsir almennum kröfum og verklagi"] * 6)
    assert ev8a.classify_sheet_title(prose) == ev8a.NOT_A_DRAWING
    assert ev8a.classify_sheet_title("") == ev8a.NOT_A_DRAWING


def test_plain_numeric_title_is_other_discipline() -> None:
    assert ev8a.classify_sheet_title("01 02 03") == ev8a.OTHER_DISCIPLINE


# ---------------------------------------------------------------------------
# Page size, language, units, producer class
# ---------------------------------------------------------------------------


def test_page_size_classes() -> None:
    assert ev8a.page_size_class(841, 594) == "A3"
    assert ev8a.page_size_class(1191, 842) == "A2"
    assert ev8a.page_size_class(1684, 1191) == "A1"
    assert ev8a.page_size_class(2384, 1684) == "A0"
    assert ev8a.page_size_class(3000, 2100) == "A0+"


def test_language_and_unit_hints() -> None:
    assert ev8a.language_hint("Þetta er teikning og hún er ekki rétt") == "is"
    assert ev8a.language_hint("the drawing and the sheet of the project") == "en"
    assert ev8a.units_hint('12" and 24"') == "imperial"
    assert ev8a.units_hint("1200 mm og 2400 mm") == "metric"
    assert ev8a.units_hint("unresolved words only") == "unresolved"


def test_producer_class_never_returns_raw_string() -> None:
    assert ev8a.producer_class("Autodesk Revit 2024") == "revit_like"
    assert ev8a.producer_class("AutoCAD 2019") == "autocad_like"
    assert ev8a.producer_class("Some Studio") == "other"
    assert ev8a.producer_class("", "") == "none"


# ---------------------------------------------------------------------------
# Acquisition limits and gating
# ---------------------------------------------------------------------------


def test_check_limits_enforces_every_cap() -> None:
    assert ev8a.check_limits(0, 0, 1024, 1) is None
    assert ev8a.check_limits(ev8a.MAX_FILES, 0, 1024, 1) == "file_limit"
    assert (
        ev8a.check_limits(1, 0, ev8a.MAX_FILE_BYTES + 1, 1) == "file_too_large"
    )
    assert (
        ev8a.check_limits(1, ev8a.MAX_TOTAL_BYTES, 1, 1) == "byte_limit"
    )
    assert ev8a.check_limits(0, 0, 1024, ev8a.MAX_FAMILIES + 1) == "family_limit"


class _DenyRobots:
    def allowed(self, url: str) -> bool:  # noqa: D401 - test stub
        return False


class _FastThrottle:
    def wait(self) -> None:
        return None


def _spec(family: str, cid: str, url: str) -> dict:
    return {
        "family": family,
        "discipline_hint": "arkitekt",
        "kind": "drawing",
        "candidates": ((cid, url),),
    }


def test_gated_url_is_skipped_without_fetching(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _must_not_fetch(*args, **kwargs):
        raise AssertionError("a robots-disallowed URL must not be fetched")

    monkeypatch.setattr(ev8a, "CANDIDATES", (_spec("i1-t01", "t-1", "https://example.invalid/a.pdf"),))
    monkeypatch.setattr(ev8a, "_Robots", _DenyRobots)
    monkeypatch.setattr(ev8a, "_Throttle", _FastThrottle)
    monkeypatch.setattr(ev8a, "_fetch", _must_not_fetch)
    manifest = tmp_path / "manifest.json"
    summary = ev8a.acquire(manifest_path=manifest, intake_root=tmp_path / "intake")
    assert summary["downloaded"] == 0
    assert summary["refused_or_gated"] == 1
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    statuses = {(item["status"], item["error_class"]) for item in payload["files"]}
    assert statuses == {("robots_disallow", "robots_disallow")}


def test_oversize_body_is_refused_by_the_limit_gate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    body = b"%PDF-1.7\n" + b"0" * 64
    monkeypatch.setattr(ev8a, "CANDIDATES", (_spec("i1-t02", "t-2", "https://example.invalid/b.pdf"),))
    monkeypatch.setattr(ev8a, "_Robots", lambda: type("R", (), {"allowed": lambda self, url: True})())
    monkeypatch.setattr(ev8a, "_Throttle", _FastThrottle)
    monkeypatch.setattr(
        ev8a, "_fetch", lambda url, timeout=60: (200, "application/pdf", len(body), body)
    )
    monkeypatch.setattr(ev8a, "MAX_FILE_BYTES", len(body) - 1)
    manifest = tmp_path / "manifest.json"
    summary = ev8a.acquire(manifest_path=manifest, intake_root=tmp_path / "intake")
    assert summary["downloaded"] == 0
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    assert payload["files"][0]["status"] == "refused"
    assert payload["files"][0]["error_class"] == "file_too_large"


def test_non_pdf_content_type_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    body = b"<html>not a pdf</html>"
    monkeypatch.setattr(ev8a, "CANDIDATES", (_spec("i1-t03", "t-3", "https://example.invalid/c.pdf"),))
    monkeypatch.setattr(ev8a, "_Robots", lambda: type("R", (), {"allowed": lambda self, url: True})())
    monkeypatch.setattr(ev8a, "_Throttle", _FastThrottle)
    monkeypatch.setattr(
        ev8a, "_fetch", lambda url, timeout=60: (200, "text/html", len(body), body)
    )
    manifest = tmp_path / "manifest.json"
    ev8a.acquire(manifest_path=manifest, intake_root=tmp_path / "intake")
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    assert payload["files"][0]["status"] == "not_pdf"


def test_acquire_honours_the_file_cap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    body = b"%PDF-1.7\nsmall"
    specs = tuple(
        _spec("i1-t04", f"t-4-{index}", f"https://example.invalid/{index}.pdf")
        for index in range(3)
    )
    monkeypatch.setattr(ev8a, "CANDIDATES", specs)
    monkeypatch.setattr(ev8a, "_Robots", lambda: type("R", (), {"allowed": lambda self, url: True})())
    monkeypatch.setattr(ev8a, "_Throttle", _FastThrottle)
    monkeypatch.setattr(
        ev8a, "_fetch", lambda url, timeout=60: (200, "application/pdf", len(body), body)
    )
    monkeypatch.setattr(ev8a, "MAX_FILES", 2)
    manifest = tmp_path / "manifest.json"
    summary = ev8a.acquire(manifest_path=manifest, intake_root=tmp_path / "intake")
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    downloaded = [item for item in payload["files"] if item["status"] == "downloaded"]
    assert len(downloaded) == 2
    assert summary["downloaded"] == 2


# ---------------------------------------------------------------------------
# Privacy
# ---------------------------------------------------------------------------


def test_public_manifest_never_contains_url_or_file_name() -> None:
    records = [
        {
            "family": "i1-f01",
            "cid": "a-1",
            "url": "https://example.is/some/drawing-123.pdf",
            "final_url": "https://example.is/some/drawing-123.pdf",
            "path": r"C:\Users\someone\intake\i1-f01\drawing-123.pdf",
            "bytes": 1000,
            "sha256": "0" * 64,
            "downloaded_at": "2026-11-13T00:00:00Z",
            "status": "downloaded",
            "error_class": None,
        }
    ]
    published = ev8a.manifest_public(records)
    text = json.dumps(published)
    assert "http" not in text
    assert ".pdf" not in text
    assert "example" not in text
    assert published["files"] == 1


def test_privacy_scan_detects_forbidden_shapes() -> None:
    assert ev8a.privacy_scan({"a": "https://example.is/x.pdf", "b": r"C:\temp\x"})
    assert ev8a.privacy_scan({"a": "24 findings, 3 rules"}) == {}


def _published_paths() -> list[Path]:
    repo = TOOL_DIR.parents[2]
    paths = [
        repo / "snapshots" / "ev8" / "results_8a.json",
        repo / "docs" / "deepseek" / "corpus" / "INTAKE_MANIFEST.md",
        repo / "docs" / "deepseek" / "reports" / "EV-8A.md",
    ]
    return [path for path in paths if path.exists()]


@pytest.mark.parametrize("path", _published_paths())
def test_published_artefacts_pass_the_privacy_scan(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    assert "http://" not in text
    assert "https://" not in text
    assert ".pdf" not in text
    assert "C:\\Users" not in text
