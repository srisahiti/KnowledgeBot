import csv
from pathlib import Path

path = Path("eval/questions.csv")
fix = {
    "31": "64;89",
    "36": "32;226",
    "37": "58;66",
    "38": "124;217",
    "39": "75;164",
    "40": "56;156",
    "41": "352;356;360",
    "42": "72;161",
    "43": "83;172",
}

with open(path, encoding="utf-8-sig", newline="") as f:
    reader = csv.DictReader(f)
    fields = reader.fieldnames
    rows = list(reader)

for r in rows:
    if r["id"] in fix:
        r["expected_articles"] = fix[r["id"]]

with open(path, "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
print("Fixed", len(rows), "rows")