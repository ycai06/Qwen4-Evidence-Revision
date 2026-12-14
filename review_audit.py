"""Measure the review program's acceptance and evidence-checked coverage."""

import argparse
import json
import random
import time
from pathlib import Path
from urllib.error import HTTPError, URLError

from audit import examples
from benchmark import rows, score
from review import run


def measure(path, endpoint, deadline):
    seen = {(row["id"], row["mode"]) for row in rows(path)}
    jobs = [(case, mode) for case in examples() for mode in ("full", "auto")]
    random.Random(407).shuffle(jobs)
    for case, mode in jobs:
        if time.time() >= deadline:
            return
        if (case["id"], mode) in seen:
            continue
        system, initial, prior, update = case["messages"]
        del system
        spec = dict(
            initial=initial["content"],
            update=update["content"],
            previous_assessment=json.loads(prior["content"]),
        )
        started = time.monotonic()
        try:
            answer = run(spec, endpoint, mode)
            record = dict(
                accepted=True,
                answer=answer,
                score=score(json.dumps(answer["assessment"]), case["answer"]),
            )
        except ValueError as exc:
            record = dict(
                accepted=False, reason=str(exc), score=score(None, case["answer"])
            )
        except (HTTPError, URLError, TimeoutError) as exc:
            record = dict(
                accepted=False, error=str(exc), score=score(None, case["answer"])
            )
        record.update(
            id=case["id"], mode=mode, seconds=round(time.monotonic() - started, 3)
        )
        with path.open("a") as f:
            f.write(json.dumps(record) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--endpoint", default="http://127.0.0.1:18214")
    parser.add_argument("--deadline", type=float, required=True)
    args = parser.parse_args()
    measure(args.out, args.endpoint, args.deadline)
