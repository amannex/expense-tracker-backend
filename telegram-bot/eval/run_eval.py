"""Measure how well the extractor handles the labeled sample messages.

Usage (needs ANTHROPIC_API_KEY; one full run with Haiku 5.5 costs well under $0.01):
    python eval/run_eval.py                       # default model
    python eval/run_eval.py --model claude-sonnet-5-5 --out eval/results-sonnet.json

What is scored per message (descriptions are free text and not graded):
- items:      expected amounts found, and nothing extra (precision / recall on amounts)
- category:   category correct for each matched item (some samples accept more than one)
- date:       date correct for each matched item ("kal", "parso", weekdays...)
- confirm:    the bot asks before saving when it should, and doesn't when it shouldn't
- exact:      everything above right for the whole message
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bot.config import DEFAULT_MODEL  # noqa: E402
from bot.extractor import Outcome, extract  # noqa: E402

# USD per million tokens (input, output), prompts under 100K tokens.
PRICES = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-5": (2.0, 10.0), "claude-opus-5-5": (4.0, 20.0)}
CONFIRM_ABOVE = 5000.0


def score(sample: dict, outcome: Outcome) -> dict:
    expected = sample["expected"]
    predicted = [{"amount": e.amount, "category": e.category, "date": e.date.isoformat()} for e in outcome.expenses]
    unused = list(range(len(predicted)))
    matched, cat_ok, date_ok = 0, 0, 0
    for exp in expected:
        hit = next((i for i in unused if abs(predicted[i]["amount"] - exp["amount"]) < 0.01), None)
        if hit is None:
            continue
        unused.remove(hit)
        matched += 1
        allowed = exp["category"] if isinstance(exp["category"], list) else [exp["category"]]
        cat_ok += predicted[hit]["category"] in allowed
        date_ok += predicted[hit]["date"] == exp["date"]

    # A message where nothing should be saved counts as confirmed if the bot asked instead of saving.
    asked = outcome.needs_confirmation or (not outcome.expenses and bool(outcome.question))
    confirm_ok = None if sample.get("confirm") is None else (asked == sample["confirm"])
    exact = (matched == len(expected) == len(predicted) and cat_ok == matched and date_ok == matched
             and confirm_ok is not False)
    return {"id": sample["id"], "text": sample["text"], "expected": expected, "predicted": predicted,
            "asked": asked, "question": outcome.question, "matched": matched, "extra": len(unused),
            "category_ok": cat_ok, "date_ok": date_ok, "confirm_ok": confirm_ok, "exact": exact}


def summarize(rows: list[dict]) -> dict:
    expected = sum(len(r["expected"]) for r in rows)
    predicted = sum(len(r["predicted"]) for r in rows)
    matched = sum(r["matched"] for r in rows)
    graded = [r for r in rows if r["confirm_ok"] is not None]

    def pct(a, b):
        return round(100 * a / b, 1) if b else None

    return {
        "messages": len(rows),
        "exact_match_pct": pct(sum(r["exact"] for r in rows), len(rows)),
        "item_recall_pct": pct(matched, expected),
        "item_precision_pct": pct(matched, predicted),
        "category_accuracy_pct": pct(sum(r["category_ok"] for r in rows), matched),
        "date_accuracy_pct": pct(sum(r["date_ok"] for r in rows), matched),
        "confirm_accuracy_pct": pct(sum(r["confirm_ok"] for r in graded), len(graded)),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--samples", default=str(Path(__file__).with_name("samples.jsonl")))
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--out", default=str(Path(__file__).with_name("results.json")))
    args = parser.parse_args()

    import anthropic  # imported here so the scoring functions can be tested without it

    client = anthropic.Anthropic()
    samples = [json.loads(line) for line in Path(args.samples).read_text().splitlines() if line.strip()]
    samples = samples[: args.limit]

    def run(sample):
        start = time.perf_counter()
        outcome = extract(client, args.model, sample["text"], date.fromisoformat(sample["today"]), CONFIRM_ABOVE)
        row = score(sample, outcome)
        row["latency_s"] = round(time.perf_counter() - start, 2)
        row["tokens"] = [outcome.input_tokens, outcome.output_tokens]
        return row

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(run, samples))

    summary = summarize(rows)
    tokens_in = sum(r["tokens"][0] for r in rows)
    tokens_out = sum(r["tokens"][1] for r in rows)
    price_in, price_out = PRICES.get(args.model, (None, None))
    latencies = sorted(r["latency_s"] for r in rows)
    summary.update({
        "model": args.model,
        "median_latency_s": latencies[len(latencies) // 2],
        "tokens": {"input": tokens_in, "output": tokens_out},
        "cost_usd": round((tokens_in * price_in + tokens_out * price_out) / 1e6, 5) if price_in else None,
    })

    for r in rows:
        if not r["exact"]:
            print(f"MISS #{r['id']}: {r['text']!r}\n   expected {r['expected']}\n   got      {r['predicted']}"
                  f" asked={r['asked']} {r['question']!r}")
    print(json.dumps(summary, indent=2))
    Path(args.out).write_text(json.dumps({"summary": summary, "rows": rows}, indent=2, ensure_ascii=False))
    print(f"Saved details to {args.out}")


if __name__ == "__main__":
    main()
