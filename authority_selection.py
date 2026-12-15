"""Isolate whether Qwen can select governing record IDs without calculating a verdict."""

import argparse
import hashlib
import json
import random
import time
from collections import Counter
from pathlib import Path

from authority import assess
from authority_audit import prepare_history, without_text
from benchmark import rows
from shortlist import complete

SYSTEM = """Choose which inventory records govern each field. The user supplies the
scope, cutoff, issuer rankings, and tagged record envelopes. Ignore nonbinding,
out-of-scope, and future observations. Apply field-specific withdrawals. Use
issuer rank first and effective revision second. Return every tied governing
observation for that field. Use an empty array for a field with no remaining
observation. Return only JSON mapping each listed field to the record IDs."""

LAYOUTS = ("forward", "reverse", "rotated")


def select(case, endpoint):
    fields = sorted(case["ledger"]["ranks"])
    records = case["records"]
    inventory_ids = sorted({r["id"] for r in records})
    properties = {
        field: dict(type="array", items=dict(type="string", enum=inventory_ids))
        for field in fields
    }
    schema = dict(
        type="object",
        properties=properties,
        required=fields,
        additionalProperties=False,
    )
    messages = [dict(entry) for entry in case["messages"]]
    messages[0]["content"] = SYSTEM
    messages[-1]["content"] = messages[-1]["content"].rsplit("\n", 1)[0]
    messages[-1]["content"] += (
        "\nReturn the governing observation IDs for these fields: " + ", ".join(fields)
    )
    ledger = case["ledger"] | {
        "records": [without_text(r, r["facts"]) for r in records]
    }
    _, trace = assess(dict(rules=case["rules"], authority=ledger), case["evidence_ids"])
    expected = {field: item["selected"] for field, item in trace.items()}
    start = time.perf_counter()
    raw, usage, finish = complete(
        endpoint, messages, budget=384, schema=schema, cache_prompt=False
    )
    elapsed = round(time.perf_counter() - start, 6)
    metrics = score(raw, expected)
    return dict(
        id=case["id"],
        layout=case["layout"],
        expected=expected,
        raw=raw,
        usage=usage,
        finish=finish,
        elapsed_s=elapsed,
        **metrics,
    )


def score(raw, expected):
    try:
        parsed = json.loads(raw)
    except (TypeError, ValueError):
        parsed = None
    if not isinstance(parsed, dict):
        parsed = {}
    fields_correct = {
        field: isinstance(found := parsed.get(field), list)
        and all(isinstance(value, str) for value in found)
        and sorted(found) == sources
        for field, sources in expected.items()
    }
    return dict(fields_correct=fields_correct, exact=all(fields_correct.values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--fixtures", type=Path, required=True)
    parser.add_argument("--endpoint", default="http://127.0.0.1:18214")
    parser.add_argument("--layouts", nargs="+", choices=LAYOUTS, default=["forward"])
    args = parser.parse_args()
    source = args.fixtures.read_bytes()
    sha = hashlib.sha256(source).hexdigest()
    archived = list(rows(args.output))
    if any(row["fixture_sha256"] != sha for row in archived):
        parser.error("Existing rows use another fixture snapshot")
    done = {(row["id"], row["layout"]) for row in archived}
    jobs = [
        (case, layout)
        for case in json.loads(source)
        for layout in args.layouts
        if (case["id"], layout) not in done
    ]
    random.Random(425).shuffle(jobs)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("a") as stream:
        for spec, layout in jobs:
            result = select(prepare_history(spec, layout), args.endpoint)
            stream.write(json.dumps(dict(result, fixture_sha256=sha)) + "\n")
            stream.flush()
    outcomes = Counter()
    for row in rows(args.output):
        result = score(row["raw"], row["expected"])
        if any(row[key] != value for key, value in result.items()):
            raise ValueError("Archived selection score is inconsistent")
        outcomes["cases"] += 1
        outcomes["exact"] += result["exact"]
        outcomes["fields"] += len(result["fields_correct"])
        outcomes["correct_fields"] += sum(result["fields_correct"].values())
    print(json.dumps(outcomes, sort_keys=True))


if __name__ == "__main__":
    main()
