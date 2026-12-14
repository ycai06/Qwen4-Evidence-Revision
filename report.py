"""Build a live Markdown report with matched denominators."""

import argparse
import json
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

from analyze import cluster_interval, metrics, recover_object
from benchmark import ROOT, decision, parse, rows
from decision_program import derive


def markdowns(cells):
    return "|" + "|".join(f" {value} " for value in cells) + "|"


def counts(group):
    summed = Counter()
    for row in group:
        summed.update(metrics(row))
    return summed


def rate(value, n):
    return f"{value}/{n} ({100 * value / n:.1f}%)" if n else "—"


def cloud_section(runs):
    folder = runs / "cloud-01"
    datasets = {p.stem: rows(p) for p in sorted(folder.glob("*.jsonl"))}
    for p in sorted((folder / "control").glob("*.jsonl")):
        datasets[p.stem.replace("tuned-", "format-only-")] = rows(p)
    for p in sorted((folder / "scope-diversity").glob("*.jsonl")):
        if not p.stem.startswith("scope-"):
            datasets[p.stem.replace("tuned-", "scope-diverse-")] = rows(p)
    if not datasets:
        return "The BF16 RunPod pilot is in progress.\n"
    lines = [
        "| Split | Model/prompt | Cases | JSON | Primary | Decision | Supported | Strict exact |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    by_run = defaultdict(dict)
    for name, dataset in datasets.items():
        for split in sorted({r["split"] for r in dataset}):
            group = [r for r in dataset if r["split"] == split]
            n = len(group)
            stats = counts(group)
            by_run[split][name] = group
            lines.append(
                markdowns(
                    [
                        split,
                        name,
                        n,
                        *(
                            rate(stats[k], n)
                            for k in (
                                "strict_json",
                                "primary",
                                "decision",
                                "supported",
                                "exact",
                            )
                        ),
                    ]
                )
            )
    lines.extend(
        [
            "",
            "**Matched changes in supported decisions**",
            "",
            "| Split | Comparison | Matched cases | Difference | Paired 95% interval |",
            "|---|---|---:|---:|---:|",
        ]
    )
    for split, groups in sorted(by_run.items()):
        prefix = "audit-" if split == "audit" else ""
        for left, right in (
            ("base-stock", "base-checklist"),
            ("base-stock", "tuned-stock"),
            ("base-checklist", "tuned-stock"),
            ("base-checklist", "tuned-checklist"),
            ("base-stock", "format-only-stock"),
            ("format-only-stock", "tuned-stock"),
        ):
            old = {r["id"]: r for r in groups.get(prefix + left, [])}
            pairs = [
                (old[r["id"]], r)
                for r in groups.get(prefix + right, [])
                if r["id"] in old
            ]
            effect = cluster_interval(pairs, "supported", 500) if pairs else None
            if effect:
                lo, hi = effect["ci95_pp"]
                lines.append(
                    markdowns(
                        [
                            split,
                            f"{right} vs {left}",
                            effect["items"],
                            f"{effect['delta_pp']:+.1f} pp",
                            f"{lo:+.1f} to {hi:+.1f} pp",
                        ]
                    )
                )
    return "\n".join(lines) + "\n"


def local_section(runs):
    stable = runs / "stable-sweep"
    predictions = rows(stable / "predictions.jsonl")
    status_path = stable / "status.json"
    exploratory = len(rows(runs / "day-02/predictions.jsonl"))
    state = json.loads(status_path.read_text()) if status_path.exists() else {}
    lines = [
        f"Local sweep status **{state.get('state', 'pending')}**, phase {state.get('phase', 0)}, "
        f"{len(predictions)} recorded results. Deadline {state.get('deadline', 'pending')}.",
        "",
        "| Split | Layout | Distractors | Prompt | Effort | Cases | Supported | Strict exact |",
        "|---|---|---:|---|---|---:|---:|---:|",
    ]
    lines[0] += (
        f" A separate exploratory run contains {exploratory} predictions from before and around the restart."
    )
    groups = defaultdict(list)
    for r in predictions:
        groups[
            r["split"],
            r.get("layout") or "short",
            r.get("padding") or 0,
            r["mode"],
            r["effort"],
        ].append(r)
    for key, group in sorted(groups.items()):
        n = len(group)
        stat = counts(group)
        lines.append(
            markdowns([*key, n, rate(stat["supported"], n), rate(stat["exact"], n)])
        )
    return "\n".join(lines) + "\n"


def program_section(runs):
    datasets = {}
    for row in rows(runs / "program-clean.jsonl"):
        datasets[row["id"], row["mode"]] = row
    for row in derive(list(datasets.values())):
        datasets[row["id"], row["mode"]] = row
    lines = [
        "Each row compares a program variant with the strongest grammar-only baseline on their shared cases.",
        "",
        "| Split | Mode | Paired cases | Baseline supported | Variant supported | Baseline exact | Variant exact | Median input token change |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for split in ("dev", "test", "audit"):
        base = {
            r["id"]: r
            for r in datasets.values()
            if r["split"] == split and r["mode"] == "checklist-schema"
        }
        for mode in (
            "stock",
            "checklist",
            "fresh",
            "schema",
            "shortlist",
            "shortlist-constrained",
            "resolved-inventory",
            "resolved-composed",
        ):
            variant = {
                r["id"]: r
                for r in datasets.values()
                if r["split"] == split and r["mode"] == mode
            }
            matching = sorted(base.keys() & variant.keys())
            if not matching:
                continue
            b, v = ([group[key] for key in matching] for group in (base, variant))
            bc, vc = counts(b), counts(v)
            cost_deltas = [
                (vr.get("usage") or {}).get("prompt_tokens", 0)
                - (br.get("usage") or {}).get("prompt_tokens", 0)
                for br, vr in zip(b, v)
                if br.get("usage") and vr.get("usage")
            ]
            n = len(matching)
            lines.append(
                markdowns(
                    [
                        split,
                        mode,
                        n,
                        rate(bc["supported"], n),
                        rate(vc["supported"], n),
                        rate(bc["exact"], n),
                        rate(vc["exact"], n),
                        f"{median(cost_deltas):+.0f}" if cost_deltas else "—",
                    ]
                )
            )
    return "\n".join(lines) + "\n"


def scope_section(runs):
    directory = runs / "cloud-01" / "scope-diversity"
    files = sorted(directory.glob("scope-*.jsonl"))
    if not files:
        return "Results are pending.\n"
    lines = [
        "| Condition | Updated components | Cases | Primary | Secondary | Supported |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for path in files:
        evaluations = rows(path)
        for scope in ("all", "primary", "secondary", "both", "advisory"):
            group = [
                row
                for row in evaluations
                if scope == "all" or row.get("scope") == scope
            ]
            n = len(group)
            if n:
                stat = counts(group)
                lines.append(
                    markdowns(
                        [
                            path.stem,
                            scope,
                            n,
                            rate(stat["primary"], n),
                            rate(stat["secondary"], n),
                            rate(stat["supported"], n),
                        ]
                    )
                )
    before = {row["id"]: row for row in rows(directory / "scope-v1-stock.jsonl")}
    pairs = [
        (before[row["id"]], row)
        for row in rows(directory / "scope-tuned-stock.jsonl")
        if row["id"] in before
    ]
    if pairs:
        effect = cluster_interval(pairs, "supported", 1000)
        lo, hi = effect["ci95_pp"]
        lines += [
            "",
            f"Paired difference for scope-diverse LoRA vs v1 on {effect['items']} cases: "
            f"{effect['delta_pp']:+.1f} pp (95% interval {lo:+.1f} to {hi:+.1f} pp).",
        ]
    return "\n".join(lines) + "\n"


def transfer_section(runs):
    directory = runs / "cloud-01" / "transfer"
    runs_by_name = {path.stem: rows(path) for path in sorted(directory.glob("*.jsonl"))}
    lines = [
        "| Model | Split | Cases | New contract | Old contract emitted | Supported |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for model, group in runs_by_name.items():
        for split in sorted({row["split"] for row in group}):
            subset = [row for row in group if row["split"] == split]
            n = len(subset)
            stat = counts(subset)
            lines.append(
                markdowns(
                    [
                        model,
                        split,
                        n,
                        rate(stat["strict_json"], n),
                        rate(sum(row["old_contract"] for row in subset), n),
                        rate(stat["supported"], n),
                    ]
                )
            )
    return (
        "\n".join(lines) + "\n" if runs_by_name else "Transfer results are pending.\n"
    )


def challenge_section(runs):
    routes = rows(runs / "routes.jsonl")
    counter = rows(runs / "counterfactual.jsonl")
    prior = rows(runs / "prior-ablation.jsonl")
    lines = [
        "### Migration routes",
        "",
        "| Approach | Cases | Correct route | All capability statuses correct |",
        "|---|---:|---:|---:|",
    ]
    for mode in ("direct", "program"):
        group = [row for row in routes if row["mode"] == mode]
        lines.append(
            markdowns(
                [
                    mode,
                    len(group),
                    rate(sum(r["score"] for r in group), len(group)),
                    rate(sum(r["all_capabilities"] for r in group), len(group)),
                ]
            )
        )
    lines += [
        "",
        "### Counterfactual release thresholds",
        "",
        "| Prompt | Evidence change | Cases | Primary status | Supported |",
        "|---|---|---:|---:|---:|",
    ]
    for mode in ("schema", "checklist-schema"):
        for arm in ("authentic-threshold", "changed-threshold", "irrelevant-threshold"):
            group = [
                row for row in counter if row["mode"] == mode and row["change"] == arm
            ]
            if group:
                stat = counts(group)
                n = len(group)
                lines.append(
                    markdowns(
                        [
                            mode,
                            arm,
                            n,
                            rate(stat["primary"], n),
                            rate(stat["supported"], n),
                        ]
                    )
                )
    lines += [
        "",
        "### Prior answer replay",
        "",
        "| Revised evidence | Pairs | Change in supported decisions after replacing prior answer |",
        "|---|---:|---:|",
    ]
    base = {row["id"]: row for row in prior if row["mode"] == "replayed"}
    for arm in ("flip", "stable", "unknown"):
        pairs = [
            (base[row["id"]], row)
            for row in prior
            if row["mode"] == "neutral" and row["id"] in base and row["change"] == arm
        ]
        if pairs:
            effect = cluster_interval(pairs, "supported", 500)
            lines.append(markdowns([arm, len(pairs), f"{effect['delta_pp']:+.1f} pp"]))
    return "\n".join(lines) + "\n"


def errors_section(runs):
    lines = [
        "| BF16 condition | Cases | No usable JSON | Stale-value match on a flip | Cites wrong records with correct statuses | Decision contradicts own statuses | Unsupported proceed | Stops a feasible deployment |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    cloud = runs / "cloud-01"
    predictions = {file.stem: file for file in cloud.glob("*.jsonl")}
    for subdir, label in (
        ("control", "format-only"),
        ("scope-diversity", "scope-diverse"),
    ):
        for file in (cloud / subdir).glob("tuned-*.jsonl"):
            predictions[file.stem.replace("tuned", label)] = file
    for arm, file in sorted(predictions.items()):
        if file.stem.startswith("audit-"):
            continue
        group = [row for row in rows(file) if row["split"] == "test"]
        errors = Counter()
        for row in group:
            answer = parse(recover_object(row["raw"]))
            if answer is None:
                errors["unusable"] += 1
                continue
            expected = row["expected"]
            primary, secondary = answer.get("primary"), answer.get("secondary")
            actual_action = answer.get("decision")
            errors["unsupported_proceed"] += int(
                actual_action == "proceed" and expected["decision"] != "proceed"
            )
            errors["unnecessary_stop"] += int(
                actual_action in ("blocked", "needs_evidence")
                and expected["decision"] == "proceed"
            )
            statuses_match = (
                primary == expected["primary"] and secondary == expected["secondary"]
            )
            if (
                row["change"] == "flip"
                and primary in ("yes", "no")
                and primary != expected["primary"]
            ):
                errors["stale_match"] += 1
            if statuses_match and any(
                answer.get(key) != expected[key]
                for key in ("primary_sources", "secondary_sources")
            ):
                errors["misattribution"] += 1
            if primary in ("yes", "no", "unknown") and secondary in (
                "yes",
                "no",
                "unknown",
            ):
                errors["inconsistent"] += int(
                    decision(primary, secondary) != answer.get("decision")
                )
        if group:
            lines.append(
                markdowns(
                    [
                        arm,
                        len(group),
                        *(
                            errors[key]
                            for key in (
                                "unusable",
                                "stale_match",
                                "misattribution",
                                "inconsistent",
                                "unsupported_proceed",
                                "unnecessary_stop",
                            )
                        ),
                    ]
                )
            )
    return "\n".join(lines) + "\n"


def deployment_section(runs):
    experiment = rows(runs / "local-adapters.jsonl")
    trajectories = [
        dict(row, packet="short") for row in rows(runs / "trajectories.jsonl")
    ]
    trajectories += [
        dict(row, packet="related notes")
        for row in rows(runs / "trajectories-related.jsonl")
    ]
    trajectories += [
        dict(row, packet="conflicting ledgers")
        for row in rows(runs / "trajectories-hard.jsonl")
    ]
    trajectories += [
        dict(row, packet="long conflicting ledgers")
        for row in rows(runs / "trajectories-long.jsonl")
    ]
    guards = {
        "first review program": rows(runs / "review-audit.jsonl"),
        "revised review program": rows(runs / "review-audit-v2.jsonl"),
    }
    lines = [
        "### Local adapter evaluation",
        "",
        "| Adapter | Split | Cases | Supported | Strict exact |",
        "|---|---|---:|---:|---:|",
    ]
    groups = defaultdict(list)
    for row in experiment:
        groups[row["mode"], row["split"]].append(row)
    for key, group in sorted(groups.items()):
        stat = counts(group)
        n = len(group)
        lines.append(
            markdowns([*key, n, rate(stat["supported"], n), rate(stat["exact"], n)])
        )
    base = {row["id"]: row for row in experiment if row["mode"] == "quantized-stock"}
    for mode in ("pilot-v1", "format-control", "scope-diverse"):
        paired = [
            (base[row["id"]], row)
            for row in experiment
            if row["mode"] == mode and row["id"] in base
        ]
        for subset in ("test", "audit"):
            selected = [pair for pair in paired if pair[0]["split"] == subset]
            if selected:
                effect = cluster_interval(selected, "supported", 500)
                lines.extend(
                    [
                        "",
                        f"{mode} vs stock on {effect['items']} matched {subset} cases: "
                        f"{effect['delta_pp']:+.1f} percentage points on supported decisions.",
                    ]
                )
    lines += [
        "",
        "### Successive updates",
        "",
        "| Packet | Model and history | Revision | Cases | Supported |",
        "|---|---|---:|---:|---:|",
    ]
    groups.clear()
    for row in trajectories:
        groups[row["packet"], row["mode"], row["turn"]].append(row)
    for key, group in sorted(groups.items()):
        n = len(group)
        lines.append(markdowns([*key, n, rate(counts(group)["supported"], n)]))
    lines += [
        "",
        "### Review program guard",
        "",
        "| Program mode | Audit cases | Accepted for review | Correct among accepted |",
        "|---|---:|---:|---:|",
    ]
    for name, guarded in guards.items():
        for mode in ("full", "auto"):
            group = [row for row in guarded if row["mode"] == mode]
            accepted = [row for row in group if row["accepted"]]
            lines.append(
                markdowns(
                    [
                        f"{name}, {mode}",
                        len(group),
                        rate(len(accepted), len(group)),
                        rate(
                            sum(row["score"]["exact"] for row in accepted),
                            len(accepted),
                        ),
                    ]
                )
            )
    extracted = rows(runs / "scope-first.jsonl")
    base = {row["id"]: row for row in experiment if row["mode"] == "quantized-stock"}
    lines += [
        "",
        "### Extract the scope before assessing evidence",
        "",
        "| Split | Cases | Supported | Paired cases vs stock | Stock supported | Scope-first supported |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for split in ("audit", "test"):
        group = [row for row in extracted if row["split"] == split]
        paired = [row for row in group if row["id"] in base]
        matched = len(paired)
        if group:
            lines.append(
                markdowns(
                    [
                        split,
                        len(group),
                        rate(counts(group)["supported"], len(group)),
                        matched,
                        rate(
                            counts([base[row["id"]] for row in paired])["supported"],
                            matched,
                        ),
                        rate(counts(paired)["supported"], matched),
                    ]
                )
            )
    conditional = rows(runs / "conditional-audit.jsonl") + rows(
        runs / "conditional-review.jsonl"
    )
    lines += [
        "",
        "### Conditional, multi-source audit",
        "",
        "| Condition | Cases | Primary | Secondary | Decision | Citation coverage | Supported |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for mode in sorted({r["mode"] for r in conditional}):
        observed = [r for r in conditional if r["mode"] == mode]
        n = len(observed)
        lines.append(
            markdowns(
                [
                    mode,
                    n,
                    *(
                        rate(sum(r["score"][field] for r in observed), n)
                        for field in (
                            "primary",
                            "secondary",
                            "decision",
                            "coverage",
                            "supported",
                        )
                    ),
                ]
            )
        )
    return "\n".join(lines) + "\n"


def performance_section(runs):
    data = rows(runs / "performance.jsonl")
    baseline = {r["id"]: r for r in data if r["mode"] == "baseline"}
    pairs = [
        (baseline[r["id"]], r)
        for r in data
        if r["mode"] == "program" and r["id"] in baseline
    ]
    lines = [
        "Timing uses the inference server's prompt and generation measurements. Queueing is excluded. Prompt caching is disabled.",
        "",
        "| Distractor count | Pairs | Baseline supported | Program supported | Baseline input tokens | Program input tokens | Median server time change |",
        "|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for padding in (24, 112):
        selected = [pair for pair in pairs if pair[0].get("padding") == padding]
        if not selected:
            continue
        n = len(selected)
        baseline_tokens = [b["usage"]["prompt_tokens"] for b, _ in selected]
        program_tokens = [p["usage"]["prompt_tokens"] for _, p in selected]
        changes = []
        for b, p in selected:
            old, new = b.get("server_timings"), p.get("server_timings")
            if old and new and not old.get("cache_n") and not new.get("cache_n"):
                old_ms = old["prompt_ms"] + old["predicted_ms"]
                new_ms = new["prompt_ms"] + new["predicted_ms"]
                if old_ms:
                    changes.append(100 * (new_ms - old_ms) / old_ms)
        lines.append(
            markdowns(
                [
                    padding,
                    n,
                    rate(sum(metrics(b)["supported"] for b, _ in selected), n),
                    rate(sum(metrics(p)["supported"] for _, p in selected), n),
                    f"{median(baseline_tokens):,.0f}",
                    f"{median(program_tokens):,.0f}",
                    f"{median(changes):+.1f}%" if changes else "—",
                ]
            )
        )
    return "\n".join(lines) + "\n"


def report(runs):
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return (
        "\n".join(
            [
                "# Qwen4 evidence revision results",
                "",
                f"Generated {ts}. Running comparisons use the results collected so far.",
                "",
                "## BF16 base and LoRA",
                "",
                cloud_section(runs),
                "## Local quantized model",
                "",
                local_section(runs),
                "## Evidence selection program",
                "",
                program_section(runs),
                "## Updates to either component or both",
                "",
                scope_section(runs),
                "## Output contract transfer",
                "",
                transfer_section(runs),
                "## Additional challenges",
                "",
                challenge_section(runs),
                "## Local deployment and repeated revisions",
                "",
                deployment_section(runs),
                "## Local processing time",
                "",
                performance_section(runs),
                "## Failure patterns",
                "",
                errors_section(runs),
                "## Interpretation",
                "",
                "A supported decision requires both component answers and their evidence IDs to be correct. "
                "Strict exact additionally requires the whole response to match the JSON schema and keys. "
                "The test splits hold out software families. The document facts come from releases, and the deployment histories are simulated. "
                "The hand-written audit has eight cases. Paired intervals cluster by scenario and do not estimate uncertainty across software ecosystems.",
            ]
        )
        + "\n"
    )


def write_report(runs, output):
    content = report(runs)
    if output is None:
        print(content, end="")
        return
    temporary = output.with_suffix(".tmp")
    temporary.write_text(content)
    temporary.replace(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=Path, default=ROOT / "runs")
    parser.add_argument("--out", type=Path)
    parser.add_argument(
        "--watch-until",
        type=float,
        help="Refresh the report every two minutes until this epoch",
    )
    args = parser.parse_args()
    while True:
        write_report(args.runs, args.out)
        if args.watch_until is None or args.watch_until <= time.time():
            break
        time.sleep(min(120, args.watch_until - time.time()))
