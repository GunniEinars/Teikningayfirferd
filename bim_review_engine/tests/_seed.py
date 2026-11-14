"""Test helper: seed a run with synthetic page text spans.

This drives the *production* persistence path (:meth:`Database.save_page_extraction`)
so tests exercise the same storage/indexing code paths as a real run, without
depending on PDF rendering.
"""

from __future__ import annotations

import hashlib

from bim_engine.extraction import PdfInfo, TextBlock, TextLine, TextSpan
from bim_engine.identity import page_uid
from bim_engine.storage import Database


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def span(text, x0, y0, x1, y1, size=10.0, *, block_no=0, line_no=0, span_no=0, font="Arial"):
    return {
        "text": text,
        "x0": float(x0),
        "y0": float(y0),
        "x1": float(x1),
        "y1": float(y1),
        "size": float(size),
        "font": font,
        "block_no": int(block_no),
        "line_no": int(line_no),
        "span_no": int(span_no),
    }


def seed_run(db: Database, pages, run_id: str = "run-test-0001", source_root: str = "C:/src"):
    """Create a run and persist synthetic pages + spans.

    ``pages`` is a list of dicts:
      rel_path (str, required), width, height, spans (list from ``span()``).
    Returns ``(run_id, {rel_path: page_uid})``.
    """
    db.create_run(
        run_id=run_id,
        source_root=source_root,
        engine_version="test",
        min_native_text_chars=20,
    )
    mapping: dict[str, str] = {}
    run_files: dict[str, int] = {}
    for p in pages:
        rel_path = p["rel_path"]
        sha = p.get("sha") or _sha(run_id + ":" + rel_path)
        width = float(p.get("width", 2384))
        height = float(p.get("height", 1684))
        info = PdfInfo(
            valid=True, page_count=1, metadata={"format": "PDF 1.7"},
            is_pdf=True, is_encrypted=False, needs_pass=False,
        )
        # ``page_index`` (default 0) lets several entries share one ``sha`` and
        # ``rel_path`` to model a multi-page source file; ``mapping`` then keys
        # the later pages as ``"<rel_path>#<page_index>"``.
        page_index = int(p.get("page_index", 0))
        puid = page_uid(sha, page_index)
        if rel_path not in run_files:
            db.upsert_source_file(sha, 1000, info, "valid")
            run_files[rel_path] = db.add_run_file(
                run_id, rel_path, sha, 1000, 0.0, 1, "pending"
            )
        run_file_id = run_files[rel_path]
        db.ensure_page(puid, sha, page_index)
        db.add_run_page(run_id, run_file_id, puid, page_index, "extracted")

        spans = p.get("spans", [])
        blocks = [TextBlock(block_no=0, block_type=0, x0=0, y0=0, x1=width, y1=height)]
        lines = []
        seen_lines = []
        for s in spans:
            key = (s["block_no"], s["line_no"])
            if key not in seen_lines:
                seen_lines.append(key)
        for bn, ln in seen_lines:
            members = [s for s in spans if (s["block_no"], s["line_no"]) == (bn, ln)]
            lines.append(
                TextLine(
                    block_no=bn, line_no=ln,
                    x0=min(m["x0"] for m in members), y0=min(m["y0"] for m in members),
                    x1=max(m["x1"] for m in members), y1=max(m["y1"] for m in members),
                    span_count=len(members), wmode=0, direction_x=1.0, direction_y=0.0,
                )
            )
        tspan = [
            TextSpan(
                block_no=s["block_no"], line_no=s["line_no"], span_no=s["span_no"],
                text=s["text"], x0=s["x0"], y0=s["y0"], x1=s["x1"], y1=s["y1"],
                origin_x=s["x0"], origin_y=s["y1"], font=s["font"], size=s["size"],
                flags=0, color=0, ascender=0.9, descender=-0.2,
                direction_x=1.0, direction_y=0.0, bidi=0, char_count=len(s["text"]),
            )
            for s in spans
        ]
        char_count = sum(len(s["text"]) for s in spans)
        geometry = {
            "width_pt": width, "height_pt": height,
            "mediabox": (0, 0, width, height), "cropbox": (0, 0, width, height),
            "rect": (0, 0, width, height), "rotation": 0,
            "char_count": char_count, "text_block_count": 1,
            "text_line_count": len(lines), "span_count": len(tspan), "image_block_count": 0,
        }
        db.save_page_extraction(
            page_uid=puid, geometry=geometry, status="extracted",
            requires_alternative=False, warnings=[], blocks=blocks, lines=lines,
            spans=tspan, extraction_ms=1,
        )
        mapping[rel_path if not page_index else f"{rel_path}#{page_index}"] = puid
    return run_id, mapping


def title_block_spans(number, *, title="Title", dtype="Burðarvirki", category="Grunnmynd",
                      scale="1:50", company="Co", disc="90200", issue="T01", project="DEMO21",
                      x0=2043.8, y0=1180.0):
    """A compact synthetic title block with the label vocabulary the profile expects."""
    s = []
    ln = 0

    def add(text, x, y, size=8.0, line=None, sp=0):
        nonlocal ln
        s.append(span(text, x, y, x + 8 * len(text), y + size + 2, size,
                      block_no=1, line_no=(ln if line is None else line), span_no=sp))

    add("Verkefni:", x0, y0, 8.0); add(project, x0, y0 + 12, 12.0)
    add("Verknúmer:", x0, y0 + 24, 8.0); add("77031", x0, y0 + 36, 12.0)
    add("Fyrirtæki:", x0, y0 + 60, 8.0); add(company, x0, y0 + 72, 12.0)
    add("Fagsvið/AD:", x0 + 120, y0 + 60, 8.0); add(disc, x0 + 120, y0 + 72, 12.0)
    add("Mælikvarði@A1:", x0 + 220, y0 + 60, 8.0); add(scale, x0 + 220, y0 + 72, 12.0)
    add("Tegund teikningar:", x0, y0 + 100, 8.0)
    add(dtype, x0, y0 + 112, 12.0)
    add(title, x0, y0 + 126, 12.0)
    add(category, x0, y0 + 140, 12.0)
    add("Nr. teikningar:", x0, y0 + 170, 8.0)
    add(number, x0, y0 + 182, 12.0)
    add("Útgáfa:", x0 + 220, y0 + 200, 8.0)
    add(issue, x0 + 220, y0 + 212, 12.0)
    # advance line numbers so each add lands on a distinct PDF line
    for i, sp in enumerate(s):
        sp["line_no"] = i
        sp["block_no"] = 1
    return s


def callout_spans(target, marker_label, *, marker_x=980.0, marker_y=540.0, size_marker=13.2,
                  size_target=9.4, prefix="", block_no=2):
    """A callout: marker glyph above a standalone target drawing number.

    ``block_no`` distinguishes multiple callouts on one synthetic page so their
    span addresses stay unique (real PDFs never collide).
    """
    return [
        span(prefix + marker_label, marker_x, marker_y, marker_x + 20, marker_y + 15,
             size_marker, block_no=block_no, line_no=0, span_no=0),
        span(target, marker_x - 58, marker_y + 23, marker_x + 130, marker_y + 34,
             size_target, block_no=block_no, line_no=1, span_no=0),
    ]
