"""Compare prompt size and model processing time with cache reuse disabled."""

import argparse
import json
import random
import time
from pathlib import Path

from benchmark import (
    FAMILIES,
    SYSTEM,
    availability,
    cases,
    evaluate,
    gold,
    release_card,
    rows,
    version,
)
from decision_program import derive
from ledger import ledger_cases
from shortlist import evaluate_inventory


def sample():
    short = list(cases())
    for padding in (24, 112):
        candidates = list(
            ledger_cases(
                short,
                FAMILIES,
                version,
                availability,
                release_card,
                gold,
                SYSTEM,
                layout="middle",
                padding=padding,
            )
        )
        for family in ("go", "rust"):
            for change in ("flip", "stable", "unknown"):
                group = sorted(
                    [
                        case
                        for case in candidates
                        if case["family"] == family and case["change"] == change
                    ],
                    key=lambda case: case["parent"],
                )
                # These parents come after the first 12 used by the program experiment.
                yield group[14]


def run(args):
    done = {(r["id"], r["mode"]) for r in rows(args.out)}
    rng = random.Random(7721)
    packets = list(sample())
    rng.shuffle(packets)
    for case in packets:
        order = ["baseline", "program"]
        rng.shuffle(order)
        for arm in order:
            if (case["id"], arm) in done:
                continue
            remaining = min(500, args.deadline - time.time())
            if remaining <= 0:
                return
            if arm == "baseline":
                row = evaluate(
                    case,
                    "checklist-schema",
                    args.endpoint,
                    "off",
                    remaining,
                    cache_prompt=False,
                )
            else:
                raw = evaluate_inventory(
                    case, args.endpoint, remaining, cache_prompt=False
                )
                row = next(derive([raw]), raw)
                row["server_timings"] = row["usage"].get("server_timings")
            row["mode"] = arm
            row["cache_prompt"] = False
            with args.out.open("a") as f:
                f.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--endpoint", default="http://127.0.0.1:18214")
    parser.add_argument("--deadline", required=True, type=float)
    run(parser.parse_args())
