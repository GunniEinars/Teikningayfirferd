"""Verify the CORE 3B-R rendered report PDFs.

The PDF text is extracted with PyMuPDF and checked for the persisted evidence
that must survive into the management/detailed reports. This does not prove
visual layout; it proves the production report builder emitted the claims,
refusals and coverage limitations from the same persisted runs.
"""
from __future__ import annotations

import json
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parent
PDF = ROOT / "pdf"
NUMBER = "21031-TC-902-20000-1"
# Unicode escapes keep this file ASCII-safe across Windows console encodings.
PRINTED_LABEL = "Prenta\u00f0 au\u00f0kenni \u00ed titilblokk"
NO_DEFECT = "ekki sta\u00f0fest h\u00f6nnunarvilla"
ORDER_UNKNOWN = "R\u00f6\u00f0 \u00fatg\u00e1fa er ekki sta\u00f0fest"
REVISION_CHANGE = "Breyting \u00e1 m\u00e1lsetningu"
REFUSED = "hafna\u00f0"
PARTIAL = "Hluta\u00feekja"


def _text(path: Path) -> str:
    doc = fitz.open(str(path))
    try:
        return "\n".join(doc[i].get_text() for i in range(doc.page_count))
    finally:
        doc.close()


def _check(name: str, *, required: tuple[str, ...], forbidden: tuple[str, ...] = ()) -> dict:
    path = PDF / name
    doc = fitz.open(str(path))
    try:
        pages = doc.page_count
        text = "\n".join(doc[i].get_text() for i in range(pages))
    finally:
        doc.close()
    missing = [needle for needle in required if needle not in text]
    present = [needle for needle in forbidden if needle in text]
    return {
        "file": name,
        "bytes": path.stat().st_size,
        "pages": pages,
        "required": list(required),
        "forbidden": list(forbidden),
        "missing": missing,
        "forbidden_present": present,
        "ok": not missing and not present,
        "text_length": len(text),
    }


def main() -> None:
    checks = [
        _check(
            "core3br-changed-detailed.pdf",
            required=(
                PRINTED_LABEL,
                NUMBER,
                REVISION_CHANGE,
                NO_DEFECT,
                ORDER_UNKNOWN,
                "500",
                "550",
                "COLUMN TYPE S2",
            ),
            forbidden=("Misr\u00e6mi \u00ed v\u00eddd",),
        ),
        _check(
            "core3br-changed-management.pdf",
            required=(REVISION_CHANGE, "2 breyting"),
            forbidden=("Misr\u00e6mi \u00ed v\u00eddd",),
        ),
        _check(
            "core3br-filenameonly-detailed.pdf",
            required=(REFUSED, "hafna\u00f0", "2 m\u00f6guleg samanbur\u00f0arp\u00f6r"),
            forbidden=(PRINTED_LABEL, REVISION_CHANGE),
        ),
        _check(
            "core3br-filenameonly-management.pdf",
            required=(REFUSED, "2 m\u00f6guleg samanbur\u00f0arp\u00f6r"),
            forbidden=(PRINTED_LABEL, REVISION_CHANGE),
        ),
        _check(
            "core3br-ambiguous-detailed.pdf",
            required=(
                REFUSED,
                "2 m\u00f6guleg samanbur\u00f0arp\u00f6r",
                "vantar, \u00f3sk\u00fdrt e\u00f0a misr\u00e6mi",
            ),
            forbidden=(PRINTED_LABEL, REVISION_CHANGE),
        ),
        _check(
            "core3br-ambiguous-management.pdf",
            required=(REFUSED, "2 m\u00f6guleg samanbur\u00f0arp\u00f6r"),
            forbidden=(PRINTED_LABEL, REVISION_CHANGE),
        ),
        _check(
            "core3br-equal-detailed.pdf",
            required=(NUMBER,),
            forbidden=(PRINTED_LABEL, REVISION_CHANGE, NO_DEFECT),
        ),
        _check(
            "core3br-equal-management.pdf",
            required=(NUMBER,),
            forbidden=(PRINTED_LABEL, REVISION_CHANGE, NO_DEFECT),
        ),
    ]
    payload = {
        "pdf_version": "1.5.3",
        "checks": checks,
        "all_ok": all(item["ok"] for item in checks),
    }
    (PDF / "verification.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(payload, indent=2, ensure_ascii=True))
    if not payload["all_ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
