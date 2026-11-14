"""DEV-only wrapper for the inert shadow title-block reader (EV-9C).

Reads a page map (one row per page) and writes one prediction row per page.

    python -m tools.titleblock_shadow --map MAP.tsv --out PREDICTIONS.tsv

The map is a tab-separated table with the columns ``sample_id, family,
data_dir, page_uid, file_index, page_index``. Every ``data_dir`` used must
appear in the map itself; the tool refuses anything else, so a map can never
point the reader at a directory the caller did not name.

``--mode shadow`` (the default) writes the reader's own four fields.
``--mode composed`` keeps the unchanged engine's persisted value for each field
unless the composed guard rejects it or it is empty, in which case the shadow
reader's value is used. ``--mode guard`` (EV-9C-G) keeps the engine value with
no shadow sheet-number or title fallback and applies only the two number guards.

In ``guard`` mode the reader runs over **whole files**: every persisted page of
a mapped page's file (same database, same ``sha256``) is loaded as context, in
page-index order, and only mapped pages are written. ``--context map`` runs the
map's pages only (the ablation control). ``--guard-variant`` selects one of the
frozen guard ablations. ``--census`` reports counts over every page of every
mapped data root instead of writing predictions.

The engine values are read from the page's persisted ``drawing_identities`` row
and its ``titleblock_fields`` rows, from the latest run that owns the page.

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
import time
from collections import Counter

if __package__ in (None, ""):  # pragma: no cover - direct script execution
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bim_engine.extraction import page_frame_size  # noqa: E402
from bim_engine.textgroups import spans_from_rows  # noqa: E402
from bim_engine.titleblock_shadow import (  # noqa: E402
    TITLEBLOCK_SHADOW_VERSION,
    GuardOptions,
    PageInput,
    number_cell_states,
    read_document,
)

_DB_NAME = "bim_review.sqlite3"

#: The frozen guard ablations (EV-9C-G; narrowed by EV-9C-G-G, 1.2.2).
GUARD_VARIANTS = {
    "engine_constants_only": GuardOptions(),
    "engine_plus_shadow_constants": GuardOptions(shadow_constants=True),
    "digit_overlap_on": GuardOptions(digit_overlap=True),
    "no_project_role": GuardOptions(project_role=False),
    "no_label_agreement": GuardOptions(label_agreement_keeps=False),
    "full": GuardOptions(shadow_constants=True),
    # The exact 1.2.1 default (digit containment for both rules, no label
    # confirmation): kept so the narrowing can be measured against it.
    "legacy_1_2_1": GuardOptions(
        digit_overlap=True, project_role_exact=False, label_agreement_keeps=False
    ),
}
#: The default is the smallest variant that reproduces every removal measured
#: on the labelled dev pages (the engine's own repeated number plus the
#: project-role rule). EV-9C-G-F: ``GuardOptions()`` itself is this default, so
#: the module and the tool freeze one artefact.
GUARD_DEFAULT_VARIANT = "engine_constants_only"

#: Deterministic bound on the context pages loaded from one file.
MAX_CONTEXT_PAGES = 300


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


def _latest_run(connection: sqlite3.Connection, page_uid: str) -> str | None:
    """The latest run that owns the page, or ``None`` (missing table is empty)."""
    try:
        row = connection.execute(
            "SELECT di.run_id AS run_id FROM drawing_identities di "
            "LEFT JOIN runs r ON r.run_id = di.run_id "
            "WHERE di.page_uid = ? "
            "ORDER BY COALESCE(r.created_at, '') DESC, di.run_id DESC LIMIT 1",
            (page_uid,),
        ).fetchone()
    except sqlite3.OperationalError:
        return None
    return row["run_id"] if row is not None else None


def _single_value(
    rows: list[sqlite3.Row], column: str, *, collapse: bool = True
) -> str:
    """One distinct non-empty value from `rows`, or ``""`` when ambiguous.

    ``collapse`` normalises whitespace for the composed reading. Guard mode
    takes the value verbatim so the engine's own title/revision bytes are what
    leave the tool (EV-9C-G condition).
    """
    values = {
        " ".join(str(row[column] or "").split()) if collapse else str(row[column] or "")
        for row in rows
    }
    values.discard("")
    return values.pop() if len(values) == 1 else ""


def _engine_values(
    connection: sqlite3.Connection, page_uid: str, *, collapse: bool = True
) -> dict[str, str]:
    """The unchanged engine's persisted reading of one page (fail closed)."""
    values = {"number": "", "title": "", "revision": "", "project": ""}
    run_id = _latest_run(connection, page_uid)
    if run_id is None:
        return values
    try:
        identities = connection.execute(
            "SELECT full_identifier, drawing_title, revision_issue "
            "FROM drawing_identities WHERE page_uid = ? AND run_id = ?",
            (page_uid, run_id),
        ).fetchall()
        fields = connection.execute(
            "SELECT field_value FROM titleblock_fields "
            "WHERE page_uid = ? AND run_id = ? AND field_key = 'project_number' "
            "ORDER BY field_id",
            (page_uid, run_id),
        ).fetchall()
    except sqlite3.OperationalError:
        return values
    values["number"] = _single_value(identities, "full_identifier", collapse=collapse)
    values["title"] = _single_value(identities, "drawing_title", collapse=collapse)
    values["revision"] = _single_value(
        identities, "revision_issue", collapse=collapse
    )
    values["project"] = _single_value(fields, "field_value", collapse=collapse)
    return values


