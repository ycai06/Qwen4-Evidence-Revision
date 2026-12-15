"""Classify citation and verdict errors in archived direct authority responses.

Counts are per response. Categories can overlap. Exposure means the same packet
contains a record or rule that would incur the specified error if cited for one
of the capabilities.
"""

import argparse
import json
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

from authority import assess
from authority_audit import prepare_history, without_text
from authority_report import read_archive
from benchmark import ROOT, decision, parse
from conditions import dependencies

COHORTS = ("audit", "transfer")
LAYOUTS = ("forward", "reverse", "rotated", "fresh")
DIRECT = ("base", "checklist", "adapter")
CATEGORIES = (
    "wrong_scope",
    "after_effective_cutoff",
    "wrong_field",
    "unranked_forecast",
    "unranked_issuer",
    "withdrawn",
    "older_same_rank",
    "lower_rank",
    "wrong_rule",
    "unknown_id",
    "duplicate_citation",
    "missing_full_provenance",
)


def record_errors(identifier, record, fields, ledger, records, trace):
    errors = set()
    if record["scope"] != ledger["scope"]:
        errors.add("wrong_scope")
    if record["revision"] > ledger["as_of"]:
        errors.add("after_effective_cutoff")
    facts = record["facts"]
    if not fields & (facts.keys() | record.get("withdraws", {}).keys()):
        errors.add("wrong_field")
    # Rank and withdrawal describe a candidate that otherwise applies here.
    if errors & {"wrong_scope", "after_effective_cutoff"}:
        return errors
    for field in fields & facts.keys():
        ranks = ledger["ranks"][field]
        rank = ranks.get(record["issuer"])
        if rank is None:
            errors.add(
                "unranked_forecast"
                if record["issuer"] == "forecast"
                else "unranked_issuer"
            )
        elif identifier in trace[field]["withdrawn"]:
            errors.add("withdrawn")
        elif trace[field]["selected"]:
            winner = records[trace[field]["selected"][0]]
            winning_rank = ranks[winner["issuer"]]
            if rank < winning_rank:
                errors.add("lower_rank")
            elif rank == winning_rank and record["revision"] < winner["revision"]:
                errors.add("older_same_rank")
    return errors


def audit_row(row, case):
    ledger = case["ledger"]
    records = {r["id"]: without_text(r, r["facts"]) for r in case["records"]}
    valid_ids = set(case["evidence_ids"])
    expected, trace = assess(
        dict(
            rules=case["rules"], authority=ledger | {"records": list(records.values())}
        ),
        valid_ids,
    )
    if expected != row["expected"]:
        raise ValueError(
            f"Authority reference mismatch for {case['id']}/{case['layout']}"
        )
    model = parse(row["raw"]) or {}
    found, offered = defaultdict(list), set()
    valid_citation_arrays = True
    for side, rule in case["rules"].items():
        key = f"{side}_sources"
        canonical = set(expected[key])
        fields = dependencies(rule["condition"])
        record_offers = {
            identifier: record_errors(
                identifier, record, fields, ledger, records, trace
            )
            for identifier, record in records.items()
            if identifier not in canonical
        }
        offered.update(*record_offers.values())
        if valid_ids - records.keys() - canonical:
            offered.add("wrong_rule")
        cites = model.get(key)
        if not isinstance(cites, list) or any(
            not isinstance(item, str) for item in cites
        ):
            valid_citation_arrays = False
            continue
        for identifier, count in Counter(cites).items():
            if count > 1:
                found["duplicate_citation"].append((side, identifier))
            if identifier in canonical:
                continue
            errors = record_offers.get(
                identifier, {"wrong_rule" if identifier in valid_ids else "unknown_id"}
            )
            if not errors:
                raise ValueError(
                    f"Unclassified citation {identifier} for {case['id']}/{side}"
                )
            for error in sorted(errors):
                found[error].append((side, identifier))
        for identifier in sorted(canonical - set(cites)):
            found["missing_full_provenance"].append((side, identifier))

    valid_labels = all(
        model.get(side) in ("yes", "no", "unknown") for side in case["rules"]
    )
    verdict_ok = model.get("decision") == expected["decision"]
    statuses_ok = row["score"]["both_statuses"]
    metrics = dict(
        valid_citation_arrays=valid_citation_arrays,
        status_pair_error=not statuses_ok,
        verdict_error=not verdict_ok,
        wrong_verdict_with_correct_statuses=not verdict_ok and statuses_ok,
        correct_verdict_with_status_error=verdict_ok and not statuses_ok,
        false_approval=model.get("decision") == "proceed" and not verdict_ok,
        internally_inconsistent_verdict=valid_labels
        and model.get("decision") != decision(model["primary"], model["secondary"]),
        exact_citation_mismatch=not row["score"]["citations"],
        extraneous_citation=bool(
            found.keys() - {"duplicate_citation", "missing_full_provenance"}
        ),
    )
    return dict(offered=offered, found=dict(found), metrics=metrics)


