#!/usr/bin/env python3
"""Build the committed, metadata-only manifest for the real-world corpus.

The original PDFs stay outside Git. The manifest records their SHA-256 hashes,
source metadata, PDF structure and the building/project partition. It contains no
drawing content and no client/employer material.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument("--manual", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)

    corpus = args.corpus
    manual = load(args.manual)["sets"]
    classification = load(corpus / "metadata" / "classification.json")
    class_by_set = {row["set_id"]: row for row in classification["sets"]}

    sets = []
    totals = {"sets": 0, "files": 0, "pages": 0, "bytes": 0}
    partitions = {"development": [], "validation": [], "held_out": []}
    for manifest_path in sorted((corpus / "manifests").glob("case-*.json")):
        source = load(manifest_path)
        set_id = source["set_id"]
        cls = class_by_set.get(set_id, {})
        override = manual.get(set_id, {})
        aggregate = cls.get("aggregate") or {}
        tb = cls.get("titleblock_ocr") or {}
        files = [
            {
                "filename": row["filename"],
                "sha256": row["sha256"],
                "bytes": row["bytes"],
                "pages": row["pages"],
                "archive_pages": row.get("archive_pages"),
                "discipline": row.get("discipline"),
            }
            for row in source.get("files", [])
        ]
        row = {
            "set_id": set_id,
            "case": source.get("case"),
            "family_key": override.get("family_key"),
            "partition": override.get("partition"),
            "source": source.get("source"),
            "retrieved_at": source.get("retrieved_at"),
            "archive_metadata": {
                "address_as_served": source.get("address"),
                "display_address": override.get("display_address"),
                "building": source.get("building"),
                "land_number": source.get("land_number"),
                "disciplines": source.get("disciplines"),
            },
            "classification": {
                "apparent_age": override.get("apparent_age"),
                "age_evidence": override.get("age_evidence"),
                "titleblock_layout": override.get("titleblock_layout"),
                "representation": aggregate.get("representation"),
                "representation_notes": override.get("representation_notes"),
                "dimension_conventions": override.get("dimension_conventions"),
                "views_observed": override.get("views_observed"),
                "known_missing": override.get("known_missing"),
                "native_text_pages": aggregate.get("native_text_pages"),
                "raster_pages": aggregate.get("raster_pages"),
                "mixed_pages": aggregate.get("mixed_pages"),
                "pages_with_vector_paths": aggregate.get("pages_with_vector_paths"),
                "page_sizes_pt": aggregate.get("page_sizes_pt"),
                "rotations": aggregate.get("rotations"),
                "text_chars_total": aggregate.get("text_chars_total"),
                "vector_paths_total": aggregate.get("vector_paths_total"),
                "titleblock_crop_dates": tb.get("dates"),
                "titleblock_crop_scales": tb.get("scales"),
            },
            "file_count": source.get("file_count"),
            "page_count": aggregate.get("pages"),
            "actual_bytes": source.get("actual_bytes"),
            "files": files,
        }
        sets.append(row)
        totals["sets"] += 1
        totals["files"] += row["file_count"] or 0
        totals["pages"] += row["page_count"] or 0
        totals["bytes"] += row["actual_bytes"] or 0
        part = row.get("partition")
        if part in partitions:
            partitions[part].append(set_id)

    payload = {
        "schema_version": "1.0.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "scope": "GENERALIZATION-1 real-world drawing acquisition",
        "corpus_root": str(corpus),
        "storage_policy": {
            "originals": "outside the Git repository, once only",
            "repository": "metadata, hashes, partitions and derived analysis only",
            "storage_budget_bytes": 3 * 1024 * 1024 * 1024,
            "actual_bytes": totals["bytes"],
        },
        "source": {
            "archive": "Skjalasafn Reykjavíkur",
            "archive_id": "5004",
            "archive_name": "Séruppdrættir",
            "discovery_links": [
                "https://skjalasafn.reykjavik.is/fotoweb/archives/5004-S%C3%A9ruppdr%C3%A6ttir/?txnm=6638e22a5f5f723a05a9a10d",
                "https://skjalasafn.reykjavik.is/fotoweb/archives/5004-S%C3%A9ruppdr%C3%A6ttir/?txnm=6638e2335f5f723a05a9a10e",
                "https://skjalasafn.reykjavik.is/fotoweb/archives/5004-S%C3%A9ruppdr%C3%A6ttir/?txnm=6638e23d5f5f723a05a9a10f",
                "https://skjalasafn.reykjavik.is/fotoweb/archives/5004-S%C3%A9ruppdr%C3%A6ttir/?txnm=6638e24b5f5f723a05a9a110",
            ],
            "terms": "Access is granted subject to the condition that the works are not published, copied, distributed or otherwise used without the author's consent. Originals are kept outside Git.",
        },
        "totals": totals,
        "partitions": partitions,
        "partition_policy": "Partition at the building/project-family level. No sheet from one family appears in more than one partition.",
        "sets": sets,
    }
    args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {args.out} ({totals['sets']} sets, {totals['files']} files, {totals['pages']} pages, {totals['bytes']/1024/1024:.1f} MiB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
