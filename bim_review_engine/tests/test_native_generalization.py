"""Stage 2 — adaptive native title-block and drawing-identifier generalisation.

Ground truth below is hand-authored before exercising the implementation. The
fixtures are synthetic native PDFs generated at test time; no real collection,
installed database or provider is used.

The suite measures drawing-identity precision/recall, revision accuracy,
title-block discovery recall, false-positive identities, ambiguity and rough
processing cost, and it includes explicit negative cases.
"""

from __future__ import annotations

import hashlib
import time
import tracemalloc
from pathlib import Path

import fitz

from bim_engine.config import Config
from bim_engine.drawing_identity import build_identity, filename_identifier
from bim_engine.extraction import extract_page
from bim_engine.indexing import IndexingController
from bim_engine.profiles import (
    DEFAULT,
    TEKLA_IS,
    detect_profile,
    find_identifier_candidates,
    get_profile,
    normalize_for_matching,
)
from bim_engine.references import extract_markers_and_references
from bim_engine.storage import Database
from bim_engine.textgroups import SpanRef, group_text_runs, spans_from_rows
from tests._seed import seed_run, span
from tests._stage2_pdfgen import build_case


# Hand-authored ground truth. File names deliberately sometimes contain the
# identifier and sometimes do not, so both filename and title-block evidence are
# exercised.
GROUND_TRUTH: dict[str, dict] = {
    "tekla_sln21_a1": {
        "file": "77031-TC-902-20000-1-00-A41.pdf",
        "id": "77031-TC-902-20000-1-00-A41",
        "revision": "T01",
        "scale": "1:50",
        "profile": "tekla_is",
    },
    "english_a0": {
        "file": "english-a0.pdf",
        "id": "PRJ-2026-STR-DWG-1042",
        "revision": "C",
        "scale": "1:100",
    },
    "icelandic_alt_a2": {
        "file": "S-201.pdf",
        "id": "S-201",
        "revision": "B",
        "scale": "1:50",
    },
    "unlabeled_a1": {
        "file": "unlabeled.pdf",
        "id": "PRJ-2026-STR-DWG-1043",
        "revision": "C",
        "scale": "1:100",
    },
    "a3_portrait_short": {
        "file": "A-101.pdf",
        "id": "A-101",
        "revision": "A",
        "scale": "1:100",
    },
    "a2_landscape_short": {
        "file": "S-202.pdf",
        "id": "S-202",
        "revision": "2",
        "scale": "1:200",
    },
    "short_a101": {
        "file": "A-101.pdf",
        "id": "A-101",
        "revision": "C",
        "scale": "1:50",
    },
    "short_s201": {
        "file": "S-201.pdf",
        "id": "S-201",
        "revision": "D",
        "scale": "1:100",
    },
    "long_prj": {
        "file": "PRJ-2026-STR-DWG-1042.pdf",
        "id": "PRJ-2026-STR-DWG-1042",
        "revision": "E",
        "scale": "1:100",
    },
    "rotated": {
        "file": "rotated.pdf",
        "id": "S-203",
        "revision": "F",
        "scale": "1:100",
    },
    "missing_project": {
        "file": "A-102.pdf",
        "id": "A-102",
        "revision": "G",
        "scale": "1:100",
    },
    "multiple_candidates": {
        "file": "sheet.pdf",
        "id": "A-101",
        "revision": "H",
        "scale": "1:50",
        "ambiguous": True,
    },
    "detail_reference": {
        "file": "detail.pdf",
        "id": "S-204",
        "revision": "J",
        "scale": "1:100",
    },
    "similar_a101": {
        "file": "A-101.pdf",
        "id": "A-101",
        "revision": "K",
        "scale": "1:100",
    },
    "similar_a102": {
        "file": "A-102.pdf",
        "id": "A-102",
        "revision": "K",
        "scale": "1:100",
    },
    "clean": {
        "file": "A-103.pdf",
        "id": "A-103",
        "revision": "L",
        "scale": "1:50",
    },
}


