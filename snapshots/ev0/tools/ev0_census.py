"""EV-0A census helper: counts only, never drawing text.

The EV-0A phase needs to know which real drawing sets exist, how many PDFs and
pages they contain, how many pages carry native text rather than a raster
image, whether a page looks like a drawing register, and whether printed
drawing numbers repeat or carry several revisions. This module answers exactly
those questions.

Privacy: every function returns counts, booleans and identifier classes. It
never prints or stores drawing text, drawing numbers, titles, project names or
file names. ``register_like`` reads page text in memory only to classify the
page; the text is never returned.

It is a snapshot measurement tool, not production code and not a second
indexer: indexing itself is done by the production bridge (``scan`` +
``pipeline``).

Usage:
    python snapshots/ev0/tools/ev0_census.py census \
        --source-root <dir> --data-dir <dir> --out <file.json>
    python snapshots/ev0/tools/ev0_census.py assemble \
        --registry <registry.json> --out snapshots/ev0/inventory.json
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

MIN_NATIVE_TEXT_CHARS = 20
DB_FILENAME = "bim_review.sqlite3"

# A conservative drawing-number shape. A bare integer is deliberately excluded:
# dimension text is a bare integer and must not make a notes page look like a
# register. Requiring a letter or a separator keeps the test narrow.
_CODE_RE = re.compile(r"^[A-Za-z]{0,6}[-.]?\d{1,6}(?:[-.][A-Za-z0-9]{1,8}){0,4}$")


def _identifier_like(token: str) -> bool:
    value = token.strip("()[]{},;:'\"")
    if not value or not any(ch.isdigit() for ch in value):
        return False
    if not any(ch.isalpha() for ch in value) and "-" not in value and "." not in value:
        return False
    return bool(_CODE_RE.match(value))


def register_like(text: str) -> bool:
    """True when native page text looks like a table of drawing numbers + titles.

    Deliberately conservative: at least ten rows must carry an
    identifier-shaped token plus a second token, and those rows must be at
    least 60 % of the non-empty lines. A normal drawing page with dimension
    text does not qualify because bare integers are not identifiers.
    """
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) < 12:
        return False
    identifier_lines = 0
    for line in lines:
        tokens = [token for token in line.split() if any(ch.isalnum() for ch in token)]
        if len(tokens) >= 2 and any(_identifier_like(token) for token in tokens):
            identifier_lines += 1
    return identifier_lines >= 10 and identifier_lines / len(lines) >= 0.6


def table_like(page) -> bool:
    """True when the page carries an aligned multi-row code column.

    This is a weaker, structural signal than :func:`register_like`: it finds a
    table shape (at least ten rows whose first identifier-shaped token starts
    at the same x position within 3 pt, each row with a second token) even when
    the page also carries notes. It can be a schedule or an index, so it is
    reported as a candidate only, never as a confirmed drawing register.
    """
    rows: dict[tuple[int, int], list] = {}
    for word in page.get_text("words"):
        rows.setdefault((word[5], word[6]), []).append(word)
    entries: list[tuple[float, float, int]] = []
    for words in rows.values():
        words.sort(key=lambda word: word[0])
        code = next((word for word in words if _identifier_like(word[4])), None)
        if code is not None:
            entries.append((round(code[0], 1), words[0][1], len(words)))
    if not entries:
        return False
    for x0, _, _ in entries:
        cluster = [entry for entry in entries if abs(entry[0] - x0) <= 3.0 and entry[2] >= 2]
        if len(cluster) >= 10:
            span = max(entry[1] for entry in cluster) - min(entry[1] for entry in cluster)
            if span >= 50.0:
                return True
    return False


def page_census(pdf_path: Path) -> dict:
    """Count pages, native-text pages, raster pages, register/table-like pages."""
    import fitz

    with fitz.open(str(pdf_path)) as doc:
        total = doc.page_count
        native = raster = register = table = 0
        for page in doc:
            text = page.get_text("text") or ""
            if len(text.strip()) >= MIN_NATIVE_TEXT_CHARS:
                native += 1
            else:
                raster += 1
            if register_like(text):
                register += 1
            if table_like(page):
                table += 1
    return {
        "pages": total,
        "native_pages": native,
        "raster_pages": raster,
        "register_like_pages": register,
        "table_like_pages": table,
    }


def directory_census(root: Path) -> dict:
    """Aggregate the page census over every PDF under ``root`` (no names kept)."""
    totals = {
        "pdf_count": 0,
        "pages": 0,
        "native_pages": 0,
        "raster_pages": 0,
        "register_like_pages": 0,
        "table_like_pages": 0,
        "pdf_read_errors": 0,
        "largest_pdf_pages": 0,
    }
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() != ".pdf":
            continue
        totals["pdf_count"] += 1
        try:
            census = page_census(path)
        except Exception:  # noqa: BLE001 - a broken PDF is recorded, not raised
            totals["pdf_read_errors"] += 1
            continue
        for key in ("pages", "native_pages", "raster_pages", "register_like_pages", "table_like_pages"):
            totals[key] += census[key]
        totals["largest_pdf_pages"] = max(totals["largest_pdf_pages"], census["pages"])
    return totals


def db_census(data_dir: Path) -> dict:
    """Read the engine's own persisted identity/comparison data (counts only)."""
    db_path = data_dir / DB_FILENAME
    if not db_path.exists():
        return {"available": False, "reason": "database_missing"}
    try:
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    except sqlite3.Error:
        return {"available": False, "reason": "database_unreadable"}
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute(
            "SELECT run_id, status FROM runs ORDER BY created_at DESC, rowid DESC LIMIT 1"
        ).fetchone()
        if row is None:
            return {"available": True, "reason": "no_run_row"}
        run_id = str(row["run_id"])

        def scalar(sql: str, *args):
            return int(conn.execute(sql, args).fetchone()[0] or 0)

        pages = scalar("SELECT COUNT(*) FROM run_pages WHERE run_id = ?", run_id)
        pages_with_identity = scalar(
            "SELECT COUNT(DISTINCT page_uid) FROM drawing_identities "
            "WHERE run_id = ? AND normalized_identifier IS NOT NULL "
            "AND TRIM(normalized_identifier) <> ''",
            run_id,
        )
        identity_rows = conn.execute(
            "SELECT normalized_identifier, "
            "COUNT(DISTINCT page_uid) AS page_count, "
            "COUNT(DISTINCT NULLIF(TRIM(revision_issue), '')) AS revision_count "
            "FROM drawing_identities WHERE run_id = ? "
            "AND normalized_identifier IS NOT NULL "
            "AND TRIM(normalized_identifier) <> '' "
            "GROUP BY normalized_identifier",
            (run_id,),
        ).fetchall()
        shared = [r for r in identity_rows if int(r["page_count"] or 0) >= 2]
        revisioned = [r for r in identity_rows if int(r["revision_count"] or 0) >= 2]
        source_counts = {
            str(r["identifier_source"]): int(r["n"])
            for r in conn.execute(
                "SELECT identifier_source, COUNT(*) AS n FROM drawing_identities "
                "WHERE run_id = ? GROUP BY identifier_source",
                (run_id,),
            )
        }

        def optional_scalar(sql: str, *args):
            try:
                return scalar(sql, *args)
            except sqlite3.Error:
                return None

        return {
            "available": True,
            "run_status": str(row["status"]),
            "pages": pages,
            "pages_with_identity": pages_with_identity,
            "distinct_identifiers": len(identity_rows),
            "identifiers_shared_by_multiple_pages": len(shared),
            "pages_sharing_identifier": sum(int(r["page_count"]) for r in shared),
            "identifiers_with_multiple_revisions": len(revisioned),
            "identity_source_counts": source_counts,
            "annotations": optional_scalar(
                "SELECT COUNT(*) FROM dimension_annotations WHERE run_id = ?", run_id
            ),
            "visual_comparisons": optional_scalar(
                "SELECT COUNT(*) FROM visual_comparisons WHERE run_id = ?", run_id
            ),
            "visual_findings": optional_scalar(
                "SELECT COUNT(*) FROM visual_findings WHERE run_id = ?", run_id
            ),
            "rule_findings": optional_scalar(
                "SELECT COUNT(*) FROM findings WHERE run_id = ?", run_id
            ),
        }
    finally:
        conn.close()


