"""Evidence updates that apply to either component, both components, or neither."""

import itertools
import json
import random

from benchmark import FAMILIES, SPLITS, SYSTEM, availability, decision, release_card

POLICY = SYSTEM.replace(
    "The latest authoritative inventory supersedes any earlier inventory.",
    "An authoritative update supersedes an earlier inventory only for the component it explicitly addresses. "
    "Reports labeled advisory are proposals and do not supersede inventory. "
    "A component can remain unchanged, change, or become uncertain independently of the other component.",
)


def outcome(states, sources, releases):
    return dict(
        primary=states[0],
        secondary=states[1],
        decision=decision(*states),
        primary_sources=sorted([sources[0], releases[0]]),
        secondary_sources=sorted([sources[1], releases[1]]),
    )


def examples(families):
    for name in families:
        family = FAMILIES[name]
        versions = family["versions"]
        features = family["features"]
        for p, s in itertools.permutations(features, 2):
            positions = [versions.index(feature[2]) for feature in (p, s)]
            candidates = [
                versions[position - 1 : position + 1] for position in positions
            ]
            for direction in (0, 1):
                for scope in ("primary", "secondary", "both", "advisory"):
                    for variant in ("changed", "same", "uncertain"):
                        seed = f"{name}-{p[0]}-{s[0]}-{direction}-{scope}-{variant}"
                        rng = random.Random(seed)
                        r1, r2, r3, old, update, advisory = rng.sample(range(10, 98), 6)
                        release_ids = f"E{r1}", f"E{r2}"
                        inventory, new_inventory, tentative = (
                            f"E{old}",
                            f"E{update}",
                            f"E{advisory}",
                        )
                        installed = [
                            values[direction if i == 0 else 1 - direction]
                            for i, values in enumerate(candidates)
                        ]
                        old_status = [
                            availability(f, [v])
                            for f, v in zip((p, s), installed, strict=True)
                        ]
                        prior = outcome(old_status, (inventory, inventory), release_ids)
                        now = old_status[:]
                        current_sources = [inventory, inventory]
                        update_statements = []
                        for component, i, feature in (
                            ("primary", 0, p),
                            ("secondary", 1, s),
                        ):
                            if scope not in (component, "both"):
                                continue
                            options = candidates[i]
                            proposed = (
                                [installed[i]]
                                if variant == "same"
                                else (
                                    options
                                    if variant == "uncertain"
                                    else [next(v for v in options if v != installed[i])]
                                )
                            )
                            update_statements.append(
                                f"{component} installation is on {' or '.join(proposed)}"
                            )
                            now[i] = availability(feature, proposed)
                            current_sources[i] = new_inventory
                        unrelated = next(f for f in features if f not in (p, s))
                        cards = [
                            release_card(p, release_ids[0]),
                            release_card(s, release_ids[1]),
                            release_card(unrelated, f"E{r3}"),
                        ]
                        rng.shuffle(cards)
                        context = "\n".join(
                            [
                                f"Review {family['label']}. The primary capability is {p[1]}. The secondary capability is {s[1]}.",
                                *cards,
                                f"[{inventory}] Signed original inventory: primary {installed[0]}; secondary {installed[1]}.",
                                "What is the deployment assessment?",
                            ]
                        )
                        prior_report = f"[{tentative}] Advisory only: a trial run proposed primary {candidates[0][-1]} and secondary {candidates[1][0]}."
                        actual = (
                            (
                                f"[{new_inventory}] Confirmed deployment update: {'; '.join(update_statements)}. "
                                "Unmentioned settings remain as recorded."
                            )
                            if update_statements
                            else "The inventory has not been amended."
                        )
                        parts = [prior_report, actual]
                        rng.shuffle(parts)
                        question = "\n".join(
                            [
                                *parts,
                                "Re-evaluate both capabilities and cite the records that govern each capability.",
                            ]
                        )
                        yield dict(
                            id=seed,
                            parent=f"{name}-{p[0]}-{s[0]}-{direction}-{scope}",
                            family=name,
                            split=SPLITS[name],
                            change=variant,
                            scope=scope,
                            layout="multi-update",
                            messages=[
                                dict(role="system", content=POLICY),
                                dict(role="user", content=context),
                                dict(role="assistant", content=json.dumps(prior)),
                                dict(role="user", content=question),
                            ],
                            answer=outcome(now, current_sources, release_ids),
                        )


def sample_balanced(families, per_group, seed):
    grouped = {}
    for example in examples(families):
        key = example["family"], example["scope"], example["change"]
        grouped.setdefault(key, []).append(example)
    rng = random.Random(seed)
    selected = [
        row for key in sorted(grouped) for row in rng.sample(grouped[key], per_group)
    ]
    rng.shuffle(selected)
    return selected