def _rows_from_extraction(pe) -> list[dict]:
    return [
        {
            "block_no": span.block_no,
            "line_no": span.line_no,
            "span_no": span.span_no,
            "text": span.text,
            "x0": span.x0,
            "y0": span.y0,
            "x1": span.x1,
            "y1": span.y1,
            "font": span.font,
            "size": span.size,
            "direction_x": span.direction_x,
            "direction_y": span.direction_y,
        }
        for span in pe.spans
    ]


def _identity_for_pdf(path: Path, rel_path: str | None = None):
    raw = path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    doc = fitz.open(str(path))
    try:
        pe = extract_page(doc, 0)
    finally:
        doc.close()
    rows = _rows_from_extraction(pe)
    runs = group_text_runs(spans_from_rows(rows), get_profile("auto"))
    detected = detect_profile([run.text for run in runs])
    profile = get_profile(detected)
    identity = build_identity(
        sha,
        rel_path or path.name,
        runs,
        profile,
        pe.width_pt,
        pe.height_pt,
        source_sha256=sha,
        page_index=0,
    )
    return identity, runs, pe


def _expected_id_bbox(runs, expected: str):
    wanted = normalize_for_matching(expected).upper()
    for run in runs:
        text = normalize_for_matching(run.text).upper()
        if wanted in text:
            # Offsets are valid because separator normalisation is 1:1.
            offset = text.index(wanted)
            spans = run.spans_for_range(offset, offset + len(wanted))
            if spans:
                return (
                    min(s.x0 for s in spans),
                    min(s.y0 for s in spans),
                    max(s.x1 for s in spans),
                    max(s.y1 for s in spans),
                )
    return None


def _region_contains(region, cx: float, cy: float) -> bool:
    return region[0] <= cx <= region[2] and region[1] <= cy <= region[3]


def test_native_ground_truth_metrics(tmp_path):
    predicted: list[str | None] = []
    expected: list[str] = []
    revision_ok = 0
    revision_total = 0
    discovery_ok = 0
    discovery_total = 0
    ambiguous = 0
    failures: list[str] = []

    tracemalloc.start()
    started = time.perf_counter()
    for name, truth in GROUND_TRUTH.items():
        pdf = build_case(name, tmp_path / f"{name}.pdf")
        identity, runs, _pe = _identity_for_pdf(pdf, truth["file"])
        predicted.append(identity.full_identifier)
        expected.append(truth["id"])
        if identity.full_identifier != truth["id"]:
            failures.append(
                f"{name}: expected {truth['id']!r}, got {identity.full_identifier!r} "
                f"(agreement={identity.agreement}, ambiguity={identity.ambiguity})"
            )
        if truth.get("revision") is not None:
            revision_total += 1
            if identity.revision_issue == truth["revision"]:
                revision_ok += 1
            else:
                failures.append(
                    f"{name}: expected revision {truth['revision']!r}, "
                    f"got {identity.revision_issue!r}"
                )
        if truth.get("scale") is not None and identity.scale != truth["scale"]:
            failures.append(
                f"{name}: expected scale {truth['scale']!r}, got {identity.scale!r}"
            )
        if identity.profile_name != truth.get("profile", identity.profile_name):
            failures.append(
                f"{name}: expected profile {truth.get('profile')!r}, "
                f"got {identity.profile_name!r}"
            )
        if identity.ambiguity:
            ambiguous += 1
        if truth.get("ambiguous"):
            if not identity.ambiguity:
                failures.append(f"{name}: expected explicit ambiguity")
        elif name != "multiple_candidates" and identity.ambiguity:
            failures.append(f"{name}: unexpected ambiguity {identity.ambiguity!r}")

        bbox = _expected_id_bbox(runs, truth["id"])
        discovery_total += 1
        if bbox is not None:
            cx = (bbox[0] + bbox[2]) / 2.0
            cy = (bbox[1] + bbox[3]) / 2.0
            if any(
                _region_contains(tuple(h["region"]), cx, cy)
                for h in identity.titleblock.hypotheses
            ):
                discovery_ok += 1
            else:
                failures.append(f"{name}: expected identity not inside any region hypothesis")
        else:
            failures.append(f"{name}: expected identity run not found in extracted text")

    elapsed = time.perf_counter() - started
    _current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    assert failures == [], "\n".join(failures)
    assert predicted == expected
    assert revision_ok == revision_total
    assert discovery_ok == discovery_total
    assert ambiguous == 1  # only the deliberately competing candidate fixture
    # No predicated identity is outside the hand-authored truth (false positives).
    false_positives = sum(
        1 for value, truth in zip(predicted, expected) if value is not None and value != truth
    )
    assert false_positives == 0
    # Conservative performance envelope for 16 native pages on a developer box.
    assert elapsed < 20.0, f"native identity pass took {elapsed:.2f}s"
    assert peak < 128 * 1024 * 1024, f"peak traced memory {peak / 1024 / 1024:.1f} MiB"


