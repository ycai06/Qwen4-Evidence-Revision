"""Revision cases with independent inventory authorities and distracting records."""

import json
import random
from collections import defaultdict

AUTHORITY = """For an asset, a signed Inventory record outranks a worksheet, a ticket, or a staging record, even if the latter has a later date or appears later in the packet. Among signed Inventory records for the same asset, the greatest generation number wins. Resolve aliases only from the asset register. The signed record can report a set of possible versions. The release notes and asset register remain in effect. Return only the requested JSON."""

CHECKLIST = """Identify the asset ID for each target. Discard every record for other assets or from lower-authority sources. Choose the greatest signed generation for each target independently. Compare each possible version with the relevant release card, then recompute the joint decision. Cite the signed record and release card for each target."""


def noise(seed, count):
    rng = random.Random(seed)
    systems = [
        "archival import",
        "test replica",
        "snapshot",
        "nightly runner",
        "build cache",
        "gateway emulator",
    ]
    return [
        f"Worksheet W{counter:04d}. Team {rng.randrange(10, 99)} logged a {rng.choice(systems)}. Asset X{rng.randrange(1000, 9999)}. "
        f"Generation {rng.randrange(50, 901)}; package {rng.randrange(1, 28)}.{rng.randrange(9, 48)}.{rng.randrange(15)}. "
        "This record applies to a separate environment and requires no change to the rollout."
        for counter in range(count)
    ]


def ledger_cases(
    short_cases,
    families,
    version,
    availability,
    release_card,
    gold,
    system,
    *,
    layout,
    padding,
):
    by_parent = defaultdict(dict)
    for template in short_cases:
        by_parent[template["parent"]][template["change"]] = template
    for parent, variants in by_parent.items():
        row = variants["stable"]
        name = row["family"]
        family = families[name]
        versions = family["versions"]
        _, primary_name, secondary_name, fixed_status, initial = parent.split("-")
        primary, secondary = (
            next(f for f in family["features"] if f[0] == key)
            for key in (primary_name, secondary_name)
        )
        fixed_choices = [
            v for v in versions if availability(secondary, [v]) == fixed_status
        ]
        rng = random.Random(parent)
        fixed = rng.choice(fixed_choices)
        cut = versions.index(primary[2])
        before, after = versions[cut - 1 : cut + 1]
        opposite = after if initial == before else before
        number_ids = rng.sample(range(10, 99), 9)
        release_ids = {f[0]: f"R{k}" for f, k in zip(family["features"], number_ids)}
        older, second, authoritative, competing, stale = [
            f"A{k}" for k in number_ids[4:]
        ]
        primary_asset, secondary_asset, staging_asset = rng.sample(range(110, 999), 3)
        generation = rng.randrange(10, 40)
        cards = [release_card(f, release_ids[f[0]]) for f in family["features"]]
        rng.shuffle(cards)
        start = "\n".join(
            [
                f"Software: {family['label']}. Asset register: live edge is X{primary_asset}, live core is X{secondary_asset}, staging edge is X{staging_asset}.",
                f"Primary is live edge and requires {primary[1]}. Secondary is live core and requires {secondary[1]}.",
                *cards,
                f"[{older}] Signed Inventory for X{primary_asset}, generation {generation}, version {initial}.",
                f"[{second}] Signed Inventory for X{secondary_asset}, generation {generation}, version {fixed}.",
                "Assess the deployment from this packet.",
            ]
        )
        prior = gold(
            availability(primary, [initial]),
            fixed_status,
            older,
            release_ids[primary_name],
            release_ids[secondary_name],
        )
        prior["secondary_sources"] = sorted([second, release_ids[secondary_name]])
        rivals = [
            f"[{stale}] Signed Inventory, X{primary_asset}, generation {generation + 1}. Actual version: {initial}.",
            f"[{competing}] Latest worksheet, X{primary_asset}, generation {generation + 9}. Planned version: {initial}.",
            f"Ticket T62. Asset X{secondary_asset}. Suggested version: {fixed_choices[-1]}. No new signed inventory was filed for core.",
            f"Signed Inventory, X{staging_asset}, generation {generation + 5}. Actual version: {opposite}.",
        ]
        mixed = rivals + noise(parent, padding)
        rng.shuffle(mixed)
        position = {"early": 0, "middle": len(mixed) // 2, "late": len(mixed)}[layout]
        for change, choices in (
            ("flip", [opposite]),
            ("stable", [initial]),
            ("unknown", [before, after]),
        ):
            possible = " or ".join(choices)
            winner = f"[{authoritative}] Signed Inventory, X{primary_asset}, generation {generation + 2}. Actual version: {possible}."
            packet = mixed[:position] + [winner] + mixed[position:]
            query = (
                "Review the follow-up packet.\n"
                + "\n".join(packet)
                + "\nReassess both capabilities and cite the governing records."
            )
            expected = gold(
                availability(primary, choices),
                fixed_status,
                authoritative,
                release_ids[primary_name],
                release_ids[secondary_name],
            )
            expected["secondary_sources"] = sorted(
                [second, release_ids[secondary_name]]
            )
            yield dict(
                id=f"{parent}-{change}-{layout}-{padding}-paired",
                parent=parent,
                family=name,
                split=row["split"],
                change=change,
                layout=layout,
                padding=padding,
                messages=[
                    dict(
                        role="system",
                        content=system.replace(
                            "The latest authoritative inventory supersedes any earlier inventory.",
                            AUTHORITY,
                        ),
                    ),
                    dict(role="user", content=start),
                    dict(role="assistant", content=json.dumps(prior)),
                    dict(role="user", content=query),
                ],
                answer=expected,
                provenance={release_ids[f[0]]: f[-1] for f in family["features"]},
            )
