"""Measure the effect of replaying the previous assistant answer."""

import argparse
import json
import random
import time
from pathlib import Path

from analyze import cluster_interval
from benchmark import evaluate, rows
from shortlist import suite_cases


def without_old_conclusion(case):
    messages = [dict(message) for message in case["messages"]]
    if len(messages) != 4 or messages[2]["role"] != "assistant":
        raise ValueError("The replay requires the controlled four-message history")
    messages[2]["content"] = "I have recorded the plan and the initial evidence."
    return dict(case, messages=messages)


def run(path, deadline, endpoint):
    candidates = [c for c in suite_cases(24, 4) if c["split"] in ("test", "audit")]
    rng = random.Random(2920)
    rng.shuffle(candidates)
    completed = {(row["id"], row["mode"]) for row in rows(path)}
    for case in candidates:
        arms = [("replayed", case), ("neutral", without_old_conclusion(case))]
        rng.shuffle(arms)
        for mode, current in arms:
            if (case["id"], mode) in completed:
                continue
            if time.time() >= deadline:
                return
            row = evaluate(
                current,
                "checklist-schema",
                endpoint,
                "off",
                min(300, deadline - time.time()),
            )
            row["mode"] = mode
            with path.open("a") as f:
                f.write(json.dumps(row) + "\n")


def summarize(path):
    recorded = rows(path)
    report = {}
    for change in ("flip", "stable", "unknown"):
        with_prior = {
            r["id"]: r
            for r in recorded
            if r["change"] == change and r["mode"] == "replayed"
        }
        pairs = [
            (with_prior[r["id"]], r)
            for r in recorded
            if r["mode"] == "neutral" and r["id"] in with_prior
        ]
        report[change] = {
            metric: cluster_interval(pairs, metric, 1000)
            for metric in ("primary", "decision", "supported")
        }
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--deadline", type=float)
    parser.add_argument("--endpoint", default="http://127.0.0.1:18214")
    args = parser.parse_args()
    if args.deadline:
        try:
            run(args.out, args.deadline, args.endpoint)
        finally:
            report = args.out.with_suffix(".summary.json")
            report.write_text(json.dumps(summarize(args.out), indent=2) + "\n")
    else:
        print(json.dumps(summarize(args.out), indent=2))
