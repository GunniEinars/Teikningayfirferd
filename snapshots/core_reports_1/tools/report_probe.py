"""CORE-REPORTS-1 acceptance probe for the existing PDF reporting system.

This tool is **evidence-only**. It does not modify production code or installed
data. It builds a disposable synthetic fixture with the preserved
CORE-RESULTS-9 production-pipeline builder, derives three isolated variants
(changed source, unavailable source, empty/no-comparison run), generates every
existing report kind/template/scope/evidence option through
``bim_engine.report_pdf.build_review_report_pdf``, and records:

* the produced PDFs;
* extracted page text;
* selected page renders for visual inspection;
* deterministic content assertions and a machine-readable summary.

The fixture is synthetic. Nothing here is a claim about real engineering
accuracy or a release qualification.

Usage (from the repository root):

    python snapshots/core_reports_1/tools/report_probe.py --force
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
ENGINE_ROOT = REPO_ROOT / "bim_review_engine"
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

import fitz  # noqa: E402

from bim_engine.report_pdf import (  # noqa: E402
    REPORT_VERSION,
    ReportOptions,
    build_review_report_pdf,
)
from bim_engine.review_contract import build_review_contract  # noqa: E402
from bim_engine.storage import Database  # noqa: E402

FIXED_NOW = "2026-11-02T20:30:00+00:00"
REVISION = "01"
DEFAULT_OUT = REPO_ROOT / "snapshots" / "core_reports_1"
DEFAULT_WORK = Path(tempfile.gettempdir()) / "kilo" / "core_results_9" / "core_reports_1_probe"
BUILDER = REPO_ROOT / "snapshots" / "core_results_9" / "tools" / "build_fixture.py"

MOJIBAKE = ("Ã", "Â", "â€")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _run_builder(root: Path) -> None:
    if not BUILDER.is_file():
        raise SystemExit(f"preserved fixture builder not found: {BUILDER}")
    subprocess.run(
        [sys.executable, str(BUILDER), "--root", str(root), "--force"],
        cwd=str(REPO_ROOT),
        check=True,
        stdout=subprocess.DEVNULL,
    )


def _update_source_root(db_path: Path, run_id: str, source_root: Path) -> None:
    import sqlite3

    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute(
            "UPDATE runs SET source_root = ? WHERE run_id = ?",
            (str(source_root), run_id),
        )
        conn.commit()
    finally:
        conn.close()


def _copy_variant(source: Path, target: Path, project: str, run_id: str) -> Path:
    shutil.copytree(source, target)
    db_path = target / "engine" / project / "data" / "bim_review.sqlite3"
    src = target / "engine" / project / "src"
    _update_source_root(db_path, run_id, src)
    return target / "engine" / project


def _build_variants(work: Path, fixture: dict[str, Any] | None = None) -> dict[str, Path]:
    base = work / "base"
    if not (base / "fixture.json").is_file():
        _run_builder(base)

    fixture = json.loads((base / "fixture.json").read_text(encoding="utf-8"))
    meta_a = fixture["projects"]["A"]
    project_a = meta_a["project_id"]
    run_a = meta_a["run_id"]

    variants = {"base": base}
    stale = work / "stale"
    if stale.exists():
        shutil.rmtree(stale)
    st = _copy_variant(base, stale, project_a, run_a)
    with open(st / "src" / "alpha-source.pdf", "ab") as handle:
        handle.write(b"\n% CORE-REPORTS-1 acceptance source change\n")
    variants["stale"] = stale

    missing = work / "missing"
    if missing.exists():
        shutil.rmtree(missing)
    mi = _copy_variant(base, missing, project_a, run_a)
    (mi / "src").rename(mi / "src-moved")
    variants["missing"] = missing

    empty = work / "empty"
    if empty.exists():
        shutil.rmtree(empty)
    empty.mkdir(parents=True)
    from tests._pdf_fixture import blank_pdf, drawing_pdf, run_pdf_run

    db, _cfg, run_id, _mapping = run_pdf_run(
        empty,
        {
            "alpha-source.pdf": lambda p: drawing_pdf(
                p, number="C50.700", dimensions=((300.0, "1000"),)
            ),
            "beta-source.pdf": lambda p: blank_pdf(p),
        },
    )
    db.close()
    variants["empty"] = empty
    variants["_empty_run"] = run_id  # type: ignore[assignment]
    return variants


def _db_for(variant: Path, project: str) -> Database:
    return Database(variant / "engine" / project / "data" / "bim_review.sqlite3")


def _case(
    *,
    name: str,
    variant: Path,
    project: str,
    run_id: str,
    project_name: str,
    project_number: str,
    kind: str,
    template: str,
    scope: str,
    include_evidence: bool,
    include_history: bool = False,
    source_root: Path | None = None,
) -> dict[str, Any]:
    db = _db_for(variant, project)
    out = variant / "_reports" / f"{name}.pdf"
    try:
        options = ReportOptions(
            scope=scope,
            include_evidence=include_evidence,
            include_history=include_history,
            project_name=project_name,
            project_number=project_number,
            project_root=str(source_root or (variant / "engine" / project / "src")),
            template=template,
            report_kind=kind,
            report_revision=REVISION,
            generated_by="CORE-REPORTS-1 synthetic acceptance",
            generated_at=FIXED_NOW,
        )
        result = build_review_report_pdf(
            db, run_id, options=options, output_path=out
        ).to_dict()
        contract = build_review_contract(db, run_id)
        return {
            "name": name,
            "variant": variant.name,
            "project": project,
            "run_id": run_id,
            "options": {
                "report_kind": kind,
                "template": template,
                "scope": scope,
                "include_evidence": include_evidence,
                "include_history": include_history,
            },
            "contract": {
                "contract_version": contract.get("contract_version"),
                "counts": contract.get("counts"),
                "comparisons": {
                    "count": (contract.get("comparisons") or {}).get("count"),
                    "current_count": (contract.get("comparisons") or {}).get("current_count"),
                    "stale_count": (contract.get("comparisons") or {}).get("stale_count"),
                    "by_current_state": (contract.get("comparisons") or {}).get(
                        "by_current_state"
                    ),
                },
                "analysis_coverage": (contract.get("analysis_coverage") or {}).get(
                    "overall_status"
                ),
                "source_freshness": {
                    key: (contract.get("source_freshness") or {}).get(key)
                    for key in (
                        "status",
                        "current",
                        "stale",
                        "verification_limited",
                        "source_root_available",
                    )
                },
            },
            "result": result,
            "pdf_path": out,
        }
    finally:
        db.close()


def _extract(pdf: Path) -> tuple[list[str], list[str]]:
    doc = fitz.open(str(pdf))
    try:
        pages = [doc[i].get_text() for i in range(doc.page_count)]
        page_count = doc.page_count
    finally:
        doc.close()
    body = "\n\n".join(f"===== PAGE {i + 1} =====\n{text}" for i, text in enumerate(pages))
    return pages, [body, str(page_count)]


def _selected_pages(pages: list[str]) -> list[int]:
    """Indices (0-based) that show distinct report surfaces."""
    selected: list[int] = [0]
    needles = (
        "Samanburður",
        "Niðurstöður verkfræðilegs samanburðar",
        "Heimild:",
        "Viðmið:",
        "Úreltir samanburðir",
        "ÚRELDT",
        "Mögulegur munur — krefst yfirferðar",
        "Takmarkanir",
        "Það sem greiningin gat ekki staðfest",
        "Engar niðurstöður féllu undir valið umfang",
    )
    for needle in needles:
        for index, text in enumerate(pages):
            if needle in text and index not in selected:
                selected.append(index)
                break
    selected.append(len(pages) - 1)
    ordered = sorted(set(index for index in selected if 0 <= index < len(pages)))
    return ordered[:6]


def _assertions(case: dict[str, Any], pages: list[str], text: str) -> dict[str, Any]:
    name = case["name"]
    opts = case["options"]
    result = case["result"]
    kind = opts["report_kind"]
    checks: dict[str, Any] = {}

    def check(key: str, condition: bool, detail: Any = None) -> None:
        checks[key] = {"ok": bool(condition), "detail": detail}

    check("pages", len(pages) > 0, len(pages))
    check("report_version", result.get("report_version") == REPORT_VERSION,
          result.get("report_version"))
    check("sha256", bool(result.get("sha256")), result.get("sha256"))
    check("icelandic", "Þessi skýrsla" in text or "Skýrsla nr." in text)
    check("no_mojibake", not any(marker in text for marker in MOJIBAKE))
    footer_ok = all(
        f"Bls. {index + 1} af {len(pages)}" in page
        for index, page in enumerate(pages)
    )
    check("page_numbers", footer_ok, len(pages))
    check("finding_count", result.get("included_findings", 0) >= 0)
    images = int(result.get("evidence_images", 0))
    caption_present = "Heimild: C50" in text or "Viðmið: C50" in text
    if opts["include_evidence"]:
        expected_images = (
            case["variant"] == "base"
            or (case["variant"] == "stale" and kind == "detailed")
        )
        check(
            "evidence_images",
            images > 0 if expected_images else images >= 0,
            images,
        )
        if images > 0:
            check("evidence_caption", caption_present)
        else:
            check("evidence_caption_absent", not caption_present)
    else:
        check("evidence_images", images == 0, images)
        check("evidence_caption_absent", not caption_present)

    if case["name"].startswith("A_"):
        expected_findings = 1 if opts["scope"] == "confirmed" else 2
        check("finding_count_expected", result.get("included_findings") == expected_findings,
              result.get("included_findings"))
        if kind == "management":
            check("two_current_comparisons", "framkvæmdi 2 núverandi samanburði" in text)
            check("accepted_group", "staðfest af manni" in text)
        else:
            check("two_current_comparisons", "Núverandi samanburðir" in text)
            check("accepted_group", "Staðfestar niðurstöður" in text)
        check("unreviewed_group", "Óyfirfarnar" in text)
        check("different_state", "Mögulegur munur" in text)
    if kind == "management":
        check("management_coverage", "Verkfræðileg þekja" in text)
        check("management_comparison_summary", "Niðurstöður verkfræðilegs samanburðar" in text)
    else:
        check("detailed_scope", "Skýrslugerð og afmörkun" in text)
        check("detailed_limitations", "Takmarkanir og fyrirvarar" in text)

    if case["variant"] == "stale":
        check("stale_buckets", int(result.get("buckets", {}).get("stale", 0)) >= 1,
              result.get("buckets"))
        if kind == "detailed":
            check("stale_section", "Úreltir samanburðir" in text)
            check("stale_marker", "ÚRELDT" in text)
        else:
            check("stale_no_current_claim",
                  "Enginn núverandi samanburður er til" in text)
            check("stale_not_two_current", "2 sýndi mögulegan mun" not in text)
        check("stale_warning", "hafa breyst" in text)
    if case["variant"] == "missing":
        check("missing_warning", "Ekki tókst að sannreyna" in text)
        check("missing_no_fake_evidence", result.get("evidence_images") == 0)
        if kind == "management":
            check("missing_no_empty_examples",
                  "Dæmi með upprunasönnunargögnum" not in text)
    if case["variant"] == "empty":
        check("empty_no_findings", result.get("included_findings") == 0)
        if kind == "management":
            check("empty_no_comparisons", "Enginn samanburður var framkvæmdur" in text)
        else:
            check("empty_no_comparisons", "Núverandi samanburðir" not in text)
        check(
            "empty_coverage_partial",
            "Hlutaþekja" in text or "ekki full" in text.lower(),
        )
        check("empty_no_full_claim", "Full verkfræðileg þekja" not in text)
        if kind == "detailed":
            check("empty_explicit", "Engar niðurstöður féllu undir valið umfang" in text)

    return checks


def _render(pdf: Path, pages: list[str], out_dir: Path) -> list[dict[str, Any]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(str(pdf))
    rendered: list[dict[str, Any]] = []
    try:
        for index in _selected_pages(pages):
            pix = doc[index].get_pixmap(dpi=96)
            path = out_dir / f"page-{index + 1:02d}.png"
            pix.save(str(path))
            rendered.append(
                {
                    "page": index + 1,
                    "png": str(path.relative_to(DEFAULT_OUT)).replace("\\", "/"),
                    "width": pix.width,
                    "height": pix.height,
                    "bytes": path.stat().st_size,
                }
            )
    finally:
        doc.close()
    return rendered


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-root", default=str(DEFAULT_WORK))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)

    work = Path(args.work_root).resolve()
    out_root = Path(args.out).resolve()
    if "core_results_9" not in str(work).lower():
        raise SystemExit("refusing an isolated work root without core_results_9")
    if work.exists() and args.force:
        shutil.rmtree(work)
    work.mkdir(parents=True, exist_ok=True)
    out_root.mkdir(parents=True, exist_ok=True)

    variants = _build_variants(work, {})
    base = variants["base"]
    fixture = json.loads((base / "fixture.json").read_text(encoding="utf-8"))
    project_a = fixture["projects"]["A"]["project_id"]
    run_a = fixture["projects"]["A"]["run_id"]
    project_b = fixture["projects"]["B"]["project_id"]
    run_b = fixture["projects"]["B"]["run_id"]
    empty_run = variants["_empty_run"]

    cases = [
        dict(name="A_management_verkis_all_evidence", variant=base, project=project_a,
             run_id=run_a, project_name="CORE-REPORTS-1 A", project_number="CORE-RP",
             kind="management", template="verkis", scope="all", include_evidence=True),
        dict(name="A_management_default_all_evidence", variant=base, project=project_a,
             run_id=run_a, project_name="CORE-REPORTS-1 A", project_number="CORE-RP",
             kind="management", template="default", scope="all", include_evidence=True),
        dict(name="A_detailed_verkis_all_evidence_history", variant=base, project=project_a,
             run_id=run_a, project_name="CORE-REPORTS-1 A", project_number="CORE-RP",
             kind="detailed", template="verkis", scope="all", include_evidence=True,
             include_history=True),
        dict(name="A_detailed_default_all_evidence", variant=base, project=project_a,
             run_id=run_a, project_name="CORE-REPORTS-1 A", project_number="CORE-RP",
             kind="detailed", template="default", scope="all", include_evidence=True),
        dict(name="B_detailed_verkis_all_evidence", variant=base, project=project_b,
             run_id=run_b, project_name="CORE-REPORTS-1 B", project_number="CORE-RP",
             kind="detailed", template="verkis", scope="all", include_evidence=True),
        dict(name="A_detailed_verkis_confirmed_evidence", variant=base, project=project_a,
             run_id=run_a, project_name="CORE-REPORTS-1 A", project_number="CORE-RP",
             kind="detailed", template="verkis", scope="confirmed", include_evidence=True),
        dict(name="A_detailed_verkis_all_noevidence", variant=base, project=project_a,
             run_id=run_a, project_name="CORE-REPORTS-1 A", project_number="CORE-RP",
             kind="detailed", template="verkis", scope="all", include_evidence=False),
        dict(name="stale_A_management_verkis_all_evidence", variant=variants["stale"],
             project=project_a, run_id=run_a, project_name="CORE-REPORTS-1 stale",
             project_number="CORE-RP", kind="management", template="verkis",
             scope="all", include_evidence=True),
        dict(name="stale_A_detailed_verkis_all_evidence", variant=variants["stale"],
             project=project_a, run_id=run_a, project_name="CORE-REPORTS-1 stale",
             project_number="CORE-RP", kind="detailed", template="verkis",
             scope="all", include_evidence=True),
        dict(name="missing_A_management_verkis_all_evidence", variant=variants["missing"],
             project=project_a, run_id=run_a, project_name="CORE-REPORTS-1 unavailable",
             project_number="CORE-RP", kind="management", template="verkis",
             scope="all", include_evidence=True),
        dict(name="missing_A_detailed_verkis_all_evidence", variant=variants["missing"],
             project=project_a, run_id=run_a, project_name="CORE-REPORTS-1 unavailable",
             project_number="CORE-RP", kind="detailed", template="verkis",
             scope="all", include_evidence=True),
        dict(name="empty_detailed_verkis_all_evidence", variant=variants["empty"],
             project="prj-empty", run_id=empty_run,
             project_name="CORE-REPORTS-1 empty", project_number="CORE-EMPTY",
             kind="detailed", template="verkis", scope="all", include_evidence=True),
        dict(name="empty_management_verkis_all_evidence", variant=variants["empty"],
             project="prj-empty", run_id=empty_run,
             project_name="CORE-REPORTS-1 empty", project_number="CORE-EMPTY",
             kind="management", template="verkis", scope="all", include_evidence=True),
    ]

    # The empty fixture's DB lives directly under <root>/data, not under an
    # engine/project directory. Normalise its lookup with a symlink-like copy of
    # the expected layout so one code path handles every variant.
    empty_expected = variants["empty"] / "engine" / "prj-empty"
    empty_expected.mkdir(parents=True, exist_ok=True)
    if not (empty_expected / "data").exists():
        shutil.copytree(variants["empty"] / "data", empty_expected / "data")
        shutil.copytree(variants["empty"] / "src", empty_expected / "src")
    empty_db = Database(empty_expected / "data" / "bim_review.sqlite3")
    try:
        runs = empty_db.list_runs()
        empty_run = runs[0]["run_id"]
        empty_db.close()
    finally:
        pass
    for case in cases:
        if case["variant"] is variants["empty"]:
            case["run_id"] = empty_run

    reports_dir = out_root / "reports"
    texts_dir = out_root / "text"
    renders_root = out_root / "rendered"
    for directory in (reports_dir, texts_dir, renders_root):
        if directory.exists():
            shutil.rmtree(directory)
        directory.mkdir(parents=True)

    summary: dict[str, Any] = {
        "probe": "CORE-REPORTS-1",
        "generated_at": FIXED_NOW,
        "report_version": REPORT_VERSION,
        "work_root": str(work),
        "out_root": str(out_root),
        "fixture_source": "snapshots/core_results_9/tools/build_fixture.py (preserved)",
        "requests": [],
    }
    failures = 0
    for case in cases:
        built = _case(**case)
        pages, meta = _extract(built["pdf_path"])
        text = "\n\n".join(pages)
        checks = _assertions(built, pages, text)
        failed = [key for key, value in checks.items() if not value["ok"]]
        failures += len(failed)
        report_copy = reports_dir / f"{built['name']}.pdf"
        shutil.copy2(built["pdf_path"], report_copy)
        (texts_dir / f"{built['name']}.txt").write_text(text, encoding="utf-8")
        rendered = _render(
            report_copy, pages, renders_root / built["name"]
        )
        summary["requests"].append(
            {
                "name": built["name"],
                "variant": built["variant"],
                "options": built["options"],
                "contract": built["contract"],
                "result": built["result"],
                "pdf": str(report_copy.relative_to(out_root)).replace("\\", "/"),
                "pdf_sha256": _sha256(report_copy),
                "page_count": len(pages),
                "checks": checks,
                "failed_checks": failed,
                "rendered": rendered,
            }
        )
        print(
            f"{built['name']}: pages={len(pages)} "
            f"images={built['result'].get('evidence_images')} "
            f"failed_checks={failed}"
        )

    summary["failed_checks"] = failures
    (out_root / "probe-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"wrote {out_root / 'probe-summary.json'} (failures={failures})")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
