"""
Offline evaluation of question understanding on the labelled dataset.

    python -m assistant.evaluate                 # held-out test split
    python -m assistant.evaluate --split all     # every question
    python -m assistant.evaluate --errors 40     # list the first 40 mistakes

Measures, per layer (rules only, semantic only, combined pipeline):
intent accuracy, per-language accuracy, entity accuracy (date kind,
slot, milk type, customer, metric, FAT/SNF values) and latency.
No database or network is used: customers come from EVAL_DIRECTORY.
"""
import argparse
import json
import statistics
import sys
import time
from collections import Counter, defaultdict
from datetime import date

from . import semantic
from .data.build_dataset import EVAL_DIRECTORY
from .names import Directory
from .nlu import understand
from .pipeline import combine

TODAY = date(2026, 11, 28)


def _entity_checks(pq, expected):
    """[(entity, ok)] for every entity the dataset specifies."""
    out = []
    for key, value in expected.items():
        if key == "date":
            got = pq.dates[0].kind if pq.dates else None
            out.append(("date", got == value))
        elif key == "session":
            out.append(("session", pq.session == value))
        elif key == "animal":
            out.append(("animal", pq.animal == value))
        elif key == "metric":
            out.append(("metric", pq.metric == value))
        elif key == "customer":
            if value == "amb":
                out.append(("customer", pq.customer_kind == "ambiguous"))
            else:
                out.append(("customer", pq.customer_kind == "exact" and pq.vendor_ids == [value]))
        elif key in ("fat", "snf"):
            got = getattr(pq, key)
            out.append((key, got is not None and float(got) == float(value)))
    return out


def run(split="test", errors=0, out=sys.stdout):
    if split == "holdout":
        rows = semantic.load_examples(semantic.DATASET.with_name("questions_holdout.jsonl"), split=None)
    else:
        rows = semantic.load_examples(split=None if split == "all" else split)
    directory = Directory(EVAL_DIRECTORY)
    sem = semantic.classifier()
    stats = {"rules": Counter(), "semantic": Counter(), "combined": Counter()}
    by_lang = defaultdict(Counter)
    by_intent = defaultdict(Counter)
    by_source = defaultdict(Counter)
    entity = defaultdict(Counter)
    mistakes = []
    latencies = []
    pairs = []
    for row in rows:
        t0 = time.perf_counter()
        pq = understand(row["text"], directory, TODAY)
        rule_intent = pq.intent
        sem_intent, _ = sem.predict(row["text"])
        final = combine(pq, row["text"], sem)
        latencies.append((time.perf_counter() - t0) * 1000)
        gold = row["intent"]
        for name, got in (("rules", rule_intent), ("semantic", sem_intent), ("combined", final.intent)):
            stats[name]["ok" if got == gold else "bad"] += 1
        ok = final.intent == gold
        by_lang[row["lang"]]["ok" if ok else "bad"] += 1
        by_intent[gold]["ok" if ok else "bad"] += 1
        by_source[row["source"]]["ok" if ok else "bad"] += 1
        for name, eok in _entity_checks(final, row.get("expected") or {}):
            entity[name]["ok" if eok else "bad"] += 1
        pairs.append((gold, final.intent))
        if not ok:
            mistakes.append((row["text"], gold, final.intent, rule_intent, sem_intent))

    def pct(c):
        n = c["ok"] + c["bad"]
        return (100.0 * c["ok"] / n) if n else 0.0, n

    report = {
        "split": split, "questions": len(rows),
        "intent_accuracy": {k: round(pct(v)[0], 1) for k, v in stats.items()},
        "by_language": {k: {"accuracy": round(pct(v)[0], 1), "n": pct(v)[1]} for k, v in sorted(by_lang.items())},
        "by_source": {k: {"accuracy": round(pct(v)[0], 1), "n": pct(v)[1]} for k, v in sorted(by_source.items())},
        "by_intent": {k: {"accuracy": round(pct(v)[0], 1), "n": pct(v)[1]} for k, v in sorted(by_intent.items())},
        "entities": {k: {"accuracy": round(pct(v)[0], 1), "n": pct(v)[1]} for k, v in sorted(entity.items())},
        "latency_ms": {"median": round(statistics.median(latencies), 2),
                       "p95": round(sorted(latencies)[int(len(latencies) * 0.95) - 1], 2)} if latencies else {},
        "mistakes": len(mistakes),
        "per_intent": _precision_recall(pairs),
    }
    print(json.dumps(report, ensure_ascii=False, indent=1), file=out)
    for m in mistakes[:errors]:
        print(f"  gold={m[1]:<20} got={m[2]:<20} rules={m[3]:<20} sem={m[4]:<20} | {m[0]}", file=out)
    return report


def _precision_recall(pairs):
    """{intent: precision, recall, f1, support} over (gold, predicted) pairs."""
    intents = sorted({g for g, _ in pairs} | {p for _, p in pairs})
    out = {}
    for i in intents:
        tp = sum(1 for g, p in pairs if g == i and p == i)
        fp = sum(1 for g, p in pairs if g != i and p == i)
        fn = sum(1 for g, p in pairs if g == i and p != i)
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        out[i] = {"precision": round(prec, 3), "recall": round(rec, 3), "f1": round(f1, 3),
                  "support": tp + fn}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="test", choices=("test", "validation", "train", "all", "holdout"))
    ap.add_argument("--errors", type=int, default=0)
    args = ap.parse_args(argv)
    run(args.split, args.errors)


if __name__ == "__main__":
    main()
