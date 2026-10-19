"""Phase 22 — reproducible drawing-set reference evidence pack.

This tool is read-only. It takes an existing DEV project database and the
original PDF collection, builds the Phase 22 review, selects a deterministic
reviewed subset and a disjoint held-out subset, and verifies the printed source
evidence with PyMuPDF directly (not by calling the production matcher).

The output directory is outside Git and may contain customer identifiers,
printed text crops and page renders. Never commit the output.

Example::

    python tools/phase22_reference_evidence.py \
        --data-dir C:\\...\\prj-21final000000001 \
        --out C:\\Users\\...\\Temp\\kilo\\phase22-evidence

The tool does not write the database, does not open a provider and does not
claim qualified-engineer labels.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import fitz

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bim_engine.drawing_set_review import (  # noqa: E402
    CATEGORY_AMBIGUOUS_TARGET,
    CATEGORY_AMBIGUOUS_VIEW,
    CATEGORY_IDENTIFIER_VARIANT,
    CATEGORY_INCOMPLETE_IDENTIFIER,
    CATEGORY_NOT_SUPPLIED,
    CATEGORY_OUTSIDE_PROJECT,
    CATEGORY_ORDER,
    CATEGORY_REVISION_UNRESOLVED,
    CATEGORY_TARGET_RESOLUTION_INCOMPLETE,
    CATEGORY_UNRESOLVED_VIEW,
    build_drawing_set_review,
)
from bim_engine.index_store import IndexStore  # noqa: E402
from bim_engine.storage import Database  # noqa: E402
from bim_engine.structural_notes import collect_view_size_notes  # noqa: E402
from bim_engine.view_references import build_view_reference_graph  # noqa: E402

PHASE22_EVIDENCE_VERSION = "phase22-reference-evidence/1.0.0"
_ABSENT_CATEGORIES = {
    CATEGORY_NOT_SUPPLIED,
    CATEGORY_IDENTIFIER_VARIANT,
    CATEGORY_OUTSIDE_PROJECT,
}



def _norm_alnum(value: Any) -> str:
    return re.sub(r"[^0-9A-Z]", "", str(value or "").upper())


def _stable_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _page_rows(db: Database, run_id: str) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    run = db.conn.execute(
        "SELECT run_id, source_root FROM runs WHERE run_id = ?", (run_id,)
    ).fetchone()
    if run is None:
        raise SystemExit(f"run not found: {run_id}")
    rows = db.conn.execute(
        """
        SELECT rp.page_uid, rp.page_index, rf.rel_path, rf.sha256, rf.size_bytes,
               p.media_x0, p.media_y0, p.media_x1, p.media_y1,
               p.crop_x0, p.crop_y0, p.crop_x1, p.crop_y1,
               p.rect_x0, p.rect_y0, p.rect_x1, p.rect_y1, p.rotation
        FROM run_pages rp
        JOIN run_files rf ON rf.run_file_id = rp.run_file_id
        JOIN pages p ON p.page_uid = rp.page_uid
        WHERE rp.run_id = ?
        """,
        (run_id,),
    ).fetchall()
    page_map = {
        str(row["page_uid"]): {
            "page_index": int(row["page_index"]),
            "rel_path": str(row["rel_path"]),
            "sha256": row["sha256"],
            "size_bytes": row["size_bytes"],
            "frame": {
                "cropbox": [row["crop_x0"], row["crop_y0"], row["crop_x1"], row["crop_y1"]],
                "mediabox": [row["media_x0"], row["media_y0"], row["media_x1"], row["media_y1"]],
                "page_rect": [row["rect_x0"], row["rect_y0"], row["rect_x1"], row["rect_y1"]],
                "rotation": row["rotation"],
                "coordinate_origin": "top-left",
                "coordinate_unit": "pt",
            },
        }
        for row in rows
    }
    return page_map, dict(run)


def _build_review(db: Database, run_id: str) -> tuple[Any, Any, dict[str, dict[str, Any]]]:
    store = IndexStore(db)
    projection = build_view_reference_graph(
        db, store, run_id, note_provider=collect_view_size_notes
    )
    page_map, _run = _page_rows(db, run_id)
    review = build_drawing_set_review(
        projection=projection,
        identities=list(store.iter_identities(run_id)),
        page_context=page_map,
        reference_rows=list(store.iter_references(run_id)),
    )
    return projection, review, page_map


def _select_subsets(groups: list[Any], count: int = 20) -> tuple[list[Any], list[Any]]:
    """Deterministic, category-stratified reviewed and held-out subsets."""

    by_category: dict[str, list[Any]] = defaultdict(list)
    for group in groups:
        by_category[group.category].append(group)
    for category in by_category:
        by_category[category].sort(key=lambda group: _stable_hash(group.issue_key))

    reviewed: list[Any] = []
    held_out: list[Any] = []
    categories = [category for category in CATEGORY_ORDER if category in by_category]
    cursor = 0
    while len(reviewed) < count and categories:
        category = categories[cursor % len(categories)]
        values = by_category[category]
        if values:
            reviewed.append(values.pop(0))
        else:
            categories.remove(category)
            if not categories:
                break
            continue
        cursor += 1
    cursor = 0
    while len(held_out) < count and categories:
        category = categories[cursor % len(categories)]
        values = by_category[category]
        if values:
            held_out.append(values.pop(0))
        else:
            categories.remove(category)
            if not categories:
                break
            continue
        cursor += 1
    return reviewed, held_out


def _text_norm(page: fitz.Page) -> str:
    return _norm_alnum(page.get_text("text"))


def _pdf_matches_persisted_evidence(
    source_root: Path,
    rel_path: str | None,
    expected_sha: str | None,
    expected_size: int | None,
    cache: dict[str, bool],
) -> bool:
    if not rel_path:
        return False
    key = str(rel_path)
    if key in cache:
        return cache[key]
    full = source_root / key
    ok = False
    if full.is_file():
        try:
            size_ok = expected_size is None or full.stat().st_size == int(expected_size)
            digest = hashlib.sha256()
            with full.open("rb") as fh:
                for chunk in iter(lambda: fh.read(1 << 20), b""):
                    digest.update(chunk)
            sha_ok = not expected_sha or digest.hexdigest().lower() == str(expected_sha).lower()
            ok = bool(size_ok and sha_ok)
        except OSError:
            ok = False
    cache[key] = ok
    return ok


def _clip_text(page: fitz.Page, bbox: list[float] | None, pad: float = 4.0) -> str:
    if not bbox:
        return ""
    rect = fitz.Rect(bbox)
    rect.x0 -= pad
    rect.y0 -= pad
    rect.x1 += pad
    rect.y1 += pad
    try:
        return page.get_textbox(rect)
    except Exception:
        return ""


def _scan_identifier_false_negatives(
    *,
    data_dir: Path,
    run_id: str,
    source_root: Path,
    page_map: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Direct PyMuPDF identifier scan versus persisted reference records.

    This is a conservative false-negative control: every full printed identifier
    that the configured Tekla-shaped regex finds directly in PDF text should have
    at least one persisted reference record on that page. It does not use the
    production line reconstruction or matcher.
    """

    pattern = re.compile(
        r"(?<![0-9A-Za-z\-])"
        r"([0-9]{5}-[A-Z]{2}-[0-9]{3}-[0-9]{5}(?:-[A-Z0-9]{1,6}){1,4})"
        r"(?![0-9A-Za-z\-])"
    )
    db = Database.open_readonly(data_dir / "bim_review.sqlite3")
    try:
        db_refs: dict[str, set[str]] = defaultdict(set)
        for row in db.conn.execute(
            'SELECT page_uid, normalized_identifier FROM "references" WHERE run_id = ?',
            (run_id,),
        ):
            db_refs[str(row["page_uid"])].add(str(row["normalized_identifier"]).upper())
    finally:
        db.close()

    docs: dict[str, fitz.Document] = {}
    hash_cache: dict[str, bool] = {}
    found_total = 0
    scanned = 0
    extras: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    try:
        for page_uid, context in sorted(page_map.items()):
            rel_path = context.get("rel_path")
            page_index = context.get("page_index")
            if not rel_path or page_index is None:
                skipped.append({"page_uid": page_uid, "reason": "missing page context"})
                continue
            if not _pdf_matches_persisted_evidence(
                source_root,
                str(rel_path),
                context.get("sha256"),
                context.get("size_bytes"),
                hash_cache,
            ):
                skipped.append(
                    {"page_uid": page_uid, "reason": "pdf hash or size mismatch"}
                )
                continue
            doc = docs.get(str(rel_path))
            if doc is None:
                full = source_root / str(rel_path)
                if not full.is_file():
                    skipped.append({"page_uid": page_uid, "reason": "pdf missing"})
                    continue
                doc = fitz.open(str(full))
                docs[str(rel_path)] = doc
            if not (0 <= int(page_index) < doc.page_count):
                skipped.append({"page_uid": page_uid, "reason": "page out of range"})
                continue
            text = doc[int(page_index)].get_text("text")
            found = {match.group(1).upper() for match in pattern.finditer(text)}
            found_total += len(found)
            scanned += 1
            missing = sorted(found - db_refs.get(page_uid, set()))
            if missing:
                extras.append(
                    {
                        "page_uid": page_uid,
                        "rel_path": rel_path,
                        "page_index": page_index,
                        "identifiers": missing,
                    }
                )
    finally:
        for doc in docs.values():
            doc.close()
    return {
        "pages_in_map": len(page_map),
        "pages_scanned": scanned,
        "pages_skipped": skipped,
        "direct_identifier_occurrences": found_total,
        "unmatched_identifier_pages": extras,
        "passed": (
            not extras
            and not skipped
            and scanned == len(page_map)
            and found_total > 0
        ),
    }


