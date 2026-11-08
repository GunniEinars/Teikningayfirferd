import json
import os
import sqlite3
import sys

path = sys.argv[1]
conn = sqlite3.connect("file:" + path + "?mode=ro", uri=True)
cur = conn.cursor()
tables = [r[0] for r in cur.execute("select name from sqlite_master where type='table'")]
result = {"tables": tables}
for table in (
    "dimension_annotations",
    "visual_comparisons",
    "visual_findings",
    "runs",
):
    if table in tables:
        result[table] = cur.execute(f"select count(*) from {table}").fetchone()[0]
if "dimension_annotations" in tables:
    result["annotation_status"] = {
        str(row[0]): row[1]
        for row in cur.execute(
            "select status, count(*) from dimension_annotations group by status"
        )
    }
if "visual_comparisons" in tables:
    result["comparison_state"] = {
        str(row[0]): row[1]
        for row in cur.execute(
            "select comparison_state, count(*) from visual_comparisons group by comparison_state"
        )
    }
if "runs" in tables:
    result["runs"] = [
        dict(zip([d[0] for d in cur.description], row))
        for row in cur.execute(
            "select * from runs order by rowid desc limit 3"
        )
    ]
conn.close()
print(json.dumps(result, indent=2, default=str))
