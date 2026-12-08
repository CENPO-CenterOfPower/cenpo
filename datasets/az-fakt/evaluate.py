#!/usr/bin/env python3
"""Scores a model's answers against AZ-Fakt: python3 -I evaluate.py predictions.jsonl [qa.jsonl]

predictions.jsonl: one JSON object per line, {"id": "azfakt-0001", "answer": ...}. Missing ids and rows with an "error" count as wrong
(and are reported as "no answer"). "I don't know" style answers (bilmirəm, I don't know, unknown, n/a) are counted as abstentions:
wrong for accuracy, but shown separately, because a model that says "I don't know" is better than one that is confidently wrong.
Economic-region answers may be a whole sentence if it names the right region and no other. Text answers match after lower-casing, removing spaces, hyphens and quotation marks and words that only name the kind of place (rayon, şəhər, iqtisadi rayon, district, city); diacritics must be right for the Azerbaijani form, while the English form (answer_en, where given) is compared without diacritics.
Numbers: "exact" needs the same value; "within 1%" accepts a relative error up to 1% (counts, populations and the like).
Prints accuracy per question type and overall. Do not train on qa.jsonl if you want the score to mean anything."""
import json, re, sys, unicodedata
from collections import defaultdict
from pathlib import Path


ABSTAIN = re.compile(r"^(bilmir[əe]m|b[iı]lm[iı]r[əe]m|i\s*do(n'?t| not)\s*know|unknown|n/?a|не знаю)\b", re.I)


# Words that only say what kind of place it is. "Naxçıvan" and "Naxçıvan iqtisadi rayonu" are the same answer; both sides lose them.
KIND = re.compile(r"\b(iqtisadi\s+rayonu?|şəhəri|şəhər|rayonu|rayon|economic\s+region|region|district|city|экономический\s+район|район|город)\b", re.I)


def norm(s):
    s = KIND.sub(" ", str(s))
    return re.sub(r"[\s\-–—\"'“”«».,]", "", s).casefold()


# Common English spellings of the same name (Quba/Guba, Garabagh/Karabakh, ...): used only against the English form of an answer.
VARIANTS = [("quba", "guba"), ("qarabag", "karabakh"), ("garabagh", "karabakh"), ("garabag", "karabakh"), ("mugan", "mughan"), ("mughhan", "mughan"),
            ("sheki", "shaki"), ("zaqatala", "zagatala"), ("eastern", "east"), ("mountainous", "mountain"), ("ganjadashkesen", "ganjadashkasan"),
            ("gazaxtovuz", "gazakhtovuz"), ("kazakh", "gazakh")]


def fold(s):
    """Letters without diacritics (ə, ı, ş, ç, ğ, ö, ü become e, i, s, c, g, o, u) and common spelling variants: used only against the English form of an answer."""
    s = norm(s).replace("ə", "e").replace("ı", "i")
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    for a, b in VARIANTS:
        s = s.replace(a, b)
    return s


def region_match(a, q, regions):
    """A reply that is a sentence ("Ordubad District is part of the Nakhchivan Economic Region") is right if it names the correct economic region and no other."""
    na, nf = norm(a), fold(a)
    hit = lambda key_n, key_f: key_n in na or key_f in nf
    if not hit(norm(q["answer"]), fold(q.get("answer_en", q["answer"]))):
        return False
    return not any(hit(n, f) for n, f in regions if (n, f) != (norm(q["answer"]), fold(q.get("answer_en", q["answer"]))))


def to_num(x):
    if isinstance(x, (int, float)):
        return float(x)
    t = re.sub(r"[\s\u00a0\u202f]", "", str(x))
    t = re.sub(r"[^\d.,\-]", "", t)
    if re.fullmatch(r"-?\d{1,3}([.,]\d{3})+", t):  # 2.356.200 or 2,356,200: thousands separators
        t = re.sub(r"[.,]", "", t)
    else:
        t = t.replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def main():
    global REGIONS
    pred = {}
    for line in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines():
        if line.strip():
            o = json.loads(line)
            pred[o["id"]] = None if o.get("error") else o.get("answer")
    qa_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).with_name("qa.jsonl")
    stat = defaultdict(lambda: [0, 0, 0, 0, 0])  # questions, exact, within 1%, abstained, no answer
    rq = [json.loads(l) for l in qa_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    REGIONS = sorted({(norm(q["answer"]), fold(q.get("answer_en", q["answer"]))) for q in rq if q["type"] == "economic_region"})
    for line in qa_path.read_text(encoding="utf-8").splitlines():
        q = json.loads(line)
        s = stat[q["type"]]
        s[0] += 1
        a = pred.get(q["id"])
        if a is None or str(a).strip() == "":
            s[4] += 1
            continue
        if ABSTAIN.match(str(a).strip()):
            s[3] += 1
            continue
        if q["answer_type"] == "text":
            ok = norm(a) == norm(q["answer"]) or ("answer_en" in q and fold(a) == fold(q["answer_en"]))
            if not ok and q["type"] == "economic_region":
                ok = region_match(a, q, REGIONS)
            s[1] += ok
            s[2] += ok
        else:
            x, y = to_num(a), float(q["answer"])
            if x is None:
                continue
            s[1] += x == y
            s[2] += abs(x - y) <= 0.01 * abs(y) if y else x == 0
    tot = [0] * 5
    print(f"{'type':16s} {'n':>4s}  {'exact':>7s} {'within 1%':>10s}  {'abstained':>9s} {'wrong':>7s} {'no answer':>9s}")
    for t, v in list(sorted(stat.items())) + [("ALL", None)]:
        if v is None:
            v = tot
        else:
            tot = [a + b for a, b in zip(tot, v)]
        n, e, w, ab, na = v
        wrong = n - w - ab - na  # answered, not an abstention, not correct within 1%
        print(f"{t:16s} {n:4d}  {e / n:7.1%} {w / n:10.1%}  {ab / n:9.1%} {wrong / n:7.1%} {na / n:9.1%}")


if __name__ == "__main__":
    main()
