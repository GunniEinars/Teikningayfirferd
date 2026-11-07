import json, os, shutil, sys, time
from pathlib import Path

REPO = Path(r"C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða")
ENGINE = REPO / "bim_review_engine"
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(ENGINE / "tests"))

from bim_engine.detection import DetectionController
from tests._pdf_fixture import run_pdf_run

CASE = Path(os.environ["BIM_G4B_CASE"])
ROOT = Path(r"C:\Users\goe\AppData\Local\Temp\kilo\generalization_4b") / "case-USK24030047"
if ROOT.exists():
    shutil.rmtree(ROOT)
ROOT.mkdir(parents=True)
src = ROOT / "src"
src.mkdir(parents=True)
pdfs = {}
for pdf in sorted(CASE.glob("*.pdf")):
    def copy_into(destination, _src=pdf):
        shutil.copy2(_src, destination)
    pdfs[pdf.name] = copy_into

t0 = time.perf_counter()
db, cfg, run_id, mapping = run_pdf_run(src, pdfs)
index_s = time.perf_counter() - t0
cfg.native_dimension_comparison_enabled = True
t1 = time.perf_counter()
detection = DetectionController(db, cfg).detect(run_id)
detect_s = time.perf_counter() - t1

def q(sql, *a):
    return db.conn.execute(sql, a).fetchone()[0]

summary = {
    "case": CASE.name,
    "run_id": run_id,
    "index_wall_s": round(index_s, 2),
    "detect_wall_s": round(detect_s, 2),
    "pages": q("SELECT COUNT(*) FROM pages"),
    "views": q("SELECT COUNT(*) FROM drawing_views"),
    "views_page_scope": q("SELECT COUNT(*) FROM drawing_views WHERE scope='page'"),
    "views_view_scope": q("SELECT COUNT(*) FROM drawing_views WHERE scope='view'"),
    "views_geometry_cluster": q("SELECT COUNT(*) FROM drawing_views WHERE region_basis='geometry_cluster'"),
    "annotations": q("SELECT COUNT(*) FROM dimension_annotations"),
    "supported": q("SELECT COUNT(*) FROM dimension_annotations WHERE status='supported'"),
    "ambiguous": q("SELECT COUNT(*) FROM dimension_annotations WHERE status='ambiguous'"),
    "observed": q("SELECT COUNT(*) FROM dimension_annotations WHERE status='observed'"),
    "comparisons": q("SELECT COUNT(*) FROM visual_comparisons"),
    "equal": q("SELECT COUNT(*) FROM visual_comparisons WHERE comparison_state='comparable_equal'"),
    "findings": q("SELECT COUNT(*) FROM visual_findings"),
    "detection_report": {k: v for k, v in dict(detection.native_dimension_comparison or {}).items() if k in (
        "engineering_complete","comparisons_total","comparisons_equal","comparisons_different",
        "duplicate_submission_status","duplicate_submission_pairs_admitted",
        "duplicate_submission_equal_comparisons","duplicate_submission_different_comparisons",
        "cross_view_status","native_dimension_comparison_status")},
}
# per-page view/annotation detail for page 5
page = db.conn.execute("SELECT page_uid FROM pages WHERE page_index=4 LIMIT 1").fetchone()
if page:
    puid = page[0]
    views = [dict(r) for r in db.conn.execute("SELECT * FROM drawing_views WHERE page_uid=?", (puid,))]
    summary["page5"] = {
        "page_uid": puid,
        "views": [
            {"view_key": v["view_key"], "heading": v["heading"], "region_basis": v["region_basis"],
             "region": v["region_json"], "applicable_scales": v["applicable_scales_json"],
             "evidence": json.loads(v["evidence_json"] or "{}")}
            for v in views
        ],
        "annotation_assignments": {},
        "supported": 0,
    }
    for r in db.conn.execute("SELECT view_assignment, status, COUNT(*) c FROM dimension_annotations WHERE page_uid=? GROUP BY view_assignment, status", (puid,)):
        summary["page5"]["annotation_assignments"][f"{r[0]}|{r[1]}"] = r[2]
    summary["page5"]["supported"] = q("SELECT COUNT(*) FROM dimension_annotations WHERE page_uid=? AND status='supported'", puid)

out = REPO / "snapshots" / "generalization_4b" / "raw-case-USK24030047.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
print(json.dumps(summary, indent=2, default=str))
