"""Recompute the retrieval columns of a saved results file from the current questions.csv.

No API calls, takes a second. Use it after fixing questions.csv, or any time you want
to see exactly which expected articles were missing for each question.

    python src/rescore_retrieval.py baseline
"""
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
tag = sys.argv[1] if len(sys.argv) > 1 else "baseline"
res_path = ROOT / "eval" / f"results_{tag}.csv"


def parse(s):
    return [a.strip().upper() for a in re.split(r"[;,]", s or "") if a.strip()]


def pct(a, b):
    return f"{100 * a / b:.0f}%" if b else "-"


with open(ROOT / "eval" / "questions.csv", encoding="utf-8-sig", newline="") as f:
    questions = {q["id"]: q for q in csv.DictReader(f)}
with open(res_path, encoding="utf-8-sig", newline="") as f:
    reader = csv.DictReader(f)
    fieldnames = reader.fieldnames
    rows = list(reader)

for r in rows:
    expected = parse(questions[r["id"]]["expected_articles"])
    r["expected_articles"] = ";".join(expected)
    if r["type"] == "unanswerable" or not r["retrieved"]:
        continue
    arts = r["retrieved"].split(";")
    ranks = [i + 1 for i, a in enumerate(arts) if a in expected]
    r["first_rank"] = str(min(ranks)) if ranks else ""
    r["hit5"] = "1" if ranks and min(ranks) <= 5 else "0"
    r["hit10"] = "1" if ranks else "0"
    r["all_found"] = "1" if all(a in arts for a in expected) else "0"

with open(res_path, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)

print(f"Rescored {res_path.name}\n")
print(f"{'type':<15}{'n':>4}{'hit@5':>8}{'hit@10':>8}{'all found':>11}")
for t in ["easy", "vocab_gap", "multi_article"]:
    rs = [r for r in rows if r["type"] == t and r["retrieved"]]
    print(
        f"{t:<15}{len(rs):>4}{pct(sum(r['hit5'] == '1' for r in rs), len(rs)):>8}"
        f"{pct(sum(r['hit10'] == '1' for r in rs), len(rs)):>8}"
        f"{pct(sum(r['all_found'] == '1' for r in rs), len(rs)):>11}"
    )

print("\n--- False refusals: what was retrieved vs what was needed ---")
for r in rows:
    if r["refused"] == "1" and r["type"] != "unanswerable":
        arts = r["retrieved"].split(";")
        missing = [a for a in parse(r["expected_articles"]) if a not in arts]
        print(f"#{r['id']} {r['question'][:60]}")
        print(f"    needed: {r['expected_articles']} | missing from top 10: {missing or 'none'}")
        print(f"    retrieved: {r['retrieved']}")

print("\n--- Correct answers where an expected article was NOT retrieved (spot-check these) ---")
for r in rows:
    if r["type"] != "unanswerable" and r["verdict"] == "correct" and r["hit10"] == "0":
        print(f"#{r['id']} {r['question'][:60]} | needed {r['expected_articles']} | retrieved {r['retrieved']}")