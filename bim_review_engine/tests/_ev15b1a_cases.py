"""Deterministic branch cases for the EV-15B-1a conversion (goldens captured first).

Every case drives the production ``extract -> index -> detect`` path (synthetic pages or
synthetic PDFs only) and returns the five persisted Icelandic text fields of the first
finding the rule produced. The golden file is captured BEFORE ``rules.py``,
``level_consistency.py`` and ``duplicate_dimension.py`` are converted to catalogue messages,
so the golden test proves the Icelandic output stayed byte-identical on every branch.

Branches covered (see ``CASES``): R-A1; R-B1; R-D1 missing (one and two occurrences),
malformed, foreign typo; R-E1 plain duplicate, unread project page, overlapping submission;
R-E2; R-F1; R-H1 structure break and prefix break; R-I1 duplicate extent; R-J6 changed level.
R-D2's single template set is covered by the EV15B_TEXT_DUMP census instead (its OCR
documentary evidence needs the CR6 harness, which is out of this slice's scope).
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from bim_engine.config import Config
from bim_engine.detection import DetectionController
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database
from tests._pdf_fixture import drawing_pdf, run_pdf_run
from tests._seed import callout_spans, seed_run, span, title_block_spans

FIELDS = ("title_is", "summary_is", "detail_is", "reviewer_action_is", "uncertainty_is")

A41 = "77031-TC-902-20000-1-00-A41"
A42 = "77031-TC-902-20000-1-00-A42"
B53 = "77031-TC-902-20000-1-00-B53"
ZZ1 = "77031-TC-902-20000-3-ZZ-001"
D1 = "77031-TC-902-20100-3-00-001"
TYPO_SOURCE = "21031-TC-902-20000-1-00-A41"
TYPO_TARGET = "21013-TC-902-20000-1-00-A41"

_KEEP: list[tempfile.TemporaryDirectory] = []


def _page(rel_path, number, extra=None, category="Grunnmynd", project="DEMO21"):
    spans = title_block_spans(number, category=category, project=project)
    if extra:
        spans = spans + extra
    return {"rel_path": rel_path, "spans": spans}


def _seeded(pages, rule_id: str, run_id: str) -> list[dict]:
    tmp = tempfile.TemporaryDirectory(prefix="ev15b1a-")
    _KEEP.append(tmp)
    cfg = Config(
        data_dir=Path(tmp.name) / "data", source_root=None, min_native_text_chars=20
    )
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    try:
        seed_run(db, pages, run_id=run_id, source_root="C:/ev15b1a")
        IndexingController(db, cfg).index_run(run_id)
        DetectionController(db, cfg).detect(run_id, rule_ids=[rule_id])
        return [
            dict(row)
            for row in db.conn.execute(
                "SELECT * FROM findings WHERE run_id = ? ORDER BY finding_id", (run_id,)
            )
        ]
    finally:
        db.close()


def _pdf(pdfs, rule_id: str) -> list[dict]:
    tmp = tempfile.TemporaryDirectory(prefix="ev15b1a-")
    _KEEP.append(tmp)
    db, cfg, run_id, _mapping = run_pdf_run(Path(tmp.name), pdfs)
    try:
        DetectionController(db, cfg).detect(run_id, rule_ids=[rule_id])
        return [
            dict(row)
            for row in db.conn.execute(
                "SELECT * FROM findings WHERE run_id = ? ORDER BY finding_id", (run_id,)
            )
        ]
    finally:
        db.close()


def _body(text):
    # A printed body-text reference, read from the same page's native spans.
    return [span(text, 60, 300, 640, 312, 9.0, block_no=3, line_no=0)]


# ---------------------------------------------------------------------------
# Cases
# ---------------------------------------------------------------------------


def case_ra1():
    return _seeded(
        [_page("77031-TC-902-20000-1-00-A99.pdf", A41)], "R-A1", "run-ev15b1a-a1"
    )


def case_rb1():
    glyphs = [
        span("SNIÐ", 1010, 540, 1040, 555, 13.2, block_no=4, line_no=0),
        span("SNIÐ", 330, 800, 360, 815, 13.2, block_no=4, line_no=1),
    ]
    return _seeded(
        [
            _page(
                "src.pdf",
                A41,
                callout_spans(ZZ1, "1")
                + callout_spans("77031-TC-902-20000-3-ZZ-002", "1", marker_x=300, marker_y=800, block_no=3)
                + glyphs,
            ),
            _page("z1.pdf", ZZ1),
            _page("z2.pdf", "77031-TC-902-20000-3-ZZ-002"),
        ],
        "R-B1",
        "run-ev15b1a-b1",
    )


def case_rd1_missing_single():
    return _seeded(
        [_page("src.pdf", A41, callout_spans("77031-TC-902-20200-3-10-001", "1"))],
        "R-D1",
        "run-ev15b1a-d1a",
    )


def case_rd1_missing_two():
    return _seeded(
        [
            _page("s1.pdf", A41, callout_spans("77031-TC-902-20200-3-10-001", "1")),
            _page("s2.pdf", A42, callout_spans("77031-TC-902-20200-3-10-001", "2")),
        ],
        "R-D1",
        "run-ev15b1a-d1b",
    )


def case_rd1_malformed():
    return _seeded(
        [_page("src.pdf", A41, callout_spans("77031-TC-902-20100-3-001", "1"))],
        "R-D1",
        "run-ev15b1a-d1c",
    )


def case_rd1_foreign_typo():
    return _seeded(
        [
            _page("a.pdf", TYPO_SOURCE),
            _page("src.pdf", TYPO_SOURCE, _body(f"sjá teikningu {TYPO_TARGET}")),
        ],
        "R-D1",
        "run-ev15b1a-d1d",
    )


def case_re1_normal():
    return _seeded(
        [_page("a.pdf", D1), _page("b.pdf", D1)], "R-E1", "run-ev15b1a-e1a"
    )


def case_re1_unknown_project():
    spans_u = title_block_spans(D1, project="PX")
    spans_u = [s for s in spans_u if s["text"] not in ("Verkefni:", "PX")]
    return _seeded(
        [
            _page("p1.pdf", D1, project="P1"),
            _page("p2.pdf", D1, project="P2"),
            {"rel_path": "u.pdf", "spans": spans_u},
        ],
        "R-E1",
        "run-ev15b1a-e1b",
    )


def case_re1_submission():
    from tests._pdf_save import save_deterministic

    def _compiled(path) -> None:
        import fitz

        doc = fitz.open()
        for number in (A41, A42):
            page = doc.new_page(width=1191.0, height=842.0)
            page.insert_text((60.0, 90.0), "SAMANTEKT", fontsize=11.0)
            tx, ty = 900.0, 600.0
            page.insert_text((tx, ty), "Nr. teikningar:", fontsize=8.0)
            page.insert_text((tx, ty + 14.0), number, fontsize=12.0)
            page.insert_text((tx, ty + 34.0), "Tegund teikningar:", fontsize=8.0)
            page.insert_text((tx, ty + 48.0), "Grunnteikning", fontsize=12.0)
            page.insert_text((tx + 200.0, ty + 34.0), "Mailikvardi@A1:", fontsize=8.0)
            page.insert_text((tx + 200.0, ty + 48.0), "1:50", fontsize=12.0)
            page.insert_text((tx, ty + 62.0), "Grunnmynd", fontsize=11.0)
        save_deterministic(doc, path)
        doc.close()

    return _pdf(
        {
            "compiled.pdf": _compiled,
            "a41.pdf": lambda path: drawing_pdf(path, number=A41, deterministic=True),
        },
        "R-E1",
    )


def case_re2():
    return _seeded(
        [
            _page("src.pdf", A41, callout_spans(D1, "1")),
            _page("d1a.pdf", D1),
            _page("d1b.pdf", D1),
        ],
        "R-E2",
        "run-ev15b1a-e2",
    )


def case_rf1():
    glyph_a = [span("SNIÐ", 1010, 540, 1040, 555, 13.2, block_no=4, line_no=0)]
    glyph_e = [span("SNIÐ", 1010, 900, 1040, 915, 13.2, block_no=4, line_no=0)]
    return _seeded(
        [
            _page("plan_a.pdf", A41, callout_spans(ZZ1, "5") + glyph_a, category="Grunnmynd"),
            _page(
                "elev_e.pdf",
                ZZ1,
                callout_spans(B53, "5", marker_x=980, marker_y=880) + glyph_e,
                category="Ásýnd veggja",
            ),
            _page("plan_x.pdf", B53, category="Grunnmynd"),
        ],
        "R-F1",
        "run-ev15b1a-f1",
    )


def case_rh1_structure():
    return _seeded(
        [
            _page("a.pdf", "P1-11"),
            _page("b.pdf", "R1-06"),
            _page("c.pdf", "R7-02"),
            _page("d.pdf", "P2-04"),
            _page("e.pdf", A41),
        ],
        "R-H1",
        "run-ev15b1a-h1a",
    )


def case_rh1_prefix():
    return _seeded(
        [
            _page("a.pdf", A41),
            _page("b.pdf", A42),
            _page("c.pdf", B53),
            _page("x.pdf", "99999-TC-902-20000-1-00-A41"),
        ],
        "R-H1",
        "run-ev15b1a-h1b",
    )


def case_ri1():
    from tests.test_duplicate_dimension import _sheet

    return _pdf(
        {
            "conflict.pdf": lambda p: _sheet(
                p, number="AE1-CONFLICT-01", values=("2000", "2100"), second_y=30.0
            )
        },
        "R-I1",
    )


def _level_pdf(path, *, number: str, levels: tuple[str, ...]) -> None:
    # Same synthetic layout as tests.test_construction_review_30_level_consistency.level_pdf,
    # saved deterministically so the page_uid order (and therefore the source/target side)
    # is stable across runs.
    import fitz

    from tests._pdf_save import save_deterministic

    doc = fitz.open()
    page = doc.new_page(width=1191.0, height=842.0)
    page.insert_text((60.0, 80.0), "GOLFKOTAR", fontsize=12.0)
    for index, value in enumerate(levels):
        page.insert_text((80.0, 160.0 + index * 44.0), f"GK +{value}", fontsize=11.0)
    tx, ty = 900.0, 600.0
    page.insert_text((tx, ty), "Nr. teikningar:", fontsize=8.0)
    page.insert_text((tx, ty + 14.0), number, fontsize=12.0)
    page.insert_text((tx, ty + 34.0), "Tegund teikningar:", fontsize=8.0)
    page.insert_text((tx, ty + 48.0), "UTLIT", fontsize=12.0)
    page.insert_text((tx + 200.0, ty + 34.0), "Mailikvardi@A1:", fontsize=8.0)
    page.insert_text((tx + 200.0, ty + 48.0), "1:50", fontsize=12.0)
    page.insert_text((tx + 200.0, ty + 70.0), "Verknúmer:", fontsize=8.0)
    page.insert_text((tx + 200.0, ty + 84.0), "23022", fontsize=12.0)
    save_deterministic(doc, path)
    doc.close()


def case_rj6():
    return _pdf(
        {
            "a.pdf": lambda p: _level_pdf(
                p, number="13-09", levels=("34,05", "35,25", "40,27", "44,25")
            ),
            "b.pdf": lambda p: _level_pdf(
                p, number="13-07", levels=("34,05", "35,25", "40,25", "44,25")
            ),
        },
        "R-J6",
    )


def case_rd2():
    """R-D2 has no pre-conversion golden: its OCR documentary evidence is seeded through the
    CR6 harness. Its Icelandic parity is proven by the EV15B_TEXT_DUMP census (2 findings);
    this case exists for the English-rendering check."""
    from bim_engine.ocr_store import OcrStore
    from tests import test_construction_review_6_ocr_documentary as C6

    tmp = tempfile.TemporaryDirectory(prefix="ev15b1a-")
    _KEEP.append(tmp)
    cfg = Config(
        data_dir=Path(tmp.name) / "data", source_root=None, min_native_text_chars=20
    )
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    try:
        C6._seed_run(db)
        store = OcrStore(db)
        pass_id = store.start_coverage_pass(
            analysis_run_id=C6.RUN, feature_enabled=True, policy_version="ocr-test"
        )
        for page in (C6.PAGE_A, C6.PAGE_C):
            C6._ocr(db, store, page_uid=page, text=f"Sjá teikn. {C6.TARGET_ID}")
            C6._complete(store, page_uid=page, pass_id=pass_id)
        DetectionController(db, cfg).detect(C6.RUN, rule_ids=["R-D2"])
        return [
            dict(row)
            for row in db.conn.execute(
                "SELECT * FROM findings WHERE run_id = ? ORDER BY finding_id", (C6.RUN,)
            )
        ]
    finally:
        db.close()


EXTRA_CASES = {"rd2": case_rd2}


CASES = {
    "ra1": case_ra1,
    "rb1": case_rb1,
    "rd1_missing_single": case_rd1_missing_single,
    "rd1_missing_two": case_rd1_missing_two,
    "rd1_malformed": case_rd1_malformed,
    "rd1_foreign_typo": case_rd1_foreign_typo,
    "re1_normal": case_re1_normal,
    "re1_unknown_project": case_re1_unknown_project,
    "re1_submission": case_re1_submission,
    "re2": case_re2,
    "rf1": case_rf1,
    "rh1_structure": case_rh1_structure,
    "rh1_prefix": case_rh1_prefix,
    "ri1": case_ri1,
    "rj6": case_rj6,
}


def run_case(name: str) -> dict[str, str]:
    runner = CASES.get(name) or EXTRA_CASES[name]
    rows = runner()
    assert rows, f"case {name!r} produced no finding"
    row = rows[0]
    return {field: row[field] for field in FIELDS}
