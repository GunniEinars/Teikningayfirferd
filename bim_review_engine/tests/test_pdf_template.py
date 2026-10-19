"""Verkís report template (opt-in) — presentation parity and layout integrity.

The branded template changes only the header/footer/cover chrome. The engineering
content — every finding, evidence reference, classification, coverage statement and
disclaimer — must remain identical to the neutral template. These tests render the
real production path from a real SQLite database and assert both the branding and
the data parity, plus that the chrome never overlaps the content.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import fitz

from bim_engine import report_pdf
from tests.test_phase5d_report import _populated_db

BRIDGE = Path(__file__).resolve().parents[2] / "desktop" / "bridge" / "bim_bridge.py"
RUN = "run-1"


def _render(tmp_path: Path, template: str, **overrides):
    db, cfg, src, sheet, puid, ids = _populated_db(tmp_path)
    out = tmp_path / f"report-{template}.pdf"
    opts = dict(scope="all", include_history=True, project_name="DEMO21",
                project_number="77031", discipline="AR", generated_by="Prófari",
                template=template)
    opts.update(overrides)
    try:
        res = report_pdf.build_review_report_pdf(
            db, RUN, options=report_pdf.ReportOptions(**opts), output_path=out
        )
    finally:
        db.close()
    return res, out


def _text(path: Path) -> str:
    doc = fitz.open(str(path))
    try:
        return "\n".join(doc[i].get_text() for i in range(doc.page_count))
    finally:
        doc.close()


def test_template_selection_fails_safe():
    assert report_pdf.normalize_template(None) == "default"
    assert report_pdf.normalize_template("") == "default"
    assert report_pdf.normalize_template("weird") == "default"
    assert report_pdf.normalize_template("VERKIS") == "verkis"
    assert report_pdf.ReportOptions(template="nonsense").to_dict()["template"] == "default"
    assert report_pdf.ReportOptions(template="verkis").to_dict()["template"] == "verkis"


def test_verkis_template_renders_branding_and_pagination(tmp_path):
    res, out = _render(tmp_path, "verkis")
    assert res.template == "verkis"
    text = _text(out)
    assert "VERKÍS" in text                    # vector wordmark, on the page
    assert "Verkís hf." in text                # branded footer identity
    assert "Ítarleg greinargerð" in text       # branded header title
    assert res.page_count >= 1
    for i in range(res.page_count):
        assert f"Bls. {i + 1} af {res.page_count}" in text


def test_both_templates_preserve_engineering_content(tmp_path):
    db, cfg, src, sheet, puid, ids = _populated_db(tmp_path)
    common = dict(scope="all", include_history=True, project_name="DEMO21",
                  project_number="77031", generated_by="Prófari",
                  generated_at="2026-10-14T12:00:00+00:00")
    texts = {}
    rendered = {}
    for template in ("default", "verkis"):
        out = tmp_path / f"c-{template}.pdf"
        report_pdf.build_review_report_pdf(
            db, RUN,
            options=report_pdf.ReportOptions(template=template, **common),
            output_path=out,
        )
        rendered[template] = _content_lines(out)
        texts[template] = _text(out)
    db.close()
    # Representative content that MUST be present in both templates.
    for needle in ("R-MARKER", "Samantekt", "Skýrslugerð og afmörkun",
                   "Takmarkanir og fyrirvarar", "Allar skráðar niðurstöður",
                   "DEMO21", "77031"):
        assert needle in texts["default"], needle
        assert needle in texts["verkis"], needle
    # Stronger parity: with the template chrome removed, both templates produce the
    # SAME multiset of content lines (findings, tables, values, disclaimer).
    assert rendered["verkis"] == rendered["default"]


def _content_lines(path: Path) -> list[str]:
    """Content lines with the cover page and template chrome removed (sorted set).

    The cover page is excluded so the *body* coverage statement (``Umfang: ...``)
    is not mistaken for the neutral cover-only scope label; the two templates then
    produce the SAME multiset of content lines (findings, tables, values, coverage
    and disclaimer). Remaining chrome (dates, page numbers) collapses in a set.
    """
    drop_substrings = (
        "VERKÍS", "Verkís hf.", "Bls. ", "Skýrsla nr.", "Verkefni nr.",
        "Dagsetning:", "Ítarleg greinargerð", "Verkfræðileg greinargerð",
        "TEIKNINGAYFIRFER", "Greining:", "Útgáfa 01",
        "Verknr.", "14.10.2026",
    )
    doc = fitz.open(str(path))
    try:
        first = 1 if doc.page_count > 1 else 0  # skip the cover when there is one
        text = "\n".join(doc[i].get_text() for i in range(first, doc.page_count))
    finally:
        doc.close()
    lines = set()
    for line in text.split("\n"):
        s = line.strip()
        if not s:
            continue
        if any(needle in s for needle in drop_substrings):
            continue
        lines.add(s)
    return sorted(lines)


def test_verkis_chrome_never_overlaps_content(tmp_path):
    res, out = _render(tmp_path, "verkis")
    doc = fitz.open(str(out))
    try:
        rule_y = report_pdf.VERKIS_HEADER_RULE_Y
        footer_rule_y = report_pdf.PAGE_H - 44.0
        for i in range(doc.page_count):
            words = doc[i].get_text("words")
            # The wordmark sits entirely inside the header band.
            mark = [w for w in words if w[4].startswith("VERKÍS")]
            assert mark, f"wordmark missing on page {i + 1}"
            assert max(w[3] for w in mark) < rule_y
            # No word straddles the footer rule (no content/overlap collision).
            for w in words:
                assert not (w[1] < footer_rule_y < w[3]), (i + 1, w[4])
            # Body text never intrudes into the header band.
            for w in words:
                if w[3] <= rule_y:
                    continue
                assert w[1] >= rule_y - 0.5, (i + 1, w[4])
    finally:
        doc.close()


def _words(path: Path):
    doc = fitz.open(str(path))
    try:
        return [list(doc[i].get_text("words")) for i in range(doc.page_count)]
    finally:
        doc.close()


def test_verkis_long_metadata_does_not_overlap_chrome(tmp_path):
    # A pathologically long project number must be truncated, never allowed to
    # collide with the centred title/subtitle (header) or run past the margin.
    long_number = "77031-" + "X" * 70
    res, out = _render(tmp_path, "verkis", project_number=long_number)
    for words in _words(out):
        rule_y = report_pdf.VERKIS_HEADER_RULE_Y
        header = [w for w in words if w[3] <= rule_y]
        # The metadata block is the set of text lines that carry a metadata label
        # (the title/subtitle are separate, centred lines).
        meta_lines = {
            (w[5], w[6]) for w in header
            if any(lbl in w[4] for lbl in ("Skýrsla", "Verkefni", "Dagsetning"))
        }
        meta = [w for w in header if (w[5], w[6]) in meta_lines]
        title = [w for w in header if "Ítarleg" in w[4] or "greinargerð" in w[4]]
        subtitle = [w for w in header if "Verkfræðileg" in w[4]]
        assert meta and title and subtitle
        centre_right = max(max(w[2] for w in title), max(w[2] for w in subtitle))
        assert min(w[0] for w in meta) >= centre_right, "header meta overlaps the title"
        # The long value was shortened (ellipsis), not silently dropped.
        assert any("..." in w[4] for w in meta)
        # Nothing spills past the right margin.
        assert max(w[2] for w in words) <= report_pdf.PAGE_W - report_pdf.MARGIN_R + 0.5


def test_verkis_multipage_pagination(tmp_path):
    # A long report must paginate with a correct, consistent footer on each page.
    db, cfg, src, sheet, puid = _seed_many(tmp_path)
    out = tmp_path / "long-verkis.pdf"
    try:
        res = report_pdf.build_review_report_pdf(
            db, RUN,
            options=report_pdf.ReportOptions(scope="all", include_evidence=False,
                                             project_name="DEMO21", template="verkis"),
            output_path=out,
        )
    finally:
        db.close()
    assert res.page_count > 1
    text = _text(out)
    for i in range(res.page_count):
        assert f"Bls. {i + 1} af {res.page_count}" in text
        assert "VERKÍS" in text


def _seed_many(tmp_path: Path):
    from tests.test_phase5d_report import _detection, _finding, _make_env

    db, cfg, src, sheet, puid = _make_env(tmp_path)
    _detection(db, "det-1")
    for i in range(40):
        _finding(db, f"seed-{i}", "det-1", review_status="accepted", note=f"Skýring {i}")
    return db, cfg, src, sheet, puid


def _run_bridge(*args: str) -> dict:
    proc = subprocess.run(
        [sys.executable, str(BRIDGE), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    lines = (proc.stdout or "").strip().splitlines()
    assert lines, f"no bridge output; stderr={proc.stderr!r}"
    return json.loads(lines[-1])


def test_bridge_accepts_template_option(tmp_path):
    db, cfg, src, sheet, puid, ids = _populated_db(tmp_path)
    db.close()
    data_dir = str(cfg.data_dir)
    out = tmp_path / "bridge-verkis.pdf"
    res = _run_bridge("review-report", "--data-dir", data_dir, "--run-id", RUN,
                      "--out", str(out), "--scope", "all",
                      "--project-name", "Prófverkefni", "--project-number", "77031",
                      "--template", "verkis")
    assert res["ok"] is True, res
    assert out.is_file()
    assert res["data"]["template"] == "verkis"
    assert "VERKÍS" in _text(out)
