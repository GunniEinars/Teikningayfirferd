"""Read-only verification of native report acceptance evidence.

Compares the disposable GUI fixture's authoritative review state with its
untouched source copy and inspects the native-generated PDFs (pages, placed
images, evidence sections, summary/group text). No database row is written and
no production/installed data is used.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import fitz


def _review_state(db: Path) -> dict:
    import sqlite3

    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        rows = [
            dict(row)
            for row in con.execute(
                "SELECT visual_finding_id, review_status, review_revision, "
                "COALESCE(review_note,'') AS note FROM visual_findings "
                "ORDER BY visual_finding_id"
            )
        ]
        events = con.execute("SELECT COUNT(*) FROM review_events").fetchone()[0]
        return {"rows": rows, "events": events}
    finally:
        con.close()


def _pdf(path: Path) -> dict:
    doc = fitz.open(str(path))
    try:
        text = "\n".join(page.get_text() for page in doc)
        images = sum(len(page.get_images()) for page in doc)
        return {
            "file": path.name,
            "pages": doc.page_count,
            "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "placed_images": images,
            "evidence_sections": text.count(
                "Sönnunargögn (staðsetningar og tilvísanir)"
            ),
            "detailed_group_headers": sum(
                text.count(title)
                for title in (
                    "Staðfestar niðurstöður - yfirfarnar af manni",
                    "Niðurstöður sem þarfnast frekari rannsóknar",
                    "Óyfirfarnar niðurstöður greiningarvélarinnar",
                    "Hafnaðar eða leystar niðurstöður",
                )
            ),
            "reported_total_38": "38" in text,
        }
    finally:
        doc.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-db", required=True)
    ap.add_argument("--gui-db", required=True)
    ap.add_argument("--pdf", action="append", default=[])
    ap.add_argument("--json-out", required=True)
    args = ap.parse_args()

    source = _review_state(Path(args.source_db))
    gui = _review_state(Path(args.gui_db))
    payload = {
        "review_state_identical": source == gui,
        "review_event_count": [source["events"], gui["events"]],
        "finding_count": [len(source["rows"]), len(gui["rows"])],
        "pdfs": [_pdf(Path(p)) for p in args.pdf],
    }
    text = json.dumps(payload, indent=2)
    print(text)
    Path(args.json_out).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
