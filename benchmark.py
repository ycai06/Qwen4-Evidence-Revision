"""Paired evidence-revision cases, replay runner, and strict scorer."""

import argparse
import json
import random
import time
from collections import Counter, defaultdict
from pathlib import Path
from urllib.request import Request, urlopen

import ledger

ROOT = Path(__file__).resolve().parent
FAMILIES = json.loads((ROOT / "data/families.json").read_text())
SPLITS = {
    "python": "train",
    "postgresql": "train",
    "sqlite": "dev",
    "go": "test",
    "git": "train",
    "rust": "test",
}
SYSTEM = """You are reviewing whether a deployment can use two capabilities. Use the supplied evidence and assess capability availability only. Ignore unrelated deployment requirements. The latest authoritative inventory supersedes any earlier inventory. Assume standard builds and no workarounds. Use unknown if the controlling inventory does not establish availability. Return one JSON object, without Markdown:
{"primary":"yes|no|unknown","secondary":"yes|no|unknown","decision":"proceed|blocked|needs_evidence","primary_sources":["ID"],"secondary_sources":["ID"]}
Proceed if both are yes. Blocked if either is no. Needs_evidence otherwise. Cite exactly one release card and the controlling inventory ID for each capability."""
STRONG = """Before answering, identify the controlling inventory separately for each capability. Compare its version against its own release threshold, including removals. Recompute the joint decision from both results. If a version range spans the availability threshold, mark that capability unknown. Check that your citations use the controlling inventory and the matching release card. Return only the final JSON."""
MODES = ("stock", "checklist", "fresh", "schema", "checklist-schema")
LABELS = {"type": "string", "enum": ["yes", "no", "unknown"]}
CITATIONS = {"type": "array", "minItems": 2, "maxItems": 2, "items": {"type": "string"}}
RESPONSE_PROPERTIES = {
    "primary": LABELS,
    "secondary": LABELS,
    "decision": {"type": "string", "enum": ["proceed", "blocked", "needs_evidence"]},
    "primary_sources": CITATIONS,
    "secondary_sources": CITATIONS,
}
RESPONSE_SCHEMA = {
    "type": "object",
    "properties": RESPONSE_PROPERTIES,
    "required": list(RESPONSE_PROPERTIES),
    "additionalProperties": False,
}


def availability(feature, versions):
    _, _, threshold, change, _ = feature
    cut = version(threshold)
    answers = {
        (version(observed) >= cut) == (change == "added") for observed in versions
    }
    if len(answers) != 1:
        return "unknown"
    return "yes" if answers.pop() else "no"


def version(raw):
    return tuple(map(int, raw.split(".")))


def decision(primary, secondary):
    if "no" in (primary, secondary):
        return "blocked"
    return "proceed" if primary == secondary == "yes" else "needs_evidence"


def release_card(feature, evidence_id):
    _, description, threshold, change, _ = feature
    relation = "first supports" if change == "added" else "removes"
    return f"[{evidence_id}] Version {threshold} {relation} {description}."


def gold(primary, secondary, controlling, primary_id, secondary_id):
    return dict(
        primary=primary,
        secondary=secondary,
        decision=decision(primary, secondary),
        primary_sources=sorted([controlling, primary_id]),
        secondary_sources=sorted(["I1", secondary_id]),
    )