def test_body_text_only_never_becomes_a_sheet_identity(tmp_path):
    path = tmp_path / "body-only.pdf"
    doc = fitz.open()
    page = doc.new_page(width=842, height=595)
    page.insert_text((100, 100), "300-300 2026-10-22 1:100 A-101 DETAIL A-999", fontsize=10)
    doc.save(str(path))
    doc.close()
    identity, _runs, _pe = _identity_for_pdf(path, "random.pdf")
    assert identity.full_identifier is None
    assert identity.agreement == "none"
    assert identity.identifier_hypotheses == []


def test_detail_reference_is_not_promoted_to_identity(tmp_path):
    pdf = build_case("detail_reference", tmp_path / "detail.pdf")
    identity, _runs, _pe = _identity_for_pdf(pdf, "detail.pdf")
    assert identity.full_identifier == "S-204"
    assert "A-999" not in {
        h.get("raw_text") for h in identity.identifier_hypotheses
    }


def test_short_body_reference_requires_context(tmp_path):
    # A short body identifier without a cue or collection membership is ignored.
    spans = [
        span("Drawing No.", 2040, 1200, 2160, 1212, 8, block_no=1, line_no=0),
        span("S-204", 2040, 1214, 2100, 1226, 11, block_no=1, line_no=1),
        span("A-998", 500, 500, 560, 512, 10, block_no=2, line_no=0),
        span("Sjá A-999", 500, 600, 620, 612, 10, block_no=3, line_no=0),
    ]
    refs = group_text_runs(
        [
            SpanRef(
                block_no=s["block_no"],
                line_no=s["line_no"],
                span_no=s["span_no"],
                text=s["text"],
                x0=s["x0"],
                y0=s["y0"],
                x1=s["x1"],
                y1=s["y1"],
                font=s["font"],
                size=s["size"],
                direction_x=1.0,
                direction_y=0.0,
            )
            for s in spans
        ],
        DEFAULT,
    )
    identity = build_identity("p" * 64, "sheet.pdf", refs, DEFAULT, 2384, 1684)
    refs_out, _markers = extract_markers_and_references(
        refs, DEFAULT, identity, 2384, 1684
    )
    identifiers = {r.normalized_identifier for r in refs_out}
    assert "A-998" not in identifiers
    assert "A-999" in identifiers

    # Collection membership is independent positive evidence and admits it.
    from bim_engine.profiles import CollectionIdentityHints

    hints = CollectionIdentityHints(
        known_identifiers=frozenset({"A-998"}), prefixes={"A": 2}, file_count=2
    )
    refs_out2, _m2 = extract_markers_and_references(
        refs, DEFAULT, identity, 2384, 1684, collection_hints=hints
    )
    assert "A-998" in {r.normalized_identifier for r in refs_out2}


