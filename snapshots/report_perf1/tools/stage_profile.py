"""Low-overhead stage profiler for the professional PDF review report.

Development/qualification tooling only. It reads a disposable database, renders
one report through the production ``bim_engine.report_pdf`` path, and reports
where wall-clock time is spent. ``--legacy-width`` restores the previous
``Font.text_length`` measurement so before/after numbers are directly
comparable on identical inputs.

Example:
    python snapshots/report_perf1/tools/stage_profile.py \
        --db <disposable.sqlite3> --run-id <run> --out <report.pdf> \
        --scope all --kind detailed --include-history

No database row is written; the database is opened read-only.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from bim_engine import report_pdf
from bim_engine.storage import Database


def _legacy_width(self, text: str, size: float, bold: bool = False) -> float:
    """The exact pre-optimization measurement (authoritative reference)."""
    raw = "" if text is None else str(text)
    font = self.bold if bold else self.reg
    measured = raw if self._needs_unicode_text(raw, bold) else self.sanitize(raw)
    return float(font.text_length(measured, fontsize=size))


def _install_instrumentation(legacy_width: bool) -> dict[str, dict[str, float]]:
    """Patch the production functions once; return mutable counters."""
    stats: dict[str, dict[str, float]] = {"calls": {}, "seconds": {}}

    def wrap(label: str, fn):
        def inner(*a, **k):
            t0 = time.perf_counter()
            try:
                return fn(*a, **k)
            finally:
                dt = time.perf_counter() - t0
                stats["calls"][label] = stats["calls"].get(label, 0) + 1
                stats["seconds"][label] = stats["seconds"].get(label, 0.0) + dt

        return inner

    report_pdf.Fonts.width = wrap(
        "Fonts.width", _legacy_width if legacy_width else report_pdf.Fonts.width
    )
    report_pdf.Fonts.insert = wrap("Fonts.insert", report_pdf.Fonts.insert)
    report_pdf._Writer.text = wrap("Writer.text", report_pdf._Writer.text)
    report_pdf._Writer.table = wrap("Writer.table", report_pdf._Writer.table)
    report_pdf._Writer.key_values = wrap(
        "Writer.key_values", report_pdf._Writer.key_values
    )
    report_pdf._Writer.image = wrap("Writer.image", report_pdf._Writer.image)
    report_pdf._EvidenceRenderer.render_side = wrap(
        "EvidenceRenderer.render_side", report_pdf._EvidenceRenderer.render_side
    )
    report_pdf.collect_report_data = wrap(
        "collect_report_data", report_pdf.collect_report_data
    )
    report_pdf.render_report = wrap("render_report", report_pdf.render_report)
    return stats


def _measure(args: argparse.Namespace, stats: dict[str, dict[str, float]]) -> dict:
    stats["calls"].clear()
    stats["seconds"].clear()
    db = Database.open_readonly(Path(args.db))
    try:
        options = report_pdf.ReportOptions(
            scope=args.scope,
            report_kind=args.kind,
            template=args.template,
            include_history=args.include_history,
            include_evidence=not args.no_evidence,
        )
        t0 = time.perf_counter()
        data = report_pdf.collect_report_data(db, args.run_id, options)
        t_collect = time.perf_counter() - t0
        fonts = report_pdf.Fonts()
        renderer = (
            report_pdf._EvidenceRenderer(db, args.run_id, options)
            if options.include_evidence
            else None
        )
        t0 = time.perf_counter()
        doc = report_pdf.render_report(data, options, fonts, renderer)
        t_render = time.perf_counter() - t0
        t0 = time.perf_counter()
        doc.save(str(args.out), garbage=4, deflate=True)
        t_save = time.perf_counter() - t0
        pages = doc.page_count
        images = renderer.images_emitted if renderer is not None else 0
        if renderer is not None:
            renderer.close()
        doc.close()
        size = args.out.stat().st_size
    finally:
        db.close()

    return {
        "legacy_width": bool(args.legacy_width),
        "kind": args.kind,
        "template": args.template,
        "scope": args.scope,
        "include_history": bool(args.include_history),
        "include_evidence": not args.no_evidence,
        "total_s": round(t_collect + t_render + t_save, 3),
        "collect_report_data_s": round(t_collect, 3),
        "render_report_s": round(t_render, 3),
        "save_s": round(t_save, 3),
        "pages": pages,
        "evidence_images": images,
        "bytes": size,
        "stage_calls": dict(stats["calls"]),
        "stage_seconds": {k: round(v, 3) for k, v in stats["seconds"].items()},
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--scope", default="all")
    ap.add_argument("--kind", default="detailed", choices=["management", "detailed"])
    ap.add_argument("--template", default="default", choices=["default", "verkis"])
    ap.add_argument("--include-history", action="store_true")
    ap.add_argument("--no-evidence", action="store_true")
    ap.add_argument("--legacy-width", action="store_true")
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args()
    args.out = Path(args.out).resolve()

    stats = _install_instrumentation(args.legacy_width)
    runs = [_measure(args, stats) for _ in range(max(1, args.repeat))]
    report = {"runs": runs}
    if len(runs) > 1:
        report["mean_total_s"] = round(sum(r["total_s"] for r in runs) / len(runs), 3)
        report["min_total_s"] = min(r["total_s"] for r in runs)
        report["max_total_s"] = max(r["total_s"] for r in runs)
    payload = json.dumps(report, indent=2)
    print(payload)
    if args.json_out:
        Path(args.json_out).write_text(payload, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
