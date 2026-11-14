"""DEV-only wrapper for the inert shadow title-block reader (EV-9C).

Reads a page map (one row per page) and writes one prediction row per page.

    python -m tools.titleblock_shadow --map MAP.tsv --out PREDICTIONS.tsv

The map is a tab-separated table with the columns ``sample_id, family,
data_dir, page_uid, file_index, page_index``. Every ``data_dir`` used must
appear in the map itself; the tool refuses anything else, so a map can never
point the reader at a directory the caller did not name.

Every database is opened read-only (``mode=ro``). Nothing is written anywhere
except the output TSV. Standard output carries counts only: no drawing number,
title, file name or project name is ever printed.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sqlite3
import sys
from collections import Counter

if __package__ in (None, ""):  # pragma: no cover - direct script execution
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bim_engine.extraction import page_frame_size  # noqa: E402
from bim_engine.textgroups import spans_from_rows  # noqa: E402
from bim_engine.titleblock_shadow import (  # noqa: E402
    TITLEBLOCK_SHADOW_VERSION,
    PageInput,
    read_document,
)

_DB_NAME = "bim_review.sqlite3"


def _read_map(path: str) -> list[dict[str, str]]:
    """Read the map TSV and check that its required columns exist."""
    with open(path, encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    required = {"sample_id", "family", "data_dir", "page_uid"}
    missing = required - set(rows[0].keys() if rows else [])
    if missing:
        raise SystemExit(f"map is missing columns: {sorted(missing)}")
    return rows


def allowed_dirs(rows: list[dict[str, str]]) -> set[str]:
    """The exact data directories a map names. Nothing else is ever opened."""
    return {os.path.normcase(os.path.abspath(row["data_dir"])) for row in rows}


def checked_dir(data_dir: str, allowed: set[str]) -> str:
    """Return the resolved directory when the map names it, else ``SystemExit``."""
    resolved = os.path.normcase(os.path.abspath(data_dir))
    if resolved not in allowed:
        raise SystemExit("refusing a data directory that is not in the map")
    return resolved


def _connect(data_dir: str) -> sqlite3.Connection:
    """Open the run database read-only; ``SystemExit`` when it is absent."""
    database = os.path.join(data_dir, _DB_NAME)
    if not os.path.isfile(database):
        raise SystemExit("database not found in the mapped data directory")
    uri = "file:" + database.replace("\\", "/") + "?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
    connection.row_factory = sqlite3.Row
    return connection


def _page_input(
    connection: sqlite3.Connection,
    *,
    data_dir: str,
    page_uid: str,
) -> PageInput | None:
    """One page input, or ``None`` when the page is missing or has no frame."""
    page = connection.execute(
        "SELECT sha256, rotation, width_pt, height_pt, crop_x0, crop_y0, "
        "crop_x1, crop_y1, rect_x0, rect_y0, rect_x1, rect_y1 "
        "FROM pages WHERE page_uid = ?",
        (page_uid,),
    ).fetchone()
    if page is None:
        return None
    spans = connection.execute(
        "SELECT block_no, line_no, span_no, text, x0, y0, x1, y1, font, size, "
        "direction_x, direction_y FROM text_spans WHERE page_uid = ? "
        "ORDER BY block_no, line_no, span_no",
        (page_uid,),
    ).fetchall()
    width, height = page_frame_size(page)
    if not (width and height):
        return None
    return PageInput(
        page_uid=page_uid,
        file_key=f"{data_dir}|{page['sha256']}",
        width=float(width),
        height=float(height),
        rotation=int(page["rotation"] or 0),
        spans=tuple(spans_from_rows(spans)),
    )


def main(argv: list[str] | None = None) -> int:
    """Run the reader over the map and write predictions; returns the exit code."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)

    rows = _read_map(args.map)
    allowed = allowed_dirs(rows)

    pages: list[PageInput] = []
    samples: dict[str, str] = {}
    counts: Counter[str] = Counter()
    connections: dict[str, sqlite3.Connection] = {}
    for row in rows:
        data_dir = row["data_dir"]
        resolved = checked_dir(data_dir, allowed)
        connection = connections.get(resolved)
        if connection is None:
            connection = _connect(data_dir)
            connections[resolved] = connection
        page = _page_input(connection, data_dir=data_dir, page_uid=row["page_uid"])
        if page is None:
            counts["page_unreadable"] += 1
            continue
        pages.append(page)
        samples[page.page_uid] = row["sample_id"]
        counts["pages_read"] += 1

    readings = read_document(pages)

    fields = ("number", "title", "revision", "project")
    with open(args.out, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(("sample_id",) + fields)
        for page in pages:
            reading = readings[page.page_uid]
            writer.writerow(
                (samples[page.page_uid],)
                + tuple(getattr(reading, name) for name in fields)
            )
            for name in fields:
                if getattr(reading, name):
                    counts[f"{name}_emitted"] += 1
            for reason in reading.trace.values():
                counts[f"reason:{reason}"] += 1

    for connection in connections.values():
        connection.close()

    summary = {
        "version": TITLEBLOCK_SHADOW_VERSION,
        "pages_in_map": len(rows),
        "files": len({page.file_key for page in pages}),
    }
    print(json.dumps({"summary": summary, "counts": dict(sorted(counts.items()))}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
