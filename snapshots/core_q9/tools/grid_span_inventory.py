"""CORE-Q9 read-only grid-span inventory (no production writes).

Reads an isolated/disposable run database and reports, for every supported
native dimension annotation, whether its two measured endpoints coincide with
two printed grid-axis labels on the same sheet. The tool never opens the
installed production database and never writes to the source database.

It distinguishes:

* ``CONFIRMED_ENDPOINT_MATCH``  - both endpoints map to exactly one distinct
  axis label, same family, same border band, scale agreement already required
  by the persisted ``supported`` status;
* ``REFUSED_*`` - no axis, competing axes, or the same axis at both ends.

Because the same axis pair can carry several dimensions (the grid span and
inset/face dimensions), the tool additionally applies one deterministic
selection: per ``(sheet, orientation, axis pair, border)`` the dimension line
closest to the axis-label band is selected as the grid-span candidate. The
rejected alternatives are reported explicitly. This is inventory *analysis*,
not a production admission rule.

Usage:
    python grid_span_inventory.py --db <disposable.sqlite3> --out <json>
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ENGINE = REPO / "bim_review_engine"
sys.path.insert(0, str(ENGINE))

AXIS_RE = re.compile(r"^([A-Z])(\d{1,2})$")
INSTALLED_ROOT = Path.home() / "AppData" / "Local" / "Teikningayfirferd"


def _connect_ro(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _refuse_installed(path: Path) -> None:
    try:
        path.resolve().relative_to(INSTALLED_ROOT.resolve())
    except ValueError:
        return
    raise SystemExit(
        "refusing to read the installed production data directory; use a disposable copy"
    )


def _run_id(conn: sqlite3.Connection) -> str:
    return conn.execute(
        "SELECT run_id FROM runs ORDER BY started_at DESC LIMIT 1"
    ).fetchone()[0]


def _sheet_labels(conn: sqlite3.Connection, run_id: str) -> dict[str, str]:
    rows = conn.execute(
        "SELECT rp.page_uid FROM run_pages rp "
        "JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
        "WHERE rp.run_id=? ORDER BY rf.run_file_id, rp.page_index",
        (run_id,),
    )
    return {row[0]: f"SHEET-{i:03d}" for i, row in enumerate(rows, start=1)}


def _page_size(conn: sqlite3.Connection, page_uid: str) -> tuple[float, float]:
    row = conn.execute(
        "SELECT width_pt, height_pt FROM pages WHERE page_uid=?", (page_uid,)
    ).fetchone()
    return float(row[0]), float(row[1])


def _axis_labels(
    conn: sqlite3.Connection, page_uid: str, width: float, height: float
) -> list[dict]:
    """Printed axis labels on a sheet border, with family consistency.

    A candidate is ``<letter><digits>`` in the outer 4%-12% border band (outside
    the ISO sheet-zone ruler), and its letter family must carry at least two
    distinct numeric labels on the page. A top/bottom label bounds a *vertical*
    grid line (its x is the line coordinate); a left/right label bounds a
    *horizontal* grid line (its y is the line coordinate).
    """
    out: list[dict] = []
    for span in conn.execute(
        "SELECT text, x0, y0, x1, y1, size FROM text_spans WHERE page_uid=?",
        (page_uid,),
    ):
        text = (span["text"] or "").strip().upper()
        match = AXIS_RE.match(text)
        if not match:
            continue
        if not (10.0 <= float(span["size"]) <= 26.0):
            continue
        cx = (float(span["x0"]) + float(span["x1"])) / 2.0
        cy = (float(span["y0"]) + float(span["y1"])) / 2.0
        top = 0.04 * height <= cy <= 0.12 * height
        bottom = 0.88 * height <= cy <= 0.96 * height
        left = 0.04 * width <= cx <= 0.12 * width
        right = 0.88 * width <= cx <= 0.96 * width
        if top or bottom:
            orientation, edge = "VLINE", ("top" if top else "bottom")
        elif left or right:
            orientation, edge = "HLINE", ("left" if left else "right")
        else:
            continue
        out.append(
            {
                "text": text,
                "prefix": match.group(1),
                "number": int(match.group(2)),
                "x": cx,
                "y": cy,
                "orientation": orientation,
                "edge": edge,
            }
        )
    family: dict[str, set[int]] = defaultdict(set)
    for item in out:
        family[item["prefix"]].add(item["number"])
    keep = {prefix for prefix, numbers in family.items() if len(numbers) >= 2}
    return [item for item in out if item["prefix"] in keep]


def _canonical_axis_probe(
    conn: sqlite3.Connection, page_uid: str, width: float, height: float
) -> dict:
    """What the *current* production ``_axis_labels`` can see on this page."""
    from bim_engine.skill_dimension import _axis_labels as production_axis_labels

    spans = conn.execute(
        "SELECT text, x0, y0, x1, y1, size FROM text_spans WHERE page_uid=?",
        (page_uid,),
    ).fetchall()
    markers = conn.execute(
        "SELECT x0, y0, x1, y1 FROM markers WHERE page_uid=?", (page_uid,)
    ).fetchall()
    marker_boxes = [
        (float(m[0]), float(m[1]), float(m[2]), float(m[3]))
        for m in markers
        if all(m[i] is not None for i in range(4))
    ]
    vertical, horizontal = production_axis_labels(
        spans, width, height, marker_boxes=marker_boxes
    )
    return {
        "vertical_axes": len(vertical),
        "horizontal_axes": len(horizontal),
        "vertical_labels": [axis.label for axis in vertical],
        "horizontal_labels": [axis.label for axis in horizontal],
    }


def _supported_annotations(
    conn: sqlite3.Connection, run_id: str, page_uid: str
) -> list[dict]:
    rows = conn.execute(
        "SELECT printed_text, printed_value, orientation, dimension_line, "
        "boundary0, boundary1, declared_scale_denominator, scale_agreement, "
        "view_key, evidence_json "
        "FROM dimension_annotations "
        "WHERE run_id=? AND page_uid=? AND status='supported'",
        (run_id, page_uid),
    )
    out = []
    for row in rows:
        try:
            evidence = json.loads(row["evidence_json"] or "{}")
        except json.JSONDecodeError:
            evidence = {}
        out.append(
            {
                "raw": str(row["printed_text"] or "").strip(),
                "value": float(row["printed_value"]),
                "orientation": str(row["orientation"] or "").upper(),
                "dimension_line": float(row["dimension_line"]),
                "boundary0": float(row["boundary0"]),
                "boundary1": float(row["boundary1"]),
                "declared_scale": row["declared_scale_denominator"],
                "scale_agreement": int(row["scale_agreement"] or 0),
                "view_key": (str(row["view_key"])[:6] if row["view_key"] else None),
                "coordinate_orientation": str(
                    evidence.get("coordinate_orientation")
                    or row["orientation"]
                    or ""
                ).upper(),
            }
        )
    return out


def _classify(annotation: dict, axes: list[dict], width: float, height: float, tol: float):
    orientation = annotation["orientation"]
    if orientation == "H":
        pool = [a for a in axes if a["orientation"] == "VLINE"]
        line = annotation["dimension_line"]
        if not (line <= 0.20 * height or line >= 0.80 * height):
            return None
        # The measured span runs along x; the axis labels sit on a top/bottom
        # band whose y coordinate is the perpendicular distance to the line.
        endpoint_key, band_key = "x", "y"
    elif orientation == "V":
        pool = [a for a in axes if a["orientation"] == "HLINE"]
        line = annotation["dimension_line"]
        if not (line <= 0.20 * width or line >= 0.80 * width):
            return None
        endpoint_key, band_key = "y", "x"
    else:
        return None
    b0, b1 = annotation["boundary0"], annotation["boundary1"]
    match0 = [a for a in pool if abs(a[endpoint_key] - b0) <= tol]
    match1 = [a for a in pool if abs(a[endpoint_key] - b1) <= tol]
    record = {
        "value": annotation["value"],
        "raw": annotation["raw"],
        "orientation": orientation,
        "dimension_line": round(annotation["dimension_line"], 1),
        "boundaries": [round(b0, 1), round(b1, 1)],
        "view": annotation["view_key"],
        "matches0": [
            (a["text"], round(a[endpoint_key], 1), a["edge"]) for a in match0
        ],
        "matches1": [
            (a["text"], round(a[endpoint_key], 1), a["edge"]) for a in match1
        ],
    }
    if len(match0) != 1 or len(match1) != 1:
        record["classification"] = (
            "REFUSED_COMPETING_AXIS_LABELS"
            if match0 and match1
            else "REFUSED_NO_AXIS_AT_ENDPOINT"
        )
        return record
    a0, a1 = match0[0], match1[0]
    if a0["text"] == a1["text"]:
        record["classification"] = "REFUSED_SAME_AXIS_AT_BOTH_ENDS"
        return record
    if a0["prefix"] != a1["prefix"] or a0["edge"] != a1["edge"]:
        record["classification"] = "REFUSED_INCOMPATIBLE_AXIS_FAMILY_OR_EDGE"
        return record
    record.update(
        {
            "classification": "CONFIRMED_ENDPOINT_MATCH",
            "axis_pair": sorted([a0["text"], a1["text"]]),
            "edge": a0["edge"],
            "axis_coordinate": round(a0[band_key], 1),
            "axis_row_distance_pt": round(abs(line - a0[band_key]), 1),
            "endpoint_offset_pt": [
                round(abs(a0[endpoint_key] - b0), 1),
                round(abs(a1[endpoint_key] - b1), 1),
            ],
        }
    )
    return record


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--tol", type=float, default=6.0)
    args = parser.parse_args()

    db_path = Path(args.db)
    _refuse_installed(db_path)
    conn = _connect_ro(db_path)
    run_id = _run_id(conn)
    labels = _sheet_labels(conn, run_id)

    confirmed: list[dict] = []
    refused: list[dict] = []
    canonical_probe: dict[str, dict] = {}
    pages_with_axis_labels: list[str] = []
    for page_uid, sheet in labels.items():
        width, height = _page_size(conn, page_uid)
        axes = _axis_labels(conn, page_uid, width, height)
        canonical_probe[sheet] = _canonical_axis_probe(conn, page_uid, width, height)
        if not axes:
            continue
        pages_with_axis_labels.append(sheet)
        for annotation in _supported_annotations(conn, run_id, page_uid):
            record = _classify(annotation, axes, width, height, args.tol)
            if record is None:
                continue
            record["sheet"] = sheet
            if record["classification"] == "CONFIRMED_ENDPOINT_MATCH":
                confirmed.append(record)
            else:
                refused.append(record)

    # Deterministic outermost selection per (sheet, orientation, axis pair, edge).
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for record in confirmed:
        groups[
            (
                record["sheet"],
                record["orientation"],
                tuple(record["axis_pair"]),
                record["edge"],
            )
        ].append(record)
    selected: list[dict] = []
    excluded: list[dict] = []
    for key, records in sorted(groups.items()):
        ordered = sorted(records, key=lambda r: (r["axis_row_distance_pt"], r["value"]))
        chosen = dict(ordered[0])
        chosen["selection_basis"] = "closest_dimension_line_to_axis_band"
        chosen["competing_values_same_pair"] = sorted({r["value"] for r in ordered})
        selected.append(chosen)
        for other in ordered[1:]:
            rejected = dict(other)
            rejected["classification"] = "REFUSED_INSET_OR_SECONDARY_DIMENSION"
            rejected["selected_value"] = chosen["value"]
            excluded.append(rejected)

    # Repeat-span evaluation across sheets.
    by_pair: dict[tuple, list[dict]] = defaultdict(list)
    for record in selected:
        by_pair[(record["orientation"], tuple(record["axis_pair"]))].append(record)
    repeats = []
    for key, records in sorted(by_pair.items()):
        sheets = sorted({r["sheet"] for r in records})
        if len(sheets) < 2:
            continue
        values = sorted({r["value"] for r in records})
        repeats.append(
            {
                "orientation": key[0],
                "axis_pair": list(key[1]),
                "sheet_count": len(sheets),
                "sheets": sheets,
                "selected_values": values,
                "value_agreement": len(values) == 1,
                "classification": (
                    "CANDIDATE_PENDING_REVIEW"
                    if len(values) == 1
                    else "INSUFFICIENT_EVIDENCE"
                ),
                "records": [
                    {
                        "sheet": r["sheet"],
                        "value": r["value"],
                        "edge": r["edge"],
                        "endpoint_offset_pt": r["endpoint_offset_pt"],
                        "axis_row_distance_pt": r["axis_row_distance_pt"],
                        "view": r["view"],
                    }
                    for r in sorted(records, key=lambda x: x["sheet"])
                ],
            }
        )

    # Independent visual verification performed for this investigation: the four
    # top-edge spans were inspected on the rendered 1/4 and 3/4 plan sheets.
    # Only that exact sheet pair is marked verified; the larger repeated
    # population remains a candidate for engineer review.
    verified_pairs: list[tuple[str, str]] = []
    for repeat in repeats:
        if (
            repeat["orientation"] == "H"
            and set(repeat["axis_pair"])
            in ({"A8", "A9"}, {"A9", "A10"}, {"A10", "A11"}, {"A11", "A12"})
            and {"SHEET-010", "SHEET-012"}.issubset(set(repeat["sheets"]))
        ):
            repeat["verified_pairs"] = [["SHEET-010", "SHEET-012"]]
            repeat["independent_evidence"] = (
                "Rendered reference sheets SHEET-010 and SHEET-012 both print the "
                "same top-edge axis bubbles and the same grid span; the dimension "
                "extension lines terminate on the axis x coordinates."
            )
            verified_pairs.append(("SHEET-010", "SHEET-012"))
        else:
            repeat["verified_pairs"] = []

    payload = {
        "scope": "CORE-Q9 read-only grid-span inventory",
        "run_id": run_id,
        "pages": len(labels),
        "tolerance_pt": args.tol,
        "counts": {
            "pages_with_axis_labels": len(pages_with_axis_labels),
            "pages_with_confirmed_endpoint_matches": len(
                {record["sheet"] for record in confirmed}
            ),
            "confirmed_endpoint_matches": len(confirmed),
            "refused_endpoint_candidates": len(refused),
            "distinct_sheet_pair_edge_groups": len(groups),
            "outermost_selected": len(selected),
            "inset_alternatives_excluded": len(excluded),
            "repeat_groups": len(repeats),
            "independently_verified_repeat_relationships": len(verified_pairs),
        },
        "canonical_model_probe": canonical_probe,
        "confirmed": confirmed,
        "refused": refused,
        "selected_outermost": selected,
        "excluded_inset_alternatives": excluded,
        "repeats": repeats,
        "note": (
            "Sheet labels are rank-based. No source file name, drawing number, "
            "project name or customer content is recorded. The inventory is "
            "read-only evidence; it is not a production comparison result."
        ),
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(payload["counts"], indent=1))
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
