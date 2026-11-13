"""Build the PHASE 3C-1 isolated two-run previous-decision fixture.

This is verification-only fixture plumbing. It uses the production extract ->
index -> detect pipeline and the production human-review writer
(`apply_review`), then creates run B exactly as a fresh review after a verified
source change: the unchanged sources are re-registered and the new run carries
`Fresh review after verified source change; previous_run=<run A>` in `runs.notes`.

Expected run-B carry projection (proven before the GUI opens):

* R-A1 on A42 -> candidate, previous `accepted`;
* R-A1 on A45 -> candidate, previous `deferred`;
* R-E1       -> needs_confirmation / `rejected_or_resolved_never_auto`;
* R-D1       -> needs_confirmation / `evidence_changed` (A41 content changed).

If the engine cannot produce that shape, the builder fails closed and the
native run must stop; the engine gate is never weakened.

All data stays under a disposable `%TEMP%\\kilo\\phase3c1\\gui` root.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
ENGINE_ROOT = REPO_ROOT / "bim_review_engine"
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

import fitz  # noqa: E402

from bim_engine import constants  # noqa: E402
from bim_engine.config import Config  # noqa: E402
from bim_engine.controller import ProcessingController  # noqa: E402
from bim_engine.detection import DetectionController  # noqa: E402
from bim_engine.indexing import IndexingController  # noqa: E402
from bim_engine.review_contract import build_review_contract  # noqa: E402
from bim_engine.review_mutation import apply_review  # noqa: E402
from bim_engine.storage import Database  # noqa: E402
from tests._pdf_fixture import drawing_pdf  # noqa: E402
from tests._pdf_save import save_deterministic  # noqa: E402

PROJECT_ID = "prj-phase3c1a1"
NUMBER = "99001-XX-902-20200-1-00-"
MISSING = "99001-XX-902-20200-3-10-999"
FRESH_NOTE = "Fresh review after verified source change; previous_run={}"
RULES = ("R-A1", "R-D1", "R-E1")
REVIEWER = "prÃ³fari 3C-1"

REVIEW_A = "Fyrri Ã¡kvÃ¶rÃ°un: samÃ¾ykkt Ã­ greiningu A."
REVIEW_D = "Fyrri Ã¡kvÃ¶rÃ°un: frestaÃ° Ã­ greiningu A."
REVIEW_R = "Fyrri Ã¡kvÃ¶rÃ°un: hafnaÃ° Ã­ greiningu A."
REVIEW_E = "Fyrri Ã¡kvÃ¶rÃ°un: R-D1 samÃ¾ykkt Ã­ greiningu A."


def _sheet(path: Path, *, number: str, callouts: tuple[dict, ...] = ()) -> None:
    drawing_pdf(path, number=number, callouts=callouts, deterministic=True)


def _append_text(path: Path, text: str) -> None:
    """Change the source bytes without changing the printed dimensions."""
    doc = fitz.open(str(path))
    page = doc[0]
    page.insert_text((60.0, 300.0), text, fontsize=9.0)
    temporary = path.with_suffix(".changed.pdf")
    save_deterministic(doc, temporary)
    doc.close()
    temporary.replace(path)


def _write_corpus(src: Path) -> None:
    src.mkdir(parents=True, exist_ok=True)
    _sheet(
        src / (NUMBER + "A41.pdf"),
        number=NUMBER + "A41",
        callouts=({"target": MISSING, "marker_label": "1", "glyph": "SECT"},),
    )
    # File name A42 but printed A41 -> R-A1 + an R-E1 duplicate identity.
    _sheet(src / (NUMBER + "A42.pdf"), number=NUMBER + "A41")
    _sheet(src / (NUMBER + "A43.pdf"), number=NUMBER + "A43")
    # File name A45 but printed A46 -> a second, independent R-A1.
    _sheet(src / (NUMBER + "A45.pdf"), number=NUMBER + "A46")


def _run(db: Database, cfg: Config, src: Path) -> str:
    run_id = ProcessingController(db, cfg).start_run(src).run_id
    IndexingController(db, cfg).index_run(run_id)
    DetectionController(db, cfg).detect(run_id, rule_ids=list(RULES))
    return run_id


def _findings(contract: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for finding in contract.get("findings", []):
        evidence = finding.get("evidence") or {}
        source = evidence.get("source") or {}
        rel_path = (source.get("pdf") or {}).get("rel_path") or ""
        out.append(
            {
                "kind": finding.get("kind"),
                "finding_id": int(finding["finding_id"]),
                "rule_id": finding.get("rule_id"),
                "fingerprint": finding.get("fingerprint"),
                "review_status": finding.get("review_status"),
                "review_revision": int(finding.get("review_revision") or 0),
                "source_rel_path": rel_path,
                "source_page_uid": source.get("page_uid"),
                "previous_decision": finding.get("previous_decision"),
            }
        )
    return out


def _pick(findings: list[dict[str, Any]], *, rule_id: str, rel_suffix: str) -> dict[str, Any]:
    matches = [
        item
        for item in findings
        if item["rule_id"] == rule_id and item["source_rel_path"].endswith(rel_suffix)
    ]
    if len(matches) != 1:
        raise RuntimeError(
            f"expected exactly one {rule_id} finding on {rel_suffix}, got {len(matches)}"
        )
    return matches[0]


def _review(db: Database, run_id: str, finding: dict[str, Any], status: str, note: str) -> None:
    apply_review(
        db,
        run_id=run_id,
        finding_kind=str(finding["kind"]),
        finding_id=int(finding["finding_id"]),
        new_status=status,
        note=note,
        reviewed_by=REVIEWER,
        expected_revision=int(finding["review_revision"] or 0),
    )


def _without_private(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {key: value for key, value in item.items() if key != "source_page_uid"}
        for item in items
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        default=str(Path(tempfile.gettempdir()) / "kilo" / "phase3c1" / "gui"),
    )
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    if "phase3c1" not in str(root).lower():
        raise SystemExit("refusing to clean a root outside the PHASE 3C-1 temp fixture")
    if root.exists() and not args.force:
        raise SystemExit(f"fixture root already exists: {root} (use --force)")
    if root.exists():
        shutil.rmtree(root)
    (root / "app").mkdir(parents=True)
    (root / "engine").mkdir(parents=True)
    (root / "webview2").mkdir(parents=True)

    work = root / "engine" / PROJECT_ID
    src = work / "src"
    data = work / "data"
    work.mkdir(parents=True)
    cfg = Config(data_dir=data, source_root=src, min_native_text_chars=20)
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    try:
        _write_corpus(src)

        run_a = _run(db, cfg, src)
        contract_a = build_review_contract(db, run_a)
        findings_a = _findings(contract_a)
        a42 = _pick(findings_a, rule_id="R-A1", rel_suffix="A42.pdf")
        a45 = _pick(findings_a, rule_id="R-A1", rel_suffix="A45.pdf")
        rd1 = _pick(findings_a, rule_id="R-D1", rel_suffix="A41.pdf")
        re1 = next(item for item in findings_a if item["rule_id"] == "R-E1")

        _review(db, run_a, a42, constants.REVIEW_ACCEPTED, REVIEW_A)
        _review(db, run_a, a45, constants.REVIEW_DEFERRED, REVIEW_D)
        _review(db, run_a, re1, constants.REVIEW_REJECTED, REVIEW_R)
        _review(db, run_a, rd1, constants.REVIEW_ACCEPTED, REVIEW_E)

        # A verified source change before the fresh review: A41's evidence page
        # set changes for R-D1/R-E1, while the A42/A45 R-A1 evidence is untouched.
        _append_text(src / (NUMBER + "A41.pdf"), "BREYTT EFNI")

        run_b = _run(db, cfg, src)
        db.update_run(run_b, notes=FRESH_NOTE.format(run_a))
        contract_b = build_review_contract(db, run_b)

        freshness = contract_b.get("source_freshness") or {}
        if not (freshness.get("current") is True and freshness.get("status") == "current"):
            raise SystemExit(
                "fixture cannot prove verified-current sources; refusing to weaken the gate: "
                + json.dumps(freshness, ensure_ascii=False)
            )

        findings_b = _findings(contract_b)
        b42 = _pick(findings_b, rule_id="R-A1", rel_suffix="A42.pdf")
        b45 = _pick(findings_b, rule_id="R-A1", rel_suffix="A45.pdf")
        brd1 = _pick(findings_b, rule_id="R-D1", rel_suffix="A41.pdf")
        bre1 = next(item for item in findings_b if item["rule_id"] == "R-E1")

        expected = {
            "accepted_candidate": (b42, "candidate", None),
            "deferred_candidate": (b45, "candidate", None),
            "rejected_needs": (bre1, "needs_confirmation", "rejected_or_resolved_never_auto"),
            "evidence_changed_needs": (brd1, "needs_confirmation", "evidence_changed"),
        }
        seen: dict[str, Any] = {}
        for label, (item, classification, reason) in expected.items():
            decision = item.get("previous_decision")
            if not decision:
                raise SystemExit(f"{label}: no previous_decision (fixture shape failed)")
            if decision.get("classification") != classification or decision.get("reason") != reason:
                raise SystemExit(
                    f"{label}: expected {classification}/{reason}, got "
                    f"{decision.get('classification')}/{decision.get('reason')}"
                )
            seen[label] = {
                "finding_id": item["finding_id"],
                "kind": item["kind"],
                "rule_id": item["rule_id"],
                "classification": decision["classification"],
                "reason": decision["reason"],
                "status": decision["status"],
                "reviewed_by": decision["reviewed_by"],
                "reviewed_at": decision["reviewed_at"],
                "note": decision["note"],
                "source_run_id": decision["source_run_id"],
            }

        if contract_b.get("counts", {}).get("by_review_status", {}).get("accepted", 0) != 0:
            raise SystemExit("run B must start with no accepted decisions")
        if any((item.get("previous_decision") is None) for item in findings_b if item["rule_id"] in {"R-A1", "R-D1", "R-E1"}):
            raise SystemExit("a current finding is missing its expected previous_decision")

        project = {
            "id": PROJECT_ID,
            "name": "PHASE 3C-1 A",
            "description": "Two-run previous-decision fixture (real production pipeline)",
            "folder": str(src),
            "engine_data_dir": str(data),
            "run_id": run_b,
            "kind": "imported",
            "registered_at": "2026-11-12T12:00:00Z",
            "updated_at": "2026-11-12T12:00:00Z",
            "pdf_count": len(list(src.glob("*.pdf"))),
            "pdf_total_bytes": sum(p.stat().st_size for p in src.glob("*.pdf")),
            "source_folder_hash": None,
            "notes": "PHASE 3C-1 isolated synthetic acceptance fixture",
            "relink_root": None,
            "project_number": "PHASE-3C-1",
            "discipline": "QA",
            "work_package": "",
            "client": "Synthetic",
            "stage": "",
            "metadata_sources": None,
            "cloud_authorized": False,
            "cloud_authorized_run": None,
            "cloud_authorized_fingerprint": None,
            "ai_metadata_authorized_at": None,
            "ai_metadata_scope": None,
        }
        (root / "app" / "projects.json").write_text(
            json.dumps({"version": 1, "projects": [project]}, indent=4, ensure_ascii=False),
            encoding="utf-8",
        )

        fixture = {
            "environment": "isolated synthetic production-pipeline fixture",
            "root": str(root),
            "project_id": PROJECT_ID,
            "run_a": run_a,
            "run_b": run_b,
            "reviewer": REVIEWER,
            "reviews": {
                "accepted": REVIEW_A,
                "deferred": REVIEW_D,
                "rejected": REVIEW_R,
                "evidence_changed": REVIEW_E,
            },
            "source_freshness": freshness.get("status"),
            "carry": contract_b.get("review_carry"),
            "findings_total": len(findings_b),
            "findings": _without_private(findings_b),
            "expected": seen,
        }
        (root / "fixture.json").write_text(
            json.dumps(fixture, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print(json.dumps(fixture, indent=2, ensure_ascii=False))
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())


