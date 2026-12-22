"""Run the test questions through KnowledgeBot and score the results.

Usage (from the project root, with the venv active):
    python src/evaluate.py --limit 5            # quick trial on the first 5 questions
    python src/evaluate.py --tag baseline       # full run -> eval/results_baseline.csv
    python src/evaluate.py --tag baseline --resume   # continue a run that was interrupted
    python src/evaluate.py --tag reranker       # later: compare against the baseline

What it measures:
  * Retrieval: was the expected article among the 10 retrieved pieces? (hit@5, hit@10)
  * Answers: an LLM judge compares the bot's answer with your expected answer
    (correct / partial / incorrect). Spot-check some of these yourself.
  * Refusals: unanswerable questions must be refused; answerable ones must not be.
"""
import argparse
import csv
import json
import re
import time
from pathlib import Path

import requests

from answer import API_KEY, MODELS, answer

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = ROOT / "eval" / "questions.csv"
CHUNKS = ROOT / "data" / "chunks.json"
TYPES = ["easy", "vocab_gap", "multi_article", "unanswerable"]

FIELDS = [
    "id", "type", "question", "expected_answer", "expected_articles",
    "bot_answer", "answered_by", "refused", "first_rank", "hit5", "hit10",
    "all_found", "verdict", "retrieved", "seconds", "error",
]

JUDGE_RULES = """You are grading a question-answering bot against a reference answer.
Reply with exactly one word:
- correct: the bot answer gives the key fact(s) of the reference answer and does not contradict it.
- partial: the bot answer is on the right track but misses a key part of the reference or is too vague.
- incorrect: the bot answer contradicts the reference, answers something else, or says it cannot find the answer.
Ignore style and length. Article citations in the bot answer are fine."""


def gemini_text(prompt, system, timeout=30):
    """Call Gemini with the same model fallback chain as answer.py."""
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
    }
    errors = []
    for model in MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        for attempt in range(2):
            try:
                r = requests.post(
                    url, headers={"x-goog-api-key": API_KEY}, json=body, timeout=timeout
                )
            except requests.exceptions.RequestException as e:
                errors.append(f"{model}: {type(e).__name__}")
                break
            if r.status_code in (429, 500, 503):
                errors.append(f"{model}: HTTP {r.status_code}")
                if attempt == 0:
                    time.sleep(3)
                    continue
                break
            if not r.ok:
                errors.append(f"{model}: HTTP {r.status_code}")
                break
            cands = r.json().get("candidates", [])
            parts = cands[0].get("content", {}).get("parts", []) if cands else []
            text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
            if text.strip():
                return text.strip()
            errors.append(f"{model}: empty")
            break
    raise RuntimeError("; ".join(errors))


def judge(question, expected, got):
    prompt = (
        f"QUESTION: {question}\nREFERENCE ANSWER: {expected}\n"
        f"BOT ANSWER: {got}\n\nVerdict (one word):"
    )
    t = gemini_text(prompt, JUDGE_RULES).lower()
    if "incorrect" in t:
        return "incorrect"
    if "partial" in t:
        return "partial"
    if "correct" in t:
        return "correct"
    return "unknown"


def is_refusal(text):
    t = text.replace("\u2019", "'").lower()
    return "couldn't find this" in t or "could not find this" in t


def parse_articles(s):
    return [a.strip().upper() for a in re.split(r"[;,]", s or "") if a.strip()]


