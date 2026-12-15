"""Re-score archived decisions with sufficient provenance for determinate statuses."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from authority import assess
from authority_audit import FIXTURES, prepare_history, without_text
from authority_report import read_archive
from benchmark import parse
from conditions import dependencies, infer

MAIN_LAYOUTS = ("forward", "reverse", "rotated")


def reference_trace(case):
    records = [without_text(record, record["facts"]) for record in case["records"]]
    policy = {
        "rules": case["rules"],
        "authority": case["ledger"] | {"records": records},
    }
    expected, trace = assess(policy, case["evidence_ids"])
    if expected != case["expected"]:
        raise ValueError(f"Complete proof and fixture disagree for {case['id']}")
    return trace


def supports_cited_status(side, citations, case, trace):
    expected = case["expected"]
    full = set(expected[f"{side}_sources"])
    if not isinstance(citations, list) or not all(
        isinstance(source, str) for source in citations
    ):
        return False
    cited = set(citations)
    if len(cited) != len(citations) or not cited <= full:
        return False
    status = expected[side]
    if status == "unknown":
        # Omitted evidence can never create credit for an unresolved capability.
        return cited == full
    rule = case["rules"][side]
    if not set(rule["sources"]) <= cited:
        return False

    # A field stays unknown unless all of its governing observations and
    # withdrawals are cited, including every tied observation.
    facts = {}
    for field in dependencies(rule["condition"]):
        proof = trace[field]
        if set(proof["sources"]) <= cited:
            facts[field] = {"values": proof["values"], "sources": proof["sources"]}
        else:
            facts[field] = {"values": [None], "sources": []}
    observed, _ = infer(rule, facts, case["evidence_ids"], allow_missing_sources=True)
    return observed == status


def score(raw, case, trace):
    """Require the correct statuses and verdict, then check each proof."""
    actual = parse(raw)
    expected = case["expected"]
    if (
        not actual
        or actual.keys() != expected.keys()
        or any(
            actual[key] != expected[key] for key in ("primary", "secondary", "decision")
        )
    ):
        return False
    return all(
        supports_cited_status(side, actual[f"{side}_sources"], case, trace)
        for side in ("primary", "secondary")
    )


def summarize(index, fixtures, layouts):
    specs = {case["id"]: case for case in json.loads(fixtures.read_text())}
    cases = {}
    traces = {}
    methods = defaultdict(
        lambda: {"total": 0, "strict": 0, "sufficient": 0, "gains": []}
    )
    for (identifier, layout, method), row in sorted(index.items()):
        if layout not in layouts:
            continue
        key = (identifier, layout)
        if key not in cases:
            cases[key] = prepare_history(specs[identifier], layout)
            traces[key] = reference_trace(cases[key])
        sufficient = score(row["raw"], cases[key], traces[key])
        strict = row["score"]["exact"]
        if strict and not sufficient:
            raise ValueError(f"Sufficient scoring rejected an exact response for {key}")
        counts = methods[method]
        counts["total"] += 1
        counts["strict"] += strict
        counts["sufficient"] += sufficient
        if sufficient and not strict:
            counts["gains"].append({"id": identifier, "layout": layout})
    return {"layouts": list(layouts), "methods": dict(methods)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--fixtures", type=Path, default=FIXTURES)
    parser.add_argument("--additional-archive", type=Path, action="append", default=[])
    parser.add_argument("--layouts", nargs="+", default=MAIN_LAYOUTS)
    args = parser.parse_args()
    index = read_archive(args.archive, args.fixtures)
    for path in args.additional_archive:
        extra = read_archive(path, args.fixtures)
        if index.keys() & extra.keys():
            parser.error("An additional archive contains trials already in the report")
        index.update(extra)
    print(
        json.dumps(
            summarize(index, args.fixtures, args.layouts), indent=2, sort_keys=True
        )
    )


if __name__ == "__main__":
    main()
