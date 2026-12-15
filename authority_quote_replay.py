"""Measure whether existing quote extractions can be recovered without another model call."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from authority import assess
from authority_audit import FIXTURES, prepare_history, score_response, without_text
from authority_extract import BOUNDARY_LEFT, BOUNDARY_RIGHT, candidates, extractors
from authority_report import compare, read_archive


def true_source_fields(case, records, governing_only):
    if not governing_only:
        return {
            (record["id"], field) for record in records for field in record["facts"]
        }
    placeholders = [without_text(r, dict.fromkeys(r["facts"])) for r in records]
    policy = dict(
        rules=case["rules"], authority=case["ledger"] | {"records": placeholders}
    )
    _, provenance = assess(policy, case["evidence_ids"])
    return {
        (identifier, field)
        for field, proof in provenance.items()
        for identifier in proof["selected"]
    }


def recover(raw, case, *, governing_only):
    records = case["records"]
    required = true_source_fields(case, records, governing_only)
    texts = {record["id"]: record["text"] for record in records}
    kinds = extractors(case["rules"])
    if not isinstance(raw, str):
        raise ValueError("No original extraction to replay")
    payload = json.loads(raw)
    if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
        raise ValueError("Original extraction did not return an item list")
    recovered = {}
    for item in payload["items"]:
        if not isinstance(item, dict):
            raise ValueError("Malformed extraction item")
        identifier, field = item.get("id"), item.get("field")
        if not isinstance(identifier, str) or not isinstance(field, str):
            raise ValueError("Extraction item lacks its identity or field")
        key = (identifier, field)
        if key not in required:
            if governing_only:
                continue
            raise ValueError("Extraction named an undeclared field")
        value, quote = item.get("value"), item.get("quote")
        if (
            key in recovered
            or not isinstance(value, str)
            or not value.strip()
            or not isinstance(quote, str)
            or quote not in texts[identifier]
            or not re.search(BOUNDARY_LEFT + re.escape(value) + BOUNDARY_RIGHT, quote)
        ):
            raise ValueError("Selected observation lacks a literal source quote")
        candidates_found = {
            candidate["value"] for candidate in candidates(value, kinds[field])
        }
        if len(candidates_found) != 1:
            raise ValueError("Selected quote does not resolve to one literal value")
        (recovered[key],) = candidates_found
    if recovered.keys() != required:
        raise ValueError("Extraction omitted a required observation")
    structured = [
        without_text(
            record,
            {field: recovered.get((record["id"], field)) for field in record["facts"]},
        )
        for record in records
    ]
    policy = dict(
        rules=case["rules"], authority=case["ledger"] | {"records": structured}
    )
    return assess(policy, case["evidence_ids"])[0]


def replay(index, fixtures, layouts):
    items = {spec["id"]: spec for spec in json.loads(fixtures.read_text())}
    methods = {"quote-normalized": False, "quote-governing-only": True}
    expanded = dict(index)
    errors = {method: Counter() for method in methods}
    for (history, layout, method), row in index.items():
        if method != "extract" or layout not in layouts:
            continue
        case = prepare_history(items[history], layout)
        for name, governing_only in methods.items():
            recovered = None
            try:
                recovered = recover(
                    row.get("extraction_raw"), case, governing_only=governing_only
                )
            except ValueError as exc:
                errors[name][str(exc)] += 1
            raw = json.dumps(recovered) if recovered is not None else None
            expanded[history, layout, name] = dict(
                row, method=name, raw=raw, score=score_response(raw, case)
            )
    return dict(
        paired=[compare(expanded, "extract", method, layouts) for method in methods],
        errors=errors,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--fixtures", type=Path, default=FIXTURES)
    parser.add_argument(
        "--layouts", nargs="+", default=["forward", "reverse", "rotated"]
    )
    args = parser.parse_args()
    print(
        json.dumps(
            replay(
                read_archive(args.archive, args.fixtures), args.fixtures, args.layouts
            ),
            sort_keys=True,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
