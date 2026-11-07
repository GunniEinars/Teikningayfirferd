import json, os, shutil, sqlite3, sys, time
from pathlib import Path

REPO = Path(r"C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða")
sys.path.insert(0, str(REPO / "bim_review_engine"))
from bim_engine.storage import Database
from bim_engine.config import Config
from bim_engine.indexing import IndexingController
from bim_engine.detection import DetectionController

BASE = Path(os.environ["BIM_G4B_BASELINE_ROOT"])
ORIG = Path(os.environ["BIM_G4B_ORIGINALS_ROOT"])
WORK = Path(r"C:\Users\goe\AppData\Local\Temp\kilo\generalization_4b\reindex")
if WORK.exists():
    shutil.rmtree(WORK)
WORK.mkdir(parents=True)

before = {}
after = {}
for case_dir in sorted(p for p in BASE.iterdir() if p.is_dir()):
    db_src = case_dir / "bim_review.sqlite3"
    if not db_src.exists():
        continue
    case = case_dir.name
    work = WORK / case
    work.mkdir(parents=True)
    db_copy = work / "bim_review.sqlite3"
    shutil.copy2(db_src, db_copy)
    db = Database(str(db_copy))
    run_row = db.conn.execute("SELECT run_id FROM runs LIMIT 1").fetchone()
    run_id = run_row[0]
    src = ORIG / case
    cfg = Config(data_dir=str(work), source_root=str(src))
    cfg.ensure_dirs()
    t0 = time.perf_counter()
    IndexingController(db, cfg).index_run(run_id, force=True)
    index_s = time.perf_counter() - t0
    cfg.native_dimension_comparison_enabled = True
    t1 = time.perf_counter()
    detection = DetectionController(db, cfg).detect(run_id)
    detect_s = time.perf_counter() - t1
    c = db.conn
    def q(sql, *a):
        try:
            return c.execute(sql, a).fetchone()[0]
        except sqlite3.Error:
            return None
    rec = {
        "index_wall_s": round(index_s, 2),
        "detect_wall_s": round(detect_s, 2),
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
        "different": q("SELECT COUNT(*) FROM visual_comparisons WHERE comparison_state!='comparable_equal'"),
        "findings": q("SELECT COUNT(*) FROM visual_findings"),
        "assignment_counts": {
            f"{r[0]}|{r[1]}": r[2]
            for r in c.execute("SELECT view_assignment, status, COUNT(*) FROM dimension_annotations GROUP BY view_assignment, status")
        },
        "pages_with_multiple_views": q("SELECT COUNT(*) FROM (SELECT page_uid FROM drawing_views GROUP BY page_uid HAVING COUNT(*)>1)"),
        "detection": {k: v for k, v in dict(detection.native_dimension_comparison or {}).items() if k in (
            "engineering_complete","duplicate_submission_status","duplicate_submission_pairs_admitted",
            "duplicate_submission_equal_comparisons","duplicate_submission_different_comparisons",
            "duplicate_submission_pairs_refused","cross_view_status")},
    }
    after[case] = rec
    db.close()
    print(case, "ok", rec["views"], rec["comparisons"], rec["equal"], f"{index_s:.1f}s", flush=True)

out = {"generated_at": "2026-11-07", "cases": after}
path = REPO / "snapshots" / "generalization_4b" / "raw-corpus-after.json"
path.write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
print("wrote", path)
