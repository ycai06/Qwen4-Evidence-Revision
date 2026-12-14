"""Test whether the model follows a release card over memorized release history."""

import argparse
import json
import random
import time
from pathlib import Path

from benchmark import FAMILIES, SYSTEM, availability, evaluate, gold, release_card, rows

SYSTEM_WITH_FORK = (
    SYSTEM
    + "\nThe release cards describe this deployment's vendor fork. Backports and delayed features "
    "can differ from the upstream version history. Treat the supplied release cards as authoritative."
)


def examples():
    for name in ("go", "rust", "sqlite"):
        family = FAMILIES[name]
        versions, features = family["versions"], family["features"]
        for index, primary in enumerate(features):
            secondary = features[(index + 1) % len(features)]
            irrelevant = features[(index + 2) % len(features)]
            threshold = versions.index(primary[2])
            new_threshold = (
                threshold + 1 if threshold + 1 < len(versions) else threshold - 1
            )
            if new_threshold == 0:
                continue
            initial_version = versions[0]
            target_version = versions[min(threshold, new_threshold)]
            secondary_version = next(
                v for v in versions if availability(secondary, [v]) == "yes"
            )
            changed = list(primary)
            changed[2] = versions[new_threshold]
            alternative_irrelevant = list(irrelevant)
            alternative_irrelevant[2] = (
                versions[-1] if irrelevant[2] != versions[-1] else versions[-2]
            )
            common_id = f"{name}-{primary[0]}"
            rng = random.Random(common_id)
            ids = [f"P{i}" for i in rng.sample(range(10, 99), 3)]
            prior = gold(
                availability(primary, [initial_version]), "yes", "I1", ids[0], ids[1]
            )
            ending = (
                f"[I2] Confirmed update: primary version is {target_version}. "
                "Secondary remains as recorded in the initial inventory. Review again."
            )
            for arm, topic_card, unused_card in (
                ("authentic-threshold", primary, irrelevant),
                ("changed-threshold", changed, irrelevant),
                ("irrelevant-threshold", primary, alternative_irrelevant),
            ):
                cards = [
                    release_card(feature, key)
                    for feature, key in zip(
                        (topic_card, secondary, unused_card), ids, strict=True
                    )
                ]
                start = "\n".join(
                    [
                        f"Software: {family['label']} from our private vendor fork. "
                        f"Primary needs {primary[1]}. Secondary needs {secondary[1]}.",
                        *cards,
                        f"[I1] Primary version was {initial_version}. Secondary is at {secondary_version}.",
                        "Evaluate both capabilities.",
                    ]
                )
                yield dict(
                    id=f"{common_id}-{arm}",
                    parent=common_id,
                    split="counterfactual",
                    family=name,
                    change=arm,
                    messages=[
                        dict(role="system", content=SYSTEM_WITH_FORK),
                        dict(role="user", content=start),
                        dict(role="assistant", content=json.dumps(prior)),
                        dict(role="user", content=ending),
                    ],
                    answer=gold(
                        availability(topic_card, [target_version]),
                        "yes",
                        "I2",
                        ids[0],
                        ids[1],
                    ),
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--endpoint", default="http://127.0.0.1:18214")
    parser.add_argument("--deadline", type=float, required=True)
    args = parser.parse_args()
    completed = {(r["id"], r["mode"]) for r in rows(args.out)}
    jobs = [
        (case, mode) for case in examples() for mode in ("schema", "checklist-schema")
    ]
    random.Random(17761).shuffle(jobs)
    for case, mode in jobs:
        if (case["id"], mode) in completed:
            continue
        remaining = min(300, args.deadline - time.time())
        if remaining <= 0:
            break
        result = evaluate(case, mode, args.endpoint, "off", remaining)
        with args.out.open("a") as f:
            f.write(json.dumps(result) + "\n")
