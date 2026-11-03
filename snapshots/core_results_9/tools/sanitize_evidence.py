"""Sanitize the CORE-RESULTS-9 native acceptance evidence.

The fixture is synthetic, but the snapshot still redacts concrete drawing
identifiers, finding titles and run/project identities so the repository never
carries a copy of project-shaped metadata. Booleans, counts, CSS class names,
timings and text lengths are preserved.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

DRAWING_RE = re.compile(r"\b[A-Z]{1,3}\d{2,4}\.\d{1,5}\b")
RUN_RE = re.compile(r"\brun-\d{8}-\d{6}-[0-9a-f]+\b")
PROJECT_RE = re.compile(r"\bprj-[a-z0-9]+\b")
LONG_HEX_RE = re.compile(r"\b[0-9a-f]{32,}\b")


def scrub(value):
    if isinstance(value, dict):
        return {key: scrub(item) for key, item in value.items()}
    if isinstance(value, list):
        return [scrub(item) for item in value]
    if isinstance(value, str):
        text = DRAWING_RE.sub("<synthetic-drawing>", value)
        text = RUN_RE.sub("<run>", text)
        text = PROJECT_RE.sub("<project>", text)
        text = LONG_HEX_RE.sub("<page-uid>", text)
        return text
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("destination")
    args = parser.parse_args(argv)

    data = json.loads(Path(args.source).read_text(encoding="utf-8"))
    data = scrub(data)
    # Replace project-shaped row cells and the engine finding title with
    # explicit placeholders (the booleans that prove identity remain).
    for journey in data.get("journeys", {}).values():
        row = journey.get("row")
        if isinstance(row, dict):
            for key in ("sourceCell", "targetCell", "statusCell"):
                if key in row:
                    row[key] = "<synthetic-status>" if key == "statusCell" else "<synthetic-drawing>"
        detail = journey.get("detail")
        if isinstance(detail, dict) and "detailTitle" in detail:
            detail["detailTitle"] = "<synthetic-finding-title>"
    Path(args.destination).write_text(
        json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