def test_profile_auto_is_general_and_evidence_based():
    assert get_profile("auto").name == "default"
    assert get_profile(None).name == "default"
    assert get_profile("tekla_is") is TEKLA_IS
    assert detect_profile(["Drawing No", "Scale"]) == "default"
    # Multiple genuine Icelandic engineering labels are positive Tekla-family
    # evidence; two English generic words are not.
    assert detect_profile(["Nr. teikningar:", "Verknúmer:", "Mælikvarði@A1:"]) == "tekla_is"
    assert detect_profile(["Landnúmer:", "Staðgreinir:"]) == "tekla_is"
    assert detect_profile([]) == "default"


def test_short_and_long_filename_identifiers():
    assert filename_identifier("A-101.pdf", DEFAULT) == "A-101"
    assert filename_identifier("S-201.pdf", DEFAULT) == "S-201"
    assert filename_identifier("PRJ-2026-STR-DWG-1042.pdf", DEFAULT) == "PRJ-2026-STR-DWG-1042"
    assert filename_identifier("random_name.pdf", DEFAULT) is None
    assert filename_identifier("77031-TC-902-20000-1-00-A41.pdf", TEKLA_IS) == (
        "77031-TC-902-20000-1-00-A41"
    )


def _s(text, x0, y0, x1, y1, dx, dy, *, block=0, line=0, span_no=0, size=10.0):
    return SpanRef(
        block_no=block,
        line_no=line,
        span_no=span_no,
        text=text,
        x0=x0,
        y0=y0,
        x1=x1,
        y1=y1,
        font="Arial",
        size=size,
        direction_x=dx,
        direction_y=dy,
    )


def test_direction_aware_grouping_all_quarters():
    cases = {
        0: [_s("A-", 100, 100, 115, 112, 1.0, 0.0), _s("101", 115, 100, 135, 112, 1.0, 0.0, span_no=1)],
        90: [_s("A-", 100, 120, 112, 140, 0.0, -1.0), _s("101", 100, 100, 112, 120, 0.0, -1.0, span_no=1)],
        180: [_s("A-", 130, 100, 145, 112, -1.0, 0.0), _s("101", 110, 100, 130, 112, -1.0, 0.0, span_no=1)],
        270: [_s("A-", 100, 80, 112, 100, 0.0, 1.0), _s("101", 100, 100, 112, 120, 0.0, 1.0, span_no=1)],
    }
    for orientation, spans in cases.items():
        runs = group_text_runs(spans, DEFAULT)
        assert len(runs) == 1, (orientation, [r.text for r in runs])
        assert runs[0].text == "A-101"
        assert runs[0].direction_x == spans[0].direction_x
        assert runs[0].direction_y == spans[0].direction_y


def test_cross_orientation_text_is_never_merged():
    spans = [
        _s("A-", 100, 100, 115, 112, 1.0, 0.0),
        _s("101", 115, 100, 135, 112, 0.0, -1.0, span_no=1),
    ]
    runs = group_text_runs(spans, DEFAULT)
    assert len(runs) == 2
    assert {r.text for r in runs} == {"A-", "101"}


def test_identifier_grammar_rejects_non_identifiers():
    candidates = find_identifier_candidates(DEFAULT, "300-300 2026-10-22 1:100 REV C")
    assert candidates == []
    assert find_identifier_candidates(DEFAULT, "A-101")
    assert find_identifier_candidates(DEFAULT, "PRJ-2026-STR-DWG-1042")


