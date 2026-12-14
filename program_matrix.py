"""Run matched program baselines until the research window closes."""

import argparse
import json
import random
import time
from pathlib import Path
from urllib.error import HTTPError, URLError

from benchmark import evaluate, rows
from report import report
from shortlist import evaluate as shortlist_evaluate
from shortlist import evaluate_inventory, suite_cases

MODES = (
    "stock",
    "checklist",
    "schema",
    "checklist-schema",
    "shortlist",
    "shortlist-constrained",
    "resolved-inventory",
)
LEGACY = (
    "shortlist",
    "shortlist-baselines",
    "shortlist-schema",
    "shortlist-constrained",
    "resolved-inventory",
)


def snapshot(directory):
    temp = directory / "program-report.tmp"
    temp.write_text(report(directory))
    temp.replace(directory / "program-report.md")


def run(directory, deadline, clean):
    endpoint = "http://127.0.0.1:18214"
    path = directory / ("program-clean.jsonl" if clean else "program-day.jsonl")
    sources = (path.stem,) if clean else (*LEGACY, "program-day")
    done = {
        (r["id"], r["mode"])
        for name in sources
        for r in rows(directory / (name + ".jsonl"))
    }
    rng = random.Random(902)
    sequence = [
        (24, 6, MODES),
        (112, 4, ("checklist-schema", "shortlist-constrained", "resolved-inventory")),
        (24, 12, MODES),
    ]
    if clean:
        comparable = ("checklist-schema", "shortlist-constrained", "resolved-inventory")
        sequence = [(24, 6, comparable), (112, 4, comparable), (24, 12, comparable)]
    progress = 0
    try:
        for padding, limit, modes in sequence:
            dataset = suite_cases(padding, limit)
            rng.shuffle(dataset)
            for case in dataset:
                order = list(modes)
                rng.shuffle(order)
                for mode in order:
                    remaining = deadline - time.time()
                    if remaining <= 0:
                        return
                    key = case["id"], mode
                    if key in done:
                        continue
                    timeout = min(300, remaining)
                    try:
                        if mode == "resolved-inventory":
                            result = evaluate_inventory(case, endpoint, timeout=timeout)
                        elif mode.startswith("shortlist"):
                            result = shortlist_evaluate(
                                case,
                                endpoint,
                                constrained=mode == "shortlist-constrained",
                                timeout=timeout,
                            )
                        else:
                            result = evaluate(case, mode, endpoint, "off", timeout)
                    except (
                        HTTPError,
                        URLError,
                        TimeoutError,
                        ValueError,
                        KeyError,
                    ) as exc:
                        with (directory / "program-errors.jsonl").open("a") as f:
                            f.write(json.dumps(dict(id=key, error=str(exc))) + "\n")
                        continue
                    with path.open("a") as f:
                        f.write(json.dumps(result) + "\n")
                    done.add(key)
                    progress += 1
                    if progress % 8 == 0:
                        snapshot(directory)
    finally:
        snapshot(directory)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--deadline", type=float, required=True)
    parser.add_argument("--clean", action="store_true")
    args = parser.parse_args()
    run(args.directory, args.deadline, args.clean)
