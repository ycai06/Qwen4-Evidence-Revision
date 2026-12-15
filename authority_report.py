"""Recompute authority-audit scores and paired uncertainty from archived responses."""

import argparse
import hashlib
import itertools
import json
import random
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from authority_audit import (
    EXPLORATORY_METHODS,
    FIXTURES,
    METHODS,
    prepare_history,
    score_response,
)
from benchmark import decision, parse, rows


def read_archive(path, fixtures, prepare=prepare_history):
    content = fixtures.read_bytes()
    digest = hashlib.sha256(content).hexdigest()
    cases = {item["id"]: item for item in json.loads(content)}
    result = {}
    for row in rows(path):
        key = (row["id"], row["layout"], row["method"])
        if key in result or row.get("fixture_sha256") != digest:
            raise ValueError(f"Duplicate row or fixture mismatch for {key} in {path}")
        if key[2] in {"gated-described", "gated-anchored"}:
            aliases = FIXTURES.with_name(
                "authority-field-descriptions.json"
            ).read_bytes()
            if (
                row.get("field_descriptions_sha256")
                != hashlib.sha256(aliases).hexdigest()
            ):
                raise ValueError(f"Field descriptions changed for {key} in {path}")
        if key[2] == "gated-anchored":
            aliases = FIXTURES.with_name("authority-field-aliases.json").read_bytes()
            if row.get("field_aliases_sha256") != hashlib.sha256(aliases).hexdigest():
                raise ValueError(f"Field aliases changed for {key} in {path}")
        case = prepare(cases[key[0]], key[1])
        if case["expected"] != row["expected"] or case["mechanism"] != row["mechanism"]:
            raise ValueError(f"Unexpected reference assessment for {key} in {path}")
        if score_response(row["raw"], case) != row["score"]:
            raise ValueError(
                f"Archived score disagrees with the raw response for {key}"
            )
        raw = parse(row["raw"])
        diagnosed = Counter()
        if raw is not None:
            labels = (raw.get("primary"), raw.get("secondary"))
            if all(label in ("yes", "no", "unknown") for label in labels):
                diagnosed["well_formed_status_pairs"] += 1
                diagnosed["inconsistent_verdicts"] += decision(*labels) != raw.get(
                    "decision"
                )
            for side in ("primary", "secondary"):
                before = case["previous"][side]
                after = case["expected"][side]
                if before != after:
                    diagnosed["changed_components"] += 1
                    diagnosed["stale_component_labels"] += (
                        raw[side] == before if side in raw else 0
                    )
                else:
                    diagnosed["unchanged_components"] += 1
                    diagnosed["collateral_component_errors"] += raw.get(side) != after
        extracted_spans = row.get("extracted_spans", {})
        observed = {record["id"]: record["facts"] for record in case["records"]}
        for identifier, fields in extracted_spans.items():
            for field, span in fields.items():
                diagnosed["governing_values"] += 1
                if span is None:
                    diagnosed["value_abstentions"] += 1
                else:
                    diagnosed["correct_extracted_values"] += (
                        span["value"] == observed[identifier][field]
                    )
        result[key] = dict(row, diagnosed=diagnosed)
    return result


def counts(records):
    total = len(records)
    diagnosed = Counter()
    for row in records:
        diagnosed.update(row["diagnosed"])
    return dict(
        diagnostics=diagnosed,
        total=total,
        finish_reasons=Counter(str(row["finish"]) for row in records),
        exact=sum(row["score"]["exact"] for row in records),
        both_statuses=sum(row["score"]["both_statuses"] for row in records),
        primary=sum(row["score"]["primary"] for row in records),
        secondary=sum(row["score"]["secondary"] for row in records),
        decision=sum(row["score"]["decision"] for row in records),
        citations=sum(row["score"]["citations"] for row in records),
        valid_json=sum(row["score"]["json"] for row in records),
        false_approvals=sum(
            row["expected"]["decision"] != "proceed"
            and (parse(row["raw"]) or {}).get("decision") == "proceed"
            for row in records
        ),
        unnecessary_evidence_requests=sum(
            row["expected"]["decision"] == "proceed"
            and (parse(row["raw"]) or {}).get("decision") == "needs_evidence"
            for row in records
        ),
        invalid=Counter(row["error"] for row in records if "error" in row),
        median_wall_s=statistics.median(row["elapsed_s"] for row in records)
        if records
        else None,
        median_prompt_tokens=median_usage(records, "prompt_tokens"),
        median_completion_tokens=median_usage(records, "completion_tokens"),
        median_server_ms=median_processing(records),
    )


def median_usage(records, key):
    values = [row["usage"][key] for row in records if key in row["usage"]]
    return statistics.median(values) if values else None


def median_processing(records):
    measured = [
        t["prompt_ms"] + t["predicted_ms"]
        for row in records
        if (t := row["usage"].get("server_timings"))
        and "prompt_ms" in t
        and "predicted_ms" in t
    ]
    return statistics.median(measured) if measured else None


def bootstrap(values, resamples=10000, seed=7685):
    if not values:
        return None
    rng = random.Random(seed)
    n = len(values)
    draws = sorted(statistics.mean(rng.choices(values, k=n)) for _ in range(resamples))
    return dict(
        estimate=statistics.mean(values),
        low=draws[int((len(draws) - 1) * 0.025)],
        high=draws[int((len(draws) - 1) * 0.975)],
        histories=n,
    )


