"""DEV-only EV-9F findings census on disposable COPIES. Counts and rule ids only.

usage (from bim_review_engine): python -m tools.identity_guard_census MAP.tsv WORKDIR [--sealed]

For each data root named by the map: copy the database (sqlite backup API) into
WORKDIR, then on the copy and for its latest run:
  A  no guard evidence -> reconcile -> detect   (the behaviour without the guard)
  B  annotate guard    -> reconcile -> detect   (the behaviour with the guard)
and compare current findings (rule id + fingerprint), reference resolution
states and relationship edges. The source roots are opened read-only.
With --sealed only pooled counts are printed (no per-family rows).
"""
import collections
import csv
import json
import os
import shutil
import sqlite3
import sys

sys.path.insert(0, os.getcwd())
from bim_engine import identity_guard  # noqa: E402
from bim_engine.config import Config  # noqa: E402
from bim_engine.detection import DetectionController  # noqa: E402
from bim_engine.index_store import IndexStore  # noqa: E402
from bim_engine.reconcile import reconcile  # noqa: E402
from bim_engine.storage import Database  # noqa: E402


def snapshot(db, run_id, detection_id):
    findings = collections.Counter()
    keys = set()
    for row in db.conn.execute(
        "SELECT rule_id, finding_fingerprint FROM findings "
        "WHERE run_id = ? AND last_seen_detection_id = ?",
        (run_id, detection_id),
    ):
        findings[row["rule_id"]] += 1
        keys.add((row["rule_id"], row["finding_fingerprint"]))
    refs = collections.Counter(
        row[0]
        for row in db.conn.execute(
            'SELECT resolution_status FROM "references" WHERE run_id = ?', (run_id,)
        )
    )
    edges = db.conn.execute(
        "SELECT COUNT(*) FROM relationship_edges WHERE run_id = ?", (run_id,)
    ).fetchone()[0]
    return {"findings": findings, "keys": keys, "refs": refs, "edges": edges}


def main():
    map_path, workdir = sys.argv[1], sys.argv[2]
    sealed = "--sealed" in sys.argv
    rows = list(csv.DictReader(open(map_path, encoding="utf-8"), delimiter="\t"))
    family_of = {}
    for row in rows:
        family_of.setdefault(row["data_dir"], set()).add(row["family"])
    os.makedirs(workdir, exist_ok=True)
    report = {}
    pooled = collections.Counter()
    for index, data_dir in enumerate(sorted(family_of)):
        target_dir = os.path.join(workdir, f"root{index:02d}")
        shutil.rmtree(target_dir, ignore_errors=True)
        os.makedirs(target_dir)
        source = sqlite3.connect(
            "file:" + os.path.join(data_dir, "bim_review.sqlite3").replace("\\", "/") + "?mode=ro",
            uri=True,
        )
        target = sqlite3.connect(os.path.join(target_dir, "bim_review.sqlite3"))
        source.backup(target)
        source.close()
        target.close()

        cfg = Config(data_dir=target_dir, source_root=None)
        db = Database(cfg.db_path)
        db.init_schema()
        run_id = db.conn.execute(
            "SELECT di.run_id FROM drawing_identities di LEFT JOIN runs r ON r.run_id = di.run_id "
            "ORDER BY COALESCE(r.created_at, '') DESC, di.run_id DESC LIMIT 1"
        ).fetchone()[0]
        store = IndexStore(db)
        detection = DetectionController(db, cfg)

        reconcile(db, store, run_id)
        before = snapshot(db, run_id, detection.detect(run_id, force=True).detection_id)
        rejected = store.annotate_identity_guard(run_id)
        reasons = collections.Counter(
            identity_guard.compute_rejections(db.conn, run_id).values()
        )
        reconcile(db, store, run_id)
        after = snapshot(db, run_id, detection.detect(run_id, force=True).detection_id)
        db.close()

        removed = collections.Counter(rule for rule, _ in before["keys"] - after["keys"])
        added = collections.Counter(rule for rule, _ in after["keys"] - before["keys"])
        entry = {
            "guard_rejected_pages": rejected,
            "reasons": dict(reasons),
            "findings_before": sum(before["findings"].values()),
            "findings_after": sum(after["findings"].values()),
            "removed_by_rule": dict(sorted(removed.items())),
            "added_by_rule": dict(sorted(added.items())),
            "references_changed": before["refs"] != after["refs"],
            "refs_before": dict(sorted(before["refs"].items())),
            "refs_after": dict(sorted(after["refs"].items())),
            "edges_before": before["edges"],
            "edges_after": after["edges"],
            "identical": before["keys"] == after["keys"]
            and before["refs"] == after["refs"]
            and before["edges"] == after["edges"],
        }
        report["+".join(sorted(family_of[data_dir]))] = entry
        pooled["roots"] += 1
        pooled["roots_where_guard_fires"] += int(rejected > 0)
        pooled["roots_silent_and_identical"] += int(rejected == 0 and entry["identical"])
        pooled["roots_silent_but_changed"] += int(rejected == 0 and not entry["identical"])
        pooled["guard_rejected_pages"] += rejected
        pooled["findings_before"] += entry["findings_before"]
        pooled["findings_after"] += entry["findings_after"]
        for rule, count in removed.items():
            pooled[f"removed:{rule}"] += count
        for rule, count in added.items():
            pooled[f"added:{rule}"] += count
        shutil.rmtree(target_dir, ignore_errors=True)
    out = {"pooled": dict(sorted(pooled.items()))}
    if not sealed:
        out["per_family"] = {
            name: entry for name, entry in sorted(report.items())
            if entry["guard_rejected_pages"] or not entry["identical"]
        }
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
