"""Compose the deployment decision from validated capability statuses."""

import argparse
import json
from pathlib import Path

from benchmark import RESPONSE_PROPERTIES, decision, parse, rows, score


def compose(raw, inventory_ids):
    answer = parse(raw)
    if (
        answer is None
        or set(answer) != RESPONSE_PROPERTIES.keys()
        or len(inventory_ids) != 2
    ):
        return None
    for status, field, evidence in zip(
        ("primary", "secondary"),
        ("primary_sources", "secondary_sources"),
        inventory_ids,
    ):
        if answer[status] not in ("yes", "no", "unknown"):
            return None
        cited = answer[field]
        if not isinstance(cited, list) or not all(
            isinstance(item, str) for item in cited
        ):
            return None
        if len(set(cited)) != 2 or evidence not in cited:
            return None
    answer["decision"] = decision(answer["primary"], answer["secondary"])
    return json.dumps(answer, separators=(",", ":"))


def derive(predictions):
    for row in predictions:
        if row["mode"] != "resolved-inventory" or not row.get("selection_valid"):
            continue
        normalized = compose(row["raw"], row.get("selected_inventory", []))
        # Abstain from composing on invalid structure or governing inventory IDs.
        yield dict(
            row,
            mode="resolved-composed",
            before_composition=row["raw"],
            raw=normalized,
            score=score(normalized, row["expected"]),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("inputs", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    observed = {}
    for p in args.inputs:
        for row in derive(rows(p)):
            observed[row["id"]] = row
    tmp = args.output.with_suffix(".tmp")
    tmp.write_text("".join(json.dumps(row) + "\n" for row in observed.values()))
    tmp.replace(args.output)