def test_competing_unlabeled_candidates_are_explicitly_ambiguous():
    spans = [
        span("PRJ-2026-STR-DWG-1042", 2040, 1400, 2200, 1412, 12, block_no=1, line_no=0),
        span("PRJ-2026-STR-DWG-1043", 2040, 1430, 2200, 1442, 12, block_no=1, line_no=1),
        span("BURDARHONNUN", 2040, 1460, 2140, 1472, 9, block_no=1, line_no=2),
        span("1:100", 2040, 1490, 2080, 1502, 9, block_no=1, line_no=3),
    ]
    runs = group_text_runs(
        [
            SpanRef(
                block_no=s["block_no"],
                line_no=s["line_no"],
                span_no=s["span_no"],
                text=s["text"],
                x0=s["x0"],
                y0=s["y0"],
                x1=s["x1"],
                y1=s["y1"],
                font=s["font"],
                size=s["size"],
                direction_x=1.0,
                direction_y=0.0,
            )
            for s in spans
        ],
        DEFAULT,
    )
    identity = build_identity("p" * 64, "sheet.pdf", runs, DEFAULT, 2384, 1684)
    assert identity.ambiguity is not None
    admitted = {
        h["normalized"] for h in identity.identifier_hypotheses if h.get("admitted")
    }
    assert {"PRJ-2026-STR-DWG-1042", "PRJ-2026-STR-DWG-1043"} <= admitted


def test_collection_hints_and_persistence(make_config):
    """Short identities and references survive the production indexing path."""
    def tb(number: str, issue: str = "A"):
        return [
            span("Drawing No.", 2040, 1200, 2160, 1212, 8, block_no=1, line_no=0),
            span(number, 2040, 1214, 2100, 1226, 11, block_no=1, line_no=1),
            span("Revision", 2040, 1240, 2130, 1252, 8, block_no=1, line_no=2),
            span(issue, 2040, 1254, 2060, 1266, 11, block_no=1, line_no=3),
        ]

    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, _mapping = seed_run(
            db,
            [
                {"rel_path": "A-101.pdf", "spans": tb("A-101")},
                {
                    "rel_path": "S-201.pdf",
                    "spans": tb("S-201")
                    + [span("Sjá A-101", 500, 500, 620, 512, 10, block_no=2, line_no=0)],
                },
            ],
        )
        controller = IndexingController(db, cfg)
        outcome = controller.index_run(run_id)
        assert outcome.complete
        rows = db.conn.execute(
            "SELECT full_identifier FROM drawing_identities WHERE run_id=? ORDER BY full_identifier",
            (run_id,),
        ).fetchall()
        assert [row["full_identifier"] for row in rows] == ["A-101", "S-201"]
        refs = db.conn.execute(
            'SELECT normalized_identifier, resolution_status FROM "references" '
            "WHERE run_id=? AND reference_type='note_reference'",
            (run_id,),
        ).fetchall()
        assert any(row["normalized_identifier"] == "A-101" for row in refs)
        assert any(
            row["normalized_identifier"] == "A-101" and row["resolution_status"] == "resolved_unique"
            for row in refs
        )


def test_project_metadata_missing_title_does_not_suppress_identity(tmp_path):
    from bim_engine.project_metadata import build_project_draft

    folder = tmp_path / "collection"
    folder.mkdir()
    pdf = build_case("missing_project", folder / "A-102.pdf")
    draft = build_project_draft(folder)
    project = next(f for f in draft.fields if f.key == "project")
    assert project.value is None
    assert any(number["identifier"] == "A-102" for number in draft.drawing_numbers)
    identity, _runs, _pe = _identity_for_pdf(pdf, "A-102.pdf")
    assert identity.full_identifier == "A-102"


def test_no_ocr_is_invoked_by_native_generalisation(tmp_path, monkeypatch):
    """Stage 2 must not import or call OCR; the flag remains OFF by default."""
    config = Config(data_dir=tmp_path / "data")
    assert config.ocr_experimental_enabled is False
    import bim_engine.ocr_engine as ocr_engine

    def _forbidden(*_args, **_kwargs):
        raise AssertionError("native Stage 2 path must not invoke OCR")

    monkeypatch.setattr(ocr_engine, "OcrEngine", _forbidden, raising=False)
    pdf = build_case("short_a101", tmp_path / "A-101.pdf")
    identity, _runs, _pe = _identity_for_pdf(pdf, "A-101.pdf")
    assert identity.full_identifier == "A-101"