def _supplied_filenames(source_root: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for path in source_root.rglob("*.pdf"):
        stem = _norm_alnum(path.stem)
        if stem:
            out[stem] = str(path.relative_to(source_root))
    return out


def _validate_occurrence(
    occurrence: dict[str, Any],
    *,
    category: str,
    source_root: Path,
    supplied_names: dict[str, str],
    doc_cache: dict[str, fitz.Document],
    hash_cache: dict[str, bool],
) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    source = occurrence["source"]
    target = occurrence.get("target")
    rel_path = source.get("rel_path")
    page_index = source.get("page_index")
    source_doc = doc_cache.get(str(rel_path))
    if source_doc is None and rel_path:
        full = source_root / rel_path
        if full.is_file():
            source_doc = fitz.open(str(full))
            doc_cache[str(rel_path)] = source_doc
    add("source_pdf_present", source_doc is not None, str(rel_path or ""))
    add(
        "source_pdf_hash_matches",
        _pdf_matches_persisted_evidence(
            source_root,
            rel_path,
            source.get("sha256"),
            source.get("size_bytes"),
            hash_cache,
        ),
    )
    if source_doc is None:
        return {
            "reference_id": occurrence["reference_id"],
            "category": category,
            "checks": checks,
            "passed": False,
        }
    add(
        "source_page_in_range",
        page_index is not None and 0 <= int(page_index) < source_doc.page_count,
        f"page_index={page_index} page_count={source_doc.page_count}",
    )
    if page_index is None or not (0 <= int(page_index) < source_doc.page_count):
        return {
            "reference_id": occurrence["reference_id"],
            "category": category,
            "checks": checks,
            "passed": False,
        }
    source_page = source_doc[int(page_index)]
    page_text = _text_norm(source_page)
    printed = _norm_alnum(occurrence.get("printed_reference"))
    add("source_text_contains_printed_reference", bool(printed and printed in page_text))
    source_clip = _norm_alnum(
        _clip_text(
            source_page,
            occurrence["source"].get("evidence_bbox")
            or occurrence["source"].get("marker_bbox"),
        )
    )
    add(
        "source_bbox_contains_printed_reference",
        bool(printed and printed in source_clip),
        f"clip_alnum_chars={len(source_clip)}",
    )
    marker = occurrence.get("printed_marker_label")
    if marker and occurrence.get("marker_bbox"):
        marker_clip = _norm_alnum(_clip_text(source_page, occurrence["marker_bbox"]))
        add(
            "source_marker_bbox_contains_label",
            _norm_alnum(marker) in marker_clip,
            f"marker={marker!r} clip_alnum_chars={len(marker_clip)}",
        )

    target_id = _norm_alnum(occurrence.get("normalized_printed_reference"))
    source_name = _norm_alnum(source.get("drawing_identifier"))
    add(
        "source_filename_matches_identity",
        bool(source_name and source_name in supplied_names),
        supplied_names.get(source_name, ""),
    )

    if category in _ABSENT_CATEGORIES:
        add(
            "target_exact_not_in_supplied_filenames",
            bool(target_id and target_id not in supplied_names),
        )
        for variant in occurrence.get("target_variant_identifiers") or []:
            add(
                "variant_in_supplied_filenames",
                _norm_alnum(variant) in supplied_names,
                supplied_names.get(_norm_alnum(variant), ""),
            )
        if category == CATEGORY_OUTSIDE_PROJECT:
            add(
                "outside_project_prefix_differs",
                any(
                    candidate.get("different_part_index") == 0
                    for candidate in (occurrence.get("target_variant_candidates") or [])
                ),
            )
    elif category == CATEGORY_INCOMPLETE_IDENTIFIER:
        # A partial printed identifier can omit a middle sheet segment, so a
        # plain prefix test is not sufficient. Compare the printed head and its
        # final token against the supplied filenames without using the matcher.
        raw = str(occurrence.get("normalized_printed_reference") or "").upper()
        parts = [part for part in raw.split("-") if part]
        head = _norm_alnum("-".join(parts[:-1])) if len(parts) > 1 else ""
        tail = _norm_alnum(parts[-1]) if parts else ""
        matches = [
            filename
            for filename in supplied_names
            if head and tail and filename.startswith(head) and filename.endswith(tail)
        ]
        add(
            "incomplete_identifier_matches_multiple",
            len(matches) >= 2,
            f"matches={len(matches)}",
        )
    elif category == CATEGORY_AMBIGUOUS_TARGET:
        candidates = occurrence.get("target_candidates") or []
        add(
            "ambiguous_target_has_multiple_candidates",
            len(candidates) >= 2,
            f"candidates={len(candidates)}",
        )
    elif category == CATEGORY_TARGET_RESOLUTION_INCOMPLETE:
        status = str(occurrence.get("page_resolution_status") or "")
        add(
            "target_resolution_is_not_terminal",
            status not in {"resolved_unique", "resolved_self", "target_absent", "ambiguous"},
            f"status={status!r}",
        )
    else:
        target_rel = target.get("rel_path") if target else None
        target_doc = doc_cache.get(str(target_rel))
        if target_doc is None and target_rel:
            full = source_root / target_rel
            if full.is_file():
                target_doc = fitz.open(str(full))
                doc_cache[str(target_rel)] = target_doc
        add("target_pdf_present", target_doc is not None, str(target_rel or ""))
        add(
            "target_pdf_hash_matches",
            _pdf_matches_persisted_evidence(
                source_root,
                target_rel,
                target.get("sha256") if target else None,
                target.get("size_bytes") if target else None,
                hash_cache,
            ),
        )
        if target_doc is not None:
            target_page_index = target.get("page_index") if target else None
            add(
                "target_page_in_range",
                target_page_index is not None
                and 0 <= int(target_page_index) < target_doc.page_count,
            )
            if target_page_index is not None and 0 <= int(target_page_index) < target_doc.page_count:
                target_text = _text_norm(target_doc[int(target_page_index)])
                add(
                    "target_page_contains_identity",
                    bool(target_id and target_id in target_text),
                )

    return {
        "reference_id": occurrence["reference_id"],
        "category": category,
        "checks": checks,
        "passed": all(check["ok"] for check in checks),
    }


def _render_group_crop(
    group: Any,
    *,
    source_root: Path,
    out_dir: Path,
    doc_cache: dict[str, fitz.Document],
) -> str | None:
    if not group.occurrences:
        return None
    occurrence = group.occurrences[0]
    source = occurrence["source"]
    rel_path = source.get("rel_path")
    page_index = source.get("page_index")
    if not rel_path or page_index is None:
        return None
    doc = doc_cache.get(str(rel_path))
    if doc is None:
        full = source_root / rel_path
        if not full.is_file():
            return None
        doc = fitz.open(str(full))
        doc_cache[str(rel_path)] = doc
    if not (0 <= int(page_index) < doc.page_count):
        return None
    page = doc[int(page_index)]
    boxes = [
        box
        for box in (occurrence["source"].get("evidence_bbox"), occurrence.get("marker_bbox"))
        if box
    ]
    if not boxes:
        return None
    rect = fitz.Rect(
        min(box[0] for box in boxes) - 40,
        min(box[1] for box in boxes) - 40,
        max(box[2] for box in boxes) + 40,
        max(box[3] for box in boxes) + 40,
    )
    rect = rect & page.rect
    if rect.is_empty:
        return None
    pix = page.get_pixmap(clip=rect, dpi=180, alpha=False)
    target = out_dir / "crops" / f"{group.issue_key[:16]}.png"
    target.parent.mkdir(parents=True, exist_ok=True)
    pix.save(str(target))
    return str(target)


def _markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Phase 22 reference evidence pack",
        "",
        f"- Version: `{report['version']}`",
        f"- Run: `{report['run_id']}`",
        f"- Review version: `{report['review_version']}`",
        f"- Reviewed subset: {len(report['reviewed'])} groups",
        f"- Held-out subset: {len(report['held_out'])} groups",
        "",
        "## Counts",
        "",
    ]
    for key, value in report["counts"].items():
        lines.append(f"- `{key}`: {value}")
    scan = report.get("false_negative_scan")
    lines.extend(["", "## Direct identifier false-negative scan", ""])
    if scan is None:
        lines.append("- Skipped by request.")
    else:
        lines.append(
            f"- Pages scanned: {scan['pages_scanned']} / {scan['pages_in_map']}"
        )
        lines.append(f"- Pages skipped: {len(scan['pages_skipped'])}")
        lines.append(
            f"- Direct full-identifier occurrences: {scan['direct_identifier_occurrences']}"
        )
        lines.append(
            f"- Pages with an identifier absent from persisted references: "
            f"{len(scan['unmatched_identifier_pages'])}"
        )
        lines.append(f"- Result: {'PASS' if scan['passed'] else 'FAIL'}")
    for name in ("reviewed", "held_out"):
        lines.extend(["", f"## {name.replace('_', ' ').title()}", ""])
        for item in report[name]:
            lines.append(
                f"### {item['title_is']} ({item['category']}) — "
                f"{'PASS' if item['passed'] else 'FAIL'}"
            )
            lines.append("")
            lines.append(item["summary_is"])
            lines.append("")
            for result in item["occurrences"]:
                lines.append(
                    f"- reference #{result['reference_id']}: "
                    f"{'PASS' if result['passed'] else 'FAIL'}"
                )
                for check in result["checks"]:
                    if not check["ok"]:
                        lines.append(
                            f"  - FAIL `{check['check']}` {check.get('detail') or ''}"
                        )
            if item.get("crop"):
                lines.append(f"- crop: `{item['crop']}`")
            lines.append("")
    lines.extend(
        [
            "## Limitations",
            "",
            "- These are developer/software checks against original PDF text, not "
            "qualified-engineer labels.",
            "- A target view not located by the application is verified as a "
            "target-page observation, not as proof that the view is absent.",
            "- Absence from the supplied filenames is a package observation, not "
            "proof that a drawing is a required deliverable.",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--source-root", default=None)
    parser.add_argument("--out", required=True)
    parser.add_argument("--subset-size", type=int, default=20)
    parser.add_argument(
        "--skip-identifier-scan",
        action="store_true",
        help="Skip the direct PyMuPDF false-negative identifier scan.",
    )
    args = parser.parse_args(argv)

    data_dir = Path(args.data_dir)
    db_path = data_dir / "bim_review.sqlite3"
    if not db_path.is_file():
        raise SystemExit(f"database not found: {db_path}")
    db = Database.open_readonly(db_path)
    try:
        run_id = args.run_id
        if not run_id:
            row = db.conn.execute("SELECT run_id FROM runs ORDER BY started_at DESC LIMIT 1").fetchone()
            if row is None:
                raise SystemExit("no run found")
            run_id = str(row["run_id"])
        _projection, review, page_map = _build_review(db, run_id)
        if review.stale_evidence:
            raise SystemExit(
                "stale evidence: " + "; ".join(review.stale_reasons or ())
            )
        run_row = db.conn.execute(
            "SELECT source_root FROM runs WHERE run_id = ?", (run_id,)
        ).fetchone()
        raw_source_root = args.source_root or (
            run_row["source_root"] if run_row else ""
        )
        source_root = Path(raw_source_root)
        if not source_root.is_dir():
            raise SystemExit(f"source root not found: {source_root}")
    finally:
        db.close()

    false_negative_scan = None
    if not args.skip_identifier_scan:
        false_negative_scan = _scan_identifier_false_negatives(
            data_dir=data_dir,
            run_id=run_id,
            source_root=source_root,
            page_map=page_map,
        )

    reviewed, held_out = _select_subsets(list(review.groups), count=args.subset_size)
    supplied_names = _supplied_filenames(source_root)
    hash_cache: dict[str, bool] = {}
    out_dir = Path(args.out)
    repo_root = Path(__file__).resolve().parents[2]
    out_resolved = out_dir.resolve()
    if out_resolved == repo_root or repo_root in out_resolved.parents:
        raise SystemExit(
            "output directory must be outside the repository; "
            "evidence packs can contain customer identifiers and crops"
        )
    if out_resolved == source_root.resolve() or source_root.resolve() in out_resolved.parents:
        raise SystemExit("output directory must not be inside the source PDF tree")
    out_dir.mkdir(parents=True, exist_ok=True)
    doc_cache: dict[str, fitz.Document] = {}

    def verify_subset(groups: list[Any]) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for group in groups:
            occurrence_results = [
                _validate_occurrence(
                    occurrence,
                    category=group.category,
                    source_root=source_root,
                    supplied_names=supplied_names,
                    doc_cache=doc_cache,
                    hash_cache=hash_cache,
                )
                for occurrence in group.occurrences
            ]
            crop = _render_group_crop(
                group, source_root=source_root, out_dir=out_dir, doc_cache=doc_cache
            )
            results.append(
                {
                    "issue_key": group.issue_key,
                    "category": group.category,
                    "title_is": group.title_is,
                    "summary_is": group.summary_is,
                    "target_availability": group.target_availability,
                    "occurrence_count": group.occurrence_count,
                    "crop": crop,
                    "passed": bool(occurrence_results)
                    and all(item["passed"] for item in occurrence_results),
                    "occurrences": occurrence_results,
                }
            )
        return results

    try:
        reviewed_results = verify_subset(reviewed)
        held_out_results = verify_subset(held_out)
        report = {
            "version": PHASE22_EVIDENCE_VERSION,
            "run_id": review.run_id,
            "review_version": review.to_dict()["version"],
            "source_root": str(source_root),
            "counts": dict(review.counts),
            "false_negative_scan": false_negative_scan,
            "reviewed": reviewed_results,
            "held_out": held_out_results,
        }
        (out_dir / "evidence.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (out_dir / "evidence.md").write_text(_markdown(report), encoding="utf-8")
    finally:
        for doc in doc_cache.values():
            doc.close()

    reviewed_passed = sum(1 for item in reviewed_results if item["passed"])
    held_out_passed = sum(1 for item in held_out_results if item["passed"])
    print(
        f"reviewed {reviewed_passed}/{len(reviewed_results)} · "
        f"held-out {held_out_passed}/{len(held_out_results)} · "
        f"identifier-scan={'PASS' if false_negative_scan is None or false_negative_scan['passed'] else 'FAIL'} · "
        f"out={out_dir}"
    )
    return (
        0
        if reviewed_passed == len(reviewed_results)
        and held_out_passed == len(held_out_results)
        and (false_negative_scan is None or false_negative_scan["passed"])
        else 1
    )


if __name__ == "__main__":
    raise SystemExit(main())