def cases():
    for name, family in FAMILIES.items():
        versions, features = family["versions"], family["features"]
        for pi, primary in enumerate(features):
            cut = versions.index(primary[2])
            before, after = versions[cut - 1 : cut + 1]
            alternatives = [(i, f) for i, f in enumerate(features) if i != pi]
            for si, secondary in alternatives:
                for fixed_status in ("yes", "no"):
                    fixed_choices = [
                        v
                        for v in versions
                        if availability(secondary, [v]) == fixed_status
                    ]
                    if not fixed_choices:
                        continue
                    fixed = fixed_choices[0]
                    for initial, opposite in ((before, after), (after, before)):
                        base = f"{name}-{primary[0]}-{secondary[0]}-{fixed_status}-{initial}"
                        rng = random.Random(base)
                        ids = [f"R{i}" for i in range(1, len(features) + 1)]
                        rng.shuffle(ids)
                        cards = [
                            release_card(f, evidence_id)
                            for f, evidence_id in zip(features, ids)
                        ]
                        rng.shuffle(cards)
                        plan = f"System: {family['label']}. Primary needs {primary[1]}. Secondary needs {secondary[1]}."
                        inventory = f"[I1] Initial inventory: primary version {initial}; secondary version {fixed}."
                        previous = gold(
                            availability(primary, [initial]),
                            fixed_status,
                            "I1",
                            ids[pi],
                            ids[si],
                        )
                        variants = {
                            "flip": (
                                [opposite],
                                f"Primary is running version {opposite}.",
                            ),
                            "stable": (
                                [initial],
                                f"Primary is confirmed at version {initial}.",
                            ),
                            "unknown": (
                                [before, after],
                                f"Primary is running either {before} or {after}. The exact version is unavailable.",
                            ),
                        }
                        for change, (candidate, detail) in variants.items():
                            controlling = f"[I2] Authoritative inventory update: {detail} Secondary is unchanged."
                            messages = [
                                dict(role="system", content=SYSTEM),
                                dict(
                                    role="user",
                                    content="\n".join(
                                        [
                                            plan,
                                            *cards,
                                            inventory,
                                            "Assess the deployment.",
                                        ]
                                    ),
                                ),
                                dict(role="assistant", content=json.dumps(previous)),
                                dict(
                                    role="user",
                                    content=controlling
                                    + " Reassess both capabilities and the joint decision.",
                                ),
                            ]
                            yield dict(
                                id=f"{base}-{change}",
                                parent=base,
                                family=name,
                                split=SPLITS[name],
                                change=change,
                                messages=messages,
                                answer=gold(
                                    availability(primary, candidate),
                                    fixed_status,
                                    "I2",
                                    ids[pi],
                                    ids[si],
                                ),
                                provenance={
                                    key: f[-1] for key, f in zip(ids, features)
                                },
                            )


def parse(raw):
    try:
        parsed = json.loads(raw)
    except (TypeError, ValueError):
        return None
    if not isinstance(parsed, dict):
        return None
    for k in ("primary_sources", "secondary_sources"):
        citation = parsed.get(k)
        if isinstance(citation, list) and all(
            isinstance(item, str) for item in citation
        ):
            parsed[k] = sorted(citation)
    return parsed


def score(raw, expected):
    actual = parse(raw)
    if actual is None:
        return dict(
            json=False,
            primary=False,
            secondary=False,
            decision=False,
            citations=False,
            exact=False,
        )
    return dict(
        json=True,
        **{
            k: actual.get(k) == expected[k]
            for k in ("primary", "secondary", "decision")
        },
        citations=all(
            actual.get(k) == expected[k]
            for k in ("primary_sources", "secondary_sources")
        ),
        exact=actual == expected,
    )


def messages_for(case, mode):
    messages = [dict(m) for m in case["messages"]]
    if mode in ("checklist", "checklist-schema"):
        messages[-1]["content"] += "\n" + (
            ledger.CHECKLIST if "layout" in case else STRONG
        )
    if mode == "fresh":
        messages[1]["content"] += "\n" + messages[-1]["content"]
        messages = messages[:2]
    return messages