def _page_input(
    connection: sqlite3.Connection,
    *,
    data_dir: str,
    page_uid: str,
    mode: str,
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
        engine_values=(
            _engine_values(connection, page_uid, collapse=mode != "guard")
            if mode in {"composed", "guard"}
            else {}
        ),
    )


def _guard_options(name: str) -> GuardOptions:
    """The frozen GuardOptions for a variant name; ``SystemExit`` when unknown."""
    try:
        return GUARD_VARIANTS[name]
    except KeyError:
        raise SystemExit(f"unknown guard variant: {name}") from None


def _file_page_uids(connection: sqlite3.Connection, sha256: str) -> list[str]:
    """Every persisted page of one file, in a deterministic page order."""
    return [
        str(row["page_uid"])
        for row in connection.execute(
            "SELECT page_uid FROM pages WHERE sha256 = ? "
            "ORDER BY page_index, page_uid",
            (sha256,),
        ).fetchall()
    ]


def _collect_pages(
    rows: list[dict[str, str]],
    *,
    mode: str,
    context: str,
) -> tuple[
    list[PageInput],
    list[tuple[str, str]],
    Counter[str],
    Counter[str],
]:
    """Build the mapped and context page inputs.

    Returns ``(pages, mapped, counts, context_by_family)`` where ``mapped`` is
    the map's ``(sample_id, page_uid)`` rows in map order. The pages list holds
    the context pages plus the mapped pages; the caller writes only the mapped
    rows. Context pages are loaded per file (same database, same ``sha256``)
    in page-index order, deterministically capped at ``MAX_CONTEXT_PAGES``
    (mapped pages are always kept).
    """
    allowed = allowed_dirs(rows)
    connections: dict[str, sqlite3.Connection] = {}
    counts: Counter[str] = Counter()
    context_by_family: Counter[str] = Counter()
    mapped: list[tuple[str, str]] = []
    groups: dict[tuple[str, str], dict[str, object]] = {}
    for row in rows:
        resolved = checked_dir(row["data_dir"], allowed)
        connection = connections.get(resolved)
        if connection is None:
            connection = _connect(row["data_dir"])
            connections[resolved] = connection
        try:
            meta = connection.execute(
                "SELECT sha256 FROM pages WHERE page_uid = ?",
                (row["page_uid"],),
            ).fetchone()
        except sqlite3.OperationalError:
            meta = None
        if meta is None:
            counts["page_unreadable"] += 1
            continue
        sha = str(meta["sha256"] or "")
        key = (resolved, sha) if sha else (resolved, "page:" + row["page_uid"])
        group = groups.setdefault(
            key, {"data_dir": row["data_dir"], "mapped": [], "family": row["family"]}
        )
        group["mapped"].append(row["page_uid"])  # type: ignore[union-attr]
        mapped.append((row["sample_id"], row["page_uid"]))

    mapped_uids = {uid for _sample, uid in mapped}
    pages: list[PageInput] = []
    for key in sorted(groups):
        group = groups[key]
        connection = connections[key[0]]
        group_mapped = list(group["mapped"])  # type: ignore[arg-type]
        uids = list(group_mapped)
        if context == "file" and not str(key[1]).startswith("page:"):
            uids = _file_page_uids(connection, str(key[1]))
            if len(uids) > MAX_CONTEXT_PAGES:
                counts["file_capped"] += 1
                kept = uids[:MAX_CONTEXT_PAGES]
                kept_set = set(kept)
                uids = kept + [uid for uid in group_mapped if uid not in kept_set]
        for uid in uids:
            page = _page_input(
                connection,
                data_dir=str(group["data_dir"]),
                page_uid=uid,
                mode=mode,
            )
            if page is None:
                counts[
                    "page_unreadable" if uid in mapped_uids else "context_page_unreadable"
                ] += 1
                continue
            pages.append(page)
            if uid not in mapped_uids:
                counts["context_pages"] += 1
                context_by_family[str(group["family"])] += 1

    for connection in connections.values():
        connection.close()
    return pages, mapped, counts, context_by_family


