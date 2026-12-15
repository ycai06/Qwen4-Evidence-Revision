"""Counterbalance update placement among relevant but nonbinding inventory records."""

import random
import re

PLACEMENTS = ("early", "middle", "late")
DISTRACTOR_COUNTS = (24, 64)
STRESS_LAYOUTS = tuple(
    f"{position}-{count}" for count in DISTRACTOR_COUNTS for position in PLACEMENTS
)
SCOPES = ("training", "sandbox", "bench-lab", "snapshot-copy", "stockroom", "preflight")
TOPICS = (
    "Image comparison",
    "Inventory mirror",
    "Rebuild note",
    "Smoke-test capture",
    "Dependency receipt",
    "Maintenance ledger",
    "Worker manifest",
    "Rollout worksheet",
)
CONTEXT = (
    "The inventory team retained the previous check for cross-reference.",
    "This reading came from the environment named in the envelope.",
    "The recorded values are for the tasks named here. Unlisted tasks were not sampled.",
    "The operator attached logs from two workers and marked this check complete.",
    "The package listing was captured before the adjacent service was restarted.",
    "The packet records the first resolved runtime visible to the audit command.",
    "This entry is distinct from other copies of the deployment worksheet.",
    "The observer supplied tool outputs from separate hosts for the named fields.",
)


def distractors(case, count):
    rng = random.Random(f"authority-stress/v1/{case['id']}")
    taken = {record["id"] for record in case["records"]} | set(case["evidence_ids"])
    ids = [
        f"ref-{number}" for number in range(100, 1000) if f"ref-{number}" not in taken
    ]
    rng.shuffle(ids)
    ledger = case["ledger"]
    examples = {}
    for record in case["records"]:
        for name, literal in record["facts"].items():
            examples.setdefault(name, set()).add(literal)
    fields = sorted(examples)
    for offset in range(count):
        chosen = rng.sample(fields, k=min(len(fields), rng.choice((1, 2, 2, 3))))
        facts = {name: rng.choice(sorted(examples[name])) for name in chosen}
        allowed = sorted(ledger["ranks"][chosen[0]])
        issuer, scope, revision = {
            0: (
                rng.choice(allowed),
                rng.choice(SCOPES),
                rng.randint(2, ledger["as_of"]),
            ),
            1: (
                rng.choice(allowed),
                ledger["scope"],
                rng.randint(ledger["as_of"] + 1, 24),
            ),
            2: ("forecast", ledger["scope"], rng.randint(2, ledger["as_of"])),
        }[offset % 3]
        if scope in SCOPES and scope == ledger["scope"]:
            scope += "-copy"
        claims = [f"{field} was reported as {facts[field]}" for field in chosen]
        text = (
            f"{rng.choice(TOPICS)}. " + "; ".join(claims) + ". " + rng.choice(CONTEXT)
        )
        yield dict(
            id=ids[offset],
            issuer=issuer,
            scope=scope,
            revision=revision,
            facts=facts,
            text=text,
        )


def decorate(case, layout, render_record):
    match = re.fullmatch(r"(early|middle|late)-(24|64)", layout)
    if match is None:
        raise ValueError(f"Unknown stress layout {layout}")
    position, count_str = match.groups()
    count = int(count_str)
    extras = list(distractors(case, count))
    boundary = {"early": 0, "middle": count // 2, "late": count}[position]
    appendix = [render_record(record, sorted(record["facts"])) for record in extras]
    old_update = case["update"].splitlines()
    update = "\n".join(
        [
            old_update[0],
            *appendix[:boundary],
            *old_update[1:-1],
            *appendix[boundary:],
            old_update[-1],
        ]
    )
    messages = [dict(m) for m in case["messages"]]
    messages[-1]["content"] = update
    return dict(
        case,
        layout=layout,
        update=update,
        messages=messages,
        records=case["records"] + extras,
        evidence_ids=case["evidence_ids"] + [row["id"] for row in extras],
    )


def main():
    import argparse
    import hashlib
    import json
    from concurrent.futures import ThreadPoolExecutor
    from pathlib import Path

    from authority_audit import CHECKLIST, extraction_policy, prepare_history
    from authority_extract import extract_assessment
    from context_budget import count_prompt

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--fixtures", type=Path, nargs="+", required=True)
    parser.add_argument("--endpoint", default="http://127.0.0.1:18214")
    args = parser.parse_args()

    def summarize(spec):
        projected = []
        counts = {}

        def capture(endpoint, messages, schema, **options):
            request = json.dumps(dict(messages=messages, schema=schema), sort_keys=True)
            projected.append(hashlib.sha256(request.encode()).hexdigest())
            return json.dumps(dict.fromkeys(schema["required"], 0)), {}, "stop"

        layouts = ("forward", *STRESS_LAYOUTS)
        for layout in layouts:
            case = prepare_history(spec, layout)
            policy, packet = extraction_policy(case)
            extract_assessment(policy, packet, "", generate=capture)
            messages = [dict(message) for message in case["messages"]]
            messages[-1]["content"] += "\n" + CHECKLIST
            counts[layout] = count_prompt(args.endpoint, messages)
        if len(projected) != len(layouts) or len(set(projected)) != 1:
            raise ValueError(
                f"Gated extractor inputs changed when padding {spec['id']}"
            )
        return dict(
            id=spec["id"], direct_prompt_tokens=counts, gated_prompt_digest=projected[0]
        )

    cases = [item for path in args.fixtures for item in json.loads(path.read_text())]
    with ThreadPoolExecutor(max_workers=4) as pool:
        summaries = list(pool.map(summarize, cases))
    args.output.write_text(json.dumps(summaries, indent=2) + "\n")


if __name__ == "__main__":
    main()