def save(path, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def pct(a, b):
    return f"{100 * a / b:.0f}%" if b else "-"


def summarize(rows):
    print("\n" + "=" * 78)
    print(f"{'type':<15}{'n':>4}{'hit@5':>8}{'hit@10':>8}{'correct':>9}{'partial':>9}{'wrong':>7}{'errors':>8}")
    print("-" * 78)
    md = [
        "| Question type | n | Retrieval hit@10 | Correct | Correct or partial |",
        "|---|---|---|---|---|",
    ]
    for t in TYPES + ["ALL ANSWERABLE"]:
        rs = [r for r in rows if (r["type"] in TYPES[:3] if t == "ALL ANSWERABLE" else r["type"] == t)]
        if not rs:
            continue
        n = len(rs)
        ok = [r for r in rs if r["verdict"] != "error"]
        c = sum(r["verdict"] == "correct" for r in ok)
        p = sum(r["verdict"] == "partial" for r in ok)
        w = sum(r["verdict"] in ("incorrect", "unknown") for r in ok)
        e = n - len(ok)
        answerable = t != "unanswerable"
        h5 = sum(r["hit5"] == "1" for r in ok) if answerable else None
        h10 = sum(r["hit10"] == "1" for r in ok) if answerable else None
        print(
            f"{t:<15}{n:>4}{(pct(h5, len(ok)) if answerable else '-'):>8}"
            f"{(pct(h10, len(ok)) if answerable else '-'):>8}{c:>9}{p:>9}{w:>7}{e:>8}"
        )
        label = "refused correctly" if t == "unanswerable" else "Correct"
        md.append(
            f"| {t.replace('_', ' ')} | {n} | {pct(h10, len(ok)) if answerable else '-'} | "
            f"{pct(c, len(ok))} | {pct(c + p, len(ok)) if answerable else '-'} |"
        )
    print("=" * 78)

    ans = [r for r in rows if r["type"] in TYPES[:3] and r["verdict"] != "error"]
    false_refusals = [r for r in ans if r["refused"] == "1"]
    print(f"False refusals (answerable but bot said 'couldn't find'): {len(false_refusals)}")
    bad = [r for r in rows if r["verdict"] in ("incorrect", "unknown", "error")]
    if bad:
        print("\nQuestions to look at (wrong, unclear or errored):")
        for r in bad:
            why = "ERROR" if r["verdict"] == "error" else (
                "refused" if r["refused"] == "1" else f"first_rank={r['first_rank'] or 'not found'}"
            )
            print(f"  #{r['id']:<3} [{r['type']}] {r['question'][:60]}  ({why})")
    print("\nMarkdown table for your README:\n")
    print("\n".join(md))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="baseline")
    ap.add_argument("--limit", type=int, default=0, help="only run the first N questions")
    ap.add_argument("--delay", type=float, default=4.0, help="seconds to wait between API calls")
    ap.add_argument("--no-judge", action="store_true", help="skip the LLM answer grading")
    ap.add_argument("--resume", action="store_true", help="skip questions already in the results file")
    ap.add_argument("--k", type=int, default=10, help="pieces retrieved per question")
    args = ap.parse_args()

    with open(QUESTIONS, encoding="utf-8-sig", newline="") as f:
        questions = list(csv.DictReader(f))
    if args.limit:
        questions = questions[: args.limit]
    print(f"Loaded {len(questions)} questions from {QUESTIONS.name}")

    # Pre-flight: are the expected articles actually in our chunks?
    if CHUNKS.exists():
        have = {c["article"].upper() for c in json.loads(CHUNKS.read_text(encoding="utf-8"))}
        missing = sorted(
            {a for q in questions for a in parse_articles(q["expected_articles"]) if a not in have}
        )
        if missing:
            print(f"WARNING: these expected articles are NOT in chunks.json: {missing}")
            print("         Retrieval can never find them. Fix chunk.py or the expected_articles.\n")

    out_path = ROOT / "eval" / f"results_{args.tag}.csv"
    rows, done = [], set()
    if args.resume and out_path.exists():
        with open(out_path, encoding="utf-8-sig", newline="") as f:
            rows = [r for r in csv.DictReader(f) if r["verdict"] != "error"]
        done = {r["id"] for r in rows}
        print(f"Resuming: {len(done)} questions already done")

    for q in questions:
        if q["id"] in done:
            continue
        expected = parse_articles(q["expected_articles"])
        row = {k: "" for k in FIELDS}
        row.update(
            id=q["id"], type=q["type"], question=q["question"],
            expected_answer=q["expected_answer"], expected_articles=";".join(expected),
        )
        start = time.time()
        try:
            text, pieces, model = answer(q["question"], k=args.k)
            row["bot_answer"], row["answered_by"] = text, model
            row["refused"] = "1" if is_refusal(text) else "0"
            arts = [p["article"].upper() for p in pieces]
            row["retrieved"] = ";".join(arts)
            time.sleep(args.delay)

            if q["type"] == "unanswerable":
                row["verdict"] = "correct" if row["refused"] == "1" else "incorrect"
            else:
                ranks = [i + 1 for i, a in enumerate(arts) if a in expected]
                row["first_rank"] = str(min(ranks)) if ranks else ""
                row["hit5"] = "1" if ranks and min(ranks) <= 5 else "0"
                row["hit10"] = "1" if ranks else "0"
                row["all_found"] = "1" if all(a in arts for a in expected) else "0"
                if row["refused"] == "1":
                    row["verdict"] = "incorrect"
                elif args.no_judge:
                    row["verdict"] = "ungraded"
                else:
                    row["verdict"] = judge(q["question"], q["expected_answer"], text)
                    time.sleep(args.delay)
        except Exception as e:
            row["verdict"] = "error"
            row["error"] = str(e)[:300]
        row["seconds"] = f"{time.time() - start:.1f}"
        rows.append(row)
        rows.sort(key=lambda r: int(r["id"]))
        save(out_path, rows)
        print(f"#{row['id']:<3} {row['type']:<14} {row['verdict']:<10} rank={row['first_rank'] or '-':<3} {q['question'][:50]}")

    summarize(rows)
    print(f"\nFull results saved to {out_path}")


if __name__ == "__main__":
    main()