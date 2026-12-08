#!/usr/bin/env python3
"""Scores a model's answers against AZ-Fakt: python3 -I evaluate.py predictions.jsonl [qa.jsonl]

predictions.jsonl: one JSON object per line, {"id": "azfakt-0001", "answer": ...}. Missing ids count as wrong.
Text answers match after lower-casing and removing spaces, hyphens and quotation marks (diacritics must be right).
Numbers: "exact" needs the same value; "within 1%" accepts a relative error up to 1% (counts, populations and the like).
Prints accuracy per question type and overall. Do not train on qa.jsonl if you want the score to mean anything."""
import json, re, sys
from collections import defaultdict
from pathlib import Path


def norm(s):
    return re.sub(r"[\s\-\"'“”«».,]", "", str(s)).casefold()


def to_num(x):
    if isinstance(x, (int, float)):
        return float(x)
    m = re.sub(r"[^\d.,\-]", "", str(x)).replace(",", ".")
    try:
        return float(m)
    except ValueError:
        return None


def main():
    pred = {}
    for line in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines():
        if line.strip():
            o = json.loads(line)
            pred[o["id"]] = o.get("answer")
    qa_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).with_name("qa.jsonl")
    stat = defaultdict(lambda: [0, 0, 0])  # questions, exact, within 1%
    for line in qa_path.read_text(encoding="utf-8").splitlines():
        q = json.loads(line)
        s = stat[q["type"]]
        s[0] += 1
        a = pred.get(q["id"])
        if a is None:
            continue
        if q["answer_type"] == "text":
            ok = norm(a) == norm(q["answer"])
            s[1] += ok
            s[2] += ok
        else:
            x, y = to_num(a), float(q["answer"])
            if x is None:
                continue
            s[1] += x == y
            s[2] += abs(x - y) <= 0.01 * abs(y) if y else x == 0
    tot = [0, 0, 0]
    for t, (n, e, w) in sorted(stat.items()):
        print(f"{t:16s} {n:4d}  exact {e / n:6.1%}  within 1% {w / n:6.1%}")
        tot = [tot[0] + n, tot[1] + e, tot[2] + w]
    print(f"{'ALL':16s} {tot[0]:4d}  exact {tot[1] / tot[0]:6.1%}  within 1% {tot[2] / tot[0]:6.1%}")


if __name__ == "__main__":
    main()
