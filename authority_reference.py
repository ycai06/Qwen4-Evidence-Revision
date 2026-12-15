"""Compare the typed resolver with an independent SQLite reference on random ledgers."""

import argparse
import json
import random
import sqlite3
from collections import Counter
from contextlib import closing

from authority import assess

FIELDS = ("format", "feature")
ISSUERS = ("fleet", "north", "south")
SCOPES = ("prod", "test")
SCHEMA = """
CREATE TABLE ranks (field TEXT, issuer TEXT, weight INTEGER);
CREATE TABLE records (id TEXT, scope TEXT, issuer TEXT, effective INTEGER, observed INTEGER);
CREATE TABLE facts (id TEXT, field TEXT, value INTEGER);
CREATE TABLE withdrawals (id TEXT, field TEXT, target TEXT);
"""
VISIBLE = """
WITH visible AS (
    SELECT * FROM records WHERE scope = ? AND effective <= ? AND observed <= ?
),
live_withdrawals AS (
    SELECT w.* FROM withdrawals w JOIN visible v ON w.id = v.id
),
ranked_facts AS (
    SELECT f.field, f.id, f.value,
           DENSE_RANK() OVER (
               PARTITION BY f.field ORDER BY r.weight DESC, v.effective DESC
           ) AS precedence
    FROM visible v JOIN facts f ON v.id = f.id
    JOIN ranks r ON f.field = r.field AND v.issuer = r.issuer
    WHERE NOT EXISTS (
        SELECT 1 FROM live_withdrawals w WHERE w.field = f.field AND w.target = f.id
    )
)
"""
QUERY = (
    VISIBLE
    + """
SELECT field, id, value FROM ranked_facts WHERE precedence = 1
UNION ALL
SELECT field, id, NULL FROM live_withdrawals
"""
)


def ledger(rng):
    ranks = {
        field: {
            issuer: rng.randrange(1, 4)
            for issuer in rng.sample(ISSUERS, rng.randint(1, 3))
        }
        for field in FIELDS
    }
    records = []
    for seq in range(rng.randint(6, 18)):
        identifier = f"r-{seq}"
        issuer, scope = rng.choice(ISSUERS), rng.choice(SCOPES)
        effective, observed = rng.randrange(12), rng.randrange(12)
        known = rng.sample(FIELDS, rng.randrange(3))
        facts = {field: rng.choice((True, False)) for field in known}
        record = dict(
            id=identifier,
            scope=scope,
            issuer=issuer,
            revision=effective,
            observed_revision=observed,
            facts=facts,
        )
        for field in FIELDS:
            if issuer not in ranks[field] or rng.randrange(3):
                continue
            possible = [
                r["id"]
                for r in records
                if r["issuer"] == issuer
                and r["scope"] == scope
                and field in r["facts"]
                and r["revision"] <= effective
                and r["observed_revision"] <= observed
                and (r["revision"], r["observed_revision"]) != (effective, observed)
            ]
            if possible:
                record.setdefault("withdraws", {})[field] = [rng.choice(possible)]
        records.append(record)
    return dict(
        scope=rng.choice(SCOPES),
        as_of=rng.randrange(6, 12),
        known_by=rng.randrange(6, 12),
        ranks=ranks,
        records=records,
    )


def reference(connection, spec):
    for table in ("ranks", "records", "facts", "withdrawals"):
        connection.execute(f"DELETE FROM {table}")
    connection.executemany(
        "INSERT INTO ranks VALUES (?,?,?)",
        (
            (field, issuer, weight)
            for field, listing in spec["ranks"].items()
            for issuer, weight in listing.items()
        ),
    )
    records = spec["records"]
    connection.executemany(
        "INSERT INTO records VALUES (?,?,?,?,?)",
        (
            (r["id"], r["scope"], r["issuer"], r["revision"], r["observed_revision"])
            for r in records
        ),
    )
    connection.executemany(
        "INSERT INTO facts VALUES (?,?,?)",
        (
            (r["id"], field, value)
            for r in records
            for field, value in r["facts"].items()
        ),
    )
    connection.executemany(
        "INSERT INTO withdrawals VALUES (?,?,?)",
        (
            (r["id"], field, target)
            for r in records
            for field, ids in r.get("withdraws", {}).items()
            for target in ids
        ),
    )
    evidence = {field: [] for field in FIELDS}
    for field, source, value in connection.execute(
        QUERY, (spec["scope"], spec["as_of"], spec["known_by"])
    ):
        evidence[field].append((source, value))
    values = {
        field: {value for _, value in matches if value is not None}
        for field, matches in evidence.items()
    }
    status = {
        field: "yes" if found == {1} else "no" if found == {0} else "unknown"
        for field, found in values.items()
    }
    return status, evidence


def run(iterations, seed):
    rng = random.Random(seed)
    counters = Counter()
    rules = {
        side: dict(condition={"field": field, "equals": True}, sources=[f"rule-{side}"])
        for side, field in zip(("primary", "secondary"), FIELDS, strict=True)
    }
    with closing(sqlite3.connect(":memory:")) as connection:
        connection.executescript(SCHEMA)
        for attempt in range(iterations):
            block = ledger(rng)
            ids = {
                "rule-primary",
                "rule-secondary",
                *(r["id"] for r in block["records"]),
            }
            status, evidence = reference(connection, block)
            result, trace = assess(dict(rules=rules, authority=block), ids)
            expected_decision = (
                "blocked"
                if "no" in status.values()
                else "needs_evidence"
                if "unknown" in status.values()
                else "proceed"
            )
            if result["decision"] != expected_decision:
                raise ValueError(
                    f"Reference verdict mismatch with seed {seed} at trial {attempt}"
                )
            for side, field in zip(("primary", "secondary"), FIELDS, strict=True):
                expected_sources = sorted(
                    {f"rule-{side}", *(source for source, _ in evidence[field])}
                )
                if (
                    result[side] != status[field]
                    or result[f"{side}_sources"] != expected_sources
                ):
                    raise ValueError(
                        f"Reference mismatch with seed {seed} at trial {attempt} on {field}"
                    )
                counters[f"field_{trace[field]['state']}"] += 1
            if any(r.get("withdraws") for r in block["records"]):
                counters["ledgers_with_withdrawals"] += 1
    return dict(seed=seed, checked_ledgers=iterations, **counters)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iterations", type=int, default=10000)
    parser.add_argument("--seed", type=int, default=1619)
    args = parser.parse_args()
    if args.iterations < 1:
        parser.error("The iteration count must be positive")
    print(json.dumps(run(args.iterations, args.seed), sort_keys=True))


if __name__ == "__main__":
    main()