def cmd_census(args: argparse.Namespace) -> int:
    source_root = Path(args.source_root)
    data_dir = Path(args.data_dir)
    payload = {
        "source_root": str(source_root),
        "data_root": str(data_dir),
        "pdf": directory_census(source_root) if source_root.is_dir() else {"absent": True},
        "db": db_census(data_dir),
    }
    Path(args.out).write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload["pdf"], sort_keys=True))
    return 0


def cmd_assemble(args: argparse.Namespace) -> int:
    registry = json.loads(Path(args.registry).read_text(encoding="utf-8-sig"))
    families = []
    for entry in registry:
        item = dict(entry)
        census_path = entry.get("census_path")
        if census_path:
            path = Path(census_path)
            if path.exists():
                census = json.loads(path.read_text(encoding="utf-8"))
                item["pdf"] = census.get("pdf")
                item["db"] = census.get("db")
            else:
                item["census_missing"] = True
        item.pop("census_path", None)
        for key in ("data_root", "run_id", "run_status", "error_class"):
            item.setdefault(key, None)
        item.setdefault("index_s", None)
        families.append(item)
    payload = {
        "phase": "EV-0A",
        "note": (
            "Counts only. No drawing text, drawing number, title, project name or "
            "file name is stored. Held-out families are excluded entirely."
        ),
        "families": families,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {out} ({len(families)} families)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_census = sub.add_parser("census", help="Profile one family's PDFs and database.")
    p_census.add_argument("--source-root", required=True)
    p_census.add_argument("--data-dir", required=True)
    p_census.add_argument("--out", required=True)
    p_census.set_defaults(func=cmd_census)

    p_assemble = sub.add_parser("assemble", help="Merge per-family census files.")
    p_assemble.add_argument("--registry", required=True)
    p_assemble.add_argument("--out", required=True)
    p_assemble.set_defaults(func=cmd_assemble)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
