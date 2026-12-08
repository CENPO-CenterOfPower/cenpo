#!/usr/bin/env python3
"""Asks a model the AZ-Fakt questions and saves its answers: python3 run_eval.py --provider anthropic --model MODEL --lang az

Needs only Python 3.9+ (no packages). The API key is read from an environment variable and never written anywhere:
  --provider anthropic   ANTHROPIC_API_KEY      https://api.anthropic.com
  --provider openai      OPENAI_API_KEY         https://api.openai.com   (--base-url for any OpenAI-compatible service,
                                                 e.g. a host for open-weights models; then use that service's key variable via --key-env)
  --provider google      GOOGLE_API_KEY         https://generativelanguage.googleapis.com
  --provider echo        none                   test run: answers every question correctly, no network
  --provider abstain     none                   test run: answers "bilmirəm" to everything, no network
Condition: closed book (the model gets the question and nothing else: no search, no tools). Temperature 0, or the model's default where it no longer accepts the setting.
Results: results/<model>__<lang>.jsonl, one line per question: id, answer (first line of the reply), raw, error.
The run can be stopped and started again: questions already answered are skipped. Score it with evaluate.py.
Try first with --limit 20 to see cost and format."""
import argparse, json, os, re, sys, time, urllib.error, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
SYSTEM = {
    "az": "Sən Azərbaycan haqqında rəsmi faktlar üzrə suallara cavab verirsən. Yalnız cavabı yaz: rəqəm (vahidsiz, ayırıcısız), ad və ya söz, izahatsız. Əmin deyilsənsə, yalnız belə yaz: bilmirəm",
    "en": "You answer questions about official facts on Azerbaijan. Write only the answer: a number (no unit, no thousands separators), a name or a word, with no explanation. If you are not sure, write only: I don't know",
}


def post(url, headers, body, timeout=120):
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers={"content-type": "application/json", **headers})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf-8", "replace")[:300]
            if e.code in (429, 500, 502, 503, 529) and attempt < 4:
                time.sleep(2 ** attempt * 2)
                continue
            raise RuntimeError(f"HTTP {e.code}: {msg}")
        except OSError as e:  # URLError, socket.timeout (not a TimeoutError before Python 3.10), connection reset
            if attempt < 4:
                time.sleep(2 ** attempt * 2)
                continue
            raise RuntimeError(f"network: {e}")


NO_TEMPERATURE = set()  # hosts that refused `temperature` once: not sent again, so each question costs one request


def without_temperature(body):
    body = {k: v for k, v in body.items() if k != "temperature"}
    if isinstance(body.get("generationConfig"), dict):
        body["generationConfig"] = {k: v for k, v in body["generationConfig"].items() if k != "temperature"}
    return body


def post_flex(url, headers, body):
    """Like post(), but if the service refuses `temperature` (some newer models do), asks again without it (the model's own default)."""
    host = url.split("/")[2]
    if host in NO_TEMPERATURE:
        body = without_temperature(body)
    try:
        return post(url, headers, body)
    except RuntimeError as e:
        if "HTTP 400" in str(e) and "temperature" in str(e).lower():
            NO_TEMPERATURE.add(host)
            return post(url, headers, without_temperature(body))
        raise


def ask(provider, model, system, question, args, truth):
    if provider == "echo":
        return str(truth)
    if provider == "abstain":
        return "bilmirəm"
    key = os.environ.get(args.key_env or {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY", "google": "GOOGLE_API_KEY"}[provider])
    if not key:
        sys.exit(f"Set the API key in the environment variable {args.key_env or '(see the top of this file)'} first.")
    if provider == "anthropic":
        d = post_flex("https://api.anthropic.com/v1/messages", {"x-api-key": key, "anthropic-version": "2023-06-01"},
                 {"model": model, "max_tokens": args.max_tokens, "temperature": 0, "system": system, "messages": [{"role": "user", "content": question}]})
        return "".join(b.get("text", "") for b in d["content"])
    if provider == "openai":
        base = (args.base_url or "https://api.openai.com/v1").rstrip("/")
        body = {"model": model, "temperature": 0, "messages": [{"role": "system", "content": system}, {"role": "user", "content": question}]}
        body["max_completion_tokens" if base.startswith("https://api.openai.com") else "max_tokens"] = args.max_tokens
        d = post_flex(base + "/chat/completions", {"authorization": "Bearer " + key}, body)
        return d["choices"][0]["message"]["content"] or ""
    if provider == "google":
        d = post_flex(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", {"x-goog-api-key": key},
                 {"systemInstruction": {"parts": [{"text": system}]}, "contents": [{"role": "user", "parts": [{"text": question}]}],
                  "generationConfig": {"temperature": 0, "maxOutputTokens": args.max_tokens}})
        return "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"])
    sys.exit("unknown provider")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", required=True, choices=["anthropic", "openai", "google", "echo", "abstain"])
    ap.add_argument("--model", default="test")
    ap.add_argument("--lang", choices=["az", "en"], default="az")
    ap.add_argument("--limit", type=int, default=0, help="only the first N questions (0 = all)")
    ap.add_argument("--base-url")
    ap.add_argument("--key-env")
    ap.add_argument("--max-tokens", type=int, default=1000, help="room for models that think before answering; an empty reply counts as unanswered and is asked again")
    ap.add_argument("--pause", type=float, default=0.2, help="seconds between questions")
    ap.add_argument("--out", default=str(HERE / "results"))
    args = ap.parse_args()

    qa = [json.loads(l) for l in (HERE / "qa.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    if args.limit:
        qa = qa[:args.limit]
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", args.model)
    path = out_dir / f"{slug}__{args.lang}.jsonl"
    done = set()
    if path.exists():
        done = {json.loads(l)["id"] for l in path.read_text(encoding="utf-8").splitlines() if l.strip() and not json.loads(l).get("error") and (json.loads(l).get("answer") or "").strip()}
    todo = [q for q in qa if q["id"] not in done]
    print(f"{len(qa)} questions, {len(done)} already answered, {len(todo)} to ask -> {path}")
    errors = 0
    with path.open("a", encoding="utf-8") as f:
        for i, q in enumerate(todo, 1):
            row = {"id": q["id"], "model": args.model, "lang": args.lang, "answer": None, "raw": None, "error": None}
            try:
                raw = ask(args.provider, args.model, SYSTEM[args.lang], q["question_" + args.lang], args, q["answer"])
                row["raw"] = raw
                row["answer"] = raw.strip().splitlines()[0].strip() if raw.strip() else ""
            except RuntimeError as e:
                row["error"] = str(e)
                errors += 1
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            if i % 25 == 0:
                print(f"  {i}/{len(todo)}  errors so far: {errors}")
            if errors >= 10 and errors > i // 4:
                sys.exit("Too many errors; stopping. Check the model name, the key and the quota, then run again (answered questions are kept).")
            time.sleep(args.pause)
    print(f"done, {errors} errors. Score: python3 evaluate.py {path}")


if __name__ == "__main__":
    main()
