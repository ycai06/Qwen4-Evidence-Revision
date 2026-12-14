"""Summarize answer quality and compare matched prompts by scenario."""

import argparse
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

from benchmark import parse, rows, score


def recover_object(raw):
    if not isinstance(raw, str):
        return None
    if parse(raw) is not None:
        return raw
    candidates = re.findall(r"```(?:json)?\s*([^\x60]+)\s*```", raw, flags=re.I)
    accepted = [item for item in candidates if parse(item) is not None]
    if len(accepted) == 1:
        return accepted[0]
    return None


def metrics(row):
    recorded = row["score"]
    recoverable = recover_object(row["raw"])
    content = score(recoverable, row["expected"])
    return dict(
        exact=int(recorded["exact"]),
        strict_json=int(recorded["json"]),
        decision=int(content["decision"]),
        primary=int(content["primary"]),
        secondary=int(content["secondary"]),
        supported=int(
            content["decision"]
            and content["primary"]
            and content["secondary"]
            and content["citations"]
        ),
        abstain_right=int(
            row["expected"]["primary"] == "unknown" and content["primary"]
        ),
    )


def cluster_interval(pairs, metric, trials=2000):
    grouped = defaultdict(list)
    for before, after in pairs:
        grouped[before["parent"]].append(
            metrics(after)[metric] - metrics(before)[metric]
        )
    if not grouped:
        return None
    totals = [(sum(ds), len(ds)) for ds in grouped.values()]
    rng = random.Random(731)
    estimates = []
    for _ in range(trials):
        samples = rng.choices(totals, k=len(totals))
        estimates.append(sum(s[0] for s in samples) / sum(s[1] for s in samples))
    estimates.sort()
    return {
        "items": len(pairs),
        "parents": len(grouped),
        "delta_pp": round(
            100 * sum(x[0] for x in totals) / sum(x[1] for x in totals), 2
        ),
        "ci95_pp": [round(100 * estimates[int(q * trials)], 2) for q in (0.025, 0.975)],
    }


def summarize(named):
    groups = defaultdict(list)
    comparisons = {}
    for name, predictions in named.items():
        for row in predictions:
            for family, scenario in [
                (row["family"], row["change"]),
                (row["family"], "all"),
                ("all", "all"),
            ]:
                groups[
                    (
                        name,
                        row["split"],
                        family,
                        row.get("layout") or "short",
                        row.get("padding") or 0,
                        row["mode"],
                        row["effort"],
                        scenario,
                    )
                ].append(row)
    summaries = []
    for key, group in sorted(groups.items()):
        scores = [metrics(row) for row in group]
        totals = Counter()
        for scored in scores:
            totals.update(scored)
        summaries.append(
            dict(
                zip(
                    (
                        "run",
                        "split",
                        "family",
                        "layout",
                        "padding",
                        "mode",
                        "effort",
                        "change",
                    ),
                    key,
                ),
                n=len(group),
                parent_n=len({row["parent"] for row in group}),
                **dict(totals),
            )
        )
    if "base-stock" in named:
        for alternative in ("base-checklist", "tuned-stock", "tuned-checklist"):
            if alternative not in named:
                continue
            for split in ("dev", "test"):
                base = {
                    row["id"]: row
                    for row in named["base-stock"]
                    if row["split"] == split
                }
                pairs = [
                    (base[row["id"]], row)
                    for row in named[alternative]
                    if row["id"] in base
                ]
                comparisons[f"{alternative}_vs_base_stock_{split}"] = {
                    metric: cluster_interval(pairs, metric)
                    for metric in ("primary", "decision", "supported", "exact")
                }
    if "base-checklist" in named and "tuned-stock" in named:
        for split in ("dev", "test"):
            base = {r["id"]: r for r in named["base-checklist"] if r["split"] == split}
            pairs = [
                (base[r["id"]], r) for r in named["tuned-stock"] if r["id"] in base
            ]
            comparisons[f"tuned_stock_vs_base_checklist_{split}"] = {
                metric: cluster_interval(pairs, metric)
                for metric in ("primary", "decision", "supported", "exact")
            }
    return dict(groups=summaries, comparisons=comparisons)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("inputs", nargs="+", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = summarize({path.stem: rows(path) for path in args.inputs})
    rendered = json.dumps(result, indent=2) + "\n"
    if args.output:
        temp = args.output.with_suffix(".tmp")
        temp.write_text(rendered)
        temp.replace(args.output)
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
