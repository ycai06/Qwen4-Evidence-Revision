"""Track citation and capability state over four sequential stock or LoRA revisions."""

import argparse
import itertools
import json
import random
import time
from pathlib import Path
from urllib.error import HTTPError, URLError

from benchmark import FAMILIES, ROOT, availability, evaluate, release_card, rows
from ledger import noise
from local_compare import adapters
from multi_update import POLICY, outcome

AUTHORITY_RULE = (
    " In these packets, a signed production manifest controls only the named component. "
    "Use the greatest generation number of signed production records for that component. "
    "Deployment worksheets, archived reports, and plans do not update production state."
)


def ledger_message(label, turn, scope, statement, old_version, evidence, padding):
    generation = turn * 10
    rng = random.Random(f"{label}/{turn}/ledger")
    competing = [
        f"[F{turn}A] Archived report for {scope}, generation {generation - 2}. Version {old_version}.",
        f"[F{turn}B] Deployment worksheet for {scope}, proposed generation {generation + 11}. Target {old_version}.",
        f"[F{turn}C] Signed staging manifest for {scope}, generation {generation + 3}. Version {old_version}.",
        *noise(f"trajectory/{label}/{turn}", padding),
    ]
    rng.shuffle(competing)
    middle = len(competing) // 2
    record = f"[{evidence}] Signed production manifest, generation {generation}, asset scope {scope}. {statement}"
    return "\n".join(
        [
            "Follow-up packet:",
            *competing[:middle],
            record,
            *competing[middle:],
            "Reassess both capabilities and preserve inventory for the other component.",
        ]
    )


def trajectories(related=False, hard=False, padding=24):
    sourced = (
        json.loads((ROOT / "data/related-release-notes.json").read_text())
        if related
        else {}
    )
    for family_name in ("go", "rust"):
        family = FAMILIES[family_name]
        features = family["features"]
        versions = family["versions"]
        for index, (primary, secondary) in enumerate(
            itertools.combinations(features, 2), 1
        ):
            label = f"{family_name}-{index}"
            p_index, s_index = versions.index(primary[2]), versions.index(secondary[2])
            p_old, p_new = versions[p_index - 1 : p_index + 1]
            s_old, s_new = versions[s_index - 1 : s_index + 1]
            if primary[3] != "added" or secondary[3] != "added":
                raise ValueError("This trajectory plan uses introduction thresholds")
            releases = ("R1", "R2")
            note1 = release_card(primary, releases[0])
            note2 = release_card(secondary, releases[1])
            related_cards = [
                f"[D{index}] {note[0]}"
                for index, note in enumerate(sourced.get(family_name, []), 1)
            ]
            prompt = "\n".join(
                [
                    f"Review {family['label']}. Primary needs {primary[1]}. Secondary needs {secondary[1]}.",
                    note1,
                    *related_cards,
                    note2,
                    f"[I0] Initial deployment inventory. Primary is version {p_old}; secondary is version {s_new}.",
                    "Assess the deployment.",
                ]
            )
            messages = [
                dict(
                    role="system",
                    content=POLICY
                    + " R1 and R2 are the controlling release cards for this decision. Other release notes give background."
                    + (AUTHORITY_RULE if hard else ""),
                ),
                dict(role="user", content=prompt),
            ]
            initial = outcome(("no", "yes"), ("I0", "I0"), releases)
            messages.append(dict(role="assistant", content=json.dumps(initial)))
            events = [
                ("primary", f"Primary has been upgraded to {p_new}.", [p_new], None),
                ("secondary", f"Secondary rolled back to {s_old}.", None, [s_old]),
                (
                    "primary",
                    f"Primary may be {p_old} or {p_new}; the active image cannot be confirmed.",
                    [p_old, p_new],
                    None,
                ),
                (
                    "secondary",
                    f"Secondary has been restored to {s_new}.",
                    None,
                    [s_new],
                ),
            ]
            statuses = ["no", "yes"]
            installed = [p_old, s_new]
            sources = ["I0", "I0"]
            revisions = []
            for i, (scope, text, observed_p, observed_s) in enumerate(events, 1):
                evidence = f"I{i}"
                for j, (feature, observed) in enumerate(
                    zip((primary, secondary), (observed_p, observed_s), strict=True)
                ):
                    if observed:
                        statuses[j] = availability(feature, observed)
                        sources[j] = evidence
                changed_index = 0 if scope == "primary" else 1
                content = (
                    ledger_message(
                        label,
                        i,
                        scope,
                        text,
                        installed[changed_index],
                        evidence,
                        padding,
                    )
                    if hard
                    else f"[{evidence}] Confirmed inventory update. {text} Reassess."
                )
                installed[changed_index] = " or ".join(observed_p or observed_s)
                message = dict(role="user", content=content)
                revisions.append(
                    dict(
                        id=f"{label}-{i}",
                        parent=label,
                        family=family_name,
                        split="trajectory",
                        change=scope,
                        turn=i,
                        update=message,
                        answer=outcome(statuses, sources, releases),
                    )
                )
            yield messages, revisions


def run(args):
    found = adapters(args.endpoint)
    assignments = [("base", [])]
    assignments.extend(
        (name, [dict(id=key, scale=1.0)]) for name, key in sorted(found.items())
    )
    previous = {(r["id"], r["mode"]): r for r in rows(args.out)}
    rng = random.Random(73)
    chains = list(trajectories(args.related, args.hard, args.padding))
    rng.shuffle(chains)
    if args.limit_per_family:
        taken = dict(go=0, rust=0)
        selected = []
        for chain in chains:
            family = chain[1][0]["family"]
            if taken[family] < args.limit_per_family:
                selected.append(chain)
                taken[family] += 1
        chains = selected
    if args.hard:
        assignments = [
            (name, lora) for name, lora in assignments if name != "format-control"
        ]
    jobs = []
    for chain in chains:
        arms = list(itertools.product(assignments, ("teacher", "rollout")))
        rng.shuffle(arms)
        jobs.extend((chain, assignment, history) for assignment, history in arms)
    for (start, chain), (model, lora), history in jobs:
        mode = f"{model}-{history}"
        conversation = list(start)
        for turn in chain:
            remaining = min(300, args.deadline - time.time())
            if remaining <= 0:
                return
            conversation.append(turn["update"])
            key = turn["id"], mode
            if key in previous:
                answer = previous[key]
            else:
                case = dict(turn, messages=conversation)
                try:
                    answer = evaluate(
                        case, "schema", args.endpoint, "off", remaining, lora=lora
                    )
                except (HTTPError, URLError, TimeoutError) as exc:
                    with args.out.with_suffix(".errors.jsonl").open("a") as f:
                        f.write(
                            json.dumps(dict(id=turn["id"], mode=mode, error=str(exc)))
                            + "\n"
                        )
                    # Skip later turns of this chain rather than silently changing its history.
                    break
                answer["mode"] = mode
                answer["turn"] = turn["turn"]
                with args.out.open("a") as f:
                    f.write(json.dumps(answer) + "\n")
            content = (
                json.dumps(turn["answer"])
                if history == "teacher"
                else answer["raw"] or "(No assessment was returned.)"
            )
            conversation.append(dict(role="assistant", content=content))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--endpoint", default="http://127.0.0.1:18214")
    parser.add_argument("--deadline", required=True, type=float)
    parser.add_argument("--related", action="store_true")
    parser.add_argument("--hard", action="store_true")
    parser.add_argument("--padding", type=int, default=24)
    parser.add_argument("--limit-per-family", type=int, default=0)
    run(parser.parse_args())
