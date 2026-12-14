"""Compare verified Qwen4 attention adapters on the same local quantized base."""

import argparse
import json
import random
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

from audit import examples as audit_examples
from benchmark import evaluate, rows
from multi_update import sample_balanced


def adapters(endpoint):
    with urlopen(endpoint.rstrip("/") + "/lora-adapters", timeout=20) as response:
        loaded = json.load(response)
    found = {Path(item["path"]).stem: item["id"] for item in loaded}
    if not found or len(found) != len(loaded):
        raise RuntimeError("Expected distinct study LoRA files on the local server")
    return found


def run(args):
    names = adapters(args.endpoint)
    controls = [("quantized-stock", [])]
    controls.extend(
        (name, [{"id": adapter_id, "scale": 1.0}])
        for name, adapter_id in sorted(names.items())
    )
    records = sample_balanced(("go", "rust"), 2, 829) + list(audit_examples())
    complete = {(row["id"], row["mode"]) for row in rows(args.out)}
    rng = random.Random(1381)
    rng.shuffle(records)
    for case in records:
        pairs = controls[:]
        rng.shuffle(pairs)
        for name, lora in pairs:
            remaining = min(300, args.deadline - time.time())
            if remaining <= 0:
                return
            if (case["id"], name) in complete:
                continue
            try:
                row = evaluate(
                    case, "stock", args.endpoint, "off", remaining, lora=lora
                )
            except (HTTPError, URLError, TimeoutError) as exc:
                with args.out.with_suffix(".errors.jsonl").open("a") as f:
                    f.write(
                        json.dumps(dict(id=case["id"], mode=name, error=str(exc)))
                        + "\n"
                    )
                continue
            row["mode"] = name
            row["scope"] = case.get("scope")
            with args.out.open("a") as f:
                f.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--endpoint", default="http://127.0.0.1:18214")
    parser.add_argument("--deadline", required=True, type=float)
    run(parser.parse_args())