def _run_map(
    rows: list[dict[str, str]],
    args: argparse.Namespace,
    *,
    mode: str,
    context: str,
    options: GuardOptions | None = None,
) -> int:
    """Run one mode over the map and write the prediction TSV."""
    started = time.perf_counter()
    pages, mapped, counts, context_by_family = _collect_pages(
        rows, mode=mode, context=context
    )
    readings = read_document(pages, mode=mode, options=options)
    elapsed = round(time.perf_counter() - started, 3)

    fields = ("number", "title", "revision", "project")
    outputs: Counter[str] = Counter()
    with open(args.out, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(("sample_id",) + fields)
        for sample_id, page_uid in mapped:
            reading = readings[page_uid]
            writer.writerow(
                (sample_id,) + tuple(getattr(reading, name) for name in fields)
            )
            for name in fields:
                if getattr(reading, name):
                    outputs[f"{name}_emitted"] += 1
            for reason in reading.trace.values():
                outputs[f"reason:{reason}"] += 1

    summary = {
        "version": TITLEBLOCK_SHADOW_VERSION,
        "mode": mode,
        "context": context,
        "guard_variant": (
            args.guard_variant if mode == "guard" and options is not None else None
        ),
        "pages_in_map": len(rows),
        "mapped_pages_read": len(mapped),
        "files": len({page.file_key for page in pages}),
        "context_pages_added": counts["context_pages"],
        "context_pages_by_family": dict(sorted(context_by_family.items())),
        "elapsed_seconds": elapsed,
    }
    print(
        json.dumps(
            {
                "summary": summary,
                "counts": dict(sorted(counts.items())),
                "output": dict(sorted(outputs.items())),
            },
            indent=1,
        )
    )
    return 0


def _census(rows: list[dict[str, str]]) -> int:
    """Counts over every page of every mapped root (EV-9C-G census)."""
    allowed = allowed_dirs(rows)
    families: dict[str, set[str]] = {}
    directories: dict[str, str] = {}
    for row in rows:
        resolved = checked_dir(row["data_dir"], allowed)
        directories.setdefault(resolved, row["data_dir"])
        families.setdefault(resolved, set()).add(row["family"])

    started = time.perf_counter()
    per_family: dict[str, dict[str, int]] = {}
    pooled: Counter[str] = Counter()
    for resolved in sorted(directories):
        connection = _connect(directories[resolved])
        uids = [
            str(row["page_uid"])
            for row in connection.execute(
                "SELECT page_uid FROM pages ORDER BY page_index, page_uid"
            ).fetchall()
        ]
        pages: list[PageInput] = []
        unreadable = 0
        for uid in uids:
            page = _page_input(
                connection,
                data_dir=directories[resolved],
                page_uid=uid,
                mode="guard",
            )
            if page is None:
                unreadable += 1
                continue
            pages.append(page)
        connection.close()

        variants = {
            name: read_document(pages, mode="guard", options=_guard_options(name))
            for name in sorted(GUARD_VARIANTS)
        }
        primary = variants[GUARD_DEFAULT_VARIANT]
        cells = number_cell_states(pages)

        stats: Counter[str] = Counter()
        stats["pages"] = len(pages)
        stats["pages_unreadable"] = unreadable
        engines: dict[str, str] = {}
        file_numbers: dict[str, list[str]] = {}
        for page in pages:
            number = " ".join(
                str((page.engine_values or {}).get("number", "")).split()
            )
            if not number:
                continue
            engines[page.page_uid] = number
            file_numbers.setdefault(page.file_key, []).append(number)
        stats["files"] = len({page.file_key for page in pages})
        stats["files_with_3_or_more_number_pages"] = sum(
            1 for values in file_numbers.values() if len(values) >= 3
        )
        stats["pages_with_engine_number"] = len(engines)

        primary_rejected = {
            uid
            for uid, number in engines.items()
            if number and not primary[uid].number
        }
        stats["rejected_by_default"] = len(primary_rejected)
        stats["rejected_by_constant_element"] = sum(
            1
            for uid in engines
            if primary[uid].trace.get("number") == "guard_constant_rejected"
        )
        stats["rejected_by_project_role_element"] = sum(
            1
            for uid in engines
            if primary[uid].trace.get("number") == "guard_project_role_rejected"
        )
        for name in sorted(GUARD_VARIANTS):
            readings = variants[name]
            stats[f"rejected_by_{name}"] = sum(
                1
                for uid, number in engines.items()
                if number and not readings[uid].number
            )
        stats["silent_with_labelled_shadow_cell"] = sum(
            1 for uid in primary_rejected if cells.get(uid) in {"labelled", "read"}
        )
        stats["silent_with_read_shadow_number"] = sum(
            1 for uid in primary_rejected if cells.get(uid) == "read"
        )
        guard_files = {
            page.file_key for page in pages if page.page_uid in primary_rejected
        }
        stats["files_where_guard_fires"] = len(guard_files)
        # EV-9C-G-G: engine numbers the 1.2.1 rules rejected and 1.2.2 keeps,
        # and the reverse (which must be zero: 1.2.2 rejects a subset).
        legacy = variants["legacy_1_2_1"]
        stats["kept_now_rejected_by_legacy"] = sum(
            1
            for uid, number in engines.items()
            if number and primary[uid].number and not legacy[uid].number
        )
        stats["rejected_now_kept_by_legacy"] = sum(
            1
            for uid, number in engines.items()
            if number and not primary[uid].number and legacy[uid].number
        )
        # Guard mode must decide the project exactly as the 1.2.1 rules did.
        stats["project_differs_from_legacy"] = sum(
            1 for uid in primary if primary[uid].project != legacy[uid].project
        )
        # Causal: the trace is set only when the confirmation overrode the
        # constant rule.
        stats["kept_by_label_confirmation"] = sum(
            1
            for uid in engines
            if primary[uid].trace.get("number") == "guard_engine_label_confirmed"
        )
        stats["distinct_engine_numbers_in_guard_files"] = sum(
            len(set(file_numbers[file_key])) for file_key in guard_files
        )

        family_label = "+".join(sorted(families[resolved]))
        per_family[family_label] = dict(sorted(stats.items()))
        for name, value in stats.items():
            pooled[name] += value

    elapsed = round(time.perf_counter() - started, 3)
    print(
        json.dumps(
            {
                "version": TITLEBLOCK_SHADOW_VERSION,
                "census": {
                    "roots": len(directories),
                    "elapsed_seconds": elapsed,
                    "per_family": per_family,
                    "pooled": dict(sorted(pooled.items())),
                },
            },
            indent=1,
        )
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    """Run the reader over the map and write predictions; returns the exit code."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map", required=True)
    parser.add_argument("--out")
    parser.add_argument(
        "--mode",
        choices=("shadow", "composed", "guard"),
        default="shadow",
        help="shadow reads its own values; composed keeps the engine value unless a guard rejects it; "
        "guard keeps the engine value with no shadow number/title fallback",
    )
    parser.add_argument(
        "--guard-variant",
        choices=tuple(sorted(GUARD_VARIANTS)),
        default=GUARD_DEFAULT_VARIANT,
        help="guard mode only: the frozen ablation to run",
    )
    parser.add_argument(
        "--context",
        choices=("file", "map"),
        default=None,
        help="guard mode only: whole-file context (default) or the map's pages only",
    )
    parser.add_argument(
        "--census",
        action="store_true",
        help="report counts over every page of every mapped data root; writes no predictions",
    )
    args = parser.parse_args(argv)

    rows = _read_map(args.map)
    if args.census:
        return _census(rows)
    if not args.out:
        parser.error("--out is required unless --census is given")

    context = args.context or ("file" if args.mode == "guard" else "map")
    if context == "file" and args.mode != "guard":
        parser.error("--context file is implemented for guard mode only")
    options = _guard_options(args.guard_variant) if args.mode == "guard" else None
    return _run_map(rows, args, mode=args.mode, context=context, options=options)


if __name__ == "__main__":
    raise SystemExit(main())
