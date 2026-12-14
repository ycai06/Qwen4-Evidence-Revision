"""Run the predefined local matrix with a wall-clock deadline and resumable JSONL results."""

import argparse
import itertools
import json
import random
import subprocess
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

from analyze import summarize
from benchmark import (
    FAMILIES,
    ROOT,
    SYSTEM,
    availability,
    cases,
    evaluate,
    gold,
    release_card,
    rows,
    version,
)
from ledger import ledger_cases

ENDPOINT = "http://127.0.0.1:18214"
# Cover a small matched set at each length and position before expanding sample size.
PHASES = (
    ("short", 0, ("stock", "checklist"), ("off",), 2),
    ("middle", 24, ("stock", "checklist"), ("off",), 2),
    ("middle", 112, ("stock", "checklist"), ("off",), 2),
    ("early", 112, ("stock", "checklist"), ("off",), 2),
    ("late", 112, ("stock", "checklist"), ("off",), 2),
    ("middle", 0, ("stock", "checklist", "fresh"), ("off",), 4),
    ("short", 0, ("stock", "checklist", "fresh"), ("off", "low"), 24),
    ("middle", 0, ("stock", "checklist", "fresh"), ("off", "low"), 24),
    ("early", 24, ("stock", "checklist", "fresh"), ("off", "low"), 24),
    ("middle", 24, ("stock", "checklist", "fresh"), ("off", "low"), 24),
    ("late", 24, ("stock", "checklist", "fresh"), ("off", "low"), 24),
    ("early", 112, ("stock", "checklist", "fresh"), ("off", "low"), 24),
    ("middle", 112, ("stock", "checklist", "fresh"), ("off", "low"), 24),
    ("late", 112, ("stock", "checklist", "fresh"), ("off", "low"), 24),
    ("short", 0, ("stock", "checklist", "fresh"), ("high",), 24),
    ("middle", 24, ("stock", "checklist", "fresh"), ("high",), 24),
    ("early", 218, ("stock", "checklist", "fresh"), ("off", "low"), 24),
    ("middle", 218, ("stock", "checklist", "fresh"), ("off", "low", "high"), 24),
    ("late", 218, ("stock", "checklist", "fresh"), ("off", "low"), 24),
    ("early", 112, ("stock", "checklist", "fresh"), ("high",), 24),
    ("middle", 112, ("stock", "checklist", "fresh"), ("high",), 24),
    ("late", 112, ("stock", "checklist", "fresh"), ("high",), 24),
)


def healthy():
    try:
        with urlopen(ENDPOINT + "/health", timeout=3) as r:
            return json.load(r)["status"] == "ok"
    except (HTTPError, URLError, TimeoutError):
        return False


def connect(start_server, deadline):
    if healthy():
        return None
    server = subprocess.Popen(["bash", str(start_server)]) if start_server else None
    for _ in range(60):
        if time.time() >= deadline or (server and server.poll() is not None):
            break
        if healthy():
            return server
        time.sleep(2)
    if server and server.poll() is None:
        server.terminate()
    raise RuntimeError("Local llama-server did not become ready")


def grouped(rng, layouts, padding, limit):
    short = [c for c in cases() if c["split"] != "train"]
    dataset = (
        short
        if layouts == "short"
        else ledger_cases(
            short,
            FAMILIES,
            version,
            availability,
            release_card,
            gold,
            SYSTEM,
            layout=layouts,
            padding=padding,
        )
    )
    families = defaultdict(lambda: defaultdict(list))
    for case in dataset:
        families[case["family"]][case["parent"]].append(case)
    groups = []
    for family in sorted(families):
        choices = list(families[family].values())
        random.Random(f"evidence-revision-v1/{family}").shuffle(choices)
        groups.extend(choices[:limit])
    rng.shuffle(groups)
    return groups


def write_status(out, phase, state, n, errors, deadline):
    report = dict(
        state=state,
        phase=phase,
        completed=n,
        errors=errors,
        updated_at=datetime.now(timezone.utc).isoformat(),
        deadline=datetime.fromtimestamp(deadline, timezone.utc).isoformat(),
    )
    target = out / "status.json"
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(report, indent=2) + "\n")
    tmp.replace(target)


def snapshot(out, results):
    target = out / "summary.json"
    tmp = target.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(summarize({"local-sweep": rows(results)}), indent=2) + "\n"
    )
    tmp.replace(target)


def run(out, deadline, start_server):
    out.mkdir(parents=True, exist_ok=True)
    results = out / "predictions.jsonl"
    complete = {(r["id"], r["mode"], r["effort"]) for r in rows(results)}
    errors, phase = 0, 0
    own_server = None
    try:
        own_server = connect(start_server, deadline)
        for phase, (layout, padding, modes, efforts, limit) in enumerate(PHASES, 1):
            rng = random.Random(48891 + phase)
            write_status(out, phase, "running", len(complete), errors, deadline)
            for siblings in grouped(rng, layout, padding, limit):
                jobs = list(itertools.product(siblings, modes, efforts))
                rng.shuffle(jobs)
                for case, mode, effort in jobs:
                    remaining = deadline - time.time()
                    key = case["id"], mode, effort
                    if remaining <= 0:
                        write_status(
                            out, phase, "deadline", len(complete), errors, deadline
                        )
                        return
                    if key in complete:
                        continue
                    try:
                        row = evaluate(
                            case, mode, ENDPOINT, effort, min(360, remaining)
                        )
                        with results.open("a") as f:
                            f.write(json.dumps(row) + "\n")
                        complete.add(key)
                    except (
                        HTTPError,
                        URLError,
                        TimeoutError,
                        ValueError,
                        KeyError,
                    ) as exc:
                        errors += 1
                        with (out / "errors.jsonl").open("a") as f:
                            f.write(json.dumps(dict(id=key, error=str(exc))) + "\n")
                        if time.time() < deadline and not healthy():
                            own_server = connect(start_server, deadline)
                write_status(out, phase, "running", len(complete), errors, deadline)
                if len(complete) and len(complete) % 24 == 0:
                    snapshot(out, results)
            snapshot(out, results)
        write_status(out, phase, "complete", len(complete), errors, deadline)
    except Exception:
        write_status(out, phase, "failed", len(complete), errors, deadline)
        raise
    finally:
        snapshot(out, results)
        if own_server and own_server.poll() is None:
            own_server.terminate()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--deadline", type=float, required=True)
    parser.add_argument("--start-server", type=Path, default=ROOT / "serve-local.sh")
    parser.add_argument(
        "--reuse-only",
        action="store_true",
        help="Fail if the existing model server becomes unavailable",
    )
    args = parser.parse_args()
    run(args.out, args.deadline, None if args.reuse_only else args.start_server)