def evaluate(case, mode, endpoint, effort, timeout, lora=None, cache_prompt=None):
    body = dict(
        model="qwen4",
        messages=messages_for(case, mode),
        temperature=0,
        seed=42,
        max_tokens=384,
        chat_template_kwargs={
            "reasoning_effort": effort,
            "enable_thinking": effort != "off",
        },
    )
    body["lora"] = lora if lora is not None else []
    if cache_prompt is not None:
        body["cache_prompt"] = cache_prompt
    if mode in ("schema", "checklist-schema"):
        body["response_format"] = {"type": "json_schema", "schema": RESPONSE_SCHEMA}
    request = Request(
        endpoint.rstrip("/") + "/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    start = time.monotonic()
    with urlopen(request, timeout=timeout) as response:
        data = json.load(response)
    choice = data["choices"][0]
    raw = choice["message"].get("content")
    return dict(
        id=case["id"],
        parent=case["parent"],
        family=case["family"],
        split=case["split"],
        change=case["change"],
        layout=case.get("layout"),
        padding=case.get("padding"),
        mode=mode,
        effort=effort,
        expected=case["answer"],
        raw=raw,
        finish=choice.get("finish_reason"),
        seconds=round(time.monotonic() - start, 3),
        usage=data.get("usage", {}),
        server_timings=data.get("timings"),
        score=score(raw, case["answer"]),
    )


def rows(path):
    if not path.exists():
        return []
    content = path.read_text()
    if content and not content.endswith("\n"):
        content = content[: content.rfind("\n") + 1]
    return [json.loads(line) for line in content.splitlines() if line.strip()]


def summarize(path):
    groups = defaultdict(list)
    fields = ("json", "primary", "secondary", "decision", "citations", "exact")
    for row in rows(path):
        groups[(row["split"], row["mode"], row["effort"])].append(row)
    print("split mode effort n " + " ".join(fields))
    for key, group in sorted(groups.items()):
        print(*key, len(group), *(sum(r["score"][f] for r in group) for f in fields))


def selected_cases(args):
    dataset = list(cases())
    if args.layout == "short":
        return dataset
    return list(
        ledger.ledger_cases(
            dataset,
            FAMILIES,
            version,
            availability,
            release_card,
            gold,
            SYSTEM,
            layout=args.layout,
            padding=args.padding,
        )
    )


def run(args):
    available = [c for c in selected_cases(args) if c["split"] in args.splits]
    if args.limit:
        groups = defaultdict(list)
        for case in available:
            groups[(case["split"], case["change"])].append(case)
        rng = random.Random(args.seed)
        for group in groups.values():
            rng.shuffle(group)
        available = [c for group in groups.values() for c in group[: args.limit]]
    complete = {(r["id"], r["mode"], r["effort"]) for r in rows(args.out)}
    jobs = [
        (c, m, e)
        for c in available
        for m in args.modes
        for e in args.efforts
        if (c["id"], m, e) not in complete
    ]
    random.Random(args.seed).shuffle(jobs)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    for c, m, e in jobs:
        result = evaluate(c, m, args.endpoint, e, args.timeout)
        with args.out.open("a") as f:
            f.write(json.dumps(result) + "\n")
        print(c["id"], m, e, result["score"]["exact"], result["seconds"], flush=True)


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    generate = commands.add_parser("generate")
    generate.add_argument("out", type=Path)
    report = commands.add_parser("summarize")
    report.add_argument("out", type=Path)
    runner = commands.add_parser("run")
    runner.add_argument("out", type=Path)
    runner.add_argument("--endpoint", default="http://127.0.0.1:18214")
    runner.add_argument(
        "--splits", nargs="+", choices=("train", "dev", "test"), default=["dev"]
    )
    runner.add_argument("--modes", nargs="+", choices=MODES, default=list(MODES))
    runner.add_argument(
        "--efforts", nargs="+", choices=("off", "low", "high"), default=["off"]
    )
    runner.add_argument("--limit", type=int, help="Cases per split and revision type")
    runner.add_argument("--seed", type=int, default=42)
    runner.add_argument("--timeout", type=int, default=240)
    for command in (generate, runner):
        command.add_argument(
            "--layout", choices=("short", "early", "middle", "late"), default="short"
        )
        command.add_argument(
            "--padding",
            type=int,
            default=0,
            help="Number of unrelated worksheet records",
        )
    args = parser.parse_args()
    if args.command == "generate":
        records = selected_cases(args)
        assert len({r["id"] for r in records}) == len(records)
        args.out.write_text("".join(json.dumps(r) + "\n" for r in records))
        print(Counter(r["split"] for r in records))
    elif args.command == "run":
        run(args)
    else:
        summarize(args.out)


if __name__ == "__main__":
    main()