def aggregate(items):
    counts, exposures = Counter(), Counter()
    affected, opportunities = defaultdict(set), defaultdict(set)
    for item in items:
        history = item["cohort"], item["id"]
        counts.update(item["metrics"])
        for category in item["found"]:
            counts[category] += 1
            affected[category].add(history)
        for category in item["offered"]:
            exposures[category] += 1
            opportunities[category].add(history)
    return dict(
        responses=len(items),
        histories=len({(item["cohort"], item["id"]) for item in items}),
        metrics={name: counts[name] for name in sorted(items[0]["metrics"])}
        if items
        else {},
        categories={
            name: dict(
                responses=counts[name],
                histories=len(affected[name]),
                **(
                    dict(
                        exposed_responses=exposures[name],
                        exposed_histories=len(opportunities[name]),
                    )
                    if name
                    not in {
                        "duplicate_citation",
                        "missing_full_provenance",
                        "unknown_id",
                    }
                    else {}
                ),
            )
            for name in CATEGORIES
        },
    )


def report(cohorts, layouts, methods, directory, example_limit):
    items = []
    for cohort in cohorts:
        fixtures = ROOT / "data" / f"authority-{cohort}.json"
        specs = {case["id"]: case for case in json.loads(fixtures.read_bytes())}
        archive = read_archive(directory / f"{cohort}.jsonl", fixtures)
        missing = set(product(specs, layouts, methods)) - archive.keys()
        if missing:
            raise ValueError(f"{cohort} is missing selected trial {min(missing)}")
        for (identifier, layout, method), row in sorted(archive.items()):
            if layout in layouts and method in methods:
                items.append(
                    dict(
                        cohort=cohort,
                        id=identifier,
                        layout=layout,
                        method=method,
                        **audit_row(row, prepare_history(specs[identifier], layout)),
                    )
                )

    examples = defaultdict(list)
    for item in items:
        for category, citations in item["found"].items():
            if len(examples[category]) < example_limit:
                examples[category].append(
                    dict(
                        **{
                            key: item[key]
                            for key in ("cohort", "id", "layout", "method")
                        },
                        citations=[
                            dict(side=side, id=identifier)
                            for side, identifier in citations
                        ],
                    )
                )
    groups = {"all": items}
    groups.update(
        {
            method: [item for item in items if item["method"] == method]
            for method in methods
        }
    )
    for cohort in cohorts:
        subset = [item for item in items if item["cohort"] == cohort]
        groups[cohort] = subset
        for method in methods:
            groups[f"{cohort}/{method}"] = [
                item for item in subset if item["method"] == method
            ]
    return dict(
        layouts=list(layouts),
        groups={key: aggregate(group) for key, group in groups.items()},
        examples=dict(examples),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohorts", nargs="+", choices=COHORTS, default=COHORTS)
    parser.add_argument("--layouts", nargs="+", choices=LAYOUTS, default=LAYOUTS[:3])
    parser.add_argument("--methods", nargs="+", choices=DIRECT, default=DIRECT)
    parser.add_argument("--directory", type=Path, default=ROOT / "runs" / "followup")
    parser.add_argument("--examples", type=int, default=2)
    args = parser.parse_args()
    if args.examples < 0:
        parser.error("The example limit must be nonnegative")
    result = report(
        tuple(dict.fromkeys(args.cohorts)),
        tuple(dict.fromkeys(args.layouts)),
        tuple(dict.fromkeys(args.methods)),
        args.directory,
        args.examples,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
