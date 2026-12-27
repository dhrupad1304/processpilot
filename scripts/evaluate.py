"""Compare reason classification: keyword baseline vs Granite (when watsonx.ai is configured).

All 40 messages are synthetic. The keyword list was written alongside the 25 "easy" ones, so only the
15 "hard" ones say anything about unseen wording. It is a small set: treat results as a smoke test.
"""
import json
from concurrent.futures import ThreadPoolExecutor

from dotenv import load_dotenv

from app.assist import classify, keyword_reason
from app.engine import ROOT, load_process
from app.llm import Watsonx

load_dotenv(ROOT / ".env")
rows = json.loads((ROOT / "data" / "labelled_messages.json").read_text())
reasons = load_process()["reasons"]


def report(name, predictions):
    for group in ("easy", "hard"):
        hits = [p == r["reason"] for p, r in zip(predictions, rows) if r["set"] == group]
        print(f"{name}, {group}: {sum(hits)}/{len(hits)} correct")
    for p, r in zip(predictions, rows):
        if p != r["reason"]:
            print(f"  expected {r['reason']}, got {p}: {r['text']}")


report("Keywords", [keyword_reason(r["text"])[0] for r in rows])
llm = Watsonx()
if llm.enabled:
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda r: classify(r["text"], reasons, llm), rows))
    fell_back = sum(r["source"] != "granite" for r in results)
    if fell_back:
        print(f"WARNING: {fell_back} Granite calls failed and used keywords, so this is not a clean Granite score")
    report("Granite", [r["reason"] for r in results])
else:
    print("Granite: not run (watsonx.ai is not configured)")
