"""Verify the rendered CORE 3A-R PDFs (text, pairing, layout, evidence images)."""
from __future__ import annotations

import json
import re
from pathlib import Path

import fitz

OUT = Path(r"C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða\snapshots\core3ar")
LONG_A = "1 SNID - STEYPTAR SULUR I GRUNNMYND A-A"
LONG_B = "2 SNID - STEYPTAR SULUR I TVERSNID UM GRUNN B-B"


def norm(text: str) -> str:
    return " ".join(text.replace("\u00ad", "").split())


def verify(
    path: Path,
    *,
    expected_values: list[tuple[str, str]],
    require_section: bool,
    finding_pdf: bool = True,
):
    doc = fitz.open(str(path))
    text = "\n".join(page.get_text() for page in doc)
    flat = norm(text)
    problems: list[str] = []
    rendered_pages: list[int] = []
    for page in doc:
        width = float(page.rect.width)
        height = float(page.rect.height)
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                x0, y0, x1, y1 = line["bbox"]
                if x0 < 8.0 or x1 > width - 8.0 or y1 > height:
                    problems.append(f"page {page.number + 1} line outside page: {line['bbox']}")
        if "Samanburður milli sjónarhorna á sömu teikningu" in page.get_text():
            rendered_pages.append(page.number)
            pix = page.get_pixmap(matrix=fitz.Matrix(1.4, 1.4))
            pix.save(str(path.with_suffix(f".page{page.number + 1}.png")))
    for heading, value in expected_values:
        needle = f"„{heading}“: {value} mm"
        if needle not in flat:
            problems.append(f"missing side-by-side: {needle}")
    needles = (
        ("COLUMN TYPE S2", "21031-TC-902-20000-1-00-A41", "gerðarstig", "vísbending")
        if finding_pdf
        else ()
    )
    for needle in needles:
        if needle not in flat:
            problems.append(f"missing: {needle}")
    if require_section and "Sömu teikning — mismunandi sjónarhorn" not in flat:
        problems.append("management cross-view section missing")
    return {
        "path": path.name,
        "pages": doc.page_count,
        "cross_view_pages": rendered_pages,
        "problems": problems,
        "has_quarantine_note": "einangruð" in flat,
        "has_finding": "Mögulegt ósamræmi" in flat,
    }


def main() -> None:
    results = []
    results.append(
        verify(
            OUT / "synthetic-core3ar-oriented-management.pdf",
            expected_values=[(LONG_A, "550"), (LONG_B, "560")],
            require_section=True,
        )
    )
    results.append(
        verify(
            OUT / "synthetic-core3ar-oriented-detailed.pdf",
            expected_values=[(LONG_A, "550"), (LONG_B, "560")],
            require_section=False,
        )
    )
    results.append(
        verify(
            OUT / "synthetic-core3ar-quarantined-management.pdf",
            expected_values=[],
            require_section=False,
            finding_pdf=False,
        )
    )
    results.append(
        verify(
            OUT / "synthetic-core3ar-quarantined-detailed.pdf",
            expected_values=[],
            require_section=False,
            finding_pdf=False,
        )
    )
    print(json.dumps(results, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
