r"""Validate Phase 2 extraction against a manually labelled ground-truth sample.

Runs entirely offline against the local SQLite index and a labelled fixture
supplied with ``--fixture`` (default ``tests/fixtures/ground_truth.json``).
Reports precision/recall for callout extraction and checks the documented
negative cases. The developer-reviewed fixture derived from the real drawing
collection is confidential and is not published; supply your own with
``--fixture``.

Usage (PowerShell, from the bim_review_engine directory):
    python tools/validate_collection.py --fixture <labelled-fixture.json>
    python tools/validate_collection.py --data-dir "C:\path\to\data"
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
from pathlib import Path

DIMENSION_RE = re.compile(r"^\+?\d{1,4}(?:[.,]\d{1,3})?\s*(?:mm)?$")


def _connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def _pick_run(conn: sqlite3.Connection) -> str | None:
    row = conn.execute(
        'SELECT run_id, COUNT(*) n FROM "references" GROUP BY run_id ORDER BY n DESC LIMIT 1'
    ).fetchone()
    return row["run_id"] if row else None


def _load_ground_truth(path: Path) -> dict:
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def _actual_callouts(conn: sqlite3.Connection, run_id: str) -> dict[str, set]:
    rows = conn.execute(
        """
        SELECT rf.rel_path, mk.marker_label, r.normalized_identifier
        FROM "references" r
        JOIN run_pages rp ON rp.run_id = r.run_id AND rp.page_uid = r.page_uid
        JOIN run_files rf ON rf.run_file_id = rp.run_file_id
        JOIN markers mk ON mk.marker_id = r.marker_id
        WHERE r.run_id = ? AND r.reference_type = 'callout_target'
        """,
        (run_id,),
    ).fetchall()
    out: dict[str, set] = {}
    for r in rows:
        key = os.path.basename(r["rel_path"])
        out.setdefault(key, set()).add((r["marker_label"], r["normalized_identifier"]))
    return out


def _actual_notes(conn: sqlite3.Connection, run_id: str) -> dict[str, set]:
    rows = conn.execute(
        """
        SELECT rf.rel_path, r.normalized_identifier
        FROM "references" r
        JOIN run_pages rp ON rp.run_id = r.run_id AND rp.page_uid = r.page_uid
        JOIN run_files rf ON rf.run_file_id = rp.run_file_id
        WHERE r.run_id = ? AND r.reference_type IN ('note_reference','body_standalone')
        """,
        (run_id,),
    ).fetchall()
    out: dict[str, set] = {}
    for r in rows:
        key = os.path.basename(r["rel_path"])
        out.setdefault(key, set()).add(r["normalized_identifier"])
    return out


def _border_callouts(conn: sqlite3.Connection, run_id: str) -> list:
    return conn.execute(
        """
        SELECT mk.marker_label, mk.x0, mk.y0 FROM markers mk
        WHERE mk.run_id = ? AND mk.method = 'callout_marker_above'
          AND (mk.y1 < 70 OR mk.x0 < 80 OR mk.x0 > 2300)
        """,
        (run_id,),
    ).fetchall()


def _dimension_targets(conn: sqlite3.Connection, run_id: str) -> list:
    rows = conn.execute(
        'SELECT DISTINCT normalized_identifier FROM "references" WHERE run_id = ?',
        (run_id,),
    ).fetchall()
    return [r["normalized_identifier"] for r in rows if DIMENSION_RE.match(r["normalized_identifier"])]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    default_dir = Path(__file__).resolve().parent.parent / "data"
    ap.add_argument("--data-dir", default=str(default_dir))
    ap.add_argument("--fixture", default=str(Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "ground_truth.json"))
    args = ap.parse_args(argv)

    db_path = Path(args.data_dir) / "bim_review.sqlite3"
    if not db_path.exists():
        print(f"ERROR: database not found: {db_path}", file=sys.stderr)
        return 2
    gt = _load_ground_truth(Path(args.fixture))
    conn = _connect(db_path)
    run_id = _pick_run(conn)
    if not run_id:
        print("ERROR: no indexed references found. Run 'index' first.", file=sys.stderr)
        return 2

    actual = _actual_callouts(conn, run_id)
    actual_notes = _actual_notes(conn, run_id)

    expected_by_page: dict[str, set] = {}
    for c in gt["callouts"]:
        expected_by_page.setdefault(c["page"], set()).add((c["marker"], c["target"]))

    tp = fp = fn = 0
    print("=" * 72)
    print("PHASE 2 GROUND-TRUTH VALIDATION")
    print("=" * 72)
    print(f"run_id : {run_id}")
    print(f"sample : {len(expected_by_page)} drawings, {sum(len(v) for v in expected_by_page.values())} expected callouts")
    print("")
    per_page = []
    for page in sorted(expected_by_page):
        exp = expected_by_page[page]
        act = actual.get(page, set())
        p_tp = exp & act
        p_fp = act - exp
        p_fn = exp - act
        tp += len(p_tp); fp += len(p_fp); fn += len(p_fn)
        per_page.append((page, len(exp), len(p_tp), len(p_fp), len(p_fn)))
        print(f"  {page}")
        print(f"    expected={len(exp)}  matched={len(p_tp)}  false_pos={len(p_fp)}  missed={len(p_fn)}")
        for x in sorted(p_fp)[:8]:
            print(f"      FP: marker={x[0]!r} -> {x[1]}")
        for x in sorted(p_fn)[:8]:
            print(f"      FN: marker={x[0]!r} -> {x[1]}")

    precision = tp / (tp + fp) if (tp + fp) else 1.0
    recall = tp / (tp + fn) if (tp + fn) else 1.0
    print("")
    print(f"CALLOUT  TP={tp}  FP={fp}  FN={fn}")
    print(f"CALLOUT  precision={precision:.3f}  recall={recall:.3f}")

    # notes
    note_exp = {}
    for n in gt["notes"]:
        note_exp.setdefault(n["page"], set()).add(n["target"])
    ntp = nfn = 0
    for page, targets in note_exp.items():
        act = actual_notes.get(page, set())
        for t in targets:
            if t in act:
                ntp += 1
            else:
                nfn += 1
    note_recall = ntp / (ntp + nfn) if (ntp + nfn) else 1.0
    print(f"NOTES    matched={ntp}/{ntp + nfn}  recall={note_recall:.3f}")

    # negatives
    border = _border_callouts(conn, run_id)
    dims = _dimension_targets(conn, run_id)
    print("")
    print(f"NEGATIVE callout markers in sheet border strip : {len(border)} (expected 0)")
    print(f"NEGATIVE dimension-like reference targets      : {len(dims)} (expected 0)")
    if dims[:8]:
        print(f"   examples: {dims[:8]}")

    ok = (fp == 0 and fn == 0 and not border and not dims and note_recall == 1.0)
    print("")
    print("RESULT:", "ALL GROUND-TRUTH CHECKS PASS" if ok else "GROUND-TRUTH DEVIATIONS PRESENT (see above)")
    conn.close()
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