def compare(index, baseline, intervention, layouts, metric="exact"):
    matches = defaultdict(list)
    flips = Counter()
    for (history, layout, method), row in sorted(index.items()):
        if method != baseline or layout not in layouts:
            continue
        other = index.get((history, layout, intervention))
        if other is not None:
            matches[history].append(
                int(other["score"][metric]) - int(row["score"][metric])
            )
    complete = {
        history: values
        for history, values in matches.items()
        if len(values) == len(layouts)
    }
    for values in complete.values():
        for improvement in values:
            flips[str(improvement)] += 1
    return dict(
        metric=metric,
        baseline=baseline,
        intervention=intervention,
        matched_trials=sum(map(len, complete.values())),
        within_history_ic=bootstrap(
            [statistics.mean(group) for group in complete.values()]
        ),
        gains=flips["1"],
        losses=flips["-1"],
        unchanged=flips["0"],
    )


def compare_layout(index, method, first, second, metric="exact"):
    values, flips = [], Counter()
    for (history, layout, row_method), row in sorted(index.items()):
        if row_method != method or layout != first:
            continue
        other = index.get((history, second, method))
        if other is None:
            continue
        difference = int(other["score"][metric]) - int(row["score"][metric])
        flips[str(difference)] += 1
        values.append(difference)
    return dict(
        metric=metric,
        method=method,
        first=first,
        second=second,
        paired_ic=bootstrap(values),
        gains=flips["1"],
        losses=flips["-1"],
        unchanged=flips["0"],
    )


def paired_server_time(index, layouts, baseline, intervention):
    measurements = defaultdict(list)
    for (history, layout, method), first in sorted(index.items()):
        if method != baseline or layout not in layouts:
            continue
        second = index.get((history, layout, intervention))
        if second is None:
            continue
        before = median_processing([first])
        after = median_processing([second])
        if before and after is not None:
            measurements[history].append(1 - after / before)
    complete = [items for items in measurements.values() if len(items) == len(layouts)]
    values = list(itertools.chain.from_iterable(complete))
    return dict(
        baseline=baseline,
        intervention=intervention,
        matched_trials=len(values),
        histories=len(complete),
        median_reduction=statistics.median(values) if values else None,
    )


def summarize(index, layouts):
    per_method = {}
    per_mechanism = {}
    for method in METHODS + EXPLORATORY_METHODS:
        matched = defaultdict(dict)
        for (history, layout, row_method), row in index.items():
            if method == row_method and layout in layouts:
                matched[history][layout] = row
        complete = [group for group in matched.values() if group.keys() >= set(layouts)]
        if not complete:
            continue
        records = list(
            itertools.chain.from_iterable(group.values() for group in complete)
        )
        aggregate = counts(records)
        aggregate["histories"] = len(complete)
        aggregate["stable_exact"] = sum(
            all(r["score"]["exact"] for r in group.values()) for group in complete
        )
        aggregate["stable_answers"] = sum(
            all(parse(r["raw"]) is not None for r in group.values())
            and len(
                {json.dumps(parse(r["raw"]), sort_keys=True) for r in group.values()}
            )
            == 1
            for group in complete
        )
        aggregate["layouts"] = {
            layout: counts([group[layout] for group in complete]) for layout in layouts
        }
        per_method[method] = aggregate
        mechs = sorted({row["mechanism"] for row in records})
        per_mechanism[method] = {
            m: counts([r for r in records if r["mechanism"] == m]) for m in mechs
        }
    comparisons = [
        compare(index, baseline, method, layouts, metric)
        for baseline, method in (
            ("base", "checklist"),
            ("base", "adapter"),
            ("checklist", "adapter"),
            ("checklist", "gated"),
            ("base", "gated"),
            ("adapter", "gated"),
            ("extract", "gated"),
            ("lexical", "gated"),
            ("gated-unique", "gated"),
            ("gated", "gated-described"),
            ("gated-described", "gated-anchored"),
            ("checklist", "checklist-encoded"),
            ("checklist", "checklist-low"),
            ("checklist", "checklist-high"),
            ("checklist-high", "checklist-capped"),
            ("checklist-high", "gated"),
        )
        if baseline in per_method and method in per_method
        for metric in ("exact", "both_statuses")
    ]
    differences = [
        compare_layout(index, method, layouts[0], other_layout)
        for method in per_method
        for other_layout in layouts[1:]
    ]
    return dict(
        methods=per_method,
        mechanisms=per_mechanism,
        comparisons=comparisons,
        paired_server_time=[
            paired_server_time(index, layouts, method, "gated")
            for method in (
                "base",
                "checklist",
                "adapter",
                "extract",
                "checklist-high",
                "checklist-capped",
            )
            if method in per_method and "gated" in per_method
        ],
        layout_differences=differences,
        rows=len(index),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--fixtures", type=Path, default=FIXTURES)
    parser.add_argument("--additional-archive", type=Path, action="append", default=[])
    parser.add_argument(
        "--layouts", nargs="+", default=["forward", "reverse", "rotated"]
    )
    parser.add_argument("--exclude-case", action="append", default=[])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    index = read_archive(args.archive, args.fixtures)
    for archive in args.additional_archive:
        extra = read_archive(archive, args.fixtures)
        if index.keys() & extra.keys():
            parser.error("An additional archive contains trials already in the report")
        index.update(extra)
    if set(args.exclude_case) - {key[0] for key in index}:
        parser.error("Unknown excluded case ID")
    index = {key: row for key, row in index.items() if key[0] not in args.exclude_case}
    result = summarize(index, args.layouts)
    if args.exclude_case:
        result["excluded_cases"] = sorted(set(args.exclude_case))
    rendered = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output is None:
        print(rendered, end="")
    else:
        args.output.write_text(rendered)


if __name__ == "__main__":
    main()
