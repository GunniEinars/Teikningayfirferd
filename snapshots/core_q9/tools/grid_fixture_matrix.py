"""CORE-Q9 adversarial grid-span fixture matrix (production pipeline).

A read-only characterization harness. It writes real synthetic PDFs, runs the
production extraction/indexing/detection path, and records what the *current*
implementation does. It adds no production rule and changes no comparator.

The engineering expectation for each case is stated independently. A case
"matches" when the current pipeline does what a correct implementation should
do. Cases whose expectation is an admitted grid comparison are expected to
fail today: the current native grid vocabulary is single-character only and the
V1 general-annotation comparison has no grid-span subject class.

Usage:
    python grid_fixture_matrix.py --work-dir <temp> --out <json>
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ENGINE = REPO / "bim_review_engine"
sys.path.insert(0, str(ENGINE))

import fitz  # noqa: E402

from bim_engine.detection import DetectionController  # noqa: E402
from tests._pdf_fixture import run_pdf_run  # noqa: E402
from tests._pdf_save import save_deterministic  # noqa: E402

W, H = 1191.0, 842.0
SCALE_TEXT = "1:50"
MM_PER_PT = 25.4 / 72.0 * 50.0
UNIT_NOTE = "Allar viddir i mm nema annad se tekid fram."


def _text(page, x: float, baseline: float, text: str, size: float = 10.0) -> None:
    page.insert_text((float(x), float(baseline)), str(text), fontsize=float(size))


def _title_block(page, *, number: str, project: str, issue: str = "A") -> None:
    tx, ty = 900.0, 600.0
    _text(page, tx, ty, "Nr. teikningar:", 8)
    _text(page, tx, ty + 14, number, 12)
    _text(page, tx, ty + 34, "Project number:", 8)
    _text(page, tx, ty + 48, project, 12)
    _text(page, tx + 150, ty + 34, "Issue:", 8)
    _text(page, tx + 150, ty + 48, issue, 12)
    _text(page, tx + 250, ty + 34, "Maelikvardi@A1:", 8)
    _text(page, tx + 250, ty + 48, SCALE_TEXT, 12)
    _text(page, tx, ty + 64, "Tegund teikningar:", 8)
    _text(page, tx, ty + 78, "Grunnmynd", 11)


def _dimension(
    page,
    *,
    value: float,
    x0: float,
    x1: float,
    y: float = 300.0,
    vertical: bool = False,
    draw_label: bool = True,
    label_offset: float = 0.0,
) -> None:
    """Draw a dimension line with real extension lines and a printed value."""
    if not vertical:
        page.draw_line((x0, y), (x1, y), width=0.5)
        for boundary in (x0, x1):
            page.draw_line((boundary, y - 7.0), (boundary, y + 7.0), width=0.5)
        if draw_label:
            mid = (x0 + x1) / 2.0
            _text(page, mid - 14.0, y - 4.0 + label_offset, f"{value:g}", 10.0)
    else:
        page.draw_line((y, x0), (y, x1), width=0.5)
        for boundary in (x0, x1):
            page.draw_line((y - 7.0, boundary), (y + 7.0, boundary), width=0.5)
        if draw_label:
            mid = (x0 + x1) / 2.0
            _text(page, y - 4.0, mid, f"{value:g}", 10.0)


def grid_sheet(
    path: Path,
    *,
    number: str,
    project: str = "77031",
    axes: tuple[tuple[str, float, str], ...] = (),
    dimension: dict | None = None,
    extra_dimensions: tuple[dict, ...] = (),
    footprint: tuple[float, float, float, float] | None = None,
    mark: str | None = None,
    rotation: int = 0,
    raster_axes: bool = False,
    rival_labels: tuple[tuple[str, float, str], ...] = (),
    scale_label: str | None = SCALE_TEXT,
    scale_mismatch_ratio: float = 1.0,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)

    all_labels = list(axes) + list(rival_labels)
    if raster_axes:
        # Raster-only axis labels: no native label text remains. Insert the
        # image first so later vector geometry and native text stay on top.
        from PIL import Image, ImageDraw, ImageFont

        scale = 2
        image = Image.new("RGB", (int(W * scale), int(H * scale)), "white")
        draw = ImageDraw.Draw(image)
        font = ImageFont.load_default(size=22)
        for label, coord, edge in all_labels:
            if edge == "top":
                draw.text(
                    ((coord - 6.0) * scale, 78.0 * scale),
                    label,
                    fill="black",
                    font=font,
                )
            else:
                draw.text(
                    (40.0 * scale, (coord - 8.0) * scale),
                    label,
                    fill="black",
                    font=font,
                )
        png = path.with_suffix(".axes.png")
        image.save(png)
        page.insert_image(fitz.Rect(0.0, 0.0, W, H), filename=str(png))

    _text(page, 60, 200, UNIT_NOTE, 9)
    if scale_label:
        _text(page, 60, 160, scale_label, 10)

    for label, coord, edge in all_labels:
        if not raster_axes:
            if edge == "top":
                _text(page, coord - 5, 99, label, 11)
            elif edge == "left":
                _text(page, 58, coord + 4, label, 11)
        if edge == "top":
            page.draw_line((coord, 120), (coord, 760), width=0.25, dashes="[4 2] 0")
        elif edge == "left":
            page.draw_line((85, coord), (860, coord), width=0.25, dashes="[4 2] 0")

    if footprint is not None:
        page.draw_rect(fitz.Rect(*footprint), color=(0, 0, 0), width=0.8)
    if mark and footprint is not None:
        _text(page, footprint[0] + 8, footprint[3] - 5, mark, 10)

    for spec in ((dimension,) if dimension else ()) + extra_dimensions:
        value = float(spec["value"])
        span = value / MM_PER_PT
        x0 = float(spec["x0"])
        endpoints = spec.get("endpoints") or (x0, x0 + span)
        first, second = float(endpoints[0]), float(endpoints[1])
        if scale_mismatch_ratio != 1.0:
            second = first + (second - first) * scale_mismatch_ratio
        _dimension(
            page,
            value=value,
            x0=first,
            x1=second,
            y=float(spec.get("y", 300.0)),
            vertical=bool(spec.get("vertical", False)),
            draw_label=bool(spec.get("draw_label", True)),
        )

    _title_block(page, number=number, project=project)
    if rotation:
        page.set_rotation(rotation)
    save_deterministic(doc, path)
    doc.close()
    return path


def _observation_summary(db, run_id: str) -> dict:
    statuses = {}
    for row in db.conn.execute(
        "SELECT status, COUNT(*) FROM dimension_annotations WHERE run_id=? GROUP BY status",
        (run_id,),
    ):
        statuses[row[0]] = int(row[1])
    associated = 0
    for row in db.conn.execute(
        "SELECT evidence_json FROM dimension_annotations WHERE run_id=? AND status='supported'",
        (run_id,),
    ):
        evidence = json.loads(row[0] or "{}")
        if isinstance(evidence.get("mark_association"), dict):
            associated += 1
    comparisons = list(
        db.conn.execute(
            "SELECT comparison_state, source_value, target_value, deterministic_json "
            "FROM visual_comparisons WHERE run_id=? ORDER BY comparison_id",
            (run_id,),
        )
    )
    records = []
    for row in comparisons:
        payload = json.loads(row[3] or "{}")
        records.append(
            {
                "state": row[0],
                "element_identifier": payload.get("element_identifier"),
                "property_name": payload.get("property_name"),
                "direction": payload.get("direction"),
                "source_value": row[1],
                "target_value": row[2],
                "pipeline": payload.get("pipeline"),
            }
        )
    return {
        "annotation_statuses": statuses,
        "mark_associated_annotations": associated,
        "comparisons": records,
        "grid_comparisons": [
            c for c in records if str(c.get("element_identifier") or "").startswith("GRID")
        ],
        "member_comparisons": [
            c
            for c in records
            if str(c.get("element_identifier") or "").startswith("TYPELEVEL:")
        ],
        "findings": list(
            db.conn.execute("SELECT COUNT(*) FROM visual_findings WHERE run_id=?", (run_id,))
        )[0][0],
    }


def build_case(case: str):
    """Return ``(pdfs, edges)`` for one case. Builders are small and explicit."""

    case = case.split("_", 1)[1]

    def sheet(rel, **kwargs):
        return lambda path: grid_sheet(path, **kwargs)

    def span(value: float, x0: float, x1: float, **kw):
        return {"value": value, "x0": x0, "endpoints": (x0, x1), **kw}

    # The 1:50 drawn span for a 7380 mm printing is 418.4 pt.
    s7380 = 7380.0 / MM_PER_PT
    s7900 = 7900.0 / MM_PER_PT

    if case == "same_pair_equal":
        a = sheet("a.pdf", number="21031-TC-902-20000-1-01",
                  axes=(("A8", 200.0, "top"), ("A9", 200.0 + s7380, "top")),
                  dimension=span(7380.0, 200.0, 200.0 + s7380))
        b = sheet("b.pdf", number="21031-TC-902-20000-1-02",
                  axes=(("A8", 200.0, "top"), ("A9", 200.0 + s7380, "top")),
                  dimension=span(7380.0, 200.0, 200.0 + s7380))
        return {"a.pdf": a, "b.pdf": b}, [("a.pdf", "b.pdf")]
    if case == "same_pair_different":
        a = sheet("a.pdf", number="21031-TC-902-20000-1-01",
                  axes=(("A8", 200.0, "top"), ("A9", 200.0 + s7380, "top")),
                  dimension=span(7380.0, 200.0, 200.0 + s7380))
        b = sheet("b.pdf", number="21031-TC-902-20000-1-02",
                  axes=(("A8", 200.0, "top"), ("A9", 200.0 + s7900, "top")),
                  dimension=span(7900.0, 200.0, 200.0 + s7900))
        return {"a.pdf": a, "b.pdf": b}, [("a.pdf", "b.pdf")]
    if case == "different_pairs_equal_value":
        a = sheet("a.pdf", number="21031-TC-902-20000-1-01",
                  axes=(("A8", 200.0, "top"), ("A9", 200.0 + s7380, "top")),
                  dimension=span(7380.0, 200.0, 200.0 + s7380))
        b = sheet("b.pdf", number="21031-TC-902-20000-1-02",
                  axes=(("A10", 200.0, "top"), ("A11", 200.0 + s7380, "top")),
                  dimension=span(7380.0, 200.0, 200.0 + s7380))
        return {"a.pdf": a, "b.pdf": b}, [("a.pdf", "b.pdf")]
    if case == "same_labels_different_systems":
        a = sheet("a.pdf", number="21031-TC-902-20000-1-01", project="77031",
                  axes=(("A8", 200.0, "top"), ("A9", 200.0 + s7380, "top")),
                  dimension=span(7380.0, 200.0, 200.0 + s7380))
        b = sheet("b.pdf", number="99000-TC-902-20000-9-01", project="88088",
                  axes=(("A8", 200.0, "top"), ("A9", 200.0 + s7380, "top")),
                  dimension=span(7380.0, 200.0, 200.0 + s7380))
        return {"a.pdf": a, "b.pdf": b}, ()
    if case == "missing_axis_label":
        a = sheet("a.pdf", number="21031-TC-902-20000-1-01",
                  axes=(("A8", 200.0, "top"),),
                  dimension=span(7380.0, 200.0, 200.0 + s7380))
        return {"a.pdf": a}, ()
    if case == "competing_axis_labels":
        a = sheet("a.pdf", number="21031-TC-902-20000-1-01",
                  axes=(("A8", 200.0, "top"), ("A9", 200.0 + s7380, "top")),
                  rival_labels=(("A9", 200.0 + s7380 + 2.0, "top"),),
                  dimension=span(7380.0, 200.0, 200.0 + s7380))
        return {"a.pdf": a}, ()
    if case == "grid_line_not_endpoint":
        a = sheet("a.pdf", number="21031-TC-902-20000-1-01",
                  axes=(("A8", 200.0, "top"), ("A9", 200.0 + s7380, "top")),
                  dimension=span(7380.0, 250.0, 250.0 + s7380))
        return {"a.pdf": a}, ()
    if case == "broken_ambiguous_grid":
        a = sheet("a.pdf", number="21031-TC-902-20000-1-01",
                  axes=(("A8", 200.0, "top"), ("A9", 200.0 + s7380, "top"),
                        ("A9", 200.0 + s7380 - 1.0, "top")),
                  dimension=span(7380.0, 200.0, 200.0 + s7380))
        return {"a.pdf": a}, ()
    if case == "rotated_page":
        a = sheet("a.pdf", number="21031-TC-902-20000-1-01",
                  axes=(("A8", 200.0, "top"), ("A9", 200.0 + s7380, "top")),
                  dimension=span(7380.0, 200.0, 200.0 + s7380), rotation=90)
        b = sheet("b.pdf", number="21031-TC-902-20000-1-02",
                  axes=(("A8", 200.0, "top"), ("A9", 200.0 + s7380, "top")),
                  dimension=span(7380.0, 200.0, 200.0 + s7380), rotation=90)
        return {"a.pdf": a, "b.pdf": b}, [("a.pdf", "b.pdf")]
    if case == "reversed_axis_order":
        a = sheet("a.pdf", number="21031-TC-902-20000-1-01",
                  axes=(("A8", 200.0, "top"), ("A9", 200.0 + s7380, "top")),
                  dimension=span(7380.0, 200.0, 200.0 + s7380))
        b = sheet("b.pdf", number="21031-TC-902-20000-1-02",
                  axes=(("A9", 200.0, "top"), ("A8", 200.0 + s7380, "top")),
                  dimension=span(7380.0, 200.0, 200.0 + s7380))
        return {"a.pdf": a, "b.pdf": b}, [("a.pdf", "b.pdf")]
    if case == "incompatible_direction":
        a = sheet("a.pdf", number="21031-TC-902-20000-1-01",
                  axes=(("A8", 200.0, "top"), ("A9", 200.0 + s7380, "top")),
                  dimension=span(7380.0, 200.0, 200.0 + s7380))
        b = sheet("b.pdf", number="21031-TC-902-20000-1-02",
                  axes=(("A8", 200.0, "left"), ("A9", 200.0 + s7380, "left")),
                  dimension={**span(7380.0, 200.0, 200.0 + s7380), "vertical": True})
        return {"a.pdf": a, "b.pdf": b}, [("a.pdf", "b.pdf")]
    if case == "invalid_scale":
        a = sheet("a.pdf", number="21031-TC-902-20000-1-01",
                  axes=(("A8", 200.0, "top"), ("A9", 200.0 + s7380, "top")),
                  dimension=span(7380.0, 200.0, 200.0 + s7380),
                  scale_mismatch_ratio=1.10)
        return {"a.pdf": a}, ()
    if case == "ocr_only_axes":
        a = sheet("a.pdf", number="21031-TC-902-20000-1-01",
                  axes=(("A8", 200.0, "top"), ("A9", 200.0 + s7380, "top")),
                  dimension=span(7380.0, 200.0, 200.0 + s7380),
                  raster_axes=True)
        return {"a.pdf": a}, ()
    if case == "member_adjacent_to_grid":
        member_span = 2000.0 / MM_PER_PT
        box = (210.0, 240.0, 210.0 + member_span, 290.0)
        a = sheet("a.pdf", number="21031-TC-902-20000-1-01",
                  axes=(("A8", 200.0, "top"), ("A9", 200.0 + s7380, "top")),
                  dimension=None, footprint=box, mark="Z1",
                  extra_dimensions=(
                      {"value": 2000.0, "x0": 210.0,
                       "endpoints": (210.0, 210.0 + member_span), "y": 300.0},
                  ))
        b = sheet("b.pdf", number="21031-TC-902-20000-1-02",
                  axes=(("A8", 200.0, "top"), ("A9", 200.0 + s7380, "top")),
                  dimension=None, footprint=box, mark="Z1",
                  extra_dimensions=(
                      {"value": 2000.0, "x0": 210.0,
                       "endpoints": (210.0, 210.0 + member_span), "y": 300.0},
                  ))
        return {"a.pdf": a, "b.pdf": b}, [("a.pdf", "b.pdf")]
    if case == "no_relationship":
        a = sheet("a.pdf", number="21031-TC-902-20000-1-01",
                  axes=(("A8", 200.0, "top"), ("A9", 200.0 + s7380, "top")),
                  dimension=span(7380.0, 200.0, 200.0 + s7380))
        b = sheet("b.pdf", number="21031-TC-902-20000-1-02",
                  axes=(("A8", 200.0, "top"), ("A9", 200.0 + s7380, "top")),
                  dimension=span(7380.0, 200.0, 200.0 + s7380))
        return {"a.pdf": a, "b.pdf": b}, ()
    raise KeyError(case)


CASES = {
    "01_same_pair_equal": {
        "expect": "ADMIT_EQUAL", "subject": "GRID:A8-A9",
        "property": "grid_span_length", "direction": "horizontal",
        "refusal": None,
        "why": "Two related sheets print the same two axes and the same span.",
    },
    "02_same_pair_different": {
        "expect": "ADMIT_DIFFERENT", "subject": "GRID:A8-A9",
        "property": "grid_span_length", "direction": "horizontal",
        "refusal": None,
        "why": "Same axes, 520 mm different span; must be a true discrepancy.",
    },
    "03_different_pairs_equal_value": {
        "expect": "REFUSE", "subject": None, "property": None, "direction": None,
        "refusal": "different_axis_pair",
        "why": "Equal numbers on different axis pairs are not the same subject.",
    },
    "04_same_labels_different_systems": {
        "expect": "REFUSE", "subject": None, "property": None, "direction": None,
        "refusal": "different_grid_system",
        "why": "Identical short labels in unrelated projects must not converge.",
    },
    "05_missing_axis_label": {
        "expect": "REFUSE", "subject": None, "property": None, "direction": None,
        "refusal": "missing_axis",
        "why": "A span cannot be named from one axis label.",
    },
    "06_competing_axis_labels": {
        "expect": "REFUSE", "subject": None, "property": None, "direction": None,
        "refusal": "competing_axis_labels",
        "why": "Two different labels at one endpoint do not establish a unique axis.",
    },
    "07_grid_line_not_endpoint": {
        "expect": "REFUSE", "subject": None, "property": None, "direction": None,
        "refusal": "endpoint_not_on_axis",
        "why": "A dimension near a grid line is not the span between the axes.",
    },
    "08_broken_ambiguous_grid": {
        "expect": "REFUSE", "subject": None, "property": None, "direction": None,
        "refusal": "ambiguous_intersection",
        "why": "Duplicate/overlapping axis labels make the pair ambiguous.",
    },
    "09_rotated_page": {
        "expect": "ADMIT_EQUAL", "subject": "GRID:A8-A9",
        "property": "grid_span_length", "direction": "horizontal",
        "refusal": None,
        "why": "A rotated sheet must use the displayed coordinate frame.",
    },
    "10_reversed_axis_order": {
        "expect": "ADMIT_EQUAL", "subject": "GRID:A8-A9",
        "property": "grid_span_length", "direction": "horizontal",
        "refusal": None,
        "why": "Axis order is irrelevant to a symmetric length; canonical sort.",
    },
    "11_incompatible_direction": {
        "expect": "REFUSE", "subject": None, "property": None, "direction": None,
        "refusal": "direction_mismatch",
        "why": "The same label pair bounding a vertical span is a different property.",
    },
    "12_invalid_scale": {
        "expect": "REFUSE", "subject": None, "property": None, "direction": None,
        "refusal": "scale_disagreement",
        "why": "A drawn span that contradicts the declared scale is not admitted.",
    },
    "13_ocr_only_axes": {
        "expect": "REFUSE", "subject": None, "property": None, "direction": None,
        "refusal": "ocr_only_axis",
        "why": "Raster-only axis labels lack native authority.",
    },
    "14_member_adjacent_to_grid": {
        "expect": "MEMBER_ONLY", "subject": "TYPELEVEL:Z1",
        "property": "marked_element_extent", "direction": "horizontal",
        "refusal": "grid_must_not_replace_member",
        "why": "A marked member dimension near grid geometry stays a member subject.",
    },
    "15_no_relationship": {
        "expect": "REFUSE", "subject": None, "property": None, "direction": None,
        "refusal": "no_established_relationship",
        "why": "No relation, no comparison, even for a matching span.",
    },
}


def run_case(work: Path, case: str) -> dict:
    truth = CASES[case]
    case_dir = work / case
    case_dir.mkdir(parents=True, exist_ok=True)
    pdfs, edges = build_case(case)
    db, cfg, run_id, mapping = run_pdf_run(case_dir, pdfs, edges=edges)
    cfg.native_dimension_comparison_enabled = True
    detection = DetectionController(db, cfg).detect(run_id)
    report = dict(detection.native_dimension_comparison or {})
    observed = _observation_summary(db, run_id)
    grid = observed["grid_comparisons"]
    member = observed["member_comparisons"]
    expect = truth["expect"]
    if expect == "ADMIT_EQUAL":
        matched = any(
            c["state"] == "comparable_equal"
            and c["element_identifier"] == truth["subject"]
            for c in grid
        )
    elif expect == "ADMIT_DIFFERENT":
        matched = any(
            c["state"] == "comparable_different"
            and c["element_identifier"] == truth["subject"]
            for c in grid
        )
    elif expect == "MEMBER_ONLY":
        matched = bool(member) and not grid
    else:
        matched = not grid
    record = {
        "case": case,
        "engineering_expectation": truth,
        "observed": {
            **observed,
            "pairs_considered": report.get("pairs_considered"),
            "pairs_admitted": report.get("pairs_admitted"),
            "refusal_counts": report.get("refusal_counts") or {},
            "page_rotation": [
                row[0]
                for row in db.conn.execute(
                    "SELECT rotation FROM pages ORDER BY page_uid"
                )
            ],
        },
        "current_behavior_matches_engineering_expectation": matched,
        "capability_gap": expect.startswith("ADMIT") and not grid,
    }
    db.close()
    return record


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--work-dir", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument(
        "--case",
        action="append",
        default=None,
        help="run only the named case(s); repeatable",
    )
    args = parser.parse_args()
    work = Path(args.work_dir)
    work.mkdir(parents=True, exist_ok=True)
    selected = sorted(args.case) if args.case else sorted(CASES)
    records = [run_case(work, case) for case in selected]
    payload = {
        "scope": "CORE-Q9 synthetic production-pipeline grid-span characterization",
        "cases": len(records),
        "admission_cases_expected": sum(
            1 for r in records if r["engineering_expectation"]["expect"].startswith("ADMIT")
        ),
        "admission_cases_currently_met": sum(
            1
            for r in records
            if r["engineering_expectation"]["expect"].startswith("ADMIT")
            and r["current_behavior_matches_engineering_expectation"]
        ),
        "refusal_controls_currently_met": sum(
            1
            for r in records
            if r["engineering_expectation"]["expect"] == "REFUSE"
            and r["current_behavior_matches_engineering_expectation"]
        ),
        "refusal_controls": sum(
            1 for r in records if r["engineering_expectation"]["expect"] == "REFUSE"
        ),
        "records": records,
        "note": (
            "Synthetic fixtures characterize current production behaviour. They "
            "do not establish real-project engineering accuracy and are not a "
            "reason to add a production binding."
        ),
    }
    Path(args.out).write_text(
        json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "cases": payload["cases"],
                "admission_expected": payload["admission_cases_expected"],
                "admission_met": payload["admission_cases_currently_met"],
                "refusal_controls_met": payload["refusal_controls_currently_met"],
                "refusal_controls": payload["refusal_controls"],
            },
            indent=1,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
